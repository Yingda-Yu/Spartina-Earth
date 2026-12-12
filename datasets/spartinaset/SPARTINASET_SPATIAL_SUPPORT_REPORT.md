# SPARTINASET SPATIAL SUPPORT REPORT (Stage A candidate discovery)

Date: 2026-11-30. Tool: `scripts/data/spartinaset/stage_a_candidate_discovery.py` (raster pass cached at `work/cache/stage_a_raster_pass.json`; run summary `SPARTINASET_STAGE_A_SUMMARY.json`). Registry: `SPARTINASET_CANDIDATE_REGISTRY.csv` (2,933 candidate-universe rows × 34 columns).

## 1. Method and data

Candidate universe = production-eligible cells (3,016) minus the 53-cell v0.2 panel, minus the 24-cell sealed Reserve (geometry-only distance checks), minus the 30 existing GOLD candidates → **2,933 candidate cells**. No sealed evaluation label was accessed.

Reference products (local, licensed):

| Product | Use | License gate |
|---|---|---|
| GEODATA-SPARTINA-2015 national 30 m raster (EPSG:32650; value 1 = S. alterniflora; 608,287 positive px = 547.46 km² measured) | per-cell positive area/fraction, patch count, patch size distribution, boundary complexity | portal terms; read-only strata-geometry use established in M0/M1 |
| CM-SSM-2020 national vectors (byte-verified Zenodo archive; 148,072 polygons; 593.71 km² recomputed) | per-cell positive area (10 km bbox intersection), province attribution | SOURCE_LICENSE_CONFLICT → EXTERNAL_REFERENCE_ONLY (research comparison only, never training) |
| CMSA (NESDC) | NOT usable here — the local archive is a Taizhou demo subset; national product requires purpose-registered download. Recorded, not used. | CC BY-NC 4.0 + registration |

Per-cell computation: 30 m window reads (cell + 1,800 m margin) → positives, connected patches (8-connectivity), patch size distribution, boundary complexity (boundary px / √pos px); cross-cell Spartina complexes detected via 1,800 m margin edge-strips touching across cell boundaries (union-find); within a complex, one unit kept per ≥4 km² of complex positive area, with ≥2 km grid separation kept between kept units.

## 2. Results

| Metric | Value |
|---|---|
| Candidate universe | 2,933 cells |
| Cells inside reference-product footprint (lon ≈108.1–120.9°E) | 2,158 (Liaoning far-north cells outside single-UTM footprint recorded `geodata2015_covered=false`) |
| Cells with any reference positive (GEODATA-2015 ∨ CM-SSM-2020) | **463** |
| Cells with GEODATA-2015 positives | 375 (Σ 499.9 km²) |
| Cells with CM-SSM-2020 positives | 357 (Σ 549.8 km²) |
| Cells positive in BOTH references | 269 (cross-source agreement subset; cross-source Jaccard is only 0.13–0.34, see LABEL_HARMONIZATION_PROTOCOL §5 — "both positive" is a weak-consistency flag, not ground truth) |
| **Independent positive units after complex dedup** | **375** (target ≥200: MET) |
| Median patches per positive cell | 7 (max 92) — fragmented-patch regime confirmed nationally |
| Median boundary complexity | 12.7 |
| Distance from positive units to nearest dev-train cell | min 9.8 km / median 60 km / max 404 km |
| Distance to Reserve (geometry-only) | min 9.8 km / median 53.8 km |

Positive-support distribution by province (reference-positive cells): Zhejiang 143, Fujian 87, Jiangsu 72, Shandong 50, Shanghai 40, Guangdong 38, Guangxi 17, Tianjin 9, Hebei 7. Liaoning/Hainan candidates fall outside one or both reference footprints and are recorded with support UNKNOWN — they are acquisition targets only.

## 3. These are acquisition targets, not labels

Reference-positive statistics are planning covariates for stratified acquisition (Stage B) and pilot sizing (Stage C). They are derived from two disagreement-prone SILVER products (cross-source Dice 0.22–0.50 on dev cells) and must never be cited as ground truth, accuracy, or confirmed Spartina distribution. On acquisition, each candidate gets its own landed label supports under the frozen adapter before any supervision use.

## 4. Planning targets vs. achieved

| Mandate target | Achieved |
|---|---|
| 500 candidate spatial units | 2,933 computed; 500-cell shortlist assigned in the acquisition manifest (Stage B strata) |
| ≥200 positive-supported units | **375 independent positive units** |
| Broad coastal-province coverage | 9 provinces with positive support + 2 provinces (Liaoning, Hainan) recorded outside current reference footprints |
| Multiple ecological environments | patch fragmentation (median 7 patches/cell), boundary complexity, intertidal context covariates per cell (Murray/JRC from frozen context manifest) |

## 5. Deduplication and site-vs-tile distinction

463 positive cells → 375 Spartina complexes (union-find over margin-touch evidence) → independent units kept at ≤1 per ≥4 km² complex area with ≥2 km separation; the remainder are recorded as same-complex neighbors (`complex_id`, `complex_member_count`, `complex_pos_km2` retained). Limitation: the complex rule merges adjacent cells of one large patch system (e.g. Yancheng-type continuous marshes); where a complex is very large the 4 km²/unit quota preserves multiple genuinely separated sampling units, but "independent ecological site" within a continuous marsh remains an approximation recorded via `complex_id`.
