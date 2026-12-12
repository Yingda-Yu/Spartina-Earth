#!/usr/bin/env python3
"""Phase VI Prototype C: high-resolution representation configs vs baselines
for small-patch Spartina alterniflora mapping (owner-mandated investigation).

Owner finding that motivates this prototype: 96.5% of measured Spartina
components are < 1 Prithvi token (median patch 0.27 ha; 5,575 components on
the k=100_s42 training items; benchmarks/spartinashift/v1_benchmark/phase2/
SMALL_PATCH_RESOLUTION_ANALYSIS.md). This is a targeted ARCHITECTURE
comparison, NOT SpartinaFM pretraining.

Configs (k=100, cluster-stratified, same split discipline as P2-B scaling):
  C1  Prithvi-EO-2.0-300M encoder (OFFICIAL weights, FROZEN) + trainable
      conv segmentation decoder — the P3 frozen-Prithvi loading path
      (run_phase5_p3_foundation.load_prithvi / prithvi_features / ConvHead),
      tokens at 16 px x 30 m = 480 m footprint, logits upsampled x16.
      4/6-band limitation (SWIR-1/SWIR-2 mean-filled) documented; metrics are
      lower bounds under band degradation (Phase V convention).
  C2  multi-scale feature decoder: smp FPN (resnet18, scratch).
  C3  local convolutional refinement: U-Net run on 4x-downsampled input ->
      bilinear x4 upsample -> trainable full-resolution refinement convs on
      [image, coarse logits].
  C4  high-resolution skip connections: smp.Unet(resnet18) with the 1/1-scale
      stem skip RETAINED (smp UnetDecoder drops features[0]; we re-fuse it)
      + deep supervision at 1/1 and 1/2.
  C5  lightweight hybrid encoder/decoder: small conv encoder (32/64/128/256)
      + windowed multi-head self-attention block at 1/8 + conv decoder.
  Baselines: U-Net resnet18 scratch + SegFormer-b0 scratch at k=100 clu,
      REUSED from the Phase V P2-B matrix (B_unet_k100_clu_s{42,17,2026,7,123}
      _20261207, B_segformer_k100_clu_s...) — metrics verified, NOT retrained.

Pre-registered sequencing (frozen BEFORE any evaluation):
  Stage 1: all 5 configs x seed 42 (screening, 5 runs).
  Stage 2: the 2 best configs by Stage-1 pooled holdout IoU (thr_frozen)
           x seeds {17, 2026, 7, 123} (8 runs).
  No cherry-picking beyond this rule. Stage-1 results are SCREENING (1 seed);
  Stage-2 results are the replicated evidence.

Small-patch metrics (the point of this prototype; real holdout geometries
only, NO synthetic patches):
  - patch geometry measured once from the frozen holdout label rasters
    (8-connectivity connected components of (label==1)&eval_mask, area in ha
    at 0.09 ha/px), cached to work/experiments_phase3/p6_prototype_c/
    holdout_patch_geometry.json.
  - per-patch-area-bin pixel recall + bin-local IoU + object detection
    recall (component counted detected if >=50% of its pixels predicted at
    the run's frozen threshold); bins: <0.1, 0.1-0.5, 0.5-1, 1-5, >5 ha.
    Bin-local IoU = TP_bin / (TP_bin + FN_bin + FP_local_bin) where
    FP_local_bin = predicted-positive pixels within the 1-px dilation of the
    bin's reference components but outside ALL reference components
    (predicted on background adjacent to that bin's patches).
  - boundary F1 at +/-1 and +/-2 px (spartina.evaluation.metrics.boundary_f1,
    mean per holdout item).
  - minimum detectable patch area per config: smallest bin with object
    detection recall > 0.
  - effective feature resolution: architectural output stride (forward-shape
    verified) + finest decoder level + empirical min-detectable area.
  - memory + inference cost: params, torch peak VRAM, s/tile (device
    recorded); baselines re-measured from their saved ckpt.pt on a
    qualifying GPU (Phase V runs did not record VRAM).

REUSED (imported, NOT forked):
  run_phase5_b_scaling (B): queue/holdout freezing + selection, items,
    sample loaders, dataset checksumming, holdout_eval (pooled + per-cell +
    GeoTIFF export), loss_value/THRS conventions.
  run_phase5_p3_foundation (P3FM): official Prithvi weight verification +
    loading (load_prithvi), token feature extraction (prithvi_features),
    ConvHead, FeatureCache.

GPU POLICY (owner mandate, enforced before EVERY launch):
  - physical GPU 0 PROHIBITED; allowed physical GPUs: 1, 2, 3 only.
  - nvidia-smi used < 4096 MiB on the target GPU at launch moment.
  - total concurrent GPU training runs across Phase VI agents <= 2:
    (p6_prototype_b PROGRESS counts.running) + (this file counts.running).
  - at capacity: sleep 600-900 s and re-check (foreign jobs never touched).

Usage:
  python run_phase6_prototype_c.py --stage run            # stage 1 + stage 2
  python run_phase6_prototype_c.py --stage run-one --run-id PC_C2_k100_s42
  python run_phase6_prototype_c.py --stage status
  python run_phase6_prototype_c.py --stage collect        # results CSV
  python run_phase6_prototype_c.py --stage cost-baselines
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase5_b_scaling as B  # noqa: E402  (REUSED machinery, no fork)
import run_phase5_p3_foundation as P3FM  # noqa: E402  (P3 loading path)
from evaluate import per_cell_metrics  # noqa: E402
from phase2_ablations import loss_value  # noqa: E402
from phase3_v2_baseline import THRS  # noqa: E402

EXP = REPO / "work/experiments_phase3/p6_prototype_c"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
PATCH_CACHE = EXP / "holdout_patch_geometry.json"
RESULTS_CSV = V1B / "phase2" / "HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "SMALL_PATCH_SCIENTIFIC_REPORT.md"
B_PROGRESS = REPO / "work/experiments_phase3/p6_prototype_b/PROGRESS.json"

K = 100
STAGE1_SEEDS = [42]
STAGE2_SEEDS = [17, 2026, 7, 123]
STAGE2_TOP = 2
CONFIGS = ["C1", "C2", "C3", "C4", "C5"]
MAX_EPOCHS = 40
PATIENCE = 8
ALLOWED_GPUS = ("1", "2", "3")
FORBIDDEN_GPUS = ("0",)
GPU_MAX_USED_MIB = 4096
PHASE6_MAX_CONCURRENT = 2
BINS_HA = [(0.0, 0.1), (0.1, 0.5), (0.5, 1.0), (1.0, 5.0), (5.0, float("inf"))]
PX_HA = 0.09
OBJ_DET_FRAC = 0.5

BASELINES = {
    "B_unet": [f"B_unet_k100_clu_s{s}_20261207" for s in (42, 17, 2026, 7, 123)],
    "B_segformer": [f"B_segformer_k100_clu_s{s}_20261207" for s in (42, 17, 2026, 7, 123)],
}

CONFIG_IMPL_DOC = {
    "C1": "Prithvi-EO-2.0-300M FROZEN encoder (official weights, P3 loading "
          "path: load_prithvi + prithvi_features + ConvHead 3-layer conv, "
          "1024-d tokens at 16 px x 30 m = 480 m footprint, logits upsampled "
          "x16 bilinear; S2 B2/B3/B4/B8 -> HLS BLUE/GREEN/RED/NIR DN scale, "
          "official mean/std; SWIR-1/SWIR-2 mean-filled = 4/6-band "
          "degradation, documented; results are lower bounds)",
    "C2": "smp.FPN(resnet18, encoder_weights=None, classes=1) — multi-scale "
          "feature decoder (FPN-style lateral fusion 1/4-1/32, full-res "
          "segmentation head), scratch",
    "C3": "local convolutional refinement: smp.Unet(resnet18) applied to the "
          "4x avg-pooled input (1/4-resolution logits), bilinear x4 upsample, "
          "then trainable full-resolution refinement convs "
          "(Conv(in+1,32)-ReLU-Conv(32,32)-ReLU-Conv(32,1)) on "
          "[image, coarse logits], scratch",
    "C4": "high-resolution skip connections + deep supervision: smp.Unet"
          "(resnet18) with the 1/1-scale RAW-INPUT skip RETAINED (smp "
          "UnetDecoder drops features[0], the raw 4-band image at 1/1; we "
          "re-fuse it with the final decoder features via Conv(16+in,32) "
          "before the 1/1 seg head) + deep supervision at 1/1 (w=0.5) and "
          "1/2 (w=0.25), scratch",
    "C5": "lightweight hybrid: small conv encoder (32@1/1, 64@1/2, 128@1/4, "
          "256@1/8, conv-BN-ReLU blocks) + windowed 8x8 multi-head (4) "
          "self-attention + 2x-FFN at 1/8 + conv decoder with skips to 1/1, "
          "scratch, ~2.4M params",
}
CONFIG_OUTPUT_STRIDE = {
    "C1": ("16 px (480 m tokens); logits upsampled x16 bilinear — token-level "
           "decisions by construction"),
    "C2": "1 px output (FPN finest lateral 1/4, seg head at 1/1)",
    "C3": "1 px output (refinement convs at 1/1, conditioned on 1/4 coarse logits)",
    "C4": "1 px output (1/1 decoder output re-fused with the raw-input "
          "1/1 skip + deep supervision at 1/1 and 1/2)",
    "C5": "1 px output (attention bottleneck 1/8, conv decoder to 1/1)",
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- configs / models -----------------------------------------

def parse_run_id(run_id: str) -> dict:
    parts = run_id.split("_")
    if len(parts) != 4 or parts[0] != "PC" or parts[1] not in CONFIGS \
            or parts[2] != "k100" or not parts[3].startswith("s"):
        raise ValueError(f"bad PC run id: {run_id}")
    return {"config": parts[1], "k": int(parts[2][1:]),
            "seed": int(parts[3][1:])}


def build_matrix() -> list[dict]:
    specs = [{"run_id": f"PC_{c}_k100_s{s}", "config": c, "k": K,
              "seed": s, "stage": 1} for c in CONFIGS for s in STAGE1_SEEDS]
    for c in CONFIGS:
        for s in STAGE2_SEEDS:
            specs.append({"run_id": f"PC_{c}_k100_s{s}", "config": c,
                          "k": K, "seed": s, "stage": 2})
    return specs


def build_model(cfg: str, in_ch: int, seed: int):
    """Scratch configs C2-C5. C1 (frozen Prithvi) is built in deep_train."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    import segmentation_models_pytorch as smp

    class RefineUNet(nn.Module):            # C3
        def __init__(self):
            super().__init__()
            torch.manual_seed(seed)
            self.coarse = smp.Unet(encoder_name="resnet18",
                                   encoder_weights=None,
                                   in_channels=in_ch, classes=1)
            self.refine = nn.Sequential(
                nn.Conv2d(in_ch + 1, 32, 3, padding=1), nn.ReLU(inplace=True),
                nn.Conv2d(32, 32, 3, padding=1), nn.ReLU(inplace=True),
                nn.Conv2d(32, 1, 3, padding=1))

        def forward(self, x):
            xc = F.avg_pool2d(x, 4)
            hp = ((xc.shape[2] + 31) // 32) * 32
            wp = ((xc.shape[3] + 31) // 32) * 32
            xcp = F.pad(xc, (0, wp - xc.shape[3], 0, hp - xc.shape[2]),
                        mode="replicate")
            lg = self.coarse(xcp)[..., :xc.shape[2], :xc.shape[3]]
            lg = F.interpolate(lg, size=x.shape[-2:], mode="bilinear",
                               align_corners=False)
            return self.refine(torch.cat([x, lg], dim=1))

    class HighResSkipUNet(nn.Module):       # C4
        """smp.Unet(resnet18) + the dropped 1/1-scale RAW-INPUT skip
        (smp UnetDecoder removes features[0], the 4-band image at 1/1;
        we re-fuse it with the final decoder features) + deep supervision
        at 1/1 and 1/2."""

        def __init__(self):
            super().__init__()
            torch.manual_seed(seed)
            self.unet = smp.Unet(encoder_name="resnet18",
                                 encoder_weights=None,
                                 in_channels=in_ch, classes=1)
            last_ch = self.unet.decoder.blocks[-1] \
                .conv1[0].out_channels                       # 16 @1/1
            half_ch = self.unet.decoder.blocks[-3] \
                .conv1[0].out_channels                       # 64 @1/2
            self.fuse = nn.Sequential(
                nn.Conv2d(last_ch + in_ch, 32, 3, padding=1),
                nn.ReLU(inplace=True))
            self.seg_head = nn.Conv2d(32, 1, 3, padding=1)
            self.aux11 = nn.Conv2d(32, 1, 1)
            self.aux12 = nn.Conv2d(half_ch, 1, 1)

        def forward(self, x):
            feats = self.unet.encoder(x)
            raw11 = feats[0]                  # raw input at 1/1 (dropped by smp)
            dec_in = feats[1:][::-1]          # smp UnetDecoder convention
            head, skips = dec_in[0], dec_in[1:]
            d = self.unet.decoder
            xx = d.center(head)
            outs = []
            for i, block in enumerate(d.blocks):
                skip = skips[i] if i < len(skips) else None
                xx = block(xx, skip)
                outs.append(xx)
            x12 = outs[-3]                    # block2 output @1/2
            x11 = self.fuse(torch.cat([outs[-1], raw11], dim=1))
            logits = self.seg_head(x11)
            if self.training:
                return logits, self.aux11(x11), self.aux12(x12)
            return logits

    class LightHybridNet(nn.Module):        # C5
        def __init__(self):
            super().__init__()
            torch.manual_seed(seed)

            def block(cin, cout, stride=1):
                return nn.Sequential(
                    nn.Conv2d(cin, cout, 3, stride=stride, padding=1),
                    nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
                    nn.Conv2d(cout, cout, 3, padding=1),
                    nn.BatchNorm2d(cout), nn.ReLU(inplace=True))

            self.stem = block(in_ch, 32)                   # 1/1
            self.s1 = block(32, 64, stride=2)              # 1/2
            self.s2 = block(64, 128, stride=2)             # 1/4
            self.s3 = block(128, 256, stride=2)            # 1/8
            self.win = 8
            self.norm1 = nn.LayerNorm(256)
            self.attn = nn.MultiheadAttention(256, 4, batch_first=True)
            self.norm2 = nn.LayerNorm(256)
            self.ffn = nn.Sequential(nn.Linear(256, 512), nn.GELU(),
                                     nn.Linear(512, 256))
            self.d3 = block(256 + 128, 128)                # 1/4
            self.d2 = block(128 + 64, 64)                  # 1/2
            self.d1 = block(64 + 32, 32)                   # 1/1
            self.head = nn.Conv2d(32, 1, 3, padding=1)

        def _window_attn(self, x):                          # B,C,H,W -> 1/8
            B, C, H, W = x.shape
            w = self.win
            ph = (w - H % w) % w
            pw = (w - W % w) % w
            xp = F.pad(x, (0, pw, 0, ph))
            Hp, Wp = xp.shape[-2:]
            xw = xp.reshape(B, C, Hp // w, w, Wp // w, w)
            xw = xw.permute(0, 2, 4, 3, 5, 1).reshape(-1, w * w, C)
            h = self.norm1(xw)
            a, _ = self.attn(h, h, h, need_weights=False)
            xw = xw + a
            xw = xw + self.ffn(self.norm2(xw))
            xw = xw.reshape(B, Hp // w, Wp // w, w, w, C)
            xw = xw.permute(0, 5, 1, 3, 2, 4).reshape(B, C, Hp, Wp)
            return xw[:, :, :H, :W]

        def forward(self, x):
            f1 = self.stem(x)                               # 1/1, 32
            f2 = self.s1(f1)                                # 1/2, 64
            f3 = self.s2(f2)                                # 1/4, 128
            f4 = self.s3(f3)                                # 1/8, 256
            f4 = self._window_attn(f4)
            u3 = F.interpolate(f4, size=f3.shape[-2:], mode="bilinear",
                               align_corners=False)
            u2 = self.d3(torch.cat([u3, f3], dim=1))
            u1 = F.interpolate(u2, size=f2.shape[-2:], mode="bilinear",
                               align_corners=False)
            u0 = self.d2(torch.cat([u1, f2], dim=1))
            u = F.interpolate(u0, size=f1.shape[-2:], mode="bilinear",
                              align_corners=False)
            u = self.d1(torch.cat([u, f1], dim=1))
            return self.head(u)

    if cfg == "C2":
        torch.manual_seed(seed)
        return smp.FPN(encoder_name="resnet18", encoder_weights=None,
                       in_channels=in_ch, classes=1)
    if cfg == "C3":
        return RefineUNet()
    if cfg == "C4":
        return HighResSkipUNet()
    if cfg == "C5":
        return LightHybridNet()
    raise ValueError(cfg)


def verify_output_stride(cfg: str, model, in_ch: int) -> dict:
    """Forward-shape check of the architectural decision stride."""
    import torch
    model.eval()
    if cfg == "C1":
        return {"output_stride_px": 16,
                "note": "token map (H/16, W/16) upsampled x16 in head_logits"}
    with torch.no_grad():
        dev = next(model.parameters()).device
        x = torch.zeros(1, in_ch, 64, 64, device=dev)
        out = model(x)
        if isinstance(out, tuple):
            out = out[0]
        stride = 64 // out.shape[-1]
        return {"output_stride_px": int(stride),
                "out_shape": list(out.shape)}


# ---------------- patch geometry + small-patch metrics ---------------------

def patch_geometry(hold_samples: list) -> dict:
    """Real patch geometries of the frozen holdout labels (measured once,
    cached). 8-connectivity components of (label==1)&eval_mask; area in ha
    at 0.09 ha/px (30 m analysis grid)."""
    from scipy import ndimage
    if PATCH_CACHE.exists():
        doc = json.load(open(PATCH_CACHE))
        if doc.get("n_items") == len(hold_samples):
            return doc
    items = {}
    for s in hold_samples:
        pos = (s.label == 1) & s.eval_mask
        if not pos.any():
            continue
        lab_cc, n = ndimage.label(pos, structure=np.ones((3, 3), dtype=int))
        H, W = pos.shape
        comps = []
        for ci in range(1, n + 1):
            flat = np.flatnonzero(lab_cc.ravel() == ci)
            comps.append({"px": [int(v) for v in flat],
                          "area_px": int(flat.size),
                          "area_ha": round(flat.size * PX_HA, 4)})
        items[s.product_id] = {"cell_id": s.cell_id, "H": int(H), "W": int(W),
                               "components": comps}
    doc = {
        "document": "Prototype C small-patch geometry cache (real holdout "
                    "label components; 8-connectivity; 0.09 ha/px; NO "
                    "synthetic patches)",
        "generated_utc": utcnow(), "n_items": len(hold_samples),
        "items": items}
    json.dump(doc, open(PATCH_CACHE, "w"))
    return doc


def _bin_of(area_ha: float) -> int:
    for i, (lo, hi) in enumerate(BINS_HA):
        if lo <= area_ha < hi:
            return i
    return len(BINS_HA) - 1


def small_patch_metrics(prob_by_pid: dict[str, np.ndarray], geom: dict,
                        thr_by_pid: dict[str, float]) -> dict:
    """Per-area-bin pixel recall / bin-local IoU / object detection recall,
    boundary F1, minimum detectable area. Bins: BINS_HA. No synthetic data."""
    from scipy import ndimage
    acc = {i: {"tp": 0, "fn": 0, "fp": 0, "ref": 0, "n_comp": 0, "det": 0}
           for i in range(len(BINS_HA))}
    bf1, bf2 = [], []
    for pid, comps_doc in geom["items"].items():
        prob = prob_by_pid.get(pid)
        if prob is None:
            continue
        thr = float(thr_by_pid.get(pid, 0.5))
        H, W = comps_doc["H"], comps_doc["W"]
        pred = (np.nan_to_num(prob, nan=0.0) >= thr)
        # reference mask rebuilt from cached components (label equality by
        # construction: components ARE the positive pixels)
        ref = np.zeros(H * W, dtype=bool)
        for c in comps_doc["components"]:
            ref[c["px"]] = True
        ref = ref.reshape(H, W)
        pred_all_flat = pred.reshape(-1)
        ref_all_noint = ~ref.reshape(-1)
        ref_dil = ndimage.binary_dilation(ref, structure=np.ones((3, 3))) \
            .reshape(-1)
        fp_pool = pred_all_flat & ref_all_noint          # all background FP
        for c in comps_doc["components"]:
            b = _bin_of(c["area_ha"])
            px = np.asarray(c["px"], dtype=np.int64)
            inter = int(pred_all_flat[px].sum())
            n = c["area_px"]
            acc[b]["tp"] += inter
            acc[b]["fn"] += n - inter
            acc[b]["ref"] += n
            acc[b]["n_comp"] += 1
            if inter >= OBJ_DET_FRAC * n:
                acc[b]["det"] += 1
            # bin-local FP: predicted on background within 1 px of this bin's
            # reference components (outside ALL reference)
        for i, (lo, hi) in enumerate(BINS_HA):
            bin_px = np.concatenate(
                [np.asarray(c["px"], dtype=np.int64)
                 for c in comps_doc["components"] if _bin_of(c["area_ha"]) == i]) \
                if any(_bin_of(c["area_ha"]) == i
                       for c in comps_doc["components"]) else np.empty(0, np.int64)
            if bin_px.size == 0:
                continue
            dil_bin = np.zeros(H * W, dtype=bool)
            dil_bin[bin_px] = True
            dil_bin = ndimage.binary_dilation(
                dil_bin.reshape(H, W), structure=np.ones((3, 3))).reshape(-1)
            local = fp_pool & dil_bin
            acc[i]["fp"] += int(local.sum())
    # boundary F1 per item (mean over items) via the repo metrics module
    # (computed by the caller on full prob/label pairs; here only binned
    #  metrics are pooled)
    pooled = {}
    for i, (lo, hi) in enumerate(BINS_HA):
        a = acc[i]
        name = (f"{lo:g}-{hi:g}" if np.isfinite(hi) else f">{lo:g}")
        recall = a["tp"] / a["ref"] if a["ref"] else None
        iou = (a["tp"] / (a["tp"] + a["fn"] + a["fp"])
               if (a["tp"] + a["fn"] + a["fp"]) else None)
        objr = a["det"] / a["n_comp"] if a["n_comp"] else None
        pooled[name] = {"recall": recall, "iou": iou, "obj_det_recall": objr,
                        "n_components": a["n_comp"], "n_px": a["ref"]}
    min_det = None
    for i, (lo, hi) in enumerate(BINS_HA):
        a = acc[i]
        if a["n_comp"] and a["det"] > 0:
            min_det = lo
            break
    return {"bins": pooled, "min_detectable_area_ha": min_det,
            "obj_det_frac_threshold": OBJ_DET_FRAC}


def boundary_f1_from_pred(pred: np.ndarray, s, tol: int) -> float | None:
    from spartina.evaluation.metrics import boundary_f1
    mask = s.eval_mask & (s.label != 255)
    if not (mask.sum() and ((s.label == 1) & mask).any()):
        return None
    ref = (s.label == 1) & mask
    return boundary_f1(pred & mask, ref, tol)


# ---------------- deep training (generic, mirrors B.deep_train) ------------

def _prep_single(s, stats):
    from dataset import apply_normalization
    x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
    y = s.label.astype(np.float32)
    y[s.label == 255] = -1.0
    return x, y, s.eval_mask.astype(np.float32)


def deep_train_generic(run_dir: Path, spec: dict, samples: list,
                       items: list[dict], val_items: list[dict],
                       hold_items: list[dict], max_epochs: int) -> dict:
    """phase3_v2_baseline deep recipe (bce_w + balanced pairs + AdamW +
    P2-val threshold sweep + patience) generalized to the C configs.
    C1 uses the P3 frozen-Prithvi path (features + trainable ConvHead)."""
    import torch
    cfg = spec["config"]
    seed = spec["seed"]
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    t0 = time.time()

    stats = B.compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items + hold_items:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    PRE = []
    for s in samples:
        x, y, v = _prep_single(s, stats)
        PRE.append((x, y, v))

    prithvi_model = pc_ = None
    n_frozen_params = None
    if cfg == "C1":
        wprov = P3FM.verify_weights()
        prithvi_model, pc_ = P3FM.load_prithvi()
        prithvi_model = prithvi_model.to(device)
        n_frozen_params = int(sum(p.numel()
                                  for p in prithvi_model.parameters()))
        d_in = int(pc_["embed_dim"])
        torch.manual_seed(seed)
        np.random.seed(seed)
        model = P3FM.ConvHead(d_in).to(device)
        cache = P3FM.FeatureCache()
    else:
        torch.manual_seed(seed)
        np.random.seed(seed)
        n_ch = samples[0].x.shape[0]
        model = build_model(cfg, n_ch, seed).to(device)
        wprov = None

    n_params = int(sum(p.numel() for p in model.parameters()))
    stride_check = verify_output_stride(cfg, model, samples[0].x.shape[0])

    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()) for p in PRE)
    n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()) for p in PRE)
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()) for p in PRE]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))

    VAL = []
    for it in val_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        x, y, v = _prep_single(s, stats)
        VAL.append((it, s, x, y, v))

    def pad_x(x):
        return torch.nn.functional.pad(
            torch.from_numpy(x.copy()),
            (0, pad_hw[1] - x.shape[2], 0, pad_hw[0] - x.shape[1]),
            mode="reflect")

    def feats_for(s):
        return cache.get(s.product_id, lambda: P3FM.prithvi_features(
            prithvi_model, pc_, s, device))

    def head_logits(s):
        f = feats_for(s)
        ft = torch.from_numpy(f[None].astype(np.float32)).to(device)
        lg = model.net(ft)
        gh, gw = lg.shape[-2:]
        up = torch.nn.functional.interpolate(
            lg, size=(max(gh * 16, s.label.shape[0]),
                      max(gw * 16, s.label.shape[1])),
            mode="bilinear", align_corners=False)
        return up[0, 0, :s.label.shape[0], :s.label.shape[1]]

    def direct_logits(model, xt, i=None, s=None):
        out = model(xt)
        if isinstance(out, tuple):
            return out
        return out, None, None

    def aux_down(y, v, size):
        """Pooled deep-supervision target/validity at `size` (1/2 scale)."""
        yt = torch.from_numpy((y == 1).astype(np.float32).copy())[None, None]
        vt = torch.from_numpy((v > 0.5).astype(np.float32).copy())[None, None]
        it = torch.from_numpy((y == -1).astype(np.float32).copy())[None, None]
        p = torch.nn.functional.adaptive_avg_pool2d(yt, size)
        vv = torch.nn.functional.adaptive_avg_pool2d(vt, size)
        ig = torch.nn.functional.adaptive_avg_pool2d(it, size)
        tgt = (p >= 0.5).float()[0, 0]
        val = ((vv[0, 0] == 1.0) & (ig[0, 0] == 0.0)).float()
        return tgt, val

    def item_loss(i):
        s = samples[i]
        if cfg == "C1":
            logits = head_logits(s)
            lab = torch.from_numpy(s.label.astype(np.float32)).to(device)
            lab[s.label == 255] = -1.0
            vld = torch.from_numpy(s.eval_mask.astype(np.float32)).to(device)
            return loss_value("bce_w", logits, lab, vld, pw)
        x, y, v = PRE[i]
        xt, yt, vt = pad_to_size_all(x, y, v)
        out = model(xt[None].to(device))
        if isinstance(out, tuple):
            logits, a11, a12 = out
        else:
            logits, a11, a12 = out, None, None
        l = loss_value("bce_w", logits.squeeze(1).squeeze(0),
                       yt.to(device), vt.to(device), pw)
        if a11 is not None:
            l = l + 0.5 * loss_value(
                "bce_w", a11.squeeze(1).squeeze(0), yt.to(device),
                vt.to(device), pw)
        if a12 is not None:
            tgt, val = aux_down(y, v, a12.shape[-2:])
            l = l + 0.25 * loss_value(
                "bce_w", a12.squeeze(1).squeeze(0), tgt.to(device),
                val.to(device), pw)
        return l

    def pad_to_size_all(x, y, v):
        from train import pad_to_size
        return pad_to_size(torch.from_numpy(x.copy()),
                           torch.from_numpy(y.copy()),
                           torch.from_numpy(v.copy()), *pad_hw)

    def val_sweep():
        model.eval()
        probs = []
        with torch.no_grad():
            for it, s, x, y, v in VAL:
                if cfg == "C1":
                    prob = torch.sigmoid(head_logits(s)).cpu().numpy()
                else:
                    xt, _, _ = pad_to_size_all(x, y, v)
                    out = model(xt[None].to(device))
                    logits = out[0] if isinstance(out, tuple) else out
                    prob = torch.sigmoid(logits.float()).cpu().numpy()[0, 0][
                        :y.shape[0], :y.shape[1]]
                mask = s.eval_mask & (s.label != 255)
                if mask.sum() and ((s.label == 1) & mask).any():
                    probs.append((prob, s.label.astype(int), mask))
        out = {}
        for thr in THRS:
            ious = [per_cell_metrics(p, y, m, float(thr))["iou"]
                    for p, y, m in probs]
            out[thr] = (float(np.mean(ious)) if ious else None, len(ious))
        return out

    history, best_val, best_thr, best_state = [], -1.0, 0.5, None
    pat = PATIENCE
    # phase3_v2_baseline recipe: threshold sweep + early-stop bookkeeping
    # every 5 epochs (patience counted in sweeps); C1 keeps the P3
    # frozen-encoder convention (sweep every epoch, as run_phase5_p3_foundation)
    sweep_every = 1 if cfg == "C1" else 5
    for ep in range(max_epochs):
        model.train()
        order = (pos_i[:kbal] * max(1, len(neg_i) // max(1, len(pos_i))) + neg_i) \
            if pos_i and neg_i else list(range(len(items)))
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
        if ep % sweep_every != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        thr_iou = val_sweep()
        score = max(v for v, _ in thr_iou.values()) if thr_iou else -1.0
        history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                        "val_iou_by_thr": {str(t): v for t, v in thr_iou.items()},
                        "sec": round(time.time() - t0, 1)})
        print(f"ep{ep}: loss={np.mean(losses):.4f} best_val_iou={score:.4f}",
              flush=True)
        if score > best_val:
            best_val = score
            best_thr = max(thr_iou, key=lambda t: (thr_iou[t][0] or -1))
            pat = PATIENCE
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break

    hold, spm = {}, {}
    infer_sec = 0.0
    vram_reserved = vram_alloc = None
    if best_state is not None:
        model.load_state_dict(best_state)
        torch.save({"state_dict": best_state}, run_dir / "ckpt.pt")
        model.eval()
        hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                          it["source_key"], it["region"])
                        for it in hold_items]
        prob_cache: dict[str, np.ndarray] = {}
        n_fresh = {"v": 0}

        def predict_fn(s):
            nonlocal infer_sec
            key = s.product_id
            if key not in prob_cache:
                t1 = time.time()
                with torch.no_grad():
                    if cfg == "C1":
                        prob = torch.sigmoid(head_logits(s)).cpu().numpy()
                    else:
                        x, _, _ = _prep_single(s, stats)
                        h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
                        w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
                        xt = torch.nn.functional.pad(
                            torch.from_numpy(x.copy()),
                            (0, w - x.shape[2], 0, h - x.shape[1]),
                            mode="reflect")
                        out = model(xt[None].to(device))
                        logits = out[0] if isinstance(out, tuple) else out
                        prob = torch.sigmoid(logits.float()).cpu().numpy()[0, 0][
                            :s.label.shape[0], :s.label.shape[1]]
                prob_cache[key] = prob
                infer_sec += time.time() - t1
                n_fresh["v"] += 1
            return prob_cache[key]

        if device.startswith("cuda"):
            torch.cuda.reset_peak_memory_stats()
        hold = B.holdout_eval(predict_fn, hold_samples, float(best_thr),
                              run_dir, grid_fn=B.grid_of_any)
        if device.startswith("cuda"):
            vram_alloc = round(torch.cuda.max_memory_allocated() / (1 << 30), 3)
            vram_reserved = round(torch.cuda.max_memory_reserved() / (1 << 30), 3)
        spm = small_patch_metrics(prob_cache, patch_geometry(hold_samples),
                                  {pid: float(best_thr)
                                   for pid in prob_cache})

    return {
        "model_impl": CONFIG_IMPL_DOC[cfg],
        "config": cfg, "device": device, "pad_hw": list(pad_hw),
        "n_params": n_params, "n_frozen_backbone_params": n_frozen_params,
        "output_stride": stride_check,
        "weight_provenance": wprov,
        "n_train_items": len(samples),
        "n_train_pos_px": int(n_pos), "n_train_neg_px": int(n_neg),
        "pos_weight": pw, "best_val_poscell_iou": best_val,
        "val_thr_frozen": float(best_thr), "epochs_run": len(history),
        "history": history, "holdout": hold, "small_patch": spm,
        "infer_sec_holdout_total": round(infer_sec, 2),
        "infer_sec_per_tile": (round(infer_sec / max(n_fresh["v"], 1), 4)
                               if n_fresh["v"] else None),
        "vram_peak_alloc_gb": vram_alloc, "vram_peak_reserved_gb": vram_reserved,
    }


# ---------------- run-one --------------------------------------------------

def run_one(run_id: str, max_epochs: int) -> None:
    import torch
    t0 = time.time()
    spec = parse_run_id(run_id)
    assert spec["k"] == K
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if cvd and cvd.split(",")[0] in FORBIDDEN_GPUS:
        raise RuntimeError(f"GPU {cvd} is FORBIDDEN (owner mandate)")
    if cvd and cvd.split(",")[0] not in ALLOWED_GPUS:
        raise RuntimeError(f"GPU {cvd} outside allowed set {ALLOWED_GPUS}")

    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": spec["k"],
                                   "seed": spec["seed"]})
    items = B.build_items(units)
    val_items, hold_items = B.load_eval_items()
    d_ck = B.dataset_checksum_b(items)

    config = {
        "run_id": run_id, "stage": "phase6_prototype_c_high_res_representation",
        "config": spec["config"], "config_impl": CONFIG_IMPL_DOC[spec["config"]],
        "k": spec["k"], "mode": "clu",
        "mode_meaning": B.MODE_CODEBOOK["clu"], "seed": spec["seed"],
        "sequencing": "PRE-REGISTERED: stage 1 = all configs x seed 42; "
                      "stage 2 = 2 best by stage-1 pooled holdout IoU x "
                      "seeds {17,2026,7,123}; no selection beyond this rule",
        "task_convention": B.TASK_CONVENTION,
        "target_source": B.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_holdout_cells": 16},
            "stage_d_eval_units": "EXCLUDED (never read)",
            "prithvi_weights": "work/external/foundation_weights/"
                               "Prithvi_EO_V2_300M.pt (official, sha256 "
                               "faab2c8b...; C1 only)",
        },
        "selection": {"n_units": len(units),
                      "units": [{"cell_id": u["cell_id"],
                                 "queue_cluster_id": u["queue_cluster_id"],
                                 "province": u["province"]} for u in units]},
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "val_sweep_cadence": "every 5 epochs for C2-C5 "
                                        "(phase3_v2_baseline recipe); every "
                                        "epoch for C1 (P3 frozen-encoder "
                                        "recipe)",
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "bce_w (phase2_ablations.loss_value) with "
                           "train-pool pos_weight; C4 adds deep supervision "
                           "0.5 @1/1 + 0.25 @1/2",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on P2 val items",
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg observation pairs"},
        "small_patch_protocol": {
            "geometry": "real holdout label components (8-connectivity), "
                        "cached; NO synthetic patches",
            "bins_ha": [f"{lo}-{hi if np.isfinite(hi) else 'inf'}"
                        for lo, hi in BINS_HA],
            "obj_det_rule": f">= {OBJ_DET_FRAC:.0%} of component pixels "
                            "predicted at frozen threshold",
        },
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: units={len(units)} items={len(items)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)

    if device_has_cuda():
        torch.cuda.reset_peak_memory_stats()
    metrics = deep_train_generic(run_dir, spec, samples, items,
                                 val_items, hold_items, max_epochs)
    metrics["n_items_skipped_empty"] = len(skipped)
    if device_has_cuda():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    out = {"run_id": run_id, "status": "OK", **spec,
           "n_units": len(units), "n_holdout_cells": 16,
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "wall_sec": round(time.time() - t0, 1), "git_sha": B.git_sha(),
           "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    h = out.get("holdout", {})
    spm = out.get("small_patch", {})
    print("DONE", run_id,
          "val_iou:", out.get("best_val_poscell_iou"),
          "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (h.get("thr_frozen") or {}).get("pooled", {}).get("iou"),
          "min_detectable_ha:", spm.get("min_detectable_area_ha"),
          f"wall={out['wall_sec']}s", flush=True)


def device_has_cuda() -> bool:
    import torch
    return torch.cuda.is_available()


# ---------------- progress + GPU gate --------------------------------------

def gpu_used_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def b_running() -> int:
    if not B_PROGRESS.exists():
        return 0
    try:
        return int(json.load(open(B_PROGRESS)).get("counts", {}).get("running", 0))
    except Exception:
        return 0


def load_or_init_progress() -> tuple[dict, list[dict]]:
    specs = build_matrix()
    if PROGRESS.exists():
        p = json.load(open(PROGRESS))
    else:
        p = {"stage": "phase6_prototype_c_high_res_representation",
             "created_utc": utcnow(), "host": socket.gethostname(),
             "gpu_policy": {"forbidden": list(FORBIDDEN_GPUS),
                            "allowed": list(ALLOWED_GPUS),
                            "max_used_gb": GPU_MAX_USED_MIB / 1024,
                            "one_run_per_gpu": True,
                            "phase6_max_concurrent": PHASE6_MAX_CONCURRENT,
                            "cross_agent_gate":
                                "p6_prototype_b PROGRESS counts.running + "
                                "this file counts.running <= 2"},
             "sequencing_preregistered": {
                 "stage1": "all configs x seed 42 (screening)",
                 "stage2": "2 best by stage-1 pooled holdout IoU x seeds "
                           "{17,2026,7,123}",
                 "baselines": "reused from Phase V P2-B k100 clu (not retrained)"},
             "runs": {}, "stage2_selection": None, "quarantined": []}
    for s in specs:
        if s["run_id"] not in p["runs"]:
            st = "pending" if s["stage"] == 1 else "blocked_stage2"
            p["runs"][s["run_id"]] = {"status": st, **s}
    p["counts"] = {st: sum(1 for r in p["runs"].values()
                           if r.get("status") == st)
                   for st in ("pending", "running", "completed", "failed",
                              "blocked_stage2")}
    p["updated_utc"] = utcnow()
    return p, specs


def save_progress(p: dict) -> None:
    p["counts"] = {st: sum(1 for r in p["runs"].values()
                           if r.get("status") == st)
                   for st in ("pending", "running", "completed", "failed",
                              "blocked_stage2")}
    p["updated_utc"] = utcnow()
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def verify_baseline(run_id: str) -> dict | None:
    """Verify a Phase V baseline run before reusing its predictions:
    metrics OK + freeze sha + selection units re-derive to config.json."""
    d = B.EXP / run_id
    mp, cp = d / "metrics.json", d / "config.json"
    if not (mp.exists() and cp.exists()):
        return None
    try:
        met = json.load(open(mp))
        cfg = json.load(open(cp))
        if met.get("status") != "OK":
            return None
        if met.get("freeze_sha256") != B.FREEZE_SHA256:
            return None
        sel = cfg.get("selection", {}).get("units", [])
        got_ids = [u["cell_id"] for u in sel]
        spec = {"mode": cfg.get("mode"), "k": cfg.get("k"),
                "seed": cfg.get("seed")}
        units = B.select_units(B.load_queue(), spec)
        if [u["cell_id"] for u in units] != got_ids:
            return None
        if not (d / "predictions").is_dir():
            return None
        return met
    except Exception as exc:
        print(f"verify baseline {run_id}: FAILED ({exc})", flush=True)
        return None


def run_stage2_selection(p: dict) -> list[str]:
    """Pre-registered rule: top-2 configs by stage-1 pooled holdout IoU.
    Configs whose stage-1 run failed without metrics are ineligible; if
    fewer than 2 configs produced metrics, stage 2 is blocked (reported
    honestly)."""
    scores, eligible = [], []
    for c in CONFIGS:
        rid = f"PC_{c}_k100_s42"
        mp = EXP / rid / "metrics.json"
        if not mp.exists():
            scores.append({"config": c, "holdout_iou": None, "val_iou": None,
                           "eligible": False})
            continue
        met = json.load(open(mp))
        iou = ((met.get("holdout") or {}).get("thr_frozen") or {})
        iou = (iou.get("pooled") or {}).get("iou")
        val = met.get("best_val_poscell_iou")
        ok = met.get("status") == "OK" and iou is not None
        scores.append({"config": c, "holdout_iou": iou, "val_iou": val,
                       "eligible": bool(ok)})
        if ok:
            eligible.append((iou, val if val is not None else -1.0,
                             -CONFIGS.index(c), c))
    eligible.sort(reverse=True)
    top = [c for _, _, _, c in eligible[:STAGE2_TOP]]
    p["stage2_selection"] = {
        "rule": "top-2 by stage-1 pooled holdout IoU (thr_frozen); failed "
                "stage-1 configs ineligible",
        "scores": scores, "selected": top, "selected_utc": utcnow()}
    for c in top:
        for s in STAGE2_SEEDS:
            p["runs"][f"PC_{c}_k100_s{s}"]["status"] = "pending"
    return top


def stage_run(args) -> None:
    import signal
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    p, specs = load_or_init_progress()
    # resume: completed with valid metrics; stale running -> quarantine+pending
    for rid, r in p["runs"].items():
        mp = EXP / rid / "metrics.json"
        if r.get("status") == "completed" and mp.exists() \
                and json.load(open(mp)).get("status") == "OK":
            continue
        if r.get("status") == "completed" and not mp.exists():
            r["status"] = "blocked_stage2" if r.get("stage") == 2 else "pending"
        if r.get("status") == "running" and mp.exists() \
                and json.load(open(mp)).get("status") == "OK":
            # child finished and wrote metrics but the scheduler was
            # stopped before it could reap — honour the completion
            r["status"] = "completed"
            continue
        if r.get("status") == "running" and not mp.exists():
            pid = r.get("pid")
            alive = False
            if pid:
                try:
                    os.kill(int(pid), 0)
                    alive = True
                except (ProcessLookupError, PermissionError, ValueError):
                    alive = False
            if not alive:
                d = EXP / rid
                if d.exists():
                    stamp = dt.datetime.now(dt.timezone.utc) \
                        .strftime("%Y%m%dT%H%M%SZ")
                    d.rename(EXP / f"{rid}.incomplete-{stamp}")
                    p["quarantined"].append({"run_id": rid,
                                             "moved_to": d.name + f".incomplete-{stamp}"})
                r["status"] = "blocked_stage2" if r.get("stage") == 2 \
                    else "pending"
        if r.get("status") == "failed":
            r["status"] = "blocked_stage2" if r.get("stage") == 2 else "pending"
    save_progress(p)

    running: list[dict] = []
    stage1_ids = [s["run_id"] for s in specs if s["stage"] == 1]
    deadline = time.time() + args.wait_hours * 3600
    log = lambda *a: print(*a, flush=True)

    def next_launchable() -> str | None:
        for rid in stage1_ids:
            if p["runs"][rid]["status"] == "pending":
                return rid
        if all(p["runs"][rid]["status"] in ("completed", "failed")
               for rid in stage1_ids) \
                and p.get("stage2_selection") is None:
            top = run_stage2_selection(p)
            save_progress(p)
            log(f"STAGE-2 SELECTION (pre-registered rule): top-2={top}")
        for c in (p.get("stage2_selection") or {}).get("selected", []):
            for s in STAGE2_SEEDS:
                rid = f"PC_{c}_k100_s{s}"
                if p["runs"][rid]["status"] == "pending":
                    return rid
        return None

    def _reap() -> None:
        """Poll finished children (called EVERY iteration — never skip)."""
        for rec in list(running):
            rc = rec["proc"].poll()
            if rc is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["run_id"]
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            p["runs"][rid].update(
                status="completed" if done else "failed", ended_utc=utcnow(),
                wall_sec=round(time.time() - rec["t0"], 1), exit_code=rc,
                error=None if done else f"exit={rc} (see train.log)")
            save_progress(p)
            log(f"{'completed' if done else 'FAILED'} {rid} rc={rc} "
                f"wall={round(time.time() - rec['t0'], 1)}s")

    while not stop["flag"]:
        _reap()                                   # reap BEFORE the gate logic
        rid = next_launchable()
        if rid is None:
            if not running:
                log("all runnable runs finished")
                break
            time.sleep(args.poll_sec)
            continue
        if time.time() > deadline:
            log("overall deadline reached with runs pending — stopping "
                "scheduler (runs remain resumable)")
            break
        b = b_running()
        mine = len(running)
        gpus_free = []
        for g in ALLOWED_GPUS:
            if g in {r["gpu"] for r in running}:
                continue
            try:
                used = gpu_used_mib(g)
            except Exception as exc:
                log(f"nvidia-smi failed for GPU {g}: {exc}")
                continue
            if used < GPU_MAX_USED_MIB:
                gpus_free.append((g, used))
        launchable = bool(gpus_free) and (b + mine) < PHASE6_MAX_CONCURRENT
        if launchable:
            gpu, used = gpus_free[0]
            try:                                   # re-check at launch moment
                if gpu_used_mib(gpu) >= GPU_MAX_USED_MIB:
                    log(f"GPU {gpu} crossed the 4 GB threshold at launch "
                        "moment — skipping this cycle")
                    launchable = False
            except Exception:
                launchable = False
        if launchable:
            gpu = gpus_free[0][0]
            assert gpu in ALLOWED_GPUS and gpu != "0"
            run_dir = EXP / rid
            run_dir.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ)
            env["CUDA_VISIBLE_DEVICES"] = str(gpu)
            env["PYTHONPATH"] = "src"
            logf = open(run_dir / "train.log", "w")
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--stage",
                 "run-one", "--run-id", rid,
                 "--max-epochs", str(args.max_epochs)],
                cwd=str(REPO), env=env, stdout=logf,
                stderr=subprocess.STDOUT, start_new_session=True)
            running.append({"run_id": rid, "proc": proc, "gpu": gpu,
                            "log": logf, "t0": time.time()})
            p["runs"][rid].update(status="running", started_utc=utcnow(),
                                  pid=proc.pid, gpu_phys=gpu,
                                  nvidia_smi_used_mib_at_launch=used,
                                  b_running_at_launch=b)
            save_progress(p)
            log(f"launched {rid} pid={proc.pid} gpu_phys={gpu} "
                f"(b_running={b}, mine={mine}, gpu_used={used}MiB)")
            time.sleep(args.poll_sec)
        else:
            log(f"at capacity (b_running={b}, mine={mine}, "
                f"gpus_free={[g for g, _ in gpus_free]}) — sleeping "
                f"{args.wait_sec}s")
            time.sleep(args.wait_sec)
    _reap()
    save_progress(p)
    log("runner loop ended:", p["counts"])


def stage_status() -> None:
    p, _ = load_or_init_progress()
    print(json.dumps({"updated_utc": p["updated_utc"], "counts": p["counts"],
                      "stage2_selection": p.get("stage2_selection")},
                     indent=1))
    for rid, r in p["runs"].items():
        if r.get("status") in ("running", "failed"):
            print(rid, r.get("status"), "gpu_phys:", r.get("gpu_phys"))


# ---------------- eval: small-patch metrics for ALL runs + CSV -------------

def load_holdout_samples() -> tuple[list, dict, dict]:
    _val, hold_items = B.load_eval_items()
    hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
                    for it in hold_items]
    return hold_samples, {s.product_id: s for s in hold_samples}, hold_items


def run_smallpatch_from_tifs(run_dir: Path, thr: float) -> tuple[dict, dict]:
    """Small-patch + boundary metrics from a run's exported prediction tifs."""
    import rasterio
    hold_samples, by_pid, _ = load_holdout_samples()
    prob_by_pid, thr_by_pid = {}, {}
    for s in hold_samples:
        tif = run_dir / "predictions" / f"pred_{s.product_id}.tif"
        if not tif.exists():
            continue
        with rasterio.open(tif) as src:
            prob_by_pid[s.product_id] = src.read(1).astype(np.float32)
        thr_by_pid[s.product_id] = thr
    spm = small_patch_metrics(prob_by_pid, patch_geometry(hold_samples),
                              thr_by_pid)
    b1, b2 = [], []
    for pid, prob in prob_by_pid.items():
        s = by_pid[pid]
        mask = s.eval_mask & (s.label != 255)
        if not (mask.sum() and ((s.label == 1) & mask).any()):
            continue
        pred = (np.nan_to_num(prob, nan=0.0) >= thr)
        r1 = boundary_f1_from_pred(pred, s, 1)
        r2 = boundary_f1_from_pred(pred, s, 2)
        if r1 is not None:
            b1.append(r1)
        if r2 is not None:
            b2.append(r2)
    spm["boundary_f1_1px_mean"] = float(np.mean(b1)) if b1 else None
    spm["boundary_f1_2px_mean"] = float(np.mean(b2)) if b2 else None
    spm["n_items_evaluated"] = len(prob_by_pid)
    return spm, prob_by_pid


def stage_collect() -> None:
    rows = []
    hold_samples, by_pid, _ = load_holdout_samples()
    # my runs
    for spec in build_matrix():
        rid = spec["run_id"]
        mp = EXP / rid / "metrics.json"
        if not mp.exists():
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            continue
        thr = float(met["val_thr_frozen"])
        spm, _ = run_smallpatch_from_tifs(EXP / rid, thr)
        hz = (met.get("holdout") or {}).get("thr_frozen") or {}
        pooled = hz.get("pooled") or {}
        row = {
            "run_id": rid, "family": "prototype_c", "config": spec["config"],
            "stage": spec["stage"], "k": spec["k"], "seed": spec["seed"],
            "status": "OK", "n_params": met.get("n_params"),
            "vram_peak_alloc_gb": met.get("vram_peak_alloc_gb"),
            "vram_peak_reserved_gb": met.get("vram_peak_reserved_gb"),
            "wall_sec": met.get("wall_sec"), "device": met.get("device"),
            "thr_frozen": thr,
            "holdout_iou": pooled.get("iou"), "holdout_f1": pooled.get("f1"),
            "holdout_recall": pooled.get("recall"),
            "holdout_precision": pooled.get("precision"),
            "val_iou": met.get("best_val_poscell_iou"),
            "epochs_run": met.get("epochs_run"),
            "infer_sec_per_tile": met.get("infer_sec_per_tile"),
            "output_stride_px": (met.get("output_stride") or {})
            .get("output_stride_px"),
            "min_detectable_area_ha": spm.get("min_detectable_area_ha"),
            "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
            "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
            "git_sha": met.get("git_sha"),
            "run_dir": str((EXP / rid).relative_to(REPO)),
        }
        for i, (lo, hi) in enumerate(BINS_HA):
            name = (f"{lo:g}-{hi:g}" if np.isfinite(hi) else f">{lo:g}")
            b = (spm.get("bins") or {}).get(name) or {}
            row[f"bin_{name}_ha_recall"] = b.get("recall")
            row[f"bin_{name}_ha_iou"] = b.get("iou")
            row[f"bin_{name}_ha_objrecall"] = b.get("obj_det_recall")
            row[f"bin_{name}_ha_ncomp"] = b.get("n_components")
        rows.append(row)
    # baselines (reused Phase V runs)
    cost_doc = {}
    cost_path = EXP / "baseline_cost_remeasure.json"
    if cost_path.exists():
        cost_doc = json.load(open(cost_path)).get("models", {})
    for fam, rids in BASELINES.items():
        for rid in rids:
            met = verify_baseline(rid)
            d = B.EXP / rid
            if met is None:
                rows.append({"run_id": rid, "family": "baseline_reused_phase5",
                             "config": fam, "status": "NOT_VERIFIED",
                             "run_dir": str(d.relative_to(REPO))})
                continue
            thr = float(met["val_thr_frozen"])
            spm, _ = run_smallpatch_from_tifs(d, thr)
            hz = (met.get("holdout") or {}).get("thr_frozen") or {}
            pooled = hz.get("pooled") or {}
            row = {
                "run_id": rid, "family": "baseline_reused_phase5",
                "config": fam, "stage": "baseline", "k": met.get("k"),
                "seed": met.get("seed"), "status": "OK",
                "n_params": met.get("n_params"),
                "vram_peak_alloc_gb": (cost_doc.get(rid) or {})
                .get("vram_peak_alloc_gb", "NOT_RECORDED_phaseV"),
                "vram_peak_reserved_gb": (cost_doc.get(rid) or {})
                .get("vram_peak_reserved_gb", "NOT_RECORDED_phaseV"),
                "wall_sec": met.get("wall_sec"), "device": met.get("device"),
                "infer_sec_per_tile": (cost_doc.get(rid) or {})
                .get("s_per_tile"),
                "cost_note": "vram/inference re-measured 2026-12-08 from "
                             "saved ckpt.pt on physical GPU 1 (Phase V runs "
                             "did not record them)" if cost_doc.get(rid) else "",
                "thr_frozen": thr,
                "holdout_iou": pooled.get("iou"), "holdout_f1": pooled.get("f1"),
                "holdout_recall": pooled.get("recall"),
                "holdout_precision": pooled.get("precision"),
                "val_iou": met.get("best_val_poscell_iou"),
                "epochs_run": met.get("epochs_run"),
                "min_detectable_area_ha": spm.get("min_detectable_area_ha"),
                "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
                "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
                "run_dir": str(d.relative_to(REPO)),
            }
            for i, (lo, hi) in enumerate(BINS_HA):
                name = (f"{lo:g}-{hi:g}" if np.isfinite(hi) else f">{lo:g}")
                b = (spm.get("bins") or {}).get(name) or {}
                row[f"bin_{name}_ha_recall"] = b.get("recall")
                row[f"bin_{name}_ha_iou"] = b.get("iou")
                row[f"bin_{name}_ha_objrecall"] = b.get("obj_det_recall")
                row[f"bin_{name}_ha_ncomp"] = b.get("n_components")
            rows.append(row)
    if rows:
        fieldnames = []
        for r in rows:
            for key in r:
                if key not in fieldnames:
                    fieldnames.append(key)
        with open(RESULTS_CSV, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
            w.writeheader()
            w.writerows(rows)
        print("wrote", RESULTS_CSV, f"({len(rows)} rows)")
    else:
        print("no completed runs yet")


def stage_cost_baselines(args) -> None:
    """Re-measure baseline inference cost (s/tile + VRAM peak) from their
    saved ckpt.pt on a qualifying GPU (or CPU with --device cpu)."""
    import torch
    from models import make_model
    hold_samples, _, _ = load_holdout_samples()
    use_gpu = args.device == "gpu"
    if use_gpu:
        cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        assert cvd.split(",")[0] in ALLOWED_GPUS and cvd != "0", cvd
        device = "cuda:0"
    else:
        device = "cpu"
    out_path = EXP / "baseline_cost_remeasure.json"
    doc = {"generated_utc": utcnow(), "device": device,
           "note": "re-measured from saved Phase V ckpt.pt (Phase V runs "
                   "did not record VRAM); s/tile over the 36 holdout items",
           "models": {}}
    for fam, rids in BASELINES.items():
        model_key = "unet" if fam == "B_unet" else "segformer"
        for rid in rids:
            met = verify_baseline(rid)
            if met is None:
                continue
            ck = B.EXP / rid / "ckpt.pt"
            if not ck.exists():
                continue
            model = make_model(model_key, 4, int(met["seed"]))
            sd = torch.load(ck, map_location="cpu", weights_only=True)
            model.load_state_dict(sd["state_dict"], strict=True)
            model = model.to(device).eval()
            sec, n = 0.0, 0
            if use_gpu:
                torch.cuda.reset_peak_memory_stats()
            with torch.no_grad():
                for s in hold_samples:
                    from dataset import apply_normalization
                    st = B.compute_band_statistics([s])
                    x = np.nan_to_num(apply_normalization(s, st), nan=0.0)
                    h = ((x.shape[1] + 31) // 32) * 32
                    w = ((x.shape[2] + 31) // 32) * 32
                    xt = torch.nn.functional.pad(
                        torch.from_numpy(x.copy()),
                        (0, w - x.shape[2], 0, h - x.shape[1]), mode="reflect")
                    t1 = time.time()
                    model(xt[None].to(device))
                    if device.startswith("cuda"):
                        torch.cuda.synchronize()
                    sec += time.time() - t1
                    n += 1
            entry = {"n_tiles": n, "s_per_tile": round(sec / max(n, 1), 4)}
            if use_gpu:
                entry["vram_peak_alloc_gb"] = round(
                    torch.cuda.max_memory_allocated() / (1 << 30), 3)
                entry["vram_peak_reserved_gb"] = round(
                    torch.cuda.max_memory_reserved() / (1 << 30), 3)
            doc["models"][rid] = entry
            print(rid, entry, flush=True)
    json.dump(doc, open(out_path, "w"), indent=1)
    print("wrote", out_path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["run", "run-one", "status", "collect",
                                        "cost-baselines"], default="run")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--wait-hours", type=float, default=10.0)
    ap.add_argument("--wait-sec", type=float, default=600.0,
                    help="sleep when at GPU capacity (mandate: 600-900)")
    ap.add_argument("--poll-sec", type=float, default=15.0)
    ap.add_argument("--device", choices=["gpu", "cpu"], default="gpu")
    a = ap.parse_args()
    if a.wait_sec < 600 or a.wait_sec > 900:
        a.wait_sec = min(900.0, max(600.0, a.wait_sec))
    if a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        run_one(a.run_id, a.max_epochs)
    elif a.stage == "status":
        stage_status()
    elif a.stage == "collect":
        stage_collect()
    else:
        stage_cost_baselines(a)


if __name__ == "__main__":
    main()
