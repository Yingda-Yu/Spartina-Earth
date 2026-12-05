#!/usr/bin/env python3
"""Phase III P1-3: dataset scaling experiments (positive-bearing units).

Learning curve over the number of positive-bearing TRAIN cells with the
Phase II best recipe (U-Net / bce_w / balanced sampling / seed as given),
matched dev splits, no test contact. k=20/50/100/200 units are
DATA_BOUND_NOT_RUN (more positive units require the Owner-approved pilot
acquisition; recorded, not fabricated).

Usage: python phase3_scaling.py --ks 2,4,8,10 --seeds 42,17,2026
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
                                        split_checksum, save_summary,
                                        obs_positive_counts, pos_split)

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/scaling"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "DATASET_SCALING_RESULTS.csv"
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
TASK = "ID_S2_CMSA2020"


def git_sha():
    import subprocess
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(HERE)
        ).decode().strip()
    except Exception:
        return "unknown"


def train_balanced(run_id, items, seed, max_epochs=40, patience=8,
                   val_items=None):
    """Phase II best recipe trainer restricted to `items`; returns best
    state + val pos-cell IoU curve (dev-val only).

    V2 extension: grid resolution and positive-item identification are
    dispatcher-aware (panel via analysis_grid_for_cell, pilot P83 items
    via pilot_data), and per-item positivity is derived from the loaded
    samples themselves — equivalent to the former obs_positive_counts
    lookup (n_pos>0 within eval mask) but without the panel-only
    limitation and the per-call recomputation."""
    import pilot_data as _pilot
    samples = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                           i["region"]) for i in items]
    stats = compute_band_statistics(samples)
    H = W = 0
    for it in items + (val_items or []):
        g = (_pilot.pilot_analysis_grid_for_cell(it["cell_id"])
             if it["product_id"].startswith("P83_")
             else analysis_grid_for_cell(it["cell_id"]))
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32
    from train import pad_to_size

    def prep(s):
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        label = s.label.astype(np.float32)
        label[s.label == 255] = -1.0
        return x, label, s.eval_mask, s

    PRE = [prep(s) for s in samples]
    VAL = [prep(load_sample(i["cell_id"], i["product_id"], i["source_key"],
                            i["region"])) for i in (val_items or [])]

    def pad(x, y, v):
        return pad_to_size(torch.from_numpy(x.copy()),
                           torch.from_numpy(y.astype(np.float32).copy()),
                           torch.from_numpy(v.astype(np.float32)), *pad_hw)

    torch.manual_seed(seed); np.random.seed(seed)
    model = make_model("unet", samples[0].x.shape[0], seed).to(DEVICE)
    n_pos = sum(int(((s[1] == 1) & s[2]).sum()) for s in PRE)
    n_neg = sum(int(((s[1] == 0) & s[2]).sum()) for s in PRE)
    pos_weight = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    is_pos = [bool(((s[1] == 1) & s[2]).any()) for s in PRE]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    k = min(len(pos_i), len(neg_i))
    history, best_val, best_state, pat = [], -1.0, None, patience
    t0 = time.time()
    for ep in range(max_epochs):
        model.train()
        order = (pos_i[:k] * max(1, len(neg_i) // max(1, len(pos_i))) + neg_i) \
            if pos_i and neg_i else list(range(len(items)))
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            opt.zero_grad(set_to_none=True)
            ep_loss = 0.0
            for i in b:
                x, y, v, s = PRE[i]
                xt, yt, vt = pad(x, y, v)
                logits = model(xt[None].to(DEVICE)).squeeze(1).squeeze(0)
                l = loss_value("bce_w", logits, yt.to(DEVICE), vt.to(DEVICE),
                               pos_weight)
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / len(b))
        if ep % 5 != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        ev = val_poscell_iou(model, VAL, pad)
        history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                        "val_poscell_iou": ev, "sec": round(time.time() - t0, 1)})
        if ev is not None and ev > best_val:
            best_val, pat = ev, patience
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break
    return model, best_state, best_val, history


def val_poscell_iou(model, VAL, pad, thr=0.5):
    from evaluate import per_cell_metrics
    rows = []
    model.eval()
    with torch.no_grad():
        for x, y, v, s in VAL:
            xt, yt, vt = pad(x, y, v)
            logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][:y.shape[0],
                                                                  :y.shape[1]]
            mask = v & (y != -1)
            if mask.sum() and ((y == 1) & mask).any():
                rows.append(per_cell_metrics(prob, y.astype(int), mask, thr))
    return float(np.mean([r["iou"] for r in rows])) if rows else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ks", default="2,4,8,10")
    ap.add_argument("--seeds", default="42,17,2026")
    a = ap.parse_args()

    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    pos_items = pos_split(items, counts)
    per_cell = {}
    for c in counts:
        per_cell[c["cell_id"]] = per_cell.get(c["cell_id"], 0) + c["n_pos"]
    pos_cells = sorted([c for c, n in per_cell.items() if n > 0],
                       key=lambda c: -per_cell[c])
    val_items = samples_for_task(TASK, "validation", roles)
    val_pos_items = []
    for it in val_items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        if (s.label == 1).any():
            val_pos_items.append(it)
    print(f"{len(pos_cells)} positive-bearing train cells: {pos_cells}")

    rows = []
    for k in [int(x) for x in a.ks.split(",")]:
        if k > len(pos_cells):
            rows.append({"run_id": f"SC_k{k}", "k_units": k,
                         "status": "DATA_BOUND_NOT_RUN",
                         "note": "requires Owner-approved pilot acquisition"})
            continue
        for seed in [int(x) for x in a.seeds.split(",")]:
            run_id = f"SC_k{k}_s{seed}"
            resume = EXP / run_id / "summary.json"
            if resume.exists():
                s_old = json.load(open(resume))
                rows.append({"run_id": run_id, "k_units": k, "seed": seed,
                             "status": "OK",
                             "n_train_pos_px": s_old["n_train_pos_px"],
                             "best_val_poscell_iou":
                                 s_old["best_val_poscell_iou"],
                             "holdout_poscell_iou_pooled":
                                 s_old["holdout_poscell_iou_pooled"],
                             "n_holdout_cells":
                                 len(s_old["holdout_cells"]),
                             "git_sha": s_old["git_sha"]})
                print("resumed", run_id, flush=True)
                continue
            tr_cells = pos_cells[:k]
            hold_cells = [c for c in pos_cells if c not in tr_cells]
            tr = [i for i in pos_items if i["cell_id"] in tr_cells]
            model, best_state, best_val, history = train_balanced(
                run_id, tr, seed, val_items=val_items)
            hold_rows = []
            if hold_cells and best_state is not None:
                hold = [i for i in pos_items if i["cell_id"] in hold_cells]
                res_hold = train_deep(run_id + "_holdout_eval", tr, hold, seed,
                                      max_epochs=0, patience=1,
                                      init_state=best_state, save_ckpt=False)
                hold_rows = res_hold["final_rows"]
            pooled = None
            per_cell_iou = {}
            if hold_rows:
                tp = sum(r["tp"] for r in hold_rows)
                fp = sum(r["fp"] for r in hold_rows)
                fn = sum(r["fn"] for r in hold_rows)
                pooled = tp / (tp + fp + fn) if (tp + fp + fn) else None
                per_cell_iou = {r["cell_id"]: r["iou"] for r in hold_rows}
            d = EXP / run_id
            d.mkdir(parents=True, exist_ok=True)
            if best_state is not None:
                torch.save({"state_dict": best_state}, d / "ckpt.pt")
            summary = {
                "run_id": run_id, "k_units": k, "seed": seed,
                "train_cells": tr_cells, "holdout_cells": hold_cells,
                "n_train_pos_px": per_cell and sum(per_cell[c] for c in tr_cells),
                "git_sha": git_sha(),
                "dataset_checksum": dataset_checksum(tr),
                "split_checksum": split_checksum(tr),
                "recipe": "unet/bce_w/balanced, dev-only selection",
                "best_val_poscell_iou": best_val,
                "holdout_poscell_iou_pooled": pooled,
                "holdout_poscell_iou_per_cell": per_cell_iou,
                "history": history,
            }
            json.dump(summary, open(d / "summary.json", "w"), indent=1)
            rows.append({"run_id": run_id, "k_units": k, "seed": seed,
                         "status": "OK", "n_train_pos_px": summary["n_train_pos_px"],
                         "best_val_poscell_iou": best_val,
                         "holdout_poscell_iou_pooled": pooled,
                         "n_holdout_cells": len(hold_cells),
                         "git_sha": git_sha()})
            print(rows[-1], flush=True)
    with open(OUT, "w", newline="") as f:
        if rows:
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
    main()
