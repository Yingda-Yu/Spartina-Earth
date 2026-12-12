# SPARTINASET REGISTRY SCHEMA (v1)

Date: 2026-11-30. Builder: `scripts/data/spartinaset/build_spartinaset_registry.py` (run provenance: git SHA at build time recorded in commit history; registry sha256 in `SPARTINASET_REGISTRY_CHECKSUM.json`).
Registry CRS: EPSG:4326 (geometry = center-derived 10 km bbox approximation; exact 53-panel-cell geometry in `BENCHMARK_V1_CELL_GEOMETRY.geojson`; per-cell analysis CRS = frozen UTM zone from the coastal-pool manifest).
Scope: all 3,319 spatial units of the frozen `china_coastal_cells_v1_1_core_frozen` pool. The sealed 24-cell Reserve is represented by **cell-id membership and center geometry only** — its labels were never read.

## Fields (mandated 21)

| # | Field | Definition |
|---|---|---|
| 1 | `spatial_id` | frozen cell id (CNA10K grid) |
| 2 | `geometry_wkt_epsg4326` | 10 km bbox polygon WKT around the frozen cell center |
| 3 | `crs` | registry CRS + per-cell analysis UTM zone |
| 4 | `province` | panel CSV value if present, else Natural Earth 10m admin-1 (within-match, nearest-neighbor fallback ≤0.5°) |
| 5 | `coastal_ecological_region` | Bohai_Sea / Yellow_Sea / East_China_Sea / South_China_Sea from province |
| 6 | `reference_label_source` | landed label sources for panel cells (`\|`-joined); NONE otherwise |
| 7 | `reference_year` | per named source |
| 8 | `label_tier` | SILVER (landed supports) / RESERVED_SEALED / CANDIDATE / NONE |
| 9 | `label_license` | per-source details in LABEL_SOURCE_REGISTRY (Phase III label science) |
| 10 | `positive_area_km2` | max over landed sources (panel cells; CM-SSM-magnitude from panel CSV) |
| 11 | `positive_fraction` | (empty in v1; filled per-cell during Stage A candidate support computation) |
| 12 | `negative_evidence` | "source-background-defined" where landed supports exist; SEALED_NOT_READ for Reserve |
| 13 | `unknown_area_km2` | Σ unknown px × 900 m² (panel cells) |
| 14 | `source_disagreement` | per-pair disagreement from Phase II rows; NOT_COMPUTED / NO_LABEL |
| 15 | `available_sensors` | panel: S2/S1/L8 autumn-full tertiary flags; else UNKNOWN |
| 16 | `available_acquisition_dates` | "2020+2021 autumn tertiaries E/L/M" where known |
| 17 | `qa_status` | PASS_GRID_ALIGNED / QA_INCOMPLETE / LABELS_NOT_LANDED |
| 18 | `development_eligibility` | YES (P1/P2) / NO_SEALED / NO_PREVIOUSLY_EVALUATED / PENDING_ACQUISITION_QA |
| 19 | `evaluation_eligibility` | YES_DEV_VAL / NO_TRAIN_ONLY / EXPLORATORY_ONLY / INDEPENDENT_CONFIRMATORY_ONLY / GOLD_ADJUDICATION_REQUIRED / PENDING_ACQUISITION_QA |
| 20 | `spatial_isolation_status` | min center distance (km) to any cell of a different restricted pool |
| 21 | `file_checksum` | sha256 of the canonical JSON of fields 1-20 for that row |

## Pools (six, mutually exclusive — leakage audit PASS)

| Pool | Cells | Definition |
|---|---|---|
| P1_DEV_TRAINING | 24 | `BENCHMARK_V1_SPLIT_MANIFEST.json` cells.train |
| P2_DEV_VALIDATION | 2 | cells.validation (dev-only tuning; 0.190-selection cohort) |
| P3_PREVIOUSLY_EVALUATED_TEST | 3 | cells.test — quarantined as PREVIOUSLY_EVALUATED_TEST, exploratory only |
| P4_SEALED_RESERVE | 24 | `BENCHMARK_V1_RESERVE_CELLS.txt` — membership + geometry ONLY, never read |
| P5_GOLD_CANDIDATES | 30 | `GOLD_NEW_CANDIDATE_REGISTRY.csv` (≥4.9 km from any panel footprint, labels not consulted) |
| P6_UNLABELED_PRETRAIN_POOL | 2,933 | remaining production-eligible cells (unlabeled EO pretraining) |
| (P0_NOT_ELIGIBLE) | 303 | production_eligible=false; retained in registry for completeness |

Leakage audit (`SPARTINASET_LEAKAGE_AUDIT.json`): pairwise pool disjointness TRUE; min center distances between every restricted-pool pair recorded (smallest inter-pool distances ≈ 10-15 km for adjacent-pool neighbors, consistent with the 250 m buffer audit already passed for the dev freeze).

## Non-goals / guardrails

- The registry never opens Reserve labels; Reserve rows carry `label_tier=RESERVED_SEALED`, `negative_evidence=SEALED_NOT_READ`.
- Positive areas for P6 cells are intentionally empty until Stage A candidate discovery computes reference support from licensed products (GEODATA-2015 raster, CMSA/CM-SSM vectors) — those computations are acquisition planning, not labels.
- License gates live in `docs/data/LABEL_USAGE_POLICY_V1.md` and `china_spartina_label_products_v0.csv`; this registry references them rather than duplicating legal decisions.

## V2 addendum (2026-12-03) — pilot-83 registry extension

Builder: `scripts/data/spartinaset/build_spartinaset_registry_v2.py`. Registry v1 (`SPARTINASET_REGISTRY.csv`, sha256 `f49de5a6…`) is **immutable**; V2 files are `SPARTINASET_REGISTRY_V2.csv` (sha256 in `SPARTINASET_REGISTRY_CHECKSUM_V2.json`), `SPARTINASET_POOL_MANIFEST_V2.json`, `SPARTINASET_LEAKAGE_AUDIT_V2.json`. Same 21 mandated fields; the 83 landed pilot rows are updated, all other rows byte-identical to v1 (asserted by the builder).

### Pool change

| Pool | Cells | Change |
|---|---|---|
| P6_UNLABELED_PRETRAIN_POOL | 2,850 | −83 (pilot cells promoted out) |
| **P7_PILOT83_LANDED** | 83 | NEW — pilot units with landed S2/S1 2020-autumn EO (414 products, QA PASS) + frozen label supports |

Leakage audit V2: pairwise pool disjointness TRUE (7 restricted/eligible pools); min P7 inter-pool center distances 9.84–10.11 km, consistent with the ≥9.8 km pilot isolation gate.

### Pilot-row field semantics (differences from v1)

- `reference_label_source`: 10 landed reference products (`CM-SSM_2020|CMSA_2017…2021|GEODATA_1990/2000/2015/2020`); 11 support rows per cell in `spartinaset_pilot83_label_supports_v1.csv` (CM-SSM 2020 at both 10 m and 30 m).
- `label_tier`: SILVER. `negative_evidence`: source-background-defined. `label_license`: SEE_LABEL_SOURCE_REGISTRY.
- `positive_area_km2`: max over sources of in-cell positive area; `positive_fraction` = that max / 100 km².
- `unknown_area_km2`: max over landed 30 m sources of n_unknown × 900 m² (source-window basis, conservative upper bound; the 10 m CM-SSM row excluded to avoid mixing pixel sizes).
- `source_disagreement`: NOT_COMPUTED (honest — no pairwise disagreement computed for pilot cells).
- `crs`: analysis UTM from the frozen supports (zones 49/50/51).
- `available_sensors`: S2|S1; `available_acquisition_dates`: 2020 autumn tertiaries E/L/M; `qa_status`: PASS_GRID_ALIGNED (all supports grid-aligned to the Phase D EO export grid).
- `development_eligibility`: YES; `evaluation_eligibility`: YES_DEV_VAL — pilot cells are dev units for the pre-registered fixed-holdout scaling design (internal 20% positive-cell holdout); they are NOT independent confirmatory evaluation cells.
- `spatial_isolation_status`: `km_to_nearest_train/val/test` and `km_to_reserve_geometry_only` from the acquisition-manifest shortlist (per-cell, geometry-only for Reserve).

Reserve guardrails unchanged: P4 rows untouched (`RESERVED_SEALED`, `SEALED_NOT_READ`); no Reserve label ever read.
