# INTERNATIONAL_OOD_SCIENTIFIC_REPORT — Phase V P6 (master report, P6.1–P6.5)

Workstream: Phase V scientific consolidation (agent E, P6). Generated: 2026-12-08.
Branch: `reboot/spartina-earth-m2-7-repair`. Namespace of every result below:
**INTERNATIONAL_OOD_EVAL** (H3 HARD-4: fully disjoint from the STAGE_D /
spartinaset / spartinashift China namespace; read-only with respect to all
checkpoints — no training, no fine-tuning, no threshold re-tuning).

Inputs consumed (all pre-existing, verified before use):
`docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv` (179 rows, S1=0/S2=1/S3=146/S4=5/S5=5/S6=22),
`GLOBAL_SPECIES_DATA_ACQUISITION.json`, `INTERNATIONAL_TAXONOMY_AUDIT.md`,
`H5_SPECIES_SPECIFIC_RESEARCH_REPORT.md`, `docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json`
(sha c05f3e70…), 152 sha256'd raw occurrence files under
`work/external/international_species/`, the frozen 51-product intl_h export
(`work/spartinaset/intl_h/`, QA_PASS), checkpoint
`work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s42_20261207/ckpt.pt`
(reused via its own construction code path; nothing retrained).

Scripts (committed):
`scripts/benchmarks/spartinashift/run_phase6_intl_dedup.py` (P6.1),
`run_phase6_intl_presence_eval.py` (P6.2),
`run_phase6_intl_representation.py` (P6.3/P6.5),
`run_phase6_intl_sfbay_case.py` (P6.4).
Deliverables (this directory): `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv`,
`INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`, `INTERNATIONAL_REPRESENTATION_ANALYSIS.md`,
`SF_BAY_MANAGEMENT_CASE_STUDY.md`, this report, 2 PNG figures.
Scratch (not committed): `work/external/international_species/p6/` (audit JSONs,
recomputed China train-pool stats, 30 m probability maps, point probabilities).

---

## P6.1 — Occurrence-point integrity audit: the 43-record reconciliation (exact)

Registered headline: **29,207 usable coordinates** vs raw platform sum **29,250**
(difference 43). Rebuilt from the raw files:

| Platform | Files | Raw records |
|---|---|---|
| GBIF occurrence/search | 90 per-country dumps (5 accepted keys × 18 countries) | 24,469 |
| OBIS v3 | 11 name-form queries | 0 (honest zeros) |
| iNaturalist v1 | 90 query files (42 non-empty) | 4,659 |
| ALA Australia | 3 free-text dumps (anglica dump FAILED 503 upstream) | 122 |
| **Total** | | **29,250** |

**Where the 43 went — the coordinate-presence denominator, nothing else.** The
29,207 figure = records with non-null coordinates. The 43 = **ALA records lacking
coordinates entirely** — every one carries the ALA quality assertion
`LOCATION_NOT_SUPPLIED` (plus `COORDINATE_UNCERTAINTY_METERS_INVALID`,
`MISSING_GEOREFERENCE_*`): 37 × S. × townsendii (herbarium specimens from AU/NZ
AVH herbaria — Dame Ella Campbell MPN, Otago OTA, BRI, NZ Virtual Herbarium),
5 × S. alterniflora, 1 × S. maritima; all PRESERVED_SPECIMEN. The GBIF queries
were pre-filtered server-side (`has_coordinate=true`) so GBIF contributes 0;
iNat 0. Dedup / taxon / uncertainty filters account for **zero** of the
difference: taxonomy was by-construction (taxon-key queries; 0 coordinate-bearing
records resolve outside the 5 target concepts); **no coordinate-uncertainty
filter was ever applied upstream** (finding recorded, uncertainty carried per
record in the dedup CSV, never silently dropped); ALA's dump had no coordinate
pre-filter, which is exactly why its gap shows up here.

Deduplication (per-record keys documented in INTERNATIONAL_TAXONOMY_AUDIT.md §4):
intra-platform primary-key duplicates 0 (GBIF gbifID / iNat obs id / ALA uuid).
Cross-platform: **1,593 GBIF↔iNat pairs** matched by iNat observation id recovered
from the GBIF occurrenceID URL (datasetKey 50c9509d… = iNaturalist; includes
naturewatch.org.nz NZ-iNat and inaturalist.ca mirrors; GBIF copy kept — it is the
aggregated, QA-passed record carrying coordinateUncertaintyInMeters — with the
iNat id + quality_grade merged into provenance); **34 GBIF↔ALA pairs** (ALA uuid
appearing as GBIF occurrenceID — ALA is Australia's GBIF node); **40 residual
coordinate+date+taxon fallback matches** (species concept + coords at 4 dp ≈ 11 m +
same event date; all iNat). **Final: 27,540 independent occurrence records.**

Per-species independent counts (taxa never mixed into one positive class):

| Species concept | Independent records | Familiar name |
|---|---|---|
| Sporobolus alterniflorus | **5,855** | S. alterniflora (the model's target species) |
| Sporobolus anglicus | **13,593** | S. anglica (different species; OQ-3: no soft positive) |
| Sporobolus × townsendii | **3,679** | sterile F1 hybrid (maritima × alterniflora) |
| Sporobolus maritimus | **3,080** | S. maritima |
| Sporobolus foliosus | **1,333** | S. foliosa (US Pacific context species) |

Final per-platform: GBIF 24,469 (of which 1,593 carry iNat provenance),
iNaturalist 3,026, ALA 45. Output:
`GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (27,583 data rows = 27,540 kept + 43
excluded-with-reason; columns include species concept, source platform, provenance
merge, lat/lon, coordinate_uncertainty_m, event_date, basisOfRecord,
establishmentMeans, quality_grade, dedup_key, exclusion_reason).

## P6.2 — I2 presence-only evaluation on the 10 international cells

Setup: frozen checkpoint `B_unet_k200_clu_s42_20261207` (smp.Unet resnet18,
4-band B2/B3/B4/B8, ID_S2_CMSA2020 convention), normalization = the run's own
train-pool-only band statistics recomputed through its code path
(`select_units(k200, clu, s42)` → `build_items` → 476 usable samples →
`compute_band_statistics`; B2 mean 0.0713/std 0.0380 … B8 mean 0.1589/std
0.1189). Cell preprocessing mirrors the Stage-D reader: 10 m S2 aggregated DOWN
(average) to the 30 m analysis grid (origin snapped to 30 m multiples; 333 × 333 px;
H3 HARD-5), valid ≥ 5/9, optical ≤ 0 → NaN, NaN → 0 after normalization, pad 416.
Thresholds frozen: **0.30 (val_thr_frozen)** and 0.5 (report threshold); tolerances
0/1/2/5 px (0–150 m at 30 m). The 10 cells are exactly the QA-eligible ones; the
two New York cells (IH10K-Z18N-R00449/R00451-C00059) had no eligible imagery
(0 eligible scene slots) and are excluded upstream (`cells_all_years_rejected: 2`).

**Semantics: PRESENCE-ONLY.** Detection fractions and probability responses only.
No IoU, no specificity, no accuracy, no false-positive rate anywhere (no reliable
negatives exist). No background sampling was added, so no presence-background
variant is reported either.

Headline detection fractions (frozen thr 0.30; mean over cell×product rows, each
equally weighted; unique in-grid points per species shown; per-region over pooled
rows of `INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv`):

| Region — species (unique in-grid points) | r=0 px | r=1 | r=2 | r=5 (150 m) | @thr 0.5, r=5 |
|---|---|---|---|---|---|
| US Atlantic/Gulf — S. alterniflora, native (89) | 0.008 | 0.015 | 0.019 | **0.034** | ~0 |
| UK/NW Europe — S. anglica (1,172) | 0.087 | 0.133 | 0.171 | **0.317** | — |
| UK/NW Europe — S. maritima (160) | 0.128 | 0.150 | 0.166 | 0.207 | — |
| UK/NW Europe — × townsendii (2,577) | 0.005 | 0.005 | 0.005 | 0.006 | — |
| US Pacific — S. foliosa native (288) | 0.000 | 0.000 | 0.000 | **0.000** | 0 |
| US Pacific — S. anglica (3, San Diego) | 0.000 | 0.000 | 0.000 | 0.000 | 0 |
| Australia — S. anglica (54) | 0.006 | 0.031 | 0.031 | **0.069** | — |
| Australia — × townsendii (6) | 0.000 | 0.000 | 0.000 | 0.000 | — |

(In-grid = points falling inside the 333 × 333 30 m lattice; 5 of 1,177 UK
S. anglica points and similar single-digit counts fall in the 10 m cell residual
and are excluded. The 2 New York cells were excluded upstream — no eligible
imagery year.)

Per-sensor (S2 tertile) response: strongest on early-tertile (E, Sep 19–20)
imagery — e.g. Z17N-R00362 E tertile reaches 11.4 % @r5 frozen vs 0–2.3 % on
L/M; cell-wide fraction ≥0.30 tops at 8.3 % of valid pixels (Z31N-R00576 M).
The S1 (SAR) products cannot be fed to this S2-only checkpoint (2 vs 4 input
bands); sensor scope = S2 tertiles only.

Interpretation limits (mandatory): the checkpoint itself is weak in-distribution
(China holdout pooled IoU 0.079 at the frozen threshold —
PHASE5_B_SCALING_RESULTS.csv), so these fractions are **presence-only response
diagnostics of a weak-transfer checkpoint, not a benchmark-grade OOD number**.
The response ordering — strongest on UK S. anglica/S. maritima marsh structure,
near-zero on US Pacific S. foliosa and on the sterile hybrid's dense stands —
measures generic-marsh texture response of an S. alterniflora model on
different-species marshes (H3 OQ-3: different species, no soft positive; US
Pacific confounder OQ-4). Even the native-target US Atlantic/Gulf cells are barely
fired (≤3.4 % within 150 m). AU cells keep negative-control semantics for the
model target while carrying the H1/H3 caveat that GBIF "S. alterniflorus" AU
records are misidentification-prone and S. alterniflora is considered absent from
Australia (the two AU cells are anchored on real introduced S. anglica stands, so
nonzero response there is Spartina-clade conflation, not proof of the target species).

## P6.3 — I3 environmental representation (summary; full file:
`INTERNATIONAL_REPRESENTATION_ANALYSIS.md` + 2 PNGs)

Marsh-plausible strata (≤150 m of deduplicated points, presence-stratified
environment sample — never a species mask) across the four regions differ
strongly in NDVI/NDWI medians (US Atlantic 0.206/−0.197; US Pacific 0.257/−0.336;
UK 0.404/−0.412; AU 0.563/−0.577), driven jointly by vegetation, tidal-flat/water
share and which platforms anchored each cell — reported as environment
characterization, NOT species identification. Generic-marsh cross-checks: per-cell
Worthington 2020 tidal-marsh fraction 0.0000 (Calais cell!)–0.1914 (VA cell);
DEA class-4 saltmarsh fraction 0.0255/0.0061 for the two AU cells. Key honest
finding: occurrence-point density and mapped-extent products disagree at cell
scale (1,901 points vs Worthington fraction exactly 0.0000 at Z31N-R00566) —
neither is species truth. Attributions (Worthington CC-BY 4.0, DEA CC-BY 4.0)
printed on figures and tables. Frozen-model response in the same strata: highest
at UK Essex (mean P 0.155) and E Tasmania (0.043) — a conflation diagnostic only.

## P6.4 — I4 SF Bay management case study (summary; full file:
`SF_BAY_MANAGEMENT_CASE_STUDY.md`)

- Treatment timing: peak years **verified from ISP's own attributes** —
  per-region peakyear = {2004×3, 2005×3, 2006×1, 2007×2, 2008×1, 2009×2},
  identical in the 2024 and 2025 layers; decline-since-peak 92–100 % per region.
  Per-treatment DATES are not in the acquired layers (treatmentdates2025 null) —
  recorded MISSING, not invented.
- Species/hybrid mix 2025 residue: axf (S. alterniflora × foliosa hybrid)
  852.8 m² of 72,869 m² net infested; dxf 0.1 m²; den/ang 0 — eradication
  program at hybrid-dominated residue scale. Castro Cove S2: 31 patches, all
  `sppfinal="S. alterniflora/hybrid"`, 2,302.5 m² total (single site).
- Landsat 5/7 peak-era availability (metadata-only, USGS LandsatLook STAC,
  no pixels, no GEE): **1,280 scenes 2004–2009** over the SF Bay bbox
  (L5 599 / L7 681), primary WRS-2 44/34 = 257 scenes, growing-season Apr–Oct
  786 scenes (418 <20 % cloud, 338 <10 %, median land cloud 15 %). Verdict: the
  peak period is coverable from archive; L7 SLC-off gap masks (post-2003) must be
  applied, L5 TM (599 scenes) is gap-free. Usable-scene verification = TODO_EXPERIMENT.
- Semantics guard: administrative treatment areas and program statistics are
  NEVER presented as vegetation distribution; sub-area net-m² are attributes of
  management units, not patch footprints.

## P6.5 — I5 native vs invaded representation (summary)

**Descriptive only** (folded into `INTERNATIONAL_REPRESENTATION_ANALYSIS.md` §5):
the S. anglica UK-origin vs AU-introduced comparison is reported purely as
environment-strata differences; confounds (habitat, platform, time) are not
controllable at n = 2 cells per side. GBIF establishmentMeans is not a usable
nativity label (only 1,280 records carry it; all 188 "introduced" US S.
alterniflora means-records are Alaska, while CA/WA records are "uncertain").
**I1 remains DATA_BOUND** (0 S1 species-level segmentation labels internationally;
single-site S2 only).

## Explicit not-claimable list

1. **No species-level segmentation transfer** (I1 DATA_BOUND): 0 S1 labels exist
   internationally; ISP Castro Cove is single-site, hybrid-only, S2-grade.
2. **No IoU / F1 / precision / recall / specificity / accuracy / FPR for any
   international cell** — presence-only evaluation (H3 HARD-3); no background
   sampling was introduced to manufacture negatives.
3. **No "model detects/misses S. alterniflora" claim from UK/AU cells** — those
   responses are S. anglica / × townsendii / maritima structure responses
   (different species; OQ-3 forbids a Spartina-clade soft positive).
4. **No US Pacific species attribution** — native S. foliosa vs invasive
   S. alterniflora × foliosa hybrid confounder stands (OQ-4; C-CAP class 18 excluded).
5. **No Australia "Spartina-free negative control" overstatement** — the AU cells
   contain real introduced S. anglica stands; negative-control semantics apply to
   the model target only, and AU "alterniflorus" occurrence records are
   misidentification-prone (H1/H3).
6. **No benchmark-grade OOD generalization number** — the frozen checkpoint's own
   China holdout IoU is 0.079; P6.2 fractions are checkpoint-conditional
   diagnostics (H3 HARD-1: never used for model selection or training).
7. **No vegetation-distribution meaning for ISP treatment/sub-area polygons or
   program statistics**; per-treatment dates are MISSING (not fabricated).
8. **No staged-imagery claim for SF Bay peak era** — Landsat numbers are
   metadata-level availability counts only (usable-scene verification
   TODO_EXPERIMENT; no downloads, no GEE tasks).
9. **No species-level reading of Worthington / DEA / McOwen fractions** — generic
   marsh background (S5), never species truth.
10. **No occurrence-points→coverage inference** — points are never expanded into
    polygons or pixel labels (registry caveat, repeated here).
11. **No nativity claim from GBIF establishmentMeans** beyond the 1,280-record
    evidence granularity recorded above.
12. **No S1/S1-adjacent metric fusion across references or regions** — Worthington,
    DEA and point strata are reported separately; never merged (H3 S4 discipline).

## Provenance

- Checkpoint sha/params: `B_unet_k200_clu_s42_20261207/ckpt.pt` (n_params
  14,331,345; val_thr_frozen 0.30; run recorded in PHASE5_B_SCALING_RESULTS.csv,
  git 565e5dd). Inference config: this report + script headers (grids, affines,
  thresholds, tolerances all recorded in the CSV/data JSON).
- China train-pool statistics recomputed via the run's own code path; stored at
  `work/external/international_species/p6/p6_china_train_stats.json`.
- Raw evidence unchanged; sha256s recorded in the H5 acquisition JSON; raw files
  never moved (H3 HARD-7).
- GPU usage: single light-inference pass on GPU 2 (permitted; GPU 0/3/7 untouched);
  26 S2 products, 30 m grids, <2 GB device memory.
