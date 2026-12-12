# Phase VIII P1 — Native-Resolution Representation Research
(30 m analysis grid vs native 10 m observation grid for small-patch Spartina
alterniflora recognition)

Generated: 2026-12-10T14:46:08.141562+00:00 | git: d590faf | agent: phase8_native_resolution

## 1. Owner question

Does the 30 m analysis grid (10 m Sentinel-2 SR bands aggregated DOWN by
average with the >=5/9 sub-pixel validity rule) discard information needed
for small-patch recognition? Median reference patch 0.27 ha; 96.5% of
components < 1 Prithvi token.

## 2. Data-availability audit (STEP 1; no downloads, no purchases)

- All three product legs behind the loaders are NATIVE 10 m rasters on disk:
  SD (work/spartinaset/stage_d/export/products, 813 products / 1626 tifs),
  P83 (work/spartinaset/pilot/export/products), V02 (work/issue21/export/
  products). S2 sr = B2/B3/B4/B8 at 10 m; S1 vvvh = VV/VH at 10 m pixel
  spacing; separate 0/1 validity rasters at 10 m.
- Audited grid consistency: within EVERY cell, all of its S2 sr rasters share
  exactly ONE native transform+shape (staged 172 cells, pilot 80, v1 53;
  zero multi-grid cells; zero cells present in more than one leg — 305
  S2-bearing cells total). A per-cell native grid is therefore well defined.
- Labels: CMSA_2020_30m fractional-occupancy supports (30 m reference).
  CM-SSM_2020_10m exists on disk but is EXTERNAL_REFERENCE_ONLY (license
  conflict) and is never used.
- A4 soft supervision (P5.p5_supervision_maps) is built ON the cell's 30 m
  analysis grid from the 9 modern 30 m supports => A4 soft maps are 30 m
  CONSTRUCTS. There is NO native 10 m A4 supervision on disk.
- Sentinel-1: staged rasters carry 10 m PIXEL SPACING (GEE IW GRD posting),
  NOT 10 m spatial resolution (~20 m x ~22 m actual IW GRD resolution).
  Pixel spacing and spatial resolution are documented separately per the
  directive; SAR "native 10 m" claims refer to posting only.
- VERDICT: native 10 m optical is broadly available locally => R2/R3/R4
  feasible; nothing was upsampled from 30 m to fake native resolution.

## 3. Registration audit (R4 gate)

Method: same-cell/same-tertile pairs; S1 VV resampled bilinearly onto the
cell's S2 native 10 m grid; gradient-magnitude NCC over integer shifts
[-8,8] px (native_res_REGISTRATION_AUDIT.json). 8 pairs measured; NCC peaks
within <= 2 px of identity (4/8 exactly at
identity; the strongest-coupling pair peaks exactly at (0,0) with monotonic
falloff). Gate (<= 2 px): OPEN — R4 run.
Residual misregistration up to 2 px (20 m) at 10 m posting is documented as
a limit on any SAR-spatial contribution at native grid.

## 4. Protected sets (HARD, verified per run)

- Confirmatory ledger: status CONSUMED_CONFIRMATORY, 26
  stage_d_eval units (c749d957b5e510ee…). Checked at every
  launch; the script REFUSES if the ledger is missing or the cohort size is
  not 26. Selected training units and all eval items are asserted disjoint.
- Sealed Reserve cells: asserted disjoint from selections.
- Phase VIII PROPOSED_FROZEN 25-unit cohort: NEVER touched by this script.
- Evaluation: frozen 16-cell exploratory holdout only
  (holdout_freeze.json sha 0a064242f1562381…).

## 5. Arms

| arm | grid | channels | supervision | cohort | runs |
|---|---|---|---|---|---|
| R1 (REUSED V7B_k100_s*) | 30 m aggregate | 6ch S2+S1 fusion | A4 soft | matched k=100 | 5 seeds, NOT retrained |
| R2 (native_res) | native 10 m | 4ch S2 | A1 binary CMSA | matched k=100 (S2 legs) | 5 seeds |
| R3 (native_res) | native 10 m | 4ch S2 | A4 soft (30 m construct, nearest-lifted) | matched k=100 (S2 legs) | 5 seeds |
| R4 (native_res, gated) | native 10 m | 6ch fusion (S1 onto S2 grid) | A4 soft | matched k=100 | 5 seeds |
| V7A (REUSED) | 30 m | 4ch | A4 | matched k=100 | clean resolution-only control for R3 |
| PC_C5 (REUSED) | 30 m | 4ch | A1 | full k=100 clu | control for R2 (DOCUMENTED cohort mismatch) |

## 6. Weak-supervision honesty (owner directive)

- Labels remain the 30 m reference. At 10 m the binary targets are a
  value-preserving NEAREST lift of the 30 m rasters — WEAK supervision, NOT
  native ground truth. Support edges may extend <= 1 native px.
- A4 soft targets are 30 m constructs nearest-lifted to the 10 m training
  grid; no native 10 m A4 supervision exists or is claimed.
- Normalization statistics are computed on the native 10 m training pool.
- Thresholds are frozen on each arm's own val domain (native 10 m val
  probabilities for native arms), inherited from the frozen P2-val protocol.

## 7. Evaluation protocol

- PRIMARY (R1-comparable, 30 m): native probabilities -> invalid-px NaN ->
  average-reprojection onto the 30 m analysis grid (exact inverse of the
  30 m input aggregation, same >=5/9 sub-pixel validity rule) -> scored
  against the UNCHANGED 30 m reference labels/eval masks (per_cell_metrics,
  pooled counts, PC.small_patch_metrics on the 30 m geometry, boundary F1 at
  1 px = 30 m). Deltas vs R1/V7A/PC_C5 are computed in this protocol.
  PHYSICAL TOLERANCE: bf1_1px_30m uses a +/-30 m boundary band; bf1_2px_30m
  uses +/-60 m. These are agreement-with-30m-reference metrics, not
  validated 10 m boundary accuracy.
- SECONDARY (native 10 m): v7_deep_train's holdout on the nearest-lifted
  labels; small-patch geometry recomputed at native px (0.01 ha/px;
  component structure preserved 1:1 by the lift); boundary F1 at 1 px = 10 m
  (+/-10 m band; 2 px = +/-20 m). Weak-vs-valid distinction: the
  native-protocol scores use lifted labels and are therefore WEAK EVALUATION
  (same 30 m effective reference, finer pixel mesh); they are reported for
  completeness, never as an independent accuracy claim. Boundary F1 values
  at +/-10 m and +/-30 m tolerance are NOT directly comparable.
- Area-estimation uncertainty: per-unit predicted-positive area vs reference
  area (signed_area_bias_ha) with cluster (cell) bootstrap 95% CI
  (n_boot 2000, seed 2026).
- Spatial registration error: measured (Section 3), <= 2 px at 10 m posting.
- GPU peak: per-run vram_peak (MiB); inference throughput: native px/s over
  the holdout.

## 8. Results — 30 m-comparable protocol (primary; mean over seeds)

| arm | iou30_frozen | f1_30_frozen | precision30_frozen | recall30_frozen | bf1_1px_30m | sp_bin_0_0.1ha_30m | sp_bin_0.1_0.5ha_30m | sp_bin_0.5_1ha_30m | sp_bin_1_5ha_30m | sp_bin_gt5ha_30m | objdetrecall_30m |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R2_native4ch_a1 | 0.0394 | 0.074 | 0.0778 | 0.1141 | 0.0792 | 0.1113 | 0.1232 | 0.1335 | 0.1563 | 0.1118 | 0.1243 |
| R3_native4ch_a4 | 0.0844 | 0.1531 | 0.1162 | 0.3075 | 0.1244 | 0.2879 | 0.3928 | 0.4404 | 0.4631 | 0.2972 | 0.3809 |
| R4_native6ch_a4 | 0.1047 | 0.187 | 0.251 | 0.2334 | 0.1263 | 0.2195 | 0.2363 | 0.3242 | 0.2969 | 0.2293 | 0.2621 |
| R1_V7B_30m_6ch_a4 | 0.183 | 0.3089 | 0.3738 | 0.3516 | 0.1434 | 0.2109 | 0.2379 | 0.3303 | 0.3293 | 0.3555 | 0.2722 |
| V7A_30m_4ch_a4 | 0.0488 | 0.0916 | 0.1227 | 0.2194 | 0.1096 | 0.2848 | 0.3576 | 0.3947 | 0.4113 | 0.2056 | 0.3482 |
| PC_C5_30m_4ch_a1 | 0.057 | 0.1055 | 0.1216 | 0.1442 | — | 0.2444 | 0.2301 | 0.2605 | 0.2804 | 0.1344 | — |

(30 m rows for reused arms come from their own metrics.json; native arms are
scored with the identical protocol. Boundary F1 px size: 30 m for all rows in
this table.)

## 9. Results — native 10 m protocol (secondary; weak evaluation)

| arm | iou10_native_frozen | f1_10_native_frozen | bf1_1px_10m_native | sp_bin_0_0.1ha_native | objdetrecall_native |
|---|---|---|---|---|---|
| R2_native4ch_a1 | 0.0393 | 0.074 | 0.0664 | 0.1225 | 0.129 |
| R3_native4ch_a4 | 0.0834 | 0.1515 | 0.1063 | 0.2969 | 0.3654 |
| R4_native6ch_a4 | 0.1036 | 0.1853 | 0.0982 | 0.2268 | 0.2543 |

Per-seed 30 m IoU (frozen thr):
- R2_native4ch_a1: s42=0.04753477007893748, s17=0.02386810162890757, s2026=0.01333031915682118, s7=0.0994224109233833, s123=0.012911438443353337
- R3_native4ch_a4: s42=0.10365706538598526, s17=0.11112921078462085, s2026=0.04976186522652455, s7=0.13339848034620985, s123=0.02424433249370277
- R4_native6ch_a4: s42=0.1595323814869064, s17=0.0377093715704442, s2026=0.09286137811813634, s7=0.10276911076443057, s123=0.13051482010812154

## 10. Paired seed-level statistics (exact two-sided Wilcoxon)

- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: iou30_frozen: mean_delta=0.035652 dz=1.253 p=0.0625 n=5 per_seed=[0.033011, 0.022731, 0.01993, 0.08542, 0.017166]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: f1_30_frozen: mean_delta=0.061491 dz=1.312 p=0.0625 n=5 per_seed=[0.055874, 0.037592, 0.036871, 0.143831, 0.033284]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: bf1_1px_30m: mean_delta=0.014816 dz=0.538 p=0.4375 n=5 per_seed=[-0.014407, 0.040621, -0.003427, 0.047367, 0.003924]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: sp_bin_0_0.1ha_30m: mean_delta=0.003113 dz=0.023 p=1.0 n=5 per_seed=[-0.066148, 0.07393, 0.058366, -0.194553, 0.143969]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: sp_bin_0.1_0.5ha_30m: mean_delta=0.0352 dz=0.3 p=0.625 n=5 per_seed=[-0.033333, 0.142667, 0.028, -0.118667, 0.157333]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: sp_bin_0.5_1ha_30m: mean_delta=0.045664 dz=0.735 p=0.1875 n=5 per_seed=[0.049558, 0.035398, 0.00177, -0.00708, 0.148673]
- R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4) :: objdetrecall_30m: mean_delta=0.032698 dz=0.311 p=0.625 n=5 per_seed=[-0.012262, 0.108992, 0.032698, -0.117166, 0.151226]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: iou30_frozen: mean_delta=-0.078372 dz=-2.033 p=0.0625 n=5 per_seed=[-0.019058, -0.122426, -0.069233, -0.097811, -0.08333]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: f1_30_frozen: mean_delta=-0.121902 dz=-1.909 p=0.0625 n=5 per_seed=[-0.027892, -0.203385, -0.109027, -0.147756, -0.121449]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: bf1_1px_30m: mean_delta=-0.017122 dz=-0.461 p=0.4375 n=5 per_seed=[0.00353, 0.017575, -0.008782, -0.078951, -0.018982]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: sp_bin_0_0.1ha_30m: mean_delta=0.00856 dz=0.093 p=1.0 n=5 per_seed=[0.120623, -0.124514, 0.058366, -0.027237, 0.015564]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: sp_bin_0.1_0.5ha_30m: mean_delta=-0.0016 dz=-0.02 p=0.8125 n=5 per_seed=[0.118667, -0.102667, -0.021333, -0.017333, 0.014667]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: sp_bin_0.5_1ha_30m: mean_delta=-0.006018 dz=-0.041 p=1.0 n=5 per_seed=[0.19823, -0.168142, -0.00531, -0.120354, 0.065487]
- R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4) :: objdetrecall_30m: mean_delta=-0.010082 dz=-0.084 p=1.0 n=5 per_seed=[0.148501, -0.175749, 0.023161, -0.061308, 0.014986]
- R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: matched vs full-clu) :: iou30_frozen: mean_delta=-0.017584 dz=-0.754 p=0.1875 n=5 per_seed=[0.012756, -0.005292, -0.048788, -0.028914, -0.017683]
- R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: matched vs full-clu) :: f1_30_frozen: mean_delta=-0.031533 dz=-0.742 p=0.1875 n=5 per_seed=[0.023536, -0.010045, -0.09066, -0.046616, -0.033878]
- R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: matched vs full-clu) :: sp_bin_0_0.1ha_30m: mean_delta=-0.133074 dz=-0.483 p=0.4375 n=5 per_seed=[0.2607, 0.011673, -0.357977, -0.40856, -0.171206]
- R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: matched vs full-clu) :: sp_bin_0.1_0.5ha_30m: mean_delta=-0.106933 dz=-0.471 p=0.4375 n=5 per_seed=[0.222667, 0.008, -0.250667, -0.353333, -0.161333]
- R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: matched vs full-clu) :: sp_bin_0.5_1ha_30m: mean_delta=-0.12708 dz=-0.648 p=0.1875 n=5 per_seed=[0.157522, -0.00177, -0.286726, -0.235398, -0.269027]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: iou30_frozen: mean_delta=-0.045025 dz=-1.582 p=0.0625 n=5 per_seed=[-0.056122, -0.087261, -0.036432, -0.033976, -0.011333]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: f1_30_frozen: mean_delta=-0.079074 dz=-1.594 p=0.0625 n=5 per_seed=[-0.097087, -0.153406, -0.068496, -0.054533, -0.021847]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: bf1_1px_30m: mean_delta=-0.045122 dz=-1.006 p=0.125 n=5 per_seed=[-0.048576, -0.108135, 0.015638, -0.055529, -0.029008]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: sp_bin_0_0.1ha_30m: mean_delta=-0.176654 dz=-0.818 p=0.1875 n=5 per_seed=[0.116732, -0.116732, -0.48249, -0.167315, -0.233463]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: sp_bin_0.1_0.5ha_30m: mean_delta=-0.2696 dz=-1.584 p=0.0625 n=5 per_seed=[-0.004, -0.314667, -0.465333, -0.330667, -0.233333]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: sp_bin_0.5_1ha_30m: mean_delta=-0.306903 dz=-1.838 p=0.0625 n=5 per_seed=[-0.100885, -0.4, -0.522124, -0.322124, -0.189381]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: objdetrecall_30m: mean_delta=-0.256676 dz=-1.505 p=0.0625 n=5 per_seed=[-0.012262, -0.313351, -0.485014, -0.250681, -0.222071]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: iou10_native_frozen: mean_delta=-0.044099 dz=-1.572 p=0.0625 n=5 per_seed=[-0.054324, -0.085982, -0.035599, -0.03382, -0.01077]
- R2_vs_R3 supervision contrast at native grid (A1 vs A4) :: sp_bin_0_0.1ha_native: mean_delta=-0.174428 dz=-0.639 p=0.3125 n=5 per_seed=[0.158859, -0.026066, -0.538922, -0.121522, -0.344487]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: iou30_frozen: mean_delta=-0.098611 dz=-1.766 p=0.0625 n=5 per_seed=[-0.074934, -0.049006, -0.112332, -0.067182, -0.189601]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: f1_30_frozen: mean_delta=-0.155832 dz=-1.682 p=0.0625 n=5 per_seed=[-0.115215, -0.076034, -0.184163, -0.098744, -0.305002]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: bf1_1px_30m: mean_delta=-0.019007 dz=-0.416 p=0.4375 n=5 per_seed=[0.030201, 0.015749, -0.033622, -0.021325, -0.086039]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: sp_bin_0_0.1ha_30m: mean_delta=0.077043 dz=0.792 p=0.1875 n=5 per_seed=[0.136187, 0.058366, 0.081712, 0.182879, -0.07393]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: sp_bin_0.1_0.5ha_30m: mean_delta=0.154933 dz=0.835 p=0.1875 n=5 per_seed=[0.204, 0.278667, 0.070667, 0.344, -0.122667]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: sp_bin_0.5_1ha_30m: mean_delta=0.110088 dz=0.548 p=0.3125 n=5 per_seed=[0.173451, 0.19115, 0.028319, 0.345133, -0.187611]
- R3_vs_V7B native-optical vs 30m-fusion (channels+resolution) :: objdetrecall_30m: mean_delta=0.108719 dz=0.672 p=0.1875 n=5 per_seed=[0.178474, 0.182561, 0.050409, 0.275204, -0.143052]

## 11. Controls and residual mismatches (no causal claims from unmatched arms)

- R3 vs V7A: identical cohort/arch/supervision/epochs; ONLY the input grid
  (10 m native vs 30 m aggregate), normalization pool, and the val domain of
  the frozen threshold differ. Clean resolution contrast.
- R4 vs V7B: identical except grid + S1 bilinear reprojection onto the S2
  grid (measured <= 2 px registration). Clean within the measured
  registration limit.
- R2 vs PC_C5: supervision identical (A1), grid differs, AND the cohort
  differs (matched S2-legs vs full-clu k=100) — DOCUMENTED mismatch; no
  causal resolution claim from this pair alone; R2-vs-R3 (supervision at
  native) and R2-vs-V7A are reported for triangulation.
- Compute budget: identical recipe (epochs/patience/optimizer); wall time
  differs with pixel count (documented per run); comparable training-area
  footprint (same cohort), label quality (same 30 m reference), patch size.

## 12. Honest verdict

- Data availability: native 10 m optical (and SAR posting) EXISTS locally for
  every leg => this phase is NOT DATA_BOUND for R2/R3
  nor R4.
- 15 of 15 native-arm runs completed (all 15)
- R4 integrity note: attempt 1 (5 seeds) trained to completion but crashed in the 30 m-comparable scoring step (the 30 m fallback loader could not resolve joined fusion pair ids); the loader bug was fixed (fusion items routed through the unpatched P4.load_fusion_any) and the 5 seeds were retrained end-to-end through the identical code path; attempt-1 train logs are retained as R4_native6ch_a4_s*.attempt1_crashed_in_scoring.log.
- Measured contrasts (paired seeds, exact Wilcoxon):
- R3 (native 10 m optical) vs V7A (30 m optical); same matched cohort/4ch/A4: IoU mean delta +0.0357 (5/5 seeds positive; exact p=0.0625)
- R4 (native 10 m fusion) vs R1/V7B (30 m fusion); same matched cohort/6ch/A4: IoU mean delta -0.0784 (0/5 seeds positive; exact p=0.0625)
- R2 (native 10 m, A1) vs PC_C5 (30 m, A1); cohort mismatch documented: IoU mean delta -0.0176 (1/5 seeds positive; exact p=0.1875)
- R2 (A1) vs R3 (A4) at native; supervision contrast: IoU mean delta -0.0450 (0/5 seeds positive; exact p=0.0625)
- Smallest patches (<0.1 ha): recall delta vs V7A +0.0031, per-seed [-0.066148, 0.07393, 0.058366, -0.194553, 0.143969] (sign-mixed, p=1.0). HONEST CEILING: at the 30 m reference a <0.1 ha patch is ~1-1.1 CMSA px and the >=0.90-fraction labelling rule marks sub-pixel objects mixed/excluded, so the weak evaluation itself cannot credit sub-pixel recognition — this bin cannot evidence or refute a native-resolution small-patch gain. A VALID small-patch answer requires native 10 m ground truth (DATA_BOUND).
- Interpretation discipline: only the matched contrasts above carry causal
  weight (each differs from its control by the input grid alone, within the
  measured <=2 px registration limit for SAR). R3-vs-V7B/R2-vs-V7A pairs mix
  channels and/or supervision and are reported for triangulation only.
- Weak-vs-valid evaluation: all 10 m-grid "accuracy" numbers are weak
  evaluations against the 30 m reference; the valid evaluation grid remains
  the 30 m analysis grid (Section 7). No upsampling of labels or predictions
  is presented as native ground truth.

## 13. DATA_BOUND items

- Native 10 m GROUND TRUTH labels do not exist (only the 30 m reference and
  the license-conflicted CM-SSM_2020_10m). Any native-resolution VALID
  evaluation requires new GOLD/UAV/field labels at 10 m — acquisition
  requirement, not runnable locally.
- Sentinel-1 at TRUE ~20 m-native (unresampled) GRD products are not staged
  locally (only 10 m postings); a native-SAR-resolution arm beyond posting
  would require new data acquisition.
- GPU-CONTENTION note: All 15 native-arm runs obtained GPU slots under the shared PROGRESS.json flock protocol (<=3 concurrent across phase8 agents, GPUs 1-3 only, GPU 0 prohibited, <4096 MiB free per launch, ONE run per GPU; foreign jobs never touched).
