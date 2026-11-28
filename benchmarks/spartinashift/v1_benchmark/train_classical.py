#!/usr/bin/env python3
"""E01 RF / E02 XGBoost classical baselines (pixel-level).

Feature variants: raw | indices | both (equal budget across variants).
Threshold frozen on validation cells; test evaluated once. All pixels
are train/eval cells only; no test statistics ever enter features,
normalization (raw-band scale-free features: no normalization applied
beyond NaN masking), or threshold selection.

Usage:
  python train_classical.py --task ID_S2_CMSA2020 --model rf \
      --variant both --seed 42 [--smoke]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import load_sample, SENSOR_FAMILY  # noqa: E402
from features import common_feature_matrix, feature_matrix  # noqa: E402
from evaluate import (per_cell_metrics, small_patch_recall,  # noqa: E402
                      export_prediction_geotiff)
from models import make_rf, make_xgb  # noqa: E402
from tasks import TASKS, build_roles, samples_for_task  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


def cell_arrays(items: list[dict], variant: str, region_of=None,
                common_schema: bool = False):
    """Feature table + labels + masks per item (pixel rows).
    common_schema=True uses the cross-sensor common band schema
    (Track D); per-item family still drives band selection."""
    X_parts, y_parts, meta = [], [], []
    feature_names = None
    for it in items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        fam = SENSOR_FAMILY[s.sensor]
        if fam == "s1":
            # SAR: no spectral indices; raw bands only
            feats, names = s.x, list(s.band_names)
        elif common_schema:
            feats, names = common_feature_matrix(s.x, s.band_names, fam,
                                                 variant)
        else:
            feats, names = feature_matrix(s.x, s.band_names, fam, variant)
        feature_names = feature_names or names
        assert names == feature_names, (it["product_id"], names, feature_names)
        C, H, W = feats.shape
        mask = (s.eval_mask & np.isfinite(feats).all(axis=0))
        X = feats[:, mask].T  # (N, C)
        y = s.label[mask].astype(int)
        if X.shape[0] == 0:
            continue
        X_parts.append(X)
        y_parts.append(y)
        meta.append({"cell_id": s.cell_id, "product_id": s.product_id,
                     "region": s.region, "shape": (H, W), "mask": mask,
                     "label": s.label, "grid_sample": s})
    return X_parts, y_parts, meta, feature_names


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--model", choices=["rf", "xgb"], required=True)
    ap.add_argument("--variant", choices=["raw", "indices", "both"], default="both")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--max-train-px", type=int, default=None,
                    help="seeded subsample of training pixels (equal budget "
                         "across models; recorded)")
    ap.add_argument("--cells-train", default=None,
                    help="comma-separated cell override (Track C)")
    ap.add_argument("--cells-test", default=None,
                    help="comma-separated cell override (Track C)")
    ap.add_argument("--run-tag", default="",
                    help="extra run-id tag, e.g. trackC_Zhejiang")
    ap.add_argument("--obs-limit", type=int, default=None,
                    help="seeded per-cell observation subsample (Track F)")
    args = ap.parse_args()

    roles = build_roles()
    ct = args.cells_train.split(",") if args.cells_train else None
    ce = args.cells_test.split(",") if args.cells_test else None
    train_items = samples_for_task(args.task, "train", roles, cells_override=ct,
                                   obs_limit=args.obs_limit)
    val_items = samples_for_task(args.task, "validation", roles)
    test_items = samples_for_task(args.task, "test", roles, cells_override=ce)
    hold_items = []
    if args.smoke:
        train_items, val_items, test_items, hold_items = \
            train_items[:2], val_items[:1], test_items[:1], hold_items[:1]

    tinfo = TASKS[args.task]
    tr_info = TASKS.get(tinfo.get("train_task"), tinfo)
    TASK_FAM = {"s2": "s2", "landsat": "landsat", "s1": "s1", "s2+s1": "s2"}
    common_schema = TASK_FAM[tr_info["family"]] != TASK_FAM[tinfo["family"]]

    t0 = time.time()
    Xtr, ytr, mtr, feat_names = cell_arrays(train_items, args.variant,
                                            common_schema=common_schema)
    Xva, yva, mva, _ = cell_arrays(val_items, args.variant,
                                   common_schema=common_schema)
    Xte, yte, mte, _ = cell_arrays(test_items, args.variant,
                                   common_schema=common_schema)
    Xho, yho, mho, _ = cell_arrays(hold_items, args.variant,
                                   common_schema=common_schema)
    Xtr_all = np.concatenate(Xtr)
    ytr_all = np.concatenate(ytr)
    subsample_info = None
    if args.max_train_px is not None and Xtr_all.shape[0] > args.max_train_px:
        rng = np.random.default_rng(args.seed)
        idx = rng.permutation(Xtr_all.shape[0])[:args.max_train_px]
        Xtr_all, ytr_all = Xtr_all[idx], ytr_all[idx]
        subsample_info = {"max_train_px": args.max_train_px,
                          "n_used": int(idx.shape[0]), "seeded": True}
    print(f"{args.model}/{args.variant} s{args.seed} task={args.task}: "
          f"train px={Xtr_all.shape[0]} feats={Xtr_all.shape[1]} "
          f"pos_frac={ytr_all.mean():.4f} cells={len(mtr)}")

    clf = (make_rf(args.seed) if args.model == "rf" else make_xgb(args.seed))
    clf.fit(Xtr_all, ytr_all)

    def prob_of(m):
        s = m["grid_sample"]
        fam = SENSOR_FAMILY[s.sensor]
        if fam == "s1":
            feats = s.x
        elif common_schema:
            feats, _ = common_feature_matrix(s.x, s.band_names, fam,
                                             args.variant)
        else:
            feats, _ = feature_matrix(s.x, s.band_names, fam, args.variant)
        return clf.predict_proba(feats[:, m["mask"]].T)[:, 1]

    # threshold frozen on validation
    val_probs = []
    for m in mva:
        H, W = m["shape"]
        p = np.full((H, W), np.nan, dtype=np.float32)
        p[m["mask"]] = prob_of(m)
        val_probs.append((p, m))

    def cell_metrics_from_prob(p, m, threshold):
        s = m["grid_sample"]
        mask = m["mask"]
        return per_cell_metrics(np.nan_to_num(p, nan=0.0), s.label, mask,
                                threshold=threshold)

    best_t, best_iou = 0.5, -1.0
    for t in np.arange(0.3, 0.71, 0.05):
        ious = [r["iou"] for p, m in val_probs
                if (r := cell_metrics_from_prob(p, m, float(t)))["iou"] is not None
                and np.isfinite(r["iou"])]
        if ious and np.mean(ious) > best_iou:
            best_iou, best_t = float(np.mean(ious)), float(t)

    def eval_set(meta, probs, name):
        rows = []
        for p, m in zip(probs, meta):
            r = cell_metrics_from_prob(p, m, best_t)
            s = m["grid_sample"]
            r["spr9"] = small_patch_recall(p >= best_t, s.label.astype(int),
                                           m["mask"])
            r.update({"split": name, "cell_id": m["cell_id"],
                      "product_id": m["product_id"], "region": m["region"],
                      "sensor": s.sensor, "year": int(m["product_id"].split("_")[3])
                      if m["product_id"].split("_")[3].isdigit() else None})
            rows.append(r)
        return rows

    val_rows = eval_set(mva, [p for p, _ in val_probs], "validation")
    test_probs = []
    for m in mte:
        H, W = m["shape"]
        p = np.full((H, W), np.nan, dtype=np.float32)
        p[m["mask"]] = prob_of(m)
        test_probs.append(p)
    hold_probs = []
    for m in mho:
        H, W = m["shape"]
        p = np.full((H, W), np.nan, dtype=np.float32)
        p[m["mask"]] = prob_of(m)
        hold_probs.append(p)
    test_rows = eval_set(mte, test_probs, "test")
    hold_rows = eval_set(mho, hold_probs, "cross_region_holdout")

    # prediction export (GeoTIFF) for test cells
    run_id = f"{args.model}_{args.variant}_{args.task}_s{args.seed}" + \
        (f"_{args.run_tag}" if args.run_tag else "") + \
        ("_smoke" if args.smoke else "")
    pred_dir = REPO_ROOT / "work/experiments" / run_id / "predictions"
    for p, m in zip(test_probs + hold_probs, mte + mho):
        grid = None
        from dataset import analysis_grid_for_cell
        grid = analysis_grid_for_cell(m["cell_id"])
        export_prediction_geotiff(np.nan_to_num(p, nan=0.0),
                                  (p >= best_t).astype(np.uint8), grid,
                                  pred_dir / f"pred_{m['product_id']}.tif")

    summary = {
        "run_id": run_id, "task": args.task, "model": args.model,
        "variant": args.variant, "seed": args.seed, "smoke": args.smoke,
        "feature_names": feat_names,
        "cells_train": ct, "cells_test": ce,
        "track_c_leave_one_region_out": bool(ct is not None),
        "cross_sensor_common_schema": common_schema,
        "obs_limit": args.obs_limit,
        "train_pixel_subsample": subsample_info,
        "n_train_pixels": int(Xtr_all.shape[0]),
        "pos_frac_train": float(ytr_all.mean()),
        "frozen_threshold": best_t,
        "validation": val_rows, "test": test_rows,
        "cross_region_holdout": hold_rows,
        "train_seconds": round(time.time() - t0, 1),
        "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                           cwd=REPO_ROOT, text=True).strip(),
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "result_class": "SILVER-SUPERVISED",
    }
    out = REPO_ROOT / "work/experiments" / run_id
    out.mkdir(parents=True, exist_ok=True)
    json.dump(summary, open(out / "summary.json", "w"), indent=1)

    def mean_iou(rows):
        v = [r["iou"] for r in rows
             if r["iou"] is not None and np.isfinite(r["iou"])]
        return round(float(np.mean(v)), 4) if v else None

    print(json.dumps({"run_id": run_id, "frozen_threshold": best_t,
                      "val_iou": mean_iou(val_rows), "test_iou": mean_iou(test_rows),
                      "holdout_iou": mean_iou(hold_rows),
                      "train_seconds": summary["train_seconds"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
