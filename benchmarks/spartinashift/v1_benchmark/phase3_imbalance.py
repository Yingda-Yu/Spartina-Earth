#!/usr/bin/env python3
"""Phase III P1-4: class-imbalance / hard-negative experiments (B01-B06).

Held-out transfer design: train WITHOUT the top-2 positive-bearing cells
(R00406-C00143, R00292-C00145 — 57% of pooled train positives), evaluate
(a) in-pool dev-validation positive-cell IoU with validation-frozen
threshold, and (b) pooled IoU on the 2 held-out positive cells at that
threshold. Never touches test cells or Reserve cells.

Variants (Phase II best recipe otherwise: U-Net / balanced obs sampling /
seed 42 / 40 epochs / patience 8):
  B01_bce_w      weighted BCE, pos_weight = min(500, n_neg/n_pos) (default)
  B02_bce_w100   weighted BCE, pos_weight capped at 100
  B03_bce_now    unweighted BCE
  B04_focal      focal loss (gamma=2, alpha=pos_weight-normalized)
  B05_hardneg    unweighted BCE + per-image pixel-level hard-negative
                 mining (all positives + top-K hardest negatives,
                 K = max(100, 3 x n_pos))
  B06_tversky    Tversky loss (FN weight 0.7 / FP weight 0.3, p=0.75)

Usage:
  python phase3_imbalance.py --stage run [--variants B01_bce_w,...]
  python phase3_imbalance.py --stage collect
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import (analysis_grid_for_cell, apply_normalization,
                     compute_band_statistics, load_sample)
from models import make_model
from tasks import build_roles, samples_for_task
from phase2_ablations import loss_value
from phase2_controlled_learning import (train_deep, dataset_checksum,
                                        split_checksum, obs_positive_counts)


REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/imbalance"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "CLASS_IMBALANCE_RESULTS.csv"
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
TASK = "ID_S2_CMSA2020"
HOLDOUT_CELLS = ["CNA10K-R00406-C00143", "CNA10K-R00292-C00145"]
VARIANTS = ["B01_bce_w", "B02_bce_w100", "B03_bce_now", "B04_focal",
            "B05_hardneg", "B06_tversky"]
THRS = [round(0.30 + 0.05 * i, 2) for i in range(9)]  # 0.30..0.70


def git_sha():
    import subprocess
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(HERE)).decode().strip()
    except Exception:
        return "unknown"


def imb_loss(variant, logits, y, v, pw):
    """logits/y/v: [H,W] tensors on DEVICE. y uses -1 for ignore (padded)."""
    valid = (v > 0.5) & (y != -1)
    yt = torch.where(y < 0, torch.zeros_like(y), y)
    logp = torch.nn.functional.logsigmoid(logits)
    log1p = torch.nn.functional.logsigmoid(-logits)
    bce = -(yt * logp + (1 - yt) * log1p)
    if variant in ("B01_bce_w", "B02_bce_w100"):
        w = yt * pw + (1 - yt)
        l = (bce * w * valid).sum() / valid.sum().clamp(min=1)
        return l
    if variant == "B03_bce_now":
        return (bce * valid).sum() / valid.sum().clamp(min=1)
    if variant == "B04_focal":
        p = torch.sigmoid(logits)
        pt = yt * p + (1 - yt) * (1 - p)
        alpha_t = yt * min(pw, 1.0) + (1 - yt) * (1 - min(pw, 1.0))
        focal = -alpha_t * (1 - pt) ** 2 * (yt * logp + (1 - yt) * log1p)
        return (focal * valid).sum() / valid.sum().clamp(min=1)
    if variant == "B05_hardneg":
        pos = valid & (yt == 1)
        neg = valid & (yt == 0)
        n_pos = int(pos.sum())
        k = min(int(neg.sum()), max(100, 3 * n_pos))
        if n_pos == 0:
            return (bce * neg).sum() / max(k, 1)
        neg_flat = bce[neg]
        if neg_flat.numel() > k:
            topk = torch.topk(neg_flat, k).values
        else:
            topk = neg_flat
        return (bce[pos].sum() + topk.sum()) / (n_pos + k)
    if variant == "B06_tversky":
        p = torch.sigmoid(logits)
        inter = (p * yt * valid).sum()
        fn = ((1 - p) * yt * valid).sum()
        fp = (p * (1 - yt) * valid).sum()
        ti = (inter + 1e-6) / (inter + 0.7 * fn + 0.3 * fp + 1e-6)
        return (1 - ti) ** 0.75
    raise ValueError(variant)


def run_variant(variant, seed=42, max_epochs=40, patience=8):
    done = EXP / variant / "summary.json"
    if done.exists():
        print("resumed", variant, flush=True)
        return
    roles = build_roles()
    counts = obs_positive_counts(roles)
    pos_ids = {(c["cell_id"], c["product_id"]) for c in counts
               if c["n_pos"] > 0}
    items = samples_for_task(TASK, "train", roles)
    tr_items = [i for i in items if i["cell_id"] not in HOLDOUT_CELLS]
    hold_items = [i for i in items if i["cell_id"] in HOLDOUT_CELLS]
    val_items = samples_for_task(TASK, "validation", roles)

    samples = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                           i["region"]) for i in tr_items]
    stats = compute_band_statistics(samples)
    H = W = 0
    for it in tr_items + hold_items + val_items:
        g = analysis_grid_for_cell(it["cell_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32
    from train import pad_to_size

    def prep(s):
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        label = s.label.astype(np.float32)
        label[s.label == 255] = -1.0
        return x, label, s.eval_mask

    PRE = [prep(s) for s in samples]
    VAL = [prep(load_sample(i["cell_id"], i["product_id"], i["source_key"],
                            i["region"])) for i in val_items]
    HOLD = [prep(load_sample(i["cell_id"], i["product_id"], i["source_key"],
                             i["region"])) for i in hold_items]

    def pad(x, y, v):
        return pad_to_size(torch.from_numpy(x.copy()),
                           torch.from_numpy(y.astype(np.float32).copy()),
                           torch.from_numpy(v.astype(np.float32)), *pad_hw)

    torch.manual_seed(seed); np.random.seed(seed)
    model = make_model("unet", samples[0].x.shape[0], seed).to(DEVICE)
    n_pos = sum(int(((s[1] == 1) & s[2]).sum()) for s in PRE)
    n_neg = sum(int(((s[1] == 0) & s[2]).sum()) for s in PRE)
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    if variant == "B02_bce_w100":
        pw = min(pw, 100.0)
    if variant in ("B03_bce_now", "B05_hardneg"):
        pw = 1.0
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    is_pos = [(it["cell_id"], it["product_id"]) in pos_ids for it in tr_items]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    k = min(len(pos_i), len(neg_i))
    history, best_val, best_thr, best_state, pat = [], -1.0, 0.5, None, patience
    t0 = time.time()
    for ep in range(max_epochs):
        model.train()
        order = (pos_i[:k] * max(1, len(neg_i) // max(1, len(pos_i))) + neg_i) \
            if pos_i and neg_i else list(range(len(tr_items)))
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            opt.zero_grad(set_to_none=True)
            ep_loss = 0.0
            for i in b:
                x, y, v = PRE[i]
                xt, yt, vt = pad(x, y, v)
                logits = model(xt[None].to(DEVICE)).squeeze(1).squeeze(0)
                l = imb_loss(variant, logits, yt.to(DEVICE), vt.to(DEVICE), pw)
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / len(b))
        if ep % 5 != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        thr_iou = val_iou_sweep(model, VAL, pad)
        score = max(v for v, _ in thr_iou.values()) if thr_iou else -1.0
        history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                        "val_iou_by_thr": {str(t): v for t, v in
                                           thr_iou.items()},
                        "sec": round(time.time() - t0, 1)})
        if score > best_val:
            best_val = score
            best_thr = max(thr_iou, key=lambda t: thr_iou[t][0])
            pat = patience
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break
    if best_state is not None:
        model.load_state_dict(best_state)

    # holdout transfer at validation-frozen threshold
    hold_pooled, hold_per_cell = None, {}
    if best_state is not None and HOLD:
        from evaluate import per_cell_metrics
        rows = []
        model.eval()
        with torch.no_grad():
            for x, y, v in HOLD:
                xt, yt, vt = pad(x, y, v)
                logits = model(xt[None].to(DEVICE)).squeeze(1)
                prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                    :y.shape[0], :y.shape[1]]
                mask = v.astype(bool) & (y != -1)
                if mask.sum() and ((y == 1) & mask).any():
                    rows.append(per_cell_metrics(prob, y.astype(int),
                                                 mask, best_thr))
        if rows:
            tp = sum(r["tp"] for r in rows)
            fp = sum(r["fp"] for r in rows)
            fn = sum(r["fn"] for r in rows)
            hold_pooled = tp / (tp + fp + fn) if (tp + fp + fn) else 0.0
            hold_per_cell = {it["cell_id"]: r["iou"]
                             for it, r in zip(hold_items, rows)}
    summary = {
        "run_id": variant, "stage": "phase3_imbalance", "variant": variant,
        "seed": seed, "task": TASK,
        "train_cells_ex_holdout": sorted({i["cell_id"] for i in tr_items}),
        "holdout_cells": HOLDOUT_CELLS,
        "n_train_pos_px": n_pos, "n_train_neg_px": n_neg, "pos_weight": pw,
        "best_val_poscell_iou": best_val, "val_thr_frozen": best_thr,
        "holdout_pooled_iou": hold_pooled,
        "holdout_per_cell_iou": hold_per_cell,
        "epochs_run": len(history), "git_sha": git_sha(),
        "dataset_checksum": dataset_checksum(tr_items),
        "split_checksum": split_checksum(tr_items),
        "history": history,
    }
    d = EXP / variant
    d.mkdir(parents=True, exist_ok=True)
    json.dump(summary, open(d / "summary.json", "w"), indent=1)
    if best_state is not None:
        torch.save({"state_dict": best_state}, d / "ckpt.pt")
    print(json.dumps({kk: summary[kk] for kk in
                      ("run_id", "pos_weight", "best_val_poscell_iou",
                       "val_thr_frozen", "holdout_pooled_iou",
                       "epochs_run")}), flush=True)


def val_iou_sweep(model, VAL, pad):
    from evaluate import per_cell_metrics
    model.eval()
    probs = []
    with torch.no_grad():
        for x, y, v in VAL:
            xt, yt, vt = pad(x, y, v)
            logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                :y.shape[0], :y.shape[1]]
            probs.append((prob, y.astype(int), v.astype(bool)))
    out = {}
    for thr in THRS:
        ious = []
        for prob, y, mask in probs:
            if mask.sum() and ((y == 1) & mask).any():
                ious.append(per_cell_metrics(prob, y, mask, thr)["iou"])
        out[thr] = (float(np.mean(ious)) if ious else None, len(ious))
    return out


def collect():
    rows = []
    for variant in VARIANTS:
        p = EXP / variant / "summary.json"
        if not p.exists():
            rows.append({"run_id": variant, "status": "NOT_RUN"})
            continue
        s = json.load(open(p))
        rows.append({"run_id": variant, "status": "OK", "seed": s["seed"],
                     "task": s["task"], "pos_weight": s["pos_weight"],
                     "n_train_pos_px": s["n_train_pos_px"],
                     "epochs_run": s["epochs_run"],
                     "val_thr_frozen": s["val_thr_frozen"],
                     "val_iou_selected": s["best_val_poscell_iou"],
                     "holdout_pooled_iou": s["holdout_pooled_iou"],
                     "holdout_cells": ";".join(s["holdout_cells"]),
                     "git_sha": s["git_sha"]})
    with open(OUT, "w", newline="") as f:
        fieldnames = []
        for r in rows:
            for key in r:
                if key not in fieldnames:
                    fieldnames.append(key)
        w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["run", "collect"], default="run")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    a = ap.parse_args()
    if a.stage == "collect":
        collect()
    else:
        for v in [x for x in a.variants.split(",") if x]:
            run_variant(v)
