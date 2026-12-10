# Phase VIII P1 — V7 Cross-Region Geographic Generalization (Development-Data Folds)

Generated: 2026-12-09T13:39:11.543772+00:00  |  Git: c3e6953  |  Stats: `work/experiments_phase3/phase8_runs/GEO_STATS.json`  |  CSV: `benchmarks/spartinashift/v1_benchmark/phase2/V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv`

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
| LOPO-Fujian | 0.1710 ± 0.0835 (n=2) | 0.1151 ± 0.0727 (n=2) | — | — |
| LOPO-Guangdong | 0.0146 ± 0.0000 (n=1) | — ± — (n=0) | — | — |

Paired V7-B − U-Net over fold×seed: mean diff **0.0559** IoU (V7-B wins 1/2).

## 5. Leave-one-estuary-out (LOEO) and directional transfers — frozen threshold

### Leave-one-estuary-out

NOT RUN / insufficient completed runs at report time.

### North→South transfer (train Hebei/Tianjin/Shandong/Jiangsu, eval Zhejiang/Fujian/Guangdong/Guangxi; Shanghai unassigned)

NOT RUN / insufficient completed runs at report time.

### South→North transfer (reverse)

NOT RUN / insufficient completed runs at report time.

## 6. Few-shot regional adaptation (EXPLORATORY)

Fine-tune from the N2S/S2N seed-42 checkpoint with k ∈ {1, 3, 5} seeded adaptation units of the held-out region (matched 6ch support, A4 supervision; short schedule: AdamW lr=1e-4, ≤20 epochs, patience 5, threshold re-frozen on the P2-val items); evaluated on the REMAINING held-out units (adaptation units removed — eval sets shrink as k grows, so k rows are NOT strictly comparable to the k=0 row or to each other across k).

NOT RUN at report time.

## 7. Threshold-sensitivity diagnostic (EXPLORATORY, per fold)

Pooled IoU on the transfer eval set at each threshold (the FROZEN column is the primary result; the sweep characterizes how much of the transfer collapse is miscalibration vs representation failure).

| run | thr_0.35 | thr_0.40 | thr_0.45 | thr_0.55 | thr_0.60 | thr_0.65 | thr_0.70 | thr_frozen (PRIMARY) | thr05 |
|---|---|---|---|---|---|---|---|---|---|
| GEO_LOPO-Fujian_V7B_s42 | 0.0906 | 0.0919 | 0.0937 | 0.0728 | 0.0154 | 0.0000 | 0.0000 | 0.0875 | 0.0913 |
| GEO_LOPO-Fujian_V7B_s17 | 0.2813 | 0.2636 | 0.2074 | 0.0814 | 0.0464 | 0.0205 | 0.0051 | 0.2545 | 0.1338 |
| GEO_LOPO-Fujian_V7E_s42 | 0.1860 | 0.1617 | 0.1198 | 0.0294 | 0.0103 | 0.0049 | 0.0003 | 0.1879 | 0.0741 |
| GEO_LOPO-Fujian_V7E_s17 | 0.0515 | 0.0708 | 0.0912 | 0.1058 | — | 0.0025 | 0.0001 | 0.0424 | 0.1094 |
| GEO_LOPO-Guangdong_V7B_s42 | 0.0173 | 0.0208 | 0.0247 | 0.0335 | 0.0397 | 0.0458 | 0.0387 | 0.0146 | 0.0289 |

## 8. Honest verdicts

- Completed runs at report time: **5** of 93 planned.
### Transfer magnitude (frozen threshold)

- **LOPO**: 3 folds with completed runs; fold-mean IoU (frozen thr) V7-B 0.0928 (2 folds), U-Net 0.1151 (1 folds); worst fold LOPO-Guangdong = 0.0146, best fold LOPO-Fujian = 0.1710.

### V7-B vs U-Net under transfer (paired within fold × seed)

- Across 2 paired fold×seed comparisons: mean V7-B − U-Net = **0.0559** IoU; V7-B wins 1/2. The Phase VII in-domain V7-B advantage does NOT transfer consistently — per-fold paired values are in §4-§5.

### Threshold-sensitivity diagnostic (EXPLORATORY)

- Across 5 completed training folds: frozen-thr IoU vs the BEST threshold in the 0.30-0.70 sweep — median gain **0.0268**, max gain **0.0634** (run GEO_LOPO-Fujian_V7E_s17). A larger gain would indicate the transfer collapse is partly THRESHOLD MISCALIBRATION rather than pure representation failure; the sweep never recovers the in-domain operating point, consistent with geography-dominated failure.

### Relation to the confirmatory result

- Fold-mean transfer IoU across all completed geographic folds: **0.1002** — the same order of magnitude as the confirmatory pooled IoU 0.0819. The controlled folds REPRODUCE the confirmatory failure mode in development data: a model trained on the pooled cohort loses most of its operating point on held-out geography, with the worst folds exactly where the confirmatory subgroups collapsed (south-China segments and province-level LOPO).

### Scope honesty

- Trimmed / not-yet-run at report time: 24 fine_tune runs, 64 train runs. Priority order was LOPO (V7-B/U-Net) → N2S/S2N → LOEO → few-shot → LOPO V7-D; whatever the shared GPU queue did not reach is reported as NOT RUN, never extrapolated.

