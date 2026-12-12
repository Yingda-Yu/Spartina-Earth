# PHASE VIII FINAL SCIENTIFIC REPORT
## Confirmatory outcome, V7 scaling, native-resolution representation, geographic transfer and execution reliability

**Status: FINAL for the authorized Phase VIII workstream (2026-12-10).**
PR #22 remains OPEN and unmerged. No large-scale foundation-model
pretraining, Reserve access, consumed-cohort reuse, purchase, submission or
paper claim occurred. Every number below is tied to an executed artifact;
negative results and protocol deviations are stated explicitly.

---

## 1. Executive summary

Phase VIII changes the research picture in five important ways.

1. **The frozen reference model does not generalize at the exploratory
   level to the never-read 26-unit cohort.** Pooled IoU at the preregistered
   0.40 threshold is **0.0819 (95% cluster bootstrap CI 0.0097–0.1347)**,
   versus 0.13282 on the exploratory 16-cell holdout. Geography dominates:
   Jiangsu 0.166, most other provinces near zero, South China Sea ~0.0003.
   At threshold 0.50 IoU collapses to 0.000. This measures **agreement with
   frozen CMSA-family reference products**, not independently verified
   species accuracy; GOLD remains 0.
2. **The confirmatory execution was not a single pristine attempt.**
   Attempt 2 computed per-item and pooled metrics before a bootstrap
   KeyError; raw terminal logs are missing, so operator exposure is
   **UNKNOWN_BOUNDED** and disclosure is required. Final numbers, hashes and
   bootstrap CIs reproduce exactly, but the earlier "before any aggregation"
   wording and the "single clean execution" framing are withdrawn/corrected
   by the integrity addendum.
3. **V7-B is not a demonstrated scaling or mean-performance winner.**
   86/86 expected scaling jobs are complete and independently recomputed.
   B's base-5 mean IoU is 0.0948/0.1830/0.1094/0.1043 at k=50/100/150/200;
   the k=100 all-10 mean is 0.1564. B−E at k=100 n=10 is +0.0199 (p=1.0);
   B−D reverses from +0.0487 at k=100 to −0.1610 at k=200. Mean superiority,
   reduced variance, data efficiency and a scaling law are **not
   supported**. Separately, under geographic transfer B has a modest,
   inconsistent paired edge over U-Net (+0.0323, 21/30), while absolute
   transfer IoU (~0.068 fold mean) remains near the confirmatory level.
4. **SAR and native resolution both require conditional conclusions.**
   Spatially aligned SAR beats permuted SAR 5/5 (+0.1344, p=0.0625), so a
   spatial-information contribution is directionally supported at the n=5
   ceiling. Yet current V7-B is critically brittle to missing SAR
   (0.1830→0.0017), and dropout/availability-flag prototypes do not solve
   it. Native 10 m optical improves the matched 4ch/A4 contrast vs 30 m
   V7A (+0.0357, 5/5), but smallest-patch recall does not improve and native
   **fusion** is worse than 30 m V7B (−0.0784, 0/5). There is no valid 10 m
   species ground truth, so no 10 m boundary accuracy is claimed.
5. **Independent confirmation capacity is now a binding constraint.**
   The 25-unit successor proposal is blocked by historical train/test use;
   strict historical + 2 km transitive-cluster exclusion leaves only **3
   eligible cells**, all inside that unconsumed proposal (0 if zero overlap
   with v1 is required). The existing scouting universe cannot supply a
   defensible 25-unit successor. New geography/labels or an explicit Owner
   acceptance of lower power is required.

**V8 decision:** authorize a bounded, falsifiable **native-optical + 30 m
fusion dual-expert with deterministic quality gate/abstention** research
line; do not authorize foundation-model pretraining, a unified missing-
modality architecture, or a production replacement. The dual-expert idea is
justified as a hypothesis by complementary failure modes, not by a
demonstrated combination gain.

---

## 2. P0 scientific integrity audit (Phase VII)

The independent audit **PASSED** the Phase VII artifact chain with three
WARN-level disclosures:

- 25/25 checkpoints present; SHA-256 inventory established (none had been
  recorded originally); configs and dataset freeze identities consistent.
- Train/holdout/stage_d/Reserve spatial isolation recomputed: zero
  intersections; normalization from train pool only; A4 pool-exact `pw_rec`
  and fixed point p*=0.5 recomputed for every seed; loss implementation
  matches its description.
- 25/25 prediction sets (36 tifs each), confusion counts and pooled IoU
  reproduced from saved GeoTIFFs with |ΔIoU| < 1e-9.
- **V7-B 0.183049 ± 0.023663** (sd ddof=1) independently reproduced.
- Paired conclusions unchanged: B−E superiority NOT_DISTINGUISHABLE on the
  original seeds (2/5, p=1.0); the variance advantage was a seed-set
  observation, not a general property (see §4).
- WARN: S1/S2 pairing dates were derivable but not recorded per run; the
  fusion-vs-S2-leg eval-mask domain differs on 0.035% of pixels / 1 item /
  0 positive pixels; reused-run provenance must remain explicit.

Evidence: `PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md` (+ machine-readable
audit static JSON). This audit certifies execution integrity, not
ecological accuracy.

---

## 3. Confirmatory evaluation and its execution addendum

### 3.1 Preserved result

| metric @ thr 0.40 | value |
|---|---|
| pooled IoU | **0.08190** (CI 0.00970–0.13470) |
| F1 | 0.15139 (CI 0.0192–0.2374) |
| precision / recall | 0.09375 / 0.39302 |
| TP / FP / FN (30 m px) | 27,389 / 264,750 / 42,299 |
| usable units | 25/26 (1 pre-declared missing; 0 exclusions) |
| items | 62/62 |

Secondary threshold 0.50: IoU 0.000, 5 positive pixels, 69,688 FN.
Regional pattern: Jiangsu 0.166 (2 units); Shandong 0.019, Zhejiang 0.013,
Hebei 0.008, Tianjin/Guangxi 0.000, Fujian 0.040, Guangdong 0.0003, South
China Sea 0.0003. Support Q4 IoU 0.109 vs Q1–Q3 near zero; precision 0.094
vs recall 0.393 indicates diffuse over-prediction relative to the reference.

### 3.2 Integrity qualification (must travel with every citation)

`CONFIRMATORY_EXECUTION_INTEGRITY_ADDENDUM.md` establishes:

- attempt 1: read at least one sample label, then crashed at normalization
  stat unpacking before inference;
- attempt 2: completed all 62 CPU inferences and computed per-item **and
  pooled** metrics, then crashed at bootstrap TP-suffix lookup; no metric
  was printed or persisted, but original terminal transcripts are missing,
  so operator exposure cannot be excluded;
- attempt 3: completed and wrote the final result;
- F7 is literally triggered (code changed after label access and before
  result persistence), and F5's whole-cohort grid-equality assertion was
  not implemented (partial checks only);
- both fixes were plumbing-only and did not alter checkpoint, thresholds,
  cohort, exclusions, metrics or bootstrap; final RESULTS.json SHA-256
  `3c43ec56…af146` matches the consumption ledger and all CIs recompute
  from the per-item CSV.

**Interpretation:** the numeric result remains the preregistered frozen-
checkpoint measurement and is reproducible; the execution-history claim is
downgraded from "single clean execution" to "completed protocol with
disclosed exposure/process deviations". The cohort is **CONSUMED_CONFIRMATORY**
and may not be used for selection, tuning, calibration or another
confirmation.

---

## 4. V7 scaling: complete, but no scaling or superiority law

### 4.1 Accounting

86 logical jobs: 71 new OK + 15 reused/verified Phase VII k=100; 0 missing,
0 failed, 0 quarantined. All have config, checkpoint, history, metrics OK,
36 prediction tifs and per-item rows. IoU rebuilt from TP/FP/FN for 86/86
(max error 0) and from saved GeoTIFFs for 24 runs (max Δ 0). Cohort nesting
is fully nested; k=200 is feasible (189–192 matched units/seed). Spatial
cells, ecological clusters and provinces are reported separately; the
bootstrap in this study is over **cells**, not ecological clusters or
provinces.

### 4.2 Headline means (base five seeds)

| arm | k50 | k100 | k150 | k200 |
|---|---|---|---|---|
| V7-B | 0.0948 ± 0.0276 | 0.1830 ± 0.0237 | 0.1094 ± 0.0687 | 0.1043 ± 0.0502 |
| V7-D | 0.1273 ± 0.0422 | 0.1343 ± 0.0296 | 0.1352 ± 0.0951 | **0.2653 ± 0.0980** |
| V7-E | 0.0439 ± 0.0352 | 0.1631 ± 0.1097 | 0.0827 ± 0.0582 | 0.1353 ± 0.0948 |

At k=100 with all ten paired seeds: B 0.1564 ± 0.0639, E 0.1365 ± 0.0863.
Paired B−E +0.0199 (4/6, Wilcoxon p=1.0); B−D +0.0487 (5/0, p=0.0625) at
k100 but **−0.1610 (1/4, p=0.125)** at k200. B's adjacent-k changes:
100−50 +0.0883 (5/5, p=0.0625), 150−100 −0.0736 (0/5, p=0.0625),
200−150 −0.0052 (p=1.0).

### 4.3 Four separate verdicts

- **Mean improvement/retention:** NOT_SUPPORTED generally; one directional
  B>D at k100 does not survive k200, and B≈E at n=10.
- **Reduced variance:** NOT_SUPPORTED; B's SD grows with the extra seeds and
  varies non-monotonically with k.
- **Data efficiency:** NOT_ESTABLISHED; no monotone curve and no predeclared
  target performance for "efficiency".
- **Geographic generalization:** NOT_TESTED by this design (see §6).

Variance decomposition at k100 (2 cohort seeds × 5 init seeds, complete for
B and E) is descriptive: B clipped shares cohort 5.5% / initialization
76.4% / residual 18.0%; E's raw components are negative and clip to
0/0/100, which must not be read as "no initialization effect".

No scaling law is claimed. D's k200 jump is an exploratory finding requiring
independent geographic confirmation, not a new default architecture.

---

## 5. SAR information and temporal/missing-modality prototypes

### 5.1 SAR

At identical C5 6ch capacity (2,477,921 params) and A4 supervision:

- actual SAR vs **spatially permuted** SAR (marginals preserved <1.2e-7;
  spatial correlation 0.471→0.145): **+0.1344 IoU, 5/5, exact p=0.0625**;
- actual vs zeroed SAR: +0.0607, 4/5, p=0.1875;
- threshold 0.50 actual vs permuted: +0.1641, p=0.0625.

The spatial-alignment contrast supports a real SAR contribution beyond
architecture/input-distribution effects, at the n=5 significance ceiling on
an exploratory holdout. It does **not** reach confirmatory status and does
not prove every region benefits.

### 5.2 Missing modality and temporal prototypes

35 runs (5 seeds each) plus reused T0:

- T3: test-time SAR removal from V7-B **0.1830→0.0017** (5/5).
- T1 dropout: full-input 0.1443 (worse than T0, p=1.0), missing-SAR 0.0179.
- T2 availability flag: full 0.1162, missing-SAR 0.0294 (still far below
  with-SAR).
- T5B trained 3-slot seasonal stack 0.0294 vs T5A inference late fusion
  0.1513 (0/5); T5A does not beat the fixed single-season rule 0.1272
  (p=1.0).

**No component meets the bar for permanent V7 inclusion.** T4 irregular
intervals was initially DATA_BOUND because the registry schema lacked
dates; that conclusion changed after provenance recovery (§9).

### 5.3 Deployment decision

A deterministic quality gate is justified: valid SAR → fusion; missing or
invalid SAR → dedicated optical-only V7A or abstain; both unsupported →
abstain. A learned confidence router is **not** validated: ECE is
background-dominated and confidence-ranked item retention gives non-
monotone item-IoU risk/coverage. Partial spatial SAR coverage remains
NOT_RUN; a one-seed, no-retraining inference request is filed but not
executed. See `MODALITY_AWARE_INFERENCE_DECISION.md`.

---

## 6. Geographic generalization (93/93 runs)

Design: cluster-disjoint LOPO (9 provinces), LOEO (4 coastal segments),
N2S/S2N transfers and k=1/3/5 few-shot adaptation; V7-B/V7-E × seeds
{42,17}, V7-D seed 42 for LOPO; identical 6ch+A4 and P2-val-frozen
thresholds; evaluation on all matched dev-queue units of the held-out
region (SILVER labels). Consumed confirmation, Reserve and proposed cohorts
untouched.

- **Absolute transfer is low:** fold-mean IoU across completed geographic
  folds **0.0680**, same order as confirmed 0.0819.
- **LOPO:** B fold mean 0.0896 vs E 0.0494; Shandong B 0.2708 vs Hebei
  0.0011; Guangdong 0.0256, Tianjin 0.0283.
- **LOEO:** B 0.0858 vs E 0.0553; Yellow Sea favors E (0.0625 vs 0.0867),
  Bohai favors B (0.1169 vs 0.0336).
- **Directions:** N2S B 0.0573/E 0.0238; S2N B 0.0534/E **0.0889**.
- **Paired:** B−E +0.0323 over 30 fold×seed comparisons (21/30 wins); LOPO
  +0.0405 (14/18), LOEO +0.0305 (5/8), N2S +0.0335 (2/2), S2N −0.0355
  (0/2). This is a modest, inconsistent edge, not general superiority.
- **Few-shot:** mixed and not comparable across k because remaining-unit
  eval sets shrink. N2S-B k5 0.0188 vs k0 0.0224; S2N-B k5 0.0893 vs k0
  0.0473; S2N-E k5 0.0759 vs k0 0.1118.
- **Thresholds:** best-in-0.30–0.70 sweep gains median only 0.0041 (max
  0.0634) across 69 folds; threshold miscalibration is not the main cause.

Mechanism candidates (support scarcity, label semantics, phenology/tide,
observation conditions, effective resolution, calibration) remain
confounded hypotheses. No causal southern-failure claim is made.

---

## 7. Native-resolution representation (R2/R3/R4 + reused controls)

Data audit: all staged S2 is native 10 m (305 S2-bearing cells, one grid per
cell); S1 has 10 m **pixel spacing** but ~20×22 m actual GRD resolution;
registration ≤2 px at 10 m posting; R4 gate open. A4 soft maps are 30 m
constructs nearest-lifted for native training; no native 10 m supervision
exists. CM-SSM 10 m is excluded by license.

Primary evaluation reprojects native probabilities to the unchanged 30 m
reference grid; secondary native-grid scores are explicitly WEAK
evaluation against lifted labels.

| contrast | result | verdict |
|---|---|---|
| R3 native optical C5+A4 vs V7A 30 m optical (4ch/A4 matched) | IoU30 +0.0357, 5/5, p=0.0625; F1 +0.0615 | directional native-input benefit |
| R3 smallest <0.1 ha object recall vs V7A | +0.0031, sign-mixed, p=1.0 | no small-patch gain demonstrated |
| R4 native 6ch fusion vs V7B 30 m fusion | IoU30 −0.0784, 0/5, p=0.0625 (0.1047 vs 0.1830) | native fusion worse in this pipeline |
| R2 A1 vs R3 A4 at native grid | −0.0450, 0/5, p=0.0625 | A4 direction also holds at native grid |

Boundary tolerances: ±1 px = ±30 m in the primary protocol and ±10 m in the
secondary native protocol; they are not directly comparable. Minimum
detectable patch size cannot be validly refined below the 30 m reference
floor (~1–1.1 pixels for <0.1 ha); a valid answer requires independent 10 m
field/UAV/expert labels. Area estimates remain agreement-with-reference,
not verified area.

**V8 implication:** native optical merits a bounded expert; native fusion
does not automatically replace the 30 m context expert. Investigate S1
reprojection/registration and domain normalization before drawing a broad
"resolution" conclusion.

---

## 8. Temporal provenance recovery

The temporal report's "0/414 date fields" was a **schema omission**, not
missing temporal information:

- 414/414 pilot manifests contain `system:time_start` or scene-time epoch;
  **2055/2055** products recovered overall; dev queue 1046/1046; V7
  five-seed training union 850 products/425 pairs; holdout 72/72 products
  (36/36 pairs); val 6/6.
- Dates are classified as ACTUAL sensing time at millisecond field
  precision where present; nominal year and export timestamp are kept
  separate. Frozen registries unchanged; `TEMPORAL_PROVENANCE_EXTENSION_V1.csv`
  is the versioned extension with source paths and checksums.
- S1−S2 absolute offsets: dev median 2.30 d, max 6.70 d; holdout median
  2.30 d, max 7.30 d.

Irregular-date encoding and date-aware pairing diagnostics are now feasible
for 1–3 same-year observations; dense sequences, multi-year labels and
cross-decade temporal pretraining remain DATA_BOUND. No temporal
architecture experiment was automatically launched.

---

## 9. GOLD, annotation readiness and confirmation-cohort exhaustion

- **GOLD=0**, 15/15 annotation packages preserved, reviewer fields UNKNOWN;
  no fabricated expert or approval. Documentary species evidence remains
  necessary but insufficient for label promotion.
- v1 successor (25 units/16 clusters): geometry/disjointness checks 58/58
  PASS (min protected distance 9.77 km), but **acceptance FAIL**:
  R00391-C00132 has historical training use, R00413-C00121 historical test
  use, and R00331-C00150/R00391-C00132/R00413-C00121 have label-support
  lineage. v1 stays PROPOSED_FROZEN and unread, preserved unchanged.
- v2 strict reconstruction: **3 units/3 clusters**
  (R00217-C00054, R00220-C00058, R00236-C00089), all from the unconsumed v1
  proposal; original protected union 351, historical union 368 (48 outside
  original), 191 positive-free cells excluded by transitive component;
  min distances 10.46 km to original protected, ≥38.53 km inter-cluster.
  Zero overlap with v1 leaves **0**. Verdict:
  INSUFFICIENT_ELIGIBLE_UNIVERSE. No rule was relaxed to manufacture 25.

Owner options: new geography/acquisition under a separate budget decision,
smaller prospective cohort with explicitly reduced power, or independent
GOLD labels at new sites. Until then V8 has no valid large confirmation
surface beyond the consumed cohort (which cannot be reused) and the sealed
Reserve (which remains inaccessible).

---

## 10. Atlas and international research

Atlas VIII (commit bf77a0e) contains 11 professional multi-layer panels for
six provinces, M3/M4 management cases, SF Bay DATA_BOUND context and native
US Atlantic presence evidence. Every prediction carries
"MODEL PREDICTION — NOT CONFIRMED AREA"; reference products are labelled
SILVER, observation coverage and absence are distinguished, and management
trajectories carry uncontrolled-before-after caveats. The final accepted-
results overlay must add the confirmatory/scaling/geo/native/modality
findings; no map presents generic salt marsh as confirmed *S. alterniflora*
or predicted area as verified area.

---

## 11. Scheduler reliability and artifact preservation

A unified stdlib scheduler now provides the twelve requested properties:
persistent queue, atomic GPU lease, single-instance lock, process start-tick
identity, heartbeat/lease expiry, safe stale recovery, fair workstream
round-robin, persistent state transitions, checkpoint-aware eval recovery,
detached-daemon continuation, explicit resource checks and append-only
fsync'd ledger. **11/11 recovery tests PASS** (crash, duplicate launch,
stale claim, interrupted training, eval failure, GPU contention, agent
timeout, pid mismatch, fairness, persistence, ledger).

Production incidents are disclosed rather than hidden: the first
non-detached daemon died with its shell; a self-claim recovery race could
requeue a just-finished job; unavailable start ticks contributed to one
duplicate Zhejiang launch; a dependency deadlock initially blocked all
few-shot jobs; and retry accounting conflated daemon interruption with
training failure. All were fixed, ledgered and regression-tested. Final
queue: **31/31 jobs SUCCEEDED**, no pending/running Phase VIII recovery jobs
at report time. GPU 0 was never used by the scheduler; GPUs 1–3 only,
≥4096 MiB free at launch, ≤3 concurrent GPU runs; foreign jobs were never
signalled.

**R4 artifact loss:** code order proves attempt-1 saved its checkpoint and
exported predictions before the scoring crash, but none of those artifacts
survive in the repository work tree (work-tree loss confirmed; global
deletion-vs-movement/outside-search verdict UNKNOWN_BOUNDED). Five
scoring-crash logs survive. Attempt 2 is complete for all seeds with
SHA-256 and 36 tifs/run; no attempt-1 metric was reused. Future large
matrices must pass the end-to-end smoke gate (training → ckpt → prediction →
fusion-id resolution → evaluation → report) and preserve failed dirs before
retry.

---

## 12. Claim-strength summary (answers to the Owner's questions)

| Question | Evidence-led answer |
|---|---|
| Does V7-B improve mean performance or primarily stability? | **Neither is established after replication.** The original 5 seeds suggested lower variance; all 10 k100 seeds and scaling tiers do not support a general mean or variance advantage. Under geographic transfer it has a small inconsistent paired edge over U-Net. |
| Does aligned SAR contribute reproducible information? | **Directionally yes at the n=5 ceiling:** actual > permuted 5/5 (+0.1344, p=0.0625), with marginals controlled. Not confirmatory and not a universal regional claim. |
| Is SAR availability a hard operational dependency? | **For the current V7-B checkpoint, yes:** missing-SAR inference collapses to 0.0017. Dropout/flags did not mitigate it adequately. A QA gate and optical/abstain fallback are required. |
| Does native-resolution input improve small-patch recognition? | **Not demonstrated.** Native optical improves the matched aggregate-IoU contrast, but <0.1 ha object recall is unchanged and valid 10 m labels are absent. Native fusion is worse than 30 m fusion. |
| What explains the geographic gap? | Geography/positive support and label/observation shifts are implicated descriptively; threshold calibration explains little (median sweep gain 0.0041). No causal mechanism proven. |
| Is a dual-expert architecture justified? | **As a falsifiable bounded hypothesis only.** Complementary failure modes motivate it; no gated combination gain has been demonstrated. Drop it if it cannot beat the better single expert on held-out geography. |
| Can temporal provenance be recovered? | **Yes, from local manifests:** 2055/2055 products with actual sensing times; schema had omitted them. Dense/multi-year observations still do not exist. |
| What remains blocked by GOLD=0? | Independent species accuracy, valid native 10 m object/boundary claims, ecological area verification, reviewer agreement, and any claim that the confirmed reference-product agreement is truth. |

The full claim-by-claim status is in `SCIENTIFIC_CLAIM_REGISTRY_V3.csv`
(67 rows: V2 preserved/revised + 27 Phase VIII entries).

---

## 13. Limitations and negative-results register

1. Exploratory holdout and dev geographic folds use SILVER labels; cell
   bootstrap is not ecological-cluster/province generalization.
2. n=5 per architecture cell gives a minimum exact two-sided p=0.0625;
   "not significant" is NOT equivalence or absence.
3. Few-shot evaluation sets change with k; k=0 references are not strictly
   comparable. Threshold sweeps on transfer eval are diagnostics only.
4. Native 10 m evaluation is weak supervision against lifted 30 m labels;
   boundary tolerances differ by grid and are not interchangeable.
5. Confirmatory exposure is UNKNOWN_BOUNDED and F7/F5 deviations stand in
   the historical record.
6. R4 attempt-1 artifacts are lost; one duplicate ZJ launch occurred during
   scheduler hardening; both are disclosed and ledgered.
7. Cohort v1 is blocked and v2 is insufficient; no independent confirmation
   cohort currently meets the original design.
8. GOLD=0, international presence-only data are not species maps, and
   management before-after trajectories are not causal estimates.
9. No large-scale pretraining was run; no conclusion about foundation-model
   scaling is licensed by this phase.

---

## 14. Reproducibility index

| Workstream | Primary artifacts |
|---|---|
| Phase VII audit | `PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md` |
| Confirmatory | `CONFIRMATORY_EVALUATION_FINAL_REPORT.md`, `..._RESULTS.json`, `CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json`, `CONFIRMATORY_EXECUTION_INTEGRITY_ADDENDUM.md`, `CONFIRMATORY_ATTEMPT_TIMELINE.json` |
| Scaling | `V7_SCALING_SCIENTIFIC_REPORT.md`, `V7_SCALING_RESULTS.csv`, `V7_SCALING_RUN_RECONCILIATION.json`, `V7_SCALING_PREDICTION_RECOMPUTE.json` |
| SAR | `V7_SAR_INFORMATION_ABLATION_REPORT.md`, `V7_SAR_ABLATION_RESULTS.csv` |
| Native | `NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md`, `NATIVE_RESOLUTION_RESULTS.csv`, `native_res_REGISTRATION_AUDIT.json` |
| Geographic | `V7_GEOGRAPHIC_GENERALIZATION_REPORT.md`, `V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv`, `GEO_STATS.json` |
| Temporal | `V7_TEMPORAL_AND_MISSING_MODALITY_REPORT.md`, `V7_TEMPORAL_MODALITY_RESULTS.csv`, `TEMPORAL_PROVENANCE_RECOVERY_REPORT.md`, `TEMPORAL_PROVENANCE_EXTENSION_V1.csv` |
| Modality policy | `MODALITY_AWARE_INFERENCE_DECISION.md`, `MODALITY_ROUTING_RESULTS.csv`, `MODALITY_ROUTING_BY_REGION.csv` |
| GOLD/cohorts | `GOLD_PHASE_VIII_PROGRESS.md`, `V7_CONFIRMATION_COHORT_FINAL_VERIFICATION.json`, `..._V2_VERIFICATION.json`, `..._V2_PROTOCOL_ADDENDUM.md` |
| Scheduler/R4 | `EXPERIMENT_SCHEDULER_RELIABILITY_REPORT.md`, `EXPERIMENT_RECOVERY_TEST_RESULTS.json`, `R4_FAILURE_AND_RECOVERY_AUDIT.md`, `R4_ARTIFACT_AUDIT.json` |
| Atlas | `PHASE_VIII_ATLAS_INTERNATIONAL_REPORT.md`, `atlas_phase_viii/`, `docs/atlas/ATLAS_DASHBOARD_PHASE_VIII.html` |
| Synthesis | `SCIENTIFIC_CLAIM_REGISTRY_V3.csv`, `SPARTINAFM_V8_ARCHITECTURE_DECISION.md`, `PHASE_IX_RESEARCH_ROADMAP.md`, `MASTER_EXECUTION_STATUS.md` |

All paths are under `benchmarks/spartinashift/v1_benchmark/phase2/` unless
already repo-root qualified; large run artifacts remain under
`work/experiments_phase3/` with manifests/summaries tracked in Git and
bytes outside it.

## 15. Closure conditions met / Owner decisions requested

**Met:** all planned compute workstreams reached terminal states; actual
counts reconciled; failed/quarantined/lost artifacts disclosed; scheduler
tested and operational; protected sets respected; final claim registry and
V8 decision produced; no duplicate completed training.

**Requested Owner decisions (not executed without approval):**

1. New geography/acquisition for an independent confirmation cohort and
   GOLD-grade native-resolution labels; any spend beyond authorized caps.
2. Whether to accept a smaller prospective confirmation cohort with reduced
   power if new acquisition is not approved.
3. Authorization for the bounded V8 dual-expert/gated prototype matrix and
   the one-seed partial-SAR inference test (small-scale only).
4. No decision to merge PR #22 or submit a paper is requested or implied.
