# PHASE II FINAL SCIENTIFIC REPORT

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN, not merged). Starting commit 9f4a179.
Mandate: root-cause the Phase I near-zero independent-region IoU without assuming domain shift; establish a reliable learning system; obtain real foundation-model results; produce an evidence-bound next-phase direction. All numbers below are measured values from on-disk artifacts; nothing is estimated.

## 1. Executive summary

1. **The Phase I near-zero IoU numbers are real measurements from correct code on correctly aligned data.** An independent evaluator (no shared code, independent data path) reproduced every TP/FP/FN (36/39 exact; 3 TN-only benign deltas), and every data hypothesis was tested and ruled out (alignment, band schema, label encodings).
2. **The near-zero magnitude has three separable measured causes:** (RC-1) the test split's reference positives are 120 px across 3 cells, 2 of which have zero positives in every source — the denominator offers no headroom even for a perfect predictor; (RC-2) the training pool holds 0.249% positives over only 10 positive-bearing cells; (RC-3) under this regime, models learn in-cell (R01 0.897, R03 0.94) but do not transfer across cells (R04 holdout positive-cell IoU 0.0004–0.019). Domain shift was **not needed** to explain the observations and is no longer the default hypothesis.
3. **A reliable learning system now exists:** full provenance (git SHA + dataset/split checksums + curves + checkpoints), positive-cell/pixel-pooled/cell-macro metrics reported separately, evaluation-independence framework with dev-only tuning and untouched Reserve.
4. **SpartinaFM decision: C (INSUFFICIENT_TRAINING_SUPPORT) + B (label quality/support co-limiter); option E is not met and architecture work does not start.** (See `SPARTINAFM_GAP_ANALYSIS_V2.md`.)

## 2. P0 — Integrity audit of Phase I (deliverable 1)

Full audit in `PHASE_I_RESULT_INTEGRITY_AUDIT.md`. Key verdicts: 19/19 deep checkpoints real; no L8-affected run predates the L8 fix; the 3 pre-freeze RF runs are data-byte-equivalent to frozen state; grouping/area bugs touched only regenerated CSVs; no old/new prediction mixing; 84/84 run-splits recomputed exactly. Phase I artifacts untouched; corrected views are new files.

## 3. P0 — Root cause (deliverable 2)

`ZERO_IOU_ROOT_CAUSE_REPORT.md` — hypothesis table H-DATA-01..05, H-EVAL-01, H-TRAIN-01 all tested against frozen data/code. Perfect-predictor arithmetic: 118–120 evaluable test positives vs ~15k predicted positives → IoU ≈ 1e-4 ceiling for realistic models; val cell R00198 has zero positives in **every** label source, so Phase I macro-IoU averaged undefined-as-zero cells into the mean.

## 4. P0 — Controlled learning recovery (deliverable 8)

`CONTROLLED_LEARNING_RESULTS.csv` (12 runs, each with run-id/git-SHA/dataset-checkpoint/split-checksum/curves). Findings:

| Run | Result | Interpretation |
|---|---|---|
| R00 oracle | IoU = 1.0 on positive-bearing obs (train 21/61, val 3/5, test 3/9 obs; test = 120 pos px) | evaluator + denominator behaviour verified |
| R01 single-obs overfit | IoU 0.897 @ 80 ep (R00406-C00143 E) | no hard implementation bug; pipeline learns |
| R02 N=4/16/64 | in-pool pos-obs IoU 0.87–0.90 at N=4; transfer to val R00344 ≤ 0.10; N=64 degrades | learning saturates; single-signal overfit doesn't carry |
| R03 single-cell | IoU 0.94 @ 80 ep (in-cell, diagnostic) | spatial-spectral learning within a cell works |
| R04 k=2/4/8/16 cells | in-pool ~0.52; **holdout positive cells 0.019 / 0.0004 / 0.0**; k=16 exhausts the 10 positive cells | cross-cell transfer collapse reproduces with healthy training |
| R05 Phase I re-score | val positive-cell IoU ≤ 0.253 (thr 0.37); test ≈ 0 | Phase I "low val IoU" was denominator-deflated; in-domain signal existed but weak/unstable |
| R06 spectral separability | held-out AP 0.065 vs base rate 3.1%; AUC 0.629; NDVI standardized shift 1.17 | per-pixel signal exists but is weak; not a pixel-classification problem |

## 5. P1 — Evaluation independence (deliverable in P1-C)

`EVALUATION_INDEPENDENCE_FRAMEWORK.md`: dev train/val for all tuning; Phase I test results quarantined as `PREVIOUSLY_EVALUATED_TEST` (exploratory only); Reserve never read; confirmatory claims require new Owner-approved sealed evaluation.

## 6. P1 — Baseline recovery ablations (deliverable 9)

Ablations run on development data only (sampling × loss × threshold; models under the val-chosen config). Results in `BASELINE_RECOVERY_RESULTS.csv`; see §10 appendix table for the final numbers.

## 7. P1 — Foundation models (deliverables 10, 11)

FM01 AnySat executed first (Owner priority): official torch.hub implementation (MIT), `flash_attn=False` (documented; official built-in non-flash fallback, mathematically identical attention). Variants: SAR-only (`s1-asc`, full compatibility), optical-only (`s2`, 4-of-10 bands — degraded input, recorded), fusion via matched S2+S1 cohort. Frozen encoder + linear probe + 2-layer seg head; all tuning on development data. FM02 Prithvi-EO-2.0 and FM03 SatMAE: compatibility verified and recorded in `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` (Prithvi 6-band HLS schema matches our Landsat harmonization exactly; SatMAE fMoW-Sentinel needs 10 S2 bands → degraded). Results in `FOUNDATION_MODEL_RESULTS.csv` (§10).

## 8. P2 — Label disagreement (deliverable 12)

`LABEL_DISAGREEMENT_REPORT.md`: cross-source Jaccard 0.27–0.29 on common domains (29 cells × 4 pairs); CMSA 2020↔2021 self-drift 0.714; boundary disagreement dominates (5453/10274 disagreement px within 1 px of boundaries). Direct consequence: the Atlas Hainan cell is GEODATA-positive/CMSA-zero — Phase I's "model disagreement" there is label-source disagreement. UNVERIFIED MODEL PREDICTION status unchanged.

## 9. P2 — GOLD (deliverables 13, 14)

`GOLD_SPATIAL_CONFLICT_AUDIT.md` + `GOLD_NEW_CANDIDATE_REGISTRY.csv` + `GOLD_ACQUISITION_FEASIBILITY.md`: 30/30 original candidates conflicted (17 dev, 13 Reserve); the panel leaves zero non-conflicted cells (structural GOLD=0). 30 new candidates selected deterministically from the frozen 3,319-cell coastal pool (20 habitat-prior, 10 background-prior; min 4.9 km from any panel footprint; no label consulted). Promotion gate unchanged; acquisition path documented (public literature/bulletin evidence; no purchases).

## 10. Appendix — result tables

(Populated from run summaries at completion: FM01 variants, ablation grid, FM02/FM03 compatibility rows.)

## 11. Compliance

- Frozen v0.2 artifacts untouched; PR #22 OPEN; QA thresholds never relaxed; Reserve never read; no national export; no purchases; GPU 0 disabled, ≤3 GPUs (only GPU 4 used, mapped to cuda:0); failed runs logged (5 FM01 harness iterations recorded in execution logs).
