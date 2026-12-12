# TEMPORAL REPRESENTATION SCIENTIFIC REPORT — Phase IX C1–C3

**Status: feasibility and data-layer complete; no trainable temporal model
comparison executed.** This is deliberately a partial result: actual
acquisition dates are recovered, but valid multi-observation supervision,
a multi-item training adapter and segmentation-level evidence are not yet
in place. No observation or label was invented.

## 1. C1 — temporal support

`TEMPORAL_SUPPORT_REGISTRY_V2.csv` covers 374 S1/S2 cell-years:

| year | cell-years | matched species-label time |
|---|---:|---|
| 2020 | 305 | one 2020-vintage multi-source reference construct |
| 2021 | 54 | none matched in this pipeline |
| 2024 | 12 | none matched |
| 2025 | 3 | none matched |

Among 2020 cell-years, **256 have ≥2 S2 observations** and **200 have 3**;
the typical E/M/L span is ~40 days. S1/S2 same-tertile offsets have median
2.30 d and maximum ~7.3 d. The registry records exact sensing dates, footprint
identity, observation counts, offsets and label-time class. It does **not**
verify valid observation masks from rasters; that remains a pre-training
check. Management-event and label-validity-period linkages are `NOT_LINKED`.

**Conclusion:** within-2020 repeat-observation research is feasible with a
single static target. Cross-year supervised temporal learning is not.

## 2. C2 — phenological feature association

Using 18 development cells (holdout16/P2-val excluded), up to 3,000 positive
and 3,000 negative valid pixels per cell:

- NDVI mean AUC: E 0.747 (12 cells), M 0.750 (18), L 0.791 (18).
- EVI-L 0.782; NDWI-L 0.227 (reverse-directed relative to positives).
- NDVI seasonal amplitude AUC **0.400**, and amplitude beats the best single
  date in only **4/18** cells.
- Regional NDVI-L: Bohai 0.965, Yellow 0.833, East China Sea 0.696, South
  China Sea 0.686.

Interpretation: single-date greenness carries region-dependent association
with the SILVER reference label; seasonal amplitude does **not** demonstrate
incremental information. The sample cannot separate phenology from region,
label source, tide, habitat or observation conditions. Only B2/B3/B4/B8 are
available (no red edge); no tidal/hydrologic or species-specific labels.

## 3. C3 — controlled baselines: actual state

| configuration | state | evidence |
|---|---|---|
| T0 single observation | REUSED | Phase VII V7B mean 0.1830 ± 0.0237 on the original five seeds; exploratory holdout only |
| T1 seasonal summary | DATA LAYER ONLY / NOT_RUN | `phase9_temporal_stack.py`: mean/max/min + count = 19 channels for 6-band fusion; grid assertions; synthetic shape test |
| T2 multi-observation pooling | DATA LAYER ONLY / NOT_RUN | fixed E/M/L slots + availability masks = 21 channels; missing slots zero-filled and masked |
| T3 time-aware encoder | NOT_RUN | no scientific justification yet |
| T4 irregular-aware encoder | NOT_RUN | dates available within 2020; cross-year supervision absent |
| 4/6/12 observations | NOT_FEASIBLE from current products | most cells have 2–3; requires new acquisition/other leg |

The blocker is not merely model complexity: `v7_deep_train` loads and
evaluates single-date holdout items internally. A valid T1/T2 experiment
needs a multi-observation adapter that preserves:

- identical spatial folds and training support;
- train-pool-only normalization fitted consistently across observations;
- per-slot validity and grid checks;
- the same A4 supervision maps and frozen eval semantics;
- source-run threshold provenance (no eval-set threshold sweep);
- ≥5 paired seeds for principal comparisons.

An end-to-end smoke (training → checkpoint → prediction → fusion-id
resolution → evaluation → report) is mandatory before any matrix.

## 4. Decision

1. **Do not build T3/T4 yet.** First test T1 simple seasonal summaries.
2. If T1 does not improve segmentation-level IoU/object metrics over T0, stop
   the temporal-encoder branch for this label regime.
3. If T1 helps, test T2 pooling before any time-aware encoder.
4. Do not use 2021/2024/2025 EO as if they had labels, and do not interpolate
   labels between years.
5. Treat any future phenology result as reference-product agreement until
   independent species labels exist.

## 5. Reproduction

- `TEMPORAL_SUPPORT_REGISTRY_V2.csv` /
  `work/experiments_phase3/phase9/TEMPORAL_SUPPORT_SUMMARY_V2.json`
- `PHENOLOGY_FEATURE_SEPARABILITY.csv` /
  `SPARTINA_PHENOLOGY_ANALYSIS.md`
- `scripts/benchmarks/spartinashift/phase9_temporal_support_audit.py`
- `scripts/benchmarks/spartinashift/phase9_phenology_analysis.py`
- `scripts/benchmarks/spartinashift/phase9_temporal_stack.py`
- `TEMPORAL_REPRESENTATION_RESULTS.csv` (machine-readable status; no
  fabricated metrics)
