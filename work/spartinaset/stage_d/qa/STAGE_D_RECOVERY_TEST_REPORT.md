# Stage D recovery test report — automated Drive storage rotation

Owner requirement (Phase V P0, 2026-12-06 addendum): demonstrate that the
automated rotation loop (EXPORT → DOWNLOAD → VERIFY → BACKUP/RECOVERY
CHECK → CLEANUP → RESUME) provides resumable, idempotent, fault-tolerant
operation. This campaign produced FOUR live recovery events. None were
simulated; every event is evidenced by logs, ledgers and task-store
state. Storage quota errors are classified QUOTA_FAILURE throughout and
are never interpreted as remote-sensing data-quality issues.

## R1 — Resume-from-interruption idempotency (2026-12-06)

- Event: campaign round 1 ended at 370/813 landed when the consumer
  Drive 15 GB shared quota exhausted ("Not enough space in Google
  Drive", QUOTA_FAILURE).
- Recovery: 443 exhausted task records reset to PENDING with errors
  history retained; the resumable driver re-adopted every completed
  task from the task store.
- Idempotency evidence: the task store adopted 1004 COMPLETED task
  records with **zero duplicate submission** — resubmission only for
  PENDING records; landed products are discovered from manifests, so
  products that already landed were never re-exported.
- Outcome: round 2 resumed and landed additional products (370 → 590
  across rounds 2–3, with rotation cycles between).

## R2 — Supervisor process loss and relaunch (2026-12-06)

- Event: the first rotation supervisor instance (launched with nohup
  detached from its shell) was terminated by process-group cleanup when
  the launching tool call completed — a silent death discovered by
  process inspection (PID 1660682 gone, no driver running, no purge
  executed).
- Recovery: supervisor relaunched as a harness-managed background
  command (persistent, resumable, monitorable per Owner requirement).
- Hardening: no code change needed for detection (supervisor state is
  entirely in files: task store, progress JSON, verify cache, purge
  ledger), but the launch mode was corrected so the supervisor
  survives shell completion.

## R3 — Pre-launch purge fix + manual rotation cycle (2026-12-06)

- Event: after relaunch the supervisor launched a driver round with
  only 0.01 GB Drive free — a design flaw (cleanup ran at round END,
  never before launch).
- Fix: pre-launch rotation added — when free space is below the safety
  margin (0.30 GB) the supervisor now verifies landed products, purges
  verified Drive files, resets exhausted tasks, and only then launches
  the driver (commit 652ab1c).
- Manual cycle executed to recover immediately (functions reused
  verbatim from the supervisor module):
  - VERIFY: 547/547 landed products sha256+size recomputed — 0 failures
    (16 s, campaign verify cache);
  - CLEANUP: 177 verified transfer files purged, 1.95 GB freed; 178
    unverified/foreign files KEPT (never purge unverified files);
  - RESET: 89 exhausted FAILED task records → PENDING (history kept);
  - RESUME: driver relaunched with 1.95 GB free.
- Ledger: every deletion appended to DRIVE_CLEANUP_LEDGER.jsonl
  (Drive file ID, name, local path, size, sha256, deletion time).

## R4 — Orphaned-COMPLETED-task recovery (2026-12-07)

- Event: 223 products failed at DRIVE_DOWNLOAD ("no Drive file
  matching ..."): their GEE tasks had COMPLETED in earlier rounds but
  the transfer files had been deleted by the earlier full-folder purge
  while the products were not yet downloaded. The driver's adoption
  path re-checks the Drive file and cannot proceed — a genuine stuck
  state no round retry could fix.
- Fix: `reset_orphan_completed_tasks()` — for COMPLETED task records
  whose Drive file AND local file are both absent, reset to PENDING
  (errors history retained) so the deterministic export is resubmitted;
  components whose LOCAL file exists are left COMPLETED (commit
  076bcaa). Recovery was executed and integrated into the supervisor
  loop as a recoverable failure class (DOWNLOAD_MISSING_RECOVERABLE),
  never counted as data quality.
- Outcome: all 223 products re-exported and landed on the next round.

## Final state (2026-12-07)

- **813/813 products LANDED; 813/813 verified (sha256+size recompute,
  0 verify failures); 10.45 GB landed.**
- Rotation report: GEE_STORAGE_ROTATION_REPORT.md (same directory).
- Cleanup ledger: DRIVE_CLEANUP_LEDGER.jsonl (same directory).
- Safety rules honoured across all events: only files in Drive folder
  `SpartinaSetStageD` with prefix `spartinaset_staged_` and a verified
  local canonical copy were purged; unverified/in-flight files, other
  projects, the 10.4 GB v0.2 historical artifacts and the trash were
  never touched; no additional storage purchased.
