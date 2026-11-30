# CLASS IMBALANCE / HARD-NEGATIVE ANALYSIS (Phase III P1-4)

Data: `CLASS_IMBALANCE_RESULTS.csv` (6 runs, seed 42, git sha e38b11b).
Harness: `phase3_imbalance.py`; run provenance in
`work/experiments_phase3/imbalance/<variant>/summary.json` (config,
dataset/split checksums, per-epoch history). Task ID_S2_CMSA2020; train
pool EXCLUDES the top-2 positive cells (CNA10K-R00406-C00143,
CNA10K-R00292-C00145; 57% of pooled train positives) — those two cells
are the held-out transfer probe at the validation-frozen threshold.
8,132 train positive px in the reduced pool. No test contact, no
Reserve access.

Note on comparability: the holdout here (top-2 positive cells) is
harder than the scaling study's holdouts and the numbers are NOT
cross-table comparable to `DATASET_SCALING_RESULTS.csv`; comparisons
are within this table only.

## 1. Results

| Variant | pos_weight / loss | val IoU (sel) | thr | holdout IoU (pooled) |
|---|---|---|---|---|
| B01_bce_w (Phase II default) | 500 | 0.057 | 0.40 | 0.0002 |
| B02_bce_w100 | 100 | 0.066 | 0.35 | **0.045** |
| B03_bce_now | 1 | 0.026 | 0.45 | 0.020 |
| B04_focal (γ=2, α scaled) | 500 | 0.048 | 0.70 | 0.010 |
| B05_hardneg (pixel top-K mining) | 1 | 0.048 | 0.30 | 0.000 |
| **B06_tversky (FN 0.7 / FP 0.3)** | — | **0.080** | 0.70 | **0.063** |

## 2. Findings

**F1 — Aggressive reweighting maximizes in-pool fit and destroys
transfer.** pos_weight = 500 (B01) and focal@500 (B04) fit the training
distribution hardest and transfer worst (0.0002 / 0.010). Reducing the
weight to 100 (B02) slightly improves val IoU AND lifts holdout IoU by
>200× (0.0002 → 0.045). Under domain shift, the optimal class prior is
NOT the training prior; overcorrecting imbalance overfits the source
distribution.

**F2 — Tversky (recall-favoring) is the new best recipe on both
criteria.** B06 beats the Phase II default on val (0.080 vs 0.057) and
on holdout (0.063 vs 0.0002). Penalizing FN 2.3× more than FP is a
softer, geometry-aware way to handle the same imbalance — it avoids
the per-pixel logit inflation that pw=500 induces. Recommendation: make
Tversky the Phase III default and re-validate in the V2 recipe matrix.

**F3 — Hard-negative pixel mining fails here.** B05 transfers at 0.000.
Mechanistic reading: the "hardest" negatives under label disagreement
are exactly the ambiguous px near patch edges / mudflat transitions
where sources disagree (see `LABEL_AGREEMENT_GEODATA/
patch_size_disagreement.csv`) — mining concentrates training on
label-noise maxima. Hard mining is contraindicated for this task at
this label quality.

**F4 — Loss-family ordering replicates the L-series pattern.** The
strategy that wins is the one that does not force the model to fully
trust the training distribution (B06 tversky, B02 moderate weight),
echoing L04/L05 (disagreement-tolerant supervision transfers best to
CM-SSM). Across two independent experiment families, the same
principle emerges: **under support scarcity + source disagreement +
shift, supervise softly.**

## 3. Operational recommendation for V2

Default recipe update (pre-registered for the V2 baseline matrix):
U-Net / **Tversky (FN 0.7, FP 0.3, p=0.75)** / balanced obs sampling /
validation-frozen threshold sweep 0.30–0.70. Weighted-BCE pw=100 is the
fallback when a BCE-based comparator is required. pos_weight=500 and
hard-negative mining are retired from the default path (retained as
recorded ablation rows).
