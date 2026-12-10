# SPARTINAFM GAP ANALYSIS V2 (Phase II P3)

Date: 2026-11-30. Supersedes the Phase I `SPARTINAFM_GAP_ANALYSIS.md` interpretation. This re-execution follows the pre-registered decision options A–F; the decision below is evidence-bound, not preference-bound.

## 1. Evidence base (all measured in Phase II, artifacts on disk)

| Evidence | Result | Artifact |
|---|---|---|
| Data pipeline audit | Alignment, band schema, label encodings, metric code all verified correct; Phase I results independently recomputed 84/84 | `PHASE_I_RESULT_INTEGRITY_AUDIT.md`, `INDEPENDENT_METRIC_VERIFICATION.md` |
| Label support | Only 10/29 dev cells have any positive; pooled train positives 8.5k px (0.249%); 40/61 obs zero-positive; test cells hold 120 positive px total | `LABEL_SEMANTICS_MATRIX.csv`, `POSITIVE_PIXEL_RETENTION.csv` |
| Learning capability | Oracle 1.0; single-obs overfit 0.897; single-cell 0.94; multi-cell in-pool ~0.52 | `CONTROLLED_LEARNING_RESULTS.csv` |
| Cross-cell generalization | Holdout positive cells IoU 0.0004–0.019 at k=2/4/8; Phase I checkpoint positive-cell IoU ≤ 0.253 on val | same |
| Spectral separability | Held-out AP 0.065 (base rate 3.1%), AUC 0.629; NDVI shift 1.17 | `work/experiments_phase2/R06_spectral_separability/` |
| Label-source disagreement | Cross-source Jaccard 0.27–0.29; CMSA self-drift 0.714 | `LABEL_DISAGREEMENT_REPORT.md` |
| Foundation models | FM01 AnySat frozen-encoder results (this phase); FM02/FM03 compatibility recorded | `FOUNDATION_MODEL_RESULTS.csv`, `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv` |

## 2. Decision against options A–F

- **A. DATA_PIPELINE_LIMITATION — REJECTED as primary.** The pipeline is correct; rebuilding it would change nothing material (proven by audit + independent evaluator).
- **B. LABEL_QUALITY_LIMITATION — PARTIALLY SUPPORTED.** Not "labels are wrong" but: label *support* is structurally insufficient for the declared benchmark task (RC-1/RC-2), and label *sources* disagree so strongly (Jaccard ≈ 0.28) that any single-source evaluation is source-contingent. Label quality limits *interpretation* and *support*, and the two failure modes are distinct.
- **C. INSUFFICIENT_TRAINING_SUPPORT — STRONGLY SUPPORTED.** 0.249% positives over 10 cells cannot support a 43-run benchmark of spatial-transfer models. This is the dominant, measured cause (RC-2 + RC-3): models learn (R01/R03) but do not transfer across cells (R04), and R06 shows the per-pixel signal is weak to begin with.
- **D. EXISTING_FOUNDATION_MODEL_SUFFICIENT — NOT SUPPORTED on current evidence.** FM01 results (see §3) do not show frozen EO representations closing the transfer gap on this support regime; fairness caveats (degraded S2 input, 30 m upsampling) limit the strength of this statement.
- **E. REPRODUCIBLE_REPRESENTATION_GAP — NOT ESTABLISHED.** Before claiming that Spartina requires a dedicated representation, the positive-support problem must be fixed (more labeled cells with independent evidence). With 10 positive cells, no representation claim is identifiable: the confound (support starvation vs representation gap) cannot be separated at this sample size.
- **F. AMBIGUOUS — applies to the residual question only** (does a better representation exist that would transfer?) — recorded as an open question, not a decision.

**DECISION: C (INSUFFICIENT_TRAINING_SUPPORT), with B as a co-limiting factor. SpartinaFM 架构立项不启动** — the original research gate for E is not met. The next scientific step is label support expansion (GOLD new candidates, independent evidence acquisition) and only then a re-run of the gap analysis.

## 3. FM01 AnySat evidence summary (measured, `FOUNDATION_MODEL_RESULTS.csv`)

Frozen AnySat base encoder (768-d patch features, 30 m analysis grid), development-data-only tuning, val positive-cell R00344-C00157:

| Variant | Probe pooled IoU | Probe AP | Probe recall (best obs) | Seg head pooled IoU |
|---|---|---|---|---|
| s1_asc (full-compat S1) | 0.0112 | 0.0352 | 773/1001 (77%) | 0.0 (collapsed) |
| s2_degraded (4/10 bands) | 0.0316 | 0.0280 | 832/1001 (83%) | 0.0 (collapsed) |

Reading: frozen EO representations **do contain Spartina-detective signal** (recall up to 83% on the positive validation cell — better recall than the Phase I scratch U-Net at frozen threshold), but the linear probes cannot separate positives from background (AP ≈ base rate), and the small seg heads did not converge under the same imbalance regime (0.0). Against the re-scored Phase I U-Net (positive-cell IoU up to 0.253, precision up to 0.44), AnySat probes do **not** close the transfer gap. Fairness caveats recorded: degraded S2 input, 30 m→10 m pixel replication, single-date input, probe-only heads. This measured evidence backs the §2 verdict for D (not supported) and keeps E unestablished.

## 4. What would change this decision

- ≥30 dev cells with independent (non-CMSA/GEODATA) positive evidence → C revisitable.
- A frozen EO representation reaching positive-cell IoU ≥ 2× the scratch U-Net on spatially disjoint development cells with matched cohorts → D/E revisitable.
- Demonstration that the label-source disagreement itself is the transfer barrier (prediction follows one source) → B upgraded to primary.
