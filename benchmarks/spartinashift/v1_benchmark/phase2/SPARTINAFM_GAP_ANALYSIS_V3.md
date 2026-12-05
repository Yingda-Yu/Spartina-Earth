# SPARTINAFM GAP ANALYSIS V3 (Phase III P3)

Date: 2026-11-30. Supersedes `SPARTINAFM_GAP_ANALYSIS_V2.md` (Phase II).
This version incorporates the Phase III integrity corrections, the
corrected pretrained-AnySat evidence, the Prithvi-EO-2.0 discriminator
experiment, the label-learning (L01–L06) results, and the dataset
scaling curve. All numbers below are measured on frozen local bytes;
no test cells, no Reserve access, no live GEE.

## 0. Corrections inherited from the Phase III integrity closure

Two V2 statements are retracted or corrected:

1. **The "recall 83%" FM01 signal was a random-encoder artifact.**
   Phase II FM01 loaded AnySat via `torch.hub` with the default
   `pretrained=False` — every Phase II FM01 number came from a randomly
   initialized encoder (`PHASE_II_INTEGRITY_CLOSURE.md`, finding P0-5).
   The pretrained corrective rerun supersedes those numbers (§2).
2. **The "a perfect predictor cannot perform well under 120 positive
   test px" phrasing is corrected** to: the test positive support is
   *statistically insufficient and unstable* (120 px total across the
   test pool), so test IoU at that support is dominated by support
   limitation and should not be over-interpreted in either direction.

## 1. Evidence base (Phase III, artifacts on disk)

| Evidence | Result | Artifact |
|---|---|---|
| FM01 pretrained (corrective) | Pretrained vs random: probe pos-obs IoU s1 0.049/0.052/0.032 vs 0.040/0.029/0.021; s2 0.042/0.000/0.017 vs 0.054/0.000/0.020; best-obs recall DROPS (0.77→0.69, 0.88→0.72); seg head pretrained 0.003–0.008 vs random 0.0 | `FM01_FAILURE_MECHANISM_AUDIT.md`, `FOUNDATION_MODEL_RESULTS.csv` |
| FM02 Prithvi-EO-2.0-300M | Exact ckpt load (330.4M params, sha256 faab2c8b…), forward PASS; frozen-feature transfer FAILED: probe IoU 0.0 / PR-AUC 0.0099 ≈ base rate; seg head 0.001–0.004 | `PRITHVI_COMPATIBILITY_REPORT.md`, `PRITHVI_EXPERIMENT_RESULTS.csv` |
| Label science (controlled) | 7 source pairs, year/coverage/species-controlled: worst same-year pair GEODATA_2020 vs CM-SSM_2020 J = 0.126; CMSA self-drift 0.714; disagreement is patch-size dependent | `LABEL_AGREEMENT_GEODATA/`, `LABEL_HARMONIZATION_PROTOCOL.md` |
| Label learning L01–L06 | Dual-head best everywhere (CMSA 0.069 / GEODATA 0.096 / CM-SSM 0.033); consensus masking catastrophic (−57% positive support → 0.004); disagreement-tolerant supervision transfers best to the external reference (L05 CM-SSM 0.078) | `LABEL_LEARNING_RESULTS.csv`, `LABEL_UNCERTAINTY_REPORT.md` |
| Dataset scaling (k positive cells × 3 seeds) | see §4 — 9 positive-bearing train cells bound the executable range to k ≤ 10; k ≥ 20 DATA_BOUND_NOT_RUN pending Owner-approved pilot | `DATASET_SCALING_RESULTS.csv`, `DATASET_SCALING_ANALYSIS.md` |
| SpartinaSet support | 375 independent positive units / 463 positive cells / 9 provinces discoverable from local reference rasters; 83-unit × 498-product pilot manifest PREPARED_NOT_SUBMITTED | `datasets/spartinaset/SPARTINASET_SPATIAL_SUPPORT_REPORT.md`, `SPARTINASET_ACQUISITION_MANIFEST.json` |
| GOLD | 30 evidence packs (12 PEER_REVIEWED / 17 GOV_BULLETIN / 1 NONE; 15 PROMOTE / 9 KEEP / 6 DROP); independence audit PASS (min 9.9 km panel / 20.3 km reserve separation) | `GOLD_EVIDENCE_REGISTRY.csv`, `GOLD_INDEPENDENCE_AUDIT.md` |

## 2. Re-decision against options A–F (V2 framework retained)

- **A. DATA_PIPELINE_LIMITATION — REJECTED (unchanged).** Phase II
  audits + Phase III harness re-use confirm the pipeline is correct.
- **B. LABEL_QUALITY_LIMITATION — SUPPORTED, now with a measured
  mitigation boundary.** Phase III adds two things V2 lacked: (i) the
  disagreement is substantially definitional (species definition +
  patch-size dependence), not random noise; (ii) L01–L06 shows what
  helps (per-source dual heads: +2.9× CMSA IoU over single-source;
  confidence weighting: best external-reference transfer) and what
  hurts (consensus masking: −57% positive support, worst of all seven
  runs). Disagreement is therefore manageable *in supervision design*
  but the absolute ceiling stays ~0.08–0.10 val IoU — quality remains
  co-limiting with support.
- **C. INSUFFICIENT_TRAINING_SUPPORT — PRIMARY (strengthened).** The
  scaling curve (§4) is the direct measurement V2 lacked: performance
  as a function of positive-bearing cell count. It confirms the gap is
  support-bound in the executable range, and the DATA_BOUND record for
  k ≥ 20 makes explicit that the decisive experiments require the
  Owner-approved pilot acquisition (83 units prepared, not submitted).
- **D. EXISTING_FOUNDATION_MODEL_SUFFICIENT — NOT SUPPORTED, now on
  corrected evidence across TWO foundation models.** V2's D verdict
  rested on a random encoder (§0). Phase III reran with the official
  pretrained AnySat checkpoint (sha-verified) AND added Prithvi-EO-2.0
  (exact ckpt load): pretrained AnySat probes improve marginally over
  random (0.04–0.05 vs 0.02–0.05) and recall actually drops; Prithvi
  frozen features are at base rate. Neither FM closes the transfer gap.
  Fairness caveats carried forward: degraded/partial band inputs,
  30 m grid, single-date input, probe-only heads.
- **E. REPRODUCIBLE_REPRESENTATION_GAP — NOT ESTABLISHED; the
  discriminator evidence is now negative.** FM02-C was designed as the
  minimal test of "would a purpose-fit FM input schema help?" —
  harmonized Landsat, the exact schema Prithvi was pretrained on.
  Transfer failed at base rate. Combined with FM01, the pattern is:
  **frozen generic EO representations do not carry a Spartina decision
  boundary across cells at this support scale.** This still does not
  establish that a *dedicated* SpartinaFM would fail (support
  starvation confounds any representation claim — the identifiability
  argument from V2 stands), but there is no positive signal left
  motivating SpartinaFM architecture work before support expansion.
- **F. AMBIGUOUS — residual open question unchanged** (does a better
  representation exist that would transfer? unidentifiable at current
  support).

**DECISION (unchanged verdict, stronger evidence): C primary, B
co-limiting. SpartinaFM 架构立项继续冻结.** The binding next step is
NOT a better model and NOT a better FM — it is positive-support
expansion with independent evidence (GOLD + pilot acquisition), plus
the multi-source supervision recipe validated by L03/L05.

## 3. Why the FM route keeps failing (mechanism, Phase III)

1. **Probe-level separability ≈ base rate on held-out cells** for both
   FMs (AP 0.028–0.035 / PR-AUC 0.0099). Features are not the
   bottleneck *within* cells (single-cell IoU 0.94 exists from Phase
   II) — they fail to induce a boundary that is *invariant across*
   cells.
2. **Pretraining is not the missing ingredient**: the random-init vs
   pretrained contrast changes probe IoU by ≤ ±0.02 and recall
   DECREASES with pretraining on the compatible S1 stream.
3. **Domain shift dominates**: the same features that give in-cell
   recall collapse cross-cell; NDVI-class shift (×1.17, Phase II R06)
   plus definitional label differences make a single frozen boundary
   inconsistent with any one source, let alone all.
4. **Label disagreement interacts with shift**: L04/L05 (tolerant
   supervision) transfer best to CM-SSM — i.e., the boundary that
   survives shift is the one trained NOT to fully trust any single
   source. A frozen FM has no mechanism to express this.

## 4. Dataset scaling curve (k positive-bearing cells, 3 seeds)

Filled from `DATASET_SCALING_RESULTS.csv`:

| k | pos px (train) | holdout cells | holdout pooled IoU (seeds 42/17/2026) |
|---|---|---|---|
| 2 | 12,969 | 7 | **0.070 / 0.066 / 0.070** |
| 4 | 19,752 | 5 | 0.000 / 0.000 / 0.008 |
| 8 | 22,657 | 1 | 0.000 / 0.000 / 0.000 |
| 10, 20, 50, 100, 200 | — | — | DATA_BOUND_NOT_RUN |

The dev pool has exactly 9 positive-bearing cells, so k ≤ 8 bounds the
executable range; the holdout shrinks with k (7 → 5 → 1), a structural
confound documented in `DATASET_SCALING_ANALYSIS.md` §1. Three
readings matter for the decision:

1. **No scaling benefit at this marginal scale**: k = 2 → 8 does not
   improve transfer (best 0.070 at k = 2; ~0 elsewhere), and in-pool
   val IoU stays flat (0.03–0.12). Seed spread at k = 2 is ±0.003 —
   the level, not the noise, is the signal.
2. **In-pool validation overestimates readiness** (k=4 s2026: val
   0.123 vs holdout 0.008) — V2 model selection must use spatially
   disjoint positive-cell holdouts.
3. **The decisive k = 20+ points are data-bound**; the 83-unit pilot
   (PREPARED_NOT_SUBMITTED) is the prepared instrument, pending Owner
   approval. Post-pilot design pre-registered in
   `DATASET_SCALING_ANALYSIS.md` §4 (fixed holdout cohort, training
   subset scaled).

This strengthens C: even *within* the pool, adding positive cells
does not create transfer — the untested lever is support beyond the
dev pool with independent evidence.

k = 20/50/100/200: **DATA_BOUND_NOT_RUN** — requires the Owner-approved
pilot acquisition (83-unit manifest PREPARED_NOT_SUBMITTED). Reading
and interpretation in `DATASET_SCALING_ANALYSIS.md`.

## 5. What would change the V3 decision

- **C revisitable**: ≥ 30 dev cells with independent positive evidence
  (GOLD PROMOTE sites + pilot acquisition). Execute k = 20/50/100/200
  scaling.
- **D/E revisitable**: a frozen representation reaching positive-cell
  IoU ≥ 2× scratch U-Net on spatially disjoint cells with matched
  cohorts — OR a Spartina-specific pretraining objective showing
  probe AP > 2× base rate held out.
- **B primary**: a demonstration that prediction tracks one specific
  source under shift (already partially probed via CM-SSM eval-only
  transfer; full test requires the expanded support).

## 6. Concrete recommendations (evidence-bound)

1. Submit nothing; keep pilot export PREPARED_NOT_SUBMITTED until
   Owner approval. On approval: the 83-unit pilot is the minimum
   informative scale (it triples positive-bearing train cells and
   unlocks k = 20 scaling).
2. Adopt L03 dual-head (or L05 confidence weighting when a purity
   requirement exists) as the default multi-source recipe for V2.
3. Keep CM-SSM_2020 eval-only; its external-reference transfer probe
   is the most valuable use of that license-gated product.
4. No further FM frozen-feature experiments until support expands;
   the marginal information per experiment at k ≤ 10 is exhausted.
5. Do not restart SpartinaFM architecture work; the E gate remains
   unmet and the discriminator evidence is negative.
