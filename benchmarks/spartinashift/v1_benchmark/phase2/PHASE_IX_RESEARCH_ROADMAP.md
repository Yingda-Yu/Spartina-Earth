# PHASE IX RESEARCH ROADMAP — post-Phase-VIII decision plan

**Status: PROPOSED. No Phase IX experiment, acquisition or pretraining is
authorized by this document.** Phase VIII must first close its remaining
geographic/R4/modality items and pass the final acceptance audit. Priority
ordering follows the binding constraints revealed in Phase VIII, not a
preset model-scaling agenda.

## 1. First principle: the bottleneck is independent truth and domain coverage

Phase VIII's headline is not a architecture result; it is the gap between
exploratory holdout performance (V7-B 0.183) and a frozen never-read cohort
(0.0819, CI 0.0097–0.1347), with near-zero performance in southern regions.
GOLD remains 0, the original successor cohort is blocked by historical use,
and strict exclusion leaves only 3 eligible cells. Phase IX should therefore
spend effort on **new independent labels and new geography before bigger
models**.

## 2. Workstream P0 — Independent confirmation and native-resolution truth

1. **New-site cohort.** Register previously unused clusters outside the
   2 km transitive components of every historical train/test/label-support
   cell. Target ≥25 units / ≥15 clusters only if the expanded universe
   supports it; otherwise report the achievable power and do not relax
   eligibility silently. Requires Owner approval for any new EO acquisition
   beyond cumulative authorized budgets.
2. **GOLD annotation at 15 prepared packages.** Recruit named, verifiable
   reviewers; independent double annotation + adjudication + agreement
   statistics. Until then GOLD=0 in every product.
3. **Native 10 m validation labels.** Prioritize small patches (<0.1–0.5 ha),
   boundary transects and presence/absence within the same footprints. This
   is the only way to turn the R3 directional optical gain and boundary
   metrics into valid claims.
4. **Prospective freeze.** Membership, protocol, thresholds and analysis code
   frozen before label read; persistent consumption ledger from day one.
   Execution integrity: preserve raw transcripts, log aggregate-metric
   computation points, and use a single gated attempt with explicit
   plumbing-bug handling that cannot expose results.

**Exit gate:** an independent cohort with documented historical purity and
enough positive support for the predeclared primary endpoint.

## 3. Workstream P1 — Geographic failure mechanisms and adaptation

1. Finish and publish LOPO/LOEO/N2S/S2N/few-shot results with per-fold
   support, cluster CIs and threshold provenance.
2. Pre-register a bounded mechanism study on the southern failure:
   phenology/tide, observation quality, sensor pairing offsets (now
   recoverable), label-source semantics, positive support, patch-size
   distribution, calibration. Use matched contrasts and report
   associations, not causal claims.
3. Few-shot adaptation with **new, independent** support units only; never
   adapt on consumed confirmation or blocked cohort labels. Compare against
   optical-only and abstention baselines.
4. Domain-support/quality features for routing; leave-one-region-out model
   selection inside development data only.

**Exit gate:** identify at least one interventions with a replicated,
geographically held-out benefit; otherwise document the failure as
DATA_BOUND to labels/domain coverage.

## 4. Workstream P1 — Modality-robust deployment without architecture theater

1. Implement the minimal partial-SAR-coverage experiment identified by the
   modality decision (spatial masks at several coverage fractions, ≥1 seed
   only if the decision cannot be made from existing artifacts).
2. Evaluate the policy table: fusion / dedicated optical / abstain, with
   selective risk–coverage, calibration and per-region breakdown.
3. Only if a controlled arm shows a gain, add availability masks or dropout
   to V8; Phase VIII evidence says neither is justified yet.
4. Treat SAR validity/QA as an explicit input contract; never feed zeros as
   if they were valid observations.

**Exit gate:** a deployment policy with known coverage–risk tradeoffs and no
silent missing-modality collapse.

## 5. Workstream P1/P2 — Native-resolution V8, bounded

1. Compare the 30 m context expert, native optical expert and any gated
   combination under identical geographic footprints and physically
   meaningful metric tolerances.
2. Investigate why native fusion (R4) underperformed 30 m fusion: S1
   reprojection/registration, effective SAR resolution (~20 m posting vs
   spacing), normalization-domain shift, or optimization. One targeted,
   predeclared contrast at a time.
3. Report object recall by physical patch area, boundary F1 at ±10/20/30/60 m,
   minimum detectable patch size **only where reference quality permits**,
   registration error, VRAM and throughput.
4. No claim of 10 m species accuracy until P0 labels exist. No artificial
   upsampled ground truth.

**Exit gate:** V8 expert accepted only against simple controls on a
predeclared endpoint and independent geography.

## 6. Workstream P2 — Temporal representation, now unblocked at small scale

The schema gap is fixed: actual sensing times exist for 2055/2055 products,
with S1−S2 offsets median 2.30 d. Feasible next steps, in order:

1. Date-aware pairing/offset diagnostics as a covariate in geographic
   analysis (no architecture change).
2. A small controlled prototype of observation-date encoding / irregular
   interval sampling over 1–3 same-year observations, using the recovered
   provenance extension and frozen registries.
3. Multi-observation seasonal fusion only where multiple valid observations
   and supervision align; do not invent multi-year labels.
4. Dense time series, cross-year/decade transfer and temporal foundation
   models remain DATA_BOUND to labels and acquisition.

**Exit gate:** improvement over the fixed single-date composite on
held-out geography, not merely a plausible encoder.

## 7. Workstream P2 — Atlas, international evidence and ecological analysis

1. Update Atlas only with accepted results: regional performance, coverage,
   uncertainty, missing-modality and native-resolution caveats.
2. Keep three layers visually distinct: reference products, model
   predictions, independently confirmed ecological evidence.
3. Continue Jiangsu/Shanghai/Zhejiang/Fujian/Guangdong/Guangxi/Chongming/
   Jiuduansha and international (SF Bay, native US Atlantic) evidence
   acquisition; generic marsh never symbolized as confirmed Spartina.
4. Management case studies remain uncontrolled before–after descriptions;
   no causal eradication claims without a defensible design.

## 8. Explicit non-goals / prohibitions carried forward

- No large-scale foundation-model pretraining without separate Owner
  authorization and a compute/data feasibility review.
- No Reserve access, consumed-cohort reuse, or inference on proposed
  confirmation cohorts before their gates.
- No PR #22 merge, paper submission, purchase, or QA relaxation.
- No deletion/overwrite of historical runs; preserve failed attempts and
  quarantined artifacts with their identities.
- No claim that lower variance equals higher mean, that p=0.0625 is
  significance, or that agreement with CMSA-family products is species
  accuracy.

## 9. Suggested sequencing

```text
P0 independent labels/new geography ──┐
P1 geo mechanism + few-shot ──────────┼─> prospective confirmation ─> V8 acceptance
P1 modality routing/abstention ──────┤
P1 native optical vs fusion diagnosis┘
P2 temporal small prototypes / Atlas continue in parallel, non-blocking
```

The program should not begin a Phase IX model matrix until the independent
truth path is funded and the Phase VIII final audit closes.
