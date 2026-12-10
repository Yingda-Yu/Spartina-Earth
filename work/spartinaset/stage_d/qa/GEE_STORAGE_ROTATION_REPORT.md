# Stage D automated Drive storage rotation report

- generated: 2026-12-07T06:40:05.225450+00:00
- driver: export_spartinaset_stage_d_products.py (resumable, task-store adoption)
- final product states: {"SELECTED": 0, "SUBMITTED": 0, "RUNNING": 0, "LANDED": 813, "EXPORT_FAILED": 0}
- landed bytes: 10.45 GB
- Drive at report time: 14.17/15.00 GB
- rounds executed: 1

| round | ended_utc | landed | landed GB | new failures (class) |
|---|---|---|---|---|
| 1 | 2026-12-07T06:39:52 | 813 | 10.45 | {} |

## Safety rules honoured

- only Stage D transfer files in folder SpartinaSetStageD purged; each purge requires a verified local canonical copy (sha256 recompute in-campaign);
- never purged: unverified/in-flight files, other projects, v0.2 historical artifacts, trash;
- every deletion logged to DRIVE_CLEANUP_LEDGER.jsonl;
- quota errors classified QUOTA_FAILURE, never as data quality;
