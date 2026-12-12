# REGIONAL_ATLAS_PILOT_REPORT — SpartinaShift Benchmark V1

Version: v1.0 (2026-11-29). Status: **PILOT COMPLETE (1 cell, real data,
real model predictions)**. Scope: **REGIONAL PILOT ONLY — explicitly NOT
a national Atlas.** Result class: SILVER-SUPERVISED (LABEL_USAGE_POLICY_V1
Class 1); no accuracy claim is made or derivable from this pilot.

## 1. Pilot selection rule (pre-declared, Owner constraint)

Owner constraint: "优先选择数据覆盖充分的区域，而非预先挑选模型表现最好的区域."
Rule implemented in `atlas_pilot.py::pick_pilot_cell`: among dev cells
carrying a CMSA-2020 label, pick the cell with the most valid Sentinel-2
2020 observations. Model performance was never consulted.

Selected: **CNA10K-R00223-C00051 (Hainan)** — 3 qa-passed S2 2020
observations, the highest S2-2020 coverage in the dev panel.

## 2. Artifacts (all real bytes)

| Artifact | Path |
|---|---|
| 8-band layer stack (GeoTIFF, 30 m grid, LZW) | `work/atlas_pilot/atlas_pilot_CNA10K-R00223-C00051_S2_2020_layers.tif` |
| RGB reference (true color, first observation) | `work/atlas_pilot/atlas_pilot_CNA10K-R00223-C00051_rgb_reference.png` |
| Cartographic map (Natural Earth context, graticule, scale bar, north arrow, legend, source line) | `work/atlas_pilot/atlas_pilot_CNA10K-R00223-C00051_map.png` |
| Area statistics | `work/atlas_pilot/atlas_pilot_CNA10K-R00223-C00051_area_stats.csv` |
| Machine summary | `work/atlas_pilot/atlas_pilot_summary.json` |

Layer stack bands: (1) 3-seed ensemble mean probability; (2) binary
prediction @0.5; (3) uncertainty = 1-|2p-1|; (4) model disagreement =
std across seeds; (5) VALID mask (any observation); (6) false-positive
map; (7) false-negative map; (8) reference label (CMSA 2020, any
positive across observations).

Ensemble: U-Net checkpoints `e03_unet_trackA_s42`, `_s17`, `_s2026`
(Track A, seeds 42/17/2026, frozen Band-Statistics from their own
training pools). Native resolution: 30 m analysis grid (S2 10 m
aggregated down per frozen preprocessing V1; never upsampled).

## 3. Area statistics (pixel-truth, not accuracy)

| Quantity | Value |
|---|---|
| n_observations | 3 |
| reference positive px (CMSA 2020) | **0** |
| predicted positive px | 6,919 |
| predicted positive area | **6.2271 km²** |
| signed area bias | **+6.2271 km²** (all against a zero-positive reference) |
| false-positive px (confident-background reference) | 6,919 |
| false-negative px | 0 |
| mean uncertainty (valid) | 0.3492 |
| mean model disagreement (valid) | 0.0557 |
| NO_VALID_OBSERVATION | false (coverage-first cell; every pixel has ≥1 valid obs) |

## 4. Scientific findings (honest, including the inconvenient one)

**F1 — The coverage-first pilot cell has ZERO CMSA-2020 reference
positives, yet the ensemble predicts 6.23 km² of Spartina.** Two
non-exclusive explanations, both tracked in the failure registry:

- **F1a (model over-prediction / confounder confusion).** The RGB
  reference shows extensive coastal aquaculture ponds and tidal flats;
  the highest-probability strip hugs the eastern pond/flats margin.
  Salt-marsh-like spectral signatures of pond edges and unvegetated
  flats are a plausible false-positive driver (failure classes:
  spectral_confusion / regional_ecological_shift).
- **F1b (label-source disagreement).** CMSA 2020 is a SILVER national
  product; small or fragmented Spartina patches may be absent from it.
  The benchmark cannot arbitrate F1a vs F1b without GOLD data
  (INDEPENDENT GOLD VALIDATION remains BLOCKED, GOLD=0).

**F2 — Seed stability is high (disagreement 0.056) while absolute
correctness is unverified.** The three seeds agree with each other but
may all be wrong in the same place — seed-ensemble agreement is NOT
evidence of accuracy under LABEL_USAGE_POLICY_V1.

**F3 — Moderate uncertainty (0.349) with spatial structure.** Uncertainty
concentrates along the pond/flats boundary; interior pixels are
confident. Boundary zones are where boundary_f1 failures already
register in Track A (FAILURE_CASE_REGISTRY.csv).

**F4 — Area statistics without reference positives are bias-only.**
signed_area_bias = predicted − 0; this measures over-prediction against
this SILVER source only, not true area error.

## 5. NO_VALID_OBSERVATION policy

The pilot cell has full coverage, so no NO_VALID_OBSERVATION annotation
was triggered. The layer stack and map pipeline implement the flag
(`no_valid_observation` tag in the GeoTIFF; legend placeholder);
regions without valid observations will be labelled, never imputed.
The pilot covers ONE 10 km × 10 km cell; scaling to more cells (and to
NO_VALID_OBSERVATION cells) is future work, NOT part of this pilot.

## 6. Provenance

- Data: BENCHMARK_V1 frozen dataset (checksums in
  BENCHMARK_V1_DATASET_CHECKSUM.json); no GEE access at any point.
- Code: `benchmarks/spartinashift/v1_benchmark/atlas_pilot.py`.
- Git SHA at generation: see `work/atlas_pilot/atlas_pilot_summary.json`
  (`git_sha` field).
- Model checkpoints: `work/experiments/e03_unet_trackA_s{42,17,2026}/ckpt.pt`
  (run provenance in each `summary.json`).
