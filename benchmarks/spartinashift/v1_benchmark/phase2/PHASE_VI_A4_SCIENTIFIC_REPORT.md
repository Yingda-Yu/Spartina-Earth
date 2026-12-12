# Phase VI Prototype A — A4 pw-recalibrated soft supervision on ≥5 seeds

Generated: 2026-12-08T16:32:16.743479+00:00 | git: 95baa5e | branch state: PR #22 OPEN (never merge)

## 1. Pre-registered hypothesis

> A correctly calibrated soft multi-source objective reduces the effect of source disagreement without destabilizing positive-class learning.

Test: the Phase V A4 arm (pw-recalibrated soft supervision, k=100, cluster-stratified pool) re-executed on **5 independent seeds** {42*, 17, 2026, 7, 123} (*s42 = the existing Phase V run `MS_A4pwsoft_k100_s42_20261208`, re-verified by dataset checksum, NOT retrained). A1 (single-source U-Net) and A2 (dual-head) anchors are the reused Phase V B-scaling runs at seeds {42, 17}, checksums re-verified.

## 2. Exact pw-calibration logic preserved — statement

The A4 implementation was **reused via import** (`run_phase5_p5_multisource.p5_deep_train`, kind=`soft_pw`), not forked or re-implemented. The pw recalibration inside that function recomputes, on the ACTUAL training pool of each seed, `pw_rec = (1 − 3·E[t] + 2·E[t²]) / (2·E[t²] − E[t])` so the weighted-BCE fixed point is exactly p\* = 0.5; C2's 500-clamp is NOT applied to pw_rec (would break the pre-registered fixed point); the loss is `c2_bce_soft` with `w = t·pw + (1−t)`; soft target = mean positive fraction over the 9 modern sources (geodata-1990 and CM-SSM-2020 excluded — CM-SSM never used for training, license). Data/split/optimizer/schedule are identical to Phase V A4 (AdamW lr=1e-3, wd=1e-4, patience 8, grad clip 5, val sweep 0.30–0.70 every 5 epochs, frozen 16-cell holdout sha `0a064242…`, queue sha `e6e336f6`).

Per-seed pool-exact recalibration (from run metrics, executed by the imported Phase V code):

| seed | E[t] | E[t²]/E[t] | pw_rec | achieved fixed point p\* |
|---|---|---|---|---|
| 7 | 0.007638 | 0.6702 | 379.70 | 0.5000 |
| 17 | 0.011885 | 0.6845 | 223.60 | 0.5000 |
| 42 | 0.012187 | 0.6836 | 219.03 | 0.5000 |
| 123 | 0.009202 | 0.6011 | 528.71 | 0.5000 |
| 2026 | 0.007767 | 0.6135 | 559.49 | 0.5000 |

Note: pool-exact pw_rec varies by seed (219.0–559.5; s42 = 219.0) and differs from the C3 pool's ~104–109 reference because each seed draws a different k=100 pool; the METHOD is the pool-exact recalibration, faithfully executed per seed. The fixed point p\*=0.5 is achieved exactly on every seed.

## 3. Per-seed results (frozen-threshold holdout, 16 cells / 36 products)

| arm | seed | IoU | F1 | precision | recall | IoU@0.5 | mean per-cell IoU | pw_rec | mean prob (eval) | positive rate | pred-pos frac CMSA-pos | pred-pos frac GEODATA-pos | src agreement | final loss | best val ep | epochs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A4 | 7 | 0.0822 | 0.1519 | 0.1798 | 0.1315 | 0.0583 | 0.0539 | 379.7 | 0.0164 | 0.0121 | 0.0242 | 0.0289 | 0.9861 | 0.5311 | 39 | 40 |
| A4 | 17 | 0.0870 | 0.1601 | 0.0917 | 0.6285 | 0.1170 | 0.0767 | 223.6 | 0.0832 | 0.0121 | 0.2361 | 0.2562 | 0.8870 | 0.3471 | 10 | 40 |
| A4 | 42 | 0.1162 | 0.2082 | 0.2317 | 0.1890 | 0.0610 | 0.0678 | 219.0 | 0.0199 | 0.0121 | 0.0624 | 0.0594 | 0.9464 | 0.3973 | 39 | 40 |
| A4 | 123 | 0.0637 | 0.1198 | 0.1182 | 0.1213 | 0.0188 | 0.0638 | 528.7 | 0.0367 | 0.0121 | 0.0319 | 0.0379 | 0.9798 | 0.6120 | 30 | 40 |
| A4 | 2026 | 0.1285 | 0.2277 | 0.2160 | 0.2409 | 0.1041 | 0.0867 | 559.5 | 0.0322 | 0.0121 | 0.1083 | 0.0886 | 0.9648 | 0.8586 | 25 | 40 |
| A1 | 17 | 0.0488 | 0.0930 | 0.0551 | 0.2981 | 0.0519 | 0.0437 | n/a | 0.0587 | 0.0121 | 0.1887 | 0.2294 | 0.9134 | 0.0184 | 30 | 40 |
| A1 | 42 | 0.0892 | 0.1638 | 0.1090 | 0.3297 | 0.0806 | 0.0521 | n/a | 0.1379 | 0.0121 | 0.4241 | 0.4587 | 0.8734 | 0.0413 | 10 | 40 |
| A2 | 17 | 0.0355 | 0.0685 | 0.0406 | 0.2199 | 0.0267 | 0.0225 | n/a | 0.1475 | 0.0121 | 0.0094 | 0.0093 | 0.9986 | 0.0269 | 0 | 40 |
| A2 | 42 | 0.0073 | 0.0145 | 0.0149 | 0.0141 | 0.0057 | 0.0039 | n/a | 0.0203 | 0.0121 | 0.0046 | 0.0069 | 0.9980 | 0.0231 | 15 | 40 |

Definitions: *mean prob (eval)* = mean predicted probability over eval-mask holdout pixels (positive probability mass per pixel); *positive rate* = true CMSA_2020-positive fraction on the same pixels; *pred-pos frac X-pos* = fraction of source-X-positive pixels predicted positive (≥0.5); *src agreement* = 1 − |CMSA-pos fraction − GEODATA-pos fraction| (mean over products where GEODATA_2020 has positives; calibration/probability summaries are computed from the exported prediction GeoTIFFs of each run, no re-inference).

Reuse verification (dataset checksums re-derived through the exact B-scaling code path; queue sha e6e336f6, freeze sha 0a064242): ALL VERIFIED. A4_s42: OK (iou=0.1162); A1_s42: OK (iou=0.0892); A1_s17: OK (iou=0.0488); A2_s42: OK (iou=0.0073); A2_s17: OK (iou=0.0355).

## 4. Paired statistics (A4 vs anchors)

**Constraint reported honestly:** A1/A2 anchors exist only at seeds {42, 17} and retraining anchors is prohibited, so the paired comparisons use n=2 overlapping seed pairs (the pre-registered n=5 paired design with exact-Wilcoxon floor p=0.0625 is infeasible here; the exact floor at n=2 is p=0.5000). Per-seed deltas are listed — no seed hidden.

### A4 vs A1

- per-seed deltas (A4 − anchor) at paired seeds [17, 42]: s17: +0.0382, s42: +0.0269
- exact Wilcoxon two-sided p = 0.5000 (n=2, floor p=0.5000)
- paired effect size dz = 4.0869; sign-test p = 0.5000; seeds where A4 better: 2/2

### A4 vs A2

- per-seed deltas (A4 − anchor) at paired seeds [17, 42]: s17: +0.0515, s42: +0.1089
- exact Wilcoxon two-sided p = 0.5000 (n=2, floor p=0.5000)
- paired effect size dz = 1.9780; sign-test p = 0.5000; seeds where A4 better: 2/2

### Seed variance

| arm | n seeds | mean IoU | std (ddof=1) | min | max | range |
|---|---|---|---|---|---|---|
| A4 | 5 ([7, 17, 42, 123, 2026]) | 0.0955 | 0.0263 | 0.0637 | 0.1285 | 0.0648 |
| A1 | 2 ([17, 42]) | 0.0690 | 0.0286 | 0.0488 | 0.0892 | 0.0404 |
| A2 | 2 ([17, 42]) | 0.0214 | 0.0199 | 0.0073 | 0.0355 | 0.0282 |

### Site-cluster bootstrap CI on pooled IoU (16 holdout cells, B=10000, seed 2026)

| run | pooled IoU | 95% CI |
|---|---|---|
| A1_s17 | 0.0488 | [0.0107, 0.1165] |
| A1_s42 | 0.0892 | [0.0387, 0.1353] |
| A2_s17 | 0.0355 | [0.0060, 0.0688] |
| A2_s42 | 0.0073 | [0.0007, 0.0143] |
| A4_s123 | 0.0637 | [0.0394, 0.0869] |
| A4_s17 | 0.0870 | [0.0150, 0.1936] |
| A4_s2026 | 0.1285 | [0.0557, 0.1997] |
| A4_s42 | 0.1162 | [0.0450, 0.1584] |
| A4_s7 | 0.0822 | [0.0145, 0.1717] |
| **A4 mean across 5 seeds** | 0.0955 | [0.0436, 0.1322] |

### Site-level variability (per-holdout-cell IoU std across seeds)

- A4 (5 seeds): mean per-cell std = 0.0538, max = 0.2176 over 16 cells (full per-cell table: `work/experiments_phase3/p6_prototype_a/PHASE_VI_A4_ANALYSIS.json`)
- A1 (2 seeds): mean per-cell std = 0.0213
- A2 (2 seeds): mean per-cell std = 0.0127

## 5. Mechanism finding

A4 across 5 seeds: s7=0.0822, s17=0.0870, s42=0.1162, s123=0.0637, s2026=0.1285 (mean 0.0955, std 0.0263). A1 anchors: s42=0.0892, s17=0.0488 (mean 0.0690); A2 anchors: s42=0.0073, s17=0.0355 (mean 0.0214).

- 4/5 A4 seeds exceed the A1 anchor mean; 2/5 exceed the best A1 anchor (s42, 0.0892).
- s42 ranks #2 of 5 within A4 by holdout IoU, i.e. s42 is NOT the best A4 seed and sits within the seed distribution (upper half) — the Phase V s42 point estimate is mildly optimistic but representative; the 5-seed mean is the honest point estimate.
- Source-agreement caution: A2's near-collapsed predictors produce trivially high agreement (0.9980/0.9986); agreement is only meaningful for non-degenerate predictors. Among non-collapsed runs, A4 seeds span 0.8870–0.9861 vs A1 0.8734–0.9134 — no evidence that the soft objective polarizes predictions toward one source.
- Destabilization check: A4 seed-to-seed std = 0.0263 vs A1 (2 seeds) 0.0286, A2 0.0199; the soft objective did not inflate seed-to-seed variance relative to the binary-supervision anchors on the available seeds.

## 6. Verdict

**NOT_DISTINGUISHABLE** — paired test not significant (or infeasible at the available number of paired seeds); non-significant is reported as NOT_DISTINGUISHABLE, never 'equivalent'.

Concretely: A4 seed-mean holdout IoU 0.0955 (95% site-cluster CI [0.0436, 0.1322]) vs A1 anchor mean 0.0690 and A2 anchor mean 0.0214. The paired test over the available seeds does not reach significance, so the arms are NOT DISTINGUISHABLE on this evidence; this is NOT a claim of equivalence.

Negative results are reported as negative results: with only 2 paired seeds per anchor (owner-prohibited retraining of anchors) the paired tests are floor-limited at their exact floor p=0.5 and cannot reach p<0.05 by construction. The cross-seed evidence (A4 evaluated on 5 seeds vs anchors on 2) is descriptive, not confirmatory.

## 7. Provenance

- New run dirs: `work/experiments_phase3/p6_prototype_a/PA_A4_k100_s{17,2026,7,123}/` (config-before/metrics-after/train.log/predictions/ckpt)
- Reused Phase V A4 s42: `work/experiments_phase3/p5_multisource/MS_A4pwsoft_k100_s42_20261208/` (checksum re-verified, untouched)
- Reused anchors: `work/experiments_phase3/b_scaling_v3/B_unet_k100_clu_s{42,17}_20261207`, `B_dualhead_k100_clu_s{42,17}_20261207` (checksums re-verified, untouched)
- Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_a.py` (imports the exact Phase V A4 implementation; GPU policy: physical GPUs {1,2,3} only, GPU 0 prohibited, <4 GiB existing usage re-checked before every launch, one run per GPU, cuda_id assertion before CUDA_VISIBLE_DEVICES)
- Full per-run analysis: `work/experiments_phase3/p6_prototype_a/PHASE_VI_A4_ANALYSIS.json`; machine-readable table: `benchmarks/spartinashift/v1_benchmark/phase2/PHASE_VI_A4_RESULTS.csv`
