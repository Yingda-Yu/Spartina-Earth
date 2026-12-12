# LABEL DISAGREEMENT REPORT (Phase II P2-B)

Date: 2026-11-30. Tool: `../phase2_label_disagreement.py`; raw evidence `LABEL_DISAGREEMENT_ROWS.csv` (116 rows = 29 dev cells × 4 pairs) and `LABEL_DISAGREEMENT_AGGREGATE.json`; maps `PHASE_II_DIAGNOSTIC_MAPS/disagree_*.png`. Reserve cells never read. No source is treated as ground truth anywhere in this report.

## 1. Method

For every development cell, each reference source is reduced to its frozen binary semantics (`dataset.binary_label`: positive = fraction ≥ 0.90; GEODATA background = occ==3; CMSA/CM-SSM background = finite & fraction ≤ 0). A pair is compared on its **common domain** = pixels where *both* sources define a valid binary value. Metrics: intersection, union, Jaccard, disagreement fraction, boundary disagreement (disagreement within 1 px of either positive boundary), area difference, one-sided positives.

Pairs (all same-geometry 30 m supports on the shared analysis grid — spatial misalignment was ruled out in P0, so all disagreement below is **semantic, not geometric**):

| Pair | Character |
|---|---|
| CMSA_2020 vs GEODATA_2020 | cross-source, same year |
| CMSA_2020 vs CM-SSM_2020 | cross-source, same year (CM-SSM: EXTERNAL_REFERENCE_ONLY, used for research only) |
| CMSA_2020 vs CMSA_2021 | temporal drift within one source |
| GEODATA_2015 vs GEODATA_2020 | temporal drift within one source |

## 2. Results

| Pair | cells w/ any pos | both pos | A-only pos | B-only pos | pooled Jaccard |
|---|---|---|---|---|---|
| CMSA_2020 vs GEODATA_2020 | 12 | 9 | 1 | 2 | **0.287** |
| CMSA_2020 vs CM-SSM_2020 | 13 | 9 | 2 | 2 | **0.274** |
| CMSA_2020 vs CMSA_2021 | 12 | 10 | 1 | 1 | **0.714** |
| GEODATA_2015 vs GEODATA_2020 | 11 | 10 | 0 | 1 | **0.275** |

Pooled counts for CMSA_2020 vs GEODATA_2020: intersection 4 133 px, union 14 407 px — the sources share **less than a third** of their positive area. Boundary disagreement dominates: for the same pair, 5 453 of the 10 274 disagreement pixels lie within 1 px of a positive boundary (Spartina patches are small and fragmented, so boundary zones are a large fraction of total patch area).

## 3. Findings

1. **Cross-source disagreement is structural, not marginal.** Jaccard ≈ 0.27–0.29 for every cross-source pair and even for GEODATA 2015→2020 self-drift. Different products disagree about *where Spartina is* as much as about *how much there is*.
2. **Temporal stability is source-dependent.** CMSA 2020 vs 2021 agree at Jaccard 0.714 — CMSA is internally consistent year-to-year; GEODATA is not (0.275 self-agreement 2015→2020).
3. **Directional disagreements exist.** 1–2 cells per cross-source pair are positive in one source only (e.g. R00344: GEODATA-positive, CMSA-zero — the only positive-bearing validation cell under GEODATA semantics but positive-free under CMSA semantics). Which source "wins" changes the *label support* conclusions of P0 (RC-1/RC-2) for these cells.
4. **Atlas pilot implication.** The Hainan 6.23 km² Atlas cell (R00223-C00051) is CMSA-zero but GEODATA-positive (997 px). Its "model vs reference disagreement" reported in Phase I is in fact **model-vs-GEODATA agreement on a GEODATA-only positive**; any map that scores the Atlas prediction against CMSA alone would report the opposite verdict. UNVERIFIED MODEL PREDICTION status is unchanged.
5. **Consequence for training.** The 0.249% positive pool (P0, RC-2) is itself source-contingent: pooled CMSA_2020 positives ≈ 22.7k px vs GEODATA_2020 positives of different magnitude and location. Model predictions can be systematically consistent with one source and systematically inconsistent with another — Phase II evaluation therefore always names the reference source next to every metric (already the case in `CONTROLLED_LEARNING_RESULTS.csv` and the Phase I audit).

## 4. Model-vs-source consistency check (planned)

R04/R05 checkpoint predictions will additionally be scored against each legal source separately (CMSA_2020, GEODATA_2020) on cells where both are defined, to test whether the U-Net learned "Spartina" or "CMSA's Spartina". Result will be appended here when the R-series runs complete.

## 5. Pilot-83 expansion — full 10-source disagreement matrix (2026-12-04, Phase IV C1)

The Phase III analysis above was limited to the panel subset. With the frozen
pilot-83 label supports (`spartinaset_pilot83_label_supports_v1`, 83 cells ×
11 source-rows), the disagreement structure is now computed over **all 10
sources × 83 cells** at cell level (`positive_area_km2`, window-overlap
semantics; CM-SSM 2020 contributes two windows). Machine-readable matrix:
`phase2/PILOT83_LABEL_DISAGREEMENT_V1.json` (generated read-only from the
frozen CSV; sha `0fefc0bb…`).

### Source totals over the 83 cells (km², cell-level)

| source | total km² | positive cells |
|---|---|---|
| cmssm-2020 (per window; 2 windows) | 371.0 | 78 |
| cmsa-2021 | 372.2 | 75 |
| cmsa-2020 | 361.6 | 76 |
| cmsa-2019 | 345.3 | 72 |
| geodata-2015 | 345.3 | 79 |
| cmsa-2018 | 337.0 | 74 |
| cmsa-2017 | 331.4 | 75 |
| geodata-2020 | 295.4 | 76 |
| geodata-2000 | 120.4 | 44 |
| geodata-1990 | 13.3 | 24 |

### Findings

1. **A strong consensus core exists at cell level.** 68/83 cells are
   positive in ≥8 of 10 sources (19 cells unanimous 10/10, 21 at 9/10, 28 at
   8/10). Only 4 cells are positive in ≤2 sources — the disagreement problem
   is concentrated in the marginal fringe, not diffuse.
2. **geodata-1990 is a temporal outlier, not an error.** It correlates
   *negatively* with every modern source (Pearson −0.04…−0.13, binary
   agreement 0.29–0.37) — consistent with the much smaller 1990 Spartina
   extent. It must not be pooled with modern sources as "positive evidence";
   it is a distinct-era stratum.
3. **Area magnitude disagreement far exceeds presence disagreement.** Among
   10-source-positive cells, max/min area ratios reach 194×
   (R00232-C00086). Source *presence* consensus does not imply source
   *quantity* consensus — per-cell CV up to 4.3 even in the unanimous core.
4. **Boundary-pixel disagreement dominates where patches are fragmented**
   (Phase III finding, now confirmed at 83-cell scale): binary agreement is
   high on the core while mean |Δkm²| stays 0.5–8.9 km² per cell across
   modern pairs.
5. **Consequence for Phase IV scaling/pretraining:** label-noise-aware
   training (C-workstream) should treat the 8–10-source consensus core as
   SILVER-stable and the ≤5-source fringe as explicitly uncertainty-weighted;
   geodata-1990 rows carry era semantics and must never be mixed into a
   single-era binary target.

## 6. Disagreement decomposition by source covariates (2026-12-06, Phase V C1)

Machine-readable: `phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json`
(built from the frozen supports, sha `0fefc0bb…`; CM-SSM two window rows
aggregated by per-cell MAX, consistent with registry "max over landed
sources" semantics; geodata-1990 excluded from modern strata). Covariates
per source transcribed from `LABEL_SOURCE_REGISTRY.csv`.

### Headline numbers (modern sources, 83 cells)

| stratum | pairs | median mean-\|Δkm²\| | median max/min ratio |
|---|---|---|---|
| same resolution (10 m CMSA family) | 11 | 0.633 | 1.19 |
| cross resolution | 17 | 1.191 | 1.39 |
| cross year | 25 | 1.055 | 1.31 |
| cross method family | 18 | 1.195 | 1.40 |
| geodata 2015↔2020 (family+year) | 1 | 1.295 | 1.64 |

**Resolution effect at matched year 2020** (national totals over the 83
cells): 0.9 m CM-SSM 371.5 km², 10 m CMSA 361.6 (−2.7% vs sub-meter), 30 m
GEODATA 295.4 (−20.5% vs sub-meter). The 0.9→10 m gap is small; the
30 m GEODATA product misses ~1/5 of Spartina area, consistent with
boundary/fragment omission at coarse resolution.

**Year effect, same 10 m DeepLabv3+ family** (isolates year/phenology from
method): CMSA 2017→2021 totals 331.4 → 337.0 → 345.3 → 361.6 → 372.2 km²
(+12.3% over 4 years, monotonic). This is the genuine Spartina expansion
signal in the CMSA series — but a per-year model-transfer drift of the same
DeepLabv3+ pipeline cannot be excluded from totals alone; treat the +12.3%
as an upper bound on real expansion.

**GEODATA 2015 (345.3) vs GEODATA 2020 (295.4)** differ in year AND family
metadata (2020 product has title-only provenance and a known mangrove
contradiction caveat); the −14.5% is family+year confounded, not a pure
year effect.

### Findings

1. Disagreement magnitude is **structured, not noise**: same-resolution
   pairs agree ~2× tighter (median ratio 1.19) than cross-resolution pairs
   (1.39); boundary-pixel asymmetry at 30 m is the dominant covariate.
2. At the 30 m label tier, expect **~20% area under-measurement** vs
   sub-meter reference — supervisory designs (C2) must not naively mix
   30 m and ≤10 m positives into one binary target without tier weights.
3. The CMSA annual series provides a **within-family expansion curve**;
   cross-year pairs (median ratio 1.31) set the era-semantics bound for
   any multi-year supervision mixing (already prohibited for geodata-1990;
   now quantified for the modern era too).
