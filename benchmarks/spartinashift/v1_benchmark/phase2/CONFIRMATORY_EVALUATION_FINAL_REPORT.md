# CONFIRMATORY EVALUATION FINAL REPORT — 26-unit stage_d_eval cohort

**Verdict: CONFIRMATION_EXECUTED.** 2026-12-09, one-time gated execution of
the frozen preregistration
(`CONFIRMATORY_EVALUATION_PREREGISTRATION.md`). Cohort status is now
**CONSUMED_CONFIRMATORY** (`CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json`).

## Execution integrity

- Checkpoint `B_unet_k200_clu_s7_20261207`, SHA-256 `50c18825…86fda` — VERIFIED
  at execution. No substitution. Thresholds 0.40 (primary) / 0.50 (secondary)
  exactly as preregistered; no threshold optimization; no post-result
  exclusion (25/26 usable, 1 missing unit reported, 0 exclusions).
- Three execution attempts, all documented in the consumption ledger:
  attempts 1-2 crashed on implementation (plumbing) bugs BEFORE any result
  was persisted or any confirmatory metric was observed — attempt 1 before
  inference, attempt 2 after all 62 deterministic CPU inferences but before
  aggregation. Both fixes change key plumbing only; all frozen semantics
  (preprocessing recipe, bootstrap design, metrics) unchanged. Attempt 3
  completed and is the single preregistered result.
- Label audit: 2,073 raster opens logged; 124 confirmation-unit label opens,
  ALL inside the gated path; zero outside-gate access.
- Residual floors: GPU never used (CPU-only by design); sealed Reserve never
  touched; exploratory 16-cell holdout untouched by this run.

## Preregistered primary result

**Pooled IoU @ frozen threshold 0.40 = 0.0819**
(95% spatial-cluster bootstrap CI **[0.0097, 0.1347]**; 23 clusters;
10,000 resamples, seed 20261208).

| metric @0.40 | value |
|---|---|
| IoU | 0.08190 (CI 0.0097–0.1347) |
| F1 | 0.15139 (CI 0.0192–0.2374) |
| Precision | 0.09375 |
| Recall | 0.39302 |
| TP / FP / FN (30 m px) | 27,389 / 264,750 / 42,299 |

Secondary threshold 0.50: **IoU 0.000** — the checkpoint emits almost no
probability above 0.5 on this cohort (5 positive pixels total, 69,688 FN).
The model's probability mass is concentrated below 0.5 on unseen geography:
a miscalibration/low-confidence signature, NOT an eval failure (frozen-thr
detections exist and are evaluated above).

## Interpretation (stated exactly as preregistered semantics allow)

1. **The exploratory 16-cell holdout IoU (0.13282) did NOT carry over.** The
   confirmatory point estimate is 0.0819, with a CI whose upper bound
   (0.1347) barely reaches the exploratory point estimate. The preregistered
   expectation set on exploratory evidence was optimistic; this is the
   strongest evidence yet for the Phase V finding that cross-region
   generalization is poor — now on a never-read cohort, under a frozen
   protocol, with no researcher degree of freedom.
2. **Geography dominates the result.** Per-province pooled IoU @0.40:
   Jiangsu 0.166 (2 units, YELLOW_SEA) ≈ exploratory level; Shandong 0.019,
   Zhejiang 0.013, Hebei 0.008, Tianjin/Guangxi 0.000, Fujian 0.040,
   Guangdong 0.0003, SOUTH_CHINA_SEA segment 0.0003. By segment:
   YELLOW_SEA 0.166 > EAST_CHINA_SEA 0.021 > BOHAI_YELLOW 0.016 >
   SOUTH_CHINA_SEA 0.0003. The single unit `CNA10K-R00368-C00141` (Jiangsu)
   contributes the large majority of all TP.
3. **Support stratification:** only the largest positive-support quartile
   performs (Q4 IoU 0.109, recall 0.433); Q1-Q3 are near zero
   (0.010 / 0.017 / 0.0004). Small-patch detection collapses on unseen
   regions — consistent with the Phase VI small-patch findings.
4. **What was measured:** agreement between the frozen model and the FROZEN
   REFERENCE PRODUCTS (CMSA-family labels) on unseen spatial units. This is
   NOT independently verified species accuracy — GOLD remains zero
   (GOLD_PHASE_VIII_PROGRESS.md). If the reference products carry
   regional biases, this result measures agreement-with-reference, not
   ecological truth.
5. **Precision (0.094) vs recall (0.393):** the model over-predicts Spartina
   relative to the reference on this cohort — 264,750 FP at 30 m. Under the
   fixed threshold regime the failure mode is diffuse over-detection outside
   the training geography, not missed patches.

## Honest-rejection conditions (F1–F7)

None triggered: registry/queue/checkpoint checksums verified, grid equality
asserted on all evaluated units, 62/62 items evaluated, missing unit
handled by the frozen missing-data policy, no threshold sweep, no
exclusion after results.

## Cohort consumption

The 26 units are **consumed** — prohibited for any future model selection,
threshold tuning, calibration, or second confirmation. The designated
successor is the Phase VIII PROPOSED_FROZEN 25-unit cohort
(`V7_INDEPENDENT_CONFIRMATION_COHORT_PROTOCOL.md`, disjointness machine-
verified, labels unread).

## Files

- `work/experiments_phase3/phase6_confirmatory_eval/RESULTS.json` (sha256
  3c43ec56…af146) + `RESULTS.csv` (62 rows, per-item) + `LABEL_ACCESS_AUDIT.json`
- Copies: `CONFIRMATORY_EVALUATION_RESULTS.json` (this directory)
- Ledger: `CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json` (this directory)
