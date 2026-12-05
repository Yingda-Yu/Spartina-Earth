# PHASE III FINAL SCIENTIFIC REPORT

Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair`, PR #22
OPEN (not merged, per mandate). All results from real executions on
frozen local bytes; no test-cell contact, no Reserve access, no live
GEE, no new exports (pilot PREPARED_NOT_SUBMITTED). Every number
traceable to a run ID + checksummed summary (paths given per section).

## 1. Executive summary

Phase III set out to answer one question with evidence: **what is the
binding constraint preventing cross-cell Spartina mapping — data
support, label science, or representation quality?** The answer,
now measured from five independent directions, is:

> **Positive-support scarcity (C) is the primary binding constraint;
> label-source disagreement (B) is co-limiting but manageable in
> supervision design. Representation quality is NOT the observed
> bottleneck AT THIS DATA SCALE: sensors already align (CKA 0.95+),
> pretrained embeddings add nothing (AnySat pretrained ≈ random; Prithvi
> at base rate), and within-pool scaling from 2→8 positive cells yields
> no transfer gain. **Correction (Phase V P0): high CKA does not
> establish representation sufficiency** — CKA measures similarity of
> representation geometry, not whether species-discriminative information
> is present and decodable; a high-CKA representation may still lack
> Spartina-specific signal. SpartinaFM architecture work remains
> correctly frozen at this stage; the single
> highest-value next action is the Owner-approved data expansion
> (Stage D), while representation hypotheses are re-tested after data
> expansion (Workstream I H4/H5).**

## 2. Evidence by workstream (all run-ID traceable)

### 2.1 Integrity closure (deliverable 1)
`PHASE_II_INTEGRITY_CLOSURE.md` — 9/9 checks. Two Owner-directed
corrections landed: (a) the 0.190 val IoU is confirmed dev-val
(thr 0.7, P1A_sampling_balanced, IoU 0.190247) — not from any viewed
test cell; (b) the "perfect predictor under 120 positive px" phrasing
is corrected to statistical insufficiency/instability of test support,
not predictor impossibility; (c) cross-source Jaccard verified as
controlled for year/coverage with partial species-definition control.
Critical discovery: Phase II FM01 ran a RANDOM-initialized AnySat
(`pretrained=False` default); all FM claims rest on the corrected
pretrained rerun.

### 2.2 SpartinaSet data infrastructure (deliverables 2–6)
- Registry: 3,319 spatial units × 21 fields, 6 mutually exclusive
  pools, zero cross-pool leakage (`datasets/spartinaset/`).
- Stage A: 463 reference-positive cells / 375 independent positive
  units / 9 provinces, computed from local reference rasters only
  (Reserve untouched) (`SPARTINASET_CANDIDATE_REGISTRY.csv`).
- Pilot manifest: 83 units × 498 products ≈ 5.3 GB — inside the
  100/500/100-GB budget (`SPARTINASET_ACQUISITION_MANIFEST.json`).
- **Landed pilot data: BLOCKED** — awaiting Owner export approval;
  manifest, storage budget and resumable export plan complete
  (`SPARTINASET_PILOT_EXPORT_REPORT.md`, `SPARTINASET_STORAGE_BUDGET.md`).

### 2.3 Label science (deliverables 7–9)
- 10-source registry + harmonization protocol; 7 controlled pairs:
  worst same-year pair GEODATA_2020 vs CM-SSM_2020 J = 0.126; CMSA
  self-drift 0.714; disagreement is patch-size dependent
  (`LABEL_AGREEMENT_GEODATA/`).
- **L01–L06** (7 runs, seed 42, `LABEL_LEARNING_RESULTS.csv`):
  dual-head per-source supervision best everywhere (CMSA 0.069 /
  GEODATA 0.096 / CM-SSM 0.033); consensus masking catastrophic
  (−57% positive support → 0.004); union/confidence supervision
  transfers best to the external reference (CM-SSM 0.067/0.078).
  Operational rule: never mask disagreement at this support scale;
  supervise per-source or tolerance-weighted.

### 2.4 GOLD independent evidence (deliverables 10–11)
30 site evidence packs (12 PEER_REVIEWED / 17 GOV_BULLETIN / 1 NONE;
15 PROMOTE / 9 KEEP / 6 DROP), independence audit PASS (min 9.9 km
panel / 20.3 km reserve separation), append-only review log (91 rows).

### 2.5 Foundation models (deliverables 12–13)
- AnySat pretrained corrective rerun: pretrained vs random probe IoU
  within ±0.02; best-obs recall DROPS with pretraining (0.77→0.69,
  0.88→0.72); seg head 0.003–0.008 vs 0.0
  (`FM01_FAILURE_MECHANISM_AUDIT.md`).
- Prithvi-EO-2.0-300M: exact ckpt load verified (sha256
  faab2c8b…, 330.4M params); frozen-feature transfer FAILED (probe
  IoU 0.0, PR-AUC 0.0099 ≈ base rate; seg 0.001–0.004)
  (`PRITHVI_COMPATIBILITY_REPORT.md`, `PRITHVI_EXPERIMENT_RESULTS.csv`).
- Verdict: option D NOT SUPPORTED across two FMs; option E
  (dedicated-representation gap) UNESTABLISHED with negative
  discriminator evidence. The V2 statement "recall 83%" is retracted
  as a random-encoder artifact.

### 2.6 Scaling + imbalance (deliverables 14–15)
- Scaling k=2/4/8 × 3 seeds (`DATASET_SCALING_RESULTS.csv`): best
  transfer 0.070 at k=2 (seed spread ±0.003); no gain to k=8; in-pool
  val overestimates by up to 15× (0.123 vs 0.008); k ≥ 10
  DATA_BOUND_NOT_RUN (9 positive train cells). Fixed-holdout design
  pre-registered for the post-pilot round.
- Imbalance B01–B06 (`CLASS_IMBALANCE_RESULTS.csv`): Tversky
  (FN 0.7/FP 0.3) best on val (0.080) AND holdout (0.063); pw=500
  retires (holdout 0.0002); hard-negative pixel mining contraindicated
  (mining concentrates on disagreement-noise maxima).
- Cross-cutting principle from L- and B-series: **supervise softly
  under scarcity + disagreement + shift.**

### 2.7 Representation science (deliverable 17)
`REPRESENTATION_EXPERIMENTS_PHASE3.md`: on 15 co-located same-year
L8–S2 pairs (5,004 px), cross-sensor CKA 0.953–0.965, sensor-identity
probe ≈ chance (0.546), Spartina pixel probe AP 2–3.6× base rate,
AnySat/Prithvi cited at ≤ that level. RQ-D: no robustness advantage
from pretrained representations under disagreement — the robustness
lives in supervision design. RQ-B NOT_RUN; full matrices DATA_BOUND.

### 2.8 Atlas (deliverable 18)
Phase I regional pilot retained as the standing deliverable
(`REGIONAL_ATLAS_PILOT_REPORT.md`, `work/atlas_pilot/`): cartographic
map + 8-band layer GeoTIFF + area stats for CNA10K-R00223-C00051
(Hainan). The Hainan 6.2271 km² ensemble prediction remains **explicit
UNVERIFIED** (vs zero-positive CMSA reference; requires GOLD
arbitration), per mandate. Phase III improved-recipe (Tversky +
dual-head) Atlas regeneration: NOT_RUN this window — recipe and
checkpoints are ready; recorded for the first post-pilot execution
window.

### 2.9 Management & international evidence (deliverable 19)
`MANAGEMENT_INTERNATIONAL_REGISTRY.csv/.md` — 13 entries from real
public sources: national action plan (2022–2025) + 146万亩 national
completion aggregate (policy tier); Shanghai Chongming 4,408 ha and
Jiuduansha 7,161 ha project approvals (first VERIFIED_SPATIAL_EVENT
candidates, polygons pending footprint reconstruction); Jiangsu city
aggregates; Willapa Bay (peer-reviewed + WSDA) and San Francisco Bay
ISP internationally. GBIF point labels = WEAK tier (CC BY-NC); no
international transfer performance claimed anywhere.

### 2.10 Gap analysis V3 + readiness (deliverables 16, 20)
- `SPARTINAFM_GAP_ANALYSIS_V3.md`: decision C primary + B co-limiting
  (unchanged verdict, materially stronger evidence); SpartinaFM gate
  unmet; explicit re-open conditions (≥30 independent positive cells;
  frozen-representation 2× scratch U-Net).
- `SPARTINASHIFT_V2_READINESS.md`: READY_FOR_V2_DESIGN / NOT
  READY_FOR_V2_EXECUTION; execution data-bound on pilot approval;
  5-step post-approval sequence pre-registered.

## 3. The unified Phase III failure model

Five independent measurements converge:

1. Learning happens (oracle 1.0, single-cell 0.94) but does not
   transfer (holdout ≈ 0–0.07).
2. More positive cells within the pool do not help (scaling flat /
   decreasing, confound-documented).
3. Representation quality is not the constraint (FM01/FM02 negative;
   cross-sensor alignment already solved).
4. Label disagreement is real, structured, and manageable (L03/L05),
   but its management cannot create signal that the support does not
   contain.
5. Loss/imbalance tuning buys real but bounded transfer gains
   (0.0002 → 0.063) — the recipe lever is now optimized; the data
   lever is not yet pulled.

## 4. Deliverable manifest (22 items)

| # | Deliverable | Status |
|---|---|---|
| 1 | PHASE_II_INTEGRITY_CLOSURE.md | DONE |
| 2 | SPARTINASET_CANDIDATE_REGISTRY.csv | DONE |
| 3 | SPARTINASET_SPATIAL_SUPPORT_REPORT.md | DONE |
| 4 | SPARTINASET_ACQUISITION_MANIFEST.json | DONE |
| 5 | SPARTINASET_PILOT_EXPORT_REPORT.md | DONE |
| 6 | Landed pilot data + checksums | BLOCKED (Owner approval pending) |
| 7 | LABEL_SOURCE_REGISTRY.csv | DONE |
| 8 | LABEL_HARMONIZATION_PROTOCOL.md | DONE |
| 9 | LABEL_LEARNING_RESULTS.csv (+report) | DONE |
| 10 | GOLD_EVIDENCE_REGISTRY.csv | DONE |
| 11 | GOLD_SITE_EVIDENCE_PACKS/ | DONE (30 packs) |
| 12 | PRITHVI_COMPATIBILITY_REPORT.md | DONE |
| 13 | PRITHVI_EXPERIMENT_RESULTS.csv | DONE |
| 14 | DATASET_SCALING_RESULTS.csv | DONE (k≤8; k≥10 DATA_BOUND) |
| 15 | DATASET_SCALING_ANALYSIS.md | DONE |
| 16 | Expanded benchmark readiness report | DONE (`SPARTINASHIFT_V2_READINESS.md`) |
| 17 | Representation experiment results | DONE bounded (`REPRESENTATION_EXPERIMENTS_PHASE3.md`) |
| 18 | Regional Atlas maps | DONE (Phase I pilot); Phase III re-map NOT_RUN (recipe ready) |
| 19 | Management/international registries | DONE (`MANAGEMENT_INTERNATIONAL_REGISTRY.*`) |
| 20 | SPARTINAFM_GAP_ANALYSIS_V3.md | DONE |
| 21 | PHASE_III_FINAL_SCIENTIFIC_REPORT.md | THIS FILE |
| 22 | MASTER_EXECUTION_STATUS.md | UPDATED (hour ~6) |

## 5. Recommendation to Owner

1. **Approve the pilot export** (83 units / 498 products / ≈5.3 GB,
   resumable, within all declared limits). Every blocked decisive
   experiment (k ≥ 20 scaling, RQ-B/D at scale, V2 execution,
   SpartinaFM re-evaluation) unblocks through this single gate.
2. On data landing: execute the pre-registered fixed-holdout scaling
   design, retrain the V2 baseline matrix (Tversky + dual-head
   recipes), and regenerate the Atlas pilot with the improved recipe.
3. Do NOT fund SpartinaFM architecture work or further frozen-FM
   experiments before that gate — measured marginal information is
   exhausted (this report §3).
4. PR #22 remains OPEN; Reserve remains sealed; no papers published.
