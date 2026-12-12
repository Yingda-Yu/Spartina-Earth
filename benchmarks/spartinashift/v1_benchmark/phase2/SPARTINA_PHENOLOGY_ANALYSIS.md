# SPARTINA PHENOLOGY ANALYSIS — Phase IX C2

**Status:** descriptive CPU analysis of development cells; NOT a trained
temporal model, NOT species-specific proof, NOT a causal phenology result.
**Date:** 2026-12-13 · **Seed:** 20261213 · **Sample:** 18 dev-queue cells
(≤6 per coastal segment; holdout16/P2-val excluded), 198 cell×feature×tertile
records. Per cell up to 3,000 reference-positive and 3,000 negative valid
pixels, deterministic subsampling.

## 1. Question and data actually available

Does within-2020 seasonal variation improve discrimination of the reference
*Spartina* label beyond a single observation?

- The staged S2 leg provides **B2/B3/B4/B8 only**: blue/green/red/NIR.
  NDVI, EVI and NDWI are computable; **red-edge indices are NOT available**
  on this product leg (they would require new/different S2 bands).
- E/M/L tertiles are three seasonal composites/observations roughly
  40 days apart (2020 multi-observation span median 40 d). They are not dense
  phenology and not annual time series.
- All dates in 2020 share the **same reference-label construct**. Seasonal
  association here is against one static SILVER label, not against changing
  ecological state.

## 2. Results (pixel-level class separability, AUC; pos vs neg)

| feature | E | M | L | E−M−L amplitude |
|---|---|---|---|---|
| NDVI | 0.747 (n=12) | 0.750 (n=18) | **0.791** (n=18) | **0.400** |
| EVI | 0.738 (n=12) | 0.752 | **0.782** | 0.580 |
| NDWI | 0.270 | 0.252 | 0.227 | 0.418 |

AUC >0.5 means positive-reference pixels have higher index values; NDWI is
reverse-directed here (lower NDWI in positives), so its directional AUC
should not be read as "worse" without flipping.

Paired within-cell comparisons:

- NDVI L−E: +0.110 mean AUC (median +0.026; 9/12 improved).
- NDVI L−M: +0.041 mean (median +0.003; 10/18 improved).
- **Seasonal amplitude − best single NDVI per cell: −0.400 mean; amplitude
  better in only 4/18 cells.**

Regional heterogeneity in late-season NDVI separability:

| segment | n cells | mean NDVI-L AUC | range |
|---|---|---|---|
| BOHAI_YELLOW_SEA | 5 | 0.965 | 0.91–0.99 |
| YELLOW_SEA | 3 | 0.833 | 0.66–0.96 |
| EAST_CHINA_SEA | 6 | 0.696 | 0.27–0.94 |
| SOUTH_CHINA_SEA | 4 | 0.686 | 0.41–0.96 |

## 3. Interpretation

1. **Single-date greenness has real but region-dependent association with
   the reference label.** Late-season NDVI/EVI is more separable on average
   than E/M, consistent with a phenological contrast, but the analysis
   cannot separate phenology from region, label source, habitat background,
   tide or observation conditions.
2. **Seasonal amplitude does NOT show incremental discriminative value in
   this sample.** It is usually worse than the best single-date index. This
   argues against adding a complex seasonal encoder before simple
   multi-observation pooling demonstrates a segmentation-level benefit.
3. **Southern cells are not uniformly lacking a spectral signal**, but their
   lower/variable separability is consistent with the geographic transfer
   problem. It does not identify the cause.
4. Generic vegetation phenology is **not species-specific evidence**. The
   labels are SILVER reference products; natural marsh vegetation,
   aquaculture and other green cover share these indices.

## 4. Controls NOT available in this analysis

No tidal stage/water-level data, no cloud/shadow covariate beyond existing
validity masks, no actual multi-year labels, no independent species labels,
and no regional label-source stratification in this sample. Latitude,
climate and label family remain confounded with segment. S1 VV/VH seasonal
statistics were not included in this CPU pass; they remain an explicit
next analysis rather than a claimed result.

## 5. Decision for controlled temporal baselines (C3)

Proceed only with **simple, matched, same-2020-label** comparisons:

- T0 single observation (reuse accepted runs where exact match exists);
- T1 seasonal summary statistics (E/M/L mean/max/min/amplitude as extra
  channels) — justified as the first low-complexity test;
- T2 multi-observation feature pooling;
- T3/T4 lightweight or irregular-aware encoders **only if T1/T2 show a
  measurable segmentation benefit** over T0.

Do not manufacture observation counts 1/2/4/6/12 where only E/M/L exist;
counts >3 require new acquisitions or a different product leg. Do not
interpolate labels across years. Primary trainable comparisons need ≥5 seeds
and the frozen exploratory/dev evaluation semantics; no consumed cohort or
Reserve access.

## 6. Artifacts

- `PHENOLOGY_FEATURE_SEPARABILITY.csv` — per cell/feature/tertile AUC,
  Cliff's delta, medians and support.
- `work/experiments_phase3/phase9/PHENOLOGY_ANALYSIS_SUMMARY.json` —
  aggregate means/SD and limitations.
- `scripts/benchmarks/spartinashift/phase9_phenology_analysis.py` —
  deterministic reproducible extraction (no training/inference model).
