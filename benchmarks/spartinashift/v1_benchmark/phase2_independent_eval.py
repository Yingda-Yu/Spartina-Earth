"""Phase II P0 H-EVAL-01 — independent metric verification.

Deliberately does NOT import dataset.py/benchmark evaluation code.
Re-implements, from the frozen pre-declared semantics (PILOT_LABEL_ADAPTER_V1
docstring + BENCHMARK_V1_DATASET_CARD):
  - binary label: y = fraction>=0.90; mixed=(0<fraction<0.90);
    GEODATA background = occ==3; CMSA/CM-SSM background = finite & fraction<=0;
    unknown = notfinite (CMSA) or occ==0|notfinite (GEODATA);
    valid = (y|background) & ~mixed & ~unknown
  - EO valid = native valid raster reprojected (average) to the 30 m grid,
    kept where subpixel fraction >= 5/9
then recomputes TP/FP/FN/TN/IoU/F1/precision/recall per prediction GeoTIFF
of the audited runs and diffs against summary.json.

Synthetic-array unit checks (hand-computed) validate the metric code; they
are NEVER used for performance reporting.

Output: phase2/INDEPENDENT_EVAL_CHECK.json (+ stdout PASS/FAIL summary).
"""
from __future__ import annotations

import glob
import json
import math
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

HERE = Path(__file__).resolve().parent
BENCH = HERE
sys.path.insert(0, str(BENCH))
REPO = BENCH.parents[2]

from dataset import analysis_grid_for_cell, resolve_product_path  # noqa: E402
# NOTE: grid + product path resolution reused (pure I/O); ALL label and
# metric semantics below are re-implemented independently.

RUNS = [
    "e03_unet_trackA_s42",
    "e03_unet_trackE_s1_s42",
    "e03_unet_trackA_s42_trackC_Shandong",
    "rf_both_ID_S2_CMSA2020_s42",
]


def indep_label(grid, cell: str, source: str):
    """Independent binary-label construction from the frozen semantics."""
    path = REPO / "work/issue21/labels_v1" / cell.replace("CNA10K-", "") / \
        f"{source}_30m.tif"
    with rasterio.open(path) as src:
        frac = src.read(1).astype(np.float32)
        occ = src.read(2).astype(np.uint8)
        assert (src.height, src.width) == (grid["height"], grid["width"]), \
            "label support not on analysis grid"
    y = frac >= 0.90
    mixed = (frac > 0.0) & (frac < 0.90)
    notfinite = ~np.isfinite(frac)
    if source.startswith("GEODATA"):
        background = occ == 3
        unknown = (occ == 0) | notfinite
    elif source.startswith("CMSA") or source.startswith("CM-SSM"):
        background = np.isfinite(frac) & (frac <= 0.0)
        unknown = notfinite
    else:
        raise ValueError(source)
    valid = (y | background) & ~mixed & ~unknown
    return y, valid


def indep_eo_valid(pid: str, grid) -> np.ndarray:
    entry = json.load(open(REPO / "work/issue21/export/v02_export_index.json"))
    e = entry["products"]
    rec = next(x for x in e if x["product_id"] == pid)
    role = "dualpol_valid_v2" if "_S1_" in pid else "valid"
    vpath = resolve_product_path(pid, role)
    H, W = grid["height"], grid["width"]
    out = np.zeros((H, W), np.float32)
    with rasterio.open(vpath) as vsrc:
        reproject(np.asarray(vsrc.read(1)).astype(np.uint8), out,
                  src_transform=vsrc.transform, src_crs=vsrc.crs,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(30, 30), resampling=Resampling.average,
                  dst_dtype=np.float32)
    return out >= 5.0 / 9.0


def metrics(pred_bin, ref, mask):
    tp = int(((pred_bin == 1) & (ref == 1) & mask).sum())
    fp = int(((pred_bin == 1) & (ref != 1) & mask).sum())
    fn = int(((pred_bin != 1) & (ref == 1) & mask).sum())
    tn = int(((pred_bin != 1) & (ref != 1) & mask).sum())
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else None
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    return tp, fp, fn, tn, iou, f1, prec, rec


def synth_checks():
    pred = np.array([[1, 1], [0, 0]])
    ref = np.array([[1, 0], [1, 0]])
    mask = np.ones((2, 2), bool)
    tp, fp, fn, tn, iou, f1, prec, rec = metrics(pred, ref, mask)
    assert (tp, fp, fn, tn) == (1, 1, 1, 1)
    assert math.isclose(iou, 1 / 3) and math.isclose(f1, 0.5)
    assert math.isclose(prec, 0.5) and math.isclose(rec, 0.5)
    _, _, _, _, iou0, _, _, _ = metrics(np.zeros((2, 2), int),
                                        np.zeros((2, 2), int), mask)
    assert iou0 is None  # no-positive case: undefined, never 0
    return True


def main() -> int:
    assert synth_checks()
    results = {"synthetic_checks": "PASS", "runs": {}}
    mismatches = 0
    for run in RUNS:
        run_dir = REPO / "work/experiments" / run
        s = json.load(open(run_dir / "summary.json"))
        source = s.get("task_source") or "CMSA_2020"
        # source resolution for track C: same task; for trackE S1 task S1_CMSA2020
        if "trackC_" in run:
            source = "CMSA_2020"
        rows = []
        for split in ("validation", "test"):
            ref_rows = {(r["cell_id"], r["product_id"]): r
                        for r in (s.get(split) or []) if "iou" in r}
            for ppath in sorted((run_dir / "predictions").glob("pred_*.tif")):
                pid = ppath.stem.removeprefix("pred_")
                # parse cell from product id
                cell = "CNA10K-" + pid.split("_")[1]
                if (cell, pid) not in ref_rows:
                    continue
                grid = analysis_grid_for_cell(cell)
                y, valid = indep_label(grid, cell, source)
                evalid = indep_eo_valid(pid, grid)
                mask = valid & evalid
                with rasterio.open(ppath) as psrc:
                    prob = psrc.read(1)
                thr = ref_rows[(cell, pid)].get("threshold",
                                                s.get("frozen_threshold", 0.5))
                pred_bin = (prob >= thr).astype(int)
                tp, fp, fn, tn, iou, f1, prec, rec = metrics(pred_bin, y, mask)
                r = ref_rows[(cell, pid)]
                ok = (r.get("tp") == tp and r.get("fp") == fp and
                      r.get("fn") == fn and r.get("tn") == tn)
                if not ok:
                    mismatches += 1
                rows.append({"split": split, "cell_id": cell, "product_id": pid,
                             "indep_tp": tp, "indep_fp": fp, "indep_fn": fn,
                             "indep_tn": tn, "indep_iou": iou,
                             "summary_tp": r.get("tp"), "summary_fp": r.get("fp"),
                             "summary_fn": r.get("fn"), "summary_tn": r.get("tn"),
                             "match": ok})
        results["runs"][run] = {
            "n_checked": len(rows),
            "n_match": sum(r["match"] for r in rows),
            "pixelpooled_iou_indep": (
                lambda tp, fp, fn: tp / (tp + fp + fn) if (tp + fp + fn) else None)(
                sum(r["indep_tp"] for r in rows),
                sum(r["indep_fp"] for r in rows),
                sum(r["indep_fn"] for r in rows)),
            "rows": rows,
        }
    results["total_mismatches"] = mismatches
    (HERE / "INDEPENDENT_EVAL_CHECK.json").write_text(json.dumps(results, indent=1))
    print(json.dumps({k: v for k, v in results.items() if k != "runs"},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
