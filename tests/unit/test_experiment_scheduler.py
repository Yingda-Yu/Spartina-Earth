"""Recovery tests for the shared experiment scheduler.

These tests use temp queue roots and trivial shell/python children.  They
never touch physical GPUs, datasets, or the real phase8 queue.  GPU discovery
is monkeypatched so scheduling decisions are deterministic.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from spartina.orchestration.scheduler import (
    Scheduler,
    SchedulerAlreadyRunning,
    SchedulerConfig,
    artifact_state,
    process_identity,
)


def make_sched(tmp_path: Path, **kw) -> Scheduler:
    cfg = SchedulerConfig(root=tmp_path / "queue", repo=tmp_path,
                          allowed_gpus=(1, 2, 3), min_free_mib=4096,
                          poll_sec=0.05, lease_sec=2.0, heartbeat_sec=0.2,
                          **kw)
    s = Scheduler(cfg)
    return s


@pytest.fixture(autouse=True)
def _fake_gpus(monkeypatch):
    """All physical GPUs report ample free memory in every test."""
    monkeypatch.setattr("spartina.orchestration.scheduler.gpu_free_mib",
                        lambda gpu: 20000)


def wait_state(s: Scheduler, jid: str, wanted: set[str], timeout=20.0) -> dict:
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        s.poll_once()
        snap = s.snapshot()
        job = next(j for j in snap["jobs"] if j["job_id"] == jid)
        last = job
        if job["state"] in wanted:
            return job
        time.sleep(0.05)
    raise AssertionError(f"timeout waiting {jid} {wanted}; last={last}")


def py_cmd(code: str) -> list[str]:
    return [sys.executable, "-c", code]


# ---------------------------------------------------------------------------
def test_duplicate_scheduler_launch_refused(tmp_path):
    s1 = make_sched(tmp_path)
    s1.acquire_scheduler_lock()
    try:
        s2 = make_sched(tmp_path)
        with pytest.raises(SchedulerAlreadyRunning):
            s2.acquire_scheduler_lock()
    finally:
        s1.release_scheduler_lock()
    # after release a new instance may take over
    s3 = make_sched(tmp_path)
    s3.acquire_scheduler_lock()
    s3.release_scheduler_lock()


def test_persistent_queue_survives_restart_and_artifact_reconcile(tmp_path):
    s = make_sched(tmp_path)
    rd = tmp_path / "run_ok"
    (rd / "predictions").mkdir(parents=True)
    (rd / "metrics.json").write_text(json.dumps({"status": "OK"}))
    (rd / "predictions" / "p.tif").write_bytes(b"x")
    s.enqueue([{"job_id": "done", "workstream": "w",
                "command": py_cmd("raise SystemExit(0)"), "run_dir": rd}])
    # new scheduler instance reads the same state
    s2 = make_sched(tmp_path)
    assert s2.mark_artifact_terminal("done") == "EVAL_COMPLETE"
    assert s2.snapshot()["counts"].get("SUCCEEDED") == 1
    assert artifact_state(rd) == "EVAL_COMPLETE"


def test_stale_claim_dead_process_requeues_and_preserves_partial(tmp_path):
    s = make_sched(tmp_path)
    rd = tmp_path / "run1"
    rd.mkdir()
    (rd / "train.log").write_text("partial epoch 3\n")
    s.enqueue([{"job_id": "j1", "workstream": "w",
                "command": py_cmd("import time; time.sleep(30)"),
                "run_dir": rd, "max_attempts": 2}])
    with s._lock():
        st = s._read_state_locked()
        job = st["jobs"]["j1"]
        job.update(state="RUNNING", pid=99999999, pid_start_ticks=123,
                   claim_instance="dead-instance", gpu="1",
                   heartbeat_utc="2000-01-01T00:00:00+00:00")
        s._write_state_locked(st)
    actions = s.recover_now()
    assert any("PROCESS_DEAD" in a for a in actions), actions
    snap = s.snapshot()
    j = snap["jobs"][0]
    assert j["state"] == "PENDING", j
    # partial dir preserved, not deleted
    preserved = list(tmp_path.glob("run1.interrupted-*"))
    assert len(preserved) == 1
    assert (preserved[0] / "train.log").read_text().startswith("partial")
    ledger = (s.root / "LEDGER.jsonl").read_text()
    assert "CLAIM_LOST" in ledger and "PARTIAL_PRESERVED" in ledger


def test_pid_identity_mismatch_not_treated_as_original(tmp_path):
    s = make_sched(tmp_path)
    s.enqueue([{"job_id": "j2", "workstream": "w",
                "command": py_cmd("true"), "max_attempts": 1}])
    me = os.getpid()
    ident = process_identity(me)
    assert ident and ident["start_ticks"] is not None
    with s._lock():
        st = s._read_state_locked()
        st["jobs"]["j2"].update(
            state="RUNNING", pid=me,
            pid_start_ticks=ident["start_ticks"] + 999999,  # reused pid
            claim_instance="old", gpu="1")
        s._write_state_locked(st)
    actions = s.recover_now()
    assert any("PID_IDENTITY_MISMATCH" in a for a in actions), actions
    assert s.snapshot()["jobs"][0]["state"] == "FAILED"  # max_attempts=1


def test_completed_training_failed_eval_goes_eval_pending(tmp_path):
    s = make_sched(tmp_path)
    rd = tmp_path / "run_ckpt"
    rd.mkdir()
    (rd / "ckpt.pt").write_bytes(b"ckpt")
    s.enqueue([{
        "job_id": "j3", "workstream": "w",
        "command": py_cmd("raise SystemExit(1)"),
        "eval_command": py_cmd("raise SystemExit(0)"),
        "run_dir": rd, "max_attempts": 1}])
    with s._lock():
        st = s._read_state_locked()
        st["jobs"]["j3"].update(state="RUNNING", pid=99999999,
                                pid_start_ticks=1, claim_instance="x", gpu="1")
        s._write_state_locked(st)
    s.recover_now()
    j = s.snapshot()["jobs"][0]
    assert j["state"] == "EVAL_PENDING", j
    assert "RECOVERED_EVAL_PENDING" in (s.root / "LEDGER.jsonl").read_text()


def test_gpu_contention_never_launches_over_threshold(tmp_path, monkeypatch):
    s = make_sched(tmp_path)
    # all GPUs below threshold -> none reservable
    monkeypatch.setattr("spartina.orchestration.scheduler.gpu_free_mib",
                        lambda gpu: 100)
    s.enqueue([{"job_id": "gpu_job", "workstream": "w",
                "command": py_cmd("true")}])
    s.poll_once()
    j = s.snapshot()["jobs"][0]
    assert j["state"] == "PENDING"
    assert j["pid"] is None
    # CPU-only work still launches (no head-of-line blocking)
    s.enqueue([{"job_id": "cpu_job", "workstream": "analysis",
                "command": py_cmd("pass"), "requires_gpu": False}])
    for _ in range(100):
        s.poll_once()
        if s.snapshot()["counts"].get("SUCCEEDED", 0) >= 1:
            break
        time.sleep(0.05)
    states = {j["job_id"]: j["state"] for j in s.snapshot()["jobs"]}
    assert states["gpu_job"] == "PENDING"
    assert states["cpu_job"] == "SUCCEEDED", states


def test_interrupted_training_retried_and_succeeds(tmp_path):
    s = make_sched(tmp_path)
    rd = tmp_path / "run_retry"
    # first attempt writes a partial file and exits 1; second attempt sees a
    # fresh (preserved) directory and writes a valid metrics.json.
    code = (
        "import os,json,pathlib;"
        "p=pathlib.Path(os.environ['RUN_DIR']);"
        "p.mkdir(exist_ok=True);"
        "n=pathlib.Path(os.environ['COUNT_FILE']);"  # outside preserved dir
        "c=int(n.read_text())+1 if n.exists() else 1;"
        "n.write_text(str(c));"
        "(p/'train.log').write_text('partial epoch');"
        "raise SystemExit(1) if c==1 else "
        "(p/'metrics.json').write_text(json.dumps({'status':'OK'}))"
    )
    s.enqueue([{"job_id": "j4", "workstream": "w",
                "command": py_cmd(code), "run_dir": rd,
                "env": {"RUN_DIR": str(rd),
                        "COUNT_FILE": str(tmp_path / "attempt_count")},
                "max_attempts": 2}])
    job = wait_state(s, "j4", {"SUCCEEDED", "FAILED"})
    assert job["state"] == "SUCCEEDED", job
    assert job["attempt"] == 2
    assert list(tmp_path.glob("run_retry.interrupted-*"))


def test_fair_round_robin_across_workstreams(tmp_path):
    s = make_sched(tmp_path, max_concurrent=1)
    order = []
    # spawn=False would mark priorities; instead use a fast command that
    # appends job id to a shared file, run with max_concurrent=1.
    log = tmp_path / "order.txt"
    code = ("import sys;open(sys.argv[1],'a').write(sys.argv[2]+'\\n')")
    jobs = []
    for i in range(4):
        for ws in ("alpha", "beta"):
            jid = f"{ws}{i}"
            jobs.append({"job_id": jid, "workstream": ws,
                         "command": [sys.executable, "-c", code, str(log), jid],
                         "requires_gpu": False})
    s.enqueue(jobs)
    deadline = time.time() + 30
    while time.time() < deadline:
        s.poll_once()
        if log.exists() and len(log.read_text().splitlines()) >= 8:
            break
        time.sleep(0.03)
    seq = log.read_text().splitlines() if log.exists() else []
    assert len(seq) == 8, seq
    # first two must be one from each workstream (fairness), in some order
    assert {x[0] for x in seq[:2]} == {"a", "b"}, seq
    # no workstream runs all its jobs before the other starts
    assert seq.index("alpha3") > seq.index("beta0")
    assert seq.index("beta3") > seq.index("alpha0")


def test_scheduler_crash_new_instance_takes_over(tmp_path):
    """Simulate a dead scheduler whose child also died (claim left behind)."""
    s1 = make_sched(tmp_path)
    s1.acquire_scheduler_lock()
    rd = tmp_path / "run_crash"
    rd.mkdir()
    (rd / "train.log").write_text("epoch 1\n")
    s1.enqueue([{"job_id": "jc", "workstream": "geo",
                 "command": [sys.executable, "-c",
                             "import json,pathlib,sys; "
                             "p=pathlib.Path(sys.argv[1]); "
                             "p.mkdir(exist_ok=True); "
                             "(p/'metrics.json').write_text("
                             "json.dumps({'status':'OK'}))", str(rd)],
                 "run_dir": rd, "max_attempts": 2}])
    with s1._lock():
        st = s1._read_state_locked()
        st["jobs"]["jc"].update(state="RUNNING", pid=99999998,
                                pid_start_ticks=42, claim_instance=
                                s1.instance_id, gpu="1",
                                heartbeat_utc="2000-01-01T00:00:00+00:00")
        s1._write_state_locked(st)
    s1.release_scheduler_lock()   # scheduler process crashed (no cleanup)
    # New scheduler instance (agent restart / continuation) takes the lock,
    # recovers the stale claim and relaunches automatically.
    s2 = make_sched(tmp_path)
    s2.acquire_scheduler_lock()
    try:
        job = wait_state(s2, "jc", {"SUCCEEDED", "FAILED"})
        assert job["state"] == "SUCCEEDED", job
        assert any("CLAIM_LOST" in x for x in
                   (s2.root / "LEDGER.jsonl").read_text().splitlines())
    finally:
        s2.release_scheduler_lock()


def test_agent_timeout_detached_daemon_continues(tmp_path):
    """Jobs are owned by the daemon queue, not the agent: a new Scheduler
    object with the same root sees and continues the persisted queue."""
    s = make_sched(tmp_path)
    s.enqueue([{"job_id": "ja", "workstream": "native",
                "command": py_cmd("pass"), "requires_gpu": False}])
    # "agent times out": drop this object without any cleanup
    del s
    s2 = make_sched(tmp_path)
    job = wait_state(s2, "ja", {"SUCCEEDED", "FAILED"})
    assert job["state"] == "SUCCEEDED"


def test_ledger_append_only_across_transitions(tmp_path):
    s = make_sched(tmp_path)
    out = tmp_path / "m.json"
    s.enqueue([{"job_id": "j5", "workstream": "w",
                "command": [sys.executable, "-c",
                            "import pathlib,sys;"
                            "pathlib.Path(sys.argv[1]).write_text('{}')",
                            str(out)],
                "run_dir": None}])
    wait_state(s, "j5", {"SUCCEEDED", "FAILED"})
    lines = (s.root / "LEDGER.jsonl").read_text().strip().splitlines()
    events = [json.loads(x)["event"] for x in lines]
    assert events[0] == "ENQUEUED"
    assert "SPAWNED" in events
    assert "JOB_SUCCEEDED" in events or "JOB_FAILED" in events
    # every line is valid JSON with ts
    for line in lines:
        assert json.loads(line)["ts_utc"].endswith("+00:00")
