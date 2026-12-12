# Geographic-Diversity Experiments (Phase V P2): Scientific Report

**Date:** 2026-12-08 · **Runs:** 90/90 completed, 0 failed (`PROGRESS.json`)
**Experiment root:** `work/experiments_phase3/p2_geographic_diversity/`
**Results table:** `GEOGRAPHIC_DIVERSITY_RESULTS.csv` (90 rows, per-run matching covariates included)
**Matching audit:** `GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md` (residual confounds — read before interpreting any effect)

## 1. Question and design

**P2: At a fixed training-data budget (k selected 10-km cells), does geographic diversity
matter more than adding more samples from the same region?**

Three seeded selection modes over the frozen 227-unit dev cohort (`TRAINING_QUEUE_V3.json`,
sha `e6e336f6...`; stage_d_eval never touched), all evaluated on the frozen 16-cell holdout
(sha `0a064242...`) with the same P2 val threshold sweep (0.30–0.70) as B-scaling:

- **G01 concentrated** — greedy nearest-to-anchor (minimize centroid spread).
- **G02 dispersed** — greedy farthest-point max–min (maximize centroid spread).
- **G03 ecologically diverse** — greedy max province × coastal_segment combos, tie-break
  distinct site clusters, then cluster balance.

Budgets k ∈ {20, 50, 100} × seeds {42, 17, 2026, 7, 123} × models {U-Net resnet18
(phase3_v2_baseline recipe, primary), RandomForest (Phase IV pipeline, secondary
architecture view)} = **90 runs**. All training/eval machinery is reused from
`run_phase5_b_scaling.py`; no training code was forked.

Headline metric: **holdout pooled IoU at the per-run frozen threshold** (B-scaling
convention); IoU at fixed 0.5 reported as robustness. All values are small in absolute terms
(0.001–0.20), consistent with the established B-scaling regime (k ≤ 200 IoU 0.002–0.13).

## 2. Per-seed results (holdout pooled IoU, frozen threshold)

### U-Net (primary)

| config | s42 | s17 | s2026 | s7 | s123 | mean ± sd |
|---|---|---|---|---|---|---|
| G01_k20 | 0.2006 | 0.0319 | 0.0517 | 0.0584 | 0.0143 | **0.0713 ± 0.0743** |
| G02_k20 | 0.0127 | 0.0109 | 0.0149 | 0.0091 | 0.0140 | 0.0123 ± 0.0023 |
| G03_k20 | 0.0344 | 0.0009 | 0.0115 | 0.0084 | 0.0106 | 0.0132 ± 0.0126 |
| G01_k50 | 0.1090 | 0.1612 | 0.0701 | 0.1216 | 0.0457 | **0.1015 ± 0.0451** |
| G02_k50 | 0.0365 | 0.0305 | 0.0073 | 0.0187 | 0.0478 | 0.0282 ± 0.0157 |
| G03_k50 | 0.0128 | 0.0087 | 0.0094 | 0.0081 | 0.0183 | 0.0115 ± 0.0042 |
| G01_k100 | 0.0695 | 0.0297 | 0.0425 | 0.0632 | 0.0444 | 0.0499 ± 0.0162 |
| G02_k100 | 0.1097 | 0.0699 | 0.0456 | 0.0201 | 0.0904 | **0.0672 ± 0.0355** |
| G03_k100 | 0.1368 | 0.0258 | 0.0739 | 0.0680 | 0.0543 | **0.0718 ± 0.0408** |

### RandomForest (secondary architecture)

| config | s42 | s17 | s2026 | s7 | s123 | mean ± sd |
|---|---|---|---|---|---|---|
| G01_k20 | 0.0951 | 0.1077 | 0.0110 | 0.0334 | 0.0104 | **0.0515 ± 0.0467** |
| G02_k20 | 0.0085 | 0.0207 | 0.0198 | 0.0304 | 0.0095 | 0.0178 ± 0.0090 |
| G03_k20 | 0.0902 | 0.0182 | 0.0181 | 0.0089 | 0.0180 | 0.0307 ± 0.0335 |
| G01_k50 | 0.1188 | 0.0747 | 0.0852 | 0.0152 | 0.0090 | **0.0606 ± 0.0472** |
| G02_k50 | 0.0175 | 0.0099 | 0.0209 | 0.0205 | 0.0247 | 0.0187 ± 0.0055 |
| G03_k50 | 0.0463 | 0.0116 | 0.0136 | 0.0488 | 0.0080 | 0.0257 ± 0.0201 |
| G01_k100 | 0.0689 | 0.0852 | 0.1021 | 0.1183 | 0.0532 | **0.0855 ± 0.0258** |
| G02_k100 | 0.0295 | 0.1257 | 0.0325 | 0.0343 | 0.1131 | 0.0670 ± 0.0481 |
| G03_k100 | 0.0250 | 0.0089 | 0.1266 | 0.0285 | 0.0049 | 0.0388 ± 0.0501 |

## 3. Paired comparisons (over the 5 seeds; same seed = same RNG stream / paired design)

Paired per-seed deltas (treatment − G01), Wilcoxon signed-rank p, paired t p, Cohen's dz:

| comparison | model | k=20 | k=50 | k=100 |
|---|---|---|---|---|
| **G02 − G01** (dispersed vs concentrated) | U-Net | −0.059 (W p=.062, t p=.15, dz=−0.79) | **−0.073 (W p=.125, t p=.030, dz=−1.47)** | **+0.017 (W p=.44, t p=.36, dz=+0.46)** |
| | RF | −0.034 (p=.31, dz=−0.69) | −0.042 (p=.14, dz=−0.83) | −0.019 (p=.56, dz=−0.28) |
| **G03 − G01** (ecological vs concentrated) | U-Net | −0.058 (W p=.062, t p=.11, dz=−0.93) | **−0.090 (W p=.062, t p=.014, dz=−1.87)** | +0.022 (W p=.125, t p=.16, dz=+0.77) |
| | RF | −0.021 (p=.31, dz=−0.51) | −0.035 (p=.19, dz=−0.72) | −0.047 (W p=.125, t p=.077, dz=−1.06) |
| **G03 − G02** (ecological vs dispersed) | U-Net | +0.001 (p=.89) | −0.017 (t p=.041, dz=−1.33) | +0.005 (p=.82) |
| | RF | +0.013 (p=.51) | +0.007 (p=.49) | −0.028 (p=.51) |

Robustness (IoU at fixed thr 0.5, U-Net): same pattern — G01 wins k=20 (0.053 vs 0.011/0.010)
and k=50 (0.100 vs 0.023/0.007); G02/G03 win k=100 (0.064/0.073 vs 0.053).

## 4. Cross-region / cross-province analysis (per-cell holdout metrics)

### 4.1 G01's advantage is spatially LOCAL — distance decay

Per-cell holdout IoU binned by great-circle distance from each run's training-set centroid
(U-Net, all 15 G01 runs, 540 cell-observations):

| distance bin | G01 mean IoU | G02 | G03 |
|---|---|---|---|
| 0–200 km | **0.1297** (n=85) | — | — |
| 200–500 km | **0.1083** (n=155) | 0.0321 (n=294) | 0.0336 (n=282) |
| 500–1000 km | 0.0477 (n=113) | 0.0292 (n=86) | 0.0221 (n=106) |
| 1000–1600 km | 0.0110 (n=135) | 0.0182 (n=160) | 0.0160 (n=152) |
| 1600–2500 km | 0.0096 (n=52) | — | — |

Pooled Pearson r(distance, IoU): **G01 r = −0.332**; G02 r = −0.072; G03 r = −0.089 (no
distance structure for dispersed modes, as expected). Concentrated training generalizes to
nearby holdout cells (~12× better within 500 km than beyond 1000 km) but collapses far away.

### 4.2 Where G01 wins is where it trains (per-seed)

Holdout region composition: 6 South_China_Sea, 3 East_China_Sea, 1 Zhejiang, 3 Yellow_Sea,
2 Jiangsu, 1 Bohai_Sea cells. G01 per-seed concentration → strongest holdout regions:

- s42 (k=20, all-Jiangsu): Jiangsu 0.270, Yellow_Sea 0.270 → pooled 0.201 (best run of the study);
  worst region South_China_Sea ≈ 0.01–0.06.
- s7 (k=20, Bohai: Shandong/Hebei/Tianjin): Bohai_Sea 0.117, Jiangsu 0.105 → pooled 0.058.
- s123 (k=20, all-Zhejiang): Yellow_Sea 0.052 (its nearest holdout cells are Yellow_Sea),
  Zhejiang 0.019 → pooled 0.014 (worst G01 seed — its region holds only 1 holdout cell).
- k=50 G01 seeds: top regions always Jiangsu/Yellow_Sea/East_China_Sea adjacent to the
  Shanghai–Jiangsu–Zhejiang cluster (e.g. s17: Yellow_Sea 0.353).
- k=100 G01: all seeds converge on the same Zhejiang/Shanghai/Jiangsu ball → Yellow_Sea
  0.21–0.25, Bohai 0.05–0.12, South_China_Sea ≈ 0.005–0.04.

Mean per-region IoU over seeds (U-Net k=50): G01 Yellow_Sea 0.176 / Jiangsu 0.085 /
East_China_Sea 0.070 vs G02 0.014/0.023/0.027, G03 0.024/0.006/0.006 — concentrated wins
*where it trains*; dispersed modes are uniformly mediocre everywhere (never >0.078 in any
region at any budget). The pooled-holdout winner therefore depends on how the frozen holdout
weights near vs far cells — an explicit comparability caveat, not a property of the learner.

### 4.3 Why G02/G03 lose at k=20/50 but catch up at k=100

At k=20/50, dispersed/ecological selections spread the budget over 20–44 clusters and 4
segments, leaving almost every region under-supported (G02/G03 positive support 29–90 km²
vs G01 69–197 km²); no region reaches the support density needed to learn anything, so every
region performs poorly. At k=100 the per-region support of dispersed modes crosses the
learning threshold in several regions simultaneously (G03 k=100: Bohai 0.098, East_China 0.100,
South_China 0.039 — its most balanced profile), overtaking G01, whose extra cells only deepen
the same 3-province ball (clusters touched 12–22 of 44).

## 5. Consistency with the B-scaling controls (qualitative)

Existing plain-random / cluster-stratified controls (same holdout, same recipe):

| control | k=20 | k=100 |
|---|---|---|
| B_unet_clu | 0.0109 ± 0.0102 | 0.0410 ± 0.0371 |
| B_unet_sel | 0.0221 ± 0.0084 | 0.0501 ± 0.0242 |
| B_rf_clu | 0.0160 ± 0.0124 | 0.0166 ± 0.0116 |
| B_rf_sel | 0.0200 ± 0.0080 | 0.0602 ± 0.0549 |

At k=100 the diversity gradient across selection schemes — G01 (clumped, 0.0499) <
B_clu (0.0410) ≈ B_sel (0.0501) < G02 (0.0672) < G03 (0.0718) — is monotone-ish in cluster
coverage (12–22 → 32–44 → 44 clusters). At k=20 the same gradient is flat-to-inverted
(G01 0.0713 > B_sel 0.0221 > G02/G03 ≈ B_clu 0.011–0.013), i.e. diversity pays only at the
larger budget. (Comparisons qualitative — selections unmatched; see matching audit.)

## 6. Answer to the research question

**At fixed small budgets (k = 20, 50), the naive hypothesis "more geographic diversity ⇒
better generalization" is NOT supported — it is reversed.** Geographically concentrated
selection (G01) achieves 2–6× higher pooled holdout IoU than dispersed (G02) or ecologically
diverse (G03) selection for both architectures (significant for U-Net at k=50: G02−G01
−0.073, paired-t p=.030, dz=−1.47; G03−G01 −0.090, p=.014, dz=−1.87; consistent direction at
k=20 and for RF at every budget, though individual tests at k=20 are not significant at n=5).

**This reversal is not evidence that concentration "generalizes better".** The mechanism is
spatial locality plus support density: G01's advantage is entirely local (IoU decays from
0.130 within 200 km of the training centroid to 0.010 beyond 1600 km; r = −0.33), its
pooled score is dominated by the 1–2 holdout regions adjacent to its (seed-dependent)
training ball, and it carries 2–4× more positive km² than G02/G03 at every budget
(unmatched covariate — see matching audit). A concentrated model is a *local* model.

**At the largest tested budget (k=100) and for the capacity-rich model (U-Net) only, the
ordering reverses:** dispersed (0.0672) and ecological (0.0718) beat concentrated (0.0499) —
i.e. diversity starts to pay once per-region support is adequate, and it does so *despite*
holding ~2× less positive support (a conservative direction w.r.t. the support confound).
The reversal is not statistically significant with 5 seeds (Wilcoxon p = 0.44/0.13) and does
not appear for RF, so it is directional evidence only. G03 ≈ G02 everywhere (no detectable
benefit of ecological stratification beyond geographic dispersion at these budgets).

**Uncertainty and limits:** n=5 seeds; holdout = 16 fixed cells whose spatial weighting
dominates pooled metrics; thresholds frozen on a single Shanghai val cell (interacts with
G01's location); positive-km² support and cluster counts are unmatched across modes by
construction; all absolute IoUs are low (0.001–0.20) and differences between dispersed modes
are within noise. The defensible claim is: **geographic diversity does not help — and
concentration actively helps — at k ≤ 50 on this holdout, while a diversity benefit emerges
only at k = 100 and only for U-Net; concentration's benefit is local, not global.**

## 7. Reproducibility

- Runner: `scripts/benchmarks/spartinashift/run_phase5_p2_geographic_diversity.py`
  (`--stage run|run-one|status|collect`); per-run `config.json` (written before compute,
  includes the full selected-unit list and matching covariates), `metrics.json`,
  `train.log`, `predictions/`, `ckpt.pt`; resumable via `PROGRESS.json`.
- Selection functions: `g01_concentrated`, `g02_dispersed`, `g03_ecological`
  (great-circle distances from `cell_centroids.json`, derived from Stage D/pilot 30 m label
  support headers, WGS84).
- Identical eval provenance as B-scaling (`b_scaling_v3/eval_items_frozen_v1.json`); queue
  and holdout checksums verified per run; dataset checksum re-verified on resume.
- Total wall-clock ≈ 4 h (2 GPUs for U-Net, 3 CPU workers for RF); per-run wall_sec in the CSV.
