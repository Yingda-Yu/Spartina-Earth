# ATLAS VI UNCERTAINTY REPORT — Phase VI dual-checkpoint maps

Generated: 2026-12-08T20:43:02.938672+00:00  

- **primary_phase5_frozen**: `B_unet_k200_clu_s7_20261207` (sha256 `50c18825e4a1773c…`), frozen threshold **0.4**; normalization checksum match: **True** (n_items=481).
- **secondary_phase6_validated**: `PC_C5_k100_s42` (sha256 `3f782ea716328fb7…`), frozen threshold **0.7**; normalization checksum match: **True** (n_items=249).

stage_d_eval guard: 26 units forbidden; asserted before every inference call.

## Standing caveats

- **prediction_semantics**: Model-predicted S. alterniflora probability/extent (CMSA_2020-trained) — NOT species ground truth.
- **missing_observation**: Missing observation ≠ species absence (grey = NO_VALID_OBSERVATION, not zero).
- **management_confound**: Treatment areas ≠ vegetation distribution: management-case extent changes are confounded with phenology/tide and are NOT confirmed species-area changes. M3 2024-autumn = PRE-treatment (treatment started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); 2025 = post-treatment.
- **management_area_semantics**: Never publish unverified predicted area as confirmed Spartina area: predicted km² are model outputs at frozen thresholds; confirmed management facts are only the G1-VERIFIED approved/reported document figures in management_verified_timeline.
- **international**: exploratory zero-shot transfer; presence-only points are not segmentation labels; no international reference rasters exist.
- **sfbay**: SF Bay is DATA_BOUND for 10 m inference; Landsat 30 m stats and ISP program attributes only — NO 10 m claims.
- **zhejiang**: Zhejiang is NEW in Phase VI: verified on-disk support (staged S2 products + CMSA/GEODATA label supports) before inclusion.

## 1. China regions — dual-checkpoint predicted extent vs references

| region | cell | obs | pred km² (V5 thr) | pred km² (PC_C5 thr) | CMSA_2020 km² (eval) | GEODATA_2020 km² (eval) | valid % | dual disagree mean | >0.5 % |
|---|---|---|---|---|---|---|---|---|---|
| Jiangsu | CNA10K-R00368-C00142 | 2020-09-20 | 16.7517 | 0.0 | 23.6835 | 24.1128 | 96.4 | 0.140 | 0.0 |
| Shanghai | CNA10K-R00344-C00158 | 2020-10-02 | 33.6672 | 0.1593 | 29.475 | 27.2844 | 89.2 | 0.222 | 0.1 |
| Zhejiang | CNA10K-R00321-C00158 | 2020-11-06 | 5.6961 | 0.2043 | 0.8046 | 0.2799 | 36.6 | 0.219 | 0.1 |
| Fujian | CNA10K-R00292-C00148 | 2020-09-25 | 1.3716 | 0.0 | 0.1485 | 0.2583 | 82.4 | 0.121 | 0.0 |
| Guangdong | CNA10K-R00218-C00056 | 2020-11-13 | 0.4914 | 0.0486 | 0.4077 | 0.2916 | 99.6 | 0.088 | 0.0 |
| Guangxi | CNA10K-R00224-C00048 | 2020-09-24 | 0.009 | 0.0 | 1.962 | 1.0287 | 74.8 | 0.103 | 0.0 |

Interpretation: predicted extent is each model's response to the 2020-vintage image; CMSA_2020/GEODATA_2020 are independent reference products of the same vintage — differences are model + label error, NOT species change. NO_VALID_OBSERVATION pixels are excluded from everything and never count as absence.

### Largest error components per region (V5 vs CMSA_2020)

- **Jiangsu** `CNA10K-R00368-C00142`: false positive 3.4155 km² (3795 px), false positive 0.3141 km² (349 px), false positive 0.1827 km² (203 px), false negative 9.9495 km² (11055 px)
- **Shanghai** `CNA10K-R00344-C00158`: false positive 3.6774 km² (4086 px), false positive 1.3896 km² (1544 px), false positive 1.1277 km² (1253 px), false negative 2.8071 km² (3119 px)
- **Zhejiang** `CNA10K-R00321-C00158`: false positive 1.863 km² (2070 px), false positive 0.5949 km² (661 px), false positive 0.4257 km² (473 px), false negative 0.1638 km² (182 px)
- **Fujian** `CNA10K-R00292-C00148`: false positive 0.3447 km² (383 px), false positive 0.216 km² (240 px), false positive 0.1827 km² (203 px), false negative 0.0162 km² (18 px)
- **Guangdong** `CNA10K-R00218-C00056`: false positive 0.1008 km² (112 px), false positive 0.0954 km² (106 px), false positive 0.0495 km² (55 px), false negative 0.1971 km² (219 px)
- **Guangxi** `CNA10K-R00224-C00048`: false positive 0.0063 km² (7 px), false negative 0.2196 km² (244 px), false negative 0.2169 km² (241 px), false negative 0.1557 km² (173 px)

## 2. Dual-checkpoint disagreement as the uncertainty panel upgrade

Phase V used seed disagreement between two k=200 U-Net seeds. Phase VI upgrades the proxy to **architecture+cohort disagreement** |P(V5 frozen U-Net k200 s7) − P(PC_C5 Phase VI light hybrid k100 s42)| at each checkpoint's own frozen threshold — the two models differ in architecture, training cohort size and calibration, so disagreement spans a wider, more honest ambiguity band than seed noise alone. It remains a proxy, NOT calibrated confidence.

## 3. Management cases (Chongming M3 / Jiuduansha M4)

- **M3** — 沪绿容〔2024〕149号 — 关于崇明北沿湿地互花米草综合防治工程实施方案的批复 (shanghai.gov.cn); approval 2024-04-11; approved 4408 ha (G1-VERIFIED (areas exact-match registry)); treatment start 2024-12 (REPORTED; 2024 annual target missed) — 2024 autumn G2 obs = PRE-treatment.
- **M4** — 沪绿容〔2024〕117号 — 上海市九段沙湿地国家级自然保护区互花米草治理项目实施方案的批复 (lhsr.sh.gov.cn PDF); approval 2024-03-19; approved 7161 ha (G1-VERIFIED (areas exact-match registry)); 2024 = herbicide treatment active (REPORTED-PROGRESS 3,159.48 ha 药剂) — 2024 autumn G2 obs = MID-treatment; 2025 = post-treatment.

### CNA10K-R00348-C00155 (event M3)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **30.8691 km²**

| stage | product | obs | pred km² V5 | pred km² PC_C5 | valid % | dual disagree mean |
|---|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00348-C00155_S2_2020_M | 2020-10-12 | 1.3131 | 0.4428 | 80.5 | 0.123 |
| 2024 (G2, MID) | G2_R00348-C00155_S2_2024_M | 2024-10-11 | 0.0 | 0.0 | 50.2 | 0.016 |
| 2025 (G2, MID) | G2_R00348-C00155_S2_2025_M | 2025-10-09 | 0.9 | 0.198 | 53.1 | 0.130 |

Predicted-extent change is confounded with treatment, phenology and tide; the confirmed facts are ONLY the G1-VERIFIED document figures above.

### CNA10K-R00348-C00156 (event M3)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **15.0111 km²**

| stage | product | obs | pred km² V5 | pred km² PC_C5 | valid % | dual disagree mean |
|---|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00348-C00156_S2_2020_M | 2020-10-12 | 7.2477 | 0.954 | 87.0 | 0.177 |
| 2024 (G2, MID) | G2_R00348-C00156_S2_2024_M | 2024-10-11 | 0.0279 | 0.0 | 58.0 | 0.026 |
| 2025 (G2, MID) | G2_R00348-C00156_S2_2025_M | 2025-10-09 | 0.0045 | 0.1053 | 21.5 | 0.040 |

Predicted-extent change is confounded with treatment, phenology and tide; the confirmed facts are ONLY the G1-VERIFIED document figures above.

### CNA10K-R00342-C00158 (event M4)

Reference CMSA_2020 positive (2020 vintage, baseline grid): **5.9616 km²**

| stage | product | obs | pred km² V5 | pred km² PC_C5 | valid % | dual disagree mean |
|---|---|---|---|---|---|---|
| 2020 baseline (pilot83) | P83_R00342-C00158_S2_2020_M | 2020-10-17 | 11.5578 | 0.5643 | 96.6 | 0.251 |
| 2024 (G2, MID) | G2_R00342-C00158_S2_2024_M | 2024-10-11 | 0.2646 | 0.9396 | 68.8 | 0.059 |
| 2025 (G2, MID) | G2_R00342-C00158_S2_2025_M | 2025-10-24 | 1.5201 | 0.5175 | 94.3 | 0.132 |

Predicted-extent change is confounded with treatment, phenology and tide; the confirmed facts are ONLY the G1-VERIFIED document figures above.

## 4. US_PACIFIC zero-shot cells (San Diego County — NOT SF Bay)

| cell | obs | pred km² V5 | pred km² PC_C5 | valid % | presence points | dual disagree mean |
|---|---|---|---|---|---|---|
| IH10K-Z11N-R00360-C00048 | 2024-10-21 | 1.2015 | 0.3933 | 100.0 | 78 | 0.148 |
| IH10K-Z11N-R00362-C00047 | 2024-10-21 | 0.171 | 0.0288 | 100.0 | 86 | 0.172 |

Presence points are PRESENCE_ONLY occurrence evidence (GBIF S3) — plausibility screening only, never species truth. These are the nearest ON-DISK US_PACIFIC cells; **San Francisco Bay itself has no on-disk 10 m product** (see §5).

## 5. San Francisco Bay — DATA_BOUND

Status: **DATA_BOUND_NO_10M_INFERENCE** — No Sentinel-2 sr/valid product on disk covers the SF Bay bbox — no Phase VI 10 m model inference was run for SF Bay; nothing is fabricated.

- Landsat 30 m trajectory over 72 ISP reporting regions (program-reported peak years {'2004': 18, '2005': 18, '2006': 6, '2007': 12, '2008': 6, '2009': 12}) — ISP (portal.spartina.org) program-reported peak-year attributes per reporting region — program-derived management bookkeeping, NOT imagery-derived and NOT species truth.
- Landsat scene availability: 12 years, platforms ['LANDSAT_5_TM', 'LANDSAT_7_ETM'] (metadata-level counts over the SF Bay bbox) — **NO 10 m claims**.
- Nearest on-disk US_PACIFIC inference cells (San Diego): IH10K-Z11N-R00360-C00048, IH10K-Z11N-R00362-C00047.

## 6. Error cases and honest failure notes

- Regions where the deterministic selection found no eligible unit would be recorded DATA_BOUND rather than substituted.
- Phase VI PC_C5 operates at a much higher frozen threshold (0.7) than the Phase V U-Net (0.4); its extent numbers are conservative and NOT directly comparable to Phase V atlas numbers without the threshold context.
- Normalization caches are reused only when the recomputed dataset checksum re-verifies; otherwise stats are recomputed from raw rasters.
