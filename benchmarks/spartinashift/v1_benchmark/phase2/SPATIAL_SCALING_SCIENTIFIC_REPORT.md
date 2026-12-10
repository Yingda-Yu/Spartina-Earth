# Phase V P1 — Spatial Scaling Matrix (180 runs): Final Scientific Analysis

**Date:** 2026-12-08 · **Branch:** `reboot/spartina-earth-m2-7-repair` · **Git SHA of run code:** `44ef3e5` (per-run values in `SPATIAL_SCALING_FINAL_RESULTS.csv`)
**Scope:** full scientific analysis of the completed 180-run spatial scaling matrix (Phase 5 B, `stage = phase5_P2B_spatial_scaling_v3`): curves with real uncertainty, paired statistics, cluster-level bootstrap, variance decomposition, and scaling-law fits. No retraining was performed; every number below is recomputed from the run artifacts.

---

## 1. Data, design and provenance

- **Matrix:** 4 models {RF (sklearn features), U-Net, SegFormer-B0, DualHead (S1+S2)} × k ∈ {5, 10, 20, 50, 100, 150, 200} training cells × 5 seeds {42, 17, 2026, 7, 123}, **cluster-stratified selection (`clu`, main matrix, 140 runs)** + **plain-random controls (`sel`) at k = 20 and k = 100 (40 runs)**.
- **Evaluation (identical for all 180 runs):** frozen 16-cell spatial holdout (36 Sentinel-2 products), freeze `0a064242f1562381…`, frozen decision threshold 0.30 (per-model value-frozen on P2 positive val cells), plus a 0.50-threshold sensitivity row. Task `ID_S2_CMSA2020` (FHS convention).
- **Training queue:** `TRAINING_QUEUE_V3.json`, sha256 `e6e336f6…`, 227 units in 44 independent ecological-site clusters; label semantics `(y|background) & ~mixed & ~unknown`, y = fraction ≥ 0.90.
- **Metrics read from per-run `metrics.json`:** `holdout.thr_frozen.pooled.{iou, f1, precision, recall}`, `holdout.thr05.pooled.*`, per-product `holdout.per_cell` entries (tp/fp/fn), `wall_sec`, `device`, `n_params`, `epochs_run`.
- **PR-AUC / average-precision is NOT present anywhere in the metrics files.** No PR-AUC curve is reported; precision and recall at the two thresholds are reported instead. Nothing was fabricated.

## 2. Run verification summary

| Check | Result |
|---|---|
| CSV rows / completed runs | 180 / 180, all `status = OK` |
| `config.json` present | 180/180 |
| `metrics.json` present | 180/180 |
| seed in config == seed in CSV | 180/180 (0 mismatches) |
| selection units == k | 180/180 |
| queue checksum `e6e336f6…` present & prefix-matched | 180/180 |
| holdout freeze `0a064242…` present & prefix-matched | 180/180 |
| per-run dataset checksum (CSV 16-hex prefix == metrics.json full sha) | 180/180 |
| checkpoints (`ckpt.pt`) | 135/180 — **all 45 RF runs have none by design** (sklearn joblib model, not torch) |
| prediction products | 180/180 dirs, 6480 files (= 36 GeoTIFF products per run) |
| `train.log` | **179/180** — the single gap is `B_rf_k5_clu_s42_20261207` (metrics/predictions/config complete, status OK; documented, not repaired) |
| Excluded quarantined dirs | 3 smoke-test dirs `B_{unet,segformer,dualhead}_k5_clu_s42_20261207.smoke-2epoch-quarantined` + 134 `.incomplete-*` dirs from interrupted sweeps; none counted in the 180 |
| Compute | 135 deep runs on `cuda:0` (historical training runs); RF on CPU (sklearn, n_jobs = 16); per-run `wall_sec` recorded (RF mean 427 s; U-Net 212 s; SegFormer 237 s; DualHead 205 s; total ≈ 13.5 GPU/CPU-hours) |

**180/180 runs verified.**

## 3. Methods

1. **Curves with real uncertainty:** per model × k, mean ± s.d. (and s.e.) over the 5 seeds, clu mode. X-axes: training cells k; independent ecological-site-cluster count (per-run `selection.n_clusters_touched`); positive-pixel support (sum of per-unit `cmssm2020_positive_km2_max_dual_window` from config).
2. **Paired model comparisons:** at each k, models compared on the same 5 seeds; paired t (df = 4) with 95% CI of the mean difference and effect size dz = mean(d)/s.d.(d); exact Wilcoxon signed-rank as robustness (with n = 5 the minimum two-sided exact p is 0.0625, so Wilcoxon can never reach 0.05 here — this is reported, not hidden). Holm step-down correction across the 42 IoU tests of the frozen-threshold family.
3. **Cluster-level bootstrap:** the 16 holdout cells (not 36 products) are resampled with replacement (B = 10 000) per run; pooled IoU recomputed from cell-level tp/fp/fn sums; percentile CIs averaged over the 5 seeds per model × k.
4. **Variance decomposition:** two-way ANOVA-style sums of squares on the balanced clu grid (4 × 7 × 5 = 140): model, k, model × k, seed-within-cell residual; F tests against the residual; repeated at thr 0.50 (complete-case, 137/140 rows, 3 runs lack a thr05 block).
5. **Scaling-law fits** per model (clu, y = 1 − IoU, all 35 runs): power-law `y = a + b·x^(−c)`, logarithmic `y = a + b·ln x`, saturating `y = a − b·e^(−cx)`, and a constant null; `scipy.curve_fit` with covariance, AIC/AICc-family comparison (n = 35), ΔAIC vs null. Identifiability judged from parameter s.e. relative to estimates.
6. **Statistical rules enforced:** models never ranked by max IoU alone; non-significant differences are reported as **“not distinguishable”**, never “equivalent”; all evaluation is a **spatial holdout**, so no claim of independent temporal sampling is made anywhere.

## 4. Results — P1.1 descriptive analysis

### 4.1 Scaling curves (IoU/F1 vs k; pooled holdout, frozen thr 0.30, mean ± s.d. over 5 seeds)

| model | k=5 | k=10 | k=20 | k=50 | k=100 | k=150 | k=200 |
|---|---|---|---|---|---|---|---|
| RF | 0.012 ± 0.009 | 0.013 ± 0.013 | 0.016 ± 0.012 | 0.028 ± 0.023 | 0.017 ± 0.012 | 0.019 ± 0.012 | 0.042 ± 0.030 |
| U-Net | 0.046 ± 0.037 | 0.040 ± 0.059 | 0.011 ± 0.010 | 0.026 ± 0.026 | 0.041 ± 0.037 | 0.053 ± 0.039 | **0.083 ± 0.049** |
| SegFormer-B0 | 0.032 ± 0.010 | 0.025 ± 0.017 | 0.017 ± 0.009 | 0.047 ± 0.033 | 0.025 ± 0.018 | 0.070 ± 0.043 | 0.061 ± 0.033 |
| DualHead | 0.050 ± 0.037 | 0.059 ± 0.035 | 0.059 ± 0.077 | 0.018 ± 0.012 | 0.018 ± 0.011 | 0.024 ± 0.027 | 0.020 ± 0.011 |

F1 at k = 200: U-Net 0.150 ± 0.088 > SegFormer 0.114 ± 0.059 > RF 0.080 ± 0.055 > DualHead 0.039 ± 0.020. Absolute IoU is very low everywhere (≤ 0.09), consistent with earlier phases of this project; the informative signal is in relative trends and interactions, not absolute quality. Seed s.d. is of the same order as (often larger than) the between-k differences.

### 4.2 IoU vs independent ecological-site-cluster count

Cluster count per run: k = 5 → 5 clusters, k = 10 → 10, k = 20 → 11–20 (seed-dependent), k ≥ 50 → **44 (saturated)**. Grouped means (5/10/20/44): RF 0.012/0.013/0.016/0.027; U-Net 0.046/0.040/0.011/0.051; SegFormer 0.032/0.025/0.017/0.051; DualHead 0.050/0.059/0.059/**0.020**. **Limitation, stated up front:** the “performance vs number of sites” curve only has independent x-support at 5, 10, 20 and 44 clusters; the 44-cluster point pools k = 50–200 (20 runs/model) and k below 50 is confounded with cluster count. Nothing about a site-count scaling law can be concluded beyond these four points, and no point is monotonically ordered across models.

### 4.3 Performance vs positive-pixel support

Positive support per run ranges **3.5–577 km²** (per-k means: 5.8, 14.2, 33.4, 90.6, 191.8, 321.2, 526.8 km² — support co-varies almost linearly with k by construction). Spearman ρ(support, IoU) across the 35 clu runs per model: **RF +0.497 (p = 0.0024)**, **SegFormer +0.364 (p = 0.031)**, U-Net +0.223 (p = 0.20), **DualHead −0.306 (p = 0.074)**. So a positive support–performance association exists for RF and SegFormer, is absent for U-Net, and is *reversed* (non-significantly) for DualHead. Because support is nearly a reparametrization of k, this view adds no independent evidence about “more pixels help” beyond §4.1.

### 4.4 Geographic diversity: cluster-stratified (`clu`) vs plain-random (`sel`)

Paired over the same 5 seeds (positive diff = clu better):

| model | k=20 diff (p_t / p_Wilcoxon) | k=100 diff (p_t / p_Wilcoxon) |
|---|---|---|
| RF | −0.004 (0.59 / 0.81) | −0.044 (0.16 / 0.19) |
| U-Net | −0.011 (**0.027** / 0.0625) | −0.009 (0.69 / 0.81) |
| SegFormer | −0.013 (0.18 / 0.31) | −0.033 (0.063 / 0.125) |
| DualHead | +0.021 (0.56 / 0.63) | −0.014 (0.49 / 0.81) |

7 of 8 comparisons have point estimates favoring **plain random** (sign-test two-sided p = 0.07); the only nominal p < 0.05 (U-Net k=20, paired t) does not survive the exact Wilcoxon floor. **Conclusion: no detectable benefit of cluster-stratified selection over plain-random selection on this pooled holdout; the point-estimate direction favors the control.**

### 4.5 Seed variance vs k

s.d.(IoU) across seeds per model vs k (Spearman): RF ρ = +0.43 (p = 0.34; 0.009 → 0.030), U-Net ρ = +0.29 (p = 0.53), SegFormer ρ = **+0.71 (p = 0.071; 0.010 → 0.043)**, DualHead ρ = **−0.79 (p = 0.036; 0.077 → 0.011)**. **There is no general shrinkage of seed variance with data scale**; two models trend *upward*.

### 4.6 Data-efficiency comparison across the 4 models

- k ≤ 20: DualHead has the highest mean IoU (0.050–0.059) but also the largest seed scatter; differences at k = 5–20 are **not distinguishable** (all 6 pairwise p_t > 0.05 at k = 10 and 20).
- k ≥ 100: U-Net leads (0.041 → 0.053 → 0.083). At k = 200: U-Net vs DualHead Δ = 0.063 (p_t = 0.065, dz = 1.13, W = 0.125); SegFormer vs DualHead Δ = 0.041 (p_t = 0.040, dz = 1.35, W = 0.0625). **After Holm correction across the 42-test family, no pairwise difference at any k remains significant (all p_Holm = 1).**
- RF is worst or tied at k ≤ 100 but reaches 0.042 ± 0.030 at k = 200 — not distinguishable from U-Net/SegFormer there (p_t = 0.18 / 0.45).

### 4.7 Regional consistency (descriptive only)

From per-product `holdout.per_cell` entries aggregated to the 6 coastal regions of the 16 holdout cells (South China Sea 6 cells, East China Sea 3, Yellow Sea 3, Jiangsu 2, Bohai 1, Zhejiang 1): all-k mean regional IoU spans e.g. U-Net 0.003 (Zhejiang) → 0.068 (East China Sea); at k = 200 the max−min regional spread is RF 0.051, SegFormer 0.127, DualHead 0.152, U-Net 0.213. **Honest caveats:** the pooled holdout cannot support a formal per-region test; regions contain 1–6 cells (three regions are single cells → no within-region replication), and regional IoU from summed tp/fp/fn is descriptive only. East-China-Sea/Yellow-Sea cells consistently score highest, South-China-Sea and Zhejiang cells near zero for several models — evidence of strong regional heterogeneity, not of a statistically tested regional effect.

## 5. Results — P1.2 statistics

### 5.1 Paired model comparisons (full table: `SCALING_PAIRED_MODEL_COMPARISONS.csv`, 168 rows, per-seed differences included)

- At thr_frozen, raw paired t finds 5 of 42 comparisons with p < 0.05 (e.g., SegFormer > DualHead at k = 50: Δ = 0.0296, dz = 1.38, p = 0.036; RF > SegFormer at k = 5: p = 0.030; U-Net > SegFormer at k = 50: p = 0.033). **None survives Holm correction.** Exact Wilcoxon never goes below 0.0625 (n = 5 floor).
- At thr05, 6 of 42 raw p < 0.05; the pattern is consistent with §4.6 (U-Net/SegFormer > DualHead at large k) but again nothing survives correction.
- Per the pre-registered rule: all other pairs are reported as **“not distinguishable at n = 5 seeds”** — this is not a claim of equivalence.

### 5.2 Cluster-level bootstrap CIs (16 holdout cells, B = 10 000; `SCALING_BOOTSTRAP_CELL_CI.csv`)

Examples (pooled IoU, point estimate [CI across cell resamples, averaged over seeds]): RF k=200 0.042 [0.007, 0.073]; U-Net k=200 0.083 [0.027, 0.176]; SegFormer k=200 0.061 [0.016, 0.123]; DualHead k=200 0.020 [0.008, 0.036]. All CIs are wide and mutually overlapping at every k — consistent with the paired-test conclusion that model differences at fixed k are not resolvable with 16 cells and 5 seeds.

### 5.3 Variance decomposition (`SCALING_VARIANCE_DECOMPOSITION.csv`)

| source | df | % of total SS (thr 0.30) | F (vs seed residual) | p |
|---|---|---|---|---|
| model | 3 | 6.0 % | 3.33 | 0.022 |
| k (units) | 6 | 6.6 % | 1.81 | 0.103 |
| model × k | 18 | 19.8 % | 1.83 | 0.030 |
| seed (residual) | 112 | **67.6 %** | — | — |

At thr 0.50: model 14.8 % (p = 2.1e-05), k 5.2 % (p = 0.16), model × k 19.0 % (p = 0.020), residual 61.1 %. **Seed-to-seed training variance dominates (61–68 % of total variance); the data-scale main effect is not significant at either threshold; the architecture × scale interaction is.** Estimated seed-level s.d. within a model × k cell: σ ≈ 0.031 IoU.

### 5.4 Threshold sensitivity

Every headline statement above was checked at thr 0.50 (`SCALING_CURVES_MEAN_STD.csv`, `SCALING_PAIRED_MODEL_COMPARISONS.csv`): curves are lower and noisier, the variance decomposition and the (non-)significance pattern are unchanged in substance. 10 of 180 runs have **no thr05 block at all** in `metrics.json` (the evaluator wrote an empty object for them): `B_unet_k5_clu_s7`, `B_unet_k10_clu_s17`, `B_unet_k10_clu_s42`, `B_unet_k20_sel_s123`, `B_segformer_k20_sel_s7`, `B_unet_k50_clu_s2026`, `B_segformer_k50_clu_s2026`, `B_dualhead_k50_clu_s2026`, `B_unet_k150_clu_s123`, `B_segformer_k150_clu_s2026` (all `…_20261207`). thr05 statistics are complete-case and say so.

## 6. Results — P1.3 scaling-law fits (`SCALING_LAW_FITS.csv`)

Fit target: y = 1 − pooled holdout IoU, x = k, all 35 clu runs per model (7 x-values × 5 seeds).

| model | best raw AIC | R² | parameters (± s.e.) | verdict |
|---|---|---|---|---|
| RF | saturating (ΔAIC −4.9) | 0.23 | a = 0.983 ± 0.004, b = 1.5e-6 ± 2.2e-5, c = −0.049 ± 0.077 | **degenerate** (b, c unidentifiable; “plateau” at IoU ≈ 0.02 is meaningless) |
| U-Net | saturating (ΔAIC −3.5) | 0.19 | a = 0.971 ± 0.014, b = 0.0016 ± 0.0063, c = −0.018 ± 0.019 | **degenerate** (c < 0 → not a saturating law at all) |
| SegFormer | saturating (ΔAIC −5.3) | 0.23 | a = 1.06 ± 0.67, b = 0.086 ± 0.66, c = −0.0020 ± 0.013 | **degenerate** (all params ≈ 0 ± themselves) |
| DualHead | saturating (ΔAIC −3.2) | 0.19 | a = 0.981 ± 0.011, b = 0.048 ± 0.019, c = 0.029 ± 0.034 | **not identifiable** (relative s.e. ≥ 1) |

- **Power-law fits `y = a + b·x^(−c)` are non-identifiable for all four models** (parameter s.e. ≈ 10⁴ × |estimate|; c ≈ 0.0007 ± 0.9).
- **Logarithmic fits are the only identifiable parametric form** (relative s.e. < 1): RF b = −0.0053 ± 0.0023 (R² = 0.14, ΔAIC −3.3), SegFormer b = −0.0094 ± 0.0036 (R² = 0.17, ΔAIC −4.6) — a weak *positive* scaling of error with k; U-Net b = −0.0078 ± 0.0053 (R² = 0.06, ΔAIC −0.2, ΔAIC < 2 → indistinguishable from a constant); **DualHead b = +0.0118 ± 0.0046 (R² = 0.17, ΔAIC −4.3) — error *increasing* with k**.
- **Honest verdict: no scaling law is supported.** With only 7 x-values, 3 of them below the cluster-saturation point (where cluster count co-varies with k), R² ≤ 0.23 for every fit, and a 67 % seed-residual variance share, the grid cannot identify a power law, cannot identify a saturation constant, and the log “law” changes sign between architectures. Extrapolation beyond k = 200 was not attempted.

## 7. Explicit answers to the six P1.1 questions

1. **Stable positive scaling? — Not supported as a stable law.** U-Net shows an approximately monotone rise from k = 20 → 200 (0.011 → 0.083), and RF/SegFormer end higher at k = 200 than at k = 5, but the curves are non-monotone in between (RF peaks at k = 50, dips at 100–150; SegFormer oscillates), the ANOVA k main effect is not significant (p = 0.103 at thr 0.30, p = 0.16 at 0.50), and seed s.d. is comparable to the k-effect size. Descriptive direction: positive for U-Net/RF/SegFormer between k = 20 and k = 200; not a stable, predictable scaling.
2. **Saturation? — Cannot be established.** Cluster count saturates at 44 for k ≥ 50 by design, the IoU level is still rising or flat at k = 200 depending on the model, and every saturating fit is degenerate. No saturation constant is identifiable from this grid.
3. **Does more data ever hurt generalization? — Yes, in point estimates, for one architecture.** DualHead’s mean IoU falls from 0.059 (k = 20) to 0.018–0.024 (k ≥ 50), its identifiable log-fit slope is positive (error grows with k, b = +0.0118 ± 0.0046), and its seed variance *shrinks* while performance drops — the extra data are consistently used worse. RF also dips at k = 100–150 relative to k = 50 (not significant). No per-k paired decline reaches significance after correction, so this is an architectural interaction signal, not a universal negative-scaling law.
4. **Architecture × scale interaction? — Yes, the clearest structural finding.** model × k explains 19.8 % of variance (p = 0.030) at thr 0.30 and 19.0 % (p = 0.020) at thr 0.50, while the model main effect explains only 6.0–14.8 %: the model ranking **reorders with scale** (DualHead best at k ≤ 20; U-Net best at k ≥ 100; RF competitive only at k = 200).
5. **Seed-variance reduction with scale? — No in general.** Only DualHead’s seed s.d. shrinks with k (ρ = −0.79, p = 0.036); RF (ρ = +0.43) and SegFormer (ρ = +0.71, p = 0.071) trend *upward*, U-Net is flat. More data did not buy reproducibility in this matrix.
6. **Regional consistency? — Strong heterogeneity, but only descriptively assessable.** The holdout metrics are pooled over 16 cells; per-region numbers can be reconstructed from per-product tp/fp/fn (done, §4.7) but regions contain 1–6 cells, so no inferential regional test is possible. East-China-Sea and Yellow-Sea cells score several-fold higher than South-China-Sea/Zhejiang/Bohai cells for every model. A per-region generalization claim would need a region-stratified evaluation design; this matrix cannot provide it.

## 8. Limitations

- **Cluster-count confound:** below k = 50, cluster count co-varies with k; k ≥ 50 all saturate at 44 clusters. Any “law” fitted on k is partly a law on site diversity; we report this confound inside the fits rather than around them.
- **5 seeds** → exact Wilcoxon floor p = 0.0625; paired t CIs are wide; Holm-corrected family wipes out all pairwise significance. The study is powered for variance decomposition, not for model ranking.
- **Pooled 16-cell spatial holdout** (36 products): one ecosystem-wide spatial split; no temporal replication; regional inference limited (§4.7).
- **Absolute performance is very low** (pooled IoU 0.01–0.09; recall ≪ precision for RF at k = 200: 0.049 vs 0.243): conclusions are about relative structure (interaction, variance shares), not deployable quality.
- **One missing `train.log`** (`B_rf_k5_clu_s42_20261207`) and **10 missing thr05 blocks** (§5.4) — documented, not imputed.
- **No PR-AUC** exists in the metric files; thresholded precision/recall used instead.
- 3 quarantined smoke dirs + 134 interrupted-run dirs excluded (§2).

## 9. Headline conclusions — what IS and is NOT supported

**Supported by the data:**
1. Seed-to-seed training variance is the dominant variance source (67.6 % / 61.1 % of SS; σ ≈ 0| file | content |
|---|---|
| `SPATIAL_SCALING_FINAL_RESULTS.csv` | 180 rows × 38 derived fields (k, n_clusters, positive_support_km2, both thresholds, wall_sec, device, checksums, verification flags) |
| `SCALING_VARIANCE_DECOMPOSITION.csv` | two-way ANOVA SS/MS/F/p at both thresholds |
| `SCALING_CURVES_MEAN_STD.csv` | mean/s.d./s.e. per model × k × metric (both thresholds) |
| `SCALING_PAIRED_MODEL_COMPARISONS.csv` | 168 paired tests with per-seed differences, dz, CIs, Wilcoxon, Holm |
| `SCALING_BOOTSTRAP_CELL_CI.csv` | 16-cell cluster bootstrap CIs per model × k |
| `SCALING_LAW_FITS.csv` | 16 fits with params, s.e., RSS, AIC, BIC, R², convergence |
| `SCALING_SEED_STD.csv`, `SCALING_VS_CLUSTER_COUNT.csv`, `SCALING_REGIONAL_IOU.csv` | supporting tables |
| `SCALING_ANALYSIS_SUMMARY.json` | machine-readable dump of every number quoted above |
| `SCALING_PUBLICATION_FIGURES/FIG01–FIG07` (.png + .pdf, 300 dpi) | scaling curves w/ error bands; cluster-count curves; support scatter; clu-vs-sel; seed variance; variance decomposition; scaling-law fits w/ uncertainty bands |
| `phase5_p1_scaling_analysis.py`, `phase5_p1_figures.py` | the two scripts that regenerate every number and figure from run artifacts |
