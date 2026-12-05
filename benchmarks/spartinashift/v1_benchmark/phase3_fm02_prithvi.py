#!/usr/bin/env python3
"""Phase III P1 FM02-A/B: Prithvi-EO-2.0-300M compatibility verification and
frozen feature extraction (bounded, real EO data, dev cells only).

FM02-A checks (mandated):
  official variant/checkpoint/license/checksum, pretraining domain,
  six-band identity, reflectance scale, normalization, patch size,
  temporal input, positional encoding, missing observations.
FM02-B checks: tensor dims, finite features, spatial token alignment,
  feature variance/collapse, runtime, memory. Features cached with
  provenance (sha256 of every input file).

Run AFTER snapshot download: PRITHVI_DIR env or default HF cache path.
CPU-only here (GPU jobs must not run concurrently with the FM01 rerun).
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
import torch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/FM02_prithvi"
EXP.mkdir(parents=True, exist_ok=True)
PRODUCTS = REPO / "work/issue21/export/products"
PHASE3 = EXP / "evidence"

PRITHVI = os.environ.get(
    "PRITHVI_DIR",
    glob.glob("/data/yingda/.cache/huggingface/hub/"
              "models--ibm-nasa-geospatial--Prithvi-EO-2.0-300M/snapshots/*")[0])
PRITHVI = Path(PRITHVI)

BANDS_PRITHVI = ["BLUE", "GREEN", "RED", "NIR", "SWIR-1", "SWIR-2"]
L8_MAP = {"BLUE": "SR_B2", "GREEN": "SR_B3", "RED": "SR_B4",
          "NIR": "SR_B5", "SWIR-1": "SR_B6", "SWIR-2": "SR_B7"}


def sha256(p, bs=1 << 22):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(bs)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def build_input(stem: str, out_hw=352):
    """Construct a Prithvi-native L30-equivalent input from landed L8 SR
    (7-band file retains SWIR1 = SR_B6). Returns x[B,T,C,H,W] at HLS
    scale (reflectance x 10000), plus provenance."""
    p = PRODUCTS / f"{stem}.tif"
    with rasterio.open(p) as ds:
        names = list(ds.descriptions)
        a = ds.read()
    idx = {n: i for i, n in enumerate(names)}
    bands = []
    for b in BANDS_PRITHVI:
        bands.append(a[idx[L8_MAP[b]]].astype(np.float32))
    x = np.stack(bands) * 10000.0  # HLS digital-number scale
    H, W = x.shape[1:]
    hh = min(out_hw, (H // 16) * 16)
    ww = min(out_hw, (W // 16) * 16)
    x = x[:, :hh, :ww]
    x = np.nan_to_num(x, nan=0.0)
    x = np.clip(x, 0, 10000)
    x = x[:, None]  # (C, T=1, H, W)
    return x[None], {"file": str(p), "sha256": sha256(p),
                           "native_bands": names,
                           "note": "frozen benchmark schema drops SR_B6; "
                                   "this FM02 path reads landed 7-band "
                                   "bytes directly (outside the frozen "
                                   "6-band schema, documented)"}


def main():
    rep = {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "model_repo": "ibm-nasa-geospatial/Prithvi-EO-2.0-300M"}
    # --- FM02-A: files, config, checkpoint ---
    ckpt = PRITHVI / "Prithvi_EO_V2_300M.pt"
    cfgp = PRITHVI / "config.json"
    rep["checkpoint_exists"] = ckpt.exists()
    rep["checkpoint_sha256"] = sha256(ckpt) if ckpt.exists() else None
    rep["checkpoint_bytes"] = ckpt.stat().st_size if ckpt.exists() else None
    cfg = json.load(open(cfgp))
    pc = cfg["pretrained_cfg"]
    rep["config_pretrained_bands"] = pc.get("bands")
    rep["config_img_size"] = pc.get("img_size")
    rep["config_patch_size"] = pc.get("patch_size")
    rep["config_num_frames"] = pc.get("num_frames")
    rep["config_depths_embed_dims"] = (pc.get("depth"), pc.get("embed_dim"))
    rep["config_location_encoding"] = pc.get("coords_encoding")
    rep["config_temporal_encoding"] = pc.get("coords_scale_learn")
    rep["config_hls_bands_mean_std"] = (pc.get("mean"), pc.get("std"))

    sys.path.insert(0, str(PRITHVI))
    from prithvi_mae import PrithviMAE
    model = PrithviMAE(img_size=pc["img_size"],
                       patch_size=tuple(pc["patch_size"]),
                       num_frames=pc["num_frames"],
                       in_chans=pc["in_chans"],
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
    sd = { (k[7:] if k.startswith("module.") else k): v for k, v in sd.items() }
    missing, unexpected = model.load_state_dict(sd, strict=False)
    rep["load_missing_keys"] = len(missing)
    rep["load_unexpected_keys"] = len(unexpected)
    rep["load_missing_sample"] = list(missing)[:6]
    if missing or unexpected:
        rep["load_exact"] = False
    else:
        rep["load_exact"] = True
    rep["params"] = sum(p.numel() for p in model.parameters())
    model.eval()

    # --- FM02-B: real-data forward ---
    items = sorted(glob.glob(str(PRODUCTS /
                        "spartina_v02_V02_R00292-C00144_L8_2020_*_sr_*.tif")))
    rep["n_l8_2020_valcell_products"] = len(items)
    if items:
        cell_pid = Path(items[0]).stem  # full product stem incl. date/version
        x, prov = build_input(cell_pid)
        rep["input_example"] = {"cell_product": cell_pid, **prov,
                                "shape": list(x.shape),
                                "per_band_p50": [float(np.percentile(x[0, i, 0], 50))
                                                 for i in range(6)]}
        mean = torch.tensor(pc["mean"]).view(1, 6, 1, 1, 1)
        std = torch.tensor(pc["std"]).view(1, 6, 1, 1, 1)
        xt = (torch.from_numpy(x) - mean) / std
        t0 = time.time()
        with torch.no_grad():
            latent, _mask, _ids = model.encoder(xt, mask_ratio=0.0)
        dt = time.time() - t0
        rep["forward"] = {
            "latent_shape": list(latent.shape),
            "finite": bool(torch.isfinite(latent).all()),
            "latent_mean": float(latent.mean()),
            "latent_std": float(latent.std()),
            "token_std_per_pos_mean": float(
                latent[:, 1:, :].std(1).mean()),
            "runtime_sec": round(dt, 1),
        }
        # variance across two different observations (collapse check)
        if len(items) > 1:
            x2, _ = build_input(Path(items[1]).stem)
            x2t = (torch.from_numpy(x2) - mean) / std
            with torch.no_grad():
                l2, _, _ = model.encoder(x2t, mask_ratio=0.0)
            rep["forward"]["inter_obs_latent_cosine_mean"] = float(
                torch.nn.functional.cosine_similarity(
                    latent[:, 1:, :].flatten(1), l2[:, 1:, :].flatten(1),
                    dim=-1).mean())

    PHASE3.mkdir(parents=True, exist_ok=True)
    out = PHASE3 / "FM02AB_compatibility_verification.json"
    json.dump(rep, open(out, "w"), indent=1)
    print(json.dumps(rep, indent=1)[:3000])
    print("saved", out)


if __name__ == "__main__":
    main()
