# SpartinaFM V7 — Implementation & Joint Ablation (Phase VII P0-b + P1-a + P1-c)

Generated: 2026-12-08T23:03:15.874114+00:00  |  Runner: scripts/benchmarks/spartinashift/run_phase7_v7_prototype.py  |  Results: V7_ABLATION_RESULTS.csv  |  Run root: work/experiments_phase3/phase7_runs/

## 1. Scope

V7 is a **minimal research prototype** of the SpartinaFM concept — a C5-class lightweight hybrid encoder with a six-channel input stem, windowed multi-head self-attention at 1/8, a full-resolution convolutional decoder with skip connections to 1/1, and A4 pool-exact pw-recalibrated soft supervision. This is **NOT foundation-model pretraining**. The combined combination was NOT validated before this phase — the owner-mandated joint ablation below tests each ingredient's marginal effect.

## 2. V7 architecture spec (V7-B reference implementation)

V7-B = prototype C's **C5 LightHybridNet** (imported verbatim from run_phase6_prototype_c.build_model, no fork) with `in_ch=6`:

| stage | block | out channels | output stride |
|---|---|---|---|
| stem | Conv3x3-BN-ReLU x2 | 32 | 1/1 |
| s1 | Conv3x3(s2)-BN-ReLU x2 | 64 | 1/2 |
| s2 | Conv3x3(s2)-BN-ReLU x2 | 128 | 1/4 |
| s3 | Conv3x3(s2)-BN-ReLU x2 | 256 | 1/8 |
| bottleneck | windowed 8x8 MHSA (4 heads) + LayerNorm + FFN(256→512→256) | 256 | 1/8 |
| d3 | upsample x2 + concat(f3) + Conv3x3-BN-ReLU x2 | 128 | 1/4 |
| d2 | upsample x2 + concat(f2) + Conv3x3-BN-ReLU x2 | 64 | 1/2 |
| d1 | upsample x2 + concat(f1) + Conv3x3-BN-ReLU x2 | 32 | 1/1 |
| head | Conv3x3 → 1 logit | 1 | 1/1 |

- Parameters: **2,477,921** (6ch input)
- Output stride: **1 px** (attention bottleneck at 1/8, conv decoder with skips to 1/1; forward-shape verified per run).
- Memory / latency (V7-B s42, RTX 3090): peak VRAM 0.292 GB alloc / 0.846 GB reserved; 0.0144 s/tile on the 36-item holdout.
- Input stem: 4ch (S2 B2/B3/B4/B8) or 6ch (S2 + S1 VV/VH raw bands, validity = optical & SAR, NaN never synthesized — P4.load_fusion_any semantics).

## 3. Arms (frozen before any evaluation)

| arm | architecture | input | supervision | seeds |
|---|---|---|---|---|
| V7-A | C5 LightHybridNet | S2-only 4ch | A4 pw-soft | [42, 17, 2026, 7, 123] |
| V7-B | C5 LightHybridNet | six-channel | A4 pw-soft | [42, 17, 2026, 7, 123] |
| V7-C | C5 LightHybridNet | six-channel | A1 CMSA binary | [42, 17, 2026, 7, 123] |
| V7-D | C4 HighResSkipUNet | six-channel | A4 pw-soft | [42, 17, 2026, 7, 123] |
| V7-E | U-Net resnet18 | six-channel | A4 pw-soft | [42, 17, 2026, 7, 123] |

Paired contrasts (primary endpoint: pooled holdout IoU @thr_frozen): V7-B vs V7-A isolates the six-channel input package; V7-B vs V7-C isolates A4 soft supervision; V7-B vs V7-D isolates the C5 vs C4 architecture; V7-B vs V7-E isolates C5 vs the deployed U-Net. **Framing guard (Phase VI finding): the six-channel package must not be read as SAR-specific benefit — the Phase VI fusion ablation showed the 6ch capacity/input-distribution itself, not SAR content, drove most of the gain (architecture confound).**

## 4. Reuse map (imported, NOT forked)

| component | source |
|---|---|
| C4/C5 models, small_patch_metrics, boundary_f1_from_pred, verify_output_stride | run_phase6_prototype_c.build_model / small_patch_metrics / boundary_f1_from_pred |
| matched-pair cohort logic (pair_rows), s2-leg val items, exact Wilcoxon + paired blocks | run_phase6_prototype_b_fusion |
| A4 soft supervision maps (p5_supervision_maps) + pool-exact pw recalibration formula + infeasibility hard error | run_phase5_p5_multisource |
| selection/queue/items/loaders/_prep_single/make_model/grid_of_any/holdout_eval/dataset_checksum | run_phase5_b_scaling |
| fusion data layer (load_fusion_any, holdout_fusion_items, to_fusion_val_items) | run_phase5_p4_spartinashift_v2 |
| c2_bce_soft (A4 loss) | phase5_c2_supervision |
| loss_value, pad_to_size, THRS, per_cell_metrics | phase2_ablations / train / phase3_v2_baseline / evaluate |

New in this phase: orchestration only (arm matrix, generic v7_deep_train that mirrors B.deep_train/p5_deep_train structure with per-arm supervision construction + model builder, phase7 run root, calibration summary, CSV/MD writers, per-domain patch-geometry caches in the phase7 root).

## 5. Cohort & matching audit

Cluster-stratified k=100 selection (mode `clu`, cluster_stratified_sample) restricted to units with same-tertile 2020 S1+S2 QA-passed pairs — the fusion runner's matched-pair logic (P4.fusion_pairs_for_unit via PBF.pair_rows). ALL arms share the identical matched cohort per seed; V7-A trains on the S2 legs of the same observation pairs.

| seed | units selected | matched | excluded (no S1 pair) | obs pairs | train items |
|---|---|---|---|---|---|
| 42 | 100 | 98 | 2 | 245 | 245 |
| 17 | 100 | 95 | 5 | 237 | 237 |
| 2026 | 100 | 96 | 4 | 235 | 235 |
| 7 | 100 | 95 | 5 | 234 | 234 |
| 123 | 100 | 98 | 2 | 239 | 239 |

Evaluation: the frozen exploratory 16-cell holdout (sha 0a064242f1562381…) only. 6ch arms evaluate on the 36 same-tertile fusion pairs; V7-A on the S2 legs of the SAME pairs — verified to be the identical product set as the frozen P2-B holdout items. Threshold frozen on the P2 val items (0.30–0.70 sweep; fusion-domain pairs for 6ch arms, S2 legs for V7-A). stage_d_eval (26 units) and the sealed Reserve cells are asserted disjoint from everything used (never read).

## 6. Results

### 6.1 Per-arm pooled holdout IoU @thr_frozen

| arm | mean | sd | per-seed |
|---|---|---|---|
| V7-A | 0.0488 | 0.0322 | s42=0.0706, s17=0.0884, s2026=0.0298, s7=0.0480, s123=0.0071 |
| V7-B | 0.1830 | 0.0237 | s42=0.1786, s17=0.1601, s2026=0.1621, s7=0.2006, s123=0.2138 |
| V7-C | 0.0570 | 0.0587 | s42=0.0150, s17=0.0157, s2026=0.0433, s7=0.1575, s123=0.0537 |
| V7-D | 0.1343 | 0.0296 | s42=0.1499, s17=0.1297, s2026=0.0899, s7=0.1699, s123=0.1323 |
| V7-E | 0.1631 | 0.1097 | s42=0.1168, s17=0.1934, s2026=0.1628, s7=0.3211, s123=0.0214 |

### 6.2 Paired seed-level deltas (exact two-sided Wilcoxon)

- **V7-B vs V7-A [six-channel vs S2-only, same C5+A4] @thr_frozen**: mean delta +0.1343 IoU, improved/worse 5/0, p=0.0625 (n=5)
- **V7-B vs V7-C [A4 soft vs A1 binary, same C5+6ch] @thr_frozen**: mean delta +0.1260 IoU, improved/worse 5/0, p=0.0625 (n=5)
- **V7-B vs V7-D [C5 vs C4 architecture, same 6ch+A4] @thr_frozen**: mean delta +0.0487 IoU, improved/worse 5/0, p=0.0625 (n=5)
- **V7-B vs V7-E [C5 vs U-Net resnet18, same 6ch+A4] @thr_frozen**: mean delta +0.0199 IoU, improved/worse 2/3, p=1.0 (n=5)
- **V7-B vs V7-A [six-channel vs S2-only, same C5+A4] @thr05**: mean delta +0.1273 IoU, improved/worse 4/1, p=0.125 (n=5)
- **V7-B vs V7-C [A4 soft vs A1 binary, same C5+6ch] @thr05**: mean delta +0.1418 IoU, improved/worse 5/0, p=0.0625 (n=5)
- **V7-B vs V7-D [C5 vs C4 architecture, same 6ch+A4] @thr05**: mean delta +0.0453 IoU, improved/worse 4/1, p=0.125 (n=5)
- **V7-B vs V7-E [C5 vs U-Net resnet18, same 6ch+A4] @thr05**: mean delta -0.0059 IoU, improved/worse 3/2, p=1.0 (n=5)

## 7. Development decisions

1. **V7 = C5, not a new architecture.** V7 reuses prototype C's C5 LightHybridNet verbatim (it already implements the 1/8 windowed attention + full-res decoder + skips to 1/1). The V7 'concept' adds the six-channel stem and A4 supervision on top — both are data/supervision deltas, not architecture changes.
2. **C4 deep supervision kept** (V7-D): the aux heads are part of the C4 config identity in prototype C; aux losses are applied with the arm's supervision semantics (c2_bce_soft for A4 arms) so the aux heads stay trained.
3. **Matched cohort for all arms, including V7-A** (S2 legs of the same pairs) — the PB s2only date-matched convention, so the 6ch contrast is not confounded by cohort changes.
4. **Eval domain**: 6ch arms evaluate on fusion pairs; V7-A on the S2 legs of the same pairs (identical product set as the frozen P2-B holdout). Slight eval-mask difference (optical & SAR intersection vs optical-only) is inherited from the PB matched design.
5. **A4 pool-exact recalibration** on the actual matched training pool (no clamp, no fallback; p5 infeasibility hard error) — pw_rec and the achieved fixed point p* are recorded per run.
6. **Patch-geometry caches live in this run root** keyed by product-id sha; the p6_prototype_c cache is never written.
7. **Calibration** (new, thin): pooled Brier + 10-bin ECE + base rate on holdout eval pixels at raw probability level.

## 8. Limitations

- SILVER CMSA_2020 labels; exploratory protocol (no GOLD-verified confirmation cohort; stage_d_eval untouched).
- 16-cell holdout, 36 eval products; n=5 seeds per arm — the smallest attainable exact two-sided Wilcoxon p is 0.0625; NOT_DISTINGUISHABLE verdicts are expected and are reported as such.
- Threshold frozen on 3 P2 val items (inherited lottery; thr05 reported as the secondary that removes that degree of freedom).
- The matched cohort (≈98/100 units) is a subset of the k=100 clu selections; REUSED baseline rows (U-Net/SegFormer/C4/C5) come from the FULL clu cohorts and are therefore NOT strictly cohort-identical to the V7 arms — marked in the CSV and used only as context.
- Six-channel results must not be read as SAR information gains (Phase VI architecture-confound finding).
- GPU nondeterminism: run-to-run numeric trajectories differ; all comparisons are seed-paired within identical recipes.
