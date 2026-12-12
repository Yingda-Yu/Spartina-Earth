# Temporal Provenance Recovery Report — Phase VIII P1

Date: 2026-12-10  
Scope: local, read-only recovery of acquisition dates for the SpartinaShift /
SpartinaSet EO products used by V7/V8 temporal-modality analyses.  
Runner: `scripts/benchmarks/spartinashift/recover_temporal_provenance.py`  
Machine summary: `TEMPORAL_PROVENANCE_RECOVERY_SUMMARY.json`  
Extension: `TEMPORAL_PROVENANCE_EXTENSION_V1.csv` (all 2,055 product rows,
committed; 994,099 bytes, below the 1 MiB hook limit).

**No network/GEE access, no new acquisition, no download, no raster read, and no
label-raster read was performed.** Existing registries, indices, manifests and
the frozen queue were not modified. The 26 `stage_d_eval` units were touched at
metadata/list level only; their labels and pixels were not read.

---

## 1. Verdict: schema-missing, not acquisition-date-absent

The statement **“0/414 entries contain acquisition-date fields” is true only
for the flattened export index**, not for the underlying local export evidence.

- `work/spartinaset/pilot/export/pilot83_export_index.json` has exactly **414**
  product entries. Every entry exposes only:
  `cell_id, manifest, n_bytes, product_id, qa_gate_pass, sensor, tertile, year`.
  Thus **0/414** have a date/doy/month field **in that index schema**.
- The frozen training queue
  `work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json` copies the same
  reduced product schema (`product_id, sensor, year, tertile, n_bytes,
  qa_gate_pass`), so the date is also absent there.
- **However, all 414/414 linked pilot export manifests contain a sensing time**:
  - S1: `processing_config.properties.system:time_start` (207/207);
  - S2: `processing_config.scene_time_start_epoch_ms` (207/207), together with
    `contributing_source_product_ids`;
  - every manifest also has `acquisition_utc_planned`, `day_of_year`,
    `source_scene_ids`, `observation_event_id`, and export-task timestamps.

Across all six local export indices examined, **2,055/2,055 products** have a
catalog `system:time_start`-family epoch and are classified **ACTUAL** at
`timestamp_ms` field resolution. No row needs to fall back to
`SCENE_ID_DERIVED`, `NOMINAL_YEAR`, `EXPORT_TIME_ONLY`, or `UNKNOWN`.

This report supersedes **only the data-availability interpretation** in the
Phase VIII temporal report / runner comments: acquisition dates are recoverable
and the “no observation sequence” wording was too strong for the existing 1–3
seasonal slots. It does **not** alter any executed experimental result or the
earlier DATA_BOUND verdict for dense/multi-year temporal sequences. Prior
reports were left unchanged.

---

## 2. Evidence classes used

| Class | Meaning in this extension | Use here |
|---|---|---|
| **ACTUAL** | Sensing/acquisition epoch retained by GEE export provenance: `system:time_start` or `scene_time_start_epoch_ms` | All 2,055 rows |
| **SCENE_ID_DERIVED** | Datetime parsed from a Sentinel/Landsat source scene or product ID; strong but ID-derived evidence | Cross-check only; no fallback needed |
| **NOMINAL_YEAR** | `year=2020`, tertile slot, planned DOY/window; cohort label rather than observed sensing time | Retained separately as `year`, `tertile`, `planned_acquisition_utc` |
| **EXPORT_TIME_ONLY** | GEE task creation/start/update time (2026 processing), or file mtime | **Never** used as sensing time |
| **UNKNOWN** | No defensible local sensing time | 0 rows |

Additional semantics:

- `sensing_datetime_utc` is UTC ISO-8601 derived from the catalog epoch.
  `date_precision=timestamp_ms` describes the stored field resolution, not
  geolocation or absolute clock accuracy.
- `sensing_date` and `doy_actual` are derived from that UTC sensing timestamp.
- `planned_acquisition_utc` is the acquisition-plan/event time, retained
  separately. It is not substituted when the catalog epoch exists.
- S2 same-datatake multi-tile mosaics can have several epoch values. The
  representative time is the earliest catalog epoch; `n_source_scenes` and all
  source product IDs are retained. Every contributing epoch within a product
  falls on the same UTC calendar date.
- Directory mtimes, export-task times and processing timestamps were checked
  only to exclude them from sensing-time fields.

---

## 3. Exact registries and sources searched

Full SHA-256 values are recorded per CSV row and in the summary JSON.

| Frozen registry/index (repo-relative) | Entries | Index schema date fields | Manifest coverage | Registry SHA-256 |
|---|---:|---|---|---|
| `work/spartinaset/pilot/export/pilot83_export_index.json` | **414** | none beyond `year` | 414/414 | `6299a80624d0ead15160220f1ed386ee5edef5c4a60ce5eab24151e601288e73` |
| `work/spartinaset/stage_d/export/stage_d_export_index.json` | 813 | none beyond `year` | 813/813 | `c03ce2ca5a360b0249e5662395b81ad80d7a81dc181cdb9f9afac518fe39f5d1` |
| `work/issue21/export/v02_export_index.json` | 722 | none beyond `year` | 722/722 | `89944059e92c098697be06b252c850f120c7cc46d6a4901a4641fd1285affd14` |
| `work/issue21/export_repair/v021_export_index.json` | 35 | none beyond `year` | 35/35 | `95444e4ec094567a8882e0e2c545b1c8b9cb484dcc938e90cd3040e95a64f25f` |
| `work/spartinaset/g2/export/g2_export_index.json` | 20 | none beyond `year` | 20/20 | `aa569a3d51f846b8e467696c7ff68be0e2fd59549f702eed1e9f8741584ec8d6` |
| `work/spartinaset/intl_h/export/intl_h_export_index.json` | 51 | none beyond `year` | 51/51 | `b329096bf2efa7340ceda0a8aac6e3023910c6e9ea726b0d934e6ccb2c70f123` |

Queue checked through the frozen loader:

- `work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json`
  - file-byte SHA-256 `8d84f933da692078d77c671f033f5871a4188ad6598d9cc80148f5711b681d10`;
  - canonical `document_checksum`
    `e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b`
    verified by `B.load_queue()`;
  - 227 dev units / **1,046 unique QA-passed product rows**;
  - 26 `stage_d_eval` units / 123 product rows (metadata only in this study).

Other local evidence inspected:

- all per-product JSON manifests under the six `export/manifests/` directories;
- `export/tasks/task_store.json` and per-manifest `export_tasks[]` (processing
  timestamps only);
- `work/spartinaset/pilot/plan/PILOT83_S1_PAIRING_LEDGER.json` and
  `work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json` (event UTC,
  calendar-day gap, scene IDs);
- `work/spartinaset/pilot/plan/PILOT83_S2_ACQUISITION_PLAN.json` and
  `work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json`
  (`event_utc`, DOY, source product IDs);
- acquisition manifests under `datasets/spartinaset/`;
- raw `.tif` filenames (they contain `YYYYMMDD`, consistent with the manifests;
  no sidecar JSON exists in the product directories);
- `work/experiments_phase3/b_scaling_v3/eval_items_frozen_v1.json` and
  `work/experiments_phase3/scaling_v2/holdout_freeze.json` for the exact V7
  holdout/val item scope;
- Phase VII pairing audit (Section 5 below).

No STAC item JSON for these SpartinaSet exports was found. The only STAC sample
located belongs to an unrelated external DEA dataset and was not used.

---

## 4. Recovery coverage

### 4.1 The claimed 414-entry pilot cohort

| Sensor | Entries | ACTUAL timestamp | Date precision | UTC date range |
|---|---:|---:|---|---|
| Sentinel-1 | 207 | 207 | ms epoch | 2020-09-20 … 2020-11-14 |
| Sentinel-2 | 207 | 207 | ms epoch | 2020-09-16 … 2020-11-13 |
| **Total** | **414** | **414 (100%)** | | |

Cross-checks:

- 414/414 catalog UTC dates equal the planned event UTC calendar date.
- 414/414 catalog UTC dates agree with the source scene/product ID date.
- 40 S2 products have more than one contributing epoch (34 marked
  `SAME_DATATAKE_ORDERED_MOSAIC`, 6 `NONE_SINGLE_SOURCE_SCENE` with repeated
  source records); all epochs within each product share one UTC date.

### 4.2 Frozen V7 dev queue

| Scope | Products | ACTUAL timestamp | UTC date range |
|---|---:|---:|---|
| S1, all dev queue | 520 | 520 | 2020-09-20 … 2020-11-14 |
| S2, all dev queue | 526 | 526 | 2020-09-16 … 2020-11-13 |
| **Total** | **1,046** | **1,046 (100%)** | 2020 autumn |

The six unpaired S2 slots remain dated as products; they simply have no
same-tertile S1 partner.

### 4.3 Actual V7 training/evaluation items

The V7-B fusion cohort is rebuilt with the same frozen selection and pairing
code (`B.select_units`, `P4.fusion_pairs_for_unit`, `PBF.pair_rows`). Completed
V7-B metrics show `n_train_items == n_observation_pairs` and zero skipped-empty
items for all five seeds.

| V7 scope | Pair/item count | Legs with ACTUAL timestamps |
|---|---:|---:|
| seed 42 train | 245 pairs | 490/490 |
| seed 17 train | 237 pairs | 474/474 |
| seed 2026 train | 235 pairs | 470/470 |
| seed 7 train | 234 pairs | 468/468 |
| seed 123 train | 239 pairs | 478/478 |
| **union across seeds** | **425 unique pairs / 850 unique products** | **850/850** |
| frozen 16-cell holdout fusion | **36 pairs / 16 cells** | **72/72** |
| frozen P2 positive val fusion | **3 pairs / 1 cell** | **6/6** |

The committed CSV marks `V7_TRAIN_UNION`, `V7_HOLDOUT_FUSION`,
`V7_VAL_FUSION`, and per-product `v7_train_seeds`.

### 4.4 Additional local registries (not all used by V7)

| Collection | Products dated ACTUAL |
|---|---:|
| pilot83 | 414 |
| stage_d (includes 123 protected eval-metadata rows) | 813 |
| issue21 v02 | 722 |
| issue21 v021 repair | 35 |
| g2 | 20 |
| intl_h | 51 |
| **Total unique product rows** | **2,055** |

By sensor across all local indices: S1 919, S2 938, Landsat 7 33, Landsat 8 165.
These broader collections span 2015–2025, but that does **not** create labels or
a multi-year V7 training cohort.

---

## 5. S1–S2 acquisition offsets and Phase VII audit reuse

Reused evidence:

- `benchmarks/spartinashift/v1_benchmark/phase2/PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md`,
  §4 “S1 pairing metadata”;
- `work/experiments_phase3/phase7_runs/audit_phase8/audit_static.json`
  (SHA-256 `f08b53a3eb7a3a87f7a66c27004abcaa83a6f97f1c9da022000d87dde48c1253`),
  key `pairing`;
- generator `work/experiments_phase3/phase7_runs/audit_phase8/audit_static.py`.

Phase VII dated only pairs whose two legs were pilot (`P83_`) products and
reported, for example, 101/245 dated seed-42 pairs and 29/36 holdout pairs. The
new recovery queried the SD_/V02 manifests as well, so those counts are now
lower bounds rather than missing dates. The pilot-only counts and min/max
offsets were **reproduced exactly for all five seeds** (rounded to the audit’s
0.01 d).

### 5.1 Per-seed train pools

| seed | all pairs | pairs with both dates now | Phase VII pilot-dated subset | Phase VII pilot abs. offset range (d) | full-pool abs. elapsed max (d) |
|---:|---:|---:|---:|---|---:|
| 42 | 245 | 245 | 101 | 0.29–5.69 | 6.697 |
| 17 | 237 | 237 | 109 | 0.29–6.30 | 6.305 |
| 2026 | 235 | 235 | 89 | 0.29–6.30 | 6.697 |
| 7 | 234 | 234 | 88 | 0.29–6.30 | 6.305 |
| 123 | 239 | 239 | 99 | 0.29–6.30 | 6.697 |

### 5.2 Dev queue and holdout distributions

“Elapsed days” uses the actual UTC timestamps (`t_S1 − t_S2`). “Calendar-day
gap” uses UTC dates, matching the acquisition ledgers’ declared convention.
S2 is usually near 03:00 UTC and S1 near 10:00 UTC, so a calendar gap of zero
still has a non-zero elapsed offset.

| Statistic | All 520 dev same-tertile pairs | 36 holdout pairs |
|---|---:|---:|
| both timestamps | 520 | 36 |
| signed elapsed range S1−S2 | −6.697 … +6.305 d | −5.690 … +7.297 d |
| signed median | +0.304 d | −0.693 d |
| abs elapsed min | 0.290 d | 0.290 d |
| abs elapsed median | 2.302 d | 2.295 d |
| abs elapsed p95 | 4.795 d | 5.405 d |
| abs elapsed max | 6.697 d | 7.297 d |

Absolute UTC-calendar-day gap histogram:

| gap (days) | dev pairs | holdout pairs |
|---:|---:|---:|
| 0 | 47 | 3 |
| 1 | 125 | 8 |
| 2 | 137 | 10 |
| 3 | 133 | 7 |
| 4 | 48 | 5 |
| 5 | 15 | 1 |
| 6 | 14 | 1 |
| 7 | 1 | 1 |

All pairs satisfy the frozen same-cell/year/tertile structural rule; the
acquisition ledger’s primary ≤7-calendar-day rule is visible in the histogram.

---

## 6. Actual within-year observation spacing

Using the S2 sensing time of each present pair (S1 has its own timestamp and
offset above):

| Sequence statistic | Dev queue | Holdout 16 |
|---|---:|---:|
| cells with ≥1 dated observation | 213 | 16 |
| cells with 1 / 2 / 3 observations | 41 / 37 / 135 | 3 / 6 / 7 |
| consecutive present-slot intervals | 307 | 20 |
| interval median (range), days | 20.0 (5–35) | 21.503 (5–35) |
| interval p05 / p95, days | 10.0 / 35.0 | 12.607 / 35.0 |
| multi-observation cells’ first→last span, median (range), days | 40.0 (15–55), n=172 | 30.0 (15–50), n=13 |

Dev actual S2 DOY by declared tertile (product-slot counts, not unique cells):

| tertile | n | DOY min | median | max |
|---|---:|---:|---:|---:|
| EARLY | 137 | 260 | 269 | 279 |
| MID | 184 | 283 | 286 | 299 |
| LATE | 199 | 300 | 312 | 318 |

Thus the tertile label is a coarse phenology slot, **not** the exact acquisition
date. Actual within-slot dates and between-observation intervals vary. These
are still preselected, cloud/QA-gated observations within three autumn windows
—not a dense or randomly sampled time series.

---

## 7. Feasibility verdict for the three requested experiment classes

### 7.1 Irregular observation intervals — **PARTIALLY UNBLOCKED**

**Feasible now, without new data:**

- use actual DOY and continuous `Δdays` for the existing **1–3 ordered** 2020
  autumn observations per unit;
- implement the date-conditioned FiLM / time-channel designs in
  `TEMPORAL_MODALITY_RESEARCH_PLAN.md` §2, with masking for absent slots and
  actual-interval-aware aggregation;
- distinguish EARLY→MID and MID→LATE spacing instead of treating slots as
  equally spaced;
- condition or quality-control fusion on the S1–S2 offset (hours/days).

**Remains DATA_BOUND:**

- dense irregular time series, more than three observations per unit, or
  within-season phenology trajectories;
- arbitrary-date sampling / interpolation between unobserved dates;
- multi-year or cross-decade interval learning on the V7 labels;
- any claim that dates are random or representative: acquisition was
  predeclared by tertile windows and filtered by cloud/QA/availability.

Therefore the earlier **T4 “no dates and no sequence” formulation is no longer
accurate**. If T4 means a date-conditioned encoder over the existing ≤3
observations, it is executable. If it means a genuinely irregular dense or
multi-year observation sequence, it remains DATA_BOUND and must not be faked
with synthetic timestamps.

### 7.2 Multi-observation seasonal representation — **FEASIBLE; NOW DATE-AWARE**

- The data layer already contains multiple seasonal composites: 172/227 dev
  units have ≥2 pairs and 135/227 have all three; holdout has 13/16 cells with
  ≥2 and 7/16 with three.
- T5A inference-level late fusion and T5B slot stacking were already run; this
  recovery does not change their pixels or scores.
- A new **date-aware ordered** multi-observation model is feasible using the
  extension (actual DOY, relative time, S1/S2 offsets, availability masks).
- Whether such conditioning improves accuracy is **NOT TESTED**. This report
  launches no temporal architecture study and makes no performance claim.

### 7.3 Stochastic temporal sampling — **FEASIBLE ONLY IN SLOT-SUBSET FORM**

**Feasible now:**

- randomly drop or subsample the existing 1–3 observation slots per unit;
- train with variable `T`, missing-slot masks, and actual date/gap features;
- simulate missing seasonal observations or modality/date availability using
  only observed items;
- evaluate robustness to reduced seasonal coverage and S1/S2 offset variation.

**Remains DATA_BOUND:**

- stochastic sampling from a dense pool of unobserved acquisition dates;
- synthesis of new observations at sampled times;
- sampling across years or management trajectories without corresponding
  labels/EO.

### 7.4 Cross-year / flagship temporal generalization — **DATA_BOUND**

The V7 dev/eval queue used here is year-2020 only with CMSA_2020 supervision.
Older issue21 manifests contain other years, and G2/intl_h contain later
products, but they do not supply the same labeled V7 cohort or a multi-year
training/evaluation design. The proposed 25-unit confirmation cohort also has
no landed EO. Multi-year/cross-decade temporal experiments therefore remain
DATA_BOUND unless a new, approved data+label layer is created.

---

## 8. Extension schema, checksums and reproduction

Committed CSV columns:

```text
product_id, cell_id, sensor, year, tertile, scope_flags, v7_train_seeds,
sensing_datetime_utc, sensing_date, doy_actual, date_precision,
confidence_class, source_of_date, n_source_scenes,
planned_acquisition_utc, source_product_id, source_path, source_registry,
source_registry_sha256
```

- Keying: one row per `product_id`; `cell_id` and `sensor` are included for
  composite joins. S1/S2 pair joins use the two product IDs already present in
  the frozen pair lists.
- `source_path` points to the exact per-product manifest.
- `source_registry_sha256` is the SHA-256 of the frozen index named in
  `source_registry`.
- `confidence_class` is `ACTUAL` for every emitted row. The other allowed
  classes are documented in the summary and §2 for future extensions.

Artifact sizes/hashes:

| artifact | rows | bytes | SHA-256 |
|---|---:|---:|---|
| committed full CSV | 2,055 | 994,099 | `38db4b4138b8177709a03c3727152056c70e9a3f7424f593eda1498ad2d3d378` |

The CSV contains all 414 pilot rows, all 1,046 dev-queue products, the
holdout/val legs, stage_d_eval **metadata-only** rows, and the issue21/g2/intl_h
collections. `scope_flags` identifies each use context. No full-copy pointer is
needed: the complete item-level extension is in Git. The summary JSON records
the same row count and SHA-256.

Reproduce (read-only with respect to source data):

```bash
python3 scripts/benchmarks/spartinashift/recover_temporal_provenance.py
```

The script asserts product/manifest identity, verifies the frozen queue
checksum, reconstructs V7 pools through the original code paths, reproduces the
Phase VII pilot-subset counts/offsets, and checks that all six registry hashes
are unchanged. `all_qa_checks_pass=true` in the generated summary.
