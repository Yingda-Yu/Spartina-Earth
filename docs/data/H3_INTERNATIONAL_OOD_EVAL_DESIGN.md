# H3 — Independent International OOD Evaluation Geography (DESIGN ONLY)

Machine-readable record: `docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json` (this md is the readable summary — the JSON is authoritative).
Upstream: H1 survey `INTERNATIONAL_SALTMARSH_DATASETS_H1.json`, H2 downloads `INTERNATIONAL_DATASET_DOWNLOADS_H2.json`. Raw bytes stay in `work/external/international/` (touched, not moved).

**Status: design only.** No model runs, no GEE tasks, no downloads. Every metric below is `TODO_EXPERIMENT`.

## 1. Ranked candidate OOD regions

| Rank | Region | Species relevance | H2 coverage actually available |
|---|---|---|---|
| 1 | **US Atlantic & Gulf coasts** | **Highest** — S. alterniflora native, dominant low-marsh species; closest species-relevant geography to China's invasive populations | C-CAP 1996 + 2016 CONUS mosaics (30 m, **EPSG:5070 verified via GeoKey, pixel exactly 30.0 m**); Worthington 2020 10 m (7 coastal tiles: 100W_20N, 90W_20N, 90W_30N, 80W_20N, 80W_30N, 80W_40N, 70W_40N — tile naming verified SW-corner, 10° × 10°, ~8.983e-05°/px); McOwen 41 US polygons (cross-check). ORNL 2020 10 m would be the best time-matched third source but is FAILED_AUTH (Earthdata). |
| 2 | **UK / NW Europe** | **Generic saltmarsh only — species-definition gap recorded honestly.** The Spartina present is S. anglica (different allopolyploid; S. alterniflora is one genomic parent), not S. alterniflora | Worthington 2020 10 m (5 coastal tiles: 10W_50N, 10W_40N, 0E_50N, 0E_60N, 10E_50N); McOwen polygons (GBR 385, IRL 457, DEU 57, NLD 5, DNK 2, FRA 3 — indicative counts). UK NCEA (best national source) UNREACHABLE (HTTP 429); Copernicus CZ UNREACHABLE. |
| 3 | **Australia** | **OOD negative control — no Spartina at all** (Sarcocornia/Suaeda/Tecticornia/Juncus per H1 DEA entry). Measures over-prediction / class conflation | DEA Coastal Ecosystems 2021 (10 m, **EPSG:3577 verified from STAC**, class 4 = saltmarsh + saltmarsh-prob band, continental single rasters); McOwen 1030 AU polygons. |

## 2. Grid compatibility with the 30 m analysis grid

Project convention: per-region UTM 30 m grid with origin snapped to exact 30 m multiples and 10 km analysis cells (cf. `docs/roadmap/QA_RADSAT_GRID_ALIGNMENT_REPORT.md`, `ZJ_U51_FIXED_V0` lineage). International adaptation:

- **C-CAP** — natively 30.0 m (verified), Conus Albers → nearest-warp to per-zone UTM 30 m grid. Methodologically closest reference (Landsat lineage).
- **Worthington / DEA** — native 10 m → **aggregated down** (30 m-cell majority) to the eval grid. Never upsampled, never presented as native 30 m (AGENTS.md rule 7).
- **McOwen** — WGS84 polygons → rasterized at 30 m; used for presence/absence + area agreement only, never pixel IoU (H1 suitability note).
- US: UTM 32614–32619; UK/NW Europe: 32629–32633; Australia: 32750–32756. Scoring reported per 10 km cell, cluster-disjoint.

## 3. Minimal GEE-free byte-level eval protocol (sketch — NO runs)

1. **Tile subset** from the Worthington zip via verified tiepoints (7 US / 5 EU / AU subset of 15); extract to scratch only.
2. **Reference normalization**: gdalwarp/gdal_translate argv logged verbatim; 10 m → 30 m majority aggregation; C-CAP CRS warp; McOwen rasterization; re-verify all sha256 from H2.
3. **Frozen inference**: frozen China-trained checkpoint (sha256 recorded); no fine-tuning, no threshold re-tuning on OOD data.
4. **Tiled scoring**: per-10km-cell IoU/F1/precision/recall **vs each reference separately** (C-CAP and Worthington never fused); Australia scored as negative control (positive-prediction rate); region aggregates with cell-level bootstrap CI.
5. **Provenance**: run record per `docs/experiments/EXPERIMENT_STANDARD.md` (commit, config, checkpoint sha256, grid affines, seed).
6. **Write-once results** in the INTERNATIONAL_OOD_EVAL namespace, reported to the Owner once.

## 4. Species-definition ledger (verbatim H1 fields cited in the JSON)

| Region | Label = Spartina-positive? | Basis |
|---|---|---|
| US Atlantic & Gulf | **YES-with-caveat** | C-CAP "Estuarine Emergent Wetland … overwhelmingly S. alterniflora/S. patens/Juncus marsh; no species attribute"; Worthington "includes S. alterniflora-dominated US Atlantic/Gulf marshes … no species-level distinction". Evaluated quantity is generic-marsh agreement, **never species-level IoU**. |
| UK / NW Europe | **NO** | Generic saltmarsh classes contain S. anglica, a different species. Results are generic-saltmarsh structure agreement only; every table carries this caveat. |
| Australia | **NO — negative control** | DEA: "NO Spartina — Australian 'saltmarsh' = Sarcocornia/Suaeda/Tecticornia/Juncus communities (S. alterniflora absent from Australia)". Any positive prediction = class-conflation diagnostic. |

## 5. License compliance

| Dataset | License | Attribution string |
|---|---|---|
| Worthington 2020 | CC-BY 4.0 (Zenodo 10.5281/zenodo.8420753) | "Tidal marsh extent (c) Worthington et al. 2024, Global tidal marshes 2020 v2_6, CC-BY 4.0" |
| NOAA C-CAP | Public domain (US Gov, NOAA OCM) | Cite product + epochs 1996/2016, 30 m |
| McOwen 2017 | **CC-BY-NC 4.0** (live portal item; H1 said NC 3.0 — non-commercial caveat stands) | "Global Distribution of Saltmarsh (c) UNEP-WCMC, McOwen et al. 2017 BDJ 5:e11764, DOI 10.34892/07vk-ws51, CC-BY-NC 4.0"; derived bytes must not ship publicly without Owner review |
| DEA Coastal Ecosystems | CC-BY 4.0 (DOI 10.26186/150770) | "© Commonwealth of Australia (Geoscience Australia) 2021, CC-BY 4.0" |

## 6. Hard rules (recorded, binding)

1. **OOD eval never feeds training** — no training curation, feature/hyperparameter/threshold selection from these regions; results are read-once reporting.
2. **No fine-tuning on international data without Owner approval** — this design authorizes evaluation only.
3. **Species-gap caveats carried into every result** derived from these regions, verbatim from the ledger.
4. Namespace isolation: `INTERNATIONAL_OOD_EVAL` disjoint from STAGE_D / spartinaset / spartinashift (namespace discipline per `datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json`).
5. No-upsampling presentation rule; no fabricated numbers (`TODO_EXPERIMENT` until runs execute); no GEE tasks.

## 7. Open questions

OQ-1 C-CAP legend code for Estuarine Emergent Wetland (verify from file) · OQ-2 Worthington class encoding + CRS geokey label · OQ-3 Owner ruling on S. anglica ancestry treatment (current: NO soft-positive) · OQ-4 confirm US Pacific exclusion (S. foliosa) · OQ-5 exact McOwen per-country counts (regex-indicative here) · OQ-6 future acquisitions: ORNL (Earthdata), UK NCEA (retry IP), USGS CMU (manual) · OQ-7 UTM zone partition / cell convention for non-China coastlines.
