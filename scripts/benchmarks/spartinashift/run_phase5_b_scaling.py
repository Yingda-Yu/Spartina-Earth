#!/usr/bin/env python3
"""Phase V P2-B: spatial scaling experiments on the expanded SpartinaSet cohort.

Owner-mandated run matrix (2026-12-07):
  k = 5/10/20/50/100/150/200 x seeds 42/17/2026/7/123 x models
      {RandomForest, U-Net, SegFormer-b0, dual-head U-Net}
  + plain-random-selection controls at k=20 and k=100 (geographic-diversity
    control; 2 extra configs x 5 seeds x 4 models).

Conventions (REUSED, not forked):
  - Training units are selected from the frozen 227-unit dev cohort
    work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json
    (document_checksum e6e336f6...; stage_d_eval 26 units NEVER touched).
  - Selection: cluster-stratified random across the 44 independent
    ecological-site clusters (`cluster_stratified_sample`, main matrix,
    mode code "clu"); plain seeded random without stratification is the
    control (mode code "sel").
  - Task/target: ID_S2_CMSA2020 convention — S2 products, CMSA_2020 binary
    label via dataset.binary_label ((y|background) & ~mixed & ~unknown).
    CM-SSM-2020 is never trained on (license conflict, V2 rule); its
    dual-window MAX support is recorded per unit for provenance.
  - Eval: the FROZEN fixed holdout 16 cells (freeze_sha256 0a064242...,
    work/experiments_phase3/scaling_v2/holdout_freeze.json) — identical to
    Phase IV for comparability. Val/threshold freezing uses the same P2
    positive val items the FHS freeze holds. stage_d_eval is never read.
  - Deep recipe: phase3_v2_baseline (U-Net resnet18 / bce_w / balanced
    sampling / train-pool-only stats / AdamW 1e-3 / threshold swept on P2
    val 0.30-0.70 / early stop patience 8 / holdout at frozen thr + 0.5).
    Dual-head = phase3_v2_baseline.DualHead (CMSA head "a" for eval).
    SegFormer-b0 = smp 0.4.0 Segformer(mit_b0, scratch) — the repo's
    existing implementation (Phase I E05 e05_segformer_b0_*); no new
    SegFormer code written.
  - RF recipe: train_classical.py Phase IV pipeline — features.feature_matrix
    variant "both" (raw B2/B3/B4/B8 + NDVI/NDWI/EVI), models.make_rf
    (300 trees, balanced_subsample), no normalization, threshold frozen on
    the same P2 val items; seeded pixel subsample cap recorded per run.

Engineering:
  - Persistent/resumable: each run writes config.json BEFORE compute and
    metrics.json on completion; the parent skips runs whose metrics.json
    exists and whose dataset_checksum re-verifies. Interrupted run dirs are
    quarantined (renamed *.incomplete-<utc>, never overwritten/removed).
  - RUN_ID = B_<model>_k<k>_<clu|sel>_s<seed>_20261207 (unique; fail if the
    dir exists). Run dirs: work/experiments_phase3/b_scaling_v3/<RUN_ID>/
    {config.json, train.log, metrics.json, predictions/, ckpt.pt}.
  - Global PROGRESS.json tracks the matrix (pending/running/completed/failed,
    per-k cell & cluster counts) for resumption by a later session.
  - Scheduling: RF runs are CPU children (CUDA hidden, pool of --rf-parallel);
    deep runs are GPU children, ONE experiment per GPU, GPUs restricted to
    --gpus (default 1,2,3 — GPU 0/7 forbidden, 4-8 reserved), at most
    --max-parallel concurrent GPU runs.

Usage:
  python run_phase5_b_scaling.py --stage run                 # full matrix
  python run_phase5_b_scaling.py --stage run --models rf     # RF only
  python run_phase5_b_scaling.py --stage run-one --run-id B_rf_k5_clu_s42_20261207
  python run_phase5_b_scaling.py --stage status
  python run_phase5_b_scaling.py --stage collect
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import functools
import hashlib
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(V1B))

import dataset as ds  # noqa: E402
import pilot_data as pd_  # noqa: E402
import phase3_fixed_holdout_scaling as fhs  # noqa: E402
from dataset import (analysis_grid_for_cell, apply_normalization,  # noqa: E402
                     compute_band_statistics)
from evaluate import per_cell_metrics, export_prediction_geotiff  # noqa: E402
from features import feature_matrix  # noqa: E402
from models import make_model, make_rf  # noqa: E402
from phase2_ablations import loss_value  # noqa: E402
from phase2_label_disagreement import binary_mask  # noqa: E402
from train import pad_to_size  # noqa: E402

EXP = REPO / "work/experiments_phase3/b_scaling_v3"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
EVAL_ITEMS_FROZEN = EXP / "eval_items_frozen_v1.json"
RESULTS_CSV = V1B / "phase2" / "PHASE5_B_SCALING_RESULTS.csv"
QUEUE = REPO / "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
QUEUE_SHA256 = "e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b"
HOLDOUT_FREEZE = REPO / "work/experiments_phase3/scaling_v2/holdout_freeze.json"
FREEZE_SHA256 = "0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d"

TAG = "20261207"
KS = [5, 10, 20, 50, 100, 150, 200]
SEEDS = [42, 17, 2026, 7, 123]
MODELS = ["rf", "unet", "segformer", "dualhead"]
CONTROL_KS = {20, 100}          # plain-random-selection controls (mode "sel")
MODE_CODEBOOK = {"clu": "cluster_stratified_random (main matrix)",
                 "sel": "plain random selection (geographic-diversity control)"}
MODEL_PROVENANCE = {
    "rf": "sklearn RandomForestClassifier (models.make_rf: n_estimators=300, "
          "max_depth=None, class_weight=balanced_subsample, n_jobs=16) on "
          "features.feature_matrix variant='both' (raw B2/B3/B4/B8 + "
          "NDVI/NDWI/EVI); Phase IV E01 pipeline (train_classical.py); "
          "no normalization (scale-free features)",
    "unet": "segmentation_models_pytorch 0.4.0 smp.Unet(resnet18, "
            "encoder_weights=None, classes=1) — phase3_v2_baseline recipe",
    "segformer": "segmentation_models_pytorch 0.4.0 smp.Segformer(mit_b0, "
                 "encoder_weights=None, classes=1) — existing repo "
                 "implementation (Phase I E05 e05_segformer_b0_*); no new "
                 "SegFormer code written",
    "dualhead": "phase3_v2_baseline.DualHead — shared smp UNet(resnet18) "
                "encoder-decoder, head a=CMSA_2020, head b=GEODATA_2020; "
                "holdout eval on head a",
}
TARGET_SOURCE = "CMSA_2020"
TASK_CONVENTION = "ID_S2_CMSA2020 (FHS convention)"
RF_MAX_TRAIN_PX = 2_000_000     # seeded subsample cap (recorded per run)
DEVICE = "cuda:0" if (os.environ.get("CUDA_VISIBLE_DEVICES", "") not in ("", "-1")
                      and __import__("torch").cuda.is_available()) else "cpu"

REGION_BY_SEGMENT = {
    "BOHAI_YELLOW_SEA": "Bohai_Sea", "YELLOW_SEA": "Yellow_Sea",
    "EAST_CHINA_SEA": "East_China_Sea", "SOUTH_CHINA_SEA": "South_China_Sea",
}

# ---------------- Stage D data layer (mirrors pilot_data conventions) -----

STAGE_D_INDEX = REPO / "work/spartinaset/stage_d/export/stage_d_export_index.json"
STAGE_D_PRODUCTS = REPO / "work/spartinaset/stage_d/export/products"
STAGE_D_LABELS = REPO / "work/spartinaset/stage_d/labels"

_ROLE_TOKEN = ds._ROLE_TOKEN


def _cell_short(cell_id: str) -> str:
    return cell_id.removeprefix("CNA10K-")


def sha256_json_blob(doc) -> str:
    blob = json.dumps(doc, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def git_full_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO), text=True).strip()
    except Exception:
        return "unknown"


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO)).decode().strip()
    except Exception:
        return "unknown"


@functools.lru_cache(maxsize=1)
def staged_index() -> dict[str, dict]:
    idx = json.load(open(STAGE_D_INDEX))
    return {p["product_id"]: p for p in idx["products"] if p["qa_gate_pass"]}


def staged_label_support_path(cell_id: str, source_key: str) -> Path:
    return STAGE_D_LABELS / _cell_short(cell_id) / ds.LABEL_SOURCES[source_key]["file"]


def resolve_staged_product_path(product_id: str, role: str) -> Path:
    if product_id not in staged_index():
        raise KeyError(f"{product_id}: not a QA-passed Stage D product")
    matches = sorted(STAGE_D_PRODUCTS.glob(
        f"spartinaset_staged_{product_id}{_ROLE_TOKEN[role]}*"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"{product_id} role {role}: expected 1 file, found {len(matches)}")
    return matches[0]


def staged_analysis_grid_for_cell(cell_id: str) -> dict:
    import rasterio
    probe = STAGE_D_LABELS / _cell_short(cell_id)
    supports = sorted(p for p in probe.glob("*_30m.tif"))
    if not supports:
        raise FileNotFoundError(f"no 30 m Stage D label supports for {cell_id}")
    with rasterio.open(supports[0]) as src:
        return {"transform": src.transform, "crs": src.crs,
                "height": src.height, "width": src.width}


def read_staged_eo_on_grid(product_id: str, grid: dict) -> dict:
    """Mirror of pilot_data.read_pilot_eo_on_grid for Stage D products."""
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    import rasterio
    entry = staged_index()[product_id]
    family = ds.SENSOR_FAMILY[entry["sensor"]]
    H, W = grid["height"], grid["width"]
    role = "vvvh" if family == "s1" else "sr"
    with rasterio.open(resolve_staged_product_path(product_id, role)) as src:
        bands = np.full((src.count, H, W), np.nan, dtype=np.float32)
        for b in range(1, src.count + 1):
            reproject(rasterio.band(src, b), bands[b - 1],
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32,
                      src_nodata=None, dst_nodata=np.nan)
        band_names = (ds.SAR_BANDS if family == "s1"
                      else ds.OPTICAL_BANDS[family])
        assert bands.shape[0] == len(band_names), (product_id, band_names)
    valid_role = "dualpol_valid_v2" if family == "s1" else "valid"
    with rasterio.open(resolve_staged_product_path(product_id, valid_role)) as vsrc:
        valid_native = np.asarray(vsrc.read(1)).astype(np.uint8)
        valid = np.full((H, W), 0.0, dtype=np.float32)
        reproject(valid_native, valid,
                  src_transform=vsrc.transform, src_crs=vsrc.crs,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                  resampling=Resampling.average, dst_dtype=np.float32)
        valid = valid >= ds.VALID_SUBPIXEL_FRACTION
    bands[:, ~valid] = np.nan
    if family != "s1":
        bands[bands <= 0] = np.nan
    return {"bands": bands, "valid": valid.astype(bool), "band_names": band_names,
            "sensor": entry["sensor"], "family": family}


def read_staged_label_on_grid(cell_id: str, source_key: str, grid: dict) -> dict:
    """Mirror of pilot_data.read_pilot_label_on_grid (band1 fraction avg,
    band2 occupancy nearest) for Stage D supports."""
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    import rasterio
    path = staged_label_support_path(cell_id, source_key)
    if not path.exists():
        raise FileNotFoundError(f"Stage D label support missing: {path}")
    H, W = grid["height"], grid["width"]
    with rasterio.open(path) as src:
        fraction = np.full((H, W), np.nan, dtype=np.float32)
        reproject(rasterio.band(src, 1), fraction,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                  resampling=Resampling.average, dst_dtype=np.float32,
                  src_nodata=float("nan"), dst_nodata=np.nan)
        occ = np.full((H, W), ds.UNKNOWN, dtype=np.uint8)
        reproject(rasterio.band(src, 2), occ,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                  resampling=Resampling.nearest, dst_dtype=np.uint8)
    return {"fraction": fraction, "occ": occ}


def load_staged_sample(cell_id: str, product_id: str, source_key: str,
                       region: str) -> ds.Sample:
    grid = staged_analysis_grid_for_cell(cell_id)
    eo = read_staged_eo_on_grid(product_id, grid)
    lab = read_staged_label_on_grid(cell_id, source_key, grid)
    family = ds.LABEL_SOURCES[source_key]["family"]
    label, eval_mask = ds.binary_label(lab["fraction"], lab["occ"], family)
    return ds.Sample(cell_id, product_id, source_key, eo["bands"], label,
                     eval_mask & eo["valid"], eo["valid"], eo["band_names"],
                     eo["sensor"], region)


# ---------------- unified dispatcher --------------------------------------

def load_any_sample(cell_id: str, product_id: str, source_key: str,
                    region: str) -> ds.Sample:
    if product_id.startswith("P83_"):
        return pd_.load_pilot_sample(cell_id, product_id, source_key, region)
    if product_id.startswith("SD_"):
        return load_staged_sample(cell_id, product_id, source_key, region)
    return ds.load_sample(cell_id, product_id, source_key, region)


def grid_of_any(cell_id: str, product_id: str) -> dict:
    if product_id.startswith("P83_"):
        return pd_.pilot_analysis_grid_for_cell(cell_id)
    if product_id.startswith("SD_"):
        return staged_analysis_grid_for_cell(cell_id)
    return analysis_grid_for_cell(cell_id)


def label_support_path_any(cell_id: str, source_key: str) -> Path:
    if cell_id.startswith("CNA10K-"):
        short = _cell_short(cell_id)
        if (pd_.PILOT_LABELS_DIR / short).is_dir():
            return pd_.pilot_label_support_path(cell_id, source_key)
        if (STAGE_D_LABELS / short).is_dir():
            return staged_label_support_path(cell_id, source_key)
    return ds.label_support_path(cell_id, source_key)


def dataset_checksum_b(items: list[dict]) -> str:
    """Dispatcher-aware sha256 over sorted 'label_name:sha256' per item
    (same convention as phase2_controlled_learning.dataset_checksum)."""
    lines = []
    for it in sorted(items, key=lambda d: (d["cell_id"], d["product_id"])):
        p = label_support_path_any(it["cell_id"], it["source_key"])
        lines.append(f"{p.name}:{ds.sha256_file(p)}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def cell_masks_any(cell_id: str, source_key: str):
    """(label {0,1,255}, valid) — pilot/staged/panel dispatcher (same
    contract as phase3_v2_baseline.cell_masks)."""
    leg = _leg_of_cell(cell_id)
    if leg == "pilot":
        return pd_.pilot_binary_mask(cell_id, source_key)
    if leg == "staged":
        grid = staged_analysis_grid_for_cell(cell_id)
        lab = read_staged_label_on_grid(cell_id, source_key, grid)
        return ds.binary_label(lab["fraction"], lab["occ"],
                               ds.LABEL_SOURCES[source_key]["family"])
    return binary_mask(cell_id, source_key)


_LEG_MAP: dict[str, str] | None = None


def _leg_of_cell(cell_id: str) -> str:
    global _LEG_MAP
    if _LEG_MAP is None:
        q = load_queue()
        _LEG_MAP = {u["cell_id"]: ("pilot" if u["cohort_leg"] == "pilot83_dev"
                                   else "staged") for u in q["dev_queue"]}
    if cell_id in _LEG_MAP:
        return _LEG_MAP[cell_id]
    return "panel"


# ---------------- frozen inputs -------------------------------------------

VOLATILE_KEYS = frozenset(
    {"generated_utc", "git_commit", "document_checksum", "checksum"})


def document_checksum(document: dict) -> str:
    """Canonical content checksum (spartina.benchmark.v02.acquisition
    convention: volatile keys excluded, sort_keys canonical JSON)."""
    body = {k: v for k, v in document.items() if k not in VOLATILE_KEYS}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def load_queue() -> dict:
    digest = document_checksum(json.load(open(QUEUE)))
    if digest != QUEUE_SHA256:
        raise RuntimeError(
            f"TRAINING_QUEUE_V3.json document_checksum mismatch: "
            f"{digest} != {QUEUE_SHA256}")
    q = json.load(open(QUEUE))
    units = q["dev_queue"]
    assert len(units) == 227, len(units)
    holdout = json.load(open(HOLDOUT_FREEZE))["holdout_cells"]
    bad = [u["cell_id"] for u in units if u["cell_id"] in holdout]
    if bad:
        raise RuntimeError(f"dev queue collides with frozen holdout: {bad}")
    eval_ids = {u["cell_id"] for u in q["stage_d_eval_excluded"]["units"]}
    if eval_ids & {u["cell_id"] for u in units}:
        raise RuntimeError("stage_d_eval units leaked into dev queue")
    return q


def cluster_stratified_sample(units: list[dict], k: int, seed: int) -> list[dict]:
    """Seeded proportional spread across the independent ecological-site
    clusters: clusters are visited round-robin in a seeded shuffled order,
    one unit per visit (units within a cluster pre-shuffled by the same
    seeded RNG); larger clusters therefore contribute proportionally more
    units as smaller ones exhaust. k <= n_units."""
    rng = np.random.default_rng(seed)
    by_cluster: dict[str, list[dict]] = {}
    for u in units:
        by_cluster.setdefault(u["queue_cluster_id"], []).append(u)
    cluster_ids = sorted(by_cluster)
    order = list(cluster_ids)
    rng.shuffle(order)
    pools = {c: list(by_cluster[c]) for c in cluster_ids}
    for c in cluster_ids:
        rng.shuffle(pools[c])
    selected, cursor = [], 0
    while len(selected) < k:
        progressed = False
        for c in order:
            if pools[c]:
                selected.append(pools[c].pop())
                progressed = True
                if len(selected) == k:
                    break
        if not progressed:
            break
    if len(selected) < k:
        raise RuntimeError(f"k={k} exceeds available units ({len(selected)})")
    return selected


def plain_random_sample(units: list[dict], k: int, seed: int) -> list[dict]:
    """Seeded uniform random selection — NO cluster stratification
    (geographic-diversity control)."""
    rng = np.random.default_rng(seed)
    ids = sorted(u["cell_id"] for u in units)
    pick = set(ids[i] for i in rng.permutation(len(ids))[:k])
    return [u for u in units if u["cell_id"] in pick]


def select_units(queue: dict, spec: dict) -> list[dict]:
    units = queue["dev_queue"]
    if spec["mode"] == "clu":
        sel = cluster_stratified_sample(units, spec["k"], spec["seed"])
    elif spec["mode"] == "sel":
        sel = plain_random_sample(units, spec["k"], spec["seed"])
    else:
        raise ValueError(spec["mode"])
    return sorted(sel, key=lambda u: u["cell_id"])


def build_items(units: list[dict]) -> list[dict]:
    """S2 QA-passed products of the selected units, FHS item convention."""
    items = []
    for u in units:
        region = REGION_BY_SEGMENT[u["coastal_segment"]]
        for p in u["products"]:
            if p["sensor"] == "sentinel2" and p["qa_gate_pass"]:
                items.append({"cell_id": u["cell_id"],
                              "product_id": p["product_id"],
                              "source_key": TARGET_SOURCE,
                              "region": region})
    return items


# ---------------- eval provenance (frozen once by the parent) --------------

def freeze_eval_items() -> dict:
    """One-time freeze of val/holdout item lists exactly via the FHS code
    path; children verify sha and reuse. Positive-bearing S2 CMSA_2020
    products of the 16 holdout cells; P2 positive val items."""
    if EVAL_ITEMS_FROZEN.exists():
        doc = json.load(open(EVAL_ITEMS_FROZEN))
        if doc["holdout_freeze_sha256"] != FREEZE_SHA256:
            raise RuntimeError("eval items freeze vs holdout_freeze mismatch")
        body = {k: doc[k] for k in ("holdout_cells", "val_items", "holdout_items")}
        if sha256_json_blob(body) != doc["provenance_sha256"]:
            raise RuntimeError("eval items provenance sha mismatch")
        return doc
    universe, pos_items, pilot_items, val_pos_items = fhs.build_universe()
    doc = fhs.freeze_holdout(universe, val_pos_items)
    if doc["freeze_sha256"] != FREEZE_SHA256:
        raise RuntimeError("holdout freeze checksum mismatch vs mandate")
    hold = set(doc["holdout_cells"])
    hold_items = [i for i in (pos_items + pilot_items) if i["cell_id"] in hold]
    body = {"holdout_cells": sorted(hold),
            "val_items": sorted(({'cell_id': i['cell_id'], 'product_id': i['product_id'],
                                  'source_key': i['source_key'], 'region': i['region']}
                                 for i in val_pos_items),
                                key=lambda d: (d['cell_id'], d['product_id'])),
            "holdout_items": sorted(({'cell_id': i['cell_id'], 'product_id': i['product_id'],
                                      'source_key': i['source_key'], 'region': i['region']}
                                     for i in hold_items),
                                    key=lambda d: (d['cell_id'], d['product_id']))}
    out = {"design": "P2-B eval provenance via phase3_fixed_holdout_scaling "
                     "(FHS) code path — positive-bearing S2 CMSA_2020 "
                     "products; identical holdout/val as Phase IV",
           "holdout_freeze_sha256": doc["freeze_sha256"],
           "holdout_freeze_file": str(HOLDOUT_FREEZE.relative_to(REPO)),
           "generated_utc": utcnow(), "git_sha": git_sha(),
           **body,
           "provenance_sha256": sha256_json_blob(body)}
    json.dump(out, open(EVAL_ITEMS_FROZEN, "w"), indent=1)
    print("FROZEN eval items:", EVAL_ITEMS_FROZEN,
          "n_holdout_items:", len(hold_items),
          "n_val_items:", len(body["val_items"]), flush=True)
    return out


def load_eval_items() -> tuple[list[dict], list[dict]]:
    doc = freeze_eval_items()
    return doc["val_items"], doc["holdout_items"]


# ---------------- run matrix ----------------------------------------------

def build_matrix(models: list[str] | None = None, ks: list[int] | None = None,
                 seeds: list[int] | None = None) -> list[dict]:
    models = models or MODELS
    ks = ks or KS
    seeds = seeds or SEEDS
    specs = []
    for k in ks:
        for model in models:
            for seed in seeds:
                specs.append({"run_id": f"B_{model}_k{k}_clu_s{seed}_{TAG}",
                              "model": model, "k": k, "mode": "clu",
                              "seed": seed})
        if k in CONTROL_KS:
            for model in models:
                for seed in seeds:
                    specs.append({"run_id": f"B_{model}_k{k}_sel_s{seed}_{TAG}",
                                  "model": model, "k": k, "mode": "sel",
                                  "seed": seed})
    specs.sort(key=lambda s: (s["model"] != "rf", s["k"], s["mode"],
                              MODELS.index(s["model"]), s["seed"]))
    return specs


# ---------------- metrics helpers -----------------------------------------

def pooled_counts(rows: list[dict]) -> dict | None:
    tp = sum(r["tp"] for r in rows)
    fp = sum(r["fp"] for r in rows)
    fn = sum(r["fn"] for r in rows)
    if not rows or (tp + fp + fn) == 0:
        return None
    iou = tp / (tp + fp + fn)
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision and recall else None)
    return {"iou": iou, "f1": f1, "precision": precision, "recall": recall,
            "tp": int(tp), "fp": int(fp), "fn": int(fn),
            "mean_per_cell_iou": float(np.mean([r["iou"] for r in rows]))}


def holdout_eval(predict_fn, hold_samples: list[ds.Sample], thr_frozen: float,
                 run_dir: Path, grid_fn=grid_of_any) -> dict:
    """Holdout16 evaluation at the frozen threshold AND at 0.5 (FHS/V2
    convention: pooled over positive-bearing products + per-cell IoU);
    predictions exported as native-grid GeoTIFFs."""
    rows_by_thr: dict[float, list[dict]] = {thr_frozen: [], 0.5: []}
    for s in hold_samples:
        prob = predict_fn(s)
        mask = s.eval_mask & (s.label != 255)
        if mask.sum() and ((s.label == 1) & mask).any():
            for t in rows_by_thr:
                m = per_cell_metrics(prob, s.label.astype(int), mask, float(t))
                rows_by_thr[t].append({"cell_id": s.cell_id,
                                       "product_id": s.product_id,
                                       **{k: m[k] for k in
                                          ("tp", "fp", "fn", "iou", "f1",
                                           "precision", "recall")}})
    out = {}
    for t, rows in rows_by_thr.items():
        tag = "thr_frozen" if t == thr_frozen else "thr05"
        out[tag] = {"threshold": float(t), "n_cells": len({r["cell_id"] for r in rows}),
                    "n_products": len(rows), "pooled": pooled_counts(rows)}
    rows = rows_by_thr[thr_frozen]
    if rows:
        # export predictions at the frozen threshold
        pred_dir = run_dir / "predictions"
        for s in hold_samples:
            mask = s.eval_mask & (s.label != 255)
            if not (mask.sum() and ((s.label == 1) & mask).any()):
                continue
            prob = predict_fn(s)
            export_prediction_geotiff(
                np.nan_to_num(prob, nan=0.0),
                (np.nan_to_num(prob, nan=0.0) >= thr_frozen).astype(np.uint8),
                grid_fn(s.cell_id, s.product_id),
                pred_dir / f"pred_{s.product_id}.tif")
        out["per_cell"] = rows
    return out


# ---------------- RF runner (Phase IV pipeline) ---------------------------

def rf_train(run_dir: Path, samples: list[ds.Sample], seed: int,
             val_items: list[dict], hold_items: list[dict]) -> dict:
    X_parts, y_parts, names_ref = [], [], None
    for s in samples:
        feats, names = feature_matrix(s.x, s.band_names, "s2", "both")
        names_ref = names_ref or names
        assert names == names_ref, s.product_id
        mask = s.eval_mask & np.isfinite(feats).all(axis=0)
        X = feats[:, mask].T
        y = s.label[mask].astype(int)
        if X.shape[0]:
            X_parts.append(X)
            y_parts.append(y)
    Xtr = np.concatenate(X_parts)
    ytr = np.concatenate(y_parts)
    sub = None
    if Xtr.shape[0] > RF_MAX_TRAIN_PX:
        rng = np.random.default_rng(seed)
        idx = rng.permutation(Xtr.shape[0])[:RF_MAX_TRAIN_PX]
        Xtr, ytr = Xtr[idx], ytr[idx]
        sub = {"max_train_px": RF_MAX_TRAIN_PX, "n_used": int(idx.shape[0]),
               "seeded": True}
    print(f"rf: train px={Xtr.shape[0]} feats={Xtr.shape[1]} "
          f"pos_frac={ytr.mean():.5f}", flush=True)
    clf = make_rf(seed)
    t0 = time.time()
    clf.fit(Xtr, ytr)
    fit_sec = round(time.time() - t0, 1)

    def prob_map(it):
        s = load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
        feats, _ = feature_matrix(s.x, s.band_names, "s2", "both")
        mask = s.eval_mask & np.isfinite(feats).all(axis=0)
        p = np.full(s.label.shape, np.nan, dtype=np.float32)
        if mask.any():
            p[mask] = clf.predict_proba(feats[:, mask].T)[:, 1]
        return np.nan_to_num(p, nan=0.0), s

    # threshold frozen on the P2 positive val items (train_classical sweep)
    best_t, best_iou = 0.5, -1.0
    for t in np.arange(0.30, 0.701, 0.05):
        ious = []
        for it in val_items:
            p, s = prob_map(it)
            mask = s.eval_mask & (s.label != 255)
            if mask.sum() and ((s.label == 1) & mask).any():
                r = per_cell_metrics(p, s.label.astype(int), mask, float(t))
                if r["iou"] is not None and np.isfinite(r["iou"]):
                    ious.append(r["iou"])
        if ious and np.mean(ious) > best_iou:
            best_iou, best_t = float(np.mean(ious)), float(t)
    hold_samples = [load_any_sample(it["cell_id"], it["product_id"],
                                    it["source_key"], it["region"])
                    for it in hold_items]

    def rf_predict(s):
        feats, _ = feature_matrix(s.x, s.band_names, "s2", "both")
        mask = s.eval_mask & np.isfinite(feats).all(axis=0)
        p = np.full(s.label.shape, np.nan, dtype=np.float32)
        if mask.any():
            p[mask] = clf.predict_proba(feats[:, mask].T)[:, 1]
        return np.nan_to_num(p, nan=0.0)

    hold = holdout_eval(rf_predict, hold_samples, best_t, run_dir)
    return {"model_impl": MODEL_PROVENANCE["rf"], "n_train_pixels": int(Xtr.shape[0]),
            "n_features": int(Xtr.shape[1]), "feature_names": names_ref,
            "pixel_subsample": sub, "fit_sec": fit_sec,
            "best_val_poscell_iou": best_iou, "val_thr_frozen": best_t,
            "holdout": hold}


# ---------------- deep runner (phase3_v2_baseline recipe) -----------------

def _prep_single(s: ds.Sample, stats):
    x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
    y = s.label.astype(np.float32)
    y[s.label == 255] = -1.0
    return x, y, s.eval_mask.astype(np.float32)


def deep_train(run_dir: Path, model_key: str, samples: list[ds.Sample],
               items: list[dict], seed: int, max_epochs: int,
               val_items: list[dict], hold_items: list[dict]) -> dict:
    import torch
    from phase3_v2_baseline import DualHead, THRS

    stats = compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items + hold_items:
        g = grid_of_any(it["cell_id"], it["product_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32
    dual = model_key == "dualhead"

    PRE = []
    for s in samples:
        x, y, v = _prep_single(s, stats)
        if dual:
            ca, va = cell_masks_any(s.cell_id, "CMSA_2020")
            cb, vb = cell_masks_any(s.cell_id, "GEODATA_2020")
            ya = ca.astype(np.float32); ya[ca == 255] = -1.0
            yb = cb.astype(np.float32); yb[cb == 255] = -1.0
            PRE.append((x, ya, va.astype(np.float32), yb, vb.astype(np.float32)))
        else:
            PRE.append((x, y, v))

    torch.manual_seed(seed); np.random.seed(seed)
    n_ch = samples[0].x.shape[0]
    if dual:
        model = DualHead(n_ch, seed)
    else:
        model = make_model(model_key if model_key != "dualhead" else "unet",
                           n_ch, seed)
    model = model.to(DEVICE)
    n_params = int(sum(p.numel() for p in model.parameters()))
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    if dual:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()
                        + ((p[3] == 1) & (p[4] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()
                        + ((p[3] == 0) & (p[4] > 0.5)).sum()) for p in PRE)
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()
                       or ((p[3] == 1) & (p[4] > 0.5)).any()) for p in PRE]
    else:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()) for p in PRE)
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()) for p in PRE]
    pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))

    VAL = []
    for it in val_items:
        s = load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
        x, y, v = _prep_single(s, stats)
        VAL.append((x, y, v, s))

    def pad_x(x):
        return torch.nn.functional.pad(
            torch.from_numpy(x.copy()),
            (0, pad_hw[1] - x.shape[2], 0, pad_hw[0] - x.shape[1]),
            mode="reflect")

    def forward(model, xt):
        if dual:
            return model(xt, "a")
        return model(xt)

    def val_sweep():
        model.eval()
        probs = []
        with torch.no_grad():
            for x, y, v, s in VAL:
                xt, yt, vt = pad_to_size(
                    torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                    torch.from_numpy(v.copy()), *pad_hw)
                logits = forward(model, xt[None].to(DEVICE)).squeeze(1)
                prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                    :y.shape[0], :y.shape[1]]
                mask = v.astype(bool) & (y != -1)
                if mask.sum() and ((y == 1) & mask).any():
                    probs.append((prob, y.astype(int), mask))
        out = {}
        for thr in THRS:
            ious = [per_cell_metrics(p, y, m, float(thr))["iou"]
                    for p, y, m in probs]
            out[thr] = (float(np.mean(ious)) if ious else None, len(ious))
        return out

    history, best_val, best_thr, best_state = [], -1.0, 0.5, None
    pat, patience, t0 = 8, 8, time.time()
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
                x_in = pad_x(PRE[i][0])[None].to(DEVICE)
                if dual:
                    _, ya, va, yb, vb = PRE[i]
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
                    l = (loss_value("bce_w", la, yat.to(DEVICE), vat.to(DEVICE), pw)
                         + loss_value("bce_w", lb, ybt.to(DEVICE), vbt.to(DEVICE), pw)) / 2
                else:
                    x, y, v = PRE[i]
                    xt, yt, vt = pad_to_size(
                        torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                        torch.from_numpy(v.copy()), *pad_hw)
                    logits = model(xt[None].to(DEVICE)).squeeze(1).squeeze(0)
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
            pat = patience
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break

    hold = {}
    if best_state is not None:
        model.load_state_dict(best_state)
        torch.save({"state_dict": best_state}, run_dir / "ckpt.pt")
        hold_samples = [load_any_sample(it["cell_id"], it["product_id"],
                                        it["source_key"], it["region"])
                        for it in hold_items]

        def deep_predict(s):
            x, _, _ = _prep_single(s, stats)
            h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
            w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
            xt, _, _ = pad_to_size(
                torch.from_numpy(x.copy()),
                torch.from_numpy(np.zeros(x.shape[1:], np.float32)),
                torch.from_numpy(np.zeros(x.shape[1:], np.float32)), h, w)
            model.eval()
            with torch.no_grad():
                logits = forward(model, xt[None].to(DEVICE)).squeeze(1)
            return torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]

        hold = holdout_eval(deep_predict, hold_samples, float(best_thr), run_dir)

    return {"model_impl": MODEL_PROVENANCE[model_key], "n_params": n_params,
            "device": DEVICE, "pad_hw": list(pad_hw),
            "n_train_pos_px": int(n_pos), "n_train_neg_px": int(n_neg),
            "pos_weight": pw, "best_val_poscell_iou": best_val,
            "val_thr_frozen": float(best_thr), "epochs_run": len(history),
            "history": history, "holdout": hold}


# ---------------- run-one --------------------------------------------------

def spec_by_id(run_id: str) -> dict:
    for s in build_matrix():
        if s["run_id"] == run_id:
            return s
    raise KeyError(f"{run_id}: not in the frozen P2-B matrix")


def run_one(run_id: str, max_epochs: int) -> None:
    t0 = time.time()
    spec = spec_by_id(run_id)
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    # the parent pre-creates the dir (for train.log) right before dispatch;
    # a stale dir without metrics.json must not exist here (the parent
    # quarantines it) — never overwrite a dir with content
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(
            f"refusing to write into non-empty existing dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    queue = load_queue()
    units = select_units(queue, spec)
    items = build_items(units)
    val_items, hold_items = load_eval_items()
    n_clusters = len({u["queue_cluster_id"] for u in units})
    d_ck = dataset_checksum_b(items)

    config = {
        "run_id": run_id, "stage": "phase5_P2B_spatial_scaling_v3",
        "model": spec["model"], "k": spec["k"], "mode": spec["mode"],
        "mode_meaning": MODE_CODEBOOK[spec["mode"]], "seed": spec["seed"],
        "tag": TAG, "task_convention": TASK_CONVENTION,
        "target_source": TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(QUEUE.relative_to(REPO)),
                               "sha256": QUEUE_SHA256, "n_units": 227,
                               "n_clusters": 44},
            "holdout_freeze": {"path": str(HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": FREEZE_SHA256, "n_holdout_cells": 16},
            "eval_items_frozen": {"path": str(EVAL_ITEMS_FROZEN.relative_to(REPO)),
                                  "sha256": sha256_json_blob(json.load(open(EVAL_ITEMS_FROZEN)))},
            "stage_d_eval_units": "EXCLUDED (never read, never model selection)",
        },
        "selection": {
            "function": "cluster_stratified_sample(units, k, seed)"
            if spec["mode"] == "clu" else "plain_random_sample(units, k, seed)",
            "n_units": len(units),
            "n_clusters_touched": n_clusters,
            "units": [{"cell_id": u["cell_id"], "cohort_leg": u["cohort_leg"],
                       "queue_cluster_id": u["queue_cluster_id"],
                       "province": u["province"],
                       "coastal_segment": u["coastal_segment"],
                       "n_products_s2": u["sensor_product_counts"].get("sentinel2", 0),
                       "cmssm2020_positive_km2_max_dual_window":
                           u["label_support_availability"]["cmssm2020_positive_km2_max_dual_window"]}
                      for u in units],
        },
        "items": {"n_items": len(items),
                  "n_units_with_s2_items": len({i["cell_id"] for i in items}),
                  "s2_products_in_units": sum(u["sensor_product_counts"].get("sentinel2", 0) for u in units),
                  "note": "13 dev units carry no landed products (empty "
                          "product list in the frozen queue); they are "
                          "selected by k but contribute no items",
                  "label_semantics": "dataset.binary_label: (y|background) & "
                                     "~mixed & ~unknown; y = fraction >= 0.90; "
                                     "no verified negatives (background WEAK/UNKNOWN)"},
        "dataset_checksum": d_ck,
        "git_commit": git_full_sha(), "git_sha": git_sha(),
        "recipe": {"max_epochs": max_epochs, "patience": 8,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "bce_w (phase2_ablations.loss_value) with train-pool pos_weight",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on P2 positive val items",
                   "holdout_report_thresholds": ["frozen", "0.5"],
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg observation pairs (phase3 recipe)"},
        "model_impl": MODEL_PROVENANCE[spec["model"]],
        "generated_utc": utcnow(),
        "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in items:
        s = load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                            it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: units={len(units)} clusters={n_clusters} items={len(items)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)

    if spec["model"] == "rf":
        metrics = rf_train(run_dir, samples, spec["seed"], val_items, hold_items)
    else:
        metrics = deep_train(run_dir, spec["model"], samples, items,
                             spec["seed"], max_epochs, val_items, hold_items)

    out = {"run_id": run_id, "status": "OK",
           "model": spec["model"], "k": spec["k"], "mode": spec["mode"],
           "seed": spec["seed"], "n_units": len(units),
           "n_clusters_touched": n_clusters,
           "n_train_items": len(samples), "n_items_skipped_empty": len(skipped),
           "n_holdout_cells": 16,
           "freeze_sha256": FREEZE_SHA256, "dataset_checksum": d_ck,
           "wall_sec": round(time.time() - t0, 1), "git_sha": git_sha(),
           "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    h = out.get("holdout", {})
    print("DONE", run_id,
          "val_iou:", out.get("best_val_poscell_iou"),
          "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (h.get("thr_frozen") or {}).get("pooled", {}).get("iou"),
          "holdout_f1:", (h.get("thr_frozen") or {}).get("pooled", {}).get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- progress + scheduler ------------------------------------

def load_or_init_progress(specs: list[dict]) -> dict:
    if PROGRESS.exists():
        p = json.load(open(PROGRESS))
    else:
        p = {"stage": "phase5_P2B_spatial_scaling_v3", "created_utc": utcnow(),
             "host": socket.gethostname(),
             "codebook": {"mode": MODE_CODEBOOK, "models": MODEL_PROVENANCE,
                          "run_id_format": "B_<model>_k<k>_<clu|sel>_s<seed>_20261207"},
             "inputs": {"training_queue": str(QUEUE.relative_to(REPO)),
                        "queue_sha256": QUEUE_SHA256,
                        "holdout_freeze": str(HOLDOUT_FREEZE.relative_to(REPO)),
                        "freeze_sha256": FREEZE_SHA256},
             "quarantined": [], "runs": {}}
    for s in specs:
        if s["run_id"] not in p["runs"]:
            p["runs"][s["run_id"]] = {"status": "pending", **s}
    p["matrix"] = {"n_runs_total": len(specs),
                   "ks": KS, "seeds": SEEDS, "models": MODELS,
                   "controls": {str(k): "sel" for k in sorted(CONTROL_KS)}}
    _recount(p)
    return p


def _recount(p: dict) -> None:
    counts = {"completed": 0, "failed": 0, "running": 0, "pending": 0}
    per_k: dict[str, dict] = {}
    for rid, r in p["runs"].items():
        st = r.get("status", "pending")
        counts[st if st in counts else "pending"] += 1
        if st == "completed":
            key = f"k{r['k']}"
            slot = per_k.setdefault(key, {"k": r["k"], "runs": 0})
            slot["runs"] += 1
            slot.setdefault("units", []).append(r.get("n_units"))
            slot.setdefault("clusters", []).append(r.get("n_clusters_touched"))
            slot.setdefault("models", {})
            slot["models"][r["model"]] = slot["models"].get(r["model"], 0) + 1
    for slot in per_k.values():
        u = [x for x in slot.get("units", []) if x is not None]
        c = [x for x in slot.get("clusters", []) if x is not None]
        slot.pop("units", None); slot.pop("clusters", None)
        if u:
            slot["n_units_min_max"] = [int(min(u)), int(max(u))]
        if c:
            slot["n_clusters_min_max"] = [int(min(c)), int(max(c))]
    p["counts"] = counts
    p["per_k"] = {k: per_k[k] for k in sorted(per_k, key=lambda s: int(s[1:]))}
    p["updated_utc"] = utcnow()


def save_progress(p: dict) -> None:
    _recount(p)
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def _verify_completed(rid: str, spec: dict) -> dict | None:
    """Return the run's metrics dict when the result file exists, the spec
    fields match, and the dataset checksum re-verifies; else None."""
    m = EXP / rid / "metrics.json"
    if not m.exists():
        return None
    try:
        met = json.load(open(m))
        if met.get("status") != "OK":
            return None
        if (met.get("model"), met.get("k"), met.get("mode"), met.get("seed")) != \
                (spec["model"], spec["k"], spec["mode"], spec["seed"]):
            return None
        queue = load_queue()
        units = select_units(queue, spec)
        items = build_items(units)
        if dataset_checksum_b(items) != met.get("dataset_checksum"):
            return None
        return met
    except Exception as exc:
        print(f"verify {rid}: FAILED ({exc})", flush=True)
        return None


def _metric_fields(met: dict) -> dict:
    """Copy the summary fields PROGRESS.json tracks per completed run
    (no wall_sec here — the dispatcher records its own wall time)."""
    hz = ((met.get("holdout") or {}).get("thr_frozen") or {}).get("pooled") or {}
    return {"n_units": met.get("n_units"),
            "n_clusters_touched": met.get("n_clusters_touched"),
            "n_train_items": met.get("n_train_items"),
            "holdout_iou": hz.get("iou"), "holdout_f1": hz.get("f1"),
            "val_thr_frozen": met.get("val_thr_frozen")}


def _quarantine_incomplete(rid: str, p: dict) -> None:
    """An existing dir that is NOT a verified completion is moved aside
    (bytes preserved, never overwritten/removed) so the run can restart."""
    d = EXP / rid
    if d.exists():
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        kind = "invalid" if (d / "metrics.json").exists() else "incomplete"
        target = EXP / f"{rid}.{kind}-{stamp}"
        d.rename(target)
        p["quarantined"].append({"run_id": rid, "moved_to": target.name,
                                 "kind": kind, "utc": utcnow()})
        print(f"quarantined dir: {rid} -> {target.name} ({kind})", flush=True)


_STOP = False


def _on_sig(signum, frame):
    global _STOP
    _STOP = True
    print(f"received signal {signum} — stopping after current children exit",
          flush=True)


def stage_run(args) -> None:
    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)
    freeze_eval_items()
    specs = build_matrix(args.models, args.ks, args.seeds)
    p = load_or_init_progress(specs)
    for s in specs:
        rid = s["run_id"]
        if p["runs"][rid].get("status") == "completed":
            continue
        met = _verify_completed(rid, s)
        if met:
            p["runs"][rid].update(status="completed", **s, **_metric_fields(met))
            print("resume: completed", rid, flush=True)
        else:
            _quarantine_incomplete(rid, p)
            if p["runs"][rid].get("status") in ("running", "failed"):
                p["runs"][rid]["status"] = "pending"

    gpu_specs = [s for s in specs if p["runs"][s["run_id"]]["status"] == "pending"
                 and s["model"] != "rf"]
    rf_specs = [s for s in specs if p["runs"][s["run_id"]]["status"] == "pending"
                and s["model"] == "rf"]
    gpus = [g.strip() for g in args.gpus.split(",") if g.strip()]
    for g in gpus:
        if g in ("0", "7"):
            raise RuntimeError(f"GPU {g} is FORBIDDEN (shared/heavy)")
    free_gpus = list(gpus)
    max_par = min(args.max_parallel, len(gpus))
    print(f"matrix: {len(specs)} specs | pending GPU={len(gpu_specs)} "
          f"RF={len(rf_specs)} | gpus={gpus} max_parallel={max_par} "
          f"rf_parallel={args.rf_parallel} max_epochs={args.max_epochs}",
          flush=True)
    save_progress(p)

    running: list[dict] = []   # GPU children {spec, proc, gpu, t0}
    rf_running: list[dict] = []
    log = lambda *a: print(*a, flush=True)

    def launch(spec, cuda, gpu=None):
        rid = spec["run_id"]
        run_dir = EXP / rid
        run_dir.mkdir(parents=True, exist_ok=False)
        env = dict(os.environ)
        env["CUDA_VISIBLE_DEVICES"] = cuda
        env["PYTHONPATH"] = "src"
        logf = open(run_dir / "train.log", "w")
        proc = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--stage", "run-one",
             "--run-id", rid, "--max-epochs", str(args.max_epochs)],
            cwd=str(REPO), env=env, stdout=logf, stderr=subprocess.STDOUT)
        rec = {"spec": spec, "proc": proc, "gpu": gpu, "t0": time.time(),
               "pid": proc.pid, "log": logf}
        p["runs"][rid].update(status="running", started_utc=utcnow(),
                              pid=proc.pid, gpu=gpu or "cpu")
        save_progress(p)
        log(f"launched {rid} pid={proc.pid} gpu={gpu or 'cpu'}")
        return rec

    while not _STOP and (gpu_specs or rf_specs or running or rf_running):
        while gpu_specs and len(running) < max_par and free_gpus:
            gpu = free_gpus.pop(0)
            running.append(launch(gpu_specs.pop(0), gpu, gpu))
        while rf_specs and len(rf_running) < args.rf_parallel:
            rf_running.append(launch(rf_specs.pop(0), ""))
        time.sleep(args.poll_sec)
        for pool, is_gpu in ((running, True), (rf_running, False)):
            for rec in list(pool):
                rc = rec["proc"].poll()
                if rc is None:
                    continue
                pool.remove(rec)
                rec["log"].close()
                rid = rec["spec"]["run_id"]
                met = _verify_completed(rid, rec["spec"])
                done = met is not None
                fields = _metric_fields(met) if done else {}
                p["runs"][rid].update(
                    status="completed" if done else "failed",
                    ended_utc=utcnow(),
                    wall_sec=round(time.time() - rec["t0"], 1),
                    exit_code=rc,
                    error=None if done else f"exit={rc} (see train.log)",
                    **fields)
                if is_gpu:
                    free_gpus.append(rec["gpu"])
                save_progress(p)
                log(f"{'completed' if done else 'FAILED'} {rid} "
                    f"rc={rc} wall={round(time.time() - rec['t0'], 1)}s")
    save_progress(p)
    log(f"runner loop ended: {_recount(p) or ''}{p['counts']}")


def stage_status() -> None:
    p = json.load(open(PROGRESS))
    _recount(p)
    print(json.dumps({"updated_utc": p["updated_utc"],
                      "counts": p["counts"],
                      "per_k": p["per_k"]}, indent=1))
    running = [rid for rid, r in p["runs"].items() if r["status"] == "running"]
    failed = [rid for rid, r in p["runs"].items() if r["status"] == "failed"]
    if running:
        print("running:", running)
    if failed:
        print("failed:", failed)


def stage_collect() -> None:
    specs = build_matrix()
    rows = []
    for s in specs:
        rid = s["run_id"]
        mp = EXP / rid / "metrics.json"
        cp = EXP / rid / "config.json"
        if not mp.exists():
            rows.append({"run_id": rid, "model": s["model"], "k": s["k"],
                         "mode": s["mode"], "seed": s["seed"],
                         "status": "NOT_RUN",
                         "run_dir": str((EXP / rid).relative_to(REPO))})
            continue
        met = json.load(open(mp))
        cfg = json.load(open(cp)) if cp.exists() else {}
        hz = (met.get("holdout") or {}).get("thr_frozen") or {}
        h5 = (met.get("holdout") or {}).get("thr05") or {}
        pooled = hz.get("pooled") or {}
        pooled5 = h5.get("pooled") or {}
        rows.append({"run_id": rid, "model": s["model"], "k": s["k"],
                     "mode": s["mode"], "seed": s["seed"],
                     "status": met.get("status", "OK"),
                     "n_units": met.get("n_units"),
                     "n_clusters_touched": met.get("n_clusters_touched"),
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
                     "dataset_checksum": (met.get("dataset_checksum") or "")[:16],
                     "epochs_run": met.get("epochs_run"),
                     "wall_sec": met.get("wall_sec"),
                     "git_sha": met.get("git_sha"),
                     "run_dir": str((EXP / rid).relative_to(REPO))})
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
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
    ap.add_argument("--models", default=None,
                    help="comma subset of " + ",".join(MODELS))
    ap.add_argument("--ks", default=None, help="comma subset of " + ",".join(map(str, KS)))
    ap.add_argument("--seeds", default=None, help="comma subset of " + ",".join(map(str, SEEDS)))
    ap.add_argument("--gpus", default="1,2,3",
                    help="allowed GPU ids (0 and 7 are forbidden)")
    ap.add_argument("--max-parallel", type=int, default=3,
                    help="max concurrent GPU runs (one per GPU)")
    ap.add_argument("--rf-parallel", type=int, default=4,
                    help="max concurrent CPU RF runs")
    ap.add_argument("--max-epochs", type=int, default=40,
                    help="epoch cap per deep run (FHS convention default 40)")
    ap.add_argument("--poll-sec", type=float, default=5.0)
    a = ap.parse_args()
    if a.models:
        a.models = [m for m in a.models.split(",") if m]
    if a.ks:
        a.ks = [int(x) for x in a.ks.split(",") if x]
    if a.seeds:
        a.seeds = [int(x) for x in a.seeds.split(",") if x]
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
