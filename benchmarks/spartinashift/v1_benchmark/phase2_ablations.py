#!/usr/bin/env python3
"""Phase II P1-A: controlled ablations on development data only.

Base: U-Net(resnet18, random init), Task ID_S2_CMSA2020, full train pool
(61 obs), validation-only selection, thresholds: fixed 0.5 AND
validation-selected (val probabilities only). PR-AUC/ROC-AUC on the
positive-bearing val cell reported as auxiliary metrics.

Ablations (each is a separate formal run with full provenance):
  loss:     bce_w (Phase I baseline) | bce | dice | bce_dice | focal | tversky
  sampling: uniform | positive_aware (positive-bearing obs x3) |
            balanced (50% pos-obs / 50% bg-obs per epoch) | hard_negative
  models:   unet | deeplabv3plus | segformer_b0 (under the best
            loss/sampling found on val, chosen BEFORE any test contact)
Test cells are never touched by this script (dev-only mandate).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import os
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader

from dataset import (analysis_grid_for_cell, apply_normalization,
                     compute_band_statistics, load_sample)
from models import count_parameters, make_model
from tasks import build_roles, samples_for_task
from phase2_controlled_learning import (P2_DIR, TASK, dataset_checksum,
                                        git_sha, obs_positive_counts,
                                        pos_split, split_checksum)

DEVICE = torch.device(os.environ.get("SPARTINA_DEVICE", "cuda:0")) \
    if torch.cuda.is_available() else torch.device("cpu")
REPO_ROOT = Path(__file__).resolve().parents[3]


def loss_value(kind, logits, label, valid, pos_weight):
    m = (label >= 0) & (valid > 0.5)
    if not m.any():
        return logits.sum() * 0.0
    z = logits[m]
    y = label[m]
    pw = torch.tensor([pos_weight], device=z.device)
    if kind == "bce_w":
        return F.binary_cross_entropy_with_logits(z, y, pos_weight=pw)
    if kind == "bce":
        return F.binary_cross_entropy_with_logits(z, y)
    if kind == "dice":
        p = torch.sigmoid(z)
        return 1 - (2 * (p * y).sum() + 1) / (p.sum() + y.sum() + 1)
    if kind == "bce_dice":
        p = torch.sigmoid(z)
        return F.binary_cross_entropy_with_logits(z, y) + \
            (1 - (2 * (p * y).sum() + 1) / (p.sum() + y.sum() + 1))
    if kind == "focal":
        bce = F.binary_cross_entropy_with_logits(z, y, reduction="none")
        p = torch.sigmoid(z)
        alpha, gamma = 0.25, 2.0
        pt = p * y + (1 - p) * (1 - y)
        at = alpha * y + (1 - alpha) * (1 - y)
        return (at * (1 - pt) ** gamma * bce).mean()
    if kind == "tversky":
        p = torch.sigmoid(z)
        alpha, beta = 0.7, 0.3
        tp = (p * y).sum()
        fp = (p * (1 - y)).sum()
        fn = ((1 - p) * y).sum()
        return 1 - (tp + 1) / (tp + alpha * fp + beta * fn + 1)
    raise ValueError(kind)


def run_ablation(run_id, sampling, loss_kind, model_type="unet",
                 seed=42, max_epochs=40, patience=8, eval_every=5,
                 obs_limit=None):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    if obs_limit:
        items = items[:obs_limit]
    val_items = samples_for_task(TASK, "validation", roles)
    pos_ids = {(c["cell_id"], c["product_id"]) for c in counts if c["n_pos"] > 0}
    is_pos = [i in pos_ids for i in
              ((it["cell_id"], it["product_id"]) for it in items)]

    samples = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                           i["region"]) for i in items]
    stats = compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items:
        g = analysis_grid_for_cell(it["cell_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    def get(it):
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        label = s.label.astype(np.float32)
        label[s.label == 255] = -1.0
        if np.random.random() < 0.5:
            x, label = x[..., ::-1], label[..., ::-1]
        return x, label, s.eval_mask

    def padded(x, label, vmask):
        xt = torch.from_numpy(x.copy())
        lt = torch.from_numpy(label.copy())
        vt = torch.from_numpy(vmask.astype(np.float32))
        from train import pad_to_size
        return (*pad_to_size(xt, lt, vt, *pad_hw),)

    torch.manual_seed(seed)
    np.random.seed(seed)
    in_ch = samples[0].x.shape[0]
    model = make_model(model_type, in_ch, seed).to(DEVICE)
    n_pos = sum(int((s.label == 1).sum()) for s in samples)
    n_neg = sum(int((s.label == 0).sum()) for s in samples)
    pos_weight = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    val_probs_cache = None
    history, best_val, best_state, pat = [], -1.0, None, patience
    t0 = time.time()
    n_pos_obs = sum(is_pos)
    for ep in range(max_epochs):
        model.train()
        order = []
        if sampling == "uniform":
            order = list(range(len(items)))
        elif sampling == "positive_aware":
            order = [i for i, p in enumerate(is_pos) if p] * 3 + \
                [i for i, p in enumerate(is_pos) if not p]
        elif sampling == "balanced":
            pos_i = [i for i, p in enumerate(is_pos) if p]
            neg_i = [i for i, p in enumerate(is_pos) if not p]
            k = min(len(pos_i), len(neg_i))
            order = pos_i[:k] * (max(1, len(neg_i) // max(1, len(pos_i)))) \
                + neg_i
        elif sampling == "hard_negative":
            # ranked by model's background score from the previous epoch
            order = list(range(len(items)))
            if val_probs_cache is not None:
                scores = val_probs_cache  # dict idx -> mean bg prob
                neg_i = [i for i, p in enumerate(is_pos) if not p]
                neg_i.sort(key=lambda i: -scores.get(i, 0.0))
                pos_i = [i for i, p in enumerate(is_pos) if p]
                order = pos_i + neg_i[: len(neg_i) // 2]
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            xs, ls, vs = [], [], []
            for i in b:
                x, label, vm = get(items[i])
                x, label, vmask, _, _ = padded(x, label, vm)
                xs.append(x)
                ls.append(label)
                vs.append(vmask)
            x = torch.stack(xs).to(DEVICE)
            label = torch.stack(ls).to(DEVICE)
            valid = torch.stack(vs).to(DEVICE)
            opt.zero_grad(set_to_none=True)
            logits = model(x).squeeze(1)
            loss = loss_value(loss_kind, logits, label, valid, pos_weight)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(float(loss.detach()))
        if ep % eval_every != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss_mean":
                            float(np.mean(losses)) if losses else None,
                            "eval_poscell_iou": None, "sec":
                            round(time.time() - t0, 1)})
            continue
        model.eval()
        # val probabilities (for IoU + threshold sweep + PR-AUC)
        probs_val = []
        with torch.no_grad():
            for it in val_items:
                s = load_sample(it["cell_id"], it["product_id"],
                                it["source_key"], it["region"])
                x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
                x, label, vmask, _, _ = padded(x, s.label.astype(np.float32),
                                               s.eval_mask)
                logits = model(x[None].to(DEVICE)).squeeze(1)
                prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
                Hh, Ww = s.label.shape
                probs_val.append((prob[:Hh, :Ww], s.label, s.eval_mask, it))
        from evaluate import per_cell_metrics
        ev_rows = []
        for prob, lab, vm, it in probs_val:
            mask = vm & (lab != 255)
            m = per_cell_metrics(prob, lab.astype(int), mask, 0.5)
            if mask.sum() and ((lab == 1) & mask).any():
                ev_rows.append(m)
        ev_iou = float(np.mean([r["iou"] for r in ev_rows])) if ev_rows else None
        # hard-negative scores for next epoch: mean prob on bg of each obs
        sc = {}
        if sampling == "hard_negative":
            for i, it in enumerate(items):
                if is_pos[i]:
                    continue
                s = load_sample(it["cell_id"], it["product_id"],
                                it["source_key"], it["region"])
                x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
                x, label, vmask, _, _ = padded(x, s.label.astype(np.float32),
                                               s.eval_mask)
                with torch.no_grad():
                    logits = model(x[None].to(DEVICE)).squeeze(1)
                p = torch.sigmoid(logits.float()).cpu().numpy()[0]
                bg = vmask & (s.label == 0)
                sc[i] = float(p[bg].mean()) if bg.any() else 0.0
            val_probs_cache = sc
        history.append({"epoch": ep, "train_loss_mean":
                        float(np.mean(losses)) if losses else None,
                        "eval_poscell_iou": ev_iou,
                        "sec": round(time.time() - t0, 1)})
        if ev_iou is not None and ev_iou > best_val:
            best_val, pat = ev_iou, patience
            best_state = {k: v.detach().cpu().clone()
                          for k, v in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break
    if best_state is not None:
        model.load_state_dict(best_state)

    # final: val metrics at 0.5 and at val-selected threshold + PR-AUC
    from evaluate import per_cell_metrics
    model.eval()
    probs_val = []
    with torch.no_grad():
        for it in val_items:
            s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            x, label, vmask, _, _ = padded(x, s.label.astype(np.float32),
                                           s.eval_mask)
            logits = model(x[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
            Hh, Ww = s.label.shape
            probs_val.append((prob[:Hh, :Ww], s.label, s.eval_mask, it))
    rows05, rowsvt = [], []
    allp, ally = [], []
    for prob, lab, vm, it in probs_val:
        mask = vm & (lab != 255)
        rows05.append(per_cell_metrics(prob, lab.astype(int), mask, 0.5))
        if mask.any():
            p = np.where(mask, prob, np.nan)
            pp = p[~np.isnan(p)]
            yy = lab[mask].astype(int)
            if len(np.unique(yy)) == 2:
                allp.append(pp)
                ally.append(yy)
    # validation-selected threshold (max mean pos-cell IoU on val obs)
    best_t, best_i = 0.5, -1
    for t in np.arange(0.3, 0.71, 0.05):
        ious = []
        for prob, lab, vm, it in probs_val:
            mask = vm & (lab != 255)
            if not (((lab == 1) & mask).any()):
                continue
            m = per_cell_metrics(prob, lab.astype(int), mask, float(t))
            if m["iou"] is not None and np.isfinite(m["iou"]):
                ious.append(m["iou"])
        if ious and np.mean(ious) > best_i:
            best_i, best_t = float(np.mean(ious)), float(t)
    for prob, lab, vm, it in probs_val:
        mask = vm & (lab != 255)
        rowsvt.append(per_cell_metrics(prob, lab.astype(int), mask, best_t))

    def pos_only(rows, thr):
        rr = [r for r in rows if (r["tp"] or 0) + (r["fn"] or 0) > 0]
        tp = sum(r["tp"] for r in rr)
        fp = sum(r["fp"] for r in rr)
        fn = sum(r["fn"] for r in rr)
        return {"threshold": thr, "n_pos_obs": len(rr),
                "pooled_iou": tp / (tp + fp + fn) if tp + fp + fn else None,
                "tp": tp, "fp": fp, "fn": fn}

    from sklearn.metrics import average_precision_score, roc_auc_score
    ap = auc = None
    if allp:
        pp = np.concatenate(allp)
        yy = np.concatenate(ally)
        ap = float(average_precision_score(yy, pp))
        auc = float(roc_auc_score(yy, pp))

    res = {"run_id": run_id, "git_sha": git_sha(), "task": TASK,
           "sampling": sampling, "loss": loss_kind, "model": model_type,
           "seed": seed, "params": count_parameters(model),
           "pos_weight": pos_weight, "n_train_obs": len(items),
           "n_pos_obs": n_pos_obs, "pad_hw": list(pad_hw),
           "dataset_checksum": dataset_checksum(items),
           "split_checksum": split_checksum(items),
           "threshold_selected_on": "development validation only",
           "fixed_0.5": pos_only(rows05, 0.5),
           "val_selected": pos_only(rowsvt, best_t),
           "val_PR_AUC": ap, "val_ROC_AUC": auc,
           "best_val_poscell_iou": best_val, "history": history,
           "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat()}
    d = P2_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(d / "summary.json", "w"), indent=1, default=str)
    print(f"saved {run_id}: best_val={best_val} sel_thr={best_t} "
          f"PR-AUC={ap}", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["loss", "sampling", "models", "collect"])
    ap.add_argument("--best-sampling", default="positive_aware")
    ap.add_argument("--best-loss", default="bce_w")
    a = ap.parse_args()
    if a.stage == "loss":
        for lk in ("bce_w", "bce", "dice", "bce_dice", "focal", "tversky"):
            run_ablation(f"P1A_loss_{lk}", a.best_sampling, lk)
    elif a.stage == "sampling":
        for sm in ("uniform", "balanced", "hard_negative"):
            run_ablation(f"P1A_sampling_{sm}", sm, a.best_loss)
        run_ablation("P1A_sampling_positive_aware", "positive_aware",
                     a.best_loss)
    elif a.stage == "models":
        for mt, name in (("deeplabv3plus", "P1A_model_deeplabv3plus"),
                         ("segformer", "P1A_model_segformer_b0")):
            run_ablation(name, a.best_sampling, a.best_loss, model_type=mt)
    else:
        import json as J
        rows = []
        for d in sorted(P2_DIR.glob("P1A_*/summary.json")):
            s = J.load(open(d))
            for key in ("fixed_0.5", "val_selected"):
                r = s[key]
                rows.append({
                    "run_id": s["run_id"], "git_sha": s["git_sha"],
                    "dataset_checksum": s["dataset_checksum"],
                    "split_checksum": s["split_checksum"],
                    "model": s["model"], "sampling": s["sampling"],
                    "loss": s["loss"], "seed": s["seed"],
                    "threshold_rule": key, "threshold": r["threshold"],
                    "val_poscell_pooled_iou": r["pooled_iou"],
                    "val_tp": r["tp"], "val_fp": r["fp"], "val_fn": r["fn"],
                    "val_PR_AUC": s.get("val_PR_AUC"),
                    "val_ROC_AUC": s.get("val_ROC_AUC"),
                    "n_epochs": len(s["history"]),
                    "best_val_poscell_iou": s.get("best_val_poscell_iou")})
        out = HERE / "phase2/BASELINE_RECOVERY_RESULTS.csv"
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
