#!/usr/bin/env python3
"""V2 baseline matrix: best-of-Phase-III recipes on the expanded unit pool.

Pre-registered design (Phase III P2 "V2 readiness READY_FOR_DESIGN"):
  - Pool: the fixed-holdout scaling universe (phase3_fixed_holdout_scaling
    freeze, sha256-anchored) MINUS the 16 frozen holdout cells -> all 66
    train-eligible positive-bearing cells (panel P1 + pilot, positive-
    bearing products only). Same holdout as the scaling round, so V2
    results and the scaling curve are directly comparable.
  - Matrix (2x2) x seeds 42/17/2026, U-Net(resnet18) / balanced sampling /
    train-pool-only stats:
      V2S_bce_w            single head, weighted BCE (control)
      V2S_tversky          single head, Tversky FN0.7/FP0.3 (p=0.75) [B06]
      V2S_dualhead         dual head CMSA+GEODATA_2020, per-head bce_w [L03]
      V2S_dualhead_tversky dual head, per-head Tversky
  - Threshold: swept on the 3 positive P2 val cells (0.30..0.70), frozen
    per run; holdout reported at the frozen threshold AND at 0.5.
  - Dual-head eval uses the CMSA head (head "a").
  - Anchors: freeze_sha256, dataset/split checksums, git_sha per summary.

No test-cell contact; no Reserve access. Never trains on CM-SSM.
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

import dataset as ds
import phase3_fixed_holdout_scaling as fhs
import pilot_data as pd_
from dataset import apply_normalization
from evaluate import per_cell_metrics
from models import make_model
from phase2_ablations import loss_value
from phase2_label_disagreement import binary_mask
from phase2_controlled_learning import split_checksum
from train import pad_to_size

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/v2_baseline"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "V2_BASELINE_RESULTS.csv"

DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
THRS = [round(0.30 + 0.05 * i, 2) for i in range(9)]
SEEDS = [42, 17, 2026]
VARIANTS = ["V2S_bce_w", "V2S_tversky", "V2S_dualhead", "V2S_dualhead_tversky"]
DUAL = {"V2S_dualhead", "V2S_dualhead_tversky"}


class DualHead(torch.nn.Module):
    """Shared smp.UNet encoder-decoder with two segmentation heads
    (identical to phase3_label_learning.DualHead)."""

    def __init__(self, in_ch, seed):
        super().__init__()
        import copy
        import segmentation_models_pytorch as smp
        torch.manual_seed(seed)
        base = smp.Unet(encoder_name="resnet18", encoder_weights=None,
                        in_channels=in_ch, classes=1)
        self.encoder = base.encoder
        self.decoder = base.decoder
        self.head_a = copy.deepcopy(base.segmentation_head)
        self.head_b = copy.deepcopy(base.segmentation_head)

    def forward(self, x, head="a"):
        f = self.decoder(*self.encoder(x))
        return (self.head_a(f) if head == "a" else self.head_b(f)).squeeze(1)


def cell_masks(cell_id, source_key):
    """(label, valid) dispatcher-aware (panel issue21 grid vs pilot grid)."""
    if cell_id in fhs_pilot_ids():
        return pd_.pilot_binary_mask(cell_id, source_key)
    return binary_mask(cell_id, source_key)


_PID = None


def fhs_pilot_ids():
    global _PID
    if _PID is None:
        _PID = set(pd_.pilot_cell_ids())
    return _PID


def tversky_loss(logits, y, v):
    p = torch.sigmoid(logits)
    inter = (p * y * v).sum()
    fn = ((1 - p) * y * v).sum()
    fp = (p * (1 - y) * v).sum()
    ti = (inter + 1e-6) / (inter + 0.7 * fn + 0.3 * fp + 1e-6)
    return (1 - ti) ** 0.75


def run_variant(variant, seed, max_epochs=40, patience=8):
    run_id = f"{variant}_s{seed}"
    done = EXP / run_id / "summary.json"
    if done.exists():
        print("resumed", run_id, flush=True)
        return
    t0 = time.time()
    universe, pos_items, pilot_items, val_pos_items = fhs.build_universe()
    doc = fhs.freeze_holdout(universe, val_pos_items)
    holdout = set(doc["holdout_cells"])
    all_items = pos_items + pilot_items
    tr_items = [i for i in all_items if i["cell_id"] not in holdout]
    hold_items = [i for i in all_items if i["cell_id"] in holdout]

    from dataset import analysis_grid_for_cell, compute_band_statistics

    def grid_of(it):
        return (pd_.pilot_analysis_grid_for_cell(it["cell_id"])
                if it["product_id"].startswith("P83_")
                else analysis_grid_for_cell(it["cell_id"]))

    samples = [pd_.unified_load_sample(i["cell_id"], i["product_id"],
                                       i["source_key"], i["region"])
               for i in tr_items]
    stats = compute_band_statistics(samples)
    H = W = 0
    for it in tr_items + hold_items + val_pos_items:
        g = grid_of(it)
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    def prep_single(s):
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        y = s.label.astype(np.float32)
        y[s.label == 255] = -1.0
        return x, y, s.eval_mask.astype(np.float32)

    def prep_dual(s):
        x, y, v = prep_single(s)
        ca, va = cell_masks(s.cell_id, "CMSA_2020")
        cb, vb = cell_masks(s.cell_id, "GEODATA_2020")
        ya = ca.astype(np.float32); ya[ca == 255] = -1.0
        yb = cb.astype(np.float32); yb[cb == 255] = -1.0
        return x, ya, va.astype(np.float32), yb, vb.astype(np.float32)

    PRE = ([prep_dual(s) for s in samples] if variant in DUAL
           else [prep_single(s) for s in samples])

    def pad_one(x, y, v):
        return pad_to_size(torch.from_numpy(x.copy()),
                           torch.from_numpy(y.copy()),
                           torch.from_numpy(v.copy()), *pad_hw)

    torch.manual_seed(seed); np.random.seed(seed)
    n_ch = samples[0].x.shape[0]
    model = (DualHead(n_ch, seed) if variant in DUAL
             else make_model("unet", n_ch, seed)).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    # pos_weight over the supervision domain (either head for dual)
    if variant in DUAL:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()
                        + ((p[3] == 1) & (p[4] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()
                        + ((p[3] == 0) & (p[4] > 0.5)).sum()) for p in PRE)
    else:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()) for p in PRE)
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0

    # balanced sampling: observation positive under EITHER supervision
    if variant in DUAL:
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()
                       or ((p[3] == 1) & (p[4] > 0.5)).any()) for p in PRE]
    else:
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()) for p in PRE]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    k = min(len(pos_i), len(neg_i))

    history, best_val, best_thr, best_state, pat = [], -1.0, 0.5, None, patience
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
                x_in = None
                if variant in DUAL:
                    x, ya, va, yb, vb = PRE[i]
                    xt, _, _ = pad_one(x, ya, va)  # pad x (labels padded below)
                    x_in = xt[None].to(DEVICE)
                    _, yat, vat = pad_one(x, ya, va)
                    _, ybt, vbt = pad_one(x, yb, vb)
                    la = model(x_in, "a").squeeze(1).squeeze(0)
                    lb = model(x_in, "b").squeeze(1).squeeze(0)
                    if variant == "V2S_dualhead_tversky":
                        l = (tversky_loss(la, yat.to(DEVICE), vat.to(DEVICE))
                             + tversky_loss(lb, ybt.to(DEVICE), vbt.to(DEVICE))) / 2
                    else:
                        l = (loss_value("bce_w", la, yat.to(DEVICE),
                                        vat.to(DEVICE), pw)
                             + loss_value("bce_w", lb, ybt.to(DEVICE),
                                          vbt.to(DEVICE), pw)) / 2
                else:
                    x, y, v = PRE[i]
                    xt, yt, vt = pad_one(x, y, v)
                    logits = model(xt[None].to(DEVICE)).squeeze(1).squeeze(0)
                    if variant == "V2S_tversky":
                        l = tversky_loss(logits, yt.to(DEVICE), vt.to(DEVICE))
                    else:
                        l = loss_value("bce_w", logits, yt.to(DEVICE),
                                       vt.to(DEVICE), pw)
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / len(b))
        if ep % 5 != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        thr_iou = val_sweep(model, variant, val_pos_items, stats, pad_hw)
        score = max(v for v, _ in thr_iou.values()) if thr_iou else -1.0
        history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                        "val_iou_by_thr": {str(t): v for t, v in thr_iou.items()},
                        "sec": round(time.time() - t0, 1)})
        if score > best_val:
            best_val = score
            best_thr = max(thr_iou, key=lambda t: (thr_iou[t][0] or -1))
            pat = patience
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break

    # holdout transfer at the validation-frozen threshold
    hold_pooled, hold_per_cell, hold_pooled_05 = None, {}, None
    if best_state is not None:
        model.load_state_dict(best_state)
        rows_by_thr = {t: [] for t in (best_thr, 0.5)}
        model.eval()
        with torch.no_grad():
            for it in hold_items:
                s = pd_.unified_load_sample(it["cell_id"], it["product_id"],
                                            it["source_key"], it["region"])
                x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
                y = s.label.astype(np.float32)
                y[s.label == 255] = -1.0
                h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
                w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
                xt, yt, vt = pad_to_size(
                    torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                    torch.from_numpy(s.eval_mask.astype(np.float32)), h, w)
                if variant in DUAL:
                    logits = model(xt[None].to(DEVICE), "a").squeeze(1)
                else:
                    logits = model(xt[None].to(DEVICE)).squeeze(1)
                prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                    :s.label.shape[0], :s.label.shape[1]]
                mask = s.eval_mask & (s.label != 255)
                if mask.sum() and ((s.label == 1) & mask).any():
                    for t in rows_by_thr:
                        m = per_cell_metrics(prob, s.label.astype(int),
                                             mask, float(t))
                        rows_by_thr[t].append(
                            (it["cell_id"], m["tp"], m["fp"], m["fn"],
                             m["iou"]))
        def pooled(rows):
            tp = sum(r[1] for r in rows)
            fp = sum(r[2] for r in rows)
            fn = sum(r[3] for r in rows)
            return (tp / (tp + fp + fn) if (tp + fp + fn) else None)
        if rows_by_thr[best_thr]:
            hold_pooled = pooled(rows_by_thr[best_thr])
            hold_per_cell = {r[0]: r[4] for r in rows_by_thr[best_thr]}
            hold_pooled_05 = pooled(rows_by_thr[0.5])

    summary = {
        "run_id": run_id, "stage": "phase3_v2_baseline", "variant": variant,
        "seed": seed, "task": fhs.TASK, "source_key": fhs.SOURCE_KEY,
        "freeze_sha256": doc["freeze_sha256"],
        "n_train_cells": len({i["cell_id"] for i in tr_items}),
        "n_train_items": len(tr_items),
        "holdout_cells": sorted(holdout),
        "n_train_pos_px": n_pos, "n_train_neg_px": n_neg, "pos_weight": pw,
        "best_val_poscell_iou": best_val, "val_thr_frozen": best_thr,
        "holdout_pooled_iou": hold_pooled,
        "holdout_pooled_iou_thr05": hold_pooled_05,
        "holdout_per_cell_iou": hold_per_cell,
        "epochs_run": len(history), "git_sha": fhs.git_sha(),
        "dataset_checksum": fhs.dataset_checksum(tr_items),
        "split_checksum": split_checksum(tr_items),
        "history": history, "wall_sec": round(time.time() - t0, 1),
    }
    d = EXP / run_id
    d.mkdir(parents=True, exist_ok=True)
    json.dump(summary, open(d / "summary.json", "w"), indent=1)
    if best_state is not None:
        torch.save({"state_dict": best_state}, d / "ckpt.pt")
    print(json.dumps({kk: summary[kk] for kk in
                      ("run_id", "n_train_cells", "best_val_poscell_iou",
                       "val_thr_frozen", "holdout_pooled_iou",
                       "holdout_pooled_iou_thr05", "epochs_run")}), flush=True)


def val_sweep(model, variant, val_items, stats, pad_hw):
    """P2 positive-cell IoU sweep (CMSA head for dual-head variants)."""
    model.eval()
    probs = []
    with torch.no_grad():
        for it in val_items:
            s = pd_.unified_load_sample(it["cell_id"], it["product_id"],
                                        it["source_key"], it["region"])
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            y = s.label.astype(np.float32)
            y[s.label == 255] = -1.0
            h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
            w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
            xt, yt, vt = pad_to_size(
                torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                torch.from_numpy(s.eval_mask.astype(np.float32)), h, w)
            if variant in DUAL:
                logits = model(xt[None].to(DEVICE), "a").squeeze(1)
            else:
                logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]
            mask = s.eval_mask & (s.label != 255)
            if mask.sum() and ((s.label == 1) & mask).any():
                probs.append((prob, s.label.astype(int), mask))
    out = {}
    for thr in THRS:
        ious = [per_cell_metrics(p, y, m, thr)["iou"] for p, y, m in probs]
        out[thr] = (float(np.mean(ious)) if ious else None, len(ious))
    return out


def collect():
    rows = []
    for variant in VARIANTS:
        for seed in SEEDS:
            p = EXP / f"{variant}_s{seed}" / "summary.json"
            if not p.exists():
                rows.append({"run_id": f"{variant}_s{seed}", "status": "NOT_RUN"})
                continue
            s = json.load(open(p))
            rows.append({"run_id": s["run_id"], "status": "OK",
                         "seed": s["seed"], "pos_weight": s["pos_weight"],
                         "val_thr_frozen": s["val_thr_frozen"],
                         "val_iou_selected": s["best_val_poscell_iou"],
                         "holdout_pooled_iou": s["holdout_pooled_iou"],
                         "holdout_pooled_iou_thr05": s["holdout_pooled_iou_thr05"],
                         "freeze_sha256": s["freeze_sha256"][:16],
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
    ap.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    ap.add_argument("--max-epochs", type=int, default=40)
    a = ap.parse_args()
    if a.stage == "collect":
        collect()
    else:
        for v in [x for x in a.variants.split(",") if x]:
            for s in [int(x) for x in a.seeds.split(",")]:
                run_variant(v, s, max_epochs=a.max_epochs)
