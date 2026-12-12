# EVALUATION INDEPENDENCE FRAMEWORK (Phase II P1-C)

Date: 2026-11-30. Governs every Phase II experiment. Companion to `ZERO_IOU_ROOT_CAUSE_REPORT.md`.

## 1. Data-tier assignments (unchanged splits, explicit status)

| Tier | Cells | Status in Phase II |
|---|---|---|
| Development training | 24 train-pool cells | Free use: diagnostics, learning recovery, ablations, FM adapters |
| Development validation | R00198-C00039, R00344-C00157 | Free use: model selection, thresholds, early stopping. **R00198 has zero positives in every source; R00344 is the only positive-bearing val cell** |
| Previously evaluated test | R00243-C00104, R00341-C00157, R00437-C00147 | Phase I results were inspected (Owner-known). Test is **NOT** treated as untouched confirmatory evidence. Phase II may report historical/exploratory comparisons on it, clearly labelled `PREVIOUSLY_EVALUATED_TEST`. No tuning, no model selection, no threshold choice on it |
| Sealed Reserve | 24 cells (frozen JSON) | **Never read. Not used for anything** (including GOLD candidacy conflicts, which block by cell-id membership only) |

## 2. Rules Phase II commits to

1. All diagnostics, learning recovery (R-series), sampling/loss/threshold ablations (P1-A) and FM probes (P1-B) operate on development train/validation only.
2. Threshold selection uses development validation probabilities only (per-run frozen thresholds recorded). Fixed 0.5 and validation-selected thresholds are both reported where informative.
3. `PREVIOUSLY_EVALUATED_TEST` numbers are quoted only from (a) the Phase I summaries, (b) re-scoring of Phase I checkpoints (R05 — no retraining, frozen threshold), or (c) new runs evaluated once at a frozen threshold, labelled as exploratory, never as confirmation.
4. Any future confirmatory claim (e.g. "configuration X transfers") requires a new sealed evaluation — separate Owner approval, ideally on Reserve or newly acquired non-panel data (GOLD new candidates).
5. Every formal run records Run ID, git SHA, dataset checksum, split checksum, configuration, checkpoint, actual metrics, execution log (`work/experiments_phase2/*/summary.json`).

## 3. Interpretation consequences

- Phase I test IoU ≈ 0 numbers (already inspected) are reinterpreted by P0: with 2/3 test cells zero-positive, the test denominator offers no headroom (perfect-predictor arithmetic in the root-cause report). They therefore cannot support any domain-shift claim, and Phase II does not use them to support any claim.
- Positive-cell IoU is the primary in-domain metric; pixel-pooled and cell-macro are co-reported with the pooling caveat from `INDEPENDENT_METRIC_VERIFICATION.md`.
- The benchmark's next confirmatory round is deferred until GOLD new candidates or Reserve release provide an untouched denominator.
