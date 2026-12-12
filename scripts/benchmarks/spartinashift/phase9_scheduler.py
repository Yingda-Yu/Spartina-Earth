#!/usr/bin/env python3
"""Phase IX unified-scheduler adapter for bounded V8 inference.

Queue root: work/experiments_phase3/phase9_queue.  One daemon/queue lock;
physical GPUs 1-3 only, GPU 0 forbidden, >=8192 MiB free (stricter than the
4096 MiB floor), <=3 concurrent jobs.  No training jobs are emitted.

  python phase9_scheduler.py enqueue                 # s42 smoke only
  python phase9_scheduler.py enqueue --all           # after smoke review
  setsid python phase9_scheduler.py daemon > ... 2>&1 < /dev/null &
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from spartina.orchestration.scheduler import Scheduler, SchedulerConfig  # noqa: E402

QUEUE_ROOT = REPO / "work/experiments_phase3/phase9_queue"
RUNNER = REPO / "scripts/benchmarks/spartinashift/run_phase9_v8_routing.py"
PY = "/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11"
SEEDS = (42, 17, 2026, 7, 123)


def make_scheduler() -> Scheduler:
    cfg = SchedulerConfig(
        root=QUEUE_ROOT, allowed_gpus=(1, 2, 3), forbidden_gpus=(0,),
        min_free_mib=8192, max_concurrent=3, heartbeat_sec=60,
        lease_sec=900, poll_sec=15, repo=REPO,
        pythonpath=REPO / "src", python=PY)
    return Scheduler(cfg)


def jobs(all_seeds: bool) -> list[dict]:
    seeds = SEEDS if all_seeds else (42,)
    out = []
    for seed in seeds:
        cmd = [PY, str(RUNNER), "--stage", "run-one", "--seed", str(seed),
               "--device", "cuda"]
        if seed == 42:
            cmd.append("--smoke")
        out.append({
            "job_id": f"v8:routing_s{seed}", "workstream": "v8_routing",
            "priority": 10 if seed == 42 else 20,
            "command": cmd,
            "run_dir": REPO / f"work/experiments_phase3/phase9_runs/V8_ROUTING_s{seed}",
            "max_attempts": 1, "max_recoveries": 2,
            "timeout_sec": 6 * 3600,
            "requires_gpu": True,
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["enqueue", "status", "daemon", "recover"])
    ap.add_argument("--all", action="store_true",
                    help="enqueue all five; otherwise only the s42 smoke")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--max-hours", type=float, default=12.0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    sch = make_scheduler()
    if args.command == "enqueue":
        added = sch.enqueue(jobs(args.all))
        print(json.dumps({"added_or_existing": added,
                          "scope": "all_five" if args.all else "s42_smoke_only"}, indent=1))
    elif args.command == "status":
        snap = sch.snapshot()
        if args.json:
            print(json.dumps(snap, indent=1))
        else:
            print(json.dumps({"counts": snap["counts"], "n_jobs": snap["n_jobs"]}, indent=1))
            for j in snap["jobs"]:
                if j["state"] != "SUCCEEDED":
                    print(j["state"], j["job_id"], "gpu=", j.get("gpu"),
                          "err=", j.get("last_error"))
    elif args.command == "recover":
        print(json.dumps({"actions": sch.recover_now()}, indent=1))
    else:
        t0 = time.time()

        def stop():
            return time.time() - t0 > args.max_hours * 3600

        sch.run_forever(once=args.once, stop_event=stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
