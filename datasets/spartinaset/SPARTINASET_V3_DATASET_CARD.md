# SPARTINASET V3 DATASET CARD — Stage D Registry (A4)

**Registry:** `datasets/spartinaset/SPARTINASET_REGISTRY_V3.json`
(document checksum `e351270e8ee8a372…`, self-checksumming via
`A.document_checksum`; per-unit CSV convenience:
`SPARTINASET_REGISTRY_V3.csv`).
**Builder:** `scripts/data/spartinaset/build_spartinaset_registry_v3.py`
(all numbers recomputed from frozen artifacts at build time; frozen
document checksums asserted, never trusted from prose).
**Status:** A4 FROZEN 2026-12-07 — after A3 FINAL `QA_PASS` (2026-12-07).

---

## 1. Scope and namespace (read this first)

SpartinaSet V3 registers the **Stage D acquisition batch** (Phase V workstream
A): 183 frozen 10 km × 10 km coastal grid cells with their 2020-autumn
Sentinel-2 + Sentinel-1 EO products, acquisition QA lineage, ecological-site
grouping, and dev/eval eligibility. Registry V1/V2 (3,319 national candidate
rows) and the **pilot83 baseline** (83 cells, 414 products, QA PASS) remain
separate frozen instruments — V3 adds the Stage D batch and does not merge
them.

**Namespace honesty (non-negotiable):**

- This is a **positive-enriched acquisition batch** (units scouted by CM-SSM
  2020 positive support), **NOT a representative population benchmark**.
  Prevalence, class balance, and region mix in this batch must never be
  quoted as coastal population statistics.
- **Label sources are remote-sensing derived products with documented,
  structured disagreement** (C1 decomposition, §5), **not ground truth**.
  No field-verified GOLD labels exist for these units.
- **Cells ≠ sites**: the 183 registered grid cells form **60
  ecological-site clusters** (2 km union-find). Every cell count is paired
  with a cluster count; neither is interchangeable.

## 2. Unit funnel (the three 172 / 157 / 26 numbers answer different questions)

| # | Stage | Units | Δ | Reason |
|---|---|---|---|---|
| 1 | original_candidates | **185** | +185 | Owner-approved Phase IV V3 shortlist (~957 products central estimate) |
| 2 | frozen_after_a1 | **183** | −2 | A1 isolation gate removed 2 grid tiles touching the sealed P4 Reserve footprint (R00223-C00048, R00223-C00050; recorded in manifest `a1_eligibility_verification.removed_cells`) |
| 3 | submitted_units | **172** | −11 | 11 cells produced **zero eligible S2 slots** in all three 2020 autumn tertiles after the live actual-observed-mask gate (≥ 0.95) and scene census — honest gate outcomes, thresholds never widened |
| 4 | landed_units | **172** | 0 | 813/813 submitted products landed, sha256+size verified |
| 5 | qa_accepted_units | **172** | 0 | **Computed** from `STAGE_D_FINAL_QA_REPORT.json` (FINAL): every landed product passed state=LANDED + actual-mask gate + QA blocks + sha256/raster re-verification + provenance; verdict `QA_PASS` |
| 6 | train_eligible_units | **157** | — | dev_train 130 + dev_val 27 **by manifest role on the 183 frozen units** (includes 10 zero-EO dev cells); usable for training AND model/threshold selection |
| 7 | confirmation_eval_units | **26** | — | stage_d_eval role — **FROZEN at A4 as the confirmation cohort** |

**Never conflate.** Stages 1–5 are a nested acquisition lineage of the same
unit set (185 → 183 → 172 → 172 → 172). Stages 6–7 are a **role partition of
the 183 frozen units** (157 + 26 = 183), not funnel stages: 157 + 26 ≠ 172
by design, because 11 frozen units (10 dev_train + 1 stage_d_eval) were
submitted with zero products. Role counts: submitted 120/27/25, landed
120/27/25, zero-EO 10/0/1 (dev_train/dev_val/stage_d_eval).

The 11 zero-eligible cells (per-tertile live-gate evidence:
`benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_UNIT_RECONCILIATION.md`)
keep their manifest rows, roles, and scouting positives; they are flagged
`no_2020_eo_landed` in the registry.

**Products:** 813 landed = sentinel2 410 + sentinel1 403;
11,220,416,296 bytes (**10.45 GB**); min `actual_observed_fraction` per
product **0.9675** (gate 0.95, zero products below gate). Per-cell landed
counts equal frozen expectations exactly (S2 `V02_ELIGIBLE` slots, S1
`PAIRED_PRIMARY_LTE7D` pairings) for all 172 cells. Per-unit product IDs,
bytes, and fractions are embedded in `units[]`.

## 3. Coverage matrices

### 3.1 Spatial support (coastal segment)

| Coastal segment | Units (cells) | Ecological-site clusters |
|---|---|---|
| EAST_CHINA_SEA | 80 | 22 |
| YELLOW_SEA | 63 | 15 |
| BOHAI_YELLOW_SEA | 23 | 12 |
| SOUTH_CHINA_SEA | 17 | 11 |
| **Total** | **183** | **60** |

By province (cells / clusters): Fujian 40/13, Jiangsu 40/11, Zhejiang 40/9,
Shanghai 23/4, Shandong 21/10, Guangdong 14/9, Guangxi 3/2, Tianjin 1/1,
Hebei 1/1. Cluster size distribution: 1×22, 2×14, 3×8, 4×3, 5×4, 6×5, 8×1,
13×3 — **63 small clusters (size ≤ 3) vs 183 cells** shows how far cell
counts overstate site independence.

### 3.2 Sensor coverage (2020 autumn, landed products)

| Role | Units | S2+S1 | S2 only | S1 only | no 2020 EO |
|---|---|---|---|---|---|
| dev_train | 130 | 119 | 1 | 0 | 10 |
| dev_val | 27 | 27 | 0 | 0 | 0 |
| stage_d_eval | 26 | 24 | 1 | 0 | 1 |

S2 = harmonized sr + qapixel + valid tiles per eligible tertile (E/M/L);
S1 = VV/VH GRD paired ≤ 7 days to the S2 event (33 same-day; max gap 7;
thresholds never widened). Tertile distribution of landed products:
LATE 316 / MID 292 / EARLY 205.

### 3.3 Year coverage

Single-year batch by design: **acquisition year 2020, autumn doy 260–320**
(pilot83 conventions, unchanged). Multi-year observation of management
events is the separately planned G2 extension (§6) — planned, not acquired.

### 3.4 Label-source coverage

- **Stage D units: per-unit multi-source raster label supports are
  `NOT_YET_DERIVED` at A4.** Per-unit recorded positives are the A1
  **scouting supports** (`pos_km2_cmssm2020`, `pos_km2_shortlist`; totals
  236.99 km²; all 183 units have positive scouting support) —
  **EXTERNAL_REFERENCE_ONLY, never a training or evaluation label**.
- **pilot83 reference panel** (per-source raster supports exist ONLY for the
  83 pilot cells; referenced for semantics and magnitude, not merged):

| Source (support) | Cells | Positive area (km²) | PURE_POS px | UNKNOWN px | UNKNOWN km² |
|---|---|---|---|---|---|
| CMSA 2017 (30 m) | 83 | 250.81 | 329,283 | 11,274,545 | 10,147.09 |
| CMSA 2018 (30 m) | 83 | 255.60 | 333,382 | 11,265,870 | 10,139.28 |
| CMSA 2019 (30 m) | 83 | 263.70 | 344,270 | 11,258,099 | 10,132.29 |
| CMSA 2020 (30 m) | 83 | 273.30 | 354,628 | 11,231,491 | 10,108.34 |
| CMSA 2021 (30 m) | 83 | 278.97 | 372,132 | 11,224,927 | 10,102.43 |
| CM-SSM 2020 (10 m) | 83 | 278.38 | 3,318,991 | 100,682,868 | 10,068.29 |
| CM-SSM 2020 (30 m) | 83 | 278.38 | 327,187 | 11,160,798 | 10,044.72 |
| GEODATA 1990 (30 m) | 83 | 10.72 | 14,812 | 1,626,993 | 1,464.29 |
| GEODATA 2000 (30 m) | 83 | 94.51 | 133,809 | 963,991 | 867.59 |
| GEODATA 2015 (30 m) | 83 | 265.61 | 383,659 | 170,551 | 153.50 |
| GEODATA 2020 (30 m) | 83 | 225.21 | 328,188 | 80,449 | 72.40 |

(30 m pixel = 900 m², 10 m pixel = 100 m²; CM-SSM dual windows aggregate by
per-cell MAX at use time, never summed.)

## 4. binary_label domain semantics (positive / background / UNKNOWN)

Frozen semantics: `datasets/spartinaset/LABEL_HARMONIZATION_PROTOCOL.md`
(read on the frozen cell-local 30 m grid via `dataset.read_label_on_grid`);
pilot adapter policy classes: PURE_POSITIVE / MIXED / PURE_NEGATIVE /
UNKNOWN with fraction thresholds 0.1 / 0.9.

- **Positive**: source positive occupancy fraction ≥ 0.9 on the adapter
  support. SILVER product occupancy summaries, **not ground truth, never
  cited as accuracy**.
- **MIXED**: 0.1 < fraction < 0.9 — excluded from agreement-pair
  denominators.
- **Background**: **no source provides verified negatives.** GEODATA
  in-window background (occ==3) is a **WEAK negative only**; CMSA/CM-SSM
  finite fraction ≤ 0 define source-specific negatives; positive-only
  polygon products never assign PURE_NEGATIVE (fraction 0/NaN = UNKNOWN);
  vector backgrounds remain UNKNOWN.
- **UNKNOWN**: nodata (GEODATA raster value 255), gridcode-0 (CMSA,
  `UNKNOWN_GRIDCODE_ZERO_TODO_VERIFY` per Issue #19), not-finite values,
  outside-source-window pixels, and no-polygon pixels for positive-only
  sources — **never background**.
- **Resolution policy**: GEODATA and CMSA are never rasterized onto 10 m
  supports (no_30m_to_10m); CM-SSM supports 10 m and 30 m; CMSA 30 m per
  Issue #19.

**Disagreement is structured, not noise** (C1,
`phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json`): same-resolution pairs
median max/min ratio **1.19** (11 pairs) vs cross-resolution **1.39**
(17 pairs) — recomputed here from the artifact's own strata tags and
matching its `stratum_summary`; at matched year 2020, 30 m GEODATA
under-measures 20.5% vs 0.9 m CM-SSM (10 m CMSA only −2.7%); CMSA
within-family 2017→2021 +12.3% (361.6 → 372.2 km² totals). Design
consequence: do not naively mix 30 m and ≤ 10 m positives into one binary
target without tier weights.

## 5. Eligibility and the frozen confirmation cohort

- **dev_eligibility = 157 units** (dev_train 130 + dev_val 27): training,
  validation, model selection, threshold and hyperparameter selection,
  scaling experiments. 147 of them have landed 2020 EO; the 10 zero-EO dev
  cells retain scouting positives and label-support candidacy only.
- **eval_eligibility = 26 stage_d_eval units — FROZEN AT A4 (this freeze,
  2026-12-07) as the Stage D confirmation cohort.** NEVER used for model,
  threshold or hyperparameter selection; reserved for single-shot
  confirmation of the frozen deliverable; any reuse as a dev tuning signal
  voids the cohort. 25 with landed EO, 1 zero-EO. Cluster-disjointness from
  dev is asserted at build time: **0 of the 60 clusters mix roles**
  (36 dev clusters / 24 eval clusters).
- **Reserve statement**: the **24-cell sealed P4 Reserve remains sealed and
  untouched**. This registry lists zero Reserve cells — no Reserve cell
  contents, labels, imagery, or statistics are read, recorded, or derived.
  The only Reserve-related records are the two Stage D grid tiles REMOVED
  at A1 for touching Reserve geography, and the isolation distance
  0.0524 km (Stage D units to Reserve footprint; 0 cells touching/inside).

## 6. Stage D acquisition lineage (frozen artifacts + checksums)

| Artifact | Role | Document checksum (verified at build) |
|---|---|---|
| `datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json` | A1 frozen manifest, 183 units | `02f166d9…` |
| `work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json` | A2 frozen S2 selection, 410 `V02_ELIGIBLE` slots | `9c970c8a…` |
| `work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json` | A2 frozen S1 pairing, 403 ≤7 d pairs | `95bcafcd…` |
| `benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_FINAL_QA_REPORT.json` | A3 FINAL acceptance, 813/813, `QA_PASS` | `998f84ca…` |
| `benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_EXPORT_INDEX.json` | export index, 813 products / 11,220,416,296 B | committed |
| `work/spartinaset/stage_d/qa/stage_d_acceptance_products.csv` | per-product state / fraction / qa_gate_pass | — |
| `benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_UNIT_RECONCILIATION.md` | 183→172 units + 947→813 products reconciliation | — |

Phase V cumulative after Stage D: 1,227 products / 15.53 GB against the
2,000-product / 100 GB caps. Retry lineage (1,223 tasks, 410 multi-task
products = per-role export tasks, no product double-count) and Drive purge
reconciliation (177 files, 0 products) are recorded in the FINAL QA report.

**G2 planned extension (planned, NOT acquired):**
`datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.{json,csv}`
(checksum `36fcb13e…`, status `PREPARED_NOT_SUBMITTED`) — 5 cells × 2024/2025
autumn post-treatment observations for the two G1-verified management events
(M3 Chongming N-coast, M4 Jiuduansha NNR), ~52 products / 0.67 GB central.
None of its products exist; none of its cells or products are counted
anywhere in this registry.

## 7. License and provenance

- **EO products**: Copernicus Sentinel-2/-1 open license (per-unit
  `license_note` in the manifest).
- **Label sources**: licensed per `datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`
  (SEE_LABEL_SOURCE_REGISTRY; per-product license gates recorded there);
  CM-SSM 2020 is EXTERNAL_REFERENCE_ONLY. See `DATA_LICENSE.md` for the
  project data-license policy.
- **Traceability**: source scene → frozen selection plan/ledger → export
  task store → landed manifests → sha256 + raster re-verification →
  per-product QA blocks → this registry. Every landed file was
  sha256+size re-verified and independently rasterio-re-read (1,626/1,626
  files: CRS, affine transform, width/height vs manifest grid) at A3 FINAL.
- Bytes live outside Git (`work/spartinaset/...`, Drive purge ledger for
  transfer temporaries); Git tracks manifests, registries and reports.

## 8. Intended use and restrictions

**Allowed**: Stage D devTrain/devVal model development, scaling and
supervision research on landed 2020 EO products; single-shot confirmation
on stage_d_eval after all selection is frozen.

**Forbidden**:

1. Using stage_d_eval units (or their clusters) for model, threshold, or
   hyperparameter selection.
2. Treating SILVER remote-sensing label products as ground truth, or
   quoting their agreement as accuracy.
3. Quoting batch prevalence / region mix as coastal population statistics
   (positive-enriched sampling).
4. Opening, listing, or deriving anything from the sealed 24-cell P4
   Reserve.
5. Upsampling 30 m label products onto 10 m supports (no_30m_to_10m).
6. Unbounded international claims.

**International claims — I1 DATA_BOUND context**
(`docs/data/INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv`, track I1
species-level segmentation transfer, executability `DATA_BOUND`): no S1
segmentation labels exist internationally and the only species-attributed
S2 polygon set is single-site (ISP Castro Cove, 31 patches, hybrid
*S. alterniflora* × *foliosa*) — insufficient area/coverage diversity for
segmentation-transfer benchmarking. Species-level segmentation-transfer
claims are FORBIDDEN until the evidence grade changes.

## 9. Verification block (summary)

All numbers in this card were recomputed by the builder from the frozen
artifacts; the frozen document checksums above were asserted at build time;
the registry self-verifies its own `document_checksum` after writing
(`e351270e8ee8a372…`). Known honest gaps recorded in the registry:

- Stage D per-unit multi-source raster label supports: `NOT_YET_DERIVED`
  (scouting positives only).
- 11 zero-eligible cells have no 2020 EO products (flagged
  `no_2020_eo_landed`).
- G2 management observations: `PREPARED_NOT_SUBMITTED`.
