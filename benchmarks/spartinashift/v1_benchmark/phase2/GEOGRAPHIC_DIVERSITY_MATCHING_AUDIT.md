# Geographic-Diversity Experiments (Phase V P2): Matching Audit

Experiment root: `work/experiments_phase3/p2_geographic_diversity/` (90 runs, 2026-12-08).
Runner: `scripts/benchmarks/spartinashift/run_phase5_p2_geographic_diversity.py`, reusing the
B-scaling machinery of `run_phase5_b_scaling.py` (dataset construction, training loops,
evaluation, run-dir conventions). Results table:
`benchmarks/spartinashift/v1_benchmark/phase2/GEOGRAPHIC_DIVERSITY_RESULTS.csv`.

## Design

Research question (P2): at a FIXED training-data budget, does geographic diversity matter
more than adding more samples from the same region?

Three seeded cell-selection modes over the SAME frozen 227-unit dev cohort
(`TRAINING_QUEUE_V3.json`, document_checksum `e6e336f6...`, 44 site clusters; stage_d_eval
26 units never touched):

| mode | meaning | selection rule |
|---|---|---|
| G01 | geographically concentrated | seeded anchor, greedy nearest-to-selected (min great-circle centroid distance) |
| G02 | geographically dispersed | seeded start, greedy farthest-point (max-min centroid distance) |
| G03 | ecologically diverse | greedy max NEW province × coastal_segment combos, tie-break NEW site clusters, then cluster balance |

Matrix: {G01, G02, G03} × k ∈ {20, 50, 100} × seeds {42, 17, 2026, 7, 123} × models
{U-Net (smp resnet18, phase3_v2_baseline recipe), RandomForest (Phase IV pipeline)} = 90 runs,
all completed (0 failures; `PROGRESS.json` 90/90).

**Matched by construction:**

1. **Cell count k** — exactly equal across modes at each budget (k units each).
2. **Selection universe** — all three modes sample from the identical 227-unit queue
   (same convention as B-scaling `clu`/`sel`, including the 13 no-S2-product units, which
   count toward k in every mode).
3. **Seeds** — the same 5 seeds; G01/G02/G03 draw the anchor/tie-break order from the same
   seeded shuffle stream (paired across modes within seed).
4. **Model & recipe** — identical deep recipe (U-Net resnet18, bce_w, balanced sampling,
   AdamW 1e-3, patience 8, ≤40 epochs) and identical RF recipe (300 trees, features
   variant `both`, 2M-px cap); dataset checksummed per run.
5. **Evaluation** — identical frozen 16-cell holdout (`holdout_freeze.json`,
   sha `0a064242...`) and the same P2 val threshold sweep (0.30–0.70 step 0.05) as B-scaling;
   identical eval-items freeze file (`b_scaling_v3/eval_items_frozen_v1.json`).
6. **Temporal coverage** — all selections draw from the 2020-only cohort (1 year, by cohort
   design); identical in every run.
7. **Label-source composition** — the union of defining modern label sources is 8 for every
   selection in every mode (cohort-level property, matched).
8. **Sensor mix (unit level)** — S1:S2 product ratio ≈ 1:1 in all modes; see residuals below
   for exact counts.

## Residual differences (numbers; mean over 5 seeds, min–max in brackets)

### Budget k = 20

| covariate | G01 | G02 | G03 |
|---|---|---|---|
| independent site clusters touched | 3.2 [1–7] | 20.0 [20–20] | 20.0 [20–20] |
| provinces | 1.6 [1–3] | 8.0 [8–8] | 9.0 [9–9] |
| coastal segments | 1.2 [1–2] | 4.0 | 4.0 |
| province×segment combos | 1.6 [1–3] | 8.0 | 9.0 |
| positive km² (CM-SSM-2020 max dual-window sum) | 68.9 [4.4–121.3] | 29.2 [22.3–35.9] | 40.3 [26.3–57.4] |
| S2 products / S1 products | 48.8 / 48.2 | 44.0 / 42.8 | 47.0 / 46.0 |
| S2-bearing units (of 20) | 18.8 [16–20] | 18.6 [17–19] | 19.6 [19–20] |
| mean pairwise centroid distance (km) | 65.8 [40–111] | 932.1 [904–964] | 893.4 [786–1010] |
| cohort legs (pilot83/stage_d) | 38/62 | 29/71 | 41/59 |

### Budget k = 50

| covariate | G01 | G02 | G03 |
|---|---|---|---|
| independent site clusters touched | 8.0 [5–15] | 40.0 [39–41] | 44.0 [44–44] |
| provinces | 2.6 [2–4] | 9.0 | 9.0 |
| coastal segments | 1.6 [1–2] | 4.0 | 4.0 |
| province×segment combos | 2.6 [2–4] | 9.0 | 9.0 |
| positive km² | 196.8 [41.6–321.1] | 68.8 [60.5–77.9] | 90.2 [66.3–136.8] |
| S2 products / S1 products | 126.0 / 124.8 | 117.4 / 115.4 | 120.0 / 118.6 |
| S2-bearing units (of 50) | 47.8 [44–49] | 46.8 [46–48] | 48.8 [47–50] |
| mean pairwise centroid distance (km) | 134.1 [74–265] | 852.9 [844–860] | 894.9 [866–919] |
| cohort legs | 66/184 | 80/170 | 98/152 |

### Budget k = 100

| covariate | G01 | G02 | G03 |
|---|---|---|---|
| independent site clusters touched | 14.0 [12–22] | 44.0 [44–44] | 44.0 [44–44] |
| provinces | 3.4 [3–5] | 9.0 | 9.0 |
| coastal segments | 2.0 [2–2] | 4.0 | 4.0 |
| province×segment combos | 3.4 [3–5] | 9.0 | 9.0 |
| positive km² | 442.6 [370.8–476.0] | 212.8 [175.0–258.5] | 203.6 [150.1–250.4] |
| S2 products / S1 products | 243.6 / 242.4 | 234.2 / 231.8 | 239.6 / 237.6 |
| S2-bearing units (of 100) | 95.4 [93–96] | 92.8 [92–94] | 96.2 [94–97] |
| mean pairwise centroid distance (km) | 224.0 [180–382] | 759.2 [748–776] | 864.9 [848–881] |
| cohort legs | 123/377 | 157/343 | 182/318 |

### Treatment-location stability across seeds

- G01 at **k=20**: 5 mutually **disjoint** selections (pairwise overlap 0 except s17/s2026 = 10),
  each concentrated in a different region: s42 Jiangsu, s17 Shanghai, s2026 Zhejiang+Shanghai,
  s7 Bohai (Shandong/Hebei/Tianjin), s123 Zhejiang. The concentration *location* is a random
  effect — G01's pooled holdout IoU is dominated by whichever holdout cells happen to be near
  that seed's region.
- G01 at **k=100**: the greedy nearest-neighbor ball converges — seeds 42/17/2026 select the
  **identical** 100 cells (Zhejiang 26 / Shanghai 31 / Jiangsu 43); s7 and s123 overlap those by
  57 and 82 cells. Seed variation of the treatment is largely exhausted at k=100.
- G02 k=20 pairwise overlap 4–8 cells; G03 k=20 overlap 1–3 cells (highly seed-dependent).

## What claims are blocked (and why)

1. **"Concentration beats diversity" (G01 > G02/G03 at k=20/50) cannot be given a causal
   geographic interpretation.** Confound 1: G01 carries **2–4× more positive km²** at every
   budget (clumped coastal wetlands are dense). Confound 2: the pooled holdout metric weights
   regions by the frozen holdout layout; G01's advantage is concentrated in holdout cells near
   its (seed-dependent) training region — see distance-decay analysis in the scientific report.
2. **"Diversity beats concentration at k=100 (U-Net)" is directional only** — n=5 seeds,
   Wilcoxon p = 0.44 (G02 vs G01) / 0.13 (G03 vs G01); and G01 still holds ~2× the positive
   support, so the reversal, if real, is *conservative* w.r.t. support but cannot be separated
   from U-Net capacity effects.
3. **RF's concentrated advantage at every budget cannot be attributed to geography** for the
   same confound 1; it may equally be a positive-support-density effect on a feature-limited
   learner.
4. **G03 vs G02 differences are uninterpretable** — both saturate cluster coverage (44/44 at
   k=50/100) and differ mainly in tie-breaking; residuals (positive km², legs) are within
   noise and no consistent performance ordering exists.
5. **Cross-mode comparison with the B-scaling `clu`/`sel` controls is qualitative only** —
   those controls use different selection functions (round-robin stratified / uniform random)
   and are equally unmatched on the covariates above; they are used in the report only as a
   diversity-gradient consistency check.
6. **Threshold-freezing interaction**: the frozen threshold comes from 3 positive-bearing
   products of a single Shanghai val cell (`CNA10K-R00344-C00157`). G01 seeds concentrated in
   Shanghai/Jiangsu (s17, s2026, s42-k50) therefore tune the threshold on in-domain val data,
   while far-concentrated seeds (s7 Bohai, s123 Zhejiang) do not. This asymmetry is recorded
   but not correctable without breaking comparability with B-scaling.

## Matching quality verdict

Matching is exact on k, universe, seeds, recipe, eval provenance, year and label-source
composition; approximate on sensor mix (±10% products) and S2-bearing unit count (±2 units);
**unmatched on independent-cluster count, province/segment coverage and positive-pixel
support — the first two by treatment design, the third as an intrinsic consequence of spatial
clumping.** Any performance difference between modes must therefore be read jointly with the
support and locality analyses in `GEOGRAPHIC_DIVERSITY_SCIENTIFIC_REPORT.md`, and causal
language is restricted accordingly.
