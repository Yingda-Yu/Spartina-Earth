# Multi-Source Label Science — P5 Scientific Report

Stage: phase5 P5 (multi-source label science on the expanded SpartinaSet cohort)
Branch: `reboot/spartina-earth-m2-7-repair` · Generated: 2026-12-08 (UTC timestamps in run records)
Inputs: `TRAINING_QUEUE_V3.json` (document_checksum `e6e336f6`, 227 dev units) · frozen 16-cell holdout (`0a064242`) · P2 val threshold sweep 0.30–0.70 · preserved C2/C3 artifacts (never modified)
Runner: `scripts/benchmarks/spartinashift/run_phase5_p5_multisource.py` (reuses `run_phase5_b_scaling` machinery via import; C2 run dirs untouched)

---

## 1. Source-agreement analysis (Phase 1, CPU, full census — no sampling)

All 227 dev units were scanned; for each unit, CMSA_2020 and GEODATA_2020 label
supports were reprojected onto the SAME shared 30 m analysis grid, so per-pixel
comparisons are aligned by construction (`SOURCE_AGREEMENT_UNITS.csv`,
`SOURCE_AGREEMENT_SUMMARY.json`, figure `MULTISOURCE_LABEL_FIGURES/FIG_SOURCE_AGREEMENT_227UNITS.png`).

### 1.1 Observation-process metadata (why the sources differ by design)

| property | CMSA_2020 | GEODATA_2020 |
|---|---|---|
| product kind | POSITIVE_POLYGONS (vector → 30 m raster) | BINARY_RASTER |
| positive rule | polygon gridcode == 2 | raster class 1 (互花米草) |
| gridcode/nodata 0/255 | burned UNKNOWN (`UNKNOWN_GRIDCODE_ZERO_TODO_VERIFY`) | file nodata + outside data window = UNKNOWN |
| background semantics | finite fraction ≤ 0 → WEAK background (no verified negatives) | in-window non-positive = PURE_NEGATIVE, **WEAK** (product documents no verified-negative class) |
| nominal resolution / year | 30 m / 2020 | 30 m / 2020 |

Same nominal year and nominal support; the differences are **observation-process**
differences (a vector positive-only product vs a binary raster product with
different UNKNOWN geometry), not resolution differences. Neither source provides
verified negatives (frozen repo semantics).

### 1.2 Pooled per-pixel agreement on the shared binary-valid domain

Shared binary-valid domain (both sources simultaneously binary-valid): 32,495,888 px.

| | GEODATA pos | GEODATA neg |
|---|---|---|
| **CMSA pos** | 336,320 px = 302.7 km² | 199,932 px = 180.0 km² |
| **CMSA neg** | 116,802 px = 105.1 km² | 31,842,834 px |

- **Positive Jaccard (pooled): 0.515** — the sources overlap on barely half the positive support.
- **Contradiction (one source positive, the other negative, both valid): 285.1 km² = 48.5 % of all shared positive pixels.**
- Asymmetric precision: CMSA-positive is only 62.7 % precise against GEODATA-positive; GEODATA-positive is 74.2 % precise against CMSA-positive.
- **One-sided coverage is strongly asymmetric**: GEODATA marks 46.27 km² positive where CMSA is *not binary-valid* (CMSA unknown/mixed window), while CMSA marks only 0.026 km² positive where GEODATA is not valid. GEODATA's valid domain strictly subsumes almost all of CMSA's.
- Positive-support totals: CMSA 482.6 km² vs GEODATA 454.1 km² (pilot leg 287.7/263.1; stage-D leg 195.0/191.0) — near balance in aggregate, but the balance hides massive spatial disagreement (next point).

### 1.3 Per-unit and regional heterogeneity

- Per-unit positive Jaccard: median 0.304 (p10 = 0.000, p90 = 0.699; n = 213 units with ≥1 shared positive).
- 32 units carry **zero** CMSA_2020 positives; 34 carry zero GEODATA_2020 positives (positive-support availability, not just file presence, is unit-dependent).
- By coastal segment (pooled): Yellow Sea Jaccard 0.581 (contradiction 26.5 % of pos px), Bohai/Yellow 0.483 (34.8 %), East China Sea 0.441 (38.8 %), **South China Sea 0.145 (contradiction 74.7 % of pos px)**.
- By province: Jiangsu 0.65, Fujian 0.62 (highest agreement); Guangxi 0.13, Guangdong 0.23, Hebei 0.18 (lowest).
- Interpretation: the two 2020 "silver" products observe a shared latent Spartina distribution through genuinely different observation processes; in the southern segments the disagreement dominates the agreement, so any supervision that forces BOTH sources' negatives onto one head is forcing contradictory labels on ~half the positive-adjacent pixel mass.

### 1.4 Cross-source disagreement predicts holdout error (pre-registered analysis)

Per holdout cell (16 cells, 36 positive-bearing products; frozen thresholds of each run), mean per-cell IoU of the A1/A2 runs vs cell-level agreement covariates (`P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json`):

| run | vs positive Jaccard | vs contradiction share | vs geo-pos-not-cmsa-valid km² |
|---|---|---|---|
| A1 s42 | r = 0.804, perm-p = 0.000 (ρ 0.786) | r = −0.733, perm-p = 0.00015 | r = 0.447, p = 0.073 |
| A1 s17 | r = 0.661, perm-p = 0.0017 | r = −0.591, perm-p = 0.0056 | r = 0.157, p = 0.51 |
| A2 s42 | r = 0.409, p = 0.118 (ρ 0.576, p 0.019) | r = −0.407 (ρ −0.576) | r = 0.034 |
| A2 s17 | r = 0.654, p = 0.0024 | r = −0.556, p = 0.0096 | r = 0.31 |

Cells where the two sources agree most are precisely the cells where models
trained on either source perform best; the single-source (A1) correlation is
stronger than the dual-head (A2) one. This is the empirical case for testing
source-specific observation semantics (A3): the error structure is
disagreement-driven, and A2's loss forces each head to absorb the other
source's positives as negatives.

### 1.5 UNKNOWN-pixel handling sensitivity (pre-registered analysis)

Re-scoring the saved frozen-threshold predictions of every run under two
protocols — `unknown-excluded` (repo standard: mask = EO-valid & binary-valid)
vs `unknown-as-background` (all EO-valid label==255 pixels, i.e. mixed or
unknown per `binary_label`, pulled in as label 0):

| run | IoU unknown-excluded | IoU unknown-as-background | Δ |
|---|---|---|---|
| A1 s42 | 0.0892 | 0.0872 | −0.0020 |
| A1 s17 | 0.0488 | 0.0483 | −0.0005 |
| A2 s42 | 0.0073 | 0.0073 | −0.0000 |
| A2 s17 | 0.0355 | 0.0353 | −0.0002 |

All frozen-threshold conclusions are robust to the UNKNOWN protocol
(ΔIoU ≤ 0.002); the same computation is repeated for A3/A4 in §3.5.

---

## 2. Why soft supervision collapsed — mechanism synthesis (from preserved C2/C3, verified numerically)

Preserved evidence: `C2_SUPERVISION_DESIGN_RESULTS.csv` (12 runs, untouched),
`C3_SOFT_RESCORE_SUMMARY.{csv,json}` (inference-only re-score), C2_soft_s42
`summary.json` pool stats. Verification script:
`scripts/benchmarks/spartinashift/p5_collapse_mechanism.py` (no training, no GPU).

**The mechanism is a calibration mismatch, and it is now verified exactly.**

1. C2_soft supervision: soft target t = pixel-wise mean positive fraction over
   the 9 "modern" sources (geodata-1990 excluded), loss = weighted BCE with
   per-pixel weight w = t·pw + (1−t), pw = 31.267 (the binary-domain
   n_neg/n_pos, NOT recalibrated to the soft mass).
2. Pool statistics: E[t] = 0.029184 (mean over ALL 21,058,795 supervised px —
   consensus background included), E[t²]/E[t] ≈ 0.65.
3. The pooled weighted-BCE convex optimum (calibration point) is
   p\* = E[w·t] / (E[w·t] + E[w·(1−t)]). With the recorded stats and
   pw = 31.267: **p\* = 0.3204** (matches the C3 recorded ≈0.32).
   The discount is quadratic in t: because w(t) multiplies t per pixel, the
   gradient mass of positive-ish pixels scales as E[t²], not E[t] — a 30×
   linear swamping hypothesis is refuted; the real fixed point sits at 0.32,
   i.e. the very bottom edge of the frozen 0.30–0.70 threshold grid.
4. Consequence: the model's predicted-probability mass concentrates around
   0.32 while the holdout positive prior is ~1.25 %; every frozen threshold
   ≥0.30 sits at/above the informative region, producing FP-dominated maps
   (IoU ≤ 0.012 at all frozen points). The C3 inference-only re-score
   confirms directionality: IoU peaks BELOW the frozen grid (thr 0.05–0.10)
   for all 3 seeds — but even at best thresholds soft runs are genuinely weak
   (IoU 0.009–0.016), so there is no hidden win, and the consensus-target
   diagnostic (Δ ≤ +0.0005) rules out an eval-label artifact.
5. What a disagreement-aware alternative must fix, and what C3 authorised:
   the single minimal retrain is **pw recalibration** — solve the same fixed
   point for p\* = 0.5: pw = (1 − 3E[t] + 2E[t²]) / (2E[t²] − E[t]).
   On the C3 recorded stats this gives **pw = 108.55** (the C3 estimate ≈104
   corresponds to E[t²]/E[t] = 0.6567 — same formula, pool-exact E[t²] was
   never recorded; `p5_paired.py`/tests reproduce pw = 103.95 under the 0.6567
   ratio). A4 executes exactly this on the P5 k=100 pool with the pool-exact
   value recorded (§3). Anything beyond this (new loss families, target
   redefinitions) is forbidden by the Owner's no-loss-zoo rule.

Additional recorded C2 design flaws (NOT collapse causes, by design):
pw not recalibrated on soft mass; threshold grid not soft-calibrated;
5 near-duplicate CMSA years holding 5/9 of the vote; era-mismatched
geodata-2000 counted "modern".

---

## 3. Arm comparison (Phase 2, GPU — pre-registered, no additions)

Arms (identical recipe otherwise: phase3_v2_baseline U-Net resnet18 / bce_w /
balanced sampling / train-pool-only stats / AdamW 1e-3 / patience 8 / val
sweep 0.30–0.70 / frozen 16-cell holdout; k=100 cluster-stratified from the
227-unit queue; dataset checksums verified identical to the reused B runs):

| arm | supervision | seeds | status |
|---|---|---|---|
| A1 | U-Net on CMSA_2020 binary only | 42, 17 | REUSED from `B_unet_k100_clu_s{42,17}_20261207` (re-verified, dataset checksums re-validated) |
| A2 | DualHead, full per-source binary domains | 42, 17 | REUSED from `B_dualhead_k100_clu_s{42,17}_20261207` (re-verified) |
| A3 | DualHead **observation heads**: head a supervised on CMSA-positive ∪ shared background; head b on GEODATA-positive ∪ shared background; cross-source one-sided positives masked out of the opposite head's loss (never relabelled) | 42, 17 | RUN `MS_A3obshead_k100_s{42,17}_20261208` (completed) |
| A4 | C2_soft semantics, pw recalibrated to fixed point p\* = 0.5 (C3-authorised minimal retrain) | 42 | RUN `MS_A4pwsoft_k100_s42_20261208` (completed) |

**Identifiability statement (binding for every claim below):** there are NO
independent GOLD labels in this design. Under the latent-ecological-state +
source-specific-observation-process reading, the shared latent state is
identifiable only **up to the calibration of each observation process**.
Nothing in A3 (or any arm) recovers, estimates, or validates a "true
ecological distribution"; the arms only test whether observation-process-aware
supervision changes holdout behaviour relative to flat binary supervision.

**Pre-registered power caveat (from the CPU domain pre-flight,
`A3_DOMAIN_PREFLIGHT.json`):** A3 is a deliberately *small* intervention. On
the exact k=100 pools (dataset checksums identical to the reused A1/A2 runs:
seed 42 `d7c1473d…`, seed 17 `f4268a69…`), the cross-source one-sided
positives that A3 masks out of the opposite head amount to 71.0 km² (head a)
+ 38.5 km² (head b) for seed 42 — but the background-dominated binary
negative domains are ~12,500 km² per head, so the excluded share is only
0.57 % (head a) and 0.31 % (head b) of the A2 loss domain (seed 17: 0.54 % /
0.34 %). The pooled pos_weight is nearly unchanged (67.1 → 66.6), making A3
a clean single-difference intervention — but its expected effect size is
small, mirroring C2's disagree-mask variant (0.74 % of pixels masked,
near-null). The mandate's success criterion is therefore applied exactly as
written: A3 passes if cross-source contradiction loss is reduced by
construction **without hurting head-a holdout IoU vs A2** — not if it beats
A1. Also note the observed A2 < A1 gap at k=100 (0.007–0.036 vs
0.049–0.089): the dual-head structure itself carries an interference cost
that domain masking only partially addresses.

### 3.1 Correctness tests (before any training)

`CORRECTNESS_TESTS.json` (all pass): synthetic mask invariants (mask_a =
pos_a ∪ shared_bg; targets consistent; contradiction pixels absent from the
opposite head; off-domain = −1); real-unit invariants on 8 mixed
pilot/staged units; numerical verification of the weighted-BCE fixed-point
formula (grid-argmin vs closed form, |err| = 4×10⁻⁵) and of pw(p\*=0.5) on the
C3 recorded stats (= 103.95 with ratio 0.6567).

<!-- ARM_RESULTS -->

### 3.2 Arm results (frozen 16-cell holdout, pooled at each run's frozen threshold)

| arm / seed | val IoU | thr | holdout IoU | F1 | precision | recall | mean per-cell IoU |
|---|---|---|---|---|---|---|---|
| A1 s42 | 0.0944 | 0.70 | 0.0892 | 0.1638 | 0.1090 | 0.3297 | 0.0521 |
| A1 s17 | 0.0929 | 0.30 | 0.0488 | 0.0930 | 0.0551 | 0.2981 | 0.0437 |
| A2 s42 | 0.0626 | 0.30 | 0.0073 | 0.0145 | 0.0149 | 0.0141 | 0.0039 |
| A2 s17 | 0.0627 | 0.30 | 0.0355 | 0.0685 | 0.0406 | 0.2199 | 0.0225 |
| A3 s42 | 0.0329 | 0.45 | 0.0174 | 0.0343 | 0.0186 | 0.2246 | 0.0122 |
| A3 s17 | 0.0075 | 0.70 | 0.0085 | 0.0170 | 0.0090 | 0.1486 | 0.0081 |
| **A4 s42** | 0.0639 | 0.30 | **0.1162** | **0.2082** | **0.2317** | 0.1890 | **0.0678** |

(A4 at the unfrozen 0.5 threshold: IoU 0.0610 — reported for calibration context.)

**Headline: the pw-recalibrated soft arm (A4) is the best arm in the matrix** —
holdout IoU 0.1162 / F1 0.2082 vs the best single-source binary run's 0.0892 /
0.1638 (A1 s42) — and it recovers soft supervision from the C2 collapse
(0.0048 → 0.1162, ~24×, same targets, same loss family, same schedule; the
only change is pw). Pool-exact recalibration on the k=100 pool gives
**pw_rec = 219.0** (pool E[t] = 0.01219, E[t²]/E[t] = 0.684; achieved fixed
point p\* = 0.5000 verified in metrics). The C3 estimate ≈104 was a C3-pool
value (its soft mass E[t] = 0.0292 is 2.4× this pool's); the pre-registered
METHOD — "recalibrate pw so the weighted-BCE fixed point is p\* = 0.5" — was
executed exactly, with the pool-exact value recorded and C2's 500-clamp
deliberately not applied (it would break the pre-registered target; deviation
documented in the run config/metrics). This confirms the C3
calibration-mismatch account of the collapse decisively: soft supervision on
multi-source targets is viable once its calibration point is placed inside
the frozen operating grid.

### 3.3 A3 verdict: observation-head semantics did NOT produce a measurable gain (honest negative result)

- A3 vs A2 (paired, IoU deltas s42/s17): **+0.0101 / −0.0271**, mean −0.0084;
  signs disagree across seeds; exact two-sided Wilcoxon p = 1.0 (n = 2).
  A3 is NOT distinguishable from A2 at this n — and by the pre-registered
  success criterion ("reduce contradiction loss without hurting head-a
  holdout IoU vs A2") the result is inconclusive-to-negative: the seed-42
  improvement (+0.010) is within the seed spread of every arm in this matrix.
- A3 vs A1: deltas −0.0718 / −0.0402, mean −0.0560 (both seeds negative,
  exact Wilcoxon p = 0.5 at n = 2 — direction consistent, magnitude well
  beyond A2-vs-A3 differences). The dual-head architecture itself (A2/A3)
  underperforms single-source training on head-a holdout IoU at k=100.
- Mechanism check: A3 removed the forced-contradiction supervision by
  construction (s42: 183,537 CMSA-only + 118,637 GEODATA-only px excluded
  from the opposite head's loss; training-pool checksums identical to the
  A1/A2 reuse runs, `d7c1473d…` / `f4268a69…`). Yet the disagreement→error
  correlation SURVIVES in A3 (per-cell IoU vs positive Jaccard:
  r = 0.671 (p = 0.0037) s42, r = 0.664 (p = 0.0017) s17). Removing the
  contradictory supervision did not remove disagreement-driven error — the
  residual error lives in the EO→state mapping and/or in the unmodelled
  observation processes, not only in the loss contradiction.
- Interpretation under the stated identifiability bound: with no GOLD labels
  and only two sources, source-specific observation heads are
  indistinguishable from the flat dual-head in holdout behaviour at n = 2.
  Testing the latent-ecological-state hypothesis properly requires either
  independent GOLD supervision or more seeds/regions — neither is available
  in this phase. A3 is recorded as implemented, tested, and NOT evidence for
  the latent-state idea (nor against it — the experiment has no power to
  detect an effect of the size the domain analysis predicts, <1 % of the
  loss domain).

### 3.4 Cross-source disagreement as error predictor (all arms)

Per holdout cell, mean per-cell IoU vs CMSA↔GEODATA positive Jaccard
(exact permutation p over 20,000 shuffles; full curves in
`P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json`):

| run | r (Jaccard) | perm-p | ρ (contradiction share) |
|---|---|---|---|
| A1 s42 | 0.804 | 0.000 | −0.786 |
| A1 s17 | 0.661 | 0.0017 | −0.526 |
| A2 s42 | 0.409 | 0.118 | −0.576 |
| A2 s17 | 0.654 | 0.0024 | −0.524 |
| A3 s42 | 0.671 | 0.0037 | −0.777 |
| A3 s17 | 0.664 | 0.0017 | −0.711 |
| A4 s42 | 0.742 | 0.0008 | −0.795 |

The association is stable across every supervision design — single-source,
dual-head, observation-head, and recalibrated soft. Where the two silver
sources disagree, every model errs; agreement structure is a usable
site-level reliability covariate for the Atlas (uncertainty mapping), and a
target for GOLD site selection (sample where sources disagree).

### 3.5 UNKNOWN-pixel handling sensitivity (all runs, frozen thresholds)

| run | IoU unknown-excluded | IoU unknown-as-background | Δ |
|---|---|---|---|
| A1 s42 | 0.0892 | 0.0872 | −0.0020 |
| A1 s17 | 0.0488 | 0.0483 | −0.0005 |
| A2 s42 | 0.0073 | 0.0073 | −0.0000 |
| A2 s17 | 0.0355 | 0.0353 | −0.0002 |
| A3 s42 | 0.0174 | 0.0173 | −0.0001 |
| A3 s17 | 0.0085 | 0.0085 | −0.0000 |
| A4 s42 | 0.1162 | 0.1138 | −0.0024 |

Every arm's conclusion is protocol-robust (max |Δ| = 0.0024, A4; the biggest
arm is also the most sensitive, as expected from its higher recall).

### 3.6 GPU contention log (honest record)

The P5 scheduler enforced the cross-agent cap throughout. Timeline (UTC,
Dec 7–8): P3 held GPUs 1/2 with 2→4 concurrent deep runs 22:42–00:35 (their
anysat/prithvi queue, incl. a restart); P4 started 23:56 with 2 concurrent
runs (their T02/T03 arms recorded as CPU-phase `gpu:"cpu"` entries, later 1
GPU run). The scheduler polled every 900 s, launched only when the
GPU-attributed deep-run count and per-GPU <4 GB memory gate allowed (policy
counting recorded in `PROGRESS.json`), quarantined one pre-fix orphaned dir
plus two stale dirs (bytes preserved), and supervised all three runs to
completion on GPU 1 (wall 138–180 s each; three run-one crashes before the
domain-stat fix are quarantined, not hidden). Final placement: all P5 runs
on GPU 1; GPUs 0/7 never touched; GPU 3 never touched.

## 4. Conclusions (evidence-bounded)

1. **Soft supervision collapse is fixed by calibration, not by target
   redesign.** Moving the weighted-BCE fixed point to p\* = 0.5 (A4, single
   authorised change) lifts soft supervision from collapse (C2_soft IoU
   ≤0.005 on all 3 seeds, same targets/loss family/schedule) to 0.1162 — the
   best observed run in this matrix — a direct causal confirmation of the C3
   mechanism on the expanded cohort. Soft multi-source targets are NOT
   invalid; the C2 loss weighting was.
2. **Observation-head semantics (A3) show no measurable benefit at n = 2**
   and the latent-state reading remains untestable without GOLD labels
   (identifiability bound above). Honest negative/inconclusive result.
3. **Cross-source disagreement is a stable, strong predictor of holdout
   error for every supervision design** (r ≈ 0.4–0.8 per-cell) — actionable
   for Atlas uncertainty products and GOLD site prioritisation.
4. **All frozen-threshold conclusions are robust to the UNKNOWN-pixel
   protocol** (unknown-excluded vs unknown-as-background, |ΔIoU| ≤ 0.0024).
5. The dual-head structure itself carries a holdout cost vs single-source
   training at k=100 (A2/A3 < A1); the two sources' disagreement (§1) is the
   plausible driver, and single-source CMSA training remains the strongest
   binary-supervision recipe on this cohort.

## 5. Honest-statistics frame

- n = 2 seeds per arm (A4: 1). Seed spread on frozen-threshold pooled IoU is
  large relative to arm differences (A1: 0.049–0.089; A2: 0.007–0.036;
  A3: 0.009–0.017);
  exact Wilcoxon at n = 2 has a minimum attainable two-sided p of 0.25 and at
  n = 1 is not computable. Accordingly, the **only** claim stated with full
  strength is A4-vs-C2_soft: the recalibration fixes the collapse (C2_soft
  collapsed at ≤0.005 on all 3 seeds with the same targets/loss family;
  A4 lands 0.1162 — outside every observed seed spread of every binary arm).
  A4-vs-A1 ("best arm in the matrix") rests on ONE seed and its delta
  (0.0270) is WITHIN A1's own seed spread (0.0404) — it is reported as the
  best observed single run, not as a proven ranking. A3-vs-A2 is explicitly
  NOT declared in either direction; the paired-comparison JSON reports
  effect sizes, degenerate bootstrap CIs, and exact Wilcoxon as-is.
- C2's 12 runs and all C3 rescore artifacts were never modified; the P5 runs
  write only to `work/experiments_phase3/p5_multisource/`.
- No claim of recovering the true ecological distribution is made anywhere in
  this report (identifiability bound above).

## 6. Artifact index

- `MULTISOURCE_LABEL_RESULTS.csv` — arms × seeds × metrics + pool agreement covariates
- `SOURCE_AGREEMENT_UNITS.csv` / `SOURCE_AGREEMENT_SUMMARY.json` (227-unit census)
- `COLLAPSE_MECHANISM_VERIFICATION.json` — p\*/pw fixed-point verification
- `A3_DOMAIN_PREFLIGHT.json` — pre-registered power caveat numbers
- `CORRECTNESS_TESTS.json` — A3/A4 pre-training correctness suite (all pass)
- `P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json` — UNKNOWN sensitivity + disagreement predictor (all arms)
- `PAIRED_COMPARISONS.json` — A3-vs-A1, A3-vs-A2 paired stats (exact Wilcoxon, degenerate CIs reported as-is)
- `REUSE_VERIFICATION.json` — A1/A2 dataset-checksum re-verification
- `MULTISOURCE_LABEL_FIGURES/` — agreement structure + arm comparison (300 dpi)
- Scripts: `scripts/benchmarks/spartinashift/{run_phase5_p5_multisource,p5_source_agreement,p5_collapse_mechanism,p5_analysis,p5_paired,p5_figures}.py`
- Run dirs: `work/experiments_phase3/p5_multisource/MS_<arm>_k100_s<seed>_20261208/` (config-before / metrics-after / train.log / predictions / ckpt); quarantined pre-fix attempts kept as `*.incomplete-<utc>`
