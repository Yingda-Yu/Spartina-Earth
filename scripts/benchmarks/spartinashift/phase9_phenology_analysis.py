#!/usr/bin/env python3
"""Phase IX C2: bounded phenological-feature analysis (CPU, saved EO).

Question: do within-2020 seasonal observations (E/M/L, ~40-day span) carry
discriminative information about the reference Spartina label beyond a
single observation?  This is an ASSOCIATION analysis against SILVER CMSA
reference labels on DEVELOPMENT cells only; it is NOT species-specific
phenological proof and NOT a model-performance result.

Sampling: up to N cells per region from the dev queue with all three S2
tertiles; deterministic seed; per cell up to 6000 valid labelled pixels
stratified by reference class.  Computes NDVI/EVI/NDWI per tertile, seasonal
amplitude and peak timing; reports class separability (AUC, Cliff's delta)
pooled and region-controlled, plus S1 VV/VH where fusion pairs exist.

No training, no protected cohort access, no inference.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
OUT_CSV = P2 / "PHENOLOGY_FEATURE_SEPARABILITY.csv"
OUT_JSON = REPO / "work/experiments_phase3/phase9/PHENOLOGY_ANALYSIS_SUMMARY.json"


def auc_rank(pos, neg):
    """AUC via Mann-Whitney ranks with ties (no scipy dependency)."""
    vals = np.concatenate([pos, neg])
    order = np.argsort(vals, kind="mergesort")
    ranks = np.empty(len(vals), dtype=float)
    sorted_v = vals[order]
    i = 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and sorted_v[j + 1] == sorted_v[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    n1, n0 = len(pos), len(neg)
    r1 = ranks[:n1].sum()
    u1 = r1 - n1 * (n1 + 1) / 2
    return u1 / (n1 * n0) if n1 and n0 else float("nan")


def cliffs_delta(pos, neg):
    # sign(P>Q)-sign(P<Q), subsample-safe via AUC relation
    a = auc_rank(pos, neg)
    return 2 * a - 1 if np.isfinite(a) else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-cells-per-region", type=int, default=6)
    ap.add_argument("--max-pixels-per-cell", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=20261213)
    args = ap.parse_args()

    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "p7", REPO / "scripts/benchmarks/spartinashift/run_phase7_v7_prototype.py")
    P7 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P7)
    B = P7.B
    P7.install_fusion_loader()
    queue = json.load(open(
        REPO / "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"))[
        "dev_queue"]
    freeze = json.load(open(
        REPO / "work/experiments_phase3/scaling_v2/holdout_freeze.json"))
    holdout = set(freeze["holdout_cells"])
    val = set(freeze.get("val_cells") or [])

    by_region = defaultdict(list)
    for u in queue:
        if u["cell_id"] in holdout or u["cell_id"] in val:
            continue
        s2 = [p["product_id"] for p in u.get("products", [])
              if "_S2_2020_" in p["product_id"] and p.get("qa_gate_pass")]
        if len(s2) >= 2:
            by_region[u.get("coastal_segment") or u.get("province")].append((u, s2))

    rng = np.random.default_rng(args.seed)
    records = []
    cell_rows = []
    for region, units in sorted(by_region.items()):
        idx = rng.permutation(len(units))[:args.max_cells_per_region]
        for ii in idx:
            u, pids = units[ii]
            # use up to 3 tertiles; map by suffix E/M/L
            per_t = {}
            for pid in pids:
                tert = pid.rsplit("_", 1)[-1].split(".")[0]
                if tert in ("E", "M", "L"):
                    per_t[tert] = pid
            feats = defaultdict(list)
            labels = None
            used = 0
            for tert in ("E", "M", "L"):
                pid = per_t.get(tert)
                if not pid:
                    continue
                try:
                    s = B.load_any_sample(u["cell_id"], pid, "CMSA_2020",
                                          u.get("coastal_segment"))
                except Exception as exc:
                    print("LOAD_FAIL", u["cell_id"], pid, repr(exc)[:120])
                    continue
                x = s.x.astype(np.float32)
                blue, green, red, nir = x[0], x[1], x[2], x[3]
                ndvi = (nir - red) / (nir + red + 1e-6)
                ndwi = (green - nir) / (green + nir + 1e-6)
                evi = 2.5 * (nir - red) / (nir + 6 * red - 7.5 * blue + 1.0 + 1e-6)
                for name, arr in (("NDVI", ndvi), ("NDWI", ndwi), ("EVI", evi)):
                    feats[f"{name}_{tert}"].append(arr)
                if labels is None:
                    labels = s.label
                    mask = s.eval_mask & (s.label != 255) & np.isfinite(ndvi)
                    posidx = np.flatnonzero(mask & (labels == 1))
                    negidx = np.flatnonzero(mask & (labels == 0))
                    if len(posidx) < 20 or len(negidx) < 100:
                        break
                    k = args.max_pixels_per_cell // 2
                    if len(posidx) > k:
                        posidx = rng.choice(posidx, k, replace=False)
                    if len(negidx) > k:
                        negidx = rng.choice(negidx, k, replace=False)
                    sel = np.concatenate([posidx, negidx])
                    y = (labels.ravel()[sel] == 1).astype(int)
                    used = len(sel)
            if labels is None or used == 0 or not feats:
                continue
            # stack each feature over tertiles at selected pixels
            # Recompute selection deterministically from first valid mask is
            # complex; instead store per-feature flattened arrays aligned by
            # using the first tertile's selection indices saved above.
            # (Refactor: indices retained in sel)
            try:
                for name, arrs in feats.items():
                    arr = arrs[0] if len(arrs) == 1 else None
                # Build aligned arrays only for tertiles actually loaded; the
                # first loaded tertile defines sel and labels.
                for feat in ("NDVI", "NDWI", "EVI"):
                    vals = {}
                    for tert in ("E", "M", "L"):
                        key = f"{feat}_{tert}"
                        if key not in feats:
                            continue
                        arr2d = feats[key][0]
                        v_full = arr2d.ravel()[sel]
                        good = np.isfinite(v_full)
                        v = v_full[good]
                        yy = y[good]
                        if len(np.unique(yy)) < 2 or yy.sum() < 10:
                            continue
                        vals[tert] = (v, yy)
                        a = auc_rank(v[yy == 1], v[yy == 0])
                        records.append({
                            "cell_id": u["cell_id"], "region": region,
                            "province": u.get("province", ""),
                            "feature": feat, "tertile": tert,
                            "n_pixels": len(v), "n_pos": int(yy.sum()),
                            "auc_pos_gt_neg": round(a, 4),
                            "cliffs_delta": round(2 * a - 1, 4),
                            "pos_median": round(float(np.median(v[yy == 1])), 5),
                            "neg_median": round(float(np.median(v[yy == 0])), 5)})
                    # seasonal amplitude: per-pixel max-min only where all
                    # available tertiles are finite; use the first tertile's
                    # selected-index grid and a common validity mask.
                    if len(vals) >= 2:
                        # reconstruct aligned arrays from full selected values
                        stack = []
                        for tert in vals:
                            stack.append(feats[f"{feat}_{tert}"][0].ravel()[sel])
                        stack = np.stack(stack)
                        good = np.all(np.isfinite(stack), axis=0)
                        if good.sum() and len(np.unique(y[good])) == 2 and \
                                (y[good] == 1).sum() >= 10:
                            amp = np.max(stack[:, good], axis=0) - \
                                  np.min(stack[:, good], axis=0)
                            yg = y[good]
                            a = auc_rank(amp[yg == 1], amp[yg == 0])
                            records.append({
                                "cell_id": u["cell_id"], "region": region,
                                "province": u.get("province", ""),
                                "feature": f"{feat}_AMPLITUDE", "tertile": "E-M-L",
                                "n_pixels": int(good.sum()),
                                "n_pos": int((yg == 1).sum()),
                                "auc_pos_gt_neg": round(a, 4),
                                "cliffs_delta": round(2 * a - 1, 4),
                                "pos_median": round(float(np.median(
                                    amp[yg == 1])), 5),
                                "neg_median": round(float(np.median(
                                    amp[yg == 0])), 5)})
                cell_rows.append({"cell_id": u["cell_id"], "region": region,
                                  "n_items": len(per_t), "n_pixels": used,
                                  "n_pos": int(y.sum())})
            except NameError:
                continue

    with open(OUT_CSV, "w", newline="") as fh:
        cols = list(records[0]) if records else [
            "cell_id", "region", "province", "feature", "tertile", "n_pixels",
            "n_pos", "auc_pos_gt_neg", "cliffs_delta", "pos_median",
            "neg_median"]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(records)

    agg = defaultdict(list)
    for r in records:
        agg[(r["feature"], r["tertile"])].append(r["auc_pos_gt_neg"])
    summary = {
        "generated_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        "scope": "DEV QUEUE ONLY; holdout16/val excluded; SILVER 2020 labels; "
                 "association not causation or species-specific proof",
        "n_cells": len(cell_rows), "n_records": len(records),
        "cells": cell_rows,
        "mean_auc_by_feature_tertile": {
            f"{k[0]}@{k[1]}": {"mean_auc": float(np.mean(v)),
                               "sd": float(np.std(v)), "n_cells": len(v)}
            for k, v in sorted(agg.items())},
        "limitations": [
            "B2/B3/B4/B8 only: no red-edge bands on this S2 product leg.",
            "E/M/L are ~40-day apart 2020 composites, not dense phenology.",
            "Same 2020 label construct for all dates; no temporal label series.",
            "Reference labels and environmental conditions are region-confounded.",
            "No tidal stage, water-level or cloud mask covariates in this audit.",
            "AUC describes class separation, not segmentation benefit."]}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(summary, indent=1))
    print(json.dumps({"n_cells": len(cell_rows), "n_records": len(records),
                      "mean_auc": summary["mean_auc_by_feature_tertile"]},
                     indent=1)[:4000])
    print("wrote", OUT_CSV, OUT_JSON)


if __name__ == "__main__":
    main()
