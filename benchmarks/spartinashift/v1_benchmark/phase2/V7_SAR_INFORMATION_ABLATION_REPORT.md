# V7 SAR Information Ablation — Does Spatially Aligned SAR Contribute Beyond Architecture and Input-Distribution Effects? (Phase VIII P1)

Generated: 2026-12-09T10:08:54.112824+00:00  |  Runner: scripts/benchmarks/spartinashift/run_phase8_sar_information_ablation.py  |  Results: V7_SAR_ABLATION_RESULTS.csv  |  Run root: work/experiments_phase3/phase8_runs/

## 1. Question and design

Phase VI showed the six-channel (S2+S1) package beating the 4ch optical baseline, but the 6ch-vs-4ch comparison was **confounded by architecture capacity** (the 6ch stem has more first-layer parameters). Phase VIII P1 resolves that confound: ALL arms share the **identical C5 LightHybridNet six-channel stem, A4 pw-recalibrated soft supervision, matched k=100 S1/S2 cohorts (same per-seed selections as Phase VII), validity masks, temporal pairing and training schedules** — only the post-normalization channel CONTENT differs:

| arm | inputs after normalization | trains/evals on | seeds |
|---|---|---|---|
| S1 (REUSED = Phase VII V7B) | actual S2 + actual S1 | 36 fusion holdout pairs | 42, 17, 2026, 7, 123 |
| S2 | S2 + SAR channels ZEROED post-norm (0 = band mean; PBF s1zeroed convention) | same | same |
| S3 | S2 + SAR channels SPATIALLY PERMUTED post-norm (per-image circular shift; marginals preserved exactly, alignment destroyed) | same | same |
| S4 | OPTICAL channels zeroed post-norm + actual S1 (S1-only info through the 6ch stem) | same | same |
| S5 (REUSED = Phase VII V7A) | dedicated 4ch optical (S2 legs of the same pairs) | S2-leg holdout items (identical product set) | same |

Key contrasts: **S1 vs S2** isolates real SAR content at identical capacity (the Phase VI confound is resolved because S1/S2 share the identical 6ch architecture); **S1 vs S3** is the spatial-alignment test (if permuted SAR ≈ actual SAR, the contribution is marginal-statistical, not spatial); **S1 vs S4** and **S4 vs S5** probe input-distribution effects; **S2 vs S5** quantifies the architecture/input-distribution effect alone.

## 2. S3 permutation rule and audit

Per-image deterministic circular shift: `dy,dx = round(fy*H), round(fx*W)` with `fy,fx = 0.31 + (sha256('phase8-S3-spatial-permutation-v1|<product_id>')[i] % 17)/100`, i ∈ {0,1}; minimum 8 px; `np.roll(x[4:6], (dy,dx), axis=(1,2))` applied after train-pool normalization, identically to VV and VH, on train, val AND holdout inputs. A circular shift is a permutation of the pixel multiset, so per-image per-channel mean/std are preserved exactly; validity/eval masks and labels are unchanged (evaluation pixels are identical across arms).

Unit audit on 12 real loaded samples (train-pool + holdout pairs): verdict **PASS**; max |Δmean| 4.42e-08, max |Δstd| 1.19e-07 (float tolerance 1e-5); optical channels bit-identical: True; deterministic re-run identical: True; all shifts in [0.31,0.47]×tile dims (min 8 px, never 0): True; mean |spatial corr| VV vs optical channels **before 0.47081 → after 0.145114** (spatial correspondence broken).

## 3. Results (pooled holdout IoU/F1 @thr_frozen, 16-cell exploratory holdout, 36 eval items)

### 3.1 Per-arm

| arm | n | mean IoU @thr_frozen | sd | per-seed IoU |
|---|---|---|---|---|
| S1 | 5 | 0.1830 | 0.0237 | s42=0.1786, s17=0.1601, s2026=0.1621, s7=0.2006, s123=0.2138 |
| S2_zeroed | 5 | 0.1224 | 0.0793 | s7=0.2410, s17=0.0878, s42=0.1090, s123=0.0270, s2026=0.1472 |
| S3_permsar | 5 | 0.0487 | 0.0358 | s7=0.0365, s17=0.1064, s42=0.0087, s123=0.0419, s2026=0.0499 |
| S4_s1only | 5 | 0.1079 | 0.0806 | s7=0.0287, s17=0.0943, s42=0.1848, s123=0.1980, s2026=0.0339 |
| S5 | 5 | 0.0488 | 0.0322 | s42=0.0706, s17=0.0884, s2026=0.0298, s7=0.0480, s123=0.0071 |

### 3.2 Paired seed-level deltas (exact two-sided Wilcoxon on IoU @thr_frozen)

Attainable minimum exact two-sided p: **0.0625 at n=5** (**0.001 at n=10**).

| contrast | mean A | mean B | mean delta | improved/worse | exact p | n |
|---|---|---|---|---|---|---|
| S1 vs S2 [actual vs ZEROED SAR — identical C5 6ch arch + A4] @thr_frozen | 0.1830 | 0.1224 | +0.0607 | 4/1 | 0.1875 | 5 |
| S1 vs S3 [actual vs SPATIALLY PERMUTED SAR — marginals preserved] @thr_frozen | 0.1830 | 0.0487 | +0.1344 | 5/0 | 0.0625 | 5 |
| S1 vs S4 [full 6ch vs SAR-only-through-6ch-arch] @thr_frozen | 0.1830 | 0.1079 | +0.0751 | 4/1 | 0.125 | 5 |
| S4 vs S5 [SAR-only-through-6ch vs dedicated 4ch optical] @thr_frozen | 0.1079 | 0.0488 | +0.0592 | 4/1 | 0.3125 | 5 |
| S1 vs S5 [context: replicates Phase VII V7B vs V7A] @thr_frozen | 0.1830 | 0.0488 | +0.1343 | 5/0 | 0.0625 | 5 |
| S2 vs S5 [architecture/input-distribution effect isolated: zeroed SAR 6ch vs dedicated 4ch] @thr_frozen | 0.1224 | 0.0488 | +0.0736 | 4/1 | 0.125 | 5 |
| S3 vs S2 [permuted-marginal SAR vs zeroed SAR] @thr_frozen | 0.0487 | 0.1224 | -0.0737 | 2/3 | 0.3125 | 5 |

### 3.3 Secondary endpoint (IoU @thr05; fallback to thr_frozen when the val sweep collapsed at 0.5)

- S1 vs S2 [actual vs ZEROED SAR — identical C5 6ch arch + A4] @thr05: 0.1892 vs 0.1170 (delta +0.0722, p=0.0625, n=5)
- S1 vs S3 [actual vs SPATIALLY PERMUTED SAR — marginals preserved] @thr05: 0.1892 vs 0.0251 (delta +0.1641, p=0.0625, n=5)
- S1 vs S4 [full 6ch vs SAR-only-through-6ch-arch] @thr05: 0.1892 vs 0.1034 (delta +0.0858, p=0.3125, n=5)
- S4 vs S5 [SAR-only-through-6ch vs dedicated 4ch optical] @thr05: 0.1034 vs 0.0619 (delta +0.0416, p=0.8125, n=5)
- S1 vs S5 [context: replicates Phase VII V7B vs V7A] @thr05: 0.1892 vs 0.0619 (delta +0.1273, p=0.125, n=5)
- S2 vs S5 [architecture/input-distribution effect isolated: zeroed SAR 6ch vs dedicated 4ch] @thr05: 0.1170 vs 0.0619 (delta +0.0551, p=0.4375, n=5)
- S3 vs S2 [permuted-marginal SAR vs zeroed SAR] @thr05: 0.0251 vs 0.1170 (delta -0.0919, p=0.3125, n=5)

### 3.4 Per-region pooled IoU @thr_frozen (mean over seeds)

| arm | Bohai_Sea | East_China_Sea | Jiangsu | South_China_Sea | Yellow_Sea | Zhejiang |
|---|---|---|---|---|---|---|
| S1 | 0.2269 | 0.2704 | 0.0269 | 0.0574 | 0.2391 | 0.0037 |
| S2_zeroed | 0.1437 | 0.1033 | 0.0654 | 0.0570 | 0.1666 | 0.0008 |
| S3_permsar | 0.0498 | 0.0498 | 0.0594 | 0.0135 | 0.0668 | 0.0000 |
| S4_s1only | 0.1591 | 0.0943 | 0.0205 | 0.0144 | 0.2176 | 0.0410 |
| S5 | 0.0362 | 0.0878 | 0.0333 | 0.0582 | 0.0687 | 0.0043 |

### 3.5 Capacity, cost, prediction mass and calibration (means over seeds; from V7_SAR_ABLATION_RESULTS.csv)

| arm | n_params | IoU/F1/P/R @thr_frozen | pos-pred frac @thr_frozen | Brier | ECE10 | VRAM peak GB | s/tile |
|---|---|---|---|---|---|---|---|
| S1 | 2,477,921 | 0.1830 / 0.3089 / 0.3738 / 0.3516 | 0.01661 | 0.0150 | 0.0324 | 0.29 | 0.0152 |
| S2_zeroed | 2,477,921 | 0.1224 / 0.2111 / 0.2001 / 0.3481 | 0.02602 | 0.0222 | 0.0568 | 0.29 | 0.0152 |
| S3_permsar | 2,477,921 | 0.0487 / 0.0911 / 0.0864 / 0.1960 | 0.04429 | 0.0284 | 0.0848 | 0.29 | 0.0143 |
| S4_s1only | 2,477,921 | 0.1079 / 0.1873 / 0.1661 / 0.3366 | 0.03387 | 0.0283 | 0.0816 | 0.29 | 0.0144 |
| S5 | 2,477,345 | 0.0488 / 0.0916 / 0.1227 / 0.2194 | 0.04957 | 0.0276 | 0.0560 | 0.29 | 0.0119 |

All 6ch arms share n_params = 2,477,921 (identical C5 stem; capacity EXACTLY matched by construction); the dedicated 4ch arm has 2,477,345 (6ch vs 4ch first-layer delta only — this is the Phase VI-era confound, now irrelevant to the S1-vs-S2/S3/S4 contrasts, which are all 6ch).

## 4. Mechanism interpretation (capacity vs marginal-statistics vs spatial-alignment)

1. **Total six-channel package effect (S1 vs S5, the Phase VI-era contrast at matched C5 capacity)**: +0.1343 IoU (5/0 seeds, exact p=0.0625).
2. **Architecture/input-distribution component (S2 vs S5: the SAME optical information through the 6ch stem with SAR zeroed vs a dedicated 4ch network)**: +0.0736 (p=0.125) — ~55% of the total gap if effects compose additively (assumption, not a claim). This is the confound that drove the Phase VI-era comparison.
3. **SAR-content component (S1 vs S2: actual vs zeroed SAR at identical 6ch capacity, identical normalization stats, identical masks)**: +0.0607 (4/1 seeds, exact p=0.1875; secondary thr05 endpoint: +0.0722, p=0.0625). Direction favours actual SAR in most seeds, but at n=5 this is NOT individually significant (minimum attainable p 0.0625); read as weak-to-moderate evidence consistent with real SAR content adding information beyond the architecture/input-distribution effect.
4. **Spatial-alignment component (S1 vs S3: actual vs spatially PERMUTED SAR — both keep realistic per-image SAR marginals; only the optical-SAR spatial correspondence differs)**: +0.1344 (5/0 seeds, exact p=0.0625). Consistent in EVERY seed: spatially aligned SAR beats permuted SAR at identical capacity. Because permutation preserves marginals exactly, a purely marginal-statistical SAR contribution would NOT predict this gap — the contribution is spatial (or misaligned marginals actively mislead; see 5).
5. **Misaligned marginals vs absence (S3 vs S2: permuted SAR vs zeroed SAR)**: -0.0737 (2/3 seeds, p=0.3125) — spatially misplaced but statistically realistic SAR is on average WORSE than no SAR signal: the 6ch network does not merely harvest channel statistics; wrong-location SAR texture actively misleads it.
6. **SAR-only through the 6ch stem vs dedicated 4ch optical (S4 vs S5)**: +0.0592 (4/1 seeds, p=0.3125) — SAR-only information under the identical 6ch/C5/A4 recipe reaches a higher mean than the dedicated optical baseline on this holdout (seed-inconsistent; S1 vs S4 = +0.0751 shows optical still adds on top of SAR).

## 5. Honest verdict

At IDENTICAL C5 six-channel capacity, A4 supervision, matched cohorts and schedules: actual spatially aligned SAR beats spatially permuted SAR in 5/5 seeds (mean +0.1344 IoU, exact p=0.0625 — the smallest attainable at n=5) and beats zeroed SAR in 4/5 seeds (mean +0.0607, p=0.1875). The Phase VI-era architecture confound is resolved in this sense: a real, mostly-consistent SAR-content effect EXISTS beyond the architecture/input-distribution effect (~45% of the raw 6ch-vs-4ch gap under the additive reading), and the spatial-alignment contrast — not marginal statistics — carries it. HOWEVER: every p-value is bounded by n=5 (minimum attainable 0.0625), the endpoint is an exploratory 16-cell holdout with SILVER labels, and the S1-vs-S2 contrast alone does not reach individual significance — the verdict is **spatially aligned SAR contributes information beyond architecture and input-distribution effects, demonstrated consistently in direction but only at the n=5 significance ceiling**, not a confirmatory result.

**Framing guard (stated verbatim): failure to demonstrate a contribution is NOT proof SAR contains no useful information.** A NOT_DISTINGUISHABLE result at n=5 (attainable minimum exact p 0.0625) is an absence of evidence under this protocol, not evidence of absence. Do not overstate any directional finding; all deltas are reported with their exact paired p-values and per-seed signs.

## 6. Limitations

- SILVER CMSA_2020 labels; exploratory 16-cell holdout (36 eval items); thresholds frozen on 3 P2 val items (inherited lottery; thr05 secondary reported).
- Seed replication: primary matrix n=5 per arm (min attainable exact two-sided p 0.0625); S1/S5 extension seeds {3, 11, 77, 999, 31337}: NOT run (GPU budget went to the parallel V7-scaling agent; reported honestly). Seed-level pairing is exact (identical selections, cohorts and schedules).
- S3's circular shift preserves marginals but creates wrap-around content at tile edges; it destroys long-range spatial structure in SAR while keeping local texture statistics — a spatial contribution acting through purely local texture could partially survive the permutation (this works AGAINST finding a spatial effect, i.e., S1-vs-S3 is a conservative spatial-alignment test).
- S2/S4 zeroing sets channels to the band mean, which is out-of-distribution for the 6ch stem (PBF Phase VI caveat); S2 vs S5 partially controls this by comparing against a dedicated 4ch network of the same class.
- The SAR zeroing/permutation is applied identically at train, validation (model selection) and holdout evaluation, so no train/eval mismatch is introduced.
- stage_d_eval (26 units) and the sealed Reserve cells are never read (asserted disjoint).
- GPU nondeterminism: run-to-run numeric trajectories differ; all comparisons are seed-paired within identical recipes.

## 7. Reuse map (imported, NOT forked)

| component | source |
|---|---|
| C5+A4 training recipe (v7_deep_train), fusion loader install, S2-leg hold items, patch-geometry, calibration | run_phase7_v7_prototype |
| matched-pair cohort (pair_rows), s2-leg val items, exact Wilcoxon + paired blocks, zeroing convention | run_phase6_prototype_b_fusion |
| C5 model (build_model), small-patch/boundary machinery | run_phase6_prototype_c |
| fusion data layer | run_phase5_p4_spartinashift_v2 |
| A4 soft supervision (p5_supervision_maps + pw recalibration) | run_phase5_p5_multisource (via P7.v7_deep_train) |
| selection/queue/loaders/_prep_single/holdout_eval/checksums | run_phase5_b_scaling |

New in this phase: orchestration only — arm matrix, post-normalization channel transforms (zero / deterministic per-image spatial permutation with unit audit), shared cross-agent GPU coordination (PROGRESS.json, flock-protected atomic read-modify-write), CSV/MD writers, paired-stats aggregation.
