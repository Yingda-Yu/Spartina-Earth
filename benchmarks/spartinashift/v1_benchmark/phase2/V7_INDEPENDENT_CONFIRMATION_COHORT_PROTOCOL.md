# V7 INDEPENDENT CONFIRMATION COHORT PROTOCOL — 25-unit V7 cohort (PROPOSED_FROZEN)

**Status:** FROZEN protocol (Phase VIII P1). Written 2026-12-09, **before** any V7
model selection has touched this cohort, **before** any cohort label has been read,
**before** any inference on any cohort unit. Branch `reboot/spartina-earth-m2-7-repair`
(PR #22 OPEN — never merge). Python:
`/data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11`, `PYTHONPATH=src`.
CPU-only execution; no GPU, no model inference in protocol preparation.

**Cohort membership:** `V7_CONFIRMATION_COHORT_PROPOSED.json` in this directory
(sha256 `2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d`,
status `PROPOSED_FROZEN`; the freeze becomes final at this document's commit).
The cohort is derived **from recorded metadata only** — no label raster of any
protected cohort was opened, and no preliminary inference was run.

**Guarded instruments this cohort must never touch** (all machine-asserted, §9):

| # | protected set | n | authoritative record |
|---|---|---|---|
| 1 | development queue | 227 units | `work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json` (doc checksum `e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b`) |
| 2 | consumed stage_d_eval confirmation cohort | 26 units | registry V3 `eligibility.eval_eligibility` / queue `stage_d_eval_excluded` |
| 3 | exploratory 16-cell holdout + 1 val cell | 17 cells | `work/experiments_phase3/scaling_v2/holdout_freeze.json` (freeze sha `0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d`) |
| 4 | sealed P4 Reserve | 24 cells | `benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_RESERVE_CELLS.txt` |
| 5 | P5 GOLD candidate pool (superset of the 15 promoted GOLD annotation-queue sites) | 30 cells | `SPARTINASET_POOL_MANIFEST_V2.json`; promoted 15 asserted individually from `GOLD_NEW_CANDIDATE_REGISTRY.csv` + `GOLD_ANNOTATION_PROGRESS.csv` |
| 6 | legacy P1/P2 dev panel, P3 previously-evaluated test | 24 + 2 + 3 cells | pool manifest |
| 7 | A1-removed tiles touching Reserve geography | 2 cells | registry V3 `unit_funnel` |

The **26-unit stage_d_eval cohort is DEAD for any future selection or confirmation
use** regardless of whether its single gated confirmatory run has already executed:
it is burned for V7 by construction (this protocol asserts disjointness against it),
matching the registry freeze statement ("any reuse as a dev tuning signal voids the
cohort"). As of 2026-12-09 the gated one-shot run
(`work/experiments_phase3/phase6_confirmatory_eval/`) has not produced results yet;
its execution status does not change V7 obligations.

---

## 1. Candidate population — metadata-only enumeration

Universe: the recorded national scouting registry
`datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv` (2,933 CNA10K cells;
columns `geodata2015_pos_km2`, `cmssm2020_pos_km2`, `any_reference_positive`,
label provenance "GEODATA-SPARTINA-2015 (portal terms, read-only strata geometry);
CM-SSM-2020 (EXTERNAL_REFERENCE_ONLY, research comparison)"). Cell geometry from
`datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv` (`geometry_wkt_epsg4326`).
All numbers below are recorded metadata, re-derived byte-equal by the verification
script (§9).

Ledger:

| step | rule | cells |
|---|---|---|
| universe | V1 scouting registry | 2,933 |
| − protected | any cell in the §-header protected union | −268 |
| = free | never registered, never scouted into any pool | 2,665 |
| − no positive scouting record | keep `any_reference_positive = True` (recorded pos_km2 metadata) | 2,469 |
| = free + positively scouted | candidate cells | **196** |
| − ≤ 2 km from ANY protected cell | conservative cross-batch coupling, identical to the `TRAINING_QUEUE_V3` `queue_cluster_construction` rule (EPSG:4326→EPSG:3857, dwithin 2,000 m) | −152 |
| = isolated eligible cells | | **44** |
| → independent ecological-site clusters | union-find 2,000 m coupling among the 44 | **16 clusters** (sizes 1×7, 2×1, 3×3, 4×2, 5×1, 6×1, 7×1) |

The 196 positively-scouted free cells by province: Zhejiang 94, Fujian 37, Jiangsu 23,
Shandong 19, Guangdong 13, Shanghai 7, Guangxi 3; by segment: East_China_Sea 131,
Yellow_Sea 30, Bohai_Sea 19, South_China_Sea 16. After the 2 km isolation gate the
eligible population concentrates: Zhejiang (8 clusters), Shandong (3), Fujian (2),
Guangdong (3); segments EAST_CHINA_SEA 10, BOHAI_YELLOW_SEA 3, SOUTH_CHINA_SEA 3,
**YELLOW_SEA 0**. Jiangsu/Shanghai/Guangxi/Hebei/Tianjin/Liaoning contribute **zero**
eligible isolated clusters — every positively-scouted cell there lies within 2 km of a
protected cell. **Honest limitation:** the V7 cohort cannot reproduce the 26-unit
cohort's Jiangsu/Guangxi/Tianjin/Hebei geographic spread; cross-segment generalization
claims from the V7 confirmation are bounded accordingly (recorded as a subgroup caveat
in §7).

No eligible cell has landed EO (`sensor_availability = UNKNOWN_UNTIL_ACQUISITION_
PLANNING` for all): every cohort unit requires new 2020-window Sentinel-2 acquisition
(§8). All 25 cohort cells are P6 pretrain-pool members (§8 leakage guard).

## 2. Frozen construction rule (no sampling discretion)

1. Exclude every protected-set cell (list above; union = 351 cells).
2. Keep free cells with recorded positive scouting support
   (`any_reference_positive = True`).
3. Drop any remaining cell whose V2 polygon is within 2,000 m (EPSG:3857 polygon
   distance) of ANY protected cell — the same conservative independence view used to
   build `TRAINING_QUEUE_V3` clusters.
4. Union-find 2,000 m coupling among the remaining cells = independent ecological-site
   clusters (mirrors the 26-unit cohort's cluster semantics).
5. **Every eligible cluster enters the cohort, capped at 2 units per cluster**
   (mirrors the 26-unit cohort's maximum cluster size of 2). For clusters with > 2
   eligible cells, the 2 units are drawn by `numpy.random.default_rng(20261209).choice`
   over the lexicographically sorted member list. No cluster is hand-picked, re-weighted
   or dropped: the cohort is the entire eligible isolated population under the cap.
6. Stratification variable **`scouting_pos_km2_max = max(cmssm2020_pos_km2,
   geodata2015_pos_km2)`** (recorded metadata, EXTERNAL_REFERENCE_ONLY, never a
   training/evaluation label). Tertile cuts over the selected units, fixed now:
   **0.0315 / 0.2937 km²** → tertiles Q1 = 8, Q2 = 9, Q3 = 8 units.

## 3. The 25 cohort units (PROPOSED_FROZEN)

| # | unit_id | province | coastal_segment | cluster_id | elig. size | lon | lat | pos_cmssm2020 | pos_geodata2015 | pos_max | tertile | min dist to protected (km) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `CNA10K-R00391-C00132` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00391-C00132` | 1 | 119.96882 | 35.70909 | 0.0000 | 0.0225 | 0.0225 | Q1 | 14.32 |
| 2 | `CNA10K-R00410-C00151` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00410-C00151` | 1 | 122.44837 | 37.09461 | 0.0000 | 0.1053 | 0.1053 | Q2 | 11.03 |
| 3 | `CNA10K-R00413-C00121` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00413-C00121` | 4 | 119.09358 | 37.77653 | 0.0000 | 1.0314 | 1.0314 | Q3 | 10.82 |
| 4 | `CNA10K-R00414-C00121` | Shandong | BOHAI_YELLOW_SEA | `CNA10K-R00413-C00121` | 4 | 119.10995 | 37.86410 | 0.0000 | 0.4500 | 0.4500 | Q3 | 23.17 |
| 5 | `CNA10K-R00271-C00139` | Fujian | EAST_CHINA_SEA | `CNA10K-R00271-C00139` | 1 | 118.86850 | 25.03100 | 0.0000 | 0.0153 | 0.0153 | Q1 | 9.77 |
| 6 | `CNA10K-R00296-C00149` | Fujian | EAST_CHINA_SEA | `CNA10K-R00296-C00149` | 2 | 120.22629 | 27.12527 | 0.1169 | 0.0000 | 0.1169 | Q2 | 9.88 |
| 7 | `CNA10K-R00297-C00149` | Fujian | EAST_CHINA_SEA | `CNA10K-R00296-C00149` | 2 | 120.24181 | 27.21393 | 0.0000 | 0.0009 | 0.0009 | Q1 | 11.09 |
| 8 | `CNA10K-R00300-C00152` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00299-C00152` | 5 | 120.59036 | 27.43812 | 0.0000 | 0.0234 | 0.0234 | Q1 | 20.88 |
| 9 | `CNA10K-R00301-C00153` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00299-C00152` | 5 | 120.70694 | 27.51259 | 0.0000 | 0.0738 | 0.0738 | Q2 | 20.90 |
| 10 | `CNA10K-R00312-C00160` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00311-C00159` | 7 | 121.59681 | 28.38300 | 0.0991 | 2.3715 | 2.3715 | Q3 | 24.89 |
| 11 | `CNA10K-R00314-C00160` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00311-C00159` | 7 | 121.63113 | 28.55936 | 0.0000 | 0.2502 | 0.2502 | Q2 | 9.99 |
| 12 | `CNA10K-R00323-C00162` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00323-C00162` | 1 | 121.99249 | 29.32173 | 0.2508 | 0.5454 | 0.5454 | Q3 | 9.78 |
| 13 | `CNA10K-R00328-C00161` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00327-C00163` | 6 | 121.97850 | 29.77647 | 0.1958 | 1.3005 | 1.3005 | Q3 | 9.81 |
| 14 | `CNA10K-R00329-C00163` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00327-C00163` | 6 | 122.20264 | 29.83377 | 0.0000 | 0.0513 | 0.0513 | Q2 | 12.91 |
| 15 | `CNA10K-R00331-C00149` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00331-C00149` | 3 | 120.78859 | 30.21595 | 0.0000 | 0.1062 | 0.1062 | Q2 | 10.26 |
| 16 | `CNA10K-R00331-C00150` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00331-C00149` | 3 | 120.89241 | 30.20180 | 0.0000 | 0.0963 | 0.0963 | Q2 | 9.91 |
| 17 | `CNA10K-R00335-C00163` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00334-C00163` | 4 | 122.31161 | 30.36041 | 0.0000 | 0.0144 | 0.0144 | Q1 | 13.53 |
| 18 | `CNA10K-R00336-C00163` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00334-C00163` | 4 | 122.32991 | 30.44812 | 0.0226 | 0.4050 | 0.4050 | Q3 | 17.07 |
| 19 | `CNA10K-R00335-C00150` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00335-C00150` | 3 | 120.95973 | 30.55349 | 0.0000 | 0.4284 | 0.4284 | Q3 | 12.87 |
| 20 | `CNA10K-R00336-C00151` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00335-C00150` | 3 | 121.08097 | 30.62706 | 0.0869 | 0.0000 | 0.0869 | Q2 | 13.51 |
| 21 | `CNA10K-R00337-C00160` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00337-C00160` | 3 | 122.03619 | 30.58184 | 0.0771 | 0.3807 | 0.3807 | Q3 | 24.28 |
| 22 | `CNA10K-R00337-C00161` | Zhejiang | EAST_CHINA_SEA | `CNA10K-R00337-C00160` | 3 | 122.14024 | 30.56659 | 0.0000 | 0.0261 | 0.0261 | Q1 | 22.31 |
| 23 | `CNA10K-R00217-C00054` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00217-C00054` | 1 | 110.16750 | 20.88061 | 0.0000 | 0.0225 | 0.0225 | Q1 | 10.93 |
| 24 | `CNA10K-R00220-C00058` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00220-C00058` | 1 | 110.56192 | 21.13507 | 0.0000 | 0.0207 | 0.0207 | Q2 | 10.46 |
| 25 | `CNA10K-R00236-C00089` | Guangdong | SOUTH_CHINA_SEA | `CNA10K-R00236-C00089` | 1 | 113.62907 | 22.38994 | 0.0000 | 0.0342 | 0.0342 | Q2 | 22.83 |

**Composition:** 25 units / 16 independent ecological-site clusters (9 multi-cell
clusters capped at 2, 7 singletons); provinces Zhejiang 15, Shandong 4, Fujian 3,
Guangdong 3; segments EAST_CHINA_SEA 18, BOHAI_YELLOW_SEA 4, SOUTH_CHINA_SEA 3,
YELLOW_SEA 0; tertiles 8 / 9 / 8 at cuts 0.0315 / 0.2937 km²; minimum cell-to-protected
separation **9.770 km** (26-unit design floor for reference: ≥ 9.867 km). The unit
list above is verbatim from the checksummed artifact; the artifact additionally records
the 16 cluster definitions (eligible vs chosen cells), input checksums, and the
universe ledger.

## 4. Freeze rules

1. **Membership frozen BEFORE any V7 model selection on it.** The artifact is frozen
   now; this document's commit is the final freeze. From freeze forward, no membership
   change, substitution or extension is permitted; any change voids the cohort (F1).
2. **Labels never read.** Cohort label supports do not exist yet; when derived (§6
   ordering), they are written once and opened only inside the gated one-shot path.
   No exploratory statistic, index, patch or preview may be computed on cohort labels
   or on cohort EO.
3. **No preliminary inference.** No model runs on cohort EO before the frozen V7
   checkpoint exists and the gate is approved.
4. **Scouting metadata is EXTERNAL_REFERENCE_ONLY** (`pos_cmssm2020`, `pos_geodata2015`,
   `pos_max`): used for stratification and subgroup reporting only, never as a
   training/evaluation label, never as a selection signal.
5. Cohort cells must be **removed from any V7 self-supervised pretraining pool before
   pretraining begins** (all 25 are P6 members; unlabeled-EO leakage guard, §8).

## 5. Adapted preregistration (structure mirrors CONFIRMATORY_EVALUATION_PREREGISTRATION.md)

The Phase VI preregistration sections are carried over for the V7 cohort with the
following frozen semantics. Slots that can only be filled at V7 freeze time are
declared **now as rules**, not left to discretion:

- **§V7-1 Selection rule.** Candidate population P(V7) = every V7-family run
  directory satisfying ALL of: `metrics.json` with `status == "OK"`; the frozen V7
  architecture recipe (recorded in `SPARTINAFM_ARCHITECTURE_DECISION_V7.md` and the
  run config — fixed before any V7 confirmation); `ckpt.pt` present; trained
  exclusively on dev-queue units (227-unit queue checksum verified) with the V7
  cohort, stage_d_eval, holdout and Reserve exclusions asserted in the run config;
  evaluated on the exploratory 16-cell holdout under
  `freeze_sha256 == 0a064242…4773d`. Ranking is lexicographic on **exploratory
  evidence only**: (1) maximize pooled 16-cell-holdout IoU at the run's own frozen
  P2-val threshold; (2) tie → maximize P2-val positive-cell IoU; (3) tie → minimize
  final-epoch train loss; (4) tie → lexicographically smallest `run_id`. Exact
  equality |Δ| < 1e-12. **No criterion may be added, removed or re-weighted after
  cohort results exist.**
- **§V7-2 Frozen checkpoint + SHA.** At V7 freeze time (before any cohort label
  exists in readable form), the selected run's `ckpt.pt`, `metrics.json`,
  `config.json` SHA-256 + byte sizes, `git_sha`, `model_impl`, `n_params`,
  `n_train_items`, `pad_hw`, `epochs_run` are recorded into
  `work/experiments_phase3/phase7_v7_confirm/` freeze block (file created once at
  that moment; checksum mismatch at execution = **F3**).
- **§V7-3 Frozen threshold.** The selected checkpoint's own frozen P2-val threshold
  is the primary reporting threshold; a secondary 0.5 is computed alongside. No
  other threshold is reported from the cohort; no re-sweep or calibration on cohort
  data.
- **§V7-4 Frozen preprocessing.** Reproduces the selected run's training-time
  convention exactly (train-pool-only normalization stats via
  `TRAINING_QUEUE_V3.json` → `cluster_stratified_sample` → `compute_band_statistics`;
  per-cell 30 m analysis grid, 10 m aggregated down and never upsampled; ≥ 5/9
  sub-pixel validity; ≤ 0 → NaN; reflect-pad to the run's recorded `pad_hw`;
  eval mask = valid ∧ label-evaluable per CMSA-family occupancy semantics). A
  `--dry-run` verifies every element **without reading cohort labels** and asserts
  the manifest-derived 30 m grid equals the cohort label-support header grids.
- **§V7-5 Manifest.** Cohort EO products and label supports are enumerated from the
  acquisition export index derived from this artifact; per-unit product IDs and
  expected raster specs are appended to the freeze block when landed. S1 products
  are out of scope unless the frozen V7 checkpoint is multimodal by recorded
  config (modality scope fixed by the checkpoint, never post hoc).
- **§V7-6 Metric implementation.** Per-item and pooled metrics via
  `benchmarks/spartinashift/v1_benchmark/evaluate.py::per_cell_metrics` +
  pooled confusion sums (`pixel_area_m2 = 900.0`), `mean_per_item_iou` reported
  separately — identical convention to the Phase VI confirmation.
- **§V7-7 Pre-specified subgroups.** Coastal segment, province, cluster size (1 vs 2),
  scouting-support tertile (cuts §2), S2 acquisition tertile (E/M/L within the 2020
  autumn window). Descriptive only; no subgroup-specific threshold or model variant.
- **§V7-8 Bootstrap.** Site-cluster bootstrap over the cohort's ecological-site
  clusters (B = 10,000, seed = V7 freeze date as `YYYYMMDD`, `numpy.default_rng`),
  2.5/97.5 percentile CIs; units inherit their cluster's draw.
- **§V7-9 Missing-data policy.** A unit with no landed product after acquisition is
  recorded `MISSING_NO_EO` and excluded from every denominator (raw count 25 always
  reported alongside). Items failing QA or with zero valid observations are
  EXCLUSION-with-reason, never imputed, never substituted from neighbours, never
  filled from any protected set. Zero-positive-support items are NOT excluded.
- **§V7-10 Honest-rejection conditions (pre-declared).** The V7 confirmation is
  **FAILED** (no rescue, no substitution, no re-sweep) if any of:
  - **F1** cohort definition drift (artifact checksum mismatch, membership change,
    cluster-structure break, n ≠ 25) or any protected-set checksum drift;
  - **F2** leakage: any cohort unit overlapping (ID or ≤ 2 km geometry) any
    protected set, or any cohort cell found in V7 pretraining/training data;
  - **F3** checkpoint / metrics / config SHA-256 mismatch vs §V7-2;
  - **F4** frozen-threshold or pad mismatch vs §V7-3/§V7-4;
  - **F5** preprocessing mismatch: train-item reproduction ≠ frozen record, or
    manifest-derived 30 m grid ≠ cohort label-support header grid on any unit;
  - **F6** cohort sufficiency: > 5 of 25 units unusable → `FAILED_INSUFFICIENT_
    COHORT`; 3–5 unusable → `CONFIRMATION_INCOMPLETE` (executed, exclusions
    reported); ≤ 2 → proceed;
  - **F7** any post-gate modification of checkpoint, threshold, item list, or metric
    code before results are written (one-shot guard refuses re-runs).

  Metric values carry no pass/fail gate: whatever IoU/F1 the frozen V7 checkpoint
  achieves is **the** confirmatory result, reported verbatim with CIs and subgroups.
- **§V7-11 One-shot ledger.** Gated execution requires env `SPARTINA_V7_CONFIRM_
  APPROVED=1` (one-time Owner approval); results written **once** to
  `work/experiments_phase3/phase7_v7_confirm/RESULTS.json` + `RESULTS.csv` +
  `LABEL_ACCESS_AUDIT.json`; re-runs refused. A rasterio-open audit hook (same
  mechanism as the Phase VI script) proves cohort label rasters are opened only
  inside the gated path. Gate refusal without the env must be verified before any
  acquisition order is placed.

## 6. Execution ordering (binding)

1. Cohort freeze (this commit) → no further cohort changes.
2. V7 development continues on the 227-unit dev queue + exploratory 16-cell holdout
   + P2-val ONLY (already-frozen instruments).
3. V7 freeze: §V7-2/§V7-3/§V7-4 constants recorded once.
4. Cohort EO acquisition (§8) — Owner approval required; executed after step 3.
5. Cohort label-support derivation (Stage D label-support v1 semantics, same
   programmatic path as `stage_d`), written once, never opened for selection.
6. Gated one-shot evaluation (§V7-11), results written once.
7. `scripts/benchmarks/spartinashift/verify_phase8_confirmation_cohort.py` re-run at
   execution time must still PASS (F1 otherwise).

## 7. Machine-checkable disjointness assertion

`scripts/benchmarks/spartinashift/verify_phase8_confirmation_cohort.py` (metadata
only; opens no raster, reads no label) verifies: artifact checksum + input checksums;
protected-set re-derivation (sizes 227 / 26 / 16+1 / 24 / 30 / 24 / 2 / 3 / 2);
ID-level disjointness against every protected set including the 15 promoted GOLD
cells; ≥ 2 km geometric separation from all 351 protected cells (observed minimum
**9.770 km**); byte-equal re-derivation of the membership from recorded metadata
(universe 2,933 → free 2,665 → positively scouted 196 → ≤2 km drop 152 → eligible
44 → 16 clusters → seed-20261209 capped selection); cluster cap ≤ 2; tertile cuts
reproduction. Run 2026-12-09 at protocol preparation:

```
VERIFY PASS: V7 confirmation cohort (25 units / 16 clusters) is disjoint from ALL
protected sets at ID level and > 2 km at geometry level; membership reproduces
byte-equal from recorded metadata; labels never read; no inference performed.
```

All 58 assertions PASS, 0 FAIL (sections A1–A6, B1–B7, C0–C4, D1–D2, E1–E5, F1–F5,
G1–G2, including per-file checksum and per-protected-set disjointness lines).
Exit code 0.
The script is re-run (must still PASS) at protocol finalization and at §6 step 7;
any FAIL is an immediate F1 honest-rejection condition.

## 8. EO acquisition budget statement + P6 leakage guard

- **No EO has been acquired, ordered or purchased by this protocol.** Every cohort
  unit requires new 2020-window Sentinel-2 acquisition (three-tertile E/M/L plan
  mirroring Stage D conventions; QA gates unchanged; 10 m SR 4-band B2/B3/B4/B8
  primary; S1 pairing optional per Stage D pairing rules).
- Any acquisition must fit **within the existing authorized cumulative budgets**
  (Stage D acquisition budget instruments and the repo's standing M0/M1 constraints);
  **anything beyond those budgets requires a separate, explicit Owner approval
  requested before any order is placed** — recorded here as a standing gate, not as
  an approval. Expected scale (25 units × up to 3 S2 slots ≈ ≤ 75 products, order
  ~3–4 GB) is comparable to the Stage D batch per-unit cost but is a **new spend
  class** and is therefore NOT covered by any prior approval.
- **P6 leakage guard:** all 25 cohort cells are members of
  `P6_UNLABELED_PRETRAIN_POOL` (2,850 cells). Before any V7 self-supervised
  pretraining begins, these 25 cells (and their clusters' eligible cells, to be
  conservative: all 44 isolated eligible cells) must be removed from the V7
  pretraining pool; the removal list is the artifact's `clusters[].eligible_cells`.
  Training/inference on cohort EO before the gate voids the cohort (F2/F7).

## 9. Request for approval (to the Owner)

1. **Approve cohort freeze** as PROPOSED_FROZEN → FROZEN at this commit (no spend,
   no acquisition, no label read).
2. Separate decision, later: authorize cohort EO acquisition within existing
   authorized cumulative budgets (or explicitly enlarge the budget). Not requested
   by this document.
3. Separate decision, later: one-time gate `SPARTINA_V7_CONFIRM_APPROVED=1` for the
   §V7-11 one-shot evaluation, only after §6 steps 3–5 are complete and verified.

*Freeze record: written 2026-12-09 on `reboot/spartina-earth-m2-7-repair`; cohort
artifact `V7_CONFIRMATION_COHORT_PROPOSED.json` sha256
`2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d` (pinned inside
the verification script); verification script PASS recorded above.*
