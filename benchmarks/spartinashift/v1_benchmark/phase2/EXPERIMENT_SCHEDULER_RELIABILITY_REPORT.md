# EXPERIMENT SCHEDULER RELIABILITY REPORT — Phase VIII final consolidation

**Component:** `src/spartina/orchestration/` (stdlib-only persistent scheduler)
**Adapter:** `scripts/benchmarks/spartinashift/phase8_scheduler.py`
**Tests:** `tests/unit/test_experiment_scheduler.py` — **11/11 PASSED**
(`EXPERIMENT_RECOVERY_TEST_RESULTS.json`)
**Queue root:** `work/experiments_phase3/phase8_queue/`
(`QUEUE_STATE.json`, `LEDGER.jsonl`, `scheduler.lock`, `logs/`)
**Date:** 2026-12-10

## 1. Why this was built

The Phase VIII parallel agents each ran their own polling loop over the same
`phase8_runs/` root.  Observed failure modes were:

- **scheduler starvation / interruption**: when an agent session ended, its
  loop died and pending runs stayed pending with no process left to launch
  them (26 geo jobs and the last R4 seed were stranded this way);
- **stale GPU claims**: `PROGRESS.json` retained `running` entries after the
  owning process disappeared; other agents either waited on ghosts or
  duplicated launches;
- **duplicate/competitive polling**: several loops probed `nvidia-smi` and
  raced for the same free GPU; correctness depended on a flock around
  read-modify-write but not on a single queue owner;
- **ambiguous failure classification**: "failed" conflated empty-pool bugs,
  OOM kills, scheduler termination and evaluation crashes; training-complete
  runs with failed scoring were indistinguishable from never-started runs;
- **artifact deletion risk**: resumable runners refuse non-empty directories,
  so retry logic renamed or (in at least one historical path) removed partial
  dirs; the directive now forbids further deletion.

The replacement is ONE persistent queue with a single scheduler instance per
root, atomic state transitions and an append-only ledger.  Legacy per-agent
`PROGRESS.json` protocols remain untouched for historical provenance; new
recovery work is enqueued through the unified queue.

## 2. The twelve required properties — implementation and evidence

| # | Requirement | Implementation | Evidence |
|---|---|---|---|
| 1 | Persistent experiment queue | `QUEUE_STATE.json` atomically replaced under `queue.lock` (flock + fsync); survives daemon/agent restart | `test_persistent_queue_survives_restart...`; real queue 26 jobs persisted across two daemon restarts |
| 2 | Atomic physical GPU reservation | GPU id, pid and job state written in the SAME locked transition that marks RUNNING; `_gpu_in_use_locked` excludes live claims; launch gate re-checks `nvidia-smi` free MiB | `test_gpu_contention...`; real launches recorded `gpu=1/2/3` |
| 3 | Unique scheduler instance | `flock LOCK_EX|LOCK_NB` on `scheduler.lock`; second instance fails closed with holder identity | `test_duplicate_scheduler_launch_refused` |
| 4 | Process identity verification | `/proc/<pid>/stat` field 22 start tick stored at spawn; pid reuse → `PID_IDENTITY_MISMATCH`, fails closed for manual reconciliation (never kills) | `test_pid_identity_mismatch...` |
| 5 | Heartbeat + lease expiration | heartbeat UTC + lease deadline persisted; live matching child with stale heartbeat is flagged but NOT killed; dead/mismatched claims recovered | `_recover_locked`; ledger `CLAIM_LOST` |
| 6 | Safe stale-claim recovery | recover only when process provably dead or identity-mismatched; live processes are never displaced; partial dirs preserved by rename before retry | `test_stale_claim...`; real `R4_s42` recovery at 14:13:52Z |
| 7 | Fair queue ordering | persistent last-served-workstream cursor; round-robin across `scaling`/`native`/`geo`; priority only within a workstream; CPU jobs bypass GPU head-of-line blocking | `test_fair_round_robin...` |
| 8 | Persistent run-state transitions | `PENDING → RUNNING/EVAL_RUNNING → EVAL_PENDING/SUCCEEDED/FAILED/FAILED_EVAL`; every transition ledgered | `QUEUE_STATE.json`, `LEDGER.jsonl` |
| 9 | Checkpoint-aware recovery | artifact classifier: `EVAL_COMPLETE / METRICS_OK_NO_PREDS / METRICS_BAD / CKPT_ONLY / CONFIG_ONLY / PARTIAL / EMPTY / MISSING`. `CKPT_ONLY` + `eval_command` → `EVAL_PENDING`; evaluation failure NEVER moves a ckpt dir or retrains | `test_completed_training_failed_eval...`; code path `was_eval` |
| 10 | Automatic continuation after agent interruption | daemon is an independent `setsid` process; queue is file-owned, not conversation-owned; a new daemon instance recovers and continues | `test_agent_timeout...`, `test_scheduler_crash_new_instance_takes_over`; real restart 14:13:07Z |
| 11 | Explicit resource checks | allowed physical GPUs (1,2,3), GPU 0 hard-forbidden, `min_free_mib=4096` at launch, ≤3 GPU runs, one run per GPU, foreign jobs never signalled | config + `_claim_gpu_locked`; nvidia-smi probe per candidate |
| 12 | Append-only execution ledger | every enqueue/spawn/transition/recovery appended as fsync'd JSON line; never rewritten by the scheduler | `test_ledger_append_only...`; `LEDGER.jsonl` |

Additional operational detail: each attempt has a persisted
`<job>.attemptN.exit.json` written by `child_wrapper.py`, because a restarted
scheduler is not the child's parent and cannot recover its wait status.  Exit
code is used ONLY for jobs without a run directory; a training job with exit 0
but no `metrics.json` is still FAILED, never counted as evaluated.

## 3. Recovery test matrix (actual results)

11 tests, all PASSED in 0.94–1.71 s, temp roots, no physical GPU/dataset access
(free-memory probe monkeypatched deterministically):

| Failure scenario | Test | Result |
|---|---|---|
| Scheduler crash | `test_scheduler_crash_new_instance_takes_over` | PASS — lock released by process death; stale claim recovered; job succeeded under new instance |
| Duplicate scheduler launch | `test_duplicate_scheduler_launch_refused` | PASS — second instance raises `SchedulerAlreadyRunning` |
| Stale claim | `test_stale_claim_dead_process_requeues_and_preserves_partial` | PASS — `PROCESS_DEAD`, requeue, partial renamed and retained |
| Interrupted training | `test_interrupted_training_retried_and_succeeds` | PASS — attempt 1 failed; dir preserved; attempt 2 succeeded |
| Completed training, failed evaluation | `test_completed_training_failed_eval_goes_eval_pending` | PASS — `CKPT_ONLY` → `EVAL_PENDING`, no retrain |
| GPU contention | `test_gpu_contention_never_launches_over_threshold` | PASS — no launch below 4096 MiB; CPU work still proceeds |
| Agent timeout | `test_agent_timeout_detached_daemon_continues` | PASS — new object/daemon continues persisted queue |
| Process identity mismatch | `test_pid_identity_mismatch_not_treated_as_original` | PASS — fails closed for manual verification |
| Fairness | `test_fair_round_robin_across_workstreams` | PASS — α0,β0,α1,β1… no workstream monopolises |
| Persistence/reconcile | `test_persistent_queue_survives_restart...` | PASS |
| Ledger integrity | `test_ledger_append_only_across_transitions` | PASS |

## 4. Real-operation evidence and incidents (not smoothed over)

1. **14:11:21Z** — first daemon launched from a shell `&`.  It was terminated
   when the shell/session closed (the process was not detached).  This is
   exactly the "agent interruption" failure mode.  Its two geo children were
   reparented and kept running; the R4_s42 child died.
2. **14:13:07Z** — a `setsid`-detached daemon took over.  It correctly
   identified the two live geo children by pid+start-tick and did NOT
   duplicate them; it recovered the dead R4 claim and preserved its config as
   `R4_native6ch_a4_s42.interrupted-20261210T141352Z`.
3. **Budget-semantics bug found in production**: the first implementation
   counted a scheduler interruption against the same `max_attempts` budget as
   a genuine training failure, so R4_s42 was prematurely marked FAILED.  This
   was fixed by separating `recovery_count/max_recoveries` (infrastructure)
   from `attempt/max_attempts` (child failures); PID mismatches now fail
   closed immediately.  The job was explicitly requeued with
   `--retry-failed`; its preserved directories remain on disk.
4. **14:15Z onward** — detached daemon running with the corrected semantics;
   queue state is queryable via
   `python scripts/benchmarks/spartinashift/phase8_scheduler.py status`.

This incident is disclosed because it changed a job's recorded state; the
append-only ledger contains both the erroneous transition and the manual
retry.  No scientific metric was affected: R4_s42 had produced no checkpoint
or predictions in that attempt.

## 4.1 Production hardening incidents (same day, disclosed)

The first production pass exposed three additional defects that unit tests
had not covered; all were fixed and regression-tested (11/11 still PASS):

1. **Self-claim recovery race (could duplicate a just-finished job).**
   `_recover_locked` ran BEFORE the reaping loop and considered the current
   instance's own newly-exited children as lost claims.  Because a fast job
   could exit between spawn and the next poll, it could be requeued and
   launched a second time in the same pass.  Fixed by excluding
   `claim_instance == self.instance_id` from crash recovery; own children are
   reaped only after their exit record exists.  Regression coverage: fairness
   test now asserts exactly 8 log lines for 8 fast jobs.
2. **Start tick unavailable at spawn.**  Immediately after `Popen`,
   `/proc/<pid>/stat` could not yet be read, so `pid_start_ticks` was persisted
   as `None`.  A later restart then could not verify identity and treated a
   live child as dead, contributing to one duplicate Zhejiang launch
   (two training processes for `GEO_LOPO-Zhejiang_V7B_s17` across daemon
   restarts; both completed and produced consistent-order metrics, but this
   is exactly the duplicate-execution condition the scheduler must prevent).
   Fixed by retrying identity capture for up to 200 ms and marking unresolved
   claims `UNVERIFIED`; legacy/unverified claims without an exit record are
   now BLOCKED from automatic relaunch for manual reconciliation.  The
   append-only ledger preserves both launches and the manual actions.
3. **Dependency deadlock.**  Few-shot jobs depended on
   `geo:GEO_N2S/S2N_V7B/E_s42`, which exist in the authoritative matrix but
   were filtered out of the queue because their artifacts were already
   complete; a missing dependency id is never "succeeded", so all 24 FS jobs
   stayed PENDING.  The adapter now materialises the four base-job records
   and reconciles them from existing metrics without relaunching.

Also confirmed: `mark_artifact_terminal` must not downgrade an actively
running job (it now returns `ACTIVE` and skips).  No foreign workload was
signalled at any point; GPU 0 was never used by the scheduler.

## 5. Geo few-shot pipeline bug found during reconciliation

All 24 few-shot runs had failed in ~15 s with `empty training pool`.  Root
cause was NOT data absence: for fine-tuning, `train_units=[]` by design and the
real training pool is `adaptation_items` (the k selected held-out units), but
the guard checked `train_items`.  The guard now checks the effective pool.
One full end-to-end smoke (`GEO_FS-N2S_k1_V7B_s42`, k=1) then completed:

- 1 training item usable / 0 skipped; checkpoint + normalization stats saved;
- 206 transfer-eval items evaluated; fusion pair-id resolution worked;
- `metrics.json` status OK; frozen thr 0.60; transfer IoU 0.02075;
  holdout-sanity IoU 0.06438; wall 187.5 s.

The 24 original `train.log`-only failure dirs are preserved (renamed
`*.interrupted-*` by the scheduler before retry).

## 6. Current authoritative run accounting

See `PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md` and
`PHASE_VIII_RUN_RECONCILIATION.json` for the per-run planned/pending/running/
training-complete/eval-complete/accepted/failed/quarantined/DATA_BOUND
classification.  This report covers scheduler mechanics, not scientific
acceptance: **a metrics file is necessary but not sufficient for
"accepted"; final acceptance requires the independent artifact/metric checks
in the final audit.**

## 7. Operating commands

```bash
PY=/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11
export PYTHONPATH=src
$PY scripts/benchmarks/spartinashift/phase8_scheduler.py enqueue
$PY scripts/benchmarks/spartinashift/phase8_scheduler.py status
$PY scripts/benchmarks/spartinashift/phase8_scheduler.py recover
$PY scripts/benchmarks/spartinashift/phase8_scheduler.py enqueue --retry-failed
# detached daemon (survives the agent shell):
setsid $PY scripts/benchmarks/spartinashift/phase8_scheduler.py daemon \
  --max-hours 14 >> work/experiments_phase3/phase8_queue/daemon.out 2>&1 < /dev/null &
```

## 8. Limitations

- Heartbeat is updated by the scheduler pass, not by the training child
  itself; a live-but-wedged child is reported `HEARTBEAT_STALE_PROCESS_LIVE`
  but is never killed automatically.  Human investigation is required.
- Timeout enforcement (`timeout_sec`) is recorded but not yet acted upon;
  Phase VIII runs have their own internal epoch/patience bounds.
- The unified queue currently covers scaling/native/geo remaining work;
  completed temporal/SAR/atlas workflows were not migrated (no pending jobs).
- GPU memory probing uses `nvidia-smi` at launch only; a foreign process can
  grow after launch (as happened to R4_s42 attempt 2) and cause OOM.  Such
  OOMs are classified as child failures and retried with preserved artifacts.
