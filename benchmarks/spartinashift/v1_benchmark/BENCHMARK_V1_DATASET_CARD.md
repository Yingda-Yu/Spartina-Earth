# BENCHMARK_V1_DATASET_CARD

Version: 1.0 (2026-11-28). Frozen dataset for SpartinaShift Benchmark V1
under EFFECTIVE v0.2.2 + LABEL_USAGE_POLICY_V1. All numbers below are
computed by `freeze_v1_dataset.py` from REAL landed bytes on 2026-11-28
(read 757 products + 29 label-support cells, 0 read errors); none are
copied from historical documents.

## 1. Identity

| Field | Value |
|---|---|
| dataset version | BENCHMARK_V1_2026-11-28 |
| split_id | SPLIT_V1_SEED42_DEV29_REV1 (checksum 3f0f51a98f510f02…) |
| protocol | v0.2.2 EFFECTIVE (activation record: V022_PROTOCOL_ACTIVATION_RECORD.md) |
| label policy | LABEL_USAGE_POLICY_V1 (result classes enforced) |
| analysis grid | native 30 m covering grid per cell (S2/S1 10 m aggregated DOWN; 30 m never upsampled) |
| result_class | SILVER-SUPERVISED (Class 1); Class 3 (GOLD) = 0 → BLOCKED |

## 2. Products (real reads)

| Family | total | valid | zero-valid (honest rejection) |
|---|---|---|---|
| landsat8 2015 | 108 (73 panel + 35 repair) | 106 | 2 |
| landsat8 2020 | 57 | 57 | 0 |
| landsat7 2015 | 13 | 13 | 0 |
| landsat7 2020 | 20 | 20 | 0 |
| sentinel2 2020/2021 | 144 / 136 | all | 0 |
| sentinel1 2020/2021 | 144 / 135 | all | 0 |
| **total** | **757** | **755** | **2** |

- Zero-valid honest rejections (exact, reclassification set of v0.2.2):
  `V02_R00355-C00151_L8_2015_L`, `V021_R00372-C00139_L8_2015_E` — excluded
  from ALL denominators.
- Read errors: 0. Valid pixels by sensor: L8 18.9M, L7 2.7M, S2 320.3M,
  S1 356.3M (native grids).
- Observations per cell (dev cells, all families): 1–18; S2 gives 3–6
  obs per cell-year (E/L/M tertiles are distinct acquisition dates —
  real temporal sampling, no replication).
- S1+S2 co-located cell-years (paired modality data): 106.

## 3. Roles (SPLIT_V1_SEED42_DEV29_REV1)

| Role | Cells | Valid products |
|---|---|---|
| train | 24 (6 core + 18 former-holdout dev cells) | 317 |
| validation | 2 | 24 |
| test | 3 | 41 |
| reserve (SEALED) | 24 | 373 (bytes present; labels NEVER read) |

REV1 rationale (pre-training, metadata-only): in the original design the
6-cell core train pool contained **zero** label-positive cells (CMSA/
GEODATA positives in the 29 dev cells concentrate in Zhejiang/Fujian/
Jiangsu/Shandong); Track A was untrainable as designed. REV1 merges the
18 holdout dev cells into the train pool and converts Track C to
leave-one-region-out (per-province retrain + evaluate). Validation (2)
and test (3) cells unchanged and spatially disjoint. No label statistics
or model outcomes were consulted when defining roles.

Leakage audit A1/A2/A3/A5: PASS (250 m buffer, 29 units; exit 0).
A4 (label-polygon crossing): label supports are cell-local rasters derived
from cell-clipped sources → crossing impossible by construction.
A6/A7: test cells touched once per frozen protocol; honest rejections
excluded from all denominators (enforced in freeze + loaders).

## 4. Label coverage (dev cells, real pixel counts)

| Source | cells present | eval px | positive px | positive cells |
|---|---|---|---|---|
| CMSA_2020 | 29 | 4,150,796 | 9,595 | 11 |
| CMSA_2021 | 29 | 4,153,031 | 8,516 | 11 |
| GEODATA_2015 | 29 | 3,329,158 | 10,187 | 10 |
| GEODATA_2020 | 29 | 3,323,849 | 9,061 | 11 |

Binary semantics replicated EXACTLY from frozen
`src/spartina/benchmark/silver/data.py::target_masks` (y=fraction≥0.90;
GEODATA background = occ_class 3; CMSA/CM-SSM whitelisted years:
finite fraction≤0 = SOURCE_BACKGROUND_WEAK). CM-SSM_2020 is
EXTERNAL_REFERENCE_ONLY (license conflict) → Class 2 agreement analyses
only, never training (LABEL_USAGE_POLICY_V1 §5 gate).

## 5. Sanity evidence (recorded, not hidden)

- In-cell spectral separability is real: e.g. R00406-C00143 S2 2020-E
  NDVI pos 0.609 vs neg 0.437; RF in-cell IoU 0.9996.
- Cross-cell transfer at 0.2-0.3% positive rate is the hard problem:
  single-cell-trained RF transfers at IoU ≈ 0.01; per-observation IQR
  normalization did NOT improve cross-cell transfer (tested empirically,
  worse: all-negative). Feature importances concentrate on raw bands
  (B2+B3+B4 = 0.645) — the documented Failure-Case-1 mechanism
  (Sensor/radiometric shift). These checks are recorded in
  FAILURE_CASE_REGISTRY.csv and drive the gap analysis.
- Geometric alignment verified: label and EO share the cell covering
  grid; label supports built by the frozen PILOT_LABEL_ADAPTER_V1
  machinery on the same densified UTM bounds as the exporter.

## 6. Checksums

- BENCHMARK_V1_SUPPORT_MATRIX.csv sha256: see BENCHMARK_V1_DATASET_CHECKSUM.json
- BENCHMARK_V1_LABEL_COVERAGE.csv sha256: same file
- BENCHMARK_V1_SPLIT_MANIFEST.json sha256: 3f0f51a98f510f02… (full value
  in checksum JSON)
- Label supports: per-file sha256 in BENCHMARK_V1_LABEL_COVERAGE.csv and
  datasets/manifests/benchmark_v1_label_supports_v1.json
- Reserve: 24 cells listed in BENCHMARK_V1_RESERVE_CELLS.txt; sealed.

## 7. Addendum (2026-11-29, execution phase): Landsat L8 7-band → frozen 6-band schema

Frozen exporter revision "pilot19" states "L5/L7 six SR bands"; landed
**L8 SR products contain 7 bands** (SR_B1..SR_B7 incl. SR_B6/SWIR1). The
frozen analysis schema for the landsat family is the 6-band tuple
(SR_B1,B2,B3,B4,B5,B7). Loader behaviour (dataset.py::read_eo_on_grid):
for L8 7-band sources the SR_B6 band is DROPPED at read time, so L7 and
L8 present IDENTICAL 6-band features to every model. Consequences,
applied identically to train/val/test (no leakage channel):

- NDMI and MNDWI are NOT computed for the landsat family (they require
  SWIR1); NDVI/NDWI/EVI/WET unchanged. S2 unaffected.
- Track D cross-sensor runs use the further-restricted common schema
  (blue/green/red/nir + NDVI/NDWI/EVI) — identical names across sensors.
- This is an implementation alignment with the frozen schema (the L8
  7th band was undefined by it), not a schema change; recorded here to
  keep the freeze auditable.
