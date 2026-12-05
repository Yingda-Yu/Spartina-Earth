# INDEPENDENT METRIC VERIFICATION (Phase II P0 — H-EVAL-01)

Date: 2026-11-30. Tool: `../phase2_independent_eval.py`; raw evidence `INDEPENDENT_EVAL_CHECK.json` (this directory).

## 1. Method

The independent evaluator **deliberately does not call** `evaluate.py` / `binary_label`. It re-implements from the frozen pre-declared semantics (PILOT_LABEL_ADAPTER_V1 / dataset card):

- `y = fraction ≥ 0.90`; `mixed = 0 < fraction < 0.90`
- GEODATA background = `occ==3`; CMSA background = `finite & fraction ≤ 0`
- unknown = notfinite (+ `occ==0` for GEODATA); `valid = (y|background) & ~mixed & ~unknown`
- EO valid = native valid raster → average-reprojected to the 30 m grid, kept at `≥ 5/9` sub-pixel fraction
- metrics: `IoU = TP/(TP+FP+FN)`, `F1 = 2TP/(2TP+FP+FN)`, precision `TP/(TP+FP)`, recall `TP/(TP+FN)`; IoU for zero-positive cells is **undefined (None)**, never 0

Label supports are read **directly from the native 30 m GeoTIFF** with an explicit assertion that they already sit on the analysis grid (no resampling at all in the independent path).

Synthetic-array unit checks (hand-computed: tp=1 fp=1 fn=1 → IoU=1/3, F1=0.5, P=R=0.5; zero-positive → IoU=None) all PASS. Synthetic arrays are used **only** to validate the checker, never for performance reporting.

## 2. Results: independent recomputation from disk predictions vs Phase I summary.json

| Run | n obs checked | exact TP/FP/FN/TN match | pixel-pooled IoU (indep) |
|---|---|---|---|
| e03_unet_trackA_s42 | 9 | 9/9 | 6.60e-05 (test) |
| e03_unet_trackE_s1_s42 | 9 | 9/9 | 1.85e-03 (test) |
| e03_unet_trackA_s42_trackC_Shandong | 12 | 12/12 | 4.02e-02 (holdout, pixel-pooled; cell-macro in summary was 0.0188 — different pooling, both recorded) |
| rf_both_ID_S2_CMSA2020_s42 | 9 | 6/9 | 0.0 (test) |

The 3 classical-run mismatches are **TN-only** (16/24/101 px) with identical TP/FP/FN: the classical pipeline additionally masks non-finite feature pixels (its mask = eval_mask ∧ all-bands-finite); the independent evaluator does not. IoU/F1/precision/recall are unaffected in all three cases.

## 3. Verdict

- Phase I metric code is **correct**: every TP/FP/FN (and therefore IoU/F1) reproduces exactly under an independent implementation and independent data path.
- The near-zero Track A numbers are **real measurements, not arithmetic artifacts**: e.g. U-Net Track A test pixel-pooled IoU = 6.6e-05 over ~44k predicted-positive pixels against **40 reference positives** (3 test cells).
- Pooling caveat recorded: Phase I BASELINE `iou` is cell-macro (with cluster bootstrap); pixel-pooled and positive-cell-only pooling can differ by orders of magnitude when positive support is this sparse. Phase II reports all three.

## 4. Metric definitions for cells without positives (Owner question)

For a cell with zero reference positives: IoU = TP/(TP+FP) if the model predicts anything, else undefined. Phase I recorded such rows with iou=0 and counted them in the macro mean — this **deflates** macro IoU whenever any test/val cell has no positives (val cell R00198-C00039 and 2 of 3 test cells). Phase II reporting separates: pixel-pooled IoU, cell-macro over evaluable cells, **positive-cell IoU** (cells with ≥1 reference positive), and background-cell false-positive area.
