#!/usr/bin/env python3
"""Phase V P4 (Agent D): SpartinaShift V2 GPU tracks — T02 / T03 / T06 (+T07).

Reuses the Phase V P2-B machinery (run_phase5_b_scaling.py — NOT forked):
selection, item building, eval-item freezing, deep recipe (deep_train),
holdout_eval, dataset checksumming, run-dir conventions.

Owner-mandated GPU policy (enforced here):
  - GPU 0/7 FORBIDDEN. GPU 3 occupied by a foreign job — avoided.
  - GPUs 1/2 authorized but shared with the P2 agent: launch only when
    nvidia-smi shows <4 GB used on that GPU AND
    work/experiments_phase3/p2_geographic_diversity/PROGRESS.json has 0
    'running' entries; otherwise sleep 900 s and re-check (max ~6 h).
  - ONE experiment per GPU, max 2 concurrent. Never kill foreign processes.

Run matrix (frozen before any evaluation; seed 42 single-seed because of
GPU starvation; 3 folds max per track):
  V2_T02_loo_northseg_s42     U-Net, train = dev minus Bohai_Yellow+Yellow
  V2_T02_loo_centralseg_s42   train = dev minus East_China_Sea
  V2_T02_loo_southseg_s42     train = dev minus South_China_Sea
  V2_T03_loo_provjiangsu_s42  train = dev minus Jiangsu
  V2_T03_loo_provse_s42       train = dev minus Zhejiang+Fujian
  V2_T03_loo_provsouth_s42    train = dev minus Guangdong+Guangxi
  V2_T06_fusion_k100_s42      6-ch (S2 B2/B3/B4/B8 + S1 VV/VH) U-Net on the
                              B_unet_k100_clu_s42 unit selection (same-tertile
                              S1+S2 pairs), eval on fusion holdout pairs
  V2_T06_s2only_k100_s42      4-ch S2-only control on the identical unit
                              selection and identical holdout S2 inputs
  V2_T07_modalitydrop_s42     inference-only child (runs after V2_T06_fusion):
                              fusion ckpt with S1 zeroed / S2 zeroed / full,
                              S2-only control unmodified — missing-modality
                              protocol on identical holdout items

EVALUATION COHORTS / FLAGS (frozen here, before any run):
  - T02/T03 eval = held-out region's dev units (SILVER CMSA_2020 labels;
    exploratory — SILVER, and thresholds inherit the frozen P2-val protocol).
  - T06/T07 eval = frozen 16-cell holdout (exploratory standard), fusion
    items restricted to cells with same-tertile S1+S2 pairs (coverage
    recorded). The 26 stage_d_eval units are NEVER read.

RUN_ID: V2_<track>_<variant>_s<seed>; run dirs
  work/experiments_phase3/p4_spartinashift_v2/<RUN_ID>/
  {config.json BEFORE compute, train.log, metrics.json, predictions/, ckpt.pt}

Usage:
  python run_phase5_p4_spartinashift_v2.py --stage plan
  python run_phase5_p4_spartinashift_v2.py --stage run [--gpus 1,2]
  python run_phase5_p4_spartinashift_v2.py --stage run-one --run-id <ID>
  python run_phase5_p4_spartinashift_v2.py --stage t07
  python run_phase5_p4_spartinashift_v2.py --stage status
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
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
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import dataset as ds  # noqa: E402
import run_phase5_b_scaling as B  # noqa: E402
from evaluate import per_cell_metrics  # noqa: E402
from models import make_model  # noqa: E402
from phase3_v2_baseline import THRS  # noqa: E402

EXP = REPO / "work/experiments_phase3/p4_spartinashift_v2"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
RESULTS_CSV = V1B / "phase2" / "SPARTINASHIFT_V2_FINAL_RESULTS.csv"
COHORTS = V1B / "phase2" / "SPARTINASHIFT_V2_TRACK_COHORTS.json"
P2_PROGRESS = REPO / "work/experiments_phase3/p2_geographic_diversity/PROGRESS.json"
ALLOWED_GPUS = {"1", "2"}
GPU_MEM_MAX_USED_GB = 4.0
WAIT_POLL_SEC = 900            # 15 min per owner policy
WAIT_MAX_SEC = 6 * 3600        # ~6 h total

TAG = "20261208"
SEED = 42
MAX_EPOCHS = 40
T06_K = 100

# ---- region folds (identical definitions to the support matrix) -----------
T02_GROUPS = {
    "northseg": {"segs": ["BOHAI_YELLOW_SEA", "YELLOW_SEA"]},
    "centralseg": {"segs": ["EAST_CHINA_SEA"]},
    "southseg": {"segs": ["SOUTH_CHINA_SEA"]},
}
T03_GROUPS = {
    "provjiangsu": {"provs": ["Jiangsu"]},
    "provse": {"provs": ["Zhejiang", "Fujian"]},
    "provsouth": {"provs": ["Guangdong", "Guangxi"]},
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def region_eval_items(queue: dict, kind: str, fold: str) -> list[dict]:
    """S2 QA-passed CMSA_2020 items of the held-out region (eval cohort)."""
    spec = (T02_GROUPS if kind == "T02" else T03_GROUPS)[fold]
    key = "segs" if kind == "T02" else "provs"
    field = "coastal_segment" if kind == "T02" else "province"
    out = []
    for u in queue["dev_queue"]:
        if u[field] in spec[key]:
            out.extend(B.build_items([u]))
    return sorted(out, key=lambda d: (d["cell_id"], d["product_id"]))


def region_train_items(queue: dict, kind: str, fold: str) -> list[dict]:
    spec = (T02_GROUPS if kind == "T02" else T03_GROUPS)[fold]
    key = "segs" if kind == "T02" else "provs"
    field = "coastal_segment" if kind == "T02" else "province"
    out = []
    for u in queue["dev_queue"]:
        if u[field] not in spec[key]:
            out.extend(B.build_items([u]))
    return sorted(out, key=lambda d: (d["cell_id"], d["product_id"]))


# ---- fusion data layer (per-leg adapters over the shared readers) ---------
def fusion_pairs_for_unit(u: dict) -> list[dict]:
    """Same-cell, same-year(2020), same-tertile S1+S2 QA-passed pairs
    (SpartinaShift SARFUSE convention: natural-availability pairing)."""
    s2, s1 = {}, {}
    for p in u["products"]:
        if not p["qa_gate_pass"] or p["year"] != 2020:
            continue
        if p["sensor"] == "sentinel2":
            s2[p["tertile"]] = p["product_id"]
        elif p["sensor"] == "sentinel1":
            s1[p["tertile"]] = p["product_id"]
    return [{"s2": s2[t], "s1": s1[t], "tertile": t}
            for t in sorted(set(s2) & set(s1))]


def load_fusion_any(cell_id: str, s2_pid: str, s1_pid: str, source_key: str,
                    region: str) -> ds.Sample:
    """Stack raw VV/VH onto the optical bands on the cell's analysis grid;
    validity = optical & SAR; NaN never synthesized (dataset.load_fusion_sample
    semantics, extended to the pilot/staged legs via the shared readers)."""
    if s2_pid.startswith("P83_"):
        grid = B.pd_.pilot_analysis_grid_for_cell(cell_id)
        eo_o = B.pd_.read_pilot_eo_on_grid(s2_pid, grid)
        eo_s = B.pd_.read_pilot_eo_on_grid(s1_pid, grid)
        lab = B.pd_.read_pilot_label_on_grid(cell_id, source_key, grid)
    elif s2_pid.startswith("SD_"):
        grid = B.staged_analysis_grid_for_cell(cell_id)
        eo_o = B.read_staged_eo_on_grid(s2_pid, grid)
        eo_s = B.read_staged_eo_on_grid(s1_pid, grid)
        lab = B.read_staged_label_on_grid(cell_id, source_key, grid)
    else:
        return ds.load_fusion_sample(cell_id, s2_pid, s1_pid, source_key,
                                     region)
    label, eval_mask = ds.binary_label(
        lab["fraction"], lab["occ"], ds.LABEL_SOURCES[source_key]["family"])
    valid = eo_o["valid"] & eo_s["valid"]
    x = np.concatenate([eo_o["bands"], eo_s["bands"]], axis=0)
    x[:, ~valid] = np.nan
    return ds.Sample(cell_id, f"{s2_pid}+{s1_pid}", source_key, x, label,
                     eval_mask & valid, valid,
                     eo_o["band_names"] + eo_s["band_names"], "s2+s1", region)


def holdout_fusion_items() -> list[dict]:
    """S2+S1 pairs of the 16 frozen holdout cells (any leg) — coverage
    recorded; cells without pairs are excluded and counted."""
    val_items, hold_items = B.load_eval_items()
    cells = sorted({i["cell_id"] for i in hold_items})
    q = B.load_queue()
    qmap = {u["cell_id"]: u for u in q["dev_queue"]}
    pilot_pairs = {}
    for pid, e in B.pd_.pilot_index().items():
        if not e["qa_gate_pass"] or e["year"] != 2020:
            continue
        d = pilot_pairs.setdefault(e["cell_id"], {"s2": {}, "s1": {}})
        if e["sensor"] == "sentinel2":
            d["s2"][e["tertile"]] = pid
        elif e["sensor"] == "sentinel1":
            d["s1"][e["tertile"]] = pid
    out, skipped = [], []
    for cid in cells:
        pairs = []
        if cid in pilot_pairs and pilot_pairs[cid]["s2"] and \
                pilot_pairs[cid]["s1"]:
            d = pilot_pairs[cid]
            pairs = [{"s2": d["s2"][t], "s1": d["s1"][t]}
                     for t in sorted(set(d["s2"]) & set(d["s1"]))]
        else:
            try:
                import tasks as tk
                prs = tk.fusion_pairs_for_cell(cid, 2020)
                pairs = [{"s2": p["s2"], "s1": p["s1"]} for p in prs]
            except Exception:
                pairs = []
        if not pairs:
            skipped.append(cid)
            continue
        region = hold_items[0]["region"]
        for p in pairs:
            out.append({"cell_id": cid,
                        "product_id": f"{p['s2']}+{p['s1']}",
                        "s2_pid": p["s2"], "s1_pid": p["s1"],
                        "source_key": "CMSA_2020", "region": region})
    return out, skipped


def to_fusion_val_items(val_items: list[dict]) -> list[dict]:
    """Convert the frozen P2 positive val items (S2, pilot legs) into
    same-tertile S2+S1 fusion val items so the 6-ch fusion model's
    threshold sweep / early stop run in its own EO domain. Cells without
    same-tertile pairs are dropped and counted."""
    pv: dict[str, dict] = {}
    for pid, e in B.pd_.pilot_index().items():
        if not e["qa_gate_pass"] or e["year"] != 2020:
            continue
        d = pv.setdefault(e["cell_id"], {"s2": {}, "s1": {}})
        if e["sensor"] == "sentinel2":
            d["s2"][e["tertile"]] = pid
        elif e["sensor"] == "sentinel1":
            d["s1"][e["tertile"]] = pid
    out, dropped = [], []
    tert_full = {"E": "EARLY", "M": "MID", "L": "LATE",
                 "EARLY": "EARLY", "MID": "MID", "LATE": "LATE"}
    v1_pairs: dict[str, dict] = {}
    for cid in {it["cell_id"] for it in val_items}:
        if cid in pv:
            continue
        try:
            import tasks as tk
            v1_pairs[cid] = {p["tertile"]: p for p in
                             tk.fusion_pairs_for_cell(cid, 2020)}
        except Exception:
            v1_pairs[cid] = {}
    for it in val_items:
        t = tert_full.get(it["product_id"].rsplit("_", 1)[-1],
                          it["product_id"].rsplit("_", 1)[-1])
        s2p = s1p = None
        d = pv.get(it["cell_id"])
        if d and t in d["s2"] and t in d["s1"]:
            s2p, s1p = d["s2"][t], d["s1"][t]
        elif v1_pairs.get(it["cell_id"], {}).get(t):
            s2p = v1_pairs[it["cell_id"]][t]["s2"]
            s1p = v1_pairs[it["cell_id"]][t]["s1"]
        if not s2p:
            dropped.append((it["cell_id"], it["product_id"]))
            continue
        out.append({"cell_id": it["cell_id"],
                    "product_id": f"{s2p}+{s1p}",
                    "s2_pid": s2p, "s1_pid": s1p,
                    "source_key": it["source_key"], "region": it["region"]})
    # dedupe identical pairs, keep order
    seen = set()
    uniq = []
    for it in out:
        if it["product_id"] in seen:
            continue
        seen.add(it["product_id"])
        uniq.append(it)
    return uniq, dropped


def load_fusion_item(it: dict) -> ds.Sample:
    return load_fusion_any(it["cell_id"], it["s2_pid"], it["s1_pid"],
                           it["source_key"], it["region"])


# ---- run matrix ------------------------------------------------------------
def build_matrix() -> list[dict]:
    specs = []
    # priority order (executed first): balanced folds + the fusion pair;
    # tiny-support folds (southseg/provsouth: 9.2 km2 positive) last
    order = [
        ("T02", "centralseg"), ("T03", "provjiangsu"), ("T02", "northseg"),
        ("T06", f"fusion_k{T06_K}"), ("T06", f"s2only_k{T06_K}"),
        ("T03", "provse"), ("T02", "southseg"), ("T03", "provsouth"),
    ]
    for track, variant in order:
        specs.append({"run_id": f"V2_{track}_{variant}_s{SEED}_{TAG}",
                      "track": track, "variant": variant, "seed": SEED})
    specs.append({"run_id": f"V2_T07_modalitydrop_s{SEED}_{TAG}",
                  "track": "T07", "variant": "modalitydrop", "seed": SEED})
    return specs


# ---- one run ---------------------------------------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    t0 = time.time()
    spec = next((s for s in build_matrix() if s["run_id"] == run_id), None)
    if spec is None:
        raise KeyError(run_id)
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    queue = B.load_queue()
    val_items, hold_items_s2 = B.load_eval_items()
    d_ck = None
    fusion_mode = spec["track"] == "T06" and "fusion" in spec["variant"]
    s2only_t06 = spec["track"] == "T06" and "s2only" in spec["variant"]
    val_dropped = None
    if fusion_mode:
        val_items, val_dropped = to_fusion_val_items(val_items)
        print(f"fusion val items: {len(val_items)} "
              f"(dropped without same-tertile pairs: {val_dropped})",
              flush=True)

    if spec["track"] in ("T02", "T03"):
        kind = spec["track"]
        fold = spec["variant"]
        eval_items = region_eval_items(queue, kind, fold)
        train_items = region_train_items(queue, kind, fold)
        kind_txt = "sea group" if kind == "T02" else "province group"
        eval_desc = (f"held-out {kind_txt} fold={fold}: "
                     f"{len(eval_items)} S2 items, "
                     f"{len({i['cell_id'] for i in eval_items})} units")
        sel_units = None
    else:
        # T06 arms: identical unit selection = cluster_stratified(k=100, s42)
        units = B.select_units(queue, {"k": T06_K, "mode": "clu", "seed": SEED})
        sel_units = [u["cell_id"] for u in units]
        fus_items, fus_skipped = holdout_fusion_items()
        if fusion_mode:
            train_items = []
            for u in units:
                for p in fusion_pairs_for_unit(u):
                    train_items.append({"cell_id": u["cell_id"],
                                        "product_id": f"{p['s2']}+{p['s1']}",
                                        "s2_pid": p["s2"], "s1_pid": p["s1"],
                                        "source_key": "CMSA_2020",
                                        "region": B.REGION_BY_SEGMENT[
                                            u["coastal_segment"]]})
            eval_items = fus_items
            eval_desc = (f"frozen 16-cell holdout fusion pairs: "
                         f"{len(eval_items)} items on "
                         f"{len({i['cell_id'] for i in eval_items})} cells "
                         f"(cells without same-tertile pairs: {fus_skipped})")
            d_ck = B.dataset_checksum_b(
                [{"cell_id": i["cell_id"], "product_id": i["s2_pid"],
                  "source_key": "CMSA_2020"} for i in train_items])
        else:
            train_items = B.build_items(units)
            # S2-only control: identical holdout S2 inputs as the fusion arm
            eval_items = sorted(({"cell_id": i["cell_id"],
                                  "product_id": i["s2_pid"],
                                  "source_key": "CMSA_2020",
                                  "region": i["region"]}
                                 for i in fus_items),
                                key=lambda d: (d["cell_id"], d["product_id"]))
            eval_desc = ("frozen 16-cell holdout, S2 bands of the fusion "
                         f"arm's items: {len(eval_items)} items")
            d_ck = B.dataset_checksum_b(train_items)

    config = {
        "run_id": run_id, "stage": "phase5_P4_spartinashift_v2",
        "track": spec["track"], "variant": spec["variant"], "seed": SEED,
        "task_convention": B.TASK_CONVENTION, "target_source": B.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227,
                               "n_clusters": 44},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_cells": 16},
            "stage_d_eval_units": "EXCLUDED (never read, never selection)",
        },
        "eval_cohort": eval_desc,
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; not the confirmation "
                     "cohort)",
        "validation_cohort": (
            f"{len(val_items)} frozen P2 positive val items"
            + (f" as same-tertile S2+S1 fusion pairs (dropped: "
               f"{val_dropped})" if fusion_mode else "")),
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"] for i in train_items}),
                         "selected_units": sel_units},
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": 8,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "bce_w (phase2_ablations.loss_value) with "
                           "train-pool pos_weight",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on P2 "
                                          "positive val items (NOT eval "
                                          "cohort)",
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg pairs (phase3 recipe)"},
        "model_impl": B.MODEL_PROVENANCE["unet"] + (
            " + raw VV/VH SAR channels (6-ch input)" if fusion_mode else ""),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
        "git_sha": B.git_sha(),
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    # load samples (fusion arms via the fusion adapter)
    def load_item(it):
        if fusion_mode:
            return load_fusion_item(it)
        return B.load_any_sample(it["cell_id"], it["product_id"],
                                 it["source_key"], it["region"])

    samples, skipped = [], []
    for it in train_items:
        s = load_item(it)
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: train_items={len(train_items)} usable={len(samples)} "
          f"skipped_empty={len(skipped)}", flush=True)
    print(f"eval_items={len(eval_items)} :: {eval_desc}", flush=True)

    # fusion eval items carry "s2+s1" product ids — extend the shared
    # dispatcher (no training code is forked; deep_train keeps calling
    # B.load_any_sample)
    if fusion_mode:
        _orig_load = B.load_any_sample

        def load_any_fusion(cell_id, product_id, source_key, region):
            if "+" in product_id:
                s2p, s1p = product_id.split("+", 1)
                return load_fusion_any(cell_id, s2p, s1p, source_key, region)
            return _orig_load(cell_id, product_id, source_key, region)
        B.load_any_sample = load_any_fusion

    if fusion_mode or s2only_t06 or spec["track"] in ("T02", "T03"):
        metrics = B.deep_train(
            run_dir, "unet", samples, train_items, SEED, max_epochs,
            val_items, eval_items)
        # deep_train wrote ckpt + holdout block named 'holdout'; rename keys
        metrics["eval"] = metrics.pop("holdout", {})
        # deterministic recompute of the exact train-pool stats used for
        # normalization (compute_band_statistics is a pure function of the
        # same samples list) — recorded so T07 can reuse them verbatim
        metrics["band_stats"] = ds.compute_band_statistics(samples)
    else:                                            # pragma: no cover
        raise ValueError(run_id)

    out = {"run_id": run_id, "status": "OK", **spec,
           "n_train_items": len(samples),
           "n_items_skipped_empty": len(skipped),
           "n_eval_items": len(eval_items),
           "n_eval_cells": len({i["cell_id"] for i in eval_items}),
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "wall_sec": round(time.time() - t0, 1), "git_sha": B.git_sha(),
           "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    ev = (out.get("eval") or {}).get("thr_frozen") or {}
    print("DONE", run_id, "thr:", out.get("val_thr_frozen"),
          "eval_iou:", (ev.get("pooled") or {}).get("iou"),
          f"wall={out['wall_sec']}s", flush=True)


# ---- T07 inference-only child ---------------------------------------------
def t07_run() -> None:
    """Missing-modality protocol on the V2_T06_fusion checkpoint."""
    t0 = time.time()
    run_id = f"V2_T07_modalitydrop_s{SEED}_{TAG}"
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    fusion_run = f"V2_T06_fusion_k{T06_K}_s{SEED}_{TAG}"
    control_run = f"V2_T06_s2only_k{T06_K}_s{SEED}_{TAG}"
    fmet = json.load(open(EXP / fusion_run / "metrics.json"))
    cmet = json.load(open(EXP / control_run / "metrics.json"))
    thr = float(fmet["val_thr_frozen"])

    import torch
    from train import pad_to_size
    fus_items, fus_skipped = holdout_fusion_items()
    stats = fmet["band_stats"]
    assert stats, "fusion run must record band_stats in metrics.json"
    torch.manual_seed(SEED)
    model = make_model("unet", 6, SEED)
    sd = torch.load(EXP / fusion_run / "ckpt.pt", map_location="cpu",
                    weights_only=False)
    model.load_state_dict(sd["state_dict"])

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = model.to(device).eval()
    cmodel = None
    if (EXP / control_run / "ckpt.pt").exists():
        cmodel = make_model("unet", 4, SEED)
        csd = torch.load(EXP / control_run / "ckpt.pt", map_location="cpu",
                         weights_only=False)
        cmodel.load_state_dict(csd["state_dict"])
        cmodel = cmodel.to(device).eval()

    opt_band_names = ds.OPTICAL_BANDS["s2"] + ds.SAR_BANDS
    assert tuple(stats.keys()) == opt_band_names, (sorted(stats), opt_band_names)

    def normed_bands(s: ds.Sample) -> np.ndarray:
        x = s.x.copy()
        for i, name in enumerate(s.band_names):
            st = stats[name]
            m = np.isfinite(x[i])
            x[i][m] = (x[i][m] - st["mean"]) / st["std"]
        return np.nan_to_num(x, nan=0.0).astype(np.float32)

    def infer(x: np.ndarray, m) -> np.ndarray:
        h = ((x.shape[1] + 31) // 32) * 32
        w = ((x.shape[2] + 31) // 32) * 32
        xt, _, _ = pad_to_size(
            torch.from_numpy(x),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)), h, w)
        with torch.no_grad():
            logits = m(xt[None].to(device)).squeeze(1)
        return torch.sigmoid(logits.float()).cpu().numpy()[0][
            :x.shape[1], :x.shape[2]]

    variants = {
        "fusion_full": lambda x: infer(x, model),
        "s1_missing_zeroed": lambda x: infer(
            np.concatenate([x[:4], np.zeros_like(x[4:6])], 0), model),
        "s2_missing_zeroed": lambda x: infer(
            np.concatenate([np.zeros_like(x[:4]), x[4:6]], 0), model),
    }
    pooled = {}
    per_cell_all = {k: [] for k in variants}
    if cmodel is not None:
        variants["s2only_control_unmodified"] = lambda x: infer(x[:4], cmodel)
        per_cell_all["s2only_control_unmodified"] = []
    for it in fus_items:
        s = load_fusion_item(it)
        mask = s.eval_mask & (s.label != 255)
        if not mask.sum() or not ((s.label == 1) & mask).any():
            continue
        x = normed_bands(s)
        for vname, fn in variants.items():
            prob = fn(x)
            mtr = per_cell_metrics(prob, s.label.astype(int), mask, thr)
            per_cell_all[vname].append(
                {"cell_id": s.cell_id, "product_id": s.product_id,
                 **{k: mtr[k] for k in ("tp", "fp", "fn", "iou", "f1",
                                        "precision", "recall")}})
    for vname, rows in per_cell_all.items():
        pooled[vname] = {"threshold": thr, "n_products": len(rows),
                         "pooled": B.pooled_counts(rows),
                         "per_cell": rows}
    metrics = {
        "run_id": run_id, "track": "T07", "variant": "modalitydrop",
        "seed": SEED, "status": "OK",
        "model_checkpoint": f"{fusion_run}/ckpt.pt",
        "control_checkpoint": f"{control_run}/ckpt.pt",
        "threshold": thr,
        "eval_cohort": (f"frozen 16-cell holdout fusion pairs; "
                        f"{len(fus_items)} items; cells without pairs: "
                        f"{fus_skipped}"),
        "eval_flag": "exploratory (inference-time intervention; same frozen "
                     "threshold; no selection on eval data)",
        "variants": list(variants),
        "protocol": "S1 missing -> VV/VH zeroed post-normalization (0 = "
                    "train-pool band mean); S2 missing -> B2/B3/B4/B8 "
                    "zeroed; both are OUT-OF-DISTRIBUTION inputs by "
                    "construction (reported as sensitivity, not "
                    "performance)",
        "results": pooled, "freeze_sha256": B.FREEZE_SHA256,
        "wall_sec": round(time.time() - t0, 1), "generated_utc": utcnow(),
        "device": device,
    }
    json.dump(metrics, open(run_dir / "metrics.json", "w"), indent=1)
    print("DONE", run_id, {k: (v["pooled"] or {}).get("iou")
                           for k, v in pooled.items()},
          f"wall={metrics['wall_sec']}s", flush=True)


# ---- GPU policy ------------------------------------------------------------
def gpu_free() -> dict[str, bool]:
    """GPU id -> True when <4 GB is already used (foreign job avoidance)."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,memory.used",
             "--format=csv,noheader,nounits"], text=True)
    except Exception as exc:
        print("nvidia-smi unavailable:", exc, flush=True)
        return {}
    free = {}
    for line in out.strip().splitlines():
        idx, used = [x.strip() for x in line.split(",")]
        free[idx] = (float(used) / 1024.0) < GPU_MEM_MAX_USED_GB
    return free


def p2_running() -> int:
    try:
        p = json.load(open(P2_PROGRESS))
        return int(p.get("counts", {}).get("running", 0)) + \
            sum(1 for r in p.get("runs", {}).values()
                if r.get("status") == "running")
    except Exception:
        return 0


def wait_for_gpus() -> list[str]:
    """Block until the owner policy allows a launch; returns usable GPUs."""
    t0 = time.time()
    while True:
        free = gpu_free()
        usable = [g for g in free if g in ALLOWED_GPUS and free[g]]
        if usable and p2_running() == 0:
            return usable
        if time.time() - t0 > WAIT_MAX_SEC:
            print("GPU wait budget exhausted (~6 h); giving up", flush=True)
            return []
        print(f"waiting: usable_gpus={usable} p2_running={p2_running()} "
              f"gpu_free={free} — sleep {WAIT_POLL_SEC}s", flush=True)
        time.sleep(WAIT_POLL_SEC)


_STOP = False


def _on_sig(signum, frame):
    global _STOP
    _STOP = True
    print(f"signal {signum} — stopping after current children", flush=True)


def stage_run(args) -> None:
    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)
    specs = [s for s in build_matrix() if s["track"] in ("T02", "T03", "T06")]
    p = _load_progress()
    for s in specs:
        p["runs"].setdefault(s["run_id"], {"status": "pending", **s})
    _save_progress(p)
    pending = [s for s in specs
               if p["runs"][s["run_id"]]["status"] != "completed"]
    print(f"pending GPU runs: {[s['run_id'] for s in pending]}", flush=True)
    running: list[dict] = []
    free = []
    # Owner policy allows GPU 1/2 only when foreign jobs are absent; when
    # they stay occupied, the same runs fall back to CPU (policy-compliant:
    # no GPU is taken, one run per slot, max 2 concurrent). The GPU wait
    # budget still applies to the GPU lane only.
    wait_deadline = time.time() + WAIT_MAX_SEC
    while not _STOP and (pending or running):
        if _STOP:
            break
        while pending and len(running) < args.max_parallel:
            gpu = None
            if free:
                gpu = free.pop(0)
            elif args.cpu_fallback:
                # no usable GPU right now: run on CPU, but take a policy
                # GPU the moment one becomes usable (foreign jobs gone AND
                # P2 finished); the 6 h wait budget caps the GPU lane only
                f = gpu_free()
                usable = [g for g in f if g in ALLOWED_GPUS and f[g]]
                if usable and p2_running() == 0:
                    gpu = usable[0]
            elif not args.cpu_fallback:
                if time.time() >= wait_deadline:
                    print("GPU wait budget exhausted; stopping", flush=True)
                    break
                time.sleep(WAIT_POLL_SEC)
                continue
            s = pending.pop(0)
            rid = s["run_id"]
            run_dir = EXP / rid
            run_dir.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ)
            if gpu:
                env["CUDA_VISIBLE_DEVICES"] = gpu
            else:
                env["CUDA_VISIBLE_DEVICES"] = ""
                env["OMP_NUM_THREADS"] = str(args.cpu_threads)
            env["PYTHONPATH"] = "src"
            logf = open(run_dir / "train.log", "w")
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()),
                 "--stage", "run-one", "--run-id", rid,
                 "--max-epochs", str(args.max_epochs)],
                cwd=str(REPO), env=env, stdout=logf, stderr=subprocess.STDOUT)
            p["runs"][rid].update(status="running", started_utc=utcnow(),
                                  pid=proc.pid, gpu=gpu or "cpu")
            _save_progress(p)
            running.append({"spec": s, "proc": proc, "gpu": gpu,
                            "t0": time.time(), "log": logf})
            print(f"launched {rid} device={gpu or 'cpu'} pid={proc.pid}",
                  flush=True)
        time.sleep(args.poll_sec)
        for rec in list(running):
            rc = rec["proc"].poll()
            if rc is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["spec"]["run_id"]
            ok = (EXP / rid / "metrics.json").exists()
            p["runs"][rid].update(
                status="completed" if ok else "failed",
                ended_utc=utcnow(), exit_code=rc,
                wall_sec=round(time.time() - rec["t0"], 1))
            if rec["gpu"]:
                free.append(rec["gpu"])
            _save_progress(p)
            print(f"{'completed' if ok else 'FAILED'} {rid} rc={rc}", flush=True)
    # T07 inference-only child, on any free GPU (or CPU fallback)
    if not _STOP and (EXP / f"V2_T06_fusion_k{T06_K}_s{SEED}_{TAG}"
                      / "metrics.json").exists():
        env = dict(os.environ)
        env["PYTHONPATH"] = "src"
        f = gpu_free()
        g = next((g for g in f if g in ALLOWED_GPUS and f[g]), None)
        if g:
            env["CUDA_VISIBLE_DEVICES"] = g
        else:
            env["CUDA_VISIBLE_DEVICES"] = ""
            env["OMP_NUM_THREADS"] = str(args.cpu_threads)
        subprocess.run([sys.executable, str(Path(__file__).resolve()),
                        "--stage", "t07"], cwd=str(REPO), env=env,
                       check=False)
    _save_progress(p)


def _load_progress() -> dict:
    if PROGRESS.exists():
        return json.load(open(PROGRESS))
    return {"stage": "phase5_P4_spartinashift_v2", "created_utc": utcnow(),
            "host": socket.gethostname(),
            "gpu_policy": {"forbidden": ["0", "7"], "avoided": ["3"],
                           "allowed": sorted(ALLOWED_GPUS),
                           "one_run_per_gpu": True, "max_parallel": 2,
                           "wait_poll_sec": WAIT_POLL_SEC,
                           "wait_max_sec": WAIT_MAX_SEC},
            "runs": {}}


def _save_progress(p: dict) -> None:
    counts = {"completed": 0, "failed": 0, "running": 0, "pending": 0}
    for r in p["runs"].values():
        counts[r.get("status", "pending")] = \
            counts.get(r.get("status", "pending"), 0) + 1
    p["counts"] = counts
    p["updated_utc"] = utcnow()
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["plan", "run", "run-one", "t07",
                                        "status"], default="plan")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--poll-sec", type=float, default=20.0)
    ap.add_argument("--cpu-fallback", type=int, default=1,
                    help="1 = when the policy GPUs stay foreign-occupied, "
                         "run the same matrix on CPU (no GPU is taken)")
    ap.add_argument("--max-parallel", type=int, default=2,
                    help="max concurrent runs (GPU or CPU fallback)")
    ap.add_argument("--cpu-threads", type=int, default=16)
    a = ap.parse_args()
    if a.stage == "plan":
        for s in build_matrix():
            print(s["run_id"], s["track"], s["variant"])
    elif a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        run_one(a.run_id, a.max_epochs)
    elif a.stage == "t07":
        t07_run()
    else:
        p = json.load(open(PROGRESS))
        print(json.dumps(p.get("counts", {}), indent=1))
        print({k: v.get("status") for k, v in p["runs"].items()})


if __name__ == "__main__":
    main()
