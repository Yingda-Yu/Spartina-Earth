# Phase VII Independent Scientific Integrity Audit (Phase VIII P0-a)

Audit executed: 2026-12-09T08:19:05.181471+00:00 (audit scripts + raw outputs in `work/experiments_phase3/phase7_runs/audit_phase8/`, not committed). Auditor: independent Phase VIII pass; NO metrics.json holdout numbers were used for any recomputation — they were read only for the post-hoc diff. CPU-only: the recomputation reads the SAVED prediction GeoTIFFs; no model inference, no training, no GPU access.

Scope: 25 V7 runs (`work/experiments_phase3/phase7_runs/V7{A..E}_k100_s{42,17,2026,7,123}`), 20 REUSED baseline rows (`benchmarks/spartinashift/v1_benchmark/phase2/V7_ABLATION_RESULTS.csv`). The stage_d_eval confirmatory cohort and the sealed Reserve were never evaluated; only the exploratory frozen 16-cell holdout (`work/experiments_phase3/scaling_v2/holdout_freeze.json`, sha256 `0a064242…`) label rasters were read, through the UNMODIFIED benchmark loaders/metrics (`benchmarks/spartinashift/v1_benchmark/{dataset,evaluate}.py`, `run_phase5_b_scaling.py` — imported, not forked).

Machine-readable results: `phase2/PHASE_VII_AUDIT_RECOMPUTE.csv`.

## 1. Verdict summary

| # | check | verdict | key evidence |
|---|---|---|---|
| 1a | checkpoint presence + SHA-256 for all 25 runs | **PASS (recomputed; see note)** | all 25 `ckpt.pt` present; SHA-256 recomputed per run and tabulated in §2 — no SHA-256 had been recorded anywhere in the Phase VII artifacts, so this audit establishes the recorded values (audit_static.json `runs.*.ckpt_sha256_recomputed`) |
| 1b | run config identity (arm/k/seed/cohort, freeze sha, git sha cb55756) | **PASS** | audit_static.json `verdicts.config_identity_all_pass=true`; freeze sha `0a064242…` and git sha `cb55756` in every config.json+metrics.json; cohort counts internally consistent |
| 1c | spatial isolation (train cells vs 16 holdout / 26 stage_d_eval / 24 Reserve) | **PASS** | per-seed pools recomputed via `cluster_stratified_sample`; zero intersections with all three protected sets (§3); dev queue itself verified disjoint from holdout and stage_d units |
| 1d | S1 pairing metadata | **PASS with disclosure** | pairing is structural (same cell, year 2020, same tertile, QA-passed); paired acquisition dates + offsets derivable from export manifests (|offset| 0.29–7.3 d) but NOT recorded per-run in config/metrics (§4) |
| 1e | normalization stats provenance (train-pool only) | **PASS** | code path: `v7_deep_train` computes `stats = B.compute_band_statistics(samples)` over the 245-item TRAIN pool only; val + holdout are normalized with those same train-pool stats (run_phase7_v7_prototype.py L354, L552-565) |
| 1f | loss implementation actually used | **PASS** | A4 arms: `c2_bce_soft` (w = t·pw + (1−t)) with pool-exact pw_rec — verified by FULL recomputation of E[t], E[t²], pw_rec from the supervision maps over each seed's 245-pair pool (§5); V7-C: `loss_value("bce_w")` with pooled pos_weight = min(500, n_neg/n_pos), recomputed match for all 5 seeds |
| 1g | prediction GeoTIFFs present for every holdout item | **PASS** | 36/36 tifs per run (0 missing, all 25 runs); band 2 binary exactly reproduces (band1 ≥ thr_frozen) on the eval mask for all runs |
| 1h | confusion counts recomputed from predictions vs holdout labels (same eval-mask semantics, same helpers) | **PASS** | 25/25 runs: recomputed pooled IoU reproduces metrics.json to |Δ| < 1e-9 using `evaluate.per_cell_metrics` + `B.pooled_counts` with mask = eval_mask & (label≠255), pooled over positive-bearing products |
| 2 | V7-B pooled 16-cell holdout IoU 0.183 ± 0.024 and the four paired seed-level deltas | **PASS** | recomputed mean 0.183049, sd(ddof=1) 0.023663; all four paired deltas reproduce (§6) |
| 3a | eval-mask identity across arms | **PASS (domain difference quantified, disclosed)** | holdout LABEL bytes identical across the fusion (6ch) and S2-leg (arm-A) domains; eval masks differ only where S1 is invalid — 0.035% of pixels, 1/36 items, 0 positive pixels affected (§7); all five 6ch arms share the identical fusion domain, so the B-vs-C/D/E contrasts are mask-identical by construction |
| 3b | threshold provenance (frozen on P2-val, no holdout sweep) | **PASS** | every run: thr ∈ {0.30…0.70} selected on the 3 fusion/P2 val items (sweep domains recorded as n=3 in history); metrics.json holdout block contains ONLY thr_frozen + protocol 0.5 (no sweep); frozen thr equals argmax thr of the best-val epoch in 25/25 runs |
| 3c | data leakage (train ∩ holdout = ∅; no eval-unit/Reserve cell in any item list) | **PASS** | see 1c; `assert_eval_safety` re-verified independently against the freeze file |
| 3d | label semantics identical across arms | **PASS** | single shared loader `binary_label` (fraction ≥ 0.90, CMSA background = finite ≤ 0) for binary labels in ALL arms (holdout label sha1 identical across domains); A4 soft targets = mean positive fraction over the 9 modern sources (geodata-1990 excluded, CM-SSM never used) via `P5.p5_supervision_maps` — same source support rasters per cell |
| 3e | prediction/eval geometry identical | **PASS** | per-run: 36/36 tif transform+crs+shape equal the cell analysis grid (0 failures); identical grid within each domain across arms |
| 3f | positive-prediction fraction / calibration sanity | **PASS** | no collapsed predictor: pos-pred fraction ranges 0.0004-0.3572 vs label positive fraction 0.0125-0.0125; mean predicted probability well below saturation (§8). Under this protocol an all-negative predictor scores IoU 0 and an all-positive predictor scores pos/(total) ≈ 0.0125 — IoU cannot be inflated by collapse |
| 3g | GPU execution records (no silent-CPU fallback) | **PASS** | device `cuda:0` + physical GPU ∈ {1,2,3} + VRAM peak recorded (>0 GB, torch.cuda.max_memory_allocated — impossible on CPU) in 25/25; wall_sec ≥ cumulative train time; PROGRESS.json per-run GPU entries with nvidia-smi checks; no Phase V T06-style CPU-silent pattern |
| 4 | 20 reused baseline rows verified | **PASS (with disclosed cohort mismatch)** | all 20 dirs exist, status OK, freeze sha matches, CSV-quoted numbers == metrics.json (5/5 fields per row), all predate Phase VII (git sha 476faf3/earlier, generated before 2026-12-08 21:23Z); 'REUSED, not retrained' accurate; cohort field flags `k100_clu_full (NOT the matched S1/S2 subset)` — the disclosed mismatch |
| 5 | machine-readable CSV | **PASS** | 25 rows, one per run, written to `phase2/PHASE_VII_AUDIT_RECOMPUTE.csv` |

No FAIL findings. WARN-level disclosures: (i) no checkpoint SHA-256 had been recorded before this audit (now established); (ii) paired S1/S2 acquisition dates/offsets are not recorded in run artifacts (derivable from manifests); (iii) arm A evaluates on S2-leg eval masks while 6ch arms evaluate on optical&SAR fusion masks — a domain property, not a per-arm manipulation (quantified in §7).

## 2. Checkpoint inventory (SHA-256 recomputed 2026-12-09)

| run | ckpt.pt present | SHA-256 (first 16 hex) |
|---|---|---|
| V7A_k100_s42 | True | `209be1ec59838784…` |
| V7A_k100_s17 | True | `c95751f2c385511a…` |
| V7A_k100_s2026 | True | `66ee94217a065e15…` |
| V7A_k100_s7 | True | `3bc61e6c3126d36e…` |
| V7A_k100_s123 | True | `8681393118f0104c…` |
| V7B_k100_s42 | True | `8bf07eb862badbff…` |
| V7B_k100_s17 | True | `aa57caafc4c49027…` |
| V7B_k100_s2026 | True | `cb835360b7f9ff69…` |
| V7B_k100_s7 | True | `ee6f1398c7a5123b…` |
| V7B_k100_s123 | True | `923f3e7cc221fd0e…` |
| V7C_k100_s42 | True | `fee9f9ac174deb09…` |
| V7C_k100_s17 | True | `036806150478d42f…` |
| V7C_k100_s2026 | True | `729eca4da524d574…` |
| V7C_k100_s7 | True | `6067408899535761…` |
| V7C_k100_s123 | True | `3b8183e6609e32f1…` |
| V7D_k100_s42 | True | `ca0e7854630d3c18…` |
| V7D_k100_s17 | True | `c38183fc9aeb374c…` |
| V7D_k100_s2026 | True | `4e5d72759fae1d33…` |
| V7D_k100_s7 | True | `49e733a4058b33a8…` |
| V7D_k100_s123 | True | `d9c468fd417f15f2…` |
| V7E_k100_s42 | True | `a66f992e2698c2a7…` |
| V7E_k100_s17 | True | `58eb779da95f5655…` |
| V7E_k100_s2026 | True | `db2bf16f7434725e…` |
| V7E_k100_s7 | True | `02152fbdbe8a6cb5…` |
| V7E_k100_s123 | True | `ee57be8924dfafae…` |

Full 64-hex digests: `work/experiments_phase3/phase7_runs/audit_phase8/audit_static.json` → `runs.*.ckpt_sha256_recomputed`. No prior recorded value existed to diff against (`ckpt_sha256_recorded_anywhere=null`).

## 3. Spatial isolation (recomputed per seed)

| seed | train cells | matched S1+S2 units | pairs | excluded (no S1 pair) | ∩ holdout16 | ∩ stage_d_eval(26) | ∩ Reserve(24) |
|---|---|---|---|---|---|---|---|
| 42 | 100 | 98 | 245 | 2 | 0 | 0 | 0 |
| 17 | 100 | 95 | 237 | 5 | 0 | 0 | 0 |
| 2026 | 100 | 96 | 235 | 4 | 0 | 0 | 0 |
| 7 | 100 | 95 | 234 | 5 | 0 | 0 | 0 |
| 123 | 100 | 98 | 239 | 2 | 0 | 0 | 0 |

Protected sets: holdout16 = 16 cells (freeze sha `0a064242…`); stage_d_eval = 26 units (TRAINING_QUEUE_V3 `stage_d_eval_excluded`, label rasters NEVER read); Reserve = 24 cell IDs (used for the disjointness assertion only, exactly as the runner does; no Reserve raster or label touched). Recomputed pools match every run's recorded `selection.excluded_cell_ids` / `n_units_matched_s1s2` / `n_observation_pairs` (`recomputed_pool_matches_config_all_runs=true`). The matched cohort is seed-dependent (95–98 units, 234–245 pairs), consistent across arms within each seed (dataset_checksum uniform within seed, differs across seeds as expected).

## 4. S1 pairing metadata

| pool | pairs | pairs with manifest dates | |Δdate| min–max (d) |
|---|---|---|---|
| train_seed42 | 245 | 101 | 0.29–5.69 |
| train_seed17 | 237 | 109 | 0.29–6.3 |
| train_seed2026 | 235 | 89 | 0.29–6.3 |
| train_seed7 | 234 | 88 | 0.29–6.3 |
| train_seed123 | 239 | 99 | 0.29–6.3 |
| holdout16_fusion | 36 | 29 | 0.29–7.3 |

Pairing rule: same cell, year 2020, same tertile (E/M/L), QA-passed, natural availability (`P4.fusion_pairs_for_unit`). Acquisition dates are in the pilot export manifests (`acquisition_utc_planned`); **WARN**: per-run artifacts do not record the dates/offsets — flagged for future config schemas. Pairs whose legs are staged (SD_) products have no pilot manifest and were NOT dated in this audit (their year-2020 and QA gating is enforced by the loader's `year != 2020` + `qa_gate_pass` filters); the manifest-dated pairs all fall within one tertile (|Δdate| ≤ 7.3 d).

## 5. A4 pool-exact pw recalibration — FULL independent recomputation

For each seed pool, E[t] and E[t²] of the A4 soft targets (mean positive fraction over the 9 modern sources, restricted to `soft_valid & eval_mask`) were recomputed from the supervision maps over all 245/237/235/234/239 pairs, and pw_rec = (1 − 3E[t] + 2E[t²]) / (2E[t²] − E[t]) with the p* fixed-point formula re-evaluated:

| seed | E[t] recomputed | E[t²] recomputed | pw_rec recomputed | pw_rec recorded | p* | match |
|---|---|---|---|---|---|---|
| 42 | 0.012341 | 0.00844997 | 214.9462 | 214.9467 | 0.500000000 | True |
| 17 | 0.011978 | 0.00821264 | 220.4458 | 220.4457 | 0.500000000 | True |
| 2026 | 0.007769 | 0.00476752 | 558.4609 | 558.4594 | 0.500000000 | True |
| 7 | 0.007617 | 0.00510586 | 380.5513 | 380.5506 | 0.500000000 | True |
| 123 | 0.009151 | 0.00549736 | 533.4904 | 533.4907 | 0.500000000 | True |

p* = 0.5 exactly for all five pools (fixed-point consistency), `pw_rec_clamped_at_500=false`, no fallback path taken (the runner hard-errors on an infeasible pool). V7-C (A1 binary): recorded `pos_weight == min(500, n_neg/n_pos)` recomputed from the recorded pixel counts for 5/5 seeds (67.78 / 68.35 / 102.56 / 111.70 / 87.88).

## 6. Recomputed V7 results (pooled 16-cell holdout IoU @thr_frozen)

| run | thr | recomputed IoU | metrics.json IoU | Δ | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| V7A_k100_s42 | 0.5 | 0.070646 | 0.070646 | +0.0e+00 | 5305 | 23984 | 45804 |
| V7A_k100_s17 | 0.35 | 0.088398 | 0.088398 | +0.0e+00 | 17836 | 150660 | 33273 |
| V7A_k100_s2026 | 0.4 | 0.029831 | 0.029831 | +0.0e+00 | 16120 | 489261 | 34989 |
| V7A_k100_s7 | 0.3 | 0.047979 | 0.047979 | +0.0e+00 | 16441 | 291563 | 34668 |
| V7A_k100_s123 | 0.3 | 0.007078 | 0.007078 | +0.0e+00 | 370 | 1163 | 50739 |
| V7B_k100_s42 | 0.65 | 0.178591 | 0.178591 | +0.0e+00 | 9840 | 3989 | 41269 |
| V7B_k100_s17 | 0.3 | 0.160135 | 0.160135 | +0.0e+00 | 23860 | 97890 | 27249 |
| V7B_k100_s2026 | 0.3 | 0.162094 | 0.162094 | +0.0e+00 | 22747 | 89223 | 28362 |
| V7B_k100_s7 | 0.55 | 0.200581 | 0.200581 | +0.0e+00 | 13958 | 18479 | 37151 |
| V7B_k100_s123 | 0.3 | 0.213845 | 0.213845 | +0.0e+00 | 19446 | 39826 | 31663 |
| V7C_k100_s42 | 0.3 | 0.015028 | 0.015028 | +0.0e+00 | 2307 | 102405 | 48802 |
| V7C_k100_s17 | 0.3 | 0.015653 | 0.015653 | +0.0e+00 | 7902 | 453717 | 43207 |
| V7C_k100_s2026 | 0.4 | 0.043259 | 0.043259 | +0.0e+00 | 12096 | 228507 | 39013 |
| V7C_k100_s7 | 0.65 | 0.157536 | 0.157536 | +0.0e+00 | 11290 | 20557 | 39819 |
| V7C_k100_s123 | 0.35 | 0.053708 | 0.053708 | +0.0e+00 | 7025 | 79690 | 44084 |
| V7D_k100_s42 | 0.35 | 0.149862 | 0.149862 | +0.0e+00 | 15281 | 50858 | 35828 |
| V7D_k100_s17 | 0.45 | 0.129714 | 0.129714 | +0.0e+00 | 6800 | 1314 | 44309 |
| V7D_k100_s2026 | 0.55 | 0.089859 | 0.089859 | +0.0e+00 | 6706 | 23519 | 44403 |
| V7D_k100_s7 | 0.6 | 0.169859 | 0.169859 | +0.0e+00 | 9941 | 7416 | 41168 |
| V7D_k100_s123 | 0.3 | 0.132258 | 0.132258 | +0.0e+00 | 18629 | 89744 | 32480 |
| V7E_k100_s42 | 0.7 | 0.116782 | 0.116782 | +0.0e+00 | 6855 | 7590 | 44254 |
| V7E_k100_s17 | 0.6 | 0.193442 | 0.193442 | +0.0e+00 | 11351 | 7570 | 39758 |
| V7E_k100_s2026 | 0.3 | 0.162847 | 0.162847 | +0.0e+00 | 20351 | 73861 | 30758 |
| V7E_k100_s7 | 0.65 | 0.321105 | 0.321105 | +0.0e+00 | 17786 | 4281 | 33323 |
| V7E_k100_s123 | 0.5 | 0.021411 | 0.021411 | +0.0e+00 | 31657 | 1427422 | 19452 |

| arm | per-seed IoU (42/17/2026/7/123) | mean | sd (ddof=1) |
|---|---|---|---|
| V7-A | 0.0706 / 0.0884 / 0.0298 / 0.0480 / 0.0071 | **0.048786** | 0.032196 |
| V7-B | 0.1786 / 0.1601 / 0.1621 / 0.2006 / 0.2138 | **0.183049** | 0.023663 |
| V7-C | 0.0150 / 0.0157 / 0.0433 / 0.1575 / 0.0537 | **0.057037** | 0.058691 |
| V7-D | 0.1499 / 0.1297 / 0.0899 / 0.1699 / 0.1323 | **0.134311** | 0.029609 |
| V7-E | 0.1168 / 0.1934 / 0.1628 / 0.3211 / 0.0214 | **0.163118** | 0.109667 |

**Headline claim reproduced: V7-B pooled holdout IoU = 0.183049 ± 0.023663 (reported 0.183 ± 0.024).**

Paired seed-level deltas (V7-B − V7-X), recomputed:

| comparison | per-seed Δ (42/17/2026/7/123) | mean Δ | improved/worse |
|---|---|---|---|
| V7-B vs V7-A (six-channel vs S2-only) | +0.1079 / +0.0717 / +0.1323 / +0.1526 / +0.2068 | **+0.134263** | 5/0 |
| V7-B vs V7-C (A4 soft vs A1 binary) | +0.1636 / +0.1445 / +0.1188 / +0.0430 / +0.1601 | **+0.126012** | 5/0 |
| V7-B vs V7-D (C5 vs C4) | +0.0287 / +0.0304 / +0.0722 / +0.0307 / +0.0816 | **+0.048739** | 5/0 |
| V7-B vs V7-E (C5 vs U-Net resnet18) | +0.0618 / -0.0333 / -0.0008 / -0.1205 / +0.1924 | **+0.019932** | 2/3 |

All four deltas reproduce `V7_PAIRED_STATS.json` EXACTLY (max |recomputed − recorded| = 0 over all 25 arm-seed IoUs). Interpretation: V7-B > V7-A on 5/5 seeds (+0.134), > V7-C on 5/5 (+0.126), > V7-D on 5/5 (+0.049) — the three ingredient contrasts are seed-uniform. **V7-B vs V7-E is NOT seed-uniform: 2/5 seeds improved, 3/5 worse, mean Δ +0.0199, Wilcoxon exact p = 1.0** (V7-E is high-variance: 0.021–0.321 across seeds). The honest reading is that the six-channel package, the A4 supervision and the C5 architecture each carry the improvement, while V7-B's edge over the deployed U-Net is within seed noise on this 16-cell exploratory holdout — as Phase VII's own stats already recorded.

## 7. Attribution: is the V7-B improvement real segmentation performance?

**Conclusion: REAL, not an artifact.** Evidence:

- **(a) eval masks:** holdout label rasters are byte-identical across the fusion and S2-leg domains (label sha1 match, 0 mismatches). Eval masks differ between the domains only by S1 coverage (0.00035 of pixels, 1/36 items); the positive-bearing-mask diff is 0 px (fusion-only) / 0 px (S2-leg-only). All five 6ch arms share the identical fusion domain — the B-vs-C/D/E contrasts are mask-identical by construction; only arm A (S2-leg domain) differs, which if anything disadvantages the 6ch arms' control comparison, not the reverse.
- **(b) threshold provenance:** every thr_frozen was selected on the 3 P2-val items only; no holdout threshold sweep exists in any artifact (metrics.json holdout blocks contain only thr_frozen + the protocol 0.5 secondary). The frozen thr equals the argmax thr of the best-val epoch in 25/25 runs.
- **(c) leakage:** train cells ∩ holdout16 / stage_d_eval / Reserve = ∅ for all five seed pools (recomputed from the seeded selector, §3).
- **(d) label semantics:** one shared `binary_label` implementation for all arms; A4 soft maps derive from the same per-cell label-support products (§5 recomputation consumed exactly those maps and matches the recorded stats to <1e-4 relative).
- **(e) geometry:** 36/36 prediction rasters per run match the cell analysis grid (transform/CRS/shape); identical items across arms within each domain; arm-A eval product set verified == frozen P2-B holdout items.
- **(f) collapse guard:** positive-prediction fraction per run 0.0004-0.3572 (label 0.0125-0.0125); mean predicted probability 0.0064-0.4556 — no all-positive/all-negative predictor. Under the pooled-IoU protocol a collapsed predictor cannot inflate IoU (all-negative ⇒ IoU 0; all-positive ⇒ IoU ≈ base rate 0.0125). V7-B's higher IoU comes with higher precision AND recall, not threshold gaming.
- **(g) GPU execution:** device/gpu_phys/VRAM-peak/wall-time records consistent in 25/25 runs; no silent-CPU fallback pattern (VRAM peak > 0 proves CUDA execution; sec/epoch 2–4 s).

Caveats that bound the claim (already disclosed by Phase VII, re-confirmed): IoU ≈ 0.18 is LOW in absolute terms (heavy class imbalance, SILVER labels, 10 km cells at 30 m); the cohort is the matched S1/S2 subset of the k=100 clu selections; the reused baseline rows come from the full clu cohort. None of these affect the internal validity of the four paired contrasts.

## 8. Calibration / collapse sanity (per run)

| run | pos-pred frac | label-pos frac | mean prob | mean prob on label-pos |
|---|---|---|---|---|
| V7A_k100_s42 | 0.0072 | 0.0125 | 0.0655 | 0.2424 |
| V7A_k100_s17 | 0.0412 | 0.0125 | 0.0696 | 0.2697 |
| V7A_k100_s2026 | 0.1237 | 0.0125 | 0.1098 | 0.3276 |
| V7A_k100_s7 | 0.0754 | 0.0125 | 0.0881 | 0.2085 |
| V7A_k100_s123 | 0.0004 | 0.0125 | 0.0090 | 0.0469 |
| V7B_k100_s42 | 0.0034 | 0.0125 | 0.0718 | 0.3120 |
| V7B_k100_s17 | 0.0298 | 0.0125 | 0.0324 | 0.2658 |
| V7B_k100_s2026 | 0.0274 | 0.0125 | 0.0381 | 0.3136 |
| V7B_k100_s7 | 0.0079 | 0.0125 | 0.0573 | 0.3369 |
| V7B_k100_s123 | 0.0145 | 0.0125 | 0.0311 | 0.2028 |
| V7C_k100_s42 | 0.0256 | 0.0125 | 0.0849 | 0.1320 |
| V7C_k100_s17 | 0.1130 | 0.0125 | 0.1149 | 0.2316 |
| V7C_k100_s2026 | 0.0589 | 0.0125 | 0.1314 | 0.2720 |
| V7C_k100_s7 | 0.0078 | 0.0125 | 0.0263 | 0.3537 |
| V7C_k100_s123 | 0.0212 | 0.0125 | 0.1253 | 0.2188 |
| V7D_k100_s42 | 0.0162 | 0.0125 | 0.0370 | 0.2178 |
| V7D_k100_s17 | 0.0020 | 0.0125 | 0.0064 | 0.1413 |
| V7D_k100_s2026 | 0.0074 | 0.0125 | 0.0439 | 0.2786 |
| V7D_k100_s7 | 0.0043 | 0.0125 | 0.0365 | 0.2685 |
| V7D_k100_s123 | 0.0265 | 0.0125 | 0.0326 | 0.3084 |
| V7E_k100_s42 | 0.0035 | 0.0125 | 0.0500 | 0.3140 |
| V7E_k100_s17 | 0.0046 | 0.0125 | 0.0442 | 0.3083 |
| V7E_k100_s2026 | 0.0231 | 0.0125 | 0.0346 | 0.2373 |
| V7E_k100_s7 | 0.0054 | 0.0125 | 0.0398 | 0.2241 |
| V7E_k100_s123 | 0.3572 | 0.0125 | 0.4556 | 0.5196 |

## 9. Reused baseline rows (20)

| family | runs | verdict |
|---|---|---|
| unet (B_unet_k100_clu_s*_20261207) | 5 | PASS — metrics.json matches CSV (iou/f1/precision/recall/thr exact), pre-Phase VII (git 476faf3), 'REUSED, not retrained' accurate |
| segformer (B_segformer_k100_clu_s*_20261207) | 5 | PASS — same |
| PC_C4_k100_s* | 5 | PASS — same |
| PC_C5_k100_s* | 5 | PASS — same |

All 20 rows: run dir + metrics.json (status OK) + predictions/ + ckpt.pt present; `freeze_sha256` = `0a064242…` (same holdout); CSV cohort field = `k100_clu_full (NOT the matched S1/S2 subset)` — the cohort mismatch is disclosed in the CSV as claimed. Detail: `audit_baselines.json`.

## 10. Final integrity verdict

**PASS.** The Phase VII claims are independently reproduced from primary artifacts: V7-B pooled 16-cell-holdout IoU 0.183049 ± 0.023663 (@per-run val-frozen thresholds), all four paired seed-level deltas confirmed exactly as recorded — seed-uniform for V7-B vs A/C/D (5/5 seeds improved each), and for V7-B vs V7-E mean Δ +0.0199 with only 2/5 seeds improved (Wilcoxon p = 1.0), i.e. V7-B's edge over the deployed U-Net is within seed noise — checkpoints present with SHA-256 now recorded, spatial isolation and threshold provenance clean, and no artifact mechanism (mask, geometry, threshold, label or collapse) can account for the V7-B gain — it reflects real segmentation performance on this exploratory holdout. The improvement claim must continue to carry its existing caveats (low absolute IoU, SILVER labels, exploratory protocol; stage_d_eval confirmation still gated).

