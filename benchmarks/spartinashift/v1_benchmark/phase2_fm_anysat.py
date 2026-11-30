#!/usr/bin/env python3
"""Phase II P1-B FM01: AnySat (official torch.hub implementation).

Official source: github.com/gastruc/AnySat (MIT). Loaded with
flash_attn=False (official hubconf argument; official built-in
non-flash attention fallback is used because flash-attn cannot be
installed for torch 2.13 + nvcc 11.5 — recorded in the compatibility
matrix; the fallback is mathematically the same attention).

Input-compatibility decisions (recorded, not hidden):
- s1-asc modality: VV/VH 2-channel — FULLY compatible with our S1 VV/VH.
  Our 30 m grid is nearest-upsampled x3 to the nominal 10 m pixel grid so
  the "extent x resolution" invariant holds; each 10 m px replicates one
  30 m observation (documented degradation of effective resolution).
- s2 modality: expects 10 bands; we landed 4 (B2,B3,B4,B8). Missing 6
  bands are zero-filled AFTER our train-pool normalization — DEGRADED
  input, metrics reported as such.
- Single-date input (T=1) with DOY dates tensor from the product metadata.
- Frozen encoder only in this script: (1) linear probe (sklearn, sampled
  pixels), (2) 2-layer conv segmentation head (torch, positive-bearing
  cells). No parameter-efficient finetuning yet.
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

from dataset import load_sample
from tasks import build_roles, samples_for_task

REPO_ROOT = Path(__file__).resolve().parents[3]
PHASE2 = HERE / "phase2"
EXP2 = REPO_ROOT / "work/experiments_phase2"
TASK = "ID_S2_CMSA2020"
DEVICE = torch.device(os.environ.get("SPARTINA_DEVICE", "cuda:0")) \
    if torch.cuda.is_available() else torch.device("cpu")
UP = 3  # 30 m -> nominal 10 m grid factor
TILE_PX = 96  # 10 m px per tile -> 32x32 patches of 30 m (1024 patches)
PATCH_M = 30  # anysat patch_size (m) = one 30 m analysis pixel


def git_sha():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
                                   text=True).strip()


def load_anysat(pretrained: bool = True):
    # our repo's models.py shadows AnySat's `models` package — strip local
    # sys.path entries and module cache while torch.hub loads the repo
    # NOTE: `anysat` hub entrypoint defaults to pretrained=False — the Phase II
    # FM01 runs omitted this flag and therefore ran a RANDOM-initialized
    # encoder (integrity finding PHASE_II_INTEGRITY_CLOSURE item 5). All
    # reruns must pass pretrained=True.
    here = str(HERE)
    saved = [p for p in sys.path if os.path.abspath(p or ".") == here]
    for p in saved:
        sys.path.remove(p)
    saved_mods = {k: sys.modules.pop(k) for k in list(sys.modules)
                  if k == "models" or k.startswith("models.")}
    try:
        m = torch.hub.load("gastruc/AnySat", "anysat", flash_attn=False,
                           trust_repo=True, skip_validation=True,
                           pretrained=pretrained)
    finally:
        sys.path.extend(saved)
        sys.modules.update(saved_mods)
    m = m.to(DEVICE).eval()
    for p in m.parameters():
        p.requires_grad_(False)
    return m


@torch.no_grad()
def extract_features(model, s, variant: str, stats: dict) -> np.ndarray:
    """Frozen per-30m-px features [D, H, W] fp16 for one observation.

    variant: 's1_asc' | 's2_degraded' | 'fusion'
    """
    H, W = s.label.shape
    # normalize per band with train-pool stats, then NaN->0
    x = s.x.copy()
    for i, name in enumerate(s.band_names):
        st = stats[name]
        m = np.isfinite(x[i])
        x[i, m] = (x[i, m] - st["mean"]) / st["std"]
    x[:, ~s.valid] = 0.0
    x = np.nan_to_num(x, nan=0.0)

    # upsample to nominal 10 m grid (nearest = pixel replication)
    xu = np.repeat(np.repeat(x, UP, axis=1), UP, axis=2)
    valid_u = np.repeat(np.repeat(s.valid, UP, axis=0), UP, axis=1)

    doy = 274  # early-October nominal DOY; single-date input
    dates = torch.tensor([doy], dtype=torch.long, device=DEVICE)

    feats = np.zeros((768, H, W), dtype=np.float16)  # AnySat base D=768
    D = None
    n_tiles = 0
    t0 = time.time()
    for ty in range(0, H * UP, TILE_PX):
        for tx in range(0, W * UP, TILE_PX):
            ty2, tx2 = min(ty + TILE_PX, H * UP), min(tx + TILE_PX, W * UP)
            h, w = ty2 - ty, tx2 - tx
            if h == 0 or w == 0:
                continue
            data = {}
            # AnySat requires square inputs: reflect-pad the tile to
            # TILE_PX x TILE_PX, crop the returned patch map afterwards
            def sq(arr_ch):
                t = np.zeros((arr_ch.shape[0], TILE_PX, TILE_PX),
                             dtype=np.float32)
                t[:, :h, :w] = arr_ch[:, :h, :w]
                return t
            # band layout: s2 4 bands first; S1 VV/VH last (fusion samples)
            if variant in ("s1_asc", "fusion"):
                s1_src = xu[-2:] if variant == "fusion" else xu
                s1 = torch.from_numpy(sq(s1_src[:, ty:ty2, tx:tx2].copy()))[
                    None, None].to(DEVICE)
                data["s1-asc"] = s1
                data["s1-asc_dates"] = dates.clone()
            if variant in ("s2_degraded", "fusion"):
                bands10 = np.zeros((10, TILE_PX, TILE_PX), dtype=np.float32)
                # our 4 bands -> AnySat s2 slots 0,1,2,6 (B2,B3,B4,B8)
                slots = {"B2": 0, "B3": 1, "B4": 2, "B8": 6}
                for i, name in enumerate(s.band_names):
                    if name in slots:
                        bands10[slots[name], :h, :w] = \
                            xu[i, ty:ty2, tx:tx2]
                data["s2"] = torch.from_numpy(bands10)[None, None].to(DEVICE)
                data["s2_dates"] = dates.clone()
            with torch.autocast(DEVICE.type, enabled=DEVICE.type == "cuda"):
                out = model(data, patch_size=PATCH_M, output="patch")
            out = out.float().cpu()
            # out: [1, gh, gw, D] channel-last -> [D, gh, gw]
            f = out[0].float().permute(2, 0, 1).cpu().numpy()
            D = f.shape[0]
            gh = min(TILE_PX // UP, -(-h // UP))
            gw = min(TILE_PX // UP, -(-w // UP))
            f = f[:, :gh, :gw]
            oy, ox = ty // UP, tx // UP
            feats[:, oy:oy + gh, ox:ox + gw] = f.astype(np.float16)
            n_tiles += 1
    print(f"  features {variant}: {D}ch {H}x{W} tiles={n_tiles} "
          f"{time.time()-t0:.0f}s", flush=True)
    return feats


def pool_confusion(rows):
    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    return {"pooled_tp": tp, "pooled_fp": fp, "pooled_fn": fn,
            "pooled_iou": tp / (tp + fp + fn) if (tp + fp + fn) else None}


def eval_prob(prob, s, threshold=0.5):
    from evaluate import per_cell_metrics
    mask = s.eval_mask
    lab = s.label
    return per_cell_metrics(prob, lab.astype(int), mask, threshold=threshold)


def run_variant(model, variant: str, train_items, val_items, seed=42):
    """Frozen features -> linear probe (sklearn) -> seg head (torch)."""
    from dataset import compute_band_statistics
    samples = {it["product_id"]: load_sample(it["cell_id"], it["product_id"],
                                             it["source_key"], it["region"])
               for it in train_items + val_items}
    stats = compute_band_statistics(list(samples.values()))

    rng = np.random.default_rng(seed)
    Xf, yf, cellf = [], [], []
    cache = {}
    for it in train_items + val_items:
        s = samples[it["product_id"]]
        feats = extract_features(model, s, variant, stats)
        cache[it["product_id"]] = (feats, s)
        ok = s.eval_mask & (s.label != 255)
        pos = np.argwhere(ok & (s.label == 1))
        neg = np.argwhere(ok & (s.label == 0))
        n_pos_s = min(len(pos), 20000)
        n_neg_s = min(len(neg), 20000)
        if len(pos):
            sel = pos[rng.choice(len(pos), n_pos_s, replace=False)]
            Xf.append(feats[:, sel[:, 0], sel[:, 1]].T.astype(np.float32))
            yf.append(np.ones(n_pos_s))
            cellf.extend([it["cell_id"]] * n_pos_s)
        if len(neg):
            sel = neg[rng.choice(len(neg), n_neg_s, replace=False)]
            Xf.append(feats[:, sel[:, 0], sel[:, 1]].T.astype(np.float32))
            yf.append(np.zeros(n_neg_s))
            cellf.extend([it["cell_id"]] * n_neg_s)
        del feats
    X = np.vstack(Xf)
    y = np.concatenate(yf)
    cells_arr = np.array(cellf)

    # ---- linear probe: fit on train items' pixels, eval on val cells ----
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score
    train_mask = np.isin(cells_arr,
                         [it["cell_id"] for it in train_items])
    Xtr, ytr = X[train_mask], y[train_mask]
    if len(ytr) > 200000:  # tractable lbfgs; class-balanced subsample
        r2 = np.random.default_rng(seed)
        keep = r2.choice(len(ytr), 200000, replace=False)
        Xtr, ytr = Xtr[keep], ytr[keep]
    probe = LogisticRegression(max_iter=300, class_weight="balanced",
                               random_state=seed, n_jobs=8)
    probe.fit(Xtr, ytr)
    val_rows, val_probs = [], []
    for it in val_items:
        feats, s = cache[it["product_id"]]
        ok = s.eval_mask & (s.label != 255)
        idx = np.argwhere(ok)
        p = probe.predict_proba(
            feats[:, idx[:, 0], idx[:, 1]].T.astype(np.float32))[:, 1]
        prob = np.zeros_like(s.label, dtype=np.float32)
        prob[idx[:, 0], idx[:, 1]] = p
        m = eval_prob(prob, s)
        m.update({"cell_id": it["cell_id"], "product_id": it["product_id"],
                  "n_ref_pos": int((s.label == 1).sum())})
        val_rows.append(m)
        if (s.label == 1).any():
            yp = s.label[ok]
            val_probs.append((p, yp))
    aps = [float(average_precision_score(yp, p)) for p, yp in val_probs]
    pc = pool_confusion(val_rows)

    # ---- seg head: 2-layer conv on frozen features (positive cells) ----
    # pre-load feature tensors on GPU as fp16 (cast per forward): avoids
    # re-converting ~456 MB per observation per epoch on CPU
    torch.manual_seed(seed)
    D = cache[train_items[0]["product_id"]][0].shape[0]
    head = torch.nn.Sequential(
        torch.nn.Conv2d(D, 64, 3, padding=1), torch.nn.ReLU(),
        torch.nn.Conv2d(64, 1, 3, padding=1)).to(DEVICE)
    pos_train = [it for it in train_items if (samples[it["product_id"]].label == 1).any()]
    gpu_feats, gpu_lab, gpu_vld = {}, {}, {}
    for it in pos_train:
        feats, s = cache[it["product_id"]]
        lab = s.label.astype(np.float32)
        gpu_feats[it["product_id"]] = torch.from_numpy(feats).to(DEVICE)
        gpu_lab[it["product_id"]] = torch.from_numpy(lab)[None].to(DEVICE)
        gpu_vld[it["product_id"]] = torch.from_numpy(
            s.eval_mask.astype(np.float32))[None].to(DEVICE)
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3)
    pos_weight = torch.tensor([100.0], device=DEVICE)
    hist = []
    for ep in range(30):
        head.train()
        losses = []
        for it in pos_train:
            pid = it["product_id"]
            x = gpu_feats[pid][None].float()
            lab = gpu_lab[pid]
            vld = gpu_vld[pid]
            logits = head(x).squeeze(1)
            m = (lab >= 0) & (vld > 0.5)
            if not m.any():
                continue
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                logits[m], lab[m], pos_weight=pos_weight)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            losses.append(float(loss))
        hist.append({"epoch": ep, "loss": float(np.mean(losses))})
    del gpu_feats, gpu_lab, gpu_vld
    torch.cuda.empty_cache()
    head.eval()
    seg_val_rows = []
    with torch.no_grad():
        for it in val_items:
            feats, s = cache[it["product_id"]]
            x = torch.from_numpy(feats).to(DEVICE)[None].float()
            prob = torch.sigmoid(head(x))[0, 0].cpu().numpy()
            m = eval_prob(prob, s)
            m.update({"cell_id": it["cell_id"],
                      "product_id": it["product_id"],
                      "n_ref_pos": int((s.label == 1).sum())})
            seg_val_rows.append(m)
    spc = pool_confusion(seg_val_rows)
    return {
        "variant": variant,
        "linear_probe": {"val_rows": val_rows, "pooled": pc,
                         "val_positive_cell_AP_mean": float(np.mean(aps)) if aps else None},
        "seg_head": {"val_rows": seg_val_rows, "pooled": spc,
                     "history": hist, "epochs": len(hist)},
        "n_train_pixels_probe": int(train_mask.sum()),
        "feature_dim": D}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="s1_asc,s2_degraded")
    ap.add_argument("--pretrained", action="store_true",
                    help="load official AnySat.pth weights (REQUIRED for "
                         "valid frozen-feature results)")
    ap.add_argument("--run-suffix", default="",
                    help="suffix for output run dirs, e.g. '_pretrained'")
    a = ap.parse_args()
    roles = build_roles()
    model = load_anysat(pretrained=a.pretrained)
    # per-variant task: variant's sensor must match its task's EO family
    TASK_BY_VARIANT = {"s2_degraded": "ID_S2_CMSA2020",
                       "s1_asc": "S1_CMSA2020",
                       "fusion": "SARFUSE_CMSA2020"}
    variants = a.variants.split(",")
    ckpt = Path(torch.hub.get_dir()) / "checkpoints" / "AnySat.pth"
    ckpt_sha = hashlib.sha256(ckpt.read_bytes()).hexdigest() if ckpt.exists() else None
    out = {"git_sha": git_sha(),
           "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
           "model": "AnySat base (torch.hub gastruc/AnySat, flash_attn=False)",
           "pretrained": bool(a.pretrained),
           "checkpoint_url": "https://huggingface.co/g-astruc/AnySat/resolve/main/models/AnySat.pth",
           "checkpoint_sha256": ckpt_sha,
           "license": "MIT (code repo); weights MIT per official release",
           "task_by_variant": TASK_BY_VARIANT, "device": str(DEVICE),
           "variants": []}
    for v in variants:
        task = TASK_BY_VARIANT[v]
        print(f"=== variant {v} (task {task}) ===", flush=True)
        t0 = time.time()
        train_items = samples_for_task(task, "train", roles)
        val_items = samples_for_task(task, "validation", roles)
        res = run_variant(model, v, train_items, val_items)
        res["task"] = task
        res["wall_sec"] = round(time.time() - t0, 1)
        out["variants"].append(res)
        d = EXP2 / f"FM01_anysat{a.run_suffix}_{v}"
        d.mkdir(parents=True, exist_ok=True)
        json.dump(res, open(d / "summary.json", "w"), indent=1, default=str)
    d = EXP2 / f"FM01_anysat{a.run_suffix}"
    d.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(d / "summary.json", "w"), indent=1, default=str)
    print("saved", d / "summary.json")


if __name__ == "__main__":
    main()
