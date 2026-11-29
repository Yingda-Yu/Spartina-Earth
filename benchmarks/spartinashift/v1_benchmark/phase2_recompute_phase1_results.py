"""Phase II P0 — independent recomputation of Phase I aggregate results.

Recomputes, directly from work/experiments/*/summary.json per-observation
confusion counts (tp/fp/fn/tn):
  - pixel-pooled IoU/F1 per (run, split)
  - cell-macro IoU/F1 per (run, split)
and diffs both against the regenerated BASELINE_RESULTS.csv (2026-11-29
04:10, commit 9f4a179).

Also runs a synthetic-array unit check of the IoU/F1 formulas (H-EVAL-01
sanity; synthetic arrays are used ONLY to validate the checker, never for
performance reporting).

Output: phase2/PHASE_I_INDEPENDENT_RECOMPUTE.csv (+ stdout PASS/FAIL).
"""
from __future__ import annotations

import csv
import glob
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EXP = REPO / "work/experiments"
BASELINE = HERE / "BASELINE_RESULTS.csv"


def pooled_metrics(sum_tp, sum_fp, sum_fn):
    den = sum_tp + sum_fp + sum_fn
    iou = sum_tp / den if den else None
    denf = 2 * sum_tp + sum_fp + sum_fn
    f1 = 2 * sum_tp / denf if denf else None
    return iou, f1


def synth_check():
    """Tiny hand-computed arrays: pred=[1,1,0,0,1], ref=[1,0,0,0,0]
    -> tp=1 fp=2 fn=0 -> IoU=1/3, F1=0.5."""
    pred = np.array([1, 1, 0, 0, 1]); ref = np.array([1, 0, 0, 0, 0])
    tp = int(((pred == 1) & (ref == 1)).sum())
    fp = int(((pred == 1) & (ref == 0)).sum())
    fn = int(((pred == 0) & (ref == 1)).sum())
    iou, f1 = pooled_metrics(tp, fp, fn)
    assert (tp, fp, fn) == (1, 2, 0), (tp, fp, fn)
    assert math.isclose(iou, 1 / 3) and math.isclose(f1, 0.5)
    # degenerate: no positives anywhere -> IoU must be None (not 0/0 crash)
    iou0, _ = pooled_metrics(0, 0, 0)
    assert iou0 is None
    return True


def recompute(rows_by_runsplit):
    out = []
    for (rid, split), rs in sorted(rows_by_runsplit.items()):
        tp = sum(r.get("tp") or 0 for r in rs)
        fp = sum(r.get("fp") or 0 for r in rs)
        fn = sum(r.get("fn") or 0 for r in rs)
        tn = sum(r.get("tn") or 0 for r in rs)
        piou, pf1 = pooled_metrics(tp, fp, fn)
        cell_ious = [r["iou"] for r in rs if r.get("iou") is not None]
        macro_iou = float(np.mean(cell_ious)) if cell_ious else None
        cell_f1s = [r["f1"] for r in rs if r.get("f1") is not None]
        macro_f1 = float(np.mean(cell_f1s)) if cell_f1s else None
        out.append({
            "run_id": rid, "split": split, "n_obs": len(rs),
            "n_cells_with_iou": len(cell_ious),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "pixelpooled_iou": piou, "pixelpooled_f1": pf1,
            "cellmacro_iou": macro_iou, "cellmacro_f1": macro_f1,
        })
    return out


def main() -> int:
    assert synth_check(), "synthetic metric check failed"
    rows_by_runsplit = defaultdict(list)
    for path in sorted(glob.glob(str(EXP / "*/summary.json"))):
        s = json.load(open(path))
        for split in ("validation", "test"):
            for r in (s.get(split) or []):
                if "iou" not in r:
                    continue
                rows_by_runsplit[(s["run_id"], split)].append(r)

    recomputed = recompute(rows_by_runsplit)
    with open(HERE / "PHASE_I_INDEPENDENT_RECOMPUTE.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(recomputed[0].keys()))
        w.writeheader()
        w.writerows(recomputed)

    # diff vs BASELINE_RESULTS.csv (its iou column = cell-macro point est.)
    base = {}
    with open(BASELINE) as f:
        for r in csv.DictReader(f):
            base[(r["run_id"], r["split"])] = r
    mism = []
    for rec in recomputed:
        b = base.get((rec["run_id"], rec["split"]))
        if b is None:
            mism.append((rec["run_id"], rec["split"], "MISSING_IN_BASELINE"))
            continue
        if not b.get("iou"):
            if rec["cellmacro_iou"] is not None:
                mism.append((rec["run_id"], rec["split"], "BASELINE_EMPTY_BUT_RECOMPUTED"))
            continue
        bi = float(b["iou"])
        if rec["cellmacro_iou"] is None or \
                abs(bi - rec["cellmacro_iou"]) > 5e-4:
            mism.append((rec["run_id"], rec["split"],
                         f"baseline={bi} recomputed={rec['cellmacro_iou']}"))
    extra = set(base) - {(r["run_id"], r["split"]) for r in recomputed}
    print(json.dumps({
        "synthetic_metric_check": "PASS",
        "n_recomputed_run_splits": len(recomputed),
        "n_baseline_rows": len(base),
        "macro_iou_mismatches": mism,
        "baseline_rows_not_recomputable": sorted(extra),
        "csv": str(HERE / "PHASE_I_INDEPENDENT_RECOMPUTE.csv"),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
