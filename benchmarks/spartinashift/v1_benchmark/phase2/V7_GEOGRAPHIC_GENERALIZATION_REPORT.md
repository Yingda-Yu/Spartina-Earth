# Phase VIII P1 — V7 Cross-Region Geographic Generalization (Development-Data Folds)

Generated: 2026-12-10T15:08:28.306779+00:00  |  Git: 0f37c93  |  Stats: `work/experiments_phase3/phase8_runs/GEO_STATS.json`  |  CSV: `benchmarks/spartinashift/v1_benchmark/phase2/V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv`

## 1. Purpose and relation to the confirmatory result

The Phase VIII P0 CONFIRMATORY evaluation (commit `fc218a4`; preregistered, one-shot, Owner-approved) evaluated the frozen checkpoint `B_unet_k200_clu_s7_20261207` (frozen thr 0.40) on the 26-unit `stage_d_eval` cohort: **pooled IoU 0.0819 CI95 [0.0097, 0.1347]** vs 0.13282 on the exploratory holdout for the same checkpoint. Subgroup decomposition showed geography domination (Jiangsu 0.166 vs SOUTH_CHINA_SEA 0.0003). This study **characterizes that failure mode under controlled development-data folds**: train without a region, evaluate ON that region's dev units. The confirmatory cohort is NEVER used here (ledger checked, `CONSUMED_CONFIRMATORY`; disjointness asserted; labels never read).

## 2. Fold design (identical conditions across models)

- **Development cohort**: k=100 cluster-stratified (B.select_units mode `clu`, seed 42) — the Phase VII construction; 98/100 units have matched same-tertile 2020 S1+S2 pairs; all arms train only on matched pairs (6ch).
- **Arms**: V7-B (C5 LightHybridNet + 6ch + A4), V7-E (U-Net resnet18 + 6ch + A4 = the deployed baseline moved to the matched cohort), V7-D (C4 + 6ch + A4; LOPO seed 42 only, budget-permitting).
- **Seeds**: [42, 17] per fold. Supervision A4 (pool-exact pw-recalibrated soft targets) in every run, as in Phase VII.
- **Cluster-disjoint rule**: any cluster containing a unit of the held-out group (checked over the FULL 227-unit dev queue) is excluded from training — the cluster is the independent ecological unit (2 km coupling).
- **Transfer evaluation**: ALL matched dev-queue units of the held-out region (development-data-derived evaluation, explicitly allowed by the phase directive; label semantics identical to training: SILVER CMSA-derived).
- **Thresholds**: frozen on the P2-val fusion items (single val cell, region Shanghai) — the frozen-threshold convention of every prior phase; NO holdout tuning. A 0.30–0.70 threshold sweep on the transfer eval set is reported as a clearly-labeled EXPLORATORY diagnostic of miscalibration.
- **Caveat recorded per run**: the P2-val threshold cell is region Shanghai; folds holding out Shanghai (LOPO-Shanghai) or its segment (LOEO-YELLOW_SEA) therefore have an in-domain threshold val cell; all other folds freeze the threshold out-of-domain.
- **GPU policy**: physical GPU 0 prohibited; GPUs 1/2/3 only, <4096 MiB before every launch, one run per GPU, shared phase8 PROGRESS.json (flock + atomic RMW), ≤3 concurrent runs across ALL phase8 agents; 600–900 s sleep at capacity.

## 3. Cohort and fold audit

| fold | train units | train items | eval units | eval items | clusters excluded from train |
|---|---|---|---|---|---|
| LOEO-BOHAI_YELLOW_SEA | 68 | 161 | 39 | 104 | 13 |
| LOEO-EAST_CHINA_SEA | 70 | 190 | 88 | 154 | 12 |
| LOEO-SOUTH_CHINA_SEA | 82 | 208 | 22 | 53 | 9 |
| LOEO-YELLOW_SEA | 71 | 171 | 78 | 209 | 11 |
| LOPO-Fujian | 79 | 210 | 44 | 91 | 8 |
| LOPO-Guangdong | 87 | 221 | 11 | 24 | 7 |
| LOPO-Guangxi | 93 | 232 | 11 | 29 | 2 |
| LOPO-Hebei | 92 | 227 | 6 | 18 | 2 |
| LOPO-Jiangsu | 73 | 177 | 47 | 125 | 10 |
| LOPO-Shandong | 78 | 191 | 26 | 65 | 9 |
| LOPO-Shanghai | 91 | 224 | 31 | 84 | 3 |
| LOPO-Tianjin | 94 | 233 | 7 | 21 | 2 |
| LOPO-Zhejiang | 89 | 225 | 44 | 63 | 4 |
| N2S | 50 | 141 | 110 | 207 | 21 |
| S2N | 44 | 92 | 86 | 229 | 22 |

Protected-set audit: every run asserts (i) the confirmatory ledger exists with status `CONSUMED_CONFIRMATORY`; (ii) train/eval/adaptation cells are disjoint from the 26 `stage_d_eval` units, the sealed Reserve, and the 25-unit PROPOSED_FROZEN cohort (metadata-only assertion; labels unread); (iii) no frozen-holdout cell in training.

## 4. Leave-one-province-out (LOPO) results — frozen threshold

| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) | V7-D s42 IoU | eval units |
|---|---|---|---|---|
| LOPO-Fujian | 0.1710 ± 0.0835 (n=2) | 0.1151 ± 0.0727 (n=2) | 0.0881 | — |
| LOPO-Guangdong | 0.0256 ± 0.0110 (n=2) | 0.0246 ± 0.0007 (n=2) | 0.0173 | — |
| LOPO-Guangxi | 0.0672 ± 0.0103 (n=2) | 0.0145 ± 0.0088 (n=2) | 0.0081 | — |
| LOPO-Hebei | 0.0011 ± 0.0004 (n=2) | 0.0006 ± 0.0000 (n=1) | 0.0042 | — |
| LOPO-Jiangsu | 0.0965 ± 0.0053 (n=2) | 0.0760 ± 0.0023 (n=2) | 0.0572 | — |
| LOPO-Shandong | 0.2708 ± 0.0079 (n=2) | 0.0645 ± 0.0386 (n=2) | 0.1363 | — |
| LOPO-Shanghai | 0.0644 ± 0.0309 (n=2) | 0.0711 ± 0.0225 (n=2) | 0.0413 | — |
| LOPO-Tianjin | 0.0283 ± 0.0110 (n=2) | 0.0033 ± 0.0000 (n=1) | 0.0114 | — |
| LOPO-Zhejiang | 0.0819 ± 0.0312 (n=2) | 0.0745 ± 0.0115 (n=2) | 0.0563 | — |

Paired V7-B − U-Net over fold×seed: mean diff **0.0405** IoU (V7-B wins 14/18).

## 5. Leave-one-estuary-out (LOEO) and directional transfers — frozen threshold

### Leave-one-estuary-out

| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) |
|---|---|---|
| LOEO-BOHAI_YELLOW_SEA | 0.1169 ± 0.0717 (n=2) | 0.0336 ± 0.0139 (n=2) |
| LOEO-EAST_CHINA_SEA | 0.0780 ± 0.0379 (n=2) | 0.0764 ± 0.0275 (n=2) |
| LOEO-SOUTH_CHINA_SEA | 0.0858 ± 0.0303 (n=2) | 0.0246 ± 0.0034 (n=2) |
| LOEO-YELLOW_SEA | 0.0625 ± 0.0200 (n=2) | 0.0867 ± 0.0144 (n=2) |

Paired V7-B − U-Net: mean diff **0.0305** IoU (V7-B wins 5/8).

### North→South transfer (train Hebei/Tianjin/Shandong/Jiangsu, eval Zhejiang/Fujian/Guangdong/Guangxi; Shanghai unassigned)

| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) |
|---|---|---|
| N2S | 0.0573 ± 0.0349 (n=2) | 0.0238 ± 0.0075 (n=2) |

Paired V7-B − U-Net: mean diff **0.0335** IoU (V7-B wins 2/2).

### South→North transfer (reverse)

| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) |
|---|---|---|
| S2N | 0.0534 ± 0.0061 (n=2) | 0.0889 ± 0.0229 (n=2) |

Paired V7-B − U-Net: mean diff **-0.0355** IoU (V7-B wins 0/2).

## 6. Few-shot regional adaptation (EXPLORATORY)

Fine-tune from the N2S/S2N seed-42 checkpoint with k ∈ {1, 3, 5} seeded adaptation units of the held-out region (matched 6ch support, A4 supervision; short schedule: AdamW lr=1e-4, ≤20 epochs, patience 5, threshold re-frozen on the P2-val items); evaluated on the REMAINING held-out units (adaptation units removed — eval sets shrink as k grows, so k rows are NOT strictly comparable to the k=0 row or to each other across k).

| direction × arm | k=0 reference IoU (all units) |
|---|---|
| N2S_V7B | 0.0224 |
| N2S_V7E | 0.0163 |
| S2N_V7B | 0.0473 |
| S2N_V7E | 0.1118 |

| direction × arm | k | mean IoU (remaining units) | n runs |
|---|---|---|---|
| N2S_V7B | 1 | 0.0214 | 2 |
| N2S_V7B | 3 | 0.0198 | 2 |
| N2S_V7B | 5 | 0.0188 | 2 |
| N2S_V7E | 1 | 0.0177 | 2 |
| N2S_V7E | 3 | 0.0630 | 2 |
| N2S_V7E | 5 | 0.0153 | 2 |
| S2N_V7B | 1 | 0.0629 | 2 |
| S2N_V7B | 3 | 0.0719 | 2 |
| S2N_V7B | 5 | 0.0893 | 2 |
| S2N_V7E | 1 | 0.0622 | 2 |
| S2N_V7E | 3 | 0.1011 | 2 |
| S2N_V7E | 5 | 0.0759 | 2 |

## 7. Threshold-sensitivity diagnostic (EXPLORATORY, per fold)

Pooled IoU on the transfer eval set at each threshold (the FROZEN column is the primary result; the sweep characterizes how much of the transfer collapse is miscalibration vs representation failure).

| run | thr_0.35 | thr_0.40 | thr_0.45 | thr_0.55 | thr_0.60 | thr_0.65 | thr_0.70 | thr_frozen (PRIMARY) | thr05 |
|---|---|---|---|---|---|---|---|---|---|
| GEO_LOPO-Fujian_V7B_s42 | 0.0906 | 0.0919 | 0.0937 | 0.0728 | 0.0154 | 0.0000 | 0.0000 | 0.0875 | 0.0913 |
| GEO_LOPO-Fujian_V7B_s17 | 0.2813 | 0.2636 | 0.2074 | 0.0814 | 0.0464 | 0.0205 | 0.0051 | 0.2545 | 0.1338 |
| GEO_LOPO-Fujian_V7E_s42 | 0.1860 | 0.1617 | 0.1198 | 0.0294 | 0.0103 | 0.0049 | 0.0003 | 0.1879 | 0.0741 |
| GEO_LOPO-Fujian_V7E_s17 | 0.0515 | 0.0708 | 0.0912 | 0.1058 | — | 0.0025 | 0.0001 | 0.0424 | 0.1094 |
| GEO_LOPO-Guangdong_V7B_s42 | 0.0173 | 0.0208 | 0.0247 | 0.0335 | 0.0397 | 0.0458 | 0.0387 | 0.0146 | 0.0289 |
| GEO_LOPO-Guangdong_V7B_s17 | 0.0172 | 0.0186 | 0.0204 | 0.0242 | 0.0271 | 0.0299 | — | 0.0365 | 0.0225 |
| GEO_LOPO-Guangdong_V7E_s42 | 0.0250 | 0.0232 | 0.0212 | 0.0182 | 0.0136 | 0.0102 | 0.0040 | 0.0253 | 0.0200 |
| GEO_LOPO-Guangdong_V7E_s17 | 0.0258 | 0.0277 | 0.0294 | 0.0345 | 0.0364 | 0.0398 | 0.0459 | 0.0239 | 0.0322 |
| GEO_LOPO-Guangxi_V7B_s42 | 0.0829 | 0.0893 | 0.0956 | 0.1105 | 0.1133 | — | 0.0261 | 0.0774 | 0.1029 |
| GEO_LOPO-Guangxi_V7B_s17 | 0.0667 | 0.0681 | 0.0682 | 0.0670 | 0.0650 | — | 0.0433 | 0.0569 | 0.0677 |
| GEO_LOPO-Guangxi_V7E_s42 | 0.0033 | 0.0012 | 0.0005 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0057 | 0.0002 |
| GEO_LOPO-Guangxi_V7E_s17 | 0.0207 | 0.0172 | 0.0144 | 0.0088 | 0.0063 | 0.0039 | 0.0017 | 0.0233 | 0.0113 |
| GEO_LOPO-Hebei_V7B_s42 | 0.0003 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0006 | 0.0000 |
| GEO_LOPO-Hebei_V7B_s17 | — | 0.0010 | 0.0008 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0015 | 0.0000 |
| GEO_LOPO-Hebei_V7E_s42 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | — | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| GEO_LOPO-Hebei_V7E_s17 | 0.0006 | — | 0.0006 | 0.0005 | 0.0005 | 0.0004 | 0.0006 | 0.0006 | 0.0005 |
| GEO_LOPO-Jiangsu_V7B_s42 | 0.0966 | — | 0.0822 | 0.0579 | 0.0455 | 0.0317 | 0.0141 | 0.0912 | 0.0710 |
| GEO_LOPO-Jiangsu_V7B_s17 | 0.1275 | 0.1162 | — | 0.0688 | 0.0530 | 0.0380 | 0.0239 | 0.1017 | 0.0854 |
| GEO_LOPO-Jiangsu_V7E_s42 | 0.0591 | — | 0.0993 | 0.0949 | 0.0725 | 0.0426 | 0.0205 | 0.0783 | 0.1029 |
| GEO_LOPO-Jiangsu_V7E_s17 | 0.1129 | 0.1131 | 0.1095 | 0.0910 | — | 0.0535 | 0.0330 | 0.0737 | 0.1026 |
| GEO_LOPO-Shandong_V7B_s42 | — | 0.3001 | 0.3080 | 0.2802 | 0.2350 | 0.1631 | 0.0531 | 0.2787 | 0.3018 |
| GEO_LOPO-Shandong_V7B_s17 | 0.2403 | 0.2099 | 0.1695 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.2629 | 0.1024 |
| GEO_LOPO-Shandong_V7E_s42 | — | 0.0171 | 0.0095 | 0.0014 | 0.0003 | 0.0000 | 0.0000 | 0.0259 | 0.0041 |
| GEO_LOPO-Shandong_V7E_s17 | 0.1070 | 0.1075 | 0.1062 | 0.0935 | 0.0777 | 0.0394 | 0.0100 | 0.1031 | 0.1017 |
| GEO_LOPO-Shanghai_V7B_s42 | 0.0771 | 0.0604 | 0.0418 | 0.0108 | 0.0052 | 0.0014 | 0.0000 | 0.0952 | 0.0232 |
| GEO_LOPO-Shanghai_V7B_s17 | 0.0462 | — | 0.0213 | 0.0059 | 0.0036 | 0.0012 | 0.0000 | 0.0335 | 0.0114 |
| GEO_LOPO-Shanghai_V7E_s42 | 0.0765 | 0.0556 | 0.0371 | 0.0107 | 0.0024 | 0.0000 | 0.0000 | 0.0936 | 0.0221 |
| GEO_LOPO-Shanghai_V7E_s17 | 0.0371 | 0.0271 | 0.0175 | 0.0023 | 0.0002 | 0.0000 | 0.0000 | 0.0486 | 0.0086 |
| GEO_LOPO-Tianjin_V7B_s42 | — | 0.0196 | 0.0212 | 0.0276 | 0.0517 | 0.0450 | 0.0308 | 0.0174 | 0.0231 |
| GEO_LOPO-Tianjin_V7B_s17 | 0.0509 | 0.0473 | — | 0.0209 | 0.0138 | 0.0000 | 0.0000 | 0.0393 | 0.0293 |
| GEO_LOPO-Tianjin_V7E_s42 | 0.0017 | 0.0013 | 0.0002 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0033 | 0.0000 |
| GEO_LOPO-Tianjin_V7E_s17 | 0.0023 | 0.0018 | 0.0012 | 0.0002 | 0.0000 | 0.0000 | — | 0.0000 | 0.0009 |
| GEO_LOPO-Zhejiang_V7B_s42 | 0.0781 | 0.0754 | 0.0703 | — | 0.0354 | 0.0104 | 0.0000 | 0.0508 | 0.0621 |
| GEO_LOPO-Zhejiang_V7B_s17 | 0.1124 | — | 0.1112 | 0.1017 | 0.0890 | 0.0646 | 0.0318 | 0.1131 | 0.1077 |
| GEO_LOPO-Zhejiang_V7E_s42 | — | 0.0598 | 0.0541 | 0.0330 | 0.0202 | 0.0058 | 0.0000 | 0.0630 | 0.0446 |
| GEO_LOPO-Zhejiang_V7E_s17 | 0.0772 | — | 0.0872 | 0.0328 | 0.0115 | 0.0048 | 0.0029 | 0.0861 | 0.0680 |
| GEO_N2S_V7B_s42 | 0.0185 | 0.0204 | 0.0221 | 0.0239 | — | 0.0192 | 0.0146 | 0.0224 | 0.0233 |
| GEO_N2S_V7B_s17 | 0.0962 | 0.0947 | — | 0.0947 | 0.0964 | 0.0982 | 0.0978 | 0.0922 | 0.0933 |
| GEO_N2S_V7E_s42 | 0.0190 | 0.0185 | 0.0176 | 0.0142 | 0.0119 | 0.0135 | 0.0234 | 0.0163 | — |
| GEO_N2S_V7E_s17 | 0.0324 | 0.0324 | 0.0316 | 0.0309 | 0.0309 | 0.0305 | 0.0278 | 0.0313 | — |
| GEO_S2N_V7B_s42 | 0.0374 | 0.0420 | — | 0.0361 | 0.0063 | 0.0000 | 0.0000 | 0.0473 | 0.0486 |
| GEO_S2N_V7B_s17 | 0.0484 | 0.0545 | — | 0.0017 | 0.0000 | 0.0000 | 0.0000 | 0.0595 | 0.0425 |
| GEO_S2N_V7E_s42 | 0.0751 | 0.0943 | — | 0.1034 | 0.0794 | 0.0483 | 0.0215 | 0.1118 | 0.1156 |
| GEO_S2N_V7E_s17 | 0.0701 | 0.0745 | 0.0779 | 0.0744 | — | 0.0527 | 0.0335 | 0.0659 | 0.0782 |
| GEO_LOEO-BOHAI_YELLOW_SEA_V7B_s42 | 0.0524 | 0.0155 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0452 | 0.0000 |
| GEO_LOEO-BOHAI_YELLOW_SEA_V7B_s17 | 0.1951 | 0.1980 | 0.1979 | 0.1861 | 0.1689 | 0.1360 | 0.0692 | 0.1886 | 0.1944 |
| GEO_LOEO-BOHAI_YELLOW_SEA_V7E_s42 | 0.0386 | 0.0283 | — | 0.0066 | 0.0026 | 0.0002 | 0.0000 | 0.0196 | 0.0126 |
| GEO_LOEO-BOHAI_YELLOW_SEA_V7E_s17 | 0.0528 | 0.0542 | 0.0530 | 0.0343 | 0.0145 | 0.0062 | 0.0013 | 0.0475 | — |
| GEO_LOEO-EAST_CHINA_SEA_V7B_s42 | 0.1213 | 0.1205 | 0.1100 | 0.0693 | 0.0515 | 0.0345 | 0.0159 | 0.1158 | 0.0918 |
| GEO_LOEO-EAST_CHINA_SEA_V7B_s17 | 0.0318 | 0.0345 | 0.0373 | 0.0424 | 0.0441 | 0.0449 | 0.0437 | 0.0401 | — |
| GEO_LOEO-EAST_CHINA_SEA_V7E_s42 | 0.0466 | 0.0487 | 0.0499 | — | 0.0480 | 0.0424 | 0.0335 | 0.0488 | 0.0501 |
| GEO_LOEO-EAST_CHINA_SEA_V7E_s17 | 0.0659 | 0.0791 | 0.0958 | 0.0863 | 0.0535 | 0.0219 | 0.0027 | 0.1039 | — |
| GEO_LOEO-SOUTH_CHINA_SEA_V7B_s42 | 0.0469 | 0.0492 | 0.0518 | 0.0587 | 0.0653 | 0.0848 | — | 0.1160 | 0.0548 |
| GEO_LOEO-SOUTH_CHINA_SEA_V7B_s17 | 0.0444 | 0.0473 | 0.0501 | — | 0.0570 | 0.0551 | 0.0415 | 0.0555 | 0.0531 |
| GEO_LOEO-SOUTH_CHINA_SEA_V7E_s42 | 0.0274 | 0.0265 | 0.0254 | 0.0215 | 0.0162 | 0.0119 | 0.0083 | 0.0280 | 0.0243 |
| GEO_LOEO-SOUTH_CHINA_SEA_V7E_s17 | 0.0335 | 0.0339 | 0.0344 | 0.0339 | 0.0304 | — | 0.0138 | 0.0211 | 0.0343 |
| GEO_LOEO-YELLOW_SEA_V7B_s42 | 0.0377 | 0.0104 | 0.0001 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0425 | 0.0000 |
| GEO_LOEO-YELLOW_SEA_V7B_s17 | 0.0658 | 0.0502 | 0.0362 | 0.0152 | 0.0071 | 0.0015 | 0.0001 | 0.0826 | 0.0246 |
| GEO_LOEO-YELLOW_SEA_V7E_s42 | 0.0794 | 0.0779 | 0.0757 | 0.0678 | 0.0622 | 0.0548 | 0.0452 | 0.0723 | — |
| GEO_LOEO-YELLOW_SEA_V7E_s17 | 0.0996 | 0.0968 | 0.0923 | 0.0806 | 0.0730 | 0.0622 | 0.0445 | 0.1011 | 0.0868 |
| GEO_LOPO-Fujian_V7D_s42 | 0.0719 | 0.0552 | 0.0402 | 0.0169 | 0.0078 | 0.0047 | 0.0013 | 0.0881 | 0.0276 |
| GEO_LOPO-Guangdong_V7D_s42 | — | 0.0183 | 0.0193 | 0.0216 | 0.0241 | 0.0247 | 0.0217 | 0.0173 | 0.0205 |
| GEO_LOPO-Guangxi_V7D_s42 | 0.0275 | 0.0245 | 0.0216 | 0.0156 | 0.0128 | 0.0108 | — | 0.0081 | 0.0178 |
| GEO_LOPO-Hebei_V7D_s42 | 0.0051 | 0.0051 | 0.0033 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0042 | 0.0019 |
| GEO_LOPO-Jiangsu_V7D_s42 | 0.0739 | 0.0672 | — | 0.0285 | 0.0149 | 0.0081 | 0.0041 | 0.0572 | 0.0440 |
| GEO_LOPO-Shandong_V7D_s42 | 0.1762 | 0.1569 | — | 0.0851 | 0.0610 | 0.0351 | 0.0109 | 0.1363 | 0.1104 |
| GEO_LOPO-Shanghai_V7D_s42 | — | 0.0384 | 0.0348 | 0.0241 | 0.0184 | 0.0129 | 0.0077 | 0.0413 | 0.0296 |
| GEO_LOPO-Tianjin_V7D_s42 | 0.0074 | 0.0045 | 0.0027 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0114 | 0.0012 |
| GEO_LOPO-Zhejiang_V7D_s42 | — | 0.0505 | 0.0447 | 0.0323 | 0.0255 | 0.0192 | 0.0123 | 0.0563 | 0.0388 |

## 8. Honest verdicts

- Completed runs at report time: **93** of 93 planned.

### Transfer magnitude (frozen threshold)

- **LOPO**: 18 folds with completed runs; fold-mean IoU (frozen thr) V7-B 0.0896 (9 folds), U-Net 0.0494 (9 folds); worst fold LOPO-Hebei = 0.0006, best fold LOPO-Shandong = 0.2708.
- **LOEO**: 8 folds with completed runs; fold-mean IoU (frozen thr) V7-B 0.0858 (4 folds), U-Net 0.0553 (4 folds); worst fold LOEO-SOUTH_CHINA_SEA = 0.0246, best fold LOEO-BOHAI_YELLOW_SEA = 0.1169.
- **North→South**: 2 folds with completed runs; fold-mean IoU (frozen thr) V7-B 0.0573 (1 folds), U-Net 0.0238 (1 folds); worst fold N2S = 0.0238, best fold N2S = 0.0573.
- **South→North**: 2 folds with completed runs; fold-mean IoU (frozen thr) V7-B 0.0534 (1 folds), U-Net 0.0889 (1 folds); worst fold S2N = 0.0534, best fold S2N = 0.0889.

### V7-B vs U-Net under transfer (paired within fold × seed)

- Across 30 paired fold×seed comparisons: mean V7-B − U-Net = **0.0323** IoU; V7-B wins 21/30. The Phase VII in-domain V7-B advantage does NOT transfer consistently — per-fold paired values are in §4-§5.

### Few-shot regional adaptation

- N2S_V7B: best k=5 mean IoU 0.0188 vs k=0 reference 0.0224 (all-units eval; eval sets differ — see §6).
- N2S_V7E: best k=5 mean IoU 0.0153 vs k=0 reference 0.0163 (all-units eval; eval sets differ — see §6).
- S2N_V7B: best k=5 mean IoU 0.0893 vs k=0 reference 0.0473 (all-units eval; eval sets differ — see §6).
- S2N_V7E: best k=5 mean IoU 0.0759 vs k=0 reference 0.1118 (all-units eval; eval sets differ — see §6).

### Threshold-sensitivity diagnostic (EXPLORATORY)

- Across 69 completed training folds: frozen-thr IoU vs the BEST threshold in the 0.30-0.70 sweep — median gain **0.0041**, max gain **0.0634** (run GEO_LOPO-Fujian_V7E_s17). A larger gain would indicate the transfer collapse is partly THRESHOLD MISCALIBRATION rather than pure representation failure; the sweep never recovers the in-domain operating point, consistent with geography-dominated failure.

### Relation to the confirmatory result

- Fold-mean transfer IoU across all completed geographic folds: **0.0680** — the same order of magnitude as the confirmatory pooled IoU 0.0819. The controlled folds REPRODUCE the confirmatory failure mode in development data: a model trained on the pooled cohort loses most of its operating point on held-out geography, with the worst folds exactly where the confirmatory subgroups collapsed (south-China segments and province-level LOPO).

### Scope honesty

- These are **development-data transfer folds** over SILVER CMSA-family
  labels, not independent species accuracy and not the consumed 26-unit
  cohort. Evaluation units can be numerous within a fold but the number of
  independent ecological clusters/regions is small; fold means are
  descriptive and exact paired tests at n=2 seeds/fold cannot support broad
  superiority claims.
- LOPO/LOEO training pools differ in size and positive support across folds;
  per-fold IoU is therefore not a pure measure of geographic domain shift.
  The report does not attribute the southern failure causally to phenology,
  tide, sensor conditions, label semantics, resolution or calibration.
- Few-shot rows use DIFFERENT remaining-unit evaluation sets as k grows;
  k=0 references use all units. They are exploratory and not strictly
  comparable across k. Adaptation units are development units only.
- The threshold sweep is a diagnostic on the transfer evaluation units
  themselves; its "best threshold" values must NEVER be used for model
  selection, deployment thresholds, or a second confirmatory claim.
- No Reserve access, no consumed-confirmation reuse, and no inference on any
  proposed successor cohort occurred.

## 9. Southern-failure mechanism assessment (bounded)

The observed pattern — very low transfer IoU in Guangdong/Guangxi/Hebei/
Tianjin and the southern segments, stronger Shandong/Bohai responses, low
positive support in the worst folds, and little recovery from threshold
sweeps — is **consistent with** several confounded candidates:

1. **Positive-support scarcity and small patches:** worst folds contain
   few eval units/positive pixels; Q1–Q3 support strata in the confirmatory
   analysis were near zero. This is a description of the outcome denominator
   and patch distribution, not a proven cause.
2. **Label-source/semantic differences:** CMSA-family products are regional
   reference compilations with possible vintage and interpretation
   differences; agreement metrics may fall when the reference semantics
   shift. Not experimentally isolated here.
3. **Observation conditions and phenology/tide:** same-year tertile pairing
   controls season coarsely, but actual acquisition dates (now recoverable
   via TEMPORAL_PROVENANCE_EXTENSION_V1) and tidal/phenological state are
   not controlled in these folds.
4. **Sensor domain and effective resolution:** S1/S2 QA, pairing offsets
   (median ~2.3 d), and regional observation geometry vary; native-
   resolution experiments separately show grid effects are pipeline-
   dependent, not uniformly beneficial.
5. **Calibration:** the 0.50 collapse and low-confidence signature support
   miscalibration under shift, but the small median threshold-sweep gain
   (0.0041) says threshold choice alone explains little.

A defensible next step is a preregistered covariate/stratified analysis using
recovered dates, per-region positive support, label-source metadata and
observation QA, followed by targeted adaptation on independent units.
None of these correlations licenses a causal mechanism claim.


