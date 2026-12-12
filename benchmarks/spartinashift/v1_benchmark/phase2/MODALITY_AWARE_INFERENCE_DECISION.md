# MODALITY-AWARE INFERENCE DECISION — Phase VIII

**Decision date:** 2026-12-10 · **Evidence domain:** 16-cell EXPLORATORY
holdout, SILVER CMSA-family labels, 5 seeds unless stated. This is a
development/deployment-risk decision, NOT confirmatory accuracy and NOT
GOLD-verified species performance (GOLD=0).

## 1. Policy decision

| Operational condition | Required action | Rationale |
|---|---|---|
| SAR valid, co-registered, QA passed | **Serve fusion V7-B** (or the accepted V8 successor) with calibrated confidence and region-support flag | B clearly outperforms optical-only A on the exploratory holdout: pooled IoU 0.1830 vs 0.0488 (base seeds) |
| SAR missing / invalid / failed co-registration | **Do NOT serve V7-B zeros.** Route to a **dedicated optical-only model (V7A)** or **ABSTAIN** if optical validity/support is also poor | B with test-time SAR zero collapses to IoU 0.0017; A is weak but non-degenerate (0.0488 pooled; per-seed 0.007–0.088 in the paired recomputation) |
| Partial spatial SAR coverage | **No automatic per-pixel mixing yet.** Flag the product; use fusion only inside a documented valid-coverage mask and optical/abstain outside, pending the minimal partial-coverage test | Existing evidence covers all-available and all-missing, not mixed coverage; mixing can create seam artifacts and uncalibrated scores |
| Both modalities unsupported / outside documented domain | **ABSTAIN** (no area estimate), report coverage and reason codes | Confirmatory geography shows catastrophic region-level failure; a prediction without support/quality metadata is not an ecological measurement |

**Answers to the five decision questions:**

1. **Is SAR a hard operational dependency for current V7-B? YES.** Not
   because SAR is theoretically indispensable, but because THIS checkpoint
   was trained with always-valid SAR and fails catastrophically when it is
   removed at test time (0.1830→0.0017, 5/5).
2. **Did modality dropout solve it? NO.** T1 full-input was worse (0.1443 vs
   0.1830, p=1.0) and missing-SAR recovery only reached 0.0179; T2
   availability flags behaved similarly (full 0.1162; missing 0.0294).
3. **Is a dedicated optical model the safer fallback? YES as a fail-safe,
   with low expectations.** It is materially weaker when SAR is available
   but does not inherit the zero-SAR collapse. It is not an equivalent
   substitute and its outputs must carry a lower-confidence flag.
4. **Is a learned quality-aware router justified now? NO.** A deterministic
   validity/QA gate is justified; a learned confidence/quality router is
   not supported by the evidence below. Partial-coverage evidence is
   missing and would be needed before per-pixel routing.
5. **Should V7 be automatically replaced by a unified architecture? NO.**
   No tested unified component improves the primary endpoint. V8 should
   retain separate experts and a simple gate as a research hypothesis.

## 2. Evidence table (same 36 positive-bearing holdout products)

Pooled recomputation from saved prediction probabilities at each run's
frozen threshold; numbers reproduce the Phase VII/V7A metrics.

| policy | s42 | s17 | s2026 | s7 | s123 | mean |
|---|---|---|---|---|---|---|
| B fusion, SAR available | 0.1786 | 0.1601 | 0.1621 | 0.2006 | 0.2138 | **0.1830** |
| A dedicated optical | 0.0706 | 0.0884 | 0.0299 | 0.0480 | 0.0071 | **0.0488** |
| B, SAR zeroed at inference (T3/T0) | 0.0000 | 0.0014 | — | — | — | **0.0017 pooled over 5** |
| Item-oracle choice A/B (NOT deployable) | 0.1936 | 0.1714 | 0.0639 | 0.1189 | 0.2247 | not a pooled upper bound* |

\* The oracle row chooses the higher-IoU model **per item** and then pools
counts; it is a diagnostic of item heterogeneity, not a deployable router
and not an upper bound on pooled IoU (selecting per item changes the pooled
denominator composition; in some seeds it is below always-B pooled).

Regional descriptive result from the same paired recomputation: B's
advantage is not uniform. For example the South_China_Sea holdout subset
averaged B 0.183 vs A 0.049 across seeds; other regions have different
support. Per-seed/per-region rows are in `MODALITY_ROUTING_BY_REGION.csv`.
These holdout regions are NOT the consumed confirmatory cohort and do not
establish global geographic robustness.

## 3. Selective prediction and calibration

- Pixel-level ECE (10 bins, confidence vs thresholded correctness on a
  deterministic ≤200k-pixel/item sample) was small-to-moderate and
  seed-dependent: A 0.005–0.103, B 0.019–0.061. **This ECE is dominated by
  the enormous valid-background class**; it does not certify positive-class
  calibration, and the confirmatory 0.50 collapse shows that unseen
  geography can invalidate it.
- Confidence-based item selection did **not** produce a reliable
  risk–coverage improvement. Sorting items by mean `max(p,1−p)` and keeping
  the top 75%/50% gave non-monotone mean item IoU in most seeds (e.g. B
  s2026: all 0.091 → top75 0.098 → top50 0.045; B s123: 0.095 → 0.089 →
  0.057). Therefore a confidence-only abstention rule is **not validated**
  for patch-level ecological risk.
- The defensible abstention triggers are external/operational: missing SAR,
  failed co-registration/QA, no valid optical observation, or a region
  outside documented development support. Positive-support uncertainty and
  low model agreement should be reported as flags, not converted into a
  supposedly calibrated probability.

## 4. Minimum additional experiment (filed, not run)

`work/experiments_phase3/phase8_queue/extra_job_requests/modality_partial_coverage.json`
requests ONE seed (s42), NO retraining: mask SAR spatially to 25/50/75%
valid coverage at inference using the existing T0 checkpoint, compare with
full-SAR and all-missing. It is not enqueued automatically because the
current temporal runner lacks a documented partial-coverage mode; the
minimal code change must be reviewed before any GPU use. A learned router,
multi-seed study or new architecture is NOT justified by current evidence.

## 5. Costs and implementation notes

- Routing uses existing checkpoints: no training cost for the policy itself;
  inference cost is paid only for the selected expert (plus a cheap QA
  check). Serving both models for comparison would roughly double inference
  cost and is unnecessary under the deterministic gate.
- Prediction products must record: selected policy, SAR valid fraction,
  S1–S2 pairing offset (now recoverable from the provenance extension),
  co-registration/QA status, threshold source, and `ABSTAIN` reason.
- Never encode missing SAR as band zeros without an explicit availability
  flag: zero is out-of-distribution for a model normalized with valid-SAR
  pool statistics.

## 6. What this decision does NOT claim

- It does not show optical-only V7A is adequate in any region.
- It does not show SAR is universally necessary; it shows this checkpoint is
  brittle and that the tested mitigation prototypes failed.
- It does not validate a router, calibration map, or abstention threshold on
  independent geography.
- It does not use the consumed 26-unit cohort, the sealed Reserve, or any
  proposed confirmation cohort labels.

## 7. Artifacts

`MODALITY_ROUTING_RESULTS.csv` (per-seed pooled policies),
`MODALITY_ROUTING_BY_REGION.csv`,
`work/experiments_phase3/phase8_runs/MODALITY_ROUTING_SUMMARY.json`
(per-item confidence/calibration aggregates), and the temporal/SAR reports
cited above. Analysis code:
`scripts/benchmarks/spartinashift/phase8_modality_routing.py` (CPU,
saved-prediction only; recomputes confusion counts rather than copying
reported metrics).
