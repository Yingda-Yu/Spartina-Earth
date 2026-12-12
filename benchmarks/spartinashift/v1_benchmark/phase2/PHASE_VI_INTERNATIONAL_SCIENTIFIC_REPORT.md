# PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT — P2 international ecological research (Priorities 1–5)

Workstream: Phase VI international research (continuing I2/I3/I4/I5 within their valid
evidence definitions). Generated: 2026-12-08/09. Branch: `reboot/spartina-earth-m2-7-repair`.
Namespace of every result: **INTERNATIONAL_OOD_EVAL** (H3 HARD-4 discipline unchanged:
fully disjoint from the STAGE_D/spartinaset/spartinashift China namespace; read-only with
respect to all checkpoints).

Owner priority order followed: (1) species-specific occurrence-point response, (2) native
vs invaded population representation, (3) SF Bay historical Landsat trajectory, (4)
management-related ecological changes, (5) cross-region salt-marsh representation.

**Baseline extended, not redone** — inputs consumed (all pre-existing, Phase V outputs):
`GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (27,540 records),
`INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`, `INTERNATIONAL_REPRESENTATION_ANALYSIS.md`,
`SF_BAY_MANAGEMENT_CASE_STUDY.md`, `INTERNATIONAL_OOD_SCIENTIFIC_REPORT.md`,
`docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json` (HARD-3/OQ-3/OQ-4 semantics kept
verbatim), the frozen 51-product intl_h export, saved probability maps
`work/external/international_species/p6/p6_prob_maps.npz` (frozen checkpoint
`B_unet_k200_clu_s42_20261207/ckpt.pt`, val_thr_frozen 0.30) and per-point probabilities
`p6_point_probs.json` from Phase V P6.2, the Phase V atlas manifest
`atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json`, and the verified ISP S4 layers.

Scripts (committed, one per analysis group):
`scripts/benchmarks/spartinashift/run_phase6_intl_species_response.py` (P1),
`run_phase6_intl_native_invaded.py` (P2+P5), `run_phase6_intl_sfbay_gee.py` (P3),
`run_phase6_intl_management_summary.py` (P4).
Supporting CSVs/figures (this directory, `PHASE_VI_INTL_*` prefix):
`SPECIES_RESPONSE_PROFILES.csv`, `SPECIES_RESPONSE_PROFILES_PER_PRODUCT.csv`,
`DET_TOL_CURVES.csv`, `PRESENCE_BACKGROUND_AUC.csv`, `PERMUTATION_TESTS.csv`,
`PERCELL_ENV_STATS.csv`, `NATIVE_INVADDED_SHIFTS.csv`, `MARSH_SEPARABILITY.csv`,
`FEATURE_OVERLAP_MATRIX.csv`, `FIG_OVERLAP_MATRIX.png`,
`SFBAY_LANDSAT_SCENE_COUNTS.csv`, `SFBAY_LANDSAT_TRAJECTORY_SUBAREAS.csv` (1,344 rows),
`SFBAY_LANDSAT_TRAJECTORY_REGIONS.csv` (72 rows), `MANAGEMENT_CHANGE_SUMMARY.csv`.
Scratch (not committed): `work/external/international_species/p6/p6vi_*.json`.

**Compute discipline**: Priorities 1/2/5 ran CPU-only on saved Phase V probability maps
(zero new inference; GPU untouched). Priority 3 used light GEE *computations only*
(project `project-795fc21c-e217-47f3-adb`, auth verified live): per-year median
composites + `reduceRegions` statistics returned via `getInfo()` — **no Drive export,
no scene staging, no downloads** (M0 bulk-download rule respected). No retraining, no
threshold re-tuning (H3 HARD-1/2); thresholds frozen at 0.30 / 0.5.

---

## Priority 1 — Species-specific response depth (presence-only / presence-background)

**Semantics (carried verbatim per HARD-3).** Occurrence points are never pixel truth;
the model target is S. alterniflora; S. anglica / × townsendii / maritima are DIFFERENT
species (OQ-3: no Spartina-clade soft positive); US Pacific carries the native
S. foliosa + invasive S. alterniflora × foliosa hybrid confounder (OQ-4); AU cells keep
negative-control semantics for the model target with the H1/H3 misidentification caveat
for GBIF "S. alterniflorus" AU records. The frozen checkpoint itself is weak
in-distribution (China holdout pooled IoU 0.079), so everything below is
checkpoint-conditional response diagnostics, not benchmark-grade OOD numbers.
NO IoU / F1 / precision / recall / specificity / accuracy / FPR anywhere.

### 1.1 Response distributions at point locations (pooled nan-mean over each cell's S2 products)

| Cell | Species (in-grid n) | mean | median | p90 | p99 |
|---|---|---|---|---|---|
| Z31N-R00576 Essex UK | S. anglica (192) | **0.2099** | 0.0985 | 0.5159 | 0.6418 |
| Z31N-R00576 Essex UK | S. maritima (156) | **0.2726** | 0.2160 | 0.6089 | 0.7238 |
| Z31N-R00569 Zeeland-NL | S. anglica (310) | 0.0853 | 0.0291 | 0.2196 | 0.4568 |
| Z31N-R00566 Calais-FR | S. anglica (323) | 0.0491 | 0.0397 | 0.1034 | 0.1417 |
| Z55S-R00542 Tasmania | S. anglica (40) | 0.0280 | 0.0031 | 0.0734 | 0.1255 |
| Z31N-R00566 Calais-FR | × townsendii (1,577) | 0.0147 | 0.0156 | 0.0201 | 0.1296 |
| Z31N-R00588 SW-NL delta | S. anglica (347) | 0.0146 | 0.0039 | 0.0422 | 0.1015 |
| Z17N-R00362 SC/GA | S. alterniflora (44) | 0.0129 | 0.0024 | 0.0063 | 0.1739 |
| Z18N-R00419 VA | S. alterniflora (45) | 0.0103 | 0.0060 | 0.0296 | 0.0390 |
| Z11N-R00360 San Diego | S. foliosa (127) | 0.0142 | 0.0119 | 0.0215 | 0.0868 |
| Z11N-R00362 San Diego N | S. foliosa (161) | 0.0034 | 0.0028 | 0.0055 | 0.0118 |
| Z11N-R00362 San Diego N | S. anglica (3) | 0.0056 | 0.0042 | 0.0076 | 0.0084 |
| Z55S-R00572 Gippsland VIC | S. anglica (14) | 0.0015 | 0.0011 | 0.0028 | 0.0032 |
| Z55S-R00572 Gippsland VIC | × townsendii (6) | 0.0025 | 0.0027 | 0.0046 | 0.0058 |
| Z31N-R00569 Zeeland-NL | S. maritima (3) | 0.0048 | — | — | — |
| Z31N-R00566 Calais-FR | S. maritima (1) | 0.0201 | — | — | — |

Response is strongly cell-structured: dense UK marshes (Essex) reach mean P ≈ 0.21–0.27
at points, while the native-target US Atlantic cells stay ≈ 0.01 and US Pacific ≈ 0.003–0.014
(Phase V headline reproduced). New depth: the within-UK spread (Essex 0.21–0.27 vs Calais
0.05 vs SW-NL 0.015) is larger than the UK-vs-US gap for some species pairs, i.e. cell
context dominates species identity in this checkpoint's response.

### 1.2 Detection-vs-tolerance curves (mean over cells, equal cell weight; frozen thr 0.30 / report thr 0.5)

| Region — species | r0 @0.30 | r1 | r2 | r5 (150 m) | r5 @0.5 |
|---|---|---|---|---|---|
| US Atlantic/Gulf — S. alterniflora | 0.008 | 0.015 | 0.019 | **0.034** | 0.019 |
| UK/NW Europe — S. anglica | 0.087 | 0.133 | 0.171 | **0.317** | 0.153 |
| UK/NW Europe — S. maritima | 0.128 | 0.150 | 0.166 | 0.207 | 0.167 |
| UK/NW Europe — × townsendii | 0.005 | 0.005 | 0.005 | 0.006 | 0.000 |
| US Pacific — S. foliosa | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| US Pacific — S. anglica (n=3) | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Australia — S. anglica | 0.004 | 0.021 | 0.021 | 0.046 | 0.021 |
| Australia — × townsendii | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

**Reproduction check PASSED**: the frozen-threshold columns reproduce the Phase V
`INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv` headline table exactly (0.087/0.133/0.171/0.317
UK anglica; 0.008/0.015/0.019/0.034 US Atlantic alterniflora; zeros on foliosa/townsendii)
— the saved probability maps and this script's windowing are mutually consistent with the
Phase V inference run.

### 1.3 Presence-background separation (LABELED presence-background — AUC, never a segmentation negative set)

Definition (fixed before looking at results): for each cell × product, background =
all valid 30 m pixels of the SAME cell/product EXCLUDING any pixel within 5 px (150 m)
of ANY deduplicated occurrence point of ANY species in that cell; deterministic 20k
subsample (seed 42). Metric = Mann-Whitney AUC = P(random point response > random
background response), 1,000-resample bootstrap CI over points. Points with no finite
response (invalid pixels) excluded. Pooled-over-products rows:

| Cell | Species | AUC [95% CI] | n pts / n bg |
|---|---|---|---|
| Z11N-R00360 San Diego | S. foliosa | **0.919** [0.909, 0.927] | 127 / 20,000 |
| Z31N-R00576 Essex | S. maritima | 0.867 [0.839, 0.892] | 156 / 20,000 |
| Z31N-R00588 SW-NL | S. anglica | 0.859 [0.831, 0.882] | 347 / 20,000 |
| Z31N-R00576 Essex | S. anglica | 0.854 [0.826, 0.879] | 192 / 20,000 |
| Z11N-R00362 San Diego N | S. anglica (n=3) | 0.845 [0.823, 0.888] | 3 / 20,000 |
| Z31N-R00566 Calais | S. anglica | 0.825 [0.811, 0.837] | 323 / 20,000 |
| Z55S-R00572 VIC | × townsendii | 0.843 [0.777, 0.908] | 6 / 20,000 |
| Z55S-R00572 VIC | S. anglica | 0.765 [0.625, 0.852] | 14 / 20,000 |
| Z55S-R00542 TAS | S. anglica | 0.731 [0.637, 0.818] | 40 / 20,000 |
| Z11N-R00362 San Diego N | S. foliosa | 0.768 [0.754, 0.780] | 161 / 20,000 |
| Z31N-R00569 Zeeland-NL | × townsendii | 0.710 [0.701, 0.718] | 1,000 / 20,000 |
| Z18N-R00419 VA | **S. alterniflora** | 0.673 [0.566, 0.764] | 45 / 20,000 |
| Z31N-R00566 Calais | × townsendii | 0.612 [0.599, 0.625] | 1,577 / 20,000 |
| Z31N-R00569 Zeeland-NL | S. anglica | 0.587 [0.527, 0.646] | 310 / 20,000 |
| Z31N-R00569 Zeeland-NL | S. maritima (n=3) | 0.494 [0.494, 0.494] | 3 / 20,000 |
| Z17N-R00362 SC/GA | **S. alterniflora** | **0.445** [0.365, 0.532] | 44 / 20,000 |

Key honest finding: on the **native-target** US Atlantic cells the tiny absolute response
is NOT concentrated at occurrence points — at Z17N-R00362 the AUC is 0.445 (CI includes
0.5), i.e. point responses are statistically indistinguishable from (slightly below)
within-cell background; Z18N-R00419 is 0.673. By contrast the model's response on the
different-species UK marshes IS spatially concentrated at occurrence points (AUC
0.83–0.87), and even near-zero-magnitude foliosa responses are point-concentrated
(0.92 / 0.77). Response *magnitude* and response *localization* dissociate across regions;
neither may be read as species detection (OQ-3). Presence-background AUC is an SDM-style
separation diagnostic only — background is environment context, NOT verified absence;
no specificity/FPR is claimed from it.

### 1.4 Permutation tests on per-point response ranks (10,000 label permutations, seed 42, two-sided)

| Test | n (A vs B) | Δmean resp (A−B) | p (rank) | verdict |
|---|---|---|---|---|
| S. anglica (UK+AU) vs S. alterniflora (US Atl.) — CROSS-REGION, CONFOUNDED | 1,226 vs 89 | +0.0608 | < 1/10,000 | runs; confound NOT controlled — descriptive contrast only |
| anglica vs maritima, within-UK cells | 1,172 vs 160 | −0.1913 | < 1/10,000 | maritima responds higher |
| anglica vs × townsendii, within-UK cells | 1,172 vs 2,577 | +0.0635 | < 1/10,000 | anglica responds higher |
| maritima vs × townsendii, within-UK cells | 160 vs 2,577 | +0.2548 | < 1/10,000 | maritima highest |
| anglica vs maritima, Essex cell only (cell-controlled) | 192 vs 156 | −0.0627 | 0.0807 | NOT significant within-cell |
| anglica vs × townsendii, Calais cell only (cell-controlled) | 323 vs 1,577 | +0.0343 | < 1/10,000 | significant within-cell |
| anglica native-UK vs anglica invaded-AU (exploratory) | 1,172 vs 54 | +0.0536 | < 1/10,000 | region confounded (I5 discipline) |
| foliosa vs anglica, US Pacific cell (exploratory) | 161 vs 3 | −0.0022 | 0.0511 | n=3 — no formal claim |
| anglica vs × townsendii, AU cell (exploratory) | 14 vs 6 | −0.0010 | 0.367 | not significant |

**Answer to the mandated question — do S. anglica responses differ systematically from
S. alterniflora responses?** YES in magnitude (anglica ≫ alterniflora; Δmean +0.061,
p < 1/10,000), but the comparison is cross-region and CANNOT be attributed to the species
(the same checkpoint fires 0.21–0.27 on Essex marsh structure vs 0.01 on US Atlantic
context). The controlled statements are the within-UK contrasts: on the SAME cells,
S. maritima > S. anglica > × townsendii in response (p < 1/10,000 pooled; anglica-vs-maritima
collapses to p = 0.081 when cell-controlled at Essex), i.e. the checkpoint's response
orders Spartina-clade marsh STRUCTURE, not species identity (OQ-3 verdict reinforced).

---

## Priority 2 — Native vs invaded representation (descriptive; pixel-level bootstrap)

Species-conditioned marsh strata (150 m buffer around THAT species' dedup points) per
nativity group; same sensor (S2 L2A), same calendar season window (2024 E/M/L tertiles,
Sep–Nov), same stratum definition on both sides of every contrast; shift = Δmedian
(invaded − native) with 2,000-resample pixel-level percentile bootstrap CI. **The CIs
describe pixel-level dispersion under pooled subsampling (≤20k px per cell-product);
with only 1–4 cells per side they are NOT population inferences** (I5 stays DESCRIPTIVE
ONLY, per Phase V §5).

| Comparison (group A − group B) | Feature | Δmedian [95% CI] | n px (A/B) |
|---|---|---|---|
| S. anglica introduced-AU (TAS+VIC) − native-UK (Essex) | NDVI | **+0.197** [+0.178, +0.213] | 6,818 / 23,830 |
| " | NDWI (green–NIR) | **−0.188** [−0.200, −0.174] | 6,818 / 23,830 |
| " | B8 NIR | +0.048 [+0.045, +0.051] | 6,818 / 23,830 |
| " | B4 red | −0.029 [−0.030, −0.028] | 6,914 / 23,830 |
| S. anglica EU-introduced (FR/NL) − native-UK | NDVI | **+0.122** [+0.112, +0.132] | 20,648 / 23,830 |
| " | NDWI | −0.074 [−0.083, −0.067] | 20,648 / 23,830 |
| " | B8 | +0.072 [+0.070, +0.075] | 20,648 / 23,830 |
| S. anglica AU − EU-introduced | NDVI | +0.075 [+0.057, +0.092] | 6,818 / 20,648 |
| " | NDWI | −0.114 [−0.125, −0.100] | 6,818 / 20,648 |
| S. foliosa native-USPAC vs S. alterniflora native-USATL (different species — context only) | NDVI | +0.050 [+0.040, +0.060] | 14,345 / 18,923 |
| " | NDWI | −0.139 [−0.148, −0.129] | 14,346 / 18,923 |
| " | B8 | +0.086 [+0.083, +0.088] | 14,346 / 18,923 |
| S. alterniflora native-USATL vs S. anglica native-UK (both native ranges) | NDVI | −0.171 [−0.182, −0.161] | 18,923 / 23,830 |
| " | NDWI | +0.199 [+0.189, +0.208] | 18,923 / 23,830 |
| " | B8 | −0.057 [−0.059, −0.054] | 18,923 / 23,830 |

Reading (descriptive): both introduced-range strata of S. anglica are spectrally
"greener / more water-absorbing" than the UK-origin stratum (NDVI +0.20 AU / +0.12 EU),
consistent with Phase V §3's region-level medians — now quantified with species-conditioned
strata and CIs. What CAN be controlled was controlled (sensor, calendar season window,
stratum rule); residual confounds are explicit and NOT resolved: (a) hemisphere phenology
(Sep–Nov = spring in AU vs autumn in UK), (b) platform composition of the point evidence
(GBIF herbarium/observation dumps UK vs ALA/GBIF AU), (c) habitat/tidal-regime differences
with no habitat-identical pairing, (d) occurrence-year vintage 1796–2026 vs 2021/2024
imagery, (e) n = 1–3 cells per side. **A true S. alterniflora native-vs-invaded contrast
is NOT_RUN**: the native US Atlantic cells exist, but no cell in the 10-cell set carries
S. alterniflora on its invaded West Coast range (US Pacific cells hold native S. foliosa +
hybrid confounder, OQ-4). GBIF establishmentMeans remains unusable as a nativity label
(1,280 labelled records; the 188 "introduced" US S. alterniflora records are all Alaska —
Phase V §5 verbatim).

---

## Priority 3 — SF Bay historical Landsat 5/7 trajectory (GEE computations only — RAN)

Phase V left usable-scene verification as TODO_EXPERIMENT with metadata-level counts only
(1,280 scenes 2004–2009, growing-season 786, 418 <20 % cloud via LandsatLook STAC).
This phase executed a SMALL verification pass with ee computations only (no Drive export,
no staging, no downloads; project `project-795fc21c-e217-47f3-adb`):

- Collections `LANDSAT/LT05/C02/T1_L2` + `LANDSAT/LE07/C02/T1_L2`, SF Bay bbox
  [-122.65, 37.15]×[-121.60, 38.35], growing season Apr–Oct, `CLOUD_COVER_LAND < 20`:
  **748 growing-season scenes 2004–2009, of which 573 with <20 % land cloud**
  (per year ≈ 45–55 usable per platform; per-year table in
  `PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv`). GEE ingest ≠ STAC catalog, hence
  slightly lower counts than Phase V's metadata query (786 GS across all cloud levels) —
  both are availability counts, not staged scenes.
- Per-pixel processing (per image, BEFORE compositing): QA_PIXEL cloud/cloud-shadow/
  dilated-cloud bits masked; **L7 SLC-off gaps masked by raw-DN == 0** (every 2004–2009
  L7 scene is post-SLC-off); SR scaled ×0.0000275 − 0.2; per-year median composite;
  NDVI = (NIR−red)/(NIR+red); NDWI(green−NIR) = (green−NIR)/(green+NIR);
  vegetation-proxy = NDWI < 0 & NDVI ≥ 0.2; water = NDWI ≥ 0. **30 m native resolution
  throughout — never upsampled, never mixed with the 10 m S2 products** (AGENTS rule 7).
- Stats per year per unit via `reduceRegions` (scale 30): ISP Invasive Spartina
  Sub-Areas 2025 (224 administrative polygons → `...TRAJECTORY_SUBAREAS.csv`, 1,344
  rows, all with valid pixels) + Reporting Regions 2025 (12 → `...TRAJECTORY_REGIONS.csv`).

Reporting-region means per year (12 regions, ~201,000 valid 30 m px per region):

| Year | mean vegetation-proxy fraction (sd) | mean NDVI over veg-proxy px | mean water fraction |
|---|---|---|---|
| 2004 | 0.465 (0.196) | 0.329 | 0.284 |
| 2005 | 0.493 (0.194) | 0.363 | 0.287 |
| 2006 | 0.487 (0.192) | 0.350 | 0.286 |
| 2007 | 0.465 (0.193) | 0.319 | 0.280 |
| 2008 | 0.463 (0.194) | 0.321 | 0.282 |
| 2009 | 0.483 (0.190) | 0.331 | 0.286 |

**Honest headline: NO treatment-era trajectory is resolvable at reporting-region scale.**
The generic vegetation-proxy fraction oscillates ±0.02–0.03 around 0.47–0.49 with no
monotonic change (Δ2009−2004 = +0.018), consistent with the regions being dominated by
non-target land cover: each region is ~180 km² (≈201k Landsat px) while the ISP program's
entire 2025 net infested residue (72,869 m²) equals **≈81 Landsat pixels program-wide** —
three-plus orders of magnitude below the per-region pixel counts, and peak-era infested
area (pre-treatment) was still a small fraction of these administrative units. Any
treatment signal must be sought per sub-area (224 units, delivered per unit per year in
the CSV) or on pixel-level composites — both are context, not species monitoring.

Semantics guards (carried verbatim from Phase V): ISP polygons are administrative
treatment/monitoring units whose positions say nothing about where infested m² sits
inside them; the trajectory is exploratory peak-era context (program peak years 2004–2009
verified from the ISP's own peakyear attributes), NEVER vegetation distribution and NEVER
species monitoring; L7 gaps handled by compositing + gap masks; per-treatment DATES are
null in the acquired layers (MISSING, not invented). The 2004–2009 era predates Sentinel-2;
no model inference was run on Landsat imagery (the frozen S2 checkpoint has no Landsat
transfer evaluation), so this trajectory contains NO model output whatsoever.

## Priority 4 — Management-related ecological changes (linking executed numbers)

### 4.1 China: Chongming M3 + Jiuduansha M4 (existing G2/pilot83 products ONLY — no new acquisition)

Predicted-extent series quoted verbatim from the Phase V atlas manifest
(`REGIONAL_PREDICTION_MANIFEST.json`, management_cases; frozen thr 0.30; stage labels
kept verbatim; full table + per-stage obs dates and valid_frac in
`PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv`):

| Cell | Case | 2020 (pilot83) | 2024 (G2) | 2025 (G2) | Δ2020→2025 | valid_frac 20/24/25 |
|---|---|---|---|---|---|---|
| CNA10K-R00348-C00155 | M3 Chongming N-coast | 5.6754 km² | 1.0062 km² | 0.7173 km² | **−4.9581 km²** | 0.80 / 0.50 / 0.53 |
| CNA10K-R00348-C00156 | M3 Chongming N-coast | 8.4033 km² | 2.6433 km² | 0.7875 km² | **−7.6158 km²** | 0.87 / 0.58 / 0.22 |
| CNA10K-R00342-C00158 | M4 Jiuduansha NNR | 11.8116 km² | 13.5909 km² | 7.0614 km² | **−4.7502 km²** (rise 2024=MID, then decline) | 0.97 / 0.69 / 0.94 |

Verified treatment timelines (G1-VERIFIED, Phase IV registry): **M3** 沪绿容〔2024〕149号
approved 2024-04-11 (4,408 ha), actual treatment start **2024-12** — the 2024-10-11
observation therefore physically PREcedes treatment, while the manifest's conservative
stage label reads "(G2, MID)"; label kept verbatim, physical reading recorded. 2025
self-eval reports the 4,408 ha complete (除治率 ≥95 %). **M4** 沪绿容〔2024〕117号 approved
2024-03-19 (7,161 ha), 2024 herbicide treatment 3,159.48 ha (44.12 % of target), 2025
self-eval 7,834 ha > approved. Binding caveat (SPARTINASHIFT_V2, verbatim discipline):
predicted-area change mixes model behaviour with real treatment-driven vegetation change;
M3/M4 2024 = PRE/MID, 2025 = post; phenology/tide and the 2020-vintage reference are
unresolved confounds; **no accuracy is computable or claimed** (no 2024/2025 labels).

### 4.2 SF Bay ISP link to the Priority-3 trajectory

Program side (S4, verified in Phase V and re-extracted here): per-region peakyear counts
2004×3, 2005×3, 2006×1, 2007×2, 2008×1, 2009×2 (identical in 2024/2025 layers); decline
since peak 94–100 % per region; 2025 net infested 72,869.1 m² (hybrid-dominated: axf
852.8 m², dxf 0.1 m², den 0, ang 0) on the regions layer vs 73,122.3 m² / axf 7,174.8 m²
on the 224-unit sub-area layer — **layer discrepancy recorded as delivered, not resolved**.
Imagery side (this phase): the reporting-region vegetation-proxy trajectory inside those
same units is flat across exactly the peak window (§ Priority 3). Joint verdict: the ISP
program's own statistics document a ~99 % infestation decline, while region-scale 30 m
spectral composites cannot resolve it (residue ≈ 81 Landsat px program-wide); the
peak-era Landsat composites are retained as the staged baseline for any future
sub-area-level or Landsat-lineage-model analysis — NOT as an executed treatment-effect
measurement. Cross-case parallel recorded (descriptive): both M4 (China) and ISP show
declines following verified treatment timelines, but M4's numbers are model predictions
on treatment-confounded imagery while ISP's are program attributes — the two quantities
are never merged or compared as like-for-like.

## Priority 5 — Cross-region salt-marsh representation (asset-based + uniform-definition)

Generic-marsh asset masks per cell (30 m analysis grid; aggregated DOWN from native
resolution — never upsampled; background context, NEVER species truth, H3 HARD-3):

| Cell | C-CAP 2016 class-18 fraction | Worthington 2020 majority(≥0.5) fraction | DEA 2021 class-4 fraction | McOwen 2017 polygon fraction |
|---|---|---|---|---|
| Z17N-R00362 SC/GA | 0.1926 | 0.1624 | — | 0.0 |
| Z18N-R00419 VA | 0.2552 | 0.2566 | — | 0.0 |
| Z11N-R00360 San Diego | 0.0211 | 0.0392 | — | 0.0 |
| Z11N-R00362 San Diego N | 0.0041 | 0.0036 | — | 0.0 |
| Z31N-R00566 Calais | n/a | **0.0000** | — | 0.0 |
| Z31N-R00569 Zeeland-NL | n/a | 0.0038 | — | 0.0149 |
| Z31N-R00576 Essex | n/a | 0.0335 | — | 0.0402 |
| Z31N-R00588 SW-NL | n/a | 0.0147 | — | 0.0277 |
| Z55S-R00542 Tasmania | — | 0.0540 | 0.0255 | 0.0 |
| Z55S-R00572 Gippsland | — | 0.0175 | 0.0061 | 0.0 |

(C-CAP class 18 = Estuarine Emergent Wetland, legend code verified per
H3 species_label_verification; Worthington mask = 30 m majority fraction ≥0.5, slightly
larger than Phase V's exact-1.0 fractions quoted there because partial-30m-pixels are
included here; DEA class 4 verified via saltmarsh-prob coherence; McOwen rasterized from
offset0 polygons — CC-BY-NC 4.0, internal evaluation use only.) The Calais cell still
has ZERO Worthington and McOwen marsh while carrying 1,901 occurrence points — the Phase V
"points ≠ mapped extent" honest finding is unchanged.

### Marsh vs non-marsh separability per region (pooled valid pixels; asset-based marsh, non-marsh = valid & not asset-marsh; Cohen's d (marsh−bg) and overlap coefficient, 0 = identical, 1 = disjoint)

| Region (asset) | B2 d/ovl | B3 d/ovl | B4 d/ovl | B8 d/ovl | NDVI d/ovl | NDWI d/ovl | n marsh/bg px |
|---|---|---|---|---|---|---|---|
| US Atlantic (C-CAP 18) | −0.45/0.64 | −0.53/0.60 | −0.17/0.70 | +0.05/0.30 | **+0.99/0.32** | **−1.02/0.34** | 94,161 / 120,000 |
| UK/NW Europe (Worthington) | −0.38/0.59 | −0.40/0.61 | +0.01/0.57 | +0.13/0.47 | **+0.68/0.39** | **−0.71/0.46** | 15,025 / 180,000 |
| US Pacific (C-CAP 18) | +0.01/0.30 | +0.39/0.22 | +0.50/0.19 | +1.53/0.28 | **+2.11/0.19** | **−2.11/0.19** | 5,588 / 80,000 |
| Australia (DEA class 4) | +0.18/0.78 | −0.17/0.80 | +0.53/0.69 | −0.75/0.41 | −0.24/0.40 | +0.05/0.41 | 8,069 / 80,000 |

(Per-feature exact values in `PHASE_VI_INTL_MARSH_SEPARABILITY.csv`.)

Uniform-definition variant (marsh = 150 m buffer of dedup points; background = valid
pixels >510 m from any point; covers cells with zero asset marsh, e.g. Calais):
US Atlantic NDVI d +0.49/ovl 0.65; UK NDVI d +0.20/ovl 0.71; US Pacific NDVI d +1.70/ovl
0.34; **Australia NDVI d −0.86/ovl 0.69 (SIGN REVERSED — the AU point stratum is LESS
green than the AU far background)**. The AU reversal is consistent with the AU cells'
occurrence evidence being anchored on tidal-flat/Spartina-clade stands where the 150 m
buffer is dominated by flats rather than the greener hinterland captured by DEA class-4
marsh pixels — recorded as an honest environment finding, not species information.

### Region-pair feature-space overlap matrix (marsh stratum, uniform definition; histogram intersection, 0 = disjoint, 1 = identical)

| Pair | NDVI | NDWI | B4 red | B8 NIR |
|---|---|---|---|---|
| US Atlantic ~ US Pacific | 0.747 | 0.724 | 0.653 | 0.646 |
| UK/NW Europe ~ US Atlantic | 0.722 | 0.743 | 0.660 | 0.727 |
| UK/NW Europe ~ US Pacific | 0.695 | 0.776 | 0.670 | 0.699 |
| Australia ~ US Atlantic | 0.524 | 0.509 | 0.772 | 0.639 |
| Australia ~ UK/NW Europe | 0.625 | 0.587 | 0.533 | 0.688 |
| Australia ~ US Pacific | 0.432 | 0.440 | 0.473 | 0.628 |

**What transfers vs what is region-specific.** Transfers: (a) the marsh-vs-non-marsh
SEPARATION DIRECTION on the greenness/wetness pair (NDVI positive, NDWI negative) in the
three Northern-Hemisphere regions under both marsh definitions; (b) red-band (B4) is
consistently the WEAKEST marsh discriminator within every region (|d| 0.01–0.53, overlap
0.57–0.92) — the least region-dependent statement in the whole matrix; (c) cross-region
marsh-stratum overlap is moderate everywhere (0.43–0.77): no region's marsh stratum is
spectrally disjoint from another's, but none is identical either. Region-specific:
(a) absolute NDVI/NDWI medians (AU much greener/drier — Phase V §3 continuity), (b) the
AU sign reversal under the point-buffer definition, (c) US Pacific's extreme NDVI/NDWI
separation (d ±2.1) driven by its lagoon/estuary background composition. Per H3 S4
discipline: Worthington / C-CAP / DEA / McOwen / point-strata results are reported
separately and never fused.

---

## Updated not-claimable list (Phase V items carried verbatim + Phase VI additions)

1. **No species-level segmentation transfer** (I1 DATA_BOUND): 0 S1 labels exist
   internationally; ISP Castro Cove is single-site, hybrid-only, S2-grade.
2. **No IoU / F1 / precision / recall / specificity / accuracy / FPR for any
   international cell** — presence-only evaluation (H3 HARD-3). The Phase VI
   presence-background AUC is a labelled SDM-style separation diagnostic; the background
   is environment context, NOT verified absence, and yields no specificity/FPR.
3. **No "model detects/misses S. alterniflora" claim from UK/AU cells** — those responses
   are S. anglica / × townsendii / maritima structure responses (different species; OQ-3).
   The Phase VI permutation results REINFORCE this: within-UK response ordering
   (maritima > anglica > townsendii) shows the checkpoint responds to clade marsh
   structure, not species identity.
4. **No US Pacific species attribution** — native S. foliosa vs invasive
   S. alterniflora × foliosa hybrid confounder (OQ-4; C-CAP class 18 excluded there
   only as species evidence).
5. **No Australia "Spartina-free negative control" overstatement** — the AU cells contain
   real introduced S. anglica stands; AU "alterniflorus" occurrence records are
   misidentification-prone (H1/H3).
6. **No benchmark-grade OOD generalization number** — checkpoint-conditional diagnostics
   only (H3 HARD-1); all Phase VI response/AUC/permutation numbers inherit the frozen
   checkpoint's weak China holdout (IoU 0.079).
7. **No vegetation-distribution meaning for ISP treatment/sub-area polygons or program
   statistics**; per-treatment dates are MISSING (not fabricated).
8. **No staged-imagery claim for SF Bay peak era** — the Phase VI GEE pass computed
   per-year composites and unit statistics only (no Drive export, no staging, no scene
   downloads); it remains exploratory context, NOT a treatment-effect measurement, and
   contains no model output (no Landsat transfer evaluation exists for the frozen S2
   checkpoint).
9. **No species-level reading of Worthington / DEA / McOwen / C-CAP fractions or
   separability** — generic marsh background (S5), never species truth.
10. **No occurrence-points→coverage inference** — points are never expanded into polygons
    or pixel labels.
11. **No nativity claim from GBIF establishmentMeans** beyond the 1,280-record evidence
    granularity recorded in Phase V.
12. **No S1/S1-adjacent metric fusion across references or regions** — C-CAP, Worthington,
    DEA, McOwen and point strata are reported separately (H3 S4 discipline); likewise the
    region-pair overlap matrix never merges references.
13. **NEW — no population/genetic or invasion-dynamics claim from Priority 2**: the
    native-vs-invaded Δmedians are pixel-level environment shifts with hemisphere/
    platform/habitat confounds explicitly unresolved; CIs describe pixel dispersion, not
    populations; cell-level n = 1–3 per side.
14. **NEW — no anglica-vs-alterniflora species-difference claim**: the significant
    pooled contrast is cross-region and confounded; only the within-cell/within-region
    contrasts are controlled, and they compare DIFFERENT species' structure responses.
15. **NEW — no alterniflora native-vs-invaded representation claim** (NOT_RUN: no cell
    carries S. alterniflora on its invaded West Coast range; US Pacific = foliosa/hybrid).
16. **NEW — no treatment-attribution claim for any trajectory** (China M3/M4 predicted
    extents are treatment-confounded model outputs; SF Bay region-scale composites
    resolve nothing at program scale; ISP layer discrepancy recorded, not resolved).

## Provenance

- Response/AUC/permutation numbers: CPU-only reuse of Phase V saved probability maps
  (`p6_prob_maps.npz` + `p6_point_probs.json`, checkpoint
  `B_unet_k200_clu_s42_20261207/ckpt.pt`, val_thr_frozen 0.30); seeds 42 (subsampling,
  permutations, bootstraps); 10,000 permutations per test; 1,000 bootstrap resamples per
  AUC; 2,000 per shift CI. Grid/affine definitions inherited verbatim from Phase V
  (30 m snapped-origin analysis grids, 333×333 px).
- Priority 3: GEE Python API (project `project-795fc21c-e217-47f3-adb`), collections
  LANDSAT/LT05 + LE07 C2 L2 SR; QA_PIXEL bits 1/3/4 masked; ETM+ gaps raw-DN==0 masked;
  SR scale ×0.0000275 − 0.2; Apr–Oct; CLOUD_COVER_LAND < 20; median composites per year;
  reduceRegions at 30 m; all results via getInfo; **no Drive export / no downloads**.
- Asset masks: C-CAP 2016 CONUS (public domain), Worthington 2020 v2_6 (CC-BY 4.0 —
  *Tidal marsh extent (c) Worthington et al. 2024, Zenodo DOI 10.5281/zenodo.8420753*),
  DEA Coastal Ecosystems v1.0 class 4 (CC-BY 4.0, DOI 10.26186/150770), McOwen 2017
  offset0 polygons (CC-BY-NC 4.0, DOI 10.34892/07vk-ws51 — internal evaluation only,
  no derived bytes shipped).
- China management numbers: `atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json`
  (management_cases; G2/pilot83 products, no new acquisition) + Phase IV G1-VERIFIED
  registry timelines. ISP numbers: Phase V `p6_4_sfbay_case_data.json` (S4 layers).
- Scripts record git commit, seeds, and file paths; scratch JSONs under
  `work/external/international_species/p6/p6vi_*.json` carry the full per-row detail.
