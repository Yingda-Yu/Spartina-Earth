# ATLAS UNCERTAINTY REPORT — Phase V P7 real-inference maps

Generated: 2026-12-07T23:22:35.267661+00:00  

Checkpoint: `B_unet_k200_clu_s42_20261207` (sha256 `fb3e165bcd4f4bbc…`), frozen threshold **0.3**; uncertainty proxy vs `B_unet_k200_clu_s17_20261207`.  

Normalization: train-pool band statistics reproduced through the run_phase5_b_scaling code path; dataset checksum re-verified: **True** (n_items=476).

## Standing caveats

- **prediction_semantics**: Model-predicted S. alterniflora probability/extent (CMSA_2020-trained U-Net) — NOT species ground truth.
- **missing_observation**: Missing observation ≠ species absence (grey = NO_VALID_OBSERVATION, not zero).
- **management_confound**: predicted-extent change between 2020/2024/2025 may be treatment-driven AND phenology/tide-driven; M3 2024-autumn = PRE-treatment (treatment started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); 2025 = post-treatment.
- **international**: exploratory zero-shot transfer; presence-only points are not segmentation labels; no international reference rasters exist.

## 1. China regions — predicted extent vs reference

| region | cell | obs date | pred km² (thr) | CMSA_2020 km² (evaluable) | CMSA_2020 km² (full grid) | valid % | seed disagreement mean | seed >0.5 % |
|---|---|---|---|---|---|---|---|---|
| Shanghai (Yangtze estuary (Chongming/Jiuduansha)) | CNA10K-R00344-C00158 | 2020-10-02 | 28.2429 | 29.475 | 32.3559 | 89.2 | 0.113 | 4.6 |
| Jiangsu (Jiangsu central coast) | CNA10K-R00368-C00142 | 2020-09-20 | 3.7044 | 23.6835 | 25.0119 | 96.4 | 0.060 | 1.0 |
| Shandong (Yellow River delta coast) | CNA10K-R00383-C00127 | 2020-09-18 | 0.5094 | 3.4731 | 3.4731 | 98.8 | 0.016 | 0.0 |
| Fujian (Fujian estuary/bay coast) | CNA10K-R00292-C00148 | 2020-09-25 | 2.1051 | 0.1485 | 6.1866 | 82.4 | 0.024 | 0.0 |
| Guangdong (Pearl estuary / Guangdong coast) | CNA10K-R00218-C00056 | 2020-11-13 | 0.396 | 0.4077 | 0.4293 | 99.6 | 0.015 | 0.3 |
| Guangxi (Beibu Gulf (Guangxi) coast) | CNA10K-R00224-C00048 | 2020-09-24 | 0.3303 | 1.962 | 2.6712 | 74.8 | 0.004 | 0.1 |

Interpretation: predicted extent is the U-Net response to the 2020-vintage image; the CMSA_2020 reference is an independent remote-sensing product of the same vintage — differences are model + label error, NOT species change. Pixels with NO_VALID_OBSERVATION are excluded from both and never count as absence.

### Largest error components per region

- **Shanghai** `CNA10K-R00344-C00158`: false positive 5.0814 km² (5646 px), false positive 2.997 km² (3330 px), false positive 1.7379 km² (1931 px), false negative 12.7566 km² (14174 px)
- **Jiangsu** `CNA10K-R00368-C00142`: false positive 0.648 km² (720 px), false positive 0.2997 km² (333 px), false positive 0.225 km² (250 px), false negative 20.313 km² (22570 px)
- **Shandong** `CNA10K-R00383-C00127`: false positive 0.0828 km² (92 px), false positive 0.0603 km² (67 px), false positive 0.0225 km² (25 px), false negative 1.8963 km² (2107 px)
- **Fujian** `CNA10K-R00292-C00148`: false positive 0.2844 km² (316 px), false positive 0.1224 km² (136 px), false positive 0.0963 km² (107 px), false negative 0.0063 km² (7 px)
- **Guangdong** `CNA10K-R00218-C00056`: false positive 0.036 km² (40 px), false positive 0.0144 km² (16 px), false positive 0.0108 km² (12 px), false negative 0.1413 km² (157 px)
- **Guangxi** `CNA10K-R00224-C00048`: false positive 0.0441 km² (49 px), false positive 0.0369 km² (41 px), false positive 0.0252 km² (28 px), false negative 0.2196 km² (244 px)

## 2. Management cases (Chongming / Jiuduansha)

Timeline semantics: **M3 2024-autumn = PRE-treatment** (treatment started 2024-12); **M4 2024-autumn = MID-treatment** (herbicide active); 2025 = post-treatment. Predicted-extent change is **confounded** with phenology, tide state and sensor conditions — no counterfactual control.

### CNA10K-R00348-C00155 (event M3)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **30.8691 km²**

| stage | product | obs date | predicted km² | valid % | seed-disagreement mean |
|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00348-C00155_S2_2020_M | 2020-10-12 | 5.6754 | 80.5 | 0.048 |
| 2024 (G2, MID) | G2_R00348-C00155_S2_2024_M | 2024-10-11 | 1.0062 | 50.2 | 0.015 |
| 2025 (G2, MID) | G2_R00348-C00155_S2_2025_M | 2025-10-09 | 0.7173 | 53.1 | 0.029 |

Predicted-extent change 2024→2025: **-0.289 km²** (2020 baseline 5.6754 km²). Treatment confound applies.

### CNA10K-R00348-C00156 (event M3)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **15.0111 km²**

| stage | product | obs date | predicted km² | valid % | seed-disagreement mean |
|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00348-C00156_S2_2020_M | 2020-10-12 | 8.4033 | 87.0 | 0.076 |
| 2024 (G2, MID) | G2_R00348-C00156_S2_2024_M | 2024-10-11 | 2.6433 | 58.0 | 0.029 |
| 2025 (G2, MID) | G2_R00348-C00156_S2_2025_M | 2025-10-09 | 0.7875 | 21.5 | 0.029 |

Predicted-extent change 2024→2025: **-1.856 km²** (2020 baseline 8.4033 km²). Treatment confound applies.

### CNA10K-R00342-C00158 (event M4)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **5.9616 km²**

| stage | product | obs date | predicted km² | valid % | seed-disagreement mean |
|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00342-C00158_S2_2020_M | 2020-10-17 | 11.8116 | 96.6 | 0.119 |
| 2024 (G2, MID) | G2_R00342-C00158_S2_2024_M | 2024-10-11 | 13.5909 | 68.8 | 0.047 |
| 2025 (G2, MID) | G2_R00342-C00158_S2_2025_M | 2025-10-24 | 7.0614 | 94.3 | 0.085 |

Predicted-extent change 2024→2025: **-6.529 km²** (2020 baseline 11.8116 km²). Treatment confound applies.


## 3. International exploratory (zero-shot)

| region | cell | obs date | predicted km² | valid % | presence points | seed-disagreement mean |
|---|---|---|---|---|---|---|
| US_PACIFIC | IH10K-Z11N-R00360-C00048 | 2024-10-21 | 0.2583 | 100.0 | 78 | 0.013 |
| US_PACIFIC | IH10K-Z11N-R00362-C00047 | 2024-10-21 | 0.5166 | 100.0 | 86 | 0.017 |
| US_ATLANTIC_GULF | IH10K-Z17N-R00362-C00060 | 2024-10-24 | 1.2267 | 99.7 | 42 | 0.022 |
| US_ATLANTIC_GULF | IH10K-Z18N-R00419-C00046 | 2024-10-21 | 0.5652 | 99.8 | 35 | 0.020 |
| UK_NW_EUROPE | IH10K-Z31N-R00566-C00048 | 2024-10-24 | 4.3569 | 100.0 | 1899 | 0.063 |
| UK_NW_EUROPE | IH10K-Z31N-R00569-C00052 | 2024-10-24 | 1.1142 | 100.0 | 1306 | 0.018 |
| UK_NW_EUROPE | IH10K-Z31N-R00576-C00038 | 2024-10-24 | 9.5778 | 99.9 | 353 | 0.073 |
| UK_NW_EUROPE | IH10K-Z31N-R00588-C00062 | 2024-10-11 | 0.1863 | 60.0 | 337 | 0.007 |
| AUSTRALIA | IH10K-Z55S-R00542-C00050 | 2024-10-25 | 0.5751 | 85.2 | 40 | 0.034 |
| AUSTRALIA | IH10K-Z55S-R00572-C00039 | 2021-10-14 | 0.7155 | 97.8 | 19 | 0.022 |

Presence points are PRESENCE_ONLY occurrence evidence (GBIF S3) overlaid for plausibility screening only — generic marsh or model probability is never species truth (H3 HARD-3). International results are I1 **DATA_BOUND** (no segmentation labels).

## 4. Uncertainty-proxy notes

- Primary proxy: per-pixel **seed disagreement** |P(s42)−P(s17)| between the two k=200 cohort checkpoints (same recipe, seeds 42/17). High disagreement traces banding/tide/phenology ambiguity — this is NOT a calibrated confidence.
- Secondary proxy: decision margin |P−0.5| (mean, p90, and fraction of valid px with margin <0.1 recorded per region in REGIONAL_PREDICTION_MANIFEST.json).
- Both are proxies; no reliability diagram or calibration is claimed.
