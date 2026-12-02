# MASTER_EXECUTION_STATUS — RESEARCH EXECUTION

## PILOT-83 EXECUTION (updated 2026-12-02, post-approval execution hour ~2)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged).

### Owner approval received 2026-12-02 — pilot export SUBMITTED
- **Selection DONE**: `work/spartinaset/pilot/plan/PILOT83_S2_ACQUISITION_PLAN.json` (checksum 02de80b0…) + `PILOT83_S1_PAIRING_LEDGER.json` (d3616046…), frozen by `scripts/benchmarks/spartinashift/build_spartinaset_pilot_plan.py` (v0.2 Phase D/G rules verbatim; 0.95 actual-mask gate on locked export grids; autumn tertiles E/M/L; S1 primary ≤7 d). Results: **207 S2 tertile slots eligible** (56 units 3/3; 27 no-eligible + 15 no-scene slots honestly ledgered; 3 units receive 0 products) + **207/207 S1 pairs ≤7 d** (gap 0–7 d) = **414 products / 621 GEE tasks** across 80 units.
- **Label supports IN PROGRESS (parallel, EO-independent)**: `scripts/data/spartinaset/build_pilot83_label_supports.py` — PILOT_LABEL_ADAPTER_V1 semantics unchanged; outputs `work/spartinaset/pilot/labels/` + `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.{csv,json}`. 6 shards running (~14 cells each); shard outputs `work/spartinaset/pilot/labels/shard{0..5}.{csv,json}` to be merged into the final v1 artifact.
- **Export SUBMITTED + incident fixed**: `export_spartinaset_pilot_products.py --concurrency 20`; Drive folder `SpartinaSetPilot83`; task store `work/spartinaset/pilot/export/tasks/task_store.json` (resumable, adopts prior tasks); progress `work/spartinaset/pilot/export/export_progress_pilot83.json`; manifest status → `SUBMITTED_IN_PROGRESS_OWNER_APPROVED_2026-12-02`.
- **Incident (2026-12-02 ~13:30 UTC, fixed same hour)**: first 7 landed products failed `LAND_OR_VALIDATE` (`KeyError: 'region_province'`) — the V2 manifest builder reads `region_province`/`coastal_segment` from the panel, but the pilot panel carried only `cell_id/center_lon/center_lat`. GEE tasks had completed and files landed on Drive; only local manifest build failed. Fix (commit `c8ca09e`): enriched `datasets/spartinaset/spartinaset_pilot83_cells.csv` from the frozen Stage A candidate registry (province; `ecological_region` mapped to the v0.2 coastal-segment vocabulary: Bohai_Sea→BOHAI_YELLOW_SEA, Yellow_Sea→YELLOW_SEA, East_China_Sea→EAST_CHINA_SEA, South_China_Sea→SOUTH_CHINA_SEA) and joined the columns in the export driver with a 1:1 validation + hard stop on missing metadata. Scheduler restarted; task store adopted all prior tasks (no duplicate GEE submissions; `_submit_component` never resubmits an adoptable record); the 7 failed products relanded cleanly from Drive with correct manifests. No quota waste, no data loss.
- Caps verified at submission: 414 ≤ 500 products; ≈5.5 GB ≤ 100 GB; Reserve untouched (pilot units ≥9.8 km from dev-train centers by manifest construction); labels derived from label sources only, never from Reserve.

### Next (execution order)
1. Monitor export → all 414 landed; QA per product (driver QA blocks unchanged from v0.2); `pilot83_export_index.json`.
2. Registry extension (NEW registry issue; registry v1 immutable) with label_tier → SILVER per unit; leakage audit rerun.
3. Pre-registered fixed-holdout scaling (k = 5/10/20/50/100/200, 20% positive-cell holdout, `DATASET_SCALING_ANALYSIS.md` §4).
4. V2 baseline matrix (Tversky FN0.7/FP0.3 + L03 dual-head); thresholds frozen on disjoint positive-cell holdouts.
5. Re-open SpartinaFM gap decision (V3 §5 gates).

### Resource state
GEE queue: 621 tasks submitting (within 3,000 allowance). GPU 4 available for post-landing experiments. No Reserve access. No test-cell contact.

---

## PHASE III STATUS (updated 2026-11-30, execution hour ~6 — CLOSING)

Branch `reboot/spartina-earth-m2-7-repair`, PR #22 OPEN (not merged).

### Phase III COMPLETE (deliverable status in PHASE_III_FINAL_SCIENTIFIC_REPORT.md §4)
All P0/P1 executed and analyzed; P2 executed bounded; P3 reports written.
- L01–L06 (dual-head best; consensus catastrophic; tolerance transfers best) + LABEL_UNCERTAINTY_REPORT.md.
- Scaling k=2/4/8 ×3 seeds (no in-range gain; val overestimates ≤15×; k≥10 DATA_BOUND) + analysis; pre-registered fixed-holdout design.
- Imbalance B01–B06 (Tversky FN0.7/FP0.3 best val 0.080 + holdout 0.063; pw500 retired; hard-mining contraindicated) + analysis; V2 readiness READY_FOR_DESIGN.
- Representation RQ-A bounded (CKA 0.95–0.97; sensor identity ≈ chance; label AP 2–3.6× base rate → alignment NOT the failure point) + RQ-D synthesis (no FM robustness advantage under disagreement).
- Management/international registry (13 real-source entries; Chongming 4,408 ha + Jiuduansha 7,161 ha = first spatial-event candidates).
- SPARTINAFM_GAP_ANALYSIS_V3.md (C primary + B co-limiting; SpartinaFM gate unmet; retraction of random-encoder "recall 83%") + PHASE_III_FINAL_SCIENTIFIC_REPORT.md.
- Atlas: Phase I pilot retained, Hainan 6.2271 km² explicitly UNVERIFIED; improved-recipe re-map NOT_RUN (recipe + ckpts ready).

### Sole blocker
Owner approval of the 83-unit pilot export (PREPARED_NOT_SUBMITTED) — unblocks k≥20 scaling, V2 execution, RQ-B/D at scale, Atlas re-map, SpartinaFM re-evaluation.

### Resource state
GPU 4 idle (B-series done, ~7 min/variant). GPU 0 unused. No new GEE exports. No Reserve access. No test-cell contact in any Phase III run.

---

# PHASE I STATUS (2026-11-29, retained)

Date: 2026-11-29. Branch: `reboot/spartina-earth-m2-7-repair`. PR #22: **OPEN, not merged** (per Owner mandate).
Mandate: SPARTINA EARTH — RESEARCH EXECUTION PHASE I (protocol activation, dataset freeze, real benchmark training, foundation-model preparation, failure science).
Acceptance basis: real, reproducible model-experiment results and scientific findings — NOT document count.

## 1. P0 — Protocol activation and governance (COMPLETE)

| Item | Status | Evidence |
|---|---|---|
| v0.2.2 activated | **EFFECTIVE** | `docs/roadmap/V022_PROTOCOL_ACTIVATION_RECORD.md`, `docs/roadmap/V022_PROTOCOL_CHECKSUM.json` (document_checksum `f056294f5a82e926…`), decision `docs/roadmap/V0_2_2_READINESS_DECISION.json`, recomputed by `docs/roadmap/reevaluate_readiness_v022.py`. Verdict: READY_FOR_SPARTINASHIFT_V0_2_2_PROTOCOL — computed, not forced; 151,285/151,285 QA_RADSAT pixel-agreement evidence verified before activation |
| Label governance conflict resolved | **DONE** | `docs/data/LABEL_USAGE_POLICY_V1.md`: three result classes (SILVER-SUPERVISED / REFERENCE-PRODUCT AGREEMENT / INDEPENDENT GOLD VALIDATION). GOLD stays 0 (Class 3 BLOCKED). History-frozen protocols untouched. CM-SSM_2020 = EXTERNAL_REFERENCE_ONLY → never trained on |
| Benchmark datasets frozen | **DONE** | `benchmarks/spartinashift/v1_benchmark/`: BENCHMARK_V1_DATASET_CARD.md (+§7 addendum: L8 7-band SR harmonized to frozen 6-band schema), BENCHMARK_V1_SUPPORT_MATRIX.csv, BENCHMARK_V1_LABEL_COVERAGE.csv, BENCHMARK_V1_SPLIT_MANIFEST.json (sha `3f0f51a98f510f02…`), BENCHMARK_V1_DATASET_CHECKSUM.json, BENCHMARK_V1_CELL_GEOMETRY.geojson, BENCHMARK_V1_RESERVE_CELLS.txt. Freeze built by REAL reads of all 757 landed products (722 panel + 35 repair, 0 errors); honest-rejection products excluded from denominators |
| Leakage audit | **PASS** | A1/A2/A3/A5 checks (250 m buffer, 29 spatial units) inside freeze; 24-cell Reserve sealed, labels never read |
| Track readiness (individual, not inherited) | A READY · B READY · C READY · D READY (classical; deep NOT_SUPPORTED) · E READY · F PARTIAL (n=1,2,3) · G READY-optical-only-recorded · **H BLOCKED** | `BENCHMARK_V1_READINESS_REPORT.md` |

## 2. P1 — Training system, smoke tests, and executed runs (COMPLETE)

### Training system
`train.py` (deep), `train_classical.py` (RF/XGB), `dataset.py`, `tasks.py`, `features.py`, `evaluate.py` — real local-bytes training only, no GEE at any point. Config-driven; seeded (42/17/2026); train-pool-only normalization (`train_band_stats.json` per run) and train-pool-only pos_weight (recorded per run, e.g. 348–500 for LORO pools); validation-only threshold freezing; resumable checkpoints; run provenance (git SHA, config sha256, GPU snapshot). Track support added this phase: `cells_train/cells_test` overrides (Track C), `--obs-limit` (Track F), `train_task` resolution for cross-year tasks (Track B), optical+SAR fusion pairing (same cell/year/tertile; `load_fusion_sample`), cross-sensor common schema (Track D; SWIR-dropped, identical feature names across sensors, **no zero-fill**).

### Smoke tests
`SMOKE_TEST_REPORT.json`: **5/5 model families × 8 checks PASS** (re-run after all dataset-layer changes: fusion dispatch, L8 band harmonization, common schema). Real data loading, spatial alignment, finite loss/grads, tiny-batch overfit, checkpoint roundtrip, metrics, GeoTIFF export. Smoke metrics never reported as results. Engineering suite: **32/32 pass**.

### Executed formal runs (43 real runs, all frozen data, all seeds recorded)

**Track A (in-domain, ID_S2_CMSA2020)** — 24 runs (E01 RF raw/indices/both × s42/17/2026; E02 XGB × 3; E03 U-Net / E04 DeepLabV3+ / E05 SegFormer-B0 / E06 SegFormer-B2 × 3). Aggregate: BASELINE_RESULTS.csv 84 rows (42 run-splits + 1 non-evaluable test), PER_*.csv per run × stratum (395 test observations).

**Track C (leave-one-province-out, seed 42)** — 8 runs:

| Province | RF val→test IoU | U-Net val→test IoU |
|---|---|---|
| Zhejiang | 0.0019 → 0.0009 | 0.0514 → 0.0000 |
| Fujian | 0.0030 → 0.0007 | 0.0521 → 0.0013 |
| Jiangsu | 0.0048 → 0.0000 | 0.0293 → 0.0014 |
| Shandong | 0.0000 → 0.0006 | 0.0440 → 0.0188 |

**Track B (cross-year, seed 42)** — S2 CMSA 2020→2021: RF test 0.0, U-Net test 0.0018 (val 0.048). L8 GEODATA 2015→2020: RF val 0.0, **test NOT_EVALUABLE** (test-year GEODATA support has no evaluable pixels on the test cells — honest None, recorded).

**Track D (cross-sensor L8→S2, common schema, seed 42)** — RF test 0.0000 (val no evaluable pixels: GEODATA task val cells lack 2020 Landsat products — threshold defaulted 0.5, recorded). **Deep cross-sensor = NOT_SUPPORTED** (band-schema mismatch; zero-fill prohibited).

**Track E (modality, seed 42)** — SAR-only: RF test 0.0 / **U-Net val 0.0998 (highest validation IoU of ANY configuration) but test 0.0008**; Optical+SAR fusion: RF test 0.0 / U-Net val 0.0813, test 0.0008. Modality signal exists in-domain but does not survive cross-cell transfer.

**Track F (sparse temporal, seed 42)** — n=1: val 0.0/test 0.0; n=2: 0.0032/0.0; n=3: 0.0024/0.0. Observation count 1→3 does NOT improve transfer — collapse is domain shift, not sampling. n≥4 NOT_RUN (recorded, no fabricated runs).

**Track G** — controlled-dropout NOT_RUN this phase; natural missing modality covered by Track E pairing (tertile-matched).
**Track H** — BLOCKED (0 verified governance events; ledger scaffold: `docs/governance/MANAGEMENT_EVENTS_LEDGER_V1.csv`, admission rules in-file, zero VERIFIED_EVENT rows).

## 3. P2 — Failure science, Atlas pilot, foundation models, independent validation

### Failure analysis (CORE deliverable)
`FAILURE_CASE_REGISTRY.csv` — **64 rows** mined from real runs, stratified by the pre-declared 10-class taxonomy: LORO collapse per province × model, cross-year collapse, missing-observations invariance, modality comparison, complete-miss per run, small-fragmented-patches, label-source disagreement. Key findings (all recomputable):
1. **Cross-region/sensor collapse is the dominant failure** — reproduced by RF AND U-Net across all 4 holdout provinces (LORO) and across years; RF in-cell 0.9996 → cross-cell ≤0.01.
2. **SAR-only U-Net has the best validation IoU (0.0998) of any configuration** — yet test ≈0: modality value exists but does not transfer across cells.
3. **Observation count (n=1→3) does not matter** — the collapse is domain shift, not sampling.
4. **Seeds agree with each other and can be wrong together** (Atlas pilot disagreement 0.056 with 6.23 km² predicted against a zero-positive reference).
5. Positive evidence recorded honestly: S2-2020 test pool holds only ~118 positive px — all Track A test IoU≈0 is a support limitation, reported, not hidden.

### Regional Atlas pilot (COMPLETE — 1 cell, real predictions)
`benchmarks/spartinashift/v1_benchmark/REGIONAL_ATLAS_PILOT_REPORT.md` + `work/atlas_pilot/`: 8-band layer GeoTIFF (prob/binary/uncertainty/disagreement/valid/FP/FN/reference-label), RGB reference, cartographic map (real Natural Earth context, graticule, scale bar, north arrow, legend, source line), area-stats CSV. Pilot cell **CNA10K-R00223-C00051 (Hainan)** chosen by coverage-first rule (never performance): ensemble predicts **6.2271 km² Spartina where CMSA-2020 reference has 0 positives** → honest finding F1: either confounder over-prediction (pond/flats edges in RGB) or label-source disagreement; GOLD required to arbitrate. NO_VALID_OBSERVATION flag implemented (not triggered in pilot cell). REGIONAL PILOT ONLY — explicitly not a national Atlas.

### Foundation models (compatibility VERIFIED; experiments honestly NOT_RUN)
`docs/models/FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` + `FOUNDATION_MODEL_VERIFICATION_LOG.md` (commit 03ee08b): Prithvi-EO-2.0 (Apache-2.0, native 30 m 6-band HLS — HIGH L8 compat, no SAR), SatMAE/SatMAE++ (mixed licenses; Zenodo 7369796 UNVERIFIED — flagged), **AnySat (MIT, native S1 — best match for Track E)**.
`docs/models/FOUNDATION_MODEL_RESULTS.csv`: all E07–E09 probe modes **NOT_RUN** (adapters not implemented; no fabricated rows); deep cross-sensor inference **NOT_SUPPORTED** (zero-fill prohibited). Per mandate, adapter verification on landed imagery is the next concrete step (AnySat first).

### SPARTINAFM gate decision
`docs/research/SPARTINAFM_GAP_ANALYSIS.md` — verdict **AMBIGUOUS → escalated to Owner** per pre-registered plan §4: candidate gaps G1 (radiometric/sensor identity unmodelled; conditions a/b/d met, strengthened by formal LORO results) and G2 (SILVER label-source disagreement caps every upper bound) satisfy measurable recurrence, but condition (c) "persists for the best foundation-model run" is NOT EVALUABLE while E07–E09 are NOT_RUN. No build decision made. Cheap discriminator identified: Prithvi-EO-2.0 adapter (E07) tests whether harmonized-input FMs close part of the cross-cell gap before any SpartinaFM work.

### Independent validation acquisition
- **GOLD**: 4 Tier-1 candidate sites audited for spatial isolation → **all CONFLICT_WITH_DEV_SPLIT** (`docs/roadmap/v0_2/V02_GOLD_TIER1_ISOLATION_AUDIT.json`); GOLD stays 0. No purchases/flights/external contact (per mandate).
- **Management**: ledger scaffold with admission rules; 0 verified events; candidates explicitly CANDIDATE_UNVERIFIED.
- **International**: `docs/atlas/GLOBAL_TRANSFER_DATA_INVENTORY_V2.md` (commit 7f10915) — resolved beyond UNKNOWN: UK EA Saltmarsh Species (OGL, directly usable), AU Victoria VBAFLORA25 (CC-BY 4.0), NL RWS VEGWAD (CC-0); SF Bay ISP partially verified; NZ BLOCKED.

## 4. Resource compliance

GPU 0 disabled; ≤3 GPUs policy respected (single GPU 4 used for all deep training, shared with a resident llama-server; checked idle before each launch); resumable checkpoints; no re-download of existing weights; no overwriting of historical run dirs; storage used ≈ run dirs only. No new external spend, no permissions changes, no Reserve unsealing.

## 5. Deliverable index (mandate's 18 items)

| # | Deliverable | Status / path |
|---|---|---|
| 1 | V022_PROTOCOL_ACTIVATION_RECORD.md | DONE — docs/roadmap/ |
| 2 | BENCHMARK_V1_READINESS_REPORT.md | DONE — benchmarks/spartinashift/v1_benchmark/ |
| 3 | LABEL_USAGE_POLICY_V1.md | DONE — docs/data/ |
| 4 | BENCHMARK_V1_DATASET_CARD.md | DONE (+§7 addendum) |
| 5 | BENCHMARK_V1_SUPPORT_MATRIX.csv | DONE |
| 6 | Training code & configs | DONE — benchmarks/spartinashift/v1_benchmark/ (train.py, train_classical.py, dataset.py, tasks.py, features.py, evaluate.py, models.py, configs/, run_*.sh) |
| 7 | Smoke test report | DONE — SMOKE_TEST_REPORT.json (5/5×8, re-passed after changes) |
| 8 | BASELINE_RESULTS.csv | DONE — 84 rows (43 real runs) |
| 9 | PER_REGION_RESULTS.csv | DONE — 109 rows |
| 10 | PER_SENSOR_RESULTS.csv | DONE — 42 rows |
| 11 | PER_YEAR_RESULTS.csv | DONE — 42 rows |
| 12 | FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv | DONE — docs/models/ |
| 13 | FOUNDATION_MODEL_RESULTS.csv | DONE (honest NOT_RUN/NOT_SUPPORTED) — docs/models/ |
| 14 | FAILURE_CASE_REGISTRY.csv | DONE — 64 rows |
| 15 | SPARTINAFM_GAP_ANALYSIS.md | DONE — docs/research/ (verdict AMBIGUOUS→Owner) |
| 16 | REGIONAL_ATLAS_PILOT_REPORT.md | DONE — benchmarks/spartinashift/v1_benchmark/ |
| 17 | Scientific maps + prediction GeoTIFFs | DONE — work/atlas_pilot/ + work/experiments/*/predictions/ |
| 18 | MASTER_EXECUTION_STATUS.md | THIS FILE |

NOT_RUN / BLOCKED register (no estimates filled): E07–E09 adapters & probes; Track G controlled dropout; Track F n≥4; Track H (BLOCKED); GOLD validation (BLOCKED, GOLD=0); Track D deep (NOT_SUPPORTED); CY_L8 GEODATA test-side evaluation (no evaluable support pixels).

## 6. Key commits

- `03ee08b` FM compatibility verification (web-verified)
- `7f10915` global transfer data inventory V2
- `763da95` Tracks B/C/D/E/F execution + Atlas pilot + gap analysis (this phase core)
- (final) results aggregation fix + registry + MASTER status (this commit)

PR #22 remains OPEN. No paper submission, no national export, Reserve untouched.

---

# PHASE II — RESEARCH EXECUTION PHASE II (LIVE STATUS)

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN). Phase I artifacts untouched; Phase II outputs in `benchmarks/spartinashift/v1_benchmark/phase2/` + `work/experiments_phase2/`.

## Completed (evidence on disk, rerunnable scripts)

| Work | Verdict | Artifacts |
|---|---|---|
| P0-A Phase I integrity audit (Owner Q1–Q8) | PASS — 19/19 deep ckpts real; 84/84 run-splits independently recomputed; no pre-fix L8 runs; no old/new prediction mixing; 3 pre-freeze RF runs byte-equivalent | `PHASE_I_RESULT_INTEGRITY_AUDIT.md`, `PHASE_I_RUN_INTEGRITY.csv`, `PHASE_I_INDEPENDENT_RECOMPUTE.csv` |
| H-DATA-01..05, H-EVAL-01 | Misalignment/schema/evaluation ruled out; label semantics matrix (145 rows): only 10/29 dev cells have any CMSA positives; val cell R00198 = 0 positives in every source; test = 120 positive px total | `LABEL_SEMANTICS_MATRIX.csv`, `SPATIAL_ALIGNMENT_CHECK.json`, `SPECTRAL_SCHEMA_VERIFICATION.md` |
| H-DATA-03/04 | L0→L4 pooled positive retention 76.5%; 40/61 observations have ZERO positives; pooled train positive rate 0.249% | `POSITIVE_PIXEL_RETENTION.csv`, `TRAINING_BATCH_DISTRIBUTION.csv` |
| H-EVAL-01 | Independent evaluator reproduces Phase I TP/FP/FN/TN exactly (36/39; 3 TN-only deltas benign); Track A test pixel-pooled IoU 6.6e-05 is a real measurement | `INDEPENDENT_METRIC_VERIFICATION.md` |
| ROOT CAUSE | Near-zero IoU = RC-1 structural test-support collapse (2/3 test cells zero positives) + RC-2 positive starvation (0.249%) + RC-3 in-domain imbalance learning failure; domain shift NOT the default explanation | `ZERO_IOU_ROOT_CAUSE_REPORT.md` |
| R00 oracle / R01 single-obs overfit / R06 spectral separability | oracle IoU=1 on positive obs; single obs overfit to IoU 0.897 (pipeline learns); held-out AP=0.065 (base rate 3.1%), AUC=0.629, NDVI shift 1.17 — signal real but weak | `work/experiments_phase2/R00..R06/` |
| P2-B label disagreement | Cross-source Jaccard 0.27–0.29 vs CMSA self-drift 0.714; Atlas Hainan "disagreement" is label-source disagreement | `LABEL_DISAGREEMENT_REPORT.md` |
| P2-A GOLD | 30/30 old candidates conflicted (17 dev + 13 Reserve); 30 new candidates selected (min 4.9 km from any panel footprint); promotion gate unchanged | `GOLD_SPATIAL_CONFLICT_AUDIT.md`, `GOLD_NEW_CANDIDATE_REGISTRY.csv`, `GOLD_ACQUISITION_FEASIBILITY.md` |

## In flight → COMPLETED (Phase II full execution)

- **R-series complete** (12 runs): oracle 1.0; single-obs overfit 0.897; single-cell 0.94; multi-cell in-pool ~0.52, holdout positive cells 0.0004–0.019 → `CONTROLLED_LEARNING_RESULTS.csv`
- **FM01 AnySat complete** (official torch.hub, MIT): probe recall up to 83% on the positive val cell, but probe IoU ≤ 0.032 / AP ≈ base rate; seg heads collapsed → `FOUNDATION_MODEL_RESULTS.csv`, `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` (Prithvi Landsat-path FULL-compat recorded for next step; SatMAE lowest fit)
- **P1-A ablations complete** (12 runs, dev-only): weighted BCE necessary (unweighted collapses); balanced sampling + bce_w → val positive-cell IoU **0.190** (Phase I ~0.05); SegFormer-B0 0.146; PR-AUC ~0.22–0.24 ceiling → `BASELINE_RECOVERY_RESULTS.csv`
- **P2 complete**: label disagreement (cross-source Jaccard 0.27–0.29), GOLD audit (30/30 conflicted; 30 new candidates ≥4.9 km from panel), 4 diagnostic maps + 6 alignment maps
- **P3 complete**: `SPARTINAFM_GAP_ANALYSIS_V2.md` — **decision C (INSUFFICIENT_TRAINING_SUPPORT) + B co-limiter; E NOT met; SpartinaFM 架构立项不启动**; `PHASE_II_FINAL_SCIENTIFIC_REPORT.md` finalized

## Next-phase recommendations (evidence-bound)

1. Label support expansion via GOLD new candidates (independent evidence, no purchase) — the identifiable bottleneck.
2. FM02 Prithvi-EO-2.0 on the Landsat 6-band path (full schema match) once support expands.
3. Re-run gap analysis after ≥30 positive-bearing dev cells exist; only then revisit option E.
4. Any future confirmatory evaluation requires a new sealed split (Owner approval).
