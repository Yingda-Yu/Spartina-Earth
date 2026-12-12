# PHASE IX FINAL SCIENTIFIC REPORT
## Independent ecological evidence, geographic failure analysis, temporal support and bounded V8

**Status: Phase IX workstreams reached terminal states for the currently
available evidence.** New confirmation evaluation was NOT executed (no
eligible cohort, no Owner approval). No large-scale pretraining, purchase,
Reserve access or consumed-cohort reuse. PR #22 remains OPEN/unmerged.
Baseline verified at `517009b`; final Phase IX commits are on
`reboot/spartina-earth-m2-7-repair`.

---

## 1. What Phase IX establishes

Phase IX's most important result is not a model metric. It is a **clearer
boundary between accessible data, independent ecological evidence, and
statistical confirmation**:

- Real species-related records were obtained, but **GOLD remains 0** and no
  independently usable segmentation area was acquired.
- A strict audit finds **zero eligible new spatial units** for a genuinely
  independent national confirmation cohort in the current universe.
- V8 quality-aware routing shows a repeatable **exploratory operational
  benefit** under missing/severe-partial SAR, while the 2 px registration rule
  proved counterproductive.
- Recovered dates show abundant same-year observations but **only one label
  vintage**; seasonal amplitude did not add class-separation evidence.
- Geographic failure is heterogeneous and confounded: positive-item support
  correlates strongly with LOPO results but not across all fold types, and
  label-source family is nearly collinear with region.

The Phase VIII engineering acceptance (16/16) remains valid for engineering
only. It is not ecological validation.

## 2. P0 baseline and protocol integrity

Actual baseline: HEAD `517009b`, pushed; PR #22 OPEN, `mergedAt=null`;
Phase VIII registry 67 claims; queue 31/31 terminal. Phase IX preserved all
negative results, failed attempts and historical artifacts.

F5/F7 audit:

- **F5: historically UNKNOWN.** The historical script verified product
  manifests and within-cell uniqueness but did not assert whole-cohort
  label/prediction grid equality. Loading did reproject EO/labels to the
  label-header grid, but the missing assertion cannot be retroactively
  treated as executed.
- **F7: literally triggered.** Both plumbing edits occurred after label
  access and before result persistence. They changed normalization-container
  access and bootstrap TP-suffix handling, not frozen numeric definitions;
  exposure remains **UNKNOWN_BOUNDED**. Historical results and ledger were
  not modified.
- Future protection: `confirmation_guard.py` implements all-item grid
  contracts (CRS/transform/shape/pixel checks), immutable execution-bundle
  hashes, Owner-approval-bound label locking, append-only attempt journal,
  single-process lock, crash/no-retry semantics, first-aggregation
  checkpoint and atomic result persistence. Final agent verification:
  **11/11 tests passed**; historical runner changes were comments only.
  The guard is not yet wired to a real new-cohort adapter, so future
  integration testing remains required.

## 3. Independent ecological evidence (A1–A4)

### China

- **24 source-lineage rows** in the final China registry; **81 coordinate
  rows** but only **5 original source families** after dedup. 61 coordinate
  rows are from Zhejiang/Fujian/Guangdong/Guangxi.
- Sources include GBIF/iNaturalist, population-genetic collections, soil
  sampling, a Zhanjiang UAV study and government bulletin material. Actual
  search/download manifests and SHA-256 are recorded.
- **No complete independent validation area** was obtained: Chen 2021 GPS
  points, Zhangjiang classification TIFs, CCAV sample tables, Leizhou
  survey polygons and Zhanjiang annual boundaries remain inaccessible or
  metadata-only.
- **None of the 81 coordinates is demonstrably linked to the 15 candidate
  cells within the 20 km coarse screen.** This does not prove non-overlap at
  fine geometry; it means no defensible link exists yet.
- 15/15 packages are document-precheck-ready, but **0/15 are ready for
  spatial annotation**: no field-survey geometry, species voucher layer,
  observation date/geometry chain, independent reviewers, agreement or
  adjudication. GOLD verified sites = 0.

### International

- **19 new records**: 8 primary files actually obtained/checksummed; 11
  metadata/web/abstract only. Evidence grades: S1=0, S2=4, S3=1, S4=4,
  S5=1, S6=9. Regions: US East/Gulf 5, SF Bay 3, Willapa/WA 3, Europe 1,
  Australia/NZ 4, Korea/Japan 3.
- Taxa kept separate: *S. alterniflora*, *S. anglica*, *S. foliosa*, genus-
  level and unresolved/hybrid/background records. No new S1 candidate.
- Access blockers (login/403/timeout/URL) are recorded; absence of download
  is not absence of the dataset.

**Unified registry:** 43 rows (24 China + 19 international) with heterogeneous
source schemas preserved and missing fields blank. Independence from CMSA
does not imply independence from every prior model run or redistribution
rights; those checks are row-level.

### A4 acquisition

Evidence-driven EO requests were drafted for accepted/priority evidence,
but **no new EO acquisition was submitted**. Last audited cumulative budget
was **1,298 products / 16.31 GB / 198 units** vs caps 2,000 / 100 GB / 300;
this must be re-reconciled immediately before any future submission. No
budget expansion or purchase approved.

## 4. New confirmation cohort: not feasible in the current universe

The 3-unit residual cohort was explicitly **rejected as a standalone
national confirmation**. It consists of three Guangdong singleton clusters
and is underpowered and regionally biased.

Strict reconstruction over the 2,933-cell scouting universe, excluding all
historical train/dev/test/holdout/consumed/Reserve/label-lineage uses and
2 km transitive ecological components, gives:

- historical-pure maximum **3 units / 3 clusters**, all within prior v1/v2
  proposals;
- **V8-new eligible universe = 0** after excluding those proposals and the
  v1 eligible universe;
- full registry-bridge sensitivity also 0.

Two cohort designs are documented separately:

1. **Reference-product agreement cohort** — potentially feasible only with
   new geography; measures agreement with frozen reference products, not
   species truth.
2. **Species-confirmed ecological evaluation cohort** — DATA_BOUND on GOLD-
   grade labels and independent geometry.

Power analysis from the actual confirmatory structure (25 usable units,
23 clusters, 62 items, published cluster bootstrap):

- pilot/workflow: 10–20 clusters;
- minimum absolute-agreement precision: ~70–90 evaluable clusters
  (~80–135 units);
- robust national start: **110–150 clusters**;
- regional ±0.05 allocation across four segments: roughly 220–300 clusters;
- detecting ΔIoU 0.03/0.02 at ~80% power: approximately **339/762
  clusters** under stated approximations.

These are planning ranges, not guarantees. Membership remains unread/unrun;
v1/v2 artifacts and rejection reasons are preserved.

## 5. Bounded V8 routing and native optical fallback (B1–B3)

Five seeds {42,17,2026,7,123}; reused V7B/V7A/T1/R3 checkpoints; no
retraining; 2,250 aggregate rows and all source-count identity checks pass.
Masks/ shifts are **synthetic** and labelled as such.

| condition | fusion B | optical A | dropout T1 | QA gate | QA coverage |
|---|---:|---:|---:|---:|---:|
| FULL | 0.1830 | 0.0488 | 0.1443 | 0.1830 | 1.00 |
| SAR missing | 0.0017 | 0.0488 | 0.0179 | **0.0488** | 1.00 |
| SAR partial 25% | 0.0246 | 0.0488 | 0.0429 | **0.0598** | 1.00 |
| SAR partial 50% | 0.0508 | 0.0488 | 0.0710 | **0.0768** | 1.00 |
| SAR partial 75% | 0.1050 | 0.0488 | 0.1077 | 0.1188 | 1.00 |
| SAR shift 2 px | 0.1752 | 0.0488 | 0.1356 | 0.0488 | 1.00 |
| optical block 50% | 0.1340 | 0.0268 | 0.1551 | 0.1259 | **0.50** |

Paired QA−fusion: missing **+0.0471 (5/5)**; partial25 **+0.0352 (5/5)**;
partial50 **+0.0260 (4/5)**; partial75 +0.0138 (2/5); 2 px shift **−0.1264
(0/5)**. At n=5 the exact two-sided floor is p=0.0625, so these are
directional operational findings, not confirmed superiority.

R3 native optical is a stronger fallback than V7A (**0.0844 vs 0.0488** mean
IoU) but is still scored on the 30 m-comparable weak-reference protocol; no
10 m species-boundary claim. Optical-block and abstention results are
reported jointly with coverage; abstained positives count as operational
FN and served-only conditional IoU is never presented alone.

**Decision:** keep deterministic QA + optical fallback; revise 2 px rule to
warning/review; do not add learned routing, dropout flags or native fusion
repetition. See `SPARTINAFM_V8_SCIENTIFIC_DECISION.md`.

## 6. Temporal support and phenology (C1–C3)

- **C1:** 374 S1/S2 cell-years; 2020=305, 2021=54, 2024=12, 2025=3. Among
  2020 cell-years, 256 have ≥2 S2 observations and 200 have 3. Later years
  have **no matched species-label time**. Valid observation masks still need
  raster-level verification.
- **C2:** 18 dev cells/198 records. NDVI AUC E/M/L = 0.747/0.750/0.791; EVI
  L=0.782; NDWI is reverse-directed. NDVI amplitude AUC = **0.400**, and
  amplitude beats the best single date in only **4/18** cells. Regional
  NDVI-L separability: Bohai 0.965, Yellow 0.833, East China 0.696, South
  China 0.686. No red-edge bands on this product leg; no tide/hydrology or
  species labels.
- **C3:** only the data layer is implemented (`T1` 19-channel mean/max/min +
  count; `T2` 21-channel fixed E/M/L + slot mask; grid-mismatch rejection;
  synthetic shape tests). **No trainable temporal comparison was run** because
  the source training loop reloads single-date holdout products and needs a
  validated multi-observation adapter. `TEMPORAL_REPRESENTATION_RESULTS.csv`
  records T0 reused and T1–T4 NOT_RUN/DATA_LAYER_ONLY; no invented 4/6/12-
  observation results.

## 7. Geographic generalization science

No 93-run repeat. Fold-covariate analysis over existing runs:

- LOPO: IoU vs positive-bearing item count rank corr **0.85**; vs training
  units **−0.667**; threshold-gain association +0.233; S1−S2 offset −0.067.
- All regional folds: positive items **0.286**, eval units 0.214, training
  units −0.246, threshold gain +0.268, offset −0.025.
- Label-source mix differs by province and is nearly collinear with region;
  environmental vs reference-semantics effects cannot be separated.
- Threshold recalibration is not the main explanation (overall median best-
  sweep gain 0.0041). Few-shot adaptation is mixed and not comparable across
  k because evaluation sets shrink; region-balanced sampling is untested.

Intervention decisions are in `REGIONAL_ADAPTATION_DECISION.md`: QA failsafe,
fixed-eval-set/≥5-seed adaptation tests, small matched region-balanced
experiment only if preregistered, and label-source deconfounding first. No
causal claim about tide, phenology, climate, labels or resolution.

## 8. Atlas IX

Delivered: self-contained `ATLAS_DASHBOARD_PHASE_IX.html` (<1 MiB),
`SPARTINA_ATLAS_CASEBOOK_V2/`, `ATLAS_PHASE_IX_PREDICTION_MANIFEST.json`,
and `ATLAS_PHASE_IX_SCIENTIFIC_LIMITATIONS.md`. Existing map panels retain
real coastlines/admin boundaries, dates, coverage, layer ledgers and source
attribution. Evidence/reference/prediction/uncertainty/routing/abstention/
management layers are semantically separated. No per-pixel routing GeoTIFF
was fabricated; `ABSTAIN` remains visible and no-data is never shown as
disappearance.

## 9. Answers to the nine Owner questions

1. **Can independent ecological reference data be acquired?** Partially:
   real occurrence/specimen/soil/management evidence yes; usable independent
   species-segmentation areas and GOLD review chains **not yet**.
2. **Can a genuinely independent confirmation cohort be constructed?** Not
   from the current universe under strict rules: **0 new eligible units**.
   New geography or an explicit Owner tradeoff is required.
3. **Does quality-aware expert routing improve operational reliability?**
   **Directionally yes under missing/severe-partial SAR** on dev data, with
   joint coverage reporting; not yet on real outages or independent regions.
4. **Does native optical inference provide a useful fallback?** Yes as a
   non-degenerate, stronger-than-V7A fallback in this weak-reference
   evaluation; not as validated 10 m species accuracy.
5. **Do seasonal features improve reference-product agreement?** Not
   demonstrated: single-date indices separate classes, but amplitude does
   not add; no segmentation-level seasonal model result yet.
6. **Does temporal modeling improve geographic transfer?** **NOT_TESTED**:
   only support/data-layer work exists; no trainable C3 result.
7. **Which southern failure mechanisms have actual evidence?** Only
   descriptive associations: support/patch counts within LOPO, regional
   spectral separability, label-source collinearity, limited threshold
   headroom. No causal mechanism is established; tide/hydrology and
   independent label accuracy remain unmeasured.
8. **Is further architecture development justified?** **Yes, bounded V8
   reliability/representation work**, not large-scale pretraining or a
   unified replacement; temporal encoders wait for simple baselines.
9. **Which ecological claims remain blocked by GOLD=0?** Species accuracy,
   independent area estimates, native 10 m boundary/object validity,
   reviewer agreement/adjudication, treatment ecological outcomes and any
   claim that reference-product agreement equals ecological truth.

## 10. Remaining blockers and Owner decisions

1. Approve/identify **new geography or acquisition** for an independent
   cohort; any EO spend beyond 2,000 products/100 GB/300 units needs separate
   approval.
2. Recruit qualified reviewers and provide legal/usage-cleared field or UAV
   geometries; otherwise GOLD remains 0.
3. Decide whether to accept a **smaller prospective cohort** with reduced
   power if new geography is unavailable.
4. Authorize (small-scale) the T1 multi-observation adapter experiment and
   any real-outage/registration validation; no large training matrix.
5. Confirm the revised routing policy (warning vs switch at registration
   degradation) before any operational use.

## 11. Reproducibility index

All files are under `benchmarks/spartinashift/v1_benchmark/phase2/` unless
noted: `PHASE_IX_BASELINE_ACCEPTANCE.md`,
`CONFIRMATORY_PROTOCOL_HARDENING_REPORT.md`,
`INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv`,
`CHINA_SPECIES_EVIDENCE_REPORT.md`,
`INTERNATIONAL_SPECIES_EVIDENCE_UPDATE.md`,
`GOLD_PHASE_IX_PROGRESS.csv`, `GOLD_PHASE_IX_HUMAN_REVIEW_HANDOFF.md`,
`EVIDENCE_DRIVEN_ACQUISITION_REQUESTS_CHINA.json`,
`V8_CONFIRMATION_COHORT_DESIGN.md`,
`V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json`,
`V8_CONFIRMATION_POWER_ANALYSIS.md`,
`SPARTINAFM_V8_IMPLEMENTATION.md`, `V8_ROUTING_RESULTS.csv`,
`V8_PARTIAL_SAR_REPORT.md`, `V8_SELECTIVE_PREDICTION_REPORT.md`,
`TEMPORAL_SUPPORT_REGISTRY_V2.csv`, `SPARTINA_PHENOLOGY_ANALYSIS.md`,
`TEMPORAL_REPRESENTATION_RESULTS.csv`,
`SOUTH_CHINA_FAILURE_ANALYSIS.md`,
`GEOGRAPHIC_GENERALIZATION_PHASE_IX_RESULTS.csv`,
`REGIONAL_ADAPTATION_DECISION.md`,
`SCIENTIFIC_CLAIM_REGISTRY_V4.csv`,
`SPARTINAFM_V8_SCIENTIFIC_DECISION.md`,
`ATLAS_PHASE_IX_SCIENTIFIC_LIMITATIONS.md`,
`ATLAS_PHASE_IX_PREDICTION_MANIFEST.json`,
`SPARTINA_ATLAS_CASEBOOK_V2/`, and
`docs/atlas/ATLAS_DASHBOARD_PHASE_IX.html`.
