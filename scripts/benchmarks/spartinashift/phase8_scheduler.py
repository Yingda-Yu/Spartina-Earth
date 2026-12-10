#!/usr/bin/env python3
"""Phase VIII unified scheduler adapter.

Builds the persistent queue from the THREE authoritative run matrices
(scaling / native-resolution / geographic generalization), reconciles it
against on-disk artifacts, and runs the lease-based scheduler daemon.

Usage (from repo root, PYTHONPATH=src):
  python phase8_scheduler.py enqueue [--include-complete]
  python phase8_scheduler.py status [--json]
  python phase8_scheduler.py recover
  python phase8_scheduler.py daemon [--once] [--max-hours 12]
  python phase8_scheduler.py reconcile <job_id>

Safety: GPU 0 prohibited; physical GPUs 1-3 only; <4096 MiB free at launch;
<=3 GPU runs; foreign jobs never touched; protected cohorts are enforced
inside each underlying runner (ledger gates), not bypassed here.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts/benchmarks/spartinashift"
sys.path.insert(0, str(REPO / "src"))

from spartina.orchestration.scheduler import (  # noqa: E402
    Scheduler, SchedulerConfig, artifact_state, utcnow)

QUEUE_ROOT = REPO / "work/experiments_phase3/phase8_queue"
PY = "/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11"


def load_runner(name: str):
    path = SCRIPTS / f"run_phase8_{name}.py"
    spec = importlib.util.spec_from_file_location(f"_phase8_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


def base_command(runner: str, stage: str, run_id: str | None = None,
                 extra: list[str] | None = None) -> list[str]:
    argv = [PY, str(SCRIPTS / f"run_phase8_{runner}.py"), "--stage", stage]
    if run_id:
        argv += ["--run-id", run_id]
    if extra:
        argv += extra
    return argv


def build_jobs(include_complete: bool = False) -> list[dict]:
    jobs: list[dict] = []
    scaling = load_runner("v7_scaling")
    native = load_runner("native_resolution")
    geo = load_runner("geographic_generalization")

    # ---- scaling: only genuinely new matrix runs (k100 reused Phase VII
    # runs are collected by the analysis stage, never enqueued here).
    for s in scaling.build_matrix():
        rid = s["run_id"]
        rd = scaling.EXP / rid
        astate = artifact_state(rd)
        if not include_complete and astate in ("EVAL_COMPLETE",
                                               "METRICS_OK_NO_PREDS"):
            continue
        jobs.append({
            "job_id": f"scaling:{rid}", "workstream": "scaling",
            "priority": {"tier_k50": 10, "k100_extra_seed": 20,
                         "tier_k150": 30, "tier_k200": 40,
                         "variance_decomposition": 90}.get(s["kind"], 50),
            "command": base_command("v7_scaling", "run-one", rid),
            "run_dir": rd, "max_attempts": 2,
        })

    # ---- native resolution (R2/R3/R4)
    for s in native.build_matrix():
        rid = s["run_id"]
        rd = native.EXP / rid
        astate = artifact_state(rd)
        if not include_complete and astate in ("EVAL_COMPLETE",
                                               "METRICS_OK_NO_PREDS"):
            continue
        jobs.append({
            "job_id": f"native:{rid}", "workstream": "native",
            "priority": {"R3_native4ch_a4": 10, "R4_native6ch_a4": 20,
                         "R2_native4ch_a1": 30}.get(s["arm"], 50),
            "command": base_command("native_resolution", "run-one", rid),
            "run_dir": rd, "max_attempts": 2,
        })

    # ---- geographic generalization
    # Few-shot runs depend on N2S/S2N seed-42 base checkpoints which are in
    # the authoritative matrix; ensure they are enqueued even if a previous
    # build filtered them out as complete.
    geo_specs = list(geo.build_matrix())
    for direction in ("N2S", "S2N"):
        for arm in ("B", "E"):
            base_rid = f"GEO_{direction}_V7{arm}_s42"
            if not any(s["run_id"] == base_rid for s in geo_specs):
                geo_specs.append({"run_id": base_rid, "kind": "train",
                                  "fold": direction, "arm": arm, "seed": 42})
    for s in geo_specs:
        rid = s["run_id"]
        rd = geo.EXP / rid
        astate = artifact_state(rd)
        is_fs = s["kind"] == "fine_tune"
        # Materialize dependency base jobs even if complete on disk, so the
        # dependency reference resolves; enqueue() keeps them as PENDING and
        # reconcile below marks them terminal without relaunching.
        if not include_complete and not is_fs and astate in (
                "EVAL_COMPLETE", "METRICS_OK_NO_PREDS"):
            if rid not in ("GEO_N2S_V7B_s42", "GEO_N2S_V7E_s42",
                           "GEO_S2N_V7B_s42", "GEO_S2N_V7E_s42"):
                continue
        # few-shot depends on its seed-42 base fold run
        deps = []
        if s["kind"] == "fine_tune":
            base = f"GEO_{s['fold']}_V7{s['arm']}_s42"
            deps.append(f"geo:{base}")
        jobs.append({
            "job_id": f"geo:{rid}", "workstream": "geo",
            "priority": {"train": 10 if s["fold"].startswith("LOPO") else 20,
                         "fine_tune": 50}.get(s["kind"], 40),
            "command": base_command("geographic_generalization", "run-one",
                                    rid),
            "eval_command": base_command("geographic_generalization",
                                         "eval-only", rid),
            "run_dir": rd, "max_attempts": 2,
            "depends_on": deps,
        })
    return jobs


def make_scheduler() -> Scheduler:
    cfg = SchedulerConfig(
        root=QUEUE_ROOT,
        allowed_gpus=(1, 2, 3), forbidden_gpus=(0,),
        min_free_mib=4096, max_concurrent=3,
        heartbeat_sec=60, lease_sec=900, poll_sec=15,
        repo=REPO, pythonpath=REPO / "src", python=PY,
    )
    return Scheduler(cfg)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["enqueue", "status", "recover",
                                        "daemon", "reconcile", "build-plan"])
    ap.add_argument("job_id", nargs="?")
    ap.add_argument("--include-complete", action="store_true")
    ap.add_argument("--retry-failed", action="store_true",
                    help="requeue FAILED/FAILED_EVAL jobs (never SUCCEEDED)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--max-hours", type=float, default=12.0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    sch = make_scheduler()
    if args.command == "enqueue":
        jobs = build_jobs(args.include_complete)
        added = sch.enqueue(jobs, replace=args.retry_failed)
        print(json.dumps({"candidates": len(jobs), "added_or_reset": len(added),
                          "added": added[:20]}, indent=1))
    elif args.command == "build-plan":
        jobs = build_jobs(args.include_complete)
        from collections import Counter
        print(json.dumps({"n": len(jobs),
                          "by_ws": dict(Counter(j["workstream"] for j in jobs)),
                          "jobs": [{"id": j["job_id"],
                                     "artifact": artifact_state(Path(j["run_dir"]))
                                     if j.get("run_dir") else None}
                                    for j in jobs]}, indent=1))
    elif args.command == "status":
        snap = sch.snapshot()
        if args.json:
            print(json.dumps(snap, indent=1))
        else:
            print(json.dumps({k: snap[k] for k in ("updated_utc", "counts",
                                                    "n_jobs")}, indent=1))
            for j in snap["jobs"]:
                if j["state"] not in ("SUCCEEDED",):
                    print(f"{j['state']:12s} {j['job_id']} "
                          f"gpu={j.get('gpu')} attempt={j.get('attempt')} "
                          f"err={j.get('last_error')}")
    elif args.command == "recover":
        print(json.dumps({"actions": sch.recover_now()}, indent=1))
    elif args.command == "reconcile":
        assert args.job_id
        print(sch.mark_artifact_terminal(args.job_id))
    elif args.command == "daemon":
        t0 = time.time()

        def stop() -> bool:
            return (time.time() - t0) > args.max_hours * 3600

        sch.run_forever(once=args.once, stop_event=stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
