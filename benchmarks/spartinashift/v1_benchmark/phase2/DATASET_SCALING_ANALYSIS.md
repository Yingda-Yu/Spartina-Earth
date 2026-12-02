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
