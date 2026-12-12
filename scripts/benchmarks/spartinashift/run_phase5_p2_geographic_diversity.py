#!/usr/bin/env python3
"""Phase V P2: geographic-diversity training experiments (G01/G02/G03).

Research question (P2): at a FIXED training-data budget (k selected cells),
does geographic diversity matter more than adding more samples from the same
region?

Modes (all select k units from the SAME frozen 227-unit dev cohort
TRAINING_QUEUE_V3.json, document_checksum e6e336f6..., as the completed
B-scaling matrix; stage_d_eval 26 units NEVER touched):
  G01 geographically CONCENTRATED — greedily pick cells nearest to an
      anchor cell (seeded), by great-circle centroid distance (minimize
      spread).
  G02 geographically DISPERSED   — greedy farthest-point (max-min centroid
      distance) selection (maximize spread).
  G03 ecologically DIVERSE       — greedy maximization of NEW province x
      coastal_segment combos, tie-broken by NEW independent site clusters,
      then by cluster balance (fewest units already taken from that
      cluster), then by seeded shuffle order.

Machinery is REUSED from scripts/benchmarks/spartinashift/
run_phase5_b_scaling.py (imported as module `bs`): queue loading/checksums,
item construction, dataset checksum, eval-items freeze (the SAME frozen
16-cell holdout, freeze sha 0a064242..., and the SAME P2 val threshold sweep
0.30-0.70), RF runner (Phase IV pipeline), deep runner (phase3_v2_baseline
U-Net resnet18 recipe), run-dir conventions. No training code is forked;
only the selection functions and the run matrix differ.

Matching: G01/G02/G03 share k (cell count) and the selection universe by
construction; residual differences (independent-site-cluster count, positive
km2 support, sensor mix, temporal coverage, label-source composition,
cohort legs, geographic spread) are recorded per run in config.json
("matching_audit") and metrics.json ("matching") and summarized in
benchmarks/spartinashift/v1_benchmark/phase2/GEOGRAPHIC_DIVERSITY_MATCHING_AUDIT.md.
Causal claims are restricted to what matching supports.

Run dirs: work/experiments_phase3/p2_geographic_diversity/<RUN_ID>/
  {config.json (before compute), train.log, metrics.json (on completion),
   predictions/, ckpt.pt}; RUN_ID = G<01|02|03>_<model>_k<k>_s<seed>.
PROGRESS.json at the experiment root tracks the matrix for resumability;
completed runs (metrics.json verifies) are never retrained; incomplete dirs
are quarantined (renamed, never overwritten).

Usage:
  python run_phase5_p2_geographic_diversity.py --stage run
  python run_phase5_p2_geographic_diversity.py --stage run-one --run-id G01_unet_k20_s42
  python run_phase5_p2_geographic_diversity.py --stage status
  python run_phase5_p2_geographic_diversity.py --stage collect
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import functools
import importlib.util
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
BS_PATH = REPO / "scripts/benchmarks/spartinashift/run_phase5_b_scaling.py"

_spec = importlib.util.spec_from_file_location("run_phase5_b_scaling", BS_PATH)
bs = importlib.util.module_from_spec(_spec)
sys.modules["run_phase5_b_scaling"] = bs
_spec.loader.exec_module(bs)

EXP = REPO / "work/experiments_phase3/p2_geographic_diversity"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
CENTROIDS_JSON = EXP / "cell_centroids.json"
RESULTS_CSV = V1B / "phase2" / "GEOGRAPHIC_DIVERSITY_RESULTS.csv"

MODES = ["G01", "G02", "G03"]
MODE_CODEBOOK = {
    "G01": "geographically concentrated (greedy nearest-to-anchor, minimize "
           "great-circle centroid spread)",
    "G02": "geographically dispersed (greedy farthest-point max-min centroid "
           "distance, maximize spread)",
    "G03": "ecologically diverse (greedy max NEW province x coastal_segment "
           "combos, tie-break NEW clusters, then cluster balance)",
}
KS = [20, 50, 100]
SEEDS = [42, 17, 2026, 7, 123]
MODELS = ["unet", "rf"]
FORBIDDEN_GPUS = {"0", "3", "7"}
GPU_FOREIGN_MEM_MIB = 8192   # >8GB foreign usage -> use the other GPU


# ---------------- cell centroids ------------------------------------------

def _unit_label_dirs():
    pilot = REPO / "work/spartinaset/pilot/labels"
    staged = REPO / "work/spartinaset/stage_d/labels"
    return pilot, staged


def compute_cell_centroids() -> dict:
    """Centroid (lon, lat, WGS84) per dev-queue cell from the first 30 m
    label-support GeoTIFF header (pilot leg first, then staged). Cached to
    EXP/cell_centroids.json with per-cell source provenance."""
    if CENTROIDS_JSON.exists():
        doc = json.load(open(CENTROIDS_JSON))
        if doc["n_cells"] == 227:
            return doc
    import rasterio
    from pyproj import Transformer
    q = bs.load_queue()
    pilot, staged = _unit_label_dirs()
    cells, sources = {}, {}
    for u in q["dev_queue"]:
        short = u["cell_id"].removeprefix("CNA10K-")
        f = None
        for d in (pilot, staged):
            cands = sorted((d / short).glob("*_30m.tif"))
            if cands:
                f = cands[0]
                break
        if f is None:
            raise FileNotFoundError(f"no 30 m label support for {u['cell_id']}")
        with rasterio.open(f) as src:
            H, W = src.height, src.width
            x, y = src.transform * (W / 2.0, H / 2.0)
            wgs = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
            lon, lat = wgs.transform(x, y)
        cells[u["cell_id"]] = {"lon": float(lon), "lat": float(lat)}
        sources[u["cell_id"]] = str(f.relative_to(REPO))
    doc = {"design": "cell centroids from 30 m label-support GeoTIFF headers "
                     "(first *_30m.tif; pilot leg then Stage D), transformed "
                     "to WGS84 lon/lat",
           "n_cells": len(cells), "cells": cells, "sources": sources,
           "generated_utc": bs.utcnow(), "git_sha": bs.git_sha()}
    json.dump(doc, open(CENTROIDS_JSON, "w"), indent=1)
    print("FROZEN cell centroids:", CENTROIDS_JSON, "n:", len(cells), flush=True)
    return doc


@functools.lru_cache(maxsize=1)
def _geod():
    from pyproj import Geod
    return Geod(ellps="WGS84")


@functools.lru_cache(maxsize=1)
def distance_matrix_km():
    """Great-circle distance matrix (km) over the 227 dev cells."""
    doc = compute_cell_centroids()
    ids = sorted(doc["cells"])
    lons = np.array([doc["cells"][i]["lon"] for i in ids])
    lats = np.array([doc["cells"][i]["lat"] for i in ids])
    geod = _geod()
    n = len(ids)
    D = np.zeros((n, n), dtype=np.float64)
    az1 = np.empty((n, n)); az2 = np.empty((n, n))
    for i in range(n):
        az1[i, :], az2[i, :], D[i, :] = geod.inv(
            np.full(n, lons[i]), np.full(n, lats[i]), lons, lats)
    D /= 1000.0
    return ids, D


# ---------------- selection modes -----------------------------------------

def _shuffled_units(units: list[dict], seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(units))
    return [units[i] for i in order]


def g01_concentrated(units: list[dict], k: int, seed: int) -> list[dict]:
    """Greedy nearest-to-anchor: seeded anchor, then repeatedly add the cell
    minimizing great-circle distance to the NEAREST already-selected cell."""
    ids, D = distance_matrix_km()
    idx = {c: i for i, c in enumerate(ids)}
    shuf = _shuffled_units(units, seed)
    selected = [shuf[0]]
    remaining = shuf[1:]
    while len(selected) < k:
        best_u, best_d = None, np.inf
        for u in remaining:
            d = min(D[idx[u["cell_id"]], idx[s["cell_id"]]] for s in selected)
            if d < best_d - 1e-12:
                best_u, best_d = u, d
        selected.append(best_u)
        remaining.remove(best_u)
    return selected


def g02_dispersed(units: list[dict], k: int, seed: int) -> list[dict]:
    """Greedy farthest-point (max-min distance): seeded start, then
    repeatedly add the cell MAXIMIZING distance to the nearest selected."""
    ids, D = distance_matrix_km()
    idx = {c: i for i, c in enumerate(ids)}
    shuf = _shuffled_units(units, seed)
    selected = [shuf[0]]
    remaining = shuf[1:]
    while len(selected) < k:
        best_u, best_d = None, -np.inf
        for u in remaining:
            d = min(D[idx[u["cell_id"]], idx[s["cell_id"]]] for s in selected)
            if d > best_d + 1e-12:
                best_u, best_d = u, d
        selected.append(best_u)
        remaining.remove(best_u)
    return selected


def g03_ecological(units: list[dict], k: int, seed: int) -> list[dict]:
    """Greedy strata coverage: maximize NEW province x coastal_segment
    combos, then NEW independent site clusters, then prefer cells from the
    cluster with fewest already-selected units (balance), ties broken by the
    seeded shuffled order."""
    shuf = _shuffled_units(units, seed)
    combos: set[tuple] = set()
    clusters: set[str] = set()
    cluster_count: dict[str, int] = {}
    selected = []
    while len(selected) < k:
        best_u, best_score = None, None
        for u in shuf:
            if u in selected:
                continue
            c = u["queue_cluster_id"]
            score = ((u["province"], u["coastal_segment"]) not in combos,
                     c not in clusters,
                     -cluster_count.get(c, 0))
            if best_score is None or score > best_score:
                best_u, best_score = u, score
        u = best_u
        selected.append(u)
        combos.add((u["province"], u["coastal_segment"]))
        clusters.add(u["queue_cluster_id"])
        cluster_count[u["queue_cluster_id"]] = \
            cluster_count.get(u["queue_cluster_id"], 0) + 1
    return selected


def select_units_p2(queue: dict, spec: dict) -> list[dict]:
    units = queue["dev_queue"]
    fn = {"G01": g01_concentrated, "G02": g02_dispersed,
          "G03": g03_ecological}[spec["mode"]]
    sel = fn(units, spec["k"], spec["seed"])
    return sorted(sel, key=lambda u: u["cell_id"])


# ---------------- matching audit ------------------------------------------

def matching_covariates(units: list[dict]) -> dict:
    ids, D = distance_matrix_km()
    idx = {c: i for i, c in enumerate(ids)}
    I = [idx[u["cell_id"]] for u in units]
    if len(I) > 1:
        pd = D[np.ix_(I, I)]
        tri = pd[np.triu_indices(len(I), 1)]
        geo = {"mean_pairwise_km": float(tri.mean()),
               "min_pairwise_km": float(tri.min()),
               "max_pairwise_km": float(tri.max())}
    else:
        geo = {"mean_pairwise_km": 0.0, "min_pairwise_km": 0.0,
               "max_pairwise_km": 0.0}
    seg_counts = {}
    for u in units:
        seg_counts[u["coastal_segment"]] = seg_counts.get(u["coastal_segment"], 0) + 1
    prov_counts = {}
    for u in units:
        prov_counts[u["province"]] = prov_counts.get(u["province"], 0) + 1
    years, s1 = set(), 0
    sources = set()
    for u in units:
        for p in u["products"]:
            years.add(p["year"])
            if p["sensor"] == "sentinel1":
                s1 += 1
        sources.update(u["label_support_availability"]["defining_modern_sources"])
    legs = {}
    for u in units:
        legs[u["cohort_leg"]] = legs.get(u["cohort_leg"], 0) + 1
    return {
        "n_units": len(units),
        "n_clusters_touched": len({u["queue_cluster_id"] for u in units}),
        "n_units_with_s2": len({u["cell_id"] for u in units
                                if u["sensor_product_counts"].get("sentinel2", 0) > 0}),
        "n_s2_products": sum(u["sensor_product_counts"].get("sentinel2", 0)
                             for u in units),
        "n_s1_products": s1,
        "n_provinces": len(prov_counts),
        "province_counts": prov_counts,
        "n_segments": len(seg_counts),
        "segment_counts": seg_counts,
        "n_prov_seg_combos": len({(u["province"], u["coastal_segment"])
                                  for u in units}),
        "positive_km2_cmssm2020_max_dual_window_sum": round(
            sum(u["label_support_availability"]["cmssm2020_positive_km2_max_dual_window"]
                for u in units), 4),
        "n_years": len(years), "years": sorted(years),
        "n_defining_label_sources_union": len(sources),
        "cohort_leg_counts": legs,
        "s2_qa_gate_pass_products": sum(
            1 for u in units for p in u["products"]
            if p["sensor"] == "sentinel2" and p["qa_gate_pass"]),
        **geo,
    }


# ---------------- run-one --------------------------------------------------

def build_matrix(models=None, ks=None, seeds=None, modes=None) -> list[dict]:
    models = models or MODELS
    ks = ks or KS
    seeds = seeds or SEEDS
    modes = modes or MODES
    specs = []
    for mode in modes:
        for k in ks:
            for model in models:
                for seed in seeds:
                    specs.append({"run_id": f"{mode}_{model}_k{k}_s{seed}",
                                  "model": model, "k": k, "mode": mode,
                                  "seed": seed})
    specs.sort(key=lambda s: (s["model"] != "rf", s["k"], s["mode"],
                              s["seed"]))
    return specs


def run_one(run_id: str, max_epochs: int) -> None:
    t0 = time.time()
    spec = next(s for s in build_matrix() if s["run_id"] == run_id)
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(
            f"refusing to write into non-empty existing dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    queue = bs.load_queue()
    units = select_units_p2(queue, spec)
    items = bs.build_items(units)
    val_items, hold_items = bs.load_eval_items()
    match = matching_covariates(units)
    d_ck = bs.dataset_checksum_b(items)

    config = {
        "run_id": run_id, "stage": "phase5_P2_geographic_diversity",
        "model": spec["model"], "k": spec["k"], "mode": spec["mode"],
        "mode_meaning": MODE_CODEBOOK[spec["mode"]], "seed": spec["seed"],
        "task_convention": bs.TASK_CONVENTION,
        "target_source": bs.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(bs.QUEUE.relative_to(REPO)),
                               "sha256": bs.QUEUE_SHA256, "n_units": 227,
                               "n_clusters": 44},
            "holdout_freeze": {"path": str(bs.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": bs.FREEZE_SHA256, "n_holdout_cells": 16},
            "eval_items_frozen": {"path": str(bs.EVAL_ITEMS_FROZEN.relative_to(REPO)),
                                  "sha256": bs.sha256_json_blob(
                                      json.load(open(bs.EVAL_ITEMS_FROZEN))),
                                  "note": "SAME frozen val/holdout item lists "
                                          "as the B-scaling matrix (P2 "
                                          "comparability)"},
            "cell_centroids": str(CENTROIDS_JSON.relative_to(REPO)),
            "stage_d_eval_units": "EXCLUDED (never read, never model selection)",
        },
        "selection": {
            "function": f"{spec['mode'].lower()}_selection.select_units_p2 "
                        f"(universe = all 227 dev units, same as B-scaling "
                        f"clu/sel modes)",
            "n_units": len(units),
            **match,
            "units": [{"cell_id": u["cell_id"], "cohort_leg": u["cohort_leg"],
                       "queue_cluster_id": u["queue_cluster_id"],
                       "province": u["province"],
                       "coastal_segment": u["coastal_segment"],
                       "n_products_s2": u["sensor_product_counts"].get("sentinel2", 0),
                       "cmssm2020_positive_km2_max_dual_window":
                           u["label_support_availability"]["cmssm2020_positive_km2_max_dual_window"]}
                      for u in units],
        },
        "matching_audit": {
            "matched": ["cell count k (selection universe: all 227 dev units, "
                        "identical to B-scaling clu/sel)"],
            "residuals_recorded": ["independent-site-cluster count",
                                   "positive km2 support (CM-SSM-2020 max "
                                   "dual-window, provenance proxy)",
                                   "sensor composition (S1/S2 product counts)",
                                   "temporal coverage (years, tertsiles via "
                                   "products)",
                                   "label-source composition (defining "
                                   "modern sources union)",
                                   "cohort legs", "geographic spread"],
        },
        "items": {"n_items": len(items),
                  "n_units_with_s2_items": len({i["cell_id"] for i in items}),
                  "label_semantics": "dataset.binary_label (FHS convention)"},
        "dataset_checksum": d_ck,
        "git_commit": bs.git_full_sha(), "git_sha": bs.git_sha(),
        "recipe": {"max_epochs": max_epochs, "patience": 8,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "bce_w (phase2_ablations.loss_value) with train-pool pos_weight",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on P2 positive val items",
                   "holdout_report_thresholds": ["frozen", "0.5"],
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg observation pairs (phase3 recipe)"},
        "model_impl": bs.MODEL_PROVENANCE[spec["model"]],
        "generated_utc": bs.utcnow(),
        "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in items:
        s = bs.load_any_sample(it["cell_id"], it["product_id"],
                               it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: units={len(units)} clusters={match['n_clusters_touched']} "
          f"items={len(items)} usable={len(samples)} "
          f"skipped_empty={len(skipped)}", flush=True)

    if spec["model"] == "rf":
        metrics = bs.rf_train(run_dir, samples, spec["seed"], val_items, hold_items)
    else:
        metrics = bs.deep_train(run_dir, spec["model"], samples, items,
                                spec["seed"], max_epochs, val_items, hold_items)

    out = {"run_id": run_id, "status": "OK",
           "model": spec["model"], "k": spec["k"], "mode": spec["mode"],
           "mode_meaning": MODE_CODEBOOK[spec["mode"]],
           "seed": spec["seed"], "n_units": len(units),
           "matching": match,
           "n_train_items": len(samples), "n_items_skipped_empty": len(skipped),
           "n_holdout_cells": 16,
           "freeze_sha256": bs.FREEZE_SHA256, "dataset_checksum": d_ck,
           "wall_sec": round(time.time() - t0, 1), "git_sha": bs.git_sha(),
           "generated_utc": bs.utcnow(), **metrics}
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
        p = {"stage": "phase5_P2_geographic_diversity",
             "created_utc": bs.utcnow(), "host": socket.gethostname(),
             "codebook": {"mode": MODE_CODEBOOK, "models": bs.MODEL_PROVENANCE,
                          "run_id_format": "G<01|02|03>_<model>_k<k>_s<seed>"},
             "inputs": {"training_queue": str(bs.QUEUE.relative_to(REPO)),
                        "queue_sha256": bs.QUEUE_SHA256,
                        "holdout_freeze": str(bs.HOLDOUT_FREEZE.relative_to(REPO)),
                        "freeze_sha256": bs.FREEZE_SHA256},
             "quarantined": [], "runs": {}}
    for s in specs:
        if s["run_id"] not in p["runs"]:
            p["runs"][s["run_id"]] = {"status": "pending", **s}
    p["matrix"] = {"n_runs_total": len(specs), "modes": MODES, "ks": KS,
                   "seeds": SEEDS, "models": MODELS}
    _recount(p)
    return p


def _recount(p: dict) -> None:
    counts = {"completed": 0, "failed": 0, "running": 0, "pending": 0}
    per_mode: dict[str, dict] = {}
    for rid, r in p["runs"].items():
        st = r.get("status", "pending")
        counts[st if st in counts else "pending"] += 1
        if st == "completed":
            key = f"{r['mode']}_k{r['k']}_{r['model']}"
            slot = per_mode.setdefault(key, {"mode": r["mode"], "k": r["k"],
                                             "model": r["model"], "runs": 0})
            slot["runs"] += 1
            slot.setdefault("holdout_iou", []).append(r.get("holdout_iou"))
    p["counts"] = counts
    p["per_config"] = per_mode
    p["updated_utc"] = bs.utcnow()


def save_progress(p: dict) -> None:
    _recount(p)
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def _verify_completed(rid: str, spec: dict) -> dict | None:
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
        queue = bs.load_queue()
        units = select_units_p2(queue, spec)
        items = bs.build_items(units)
        if bs.dataset_checksum_b(items) != met.get("dataset_checksum"):
            return None
        return met
    except Exception as exc:
        print(f"verify {rid}: FAILED ({exc})", flush=True)
        return None


def _metric_fields(met: dict) -> dict:
    hz = ((met.get("holdout") or {}).get("thr_frozen") or {}).get("pooled") or {}
    m = met.get("matching") or {}
    return {"n_units": met.get("n_units"),
            "n_clusters_touched": m.get("n_clusters_touched"),
            "n_units_with_s2": m.get("n_units_with_s2"),
            "n_train_items": met.get("n_train_items"),
            "holdout_iou": hz.get("iou"), "holdout_f1": hz.get("f1"),
            "val_thr_frozen": met.get("val_thr_frozen")}


def _quarantine_incomplete(rid: str, p: dict) -> None:
    d = EXP / rid
    if d.exists():
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        kind = "invalid" if (d / "metrics.json").exists() else "incomplete"
        target = EXP / f"{rid}.{kind}-{stamp}"
        d.rename(target)
        p["quarantined"].append({"run_id": rid, "moved_to": target.name,
                                 "kind": kind, "utc": bs.utcnow()})
        print(f"quarantined dir: {rid} -> {target.name} ({kind})", flush=True)


def gpu_free_mem_mib() -> dict[str, int]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,memory.used",
             "--format=csv,noheader,nounits"], text=True)
        res = {}
        for line in out.strip().splitlines():
            idx, used = [x.strip() for x in line.split(",")]
            res[idx] = int(used)
        return res
    except Exception as exc:
        print("nvidia-smi unavailable:", exc, flush=True)
        return {}


def gpu_usable(gpu: str, mem: dict[str, int]) -> bool:
    if gpu in FORBIDDEN_GPUS:
        return False
    used = mem.get(gpu)
    if used is None:
        return False
    return used <= GPU_FOREIGN_MEM_MIB


_STOP = False


def _on_sig(signum, frame):
    global _STOP
    _STOP = True
    print(f"received signal {signum} — stopping after current children exit",
          flush=True)


def stage_run(args) -> None:
    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)
    bs.freeze_eval_items()
    specs = build_matrix(args.models, args.ks, args.seeds, args.modes)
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
        if g in FORBIDDEN_GPUS:
            raise RuntimeError(f"GPU {g} is FORBIDDEN (0/3/7)")
    max_par = min(args.max_parallel, len(gpus))
    print(f"matrix: {len(specs)} specs | pending GPU={len(gpu_specs)} "
          f"RF={len(rf_specs)} | gpus={gpus} max_parallel={max_par} "
          f"rf_parallel={args.rf_parallel} max_epochs={args.max_epochs}",
          flush=True)
    save_progress(p)

    running: list[dict] = []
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
        p["runs"][rid].update(status="running", started_utc=bs.utcnow(),
                              pid=proc.pid, gpu=gpu or "cpu")
        save_progress(p)
        log(f"launched {rid} pid={proc.pid} gpu={gpu or 'cpu'}")
        return rec

    while not _STOP and (gpu_specs or rf_specs or running or rf_running):
        mem = gpu_free_mem_mib()
        while gpu_specs and len(running) < max_par:
            # one experiment per GPU; skip GPUs with >8GB foreign usage
            cand = [g for g in gpus if g not in {r["gpu"] for r in running}
                    and gpu_usable(g, mem)]
            if not cand:
                break
            gpu = cand[0]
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
                    ended_utc=bs.utcnow(),
                    wall_sec=round(time.time() - rec["t0"], 1),
                    exit_code=rc,
                    error=None if done else f"exit={rc} (see train.log)",
                    **fields)
                save_progress(p)
                log(f"{'completed' if done else 'FAILED'} {rid} "
                    f"rc={rc} wall={round(time.time() - rec['t0'], 1)}s")
    save_progress(p)
    print("runner loop ended:", p["counts"], flush=True)


def stage_status() -> None:
    p = json.load(open(PROGRESS))
    _recount(p)
    print(json.dumps({"updated_utc": p["updated_utc"],
                      "counts": p["counts"],
                      "per_config": p["per_config"]}, indent=1))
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
        if not mp.exists():
            rows.append({"run_id": rid, "mode": s["mode"],
                         "mode_meaning": MODE_CODEBOOK[s["mode"]],
                         "model": s["model"], "k": s["k"], "seed": s["seed"],
                         "status": "NOT_RUN",
                         "run_dir": str((EXP / rid).relative_to(REPO))})
            continue
        met = json.load(open(mp))
        hz = (met.get("holdout") or {}).get("thr_frozen") or {}
        h5 = (met.get("holdout") or {}).get("thr05") or {}
        pooled = hz.get("pooled") or {}
        pooled5 = h5.get("pooled") or {}
        m = met.get("matching") or {}
        rows.append({"run_id": rid, "mode": s["mode"],
                     "mode_meaning": MODE_CODEBOOK[s["mode"]],
                     "model": s["model"], "k": s["k"], "seed": s["seed"],
                     "status": met.get("status", "OK"),
                     "n_units": met.get("n_units"),
                     "n_clusters_touched": m.get("n_clusters_touched"),
                     "n_units_with_s2": m.get("n_units_with_s2"),
                     "n_train_items": met.get("n_train_items"),
                     "n_items_skipped_empty": met.get("n_items_skipped_empty"),
                     "n_s2_products": m.get("n_s2_products"),
                     "n_s1_products": m.get("n_s1_products"),
                     "n_provinces": m.get("n_provinces"),
                     "n_segments": m.get("n_segments"),
                     "n_prov_seg_combos": m.get("n_prov_seg_combos"),
                     "positive_km2_cmssm2020_sum": m.get(
                         "positive_km2_cmssm2020_max_dual_window_sum"),
                     "n_years": m.get("n_years"),
                     "years": ";".join(map(str, m.get("years") or [])),
                     "n_defining_label_sources_union": m.get(
                         "n_defining_label_sources_union"),
                     "mean_pairwise_km": m.get("mean_pairwise_km"),
                     "max_pairwise_km": m.get("max_pairwise_km"),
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
    ap.add_argument("--modes", default=None,
                    help="comma subset of " + ",".join(MODES))
    ap.add_argument("--models", default=None,
                    help="comma subset of " + ",".join(MODELS))
    ap.add_argument("--ks", default=None,
                    help="comma subset of " + ",".join(map(str, KS)))
    ap.add_argument("--seeds", default=None,
                    help="comma subset of " + ",".join(map(str, SEEDS)))
    ap.add_argument("--gpus", default="1,2",
                    help="allowed GPU ids (0, 3, 7 are forbidden)")
    ap.add_argument("--max-parallel", type=int, default=2,
                    help="max concurrent GPU runs (one per GPU)")
    ap.add_argument("--rf-parallel", type=int, default=3,
                    help="max concurrent CPU RF runs")
    ap.add_argument("--max-epochs", type=int, default=40)
    ap.add_argument("--poll-sec", type=float, default=5.0)
    a = ap.parse_args()
    if a.modes:
        a.modes = [m for m in a.modes.split(",") if m]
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
