# ZERO IoU ROOT CAUSE REPORT (Phase II P0)

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair`. Deliverable #2.
Scope: explain the Phase I observation "near-zero independent-region Spartina IoU and low validation IoU" **without assuming domain shift**. Every hypothesis below was tested against the frozen data and frozen code; none is resolved by assumption.

Executive verdict: the near-zero numbers are **real measurements produced by correct code** (H-EVAL-01), on **correctly aligned data** (H-DATA-01), with **correct band semantics** (H-DATA-05). Their near-zero magnitude is dominated by three separable components, which the R-series (P0-C) is designed to disentangle:

- **RC-1 Structural test-support collapse (evaluation denominator).** 2 of 3 test cells have **zero reference positives** in every label source; the third has 40 px. Any classifier — including the oracle — scores pixel-pooled IoU ≈ 0 there if it predicts even a few hundred false-positive pixels. Macro IoU additionally averages over zero-positive cells recorded as `iou=0`, deflating the mean. This component alone is sufficient to produce "≈0 test IoU" **regardless of model quality**.
- **RC-2 Positive support starvation in training.** Of 29 development cells, only 10 contain any CMSA_2020 positives; pooled training positive support is 8 554 px out of 3.44 M valid px (**0.249%**). Per-observation positives entering the loss range from 8 to 2 637 px, and 40 of 61 observations have **zero** positives.
- **RC-3 In-domain learning failure under extreme imbalance.** Validation cells with positives show the U-Net is *not* fully collapsed (it emits 2 000–3 100 FP px with precision up to ~0.5 on dev-val), but recall of the ~1 000-px positives is poor. Whether this is fixable by sampling/loss (P1-A) is exactly what R01–R06 will decide.

Domain shift is **not excluded** as a contributing factor for the positive-bearing test cell, but it is no longer the default explanation: RC-1 and RC-2 are measured facts that must be controlled before any shift claim is interpretable.

## Evidence per hypothesis (H-*)

| Hypothesis | Verdict | Key evidence | Artifact |
|---|---|---|---|
| H-DATA-01 spatial misalignment | **RULED OUT** | 16/16 label supports sit exactly on the shared 30 m analysis grid (CRS/transform/shape/bounds identical, no resampling in the label path); 6 RGB/false-color/NDVI/label overlay maps visually verified — Spartina fragments land precisely on intertidal flats at pixel scale | `SPATIAL_ALIGNMENT_CHECK.json`, `PHASE_II_DIAGNOSTIC_MAPS/align_*.png` |
| H-DATA-02 label semantics | **RULED OUT as a coding bug; surfaced as RC-1/RC-2** | Per-source encodings verified (GEODATA: occ 1/2/3 positive/partial/background, CMSA & CM-SSM: finite & fraction ≤ 0 background, ≥ 0.90 positive; UNKNOWN never coerced to negative). But: val cell R00198-C00039 has **0 positives in every source**; test cells R00243-C00104 and R00341-C00157 have 0; R00437-C00147 has 40 px. GEODATA windows do not even cover R00198/R00431/R00486/R00437 | `LABEL_SEMANTICS_MATRIX.csv` (145 rows) |
| H-DATA-03 mask-induced positive loss | **REAL but secondary (76.5% pooled retention)** | L0→L4 pooled keep = 76.5%; worst-case observations lose 77–91% of positives (R00292 E/L — S2 valid mask has poor intertidal coverage there); best-case retain ~100% (R00374/377/398/406). No step sets positives to zero; the label-source sparsity (RC-2) dominates | `POSITIVE_PIXEL_RETENTION.csv`, `POSITIVE_RETENTION_SUMMARY.json` |
| H-DATA-04 class imbalance | **CONFIRMED → RC-2/RC-3** | 0.249% pooled train positive rate; many patches 0%; batches drawn by the Phase I sampler are background-dominated (see artifact). Positive-aware sampling is a P1-A ablation, **not** a QA-threshold change | `TRAINING_BATCH_DISTRIBUTION.csv` |
| H-DATA-05 spectral schema | **RULED OUT** | All band identities verified from GEE collection descriptions (L7/L8/S2/S1); L8 7→6 fix physically correct (drops SR_B6=SWIR1, not a real band); scale factors/offsets/units verified; EVI is EVI2 and a latent EVI-dependency quirk is recorded but harmless (never computes post-harmonization) | `SPECTRAL_SCHEMA_VERIFICATION.md` |
| H-EVAL-01 evaluation correctness | **RULED OUT** | Independent evaluator (no shared code with `evaluate.py`, independent data path) reproduces TP/FP/FN/TN exactly for 36/39 run-observations; 3 TN-only deltas come from an extra classical-pipeline finite mask and do not touch IoU/F1. Synthetic-array unit tests PASS (checker validation only). Track A test pixel-pooled IoU = 6.6e-05 is a **true measurement**: ~44k predicted-positive px vs 40 reference positives | `INDEPENDENT_METRIC_VERIFICATION.md`, `INDEPENDENT_EVAL_CHECK.json` |
| H-TRAIN-01 training correctness | **PARTIALLY RESOLVED** | Phase I `ckpt.pt` files predate curve logging (model/opt/sched/epoch/best_val only) — no historical curves exist; this is recorded as a provenance gap. Behavioural evidence: U-Net did **not** collapse to all-background on positive-bearing val cells (2 069–3 142 FP px, precision up to ~0.5), so gradients flowed. Whether training capacity is the binding constraint is tested by R01–R04, whose new runs log full curves | `PHASE_I_RUN_INTEGRITY.csv`; R-series artifacts |

## Why "≈0 test IoU" was nearly guaranteed (RC-1 arithmetic)

Test label support under CMSA_2020 (the Track A reference): R00243 = 0 px, R00341 = 0 px, R00437 = 40 px of label support — after the EO-valid mask, the 9 test observations pool to **118 reference positives**. For `e03_unet_trackA_s42`, the independent recomputation measures TP=1, FP=15,039, FN=117 over **1,152,660 evaluable test pixels** → pixel-pooled IoU = 1/(1+15,039+117) = **6.60e-05**, exactly as reported. The same model predicted 15,040 positive pixels. A *perfect* predictor would score IoU = 1; a predictor with only ~15k scattered false positives against 118 true positives cannot exceed ~7.8e-03 (IoU if it had caught all 118). This split offers no headroom, so "≈0 test IoU" follows for almost any model. Val IoU is low for the same reason: R00198 has 0 positives in every source and R00344 has ~1,000 px of positives inside ~150k valid pixels.

This is a **benchmark-construction finding**, not a model finding: the independent-region splits were sampled without conditioning on positive label support.

## What remains to be separated (P0-C, R-series)

| Experiment | Separates |
|---|---|
| R00 oracle | Confirms the evaluator + denominator behaviour; quantifies the IoU ceiling of a perfect predictor per split |
| R01 single-observation overfit | Whether one positive-bearing observation is learnable at all (rules out hard implementation bugs) |
| R02 4/16/64 obs | Sample-size learning curve on spatially mixed data |
| R03/R04 single→multi-cell | Whether in-cell learning generalizes across cells; locates the failure radius |
| R05 frozen dev-val, positive-cell metrics | Re-scores Phase I checkpoints under positive-cell IoU — tests whether "low val IoU" is also denominator-driven |
| R06 spectral separability | Whether Spartina vs background is spectrally separable at all in the training observations (PR curves on held-out cells) |

R05 on Phase I checkpoints (already computable without training) gives the immediate correction: on the only positive-bearing validation cell (R00344-C00157), the U-Net's per-cell IoU — not the zero-positive-cell-deflated macro — is the honest in-domain number. R00–R04/R06 results are recorded in `CONTROLLED_LEARNING_RESULTS.csv` with Run ID, git SHA, dataset/split checksums, configuration, actual metrics, and execution logs. **No estimated numbers are entered anywhere in this report.**

## Constraint compliance

- Frozen v0.2 artifacts untouched; original Phase I outputs preserved; corrected views are new files in `phase2/`.
- No QA threshold was relaxed anywhere in this investigation.
- No sealed-Reserve data read; no test-set-based tuning (test used only for re-scoring already-run Phase I predictions).
- Every claim above is backed by an on-disk artifact produced by a rerunnable script.
