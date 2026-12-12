# SpartinaShift V2 — Phase V P4 scientific report (Agent D)

Generated from executed runs only; queued-but-not-run items are marked
`NOT_RUN`. Frozen inputs: TRAINING_QUEUE_V3 (sha e6e336f6, 227 dev units /
44 clusters), holdout freeze (sha 0a064242, 16 cells / 15 adjacency site
groups), Registry V3 (A4 frozen), G2 export index (20 products, 3 cells).

**Evaluation-status discipline.** The 26-unit stage_d_eval cohort is a
FROZEN confirmation cohort: it was never read, never used for selection,
and is reserved for a single-shot Owner-controlled confirmation. Every
evaluation in this report is therefore labeled **exploratory**. No model,
threshold or cohort decision in P4 was made on any evaluation cohort
reported here: thresholds inherit the frozen P2-positive-val protocol used
by every Phase IV/V run, and final models were fixed before their
pre-specified evaluations were run.

**Support (measured, from TRAINING_QUEUE_V3 + label supports):**
- dev cohort: 227 units / 44 clusters; CMSA_2020
  positive support 482.6529 km2; EO = S1 520 +
  S2 526 QA-pass products, ALL year 2020 (autumn tertiles);
  520 same-tertile S1+S2 pairs.
- Label provenance: SILVER CMSA_2020 binary supports (ID_S2_CMSA2020);
  background = WEAK (no verified negatives); CM-SSM-2020 external-reference
  only (never training); GEODATA-era strata excluded.
- Sensor coverage: sentinel-1 (VV/VH) + sentinel-2 (B2/B3/B4/B8) only; no
  Landsat with labels in any landed cohort.

**Track verdicts (SPARTINASHIFT_V2_SUPPORT_MATRIX.csv):**
| Track | Verdict | Outcome |
|---|---|---|
| T01 in-domain spatial | EXECUTABLE | EXECUTED from existing runs (5 seeds, cluster bootstrap) |
| T02 cross-estuary LOO | EXECUTABLE | EXECUTED — 3 sea-group folds, seed 42 (CPU fallback; near-zero transfer) |
| T03 cross-province LOO | EXECUTABLE | EXECUTED — 3 province-group folds, seed 42 (Jiangsu transfers; SE/south near-zero) |
| T04 cross-year | PARTIAL | EXECUTED label-free on 3 G2 cells (treatment-confounded, no accuracy) |
| T05 cross-sensor | DATA_BOUND | no label-bearing second sensor anywhere in landed cohorts |
| T06 S2+S1 fusion | EXECUTABLE | EXECUTED — paired k=100 arms (fusion 0.0596 vs S2-only 0.0076) |
| T07 missing modality | EXECUTABLE | EXECUTED on the fusion checkpoint (S1-zeroed 0.0098 vs full 0.0405) |
| T08 sparse temporal | PARTIAL | per-tertile stratification executed; training contrast NOT RUN |

**Cross-track note:** the T02 centralseg fold and the T03 provse fold
evaluate nearly the same held-out units (East China Sea dev units ≈
Zhejiang+Fujian province units; both 79 cells / 156 items) and their
identical pooled IoU (0.0096) is expected, not a bug — the two tracks
differ in which north/south units remain in training.

**Execution-status disclosure:** a foreign GPU job occupied GPUs 1/2
(after the P2 agent finished) through the queue window; per the owner
GPU policy the matrix fell back to CPU for 7 of 8 training runs and took
policy GPU 1 (2.3 GB used, <4 GB, P2 done) for one fold
(V2_T03_provsouth). All runs use the identical frozen recipe; device is
recorded per row in SPARTINASHIFT_V2_FINAL_RESULTS.csv.

**T01 headline (existing runs, pooled IoU on the frozen holdout):**
seeds = [0.0794, 0.1022, 0.0018, 0.1328, 0.0991]

## T01 — in-domain spatial generalization (EXECUTED, existing runs)

- Training cohort: 200-unit cluster-stratified dev subsets (all 44 dev clusters touched; pilot83 + Stage D legs).
- Validation cohort: frozen P2 positive val items (threshold frozen there; identical to Phase IV).
- Evaluation cohort: FROZEN 16-cell holdout (sha 0a064242; pilot/panel legs; 15 adjacency site groups; zero queue overlap by construction).
- Independent spatial support: 15 site groups (n_clusters=15).
- Flag: **exploratory** (frozen-holdout is the standard exploratory eval; the confirmation cohort is untouched).

| run | seed | thr | pooled IoU [95% CI] | mean per-cell IoU [95% CI] | F1 | precision | recall |
|---|---|---|---|---|---|---|---|
| B_unet_k200_clu_s42_20261207 | 42 | 0.3 | 0.0794 [0.0404, 0.1347] | 0.0672 [0.0353, 0.1072] | 0.1472 | 0.1155 | 0.2030 |
| B_unet_k200_clu_s17_20261207 | 17 | 0.3 | 0.1022 [0.0566, 0.1520] | 0.0695 [0.0384, 0.1075] | 0.1854 | 0.1373 | 0.2857 |
| B_unet_k200_clu_s2026_20261207 | 2026 | 0.55 | 0.0018 [0.0000, 0.0066] | 0.0031 [0.0000, 0.0068] | 0.0036 | 0.0021 | 0.0125 |
| B_unet_k200_clu_s7_20261207 | 7 | 0.4 | 0.1328 [0.0083, 0.2613] | 0.0492 [0.0043, 0.1140] | 0.2345 | 0.1873 | 0.3134 |
| B_unet_k200_clu_s123_20261207 | 123 | 0.65 | 0.0991 [0.0319, 0.3126] | 0.0898 [0.0441, 0.1445] | 0.1804 | 0.3015 | 0.1287 |

Across 5 seeds: pooled IoU mean 0.0831 ± sd 0.0441 (site-cluster bootstrap CIs above; single-seed CIs do not average to a cross-seed CI).


**Failure cases (worst-8 cell-products across seeds):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00223-C00047 | P83_R00223-C00047_S2_2020_E | 0.0 | 0.0 | 0.0 | 62 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00047 | P83_R00223-C00047_S2_2020_L | 0.0 | 0.0 | 0.0 | 185 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00047 | P83_R00223-C00047_S2_2020_M | 0.0 | 0.0 | 0.0 | 98 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00232-C00086 | P83_R00232-C00086_S2_2020_M | 0.0 | 0.0 | 0.0 | 2 | near-zero positive support (2 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00320-C00161 | V02_R00320-C00161_S2_2020_L | 0.0 | 0.0 | 0.0 | 434 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00338-C00154 | P83_R00338-C00154_S2_2020_M | 0.0 | 0.0 | 0.0 | 116 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00374-C00138 | V02_R00374-C00138_S2_2020_E | 0.0 | 0.0 | 0.0 | 36 | near-zero positive support (36 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00374-C00138 | V02_R00374-C00138_S2_2020_L | 0.0 | 0.0 | 0.0 | 36 | near-zero positive support (36 px) — background-weak SILVER labels make IoU dominated by false positives |

## T08 — sparse temporal (PARTIAL: stratification executed, training contrast NOT RUN)

All 227 dev units carry 2020-only labels (autumn tertiles EARLY/MID/LATE, up to 3 observations per unit). A supervised sparse-vs-full temporal TRAINING contrast therefore degenerates to a per-unit observation-count contrast and was NOT run. Executable part reported here: per-tertile stratification of the T01 runs' frozen-threshold predictions on the frozen holdout (5 seeds pooled):

| tertile | n products | pooled IoU | mean per-cell IoU |
|---|---|---|---|
| EARLY | 40 | 0.0471 | 0.0318 |
| MID | 65 | 0.0697 | 0.0768 |
| LATE | 75 | 0.0527 | 0.0503 |

Protocol recorded for a future authorized run: train two arms on the SAME cluster-stratified unit set — (a) all landed tertiles per unit vs (b) one seeded-random tertile per unit — identical recipe/threshold protocol, frozen-holdout eval; RUN_ID V2_T08_sparsesingle_s42.

## T04 — cross-year, 2020-trained model on 2024/2025 G2 (EXECUTED, label-free)

- Cohort: 3 cells (CNA10K-R00342-C00158, CNA10K-R00348-C00155, CNA10K-R00348-C00156) with 2020 P83 baselines and 2024/2025 G2 acquisitions (15 S2 products).
- Management events: M3, M4
- **Treatment caveat (binding):** Chongming N-coast treatment STARTED 2024-12; 2024-autumn = immediate PRE/MID-treatment, 2025 = post-treatment. Predicted-area change is a confounded mix of model behaviour and real treatment-driven vegetation change; it is NEVER reported as pure temporal drift.
- No 2024/2025 label supports exist: no IoU/F1 is computable or claimed for 2024/2025.

| cell | year | tertile | obs date | event | valid km2 | pred pos km2 (thr) | pred pos km2 (0.5) |
|---|---|---|---|---|---|---|---|
| CNA10K-R00342-C00158 | 2024 | LATE | 2024-11-03 | M4 | 107.3691 | 12.5676 | 8.3295 |
| CNA10K-R00342-C00158 | 2024 | MID | 2024-10-11 | M4 | 93.4938 | 22.7412 | 16.038 |
| CNA10K-R00342-C00158 | 2025 | EARLY | 2025-10-06 | M4 | 130.0626 | 9.1233 | 7.5438 |
| CNA10K-R00342-C00158 | 2025 | LATE | 2025-11-15 | M4 | 92.1267 | 20.0511 | 12.1104 |
| CNA10K-R00342-C00158 | 2025 | MID | 2025-10-24 | M4 | 128.0736 | 7.3665 | 6.0786 |
| CNA10K-R00348-C00155 | 2024 | LATE | 2024-11-03 | M3 | 102.4911 | 6.8751 | 5.5638 |
| CNA10K-R00348-C00155 | 2024 | MID | 2024-10-11 | M3 | 68.1849 | 4.2705 | 2.979 |
| CNA10K-R00348-C00155 | 2025 | EARLY | 2025-10-06 | M3 | 133.6311 | 6.9453 | 6.3981 |
| CNA10K-R00348-C00155 | 2025 | LATE | 2025-11-13 | M3 | 135.6264 | 7.2612 | 6.5979 |
| CNA10K-R00348-C00155 | 2025 | MID | 2025-10-09 | M3 | 72.153 | 3.1977 | 2.277 |
| CNA10K-R00348-C00156 | 2024 | LATE | 2024-11-03 | M3 | 120.5172 | 11.0934 | 7.1406 |
| CNA10K-R00348-C00156 | 2024 | MID | 2024-10-11 | M3 | 78.8976 | 9.3816 | 5.8365 |
| CNA10K-R00348-C00156 | 2025 | EARLY | 2025-10-06 | M3 | 133.1217 | 7.4061 | 5.1966 |
| CNA10K-R00348-C00156 | 2025 | LATE | 2025-11-13 | M3 | 135.9918 | 10.4247 | 7.7778 |
| CNA10K-R00348-C00156 | 2025 | MID | 2025-10-09 | M3 | 29.2887 | 8.487 | 5.1921 |

**2020 baseline context (same checkpoint, training-pool cells — fit, not generalization):**

| cell | product | IoU vs CMSA_2020 | note |
|---|---|---|---|
| CNA10K-R00342-C00158 | P83_R00342-C00158_S2_2020_E | 0.12194545540483055 | cell NOT in k200_s42 train pool (cluster-level neighbourhood may still be seen) |
| CNA10K-R00342-C00158 | P83_R00342-C00158_S2_2020_L | 0.08589865024863841 | cell NOT in k200_s42 train pool (cluster-level neighbourhood may still be seen) |
| CNA10K-R00342-C00158 | P83_R00342-C00158_S2_2020_M | 0.10376387141059375 | cell NOT in k200_s42 train pool (cluster-level neighbourhood may still be seen) |
| CNA10K-R00348-C00155 | P83_R00348-C00155_S2_2020_E | 0.015759912817503562 | training-pool cell: 2020 IoU is fit, not generalization |
| CNA10K-R00348-C00155 | P83_R00348-C00155_S2_2020_L | 0.004082575874287475 | training-pool cell: 2020 IoU is fit, not generalization |
| CNA10K-R00348-C00155 | P83_R00348-C00155_S2_2020_M | 0.0 | training-pool cell: 2020 IoU is fit, not generalization |
| CNA10K-R00348-C00156 | P83_R00348-C00156_S2_2020_E | 0.006725270069900445 | training-pool cell: 2020 IoU is fit, not generalization |
| CNA10K-R00348-C00156 | P83_R00348-C00156_S2_2020_L | 0.004781997187060478 | training-pool cell: 2020 IoU is fit, not generalization |
| CNA10K-R00348-C00156 | P83_R00348-C00156_S2_2020_M | 0.0 | training-pool cell: 2020 IoU is fit, not generalization |

Failure-case analogue (largest predicted change): see per-product predicted areas above; no accuracy failure is defined without labels.

## T02 — leave-one-region-out fold `centralseg` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (370 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (79 cells / 156 S2-CMSA_2020 items).
- Independent spatial support: 12 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.0096 [0.0011, 0.0394]; mean per-cell IoU 0.0182 [0.0015, 0.0530]; F1 0.0190; precision 0.0098; recall 0.3579; thr 0.3; device cpu; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00257-C00127 | SD_R00257-C00127_S2_2020_L | 0.0 | 0.0 | 0.0 | 70 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00257-C00128 | SD_R00257-C00128_S2_2020_L | 0.0 | 0.0 | 0.0 | 89 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00257-C00128 | SD_R00257-C00128_S2_2020_M | 0.0 | 0.0 | 0.0 | 89 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00258-C00129 | SD_R00258-C00129_S2_2020_L | 0.0 | 0.0 | 0.0 | 783 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00263-C00129 | SD_R00263-C00129_S2_2020_M | 0.0 | 0.0 | 0.0 | 1 | near-zero positive support (1 px) — background-weak SILVER labels make IoU dominated by false positives |

## T02 — leave-one-region-out fold `northseg` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (209 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (113 cells / 317 S2-CMSA_2020 items).
- Independent spatial support: 23 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.0264 [0.0141, 0.0326]; mean per-cell IoU 0.0159 [0.0072, 0.0225]; F1 0.0515; precision 0.1008; recall 0.0345; thr 0.7; device cpu; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00337-C00153 | SD_R00337-C00153_S2_2020_E | 0.0 | 0.0 | 0.0 | 47 | near-zero positive support (47 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00339-C00155 | P83_R00339-C00155_S2_2020_E | 0.0 | 0.0 | 0.0 | 167 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00339-C00155 | P83_R00339-C00155_S2_2020_L | 0.0 | 0.0 | 0.0 | 183 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00339-C00155 | P83_R00339-C00155_S2_2020_M | 0.0 | 0.0 | 0.0 | 183 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00339-C00156 | SD_R00339-C00156_S2_2020_E | 0.0 | 0.0 | 0.0 | 139 | severe over-prediction (precision<0.10; background-weak labels) |

## T02 — leave-one-region-out fold `southseg` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (473 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (22 cells / 53 S2-CMSA_2020 items).
- Independent spatial support: 8 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.0322 [0.0073, 0.1377]; mean per-cell IoU 0.0410 [0.0072, 0.1315]; F1 0.0624; precision 0.0936; recall 0.0468; thr 0.55; device cpu; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00223-C00045 | P83_R00223-C00045_S2_2020_E | 0.0 | 0.0 | 0.0 | 544 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00045 | P83_R00223-C00045_S2_2020_L | 0.0 | 0.0 | 0.0 | 635 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00045 | P83_R00223-C00045_S2_2020_M | 0.0 | None | 0.0 | 620 | severe under-prediction (recall<0.10) |
| CNA10K-R00223-C00046 | P83_R00223-C00046_S2_2020_E | 0.0 | None | 0.0 | 498 | severe under-prediction (recall<0.10) |
| CNA10K-R00223-C00046 | P83_R00223-C00046_S2_2020_L | 0.0 | None | 0.0 | 678 | severe under-prediction (recall<0.10) |

## T03 — leave-one-region-out fold `provjiangsu` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (401 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (46 cells / 125 S2-CMSA_2020 items).
- Independent spatial support: 10 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.1057 [0.0461, 0.1267]; mean per-cell IoU 0.0658 [0.0354, 0.0843]; F1 0.1913; precision 0.1502; recall 0.2634; thr 0.3; device cpu; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00350-C00151 | SD_R00350-C00151_S2_2020_E | 0.0 | 0.0 | 0.0 | 2 | near-zero positive support (2 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00350-C00151 | SD_R00350-C00151_S2_2020_L | 0.0 | 0.0 | 0.0 | 1 | near-zero positive support (1 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00350-C00157 | SD_R00350-C00157_S2_2020_L | 0.0 | 0.0 | 0.0 | 38 | near-zero positive support (38 px) — background-weak SILVER labels make IoU dominated by false positives |
| CNA10K-R00351-C00156 | SD_R00351-C00156_S2_2020_M | 0.0 | 0.0 | 0.0 | 338 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00353-C00152 | SD_R00353-C00152_S2_2020_L | 0.0 | 0.0 | 0.0 | 276 | severe over-prediction (precision<0.10; background-weak labels) |

## T03 — leave-one-region-out fold `provse` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (370 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (79 cells / 156 S2-CMSA_2020 items).
- Independent spatial support: 12 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.0096 [0.0011, 0.0394]; mean per-cell IoU 0.0182 [0.0015, 0.0530]; F1 0.0190; precision 0.0098; recall 0.3579; thr 0.3; device cpu; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00257-C00127 | SD_R00257-C00127_S2_2020_L | 0.0 | 0.0 | 0.0 | 70 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00257-C00128 | SD_R00257-C00128_S2_2020_L | 0.0 | 0.0 | 0.0 | 89 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00257-C00128 | SD_R00257-C00128_S2_2020_M | 0.0 | 0.0 | 0.0 | 89 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00258-C00129 | SD_R00258-C00129_S2_2020_L | 0.0 | 0.0 | 0.0 | 783 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00263-C00129 | SD_R00263-C00129_S2_2020_M | 0.0 | 0.0 | 0.0 | 1 | near-zero positive support (1 px) — background-weak SILVER labels make IoU dominated by false positives |

## T03 — leave-one-region-out fold `provsouth` (EXECUTED, exploratory)

- Training cohort: all dev units OUTSIDE the held-out region (473 usable S2 items).
- Validation cohort: frozen P2 positive val items (threshold inherited; never re-selected per fold).
- Evaluation cohort: held-out region dev units (22 cells / 53 S2-CMSA_2020 items).
- Independent spatial support: 8 queue clusters (2 km ecological coupling).
- Label provenance: SILVER CMSA_2020 binary (background WEAK).
- Flag: **exploratory**.

- Pooled IoU 0.0477 [0.0166, 0.0856]; mean per-cell IoU 0.0460 [0.0169, 0.0904]; F1 0.0910; precision 0.0570; recall 0.2252; thr 0.3; device cuda:0; epochs 40

- Protocol caveat (disclosed, identical across folds): early-stopping/threshold val cells are the frozen P2 pilot cells (Shanghai, Yellow-Sea segment). For folds whose held-out region contains that segment (T02 northseg), val and eval share the region though they are disjoint grid cell sets — a mild optimistic bias that cannot be excluded.

**Failure cases (worst-5 cell-products):**

| cell | product | IoU | precision | recall | pos_px | diagnosis |
|---|---|---|---|---|---|---|
| CNA10K-R00223-C00045 | P83_R00223-C00045_S2_2020_E | 0.0 | 0.0 | 0.0 | 544 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00045 | P83_R00223-C00045_S2_2020_M | 0.0 | 0.0 | 0.0 | 620 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00046 | P83_R00223-C00046_S2_2020_E | 0.0 | 0.0 | 0.0 | 498 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00223-C00046 | P83_R00223-C00046_S2_2020_M | 0.0 | 0.0 | 0.0 | 648 | severe over-prediction (precision<0.10; background-weak labels) |
| CNA10K-R00224-C00040 | SD_R00224-C00040_S2_2020_L | 0.0 | 0.0 | 0.0 | 1 | near-zero positive support (1 px) — background-weak SILVER labels make IoU dominated by false positives |

## T06 — S2-only control (4-ch) (EXECUTED, exploratory)
- Identical unit selection: cluster_stratified(k=100, seed=42) of the 227-unit dev queue; same recipe (phase3_v2_baseline), same frozen P2-val threshold protocol.
- Evaluation cohort: frozen 16-cell holdout; fusion items restricted to cells with same-tertile S1+S2 pairs (16 cells / 36 items; coverage recorded in config.json).
- Pooled IoU 0.0076 [0.0021, 0.0128]; F1 0.0151; thr 0.45


## T06 — S2+S1 fusion (6-ch) (EXECUTED, exploratory)
- Identical unit selection: cluster_stratified(k=100, seed=42) of the 227-unit dev queue; same recipe (phase3_v2_baseline), same frozen P2-val threshold protocol.
- Evaluation cohort: frozen 16-cell holdout; fusion items restricted to cells with same-tertile S1+S2 pairs (16 cells / 36 items; coverage recorded in config.json).
- Pooled IoU 0.0596 [0.0172, 0.0911]; F1 0.1125; thr 0.3


## T07 — missing modality (EXECUTED, exploratory)

Inference-time interventions on the V2_T06_fusion checkpoint (6-ch): full fusion / S1 zeroed / S2 zeroed; S2-only control checkpoint unmodified. Same items, same frozen threshold. Dropped-modality variants are OUT-OF-DISTRIBUTION by construction — reported as sensitivity, never as performance.

| variant | pooled IoU | F1 | n products |
|---|---|---|---|
| fusion_full | 0.04045152897393252 | 0.07775764242246788 | 36 |
| s1_missing_zeroed | 0.009794140120935116 | 0.019398290664990686 | 36 |
| s2_missing_zeroed | 0.028160117486359035 | 0.054777688819917965 | 36 |
| s2only_control_unmodified | 0.007734916040049159 | 0.015351092667194553 | 36 |

Note: T07 recomputes inference with per-item 32-multiple padding, while the fusion run's own holdout evaluation (pooled IoU 0.0596) uses the training-path common padding — identical weights, differing only in boundary padding; the 0.0405-vs-0.0596 gap is that padding artifact, recorded so both numbers stay traceable. Variant comparisons within T07 share a single inference path.


## Not claimable (explicit)

1. **Nothing in this report is confirmatory.** All evaluations are
   exploratory; the 26-unit stage_d_eval confirmation cohort was never
   read and stays reserved for a single-shot Owner-controlled run.
2. **No SILVER-label accuracy claim may be called "independent ecological
   truth".** CMSA_2020/GEODATA supports are SILVER occupancy products with
   background-weak semantics (no verified negatives); precision is biased
   upward by definition and IoU is not comparable to field-verified
   accuracy.
3. **CM-SSM-2020 was never used for training** (license conflict); its
   per-unit dual-window MAX support is recorded as provenance only.
4. **T04 numbers are not drift metrics.** The G2 cells carry management
   events M3/M4 (treatment started 2024-12); predicted-area change mixes
   model behaviour with treatment-driven vegetation change. No accuracy
   claim is possible (no 2024/2025 labels).
5. **T05 supervised cross-sensor is not claimable** — no second
   label-bearing sensor exists in any landed cohort (S2-only labels under
   ID_S2_CMSA2020; S1 exists as EO, Landsat does not exist at all here).
6. **T08 training contrast is not claimable** from this phase — all labels
   are 2020-only; only per-tertile stratification of existing predictions
   is reported.
7. **Sealed Reserve stays inaccessible**; no Reserve cell, product or label
   was read (asserted by the queue loader's collision checks).
8. **Cross-seed averages are not CIs.** Per-seed site-cluster bootstrap CIs
   do not substitute for a multi-seed variance analysis (5 seeds only).

## Failure-case method

Per-cell IoU comes from the runs' own prediction rows (thr = frozen
validation threshold). Diagnoses are mechanical (support size, precision /
recall regime), not eyeballed; tiny-support cells (< 50 positive px) are
flagged as unstable under background-weak SILVER labels.
