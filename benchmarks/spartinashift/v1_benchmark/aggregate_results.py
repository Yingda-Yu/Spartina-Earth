#!/usr/bin/env python3
"""Aggregate work/experiments/*/summary.json into the scientific
evaluation CSVs (P1 deliverables 8-11):
  BASELINE_RESULTS.csv          per-run pooled rows + CIs
  PER_REGION_RESULTS.csv        per region × run
  PER_SENSOR_RESULTS.csv        per sensor × run
  PER_YEAR_RESULTS.csv          per year × run
Every row carries run_id, git_sha, result_class (SILVER-SUPERVISED), and
per-cell bootstrap CIs where computable. Cells without label positives
contribute counts but iou=None (recorded, never hidden).
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "engineering" / "metrics"))
from spatial_bootstrap import cluster_bootstrap_ci  # noqa: E402

OUT_FIELDS = ["run_id", "task", "model", "seed", "variant", "split", "result_class",
              "git_sha", "frozen_threshold", "n_cells", "n_obs", "iou", "iou_lo",
              "iou_hi", "f1", "precision", "recall", "boundary_f1_2px",
              "small_patch_recall", "area_bias_ha", "abs_area_error_ha",
              "ece", "brier", "nll", "n_pos_px", "n_eval_px"]


SENSOR_OF_TOKEN: dict[str, str] = {
    "L8": "landsat8", "L7": "landsat7", "S2": "sentinel2", "S1": "sentinel1",
}


def derive_obs_fields(r: dict) -> dict:
    """Deep-run per-cell rows lack region/sensor/year; derive them from
    the frozen split roles and the product-id token convention."""
    pid = r.get("product_id") or ""
    parts = pid.split("_")
    out = dict(r)
    if not r.get("region") and r.get("cell_id"):
        from tasks import build_roles
        out["region"] = build_roles()["cell_provinces"].get(r["cell_id"])
    if not r.get("sensor") and len(parts) >= 3:
        out["sensor"] = SENSOR_OF_TOKEN.get(parts[2])
    if not r.get("year") and len(parts) >= 4 and parts[3].isdigit():
        out["year"] = int(parts[3])
    return out


def collect(split_name: str) -> list[dict]:
    rows = []
    for path in sorted(glob.glob(str(REPO / "work/experiments/*/summary.json"))):
        s = json.load(open(path))
        per = s.get(split_name) or []
        for r in per:
            if "iou" not in r:
                continue
            r = derive_obs_fields(r)
            rows.append({
                "run_id": s["run_id"], "task": s.get("task"),
                "model": (s["model"].get("type") if isinstance(s.get("model"), dict)
                          else s.get("model")),
                "seed": s.get("seed"),
                "variant": (s.get("variant")
                            or (s["model"].get("variant", "")
                                if isinstance(s.get("model"), dict) else "")),
                "split": split_name, "result_class": s.get("result_class"),
                "git_sha": s.get("git_sha"),
                "frozen_threshold": s.get("frozen_threshold"),
                "cell_id": r.get("cell_id"), "product_id": r.get("product_id"),
                "region": r.get("region"),
                "sensor": r.get("sensor"), "year": r.get("year"),
                "iou": r.get("iou"), "f1": r.get("f1"),
                "precision": r.get("precision"), "recall": r.get("recall"),
                "boundary_f1_2px": r.get("boundary_f1_2px"),
                "small_patch_recall": r.get("spr9"),
                "area_bias_ha": r.get("signed_area_bias"),
                "abs_area_error_ha": r.get("abs_area_error_ha"),
                "ece": r.get("ece"), "brier": r.get("brier"), "nll": r.get("nll"),
                "n_pos_px": (r.get("tp", 0) or 0) + (r.get("fn", 0) or 0),
                "n_eval_px": (r.get("tp", 0) or 0) + (r.get("fp", 0) or 0)
                             + (r.get("fn", 0) or 0) + (r.get("tn", 0) or 0),
            })
    return rows


def pooled(rows: list[dict]) -> dict:
    if not rows:
        return {}
    cells = sorted({r["cell_id"] for r in rows if r["cell_id"]})
    ious = [r["iou"] for r in rows if r["iou"] is not None and np.isfinite(r["iou"])]
    out = {"n_obs": len(rows), "n_cells": len(cells)}
    if len(ious) >= 2:
        cl = [r["cell_id"] for r in rows if r["iou"] is not None]
        if len(set(cl)) >= 2:
            p, lo, hi, _ = cluster_bootstrap_ci(ious, cl, n_boot=2000, seed=2026)
            out.update({"iou": round(p, 4), "iou_lo": round(lo, 4),
                        "iou_hi": round(hi, 4)})
        else:
            out.update({"iou": round(float(np.mean(ious)), 4),
                        "iou_lo": "n/a_1cell", "iou_hi": "n/a_1cell"})
    elif ious:
        out.update({"iou": round(ious[0], 4), "iou_lo": "", "iou_hi": ""})
    else:
        out.update({"iou": "", "iou_lo": "", "iou_hi": ""})
    for k in ("f1", "precision", "recall", "boundary_f1_2px",
              "small_patch_recall", "area_bias_ha", "abs_area_error_ha",
              "ece", "brier", "nll"):
        vals = [r[k] for r in rows if r.get(k) is not None and np.isfinite(r[k])]
        out[k] = round(float(np.mean(vals)), 4) if vals else ""
    out["n_pos_px"] = sum(r["n_pos_px"] for r in rows)
    out["n_eval_px"] = sum(r["n_eval_px"] for r in rows)
    return out


def group_rows(rows: list[dict], key: str) -> dict:
    g = defaultdict(list)
    for r in rows:
        g[r.get(key)].append(r)
    return g


def main() -> int:
    all_rows = []
    baseline_rows = []
    for split in ("validation", "test"):
        rows = collect(split)
        all_rows.extend(rows)
        groups = defaultdict(list)
        for r in rows:
            groups[(r["run_id"], r["task"], r["model"], r["seed"],
                    r["variant"])].append(r)
        for k, rs in sorted(groups.items()):
            p = pooled(rs)
            baseline_rows.append({
                "run_id": k[0], "task": k[1], "model": k[2], "seed": k[3],
                "variant": k[4], "split": split, **p})

    # BASELINE_RESULTS.csv
    with open(HERE / "BASELINE_RESULTS.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in baseline_rows:
            w.writerow(r)

    # per region / sensor / year (test split only, grouped by run x key)
    test_rows = [r for r in all_rows if r["split"] == "test"]
    for name, key in (("PER_REGION_RESULTS.csv", "region"),
                      ("PER_SENSOR_RESULTS.csv", "sensor"),
                      ("PER_YEAR_RESULTS.csv", "year")):
        g = defaultdict(list)
        for r in test_rows:
            g[(r["run_id"], r.get(key))].append(r)
        with open(HERE / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["run_id", key, "n_obs", "n_cells", "iou", "iou_lo",
                        "iou_hi", "f1", "n_pos_px"])
            for (rid, kv), rs in sorted(g.items(), key=lambda t: str(t[0])):
                p = pooled(rs)
                w.writerow([rid, kv, p.get("n_obs", 0),
                            p.get("n_cells", 0), p.get("iou", ""),
                            p.get("iou_lo", ""), p.get("iou_hi", ""),
                            p.get("f1", ""), p.get("n_pos_px", 0)])
    print(f"baseline rows: {len(baseline_rows)}; test obs rows: {len(test_rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
