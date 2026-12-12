#!/usr/bin/env python3
"""Phase V workstream C2: label-noise-aware supervision-design comparison.

Bounded round ON THE EXISTING pilot83 data (no new data, nothing re-split):
  - Pool/holdout/val: identical to the V2 baseline matrix harness
    (phase3_v2_baseline.py) — the fixed-holdout scaling universe
    (freeze sha256 0a064242…, 82 cells) MINUS the 16 frozen holdout cells;
    recipe = U-Net(resnet18) / balanced sampling / train-pool-only stats,
    dual head CMSA+GEODATA_2020 where applicable, threshold frozen per run
    on the P2 val sweep (0.30–0.70), holdout also reported at thr=0.5.
  - Seeds 42/17/2026 (n=3: report spreads, claim "no variant
    distinguishable" rather than ranking wins — Phase IV showed seed noise
    dominates with 3.2–4.9x within-variant spread at n=5).

Variants (all same recipe; only supervision design changes):
  C2_dualhead       anchor: exact V2S_dualhead recipe (reproduction of the
                    existing dualhead run, must match V2 baseline row
                    ~within noise).
  C2_conf_weight    dual head + per-pixel target weight w = (number of the
                    10 label sources whose binary mask equals the training
                    target at that pixel) / 10, from the frozen pilot83
                    label supports mapped to the 30 m grid via the existing
                    adapter conventions (identical grids per cell).
  C2_disagree_mask  dual head + pixels where source agreement < 5/10 are
                    EXCLUDED from the loss (mask, not relabel).
  C2_soft           single head, soft target = pixel-wise mean positive
                    fraction across the modern sources (geodata-1990 era
                    row EXCLUDED -> 9 sources) instead of binary; loss =
                    BCE with the bce_w pos_weight convention generalized
                    to soft targets (w = t*pw + (1-t)).

Out of scope for this bounded round (recorded, not run): multi-head-per-
source (one head per label source) and latent-supervision variants — both
need head-count/representation changes that would confound the supervision
comparison with architecture changes, and the Phase IV finding (seed noise
dominates at this data scale) gives no power to detect their effect at
n=3. They are deferred to a larger-data round (Workstream I).

Usage:
  python phase5_c2_supervision.py --stage run [--variants ...] [--seeds ...]
  python phase5_c2_supervision.py --stage collect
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
import torch.nn.functional as F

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
EXP = REPO / "work/experiments_phase3/c2_supervision"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "C2_SUPERVISION_DESIGN_RESULTS.csv"
SUPPORTS_CSV = REPO / "datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv"
DISAGREEMENT_JSON = HERE / "phase2" / "PILOT83_LABEL_DISAGREEMENT_V1.json"
DECOMPOSITION_JSON = HERE / "phase2" / "LABEL_DISAGREEMENT_DECOMPOSITION_V1.json"
# provenance anchors copied from the V2 baseline matrix run configs
V2_ANCHOR = REPO / "work/experiments_phase3/v2_baseline/V2S_dualhead_s42/summary.json"

DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
THRS = [round(0.30 + 0.05 * i, 2) for i in range(9)]
SEEDS = [42, 17, 2026]
VARIANTS = ["C2_dualhead", "C2_conf_weight", "C2_disagree_mask", "C2_soft"]
DUAL = {"C2_dualhead", "C2_conf_weight", "C2_disagree_mask"}

# the 10 label sources of the frozen supports matrix (all landed on every
# training cell, panel and pilot legs alike, on the shared 30 m grid)
SUPPORT_FILES = [
    ("geodata-1990", "GEODATA_1990_30m.tif", "GEODATA"),
    ("geodata-2000", "GEODATA_2000_30m.tif", "GEODATA"),
    ("geodata-2015", "GEODATA_2015_30m.tif", "GEODATA"),
    ("geodata-2020", "GEODATA_2020_30m.tif", "GEODATA"),
    ("cmsa-2017", "CMSA_2017_30m.tif", "CMSA"),
    ("cmsa-2018", "CMSA_2018_30m.tif", "CMSA"),
    ("cmsa-2019", "CMSA_2019_30m.tif", "CMSA"),
    ("cmsa-2020", "CMSA_2020_30m.tif", "CMSA"),
    ("cmsa-2021", "CMSA_2021_30m.tif", "CMSA"),
    ("cmssm-2020", "CM-SSM_2020_30m.tif", "CM-SSM"),
]
SOFT_EXCLUDE = {"geodata-1990"}       # era row excluded from soft target
AGREE_DENOM = len(SUPPORT_FILES)      # 10
DISAGREE_MASK_THR = 5                 # exclude pixels with agreement < 5/10


class DualHead(torch.nn.Module):
    """Shared smp.UNet encoder-decoder with two segmentation heads
    (identical to phase3_v2_baseline.DualHead)."""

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


def read_support_on_grid(path, grid):
    """Label support (band1 fraction avg, band2 occ nearest) on the cell's
    analysis grid — same adapter conventions as
    dataset.read_label_on_grid / pilot_data.read_pilot_label_on_grid."""
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    import rasterio
    H, W = grid["height"], grid["width"]
    with rasterio.open(path) as src:
        fraction = np.full((H, W), np.nan, dtype=np.float32)
        reproject(
            rasterio.band(src, 1), fraction,
            dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
            resampling=Resampling.average, dst_dtype=np.float32,
            src_nodata=float("nan"), dst_nodata=np.nan,
        )
        occ = np.full((H, W), ds.UNKNOWN, dtype=np.uint8)
        reproject(
            rasterio.band(src, 2), occ,
            dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
            resampling=Resampling.nearest, dst_dtype=np.uint8,
        )
    return fraction, occ


_SUP_CACHE: dict[str, dict] = {}


def supervision_maps(cell_id):
    """Per-cell supervision maps, cached (label grids are product-
    independent within a cell):
      agree_a / agree_b  int8 count 0..10 — sources agreeing with the
                         CMSA_2020 / GEODATA_2020 binary target where that
                         target is binary-valid;
      soft / soft_valid  float mean positive fraction over the 9 modern
                         sources (geodata-1990 excluded), valid where >=1
                         source has a finite fraction.
    """
    if cell_id in _SUP_CACHE:
        return _SUP_CACHE[cell_id]
    pilot = cell_id in fhs_pilot_ids()
    short = cell_id.removeprefix("CNA10K-")
    grid = (pd_.pilot_analysis_grid_for_cell(cell_id) if pilot
            else ds.analysis_grid_for_cell(cell_id))
    sdir = (pd_.PILOT_LABELS_DIR / short if pilot
            else ds.LABELS_DIR / short)
    ca, va = cell_masks(cell_id, "CMSA_2020")
    cb, vb = cell_masks(cell_id, "GEODATA_2020")
    agree_a = np.zeros(grid["height"] * grid["width"], np.int16)
    agree_b = np.zeros_like(agree_a)
    soft_sum = np.zeros_like(agree_a, np.float32)
    soft_cnt = np.zeros_like(agree_a, np.float32)
    for name, fname, family in SUPPORT_FILES:
        frac, occ = read_support_on_grid(sdir / fname, grid)
        lab, valid = ds.binary_label(frac, occ, family)
        agree_a += ((lab == ca) & valid & va).ravel().astype(np.int16)
        agree_b += ((lab == cb) & valid & vb).ravel().astype(np.int16)
        if name not in SOFT_EXCLUDE:
            fin = np.isfinite(frac).ravel()
            soft_sum += np.nan_to_num(frac, nan=0.0).ravel() * fin
            soft_cnt += fin
    shape = (grid["height"], grid["width"])
    doc = {
        "agree_a": agree_a.reshape(shape),
        "agree_b": agree_b.reshape(shape),
        "soft": np.where(soft_cnt > 0, soft_sum / np.maximum(soft_cnt, 1),
                         0.0).reshape(shape).astype(np.float32),
        "soft_valid": (soft_cnt > 0).reshape(shape),
        "n_sources": len(SUPPORT_FILES),
    }
    _SUP_CACHE[cell_id] = doc
    return doc


def c2_bce_weighted(logits, y, valid, pw, w_px):
    """Weighted BCE with per-pixel weight w_px (conf-weight variant);
    denominator = n_valid so the loss scale matches loss_value('bce_w')."""
    m = (y >= 0) & (valid > 0.5)
    if not m.any():
        return logits.sum() * 0.0
    z = logits[m]
    yt = torch.clamp(y[m], min=0.0)
    bce = F.binary_cross_entropy_with_logits(z, yt, reduction="none")
    w = (yt * pw + (1 - yt)) * torch.clamp(w_px[m], min=0.0)
    return (bce * w).sum() / m.sum().float()


def c2_bce_soft(logits, y_soft, valid, pw):
    """BCE on soft targets with the bce_w pos_weight convention
    generalized to soft targets (w = t*pw + (1-t)); denominator = n_valid."""
    m = (y_soft >= 0) & (valid > 0.5)
    if not m.any():
        return logits.sum() * 0.0
    z = logits[m]
    t = torch.clamp(y_soft[m], min=0.0, max=1.0)
    bce = F.binary_cross_entropy_with_logits(z, t, reduction="none")
    w = t * pw + (1 - t)
    return (bce * w).sum() / m.sum().float()


_UNIVERSE = None


def build_universe_cached():
    global _UNIVERSE
    if _UNIVERSE is None:
        _UNIVERSE = fhs.build_universe()
    return _UNIVERSE


def run_variant(variant, seed, max_epochs=40, patience=8):
    run_id = f"{variant}_s{seed}"
    done = EXP / run_id / "summary.json"
    if done.exists():
        print("resumed", run_id, flush=True)
        return
    t0 = time.time()
    universe, pos_items, pilot_items, val_pos_items = build_universe_cached()
    doc = fhs.freeze_holdout(universe, val_pos_items)
    holdout = set(doc["holdout_cells"])
    all_items = pos_items + pilot_items
    tr_items = [i for i in all_items if i["cell_id"] not in holdout]
    hold_items = [i for i in all_items if i["cell_id"] in holdout]

    # provenance: dataset/split/freeze checksums must equal the V2 matrix
    v2 = json.load(open(V2_ANCHOR))
    d_ck = fhs.dataset_checksum(tr_items)
    s_ck = split_checksum(tr_items)
    assert doc["freeze_sha256"] == v2["freeze_sha256"], \
        "holdout freeze changed vs V2 matrix"
    assert d_ck == v2["dataset_checksum"], "dataset checksum differs from V2"
    assert s_ck == v2["split_checksum"], "split checksum differs from V2"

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

    def pad_w(map2d):
        t = torch.from_numpy(map2d.astype(np.float32).copy())
        return torch.nn.functional.pad(
            t, (0, pad_hw[1] - map2d.shape[1], 0, pad_hw[0] - map2d.shape[0]),
            value=0.0)

    def pad_ignore(map2d):
        t = torch.from_numpy(map2d.astype(np.float32).copy())
        return torch.nn.functional.pad(
            t, (0, pad_hw[1] - map2d.shape[1], 0, pad_hw[0] - map2d.shape[0]),
            value=-1.0)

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
        sm = supervision_maps(s.cell_id)
        extra = {}
        if variant == "C2_conf_weight":
            extra["wa"] = sm["agree_a"] / float(AGREE_DENOM)
            extra["wb"] = sm["agree_b"] / float(AGREE_DENOM)
        elif variant == "C2_disagree_mask":
            extra["ma"] = (sm["agree_a"] >= DISAGREE_MASK_THR).astype(
                np.float32)
            extra["mb"] = (sm["agree_b"] >= DISAGREE_MASK_THR).astype(
                np.float32)
        return x, ya, va.astype(np.float32), yb, vb.astype(np.float32), extra

    def prep_soft(s):
        x, y, v = prep_single(s)
        sm = supervision_maps(s.cell_id)
        t = np.where(sm["soft_valid"], sm["soft"], -1.0).astype(np.float32)
        return x, t, v

    PRE = ([prep_soft(s) for s in samples] if variant == "C2_soft"
           else [prep_dual(s) for s in samples])

    # per-variant supervision-domain statistics (seed-independent, pooled
    # over the training pool) — recorded for the analysis section
    sup_stats = {}
    if variant in DUAL:
        for tag, yi, vi in (("a", 1, 2), ("b", 3, 4)):
            dom = [(p[yi] >= 0) & (p[vi] > 0.5) for p in PRE]
            st = {"n_supervised_px":
                  int(sum(int(d.sum()) for d in dom))}
            if variant == "C2_conf_weight":
                st["mean_weight"] = float(np.mean(
                    [p[5]["w" + tag][d].mean()
                     for p, d in zip(PRE, dom) if d.any()]))
                st["pct_weight_lt_0.5"] = float(np.mean(
                    [(p[5]["w" + tag][d] < 0.5).mean()
                     for p, d in zip(PRE, dom) if d.any()]))
            if variant == "C2_disagree_mask":
                st["pct_masked_out"] = float(np.mean(
                    [1.0 - p[5]["m" + tag][d].mean()
                     for p, d in zip(PRE, dom) if d.any()]))
            sup_stats["head_" + tag] = st
    else:
        soft_dom = [(p[1] >= 0) & (p[2] > 0.5) for p in PRE]
        sup_stats = {
            "n_soft_px": int(sum(int(d.sum()) for d in soft_dom)),
            "mean_soft_target": float(np.mean(
                [p[1][d].mean() for p, d in zip(PRE, soft_dom) if d.any()])),
            "pct_soft_ge_0.5": float(np.mean(
                [(p[1][d] >= 0.5).mean()
                 for p, d in zip(PRE, soft_dom) if d.any()])),
        }

    def pad_x(x):
        return torch.nn.functional.pad(
            torch.from_numpy(x.copy()),
            (0, pad_hw[1] - x.shape[2], 0, pad_hw[0] - x.shape[1]),
            mode="reflect")

    torch.manual_seed(seed); np.random.seed(seed)
    n_ch = samples[0].x.shape[0]
    model = (DualHead(n_ch, seed) if variant in DUAL
             else make_model("unet", n_ch, seed)).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    # pos_weight over the supervision domain (either head for dual;
    # CMSA binary domain for soft — same convention as V2S_bce_w)
    if variant in DUAL:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()
                        + ((p[3] == 1) & (p[4] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()
                        + ((p[3] == 0) & (p[4] > 0.5)).sum()) for p in PRE)
    else:
        n_pos = sum(int(((s.label == 1) & s.eval_mask).sum()) for s in samples)
        n_neg = sum(int(((s.label == 0) & s.eval_mask).sum()) for s in samples)
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0

    # balanced sampling: observation positive under EITHER supervision
    # (soft: any pixel with soft target >= 0.5)
    if variant in DUAL:
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()
                       or ((p[3] == 1) & (p[4] > 0.5)).any()) for p in PRE]
    else:
        is_pos = [bool((p[1][(p[1] >= 0) & (p[2] > 0.5)] >= 0.5).any())
                  for p in PRE]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    k = min(len(pos_i), len(neg_i))

    def item_loss(i):
        if variant in DUAL:
            x, ya, va, yb, vb, extra = PRE[i]
            x_in = pad_x(x)[None].to(DEVICE)
            yat = torch.nn.functional.pad(
                torch.from_numpy(ya.copy()),
                (0, pad_hw[1] - ya.shape[1], 0, pad_hw[0] - ya.shape[0]),
                value=-1.0)
            vat = torch.nn.functional.pad(
                torch.from_numpy(va.copy()),
                (0, pad_hw[1] - va.shape[1], 0, pad_hw[0] - va.shape[0]),
                value=0.0)
            ybt = torch.nn.functional.pad(
                torch.from_numpy(yb.copy()),
                (0, pad_hw[1] - yb.shape[1], 0, pad_hw[0] - yb.shape[0]),
                value=-1.0)
            vbt = torch.nn.functional.pad(
                torch.from_numpy(vb.copy()),
                (0, pad_hw[1] - vb.shape[1], 0, pad_hw[0] - vb.shape[0]),
                value=0.0)
            la = model(x_in, "a").squeeze(1).squeeze(0)
            lb = model(x_in, "b").squeeze(1).squeeze(0)
            if variant == "C2_conf_weight":
                wat = pad_w(extra["wa"]).to(DEVICE)
                wbt = pad_w(extra["wb"]).to(DEVICE)
                return (c2_bce_weighted(la, yat.to(DEVICE), vat.to(DEVICE),
                                        pw, wat)
                        + c2_bce_weighted(lb, ybt.to(DEVICE), vbt.to(DEVICE),
                                          pw, wbt)) / 2
            if variant == "C2_disagree_mask":
                mat = pad_w(extra["ma"]).to(DEVICE)
                mbt = pad_w(extra["mb"]).to(DEVICE)
                return (loss_value("bce_w", la, yat.to(DEVICE),
                                   vat.to(DEVICE) * mat, pw)
                        + loss_value("bce_w", lb, ybt.to(DEVICE),
                                     vbt.to(DEVICE) * mbt, pw)) / 2
            return (loss_value("bce_w", la, yat.to(DEVICE), vat.to(DEVICE), pw)
                    + loss_value("bce_w", lb, ybt.to(DEVICE), vbt.to(DEVICE),
                                 pw)) / 2
        x, t, v = PRE[i]
        x_in = pad_x(x)[None].to(DEVICE)
        tt = pad_ignore(t).to(DEVICE)
        vt = torch.nn.functional.pad(
            torch.from_numpy(v.copy()),
            (0, pad_hw[1] - v.shape[1], 0, pad_hw[0] - v.shape[0]),
            value=0.0).to(DEVICE)
        logits = model(x_in).squeeze(1).squeeze(0)
        return c2_bce_soft(logits, tt, vt, pw)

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
                l = item_loss(i)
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
        "run_id": run_id, "stage": "phase5_c2_supervision", "variant": variant,
        "seed": seed, "task": fhs.TASK, "source_key": fhs.SOURCE_KEY,
        "freeze_sha256": doc["freeze_sha256"],
        "n_train_cells": len({i["cell_id"] for i in tr_items}),
        "n_train_items": len(tr_items),
        "holdout_cells": sorted(holdout),
        "n_train_pos_px": n_pos, "n_train_neg_px": n_neg, "pos_weight": pw,
        "supervision": {
            "supports_csv": str(SUPPORTS_CSV.relative_to(REPO)),
            "disagreement_json": str(DISAGREEMENT_JSON.relative_to(REPO)),
            "decomposition_json": str(DECOMPOSITION_JSON.relative_to(REPO)),
            "n_sources": AGREE_DENOM,
            "source_files": [f[1] for f in SUPPORT_FILES],
            "conf_weight_definition":
                "per-pixel weight = (# of 10 sources whose binary mask "
                "equals the training target where target binary-valid) / 10",
            "disagree_mask_rule":
                "exclude pixels with agreement < 5/10 from the loss "
                "(mask, not relabel)",
            "soft_definition":
                "soft target = pixel-wise mean positive fraction over the "
                "9 modern sources (geodata-1990 excluded); loss = BCE with "
                "w = t*pw + (1-t)",
            "soft_excluded_sources": sorted(SOFT_EXCLUDE),
            "out_of_scope_note":
                "multi-head-per-source and latent supervision deferred "
                "(architecture confound; no power at n=3, see Phase IV)",
            "pool_stats": sup_stats,
        },
        "config_provenance": {
            "anchor_run": str(V2_ANCHOR.relative_to(REPO)),
            "dataset_checksum": d_ck,
            "split_checksum": s_ck,
            "checksums_verified_vs_v2": True,
        },
        "best_val_poscell_iou": best_val, "val_thr_frozen": best_thr,
        "holdout_pooled_iou": hold_pooled,
        "holdout_pooled_iou_thr05": hold_pooled_05,
        "holdout_per_cell_iou": hold_per_cell,
        "epochs_run": len(history), "git_sha": fhs.git_sha(),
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
            run_dir = str((EXP / f"{variant}_s{seed}").relative_to(REPO))
            if not p.exists():
                rows.append({"variant": variant, "seed": seed,
                             "holdout_iou": "", "val_iou": "",
                             "thr_frozen": "", "run_dir": run_dir,
                             "holdout_iou_thr05": "", "status": "NOT_RUN"})
                continue
            s = json.load(open(p))
            rows.append({"variant": variant, "seed": s["seed"],
                         "holdout_iou": s["holdout_pooled_iou"],
                         "val_iou": s["best_val_poscell_iou"],
                         "thr_frozen": s["val_thr_frozen"],
                         "run_dir": run_dir,
                         "holdout_iou_thr05": s["holdout_pooled_iou_thr05"],
                         "status": "OK"})
    with open(OUT, "w", newline="") as f:
        fieldnames = ["variant", "seed", "holdout_iou", "val_iou",
                      "thr_frozen", "run_dir", "holdout_iou_thr05", "status"]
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
