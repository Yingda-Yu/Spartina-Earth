# SpartinaFM V7 Scaling Study — FINAL Scientific Analysis (Phase VIII P1 V7)

Generated: 2026-12-10T14:54:48.912700+00:00  |  Analysis: FINAL reconciliation + independent verification  |  Supersedes the stale PARTIAL report/statistics generated while only k=50/k=100 existed.

Runner: `scripts/benchmarks/spartinashift/run_phase8_v7_scaling.py`; finalizer: `scripts/benchmarks/spartinashift/phase8_v7_scaling_finalize.py`. Machine-readable: `V7_SCALING_RESULTS.csv`, `work/experiments_phase3/phase8_runs/V7_SCALING_STATS.json`, `V7_SCALING_RUN_RECONCILIATION.json`, and `V7_SCALING_PREDICTION_RECOMPUTE.json` (all paths relative to repo root).

**Final status: COMPLETE MATRIX — 86 expected logical jobs, 86 evaluation-complete; 15 REUSED_VERIFIED + 71 new OK; missing=0, status-not-OK=0, quarantined=0, evaluation-incomplete=0.** No retraining was performed in this final pass and no GPU job was launched.

## 1. Exact run reconciliation

All k=50/150/200 cells use seeds {42, 17, 2026, 7, 123}. At k=100 the five Phase VII runs per arm are reused without retraining; V7-B/E add seeds {3, 11, 77, 999, 31337}; and the variance grid adds 8 runs per arm (c=42 with i={17,2026,7,123}, c=17 with i={42,2026,7,123}; diagonal c=i=42/17 reuses the corresponding s-run).

| arm | k=50 | k=100 | k=150 | k=200 | arm total |
|---|---|---|---|---|---|
| V7-B | 5 OK | 5 reused-verified + 13 OK | 5 OK | 5 OK | 33 |
| V7-D | 5 OK | 5 reused-verified | 5 OK | 5 OK | 20 |
| V7-E | 5 OK | 5 reused-verified + 13 OK | 5 OK | 5 OK | 33 |

Kind totals: `reused_k100_phase7`=15; `tier_k50`=15; `tier_k150`=15; `tier_k200`=15; `k100_extra_seed`=10; `variance_decomposition`=16.

**Training vs evaluation completion.** Every expected directory has `config.json`, `ckpt.pt`, non-empty training history and `epochs_run>0` (86/86 training-complete by these artifacts). Every run also has `metrics.json` parsing with `status=OK`, exactly 36 prediction GeoTIFFs, 36 per-product metric rows across 16 cells, and a frozen-threshold pooled IoU (86/86 evaluation-complete). All 86 have small-patch records and post-hoc PR/threshold/region extras (71 embedded in new metrics; 15 separate phase8 post-hoc JSON files for reused runs).

Seventy-nine runs have a distinct native `holdout.thr05` block. The other seven have `val_thr_frozen=0.5`, so the implementation's dictionary deduplicates `thr_frozen` and `thr05`; their exact 0.5 results are present in the post-hoc sweep/PR point and are used in the CSV. This is not missing evaluation. No `.incomplete-*` directories or scheduler quarantine entries exist, and there are no unexpected extra directories matching the expected `V7[BDE]_k...` matrix.

## 2. Independent numerical verification

- All 86 frozen-threshold pooled IoUs were rebuilt from the 36 per-product TP/FP/FN rows: maximum absolute difference vs `metrics.json` = **0.000e+00**.
- Phase VII audit `eac23bf` / `PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md`: all 15 reused B/D/E k=100 runs match the saved-GeoTIFF recomputation exactly (15/15). The audit covered 25 V7 runs including A/C and reported no FAIL.
- This final pass additionally read saved prediction GeoTIFFs on CPU for 24 runs: all 15 reused + 8 randomly sampled new runs (V7B_k100_c17_i2026, V7B_k100_c17_i7, V7B_k100_c42_i2026, V7B_k100_s31337, V7B_k50_s7, V7E_k100_c17_i2026, V7E_k100_s3, V7E_k200_s17) plus the explicitly targeted k200/B/s42 point. Pass=True; maximum |ΔIoU| = **0.000e+00**; 0 missing tifs, 0 band-2 inconsistencies, 0 geometry failures. No model inference was needed (band-1 probabilities were saved).
- All metrics carry the same holdout freeze `0a064242f1562381...`; cross-arm dataset-checksum identity within every (k, cohort seed) passed: **True**; recorded matched-unit/pair counts equal metadata recomputation: **True**.

## 3. Cohort and geographic support — do not conflate units

Definitions used below: **cell** = a 10 km spatial analysis/evaluation unit; **queue ecological cluster** = the 2 km union-find ecological-site coupling cluster (`queue_cluster_id`, 44 clusters in the 227-unit dev queue) used by the stratified sampler; **province/coastal segment** = dev-queue geographic fields. The 16 holdout cells are outside that dev queue, so they have no `queue_cluster_id` and no coherent province field in the available artifacts.

| k | matched units per cohort seed | ecological clusters (matched) | provinces | coastal segments | observation pairs |
|---|---|---|---|---|---|
| 50 | 47–50 | 42–44 | 9–9 | 4–4 | 115–126 |
| 100 | 94–98 | 44–44 | 9–9 | 4–4 | 234–245 |
| 150 | 142–145 | 44–44 | 9–9 | 4–4 | 352–357 |
| 200 | 189–192 | 44–44 | 9–9 | 4–4 | 469–475 |

Every tier spans essentially the SAME geographic breadth: 9 provinces, 4 coastal sea segments and all 44 ecological clusters (k=50 matched subsets retain 42–44). Increasing k therefore increases sampling density WITHIN the same development geography; it does **not** add new provinces, new sea regions or held-out ecological clusters. For the five base seeds the selected k=50⊂k=100⊂k=150⊂k=200 nesting audit remains fully nested (COHORT_AUDIT.json); pair-restricted matched subsets inherit nesting.

Holdout support: **16 cells / 36 products**, all runs on the identical item set (True). Positive-pixel counts from per-item TP+FN are identical across all runs (distinct totals: [51109]); the reference total is 51,109 positive pixels. Calibration records 4,084,366 evaluated pixels (1.25% positive). PC connected-component geometry totals across runs = [734] (rebuilt per run from the cached reference geometry; the per-run counts are used as recorded). Frozen region tags:

| holdout region tag | cells | products | positive pixels |
|---|---|---|---|
| Bohai_Sea | 1 | 3 | 2,740 |
| East_China_Sea | 3 | 6 | 5,329 |
| Jiangsu | 2 | 6 | 2,875 |
| South_China_Sea | 6 | 12 | 1,474 |
| Yellow_Sea | 3 | 8 | 38,257 |
| Zhejiang | 1 | 1 | 434 |

These six tags mix sea regions (Bohai/Yellow/East China/South China) with province names (Jiangsu/Zhejiang) exactly as frozen by FHS provenance. They are NOT six provinces and NOT independent ecological site clusters. Holdout ecological-cluster and province counts are therefore **NOT_COMPUTABLE_FROM_ARTIFACTS**; no number is invented.

**Bootstrap semantics.** All confidence intervals below resample the 16 holdout **spatial cells** with replacement, retaining all products per cell; this is a *cell bootstrap*, not an ecological-site-cluster bootstrap and not a province/segment bootstrap. A training-site ecological-cluster bootstrap would require resampling the 44 `queue_cluster_id` groups and retraining, which was not done. The cell CI conditions on the observed trained runs and captures evaluation-cell composition only; it does NOT resample initialization/cohort seeds. This distinction matters because a paired seed test and a cell-bootstrap CI answer different questions and can disagree.

## 4. Headline performance (pooled holdout IoU, per-run val-frozen threshold)

| arm | k | n (all s-runs) | mean | median | SD | range | base-5 mean ± SD | cell-bootstrap 95% CI (all n) |
|---|---|---|---|---|---|---|---|---|
| V7-B | 50 | 5 | 0.0948 | 0.0982 | 0.0276 | 0.0564–0.1298 | 0.0948 ± 0.0276 | [0.0577, 0.1405] |
| V7-B | 100 | 10 | 0.1564 | 0.1703 | 0.0639 | 0.0397–0.2276 | 0.1830 ± 0.0237 | [0.0603, 0.2393] |
| V7-B | 150 | 5 | 0.1094 | 0.1393 | 0.0687 | 0.0259–0.1880 | 0.1094 ± 0.0687 | [0.0608, 0.2141] |
| V7-B | 200 | 5 | 0.1043 | 0.1120 | 0.0502 | 0.0399–0.1690 | 0.1043 ± 0.0502 | [0.0651, 0.1447] |
| V7-D | 50 | 5 | 0.1273 | 0.1378 | 0.0422 | 0.0769–0.1674 | 0.1273 ± 0.0422 | [0.0653, 0.1721] |
| V7-D | 100 | 5 | 0.1343 | 0.1323 | 0.0296 | 0.0899–0.1699 | 0.1343 ± 0.0296 | [0.0733, 0.1878] |
| V7-D | 150 | 5 | 0.1352 | 0.1029 | 0.0951 | 0.0456–0.2557 | 0.1352 ± 0.0951 | [0.0809, 0.2116] |
| V7-D | 200 | 5 | 0.2653 | 0.2560 | 0.0980 | 0.1485–0.4199 | 0.2653 ± 0.0980 | [0.0665, 0.3167] |
| V7-E | 50 | 5 | 0.0439 | 0.0361 | 0.0352 | 0.0076–0.1006 | 0.0439 ± 0.0352 | [0.0260, 0.0802] |
| V7-E | 100 | 10 | 0.1365 | 0.1240 | 0.0863 | 0.0214–0.3211 | 0.1631 ± 0.1097 | [0.0572, 0.1992] |
| V7-E | 150 | 5 | 0.0827 | 0.0796 | 0.0582 | 0.0240–0.1779 | 0.0827 ± 0.0582 | [0.0551, 0.1456] |
| V7-E | 200 | 5 | 0.1353 | 0.1841 | 0.0948 | 0.0201–0.2356 | 0.1353 ± 0.0948 | [0.0473, 0.1796] |

Only B/E at k=100 have n=10 in the 'all s-runs' columns; every base-5 column uses exactly {42,17,2026,7,123}, so the base-5 series is the apples-to-apples scaling comparison. In particular, V7-B k=100 is 0.1830 ± 0.0237 on the five Phase VII seeds but 0.1564 ± 0.0639 after adding the five new paired seeds. V7-E k=100 is 0.1631 ± 0.1097 (base 5) and 0.1365 ± 0.0863 (all 10).

### 4.1 Seed-matched architecture contrasts

Δ = V7-B − comparator on the same seed; exact two-sided Wilcoxon on signed ranks and exact two-sided binomial sign test; CI is the paired 16-cell bootstrap described above.

| contrast | k | n | mean Δ | median Δ | W/L | Wilcoxon p | sign p | dz | Δ cell 95% CI |
|---|---|---|---|---|---|---|---|---|---|
| V7-B vs V7-E | 50 | 5 | +0.0508 | +0.0559 | 4/1 | 0.125 | 0.375 | 1.573 | [+0.0221, +0.0784] |
| V7-B vs V7-D | 50 | 5 | -0.0325 | -0.0330 | 1/4 | 0.3125 | 0.375 | -0.614 | [-0.0643, +0.0198] |
| V7-B vs V7-E | 100 | 10 | +0.0199 | -0.0120 | 4/6 | 1.0 | 0.753906 | 0.2 | [-0.0016, +0.0464] |
| V7-B vs V7-E (Phase VII base 5) | 100 | 5 | +0.0199 | -0.0008 | 2/3 | 1.0 | 1.0 | 0.171 | [-0.0048, +0.0466] |
| V7-B vs V7-D | 100 | 5 | +0.0487 | +0.0307 | 5/0 | 0.0625 | 0.0625 | 1.879 | [-0.0189, +0.1351] |
| V7-B vs V7-D (Phase VII base 5) | 100 | 5 | +0.0487 | +0.0307 | 5/0 | 0.0625 | 0.0625 | 1.879 | [-0.0189, +0.1351] |
| V7-B vs V7-E | 150 | 5 | +0.0268 | +0.0255 | 3/2 | 0.4375 | 1.0 | 0.454 | [-0.0030, +0.0743] |
| V7-B vs V7-D | 150 | 5 | -0.0257 | +0.0364 | 3/2 | 0.8125 | 1.0 | -0.158 | [-0.0418, +0.0187] |
| V7-B vs V7-E | 200 | 5 | -0.0310 | -0.0188 | 2/3 | 0.625 | 1.0 | -0.401 | [-0.0542, +0.0224] |
| V7-B vs V7-D | 200 | 5 | -0.1610 | -0.1270 | 1/4 | 0.125 | 0.375 | -1.18 | [-0.2020, -0.0002] |

The pre-declared attainable exact two-sided Wilcoxon minimum is 0.0625 at n=5 and 0.001953 (reported 0.002) at n=10; the sign-test floor at 5/0 is also 0.0625. Thus 5/5 seed unanimity still cannot yield p<0.0625 at n=5. A cell-bootstrap interval excluding zero is NOT significant evidence about training-seed generalization; it only says the evaluated cell composition supports a positive pooled difference conditional on these trained models.

### 4.2 Within-arm paired changes as k changes (base seeds only)

| arm | contrast | mean Δ IoU | W/L | Wilcoxon p | sign p |
|---|---|---|---|---|---|
| V7-B | 100−50 | +0.0883 | 5/0 | 0.0625 | 0.0625 |
| V7-B | 200−50 | +0.0095 | 3/2 | 0.8125 | 1.0 |
| V7-B | 150−100 | -0.0736 | 0/5 | 0.0625 | 0.0625 |
| V7-B | 200−150 | -0.0052 | 3/2 | 1.0 | 1.0 |
| V7-D | 100−50 | +0.0070 | 4/1 | 0.4375 | 0.375 |
| V7-D | 200−50 | +0.1380 | 4/1 | 0.125 | 0.375 |
| V7-D | 150−100 | +0.0008 | 3/2 | 1.0 | 1.0 |
| V7-D | 200−150 | +0.1301 | 4/1 | 0.125 | 0.375 |
| V7-E | 100−50 | +0.1192 | 4/1 | 0.125 | 0.375 |
| V7-E | 200−50 | +0.0913 | 4/1 | 0.125 | 0.375 |
| V7-E | 150−100 | -0.0805 | 1/4 | 0.125 | 0.375 |
| V7-E | 200−150 | +0.0526 | 3/2 | 0.4375 | 1.0 |

![Mean IoU vs k](v7_scaling_figs/iou_vs_k.png)

![Paired architecture deltas](v7_scaling_figs/paired_delta_vs_k.png)

## 5. k=100 variance decomposition — cohort selection vs initialization

### V7-B

Complete 2×5 grid, 10 runs. Grand mean 0.1682; cohort-seed means c42=0.1513, c17=0.1851 (|difference| 0.0338); init-seed means i42=0.1774, i17=0.1080, i2026=0.1491, i7=0.2894, i123=0.1171 (range 0.1813). Within-cohort init SD: c42=0.0755, c17=0.0782; SD across all 10=0.0746.

ANOVA-style moment estimates (df cohort/init/residual = 1/4/4): cohort raw=+0.000346, init raw=+0.004778, residual=0.001128. After non-negative clipping, shares = cohort **5.5%**, init **76.4%**, residual(interaction+run noise) **18.0%**.

For V7-B the descriptive attribution is dominated by initialization (76.4% clipped share), not cohort selection (5.5%), with 18.0% residual. This is an estimate from only two cohort levels and one run per cell, not a precise or significance-tested variance share.

Paired across the five init seeds, c17−c42 mean +0.0338, 3/2 positive/negative, exact Wilcoxon p=0.3125, sign p=1.0 (n=5; minimum 0.0625). This tests the two sampled cohort seeds, not a population of cohorts.

### V7-E

Complete 2×5 grid, 10 runs. Grand mean 0.1232; cohort-seed means c42=0.1061, c17=0.1404 (|difference| 0.0343); init-seed means i42=0.0924, i17=0.1331, i2026=0.1526, i7=0.0700, i123=0.1681 (range 0.0981). Within-cohort init SD: c42=0.0531, c17=0.0741; SD across all 10=0.0634.

ANOVA-style moment estimates (df cohort/init/residual = 1/4/4): cohort raw=-0.000400, init raw=-0.000784, residual=0.004943. After non-negative clipping, shares = cohort **0.0%**, init **0.0%**, residual(interaction+run noise) **100.0%**.

Both raw V7-E cohort and init estimates are negative because their mean squares are below the residual mean square; clipping them to zero yields the 0%/0%/100% display. This does **not** mean initialization or cohort sampling has no effect: the observed init-seed means range 0.0700–0.1681 and within-cohort init SDs are 0.053/0.074. It means this small unreplicated design cannot separate those components from interaction/noise.

Paired across the five init seeds, c17−c42 mean +0.0343, 3/2 positive/negative, exact Wilcoxon p=0.625, sign p=1.0 (n=5; minimum 0.0625). This tests the two sampled cohort seeds, not a population of cohorts.

Standard s-runs couple cohort and init seed; their across-seed SDs in §4 therefore conflate both sources. Only this k=100 grid separates them, and only descriptively.

![Variance decomposition](v7_scaling_figs/variance_decomposition.png)

## 6. Threshold, PR, positive predictions and collapse checks

All values below are means over the five base seeds per arm/k. `frozen` uses each run's threshold selected on the 3 P2 fusion validation items (never the holdout); 0.50 and the 0.30–0.70 sweep are exploratory fixed holdout analyses. The sweep must not be used to choose a new operating point from this holdout. PR summaries come from the recorded 19-point pooled threshold grid (0.05–0.95 step 0.05); AP is step-wise and AUC is trapezoidal on that coarse grid, not a full continuous-PR integration. Saved GeoTIFF band-1 probabilities permit finer PR recomputation, but no such extra curve is claimed here.

| arm | k | frozen IoU | IoU@0.50 | IoU@0.30 | IoU@0.40 | IoU@0.60 | IoU@0.70 | PR AP | pos-pred frac frozen | pos-pred frac 0.50 |
|---|---|---|---|---|---|---|---|---|---|---|
| V7-B | 50 | 0.0948 | 0.0851 | 0.1080 | 0.1043 | 0.0426 | 0.0057 | 0.1152 | 2.33% | 0.64% |
| V7-B | 100 | 0.1830 | 0.1892 | 0.1689 | 0.1904 | 0.1063 | 0.0269 | 0.2489 | 1.66% | 1.02% |
| V7-B | 150 | 0.1094 | 0.1185 | 0.1299 | 0.1282 | 0.0916 | 0.0285 | 0.1868 | 0.44% | 0.68% |
| V7-B | 200 | 0.1043 | 0.1303 | 0.1483 | 0.1496 | 0.0882 | 0.0264 | 0.1844 | 1.42% | 0.76% |
| V7-D | 50 | 0.1273 | 0.1001 | 0.1305 | 0.1305 | 0.0488 | 0.0077 | 0.1408 | 1.87% | 0.79% |
| V7-D | 100 | 0.1343 | 0.1439 | 0.1711 | 0.1716 | 0.0976 | 0.0395 | 0.2080 | 1.13% | 0.80% |
| V7-D | 150 | 0.1352 | 0.1617 | 0.1794 | 0.1770 | 0.1333 | 0.0913 | 0.2350 | 0.45% | 1.06% |
| V7-D | 200 | 0.2653 | 0.2631 | 0.2707 | 0.2737 | 0.2392 | 0.1865 | 0.4146 | 0.82% | 0.77% |
| V7-E | 50 | 0.0439 | 0.0365 | 0.0648 | 0.0512 | 0.0271 | 0.0089 | 0.0630 | 0.65% | 1.60% |
| V7-E | 100 | 0.1631 | 0.1951 | 0.1432 | 0.1754 | 0.1705 | 0.1010 | 0.2450 | 7.88% | 8.48% |
| V7-E | 150 | 0.0827 | 0.1042 | 0.1172 | 0.1129 | 0.0867 | 0.0428 | 0.1295 | 0.29% | 0.72% |
| V7-E | 200 | 0.1353 | 0.1540 | 0.1808 | 0.1750 | 0.0908 | 0.0476 | 0.2253 | 0.60% | 0.61% |

Label positive fraction is fixed at 1.25%. Positive-prediction fractions stay far below an all-positive collapse regime and above an all-zero regime for the protocol; per-run min/max and precision/recall are in the CSV/JSON. As Phase VII's audit showed, under pooled IoU an all-negative predictor scores 0 and an all-positive predictor scores about the base rate (~0.0125), so collapse cannot explain the observed differences. Threshold sensitivity is substantial in several runs; frozen-vs-0.50 differences are reported rather than hidden.

![Threshold sensitivity](v7_scaling_figs/threshold_sensitivity.png)

![PR AP summary](v7_scaling_figs/pr_ap_vs_k.png)

![PR curves](v7_scaling_figs/pr_curves.png)

## 7. Small-patch object recall and boundary F1

These metrics ARE computed and recorded for every run at its frozen threshold. Object recall = fraction of reference connected components with ≥50% of their pixels predicted positive, micro-averaged over components; boundary F1 uses 1-pixel and 2-pixel tolerance and is averaged over positive-bearing products. `min detectable area` in the runner is the lower bound of the first area bin containing ANY detected component (bins 0–0.1, 0.1–0.5, 0.5–1, 1–5, >5 ha), not a rigorous detection limit. Per-size-bin recalls are in STATS.json; no native-resolution claim is made (30 m reference grid).

| arm | k | object recall overall | boundary F1@1px | boundary F1@2px | recorded min-area bin lower bound(s), ha |
|---|---|---|---|---|---|
| V7-B | 50 | 28.96% | 0.1246 | 0.1503 | 0.0 |
| V7-B | 100 | 27.22% | 0.1434 | 0.1708 | 0.0 |
| V7-B | 150 | 13.05% | 0.1303 | 0.1581 | 0.0 |
| V7-B | 200 | 22.26% | 0.1238 | 0.1510 | 0.0,0.1 |
| V7-D | 50 | 31.14% | 0.1459 | 0.1732 | 0.0 |
| V7-D | 100 | 25.97% | 0.1474 | 0.1705 | 0.0 |
| V7-D | 150 | 13.57% | 0.1324 | 0.1524 | 0.0 |
| V7-D | 200 | 24.03% | 0.1752 | 0.1993 | 0.0 |
| V7-E | 50 | 6.02% | 0.0731 | 0.0920 | 0.0 |
| V7-E | 100 | 17.19% | 0.1074 | 0.1312 | 0.0 |
| V7-E | 150 | 6.54% | 0.1019 | 0.1229 | 0.0,0.5 |
| V7-E | 200 | 12.94% | 0.1112 | 0.1323 | 0.0 |

## 8. Training and inference cost

| arm | k | params | s/epoch median (range) | train cumulative s median | inference s/tile median | recorded peak alloc GiB max (inference) | wall s median |
|---|---|---|---|---|---|---|---|
| V7-B | 50 | 2477921 | 1.1718 (1.0051–1.6077) | 47.9 | 0.0153 | 0.292 | 135.8 |
| V7-B | 100 | 2477921 | 2.1564 (1.8256–2.9692) | 87.3 | 0.015 | 0.292 | 220.2 |
| V7-B | 150 | 2477921 | 3.0769 (2.6718–3.1974) | 124.5 | 0.0147 | 0.292 | 327.7 |
| V7-B | 200 | 2477921 | 4.4179 (4.0615–5.1256) | 178.1 | 0.015 | 0.292 | 438.6 |
| V7-D | 50 | 14344372 | 1.2564 (1.1615–1.7205) | 51.3 | 0.0142 | 0.295 | 138.6 |
| V7-D | 100 | 14344372 | 2.2615 (1.9872–2.6308) | 91.4 | 0.0147 | 0.295 | 210.0 |
| V7-D | 150 | 14344372 | 2.9641 (2.9538–3.3667) | 119.5 | 0.0136 | 0.295 | 317.2 |
| V7-D | 200 | 14344372 | 4.7846 (4.5487–5.0436) | 192.6 | 0.015 | 0.295 | 448.0 |
| V7-E | 50 | 14337617 | 0.9846 (0.8359–1.4103) | 41.5 | 0.0153 | 0.286 | 130.0 |
| V7-E | 100 | 14337617 | 1.6923 (1.4538–1.9564) | 70.1 | 0.0142 | 0.286 | 190.2 |
| V7-E | 150 | 14337617 | 2.1769 (2.0103–2.4256) | 88.3 | 0.0131 | 0.286 | 284.3 |
| V7-E | 200 | 14337617 | 3.2872 (3.1–3.5359) | 132.5 | 0.0139 | 0.286 | 383.7 |

Epochs run and full ranges are in STATS.json/CSV. The recorded ~0.29 GiB peak is an **inference/evaluation-period** peak: `v7_deep_train` resets CUDA peak statistics immediately before holdout inference, and the later `vram_peak_alloc_gb_run` read occurs after that reset. A separate training-period VRAM peak is **NOT_RECORDED** and is not inferred. Inference is ~0.013–0.015 s/tile median. Wall seconds are NOT strictly comparable across the reused/new boundary: new phase8 wall includes data loading and the in-process post-hoc PR/sweep pass, whereas phase7 wall excludes the separately scheduled phase8 post-hoc job. s/epoch, cumulative train seconds and s/tile are the cleaner cost comparisons.

## 9. Four separate claims — verdicts

### (a) Mean performance improvement — **NOT SUPPORTED for V7-B; V7-D shows a late k200 gain (exploratory, not a monotone law)**

Base-5 means V7-B: k50 0.0948, k100 0.1830, k150 0.1094, k200 0.1043; V7-E: 0.0439, 0.1631, 0.0827, 0.1353; V7-D: 0.1273, 0.1343, 0.1352, 0.2653. B and E peak at k100 and then fall; D increases monotonically in mean at every tier, with most of the gain at k200 (k200−k150 paired +0.1301, 4/1, Wilcoxon p=0.125). B−E paired means at k50/100(all10)/150/200 are +0.0508/+0.0199/+0.0268/-0.0310 with W/L 4/1, 4/6, 3/2, 2/3; exact Wilcoxon p=0.125/1.0/0.4375/0.625. B−D is +0.0487 at k100 (5/0, p=0.0625) but -0.1610 at k200 (1/4, p=0.125). Therefore V7-B's advantage over the deployed U-Net is not statistically established and its C5 advantage over C4 reverses at k150/k200 (k150 mean delta is sign-mixed 3/2 despite a negative mean). There is no arm-general monotone scaling law: D's late rise is the sole monotone mean series and remains exploratory with n=5. Lower seed variance is NOT inferred from a higher mean.

### (b) Reduced training variance — **NOT SUPPORTED**

Across-run SD (base 5) for B at k50/100/150/200 = 0.0276/0.0237/0.0687/0.0502; D = 0.0422/0.0296/0.0951/0.0980; E = 0.0352/0.1097/0.0582/0.0948. There is no monotone variance reduction; B k200 SD exceeds B k50 SD and D/E are noisiest at k200/k100. The k100 decoupled grid descriptively attributes B variance mostly to initialization (clipped 76.4%; cohort 5.5%, residual 18.0%), whereas E's cohort/init moment estimates are negative and clipped to 0 (residual 100%) in an unreplicated 2×5 design. Those E zero shares must not be read as zero initialization variance: its init means span 0.0700–0.1681.

### (c) Improved data efficiency — **NOT ESTABLISHED as a general data-efficiency advantage**

At k50 B leads E by +0.0508 (4/1; Wilcoxon p=0.125) and D by -0.0325 (1/4), so a low-k B-over-E signal is only suggestive and does not extend uniformly to k100/150/200. B and E are non-monotone; D is nearly flat k50–k150 then rises sharply at k200, which does not establish smooth data efficiency. B k50 reaches only 52% of its base-5 k100 mean (0.0948 vs 0.1830); E k50 reaches 27% (0.0439 vs 0.1631); D k50 is close to D k100 (0.1273 vs 0.1343, paired +0.0070) but remains flat through k150 before jumping at k200. A target-threshold 'units needed' estimate is NOT IDENTIFIABLE from these non-monotone curves and no target was pre-specified.

### (d) Improved geographic generalization — **NOT TESTED by this design (claim cannot be made)**

The only evaluation is the frozen 16-cell exploratory holdout. It is cell-disjoint from training but is NOT a province-held-out, sea-region-held-out or ecological-site-cluster-held-out design. Moreover every training tier spans 9 provinces, 4 coastal segments and (almost) all 44 dev ecological clusters; k increases density within the same geography rather than geographic breadth. The six holdout region tags are mixed sea/province provenance labels with only 1–4 cells each and are descriptive only. No k-by-geography generalization contrast, LOPO/LOEO estimate or province-cluster bootstrap is estimable from this matrix; the separate geographic-generalization experiment must supply any such evidence.

**Scaling-law statement.** No monotone dose–response and no defensible scaling law are supported by four k levels with five seeds each. The reported V7-B k=200 seed-42 value ~0.0714 is real (0.071425803, verified from its saved prediction tif), but it is one low seed within V7-B k=200 mean 0.1043 / SD 0.0502 and must not be presented as the k=200 result or as evidence of a decline law.

## 10. Scientific boundaries and limitations

- **Exploratory only:** frozen 16-cell holdout, 36 fusion products, SILVER CMSA_2020 labels. The 26-unit stage_d_eval cohort is **CONSUMED_CONFIRMATORY** and was not re-read, re-evaluated or tuned on here; the sealed Reserve was not opened; the PROPOSED_FROZEN successor cohort's labels remain unread and untouched.
- Cell-disjoint training is not ecological-cluster-disjoint or province-disjoint generalization. The holdout shares the same broad development geography; no province-held-out or cluster-held-out training is part of this matrix.
- n=5 per base cell (n=10 only for B/E k=100 s-runs) gives coarse exact test resolution and noisy SDs. Bootstrap CIs are cell-level, not seed-level. Multiple k/architecture comparisons are exploratory and uncorrected; exact p-values are descriptive.
- The 2×5 variance grid has one run per cell; interaction and run noise are confounded, and clipped variance shares are unstable.
- Thresholds were selected on only 3 P2 val products; fixed-0.5 and 0.30–0.70 holdout results are sensitivity analyses, not new selection targets. PR AP/AUC use a coarse 19-point grid.
- IoU is low in absolute terms and dominated by a few high-positive cells; SILVER label error, 30 m mixed pixels and class imbalance limit interpretation. The six-channel package is not evidence of a SAR-specific benefit.

## Appendix A. Per-seed frozen-threshold IoU

| arm | k | seed values |
|---|---|---|
| V7-B | 50 | 42=0.107820; 17=0.056395; 2026=0.129755; 7=0.098166; 123=0.081774 |
| V7-B | 100 | 42=0.178591; 17=0.160135; 2026=0.162094; 7=0.200581; 123=0.213845; extras: 3=0.108012; 11=0.204643; 77=0.039705; 999=0.227607; 31337=0.069112 |
| V7-B | 150 | 42=0.049540; 17=0.025865; 2026=0.139297; 7=0.144514; 123=0.187994 |
| V7-B | 200 | 42=0.071426; 17=0.111999; 2026=0.039873; 7=0.168978; 123=0.128985 |
| V7-D | 50 | 42=0.137815; 17=0.089371; 2026=0.076917; 7=0.167432; 123=0.164874 |
| V7-D | 100 | 42=0.149862; 17=0.129714; 2026=0.089859; 7=0.169859; 123=0.132258 |
| V7-D | 150 | 42=0.215221; 17=0.255715; 2026=0.102860; 7=0.045587; 123=0.056399 |
| V7-D | 200 | 42=0.419861; 17=0.237793; 2026=0.264215; 7=0.148479; 123=0.255956 |
| V7-E | 50 | 42=0.036083; 17=0.007591; 2026=0.049461; 7=0.100645; 123=0.025907 |
| V7-E | 100 | 42=0.116782; 17=0.193442; 2026=0.162847; 7=0.321105; 123=0.021411; extras: 3=0.131275; 11=0.185566; 77=0.069758; 999=0.046910; 31337=0.115727 |
| V7-E | 150 | 42=0.023997; 17=0.050593; 2026=0.081143; 7=0.177935; 123=0.079594 |
| V7-E | 200 | 42=0.184075; 17=0.048849; 2026=0.020094; 7=0.187751; 123=0.235643 |

Full VD-grid values, per-region counts, all threshold points, per-size-bin patch metrics, costs and run paths are in the JSON/CSV artifacts.
