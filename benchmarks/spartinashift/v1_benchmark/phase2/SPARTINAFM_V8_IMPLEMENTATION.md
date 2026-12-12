# SPARTINAFM V8 IMPLEMENTATION — QUALITY-AWARE DUAL EXPERTS

Generated: 2026-12-12T22:29:59.498872+00:00
Status: bounded inference/evaluation only; **NO retraining**. Completed seeds: [42, 17, 2026, 7, 123].

## 1. Scope and architecture

V8 is a deterministic research gate around accepted experts, not a new trained unified model:

- **B / fusion**: V7B 6-channel C5, source-frozen validation threshold.
- **A / optical**: V7A 4-channel C5, source-frozen validation threshold.
- **T1 / comparator**: existing Phase VIII stochastic SAR-dropout checkpoint.
- **R3 / native optical**: accepted native 10 m predictions only, reprojected to the unchanged 30 m grid with the Phase VIII `average` rule and >=5/9 valid-subpixel requirement. No native fusion was run.

The primary domain is the same 36 positive-bearing fusion products on 16 exploratory holdout cells. The original full-SAR `eval_mask` is frozen for all synthetic conditions; pixels are never dropped after degradation. A secondary `OPTICAL_VALID` domain covers actual EO holes.

**Region correction:** `P4.holdout_fusion_items()` copies the first S2 item's region to all fusion pairs (all old modality rows therefore say South_China_Sea). V8 rebuilds cell-region from the frozen S2 eval list. This changes metadata grouping only, not labels or counts.

## 2. Checkpoint reuse and normalization

Full per-seed SHA-256, byte size, threshold and source path are in `V8_CHECKPOINT_REUSE.csv` and `work/experiments_phase3/phase9_runs/V8_RUN_MANIFEST.json` (summaries force-added under `work/experiments_phase3/phase9_queue/summaries/`).

| seed | expert | source run | threshold | ckpt SHA-256 |
|---:|---|---|---:|---|
| 42 | B | `V7B_k100_s42` | 0.65 | `8bf07eb862badbff…` |
| 42 | A | `V7A_k100_s42` | 0.50 | `209be1ec59838784…` |
| 42 | T1 | `TMP_TM1_s42` | 0.40 | `50b5849d74b5103c…` |
| 42 | R3 | `R3_native4ch_a4_s42` | 0.30 | `5da113db5757bbaf…` |
| 17 | B | `V7B_k100_s17` | 0.30 | `aa57caafc4c49027…` |
| 17 | A | `V7A_k100_s17` | 0.35 | `c95751f2c385511a…` |
| 17 | T1 | `TMP_TM1_s17` | 0.60 | `d9326cc028982ad1…` |
| 17 | R3 | `R3_native4ch_a4_s17` | 0.30 | `b4481085c06f8554…` |
| 2026 | B | `V7B_k100_s2026` | 0.30 | `cb835360b7f9ff69…` |
| 2026 | A | `V7A_k100_s2026` | 0.40 | `66ee94217a065e15…` |
| 2026 | T1 | `TMP_TM1_s2026` | 0.45 | `ac96ced56d37c325…` |
| 2026 | R3 | `R3_native4ch_a4_s2026` | 0.30 | `33eb4427442875b2…` |
| 7 | B | `V7B_k100_s7` | 0.55 | `ee6f1398c7a5123b…` |
| 7 | A | `V7A_k100_s7` | 0.30 | `3bc61e6c3126d36e…` |
| 7 | T1 | `TMP_TM1_s7` | 0.60 | `4f7b3e77c3bd3016…` |
| 7 | R3 | `R3_native4ch_a4_s7` | 0.50 | `4c74346dbec48993…` |
| 123 | B | `V7B_k100_s123` | 0.30 | `923f3e7cc221fd0e…` |
| 123 | A | `V7A_k100_s123` | 0.30 | `8681393118f0104c…` |
| 123 | T1 | `TMP_TM1_s123` | 0.30 | `433083b1daf7f671…` |
| 123 | R3 | `R3_native4ch_a4_s123` | 0.30 | `8649c561d0b0143b…` |

Source V7/R3 runs did **not** persist band mean/std. V8 therefore rebuilds B/T1 statistics from each seed's exact original matched 245-item fusion training pool and A statistics from its S2-leg pool using `ds.compute_band_statistics`. Item count and positive/negative pixel counts are asserted against source `metrics.json`; the canonical stats SHA-256 is in each seed manifest. No holdout/val pixels enter normalization. R3 requires no recomputed stats because its accepted predictions are read directly.

## 3. Predeclared QA gate (not learned on eval)

For each pixel in the frozen evaluation domain:

1. optical QA invalid → **ABSTAIN**;
2. known registration FAIL (synthetic shift >=2 px here) → **A**;
3. otherwise SAR-valid → **B**; SAR missing/invalid → **A**.

A 1 px SAR shift is `WARN_1PX` and remains eligible for B; 2 px is `FAIL_2PX` and routes to A. No QA threshold, router threshold, fusion weight or model threshold was fitted on holdout regions. Tile SAR/optical fractions are reported but not optimized. `ABSTAIN_ALL` is a coverage/sensitivity control. Operational confusion counts treat abstained positives as FN; served-only counts and conditional IoU are separate columns.

## 4. Conditions: actual versus synthetic

| condition | status | intervention |
|---|---|---|
| FULL / NATURAL_SAR_VALIDITY | ACTUAL_EO | original observations and validity |
| SAR_MISSING | SYNTHETIC | both post-normalization SAR channels = 0 (=band mean); optical fixed |
| SAR_PARTIAL_25/50/75 | **SYNTHETIC_PARTIAL_SPATIAL_COVERAGE** | deterministic 8x8 px = 240 m blocks, item/cell hash, target reference-pixel coverage; optical fixed |
| SAR_REG_SHIFT_1/2PX | **SYNTHETIC_REGISTRATION** | SAR-only right shift, no wrap, zero fill; optical fixed |
| OPTICAL_BLOCK50 | **SYNTHETIC_OPTICAL_DEGRADATION** | deterministic 50% spatial optical blocks invalidated; SAR fixed |
| temporal strata | ACTUAL_METADATA_ONLY | recovered S1/S2 timestamps: <=2, 3–4, >=5 days; no fabricated offsets and no causal claim |

Actual SAR validity is additionally scored on the broader `OPTICAL_VALID` domain where that domain differs from the matched full-SAR mask. It is not relabelled as a synthetic partial-coverage experiment.

## 5. Execution, safety and preservation

- Queue root: `work/experiments_phase3/phase9_queue`; one flock-protected daemon via `phase9_scheduler.py daemon`; GPU 0 forbidden, physical 1–3 only, scheduler minimum 8192 MiB free (stricter than 4096), <=3 jobs, one job/GPU. Foreign processes are never signalled.
- s42 `--smoke` runs the full condition matrix and must pass mask geometry, SAR-only mutation, routing, grid, count-reconciliation and full-B accepted-confusion identity checks before other seeds enqueue.
- Existing complete seed outputs are skipped. Incomplete/failed dirs are renamed `*.interrupted-<UTC>` with FAILURE.json and preserved; nothing is deleted. No output from other agents is modified. A seed-level `flock` now prevents duplicate same-seed writers. Early engineering retries (timing/export errors and one manually stopped stale process before that lock existed) are disclosed by the four preserved s42 interrupted dirs; final accepted runs passed all source count identities.
- Hard gates: ledger `CONSUMED_CONFIRMATORY` with 26 units; Reserve IDs; proposed V1 25 and V2 IDs read from metadata only for exclusion; per-loader cell allow-list. No consumed-cohort, Reserve or proposed labels or inference products are accessed.
- Reproduce: `python scripts/benchmarks/spartinashift/run_phase9_v8_routing.py --stage unit-test`; then scheduler enqueue/daemon; `--stage collect` and `--stage report`.

## 6. Limitations

Exploratory SILVER reference agreement only; GOLD=0. Synthetic masks do not reproduce real Sentinel-1 outage mechanisms, seam artefacts or registration geometry. Pixel ECE remains background-dominated; positive/negative class-conditional terms are diagnostic, not calibration certification. R3 remains a 30 m-comparable evaluation against nearest-lifted 30 m labels: no 10 m species boundary or small patch claim. Five seeds at most reach the exact sign-test floor p=0.0625; one seed cannot support superiority.
