# CONFIRMATORY EVALUATION PREREGISTRATION — 26-unit stage_d_eval cohort

**Status:** FROZEN protocol (Phase VI). Written 2026-12-08, before any
confirmation result exists. Branch `reboot/spartina-earth-m2-7-repair`
(PR #22 OPEN — never merge). Python:
`/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11`,
`PYTHONPATH=src`. CPU-only execution.

**Scope.** This document pre-registers a single one-time confirmatory
evaluation of the frozen Stage D deliverable on the 26-unit `stage_d_eval`
cohort (`SPARTINASET_REGISTRY_V3.json` `eligibility.eval_eligibility`,
frozen at A4 2026-12-07). From this document's commit forward:

1. the 26 units' **labels are never read** until the Owner gates the
   evaluation (`SPARTINA_CONFIRMATORY_APPROVED=1`);
2. no inference runs on the 26 units before that gate;
3. no preliminary performance numbers are computed on the 26 units;
4. the sealed Reserve (24 cells, `BENCHMARK_V1_RESERVE_CELLS.txt`) stays
   sealed — never touched by this protocol;
5. the previously evaluated 16-cell holdout
   (`work/experiments_phase3/scaling_v2/holdout_freeze.json`,
   sha256 `0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d`)
   remains **exploratory** evidence; all selection below uses only that
   holdout plus P2-val evidence.

Any deviation from this document after the gate invalidates the
confirmation ("voids the cohort" per the registry freeze statement).

Implementation: `scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py`
(modes `--apply-selection`, `--dry-run`, gated `--execute`).

---

## 1. Frozen model selection rule (stated BEFORE any confirmation result)

**Candidate population P** — every run directory under the Phase V/VI
experiment roots (`work/experiments_phase3/{b_scaling_v3,
p2_geographic_diversity,p3_foundation_models,p4_spartinashift_v2,
p5_multisource,phase6_runs}`) satisfying ALL of:

- `metrics.json` exists with `status == "OK"`;
- `model_impl` contains `smp.Unet` (segmentation_models_pytorch 0.4.0
  U-Net resnet18 recipe — the Stage D deliverable family);
- checkpoint `ckpt.pt` present;
- task convention `ID_S2_CMSA2020` (config), trained exclusively on dev
  units: training queue checksum verified and `stage_d_eval` exclusion
  asserted in the run config (never read, never model selection);
- reports the common exploratory 16-cell holdout evaluation
  (`holdout.thr_frozen.pooled.iou`) under
  `freeze_sha256 == 0a064242…4773d` (protocol-comparable runs only;
  runs lacking this field — e.g. the P4 track evals — are not comparable
  and are excluded by rule, not by result).

**Cohort restriction.** Within P, restrict to the maximum-dev-support
tier: training support `k >= 200` dev units (cluster-stratified). At
freeze time this is exactly the five `B_unet_k200_clu_s<seed>_20261207`
runs.

**Phase VI branch.** If, at decision time, any Phase VI run satisfies the
full population criteria AND trains on `k >= 200` dev units under the
same protocol, it joins the same seed pool and competes by the identical
ranking below. No other Phase VI candidate is eligible; no criterion is
added, removed or re-weighted after results exist.

**Ranking (lexicographic, fully executable):**

1. maximize **pooled 16-cell-holdout IoU at the run's own frozen
   P2-val threshold** (`holdout.thr_frozen.pooled.iou`);
2. tie → maximize `best_val_poscell_iou` (P2-val positive-cell IoU);
3. tie → minimize final-epoch `train_loss` (metrics.json records no
   explicit val loss; the final-epoch train loss is the recorded proxy,
   fixed here before results);
4. tie → lexicographically smallest `run_id`.

Ties are evaluated at exact equality (|Δ| < 1e-12).

**Branch active at freeze time: PHASE_V_ONLY.** No Phase VI training run
exists in the repository at freeze (Phase VI so far comprises the P0
integrity audit and evaluation-only international scripts); the
`phase6_runs` root is watched by the rule but empty.

**Rule application today (exploratory evidence only; output of
`run_phase6_confirmatory_eval.py --apply-selection`, 2026-12-08):**

| rank | run_id | k | seed | holdout IoU @thr_frozen | P2-val pos-cell IoU | val_thr_frozen | final train_loss |
|---|---|---|---|---|---|---|---|
| **1** | **`B_unet_k200_clu_s7_20261207`** | 200 | 7 | **0.13282** | 0.10194 | 0.40 | 0.06428 |
| 2 | `B_unet_k200_clu_s17_20261207` | 200 | 17 | 0.10220 | 0.04951 | 0.30 | 0.06777 |
| 3 | `B_unet_k200_clu_s123_20261207` | 200 | 123 | 0.09913 | 0.05841 | 0.65 | 0.04825 |
| 4 | `B_unet_k200_clu_s42_20261207` | 200 | 42 | 0.07944 | 0.03716 | 0.30 | 0.05057 |
| 5 | `B_unet_k200_clu_s2026_20261207` | 200 | 2026 | 0.00180 | 0.04207 | 0.55 | 0.03719 |

Population at freeze: 90 protocol-comparable U-Net-family runs; cohort
(k≥200): 5; no exact tie at rank 1; **unique selection:
`B_unet_k200_clu_s7_20261207`**. (Reference-only context: k=200/s42 was
used by the Phase V P6 international presence-only report; the ranking
rule above, not that precedent, selects the confirmation checkpoint.
Smaller-support runs with higher exploratory holdout IoU — e.g.
`G01_unet_k20_s42` at 0.2006 — are ineligible by the cohort restriction,
which was fixed before this ranking was applied.)

## 2. Frozen checkpoint SHA-256 (computed NOW, at freeze)

Selected run dir: `work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s7_20261207/`

| file | sha256 | bytes |
|---|---|---|
| `ckpt.pt` | `50c18825e4a1773cce1aaaf5990a670ea3d267d8060d73531c2b244c47786fda` | 57,417,176 |
| `metrics.json` | `6537461d9c6e01be55074a5e3833e7763bec5b26677c35e05130fbdb4b3786fc` | 17,867 |
| `config.json` | `eeaffac0cb394bface510a8f5f14150bd250b30e24fc3ce28767f9c99007f84e` | 57,199 |

Run identity: `git_sha 565e5dd` (`565e5dd2487ee9b7f48829b3089da3ce7d371587`),
`model_impl = smp.Unet(resnet18, encoder_weights=None, classes=1)`,
`n_params = 14,331,345`, `n_train_items = 481`, `pad_hw = [416, 416]`,
`epochs_run = 40`. A checksum mismatch at execution time is a
**FAILED (F3)** honest-rejection condition — no substitution from another
seed is permitted.

## 3. Frozen threshold

The selected checkpoint uses **its own frozen P2-val threshold
`val_thr_frozen = 0.40`** (recorded in the frozen `metrics.json`; the
threshold was selected on the P2 positive val items during training —
never re-swept, re-fitted or calibrated on any confirmation data).
A secondary reporting threshold of **0.5** is computed alongside, as in
the exploratory holdout protocol. Both are pre-registered; no other
threshold is reported from the confirmation cohort.

## 4. Frozen preprocessing

Reproduces the frozen run's training-time convention exactly; the
`--dry-run` mode verifies each element without reading confirmation
labels:

1. **Normalization stats source.** Train-pool-only band statistics,
   recomputed through the frozen run's own code path:
   `TRAINING_QUEUE_V3.json` (document_checksum
   `e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b`)
   → `cluster_stratified_sample(units, k=200, seed=7)` → `build_items`
   → `load_any_sample` (skip zero-valid items) →
   `dataset.compute_band_statistics` (per-band mean/std over training
   samples' valid pixels only), applied via `dataset.apply_normalization`,
   `NaN → 0` after normalization. Dry-run reproduction (2026-12-08):
   481 usable samples / 0 skipped — byte-equal to the frozen run's
   recorded `n_train_items = 481` (B2 mean 0.0717, B8 mean 0.1555;
   full stats written into the results document at gate time).
2. **Analysis grid.** Per-cell **30 m analysis grid**; the 10 m Sentinel-2
   SR bands are aggregated DOWN (average resampling) and never upsampled;
   validity aggregated with ≥ 5/9 sub-pixel fraction
   (`dataset.VALID_SUBPIXEL_FRACTION`); optical values ≤ 0 → NaN; the
   Phase V atlas convention is preserved. Grid definition (fixed now):
   30 m snapped envelope of the native 10 m product grid —
   `origin_x = floor(minx/30)*30`, `origin_y = ceil(maxy/30)*30`,
   `width = ceil((maxx−origin_x)/30)`, `height = ceil((origin_y−miny)/30)`,
   CRS = product CRS. Verified equal to the frozen Stage D label-support
   raster header grids on 4 sample cells during protocol preparation
   (`CNA10K-R00218-C00057` EPSG:32649 349×358 @ (438270, 2322900);
   `CNA10K-R00368-C00141`, `CNA10K-R00428-C00111`,
   `CNA10K-R00273-C00139` — header metadata only, no pixel reads); the
   gated run asserts the equality for all 25 units and aborts on mismatch
   (F5).
3. **Padding / cropping.** Reflect-pad each sample to the frozen run's
   recorded `pad_hw = [416, 416]`, single forward pass, sigmoid, crop
   back to the analysis grid shape before metrics — identical to the
   training/holdout inference convention (`train.pad_to_size`,
   `scripts/benchmarks/spartinashift/run_phase5_b_scaling.py::deep_train`).
4. **Evaluation mask.** `eval_mask = valid ∧ label-evaluable` per
   `dataset.binary_label` semantics (occupancy class 1 → positive, 3 →
   negative, mixed/unknown masked; CMSA family). Masked pixels never
   silently enter a confusion count.

## 5. Frozen dataset manifest (registry metadata — no label reading)

Source: `datasets/spartinaset/SPARTINASET_REGISTRY_V3.json`
(document_checksum `e351270e8ee8a3726d225bb6c7f412c9012b47c57d5c4748ca09039ae77bf3c9`,
recomputed and verified at dry-run 2026-12-08), units with
`dev_eval_role == "stage_d_eval"`; product lists cross-checked against
`benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_EXPORT_INDEX.json`
(813 products) and `work/spartinaset/stage_d/export/stage_d_export_index.json`.

**The 26 confirmation units** (scouting support = `pos_km2_cmssm2020`,
EXTERNAL_REFERENCE_ONLY metadata, used only for subgroup stratification):

| # | unit_id | province | coastal_segment | cluster_id | cluster_size | year | S2 items | scouting_pos_km2 | quartile |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `CNA10K-R00218-C00057` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00218-C00057` | 1 | 2020 | 2 | 0.0084 | Q1 |
| 2 | `CNA10K-R00223-C00044` | Guangxi | SOUTH_CHINA_SEA | `CNA10K-R00223-C00044` | 1 | 2020 | 3 | 0.0606 | Q2 |
| 3 | `CNA10K-R00226-C00070` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00226-C00070` | 1 | 2020 | 3 | 0.1096 | Q2 |
| 4 | `CNA10K-R00227-C00072` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00227-C00072` | 1 | 2020 | 0 | 0.1026 | Q2 |
| 5 | `CNA10K-R00229-C00078` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00229-C00078` | 2 | 2020 | 2 | 0.1764 | Q3 |
| 6 | `CNA10K-R00230-C00077` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00229-C00078` | 2 | 2020 | 2 | 0.1517 | Q3 |
| 7 | `CNA10K-R00230-C00080` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00230-C00080` | 2 | 2020 | 2 | 0.0259 | Q1 |
| 8 | `CNA10K-R00231-C00081` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00230-C00080` | 2 | 2020 | 2 | 0.0452 | Q2 |
| 9 | `CNA10K-R00234-C00086` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00234-C00086` | 1 | 2020 | 2 | 0.0384 | Q1 |
| 10 | `CNA10K-R00273-C00139` | Fujian | EAST_CHINA_SEA | `CNA10K-R00273-C00139` | 1 | 2020 | 2 | 0.4363 | Q3 |
| 11 | `CNA10K-R00277-C00146` | Fujian | EAST_CHINA_SEA | `CNA10K-R00277-C00146` | 1 | 2020 | 1 | 0.2921 | Q3 |
| 12 | `CNA10K-R00279-C00144` | Fujian | EAST_CHINA_SEA | `CNA10K-R00279-C00144` | 1 | 2020 | 1 | 5.3330 | Q4 |
| 13 | `CNA10K-R00286-C00145` | Fujian | EAST_CHINA_SEA | `CNA10K-R00286-C00145` | 1 | 2020 | 3 | 1.2800 | Q4 |
| 14 | `CNA10K-R00293-C00148` | Fujian | EAST_CHINA_SEA | `CNA10K-R00293-C00148` | 1 | 2020 | 3 | 0.5624 | Q3 |
| 15 | `CNA10K-R00304-C00153` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00304-C00153` | 1 | 2020 | 3 | 1.8668 | Q4 |
| 16 | `CNA10K-R00332-C00147` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00332-C00147` | 1 | 2020 | 1 | 0.4682 | Q3 |
| 17 | `CNA10K-R00334-C00161` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00334-C00161` | 1 | 2020 | 3 | 1.2689 | Q4 |
| 18 | `CNA10K-R00368-C00141` | Jiangsu | YELLOW_SEA | `CNA10K-R00368-C00141` | 1 | 2020 | 3 | 9.5716 | Q4 |
| 19 | `CNA10K-R00378-C00131` | Jiangsu | YELLOW_SEA | `CNA10K-R00378-C00131` | 1 | 2020 | 3 | 0.0553 | Q2 |
| 20 | `CNA10K-R00403-C00138` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00403-C00138` | 1 | 2020 | 3 | 1.3212 | Q4 |
| 21 | `CNA10K-R00403-C00140` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00403-C00140` | 1 | 2020 | 3 | 0.2469 | Q3 |
| 22 | `CNA10K-R00406-C00144` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00406-C00144` | 1 | 2020 | 3 | 0.1297 | Q2 |
| 23 | `CNA10K-R00409-C00120` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00409-C00120` | 1 | 2020 | 3 | 0.0416 | Q1 |
| 24 | `CNA10K-R00411-C00120` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00411-C00120` | 1 | 2020 | 3 | 0.0261 | Q1 |
| 25 | `CNA10K-R00426-C00107` | Tianjin | BOHAI_YELLOW_SEA | `CNA10K-R00426-C00107` | 1 | 2020 | 3 | 0.0381 | Q1 |
| 26 | `CNA10K-R00428-C00111` | Hebei | BOHAI_YELLOW_SEA | `CNA10K-R00428-C00111` | 1 | 2020 | 3 | 0.1127 | Q2 |

Cohort structure: 26 units, **24 distinct ecological-site clusters** (2
clusters contain 2 units each: `CNA10K-R00229-C00078`,
`CNA10K-R00230-C00080`); provinces Guangdong 8, Fujian 5, Shandong 5,
Zhejiang 3, Jiangsu 2, Guangxi/Tianjin/Hebei 1 each; segments
SOUTH_CHINA_SEA 9, EAST_CHINA_SEA 8, BOHAI_YELLOW_SEA 7, YELLOW_SEA 2;
all acquisition year 2020. Positive-support quartile cuts (fixed now,
`statistics.quantiles(n=4)` on the scouting column): **0.0443 / 0.1407 /
0.739025 km²**.

**Expected products (62 S2 items over 25 units):** unit 4
(`CNA10K-R00227-C00072`) has **no landed 2020 EO** (registry
`with_landed_2020_eo = 25`) → pre-declared MISSING (§9). Per-unit product
IDs (QA-gate-passed Sentinel-2 SR + valid pairs, Stage D export):

```
CNA10K-R00218-C00057  SD_R00218-C00057_S2_2020_L; SD_R00218-C00057_S2_2020_M
CNA10K-R00223-C00044  SD_R00223-C00044_S2_2020_E; SD_R00223-C00044_S2_2020_L; SD_R00223-C00044_S2_2020_M
CNA10K-R00226-C00070  SD_R00226-C00070_S2_2020_E; SD_R00226-C00070_S2_2020_L; SD_R00226-C00070_S2_2020_M
CNA10K-R00227-C00072  MISSING_NO_2020_EO
CNA10K-R00229-C00078  SD_R00229-C00078_S2_2020_L; SD_R00229-C00078_S2_2020_M
CNA10K-R00230-C00077  SD_R00230-C00077_S2_2020_L; SD_R00230-C00077_S2_2020_M
CNA10K-R00230-C00080  SD_R00230-C00080_S2_2020_L; SD_R00230-C00080_S2_2020_M
CNA10K-R00231-C00081  SD_R00231-C00081_S2_2020_L; SD_R00231-C00081_S2_2020_M
CNA10K-R00234-C00086  SD_R00234-C00086_S2_2020_L; SD_R00234-C00086_S2_2020_M
CNA10K-R00273-C00139  SD_R00273-C00139_S2_2020_L; SD_R00273-C00139_S2_2020_M
CNA10K-R00277-C00146  SD_R00277-C00146_S2_2020_M
CNA10K-R00279-C00144  SD_R00279-C00144_S2_2020_M
CNA10K-R00286-C00145  SD_R00286-C00145_S2_2020_E; SD_R00286-C00145_S2_2020_L; SD_R00286-C00145_S2_2020_M
CNA10K-R00293-C00148  SD_R00293-C00148_S2_2020_E; SD_R00293-C00148_S2_2020_L; SD_R00293-C00148_S2_2020_M
CNA10K-R00304-C00153  SD_R00304-C00153_S2_2020_E; SD_R00304-C00153_S2_2020_L; SD_R00304-C00153_S2_2020_M
CNA10K-R00332-C00147  SD_R00332-C00147_S2_2020_L
CNA10K-R00334-C00161  SD_R00334-C00161_S2_2020_E; SD_R00334-C00161_S2_2020_L; SD_R00334-C00161_S2_2020_M
CNA10K-R00368-C00141  SD_R00368-C00141_S2_2020_E; SD_R00368-C00141_S2_2020_L; SD_R00368-C00141_S2_2020_M
CNA10K-R00378-C00131  SD_R00378-C00131_S2_2020_E; SD_R00378-C00131_S2_2020_L; SD_R00378-C00131_S2_2020_M
CNA10K-R00403-C00138  SD_R00403-C00138_S2_2020_E; SD_R00403-C00138_S2_2020_L; SD_R00403-C00138_S2_2020_M
CNA10K-R00403-C00140  SD_R00403-C00140_S2_2020_E; SD_R00403-C00140_S2_2020_L; SD_R00403-C00140_S2_2020_M
CNA10K-R00406-C00144  SD_R00406-C00144_S2_2020_E; SD_R00406-C00144_S2_2020_L; SD_R00406-C00144_S2_2020_M
CNA10K-R00409-C00120  SD_R00409-C00120_S2_2020_E; SD_R00409-C00120_S2_2020_L; SD_R00409-C00120_S2_2020_M
CNA10K-R00411-C00120  SD_R00411-C00120_S2_2020_E; SD_R00411-C00120_S2_2020_L; SD_R00411-C00120_S2_2020_M
CNA10K-R00426-C00107  SD_R00426-C00107_S2_2020_E; SD_R00426-C00107_S2_2020_L; SD_R00426-C00107_S2_2020_M
CNA10K-R00428-C00111  SD_R00428-C00111_S2_2020_E; SD_R00428-C00111_S2_2020_L; SD_R00428-C00111_S2_2020_M
```

**Expected raster specs** (from Stage D product manifests, verified in
dry-run): Sentinel-2 SR 4-band (B2/B3/B4/B8) + valid-mask pair at native
10 m on the cell UTM grid (e.g. unit 1: EPSG:32649, 1043×1071 px,
bounds 438290/2312170/448720/2322880); label supports are 30 m two-band
fraction/occupancy rasters per `LABEL_USAGE_POLICY_V1` semantics, read
only inside the gated path. S1 VV/VH products exist for these units but
are **out of scope**: the selected checkpoint is a 4-band S2-only model
(modality scope fixed by the checkpoint, not chosen post hoc).

## 6. Frozen metric implementation

- Per-item: `benchmarks/spartinashift/v1_benchmark/evaluate.py::per_cell_metrics`
  (confusion via `spartina.evaluation.metrics.confusion`, 30 m grid,
  `pixel_area_m2 = 900.0`) at the frozen threshold 0.40 and at 0.5 —
  yielding IoU, F1, precision, recall, tp/fp/fn/tn per (unit, product).
- Pooled: pixel-count pooled metrics from summed tp/fp/fn
  (`pooled_metrics` in the analysis script) — identical convention to the
  exploratory `holdout.thr_frozen.pooled` block; `mean_per_item_iou`
  reported separately.
- Per-unit: unit-level pooled confusion over its items + mean item IoU.
- The script computes and writes results **once**, non-interactively
  (`work/experiments_phase3/phase6_confirmatory_eval/RESULTS.json` +
  `RESULTS.csv` + `LABEL_ACCESS_AUDIT.json`); a re-run is refused
  (one-shot guard). CPU-only; no GPU requested.

## 7. Pre-specified subgroup analyses (declared now)

Pooled frozen-threshold metrics + n_units + n_items per subgroup:

1. **Coastal segment** — SOUTH_CHINA_SEA (9) / EAST_CHINA_SEA (8) /
   BOHAI_YELLOW_SEA (7) / YELLOW_SEA (2).
2. **Province** — Guangdong (8), Fujian (5), Shandong (5), Zhejiang (3),
   Jiangsu (2), Guangxi (1), Tianjin (1), Hebei (1).
3. **Cluster size** — 1 (22 units) vs 2 (4 units).
4. **Positive-support quartile** — Q1–Q4 by the fixed cuts in §5
   (scouting metadata, EXTERNAL_REFERENCE_ONLY).
5. **Sensor/date vintage** — Sentinel-2 acquisition tertile within the
   2020 autumn window: E (early, 15 items) / M (mid, 24) / L (late, 23);
   all units are year-2020, so vintage degenerates to tertile (declared
   now to prevent a post-hoc year split).

Subgroups are descriptive; no subgroup-specific threshold or model
variant is permitted.

## 8. Spatial-unit bootstrap method

**Site-cluster bootstrap over the ecological-site clusters of the usable
cohort** (24 clusters expected): resample clusters with replacement
(`B = 10,000`, seed `20261208`, `numpy.default_rng`), recompute pooled
IoU/F1/precision/recall from cluster-level confusion sums, report 2.5 /
97.5 percentile CIs. Units inherit their cluster's draw (both members of
a 2-unit cluster are resampled together). Implemented as
`cluster_bootstrap()` in the analysis script; results also carry point
estimates. No pixel bootstrap, no cell-level i.i.d. bootstrap.

## 9. Missing-data policy

- A unit with no usable product (e.g. `CNA10K-R00227-C00072`, no landed
  2020 EO) is recorded **MISSING_NO_2020_EO** and excluded from every
  denominator (26-unit denominators shrink to usable units; the raw
  registry count 26 is always reported alongside).
- An item failing to load, failing QA, or with zero valid observations is
  recorded as an **EXCLUSION with reason** (never imputed, never silently
  dropped); per-unit and pooled results state their exact denominators.
- Zero-positive-support items (no CMSA_2020 positive pixel) are NOT
  excluded — the checkpoint must be evaluated on all landed S2 products
  (62 items expected); their contribution is reported through the pooled
  counts and the support quartile subgroup. This is a deliberate,
  pre-declared difference from the exploratory 16-cell holdout protocol
  (which evaluated positive-bearing items only).
- No imputation, no substitution from neighbouring cells, no Reserve or
  dev data fills a missing confirmation unit.

## 10. Honest-rejection policy (pre-declared failure conditions)

The confirmation is reported as **FAILED** (no post-hoc rescue, no
checkpoint substitution, no re-sweep, no threshold refit) if any of:

- **F1** registry or queue checksum mismatch / eval-cohort definition
  drift (n ≠ 26, role change, cluster-disjointness break);
- **F2** `stage_d_eval` leakage into the training queue or overlap with
  the 16-cell holdout or the Reserve;
- **F3** checkpoint / metrics / config SHA-256 mismatch vs §2;
- **F4** frozen-threshold or pad_hw mismatch vs §3/§4;
- **F5** preprocessing mismatch: train-item reproduction ≠ 481, or
  manifest-derived 30 m grid ≠ frozen label-support header grid on any
  unit;
- **F6** cohort sufficiency: > 5 of 26 units unusable →
  `FAILED_INSUFFICIENT_COHORT`; 3–5 unusable →
  `CONFIRMATION_INCOMPLETE` (executed but reported with exact exclusions);
  ≤ 2 → proceed (1 unit is pre-declared MISSING);
- **F7** any post-gate modification of the checkpoint, threshold,
  items list, or metric code before results are written (one-shot guard
  refuses re-runs).

Metric values themselves carry no pass/fail gate: whatever IoU/F1 the
frozen checkpoint achieves on the cohort is **the** confirmatory result,
reported verbatim with bootstrap CIs and subgroups. Failure of the
deliverable is a scientific finding, recorded as such.

## 11. Analysis script and gate mechanics

`scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py`:

- `--apply-selection` — applies the §1 rule to exploratory metrics only;
  prints the pick and the ranking.
- `--dry-run` — verifies registry/queue checksums, 26-unit definition,
  disjointness (eval ∩ holdout = ∅, eval ∩ Reserve = ∅, eval ∩ dev = ∅),
  product manifests + per-cell 30 m grid derivation, checkpoint/metrics/
  config checksums, threshold/pad parity, and the train-pool statistics
  reproduction path (481 dev samples). **No confirmation-label read, no
  inference.**
- gated `--execute` — requires env `SPARTINA_CONFIRMATORY_APPROVED=1`
  (one-time Owner approval); otherwise refuses with exit 2 and reads
  nothing. On approval: single pass over the 62 items, §6 metrics, §7
  subgroups, §8 bootstrap, writes results once, refuses re-runs.
- **Label-access self-check:** a process-wide `rasterio.open` audit hook
  logs every raster open; any open of a 26-unit label raster outside the
  gated path raises immediately; dry-run asserts zero such opens
  (verified 2026-12-08: 1,825 opens logged, 0 confirmation-label opens);
  the gated run writes the full audit to `LABEL_ACCESS_AUDIT.json` and
  reports confirmation-label opens as gated-only.

Dry-run evidence at freeze (2026-12-08):

```
registry: registry_document_checksum_recorded=e351270e…ae77bf3c9 (recomputed e351270e…ae77bf3c9)
disjointness: {"n_reserve_cells": 24, "n_holdout_cells": 16, "n_dev_units": 227, "all_disjoint": true}
selection: B_unet_k200_clu_s7_20261207 (branch PHASE_V_ONLY …, holdout_iou=0.1328, ties=[…s7…])
checkpoint checksum: VERIFIED 50c18825e4a1773c…, val_thr_frozen=0.4, pad_hw=[416, 416]
items: 62 S2 QA-passed over 25 units; missing units: ['CNA10K-R00227-C00072']
train-pool stats reproduction: n_samples=481 skipped=0 B2_mean=0.0717 B8_mean=0.1555
LABEL-AUDIT SELF-CHECK PASS: 1825 raster opens logged, 0 opens of 26-unit label rasters outside the gated path.
DRY-RUN PASS: manifests, checksums, disjointness, grids and preprocessing verified.
```

Gate refusal verified: `--execute` without the env prints `REFUSED…` and
exits 2.

## 12. Request for approval (to the Owner)

The protocol above is now frozen: selection rule, checkpoint bytes,
threshold, preprocessing, manifest, metrics, subgroups, bootstrap,
missing-data and rejection policies are all stated before any
confirmation label has been read by this protocol.

**Requested decision:** one-time approval to execute the confirmatory
evaluation exactly as pre-registered, by running
`SPARTINA_CONFIRMATORY_APPROVED=1 python scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py --execute`
(CPU-only). The script will (a) re-verify every frozen constant,
(b) evaluate the 62 items once, (c) write
`work/experiments_phase3/phase6_confirmatory_eval/RESULTS.json` +
`RESULTS.csv` + `LABEL_ACCESS_AUDIT.json`, and (d) refuse any further
run. Approval of the run does NOT authorize: threshold changes,
checkpoint swaps, additional seeds, subgroup-driven model revision, or
any use of the 26 units for development. The 16-cell holdout remains
exploratory regardless of the confirmation outcome; the Reserve stays
sealed.

*Freeze record: this document committed 2026-12-08 on
`reboot/spartina-earth-m2-7-repair`; sha256 of this file at gate time is
recorded inside RESULTS.json.*
