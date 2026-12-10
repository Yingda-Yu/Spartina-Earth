# R4 FAILURE AND RECOVERY AUDIT — native 10 m optical+SAR C5/A4

**Date:** 2026-12-10 · **Scope:** five R4 seeds {42,17,2026,7,123}, attempt 1
and attempt 2 kept strictly separate · **No further deletion performed.**

## 1. Bottom line

- **Attempt 1:** all five runs trained to ~epoch 39–40 and then crashed in
  the 30 m-comparable scoring step. The preserved evidence is the set of
  `R4_native6ch_a4_s*.attempt1_crashed_in_scoring.log` files. **No
  attempt-1 checkpoint, prediction GeoTIFF or complete run directory was
  recovered.** Within the accessible search scope this is recorded as
  **LOSS_CONFIRMED (access-limited)**; the exact removal mechanism/time is
  **UNKNOWN**. This report does **not** claim zero artifact loss.
- **Attempt 2:** all five seeds are **evaluation-complete and accepted for
  analysis**: `metrics.json status=OK`, 40 epochs recorded, 36 prediction
  GeoTIFFs each, loadable checkpoints with SHA-256 tabulated in
  `R4_ARTIFACT_AUDIT.json`. These are the numbers used in the native
  resolution report. No attempt-1 metric was copied into attempt 2.
- **s42 had an additional attempt-2 OOM** while foreign GPU memory grew;
  its final successful execution was tracked outside the unified queue's
  first daemon and completed at 14:33:56Z (wall 1085.1 s, IoU30 0.15953).
  Two empty/config-only s42 remnants were preserved as
  `R4_native6ch_a4_s42.interrupted-20261210T141121Z` and
  `...interrupted-20261210T141352Z`; neither contains a checkpoint.

## 2. Attempt identity and timeline

| seed | attempt-1 log mtime (UTC) | attempt-1 terminal error | attempt-2 metrics generated (UTC) |
|---|---|---|---|
| 42 | 2026-12-10 02:46:51 | `KeyError: 'P83_..._S2_2020_E+P83_..._S1_2020_E'` in `pilot_index()[product_id]` via `B.load_any_sample` during `score_holdout_30m` | 2026-12-10T14:33:56Z (later independent retry; see §1) |
| 17 | 03:01:05 | same fusion-id resolution failure | 2026-12-10T09:02:20Z |
| 2026 | 03:26:08 | same | 2026-12-10T09:30:16Z |
| 7 | 03:40:42 | same | 2026-12-10T10:45:18Z |
| 123 | 03:53:17 | same | 2026-12-10T10:58:24Z |

Exact per-seed timestamps, thresholds and hashes are authoritative in
`work/experiments_phase3/phase8_runs/R4_ARTIFACT_AUDIT.json`.
Attempt-1 start times and exit codes were not recorded in a persistent
scheduler state and are **UNKNOWN** beyond log mtimes and the training
history in the retained logs.

**Root cause of the scoring crash:** native R4 holdout items carry joined
`"<s2>+<s1>"` product ids. The 30 m fallback scorer passed that joined id to
the unpatched optical dispatcher `B.load_any_sample`, whose pilot index has
no joined keys. The fix routes fusion items through the **unpatched**
`P4.load_fusion_any(cell_id, s2_id, s1_id, ...)` while keeping native
training loaders patched. This changes no model, label, threshold or metric
semantics; it repairs item resolution. The same defect class motivates the
mandatory end-to-end smoke test below.

## 3. Search performed for attempt-1 artifacts

1. Every `R4_native6ch_a4_s42*` directory under `work/` (including
   `*.interrupted-*`): only the two empty/config-only remnants and the final
   attempt-2 directory exist.
2. Checkpoint files of matching size (~9.9 MB) with mtimes in the
   attempt-1 training window (02:00–04:30): only R2/GEO checkpoints, no R4.
3. Scheduler state / progress / quarantine records: no preserved attempt-1
   R4 directory mapping.
4. Runner source: contains **no `rmtree`, `unlink`, or rename/quarantine
   operation** for R4. Therefore the removal was not performed by the
   current `run_phase8_native_resolution.py` failure path; whether an
   external agent command moved then deleted the directory is **UNKNOWN**
   (shell history is not a reliable audit source and was not treated as
   evidence).

No claim of "zero artifact loss" is made. Scientific impact is limited
because all five seeds were legitimately retrained through the corrected
path; compute cost was duplicated, which the no-duplicate-training rule
exists to prevent but could not avoid once the originals were lost.

## 4. Attempt-2 acceptance checklist

For each seed the JSON audit records: ckpt existence, byte size and
SHA-256; `status=OK`; config generation time; metrics generation time;
epochs; frozen threshold; 30 m-comparable IoU; wall time; prediction count.
Summary:

| seed | epochs | thr | IoU30 frozen | prediction tifs | ckpt |
|---|---|---|---|---|---|
| 42 | 40 | 0.45 | 0.159532 | 36 | present, hashed |
| 17 | 40 | 0.30 | 0.037709 | 36 | present, hashed |
| 2026 | 40 | 0.30 | 0.092861 | 36 | present, hashed |
| 7 | 40 | 0.65 | 0.102769 | 36 | present, hashed |
| 123 | 40 | 0.35 | 0.130515 | 36 | present, hashed |

All values transcribed from `R4_ARTIFACT_AUDIT.json`.

## 5. Mandatory pre-matrix end-to-end smoke test

Before any future large experiment matrix, one small run must prove the
ENTIRE chain, not just training:

1. training for ≥2 epochs with a tiny cohort/limit (documented smoke config,
   quarantined as smoke, never counted as science);
2. checkpoint serialization + `torch.load(..., weights_only=True)` round
   trip and SHA-256 record;
3. prediction GeoTIFF export for ≥1 positive-bearing item;
4. **fusion pair-id resolution** through every scoring path used (native,
   30 m-comparable, transfer/eval-only), including `s2+s1` ids;
5. evaluation writes `metrics.json status=OK`, per-item rows and confusion
   counts; an intentional scoring-only failure must be recoverable from the
   checkpoint via `eval-only` WITHOUT retraining and WITHOUT moving the
   directory;
6. report/collect stage includes the smoke row in the expected arm table
   and does not duplicate per-seed lines;
7. scheduler kill/restart during training and during scoring: stale-claim
   recovery preserves partial artifacts and never relaunches a duplicate
   while the original pid is alive.

The unified scheduler's 11 recovery unit tests cover item 7 and the
state-machine parts of item 5; the dataset-specific items 1–6 remain a
manual/CI smoke gate to be executed before Phase IX matrices.

## 6. Policy changes adopted

- Failed runs are never deleted. Partial directories are preserved by
  rename to `*.interrupted-<utc>`; eval failures with a checkpoint are
  retried **eval-only**.
- Every run records config before training and metrics after evaluation;
  absence of metrics is never treated as "never trained" when a checkpoint
  exists.
- Attempt logs use explicit `.attemptN` identities in the unified queue;
  legacy `attempt1_crashed_in_scoring.log` names are preserved unchanged.
