#!/usr/bin/env python3
"""Phase V P3: foundation-model comparison with OFFICIAL pretrained weights.

Reuses (NOT forks) the P2-B machinery in run_phase5_b_scaling.py:
frozen 227-unit TRAINING_QUEUE_V3 selection (cluster-stratified, mode "clu"),
S2 CMSA_2020 items, frozen 16-cell holdout + P2 val threshold sweep, the
bce_w balanced recipe, and holdout_eval (pooled + per-cell + GeoTIFF).

Models (official weights, provenance in
work/external/foundation_weights/WEIGHT_PROVENANCE.json):
  prithvi - IBM-NASA Prithvi-EO-2.0-300M (Apache-2.0, sha256 faab2c8b...)
            Frozen ViT-L encoder, tokens at 16 px x 30 m = 480 m footprint.
            Band mapping: S2 B2/B3/B4/B8 -> HLS BLUE/GREEN/RED/NIR (x10000
            to DN scale, official mean/std); SWIR-1/SWIR-2 MISSING in our
            schema -> filled with official mean DN (normalized-space 0.0),
            documented degradation.
  anysat  - AnySat base via official torch.hub (MIT, sha256 ce1246...)
            Frozen encoder, one token per 30 m analysis pixel
            (patch_size=30 m), s2_degraded variant (4/10 bands, D2 audit
            convention) so items/dataset_checksum match the scratch runs.

Adaptation: frozen backbone + trainable 3-layer conv segmentation head;
logits bilinearly upsampled to the 30 m grid for loss/eval (Prithvi x16 =
token-resolution decisions, the small-patch limit under study).
LoRA NOT RUN (peft absent in env); full fine-tuning out of GPU budget
(recorded in the report). Scratch comparison comes free from the 180-run
P2-B matrix - scratch U-Net is NOT retrained.

Matrix (honest scoping: full seed x k x mode grid out of GPU budget):
  k = {20, 100} x seeds {42, 17} x models {prithvi, anysat} = 8 GPU runs,
  mode "clu" only, dataset_checksum asserted equal to the B-scaling
  counterpart run (B_unet_k<k>_clu_s<seed>_20261207).

GPU policy (Phase V coordination): GPUs 1,2 only (0,7 forbidden, 3 foreign,
4-8 reserved); before ANY launch (a) nvidia-smi total used < 4 GB,
(b) work/experiments_phase3/p2_geographic_diversity/PROGRESS.json
counts.running == 0 - if P2 is active we WAIT (--p2-wait-hours, default 3 h,
sleep-poll); if the window expires we proceed under the mandated
"one run per GPU" coexistence rule because FM runs need <4 GB and P2's
~3 GB jobs are never touched or killed. ONE FM run per GPU, max 2
concurrent, no new launches after --wait-hours.

Usage:
  python run_phase5_p3_foundation.py --stage run
  python run_phase5_p3_foundation.py --stage run --gpus 1,2 --wait-hours 8
  python run_phase5_p3_foundation.py --stage run-one --run-id FM_prithvi_frozen_k20_s42
  python run_phase5_p3_foundation.py --stage status
  python run_phase5_p3_foundation.py --stage collect
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
SCRIPTS_B = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_B))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

import run_phase5_b_scaling as bs  # noqa: E402  (REUSED machinery, no fork)
import phase2_fm_anysat as fma  # noqa: E402  (official AnySat hub harness)

EXP = REPO / "work/experiments_phase3/p3_foundation_models"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
RESULTS_CSV = bs.V1B / "phase2" / "FOUNDATION_MODEL_COMPARISON_FINAL.csv"

WEIGHTS = REPO / "work/external/foundation_weights"
PRITHVI_SHA256 = "faab2c8b776f0723f93431747603a7ec586a54fc45473613b4322c29752486e7"
ANYSAT_SHA256 = "ce1246527a28bade624048c448a1fa473ca85791b998f562ce2bcc3dcac93d4f"
PRITHVI_SNAP = next(iter(
    (Path("/data/yingda/.cache/huggingface/hub")
     / "models--ibm-nasa-geospatial--Prithvi-EO-2.0-300M/snapshots").iterdir()))

FM_MODELS = ["prithvi", "anysat"]
FM_KS = [20, 100]
FM_SEEDS = [42, 17]
ADAPT = "frozen"            # frozen backbone + trainable conv head
ADAPT_DOC = ("frozen pretrained backbone + trainable 3-layer conv seg head "
             "(128 hidden ch); logits bilinear-upsampled to the 30 m grid; "
             "LoRA NOT RUN (peft not installed); full fine-tuning out of "
             "GPU budget (3090, ViT-L 330M x ~235 items x 40 epochs)")
MAX_EPOCHS = 40
PATIENCE = 8
FEAT_CACHE_GB = 60          # RAM cap for the fp16 feature cache (LRU)

MODEL_IMPL_DOC = {
    "prithvi": "IBM-NASA Prithvi-EO-2.0-300M frozen encoder (PrithviMAE, "
               "official HF snapshot 9eb1b110, Apache-2.0, sha256 "
               "faab2c8b...) + trainable conv head; input = S2 B2/B3/B4/B8 "
               "-> HLS BLUE/GREEN/RED/NIR DN scale (x10000, official "
               "mean/std), SWIR-1/SWIR-2 mean-filled (MISSING, documented); "
               "tokens 16 px x 30 m = 480 m footprint, T=1",
    "anysat": "AnySat base frozen encoder (official torch.hub gastruc/AnySat "
              "commit 5f6f475, MIT, sha256 ce1246...; flash_attn=False "
              "official fallback, pretrained=True MANDATORY) + trainable "
              "conv head; s2_degraded variant (4/10 bands zero-filled after "
              "normalization, D2 audit convention), one token per 30 m px "
              "(patch_size=30 m), single-date T=1 DOY 274",
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha256_file(p: Path) -> str:
    return bs.ds.sha256_file(p)


def verify_weights() -> dict:
    out = {}
    for name, fname, expect in (
            ("prithvi", "Prithvi_EO_V2_300M.pt", PRITHVI_SHA256),
            ("anysat", "AnySat.pth", ANYSAT_SHA256)):
        p = WEIGHTS / fname
        if not p.exists():
            raise RuntimeError(f"official weight missing: {p}")
        got = sha256_file(p)
        if got != expect:
            raise RuntimeError(f"{fname} sha256 {got} != audited {expect}")
        out[name] = {"file": str(p.relative_to(REPO)), "sha256": got,
                     "bytes": p.stat().st_size}
    return out


def load_prithvi():
    """Official Prithvi-EO-2.0-300M encoder (FM02 conventions, D1 audit)."""
    import torch
    sys.path.insert(0, str(PRITHVI_SNAP))
    from prithvi_mae import PrithviMAE
    ckpt = WEIGHTS / "Prithvi_EO_V2_300M.pt"
    cfg = json.load(open(PRITHVI_SNAP / "config.json"))
    pc = cfg["pretrained_cfg"]
    model = PrithviMAE(img_size=pc["img_size"],
                       patch_size=tuple(pc["patch_size"]),
                       num_frames=pc["num_frames"], in_chans=pc["in_chans"],
                       embed_dim=pc["embed_dim"], depth=pc["depth"],
                       num_heads=pc["num_heads"],
                       decoder_embed_dim=pc["decoder_embed_dim"],
                       decoder_depth=pc["decoder_depth"],
                       decoder_num_heads=pc["decoder_num_heads"],
                       mlp_ratio=pc["mlp_ratio"],
                       coords_encoding=pc.get("coords_encoding") or [],
                       coords_scale_learn=pc.get("coords_scale_learn", False))
    sd = torch.load(ckpt, map_location="cpu", weights_only=True)
    if isinstance(sd, dict) and "model_state" in sd:
        sd = sd["model_state"]
    sd = {(k[7:] if k.startswith("module.") else k): v for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False)
    if missing or unexpected:
        raise RuntimeError(
            f"Prithvi load not exact: missing={len(missing)} "
            f"unexpected={len(unexpected)}")
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)

    def install_device_shim(vit):
        """With T=1 (vs pretrained num_frames=4) PrithviViT's
        interpolate_pos_encoding rebuilds the 3D sincos pos-embed on CPU
        (get_3d_sincos_pos_embed -> numpy); move it to the module device.
        No-op mathematically (FM02 ran CPU-only so never hit this)."""
        orig = vit.interpolate_pos_encoding

        def interp_fixed(sample_shape):
            pe = orig(sample_shape)
            return pe.to(next(vit.parameters()).device)

        vit.interpolate_pos_encoding = interp_fixed

    install_device_shim(model.encoder)
    return model, pc


PRITHVI_SLOTS = {"B2": 0, "B3": 1, "B4": 2, "B8": 3}  # -> HLS BLUE/GREEN/RED/NIR


def prithvi_features(model, pc, s, device="cpu") -> np.ndarray:
    """Frozen token features [D, gh, gw] for one 30 m-grid sample.

    Degraded 4/6-band input: present bands x10000 -> HLS DN scale + official
    mean/std; SWIR-1/SWIR-2 (and invalid px) fixed at official mean DN
    (normalized-space 0.0). Reflect-padded to a multiple of 16 px.
    Token layout verified against FM02 evidence (latent [1, 1+gh*gw, D]).
    """
    import torch
    mean = np.asarray(pc["mean"], dtype=np.float32)
    std = np.asarray(pc["std"], dtype=np.float32)
    H, W = s.x.shape[1:]
    hp, wp = ((H + 15) // 16) * 16, ((W + 15) // 16) * 16
    dn = np.full((6, hp, wp), mean[:, None, None], dtype=np.float32)
    for i, name in enumerate(s.band_names):
        slot = PRITHVI_SLOTS.get(name)
        if slot is None:
            continue
        b = s.x[i]
        m = np.isfinite(b)
        band = np.full((H, W), mean[slot], dtype=np.float32)
        band[m] = b[m] * 10000.0  # SR 0-1 -> HLS DN scale
        band = np.clip(band, 0.0, 10000.0)
        dn[slot, :H, :W] = band
    xt = torch.from_numpy((dn - mean[:, None, None]) / std[:, None, None])
    xt = xt[None, :, None]  # [B=1, C=6, T=1, H, W] (Prithvi PatchEmbed contract)
    with torch.no_grad():
        latent, _, _ = model.encoder(xt.to(device), mask_ratio=0.0)
    D = latent.shape[-1]
    gh, gw = hp // 16, wp // 16
    tok = latent[0, 1:].reshape(gh, gw, D).permute(2, 0, 1)
    assert tok.shape == (D, gh, gw), tok.shape
    return tok.cpu().numpy().astype(np.float16)


def anysat_features(model, s, stats) -> np.ndarray:
    """Official AnySat harness (phase2_fm_anysat conventions): [768, H, W]
    fp16 features on the 30 m analysis grid, s2_degraded variant."""
    return fma.extract_features(model, s, "s2_degraded", stats)


class ConvHead:
    """3-layer conv segmentation head (trainable part of the frozen recipe)."""

    def __init__(self, d_in: int, hidden: int = 128):
        import torch
        self.net = torch.nn.Sequential(
            torch.nn.Conv2d(d_in, hidden, 3, padding=1), torch.nn.ReLU(),
            torch.nn.Conv2d(hidden, hidden, 3, padding=1), torch.nn.ReLU(),
            torch.nn.Conv2d(hidden, 1, 3, padding=1))

    def parameters(self):
        return self.net.parameters()

    def state_dict(self):
        return self.net.state_dict()

    def load_state_dict(self, sd):
        self.net.load_state_dict(sd)

    def train(self, flag: bool = True):
        self.net.train(flag)

    def eval(self):
        self.net.eval()

    def to(self, device):
        self.net.to(device)
        return self


class FeatureCache:
    """fp16 numpy feature cache (LRU-capped; features live outside Git)."""

    def __init__(self, cap_gb: float = FEAT_CACHE_GB):
        self.d: dict[str, np.ndarray] = {}
        self.cap = int(cap_gb * (1 << 30))
        self.order: list[str] = []
        self.nbytes_total = 0
        self.extractions = 0

    def get(self, pid: str, fn):
        if pid in self.d:
            return self.d[pid]
        f = fn()
        self.extractions += 1
        self.d[pid] = f
        self.order.append(pid)
        self.nbytes_total += f.nbytes
        while self.nbytes_total > self.cap and self.order:
            old = self.order.pop(0)
            self.nbytes_total -= self.d.pop(old).nbytes
        return f


def fm_run(run_dir: Path, model_key: str, k: int, seed: int,
           max_epochs: int) -> dict:
    import torch
    from phase2_ablations import loss_value
    from phase3_v2_baseline import THRS
    from evaluate import per_cell_metrics

    t0 = time.time()
    run_dir.mkdir(parents=True, exist_ok=True)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    queue = bs.load_queue()
    spec = {"mode": "clu", "k": k, "seed": seed}
    units = bs.select_units(queue, spec)
    items = bs.build_items(units)
    val_items, hold_items = bs.load_eval_items()
    d_ck = bs.dataset_checksum_b(items)

    # dataset-checksum comparability with the scratch matrix (identical units)
    counterpart = bs.EXP / f"B_unet_k{k}_clu_s{seed}_{bs.TAG}" / "metrics.json"
    if counterpart.exists():
        ref = json.load(open(counterpart))["dataset_checksum"]
        if ref != d_ck:
            raise RuntimeError(
                f"dataset_checksum drift vs scratch counterpart {ref} != {d_ck}")

    wprov = verify_weights()
    if model_key == "prithvi":
        model, pc = load_prithvi()
        model = model.to(device)
        d_in, pc_ = int(pc["embed_dim"]), pc
        stats = None
    else:
        model = fma.load_anysat(pretrained=True)
        d_in = 768
        stats = None  # computed from train samples below (fm_anysat convention)

    # ---- load train samples, compute pos_weight / balanced pools ----------
    samples, skipped = [], []
    for it in items:
        s = bs.load_any_sample(it["cell_id"], it["product_id"],
                               it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    if model_key == "anysat":
        stats = bs.ds.compute_band_statistics(samples)

    def feats_for(it_key, s):
        if model_key == "prithvi":
            return cache.get(
                it_key, lambda: prithvi_features(model, pc_, s, device))
        return cache.get(it_key, lambda: anysat_features(model, s, stats))

    n_pos = sum(int(((s.label == 1) & s.eval_mask).sum()) for s in samples)
    n_neg = sum(int(((s.label == 0) & s.eval_mask).sum()) for s in samples)
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    is_pos = [bool(((s.label == 1) & s.eval_mask).any()) for s in samples]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))

    cache = FeatureCache()

    # ---- head --------------------------------------------------------------
    torch.manual_seed(seed)
    np.random.seed(seed)
    head = ConvHead(d_in).to(device)
    n_head_params = int(sum(p.numel() for p in head.parameters()))
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=1e-4)

    # ---- val samples + threshold sweep ------------------------------------
    val_s = [bs.load_any_sample(it["cell_id"], it["product_id"],
                                it["source_key"], it["region"])
             for it in val_items]

    def head_logits(fkey, s):
        f = feats_for(fkey, s)
        ft = torch.from_numpy(f[None].astype(np.float32)).to(device)
        lg = head.net(ft)
        gh, gw = lg.shape[-2:]
        up = torch.nn.functional.interpolate(
            lg, size=(max(gh * 16, s.label.shape[0]),
                      max(gw * 16, s.label.shape[1])),
            mode="bilinear", align_corners=False) \
            if model_key == "prithvi" else lg
        return up[0, 0, :s.label.shape[0], :s.label.shape[1]]

    def val_sweep():
        head.eval()
        probs = []
        with torch.no_grad():
            for it, s in zip(val_items, val_s):
                prob = torch.sigmoid(head_logits(it["product_id"], s)) \
                    .cpu().numpy()
                mask = s.eval_mask & (s.label != 255)
                if mask.sum() and ((s.label == 1) & mask).any():
                    probs.append((prob, s.label.astype(int), mask))
        out = {}
        for thr in THRS:
            ious = [per_cell_metrics(p, y, m, float(thr))["iou"]
                    for p, y, m in probs]
            out[thr] = (float(np.mean(ious)) if ious else None, len(ious))
        return out

    # ---- training loop (deep_train recipe: bce_w, balanced pairs) ---------
    history, best_val, best_thr, best_state = [], -1.0, 0.5, None
    pat = PATIENCE
    for ep in range(max_epochs):
        head.train()
        order = (pos_i[:kbal] * max(1, len(neg_i) // max(1, len(pos_i))) + neg_i) \
            if pos_i and neg_i else list(range(len(samples)))
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            opt.zero_grad(set_to_none=True)
            ep_loss = 0.0
            for i in b:
                s = samples[i]
                logits = head_logits(items[i]["product_id"], s)
                lab = torch.from_numpy(s.label.astype(np.float32)).to(device)
                lab[s.label == 255] = -1.0
                vld = torch.from_numpy(
                    s.eval_mask.astype(np.float32)).to(device)
                l = loss_value("bce_w", logits, lab, vld, pw)
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(head.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / len(b))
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
                          for kk, vv in head.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break

    hold = {}
    if best_state is not None:
        head.load_state_dict(best_state)
        torch.save({"state_dict": best_state, "head": "conv3x128"},
                   run_dir / "ckpt.pt")
        head.eval()
        hold_samples = [bs.load_any_sample(it["cell_id"], it["product_id"],
                                           it["source_key"], it["region"])
                        for it in hold_items]
        prob_cache: dict[str, np.ndarray] = {}

        def predict_fn(s):
            key = s.product_id
            if key not in prob_cache:
                with torch.no_grad():
                    prob_cache[key] = torch.sigmoid(
                        head_logits(key, s)).cpu().numpy()
            return prob_cache[key]

        hold = bs.holdout_eval(predict_fn, hold_samples, float(best_thr),
                               run_dir, grid_fn=bs.grid_of_any)

    return {"model_impl": MODEL_IMPL_DOC[model_key],
            "adaptation": ADAPT_DOC,
            "n_head_params": n_head_params,
            "feature_dim": d_in,
            "device": device,
            "weight_provenance": wprov[model_key],
            "n_train_items": len(samples),
            "n_items_skipped_empty": len(skipped),
            "n_train_pos_px": int(n_pos), "n_train_neg_px": int(n_neg),
            "pos_weight": pw,
            "feature_extractions": cache.extractions,
            "feature_cache_peak_gb": round(cache.nbytes_total / (1 << 30), 2),
            "best_val_poscell_iou": best_val,
            "val_thr_frozen": float(best_thr), "epochs_run": len(history),
            "history": history, "holdout": hold}


def run_one(run_id: str, max_epochs: int) -> None:
    t0 = time.time()
    model_key, k, seed = parse_run_id(run_id)
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    queue = bs.load_queue()
    units = bs.select_units(queue, {"mode": "clu", "k": k, "seed": seed})
    wprov = verify_weights()
    config = {
        "run_id": run_id, "stage": "phase5_P3_foundation_models",
        "model": model_key, "adaptation": ADAPT, "adaptation_meaning": ADAPT_DOC,
        "k": k, "mode": "clu",
        "mode_meaning": bs.MODE_CODEBOOK["clu"], "seed": seed,
        "task_convention": bs.TASK_CONVENTION, "target_source": bs.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(bs.QUEUE.relative_to(REPO)),
                               "sha256": bs.QUEUE_SHA256, "n_units": 227,
                               "n_clusters": 44},
            "holdout_freeze": {"path": str(bs.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": bs.FREEZE_SHA256, "n_holdout_cells": 16},
            "scratch_counterpart": f"B_unet_k{k}_clu_s{seed}_{bs.TAG} "
                                   "(dataset_checksum asserted equal; scratch "
                                   "runs reused from P2-B, NOT retrained)",
            "stage_d_eval_units": "EXCLUDED (never read, never model selection)",
        },
        "weights": wprov,
        "selection": {"n_units": len(units),
                      "units": [{"cell_id": u["cell_id"],
                                 "queue_cluster_id": u["queue_cluster_id"],
                                 "province": u["province"]}
                                for u in units]},
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4 (head only)",
                   "loss": "bce_w with train-pool pos_weight (deep recipe)",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on P2 val items",
                   "holdout_report_thresholds": ["frozen", "0.5"],
                   "feature_grid": ("Prithvi: 16px x 30m = 480 m tokens, "
                                    "logits upsampled x16 bilinear"
                                    if model_key == "prithvi" else
                                    "AnySat: 1 token per 30 m px") ,
                   "peft": "NOT INSTALLED -> LoRA NOT RUN",
                   "full_finetuning": "NOT RUN (out of GPU budget; see report)"},
        "model_impl": MODEL_IMPL_DOC[model_key],
        "git_commit": bs.git_full_sha(), "git_sha": bs.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    metrics = fm_run(run_dir, model_key, k, seed, max_epochs)
    out = {"run_id": run_id, "status": "OK", "model": model_key,
           "adaptation": ADAPT, "k": k, "mode": "clu", "seed": seed,
           "n_units": len(units),
           "n_holdout_cells": 16, "freeze_sha256": bs.FREEZE_SHA256,
           "wall_sec": round(time.time() - t0, 1), "git_sha": bs.git_sha(),
           "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    h = out.get("holdout", {})
    print("DONE", run_id, "val_iou:", out.get("best_val_poscell_iou"),
          "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (h.get("thr_frozen") or {}).get("pooled", {}).get("iou"),
          f"wall={out['wall_sec']}s", flush=True)


def parse_run_id(run_id: str) -> tuple[str, int, int]:
    parts = run_id.split("_")
    # FM_<model>_<adapt>_k<k>_s<seed>
    if len(parts) != 5 or parts[0] != "FM" or not parts[3].startswith("k") \
            or not parts[4].startswith("s"):
        raise ValueError(f"bad FM run id: {run_id}")
    return parts[1], int(parts[3][1:]), int(parts[4][1:])


def build_matrix() -> list[dict]:
    specs = []
    for k in FM_KS:
        for model in FM_MODELS:
            for seed in FM_SEEDS:
                specs.append({"run_id": f"FM_{model}_{ADAPT}_k{k}_s{seed}",
                              "model": model, "adaptation": ADAPT,
                              "k": k, "seed": seed})
    specs.sort(key=lambda s: (s["k"], FM_MODELS.index(s["model"]), s["seed"]))
    return specs


# ---------------- progress + GPU policy ------------------------------------

def load_or_init_progress(specs: list[dict]) -> dict:
    if PROGRESS.exists():
        p = json.load(open(PROGRESS))
    else:
        p = {"stage": "phase5_P3_foundation_models", "created_utc": utcnow(),
             "codebook": {"adaptation": ADAPT_DOC, "models": MODEL_IMPL_DOC,
                          "run_id_format": "FM_<model>_<adapt>_k<k>_s<seed>"},
             "gpu_policy": {"allowed": [1, 2], "forbidden": [0, 7],
                            "avoid": [3], "max_concurrent": 2,
                            "max_used_mib": 4096,
                            "p2_progress_gate":
                                "work/experiments_phase3/"
                                "p2_geographic_diversity/PROGRESS.json "
                                "counts.running must be 0"},
             "runs": {}}
    for s in specs:
        if s["run_id"] not in p["runs"]:
            p["runs"][s["run_id"]] = {"status": "pending", **s}
    p["counts"] = {
        st: sum(1 for r in p["runs"].values() if r.get("status") == st)
        for st in ("pending", "running", "completed", "failed")}
    p["updated_utc"] = utcnow()
    return p


def save_progress(p: dict) -> None:
    p["counts"] = {
        st: sum(1 for r in p["runs"].values() if r.get("status") == st)
        for st in ("pending", "running", "completed", "failed")}
    p["updated_utc"] = utcnow()
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def gpu_used_mib(gpu_id: int) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits",
         "-i", str(gpu_id)], text=True)
    return int(out.strip())


def p2_running() -> int:
    f = REPO / ("work/experiments_phase3/p2_geographic_diversity/PROGRESS.json")
    if not f.exists():
        return 0
    return int(json.load(open(f)).get("counts", {}).get("running", 0))


def stage_run(args) -> None:
    specs = build_matrix()
    p = load_or_init_progress(specs)
    gpus = [int(g) for g in args.gpus.split(",") if g.strip()]
    for g in gpus:
        if g in (0, 7):
            raise RuntimeError(f"GPU {g} is FORBIDDEN")
    deadline = time.time() + args.wait_hours * 3600
    pending = [s for s in specs
               if p["runs"][s["run_id"]]["status"] == "pending"]
    # resume check: verified completions are skipped; failed runs without
    # a valid metrics.json are reset to pending so a fixed code path can
    # retry them on scheduler restart
    for s in list(pending):
        mp = EXP / s["run_id"] / "metrics.json"
        if mp.exists() and json.load(open(mp)).get("status") == "OK":
            p["runs"][s["run_id"]]["status"] = "completed"
            pending.remove(s)
    for s in specs:
        st = p["runs"][s["run_id"]]
        if st.get("status") == "failed" and \
                not (EXP / s["run_id"] / "metrics.json").exists():
            st["status"] = "pending"
            if s not in pending:
                pending.append(s)
        elif st.get("status") == "running" and \
                not (EXP / s["run_id"] / "metrics.json").exists():
            pid = st.get("pid")
            alive = False
            if pid:
                try:
                    os.kill(int(pid), 0)
                    alive = True
                except (ProcessLookupError, PermissionError, ValueError):
                    alive = False
            if not alive:
                # orphaned child (scheduler died while it ran) - quarantine
                # the stale dir and requeue
                d = EXP / s["run_id"]
                if d.exists():
                    stamp = dt.datetime.now(dt.timezone.utc) \
                        .strftime("%Y%m%dT%H%M%SZ")
                    d.rename(EXP / f"{s['run_id']}.incomplete-{stamp}")
                st["status"] = "pending"
                if s not in pending:
                    pending.append(s)
    print(f"P3 matrix: {len(specs)} specs, pending {len(pending)}, "
          f"gpus {gpus}, wait_hours {args.wait_hours}", flush=True)
    save_progress(p)

    running: list[dict] = []
    p2_wait_deadline = time.time() + args.p2_wait_hours * 3600
    fallback_used = False
    while pending or running:
        # launch gate: strictly wait for P2 idle for --p2-wait-hours; after
        # that, proceed ONE run per GPU whenever the GPU has <4 GB used
        # (FM runs need <4 GB; P2's jobs are never touched/killed)
        p2 = p2_running()
        used = {r["gpu"] for r in running}
        free = [g for g in gpus if g not in used and gpu_used_mib(g) < 4096]
        gate_open = (p2 == 0) or (time.time() > p2_wait_deadline)
        if gate_open and not fallback_used and p2 != 0 and free:
            fallback_used = True
            print(f"P2-wait window ({args.p2_wait_hours} h) expired with "
                  f"{p2} P2 runs still active - proceeding under the "
                  "'one run per GPU, <4 GB used' coexistence rule "
                  f"({utcnow()})", flush=True)
            p.setdefault("coordination_log", []).append(
                {"utc": utcnow(), "event": "p2_wait_window_expired_proceed",
                 "p2_running": p, "gpu_mem_mib": {g: gpu_used_mib(g)
                                                  for g in gpus}})
        if pending and gate_open and len(running) < min(2, len(gpus)) \
                and time.time() <= deadline and free:
            while pending and free and len(running) < min(2, len(gpus)):
                spec = pending.pop(0)
                gpu = free.pop(0)
                rid = spec["run_id"]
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
                    stderr=subprocess.STDOUT,
                    start_new_session=True)
                running.append({"spec": spec, "proc": proc, "gpu": gpu,
                                "log": logf, "t0": time.time()})
                p["runs"][rid].update(status="running",
                                      started_utc=utcnow(), pid=proc.pid,
                                      gpu=gpu,
                                      p2_running_at_launch=p2)
                save_progress(p)
                print(f"launched {rid} pid={proc.pid} gpu={gpu} "
                      f"(p2_running={p2})", flush=True)
        elif pending and not running and time.time() > deadline:
            print(f"overall deadline exceeded with runs pending - stopping "
                  "scheduler; runs remain pending and resumable", flush=True)
            save_progress(p)
            break
        time.sleep(args.poll_sec)
        for rec in list(running):
            rc = rec["proc"].poll()
            if rc is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["spec"]["run_id"]
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            p["runs"][rid].update(
                status="completed" if done else "failed", ended_utc=utcnow(),
                wall_sec=round(time.time() - rec["t0"], 1), exit_code=rc,
                error=None if done else f"exit={rc} (see train.log)")
            save_progress(p)
            print(f"{'completed' if done else 'FAILED'} {rid} rc={rc}",
                  flush=True)
    save_progress(p)
    print("runner loop ended:", p["counts"], flush=True)


def stage_status() -> None:
    p = json.load(open(PROGRESS))
    print(json.dumps({"updated_utc": p["updated_utc"],
                      "counts": p["counts"]}, indent=1))
    for rid, r in p["runs"].items():
        if r.get("status") in ("running", "failed"):
            print(rid, r.get("status"), "gpu:", r.get("gpu"))


def _metric_row(spec: dict, met: dict) -> dict:
    hz = (met.get("holdout") or {}).get("thr_frozen") or {}
    h5 = (met.get("holdout") or {}).get("thr05") or {}
    pooled, pooled5 = hz.get("pooled") or {}, h5.get("pooled") or {}
    wp = met.get("weight_provenance") or {}
    return {"run_id": spec["run_id"], "family": "foundation_pretrained",
            "model": spec["model"], "adaptation": spec["adaptation"],
            "k": spec["k"], "mode": "clu", "seed": spec["seed"],
            "status": met.get("status", "OK"),
            "pretrained": True,
            "weight_sha256": wp.get("sha256", ""),
            "n_train_items": met.get("n_train_items"),
            "val_iou": met.get("best_val_poscell_iou"),
            "thr_frozen": met.get("val_thr_frozen"),
            "holdout_iou": pooled.get("iou"),
            "holdout_f1": pooled.get("f1"),
            "holdout_precision": pooled.get("precision"),
            "holdout_recall": pooled.get("recall"),
            "holdout_iou_thr05": pooled5.get("iou"),
            "holdout_mean_percell_iou": pooled.get("mean_per_cell_iou"),
            "n_holdout_cells": met.get("n_holdout_cells"),
            "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
            "epochs_run": met.get("epochs_run"),
            "wall_sec": met.get("wall_sec"),
            "git_sha": met.get("git_sha"),
            "run_dir": str((EXP / spec["run_id"]).relative_to(REPO))}


def _scratch_rows() -> list[dict]:
    """Every OK row of the P2-B matrix (clu main matrix + sel controls)."""
    rows = []
    with open(bs.RESULTS_CSV) as f:
        for r in csv.DictReader(f):
            if r.get("status") != "OK":
                continue
            rows.append({
                "run_id": r["run_id"], "family": "scratch_random_init",
                "model": r["model"],
                "adaptation": "full training from random init",
                "k": int(r["k"]), "mode": r["mode"], "seed": int(r["seed"]),
                "status": r["status"], "pretrained": False,
                "weight_sha256": "NONE (random init)",
                "n_train_items": r.get("n_train_items"),
                "val_iou": r.get("val_iou"), "thr_frozen": r.get("thr_frozen"),
                "holdout_iou": r.get("holdout_iou"),
                "holdout_f1": r.get("holdout_f1"),
                "holdout_precision": r.get("holdout_precision"),
                "holdout_recall": r.get("holdout_recall"),
                "holdout_iou_thr05": r.get("holdout_iou_thr05"),
                "holdout_mean_percell_iou": r.get("holdout_mean_percell_iou"),
                "n_holdout_cells": r.get("n_holdout_cells"),
                "freeze_sha256": r.get("freeze_sha256"),
                "epochs_run": r.get("epochs_run"), "wall_sec": r.get("wall_sec"),
                "git_sha": r.get("git_sha"), "run_dir": r.get("run_dir")})
    return rows


def stage_collect() -> None:
    specs = build_matrix()
    rows = _scratch_rows()
    for s in specs:
        mp = EXP / s["run_id"] / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": s["run_id"],
                         "family": "foundation_pretrained",
                         "model": s["model"], "adaptation": s["adaptation"],
                         "k": s["k"], "mode": "clu", "seed": s["seed"],
                         "status": "NOT_RUN", "pretrained": True,
                         "weight_sha256": "",
                         "run_dir": str((EXP / s["run_id"]).relative_to(REPO))})
            continue
        rows.append(_metric_row(s, json.load(open(mp))))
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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["run", "run-one", "status", "collect"],
                    default="run")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--gpus", default="1,2",
                    help="allowed GPU ids (0 and 7 forbidden, 3 avoided)")
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--wait-hours", type=float, default=8.0,
                    help="overall scheduler deadline (no new launches after)")
    ap.add_argument("--p2-wait-hours", type=float, default=3.0,
                    help="hours to strictly wait for P2 idle before falling "
                         "back to the one-run-per-GPU <4GB coexistence rule")
    ap.add_argument("--poll-sec", type=float, default=30.0)
    a = ap.parse_args()
    if a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        run_one(a.run_id, a.max_epochs)
    elif a.stage == "status":
        stage_status()
    else:
        stage_collect()


if __name__ == "__main__":
    main()
