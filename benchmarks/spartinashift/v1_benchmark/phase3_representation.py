#!/usr/bin/env python3
"""Phase III P2 RQ-A (bounded): cross-sensor representation alignment.

Genuinely co-located, same-year L8-S2 observation pairs from the frozen
landed bytes (both products on the SAME 30 m analysis grid per cell).
Four feature families compared where each is genuinely defined:

  RAW_L8   L8 6-band surface reflectance (native schema)
  RAW_S2   S2 4-band (native schema)
  IDX      joint 4-index summary (NDVI, NDWI, brightness, red/green ratio)
  JOINT    4-band intersection (L8 B2/B3/B4/B5 vs S2 B2/B3/B4/B8)
  ANYSAT_S2 pretrained AnySat embeddings on the S2 stream (768-d,
           mean-pooled; degraded-input caveat as in Phase II FM01)
  PRITHVI  NOT re-extracted here — Prithvi is L8-compatible only in this
           repo; its label-predictability numbers are cited from
           PRITHVI_EXPERIMENT_RESULTS.csv (recorded as PARTIAL).

Measures: linear CKA across families (obs-level, n pairs), same-cell
cross-sensor retrieval (top-1 + mean rank), sensor-identity probe
(5-fold logistic CV on JOINT pixel-level), Spartina label predictability
(pixel-level logistic probe AP per sensor on JOINT, vs base rate).

Usage: python phase3_representation.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import compute_band_statistics, load_sample
from tasks import build_roles, samples_for_task

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/representation"
EXP.mkdir(parents=True, exist_ok=True)
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
N_PX_PER_PAIR = 200
SEED = 42


def cka(X, Y):
    X = X - X.mean(0, keepdims=True)
    Y = Y - Y.mean(0, keepdims=True)
    num = np.linalg.norm(X.T @ Y, "fro") ** 2
    den = np.linalg.norm(X.T @ X, "fro") * np.linalg.norm(Y.T @ Y, "fro")
    return float(num / den) if den else float("nan")


def indices(x, band_names):
    """x [C,H,W]; returns dict of 4 joint indices [H,W]."""
    b = {n: i for i, n in enumerate(band_names)}
    red = x[b["SR_B4" if "SR_B4" in b else "B4"]]
    nir = x[b["SR_B5" if "SR_B5" in b else "B8"]]
    green = x[b["SR_B3" if "SR_B3" in b else "B3"]]
    blue = x[b["SR_B2" if "SR_B2" in b else "B2"]]
    eps = 1e-6
    return {
        "NDVI": (nir - red) / (nir + red + eps),
        "NDWI": (green - nir) / (green + nir + eps),
        "BRIGHTNESS": x.mean(0),
        "RED_GREEN_RATIO": red / (green + eps),
    }


def main():
    rng = np.random.default_rng(SEED)
    by_cell_year = defaultdict(lambda: defaultdict(list))
    from dataset import export_index
    for pid, p in export_index().items():
        by_cell_year[p["cell_id"]][(p["sensor"], p["year"])].append(pid)
    pairs = []
    for cell, ym in sorted(by_cell_year.items()):
        for year in sorted({y for (_, y) in ym}):
            l8 = sorted(ym.get(("landsat8", year), []))
            s2 = sorted(ym.get(("sentinel2", year), []))
            if l8 and s2:
                pairs.append((cell, year, l8[0], s2[0]))
    print(f"{len(pairs)} same-year L8-S2 pairs", flush=True)

    roles = build_roles()
    # product -> item index across all tasks/splits
    from tasks import TASKS
    prod_item = {}
    for task in TASKS:
        for role in ("train", "validation"):
            try:
                its = samples_for_task(task, role, roles)
            except Exception:
                continue
            for i in its:
                prod_item.setdefault(i["product_id"], i)
    s2_items = samples_for_task("ID_S2_CMSA2020", "train", roles)
    s2_items = [i for i in prod_item.values()
                if i["product_id"] in {p[3] for p in pairs}]
    stats_src = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                             i["region"]) for i in s2_items]
    s2_stats = compute_band_statistics(stats_src)

    rows = {k: [] for k in ("RAW_L8", "RAW_S2", "IDX_L8", "IDX_S2",
                            "JOINT_L8", "JOINT_S2")}
    px = {"JOINT_L8": [], "JOINT_S2": [], "y": [],
          "sensor": []}
    s2_samples = {}
    for cell, year, l8p, s2p in pairs:
        l8_item = prod_item.get(l8p)
        s2_item = prod_item.get(s2p)
        if l8_item is None or s2_item is None:
            print("skip (no task item)", cell, year)
            continue
        s_l8 = load_sample(l8_item["cell_id"], l8_item["product_id"],
                           l8_item["source_key"], l8_item["region"])
        s_s2 = load_sample(s2_item["cell_id"], s2_item["product_id"],
                           s2_item["source_key"], s2_item["region"])
        s2_samples[s2p] = s_s2
        H = min(s_l8.label.shape[0], s_s2.label.shape[0])
        W = min(s_l8.label.shape[1], s_s2.label.shape[1])
        valid = s_l8.valid[:H, :W] & s_s2.valid[:H, :W]
        ii, jj = np.where(valid)
        if len(ii) == 0:
            print("skip (no common valid px)", cell, year)
            continue
        sel = rng.choice(len(ii), size=min(N_PX_PER_PAIR, len(ii)),
                         replace=False)
        ii, jj = ii[sel], jj[sel]
        xl = s_l8.x[:, ii, jj].T  # (n,6)
        xs = s_s2.x[:, ii, jj].T  # (n,4)
        ok_l = np.isfinite(xl).all(1)
        ok_s = np.isfinite(xs).all(1)
        keep = ok_l & ok_s
        if keep.sum() < 20:
            print("skip (few finite px)", cell, year)
            continue
        xl, xs = xl[keep], xs[keep]
        y = s_s2.label[ii[keep], jj[keep]]
        rows["RAW_L8"].append(xl.mean(0))
        rows["RAW_S2"].append(xs.mean(0))
        il = indices(s_l8.x, s_l8.band_names)
        isx = indices(s_s2.x, s_s2.band_names)
        rows["IDX_L8"].append([float(il[k][ii, jj][keep].mean())
                               for k in ("NDVI", "NDWI", "BRIGHTNESS",
                                         "RED_GREEN_RATIO")])
        rows["IDX_S2"].append([float(isx[k][ii, jj][keep].mean())
                               for k in ("NDVI", "NDWI", "BRIGHTNESS",
                                         "RED_GREEN_RATIO")])
        rows["JOINT_L8"].append(xl[:, [1, 2, 3, 4]].mean(0))
        rows["JOINT_S2"].append(xs[:, [0, 1, 2, 3]].mean(0))
        px["JOINT_L8"].append(xl[:, [1, 2, 3, 4]])
        px["JOINT_S2"].append(xs[:, [0, 1, 2, 3]])
        px["y"].append(y)
        px["sensor"].append(np.r_[np.zeros(len(xs)), np.ones(len(xs))])
        px["JOINT_L8"][-1] = xl[:, [1, 2, 3, 4]]
        px["JOINT_S2"][-1] = xs[:, [0, 1, 2, 3]]
    M = {k: np.array(v) for k, v in rows.items()}
    n = len(M["RAW_L8"])
    print(f"usable pairs: {n}")
    res = {"n_pairs": n, "seed": SEED, "n_px_per_pair": N_PX_PER_PAIR}

    # 1) cross-sensor CKA (obs level)
    res["cka_raw"] = cka(M["RAW_L8"], M["RAW_S2"])
    res["cka_idx"] = cka(M["IDX_L8"], M["IDX_S2"])
    res["cka_joint"] = cka(M["JOINT_L8"], M["JOINT_S2"])
    # within-sensor family agreement (S2 side)
    res["cka_anysat_vs_raw_s2"] = None  # filled below if AnySat runs
    print("CKA raw/idx/joint:", res["cka_raw"], res["cka_idx"],
          res["cka_joint"], flush=True)

    # 2) same-cell retrieval: S2 query -> L8 gallery (index + joint)
    def top1(qmat, gmat):
        q = (qmat - qmat.mean(0)) / (qmat.std(0) + 1e-6)
        g = (gmat - gmat.mean(0)) / (gmat.std(0) + 1e-6)
        sims = q @ g.T
        rank_of_true = []
        for qi in range(len(q)):
            order = np.argsort(-sims[qi])
            rank_of_true.append(int(np.where(order == qi)[0][0]) + 1)
        return (float(np.mean([r == 1 for r in rank_of_true])),
                float(np.mean(rank_of_true)), rank_of_true)
    for fam, qk, gk in (("idx", "IDX_S2", "IDX_L8"),
                         ("joint", "JOINT_S2", "JOINT_L8")):
        acc, mr, ranks = top1(M[qk], M[gk])
        res[f"retrieval_top1_{fam}"] = acc
        res[f"retrieval_meanrank_{fam}"] = mr
        print(f"retrieval {fam}: top1={acc:.3f} meanrank={mr:.2f}",
              flush=True)

    # 3) sensor identity + 4) label probe (pixel level, joint bands)
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_score
    from sklearn.metrics import average_precision_score
    X_l8 = np.vstack(px["JOINT_L8"])
    X_s2 = np.vstack(px["JOINT_S2"])
    X = np.vstack([X_l8, X_s2])
    sens = np.concatenate([np.zeros(len(X_l8)), np.ones(len(X_s2))])
    y_half = np.concatenate(px["y"])
    y = np.concatenate([y_half, y_half])
    ok = np.isfinite(X).all(1) & (y != 255)
    X, sens, y = X[ok], sens[ok], y[ok]
    ident = cross_val_score(LogisticRegression(max_iter=1000), X, sens,
                            cv=5, scoring="accuracy")
    res["sensor_identity_cv_acc"] = float(ident.mean())
    res["n_px"] = int(len(X))
    res["base_rate"] = float((y == 1).mean())
    ok_l, ok_s = ok[:len(X_l8)], ok[len(X_l8):]
    probes = {}
    for name, Xm, ym, okf in (("L8_joint", X_l8, y_half, ok_l),
                              ("S2_joint", X_s2, y_half, ok_s)):
        okf = np.isfinite(Xm).all(1) & (ym != 255)
        lr = LogisticRegression(max_iter=1000)
        pr = cross_val_score(lr, Xm[okf], ym[okf] == 1, cv=5,
                             scoring="average_precision")
        probes[name] = float(pr.mean())
    res["label_probe_ap"] = probes
    print("identity:", res["sensor_identity_cv_acc"], "probes:", probes,
          "base:", res["base_rate"], flush=True)

    # 5) AnySat S2 embeddings (768-d, mean-pooled) vs raw/index CKA
    try:
        from phase2_fm_anysat import load_anysat, extract_features
        model = load_anysat(pretrained=True)
        embs = []
        for cell, year, l8p, s2p in pairs:
            s = s2_samples.get(s2p)
            if s is None:
                continue
            f = extract_features(model, s, "s2_degraded", s2_stats)
            vmask = np.repeat(np.repeat(s.valid, 4, 0), 4, 1)[:f.shape[1],
                                                             :f.shape[2]]
            embs.append(f[:, vmask].astype(np.float32).mean(1))
        A = np.vstack(embs)
        res["cka_anysat_vs_raw_s2"] = cka(A, M["RAW_S2"])
        res["cka_anysat_vs_idx_s2"] = cka(A, M["IDX_S2"])
        res["anysat_ckpt_sha256"] = (
            "ce1246527a28bade624048c448a1fa473ca85791b998f562ce2bcc3dcac93d4f")
        print("CKA AnySat-vs-raw/idx:", res["cka_anysat_vs_raw_s2"],
              res["cka_anysat_vs_idx_s2"], flush=True)
        del model
        torch.cuda.empty_cache()
    except Exception as e:
        res["anysat_error"] = repr(e)
        print("AnySat step failed:", repr(e), flush=True)

    res["prithvi_note"] = (
        "PARTIAL: Prithvi embeddings not re-extracted for RQ-A (L8-only "
        "compatibility); its label predictability is cited from "
        "PRITHVI_EXPERIMENT_RESULTS.csv (FM02-C probe AP 0.0099 ~= base "
        "rate, IoU 0.0).")
    json.dump(res, open(EXP / "rq_a_results.json", "w"), indent=1)
    print("wrote", EXP / "rq_a_results.json")


if __name__ == "__main__":
    main()
