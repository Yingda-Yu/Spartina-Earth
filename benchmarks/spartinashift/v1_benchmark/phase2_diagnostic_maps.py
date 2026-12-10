#!/usr/bin/env python3
"""Phase II P2-C: diagnostic maps for representative cases.

For each case cell + observation: RGB, false-color (NIR,R,G), NDVI,
original label fraction, rasterized binary label, VALID mask, RF
probability (retrained on the train pool for visualization — Phase I did
not persist classical models, recorded limitation), U-Net probability
(Phase I e03_unet_trackA_s42 frozen checkpoint, no tuning), binary
prediction at the checkpoint's frozen threshold, and uncertainty
(2*|p-0.5|). Each panel is native 30 m; acquisition metadata in title.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import os
import torch

from dataset import (analysis_grid_for_cell, load_sample,
                     read_label_on_grid)
from models import make_model, make_rf
from tasks import build_roles, samples_for_task

REPO_ROOT = Path(__file__).resolve().parents[3]
MAPS = HERE / "phase2/PHASE_II_DIAGNOSTIC_MAPS"
TASK = "ID_S2_CMSA2020"
DEVICE = torch.device(os.environ.get("SPARTINA_DEVICE", "cuda:0")) \
    if torch.cuda.is_available() else torch.device("cpu")

CASES = [
    ("CNA10K-R00344-C00157", None),   # only positive-bearing validation cell
    ("CNA10K-R00406-C00143", None),   # richest train cell
    ("CNA10K-R00223-C00051", None),   # Atlas Hainan cell (GEODATA-positive)
    ("CNA10K-R00437-C00147", None),   # only positive-bearing test cell
]


def stretch(b, lo=2, hi=98):
    v = b[np.isfinite(b)]
    if v.size == 0:
        return np.zeros_like(np.nan_to_num(b))
    a, c = np.percentile(v, [lo, hi])
    return np.clip((np.nan_to_num(b) - a) / (c - a + 1e-9), 0, 1)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    roles = build_roles()
    items = samples_for_task(TASK, "train", roles)
    val_items = samples_for_task(TASK, "validation", roles)
    test_items = samples_for_task(TASK, "test", roles)
    all_items = items + val_items + test_items

    # pick the observation with most positives per case cell
    chosen = []
    for cell, pid_hint in CASES:
        cands = [it for it in all_items if it["cell_id"] == cell]
        best, bn = None, -1
        for it in cands:
            s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
            n = int((s.label == 1).sum())
            if n > bn:
                best, bn = it, n
        chosen.append((best, bn))
        print(f"case {cell}: {best['product_id']} n_pos={bn}")

    # ---- RF for visualization: train-pool pixel fit ----
    rng = np.random.default_rng(42)
    Xf, yf = [], []
    for it in items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        b2, b3, b4, b8 = s.x
        eps = 1e-6
        with np.errstate(divide="ignore", invalid="ignore"):
            ndvi = (b8 - b4) / (b8 + b4 + eps)
            ndwi = (b3 - b8) / (b3 + b8 + eps)
            evi2 = 2.5 * (b8 - b4) / (b8 + 2.4 * b4 + 1.0 + eps)
        feat = np.stack([b2, b3, b4, b8, ndvi, ndwi, evi2])
        ok = s.eval_mask & np.isfinite(feat).all(axis=0) & (s.label != 255)
        idx = np.argwhere(ok)
        n = min(len(idx), 60000)
        sel = idx[rng.choice(len(idx), n, replace=False)]
        Xf.append(feat[:, sel[:, 0], sel[:, 1]].T)
        yf.append(s.label[sel[:, 0], sel[:, 1]])
        del feat
    X = np.vstack(Xf)
    y = np.concatenate(yf)
    rf = make_rf(42)
    rf.fit(X, y)
    print(f"RF fit: {X.shape} pos={int(y.sum())}")

    # ---- U-Net from Phase I ----
    run = REPO_ROOT / "work/experiments/e03_unet_trackA_s42"
    ck = torch.load(run / "ckpt.pt", map_location=DEVICE, weights_only=False)
    stats = json.load(open(run / "train_band_stats.json"))
    ph1 = json.load(open(run / "summary.json"))
    thr = ph1["frozen_threshold"]
    pad_hw = tuple(ph1["pad_hw"])
    model = make_model("unet", 4, 42).to(DEVICE)
    model.load_state_dict(ck["model"])
    model.eval()
    from train import pad_to_size

    panels = ["RGB", "FalseColor(NIR,R,G)", "NDVI", "LabelFraction",
              "BinaryLabel", "VALID", "RF_prob", "UNet_prob",
              "Prediction", "Uncertainty"]
    for it, bn in chosen:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        b2, b3, b4, b8 = s.x
        eps = 1e-6
        with np.errstate(divide="ignore", invalid="ignore"):
            ndvi = (b8 - b4) / (b8 + b4 + eps)
        rgb = np.stack([stretch(b4), stretch(b3), stretch(b2)], -1)
        fc = np.stack([stretch(b8), stretch(b4), stretch(b3)], -1)
        # RF prob
        feat = np.stack([b2, b3, b4, b8, ndvi,
                         (b3 - b8) / (b3 + b8 + eps),
                         2.5 * (b8 - b4) / (b8 + 2.4 * b4 + 1.0 + eps)])
        okm = s.eval_mask & np.isfinite(feat).all(axis=0)
        rf_prob = np.zeros_like(s.label, dtype=np.float32)
        idx = np.argwhere(okm)
        rf_prob[idx[:, 0], idx[:, 1]] = rf.predict_proba(
            feat[:, idx[:, 0], idx[:, 1]].T)[:, 1]
        # U-Net prob
        x = np.nan_to_num(s.x.copy(), nan=0.0)
        for i, name in enumerate(s.band_names):
            st = stats[name]
            m = np.isfinite(x[i])
            x[i, m] = (x[i, m] - st["mean"]) / st["std"]
        xt = torch.from_numpy(x.astype(np.float32))
        lt = torch.from_numpy(s.label.astype(np.float32))
        vt = torch.from_numpy(s.eval_mask.astype(np.float32))
        xt, lt, vt = pad_to_size(xt, lt, vt, *pad_hw)
        with torch.no_grad():
            prob = torch.sigmoid(model(xt[None].to(DEVICE))[0, 0].float()
                                 ).cpu().numpy()
        H, W = s.label.shape
        prob = prob[:H, :W]
        pred = (prob >= thr) & s.eval_mask
        unc = 2 * np.abs(prob - 0.5)  # low = uncertain

        imgs = [rgb, fc, np.nan_to_num(ndvi, nan=0),
                np.nan_to_num(read_label_on_grid(
                    it["cell_id"], "CMSA_2020",
                    analysis_grid_for_cell(it["cell_id"]))["fraction"], nan=0),
                s.label.astype(float), s.eval_mask.astype(float),
                rf_prob, prob, pred.astype(float), 1 - np.where(s.eval_mask, unc, np.nan)]
        fig, axes = plt.subplots(2, 5, figsize=(20, 8), dpi=130)
        for ax, im, name in zip(axes.ravel(), imgs, panels):
            if name in ("RGB", "FalseColor(NIR,R,G)"):
                ax.imshow(im, interpolation="nearest")
            else:
                ax.imshow(np.nan_to_num(im, nan=0), cmap="viridis",
                          vmin=0, vmax=1, interpolation="nearest")
            ax.set_title(name, fontsize=9)
            ax.axis("off")
        fig.suptitle(
            f"{it['cell_id']} | {it['product_id']} | CMSA_2020 ref | "
            f"n_pos={bn} | U-Net thr={thr} | UNVERIFIED MODEL PREDICTION",
            fontsize=10)
        fig.savefig(MAPS / f"diag_{it['cell_id']}_{it['product_id']}.png",
                    bbox_inches="tight")
        plt.close(fig)
        print("saved map", it["cell_id"])
    print("done")


if __name__ == "__main__":
    main()
