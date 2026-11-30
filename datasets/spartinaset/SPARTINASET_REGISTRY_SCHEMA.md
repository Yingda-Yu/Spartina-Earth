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
