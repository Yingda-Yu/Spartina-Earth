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

## V2 baseline matrix — executed (2026-12-03, post-pilot expanded pool)

The "READY_FOR_DESIGN" matrix above was executed as `phase3_v2_baseline.py`
(commit `4ae2be4`): {bce_w control, Tversky FN0.7/FP0.3} × {single head,
L03 dual-head CMSA+GEODATA_2020} × seeds 42/17/2026 on the fixed-holdout
scaling universe (66 train-eligible cells, panel+panel-pilot mixed;
identical frozen 16-cell holdout, `freeze_sha256 0a064242…`; thresholds
frozen per run on the 3 positive P2 val cells, sweep 0.30–0.70).
Results: `phase2/V2_BASELINE_RESULTS.csv`; runs in
`work/experiments_phase3/v2_baseline/`.

| variant | pooled holdout IoU per seed (42/17/2026) | mean | median |
|---|---|---|---|
| V2S_bce_w | 0.172 / 0.034 / 0.154 | 0.120 | 0.155 |
| V2S_tversky | 0.133 / 0.277 / 0.056 | 0.155 | 0.133 |
| V2S_dualhead | 0.240 / 0.096 / 0.165 | **0.167** | 0.165 |
| V2S_dualhead_tversky | 0.135 / 0.085 / 0.210 | 0.143 | 0.135 |

Findings:
1. **No variant effect survives seed noise (n=3).** Mean spread across
   variants is 0.047 while within-variant seed spread is 0.12–0.24 —
   seed instability remains the dominant error term, exactly as in the
   B-series and the scaling round.
2. **Dual-head (L03) has the highest mean and the tightest range**
   (0.096–0.240); it is the only variant whose three seeds all land in
   a band the others only reach with an outlier. Tversky alone produces
   the best single run (0.277, frozen thr 0.7) but the worst floor
   (0.056). The combination is NOT better than either component.
3. **Threshold freezing is nearly a no-op here**: pooled IoU at the
   frozen threshold differs from thr=0.5 by ≤0.02 in 11/12 runs — the
   0.30–0.70 sweep on 3 val cells does not buy transfer.
4. **Selection is still unreliable**: Spearman(val, holdout) = 0.43
   (n=12) — P2 val ranking does not predict holdout ranking; the
   val-frozen threshold cannot be trusted to pick the best seed.
5. **Pool expansion lifted everything**: every variant's best seed
   (0.17–0.28) exceeds the B-series best on the 24-unit pool
   (holdout 0.063) by ~3–4×, consistent with §4.2 of
   DATASET_SCALING_ANALYSIS.md — data, not recipe, moved transfer —
   but the absolute level (~0.15±0.07) remains far below deployment
   requirements, so the binding constraint stays data support
   (Stage D / P6 pretrain), not architecture or loss.

## B3 — 5-seed stability extension (2026-12-04, Phase IV)

Seeds 7 and 123 added to the two most informative variants (dualhead,
Tversky) on the identical frozen universe/holdout
(dataset_checksum `329ad2d7…`, split_checksum `a752e6a5…`, freeze
`0a064242…`); rows appended to `V2_BASELINE_RESULTS.csv` (16 total).

| variant | pooled holdout IoU per seed (42/17/2026/7/123) | 5-seed mean | range |
|---|---|---|---|
| V2S_dualhead | 0.240 / 0.096 / 0.165 / 0.161 / 0.074 | **0.147** | 0.074–0.240 |
| V2S_tversky | 0.133 / 0.277 / 0.056 / 0.066 / 0.203 | **0.147** | 0.056–0.277 |

Findings:
1. **At n=5 the variant effect no longer stands out**: the 3-seed ordering
   (dualhead 0.167 > tversky 0.155) collapses to a 0.0003 difference in
   means. The apparent dualhead advantage was seed-luck, not a recipe
   effect. **Correction (Phase V P0): equal 5-seed means do NOT establish
   statistical equivalence** — with per-variant spread of 3.2–4.9× and
   n=5, no formal equivalence test is powered here; the correct reading is
   "no variant distinguishable from another AT THIS DATA SCALE", which is
   evidence of low detectability, not of equivalence.
2. Seed spread (3.2–4.9× within variant) remains the dominant error term;
   best single run is still tversky s17 = 0.277, worst tversky s2026 = 0.056.
3. Val-selected thresholds moved between seeds (0.4–0.7) with no
   correlation to holdout outcome — consistent with Spearman(val,holdout)
   ≈ 0.43 from the 12-run matrix; threshold selection remains unreliable.
4. Consequence for SpartinaFM V4 decision: recipe levers (loss/head) are
   not distinguishable at pilot scale — **correction (Phase V P0): the
   evidence supports PRIORITIZING data expansion, it does not establish
   data as the only possible improvement mechanism.** Larger training
   pools are the lever with demonstrated effect (scaling round), but
   recipe/resolution/representation levers were only tested at a data
   scale too small to detect their effect; they may re-emerge once data
   support increases (see Workstream I hypotheses H1–H8).
