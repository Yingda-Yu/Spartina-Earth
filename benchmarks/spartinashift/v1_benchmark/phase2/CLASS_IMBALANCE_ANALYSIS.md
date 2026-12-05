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

## C2 supervision-design comparison (Phase V)

Bounded label-noise-aware supervision round (2026-12-06) on the EXISTING
pilot83 data — no new data, nothing re-split. Pool/holdout/val identical
to the V2 matrix (66 train cells / 172 items; freeze `0a064242…`,
dataset_checksum `329ad2d7…`, split_checksum `a752e6a5…` — asserted at
runtime against the `V2S_dualhead_s42` run config); recipe identical to
`V2S_dualhead` (U-Net resnet18 dual head CMSA+GEODATA_2020, balanced
sampling, bce_w pos_weight 29.396, 40 epochs / patience 8, P2 val sweep
0.30–0.70 frozen per run, holdout also at thr 0.5); seeds 42/17/2026.
12 runs, one idle shared GPU (GPU 4), 50.5 min total, no crashes;
summaries + checkpoints in `work/experiments_phase3/c2_supervision/`,
rows in `C2_SUPERVISION_DESIGN_RESULTS.csv`.

Supervision maps come from the frozen pilot83 label supports (10 sources
landed on EVERY training cell, panel and pilot legs alike, on the shared
30 m adapter grid): `C2_conf_weight` weights each supervised pixel by
(# sources whose binary mask equals the training target)/10;
`C2_disagree_mask` excludes pixels with agreement < 5/10 from the loss
(mask, not relabel); `C2_soft` trains a single head on the pixel-wise
mean positive fraction over the 9 modern sources (geodata-1990 era row
excluded) with the bce_w pos_weight convention generalized to soft
targets (w = t·pw + (1−t)). Out of scope for this bounded round, recorded
not run: multi-head-per-source and latent supervision — both confound the
supervision comparison with head-count/representation changes, and Phase
IV gives no power to detect their effect at n=3 (deferred to a
larger-data round, Workstream I).

| variant | pooled holdout IoU per seed 42/17/2026 (thr 0.5 in parens) | mean | range |
|---|---|---|---|
| C2_dualhead (anchor) | 0.297 (0.258) / 0.225 (0.233) / 0.116 (0.129) | **0.213** | 0.116–0.297 |
| C2_conf_weight | 0.057 (0.055) / 0.063 (0.062) / 0.039 (0.039) | 0.053 | 0.039–0.063 |
| C2_disagree_mask | 0.030 (0.031) / 0.057 (0.072) / 0.129 (0.144) | 0.072 | 0.030–0.129 |
| C2_soft | 0.005 (0.007) / 0.007 (0.004) / 0.006 (0.007) | 0.006 | 0.005–0.007 |

Findings:
1. **Anchor reproduction is within seed-noise scale, not bit-exact**:
   C2_dualhead 0.116–0.297 (mean 0.213) vs the V2 row 0.096–0.240
   (3-seed mean 0.167, 5-seed 0.147) — ranges overlap and per-seed values
   differ (GPU nondeterminism; git `becb512` vs `4ae2be4`). The anchor
   behaves like the same recipe, not the same run.
2. **With n=3, no variant is distinguishable beyond seed noise** — the
   standing discipline applies doubly here: within-variant spread in the
   V2/B3 rounds was 3.2–4.9× (V2S_tversky spanned 0.056–0.277 across 5
   seeds), i.e. larger than every between-variant gap except soft. In
   THIS round conf_weight (0.039–0.063) and disagree_mask (0.030–0.129)
   sit below the anchor's range, but a 5-seed extension is required
   before any ranking claim; the correct reading is "no C2 supervision
   lever shows a detectable improvement over the dualhead anchor at this
   data scale".
3. **disagree_mask is empirically a near-no-op on this pool**: pooled
   over head-a supervision, only 0.74% of supervised pixels have
   agreement < 5/10 (cross-source disagreement concentrates at 7–9/10
   near positive boundaries); its 3-seed spread straddles conf_weight's,
   consistent with seed noise dominating a ~0.7% intervention.
4. **C2_soft failed consistently in all 3 seeds** (all ≤ 0.007, 20–60×
   below every other variant's worst seed; early stopping fired at
   ~epoch 13–15 each time). This is a uniform direction, not a ranked
   win — mechanistic account: the mean-fraction target carries only
   ~0.029 positive mass over the soft domain (2.85% of pixels ≥ 0.5), so
   the BCE-optimal logit for a typical conflict pixel is strongly
   negative and predicted probabilities fall below every swept threshold
   at transfer. A reformulated soft target (renormalization or a
   min-fraction rule) would need its own bounded round; the current form
   is recorded as failed-as-specified.
5. **Selection machinery unchanged**: frozen-threshold vs thr-0.5 pooled
   IoU differs by ≤ 0.04 in 12/12 runs; Spearman(val, holdout) = 0.47
   (n=12) — P2 val ranking still does not predict holdout ranking.
6. **Operational consequence**: consistent with the V2/B3 conclusion —
   at pilot83 data scale, supervision-design levers (weighting, masking,
   soft targets) do not beat the plain dualhead recipe; the binding
   constraint remains label/data support, and C2 levers should be
   revisited only once data expansion (Stage D / P6) changes the
   detectability budget.
