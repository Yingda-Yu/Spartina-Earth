#!/usr/bin/env python3
"""Training engine for deep semantic-segmentation baselines (E03-E06).

Configuration-driven, reproducible (seeded), with validation-only model
selection, early stopping, resumable checkpoints, GPU monitoring, and
full run provenance (engineering/run_manifest). Training reads ONLY
local landed bytes; no GEE access at any point.

Usage:
  python train.py --config configs/unet_trackA.yaml --seed 42 \
      [--smoke] [--resume work/experiments/<run_id>/ckpt.pt]
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import (  # noqa: E402
    analysis_grid_for_cell, apply_normalization, compute_band_statistics,
    load_sample,
)
from evaluate import per_cell_metrics, export_prediction_geotiff  # noqa: E402
from models import count_parameters, make_model  # noqa: E402
from tasks import TASKS, build_roles, samples_for_task  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
DEVICE = torch.device(os.environ.get("SPARTINA_DEVICE", "cuda:0")) \
    if torch.cuda.is_available() else torch.device("cpu")


def pad_to_size(x: torch.Tensor, label: torch.Tensor, valid: torch.Tensor,
                Ht: int, Wt: int) -> tuple[torch.Tensor, torch.Tensor,
                                           torch.Tensor]:
    """Pad to a common target grid (multiples of 32) so cells of slightly
    different native extents can batch together (BN requires batch>1).
    Padding is excluded from loss via valid=0, label=-1."""
    _, H, W = x.shape
    px, py = Wt - W, Ht - H
    x = torch.nn.functional.pad(x, (0, px, 0, py), mode="reflect")
    label = torch.nn.functional.pad(label, (0, px, 0, py), value=-1.0)
    valid = torch.nn.functional.pad(valid, (0, px, 0, py), value=0.0)
    return x, label, valid


def common_pad_target(items: list[dict]) -> tuple[int, int]:
    """Largest native grid across items, rounded up to /32."""
    H = W = 0
    for it in items:
        g = analysis_grid_for_cell(it["cell_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    return ((H + 31) // 32) * 32, ((W + 31) // 32) * 32


def pad_to_32(x: torch.Tensor, label: torch.Tensor,
              valid: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor,
                                            torch.Tensor, int, int]:
    """Pad (C,H,W) / (H,W) tensors to next multiple of 32."""
    _, H, W = x.shape
    Ht = ((H + 31) // 32) * 32
    Wt = ((W + 31) // 32) * 32
    x2, l2, v2 = pad_to_size(x, label, valid, Ht, Wt)
    return x2, l2, v2, H, W


class CellDataset(Dataset):
    """One sample = one (product, cell) observation at 30 m grid, padded
    to a common target grid (enables batch>1 for BatchNorm models)."""

    def __init__(self, items: list[dict], stats: dict | None,
                 pad_hw: tuple[int, int] | None = None, augment: bool = False):
        self.items = items
        self.stats = stats
        self.pad_hw = pad_hw
        self.augment = augment

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        it = self.items[i]
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        if self.stats is not None:
            x = np.nan_to_num(apply_normalization(s, self.stats), nan=0.0)
        else:
            x = np.nan_to_num(s.x, nan=0.0).astype(np.float32)
        label = s.label.astype(np.float32)
        label[s.label == 255] = -1.0  # ignore index for BCEWithLogits masking
        if self.augment:
            if np.random.random() < 0.5:
                x = x[..., ::-1]
                label = label[..., ::-1]
        x = torch.from_numpy(x.copy())
        label = torch.from_numpy(label.copy())
        valid = torch.from_numpy(s.eval_mask.astype(np.float32))
        if self.pad_hw is not None:
            x, label, valid = pad_to_size(x, label, valid, *self.pad_hw)
            H, W = s.label.shape
        else:
            x, label, valid, H, W = pad_to_32(x, label, valid)
        return (x, label, valid,
                torch.tensor([H, W]), s.cell_id, s.product_id)


def compute_pos_weight(items: list[dict]) -> float:
    """Train-pool-only class rebalancing weight (recorded in summary).
    pos_weight = n_negative / n_positive, clipped to [1, 500]."""
    n_pos = n_neg = 0
    for it in items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        n_pos += int((s.label == 1).sum())
        n_neg += int((s.label == 0).sum())
    if n_pos == 0:
        return 1.0
    return float(min(500.0, max(1.0, n_neg / n_pos)))


def loss_fn(logits, label, valid, pos_weight: float = 1.0):
    mask = (label >= 0) & (valid > 0.5)
    if mask.sum() == 0:
        return logits.sum() * 0.0
    pw = torch.tensor([pos_weight], device=logits.device)
    return F.binary_cross_entropy_with_logits(
        logits.squeeze(1)[mask], label[mask], pos_weight=pw)


@torch.no_grad()
def predict_proba(model, sample_batch, device):
    model.eval()
    x = sample_batch.to(device)
    with torch.autocast(device.type, enabled=device.type == "cuda"):
        logits = model(x).squeeze(1)
    return torch.sigmoid(logits.float()).cpu().numpy()


def evaluate_split(model, dataset: CellDataset, split_name: str,
                   threshold: float, out_dir: Path | None = None,
                   grid_cache: dict | None = None):
    model.eval()
    rows = []
    loader = DataLoader(dataset, batch_size=1, num_workers=2)
    for x, label, valid, hw, cell_ids, pids in loader:
        prob_full = predict_proba(model, x.to(DEVICE), DEVICE)[0]
        H, W = [int(v) for v in hw.flatten().tolist()]
        prob = prob_full[:H, :W]
        lab = label[0, :H, :W].numpy()
        mask = (valid[0, :H, :W].numpy() > 0.5) & (lab >= 0)
        m = per_cell_metrics(prob, lab, mask, threshold=threshold)
        m["spr9"] = small_patch_recall_wrap(prob, lab, mask)
        m.update({"split": split_name, "cell_id": cell_ids[0],
                  "product_id": pids[0]})
        if out_dir is not None:
            grid = grid_cache.setdefault(
                cell_ids[0], analysis_grid_for_cell(cell_ids[0]))
            export_prediction_geotiff(
                prob, (prob >= threshold).astype(np.uint8), grid,
                out_dir / f"pred_{pids[0]}.tif")
        rows.append(m)
    return rows


def small_patch_recall_wrap(prob, label, mask):
    from evaluate import small_patch_recall
    try:
        return small_patch_recall(prob >= 0.5, label.astype(int), mask)
    except Exception:
        return None


def gpu_snapshot() -> dict:
    if DEVICE.type != "cuda":
        return {"device": "cpu"}
    free, total = torch.cuda.mem_get_info()
    return {"device": str(DEVICE), "free_gb": round(free / 2**30, 2),
            "total_gb": round(total / 2**30, 2),
            "gpu_name": torch.cuda.get_device_name(0)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--max-train-batches", type=int, default=None)
    ap.add_argument("--cells-train", default=None,
                    help="comma-separated cell override (Track C)")
    ap.add_argument("--cells-test", default=None,
                    help="comma-separated cell override (Track C)")
    ap.add_argument("--run-tag", default="",
                    help="extra run-id tag, e.g. trackC_Zhejiang")
    args = ap.parse_args()

    import yaml
    cfg = yaml.safe_load(open(args.config))
    run_id = f"{cfg['run']['run_id']}_s{args.seed}" + \
        (f"_{args.run_tag}" if args.run_tag else "") + \
        ("_smoke" if args.smoke else "")
    out_dir = REPO_ROOT / "work/experiments" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = out_dir / "ckpt.pt"

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    torch.use_deterministic_algorithms(False)

    roles = build_roles()
    task = cfg["data"]["task"]
    tcfg = TASKS[task]
    ct = args.cells_train.split(",") if args.cells_train else None
    ce = args.cells_test.split(",") if args.cells_test else None
    train_items = samples_for_task(task, "train", roles, cells_override=ct)
    val_items = samples_for_task(task, "validation", roles)
    test_items = samples_for_task(task, "test", roles, cells_override=ce)
    holdout_items = []  # Track C is leave-one-region-out via region_task_cells
    if args.smoke:
        train_items, val_items = train_items[:2], val_items[:1]
        test_items, holdout_items = test_items[:1], []

    print(f"run={run_id} task={task} train={len(train_items)} "
          f"val={len(val_items)} test={len(test_items)} "
          f"holdout={len(holdout_items)} device={DEVICE} gpu={gpu_snapshot()}")

    # train-only statistics
    stats_path = out_dir / "train_band_stats.json"
    if stats_path.exists():
        stats = json.load(open(stats_path))
    else:
        train_samples = [load_sample(i["cell_id"], i["product_id"],
                                     i["source_key"], i["region"])
                         for i in train_items]
        stats = compute_band_statistics(train_samples)
        json.dump(stats, open(stats_path, "w"), indent=1)
    in_channels = None
    # band count from a probe sample
    probe = load_sample(train_items[0]["cell_id"], train_items[0]["product_id"],
                        train_items[0]["source_key"],
                        train_items[0]["region"])
    in_channels = probe.x.shape[0]

    model = make_model(cfg["model"]["type"], in_channels, args.seed,
                       cfg["model"].get("variant"))
    model = model.to(DEVICE)
    params = count_parameters(model)

    opt = torch.optim.AdamW(model.parameters(),
                            lr=cfg["training"]["lr"],
                            weight_decay=cfg["training"]["weight_decay"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt, T_max=cfg["training"]["max_epochs"])
    scaler = torch.amp.GradScaler(enabled=DEVICE.type == "cuda")

    # defaults for fields normally supplied via configs/_common.yaml merge
    tcfg_run = cfg.setdefault("training", {})
    tcfg_run.setdefault("early_stop_patience", 10)
    tcfg_run.setdefault("weight_decay", 0.0001)
    tcfg_run.setdefault("batch_size", 4)
    cfg.setdefault("evaluation", {}).setdefault("threshold", 0.5)

    start_epoch, best_val, patience_left = 0, -1.0, tcfg_run["early_stop_patience"]
    if args.resume and Path(args.resume).exists():
        ck = torch.load(args.resume, map_location=DEVICE, weights_only=False)
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["opt"])
        sched.load_state_dict(ck["sched"])
        start_epoch = ck["epoch"] + 1
        best_val = ck["best_val"]
        patience_left = ck["patience_left"]
        print(f"resumed from {args.resume} at epoch {start_epoch}")

    train_ds = CellDataset(train_items, stats,
                           pad_hw=common_pad_target(train_items + val_items
                                                    + test_items),
                           augment=True)
    val_ds = CellDataset(val_items, stats, pad_hw=train_ds.pad_hw)
    test_ds = CellDataset(test_items, stats, pad_hw=train_ds.pad_hw)
    max_batches = args.max_train_batches
    # common padded grid enables batch>1 (BatchNorm requirement)
    bs = 2

    pos_weight = compute_pos_weight(train_items)
    print(f"class rebalancing pos_weight (train-pool only): {pos_weight:.1f}")

    history = []
    for epoch in range(start_epoch, cfg["training"]["max_epochs"]):
        model.train()
        t0 = time.time()
        losses = []
        loader = DataLoader(train_ds, batch_size=bs,
                            shuffle=True, num_workers=2,
                            drop_last=True)  # BN requires batch>1
        for bi, (x, label, valid, _, _, _) in enumerate(loader):
            if max_batches and bi >= max_batches:
                break
            x, label, valid = x.to(DEVICE), label.to(DEVICE), valid.to(DEVICE)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(DEVICE.type, enabled=DEVICE.type == "cuda"):
                logits = model(x).squeeze(1)
                loss = loss_fn(logits, label, valid, pos_weight)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            scaler.step(opt)
            scaler.update()
            losses.append(float(loss.detach()))
        sched.step()

        val_rows = evaluate_split(model, val_ds, "validation",
                                  cfg["evaluation"]["threshold"], None)
        val_iou = float(np.mean([r["iou"] for r in val_rows
                                 if r["iou"] is not None and np.isfinite(r["iou"])])) \
            if val_rows else float("nan")
        history.append({"epoch": epoch, "train_loss_mean": float(np.mean(losses)),
                        "val_iou": val_iou, "sec": round(time.time() - t0, 1)})
        print(f"epoch {epoch}: loss={np.mean(losses):.4f} val_iou={val_iou:.4f}")

        if val_iou > best_val:
            best_val, patience_left = val_iou, cfg["training"]["early_stop_patience"]
            torch.save({"model": copy.deepcopy(model.state_dict()),
                        "opt": opt.state_dict(), "sched": sched.state_dict(),
                        "epoch": epoch, "best_val": best_val,
                        "patience_left": patience_left, "config": cfg,
                        "seed": args.seed, "task": task,
                        "stats_sha": hashlib.sha256(
                            json.dumps(stats, sort_keys=True).encode()).hexdigest()},
                       ckpt_path)
        else:
            patience_left -= 1
            if patience_left <= 0:
                print(f"early stop at epoch {epoch} (best val_iou={best_val:.4f})")
                break

    # final evaluation: validation (threshold frozen), then test once
    ck = torch.load(ckpt_path, map_location=DEVICE, weights_only=False)
    model.load_state_dict(ck["model"])
    grid_cache: dict = {}
    val_rows = evaluate_split(model, val_ds, "validation",
                              cfg["evaluation"]["threshold"], None, grid_cache)
    val_ious = [r["iou"] for r in val_rows
                if r["iou"] is not None and np.isfinite(r["iou"])]
    frozen_threshold = cfg["evaluation"]["threshold"]
    if val_ious:
        # threshold sweep on VALIDATION probabilities only (never test)
        probs_cache = []
        loader = DataLoader(val_ds, batch_size=1, num_workers=2)
        for x, label, valid, hw, cell_ids, pids in loader:
            prob_full = predict_proba(model, x.to(DEVICE), DEVICE)[0]
            H, W = [int(v) for v in hw.flatten().tolist()]
            probs_cache.append((prob_full[:H, :W],
                                label[0, :H, :W].numpy(),
                                (valid[0, :H, :W].numpy() > 0.5)
                                & (label[0, :H, :W].numpy() >= 0)))
        best_iou = float(np.mean(val_ious))
        for t in np.arange(0.3, 0.71, 0.05):
            ious = [per_cell_metrics(p, l, m, threshold=float(t))["iou"]
                    for p, l, m in probs_cache]
            ious = [v for v in ious if v is not None and np.isfinite(v)]
            if ious and np.mean(ious) > best_iou:
                best_iou, frozen_threshold = float(np.mean(ious)), float(t)
        print(f"frozen threshold (validation): {frozen_threshold}")

    pred_dir = out_dir / "predictions"
    test_rows = evaluate_split(model, test_ds, "test", frozen_threshold,
                               pred_dir, grid_cache)
    hold_rows = []  # Track C runs are separate leave-one-region-out jobs

    summary = {
        "run_id": run_id, "task": task, "seed": args.seed, "smoke": args.smoke,
        "model": cfg["model"], "params": params, "gpu": gpu_snapshot(),
        "cells_train": ct, "cells_test": ce,
        "track_c_leave_one_region_out": bool(ct is not None),
        "git_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip(),
        "config_sha256": hashlib.sha256(open(args.config, "rb").read()).hexdigest(),
        "frozen_threshold": frozen_threshold,
        "best_val_iou": best_val,
        "pos_weight_train_pool": pos_weight,
        "pad_hw": list(train_ds.pad_hw),
        "validation": val_rows, "test": test_rows,
        "cross_region_holdout": hold_rows,
        "history": history,
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "result_class": "SILVER-SUPERVISED",
    }
    json.dump(summary, open(out_dir / "summary.json", "w"), indent=1)
    print(json.dumps({"run_id": run_id,
                      "test_iou_mean": float(np.mean([
                          r["iou"] for r in test_rows
                          if r["iou"] is not None and np.isfinite(r["iou"])]))
                      if test_rows else None,
                      "holdout_iou_mean": float(np.mean([
                          r["iou"] for r in hold_rows
                          if r["iou"] is not None and np.isfinite(r["iou"])]))
                      if hold_rows else None}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
