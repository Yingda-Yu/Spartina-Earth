#!/usr/bin/env python3
"""Phase II P0-C: controlled learning recovery experiments (R00-R06, R05).

Task ID_S2_CMSA2020 (Track A reference) throughout. New runs live in
work/experiments_phase2/ with full provenance (git SHA, dataset checksum,
split checksum, curves, actual metrics). No synthetic arrays anywhere.

Subcommands:
  r00    oracle evaluation sanity (CPU): reference label as prediction
  r01    single-observation overfit (GPU)
  r02    small-set overfit: N=4/16/64 observations (GPU)
  r03    single-cell learning: R00406-C00143 (GPU)
  r04    multi-cell learning curve: k=2/4/8/16 cells (GPU)
  r05    re-score Phase I e03_unet_trackA_s42 checkpoint on dev-val and
         test with positive-cell IoU (no retraining, no tuning)
  r06    classical spectral separability: RF + PR curves + PCA (CPU)
  collect  assemble CONTROLLED_LEARNING_RESULTS.csv
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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

from dataset import (apply_normalization, compute_band_statistics,
                     label_support_path, load_sample)
from models import count_parameters, make_model, make_rf
from tasks import build_roles, samples_for_task

REPO_ROOT = Path(__file__).resolve().parents[3]
PHASE2 = HERE / "phase2"
EXP2 = REPO_ROOT / "work/experiments_phase2"
TASK = "ID_S2_CMSA2020"
DEVICE = torch.device(os.environ.get("SPARTINA_DEVICE", "cuda:0")) \
    if torch.cuda.is_available() else torch.device("cpu")
P2_DIR = EXP2  # runs root


def git_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
                                   text=True).strip()


def dataset_checksum(items: list[dict]) -> str:
    """sha256 over sorted 'label_path:sha256' of every label support used."""
    lines = []
    for it in sorted(items, key=lambda d: (d["cell_id"], d["product_id"])):
        p = label_support_path(it["cell_id"], it["source_key"])
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        lines.append(f"{p.name}:{h.hexdigest()}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def split_checksum(items: list[dict]) -> str:
    key = json.dumps(sorted((i["cell_id"], i["product_id"], i["source_key"])
                            for i in items), sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()


def base_summary(run_id: str, extra: dict) -> dict:
    s = {"run_id": run_id, "phase": "P0-C controlled learning recovery",
         "git_sha": git_sha(), "task": TASK,
         "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
         "device": str(DEVICE)}
    s.update(extra)
    return s


def save_summary(run_id: str, extra: dict):
    d = P2_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    payload = {k: v for k, v in extra.items() if not k.startswith("_")}
    json.dump(base_summary(run_id, payload), open(d / "summary.json", "w"),
              indent=1, default=str)
    print(f"saved {d/'summary.json'}")


def obs_positive_counts(roles) -> list[dict]:
    """Positive-pixel counts for every train-pool observation (cached)."""
    cache = P2_DIR / "train_obs_positive_counts.json"
    if cache.exists():
        return json.load(open(cache))
    items = samples_for_task(TASK, "train", roles)
    out = []
    for it in items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        out.append({**it, "n_pos": int((s.label == 1).sum()),
                    "n_neg": int((s.label == 0).sum())})
    cache.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(cache, "w"), indent=1)
    return out


def pooled_confusion(rows: list[dict]) -> dict:
    tp = sum(r["tp"] or 0 for r in rows)
    fp = sum(r["fp"] or 0 for r in rows)
    fn = sum(r["fn"] or 0 for r in rows)
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else None
    return {"pooled_tp": tp, "pooled_fp": fp, "pooled_fn": fn,
            "pooled_iou": iou}


# ---------------- R00 oracle ----------------

def r00():
    roles = build_roles()
    out = {"splits": {}}
    for role in ("train", "validation", "test"):
        items = samples_for_task(TASK, role, roles)
        rows = []
        for it in items:
            s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
            mask = s.eval_mask
            lab = s.label
            pos = int((lab == 1).sum())
            neg = int((lab == 0).sum())
            # oracle prediction = reference label itself -> FP=FN=0 on
            # positive-bearing observations by construction; zero-positive
            # observations have undefined IoU (recorded as None)
            rows.append({"cell_id": it["cell_id"], "product_id": it["product_id"],
                         "n_pos": pos, "n_neg": neg,
                         "iou_oracle": 1.0 if pos > 0 else None})
        pos_obs = [r for r in rows if r["n_pos"] > 0]
        out["splits"][role] = {
            "n_obs": len(rows), "n_pos_obs": len(pos_obs),
            "n_positive_px": sum(r["n_pos"] for r in rows),
            "n_evaluable_px": sum(r["n_pos"] + r["n_neg"] for r in rows),
            "oracle_pooled_iou": 1.0 if pos_obs else None,
            "note": "IoU=1 for positive-bearing obs (TP/(TP)=1 with FP=FN=0); "
                    "zero-positive obs have undefined IoU by the frozen "
                    "convention — a perfect predictor CANNOT exceed this "
                    "denominator structure",
            "rows": rows}
    save_summary("R00_oracle", out)


# ---------------- deep training core ----------------

def train_deep(run_id: str, train_items: list[dict], eval_items: list[dict],
               seed: int, max_epochs: int, patience: int,
               pad_hw: tuple[int, int] | None = None,
               init_state: dict | None = None,
               eval_every: int | None = None,
               save_ckpt: bool = True) -> dict:
    """Minimal Phase-I-faithful U-Net trainer with full curve logging.
    max_epochs=0 -> eval-only (requires init_state)."""
    from torch.utils.data import DataLoader
    import torch.nn.functional as F
    import copy

    torch.manual_seed(seed)
    np.random.seed(seed)

    train_samples = [load_sample(i["cell_id"], i["product_id"],
                                 i["source_key"], i["region"])
                     for i in train_items]
    stats = compute_band_statistics(train_samples)

    # padded common grid for eval batch consistency
    if pad_hw is None:
        H = W = 0
        for it in train_items + eval_items:
            from dataset import analysis_grid_for_cell
            g = analysis_grid_for_cell(it["cell_id"])
            H, W = max(H, g["height"]), max(W, g["width"])
        pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    def make_ds(items, augment=False):
        class DS(torch.utils.data.Dataset):
            def __len__(self):
                return len(items)

            def __getitem__(self, i):
                it = items[i]
                s = load_sample(it["cell_id"], it["product_id"],
                                it["source_key"], it["region"])
                x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
                label = s.label.astype(np.float32)
                label[s.label == 255] = -1.0
                if augment and np.random.random() < 0.5:
                    x, label = x[..., ::-1], label[..., ::-1]
                xp = torch.from_numpy(x.copy())
                lp = torch.from_numpy(label.copy())
                vp = torch.from_numpy(s.eval_mask.astype(np.float32))
                from train import pad_to_size
                xp, lp, vp = pad_to_size(xp, lp, vp, *pad_hw)
                return (xp, lp, vp, torch.tensor([s.label.shape[0],
                                                  s.label.shape[1]]),
                        s.cell_id, s.product_id)
        return DS()

    train_ds = make_ds(train_items, augment=True)
    eval_ds = make_ds(eval_items)
    in_ch = train_samples[0].x.shape[0]
    model = make_model("unet", in_ch, seed).to(DEVICE)
    if init_state is not None:
        model.load_state_dict(init_state)
    pos_weight = 1.0
    n_pos = sum(int((s.label == 1).sum()) for s in train_samples)
    n_neg = sum(int((s.label == 0).sum()) for s in train_samples)
    if n_pos:
        pos_weight = float(min(500.0, max(1.0, n_neg / n_pos)))

    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    bs = 2 if len(train_ds) > 1 else 1
    loader = DataLoader(train_ds, batch_size=bs, shuffle=len(train_ds) > 1,
                        num_workers=2, drop_last=False)
    n_batches = len(loader)

    @torch.no_grad()
    def eval_obs(prob, label, valid, H, W, threshold=0.5):
        from evaluate import per_cell_metrics
        m = per_cell_metrics(prob[:H, :W], label[:H, :W],
                             (valid[:H, :W] > 0.5) & (label[:H, :W] >= 0),
                             threshold=threshold)
        return m

    history, best_val, best_state, patience_left = [], -1.0, None, patience
    if eval_every is None:
        eval_every = 1 if len(eval_items) <= 8 else 5
    t0 = time.time()
    for epoch in range(max_epochs):
        model.train()
        losses = []
        for x, label, valid, _, _, _ in loader:
            x, label, valid = (x.to(DEVICE), label.to(DEVICE),
                               valid.to(DEVICE))
            opt.zero_grad(set_to_none=True)
            logits = model(x).squeeze(1)
            m = (label >= 0) & (valid > 0.5)
            if m.sum():
                pw = torch.tensor([pos_weight], device=DEVICE)
                loss = F.binary_cross_entropy_with_logits(
                    logits[m], label[m], pos_weight=pw)
            else:
                loss = logits.sum() * 0.0
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(float(loss.detach()))
        # eval pass (train-pool + eval set metrics), throttled for big sets
        if epoch % eval_every != 0 and epoch != max_epochs - 1:
            history.append({"epoch": epoch,
                            "train_loss_mean": float(np.mean(losses)),
                            "train_poscell_iou": None,
                            "eval_poscell_iou": None,
                            "sec": round(time.time() - t0, 1)})
            continue
        model.eval()
        erows_tr, erows_ev = [], []
        with torch.no_grad():
            for ds, acc in ((train_ds, erows_tr), (eval_ds, erows_ev)):
                dl = DataLoader(ds, batch_size=1, num_workers=2)
                for x, label, valid, hw, _, _ in dl:
                    logits = model(x.to(DEVICE)).squeeze(1)
                    prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
                    H, W = [int(v) for v in hw.flatten().tolist()]
                    acc.append(eval_obs(prob, label[0].numpy(),
                                        valid[0].numpy(), H, W))
        def pool(rows, key):
            vals = [r[key] for r in rows if r[key] is not None
                    and np.isfinite(r[key])]
            return float(np.mean(vals)) if vals else None
        tr_iou_pos = pool([r for r in erows_tr if (r["tp"] or 0) + (r["fn"] or 0) > 0],
                          "iou")
        ev_iou_pos = pool([r for r in erows_ev if (r["tp"] or 0) + (r["fn"] or 0) > 0],
                          "iou")
        history.append({"epoch": epoch,
                        "train_loss_mean": float(np.mean(losses)),
                        "train_poscell_iou": tr_iou_pos,
                        "eval_poscell_iou": ev_iou_pos,
                        "sec": round(time.time() - t0, 1)})
        crit = tr_iou_pos if train_items == eval_items or not eval_items \
            else (ev_iou_pos if ev_iou_pos is not None else tr_iou_pos)
        crit = crit if crit is not None else -1.0
        if crit > best_val:
            best_val, patience_left = crit, patience
            best_state = copy.deepcopy(model.state_dict())
        else:
            patience_left -= 1
            if patience_left <= 0:
                break
    if best_state is not None:
        model.load_state_dict(best_state)

    # final eval rows (threshold 0.5 fixed, documented)
    model.eval()
    final_rows = []
    with torch.no_grad():
        dl = DataLoader(eval_ds, batch_size=1, num_workers=2)
        for x, label, valid, hw, cids, pids in dl:
            logits = model(x.to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
            H, W = [int(v) for v in hw.flatten().tolist()]
            m = eval_obs(prob, label[0].numpy(), valid[0].numpy(), H, W)
            m.update({"cell_id": cids[0], "product_id": pids[0],
                      "n_ref_pos": int(((label[0].numpy() == 1) &
                                        (valid[0].numpy() > 0.5)).sum())})
            final_rows.append(m)
    if best_state is None:
        best_state = copy.deepcopy(model.state_dict())
    d = P2_DIR / run_id
    d.mkdir(parents=True, exist_ok=True)
    if save_ckpt and max_epochs > 0:
        torch.save({"model": best_state, "seed": seed, "pad_hw": list(pad_hw),
                    "pos_weight": pos_weight, "stats": stats,
                    "task": TASK, "git_sha": git_sha()}, d / "ckpt.pt")
    return {"history": history, "final_rows": final_rows,
            "pos_weight": pos_weight, "pad_hw": list(pad_hw),
            "params": count_parameters(model), "n_train_obs": len(train_items),
            "n_eval_obs": len(eval_items),
            "_state": copy.deepcopy(model.state_dict())}


def pos_split(items: list[dict], counts: list[dict]) -> list[dict]:
    by = {(c["cell_id"], c["product_id"]): c["n_pos"] for c in counts}
    return [i for i in items if by[(i["cell_id"], i["product_id"])] > 0]


# ---------------- R01 single-observation overfit ----------------

def r01(seed: int):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    best = max(pos_split(items, counts),
               key=lambda i: next(c["n_pos"] for c in counts
                                  if c["cell_id"] == i["cell_id"]
                                  and c["product_id"] == i["product_id"]))
    res = train_deep("R01_single_obs_overfit", [best], [best], seed,
                     max_epochs=80, patience=80)
    npos = next(c for c in counts if c["cell_id"] == best["cell_id"]
                and c["product_id"] == best["product_id"])
    probs = [r for r in res["final_rows"]]
    save_summary("R01_single_obs_overfit", {
        "experiment": "R01 single-observation overfit",
        "selection": "train-pool observation with the most reference "
                     "positives (data-driven, deterministic)",
        "observation": best, "n_pos_obs": npos["n_pos"],
        "dataset_checksum": dataset_checksum([best]),
        "split_checksum": split_checksum([best]),
        "seed": seed, "threshold": 0.5,
        "config": {"model": "unet(resnet18, random init)", "lr": 1e-3,
                   "opt": "AdamW", "weight_decay": 1e-4, "epochs": 80,
                   "early_stop_patience": 80, "augment_hflip": True,
                   "loss": "BCEWithLogits pos_weight from obs"},
        **res})


# ---------------- R02 small-set overfit ----------------

def r02(seed: int):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    pos_items = pos_split(items, counts)
    pos_sorted = sorted(pos_items,
                        key=lambda i: -next(c["n_pos"] for c in counts
                                            if c["cell_id"] == i["cell_id"]
                                            and c["product_id"] == i["product_id"]))
    neg_items = [i for i in items if i not in pos_items]
    rng = np.random.default_rng(seed)
    val_items = samples_for_task(TASK, "validation", roles)
    val_counts = []
    for it in val_items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        val_counts.append({**it, "n_pos": int((s.label == 1).sum())})
    val_pos_items = [i for i in val_items
                     if next(c["n_pos"] for c in val_counts
                             if c["cell_id"] == i["cell_id"]
                             and c["product_id"] == i["product_id"]) > 0]
    for N in (4, 16, 64):
        if N <= len(pos_sorted):
            sub = pos_sorted[:N]
        else:
            fill = list(neg_items)
            rng.shuffle(fill)
            sub = pos_sorted + fill[: N - len(pos_sorted)]
        run_id = f"R02_smallset_N{N}"
        res = train_deep(run_id, sub, sub + val_pos_items, seed,
                         max_epochs=60, patience=10)
        save_summary(run_id, {
            "experiment": f"R02 small-set overfit N={N}",
            "selection": "most-positive observations first, random "
                         "background observations as fill (seeded)",
            "n_pos_obs_selected": sum(
                1 for i in sub if i in pos_items),
            "dataset_checksum": dataset_checksum(sub),
            "split_checksum": split_checksum(sub),
            "seed": seed, "threshold": 0.5,
            "config": {"model": "unet(resnet18, random init)", "lr": 1e-3,
                       "epochs": 60, "early_stop_patience": 10,
                       "eval_set": "selected train obs + positive-bearing "
                                   "validation obs"},
            **res})


# ---------------- R03 single-cell ----------------

def r03(seed: int):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    cell = "CNA10K-R00406-C00143"
    sub = [i for i in items if i["cell_id"] == cell]
    assert sub, cell
    res = train_deep("R03_single_cell", sub, sub, seed,
                     max_epochs=80, patience=60)
    save_summary("R03_single_cell", {
        "experiment": "R03 single-cell diagnostic learning",
        "cell": cell,
        "dataset_checksum": dataset_checksum(sub),
        "split_checksum": split_checksum(sub),
        "seed": seed, "threshold": 0.5,
        "config": {"model": "unet(resnet18, random init)", "lr": 1e-3,
                   "epochs": 60, "early_stop_patience": 10},
        **res})


# ---------------- R04 multi-cell learning curve ----------------

def r04(seed: int):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    pos_items = pos_split(items, counts)
    # per-cell pooled positives, cells sorted desc
    per_cell = {}
    for c in counts:
        per_cell.setdefault(c["cell_id"], 0)
        per_cell[c["cell_id"]] += c["n_pos"]
    pos_cells = sorted([c for c, n in per_cell.items() if n > 0],
                       key=lambda c: -per_cell[c])
    val_items = samples_for_task(TASK, "validation", roles)
    val_counts = []
    for it in val_items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        val_counts.append({**it, "n_pos": int((s.label == 1).sum())})
    val_pos_items = [i for i in val_items
                     if next(c["n_pos"] for c in val_counts
                             if c["cell_id"] == i["cell_id"]
                             and c["product_id"] == i["product_id"]) > 0]
    for k in (2, 4, 8, 16):
        tr_cells = pos_cells[:k]
        hold_cells = [c for c in pos_cells if c not in tr_cells]
        tr = [i for i in pos_items if i["cell_id"] in tr_cells]
        ev = tr + [i for i in val_pos_items]
        hold = [i for i in pos_items if i["cell_id"] in hold_cells]
        run_id = f"R04_multicell_k{k}"
        res = train_deep(run_id, tr, ev, seed, max_epochs=60, patience=8)
        # held-out positive-bearing train cells (spatially disjoint),
        # evaluated with the SAME trained weights (no retraining)
        hold_rows = []
        if hold:
            res_hold = train_deep(run_id + "_holdout_eval", tr, hold, seed,
                                  max_epochs=0, patience=1,
                                  init_state=res["_state"], save_ckpt=False)
            hold_rows = res_hold["final_rows"]
        save_summary(run_id, {
            "experiment": f"R04 multi-cell learning curve k={k}",
            "train_cells": tr_cells,
            "holdout_positive_cells": hold_cells,
            "dataset_checksum": dataset_checksum(tr),
            "split_checksum": split_checksum(tr),
            "seed": seed, "threshold": 0.5,
            "config": {"model": "unet(resnet18, random init)", "lr": 1e-3,
                       "epochs": 60, "early_stop_patience": 8},
            **res, "holdout_rows": hold_rows})


# ---------------- R05 re-score Phase I checkpoint ----------------

def r05():
    """Positive-cell IoU re-scoring of e03_unet_trackA_s42 (no retraining,
    no threshold tuning: frozen_threshold from the Phase I summary)."""
    from torch.utils.data import DataLoader
    from evaluate import per_cell_metrics
    run = REPO_ROOT / "work/experiments/e03_unet_trackA_s42"
    ck = torch.load(run / "ckpt.pt", map_location=DEVICE, weights_only=False)
    stats = json.load(open(run / "train_band_stats.json"))
    ph1 = json.load(open(run / "summary.json"))
    thr = ph1["frozen_threshold"]
    pad_hw = tuple(ph1["pad_hw"])
    roles = build_roles()
    model = make_model("unet", 4, 42).to(DEVICE)
    model.load_state_dict(ck["model"])
    model.eval()
    out = {"frozen_threshold": thr, "rows": []}
    for role in ("validation", "test"):
        for it in samples_for_task(TASK, role, roles):
            s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            xt = torch.from_numpy(x.copy())[None]
            from train import pad_to_size
            lab = s.label.astype(np.float32)
            lab[s.label == 255] = -1.0
            xt, lt, vt = pad_to_size(
                xt[0], torch.from_numpy(lab.copy()),
                torch.from_numpy(s.eval_mask.astype(np.float32)), *pad_hw)
            xt = xt[None]
            with torch.no_grad():
                logits = model(xt.to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
            H, W = s.label.shape
            mask = (vt[:H, :W].numpy() > 0.5) & (lt[:H, :W].numpy() >= 0)
            m = per_cell_metrics(prob[:H, :W], lt[:H, :W].numpy(), mask,
                                 threshold=thr)
            n_pos = int(((lt[:H, :W].numpy() == 1) & mask).sum())
            m.update({"split": role, "cell_id": it["cell_id"],
                      "product_id": it["product_id"], "n_eval_pos": n_pos,
                      "positive_cell": n_pos > 0})
            out["rows"].append(m)
    pos = [r for r in out["rows"] if r["positive_cell"]]
    out["positive_cell_iou_mean"] = float(np.mean([r["iou"] for r in pos])) \
        if pos else None
    out["zero_positive_cell_fps"] = {
        r["cell_id"]: r["fp"] for r in out["rows"] if not r["positive_cell"]}
    save_summary("R05_phase1_positive_cell_rescore", {
        "experiment": "R05 Phase I checkpoint positive-cell re-scoring",
        "source_run": "work/experiments/e03_unet_trackA_s42",
        "dataset_checksum": "n/a (reuses Phase I run stats/checkpoint; "
                            "data byte-identity proven in "
                            "PHASE_I_RESULT_INTEGRITY_AUDIT.md)",
        **out})


# ---------------- R06 spectral separability ----------------

def r06(seed: int):
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    pos_items = pos_split(items, counts)
    per_cell = {}
    for c in counts:
        per_cell.setdefault(c["cell_id"], 0)
        per_cell[c["cell_id"]] += c["n_pos"]
    pos_cells = sorted([c for c, n in per_cell.items() if n > 0],
                       key=lambda c: -per_cell[c])
    rng = np.random.default_rng(seed)
    fit_cells = set(pos_cells[::2])
    hold_cells = set(pos_cells[1::2])
    Xf, yf, Xh, yh = [], [], [], []
    band_names = None
    for it in pos_items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        band_names = s.band_names
        b2, b3, b4, b8 = s.x
        eps = 1e-6
        with np.errstate(divide="ignore", invalid="ignore"):
            ndvi = (b8 - b4) / (b8 + b4 + eps)
            ndwi = (b3 - b8) / (b3 + b8 + eps)
            evi2 = 2.5 * (b8 - b4) / (b8 + 2.4 * b4 + 1.0 + eps)
        feat = np.stack([b2, b3, b4, b8, ndvi, ndwi, evi2], axis=0)
        ok = s.eval_mask & np.isfinite(feat).all(axis=0)
        pos = ok & (s.label == 1)
        neg = ok & (s.label == 0)
        p_idx = np.argwhere(pos)
        n_idx = np.argwhere(neg)
        n_neg_sample = min(len(n_idx), 20000)
        neg_sel = n_idx[rng.choice(len(n_idx), n_neg_sample, replace=False)] \
            if len(n_idx) else np.empty((0, 2), dtype=int)
        X = feat[:, p_idx[:, 0], p_idx[:, 1]].T if len(p_idx) \
            else np.empty((0, 7), dtype=np.float32)
        Xneg = feat[:, neg_sel[:, 0], neg_sel[:, 1]].T if len(neg_sel) \
            else np.empty((0, 7), dtype=np.float32)
        tgt = (it["cell_id"] in fit_cells)
        (Xf if tgt else Xh).append(np.vstack([X, Xneg]))
        (yf if tgt else yh).append(np.concatenate(
            [np.ones(len(X)), np.zeros(len(Xneg))]))
    Xf = np.vstack(Xf)
    yf = np.concatenate(yf)
    Xh = np.vstack(Xh)
    yh = np.concatenate(yh)
    rf = make_rf(seed)
    rf.fit(Xf, yf)
    prob = rf.predict_proba(Xh)[:, 1]
    # PR curve + AP on held-out positive-bearing cells
    from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_curve
    ap = float(average_precision_score(yh, prob))
    try:
        rauc = float(roc_auc_score(yh, prob))
    except ValueError:
        rauc = None
    pr = precision_recall_curve(yh, prob)
    # per-band separability (mean/std by class)
    sep = []
    for j, name in enumerate(list(band_names) + ["NDVI", "NDWI", "EVI2"]):
        posv, negv = Xf[yf == 1, j], Xf[yf == 0, j]
        d = (posv.mean() - negv.mean()) / (0.5 * (posv.std() + negv.std()) + 1e-9)
        sep.append({"feature": name, "pos_mean": float(posv.mean()),
                    "pos_std": float(posv.std()), "neg_mean": float(negv.mean()),
                    "neg_std": float(negv.std()), "standardized_shift": float(d)})
    # PCA on fit features (projection only; NOT treated as classifier)
    from sklearn.decomposition import PCA
    pca = PCA(n_components=2, random_state=seed).fit(Xf)
    imp = sorted(zip([f for f in sep], rf.feature_importances_),
                 key=lambda t: -t[1])
    save_summary("R06_spectral_separability", {
        "experiment": "R06 classical spectral separability",
        "fit_cells": sorted(fit_cells), "holdout_cells": sorted(hold_cells),
        "n_fit_px": len(yf), "n_fit_pos": int(yf.sum()),
        "n_holdout_px": len(yh), "n_holdout_pos": int(yh.sum()),
        "dataset_checksum": dataset_checksum(pos_items),
        "features": list(band_names) + ["NDVI", "NDWI", "EVI2"],
        "holdout_average_precision": ap, "holdout_roc_auc": rauc,
        "pr_curve_points": {"precision": pr[0].tolist()[:2000],
                            "recall": pr[1].tolist()[:2000]},
        "band_separability": sep, "rf_feature_importance": [
            {"feature": s["feature"], "importance": float(i)} for s, i in imp],
        "pca_explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
        "note": "background subsampled to <=20000 px/observation for "
                "tractability; AP/AUC computed on held-out positive-bearing "
                "cells only; PCA used descriptively, never as classifier"})


# ---------------- collect ----------------

def collect():
    import csv
    rows = []
    for d in sorted(P2_DIR.glob("R*/summary.json")):
        s = json.load(open(d))
        run = s["run_id"]
        hist = s.get("history") or []
        rows.append({
            "run_id": run, "git_sha": s.get("git_sha"),
            "dataset_checksum": s.get("dataset_checksum", "n/a"),
            "split_checksum": s.get("split_checksum", "n/a"),
            "n_train_obs": s.get("n_train_obs"),
            "seed": s.get("seed"),
            "n_epochs_run": len(hist),
            "final_train_loss": hist[-1]["train_loss_mean"] if hist else None,
            "train_poscell_iou_last": hist[-1].get("train_poscell_iou")
            if hist else None,
            "eval_poscell_iou_last": hist[-1].get("eval_poscell_iou")
            if hist else None,
            "holdout_poscell_iou_pooled": None,
            "notes": s.get("experiment")})
        # holdout pooled for R04
        hr = s.get("holdout_rows")
        if hr:
            pc = pooled_confusion(hr)
            rows[-1]["holdout_poscell_iou_pooled"] = pc["pooled_iou"]
    out = PHASE2 / "CONTROLLED_LEARNING_RESULTS.csv"
    if rows:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {out} ({len(rows)} rows)")
    # R00/R06 have no 'history'; include their key numbers inline
    r00s = P2_DIR / "R00_oracle/summary.json"
    if r00s.exists():
        s = json.load(open(r00s))
        for role, v in s["splits"].items():
            print(f"R00 {role}: n_obs={v['n_obs']} n_pos_obs={v['n_pos_obs']} "
                  f"pos_px={v['n_positive_px']} oracle_iou={v['oracle_pooled_iou']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["r00", "r01", "r02", "r03", "r04",
                                    "r05", "r06", "collect"])
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    if a.cmd == "r00":
        r00()
    elif a.cmd == "r01":
        r01(a.seed)
    elif a.cmd == "r02":
        r02(a.seed)
    elif a.cmd == "r03":
        r03(a.seed)
    elif a.cmd == "r04":
        r04(a.seed)
    elif a.cmd == "r05":
        r05()
    elif a.cmd == "r06":
        r06(a.seed)
    else:
        collect()


if __name__ == "__main__":
    main()
