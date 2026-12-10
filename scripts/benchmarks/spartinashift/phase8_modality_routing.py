#!/usr/bin/env python3
"""Phase VIII modality-aware deployment analysis (CPU, saved artifacts only).

Pairs dedicated optical-only V7A (4ch) and fusion V7B (6ch) prediction
GeoTIFFs on the SAME 16-cell exploratory holdout items, recomputes pooled
confusion counts at each run's frozen threshold, and evaluates:

  * serve-fusion (B, all SAR available);
  * missing-SAR -> dedicated optical fallback (A) vs the measured broken B;
  * oracle item routing (NOT deployable; uses labels; upper bound only);
  * per-region pooled IoU for A and B;
  * confidence-based selective risk/coverage and reliability bins.

No inference and no protected-cohort access: only the frozen exploratory
holdout labels are read (allowed for development evaluation).
"""

from __future__ import annotations

import csv
import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import rasterio

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
OUT_CSV = P2 / "MODALITY_ROUTING_RESULTS.csv"
OUT_REGION_CSV = P2 / "MODALITY_ROUTING_BY_REGION.csv"
OUT_JSON = REPO / "work/experiments_phase3/phase8_runs/MODALITY_ROUTING_SUMMARY.json"
SEEDS = (42, 17, 2026, 7, 123)


def load_module(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SC = load_module("p8_scaling",
                 "scripts/benchmarks/spartinashift/run_phase8_v7_scaling.py")
P7 = SC.P7
B = SC.B
P4 = SC.P4
P7.install_fusion_loader()


def confusion(prob, label, mask, thr):
    pred = prob >= thr
    tp = int(((pred == 1) & (label == 1) & mask).sum())
    fp = int(((pred == 1) & (label != 1) & mask).sum())
    fn = int(((pred == 0) & (label == 1) & mask).sum())
    return tp, fp, fn


def metrics(tp, fp, fn):
    denom = tp + fp + fn
    return {"iou": tp / denom if denom else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "tp": tp, "fp": fp, "fn": fn}


def main():
    _val, fus_items, _freeze, _sd, _meta = SC.eval_domain()
    # A (4ch S2-leg) and B (6ch fusion) use DIFFERENT product-id names for
    # the same observation: key everything by (cell_id, s2 product id).
    samples = {}
    for it in fus_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        mask = s.eval_mask & (s.label != 255)
        if mask.sum() and ((s.label == 1) & mask).any():
            key = (it["cell_id"], it["s2_pid"])
            samples[key] = (s, mask, it.get("region"), it["product_id"])
    summary = {"generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
               "scope": "16-cell EXPLORATORY holdout; dev only; GOLD=0",
               "n_positive_items": len(samples), "pairs": []}
    rows, region_rows = [], []
    for seed in SEEDS:
        runs = {}
        for arm in ("A", "B"):
            rid = f"V7{arm}_k100_s{seed}"
            d = P7.EXP / rid
            met = json.load(open(d / "metrics.json"))
            runs[arm] = {
                "dir": d, "thr": float(met["val_thr_frozen"]),
                "files": {p.name[5:].removesuffix(".tif"): p for p in
                          (d / "predictions").glob("pred_*.tif")}}
        tot = {k: [0, 0, 0] for k in ("A", "B", "ORACLE")}
        reg = {}
        conf = {"A": [], "B": []}
        reliability = {k: {"n": [0] * 10, "pos": [0] * 10,
                           "conf_sum": [0.0] * 10,
                           "acc_sum": [0.0] * 10} for k in ("A", "B")}
        n_items = 0
        for key, (s, mask, region, b_pid) in samples.items():
            cell, s2_pid = key
            a_pid = s2_pid
            if a_pid not in runs["A"]["files"] or b_pid not in runs["B"]["files"]:
                continue
            probs = {"A": None, "B": None}
            with rasterio.open(runs["A"]["files"][a_pid]) as ds:
                probs["A"] = ds.read(1).astype(np.float32)
            with rasterio.open(runs["B"]["files"][b_pid]) as ds:
                probs["B"] = ds.read(1).astype(np.float32)
            if probs["A"].shape != s.label.shape or \
                    probs["B"].shape != s.label.shape:
                continue
            n_items += 1
            cc = {}
            for arm in ("A", "B"):
                cc[arm] = confusion(probs[arm], s.label, mask,
                                    runs[arm]["thr"])
                tot[arm] = [a + b for a, b in zip(tot[arm], cc[arm])]
                r = reg.setdefault(region or "UNKNOWN",
                                   {k: [0, 0, 0] for k in ("A", "B")})
                r[arm] = [a + b for a, b in zip(r[arm], cc[arm])]
                # confidence + calibration on valid pixels (subsample to
                # <=200k per item to bound CPU; deterministic stride)
                valid = mask & np.isfinite(probs[arm])
                # item-level IoU is the selective-risk outcome (negative-
                # dominated pixel accuracy would hide missed patches)
                cc_item = cc[arm]
                iou_item = (cc_item[0] / sum(cc_item)
                            if sum(cc_item) else 0.0)
                idx = np.flatnonzero(valid.ravel())
                if idx.size > 200_000:
                    idx = idx[::int(np.ceil(idx.size / 200_000))]
                pv = probs[arm].ravel()[idx]
                yv = (s.label.ravel()[idx] == 1).astype(np.int64)
                predv = (pv >= runs[arm]["thr"]).astype(np.int64)
                correct = (predv == yv).astype(np.float64)
                c = np.maximum(pv, 1 - pv)
                conf[arm].append((float(c.mean()), iou_item,
                                  int(idx.size)))
                b = np.minimum((pv * 10).astype(int), 9)
                for bb in range(10):
                    sel = b == bb
                    n = int(sel.sum())
                    if not n:
                        continue
                    reliability[arm]["n"][bb] += n
                    reliability[arm]["pos"][bb] += int(yv[sel].sum())
                    reliability[arm]["conf_sum"][bb] += float(c[sel].sum())
                    reliability[arm]["acc_sum"][bb] += float(correct[sel].sum())
            aiou = cc["A"][0] / sum(cc["A"]) if sum(cc["A"]) else 0.0
            biou = cc["B"][0] / sum(cc["B"]) if sum(cc["B"]) else 0.0
            oc = cc["B"] if biou >= aiou else cc["A"]
            tot["ORACLE"] = [a + b for a, b in zip(tot["ORACLE"], oc)]
        out = {"seed": seed, "thr_A": runs["A"]["thr"],
               "thr_B": runs["B"]["thr"], "n_items": n_items}
        for key in ("A", "B", "ORACLE"):
            out[key] = metrics(*tot[key])
        # selective risk: sort items by mean confidence; retain top fraction
        sel = {}
        for arm in ("A", "B"):
            arr = sorted(conf[arm], reverse=True)
            curve = []
            for frac in (1.0, 0.75, 0.5):
                k = max(1, int(round(frac * len(arr))))
                top = arr[:k]
                risk = 1 - float(np.mean([x[1] for x in top]))
                curve.append({"coverage_items": k / max(len(arr), 1),
                              "mean_item_iou": float(np.mean([x[1] for x in top])),
                              "risk_1_minus_item_iou": risk})
            sel[arm] = curve
            total_n = sum(reliability[arm]["n"])
            ece = 0.0
            rel = []
            for bb in range(10):
                n = reliability[arm]["n"][bb]
                if n:
                    obs_pos = reliability[arm]["pos"][bb] / n
                    mean_conf = reliability[arm]["conf_sum"][bb] / n
                    accuracy = reliability[arm]["acc_sum"][bb] / n
                    ece += n / total_n * abs(mean_conf - accuracy)
                    rel.append({"bin": bb, "n": n,
                                "observed_positive_rate": obs_pos,
                                "mean_conf": mean_conf,
                                "thresholded_accuracy": accuracy})
            out[f"ece_{arm}"] = ece
            out[f"reliability_{arm}"] = rel
        out["selective"] = sel
        summary["pairs"].append(out)
        for policy in ("A", "B", "ORACLE"):
            m = out[policy]
            rows.append([seed, out["thr_A"], out["thr_B"], policy,
                         m["iou"], m["f1"], m["precision"], m["recall"],
                         m["tp"], m["fp"], m["fn"], n_items])
        for region, cc in sorted(reg.items()):
            for arm in ("A", "B"):
                m = metrics(*cc[arm])
                region_rows.append([seed, region, arm, m["iou"], m["f1"],
                                    m["tp"], m["fp"], m["fn"]])
        print(json.dumps({"seed": seed,
                          "A": out["A"]["iou"], "B": out["B"]["iou"],
                          "ORACLE": out["ORACLE"]["iou"],
                          "n_items": n_items}), flush=True)
    with open(OUT_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "thr_A", "thr_B", "policy", "iou", "f1",
                    "precision", "recall", "tp", "fp", "fn", "n_items"])
        w.writerows(rows)
    with open(OUT_REGION_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "region", "arm", "iou", "f1", "tp", "fp", "fn"])
        w.writerows(region_rows)
    OUT_JSON.write_text(json.dumps(summary, indent=1))
    print("wrote", OUT_CSV, OUT_REGION_CSV, OUT_JSON)


if __name__ == "__main__":
    main()
