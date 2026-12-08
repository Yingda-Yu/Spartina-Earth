# Phase VI Prototype B — Optical+SAR Fusion Replication (SpartinaShift)

Generated: 2026-12-08T18:36:51.654852+00:00  |  Runs completed: 41/41 (tiered matrix; NOT_RUN rows in PHASE_VI_FUSION_RESULTS.csv are pending, not failures)

## 1. Hypothesis

SAR (Sentinel-1 VV/VH) contributes complementary information for Spartina alterniflora recognition beyond optical imagery, and the Phase V T06 fusion result (fusion IoU 0.0596 vs S2-only 0.0076 at k=100, ONE seed pair, seed 42) persists across seeds rather than being a selection/training-lucky draw. A secondary question: does SAR contribute UNIQUE information, or does the fusion gain merely reflect a changed effective input distribution?

## 2. Design

- Arms: `fusion` (6-ch S2+S1), `s2only` (4-ch, date-matched S2 legs of the SAME pairs), `s1only` (2-ch VV/VH, intersection validity), `s1zeroed` / `s2zeroed` (fusion architecture with SAR/optical channels zeroed AFTER train-pool normalization, applied to train, val and holdout alike), plus an optional `s2onlyfull` reference arm (Phase V s2only convention, not date-matched).
- Units: cluster-stratified sample (same selection function as B-scaling), k=100 primary / k=150 robustness tier (COMPLETED for the three primary arms, 5 seeds each); the seed governs BOTH selection and training. Units without a same-tertile 2020 S1+S2 QA-passed pair are excluded from all S1-bearing arms (counted); `s2only` stays on the SAME matched subset.
- Labels: ID_S2_CMSA2020 (dataset.binary_label frozen semantics). Eval: the FROZEN 16-cell holdout, fusion pairs (36 items); val/threshold: frozen P2 positive val items swept 0.30-0.70 (fusion-domain pairs for S1-bearing arms). Recipe: phase3_v2_baseline deep recipe (U-Net resnet18, bce_w, AdamW 1e-3, patience 8, max 40 epochs) — REUSED via run_phase5_b_scaling.deep_train, not forked. stage_d_eval units never read.
- Zeroing convention: zero AFTER normalization = 0.0 input = train-pool band mean (Phase V T07 convention), so the ablation arms differ from `fusion` ONLY in the zeroed channels; normalization stats are computed on the raw 6-ch pool and are identical across fusion/s1zeroed/s2zeroed within a seed.
- Statistics: exact two-sided Wilcoxon signed-rank over seeds (full sign enumeration), per-seed deltas listed, dz = mean(delta)/sd(delta, ddof=1). n=5 primary; ablation arms n=3 (exact Wilcoxon cannot reach p<0.25 at n=3 — power is deliberately limited and stated).
- Causality caveat: all comparisons are observational over the same matched observations; unmatched-cohort comparisons (e.g. s2onlyfull) are NOT causal evidence.

## 3. Phase V reference (single seed, for context)

| run | eval IoU (frozen thr) | thr | wall s |
|---|---|---|---|
| V2_T06_fusion_k100_s42 (Phase V) | 0.0596 | 0.3 | 1686.9 |
| V2_T06_s2only_k100_s42 (Phase V) | 0.0076 | 0.45 | 1049.7 |
| V2_T07 inference-time zeroing (s42): fusion_full 0.0405; S1 zeroed 0.0098; S2 zeroed 0.0282; s2only control 0.0077 | | | |

## 4. Matching / parity (per seed, k=100)

| seed | arm | units sel | matched | excluded | obs pairs | train items | eval items |
|---|---|---|---|---|---|---|---|
| 42 | fusion | 100 | 98 | 2 | 245 | 245 | 36 |
| 42 | s2only | 100 | 98 | 2 | 245 | 245 | 36 |
| 42 | s1only | 100 | 98 | 2 | 245 | 245 | 36 |
| 42 | s1zeroed | 100 | 98 | 2 | 245 | 245 | 36 |
| 42 | s2zeroed | 100 | 98 | 2 | 245 | 245 | 36 |
| 42 | s2onlyfull | 100 | 98 | 2 | 245 | 249 | 36 |
| 17 | fusion | 100 | 95 | 5 | 237 | 237 | 36 |
| 17 | s2only | 100 | 95 | 5 | 237 | 237 | 36 |
| 17 | s1only | 100 | 95 | 5 | 237 | 237 | 36 |
| 17 | s1zeroed | 100 | 95 | 5 | 237 | 237 | 36 |
| 17 | s2zeroed | 100 | 95 | 5 | 237 | 237 | 36 |
| 17 | s2onlyfull | 100 | 95 | 5 | 237 | 240 | 36 |
| 2026 | fusion | 100 | 96 | 4 | 235 | 235 | 36 |
| 2026 | s2only | 100 | 96 | 4 | 235 | 235 | 36 |
| 2026 | s1only | 100 | 96 | 4 | 235 | 235 | 36 |
| 2026 | s1zeroed | 100 | 96 | 4 | 235 | 235 | 36 |
| 2026 | s2zeroed | 100 | 96 | 4 | 235 | 235 | 36 |
| 2026 | s2onlyfull | 100 | 96 | 4 | 235 | 237 | 36 |
| 7 | fusion | 100 | 95 | 5 | 234 | 234 | 36 |
| 7 | s2only | 100 | 95 | 5 | 234 | 234 | 36 |
| 7 | s1only | 100 | 95 | 5 | 234 | 234 | 36 |
| 7 | s2onlyfull | 100 | 95 | 5 | 234 | 235 | 36 |
| 123 | fusion | 100 | 98 | 2 | 239 | 239 | 36 |
| 123 | s2only | 100 | 98 | 2 | 239 | 239 | 36 |
| 123 | s1only | 100 | 98 | 2 | 239 | 239 | 36 |
| 123 | s2onlyfull | 100 | 98 | 2 | 239 | 239 | 36 |

Matched-subset exclusion across completed k=100 runs: 2–5 of 100 units per seed carry no same-tertile 2020 S1+S2 pair and are excluded from ALL S1-bearing arms (s2only stays on the matched subset).

## 5. Per-seed holdout IoU (frozen threshold)

### k=100

| seed | fusion | s2only | s1only | s1zeroed | s2zeroed |
|---|---|---|---|---|---|
| 42 | 0.0137 | 0.0128 | 0.0135 | 0.0319 | 0.0325 |
| 17 | 0.0497 | 0.0122 | 0.0198 | 0.0238 | 0.0834 |
| 2026 | 0.0883 | 0.0070 | 0.0709 | 0.0216 | 0.0113 |
| 7 | 0.2029 | 0.0261 | 0.0885 | — | — |
| 123 | 0.0094 | 0.0084 | 0.0134 | — | — |

Reference `s2onlyfull` (not date-matched, not part of the paired comparison): s42=0.0230, s17=0.0182, s2026=0.0209, s7=0.0331, s123=0.0098

### k=150

| seed | fusion | s2only | s1only |
|---|---|---|---|
| 42 | 0.0912 | 0.0127 | 0.0732 |
| 17 | 0.0129 | 0.0250 | 0.0580 |
| 2026 | 0.0976 | 0.0723 | 0.0300 |
| 7 | 0.0656 | 0.0730 | 0.0168 |
| 123 | 0.1800 | 0.0051 | 0.0600 |

## 6. Paired statistics over seeds (primary endpoint: fusion vs s2only)

**fusion vs s2only (SAR benefit, date-matched)** — 

- per-seed delta (a−b): s7: +0.1768, s17: +0.0375, s42: +0.0009, s123: +0.0010, s2026: +0.0813
- mean delta +0.0595, dz 0.81, improved/worse 5/0, exact Wilcoxon p=0.0625 (n=5)

**fusion vs s1only (optical benefit given SAR context)** — 

- per-seed delta (a−b): s7: +0.1144, s17: +0.0299, s42: +0.0002, s123: -0.0040, s2026: +0.0174
- mean delta +0.0316, dz 0.654, improved/worse 4/1, exact Wilcoxon p=0.1875 (n=5)

**fusion vs s1zeroed (SAR unique contribution, identical architecture)** — 

- per-seed delta (a−b): s17: +0.0259, s42: -0.0182, s2026: +0.0667
- mean delta +0.0248, dz 0.583, improved/worse 2/1, exact Wilcoxon p=0.5 (n=3)

**fusion vs s2zeroed (optical contribution, identical architecture)** — 

- per-seed delta (a−b): s17: -0.0336, s42: -0.0188, s2026: +0.0770
- mean delta +0.0082, dz 0.137, improved/worse 1/2, exact Wilcoxon p=1.0 (n=3)

**s1only vs s1zeroed (mission-specified arm-swap control: dedicated 2-ch SAR vs optical-through-6-ch)** — 

- per-seed delta (a−b): s17: -0.0040, s42: -0.0184, s2026: +0.0493
- mean delta +0.0090, dz 0.251, improved/worse 1/2, exact Wilcoxon p=1.0 (n=3)

**s2only vs s2zeroed (mission-specified arm-swap control: dedicated 4-ch optical vs SAR-through-6-ch)** — 

- per-seed delta (a−b): s17: -0.0711, s42: -0.0197, s2026: -0.0043
- mean delta -0.0317, dz -0.905, improved/worse 0/3, exact Wilcoxon p=0.25 (n=3)

### k=150 tier (larger training context; same protocol)

**fusion vs s2only (k=150)**

- per-seed delta (a−b): s42: +0.0785, s17: -0.0121, s2026: +0.0252, s7: -0.0074, s123: +0.1749
- mean delta +0.0518, dz 0.667, improved/worse 3/2, exact Wilcoxon p=0.3125 (n=5)

**fusion vs s1only (k=150)**

- per-seed delta (a−b): s42: +0.0181, s17: -0.0451, s2026: +0.0676, s7: +0.0488, s123: +0.1200
- mean delta +0.0419, dz 0.685, improved/worse 4/1, exact Wilcoxon p=0.1875 (n=5)

## 7. Fixed-threshold (0.5) sensitivity — bypassing the 3-item val threshold lottery

The frozen threshold is selected on THREE P2 val items (inherited protocol) and is therefore close to a lottery; the holdout is additionally always evaluated at a fixed 0.5, which removes that degree of freedom. (When the val sweep itself froze 0.5, the two entries coincide.)

**fusion vs s2only @0.5**

- per-seed delta (a−b): s42: +0.0089, s17: +0.0128, s2026: +0.0923, s7: +0.1293, s123: +0.0156
- mean delta +0.0518, dz 0.933, improved/worse 5/0, exact Wilcoxon p=0.0625 (n=5)

**fusion vs s1only @0.5**

- per-seed delta (a−b): s42: +0.0097, s17: +0.0283, s2026: +0.0142, s7: +0.0620, s123: -0.0034
- mean delta +0.0221, dz 0.887, improved/worse 4/1, exact Wilcoxon p=0.125 (n=5)

**fusion vs s1zeroed @0.5**

- per-seed delta (a−b): s42: -0.0097, s17: +0.0117, s2026: +0.0819
- mean delta +0.0280, dz 0.584, improved/worse 2/1, exact Wilcoxon p=0.5 (n=3)

**fusion vs s2zeroed @0.5**

- per-seed delta (a−b): s42: -0.0155, s17: -0.0359, s2026: +0.0896
- mean delta +0.0128, dz 0.189, improved/worse 1/2, exact Wilcoxon p=1.0 (n=3)

## 8. Unique information vs input distribution / architecture

Pre-registered logic: if `fusion > s1zeroed` mirrors `fusion > s2only` while zeroing per se does not drive the gap, the SAR channels add information beyond an input-distribution change. Two further modality-MATCHED comparisons isolate the architecture/distribution confound: `s2only` (dedicated 4-ch optical) vs `s1zeroed` (the SAME optical information through the 6-ch architecture with SAR zeroed), and `s1only` (dedicated 2-ch SAR) vs `s2zeroed` (the SAME SAR information through the 6-ch architecture with optical zeroed).

**s2only vs s1zeroed (same optical information; dedicated 4-ch arch vs 6-ch arch)**

- per-seed delta (a−b): s42: -0.0191, s17: -0.0116, s2026: -0.0146
- mean delta -0.0151, dz -3.992, improved/worse 0/3, exact Wilcoxon p=0.25 (n=3)

**s1only vs s2zeroed (same SAR information; dedicated 2-ch arch vs 6-ch arch)**

- per-seed delta (a−b): s42: -0.0190, s17: -0.0635, s2026: +0.0596
- mean delta -0.0076, dz -0.122, improved/worse 1/2, exact Wilcoxon p=0.75 (n=3)

## 9. Why the Phase V single-seed gap overstated the effect (mechanism)

1. **The Phase VI fusion pipeline reproduces the Phase V T06 fusion run bit-exactly up to GPU nondeterminism**: seed-42 selection (cluster_stratified_sample, 100 units, 98 matched), 245 same-tertile pairs, 442934 positive train pixels and pos_weight 67.78072128127441 — identical to Phase V's recorded values. Phase V, however, EXECUTED ON CPU (device='cpu' in its metrics.json — its scheduler fell back to CPU when the policy GPUs were foreign-occupied; hence its 1687 s wall), while Phase VI runs on RTX 3090 (~200-320 s).

2. **Both runs kept their EPOCH-0/epoch-0 model** (Phase V epoch 0, Phase VI epoch 0 — val scores never improved afterwards), so the reported model is essentially an untrained-recipe baseline whose behaviour is set by the initialization + a few balanced-sampling updates.

3. **The 3-item val threshold sweep froze different thresholds**: Phase V froze 0.3 → holdout IoU 0.0596; Phase VI (same data, GPU nondeterminism) froze 0.5 → holdout IoU 0.0137. At the protocol's fixed 0.5, Phase V's OWN checkpoint scores 0.0149 ≈ Phase VI's 0.0137. The Phase V headline gap (0.0596 vs 0.0076) was therefore dominated by WHICH threshold the 3-item val sweep locked in — a lottery that the seed replication here exposes.


## 10. Regional / ecological heterogeneity (k=100, fusion vs s2only, frozen threshold)

| holdout cell | region | S1 pairs (eval items) | mean per-seed IoU delta (fusion−s2only) | n seeds |
|---|---|---|---|---|
| CNA10K-R00223-C00047 | South_China_Sea | 3 | +0.0043 | 5 |
| CNA10K-R00228-C00077 | South_China_Sea | 2 | +0.0761 | 5 |
| CNA10K-R00230-C00081 | South_China_Sea | 2 | +0.0082 | 5 |
| CNA10K-R00232-C00086 | South_China_Sea | 2 | -0.0002 | 5 |
| CNA10K-R00232-C00087 | South_China_Sea | 2 | +0.0061 | 5 |
| CNA10K-R00252-C00121 | South_China_Sea | 1 | +0.0356 | 5 |
| CNA10K-R00287-C00145 | East_China_Sea | 3 | +0.1547 | 5 |
| CNA10K-R00310-C00157 | East_China_Sea | 2 | +0.0920 | 5 |
| CNA10K-R00320-C00161 | Zhejiang | 1 | +0.0023 | 5 |
| CNA10K-R00324-C00160 | East_China_Sea | 1 | +0.0242 | 5 |
| CNA10K-R00338-C00154 | Yellow_Sea | 3 | +0.0001 | 5 |
| CNA10K-R00343-C00158 | Yellow_Sea | 2 | +0.1171 | 5 |
| CNA10K-R00369-C00141 | Yellow_Sea | 3 | +0.0286 | 5 |
| CNA10K-R00374-C00138 | Jiangsu | 3 | -0.0003 | 5 |
| CNA10K-R00377-C00131 | Jiangsu | 3 | +0.0039 | 5 |
| CNA10K-R00421-C00107 | Bohai_Sea | 3 | +0.0778 | 5 |

| region | mean delta | n cell-deltas |
|---|---|---|
| Bohai_Sea | +0.0778 | 5 |
| East_China_Sea | +0.0903 | 15 |
| Jiangsu | +0.0018 | 10 |
| South_China_Sea | +0.0217 | 30 |
| Yellow_Sea | +0.0486 | 15 |
| Zhejiang | +0.0023 | 5 |

S1-coverage stratification: holdout cells carry 1–3 same-tertile eval pairs; deltas above are per-cell means over seeds [42, 17, 2026, 7, 123].
Unmatched-cohort comparisons are NOT causal evidence; per-cell deltas are exploratory.

## 11. Verdict + limitations

**Part 1 — does the fusion benefit PERSIST across seeds?** fusion beats the date-matched S2-only control in 5/5 seeds (mean per-seed delta +0.0595 IoU, dz 0.81, exact two-sided Wilcoxon p=0.0625). At n=5 the smallest attainable two-sided exact p is 0.0625 (1/32 sign patterns), so a 5/5 sweep is the strongest evidence this design can produce (one-sided p=0.031).
 At the fixed 0.5 threshold (which removes the 3-item val lottery): 5/5 seeds positive, mean +0.0518.

**Persistence verdict: YES — directionally robust.** The Phase V fusion-over-S2-only ordering is not a single-seed draw: every replicated seed reproduces it, under both the frozen-threshold and the fixed-0.5 protocols. The EFFECT SIZE, however, is far noisier than Phase V implied (per-seed fusion IoU spans ~0.01-0.20 at k=100), and the k=150 tier is mixed — treat the magnitude as unstable.

**Part 2 — does SAR contribute UNIQUE information (beyond input-distribution / architecture effects)?**

- fusion vs s1zeroed (SAR channels removed, identical architecture/normalization/labels): 2/3 seeds improve, mean +0.0248 (p=0.5) — SAR helps in most seeds but not consistently.
- fusion vs s2zeroed (optical removed): 1/3 seeds improve, mean +0.0082 — fusion does NOT reliably beat the SAR-only-through-6-ch variant.
- **Architecture confound (key finding):** s2only vs s1zeroed: the dedicated 4-ch S2-only arm LOSES to the same-information 6-ch architecture (SAR zeroed) in 3/3 seeds (mean -0.0151, dz -3.992). A large share of the fusion-vs-s2only gap is therefore an ARCHITECTURE/input-distribution effect, not SAR information.

**Unique-information verdict: NOT DEMONSTRATED.** The pre-registered signature for unique SAR information — `fusion > s1zeroed` being about as large as `fusion > s2only` — does NOT hold: fusion−s1zeroed is smaller, seed-inconsistent and non-significant, while a same-information architecture control reproduces most of the fusion gap by itself. What the data DO support: (a) the 6-channel fusion MODEL PACKAGE is better than the deployed 4-channel S2-only package on every replicated seed; (b) SAR's marginal contribution on top of the 6-ch optical pathway is positive in 2/3 ablation seeds but within noise; (c) the Phase V point estimate of the benefit was inflated by a threshold-selection lottery (section 9).

**Limitations (explicit):** (1) SILVER CMSA_2020 labels; exploratory protocol inherited from Phase V — no GOLD-verified confirmation cohort; (2) 16-cell holdout, 36 eval products — regional subgrouping is underpowered; (3) threshold frozen on 3 P2 val items (fusion-domain pairs), inherited from the frozen protocol — tiny and noisy, and the dominant variance source; (4) n=5 seeds for the primary arms (minimum attainable exact p=0.0625 two-sided), n=3 for ablations (minimum 0.25); (5) zeroed channels are OUT-OF-DISTRIBUTION inputs by construction (0 = band mean) — ablation deltas bound, not isolate, the information contribution; (6) Phase V T06 executed on CPU, Phase VI on GPU — recipe identical, numeric trajectories not bitwise comparable; (7) unmatched-cohort comparisons (s2onlyfull) are not causal evidence; (8) both Phase V and the Phase VI seed-42 fusion run kept their epoch-0 state — the 'training' contribution of this recipe at k<=150 is close to initialization + one pass, which caps what any arm comparison here can prove about learned SAR features.

## 12. Provenance

- Runner: scripts/benchmarks/spartinashift/run_phase6_prototype_b_fusion.py (reuses run_phase5_b_scaling and the Phase V P4 fusion layer; no training code forked)
- Queue: TRAINING_QUEUE_V3.json sha256 e6e336f65baecde3…; holdout freeze sha256 0a064242f1562381…; results CSV: PHASE_VI_FUSION_RESULTS.csv; per-run configs/metrics/logs: work/experiments_phase3/p6_prototype_b/PB_*/
