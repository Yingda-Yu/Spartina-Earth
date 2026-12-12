# PHASE II INTEGRITY CLOSURE

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair` @ 10aa84a + closure edits. PR #22 OPEN (not merged).
Mandate: P0 bounded verification of Phase II (9 items). Machine-readable evidence: `PHASE_II_INTEGRITY_CLOSURE_EVIDENCE.json` (produced by `../phase3_integrity_checks.py`). No completed QA investigation was reopened; where new evidence exists it is recorded as a new finding, not a reopened one.

**One new material finding (item 5): the Phase II FM01 AnySat runs ran on a RANDOM-initialized encoder.** Details in §5. All other checks PASS.

---

## 1. The three non-exact reproductions among the 39 independently evaluated Phase I checks

The independent evaluator (`../phase2_independent_eval.py`, no shared code, independent data path, semantics re-implemented from the frozen pre-declared definitions) checked 4 runs covering **39 test observations** (`INDEPENDENT_EVAL_CHECK.json`). Result: **36/39 exact TP/FP/FN/TN match; 3 mismatches, all TN-only**:

| Observation | ΔTN (indep − summary) | TP/FP/FN |
|---|---|---|
| rf_both …_s42 / R00243-C00104 / S2 2020-L | +109 | identical |
| rf_both …_s42 / R00341-C00157 / S2 2020-L | +2254 | identical |
| rf_both …_s42 / R00341-C00157 / S2 2020-M | +69 | identical |

Cause (verified, deterministic): the classical pipeline additionally masks non-finite feature pixels (`eval_mask ∧ all-bands-finite`); the independent evaluator does not apply the feature-finite condition. All three deltas are TN-only, so IoU, F1, precision and recall are **numerically identical** in all three cases. Verdict: metric code correct; difference is an explicitly documented masking convention, not an error.

## 2. Reconciling 39 evaluated checks with 43 reported runs

- `PHASE_I_RUN_INTEGRITY.csv` holds **43 rows = 43 reported Phase I runs**, each with run-id, git SHA, commit, config sha256, checkpoint state and row counts.
- The independent re-evaluation covered 4 deep/classical runs × their 39 test observations (the four runs span U-Net Track A, U-Net SAR, U-Net Track C Shandong, RF Track A) — "39" is the count of independently recomputed observations, not a subset of the 43 runs.
- Full-coverage consistency for all 43 runs is separately established in `PHASE_I_RESULT_INTEGRITY_AUDIT.md` (84/84 run-split rows recomputed exactly from checkpoints by the audit path) — the two evaluations use different but overlapping scopes, and neither contradicts the other.
- Of the 43 runs, exactly **one** produced no evaluable test rows (`rf_both_CY_L8_GEODATA_2015to2020_s42_trackB_l8_cy2020`, `n_test_rows=0`): the test-year GEODATA support has no evaluable pixels on the 3 test cells → recorded honestly as test NOT_EVALUABLE. This run also has no retained RF checkpoint (joblib model not persisted; train-pixel count and val rows are recorded). No other run lacks evaluation rows.

## 3. All 26 Phase II run manifests verified

`work/experiments_phase2/` contains 27 directories with `summary.json` (26 reported runs + the `FM01_anysat` aggregate parent). Script `../phase3_integrity_checks.py` verified every manifest: presence of `run_id`/`git_sha`/`generated_utc` (aggregate parent FM01_anysat carries git SHA for the two variant dirs, which store `variant`-keyed payloads), non-empty `dataset_checksum`/`split_checksum` where applicable, and epoch history for deep runs. **Result: 0 missing required keys; 9 deep runs with checkpoints verified by size + first-1MB sha256.** The 2 FM01 variant summaries do not embed `git_sha` directly (recorded in their parent aggregate) — noted, not a failure.

## 4. Actual checkpoints, curves and predictions

- Deep runs (R-series, P1A deep, FM01 harness): `ckpt.pt` present and >1 MB where the run type retains one (9 dirs; RF/XGB runs keep train-pixel stats + thresholds instead, consistent with the classical pipeline design).
- `history` arrays present with per-epoch loss/IoU for all 40-epoch P1A runs and R-series training runs.
- Prediction GeoTIFFs: Phase I audit previously verified n_pred_tif per run; Phase II runs export val rows into summary JSON (verified non-empty in this closure) and diagnostic maps exist under `phase2/PHASE_II_DIAGNOSTIC_MAPS/`.

## 5. AnySat official checkpoint and preprocessing — **FAILED → corrective action taken**

**Finding.** The `anysat` torch.hub entrypoint defaults to `pretrained=False` (`hubconf.py::anysat`). The Phase II FM01 harness called `torch.hub.load("gastruc/AnySat", "anysat", flash_attn=False, trust_repo=True, skip_validation=True)` **without `pretrained=True`**. Verification performed for this closure (CPU, no training):

- loaded the model exactly as the harness did and with `pretrained=True`;
- compared 249 sampled weight tensors: **249/249 differ** (e.g. `spatial_encoder.predictor_blocks.0.norm1.weight`, max abs diff 0.257) → the Phase II FM01 probe/seg-head results were computed on a **random-initialized encoder**;
- no `AnySat.pth` existed anywhere in the torch/HF caches before this verification (consistent with the weights never having been downloaded).

Official checkpoint now downloaded and verified: `https://huggingface.co/g-astruc/AnySat/resolve/main/models/AnySat.pth`, 503,756,453 bytes, **sha256 `ce1246527a28bade624048c448a1fa473ca85791b998f562ce2bcc3dcac93d4f`**; 125,905,447 parameters load cleanly (CPU).

**Preprocessing verification** (official `hubconf.AnySat.forward`): square-tile assertion (✓ harness uses 96×96 10 m tiles), 5-D per-modality tensors (✓), equal "extent × resolution" across modalities (✓ harness up-samples 30 m → nominal 10 m by ×3 replication to preserve the invariant), patch_size=30 m (✓), dates tensor required and device-resident (✓), channel-last patch output [B, h, w, 768] (✓). flash_attn=False is the official hubconf argument with the official non-flash fallback (mathematically identical attention).

**Impact and corrective action.** The Phase II FM01 conclusions ("frozen EO representations contain Spartina signal — best-obs recall 83% — but linear probes cannot separate") were about *random* features; the "pretrained representation" claim was wrong, and the numbers are NOT attributable to AnySat pretraining. Per the Phase III mandate ("allow a bounded corrective experiment"), the FM01 harness was corrected (explicit `--pretrained` flag, default-on now, checkpoint sha recorded in output) and a full rerun with the official weights is executing as new runs `FM01_anysat_pretrained_s1_asc` / `FM01_anysat_pretrained_s2_degraded` (historical run dirs untouched). FM01-derived statements in `SPARTINAFM_GAP_ANALYSIS_V2.md` are downgraded to "random-encoder evidence" until the rerun lands.

## 6. Controlled-learning split assignments verified

From `R00_oracle/summary.json` `splits` (obs-level, cell-level disjointness is the required property):

- R00: train 61 obs (21 positive) / validation 5 obs (3 positive) / test 9 obs — **cell-level overlaps: train∩val = ∅, train∩test = ∅, val∩test = ∅**.
- R04 k=2/4/8: holdout-eval cells are disjoint from each run's training-cell pool (verified for all three k; recorded in the evidence JSON).
- All controlled-learning cells belong to the development pool defined by `SPLIT_V1_SEED42_DEV29_REV1`; the sealed Reserve (24 cells, `BENCHMARK_V1_RESERVE_CELLS.txt`) was never read, and the Phase I test cells appear only in R05 (the declared Phase I rescore) — nowhere as training signal.

## 7. The reported 0.190 validation IoU is NOT derived from the previously evaluated test set

Trace: 0.190 = `val_selected.pooled_iou = 0.19024737497775404` of run `P1A_sampling_balanced` (threshold 0.7, 3 positive-bearing dev-val observations of task `ID_S2_CMSA2020`, cells CNA10K-R00198-C00039 and CNA10K-R00344-C00157 — both development-validation cells). Verified facts:

1. `threshold_selected_on: "development validation only"` is hard-coded by the ablation harness, which loads only train+validation splits (`../phase2_ablations.py`; no test access anywhere in the file).
2. Every `BASELINE_RECOVERY_RESULTS.csv` row carries `threshold_rule ∈ {fixed_0.5, val_selected}` and only val-prefixed metric columns — no test columns exist in the ablation output.
3. The Phase I test cells (R00243-C00104, R00341-C00157, R00437-C00147) were quarantined as `PREVIOUSLY_EVALUATED_TEST` under the evaluation-independence framework and were never loaded by any P1A/R-series tuning run (they appear only in R05, which rescored existing Phase I checkpoints and is explicitly labelled exploratory).
4. The 0.190 selection was made on dev-val, before and without any test contact. Statement confirmed.

## 8. Corrected statement: perfect predictors and 120 positive pixels

**The Phase II text overstated the arithmetic.** A perfect predictor attains IoU = 1.0 regardless of how few reference positives exist — and R00 (oracle) demonstrated exactly this on the same denominator structure (IoU = 1.0 on positive-bearing observations). The ≈1e-4 "ceiling" quoted in Phase II applies only to *realistic* models whose predicted-positive area (~15k px) vastly exceeds the 120-px reference support; it is not an impossibility theorem.

The corrected statement of the actual problem: **with only 120 evaluable reference-positive pixels (2 of 3 test cells having zero positives in every source), IoU estimates have inadequate statistical support and are unstable.** Quantitatively: at that support size, moving ±10 px between TP and FN shifts IoU by ≈ ±8 percentage points; cell-level conclusions rest on 3 positive-bearing observations; and per-seed IoU values (e.g. Phase I Track A val 0.048–0.099 across seeds) are within the noise band of the denominator. The limitation is statistical (support size, variance, seed sensitivity), not a deterministic upper bound on achievable IoU.

## 9. Do cross-source Jaccard comparisons control year, coverage and species definition?

From `../phase2_label_disagreement.py` + `LABEL_SEMANTICS_MATRIX.csv` + `LABEL_DISAGREEMENT_ROWS.csv` (29 dev cells × 4 pairs):

| Control | Status | Evidence |
|---|---|---|
| **Acquisition/reference year** | CONTROLLED for cross-source pairs | cross-source comparisons are same-year only (CMSA_2020 vs GEODATA_2020; CMSA_2020 vs CM-SSM_2020). Year-mismatched combinations appear only as explicitly-labelled within-source drift pairs (CMSA 2020 vs 2021: 0.714; GEODATA 2015 vs 2020: 0.275) and are never mixed into cross-source agreement numbers. |
| **Spatial coverage** | CONTROLLED | every pair is compared only on its **common domain** = pixels where both sources define a valid binary value, on the same 30 m analysis grid (geometric alignment independently ruled out in P0; disagreement is semantic, not geometric). Native-resolution differences are handled by the frozen adapter's single-grid reduction; native-resolution-only comparisons are queued for the Phase III label-science protocol. |
| **Species definition** | PARTIALLY CONTROLLED — honest limitation | year and coverage are controlled, but definitional differences between products (GEODATA = Spartina-alterniflora-specific distribution product; CMSA/CM-SSM = coastal salt-marsh extent products with Spartina-dominant semantics) were **recorded** (semantics matrix, per-source binary semantics) but **not harmonized away**. Two mitigating facts bound the risk: (a) the within-family GEODATA 2015 vs 2020 pair holds the species definition fixed and still shows 0.275 — definitional differences alone cannot produce the cross-source disagreement magnitude; (b) cross-source comparisons report source names on every metric, never pooled. **Phase III action:** the label source audit (`LABEL_SOURCE_REGISTRY.csv`) must pin each product's exact species definition, mapping methodology and reference year from the original publications, and the harmonization protocol must add a definitional-compatibility gate before any agreement claim. |

## Verdict summary

| Item | Verdict |
|---|---|
| 1. Three non-exact reproductions | Explained: TN-only, masking-convention difference; metrics unaffected |
| 2. 39 vs 43 | Reconciled: 43 runs; "39" = independently recomputed test observations across 4 runs; full coverage via separate audit |
| 3. 26 run manifests | PASS (0 missing keys) |
| 4. Checkpoints/curves/predictions | PASS (9 ckpt verified; histories present) |
| 5. AnySat checkpoint | **FAILED — random-init encoder used in FM01; corrective pretrained rerun executing; checkpoint sha256 ce124652… recorded** |
| 6. Controlled-learning splits | PASS (cell-level disjoint; Reserve untouched) |
| 7. 0.190 provenance | CONFIRMED dev-val only; no test contact |
| 8. 120-px claim | Corrected: statistical support/instability, not an arithmetic ceiling |
| 9. Jaccard controls | Year ✓ coverage ✓; species definition partially controlled — Phase III source audit required |
