#!/usr/bin/env python3
"""Phase IX geographic mechanism analysis over EXISTING run metadata/results.

No training, no inference, no protected labels.  Joins:
  * V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv (93 runs; dev-fold metrics)
  * TRAINING_QUEUE_V3 metadata (label-support source families, support)
  * TEMPORAL_PROVENANCE_EXTENSION_V1.csv (actual S1/S2 dates)
  * fold_split() membership (metadata only)

Outputs fold-level covariates and descriptive rank associations.  These are
associations across few folds, NOT causal mechanism estimates.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
GEO_CSV = P2 / "V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv"
PROV_CSV = P2 / "TEMPORAL_PROVENANCE_EXTENSION_V1.csv"
OUT_CSV = P2 / "GEOGRAPHIC_GENERALIZATION_PHASE_IX_RESULTS.csv"
OUT_JSON = REPO / "work/experiments_phase3/phase9/GEO_MECHANISM_SUMMARY.json"


def load_geo():
    spec = importlib.util.spec_from_file_location(
        "geo9", REPO / "scripts/benchmarks/spartinashift/"
        "run_phase8_geographic_generalization.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


def spearman(xs, ys):
    if len(xs) < 4:
        return None
    rx = np.argsort(np.argsort(xs)).astype(float)
    ry = np.argsort(np.argsort(ys)).astype(float)
    rx -= rx.mean(); ry -= ry.mean()
    den = float(np.sqrt((rx ** 2).sum() * (ry ** 2).sum()))
    return float((rx * ry).sum() / den) if den else None


def main():
    g = load_geo()
    queue = json.load(open(g.B.QUEUE))["dev_queue"]
    qmeta = {u["cell_id"]: u for u in queue}
    prov = list(csv.DictReader(open(PROV_CSV)))
    offsets = defaultdict(list)
    for r in prov:
        if r["sensor"] == "sentinel2" and r.get("s1s2_offset_median_days"):
            pass
    # provenance extension is per product; compute per-cell S1/S2 same-tertile
    by_ct = defaultdict(dict)
    import datetime as dt
    for r in prov:
        if r["sensor"] in ("sentinel1", "sentinel2") and r["year"] == "2020":
            by_ct[(r["cell_id"], r["tertile"])][r["sensor"]] = r
    cell_off = defaultdict(list)
    for (cell, _t), d in by_ct.items():
        if "sentinel1" in d and "sentinel2" in d:
            a = dt.datetime.fromisoformat(d["sentinel1"]["sensing_datetime_utc"])
            b = dt.datetime.fromisoformat(d["sentinel2"]["sensing_datetime_utc"])
            cell_off[cell].append(abs((a - b).total_seconds()) / 86400)

    runs = [r for r in csv.DictReader(open(GEO_CSV))
            if r["status"] == "OK" and r["transfer_iou_frozen"]]
    by_fold_arm = defaultdict(list)
    for r in runs:
        by_fold_arm[(r["fold_group"], r["arm"])].append(r)

    folds = sorted({r["fold_group"] for r in runs})
    out_rows = []
    for fold in folds:
        try:
            split = g.fold_split(fold) if not fold.startswith("FS-") else None
        except Exception:
            split = None
        eval_units = split["eval_units"] if split else []
        train_units = split["train_units"] if split else []
        cells = [u["cell_id"] for u in eval_units]
        src = Counter()
        for c in cells:
            u = qmeta.get(c)
            if not u:
                continue
            sources = (u.get("label_support_availability") or {}) \
                .get("defining_modern_sources") or ["UNKNOWN"]
            for s in sources:
                src[s] += 1
        offs = [statistics.median(cell_off[c]) for c in cells if cell_off.get(c)]
        for arm in ("V7B", "V7E", "V7D"):
            rs = by_fold_arm.get((fold, arm), [])
            if not rs:
                continue
            ious = [float(r["transfer_iou_frozen"]) for r in rs]
            prec = [float(r["transfer_precision_frozen"]) for r in rs
                    if r["transfer_precision_frozen"]]
            rec = [float(r["transfer_recall_frozen"]) for r in rs
                   if r["transfer_recall_frozen"]]
            gains = []
            for r in rs:
                base = float(r["transfer_iou_frozen"])
                best = base
                for k, v in r.items():
                    if k.startswith("sens_thr_") and v:
                        try:
                            best = max(best, float(v))
                        except ValueError:
                            pass
                gains.append(best - base)
            first = rs[0]
            out_rows.append({
                "analysis": "FOLD_COVARIATES",
                "fold": fold, "fold_kind": first["fold_kind"], "arm": arm,
                "n_seeds": len(rs),
                "iou_mean": round(statistics.mean(ious), 6),
                "iou_sd": round(statistics.pstdev(ious), 6) if len(ious) > 1 else 0,
                "precision_mean": round(statistics.mean(prec), 6) if prec else "",
                "recall_mean": round(statistics.mean(rec), 6) if rec else "",
                "n_eval_units": first["n_eval_units"],
                "n_eval_items": first["n_eval_items"],
                "n_positive_bearing_items": first["n_eval_items_positive_bearing"],
                "n_train_units": first["n_train_units"],
                "threshold_best_gain_mean": round(statistics.mean(gains), 6),
                "s1s2_offset_median_days_eval": round(statistics.median(offs), 3)
                    if offs else "",
                "label_source_mix_eval_json": json.dumps(dict(src)),
                "province": (eval_units[0].get("province", "")
                             if eval_units and len({u.get("province") for u in eval_units}) == 1
                             else "MIXED"),
                "coastal_segment": (eval_units[0].get("coastal_segment", "")
                    if eval_units and len({u.get("coastal_segment") for u in eval_units}) == 1
                    else "MIXED"),
                "note": "association only; fold support/training pools differ"})

    cols = list(out_rows[0])
    with open(OUT_CSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(out_rows)

    # association across LOPO folds (B only) and all non-FS folds
    summary = {"generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
               "n_fold_arm_rows": len(out_rows), "associations": {}}
    for subset in ("LOPO", "ALL_REGIONAL"):
        rows = [r for r in out_rows if r["arm"] == "V7B" and
                (r["fold_kind"] == "LOPO" if subset == "LOPO"
                 else r["fold_kind"] in ("LOPO", "LOEO", "N2S", "S2N"))]
        y = [r["iou_mean"] for r in rows]
        for field in ("n_eval_units", "n_eval_items",
                      "n_positive_bearing_items", "n_train_units",
                      "threshold_best_gain_mean",
                      "s1s2_offset_median_days_eval"):
            pairs = [(float(r[field]), r["iou_mean"]) for r in rows
                     if r[field] != ""]
            if len(pairs) >= 4:
                summary["associations"][f"{subset}:iou_vs_{field}"] = {
                    "spearman_rank_corr_descriptive": round(
                        spearman([p[0] for p in pairs], [p[1] for p in pairs]), 3),
                    "n_folds": len(pairs)}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    print("wrote", OUT_CSV)


if __name__ == "__main__":
    main()
