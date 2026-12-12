# PHASE IX BASELINE ACCEPTANCE

**Verified at:** 2026-12-12T21:06Z (environment date 2026-12-13)
**Repository:** `Yingda-Yu/Spartina-Earth`
**Branch:** `reboot/spartina-earth-m2-7-repair`
**Actual HEAD:** `517009b48eb3f5ab1a02c28bc5c100b716de152c`
**Remote:** HEAD equals `origin/reboot/spartina-earth-m2-7-repair`; 0 unpushed
commits at verification.
**PR #22:** `state=OPEN`, `mergedAt=null`, `headRefOid=517009b4…` — kept open,
not merged.

## 1. Phase VIII deliverable verification

The Phase VIII final acceptance audit (`PHASE_VIII_ACCEPTANCE_AUDIT.json`)
recorded **PASS 16/16**. Phase IX re-verified the presence and non-empty
status of the principal reports and data files, including:

- `PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md`
- `SCIENTIFIC_CLAIM_REGISTRY_V3.csv` — 67 unique claims, 8 columns, no
  PENDING status
- `SPARTINAFM_V8_ARCHITECTURE_DECISION.md` — FINAL
- `PHASE_IX_RESEARCH_ROADMAP.md`
- confirmatory results/ledger/addendum/timeline
- scaling, SAR, native-resolution, geographic, temporal, modality,
  GOLD/cohort, scheduler and R4 forensic artifacts.

This is **engineering/stage closure only**. It is not ecological validation
and does not convert SILVER reference-product agreement into species truth.

## 2. Resource and scheduler baseline

- Unified queue: 31/31 jobs `SUCCEEDED`, no running/pending recovery jobs at
  the Phase IX baseline. The Phase VIII daemon was stopped after the queue
  drained; Phase IX work must verify liveness before relying on it and
  restart a single detached daemon if new GPU jobs are enqueued.
- GPU policy carried forward: physical GPU 0 prohibited; only GPUs 1–3;
  ≥4096 MiB free at launch; ≤3 concurrent GPU runs; one run per GPU; foreign
  workloads never touched.
- At baseline: GPU 1 ~24.1 GiB free; GPUs 2/3 ~4.7 GiB free each (above the
  4096 MiB gate but subject to re-check immediately before launch).

## 3. Limitations explicitly carried forward (not repaired by wording)

| Item | Baseline status for Phase IX |
|---|---|
| GOLD | **0**; 15 annotation packages prepared, no genuine reviewer/adjudication chain |
| V7 mean superiority | **NOT established**; B−E at k100 n=10 +0.0199, p=1.0 |
| Scaling law | **NOT established**; B means non-monotonic across k |
| Native-resolution fusion | **underperformed** 30 m V7B (−0.0784 IoU, 0/5); do not repeat without a new falsifiable hypothesis |
| Missing SAR | **catastrophic for V7-B**: 0.1830→0.0017; dropout/flags did not solve it |
| Geographic transfer | **weak**: fold mean ~0.068 vs confirmed 0.0819; B−E inconsistent; southern failure mechanisms unproven |
| Confirmatory exposure | **UNKNOWN_BOUNDED**; attempt 2 computed pooled metrics before crash; raw transcripts missing; F7 literal trigger; F5 grid assertion gap. Historical results unchanged |
| R4 attempt-1 recovery | ckpt/predictions were produced before scoring crash but do not survive in the work tree; global deletion-vs-movement/off-search verdict **UNKNOWN_BOUNDED** |
| Successor confirmation cohort | v1 **BLOCKED** by historical train/test/lineage; v2 only **3 units/3 clusters**, all within v1; zero if zero-v1-overlap required; not a national cohort |
| Temporal dates | **recoverable** (2055/2055 products) but actual timestamps do NOT establish multi-observation ecological supervision |
| Temporal labels | no invented multi-year observations/labels; state must not be assumed constant across years |

## 4. Protected-data rules reasserted

- The consumed 26-unit cohort is **CONSUMED_CONFIRMATORY**: no rerun, no
  label read, no inference, no modification of historical results.
- The sealed 24-cell Reserve remains inaccessible.
- v1/v2 proposed cohort labels remain **unread**; no preliminary inference.
- Any new confirmation evaluation requires explicit Owner approval and a
  frozen protocol; Phase IX constructs designs/audits only.
- Historical failed attempts, negative results and quarantine dirs are
  preserved. No artifact deletion or overwrite.

## 5. Phase IX execution posture

Priority order follows the Owner directive: independent ecological evidence
and cohort feasibility first; bounded V8 routing and phenological/temporal
science second; geographic mechanism reuse of existing predictions; Atlas
and synthesis in parallel. DATA_BOUND work does not stop other workstreams.

Worktrees are shared by parallel agents: commits use explicit pathspecs,
`MASTER_EXECUTION_STATUS.md` is maintained by the orchestrator, and no
agent may stage/revert another agent's files.

**Verdict: BASELINE_ACCEPTED_FOR_PHASE_IX_EXECUTION**, with the above
scientific limitations active.
