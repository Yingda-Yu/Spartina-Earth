"""Persistent, fair, lease-based experiment scheduler (stdlib only).

Design contract
----------------
* One scheduler per queue root, enforced by an ``fcntl.flock`` on
  ``scheduler.lock``.  A second instance fails closed.
* Jobs live in a single JSON state document updated under an inter-process
  lock with atomic replace.  Every transition is ALSO appended (fsync'd
  JSON line) to ``LEDGER.jsonl``; the ledger is append-only and is never
  rewritten by this module.
* A job claim carries the scheduler instance id, the child pid, the child
  start-time tick from ``/proc/<pid>/stat`` (process identity), a heartbeat
  timestamp and a lease deadline.  A stale claim may be recovered ONLY when
  the identified process is provably dead (or its identity mismatches),
  never merely because a pid number reappeared.
* GPUs are leased atomically: the job's ``gpu`` field is persisted as part of
  the same locked state transition that marks it RUNNING.  Allowed physical
  GPUs and the launch-time free-memory threshold are hard policy.
* Fairness: ready jobs are chosen by (workstream, enqueue_seq) round-robin so
  one workstream cannot starve another; priorities only break ties inside a
  workstream.
* Recovery: artifact state is authoritative for terminal success
  (``metrics.json`` + status OK + predictions for evaluation-complete runs).
  A run with a checkpoint but no metrics is classified EVAL_PENDING and may
  be handled by a declared ``eval_command``; a partial directory is
  preserved by renaming to ``<run_id>.interrupted-<utc>`` before a retry.
* The scheduler never kills foreign processes and never touches GPU 0.

This module intentionally knows nothing about Spartina datasets; commands
are arbitrary argv lists supplied at enqueue time by a small adapter.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import errno
import fcntl
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterable

UTC = _dt.timezone.utc


def utcnow() -> str:
    return _dt.datetime.now(UTC).isoformat(timespec="seconds")


def _atomic_write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1, sort_keys=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


class SchedulerAlreadyRunning(RuntimeError):
    """Raised when the single-instance lock is held by a live scheduler."""


def process_identity(pid: int) -> dict | None:
    """Return {'pid','start_ticks','cmdline'} for a LIVE process.

    ``start_ticks`` (field 22 of /proc/<pid>/stat) is stable for the life of
    a process and distinguishes a reused pid from the original child.
    Returns None when the process does not exist.  Permission errors are
    treated as "exists but identity unreadable" (alive=True, ticks=None).
    """
    if pid <= 0:
        return None
    stat_path = Path(f"/proc/{pid}/stat")
    try:
        raw = stat_path.read_bytes()
    except FileNotFoundError:
        return None
    except PermissionError:
        return {"pid": pid, "start_ticks": None, "cmdline": None,
                "alive": True, "identity_readable": False}
    except OSError as exc:  # pragma: no cover - race with exit
        if exc.errno == errno.ESRCH:
            return None
        raise
    # comm is parenthesised and may contain spaces/parens; split at last ')'
    try:
        text = raw.decode("utf-8", "replace")
        rest = text[text.rindex(")") + 2:]
        fields = rest.split()
        # fields[0] = state (field 3 overall); starttime is overall field 22
        start_ticks = int(fields[19])  # 22 - 3 = index 19
    except (ValueError, IndexError):
        start_ticks = None
    cmdline = None
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ") \
            .decode("utf-8", "replace").strip()
    except (FileNotFoundError, PermissionError, OSError):
        pass
    return {"pid": pid, "start_ticks": start_ticks, "cmdline": cmdline,
            "alive": True, "identity_readable": start_ticks is not None}


def _pid_matches(identity: dict | None, pid: int, start_ticks: int | None) -> bool:
    """True only if the live process is the one we claimed.

    If /proc identity is unreadable we fail CLOSED (do not declare dead) when
    the pid exists; the caller treats ``alive`` separately.
    """
    if identity is None:
        return False
    if start_ticks is None or identity.get("start_ticks") is None:
        # Cannot verify: pid alive means do not steal the claim.
        return True
    return int(identity["start_ticks"]) == int(start_ticks)


def gpu_free_mib(gpu: int) -> int | None:
    """Free MiB for one physical GPU via nvidia-smi; None if unavailable."""
    try:
        out = subprocess.run(
            ["nvidia-smi", f"--id={gpu}",
             "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20, check=False)
        if out.returncode != 0:
            return None
        return int(out.stdout.strip().splitlines()[0])
    except (FileNotFoundError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def artifact_state(run_dir: Path) -> str:
    """Classify on-disk artifacts without executing anything.

    EVAL_COMPLETE : metrics.json parses, status OK, and >=1 prediction file
                    when a predictions dir exists/expected.
    METRICS_OK_NO_PREDS : metrics OK but no prediction artifacts.
    METRICS_BAD   : metrics exists but unreadable / status not OK.
    CKPT_ONLY     : checkpoint exists, no metrics (evaluation pending).
    CONFIG_ONLY / PARTIAL / EMPTY / MISSING.
    """
    if not run_dir.exists():
        return "MISSING"
    mp = run_dir / "metrics.json"
    if mp.exists():
        try:
            doc = json.loads(mp.read_text())
        except (json.JSONDecodeError, OSError):
            return "METRICS_BAD"
        if doc.get("status") != "OK":
            return "METRICS_BAD"
        pdir = run_dir / "predictions"
        preds = list(pdir.glob("*.tif")) if pdir.exists() else []
        if preds:
            return "EVAL_COMPLETE"
        return "METRICS_OK_NO_PREDS"
    if (run_dir / "ckpt.pt").exists():
        return "CKPT_ONLY"
    if (run_dir / "config.json").exists():
        return "CONFIG_ONLY"
    if any(run_dir.iterdir()):
        return "PARTIAL"
    return "EMPTY"


@dataclasses.dataclass
class SchedulerConfig:
    root: Path
    allowed_gpus: tuple[int, ...] = (1, 2, 3)
    forbidden_gpus: tuple[int, ...] = (0,)
    min_free_mib: int = 4096
    max_concurrent: int = 3
    heartbeat_sec: float = 60.0
    lease_sec: float = 900.0          # stale if no heartbeat for this long
    poll_sec: float = 15.0
    run_root: Path | None = None      # default: root/runs
    repo: Path | None = None
    pythonpath: Path | None = None    # default: <repo>/src (module import path)
    python: str = sys.executable
    env_extra: dict[str, str] = dataclasses.field(default_factory=dict)
    # when False, commands are emitted to the ledger but not spawned (tests)
    spawn: bool = True

    def __post_init__(self) -> None:
        self.root = Path(self.root)
        self.run_root = Path(self.run_root) if self.run_root else self.root / "runs"
        if self.repo is not None:
            self.repo = Path(self.repo)
        else:
            # <repo>/src/spartina/orchestration/scheduler.py -> parents[3]
            self.repo = Path(__file__).resolve().parents[3]
        if self.pythonpath is None:
            self.pythonpath = Path(__file__).resolve().parents[2]


class Scheduler:
    """Single-instance queue scheduler.  Thread/process safe via flock."""

    STATE_VERSION = 1

    def __init__(self, cfg: SchedulerConfig):
        self.cfg = cfg
        self.root = cfg.root
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / "QUEUE_STATE.json"
        self.ledger_path = self.root / "LEDGER.jsonl"
        self.lock_path = self.root / "queue.lock"
        self.scheduler_lock_path = self.root / "scheduler.lock"
        self._lock_fh = None
        self._sched_fh = None
        self._children: dict[int, subprocess.Popen] = {}
        self.instance_id = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"

    # ---------------- locking -------------------------------------------------
    def acquire_scheduler_lock(self) -> None:
        self.scheduler_lock_path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.scheduler_lock_path, "a+")
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                fh.seek(0)
                holder = fh.read().strip()
            except OSError:
                holder = "UNKNOWN"
            fh.close()
            raise SchedulerAlreadyRunning(
                f"another scheduler holds {self.scheduler_lock_path}: {holder}"
            ) from None
        fh.seek(0)
        fh.truncate()
        fh.write(json.dumps({"instance_id": self.instance_id,
                             "pid": os.getpid(), "started_utc": utcnow()}))
        fh.flush()
        os.fsync(fh.fileno())
        self._sched_fh = fh

    def release_scheduler_lock(self) -> None:
        if self._sched_fh is not None:
            try:
                fcntl.flock(self._sched_fh.fileno(), fcntl.LOCK_UN)
            finally:
                self._sched_fh.close()
                self._sched_fh = None

    class _StateLock:
        def __init__(self, path: Path):
            self.path = path
            self.fh = None

        def __enter__(self):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.fh = open(self.path, "a+")
            fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX)
            return self.fh

        def __exit__(self, *exc):
            try:
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            finally:
                self.fh.close()

    def _lock(self):
        return self._StateLock(self.lock_path)

    # ---------------- state / ledger -----------------------------------------
    def _empty_state(self) -> dict:
        return {"version": self.STATE_VERSION, "created_utc": utcnow(),
                "updated_utc": utcnow(), "next_seq": 1, "jobs": {}}

    def _read_state_locked(self) -> dict:
        if not self.state_path.exists():
            return self._empty_state()
        try:
            doc = json.loads(self.state_path.read_text())
        except json.JSONDecodeError:
            # A torn atomic replace should be impossible; fail loud rather
            # than silently losing the queue.
            raise RuntimeError(f"corrupt queue state: {self.state_path}")
        if doc.get("version") != self.STATE_VERSION:
            raise RuntimeError(f"unsupported queue state version {doc.get('version')}")
        return doc

    def _write_state_locked(self, doc: dict) -> None:
        doc["updated_utc"] = utcnow()
        _atomic_write_json(self.state_path, doc)

    def _append_ledger(self, event: str, job_id: str | None, **fields: Any) -> None:
        rec = {"ts_utc": utcnow(), "event": event, "job_id": job_id,
               "scheduler_instance": self.instance_id, **fields}
        line = json.dumps(rec, sort_keys=True) + "\n"
        with open(self.ledger_path, "a") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())

    # ---------------- enqueue / query ----------------------------------------
    def enqueue(self, jobs: Iterable[dict], replace: bool = False) -> list[str]:
        """Add jobs.  Required: job_id, command (argv list), workstream.

        Optional: priority (lower first within workstream), run_dir,
        eval_command, cwd, env, max_attempts, timeout_sec, depends_on.
        Idempotent: existing job ids are not modified unless replace=True
        (and even then terminal jobs are preserved unless they FAILED).
        """
        added: list[str] = []
        with self._lock():
            st = self._read_state_locked()
            for spec in jobs:
                jid = spec["job_id"]
                if jid in st["jobs"] and not replace:
                    continue
                if jid in st["jobs"] and st["jobs"][jid]["state"] in (
                        "SUCCEEDED", "EVAL_COMPLETE"):
                    continue
                if jid in st["jobs"] and replace:
                    old = st["jobs"][jid]
                    if old.get("state") not in ("FAILED", "FAILED_EVAL"):
                        continue
                    prior_state = old.get("state")
                    old.update({"state": "PENDING", "attempt": 0,
                                "recovery_count": 0, "pid": None, "gpu": None,
                                "claim_instance": None, "last_error": None,
                                "heartbeat_utc": None, "ended_utc": None})
                    self._append_ledger("MANUAL_RETRY", jid,
                                        prior_state=prior_state)
                    added.append(jid)
                    continue
                now = utcnow()
                job = {
                    "job_id": jid,
                    "workstream": spec.get("workstream", "default"),
                    "priority": int(spec.get("priority", 100)),
                    "seq": st["next_seq"],
                    "command": [str(x) for x in spec["command"]],
                    "eval_command": ([str(x) for x in spec["eval_command"]]
                                     if spec.get("eval_command") else None),
                    "cwd": str(spec.get("cwd") or self.cfg.repo),
                    "env": spec.get("env") or {},
                    "run_dir": (str(spec["run_dir"])
                                if spec.get("run_dir") else None),
                    "depends_on": list(spec.get("depends_on") or []),
                    "max_attempts": int(spec.get("max_attempts", 3)),
                    # infrastructure interruption (dead scheduler/agent) is
                    # counted separately from genuine child failures so a
                    # daemon restart cannot exhaust a job's retry budget.
                    "recovery_count": 0,
                    "max_recoveries": int(spec.get("max_recoveries", 5)),
                    "timeout_sec": spec.get("timeout_sec"),
                    "requires_gpu": bool(spec.get("requires_gpu", True)),
                    "state": "PENDING",
                    "attempt": 0,
                    "gpu": None,
                    "pid": None,
                    "pid_start_ticks": None,
                    "claim_instance": None,
                    "heartbeat_utc": None,
                    "lease_expires_utc": None,
                    "last_error": None,
                    "created_utc": now,
                    "updated_utc": now,
                    "started_utc": None,
                    "ended_utc": None,
                }
                st["next_seq"] += 1
                st["jobs"][jid] = job
                added.append(jid)
                self._append_ledger("ENQUEUED", jid, workstream=job["workstream"],
                                   seq=job["seq"], command=job["command"])
            self._write_state_locked(st)
        return added

    def snapshot(self) -> dict:
        with self._lock():
            st = self._read_state_locked()
        counts: dict[str, int] = {}
        for j in st["jobs"].values():
            counts[j["state"]] = counts.get(j["state"], 0) + 1
        return {"updated_utc": st["updated_utc"], "counts": counts,
                "n_jobs": len(st["jobs"]),
                "jobs": list(st["jobs"].values())}

    # ---------------- recovery ------------------------------------------------
    def _recover_locked(self, st: dict) -> list[str]:
        """Expire dead/stale claims and requeue or quarantine.  Caller holds lock."""
        actions: list[str] = []
        now = time.time()
        for jid, job in st["jobs"].items():
            if job["state"] not in ("RUNNING", "EVAL_RUNNING"):
                continue
            if job.get("claim_instance") == self.instance_id:
                # Own live/recent children are reaped by poll_once AFTER this
                # recovery pass.  Recovering them here would race the exit
                # record and can requeue+relaunch a job that just succeeded.
                continue
            pid = job.get("pid")
            # A persisted exit record is definitive proof that the WHOLE
            # process tree wrapper finished; never recover such a claim as
            # "live" even if a descendant pid happens to remain.
            exit_rec = self._read_exit_record(job)
            ident = process_identity(pid) if pid else None
            alive_same = _pid_matches(ident, pid, job.get("pid_start_ticks"))
            if exit_rec is not None:
                ident = None
                alive_same = False
            hb = job.get("heartbeat_utc")
            stale = True
            if hb:
                try:
                    stale = (now - _dt.datetime.fromisoformat(hb).timestamp()
                             > self.cfg.lease_sec)
                except (ValueError, TypeError):
                    stale = True
            reason = None
            if ident is None:
                reason = "PROCESS_DEAD"
            elif not alive_same:
                reason = "PID_IDENTITY_MISMATCH"
            elif stale and job["state"] == "RUNNING":
                # Live but no heartbeat beyond lease: only recover if the
                # process is NOT actually ours anymore?  A live, matching
                # child with a wedged parent scheduler is still doing work.
                # Do not kill it; extend nothing but leave the claim until
                # the process exits.  Report HEARTBEAT_STALE separately.
                job["last_error"] = "HEARTBEAT_STALE_PROCESS_LIVE"
                actions.append(f"{jid}:HEARTBEAT_STALE_LIVE")
                continue
            if reason is None:
                continue
            exit_record_exists = bool(job.get("exit_record")) and \
                Path(job["exit_record"]).exists()
            if job.get("pid_start_ticks") is None and not exit_record_exists \
                    and job.get("claim_instance") != self.instance_id:
                # No start tick and no exit record: we cannot distinguish a
                # live child from a dead one (this includes legacy claims
                # written before identity verification).  NEVER relaunch and
                # risk a duplicate; require operator reconciliation.
                job["identity_state"] = "UNVERIFIED"
                job["last_error"] = "IDENTITY_UNVERIFIED_MANUAL_RECONCILE"
                self._append_ledger("RECOVERY_BLOCKED_IDENTITY_UNVERIFIED", jid,
                                    pid=pid)
                actions.append(f"{jid}:IDENTITY_UNVERIFIED_BLOCKED")
                continue
            run_dir = Path(job["run_dir"]) if job.get("run_dir") else None
            astate = artifact_state(run_dir) if run_dir else "MISSING"
            self._append_ledger("CLAIM_LOST", jid, reason=reason,
                                artifact_state=astate, pid=pid,
                                pid_start_ticks=job.get("pid_start_ticks"))
            job["pid"] = None
            job["pid_start_ticks"] = None
            job["gpu"] = None
            job["claim_instance"] = None
            job["heartbeat_utc"] = None
            job["lease_expires_utc"] = None
            job["ended_utc"] = utcnow()
            if astate in ("EVAL_COMPLETE", "METRICS_OK_NO_PREDS"):
                job["state"] = "SUCCEEDED" if astate == "EVAL_COMPLETE" \
                    else "EVAL_PENDING"
                self._append_ledger(
                    "RECOVERED_TERMINAL_ARTIFACT", jid, artifact_state=astate)
            elif astate == "CKPT_ONLY" and job.get("eval_command"):
                job["state"] = "EVAL_PENDING"
                self._append_ledger("RECOVERED_EVAL_PENDING", jid)
            elif job["state"] == "EVAL_RUNNING" or \
                    job.get("last_attempt_mode") == "eval":
                # Lost evaluation process: preserve ckpt/predictions and
                # retry ONLY evaluation, never retraining.
                if int(job.get("eval_attempt", 0)) >= int(job["max_attempts"]):
                    job["state"] = "FAILED_EVAL"
                else:
                    job["state"] = "EVAL_PENDING"
                job["last_error"] = f"{reason}; evaluation recovery; artifact={astate}"
                self._append_ledger("EVAL_RECOVERED", jid, reason=reason,
                                    state=job["state"])
            else:
                # Preserve partial/corrupt evidence before any retry.
                if run_dir and run_dir.exists() and any(run_dir.iterdir()):
                    stamp = _dt.datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
                    dest = run_dir.with_name(f"{run_dir.name}.interrupted-{stamp}")
                    try:
                        run_dir.rename(dest)
                        self._append_ledger("PARTIAL_PRESERVED", jid,
                                            moved_to=str(dest))
                    except OSError as exc:  # pragma: no cover
                        self._append_ledger("PRESERVE_FAILED", jid, error=str(exc))
                job["attempt"] = int(job.get("attempt", 0)) + 1
                job["recovery_count"] = int(job.get("recovery_count", 0)) + 1
                if reason == "PID_IDENTITY_MISMATCH":
                    # A reused pid / wrong start tick is an identity anomaly;
                    # do not blindly relaunch under a false claim.  Require
                    # explicit operator reconciliation.
                    job["state"] = "FAILED"
                    job["last_error"] = (
                        "PROCESS_IDENTITY_MISMATCH: manual verification required; "
                        f"artifact={astate}")
                    self._append_ledger("JOB_FAILED", jid,
                                        reason=job["last_error"])
                elif job["recovery_count"] >= int(job.get("max_recoveries", 5)):
                    job["state"] = "FAILED"
                    job["last_error"] = f"{reason}; recovery budget exhausted; artifact={astate}"
                    self._append_ledger("JOB_FAILED", jid, reason=job["last_error"])
                else:
                    job["state"] = "PENDING"
                    job["last_error"] = f"{reason}; requeued (artifact={astate})"
                    self._append_ledger("REQUEUED", jid, reason=reason,
                                        attempt=job["attempt"])
            actions.append(f"{jid}:{reason}:{job['state']}")
        return actions

    def heartbeat(self, job_id: str, instance_id: str) -> bool:
        with self._lock():
            st = self._read_state_locked()
            job = st["jobs"].get(job_id)
            if not job or job.get("claim_instance") != instance_id:
                return False
            job["heartbeat_utc"] = utcnow()
            exp = _dt.datetime.now(UTC) + _dt.timedelta(seconds=self.cfg.lease_sec)
            job["lease_expires_utc"] = exp.isoformat(timespec="seconds")
            self._write_state_locked(st)
        return True

    # ---------------- scheduling ---------------------------------------------
    def _deps_ready_locked(self, job: dict, st: dict) -> bool:
        for dep in job.get("depends_on") or []:
            d = st["jobs"].get(dep)
            if not d or d["state"] not in ("SUCCEEDED", "EVAL_COMPLETE"):
                return False
        return True

    def _gpu_in_use_locked(self, st: dict, gpu: int) -> bool:
        for j in st["jobs"].values():
            if j["state"] in ("RUNNING", "EVAL_RUNNING") and j.get("gpu") == str(gpu):
                ident = process_identity(j["pid"]) if j.get("pid") else None
                if ident is not None and _pid_matches(
                        ident, j["pid"], j.get("pid_start_ticks")):
                    return True
        return False

    def _choose_ready_locked(self, st: dict, gpu_available: bool = True,
                             served_this_pass: set[str] | None = None) -> dict | None:
        """Fair round-robin across workstreams.

        Each workstream's best candidate is its lowest (priority, seq).
        Workstreams are selected round-robin via a persistent cursor stored
        in state['fair_cursor'].  When no GPU is currently reservable,
        CPU-only jobs remain eligible so they do not suffer head-of-line
        blocking behind GPU work.
        """
        ready: dict[str, list[dict]] = {}
        for job in st["jobs"].values():
            if job["state"] == "EVAL_PENDING":
                if not job.get("eval_command"):
                    continue
            elif job["state"] != "PENDING":
                continue
            if job.get("requires_gpu", True) and not gpu_available:
                continue
            if not self._deps_ready_locked(job, st):
                continue
            ready.setdefault(job["workstream"], []).append(job)
        if not ready:
            return None
        for ws in ready:
            ready[ws].sort(key=lambda j: (j["priority"], j["seq"]))
        names = sorted(ready)
        if served_this_pass:
            unserved = [n for n in names if n not in served_this_pass]
            if unserved:
                names = unserved
        last = st.get("last_served_ws")
        candidates = names if last not in names else \
            names[(names.index(last) + 1) % len(names):] + \
            names[:(names.index(last) + 1) % len(names)]
        chosen_ws = candidates[0]
        job = ready[chosen_ws][0]
        # persist last-served so the next launch starts from the following ws
        st["last_served_ws"] = chosen_ws
        return job

    def _claim_gpu_locked(self, st: dict) -> int | None:
        for gpu in self.cfg.allowed_gpus:
            if gpu in self.cfg.forbidden_gpus or gpu == 0:
                continue
            if self._gpu_in_use_locked(st, gpu):
                continue
            free = gpu_free_mib(gpu)
            if free is None or free < self.cfg.min_free_mib:
                continue
            return gpu
        return None

    def _mark_running_locked(self, st: dict, job: dict, gpu: int | None,
                             proc: subprocess.Popen, eval_mode: bool = False) -> None:
        ident = None
        for _ in range(20):
            ident = process_identity(proc.pid)
            if ident and ident.get("start_ticks") is not None:
                break
            time.sleep(0.01)
        ident = ident or {}
        job["state"] = "EVAL_RUNNING" if eval_mode else "RUNNING"
        job["last_attempt_mode"] = "eval" if eval_mode else "train"
        if eval_mode:
            job["eval_attempt"] = int(job.get("eval_attempt", 0)) + 1
        job["attempt"] = int(job.get("attempt", 0)) + 1
        job["gpu"] = str(gpu) if gpu is not None else None
        job["pid"] = proc.pid
        job["pid_start_ticks"] = ident.get("start_ticks")
        if job["pid_start_ticks"] is None:
            # Never guess identity: a missing start tick means the claim
            # cannot be safely recovered by pid later.  Record explicitly.
            job["identity_state"] = "UNVERIFIED"
        else:
            job["identity_state"] = "VERIFIED"
        job["claim_instance"] = self.instance_id
        job["started_utc"] = job["started_utc"] or utcnow()
        job["heartbeat_utc"] = utcnow()
        job["lease_expires_utc"] = (
            _dt.datetime.now(UTC) + _dt.timedelta(seconds=self.cfg.lease_sec)
        ).isoformat(timespec="seconds")
        job["ended_utc"] = None
        job["updated_utc"] = utcnow()

    def _spawn(self, job: dict, gpu: int | None,
               command: list[str] | None = None,
               eval_mode: bool = False,
               requires_gpu: bool = True) -> subprocess.Popen:
        env = os.environ.copy()
        # GPU jobs: expose exactly the reserved physical id.  The child then
        # sees it as cuda:0; runner assertions compare the PHYSICAL id passed
        # via SPARTINA_PHYSICAL_GPU (CUDA_VISIBLE_DEVICES itself is that id).
        # CPU jobs: hide all devices for deterministic CPU execution.
        env["CUDA_VISIBLE_DEVICES"] = str(gpu) if gpu is not None else ""
        if gpu is not None:
            env["SPARTINA_PHYSICAL_GPU"] = str(gpu)
        env["SPARTINA_SCHEDULER_INSTANCE"] = self.instance_id
        env["SPARTINA_JOB_ID"] = job["job_id"]
        env["PYTHONPATH"] = str(self.cfg.pythonpath) + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env.update(job.get("env") or {})
        env.update(self.cfg.env_extra)
        argv = list(command if command is not None else job["command"])
        log_dir = self.root / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        suffix = ".eval" if eval_mode else ""
        log_path = log_dir / f"{job['job_id'].replace('/', '_')}{suffix}.attempt{job['attempt']}.log"
        exit_path = log_dir / f"{job['job_id'].replace('/', '_')}{suffix}.attempt{job['attempt']}.exit.json"
        job["exit_record"] = str(exit_path)
        wrapped = [sys.executable, "-m",
                   "spartina.orchestration.child_wrapper",
                   str(exit_path), *argv]
        fh = open(log_path, "ab")
        fh.write(f"\n===== {utcnow()} gpu={gpu} instance={self.instance_id} "
                 f"argv={argv} =====\n".encode())
        fh.flush()
        proc = subprocess.Popen(wrapped, cwd=job.get("cwd") or str(self.cfg.repo),
                                env=env, stdout=fh, stderr=subprocess.STDOUT,
                                start_new_session=True)
        fh.close()  # child inherited the fd
        self._append_ledger("SPAWNED", job["job_id"], gpu=gpu, pid=proc.pid,
                            argv=argv, log=str(log_path), eval_mode=eval_mode,
                            exit_record=str(exit_path))
        return proc

    @staticmethod
    def _read_exit_record(job: dict) -> dict | None:
        path = job.get("exit_record")
        if not path:
            return None
        try:
            return json.loads(Path(path).read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def poll_once(self) -> dict:
        """One scheduling pass: recover, reap, heartbeat, launch."""
        launched, finished, recovered = [], [], []
        # Track live children launched by THIS scheduler instance.
        with self._lock():
            st = self._read_state_locked()
            recovered = self._recover_locked(st)
            running = [j for j in st["jobs"].values()
                       if j["state"] in ("RUNNING", "EVAL_RUNNING")
                       and j.get("claim_instance") == self.instance_id]
            # Reap children of this instance via poll(); we cannot waitpid
            # non-children.  Identity check guards against pid reuse.
            for job in running:
                pid = job.get("pid")
                proc_handle = self._children.get(pid) if pid else None
                if proc_handle is not None:
                    rc = proc_handle.poll()   # also reaps zombies via waitpid
                    if rc is None:
                        job["heartbeat_utc"] = utcnow()
                        continue
                    self._children.pop(pid, None)
                    # exited; fall through to artifact classification
                else:
                    ident = process_identity(pid)
                    if ident is not None and _pid_matches(
                            ident, pid, job.get("pid_start_ticks")):
                        job["heartbeat_utc"] = utcnow()
                        continue
                # child exited; artifact state + exit evidence is in log;
                # classify from artifacts (authoritative).
                run_dir = Path(job["run_dir"]) if job.get("run_dir") else None
                astate = artifact_state(run_dir) if run_dir else "MISSING"
                was_eval = (job["state"] == "EVAL_RUNNING"
                            or job.get("last_attempt_mode") == "eval")
                exit_rec = self._read_exit_record(job)
                exit_code = (exit_rec or {}).get("exit_code")
                job["last_exit_code"] = exit_code
                job["pid"] = None
                job["pid_start_ticks"] = None
                job["gpu"] = None
                job["ended_utc"] = utcnow()
                if astate == "EVAL_COMPLETE":
                    job["state"] = "SUCCEEDED"
                    self._append_ledger("JOB_SUCCEEDED", job["job_id"],
                                        artifact_state=astate,
                                        exit_code=exit_code)
                elif astate == "METRICS_OK_NO_PREDS":
                    # metrics.json status OK is the analysis-ready terminal
                    # state even when a run exports no positive-item tifs.
                    job["state"] = "SUCCEEDED"
                    self._append_ledger("JOB_SUCCEEDED", job["job_id"],
                                        artifact_state=astate,
                                        exit_code=exit_code)
                elif exit_code == 0:
                    # CPU/analysis job without a run_dir: zero exit is the
                    # success contract.  For training jobs with a run_dir
                    # a missing metrics file is still NOT success.
                    if run_dir is None:
                        job["state"] = "SUCCEEDED"
                        self._append_ledger("JOB_SUCCEEDED", job["job_id"],
                                            artifact_state=astate,
                                            exit_code=0)
                    else:
                        job["state"] = "FAILED"
                        job["last_error"] = ("exit 0 but no metrics.json; "
                                             f"artifact={astate}")
                        self._append_ledger("JOB_FAILED", job["job_id"],
                                            artifact_state=astate,
                                            exit_code=0)
                elif astate == "CKPT_ONLY" and job.get("eval_command"):
                    job["state"] = "EVAL_PENDING"
                    self._append_ledger("EVAL_PENDING", job["job_id"],
                                        artifact_state=astate)
                elif was_eval:
                    # Evaluation failed but the checkpoint (and possibly the
                    # training predictions) must be preserved.  NEVER move a
                    # ckpt-bearing dir or retrain automatically on eval error.
                    if int(job.get("eval_attempt", 0)) >= int(job["max_attempts"]):
                        job["state"] = "FAILED_EVAL"
                        job["last_error"] = f"evaluation failed; artifact={astate}"
                    else:
                        job["state"] = "EVAL_PENDING"
                        job["last_error"] = f"evaluation retry; artifact={astate}"
                    self._append_ledger("EVAL_FAILED", job["job_id"],
                                        artifact_state=astate,
                                        state=job["state"],
                                        exit_code=exit_code)
                else:
                    job["attempt"] = int(job.get("attempt", 0))
                    if job["attempt"] >= int(job["max_attempts"]):
                        job["state"] = "FAILED"
                        job["last_error"] = f"child exited; artifact={astate}"
                        self._append_ledger("JOB_FAILED", job["job_id"],
                                            artifact_state=astate)
                    else:
                        if run_dir and run_dir.exists() and any(run_dir.iterdir()):
                            stamp = _dt.datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
                            dest = run_dir.with_name(
                                f"{run_dir.name}.interrupted-{stamp}")
                            try:
                                run_dir.rename(dest)
                                self._append_ledger(
                                    "PARTIAL_PRESERVED", job["job_id"],
                                    moved_to=str(dest))
                            except OSError as exc:
                                self._append_ledger("PRESERVE_FAILED",
                                                    job["job_id"], error=str(exc))
                        job["state"] = "PENDING"
                        job["last_error"] = f"retry after exit; artifact={astate}"
                        self._append_ledger("REQUEUED", job["job_id"],
                                            artifact_state=astate)
                finished.append(job["job_id"])

            # Launch while capacity allows.  GPU and CPU jobs have separate
            # concurrency budgets (CPU jobs still count toward max_concurrent
            # only if configured; they never consume a GPU lease).
            active = [j for j in st["jobs"].values()
                      if j["state"] in ("RUNNING", "EVAL_RUNNING")
                      and j.get("pid") is not None]
            n_gpu_active = sum(1 for j in active if j.get("gpu") is not None)
            served_this_pass: set[str] = set()
            while len(active) < self.cfg.max_concurrent + 2:
                gpu = self._claim_gpu_locked(st) if n_gpu_active < self.cfg.max_concurrent else None
                job = self._choose_ready_locked(st, gpu_available=gpu is not None,
                                                served_this_pass=served_this_pass)
                if job is None:
                    break
                needs_gpu = job.get("requires_gpu", True)
                if needs_gpu and gpu is None:
                    break
                if not needs_gpu:
                    gpu = None
                if not self.cfg.spawn:
                    job["priority"] = 10 ** 9 + job["seq"]
                    self._append_ledger("WOULD_LAUNCH", job["job_id"],
                                        gpu=gpu, requires_gpu=needs_gpu)
                    continue
                command = job["command"]
                eval_mode = False
                if job["state"] == "EVAL_PENDING" or (
                        job.get("run_dir") and
                        artifact_state(Path(job["run_dir"])) == "CKPT_ONLY"
                        and job.get("eval_command")):
                    command = job["eval_command"]
                    eval_mode = True
                try:
                    proc = self._spawn(job, gpu if gpu is not None else -1,
                                       command, eval_mode=eval_mode,
                                       requires_gpu=needs_gpu)
                except OSError as exc:
                    job["state"] = "FAILED"
                    job["last_error"] = f"spawn failed: {exc}"
                    self._append_ledger("SPAWN_FAILED", job["job_id"],
                                        error=str(exc))
                    continue
                self._mark_running_locked(st, job, gpu, proc,
                                          eval_mode=eval_mode)
                served_this_pass.add(job["workstream"])
                # key by the recorded job pid (same Popen pid)
                self._children[job["pid"]] = proc
                if not needs_gpu:
                    # CPU jobs record gpu=None and do not hold a GPU lease;
                    # they still appear in `active` for child reaping.
                    job["gpu"] = None
                else:
                    n_gpu_active += 1
                active.append(job)
                launched.append({"job_id": job["job_id"], "gpu": gpu,
                                 "pid": proc.pid})
            self._write_state_locked(st)
        return {"launched": launched, "finished": finished,
                "recovered": recovered, "ts_utc": utcnow()}

    def run_forever(self, once: bool = False,
                    stop_event: Callable[[], bool] | None = None) -> None:
        self.acquire_scheduler_lock()
        self._append_ledger("SCHEDULER_STARTED", None,
                            instance_id=self.instance_id,
                            allowed_gpus=list(self.cfg.allowed_gpus),
                            max_concurrent=self.cfg.max_concurrent,
                            min_free_mib=self.cfg.min_free_mib)
        try:
            while True:
                try:
                    self.poll_once()
                except Exception as exc:  # never let one pass kill the daemon
                    self._append_ledger("POLL_ERROR", None, error=repr(exc))
                if once:
                    break
                if stop_event and stop_event():
                    break
                time.sleep(self.cfg.poll_sec)
        finally:
            self._append_ledger("SCHEDULER_STOPPED", None,
                                instance_id=self.instance_id)
            self.release_scheduler_lock()

    # ---------------- operator actions --------------------------------------
    def recover_now(self) -> list[str]:
        with self._lock():
            st = self._read_state_locked()
            actions = self._recover_locked(st)
            self._write_state_locked(st)
        return actions

    def mark_artifact_terminal(self, job_id: str) -> str:
        """Reconcile one job from its run_dir (used after manual evaluation).

        Active claims are never downgraded: a training run that has not yet
        written its checkpoint still owns its directory.
        """
        with self._lock():
            st = self._read_state_locked()
            job = st["jobs"][job_id]
            if job["state"] in ("RUNNING", "EVAL_RUNNING") and job.get("pid"):
                ident = process_identity(job["pid"])
                if ident is not None and _pid_matches(
                        ident, job["pid"], job.get("pid_start_ticks")):
                    self._append_ledger("RECONCILE_SKIPPED_ACTIVE", job_id,
                                        pid=job["pid"])
                    return "ACTIVE"
            astate = artifact_state(Path(job["run_dir"]))
            if astate == "EVAL_COMPLETE":
                job["state"] = "SUCCEEDED"
            elif astate == "METRICS_OK_NO_PREDS":
                job["state"] = "SUCCEEDED"  # metrics OK is sufficient for analysis
            elif astate == "CKPT_ONLY":
                job["state"] = "EVAL_PENDING"
            else:
                job["state"] = "PENDING"
            job["updated_utc"] = utcnow()
            self._append_ledger("RECONCILED", job_id, artifact_state=astate,
                                 state=job["state"])
            self._write_state_locked(st)
        return astate
