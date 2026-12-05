# DATASET SCALING ANALYSIS (Phase III P1-3)

Data: `DATASET_SCALING_RESULTS.csv` (12 rows: 9 OK + 3 DATA_BOUND rows
for k = 10/20/50/100/200 collapsed into the k>9 rows). Harness:
`phase3_scaling.py`; run provenance in
`work/experiments_phase3/scaling/<run_id>/summary.json` (git sha
e38b11b, dataset + split checksums per run, seeds 42/17/2026). Recipe:
Phase II best (U-Net / weighted BCE / balanced sampling / 40 epochs /
patience 8), dev-val-only threshold and model selection, zero test
contact.

## 1. Design and its honest limits

The benchmark's dev train pool contains exactly **9 positive-bearing
cells**, so the executable range of the positive-cell scaling curve is
k = 2/4/8 only (cells ranked by descending positive-pixel count). Two
structural confounds must be stated up front:

1. **The holdout set changes with k** (7 → 5 → 1 cells). This is not a
   pure learning curve over a fixed evaluation set; each k measures
   transfer to a *different, shrinking* pool.
2. **Training composition changes with k** (cells ranked by support:
   k=2 = 12,969 pos px, k=4 = 19,752, k=8 = 22,657 — the top-2 cells
   already hold 57% of all positive pixels).

Both confounds argue for reading the table as "transfer from the
best-supported subset", not as a monotone scaling law.

## 2. Results

| k | pos px (train) | holdout cells | holdout pooled IoU (s42/s17/s2026) | best val pos-cell IoU (range) |
|---|---|---|---|---|
| 2 | 12,969 | 7 | **0.070 / 0.066 / 0.070** | 0.074–0.079 |
| 4 | 19,752 | 5 | 0.000 / 0.000 / 0.008 | 0.053–0.123 |
| 8 | 22,657 | 1 | 0.000 / 0.000 / 0.000 | 0.032–0.068 |
| 10, 20, 50, 100, 200 | — | — | DATA_BOUND_NOT_RUN | — |

## 3. Findings

**F1 — No scaling benefit is observable within the executable range.**
Holding anything fixed is impossible by design (§1), but the headline
is robust: adding positive-bearing cells from 2 → 8 does not improve
held-out-cell transfer (best case 0.070 at k=2; 0.008 at best
elsewhere), and in-pool validation IoU stays flat (0.03–0.12)
regardless of k. If support size were the binding constraint *at this
marginal scale*, k=8 (22.7K positive px, 8 cells) should measurably
beat k=2. It does not.

**F2 — The measurement is stable; the level is the problem.** At k=2
the three seeds land within ±0.003 of each other (0.066–0.070) — seed
noise cannot explain the gap between in-pool val (~0.08) and
transfer (~0.07 at best, ~0 elsewhere). This replicates the Phase II
conclusion (R01/R03 learn, R04 does not transfer) with a cleaner
controlled design.

**F3 — In-pool validation overestimates readiness by an order of
magnitude at some k.** k=4 s2026: val 0.123 vs holdout 0.008 (15×).
Any V2 benchmark design must select models on spatially disjoint
holdout positive cells, not on the in-pool validation split — this is
now a measured requirement, not a precaution.

**F4 — The top-2 cells dominate the positive support.** 57% of all
train positives live in 2 cells (R00406-C00143, R00292-C00145). The
k=2 configuration — two provinces' worth of support — is also the
best transfer configuration, suggesting diversity of the holdout,
not raw pixel count, drives what little transfer exists.

**F5 — The decisive experiments are data-bound, and the data are
prepared.** k = 10 requires a 10th positive cell (dev pool has 9);
k = 20/50/100/200 require the Owner-approved pilot acquisition. The
83-unit × 498-product pilot manifest
(`datasets/spartinaset/SPARTINASET_ACQUISITION_MANIFEST.json`,
PREPARED_NOT_SUBMITTED) is exactly the instrument to move past this
bound; on approval, k = 20+ becomes executable and the true scaling
curve (fixed holdout design, §4) can be measured.

## 4. Required design for the post-pilot scaling round

To remove the §1 confounds: fix a holdout cohort of positive cells
(e.g., 20% of available units, spatially disjoint with the standing
buffer rule), scale only the training subset (k = 5/10/20/50/100/200),
and report pooled + per-cell IoU on the frozen holdout for every k.
This design is pre-registered here so the post-pilot rerun is not
post-hoc.

## 5. Bottom line

Within everything the frozen data can answer, **support expansion
beyond the dev pool — not more training on the existing pool — is the
only untested lever**, and the pilot manifest is ready pending Owner
approval. This directly feeds `SPARTINAFM_GAP_ANALYSIS_V3.md` §4.

## 4.1 V2 realization record (2026-12-03, post-pilot)

The §4 design was implemented as pre-registered in
`phase3_fixed_holdout_scaling.py` (commit `bc0bddf`), on top of the landed
pilot-83 acquisition (414/414 QA PASS; registry V2 pool P7_PILOT83_LANDED).

- **Freeze**: `work/experiments_phase3/scaling_v2/holdout_freeze.json`,
  freeze seed 2026, holdout fraction 20%,
  `freeze_sha256 = 0a064242f1562381…` — written BEFORE any training run
  and anchored into every run summary. Universe changes are refused at
  runtime (checksum assert).
- **Universe** (82 positive-bearing cells, CMSA_2020 binary semantics,
  byte-checked): 9 panel P1 cells + 73 pilot cells (of 80 pilot cells
  with landed S2; item pool = positive-bearing products only, matching
  the phase-3 convention). 208 items, 709,100 positive pixels total.
- **Holdout**: 16 cells, identical for every k.
- **Train-eligible**: 66 cells → k = 5/10/20/50 reachable; **k = 100/200
  DATA_BOUND_NOT_RUN** (recorded, never fabricated).
- **Recipe**: unet / bce_w / balanced sampling; train-pool-only
  normalization + pos_weight; early stopping on the 3 positive P2 val
  cells; fixed 0.5 threshold (same convention as the phase-3 curve);
  seeds 42/17/2026.
- **Spatial isolation**: universe cells are distinct 10 km grid cells
  (min inter-pool center distance 9.84 km per registry V2 leakage
  audit); the 250 m buffer rule is satisfied by construction. Holdout
  cells are disjoint from every training subset at every k by the frozen
  cell-level split. No P3/P4/P5 contact; P2 used for early stopping only.
- **Correction (Phase V P0): spatial cells are not automatically
  independent ecological sites.** A 10 km CNA cell is an acquisition
  and evaluation tile; adjacent/contiguous cells may belong to the same
  continuous marsh system (e.g. Yancheng-type complexes tracked via
  `complex_id` in the spatial-support report), so "k cells" overstates
  the count of independent ecological sites wherever cells share one
  patch system. Grid-level isolation prevents pixel leakage but NOT
  ecological-site duplication. Phase V scaling (B1) therefore reports
  both cell counts and independent ecological-site-cluster counts, and
  site-cluster bootstrap CIs replace naive cell bootstrap.

## 4.2 V2 fixed-holdout results (2026-12-03, k = 5/10/20/50 × 3 seeds)

Runs: `work/experiments_phase3/scaling_v2/FHS_*` (resumable summaries);
table: `phase2/DATASET_SCALING_V2_RESULTS.csv`; freeze archived at
`phase2/DATASET_SCALING_V2_HOLDOUT_FREEZE.json` (sha256 `0a064242…`).

| k | pooled holdout IoU per seed (42/17/2026) | mean | median |
|---|---|---|---|
| 5 | 0.086 / 0.023 / 0.050 | 0.053 | 0.050 |
| 10 | 0.090 / 0.120 / 0.159 | 0.123 | 0.120 |
| 20 | 0.067 / 0.100 / 0.089 | 0.085 | 0.089 |
| 50 | 0.051 / 0.234 / 0.068 | 0.117 | 0.068 |
| 100 / 200 | DATA_BOUND_NOT_RUN (66 train-eligible cells) | — | — |

Findings (honest, pre-registered evaluation at thr 0.5):
1. **No in-range scaling signal.** Means across k = 5→50 (0.053, 0.123,
   0.085, 0.117) are non-monotonic and every adjacent gap is smaller than
   the within-k seed spread (e.g. k=50 range 0.051–0.234, 4.6×). More
   positive cells alone — from 24-unit pools to the 66-cell pilot+panel
   pool — does NOT lift pooled transfer beyond seed noise.
2. **Seed instability is the dominant error term**, consistent with the
   §2 pre-pilot curve; the best single run (k=50 s17, 0.234) is an
   outlier, not a trend.
3. **Val/holdout agreement changes with pool width**: at k=5 the P2 val
   cohort overestimates holdout 5.4× (§1 pathology persists at tiny
   pools); at k≥10 the ratio is ~1.0× — the P2 cells stop being
   optimistic once training spans ≥10 cells across provinces. Selection
   on P2 val is therefore defensible for k≥10 but never a substitute for
   the frozen holdout.
4. **k ≥ 100 remains DATA_BOUND** at 66 train-eligible positive cells.
   The scaling question above k=50 cannot be answered by the pilot;
   it requires Stage D acquisition expansion or the P6 pretrain pool —
   recorded as the standing data lever (feeds SPARTINAFM_GAP_ANALYSIS_V3 §5).
5. Recipe unchanged (unet / bce_w / balanced); recipe-level gains are
   orthogonal and are being measured by the V2 baseline matrix
   (`phase3_v2_baseline.py`, same 16-cell frozen holdout).
