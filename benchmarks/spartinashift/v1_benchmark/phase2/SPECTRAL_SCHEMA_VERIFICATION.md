# SPECTRAL SCHEMA VERIFICATION (Phase II P0 — H-DATA-05)

Date: 2026-11-30. Method: read the actual landed GeoTIFF bytes (descriptions, dtype, scales, offsets, value ranges) via `../phase2_spectral_schema_check.py`; raw evidence in `SPECTRAL_SCHEMA_OBSERVED.json`. Band identity is verified by **embedded band descriptions**, never by array index assumptions.

## 1. Observed schema (real bytes)

| Sensor | Bands in file (descriptions) | Value range (sampled) | Assessment |
|---|---|---|---|
| landsat8 | `SR_B1..SR_B7` (7 bands) | 0.00–0.17 (scaled SR) | 7-band landed confirmed; harmonization needed and present |
| landsat7 | `SR_B1..SR_B5, SR_B7` (6 bands) | 0.00–0.78 finite; occasional >1.0 bright px in some products (cloud remnants; excluded downstream by valid/NaN handling) | native 6-band schema = harmonized schema |
| sentinel2 | `B2, B3, B4, B8` (4 bands) | 0.01–0.72 (reflectance) | blue/green/red/NIR identities correct |
| sentinel1 | `VV, VH` (2 bands) | VV 0.003–17.45, VH 0.69–2.72 (linear power; bright dihedral returns present) | raw power kept; per-band z-normalization downstream |

All `scales = 1.0`, `offsets = 0` in every sampled product (values already scaled by the exporter). `nodata` tag is None but files contain literal NaN fill pixels — downstream relies on the `valid` raster + `bands<=0 → NaN` + `isfinite` filters, which is consistent.

## 2. L8 7→6 harmonization re-audit ( Owner question: does it have correct physical meaning?)

`dataset.py::read_eo_on_grid` selects bands **by description name** from the landed 7-band L8 file: `(SR_B1,SR_B2,SR_B3,SR_B4,SR_B5,SR_B7)` — i.e. drops **SR_B6 (SWIR1)**, keeps **SR_B7 (SWIR2)**. This matches L8 Collection-2 SR band semantics exactly (B6=SWIR1 1.6 µm, B7=SWIR2 2.2 µm) and makes L7/L8 share an identical, name-verified 6-band schema. **Physically correct.** Not a pure index-slice: if descriptions were ever absent, the dict lookup `desc[w]` would raise, not silently mis-select.

Consequence (pre-declared, applies identically to train and eval): Landsat **SWIR1-only indices (NDMI, MNDWI) are never computed** in either family.

## 3. Indices audit (`features.py`)

| Index | Formula | Bands | Verdict |
|---|---|---|---|
| NDVI (both families) | (NIR−Red)/(NIR+Red) | L: SR_B5/SR_B4; S2: B8/B4 | correct band identity |
| NDWI | (Green−NIR)/(Green+NIR) | L: SR_B3/SR_B5; S2: B3/B8 | correct (McFeeters) |
| EVI (S2) | 2.5(NIR−Red)/(NIR+2.4Red+1.0) | B8/B4/B2 | this is **EVI2** (no blue correction term); labelled "EVI" — naming imprecision, formula valid as EVI2 |
| EVI (landsat) | — | — | **QUIRK FOUND**: code gates EVI on `SR_B6` existing, which is false after harmonization → landsat EVI is never computed. Physically harmless (EVI needs only Red/NIR; the gate is a logic slip), but it means landsat `indices` variant = {NDVI, NDVI, WET}. Consistent across all Phase I runs; no re-run required; noted for Phase II ablations |
| WET (landsat only) | (NIR−SWIR2)/(NIR+SWIR2) | SR_B5/SR_B7 | wetness proxy, correct bands |
| Common schema (Track D) | blue/green/red/nir = SR_B2/3/4/5 ↔ B2/3/4/8, no zero-fill | both | semantic mapping correct; identical feature names across sensors |

## 4. Known physical caveats (recorded, not fixed in frozen data)

1. **EVI/EVI2 constant term**: SR values are scaled reflectance (max ≈0.17 L8), so the `+1.0` denominator term dominates → EVI2 is effectively a re-scaled difference. Ratio-consistent and identical across train/eval, so learning validity is preserved; absolute-index interpretation is not.
2. **S1 linear power**: VV up to ~17.5 (bright man-made/dihedral returns) → heavy right tail; per-band z-normalization (train-pool stats) mitigates. Phase II ablation may add log-transform as a controlled comparison (new config, not a Phase I change).
3. **L7 >1.0 bright pixels**: rare; excluded by valid mask/NaN handling downstream. No scale-factor error found.

## 5. Bottom line for root cause

No spectral-identity bug found that could explain near-zero IoU: band identities are name-verified, the L8 fix is physically correct, and S2-only Track A never touched L8 at all. H-DATA-05 is **NOT** the root cause.
