# F — China coastal Spartina alterniflora atlas (real landed data)

Generated: `2026-12-07 11:07:07Z` · generator: `scripts/atlas/build_china_coastal_atlas.py` · build log with input checksums: `benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_BUILD_LOG.json`

> **Attribution / non-ground-truth banner.** Every positive-extent number and every green pixel in the maps below is a **remote-sensing derived label-support product** (families GEODATA / CMSA / CM-SSM; usage class and license gates per `datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`; CM-SSM = **EXTERNAL_REFERENCE_ONLY**). These are EXTERNAL_REFERENCE_ONLY silver products — **not ground truth** — and are never to be cited as accuracy. Per Registry V3, every cell count is paired with the ecological-site-cluster count (cells are NOT independent ecological sites).

## 1. Scope and provenance (all real, landed)

| cohort | cells | units | products landed | landed GB | provenance file |
|---|---:|---:|---:|---:|---|
| pilot83 | 83 | — (Phase III/IV pilot cohort) | 414 | 5.46 | `work/spartinaset/pilot/export/pilot83_export_index.json` |
| Stage D (Registry V3) | 183 | 183 | 813 | 11.22 | `datasets/spartinaset/SPARTINASET_REGISTRY_V3.json` + `work/spartinaset/stage_d/export/stage_d_export_index.json` |
| G2 management batch | 3 cells (subset of pilot83) | — | 20 | 0.31 | `work/spartinaset/g2/export/g2_export_index.json` |
| **Total landed atlas cells** | **266** | **183 units + 60 site clusters** | **1247** | **17.00** (EO products) | — |

Label supports: `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv` (83 cells × 10 sources) and `datasets/spartinaset/spartinaset_staged_label_supports_v1.csv` (183 cells × 10 sources). CM-SSM-2020 ships two support-window rows per cell (10 m + 30 m); per-cell positives aggregate with **MAX over the two windows, never SUM** (frozen rule `cmssm_dual_window_rule` in `datasets/spartinaset/spartinaset_staged_label_supports_v1.json`). Headline cross-check: staged Σ = 334.5472 km² matches Registry V3 `cmssm2020_positive_km2_total_max_dual_window`; pilot83 Σ = 371.5231 km² matches `LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` modern-source total (371.5 km²).

## 2. Region grouping rules (documented, approximate)

- **Province**: taken verbatim from the frozen panel manifests (`region_province` column of `spartinaset_pilot83_cells.csv` / `spartinaset_staged_cells.csv`; identical to Registry V3 `units[].province`).
- **Estuary / major-bay groups**: fixed approximate lon/lat **bounding boxes** applied to the 10-km cell centroids; **first matching box wins** (order below). The boxes are **atlas grouping aids only — NOT authoritative estuary boundaries** (no precise estuary polygon is invented):

| estuary group | bounding box (lon0–lon1, lat0–lat1) |
|---|---|
| 鸭绿江口 (Yalu_estuary) | 124.00–124.70°E, 39.55–40.15°N |
| 辽河口 (Liaohe_estuary) | 121.55–122.45°E, 40.55–41.35°N |
| 渤海湾西北岸（海河口一带） (Bohai_Bay_NW_Haihe) | 117.35–118.65°E, 38.05–39.50°N |
| 黄河口—黄河三角洲 (Yellow_River_delta) | 118.35–119.75°E, 37.15–38.45°N |
| 长江口 (Yangtze_estuary) | 121.35–122.35°E, 30.95–32.05°N |
| 杭州湾 (Hangzhou_Bay) | 120.55–121.95°E, 30.15–30.95°N |
| 闽江口 (Minjiang_estuary) | 119.30–119.95°E, 25.70–26.50°N |
| 珠江口 (Pearl_estuary) | 112.85–114.25°E, 21.65–23.15°N |
| 北部湾广西段（南流江口—北仑河口） (Beibu_Gulf_GX) | 108.35–109.90°E, 21.05–21.95°N |

- **Ecological-site clusters**: Registry V3 (2 km union-find at A1, 60 clusters over the 183 staged units); a cluster counts in a region when ANY member-cell centroid falls in that region. Cell counts are ALWAYS paired with cluster counts (cells ≠ independent sites).

## 3. National overview

![national map](F_ATLAS_NATIONAL_MAP.png)

- **266 landed 10-km cells** across **9 provinces** (辽宁/海南 coastal cells are NOT yet represented in any landed cohort — honest coverage gap, see §7 caveat 4); 183 Registry-V3 units in 60 ecological-site clusters (dev_train 130 / dev_val 27 / stage_d_eval 26).
- CM-SSM-2020 dual-window MAX: **706.07 km²** summed full-window over 266 cells (513.54 km² cell-attributed, `positive_area_km2_in_cell` — pixel centres inside the exact densified Albers cell polygon); 256 cells have >0 mapped positive.
- Landed EO products: pilot83 414 (5.46 GB) + Stage D 813 (11.22 GB) + G2 20 (0.31 GB) = **17.00 GB**.
- **Positive-extent maps are rendered from REAL local rasters**: all 266 cells have local `CM-SSM_2020_10m.tif` (pilot: `work/spartinaset/pilot/labels/<cell>/`, Stage D: `work/spartinaset/stage_d/labels/<cell>/`), cached by the label-derivation pipeline — no choropleth fallback needed.

### 3.1 Provincial statistics

| region | type | n_cells (10 km) | pilot83 cells | staged cells | units (V3) | site clusters (V3) | CM-SSM-2020 Σ km² (dual-win MAX, full) | in-cell Σ km² | cells positive | pilot83 / StageD / G2 products | landed GB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 辽宁 (Liaoning) | province | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.00 | 0 | 0 / 0 / 0 | 0.00 |
| 河北 (Hebei) | province | 7 | 6 | 1 | 1 | 1 | 0.58 | 0.34 | 4 | 36 / 6 / 0 | 0.53 |
| 天津 (Tianjin) | province | 9 | 8 | 1 | 1 | 1 | 2.19 | 1.86 | 7 | 48 / 6 / 0 | 0.69 |
| 山东 (Shandong) | province | 31 | 10 | 21 | 21 | 10 | 25.34 | 18.16 | 31 | 54 / 110 / 0 | 2.23 |
| 江苏 (Jiangsu) | province | 50 | 10 | 40 | 40 | 12 | 232.93 | 156.29 | 48 | 54 / 214 / 0 | 3.81 |
| 上海 (Shanghai) | province | 33 | 10 | 23 | 23 | 4 | 186.14 | 137.83 | 30 | 52 / 126 / 20 | 2.81 |
| 浙江 (Zhejiang) | province | 49 | 9 | 40 | 40 | 9 | 155.30 | 113.33 | 49 | 30 / 118 / 0 | 2.12 |
| 福建 (Fujian) | province | 50 | 10 | 40 | 40 | 13 | 88.73 | 72.00 | 50 | 46 / 161 / 0 | 2.83 |
| 广东 (Guangdong) | province | 24 | 10 | 14 | 14 | 9 | 3.47 | 3.11 | 24 | 38 / 58 / 0 | 1.15 |
| 广西 (Guangxi) | province | 13 | 10 | 3 | 3 | 2 | 11.39 | 10.62 | 13 | 56 / 14 / 0 | 0.81 |
| 海南 (Hainan) | province | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.00 | 0 | 0 / 0 / 0 | 0.00 |

### 3.2 Estuary / major-bay statistics (approximate bounding-box groups)

| region | type | n_cells (10 km) | pilot83 cells | staged cells | units (V3) | site clusters (V3) | CM-SSM-2020 Σ km² (dual-win MAX, full) | in-cell Σ km² | cells positive | pilot83 / StageD / G2 products | landed GB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 鸭绿江口 (Yalu_estuary) | estuary | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.00 | 0 | 0 / 0 / 0 | 0.00 |
| 辽河口 (Liaohe_estuary) | estuary | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.00 | 0 | 0 / 0 / 0 | 0.00 |
| 渤海湾西北岸（海河口一带） (Bohai_Bay_NW_Haihe) | estuary | 18 | 14 | 4 | 4 | 3 | 3.59 | 2.97 | 13 | 84 / 20 / 0 | 1.32 |
| 黄河口—黄河三角洲 (Yellow_River_delta) | estuary | 5 | 2 | 3 | 3 | 3 | 2.74 | 2.11 | 5 | 12 / 12 / 0 | 0.30 |
| 长江口 (Yangtze_estuary) | estuary | 27 | 7 | 20 | 20 | 5 | 181.48 | 129.02 | 25 | 34 / 112 / 20 | 2.37 |
| 杭州湾 (Hangzhou_Bay) | estuary | 17 | 5 | 12 | 12 | 5 | 43.51 | 27.45 | 16 | 30 / 68 / 0 | 1.37 |
| 闽江口 (Minjiang_estuary) | estuary | 10 | 2 | 8 | 8 | 3 | 15.12 | 13.69 | 10 | 8 / 32 / 0 | 0.54 |
| 珠江口 (Pearl_estuary) | estuary | 7 | 2 | 5 | 5 | 3 | 0.54 | 0.52 | 7 | 8 / 20 / 0 | 0.35 |
| 北部湾广西段（南流江口—北仑河口） (Beibu_Gulf_GX) | estuary | 15 | 11 | 4 | 4 | 3 | 11.54 | 10.76 | 15 | 62 / 20 / 0 | 0.96 |

### 3.3 ALL landed cells

| region | type | n_cells (10 km) | pilot83 cells | staged cells | units (V3) | site clusters (V3) | CM-SSM-2020 Σ km² (dual-win MAX, full) | in-cell Σ km² | cells positive | pilot83 / StageD / G2 products | landed GB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 全国海岸带（已落地像元单元） (ALL landed atlas cells) | all | 266 | 83 | 183 | 183 | 60 | 706.07 | 513.54 | 256 | 414 / 813 / 20 | 17.00 |

Column semantics: `CM-SSM-2020 Σ km² (dual-win MAX, full)` sums per-cell MAX over the 10 m/30 m rows of `positive_area_km2` (registry headline semantics — covers the full export grid, which is larger than the rotated cell); `in-cell Σ` uses `positive_area_km2_in_cell` (pixel centres inside the cell — used for the map choropleth). Both columns come verbatim from the frozen supports CSVs.

## 4. Per-region panels

![region panels](F_ATLAS_REGION_PANELS.png)

Green = CM-SSM 2020 mapped positive occupancy (any fraction > 0) from the **local 0.9 m source rasters** (266/266 cells local). Panels: 河北 · 天津 · 山东 · 江苏 · 上海 · 浙江 · 福建 · 广东 · 广西 (provinces) and 渤海湾西北岸（海河口一带） · 黄河口—黄河三角洲 · 长江口 · 杭州湾 · 闽江口 · 珠江口 · 北部湾广西段（南流江口—北仑河口） (estuary groups). Liaoning / Hainan / 鸭绿江口 / 辽河口 panels are omitted because zero landed cells exist there (see §7 caveat 4).

## 5. Change context (CMSA 2017→2021 upper-bound finding, C1)

- Within-family annual series over the 83 pilot83 cells (10 m DeepLabv3+ CMSA): 331.4 → 337.0 → 345.3 → 361.6 → 372.2 km² = **+12.3% over 4 years, monotonic**. This is the genuine Spartina expansion signal in the CMSA series, but per-year model-transfer drift of the same pipeline cannot be excluded from totals alone; treat the +12.3% **as an upper bound on real expansion** (`benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_REPORT.md`).
- Source-resolution structure at matched year 2020 (same 83 cells): 0.9 m CM-SSM 371.5 km² vs 10 m CMSA 361.6 km² (−2.7%) vs 30 m GEODATA 295.4 km² (**-20.5% vs sub-meter** — the 30 m product misses ~1/5 of Spartina area).
- Label disagreement is structured, not noise: same-resolution pairs agree ~2× tighter (median max/min ratio 1.19) than cross-resolution pairs (1.39); boundary-pixel asymmetry at 30 m is the dominant covariate (`LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` `stratum_summary`).

## 6. Management context (M3 / M4, G2 observation batch)

- **M3 — Chongming north coast** (沪绿容〔2024〕149号, approved 2024-04): 4,408 ha approved; **actual treatment start 2024年12月中旬 (2024-12)**; 2025 self-eval reports the 4,408 ha complete (除治率≥95%). Pre-treatment baseline already landed: pilot83 cells R00348-C00155/56/57 with full S1+S2 2020 products.
- **M4 — Jiuduansha NNR** (沪绿容〔2024〕117号, approved 2024-03): 7,161 ha approved (刈割+围淹 ≈1,562 ha; herbicide 高效盖草能 ≈3,123 ha + 抗米净 ≈2,476 ha); **2024 herbicide treatment 3,159.48 ha (44.12% of the target)**; **2025 self-eval 7,834 ha > 7,161 approved** — consistent with the approved qualifier “具体以实际扩散面积为准” (approved figure provisional against actual spread).
- **Semantic caveat**: approved project area is NOT the treated Spartina area (project footprints include native-vegetation zones, tidal flats and replanting areas such as M4's 1,508 ha); approval dates are not treatment dates. Any before/after comparison must derive treated footprint from observation evidence.
- **G2 landed observation batch**: 20 Sentinel-1 products (0.31 GB) at 3 pilot83 cells — M3 (Chongming N-coast): 10 products; M4 (Jiuduansha): 10 products — 2024 (pre/early-treatment) + 2025 autumn E/M/L tertiles for pre/post comparison. Source: `MANAGEMENT_INTERNATIONAL_REGISTRY.md` (G1-VERIFIED rows) + `G2_EXPORT_INDEX.json`.

## 7. Honest caveats

1. **Label supports ≠ ground truth.** All three families are RS-derived silver products; CM-SSM is EXTERNAL_REFERENCE_ONLY (Zenodo/NESDC license conflict); the local CMSA copy is a purpose-registered Taizhou demo subset; GEODATA is read-only strata use. Cross-source Jaccard on common domains is 0.126–0.287 for same-year pairs (Phase II/III harmonization protocol).
2. **Label disagreement structure** (C1): same-res ratio 1.19 vs cross-res 1.39; GEODATA 2020 under-measures by ~20.5% at 2020 vs the 0.9 m CM-SSM reference; mixing 30 m and ≤10 m positives into one binary target without tier weights is prohibited by C2 design.
3. **Area semantics**: `positive_area_km2` covers the full export grid (larger than the rotated cell); `positive_area_km2_in_cell` is pixel-centre-in-cell attributed. Regional headline sums use the registry headline semantics (full-window); maps use the cell-attributed metric. Both are reported side by side.
4. **Coverage gaps**: no Liaoning (辽宁) or Hainan (海南) cells exist in any landed cohort; 鸭绿江口 and 辽河口 estuary groups therefore have zero cells. The atlas shows landed coverage only — it is NOT a national Spartina distribution product.
5. **Estuary boxes are approximations** for grouping only (documented lon/lat ranges, first-match priority); they do not reproduce authoritative estuary boundaries.
6. **Raster overlays** plot UTM cell-local crops in geographic coordinates (sub-pixel rotation ignored); the overlay threshold is 'any mapped occupancy fraction > 0', i.e. the mapped positive envelope of the 0.9 m CM-SSM product (positive-only product, no verified-negative envelope).
7. **Management figures** are approval/self-eval REPORTED numbers from government documents (G1-VERIFIED citations in `MANAGEMENT_INTERNATIONAL_REGISTRY.md`), not remotely sensed treated footprints.

## 8. Reproduce

```bash
cd /data/yingda/Spartina-Earth
PYTHONPATH=src /data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11 \
  scripts/atlas/build_china_coastal_atlas.py
```

CPU-only; no GPU; no GEE; no new acquisitions. Natural Earth 50 m basemap from the existing project cache `work/atlas/naturalearth` (public domain). Full input/output checksums: `F_ATLAS_BUILD_LOG.json`.
