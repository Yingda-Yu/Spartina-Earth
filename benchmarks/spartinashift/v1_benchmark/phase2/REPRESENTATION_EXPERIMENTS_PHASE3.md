# REPRESENTATION EXPERIMENTS — PHASE III (P2, RQ-A bounded + RQ-D synthesis)

Phase III deliverable 17. Harness: `phase3_representation.py`; raw
results: `work/experiments_phase3/representation/rq_a_results.json`
(seed 42, 200 px/pair, git sha at execution = post-95a22aa working
tree). Full RQ-A/B/C matrices remain DATA_BOUND per
`SPARTINASHIFT_V2_READINESS.md`; this file reports what the frozen V1
data can genuinely answer and records the rest as NOT_RUN — no
fabrication.

## 1. RQ-A design (bounded, honest compatibility boundaries)

15 same-year L8–S2 co-located pairs (both products on the SAME 30 m
analysis grid; 5,004 valid joint pixels). Families compared where each
is genuinely defined: RAW_L8 (6-band), RAW_S2 (4-band), IDX (4 joint
indices: NDVI/NDWI/brightness/red-green), JOINT (4-band intersection),
AnySat-pretrained S2-stream embeddings (768-d, extraction failed on
non-16-multiple tail tiles for 3 late pairs — recorded as engineering
error `anysat_error`, embeddings NOT reported), Prithvi (L8-compatible
only; label predictability cited from FM02 — recorded PARTIAL).

## 2. RQ-A results

| Measure | Result | Reading |
|---|---|---|
| CKA(RAW_L8, RAW_S2), obs-level | **0.962** | L8 and S2 views of identical pixels are near-identically structured |
| CKA(IDX_L8, IDX_S2) | **0.965** | index-level alignment equally high |
| CKA(JOINT_L8, JOINT_S2) | **0.953** | 4-band intersection confirms |
| Same-cell retrieval (idx) | top-1 0.20, mean rank 2.8/15 (chance 0.067 / 8.0) | above chance but weak |
| Same-cell retrieval (joint) | top-1 0.20, mean rank 3.0/15 | consistent |
| Sensor-identity probe (joint px, 5-fold CV) | **0.546** (chance 0.500) | harmonized sensors nearly indistinguishable |
| Spartina pixel probe AP — L8 joint | 0.0072 (base rate 0.0020) → 3.6× | weak separability |
| Spartina pixel probe AP — S2 joint | 0.0041 (base rate 0.0020) → 2.1× | weak separability |
| AnySat label predictability (cited) | Phase III pretrained rerun: probe IoU 0.03–0.05; FM02-C Prithvi: AP 0.0099 ≈ base rate | FM embeddings add no Spartina boundary |

## 3. RQ-A finding (the headline)

**Cross-sensor representation alignment is NOT the failure point.**
On genuinely co-located same-year L8–S2 pixels, the two sensors'
representations agree at CKA 0.95–0.97 and a logistic probe cannot tell
them apart (0.546 ≈ chance). The harmonized common schema (Track D) is
doing its job. Yet Spartina label predictability on the SAME pixels is
only 2–3.6× base rate, and FM embeddings do no better (FM01/FM02).
Combined with the scaling and imbalance results, the Phase III picture
is coherent and sharp: **sensors align, representations (raw or
pretrained) carry little Spartina-specific signal at this support
scale, and the binding constraints are positive-support size and label
disagreement — not sensor misalignment and not representation
quality.**

Statistical caveats recorded: n = 15 pairs / 5,004 px; obs-level CKA on
mean-pooled features; single-cohort; retrieval gallery n = 15.

## 4. RQ-D synthesis (label uncertainty × representation) — answered
from executed Phase III runs, no new claims

Question: are pretrained representations more robust to reference-source
disagreement than conventional models? Evidence:
- L-series (`LABEL_LEARNING_RESULTS.csv`): under disagreement,
  per-source dual heads (conventional U-Net) beat every fusion of
  sources; disagreement-tolerant supervision (L04/L05) transfers best
  to the eval-only external reference.
- FM01 pretrained probes: pos-obs IoU 0.03–0.05 across sources — no
  source-disagreement advantage measurable; pretrained ≈ random within
  ±0.02.
- FM02-C (Prithvi): frozen features at base rate — cannot arbitrate
  between sources at all.
**Answer (negative, at this support scale): no measurable robustness
advantage from pretrained representations under source disagreement;
the robustness that exists comes from supervision design (dual heads /
confidence weighting), not from representation provenance.** Full RQ-D
identification (representation × disagreement interaction at scale) is
DATA_BOUND on the pilot acquisition.

## 5. NOT_RUN / PARTIAL register

- AnySat-embedding CKA vs raw/index: engineering failure on tail tiles
  (`anysat_error` in the results JSON) — NOT_RUN, not silently dropped.
- Prithvi CKA (L8 side): PARTIAL via FM02 citation only.
- RQ-B temporal stability, RQ-C multimodal complementarity at scale:
  RQ-C partially covered by Phase I Track E (SAR/fusion matched
  cohorts); RQ-B NOT_RUN (requires multi-year co-located label support
  beyond V1).
- Full four-family matrix with matched tiles: DATA_BOUND (pilot).
