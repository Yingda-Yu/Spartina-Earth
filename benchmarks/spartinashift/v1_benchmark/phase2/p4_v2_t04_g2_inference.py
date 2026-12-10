#!/usr/bin/env python3
"""Phase V P4 (Agent D) — T04 cross-year: 2020-trained U-Net inferred on the
G2 2024/2025 management-observation acquisitions (label-independent).

Design (pre-specified before any G2 pixel was read):
  - Model: existing checkpoint B_unet_k200_clu_s42_20261207 (U-Net resnet18,
    4-ch S2, phase3_v2_baseline recipe). Normalization statistics are
    RECOMPUTED deterministically from the identical train pool (selection
    re-verified via dataset_checksum) — the checkpoint stores weights only.
  - Inference grid: each cell's pilot 30 m analysis grid, so 2020 baseline
    predictions and 2024/2025 predictions are pixel-aligned.
  - Thresholds: 0.30 (run's val_thr_frozen, frozen on P2 val items) and 0.5.
    No threshold is selected on G2 data (no labels exist there anyway).
  - What this track IS: label-free predicted-positive-area comparison across
    years for the same cells, plus in-domain 2020 IoU vs CMSA_2020 for
    context (training-pool cells = fit, not generalization).
  - What this track is NOT: a temporal-drift metric. G2 cells carry
    management events M3/M4 (Chongming N-coast treatment started 2024-12;
    Jiuduansha): 2024-autumn = PRE/MID-treatment, 2025 = post-treatment.
    Any 2020->2024/2025 change may be treatment-driven vegetation change,
    NOT model drift. Reported separately, never merged.

Run dir: work/experiments_phase3/p4_spartinashift_v2/V2_T04_g2_crossyear_s42/
  {config.json, train.log (this log), metrics.json, predictions/}
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
PH2 = V1B / "phase2"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import dataset as ds  # noqa: E402
import pilot_data as pd_  # noqa: E402
import run_phase5_b_scaling as B  # noqa: E402
from evaluate import export_prediction_geotiff, per_cell_metrics  # noqa: E402
from models import make_model  # noqa: E402
from train import pad_to_size  # noqa: E402

CKPT_RUN = "B_unet_k200_clu_s42_20261207"
CKPT = REPO / f"work/experiments_phase3/b_scaling_v3/{CKPT_RUN}/ckpt.pt"
REF_METRICS = REPO / f"work/experiments_phase3/b_scaling_v3/{CKPT_RUN}/metrics.json"
RUN_ID = "V2_T04_g2_crossyear_s42"
RUN_DIR = REPO / f"work/experiments_phase3/p4_spartinashift_v2/{RUN_ID}"
COHORTS = PH2 / "SPARTINASHIFT_V2_TRACK_COHORTS.json"
DEVICE = "cpu"          # inference-only; GPU stays free for P2/P4 training


def log(*a) -> None:
    print(*a, flush=True)


def read_g2_s2_on_grid(pid: str, grid: dict) -> dict:
    """G2 S2 sr/valid onto `grid` — mirror of B.read_staged_eo_on_grid with
    the G2 export layout (roles sr/valid, files spartinaset_g2_<PID>_*)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    prod = REPO / "work/spartinaset/g2/export/products"
    sr = sorted(prod.glob(f"spartinaset_g2_{pid}_sr_*.tif"))
    va = sorted(prod.glob(f"spartinaset_g2_{pid}_valid_*.tif"))
    assert len(sr) == 1 and len(va) == 1, (pid, sr, va)
    H, W = grid["height"], grid["width"]
    bands = np.full((4, H, W), np.nan, dtype=np.float32)
    with rasterio.open(sr[0]) as src:
        assert src.count == 4, (pid, src.count)
        for b in range(1, 5):
            reproject(rasterio.band(src, b), bands[b - 1],
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32,
                      src_nodata=None, dst_nodata=np.nan)
    with rasterio.open(va[0]) as vsrc:
        valid_native = np.asarray(vsrc.read(1)).astype(np.uint8)
        valid = np.full((H, W), 0.0, dtype=np.float32)
        reproject(valid_native, valid,
                  src_transform=vsrc.transform, src_crs=vsrc.crs,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                  resampling=Resampling.average, dst_dtype=np.float32)
        valid = valid >= ds.VALID_SUBPIXEL_FRACTION
    bands[:, ~valid] = np.nan
    bands[bands <= 0] = np.nan
    return {"bands": bands, "valid": valid.astype(bool),
            "band_names": ds.OPTICAL_BANDS["s2"]}


def g2_manifest(pid: str) -> dict:
    return json.load(open(REPO / "work/spartinaset/g2/export/manifests/"
                                f"{pid}.json"))


def main() -> None:
    t0 = time.time()
    RUN_DIR.mkdir(parents=True, exist_ok=False)
    ref = json.load(open(REF_METRICS))
    thr_frozen = float(ref["val_thr_frozen"])
    cohorts = json.load(open(COHORTS))
    g2doc = cohorts["cohorts"]["T04/multiyear_cells"]
    cells = g2doc["cells"]

    # ---- rebuild the identical train pool (checksum-verified) -------------
    queue = B.load_queue()
    spec = {"k": 200, "mode": "clu", "seed": 42}
    units = B.select_units(queue, spec)
    items = B.build_items(units)
    ck = B.dataset_checksum_b(items)
    assert ck == ref["dataset_checksum"], (ck, ref["dataset_checksum"])
    log(f"train pool re-verified: {len(items)} items, dataset_checksum ok")
    samples = []
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if s.eval_mask.any():
            samples.append(s)
    log(f"train pool samples usable: {len(samples)} (empty skipped)")
    stats = ds.compute_band_statistics(samples)

    import torch
    torch.manual_seed(42)
    model = make_model("unet", 4, 42)
    sd = torch.load(CKPT, map_location="cpu", weights_only=False)
    model.load_state_dict(sd["state_dict"])
    model = model.to(DEVICE).eval()
    log("checkpoint loaded:", CKPT.name)

    def predict(bands: np.ndarray, valid: np.ndarray) -> np.ndarray:
        """prob map for a 4-band normalized stack (NaN->0), 30 m grid."""
        x = bands.copy()
        for i, name in enumerate(ds.OPTICAL_BANDS["s2"]):
            st = stats[name]
            m = np.isfinite(x[i])
            x[i][m] = (x[i][m] - st["mean"]) / st["std"]
        x = np.nan_to_num(x, nan=0.0).astype(np.float32)
        h = ((x.shape[1] + 31) // 32) * 32
        w = ((x.shape[2] + 31) // 32) * 32
        xt, _, _ = pad_to_size(
            torch.from_numpy(x),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)), h, w)
        with torch.no_grad():
            logits = model(xt[None].to(DEVICE)).squeeze(1)
        prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
        return prob[:bands.shape[1], :bands.shape[2]]

    # ---- inference over G2 2024/2025 + 2020 baselines ---------------------
    g2_index = json.load(open(REPO / "work/spartinaset/g2/export/"
                                    "g2_export_index.json"))["products"]
    pred_dir = RUN_DIR / "predictions"
    rows, ctx_rows = [], []
    for cid in cells:
        grid = pd_.pilot_analysis_grid_for_cell(cid)
        u = next(x for x in queue["dev_queue"] if x["cell_id"] == cid)
        # 2024/2025 G2 S2 products (label-independent)
        g2_s2 = sorted(p["product_id"] for p in g2_index
                       if p["cell_id"] == cid and p["sensor"] == "sentinel2"
                       and p["qa_gate_pass"])
        idx_by_pid = {p["product_id"]: p for p in g2_index}
        for pid in g2_s2:
            m = g2_manifest(pid)
            ie = idx_by_pid[pid]
            eo = read_g2_s2_on_grid(pid, grid)
            prob = predict(eo["bands"], eo["valid"])
            n_valid = int(eo["valid"].sum())
            rec = {"cell_id": cid, "product_id": pid,
                   "eo_year": int(ie["year"]),
                   "tertile": ie.get("tertile") or pid.split("_")[-1],
                   "obs_date": str(m.get("acquisition_utc_planned", ""))[:10],
                   "management_event": ie.get("management_event"),
                   "interpretation_caveat": m.get("event_selection", {}).get(
                       "interpretation_caveat", ""),
                   "n_valid_px_30m": n_valid,
                   "n_valid_km2": round(n_valid * 900.0 / 1e6, 4)}
            for thr, tag in ((thr_frozen, "thr_frozen"), (0.5, "thr05")):
                npos = int(((prob >= thr) & eo["valid"]).sum())
                rec[f"pred_pos_px_{tag}"] = npos
                rec[f"pred_pos_km2_{tag}"] = round(npos * 900.0 / 1e6, 4)
                rec[f"pred_pos_frac_valid_{tag}"] = round(
                    npos / max(n_valid, 1), 6)
            rec["treatment_confounded"] = True
            rows.append(rec)
            export_prediction_geotiff(
                np.nan_to_num(prob, nan=0.0),
                (np.nan_to_num(prob, nan=0.0) >= thr_frozen).astype(np.uint8),
                grid, pred_dir / f"pred_{pid}.tif")
            log("G2 pred:", pid, "pos_km2@%.2f" % thr_frozen,
                rec["pred_pos_km2_thr_frozen"])
        # 2020 baseline: same model on the 2020 P83 S2 products
        for p in u["products"]:
            if p["sensor"] != "sentinel2" or not p["qa_gate_pass"]:
                continue
            s = pd_.load_pilot_sample(cid, p["product_id"], "CMSA_2020",
                                      "Yellow_Sea")
            prob = predict(s.x, s.valid)
            mask = s.eval_mask & (s.label != 255)
            rec = {"cell_id": cid, "product_id": p["product_id"],
                   "eo_year": 2020, "tertile": p["tertile"],
                   "in_k200_s42_train_pool":
                       cid in {x["cell_id"] for x in units},
                   "n_eval_px": int(mask.sum())}
            for thr, tag in ((thr_frozen, "thr_frozen"), (0.5, "thr05")):
                npos = int(((prob >= thr) & s.valid & (s.label != 255)).sum())
                rec[f"pred_pos_px_{tag}"] = npos
                rec[f"pred_pos_km2_{tag}"] = round(npos * 900.0 / 1e6, 4)
            if mask.sum() and ((s.label == 1) & mask).any():
                mtr = per_cell_metrics(prob, s.label.astype(int), mask,
                                       thr_frozen)
                rec["iou_vs_cmsa2020_thr_frozen"] = mtr["iou"]
                rec["f1_vs_cmsa2020_thr_frozen"] = mtr["f1"]
                rec["note"] = ("training-pool cell: 2020 IoU is fit, not "
                               "generalization" if rec["in_k200_s42_train_pool"]
                               else "cell NOT in k200_s42 train pool "
                                    "(cluster-level neighbourhood may still "
                                    "be seen)")
            ctx_rows.append(rec)
            export_prediction_geotiff(
                np.nan_to_num(prob, nan=0.0),
                (np.nan_to_num(prob, nan=0.0) >= thr_frozen).astype(np.uint8),
                grid, pred_dir / f"pred_{p['product_id']}.tif")
            log("2020 pred:", p["product_id"], "iou:",
                rec.get("iou_vs_cmsa2020_thr_frozen"))

    metrics = {
        "run_id": RUN_ID,
        "track": "T04_cross_year_label_free",
        "status": "OK",
        "model_checkpoint": str(CKPT.relative_to(REPO)),
        "checkpoint_run": CKPT_RUN,
        "train_pool_verification": {
            "n_items": len(items), "dataset_checksum": ck,
            "matches_checkpoint_run": True,
            "n_usable_samples": len(samples)},
        "thresholds": {"thr_frozen": thr_frozen,
                       "thr_frozen_provenance":
                           "B_unet_k200_clu_s42 val_thr_frozen (P2 val items)",
                       "thr05": 0.5},
        "cohort": {
            "n_cells": len(cells), "cells": cells,
            "training_year": 2020, "inference_years": [2024, 2025],
            "n_g2_s2_products": len(rows),
            "label_support_2024_2025": "NONE — label-independent acquisition",
            "management_events": sorted({r["management_event"] for r in rows
                                         if r["management_event"]}),
        },
        "g2_predictions": rows,
        "baseline_2020_predictions": ctx_rows,
        "interpretation_caveat":
            "M3/M4 management treatment: 2024-autumn observations are PRE/"
            "MID-treatment (Chongming N-coast treatment STARTED 2024-12), "
            "2025 is post-treatment. Predicted-area changes 2020->2024/2025 "
            "are a CONFOUNDED MIX of model behaviour and real (treatment-"
            "driven) vegetation change; never report as pure temporal drift.",
        "confirmatory_status": "exploratory (label-free; no accuracy claim)",
        "wall_sec": round(time.time() - t0, 1),
        "device": DEVICE,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                       time.gmtime()),
    }
    json.dump(metrics, open(RUN_DIR / "metrics.json", "w"), indent=1)
    log("DONE", RUN_ID, f"n_g2_preds={len(rows)} wall={metrics['wall_sec']}s")


if __name__ == "__main__":
    main()
