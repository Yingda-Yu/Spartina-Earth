# SPARTINAFM V8 SCIENTIFIC DECISION — Phase IX

**Decision:** continue V8 as a **bounded, quality-gated two-expert research
prototype**, not as a single replacement model and not as a scaling program.
The evidence now supports the routing/failsafe concept operationally on the
exploratory holdout; it does **not** support a claim of independent
geographic generalization, species accuracy, or a production-ready system.

## 1. What changed from the Phase VIII decision

Phase VIII proposed the dual-expert idea as a hypothesis. Phase IX tested its
central operational component with five paired seeds and synthetic modality
degradations:

- With SAR available, QA leaves fusion unchanged: **IoU 0.1830** both.
- With SAR absent, QA selects optical: **0.0488 vs fusion 0.0017**
  (+0.0471, 5/5).
- At **25% SAR coverage**, QA **0.0598 vs fusion 0.0246** (+0.0352, 5/5).
- At **50%**, **0.0768 vs 0.0508** (+0.0260, 4/5).
- At **75%**, **0.1188 vs 0.1050** but only 2/5 paired wins; early switching
  is not justified.
- Native optical R3 is the stronger fallback (**0.0844** vs V7A 0.0488 mean
  IoU) but remains a weak-reference 30 m-comparable evaluation.

This is enough to keep the deterministic gate and optical fallback. It is
not enough to claim broad superiority: all values are exploratory/dev,
masks are synthetic 240 m blocks, n=5 has a p=0.0625 floor, and no independent
region or GOLD label was used.

## 2. Rule revision required

The tested 2 px registration rule was **too aggressive**: under a synthetic
2 px SAR shift, fusion retained **0.1752**, while QA switched to optical and
dropped to **0.0488** (−0.1264, 0/5). Therefore:

- do not auto-discard fusion at 2 px on this evidence;
- use registration status as a **warning/review flag** and only switch at a
  separately validated severity threshold;
- calibrate that threshold against actual registration strata, not this
  synthetic shift alone.

The gate should primarily respond to **missing/invalid SAR and optical
validity**, where the failure mechanism is direct and measured.

## 3. Architecture scope

Retain:

1. **Fusion expert:** accepted 30 m C5 6ch+A4 checkpoint (no retraining).
2. **Optical fallback:** dedicated V7A and/or native R3 optical expert; choose
   between them only after a matched comparison under the same optical
   availability and evaluation domain.
3. **Deterministic QA gate:** SAR valid fraction, optical validity,
   registration warning, temporal pairing offset and region-support flag.
4. **Explicit abstention:** when neither optical nor SAR supports a valid
   estimate; report coverage and abstained positives in operational IoU.

Do **not** add:

- a learned confidence router (Phase VIII showed non-monotone risk-coverage);
- modality dropout/availability flags as permanent components (no benefit);
- native fusion repetition without a new falsifiable hypothesis;
- a large temporal encoder before simple seasonal pooling shows a
  segmentation-level benefit;
- foundation-model pretraining.

## 4. Temporal decision

C1 established that same-year multi-observation metadata exists, but there
is only one 2020 label vintage. C2 found single-date NDVI/EVI association but
**no seasonal-amplitude increment** (amplitude AUC 0.400; worse than the best
single date in 14/18 cells). Therefore C3 remains at the data-layer stage:

- allowed next: T1 mean/max/min seasonal summary channels in a validated
  multi-observation adapter, ≥5 seeds, same spatial folds;
- not yet justified: T3/T4 lightweight or irregular-aware encoders, and
  definitely not multi-year supervised claims.

No C3 trainable result exists in Phase IX; `TEMPORAL_REPRESENTATION_RESULTS.csv`
must record NOT_RUN rather than imply a comparison.

## 5. Confirmation constraint

There is currently **no eligible new national confirmation cohort**
(strict universe 0) and **GOLD=0**. Consequently V8 cannot be validated as
a general or species-accurate product. Before any deployment claim:

- acquire new geography or obtain an explicit Owner decision on acceptable
  independence tradeoffs;
- obtain independent GOLD-grade labels, including native 10 m patches if
  boundary claims are desired;
- freeze the protocol and power the study (rough planning: 70–90 evaluable
  clusters minimum, 110–150 robust start; much more for 0.02–0.03 effects);
- execute once under the hardened confirmation guard.

## 6. Decision gates for the next phase

| gate | pass condition |
|---|---|
| G1 routing rule | revise 2 px policy; validate on actual registration/outage strata; joint coverage–risk reported |
| G2 optical fallback | matched V7A-vs-R3 comparison under identical optical degradation; no hidden region exclusion |
| G3 seasonal T1 | ≥5 paired seeds, fixed dev folds, frozen thresholds; improvement over T0 before any encoder |
| G4 geographic transfer | targeted, preregistered support/label-source/phenology analysis; no causal claim from correlation |
| G5 independent evidence | real reviewer chain + species labels; otherwise GOLD stays 0 |
| G6 confirmation | new eligible cohort + Owner approval + one-shot hardened execution |

**Bottom line:** V8 is worth continuing as a reliability and representation
prototype. Its immediate scientific value is the QA-gated fallback and
honest coverage reporting, not a claim of better ecological maps.
