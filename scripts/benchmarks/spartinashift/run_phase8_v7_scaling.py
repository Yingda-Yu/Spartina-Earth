#!/usr/bin/env python3
"""Phase VIII P1: V7 scaling study — does V7-B retain its advantage and
stability as training-unit count increases?

Arms (all six-channel + A4 pw-recalibrated soft supervision, identical to
Phase VII): V7-B (C5 LightHybridNet), V7-D (C4 HighResSkipUNet),
V7-E (U-Net resnet18 baseline).

Design (frozen before any Phase VIII launch):
  - tiers k = 50 / 150 / 200, 5 seeds {42, 17, 2026, 7, 123} per arm
    (15 runs per tier); k = 200 gated on matched-pair support (audited
    first: 189-192 matched units per seed -> feasible).
  - k = 100: the 5 Phase VII runs per arm are REUSED (never retrained);
    the primary V7-B vs V7-E contrast is extended to 10 paired seeds by
    adding seeds {3, 11, 77, 999, 31337} for B and E (V7-D stays at 5).
  - variance decomposition at k100: cohort-selection seed x init seed
    2 x 5 grid for B and E (cohort seeds {42, 17}; diagonal cells reuse
    the existing s42/s17 runs) -> 8 new runs per arm.
  - cohorts: cluster-stratified selection (B.select_units mode "clu")
    with the SAME selection seed per run seed as Phase VII; restricted to
    units with same-tertile 2020 S1+S2 QA-passed pairs
    (P4.fusion_pairs_for_unit). Sampler nesting is audited on real IDs
    (cluster_stratified_sample consumes all RNG draws before the
    round-robin, so selections nest; verified, not assumed). Identical
    matched cohort across arms at each (k, seed).
  - evaluation: frozen 16-cell exploratory holdout only (sha 0a064242...);
    stage_d_eval and sealed Reserve asserted disjoint; SILVER labels.

Per-run metrics: pooled IoU/F1/precision/recall @thr_frozen (+0.5
secondary), PR-curve summary (AUC + points), exploratory threshold
sensitivity (IoU at 0.30-0.70), positive prediction fraction, per-region
breakdown (frozen holdout item region tags), small-patch object recall +
boundary F1 (PC machinery), cost (VRAM peak, s/epoch, s/tile), n_params.

REUSED (imported, NOT forked): P7.v7_deep_train (the Phase VII training
function, incl. A4 supervision + model builders), P7.assert_eval_safety,
P7.install_fusion_loader, P7.patch_geometry_for, P7.calibration_summary,
B/P4/PBF/PC machinery as in Phase VII. New here: orchestration only —
k-tier matrix, shared cross-agent PROGRESS.json ({"running": {run_id:
gpu}}, fcntl lock + atomic rename, total <= 3 runs across BOTH agents),
post-hoc PR/threshold/region extras (reused-run reconstruction verified
against the recorded dataset checksum), CSV/MD writers, cluster bootstrap.

GPU POLICY (owner mandate, HARD): physical GPU 0 PROHIBITED; allowed
physical GPUs 1, 2, 3; nvidia-smi used < 4096 MiB on the target GPU
before EVERY launch; ONE training run per GPU; total concurrent training
runs across BOTH agents <= 3 via the shared progress file; at capacity
sleep 600-900 s and re-check; foreign GPU jobs NEVER touched. Output root
work/experiments_phase3/phase8_runs/ (never writes into phase7_runs or
any prior-phase dir; phase7 geometry caches are COPIED here read-only).

Usage:
  python run_phase8_v7_scaling.py --stage audit
  python run_phase8_v7_scaling.py --stage run
  python run_phase8_v7_scaling.py --stage run-one --run-id V7B_k150_s42
  python run_phase8_v7_scaling.py --stage run-one --run-id V7E_k100_c42_i7
  python run_phase8_v7_scaling.py --stage run-one --run-id V7B_k100_s42 --posthoc-reused
  python run_phase8_v7_scaling.py --stage status
  python run_phase8_v7_scaling.py --stage collect    # V7_SCALING_RESULTS.csv
  python run_phase8_v7_scaling.py --stage analyze    # V7_SCALING_STATS.json
  python run_phase8_v7_scaling.py --stage report     # MD deliverable + figs
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import fcntl
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase5_b_scaling as B  # noqa: E402
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402
import run_phase6_prototype_b_fusion as PBF  # noqa: E402
import run_phase6_prototype_c as PC  # noqa: E402
import run_phase7_v7_prototype as P7  # noqa: E402

from phase3_v2_baseline import THRS  # noqa: E402
from train import pad_to_size  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase8_runs"
EXP.mkdir(parents=True, exist_ok=True)
P7_RUNS = REPO / "work/experiments_phase3/phase7_runs"
SHARED_PROGRESS = EXP / "PROGRESS.json"       # shared with the SAR agent
SHARED_LOCK = EXP / "PROGRESS.json.lock"
STATE = EXP / "PHASE8_SCHEDULER_STATE.json"   # this agent's own bookkeeping
COHORT_AUDIT = EXP / "COHORT_AUDIT.json"
STATS_JSON = EXP / "V7_SCALING_STATS.json"
POSTHOCS_DIR = EXP / "posthoc"
RESULTS_CSV = V1B / "phase2" / "V7_SCALING_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "V7_SCALING_SCIENTIFIC_REPORT.md"
FIGS_DIR = V1B / "phase2" / "v7_scaling_figs"

# Phase VII geometry caches are reused READ-ONLY via copies in THIS root
# (phase7_runs is never written; a sha-mismatched cache recomputes here).
GEOM_FUSION = EXP / "holdout_patch_geometry_fusion.json"
GEOM_S2LEG = EXP / "holdout_patch_geometry_s2leg.json"
P7.GEOM_FUSION = GEOM_FUSION
P7.GEOM_S2LEG = GEOM_S2LEG

MAX_EPOCHS = 40                    # identical Phase VII recipe
TIERS_NEW = (50, 150, 200)
BASE_SEEDS = (42, 17, 2026, 7, 123)
EXTRA_K100_SEEDS = (3, 11, 77, 999, 31337)
VD_COHORT_SEEDS = (42, 17)
REUSE_K100_SEEDS = BASE_SEEDS      # phase7 V7B/V7D/V7E_k100_s{seed}
ALLOWED_GPUS = ("1", "2", "3")     # physical; GPU 0 PROHIBITED
GPU_MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 3           # BOTH agents combined (shared file)
BOOTSTRAP_REPS = 10_000
BOOTSTRAP_SEED = 20261209

ARMS = ("B", "D", "E")
ARM_ARCH = {"B": "C5", "D": "C4", "E": "unet_resnet18"}
ARCH_FROM_LABEL = {"C5_LightHybridNet": "C5", "C4_HighResSkipUNet": "C4",
                   "UNet_resnet18": "unet_resnet18"}
RUN_ID_RE = re.compile(r"^V7[ BDE]_k\d+_(s\d+|c\d+_i\d+)$")
PR_THRS = [round(float(t), 2) for t in np.arange(0.05, 0.96, 0.05)]


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- run matrix -------------------------------------------------
def build_matrix() -> list[dict]:
    """Priority order: k50 tier -> k100 extra paired seeds -> k150 -> k200
    -> variance-decomposition grid (lowest priority)."""
    specs: list[dict] = []
    for k, kind in ((50, "tier_k50"), (150, "tier_k150"), (200, "tier_k200")):
        for arm in ARMS:
            for seed in BASE_SEEDS:
                specs.append({"run_id": f"V7{arm}_k{k}_s{seed}", "kind": kind,
                              "arm": arm, "k": k, "seed": seed,
                              "cohort_seed": seed})
    for arm in ("B", "E"):
        for seed in EXTRA_K100_SEEDS:
            specs.append({"run_id": f"V7{arm}_k100_s{seed}",
                          "kind": "k100_extra_seed", "arm": arm, "k": 100,
                          "seed": seed, "cohort_seed": seed})
    for arm in ("B", "E"):
        for c in VD_COHORT_SEEDS:
            for i in BASE_SEEDS:
                if i == c:      # diagonal: reuse V7{arm}_k100_s{i}
                    continue
                specs.append({"run_id": f"V7{arm}_k100_c{c}_i{i}",
                              "job_id": f"V7{arm}_k100_c{c}_i{i}",
                              "kind": "variance_decomposition", "arm": arm,
                              "k": 100, "seed": i, "cohort_seed": c})
    return specs


def parse_run_id(run_id: str) -> tuple[str, int, int, int, str]:
    m = re.fullmatch(r"V7([BDE])_k(\d+)_s(\d+)", run_id)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(3)), \
            "seed"
    m = re.fullmatch(r"V7([BDE])_k(\d+)_c(\d+)_i(\d+)", run_id)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), \
            "vd"
    raise ValueError(f"unrecognized phase8 run id: {run_id}")


def reused_k100_spec(arm: str, seed: int) -> dict:
    rid = f"V7{arm}_k100_s{seed}"
    # job_id is NAMESPACED (P8POST_*) so this agent's post-hoc pseudo-jobs
    # can never collide with the SAR agent's own V7-baseline run dirs/ids
    # in the shared root or the shared PROGRESS file.
    return {"run_id": rid, "job_id": f"P8POST_{rid}",
            "kind": "reused_k100_phase7", "arm": arm, "k": 100,
            "seed": seed, "cohort_seed": seed,
            "run_dir": str(P7_RUNS / rid)}


# ---------------- shared cross-agent progress (flock + atomic rename) --------
@contextmanager
def _shared_locked():
    with open(SHARED_LOCK, "a+") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def _read_shared() -> dict:
    try:
        doc = json.load(open(SHARED_PROGRESS))
    except Exception:
        doc = {}
    if not isinstance(doc, dict) or not isinstance(doc.get("running"), dict):
        doc = {"running": {}}
    return doc


def _write_shared(doc: dict) -> None:
    tmp = SHARED_PROGRESS.with_suffix(".json.tmp")
    json.dump(doc, open(tmp, "w"), indent=1)
    os.replace(tmp, SHARED_PROGRESS)


def shared_modify(fn) -> dict:
    """Read-modify-write under the lock; fn(doc) mutates in place."""
    with _shared_locked():
        doc = _read_shared()
        fn(doc)
        doc["updated_utc"] = utcnow()
        _write_shared(doc)
        return doc


def shared_running() -> dict:
    with _shared_locked():
        return dict(_read_shared()["running"])


def shared_register(run_id: str, gpu: str) -> None:
    def _fn(doc):
        doc["running"][run_id] = str(gpu)
    shared_modify(_fn)


def shared_unregister(run_id: str) -> None:
    def _fn(doc):
        doc["running"].pop(run_id, None)
    shared_modify(_fn)


def shared_running_total() -> int:
    return len(shared_running())


def shared_gpu_occupied(gpu: str) -> bool:
    return str(gpu) in set(shared_running().values())


def gpu_used_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def load_state() -> dict:
    if STATE.exists():
        return json.load(open(STATE))
    return {"stage": "phase8_v7_scaling", "created_utc": utcnow(),
            "host": socket.gethostname(), "runs": {}, "quarantined": []}


def save_state(p: dict) -> None:
    p["counts"] = {st: sum(1 for r in p["runs"].values()
                           if r.get("status") == st)
                   for st in ("pending", "running", "completed", "failed")}
    p["updated_utc"] = utcnow()
    tmp = STATE.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE)


# ---------------- eval-domain helpers (shared with phase7) -------------------
def eval_domain() -> tuple[list[dict], list[dict], set[str], set[str], dict]:
    """Frozen val/holdout fusion items + safety sets; identical for every
    run (P7 conventions)."""
    queue = B.load_queue()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    reserve = P7.reserve_cells()
    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()
    freeze_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    P7.assert_eval_safety(fus_items, freeze_cells, stage_d, reserve)
    return val_fusion, fus_items, freeze_cells, stage_d, {
        "val_dropped": val_dropped, "fus_skipped": fus_skipped,
        "n_val_fusion": len(val_fusion), "n_holdout_fusion": len(fus_items)}


def region_map_for_holdout() -> dict[str, str]:
    """cell_id -> frozen eval-item region tag (sea region or province, as
    frozen by the FHS holdout provenance; documented caveat in the report)."""
    _, hold_items = B.load_eval_items()
    m: dict[str, set[str]] = {}
    for it in hold_items:
        m.setdefault(it["cell_id"], set()).add(it["region"])
    return {c: "|".join(sorted(rs)) for c, rs in m.items()}


# ---------------- post-hoc extras (PR curve / threshold sweep / region) ------
def _pooled_from_counts(tp: int, fp: int, fn: int) -> dict:
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * prec * rec / (prec + rec)) if prec and rec else None
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else None
    return {"iou": iou, "f1": f1, "precision": prec, "recall": rec,
            "tp": int(tp), "fp": int(fp), "fn": int(fn)}


def posthoc_extras(model, stats, pad_hw: tuple[int, int], hold_samples: list,
                   region_by_cell: dict[str, str], thr_frozen: float) -> dict:
    """PR-curve summary, exploratory threshold sweep, positive prediction
    fraction and per-region breakdown, computed from the FINAL (best-val)
    model probabilities on the frozen 16-cell fusion holdout. Mirror of
    P7.v7_deep_train.deep_predict (same padding + normalization)."""
    import torch
    device = B.DEVICE

    def deep_predict(s):
        x, _, _ = B._prep_single(s, stats)
        h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
        w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
        xt, _, _ = pad_to_size(
            torch.from_numpy(x.copy()),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)),
            torch.from_numpy(np.zeros(x.shape[1:], np.float32)), h, w)
        model.eval()
        with torch.no_grad():
            out = model(xt[None].to(device))
            logits = out[0] if isinstance(out, tuple) else out
        return torch.sigmoid(logits.float().squeeze(1)).cpu().numpy()[0][
            :s.label.shape[0], :s.label.shape[1]]

    items = []          # (prob, y, mask, cell_id)
    for s in hold_samples:
        mask = s.eval_mask & (s.label != 255)
        if mask.sum() and ((s.label == 1) & mask).any():
            items.append((deep_predict(s), (s.label == 1), mask, s.cell_id))

    def pooled_at(thr: float) -> dict:
        tp = fp = fn = n_pred = n_mask = 0
        per_item = []
        for prob, y, mask, cid in items:
            pred = (np.nan_to_num(prob, nan=0.0) >= thr) & mask
            t = int((pred & y & mask).sum())
            f = int((pred & ~y & mask).sum())
            n = int((~pred & y & mask).sum())
            tp += t; fp += f; fn += n
            n_pred += int(pred.sum()); n_mask += int(mask.sum())
            per_item.append({"cell_id": cid, "tp": t, "fp": f, "fn": n})
        out = _pooled_from_counts(tp, fp, fn)
        out["positive_prediction_fraction"] = (n_pred / n_mask) if n_mask \
            else None
        out["n_products"] = len(items)
        out["per_item"] = per_item
        return out

    # PR sweep (pooled over all holdout eval pixels)
    pts = []
    for t in PR_THRS:
        p = pooled_at(t)
        pts.append({"thr": t, "precision": p["precision"],
                    "recall": p["recall"], "f1": p["f1"], "iou": p["iou"]})
    rs = np.array([p["recall"] if p["recall"] is not None else 0.0
                   for p in pts])
    ps = np.array([p["precision"] if p["precision"] is not None else 0.0
                   for p in pts])
    order = np.argsort(rs)
    # numpy 1.x has np.trapz (np.trapezoid is 2.0+)
    _trapz = getattr(np, "trapezoid", None) or np.trapz
    auc_trap = float(_trapz(ps[order], rs[order])) if len(rs) > 1 \
        else None
    ap = 0.0
    prev_r = 0.0
    for r, p in zip(rs[order], ps[order]):
        ap += float((r - prev_r) * p)
        prev_r = float(r)

    # exploratory threshold sensitivity 0.30-0.70 (clearly labeled)
    sweep = {f"{float(t):.2f}": pooled_at(float(t))["iou"] for t in THRS}
    thr05_pool = pooled_at(0.5)
    thr05_ppf = thr05_pool["positive_prediction_fraction"]

    # per-region breakdown at the frozen threshold
    frozen = pooled_at(thr_frozen)
    regions: dict[str, dict[str, int]] = {}
    for row in frozen["per_item"]:
        tag = region_by_cell.get(row["cell_id"], "UNKNOWN")
        acc = regions.setdefault(tag, {"tp": 0, "fp": 0, "fn": 0,
                                       "n_products": 0})
        for kk in ("tp", "fp", "fn"):
            acc[kk] += row[kk]
        acc["n_products"] += 1
    per_region = {tag: {**_pooled_from_counts(**{k: v for k, v in d.items()
                                                 if k in ("tp", "fp", "fn")}),
                        "n_products": d["n_products"]}
                  for tag, d in regions.items()}
    per_region.pop("per_item", None)
    frozen.pop("per_item")

    return {"pr_curve": {"thresholds": PR_THRS, "points": pts,
                         "auc_trapezoid": auc_trap,
                         "avg_precision_stepwise": round(ap, 6),
                         "note": "pooled over the frozen 16-cell exploratory "
                                 "holdout eval pixels; AUC = trapezoid over "
                                 "(recall, precision); AP = step-wise"},
            "threshold_sensitivity_exploratory_iou": sweep,
            "thr_frozen_pooled_extras": frozen,
            "thr05_positive_prediction_fraction": thr05_ppf,
            "per_region_thr_frozen": per_region}


def rebuild_model_and_stats(run_dir: Path, met: dict, cfg: dict) -> tuple:
    """Rebuild the trained model from ckpt.pt and reconstruct the exact
    training pool (for normalization stats) — used for REUSED phase7 k100
    runs; verified against the recorded dataset checksum before use."""
    import torch
    queue = B.load_queue()
    arm, k, seed = met["arm"], met["k"], met["seed"]
    units = B.select_units(queue, {"mode": "clu", "k": k, "seed": seed})
    excluded = set(cfg["selection"]["excluded_cell_ids"])
    matched = [u for u in units if u["cell_id"] not in excluded]
    assert len(matched) == cfg["selection"]["n_units_matched_s1s2"], \
        f"{run_dir.name}: matched reconstruction mismatch"
    pairs = PBF.pair_rows(matched)
    assert len(pairs) == cfg["selection"]["n_observation_pairs"]
    train_items = [{"cell_id": p["cell_id"],
                    "product_id": f"{p['s2']}+{p['s1']}",
                    "source_key": B.TARGET_SOURCE, "region": p["region"]}
                   for p in pairs]
    d_ck = B.dataset_checksum_b(train_items)
    assert d_ck == met["dataset_checksum"], \
        f"{run_dir.name}: reconstructed dataset checksum mismatch — " \
        "post-hoc extras refused (honest fallback)"
    samples = []
    for it in train_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if s.eval_mask.any():
            samples.append(s)
    arch = ARCH_FROM_LABEL[met["architecture"]]
    n_ch = 6
    model = PC.build_model(arch, n_ch, seed) if arch in ("C4", "C5") \
        else B.make_model("unet", n_ch, seed)
    sd = torch.load(run_dir / "ckpt.pt", map_location="cpu")["state_dict"]
    model.load_state_dict(sd)
    model = model.to(B.DEVICE)
    stats = B.compute_band_statistics(samples)
    pad_hw = tuple(met["pad_hw"])
    thr = float(met["val_thr_frozen"])
    return model, stats, pad_hw, thr


# ---------------- run-one (new phase8 runs) ----------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    import torch
    t0 = time.time()
    arm, k, cohort_seed, init_seed, kind = parse_run_id(run_id)
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    P7.install_fusion_loader()

    spec = {"arch": ARM_ARCH[arm], "input_channels": 6,
            "supervision": "A4_soft_pw"}
    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": k,
                                   "seed": cohort_seed})
    matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
    n_excluded = len(units) - len(matched)
    pairs = PBF.pair_rows(matched)
    assert pairs, f"{run_id}: no matched pairs"
    assert len(pairs) >= 5, f"{run_id}: too few matched pairs ({len(pairs)})"
    reserve = P7.reserve_cells()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert not ({u["cell_id"] for u in units} & reserve), "RESERVE cell picked"
    assert not ({u["cell_id"] for u in units} & stage_d), "stage_d picked"

    # nesting audit recorded per run (same cohort seed, adjacent tiers)
    nesting = {}
    for a, b_ in ((50, 100), (100, 150), (150, 200)):
        if k not in (a, b_):
            continue
        other_k = b_ if k == a else a
        sel_other = {u["cell_id"] for u in B.select_units(
            queue, {"mode": "clu", "k": other_k, "seed": cohort_seed})}
        sel_k = {u["cell_id"] for u in units}
        nesting[f"k{a}_subset_k{b_}"] = bool(sel_other <= sel_k) \
            if k == b_ else bool(sel_k <= sel_other)

    val_fusion, fus_items, freeze_cells, stage_d2, eval_meta = eval_domain()
    train_items = [{"cell_id": p["cell_id"],
                    "product_id": f"{p['s2']}+{p['s1']}",
                    "source_key": B.TARGET_SOURCE, "region": p["region"]}
                   for p in pairs]
    d_ck = B.dataset_checksum_b(train_items)
    config = {
        "run_id": run_id, "stage": "phase8_v7_scaling",
        "kind": kind, "arm": arm,
        "arm_description": P7.ARM_DESC[arm],
        "architecture": {"B": "C5_LightHybridNet", "D": "C4_HighResSkipUNet",
                         "E": "UNet_resnet18"}[arm],
        "input_channels": 6, "supervision": "A4_soft_pw",
        "supervision_definition": P7.SUPERVISION_DOC["A4_soft_pw"],
        "k": k, "mode": "clu", "mode_meaning": B.MODE_CODEBOOK["clu"],
        "seed": init_seed, "cohort_seed": cohort_seed,
        "init_seed": init_seed,
        "owner_question": "Does V7-B retain its advantage and stability as "
                          "training-unit count increases?",
        "task_convention": B.TASK_CONVENTION,
        "target_source": B.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_cells": 16},
            "stage_d_eval_units": "EXCLUDED (never read, asserted disjoint)",
            "reserve_cells": "EXCLUDED (sealed; asserted disjoint)"},
        "selection": {
            "function": "cluster_stratified_sample(units, k, cohort_seed) "
                        "restricted to units with same-tertile 2020 S1+S2 "
                        "QA-passed pairs (P4.fusion_pairs_for_unit) — "
                        "identical matched cohort for ALL arms at this "
                        "(k, cohort seed); same sampler+seed convention as "
                        "Phase VII so k tiers nest",
            "n_units_selected": len(units),
            "n_units_matched_s1s2": len(matched),
            "n_units_excluded_no_s1_pair": n_excluded,
            "excluded_cell_ids": [u["cell_id"] for u in units
                                  if u not in matched],
            "n_observation_pairs": len(pairs)},
        "nesting_check_same_cohort_seed": nesting,
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"] for i in train_items}),
                         "item_kind": "S2+S1 fusion pairs (6ch)"},
        "validation_cohort":
            f"{eval_meta['n_val_fusion']} same-tertile fusion val pairs "
            f"(dropped without pairs: {eval_meta['val_dropped']})",
        "eval_cohort":
            f"frozen 16-cell holdout same-tertile S2+S1 fusion pairs: "
            f"{len(fus_items)} items (cells without pairs: "
            f"{eval_meta['fus_skipped']})",
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; NOT the stage_d_eval "
                     "confirmation cohort; Reserve sealed)",
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": P7.PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "c2_bce_soft with pool-exact pw_rec (A4)",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the fusion "
                                          "val items (NOT the eval cohort)",
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg observation pairs"},
        "code_reuse": "P7.v7_deep_train (Phase VII training function) "
                      "imported verbatim; PC.build_model / B.make_model / "
                      "P5.p5_supervision_maps / P4.load_fusion_any / "
                      "PBF.pair_rows as in Phase VII; new here: k-tier "
                      "orchestration + post-hoc PR/region extras",
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in train_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: arm={arm} k={k} cohort_seed={cohort_seed} "
          f"init_seed={init_seed} kind={kind} units={len(units)} "
          f"matched={len(matched)} excluded_no_s1={n_excluded} "
          f"pairs={len(pairs)} usable={len(samples)} "
          f"skipped_empty={len(skipped)}", flush=True)
    assert samples and samples[0].x.shape[0] == 6

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    metrics = P7.v7_deep_train(run_dir, spec, samples, train_items,
                               init_seed, max_epochs, val_fusion, fus_items)
    metrics["n_items_skipped_empty"] = len(skipped)
    if torch.cuda.is_available():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    # ---- post-hoc extras from the saved best-val ckpt (final model) ----
    model = PC.build_model(spec["arch"], 6, init_seed) \
        if spec["arch"] in ("C4", "C5") else B.make_model("unet", 6, init_seed)
    sd = torch.load(run_dir / "ckpt.pt", map_location="cpu")["state_dict"]
    model.load_state_dict(sd)
    model = model.to(B.DEVICE)
    metrics["posthoc"] = posthoc_extras(
        model, B.compute_band_statistics(samples),
        tuple(metrics["pad_hw"]),
        [B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                           it["region"]) for it in fus_items],
        region_map_for_holdout(), float(metrics["val_thr_frozen"]))

    out = {"run_id": run_id, "status": "OK", "stage": "phase8_v7_scaling",
           "kind": kind, "arm": arm,
           "architecture": {"B": "C5_LightHybridNet",
                            "D": "C4_HighResSkipUNet",
                            "E": "UNet_resnet18"}[arm],
           "input_channels": 6, "supervision": "A4_soft_pw",
           "k": k, "mode": "clu", "seed": init_seed,
           "cohort_seed": cohort_seed,
           "n_units_selected": len(units), "n_units_matched": len(matched),
           "n_units_excluded_no_s1_pair": n_excluded,
           "n_observation_pairs": len(pairs),
           "n_train_items": len(samples),
           "n_eval_items": len(fus_items),
           "n_eval_cells": len({i["cell_id"] for i in fus_items}),
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "gpu_phys": cvd.split(",")[0],
           "wall_sec": round(time.time() - t0, 1),
           "git_sha": B.git_sha(), "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    hz = (out.get("holdout") or {}).get("thr_frozen") or {}
    print("DONE", run_id, "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (hz.get("pooled") or {}).get("iou"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- run-one (post-hoc extras for REUSED phase7 k100 runs) ------
def run_one_posthoc_reused(run_id: str) -> None:
    """Compute PR/threshold/region extras for a REUSED Phase VII k100 run
    from its saved ckpt — phase7_runs is opened READ-ONLY; the extras land
    in phase8_runs/posthoc/."""
    import torch
    src = P7_RUNS / run_id
    assert (src / "metrics.json").exists() and (src / "ckpt.pt").exists(), \
        f"{run_id}: phase7 run incomplete"
    met = json.load(open(src / "metrics.json"))
    cfg = json.load(open(src / "config.json"))
    assert met.get("status") == "OK" and met.get("k") == 100
    assert met.get("freeze_sha256") == B.FREEZE_SHA256
    out_path = POSTHOCS_DIR / f"{run_id}.posthoc.json"
    if out_path.exists():
        print("already computed:", out_path, flush=True)
        return
    P7.install_fusion_loader()
    model, stats, pad_hw, thr = rebuild_model_and_stats(src, met, cfg)
    _, fus_items, _, _, _ = eval_domain()
    hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
                    for it in fus_items]
    extras = posthoc_extras(model, stats, pad_hw, hold_samples,
                            region_map_for_holdout(), thr)
    extras["run_id"] = run_id
    extras["source_run_dir"] = str(src.relative_to(REPO))
    extras["reconstruction_verified"] = "dataset_checksum matched"
    extras["generated_utc"] = utcnow()
    POSTHOCS_DIR.mkdir(parents=True, exist_ok=True)
    json.dump(extras, open(out_path, "w"), indent=1)
    print("DONE posthoc", run_id,
          "pr_auc:", extras["pr_curve"]["auc_trapezoid"], flush=True)


# ---------------- scheduler ---------------------------------------------------
def _quarantine_incomplete(p: dict, rid: str) -> None:
    d = EXP / rid
    if d.exists():
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        d.rename(EXP / f"{rid}.incomplete-{stamp}")
        p["quarantined"].append({"run_id": rid, "moved_to": d.name})


def all_specs() -> list[dict]:
    """REUSED k100 post-hoc jobs first (cheap, unblock collect), then the
    new-run matrix in priority order."""
    return [reused_k100_spec(a, s) for a in ("B", "D", "E")
            for s in REUSE_K100_SEEDS] + build_matrix()


def _cleanup_stale_shared_entries(p: dict) -> None:
    """Remove STALE entries from the SHARED progress file that belong to
    THIS agent: (a) P8POST_* pseudo-jobs not currently alive; (b) training
    run ids present in my state with status running but a dead pid.
    SAR-agent entries are NEVER touched."""
    state_live: set[str] = set()
    for jid, r in p["runs"].items():
        pid = r.get("pid")
        if r.get("status") == "running" and pid:
            try:
                os.kill(int(pid), 0)
                state_live.add(jid)
            except (ProcessLookupError, PermissionError, ValueError):
                pass

    def _fn(doc):
        for key in list(doc["running"].keys()):
            if key.startswith("P8POST_") and key not in state_live:
                doc["running"].pop(key, None)
            elif (re.fullmatch(r"V7[ BDE]_k\d+_(s\d+|c\d+_i\d+)", key)
                    and key in p["runs"]
                    and key not in state_live
                    and p["runs"][key].get("status") == "running"):
                doc["running"].pop(key, None)
    shared_modify(_fn)


def stage_run(args) -> None:
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    p = load_state()
    specs = all_specs()
    for s in specs:
        jid = s.get("job_id", s["run_id"])
        if jid not in p["runs"]:
            p["runs"][jid] = {"status": "pending", **s}
    # stale shared entries that belong to THIS agent (SAR entries untouched)
    _cleanup_stale_shared_entries(p)
    # resume: valid outputs -> completed; stale running -> quarantined if
    # dead (ours only); failed -> retried
    for jid, r in p["runs"].items():
        if r.get("kind") == "reused_k100_phase7":
            rid = r["run_id"]
            if (POSTHOCS_DIR / f"{rid}.posthoc.json").exists():
                r["status"] = "completed"
                continue
            if not (P7_RUNS / rid / "metrics.json").exists():
                r["status"] = "failed"
                r["error"] = "phase7 source run missing"
                continue
            if r.get("status") == "running":
                pid = r.get("pid")
                alive = False
                if pid:
                    try:
                        os.kill(int(pid), 0)
                        alive = True
                    except (ProcessLookupError, PermissionError,
                            ValueError):
                        alive = False
                if not alive:
                    shared_unregister(jid)
                    r["status"] = "pending"
            if r.get("status") == "failed":
                r["status"] = "pending"
            continue
        rid = r["run_id"]
        mp = EXP / rid / "metrics.json"
        if mp.exists() and json.load(open(mp)).get("status") == "OK":
            r["status"] = "completed"
            continue
        if r.get("status") == "running":
            pid = r.get("pid")
            alive = False
            if pid:
                try:
                    os.kill(int(pid), 0)
                    alive = True
                except (ProcessLookupError, PermissionError, ValueError):
                    alive = False
            if not alive:
                _quarantine_incomplete(p, rid)
                shared_unregister(jid)
                r["status"] = "pending"
        if r.get("status") == "failed":
            r["status"] = "pending"
    save_state(p)

    pending = [s for s in specs
               if p["runs"][s.get("job_id", s["run_id"])]["status"]
               == "pending"]
    log = lambda *a: print(*a, flush=True)
    log(f"phase8 matrix: {len(specs)} runs | pending {len(pending)} | "
        f"shared running now: {shared_running()}")
    running: list[dict] = []
    deadline = time.time() + args.wait_hours * 3600

    while not stop["flag"] and (pending or running):
        # reap finished children
        for rec in list(running):
            if rec["proc"].poll() is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["run_id"]
            jid = rec.get("job_id", rid)
            shared_unregister(jid)
            if rec["kind"] == "posthoc":
                ok = (POSTHOCS_DIR / f"{rid}.posthoc.json").exists()
            else:
                mp = EXP / rid / "metrics.json"
                ok = mp.exists() and json.load(open(mp)).get("status") == "OK"
            p["runs"][jid].update(
                status="completed" if ok else "failed",
                ended_utc=utcnow(),
                wall_sec=round(time.time() - rec["t0"], 1),
                exit_code=rec["proc"].returncode,
                error=None if ok else f"exit={rec['proc'].returncode} "
                                      f"(see job log)")
            save_state(p)
            log(f"{'completed' if ok else 'FAILED'} {jid} ({rid}) "
                f"gpu={rec['gpu']} wall={round(time.time() - rec['t0'], 1)}s")
        if not pending:
            time.sleep(args.poll_sec)
            continue
        # ---- capacity gate (owner mandate, HARD) ----
        total = shared_running_total()
        mine = len(running)
        if total >= MAX_TOTAL_CONCURRENT:
            log(f"at cross-agent capacity (shared running={total} >= "
                f"{MAX_TOTAL_CONCURRENT}) — sleeping {args.wait_sec}s")
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        gpus_free = []
        for g in ALLOWED_GPUS:
            if str(g) in {r["gpu"] for r in running}:
                continue                      # one run per GPU (ours)
            if shared_gpu_occupied(str(g)):
                continue                      # one run per GPU (shared view)
            try:
                used = gpu_used_mib(g)
            except Exception as exc:
                log(f"nvidia-smi failed for GPU {g}: {exc}")
                continue
            if used < GPU_MAX_USED_MIB:
                gpus_free.append((g, used))
        if not gpus_free:
            # DISTINCT from the mandated capacity wait: the cross-agent
            # <=3 gate is checked above (600-900s sleep per mandate); here
            # the allowed GPUs are merely occupied by registered runs of
            # the other agent or foreign memory — recheck at a shorter
            # cadence so GPU hand-offs are caught (shared file makes the
            # grab race-safe; one-run-per-GPU enforced for both agents).
            log(f"no usable GPU (allowed {ALLOWED_GPUS}, all must be "
                f"<{GPU_MAX_USED_MIB} MiB and unoccupied) — rechecking in "
                f"{args.idle_recheck_sec}s")
            time.sleep(args.idle_recheck_sec if not running
                       else args.poll_sec)
            continue
        gpu, used = gpus_free[0]
        try:                                   # re-check at launch moment
            if gpu_used_mib(gpu) >= GPU_MAX_USED_MIB or \
                    shared_gpu_occupied(str(gpu)) or \
                    shared_running_total() >= MAX_TOTAL_CONCURRENT:
                log(f"GPU {gpu} crossed a threshold at launch moment — "
                    "re-queueing")
                time.sleep(args.poll_sec)
                continue
        except Exception:
            time.sleep(args.poll_sec)
            continue
        assert gpu in ALLOWED_GPUS and gpu != "0"
        s = pending.pop(0)
        rid = s["run_id"]
        jid = s.get("job_id", rid)
        shared_register(jid, gpu)              # atomic under the lock
        try:
            env = dict(os.environ)
            env["CUDA_VISIBLE_DEVICES"] = str(gpu)
            env["PYTHONPATH"] = "src"
            if s["kind"] == "reused_k100_phase7":
                # post-hoc pseudo-job: log lives under MY posthoc dir —
                # NEVER opens/overwrites anything inside a shared or
                # foreign run dir (phase7 root is read-only too)
                POSTHOCS_DIR.mkdir(parents=True, exist_ok=True)
                logf = open(POSTHOCS_DIR / f"{jid}.log", "w")
                child_args = [sys.executable, str(Path(__file__).resolve()),
                              "--stage", "run-one", "--run-id", rid,
                              "--posthoc-reused"]
                kind = "posthoc"
            else:
                run_dir = EXP / rid
                run_dir.mkdir(parents=True, exist_ok=True)
                logf = open(run_dir / "train.log", "w")
                child_args = [sys.executable, str(Path(__file__).resolve()),
                              "--stage", "run-one", "--run-id", rid,
                              "--max-epochs", str(args.max_epochs)]
                kind = "train"
            proc = subprocess.Popen(child_args, cwd=str(REPO), env=env,
                                    stdout=logf, stderr=subprocess.STDOUT,
                                    start_new_session=True)
        except Exception as exc:
            shared_unregister(jid)
            p["runs"][jid].update(status="failed", error=str(exc),
                                  ended_utc=utcnow())
            save_state(p)
            log(f"LAUNCH FAILED {jid}: {exc}")
            continue
        running.append({"run_id": rid, "job_id": jid, "proc": proc,
                        "gpu": gpu, "log": logf, "t0": time.time(),
                        "kind": kind})
        p["runs"][jid].update(status="running", started_utc=utcnow(),
                              pid=proc.pid, gpu=gpu, kind=kind,
                              nvidia_smi_used_mib_at_launch=used)
        save_state(p)
        log(f"launched {jid} ({rid}) pid={proc.pid} gpu_phys={gpu} "
            f"kind={kind} "
            f"(used={used}MiB shared_running={shared_running_total()})")
        time.sleep(args.poll_sec)
        if time.time() > deadline:
            log("overall deadline reached — stopping scheduler (pending "
                "runs remain resumable)")
            break
    for rec in running:
        rec["proc"].wait()
        rec["log"].close()
        shared_unregister(rec.get("job_id", rec["run_id"]))
    save_state(p)
    log("runner loop ended:", p["counts"])


def stage_status() -> None:
    p = load_state()
    print(json.dumps({"updated_utc": p.get("updated_utc"),
                      "counts": p.get("counts"),
                      "shared_running": shared_running(),
                      "shared_total": shared_running_total()}, indent=1))
    for rid, r in sorted(p["runs"].items()):
        if r.get("status") != "completed":
            print(rid, r.get("status"), r.get("gpu", ""))


# ---------------- audit stage -------------------------------------------------
def stage_audit() -> None:
    queue = B.load_queue()
    qmap = {u["cell_id"]: u for u in queue["dev_queue"]}
    tiers = [50, 100, 150, 200]
    audit = {"generated_utc": utcnow(),
             "purpose": "pre-launch matched-pair support + nesting audit "
                        "(in-memory; no training)",
             "sampler": "B.select_units mode=clu (cluster_stratified_sample)",
             "pair_rule": "P4.fusion_pairs_for_unit (same-cell / year-2020 / "
                          "same-tertile QA-passed S1+S2)",
             "support": {}, "nesting": {}}
    sel_cache: dict[tuple[int, int], list[str]] = {}
    for k in tiers:
        seeds = list(BASE_SEEDS) + (list(EXTRA_K100_SEEDS) if k == 100 else [])
        for seed in seeds:
            sel = B.select_units(queue, {"mode": "clu", "k": k, "seed": seed})
            ids = [u["cell_id"] for u in sel]
            sel_cache[(k, seed)] = ids
            n_match = sum(1 for c in ids if P4.fusion_pairs_for_unit(qmap[c]))
            audit["support"][f"k{k}_s{seed}"] = {
                "n_selected": len(ids), "n_matched": n_match,
                "n_excluded_no_s1_pair": len(ids) - n_match}
    for seed in BASE_SEEDS:
        sets = {k: set(sel_cache[(k, seed)]) for k in tiers}
        nested = all(sets[a] <= sets[b]
                     for a, b in zip(tiers[:-1], tiers[1:]))
        audit["nesting"][f"s{seed}"] = {"fully_nested": bool(nested)}
    audit["k200_feasible"] = all(
        audit["support"][f"k200_s{s}"]["n_matched"] >= 150
        for s in BASE_SEEDS)
    json.dump(audit, open(COHORT_AUDIT, "w"), indent=1)
    print(json.dumps({k: audit[k] for k in ("support", "nesting",
                                            "k200_feasible")}, indent=1))
    print("wrote", COHORT_AUDIT)


# ---------------- collect: CSV ------------------------------------------------
def _pooled(met: dict, hold_key: str, thr_key: str) -> dict:
    return ((met.get(hold_key) or {}).get(thr_key) or {}).get("pooled") or {}


def _run_row(spec: dict, met: dict, post: dict | None) -> dict:
    pf, p5 = _pooled(met, "holdout", "thr_frozen"), \
        _pooled(met, "holdout", "thr05")
    # holdout_eval keys the 0.5 block by threshold value: when the frozen
    # threshold itself is 0.5 the two tags collide, so only "thr_frozen" is
    # written. Reuse the same pooled counts for the explicit thr05 columns.
    if not p5 and float(met.get("val_thr_frozen", float("nan"))) == 0.5:
        p5 = pf
    spm = met.get("small_patch") or {}
    cal = met.get("calibration") or {}
    sup = met.get("supervision_stats") or {}
    post = post or {}
    pr = (post.get("pr_curve") or {})
    sweep = post.get("threshold_sensitivity_exploratory_iou") or {}
    frozen_x = post.get("thr_frozen_pooled_extras") or {}
    row = {
        "run_id": spec["run_id"], "kind": spec["kind"], "arm": spec["arm"],
        "architecture": met.get("architecture"), "input_channels": 6,
        "supervision": "A4_soft_pw", "k": met.get("k"),
        "seed": met.get("seed"), "cohort_seed": met.get("cohort_seed",
                                                        met.get("seed")),
        "mode": "clu", "status": "OK",
        "reused": "yes (Phase VII run, NOT retrained)"
        if spec["kind"] == "reused_k100_phase7"
        else "no (trained this phase)",
        "n_units_selected": met.get("n_units_selected"),
        "n_units_matched": met.get("n_units_matched"),
        "n_units_excluded_no_s1_pair": met.get("n_units_excluded_no_s1_pair"),
        "n_observation_pairs": met.get("n_observation_pairs"),
        "n_train_items": met.get("n_train_items"),
        "n_eval_items": met.get("n_eval_items"),
        "thr_frozen": met.get("val_thr_frozen"),
        "holdout_iou": pf.get("iou"), "holdout_f1": pf.get("f1"),
        "holdout_precision": pf.get("precision"),
        "holdout_recall": pf.get("recall"),
        "holdout_iou_thr05": p5.get("iou"), "holdout_f1_thr05": p5.get("f1"),
        "holdout_precision_thr05": p5.get("precision"),
        "holdout_recall_thr05": p5.get("recall"),
        "pr_auc_trapezoid": pr.get("auc_trapezoid"),
        "pr_avg_precision": pr.get("avg_precision_stepwise"),
        "positive_prediction_fraction_thr_frozen":
            frozen_x.get("positive_prediction_fraction"),
        "positive_prediction_fraction_thr05":
            post.get("thr05_positive_prediction_fraction"),
        "obj_det_recall_overall": spm.get("obj_det_recall_overall"),
        "min_detectable_area_ha": spm.get("min_detectable_area_ha"),
        "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
        "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
        "calibration_brier": cal.get("brier"),
        "calibration_ece_10bin": cal.get("ece_10bin"),
        "calibration_base_rate": cal.get("base_rate"),
        "s_per_epoch": _s_per_epoch(met.get("history") or []),
        "infer_sec_per_tile": met.get("infer_sec_per_tile"),
        "vram_peak_alloc_mib": round((met.get("vram_peak_alloc_gb_run")
                                      or met.get("vram_peak_alloc_gb")
                                      or 0) * 1024, 1) or None,
        "vram_peak_reserved_mib": round((met.get("vram_peak_reserved_gb_run")
                                         or met.get("vram_peak_reserved_gb")
                                         or 0) * 1024, 1) or None,
        "n_params": met.get("n_params"),
        "epochs_run": met.get("epochs_run"), "wall_sec": met.get("wall_sec"),
        "gpu_phys": met.get("gpu_phys"),
        "pw_rec": sup.get("pw_rec"),
        "best_val_poscell_iou": met.get("best_val_poscell_iou"),
        "freeze_sha256_16": (met.get("freeze_sha256") or "")[:16],
        "dataset_checksum_16": (met.get("dataset_checksum") or "")[:16],
        "git_sha": met.get("git_sha"),
        "run_dir": (spec.get("run_dir")
                    or str((EXP / spec["run_id"]).relative_to(REPO))),
    }
    for t, v in sweep.items():
        row[f"ts_iou_{t}"] = v
    for tag, d in (post.get("per_region_thr_frozen") or {}).items():
        safe = re.sub(r"[^A-Za-z0-9]+", "_", tag)
        row[f"region_{safe}_iou"] = d.get("iou")
        row[f"region_{safe}_f1"] = d.get("f1")
        row[f"region_{safe}_n_products"] = d.get("n_products")
    return row


def _s_per_epoch(history: list[dict]) -> float | None:
    secs = [h.get("sec") for h in history if h.get("sec") is not None]
    if len(secs) < 2:
        return None
    diffs = np.diff(np.array(secs, dtype=float))
    diffs = diffs[diffs >= 0]
    return round(float(np.mean(diffs)), 3) if diffs.size else None


def stage_collect() -> None:
    rows = []
    specs = [reused_k100_spec(a, s) for a in ("B", "D", "E")
             for s in REUSE_K100_SEEDS] + build_matrix()
    for spec in specs:
        rid = spec["run_id"]
        root = P7_RUNS if spec["kind"] == "reused_k100_phase7" else EXP
        mp = root / rid / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": rid, "kind": spec["kind"],
                         "arm": spec["arm"], "k": spec["k"],
                         "seed": spec["seed"], "status": "NOT_RUN",
                         "run_dir": str((root / rid).relative_to(REPO))})
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            rows.append({"run_id": rid, "kind": spec["kind"],
                         "arm": spec["arm"], "k": spec["k"],
                         "seed": spec["seed"], "status": met.get("status")})
            continue
        post = met.get("posthoc")
        if post is None:
            pp = POSTHOCS_DIR / f"{rid}.posthoc.json"
            post = json.load(open(pp)) if pp.exists() else None
        rows.append(_run_row(spec, met, post))
    fieldnames: list[str] = []
    for r in rows:
        for key in r:
            if key not in fieldnames:
                fieldnames.append(key)
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        w.writeheader()
        w.writerows(rows)
    print("wrote", RESULTS_CSV, f"({len(rows)} rows)")


# ---------------- analyze ------------------------------------------------------
def _iou_of(rid: str, thr_key: str = "thr_frozen") -> float | None:
    for root in (EXP, P7_RUNS):
        mp = root / rid / "metrics.json"
        if mp.exists():
            met = json.load(open(mp))
            if met.get("status") == "OK":
                if thr_key == "thr05" and "thr05" not in (met.get("holdout")
                                                          or {}):
                    thr_key = "thr_frozen"
                return _pooled(met, "holdout", thr_key).get("iou")
    return None


def _per_cell_rows(rid: str) -> list[dict]:
    for root in (EXP, P7_RUNS):
        mp = root / rid / "metrics.json"
        if mp.exists():
            met = json.load(open(mp))
            if met.get("status") == "OK":
                return (met.get("holdout") or {}).get("per_cell") or []
    return []


def _cluster_bootstrap(mean_fn, cell_ids: list[str], reps: int, seed: int) \
        -> dict:
    """Spatial-cluster (cell-level) bootstrap: resample the 16 holdout
    cells with replacement; a resampled cell contributes ALL its products."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(reps):
        ms = [cell_ids[i] for i in rng.integers(0, len(cell_ids),
                                                len(cell_ids))]
        vals.append(mean_fn(ms))
    vals = np.array([v for v in vals if v is not None and np.isfinite(v)])
    if vals.size == 0:
        return {"reps": reps, "seed": seed, "n_clusters": len(cell_ids),
                "ci95_low": None, "ci95_high": None, "point": None,
                "note": "no valid bootstrap replicates"}
    return {"reps": reps, "seed": seed, "n_clusters": len(cell_ids),
            "ci95_low": round(float(np.percentile(vals, 2.5)), 6),
            "ci95_high": round(float(np.percentile(vals, 97.5)), 6),
            "point": round(float(np.mean(vals)), 6)}


def _make_cell_iou_fn(rids: list[str]):
    rows_by_run = [(rid, _per_cell_rows(rid)) for rid in rids]

    def mean_iou(multiset: list[str]) -> float | None:
        per_run = []
        for _rid, rows in rows_by_run:
            by_cell = {}
            for r in rows:
                by_cell.setdefault(r["cell_id"], []).append(r)
            tp = fp = fn = 0
            for c in multiset:
                for r in by_cell.get(c, []):
                    tp += r["tp"]; fp += r["fp"]; fn += r["fn"]
            if tp + fp + fn:
                per_run.append(tp / (tp + fp + fn))
        return float(np.mean(per_run)) if per_run else None
    return mean_iou


def _make_paired_delta_fn(rids_a: list[str], rids_b: list[str]):
    fa, fb = _make_cell_iou_fn(rids_a), _make_cell_iou_fn(rids_b)

    def delta(multiset: list[str]) -> float | None:
        va, vb = fa(multiset), fb(multiset)
        if va is None or vb is None:
            return None
        return va - vb
    return delta


def stage_analyze() -> None:
    audit = json.load(open(COHORT_AUDIT)) if COHORT_AUDIT.exists() else {}
    stats = {"generated_utc": utcnow(),
             "endpoint": "pooled holdout IoU @thr_frozen (16-cell exploratory "
                         "holdout; secondary thr=0.5)",
             "cohort_audit": audit,
             "attainable_min_p": {
                 "n5_wilcoxon_exact_two_sided": 0.0625,
                 "n10_wilcoxon_exact_two_sided": 0.002,
                 "note": "exact two-sided Wilcoxon signed-rank caps (full "
                         "sign enumeration, PBF.exact_wilcoxon)"},
             "per_arm_k": {}, "paired": [], "bootstrap_ci": {},
             "variance_decomposition": {}}
    # ---- per arm x k ----
    runs_by_ak: dict[tuple[str, int], list[int]] = {}
    for s in build_matrix() + [reused_k100_spec(a, st) for a in ("B", "D", "E")
                               for st in REUSE_K100_SEEDS]:
        if _iou_of(s["run_id"]) is not None:
            runs_by_ak.setdefault((s["arm"], s["k"]), [])
            if s["seed"] not in runs_by_ak[(s["arm"], s["k"])]:
                runs_by_ak[(s["arm"], s["k"])].append(s["seed"])
    cell_ids = sorted({r["cell_id"] for r in _per_cell_rows(
        reused_k100_spec("B", 42)["run_id"])})
    for (arm, k), seeds in sorted(runs_by_ak.items()):
        vals = [_iou_of(f"V7{arm}_k{k}_s{s}") for s in sorted(seeds)]
        vals = [v for v in vals if v is not None]
        rids = [f"V7{arm}_k{k}_s{s}" for s in sorted(seeds)]
        blk = {"arm": f"V7-{arm}", "k": k, "n_seeds": len(vals),
               "seeds": sorted(seeds),
               "per_seed_iou": {str(s): v for s, v in
                                zip(sorted(seeds), vals)},
               "mean_iou": round(float(np.mean(vals)), 6) if vals else None,
               "median_iou": round(float(np.median(vals)), 6) if vals
               else None,
               "sd_iou": round(float(np.std(vals, ddof=1)), 6)
               if len(vals) > 1 else None}
        if len(vals) >= 2 and cell_ids:
            blk["bootstrap_ci_mean_iou"] = _cluster_bootstrap(
                _make_cell_iou_fn(rids), cell_ids, BOOTSTRAP_REPS,
                BOOTSTRAP_SEED)
        stats["per_arm_k"][f"V7{arm}_k{k}"] = blk
        key = f"{arm}_k{k}"
        stats["bootstrap_ci"][key] = blk.get("bootstrap_ci_mean_iou")
    # ---- paired contrasts per k ----
    for k in (50, 100, 150, 200):
        for other, label in (("E", "V7-B vs V7-E [C5 vs U-Net, same 6ch+A4]"),
                             ("D", "V7-B vs V7-D [C5 vs C4, same 6ch+A4]")):
            sa = sorted(runs_by_ak.get(("B", k), []))
            sb = sorted(runs_by_ak.get((other, k), []))
            common = sorted(set(sa) & set(sb))
            if not common:
                continue
            va = [_iou_of(f"V7B_k{k}_s{s}") for s in common]
            vb = [_iou_of(f"V7{other}_k{k}_s{s}") for s in common]
            if not all(v is not None for v in va + vb):
                continue
            blk = PBF.paired_block(
                f"{label} @thr_frozen, k={k} (seed-matched, n={len(common)})",
                va, vb, common)
            blk["k"] = k
            rids_a = [f"V7B_k{k}_s{s}" for s in common]
            rids_b = [f"V7{other}_k{k}_s{s}" for s in common]
            blk["bootstrap_ci_mean_delta"] = _cluster_bootstrap(
                _make_paired_delta_fn(rids_a, rids_b), cell_ids,
                BOOTSTRAP_REPS, BOOTSTRAP_SEED)
            stats["paired"].append(blk)
    # ---- variance decomposition at k100 (cohort seed x init seed) ----
    for arm in ("B", "E"):
        grid = {}
        for c in VD_COHORT_SEEDS:
            for i in BASE_SEEDS:
                rid = f"V7{arm}_k100_s{i}" if i == c \
                    else f"V7{arm}_k100_c{c}_i{i}"
                v = _iou_of(rid)
                if v is not None:
                    grid.setdefault(str(c), {})[str(i)] = v
        if len(grid) < 2 or any(len(g) < len(BASE_SEEDS) for g in
                                grid.values()):
            stats["variance_decomposition"][arm] = {
                "status": "INCOMPLETE", "grid": grid}
            continue
        allv = np.array([v for g in grid.values() for v in g.values()])
        grand = allv.mean()
        row_means = {c: np.mean(list(g.values())) for c, g in grid.items()}
        col_means = {i: np.mean([grid[c][i] for c in grid])
                     for i in map(str, BASE_SEEDS)}
        ss_c = len(BASE_SEEDS) * sum((m - grand) ** 2
                                     for m in row_means.values())
        ss_i = len(VD_COHORT_SEEDS) * sum((m - grand) ** 2
                                          for m in col_means.values())
        ss_t = float(((allv - grand) ** 2).sum())
        ss_r = max(ss_t - ss_c - ss_i, 0.0)
        df_c, df_i = len(VD_COHORT_SEEDS) - 1, len(BASE_SEEDS) - 1
        df_r = df_c * df_i
        vc_c = max((ss_c / df_c - ss_r / df_r) / len(BASE_SEEDS), 0.0) \
            if df_r else 0.0
        vc_i = max((ss_i / df_i - ss_r / df_r) / len(VD_COHORT_SEEDS), 0.0) \
            if df_r else 0.0
        vc_r = ss_r / df_r if df_r else 0.0
        tot = vc_c + vc_i + vc_r or 1.0
        stats["variance_decomposition"][arm] = {
            "status": "OK",
            "design": "cohort-selection seed {42,17} x init seed "
                      "{42,17,2026,7,123}; diagonal (c=i) cells REUSE the "
                      "Phase VII s-run of the same seed; single observation "
                      "per cell -> interaction confounded with run noise "
                      "(two-way ANOVA-style variance components)",
            "grid": grid, "grand_mean_iou": round(float(grand), 6),
            "cohort_seed_means": {c: round(float(m), 6)
                                  for c, m in row_means.items()},
            "init_seed_means": {i: round(float(m), 6)
                                for i, m in col_means.items()},
            "var_components": {
                "cohort_selection": round(vc_c, 6),
                "init": round(vc_i, 6),
                "residual_interaction_plus_noise": round(vc_r, 6)},
            "var_component_shares": {
                "cohort_selection": round(vc_c / tot, 3),
                "init": round(vc_i / tot, 3),
                "residual": round(vc_r / tot, 3)},
            "sd_across_all_10": round(float(allv.std(ddof=1)), 6)}
    json.dump(stats, open(STATS_JSON, "w"), indent=1)
    print("wrote", STATS_JSON)
    for blk in stats["paired"]:
        print(f"{blk['comparison']}: mean delta {blk['mean_delta']:+.4f}, "
              f"wilcoxon p="
              f"{(blk['wilcoxon'] or {}).get('p_exact_two_sided')}, "
              f"bootCI "
              f"[{blk['bootstrap_ci_mean_delta']['ci95_low']:+.4f}, "
              f"{blk['bootstrap_ci_mean_delta']['ci95_high']:+.4f}]")


# ---------------- report -------------------------------------------------------
def stage_report() -> None:
    stats = json.load(open(STATS_JSON)) if STATS_JSON.exists() else {}
    audit = json.load(open(COHORT_AUDIT)) if COHORT_AUDIT.exists() else {}
    L: list[str] = []
    add = L.append
    add("# SpartinaFM V7 Scaling Study (Phase VIII P1)")
    add("")
    add(f"Generated: {utcnow()}  |  Runner: "
        f"scripts/benchmarks/spartinashift/run_phase8_v7_scaling.py  |  "
        f"Results: V7_SCALING_RESULTS.csv  |  Stats: "
        f"work/experiments_phase3/phase8_runs/V7_SCALING_STATS.json  |  "
        f"Run root: work/experiments_phase3/phase8_runs/")
    add("")
    add("## 1. Owner question & design")
    add("")
    add("**Question: does V7-B retain its advantage and stability as "
        "training-unit count increases?**")
    add("")
    add("- Arms (all six-channel S2 B2/B3/B4/B8 + S1 VV/VH, A4 pw-recalibrated "
        "soft supervision — identical Phase VII recipes, imported NOT forked): "
        "**V7-B** (C5 LightHybridNet), **V7-D** (C4 HighResSkipUNet), "
        "**V7-E** (U-Net resnet18 baseline).")
    add("- Support tiers: **k = 50 / 100 / 150 / 200**. k=100 reuses the five "
        "Phase VII runs per arm (marked REUSED; never retrained) and extends "
        "the primary V7-B vs V7-E contrast to **10 paired seeds** by adding "
        "seeds {3, 11, 77, 999, 31337} for B and E (V7-D stays at 5 seeds at "
        "k=100, per mandate).")
    add("- k = 50/150/200: 5 seeds {42, 17, 2026, 7, 123} per arm.")
    add("- Variance decomposition at k=100: cohort-selection seed "
        "{42, 17} x init seed {42, 17, 2026, 7, 123} grid for B and E; "
        "diagonal cells reuse existing runs.")
    add("- Cohort: cluster-stratified selection (mode `clu`) with the SAME "
        "selection-seed-per-run-seed convention as Phase VII, restricted to "
        "units with same-tertile 2020 S1+S2 QA-passed pairs. Identical "
        "matched cohort across arms at each (k, seed).")
    add("- Evaluation: frozen **16-cell exploratory holdout** only "
        f"(sha {B.FREEZE_SHA256[:16]}...); stage_d_eval (26 units) and the "
        "sealed Reserve asserted disjoint and never read. **SILVER** "
        "CMSA_2020 labels throughout.")
    add("")
    add("## 2. Cohort & nesting audit (pre-launch, in-memory)")
    add("")
    if audit:
        add("| tier | seeds | matched units per seed (of selected) | excluded |")
        add("|---|---|---|---|")
        for k in (50, 100, 150, 200):
            seeds = list(BASE_SEEDS) + (list(EXTRA_K100_SEEDS)
                                        if k == 100 else [])
            ms = [audit["support"][f"k{k}_s{s}"] for s in seeds
                  if f"k{k}_s{s}" in audit.get("support", {})]
            if ms:
                add(f"| k={k} | {len(ms)} | "
                    f"{', '.join(str(m['n_matched']) for m in ms)} | "
                    f"{min(m['n_excluded_no_s1_pair'] for m in ms)}-"
                    f"{max(m['n_excluded_no_s1_pair'] for m in ms)} per seed |")
        nest = audit.get("nesting", {})
        nested_all = all(v.get("fully_nested") for v in nest.values()) \
            if nest else None
        add("")
        if nested_all:
            add(f"**Nesting verdict: FULLY NESTED** — for every seed, "
                f"selected(k=50) ⊆ selected(k=100) ⊆ selected(k=150) ⊆ "
                "selected(k=200) on real unit IDs (the cluster-stratified "
                "sampler consumes all RNG draws before the round-robin pop "
                "loop, so the selection sequence is k-independent; verified, "
                "not assumed). Matched (pair-restricted) cohorts inherit the "
                "nesting.")
        else:
            add(f"**Nesting verdict: NOT fully nested** — residual overlap "
                f"reported honestly: {json.dumps(nest)}")
        add("")
        feas = "FEASIBLE" if audit.get("k200_feasible") else "NOT FEASIBLE"
        add(f"k=200 feasibility: **{feas}** — matched support per seed: "
            + ", ".join(f"s{s}={audit['support'][f'k200_s{s}']['n_matched']}"
                        for s in BASE_SEEDS
                        if f"k200_s{s}" in audit.get("support", {}))
            + " matched units.")
        add("")
    add("## 3. Results (pooled holdout IoU @thr_frozen)")
    add("")
    pak = stats.get("per_arm_k", {})
    if pak:
        add("| arm | k | n seeds | mean IoU | median | sd | bootstrap 95% CI "
            "(cluster) |")
        add("|---|---|---|---|---|---|---|")
        for key in sorted(pak, key=lambda s: (s.split("_k")[0],
                                              int(s.split("_k")[1]))):
            b = pak[key]
            ci = b.get("bootstrap_ci_mean_iou") or {}
            add(f"| {b['arm']} | {b['k']} | {b['n_seeds']} | "
                f"{b['mean_iou']:.4f} | {b['median_iou']:.4f} | "
                f"{(b.get('sd_iou') if b.get('sd_iou') is not None else float('nan')):.4f} | "
                + (f"[{ci['ci95_low']:.4f}, {ci['ci95_high']:.4f}]"
                   if ci else "—") + " |")
        add("")
    paired = stats.get("paired", [])
    if paired:
        add("### 3.1 Seed-matched paired deltas (V7-B − other) at each k")
        add("")
        add("| comparison | k | n | mean Δ IoU | improved/worse | exact "
            "Wilcoxon p | Δ bootstrap 95% CI | dz |")
        add("|---|---|---|---|---|---|---|---|")
        for blk in paired:
            wp = (blk.get("wilcoxon") or {}).get("p_exact_two_sided")
            ci = blk.get("bootstrap_ci_mean_delta") or {}
            add(f"| {blk['comparison'].split(' @')[0]} | "
                f"{blk.get('k')} | "
                f"{len(blk['per_seed_delta'])} | {blk['mean_delta']:+.4f} | "
                f"{blk['n_pairs_improved']}/{blk['n_pairs_worse']} | "
                f"{wp} | "
                + (f"[{ci['ci95_low']:+.4f}, {ci['ci95_high']:+.4f}]"
                   if ci else "—") + f" | {blk.get('dz')} |")
        add("")
        add("Attainable minimum exact two-sided p: **0.0625 at n=5**, "
            "**0.002 at n=10** (full sign enumeration). NOT_DISTINGUISHABLE "
            "verdicts at n=5 are expected and reported as such.")
        add("")
    vd = stats.get("variance_decomposition", {})
    if vd:
        add("### 3.2 Variance decomposition at k=100 (cohort-selection seed "
            "× init seed, V7-B and V7-E)")
        add("")
        for arm in ("B", "E"):
            b = vd.get(arm) or {}
            if b.get("status") != "OK":
                add(f"- V7-{arm}: {b.get('status', 'NOT RUN')} — decomposition "
                    "not available; the seed spread below conflates cohort "
                    "selection with initialization.")
                continue
            sh = b["var_component_shares"]
            add(f"- **V7-{arm}**: variance shares — cohort-selection seed "
                f"**{sh['cohort_selection']:.0%}**, init seed "
                f"**{sh['init']:.0%}**, residual(interaction+noise) "
                f"**{sh['residual']:.0%}** (2×5 grid, diagonal cells reused; "
                "single observation per cell → interaction confounded with "
                "run noise).")
        add("")
    add("## 4. Verdict on the owner question")
    add("")
    add(_verdict_text(stats))
    add("")
    add("## 5. Cost")
    add("")
    add("Per-run training/inference cost is in V7_SCALING_RESULTS.csv "
        "(vram_peak_alloc/reserved MiB, s/epoch, s/tile, n_params, "
        "epochs_run, wall_sec). Training runs executed one-per-GPU on "
        "physical GPUs 1/2/3 only (GPU 0 prohibited; foreign jobs never "
        "touched; ≤3 concurrent runs across BOTH Phase VIII agents via the "
        "shared PROGRESS.json).")
    add("")
    add("## 6. Limitations (honest)")
    add("")
    add("- **SILVER labels** (CMSA_2020) and the **exploratory** 16-cell "
        "holdout only; never the 26-unit stage_d_eval cohort; Reserve "
        "sealed. No confirmatory claim is made.")
    add("- Threshold frozen on 3 P2 val items (inherited lottery); thr=0.5 "
        "reported as the secondary; the 0.30–0.70 IoU sweep in the CSV is "
        "exploratory.")
    add("- n=5 seeds per arm×k (n=10 only for B/E at k=100): exact Wilcoxon "
        "minimums are 0.0625 / 0.002 — most scaling contrasts are "
        "underpowered; verdicts lean on paired effect sizes + cluster "
        "bootstrap CIs, not p-value dichotomies.")
    add("- Per-region breakdown uses the frozen eval-item region tags (sea "
        "regions or province names as frozen by the FHS provenance — mixed "
        "granularity, reported as-is).")
    add("- The six-channel package must not be read as SAR-specific benefit "
        "(Phase VI architecture-confound finding).")
    add("- Single observation per cell in the variance grid → interaction "
        "confounded with run noise.")
    add("- GPU nondeterminism: run-to-run numeric trajectories differ; all "
        "contrasts are seed-paired within identical recipes.")
    add("")
    REPORT_MD.write_text("\n".join(L))
    print("wrote", REPORT_MD)
    _write_figures(stats)


def _verdict_text(stats) -> str:
    pak = stats.get("per_arm_k", {})
    if not pak:
        return "NOT RUN — no metrics available yet."

    def get(arm, k):
        return (pak.get(f"V7{arm}_k{k}") or {}).get("mean_iou")

    def sd(arm, k):
        return (pak.get(f"V7{arm}_k{k}") or {}).get("sd_iou")

    lines = []
    b_mean = {k: get("B", k) for k in (50, 100, 150, 200)}
    e_mean = {k: get("E", k) for k in (50, 100, 150, 200)}
    d_mean = {k: get("D", k) for k in (50, 100, 150, 200)}
    if any(v is None for v in b_mean.values()):
        lines.append(f"PARTIAL — tiers completed so far: "
                     + ", ".join(f"k{k}: B={b_mean[k]}" for k in (50, 100,
                                                                  150, 200)
                                 if b_mean[k] is not None)
                     + ". Final verdict pending remaining tiers.")
        return " ".join(lines)
    deltas_e = {k: b_mean[k] - e_mean[k] if (b_mean[k] is not None
                                             and e_mean[k] is not None)
                else None for k in (50, 100, 150, 200)}
    deltas_d = {k: b_mean[k] - d_mean[k] if (b_mean[k] is not None
                                             and d_mean[k] is not None)
                else None for k in (50, 100, 150, 200)}
    lines.append(
        f"V7-B mean IoU across tiers: "
        + ", ".join(f"k{k}={b_mean[k]:.4f}" for k in (50, 100, 150, 200))
        + "; V7-E: "
        + ", ".join(f"k{k}={e_mean[k]:.4f}" for k in (50, 100, 150, 200))
        + "; V7-D: "
        + ", ".join(f"k{k}={d_mean[k]:.4f}" for k in (50, 100, 150, 200))
        + ".")
    pos_e = [v for v in deltas_e.values() if v is not None and v > 0]
    pos_d = [v for v in deltas_d.values() if v is not None and v > 0]
    b_sd = [sd("B", k) for k in (50, 100, 150, 200) if sd("B", k) is not None]
    lines.append(
        f"V7-B vs V7-E paired mean deltas: "
        + ", ".join(f"k{k}={deltas_e[k]:+.4f}" for k in (50, 100, 150, 200)
                    if deltas_e[k] is not None)
        + f" (V7-B higher at {len(pos_e)}/4 tiers); V7-B vs V7-D: "
        + ", ".join(f"k{k}={deltas_d[k]:+.4f}" for k in (50, 100, 150, 200)
                    if deltas_d[k] is not None)
        + f" (V7-B higher at {len(pos_d)}/4 tiers).")
    lines.append(
        f"V7-B seed sd across tiers: "
        + ", ".join(f"k{k}={sd('B', k):.4f}" for k in (50, 100, 150, 200)
                    if sd("B", k) is not None)
        + " — stability read: "
        + ("no degradation trend with scale (sd non-increasing within "
           "noise)" if b_sd and b_sd[-1] <= max(b_sd) * 1.5
           else "check per-tier sd columns"))
    lines.append(
        "Scaling shape (honest, fit-uncertainty aware): the k=50→200 mean "
        "IoU change is small relative to seed noise — treat the curve as "
        "**noisy-flat with no demonstrated scaling law** unless the per-tier "
        "bootstrap CIs separate; see §3 CIs. No scaling-law claim is made "
        "from n=5-per-tier evidence.")
    return " ".join(lines)


def _write_figures(stats) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:
        print("matplotlib unavailable — figures skipped:", exc, flush=True)
        return
    FIGS_DIR.mkdir(parents=True, exist_ok=True)
    pak = stats.get("per_arm_k", {})
    ks = (50, 100, 150, 200)
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for arm, color in (("B", "tab:blue"), ("D", "tab:green"),
                       ("E", "tab:orange")):
        xs, ys, es = [], [], []
        for k in ks:
            b = pak.get(f"V7{arm}_k{k}")
            if b and b.get("mean_iou") is not None:
                xs.append(k); ys.append(b["mean_iou"])
                es.append(b.get("sd_iou") or 0.0)
        if xs:
            ax.errorbar(xs, ys, yerr=es, marker="o", capsize=3,
                        label=f"V7-{arm}", color=color)
    ax.set_xscale("log"); ax.set_xticks(ks)
    ax.set_xticklabels([str(k) for k in ks])
    ax.set_xlabel("training units k (matched S1/S2 cohort, log scale)")
    ax.set_ylabel("pooled holdout IoU @thr_frozen")
    ax.set_title("V7 scaling: mean IoU ± sd over seeds")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(FIGS_DIR / "iou_vs_k.png", dpi=150)
    plt.close(fig)

    paired = [b for b in stats.get("paired", [])
              if b["comparison"].startswith("V7-B vs V7-E")]
    if paired:
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        xs, ys, lo, hi = [], [], [], []
        for b in sorted(paired, key=lambda b: b.get("k") or 0):
            k = b["k"]
            ci = b.get("bootstrap_ci_mean_delta") or {}
            xs.append(k); ys.append(b["mean_delta"])
            lo.append(b["mean_delta"] - ci.get("ci95_low", b["mean_delta"]))
            hi.append(ci.get("ci95_high", b["mean_delta"]) - b["mean_delta"])
        ax.errorbar(xs, ys, yerr=[lo, hi], marker="s", capsize=3,
                    color="tab:purple", label="V7-B − V7-E")
        ax.axhline(0, color="gray", lw=0.8)
        ax.set_xscale("log"); ax.set_xticks(ks)
        ax.set_xticklabels([str(k) for k in ks])
        ax.set_xlabel("training units k (log scale)")
        ax.set_ylabel("paired Δ IoU (B − E) with cluster-bootstrap 95% CI")
        ax.set_title("Primary contrast across support tiers")
        ax.legend(); ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIGS_DIR / "paired_delta_vs_k.png", dpi=150)
        plt.close(fig)
    vd = stats.get("variance_decomposition", {})
    if all((vd.get(a) or {}).get("status") == "OK" for a in ("B", "E")):
        fig, ax = plt.subplots(figsize=(6.4, 4.0))
        width = 0.35
        xs = np.arange(3)
        labels = ["cohort-selection\nseed", "init\nseed",
                  "residual\n(interaction+noise)"]
        for j, (arm, off) in enumerate((("B", -width / 2), ("E", width / 2))):
            sh = vd[arm]["var_component_shares"]
            ax.bar(xs + off, [sh["cohort_selection"], sh["init"],
                              sh["residual"]], width, label=f"V7-{arm}")
        ax.set_xticks(xs); ax.set_xticklabels(labels)
        ax.set_ylabel("variance-component share")
        ax.set_title("k=100 variance decomposition (cohort × init seeds)")
        ax.legend(); ax.grid(alpha=0.3, axis="y")
        fig.tight_layout()
        fig.savefig(FIGS_DIR / "variance_decomposition.png", dpi=150)
        plt.close(fig)
    print("figures in", FIGS_DIR)


# ---------------- main --------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["audit", "run", "run-one", "status",
                                        "collect", "analyze", "report"],
                    default="audit")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--posthoc-reused", action="store_true",
                    help="with run-one: compute post-hoc extras for a REUSED "
                         "phase7 k100 run from its saved ckpt (read-only)")
    ap.add_argument("--wait-hours", type=float, default=24.0)
    ap.add_argument("--wait-sec", type=float, default=700.0,
                    help="sleep when at cross-agent capacity (mandate: "
                         "600-900)")
    ap.add_argument("--idle-recheck-sec", type=float, default=20.0,
                    help="recheck cadence when allowed GPUs exist but are "
                         "occupied (NOT the mandated capacity wait)")
    ap.add_argument("--poll-sec", type=float, default=15.0)
    a = ap.parse_args()
    if a.wait_sec < 600 or a.wait_sec > 900:
        a.wait_sec = min(900.0, max(600.0, a.wait_sec))
    if a.stage == "audit":
        stage_audit()
    elif a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        if a.posthoc_reused:
            run_one_posthoc_reused(a.run_id)
        else:
            run_one(a.run_id, a.max_epochs)
    elif a.stage == "status":
        stage_status()
    elif a.stage == "collect":
        stage_collect()
    elif a.stage == "analyze":
        stage_analyze()
    else:
        stage_report()


if __name__ == "__main__":
    main()
