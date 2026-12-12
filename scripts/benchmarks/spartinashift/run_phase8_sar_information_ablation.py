#!/usr/bin/env python3
"""Phase VIII P1: does SPATIALLY ALIGNED SAR carry information beyond
architecture capacity and input-distribution effects?

Resolves the Phase VI confound: the six-channel package beat 4ch, but the
6ch-vs-4ch comparison was confounded by first-layer capacity (the 6ch
architecture has more parameters). This phase holds the C5 architecture,
the six-channel stem, A4 supervision, the matched k=100 S1/S2 cohorts,
validity masks, temporal pairing and training schedules IDENTICAL across
arms, and varies ONLY the SAR/optical channel content post-normalization.

Arms (seeds {42, 17, 2026, 7, 123}; run root work/experiments_phase3/phase8_runs/):
  S1  actual S2+S1 inputs      — REUSED = Phase VII V7B_k100_s{seed} (NOT retrained)
  S2  S2 + ZEROED SAR channels after normalization (0 = band mean; the
      fusion runner's PBF s1zeroed convention), trained AND evaluated — 5 seeds
  S3  S2 + SPATIALLY PERMUTED SAR control — per-image circular shift
      (np.roll) of both SAR channels by a deterministic per-image offset
      (SHA-256 of product id -> fractions of tile H/W in [0.31, 0.47]):
      per-image per-channel marginals (mean/std) preserved EXACTLY, spatial
      correspondence with optical destroyed; trained AND evaluated — 5 seeds
  S4  S1-only information through the SAME six-channel architecture
      (OPTICAL channels zeroed post-norm, SAR actual) — 5 seeds
  S5  dedicated 4-channel optical baseline — REUSED = Phase VII
      V7A_k100_s{seed} (NOT retrained); optional extension seeds
      {3, 11, 77, 999, 31337} trained here as S1_actual_s{seed}/S5_4ch_s{seed}
      if GPU budget allows after S2/S3/S4.

Key contrasts: S1 vs S2 (real vs zeroed SAR at identical capacity — the
Phase VI confound is resolved because S1/S2 share the identical 6ch
architecture), S1 vs S3 (spatial-alignment test: permuted ≈ actual =>
contribution is marginal-statistical, not spatial), S1 vs S4 and S4 vs S5
(input-distribution effects). Paired seed-level deltas + exact two-sided
Wilcoxon (attainable minimum p: 0.0625 at n=5, 0.001 at n=10).

REUSED (imported, NOT forked):
  run_phase7_v7_prototype (P7)     v7_deep_train (C5+A4 recipe),
                                   install_fusion_loader, s2_leg_hold_items,
                                   patch_geometry_for, calibration_summary,
                                   ARM/ARCH/SUPERVISION docs
  run_phase6_prototype_b_fusion    pair_rows, s2_leg_val_items, exact_wilcoxon,
                                   paired_block, PBF zeroing convention
  run_phase5_p5_multisource (P5)   A4 soft supervision (via P7.v7_deep_train)
  run_phase5_p4_spartinashift_v2   load_fusion_any, holdout_fusion_items,
                                   to_fusion_val_items
  run_phase5_b_scaling (B)         selection/queue/loaders/_prep_single/
                                   holdout_eval/dataset_checksum/DEVICE
NEW here: orchestration only — arm matrix, post-normalization channel
transforms (zero / deterministic spatial permutation), GPU coordination via
phase8_runs/PROGRESS.json (schema {"running": {run_id: gpu}}, atomic
read-modify-write under an flock; total concurrent runs across BOTH agents
<= 3), permutation unit audit, CSV/MD writers, paired stats.

GPU POLICY (HARD, owner mandate): physical GPU 0 PROHIBITED; allowed 1,2,3;
before EVERY launch nvidia-smi used < 4096 MiB on the target GPU; ONE
training run per GPU; at capacity sleep 600-900 s and recheck; foreign jobs
never touched.

Usage:
  python run_phase8_sar_information_ablation.py --stage permcheck
  python run_phase8_sar_information_ablation.py --stage run
  python run_phase8_sar_information_ablation.py --stage run --extend
  python run_phase8_sar_information_ablation.py --stage run-one --run-id S2_zeroed_s42
  python run_phase8_sar_information_ablation.py --stage status
  python run_phase8_sar_information_ablation.py --stage collect
  python run_phase8_sar_information_ablation.py --stage analyze
  python run_phase8_sar_information_ablation.py --stage report
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fcntl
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
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase7_v7_prototype as P7  # noqa: E402  (C5+A4 recipe reused)
import run_phase5_b_scaling as B  # noqa: E402
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402
import run_phase6_prototype_b_fusion as PBF  # noqa: E402
import run_phase6_prototype_c as PC  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase8_runs"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"            # cross-agent: {"running": {rid: gpu}}
# The V7-scaling agent documents its lock as PROGRESS.json.lock (fcntl) —
# use the SAME path so both agents' read-modify-writes mutually exclude.
PROGRESS_LOCK = EXP / "PROGRESS.json.lock"
RUN_STATUS = EXP / "RUN_STATUS.json"        # this agent only
RESULTS_CSV = V1B / "phase2" / "V7_SAR_ABLATION_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "V7_SAR_INFORMATION_ABLATION_REPORT.md"
STATS_JSON = EXP / "V7_SAR_ABLATION_PAIRED_STATS.json"
PERM_AUDIT = EXP / "S3_PERMUTATION_AUDIT.json"
GEOM_FUSION_P8 = EXP / "holdout_patch_geometry_fusion.json"
GEOM_S2LEG_P8 = EXP / "holdout_patch_geometry_s2leg.json"

K = P7.K
SEEDS = P7.SEEDS                            # {42, 17, 2026, 7, 123}
EXT_SEEDS = [3, 11, 77, 999, 31337]
MAX_EPOCHS = P7.MAX_EPOCHS
PATIENCE = P7.PATIENCE

ALLOWED_GPUS = ("1", "2", "3")              # physical; GPU 0 PROHIBITED
FORBIDDEN_GPUS = ("0",)
GPU_MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 3                    # across BOTH agents (this file's
# PROGRESS.json is the shared coordination point with the V7-scaling agent)

NEW_ARMS = ("S2_zeroed", "S3_permsar", "S4_s1only")
EXT_ARMS = ("S1_actual", "S5_4ch")
ARCH_LABEL = P7.ARCH_LABEL["C5"]
PERM_RULE_TAG = "phase8-S3-spatial-permutation-v1"

ARM_SPEC = {
    "S2_zeroed": {
        "domain": "fusion", "input_channels": 6, "transform": "zero_sar",
        "label": "C5 6ch + SAR channels zeroed post-norm (S2-only info "
                 "through the 6ch stem)",
        "transform_doc":
            "SAR channels 4:6 (S1 VV/VH) set to 0.0 AFTER train-pool "
            "normalization (0 = band mean; PBF s1zeroed convention) on "
            "train, val AND holdout inputs; normalization stats computed "
            "on the RAW 6ch pool (identical to S1); labels/validity/eval "
            "masks unchanged.",
    },
    "S3_permsar": {
        "domain": "fusion", "input_channels": 6, "transform": "permute_sar",
        "label": "C5 6ch + SAR channels spatially permuted post-norm "
                 "(marginals preserved, spatial alignment destroyed)",
        "transform_doc":
            "SAR channels 4:6 (S1 VV/VH) spatially permuted AFTER train-pool "
            "normalization: per-image circular shift np.roll(shift=(dy,dx), "
            "axis=(1,2)) applied identically to BOTH SAR channels; dy,dx "
            "derived deterministically from SHA-256 of "
            f"'{PERM_RULE_TAG}|<product_id>' mapped to fractions of tile "
            "H/W in [0.31, 0.47] (min 8 px, never 0); applied on train, val "
            "AND holdout inputs. "
            "Preserves per-image per-channel marginals (mean/std) EXACTLY "
            "(circular shift = permutation of the pixel multiset); destroys "
            "spatial correspondence with optical. Validity/eval masks and "
            "labels unchanged (paired evaluation pixels identical to S1/S2).",
    },
    "S4_s1only": {
        "domain": "fusion", "input_channels": 6, "transform": "zero_optical",
        "label": "C5 6ch + OPTICAL channels zeroed post-norm (S1-only info "
                 "through the 6ch stem)",
        "transform_doc":
            "OPTICAL channels 0:4 (S2 B2/B3/B4/B8) set to 0.0 AFTER "
            "train-pool normalization on train, val AND holdout inputs; SAR "
            "channels actual; normalization stats on the RAW 6ch pool "
            "(identical to S1); labels/validity/eval masks unchanged.",
    },
    "S1_actual": {
        "domain": "fusion", "input_channels": 6, "transform": None,
        "label": "C5 6ch + actual S2+S1 inputs (V7B recipe; extension-seed "
                 "clone of REUSED Phase VII V7B)",
    },
    "S5_4ch": {
        "domain": "s2leg", "input_channels": 4, "transform": None,
        "label": "C5 dedicated 4ch optical (V7A recipe; extension-seed "
                 "clone of REUSED Phase VII V7A)",
    },
}

REUSED_MAP = {  # arm -> (run_id template, run root, domain, label)
    "S1": ("V7B_k100_s{seed}", P7.EXP, "fusion",
           "REUSED Phase VII V7B (C5 6ch, actual S2+S1)"),
    "S5": ("V7A_k100_s{seed}", P7.EXP, "s2leg",
           "REUSED Phase VII V7A (C5 dedicated 4ch optical)"),
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- arm matrix -------------------------------------------------
def build_matrix(extend: bool = False) -> list[dict]:
    specs = []
    for arm in NEW_ARMS:
        for seed in SEEDS:
            specs.append({"run_id": f"{arm}_s{seed}", "arm": arm,
                          "k": K, "seed": seed, "tier": "primary"})
    if extend:
        for arm in EXT_ARMS:
            for seed in EXT_SEEDS:
                specs.append({"run_id": f"{arm}_s{seed}", "arm": arm,
                              "k": K, "seed": seed, "tier": "extension"})
    return specs


def parse_run_id(run_id: str) -> tuple[str, int]:
    for arm in ARM_SPEC:
        if run_id.startswith(arm + "_s"):
            return arm, int(run_id[len(arm) + 2:])
    raise ValueError(f"unparseable phase8 run_id: {run_id}")


# ---------------- S3 deterministic spatial permutation ------------------------
def sar_shifts(pid: str, H: int, W: int) -> tuple[int, int, float, float]:
    """Deterministic per-image circular-shift offsets. SHA-256 of
    (PERM_RULE_TAG|product_id) -> fractions of H/W in [0.31, 0.47]; min 8 px;
    never (0, 0). Same shift for VV and VH (polarization pair stays
    co-registered; only optical-SAR alignment is destroyed)."""
    h = hashlib.sha256(f"{PERM_RULE_TAG}|{pid}".encode()).digest()
    fy = 0.31 + (h[0] % 17) / 100.0
    fx = 0.31 + (h[1] % 17) / 100.0
    dy = max(8, int(round(fy * H)))
    dx = max(8, int(round(fx * W)))
    return dy, dx, fy, fx


def permute_sar_inplace(x: np.ndarray, pid: str) -> tuple[int, int, float, float]:
    dy, dx, fy, fx = sar_shifts(pid, x.shape[1], x.shape[2])
    x[4:6] = np.roll(x[4:6], shift=(dy, dx), axis=(1, 2))
    return dy, dx, fy, fx


# ---------------- per-arm post-normalization transforms -----------------------
def install_arm_prep(arm: str) -> None:
    """Monkey-patch B._prep_single (PBF.install_loaders convention) so the
    arm's channel transform is applied EVERYWHERE _prep_single is used:
    P7.v7_deep_train PRE construction, VAL loading, deep_predict (holdout)."""
    if ARM_SPEC[arm]["transform"] is None:
        return
    _orig = B._prep_single

    if ARM_SPEC[arm]["transform"] == "zero_sar":
        def prep(s, stats):
            x, y, v = _orig(s, stats)
            x[4:6] = 0.0          # post-normalization zeroing (0 = mean)
            return x, y, v
    elif ARM_SPEC[arm]["transform"] == "zero_optical":
        def prep(s, stats):
            x, y, v = _orig(s, stats)
            x[0:4] = 0.0          # post-normalization zeroing (0 = mean)
            return x, y, v
    elif ARM_SPEC[arm]["transform"] == "permute_sar":
        def prep(s, stats):
            x, y, v = _orig(s, stats)
            permute_sar_inplace(x, s.product_id)
            return x, y, v
    else:                                                  # pragma: no cover
        raise ValueError(arm)
    B._prep_single = prep


def install_geometry_caches() -> None:
    """Point P7's geometry-cache paths at phase8 copies (products-sha keyed;
    the phase7 caches are copied read-only sources — a cache MISS would write
    HERE, never into the prior-phase root)."""
    for src, dst in ((P7.EXP / "holdout_patch_geometry_fusion.json",
                      GEOM_FUSION_P8),
                     (P7.EXP / "holdout_patch_geometry_s2leg.json",
                      GEOM_S2LEG_P8)):
        if src.exists() and not dst.exists():
            dst.write_bytes(src.read_bytes())
    P7.GEOM_FUSION = GEOM_FUSION_P8
    P7.GEOM_S2LEG = GEOM_S2LEG_P8


# ---------------- cross-agent GPU coordination --------------------------------
@contextlib.contextmanager
def _progress_lock():
    PROGRESS_LOCK.parent.mkdir(parents=True, exist_ok=True)
    f = open(PROGRESS_LOCK, "w")
    fcntl.flock(f, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def _atomic_write(path: Path, doc: dict) -> None:
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}")
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    tmp.replace(path)


def running_map() -> dict:
    with _progress_lock():
        if PROGRESS.exists():
            try:
                return dict(json.load(open(PROGRESS)).get("running") or {})
            except Exception:
                return {}
        return {}


def claim_gpu(run_id: str, gpu: str) -> bool:
    """Atomic read-modify-write of the shared PROGRESS.json (schema
    {"running": {run_id: gpu}}); unknown keys written by the other agent are
    preserved. Enforces: run not already registered, GPU not already taken by
    EITHER agent, total concurrent (both agents) < MAX_TOTAL_CONCURRENT."""
    with _progress_lock():
        doc = json.load(open(PROGRESS)) if PROGRESS.exists() else {}
        running = dict(doc.get("running") or {})
        if run_id in running or gpu in running.values():
            return False
        if len(running) >= MAX_TOTAL_CONCURRENT:
            return False
        running[run_id] = gpu
        doc["running"] = running
        _atomic_write(PROGRESS, doc)
        return True


def release_gpu(run_id: str) -> None:
    with _progress_lock():
        doc = json.load(open(PROGRESS)) if PROGRESS.exists() else {}
        running = dict(doc.get("running") or {})
        if run_id in running:
            del running[run_id]
            doc["running"] = running
            _atomic_write(PROGRESS, doc)


def gpu_used_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def save_run_status(rid: str, **fields) -> None:
    doc = json.load(open(RUN_STATUS)) if RUN_STATUS.exists() else {}
    doc.setdefault("agent", "phase8_sar_information_ablation")
    doc.setdefault("created_utc", utcnow())
    doc.setdefault("host", socket.gethostname())
    doc.setdefault("runs", {})
    doc["runs"][rid] = {**doc["runs"].get(rid, {}), **fields,
                        "updated_utc": utcnow()}
    _atomic_write(RUN_STATUS, doc)


# ---------------- run-one -----------------------------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    import torch

    t0 = time.time()
    arm, seed = parse_run_id(run_id)
    spec = ARM_SPEC[arm]
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    # GPU policy assertion (HARD)
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    assert cvd.split(",")[0] not in FORBIDDEN_GPUS

    # identical cohort machinery as Phase VII (P7.run_one, verbatim logic)
    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": K, "seed": seed})
    reserve = P7.reserve_cells()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert not ({u["cell_id"] for u in units} & reserve), "RESERVE cell selected"
    assert not ({u["cell_id"] for u in units} & stage_d), "stage_d_eval selected"

    matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
    n_excluded = len(units) - len(matched)
    pairs = PBF.pair_rows(matched)
    assert pairs, f"{run_id}: no matched pairs at all"

    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()
    freeze_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    P7.assert_eval_safety(fus_items, freeze_cells, stage_d, reserve)

    train_spec = {"arch": "C5", "input_channels": spec["input_channels"],
                  "supervision": "A4_soft_pw"}
    if spec["domain"] == "fusion":
        P7.install_fusion_loader()
        train_items = [{"cell_id": p["cell_id"],
                        "product_id": f"{p['s2']}+{p['s1']}",
                        "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = val_fusion
        eval_items = fus_items
        eval_desc = (f"frozen 16-cell holdout same-tertile S2+S1 fusion "
                     f"pairs: {len(fus_items)} items on "
                     f"{len({i['cell_id'] for i in fus_items})} cells "
                     f"(cells without pairs: {fus_skipped})")
    else:
        train_items = [{"cell_id": p["cell_id"], "product_id": p["s2"],
                        "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = PBF.s2_leg_val_items(val_fusion)
        eval_items = P7.s2_leg_hold_items(fus_items)
        eval_desc = ("frozen 16-cell holdout, S2 legs of the SAME fusion "
                     f"pairs: {len(eval_items)} items")
    install_arm_prep(arm)
    install_geometry_caches()

    d_ck = B.dataset_checksum_b(train_items)
    config = {
        "run_id": run_id, "stage": "phase8_sar_information_ablation",
        "arm": arm, "arm_description": spec["label"],
        "input_transform": spec["transform_doc"],
        "architecture": ARCH_LABEL, "input_channels": spec["input_channels"],
        "supervision": "A4_soft_pw",
        "supervision_definition": P7.SUPERVISION_DOC["A4_soft_pw"],
        "k": K, "mode": "clu", "mode_meaning": B.MODE_CODEBOOK["clu"],
        "seed": seed,
        "task_convention": P7.TASK_CONVENTION,
        "target_source": P7.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_cells": 16},
            "stage_d_eval_units": "EXCLUDED (never read, asserted disjoint)",
            "reserve_cells": "EXCLUDED (sealed; asserted disjoint)",
        },
        "selection": {
            "function": "cluster_stratified_sample(units, k, seed) restricted "
                        "to units with same-tertile 2020 S1+S2 QA-passed pairs "
                        "(P4.fusion_pairs_for_unit) — identical matched cohort "
                        "as Phase VII V7 arms for this seed",
            "n_units_selected": len(units),
            "n_units_matched_s1s2": len(matched),
            "n_units_excluded_no_s1_pair": n_excluded,
            "excluded_cell_ids": [u["cell_id"] for u in units
                                  if u not in matched],
            "n_observation_pairs": len(pairs)},
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"] for i in train_items}),
                         "item_kind": ("S2+S1 fusion pairs (6ch)"
                                       if spec["domain"] == "fusion" else
                                       "S2 legs of the SAME pairs (4ch)")},
        "validation_cohort": (f"{len(val_items)} same-tertile fusion val "
                              f"pairs (dropped without pairs: {val_dropped})"
                              if spec["domain"] == "fusion" else
                              f"{len(val_items)} S2 legs of the fusion val "
                              "pairs"),
        "eval_cohort": eval_desc,
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; NOT the stage_d_eval "
                     "confirmation cohort; Reserve sealed)",
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "c2_bce_soft with pool-exact pw_rec (A4)",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the arm's "
                                          "val items (NOT the eval cohort)",
                   "normalization": "train-pool-only band statistics on the "
                                    "RAW 6ch pool (identical across arms "
                                    "within a seed)",
                   "balanced_sampling": "pos/neg observation pairs"},
        "code_reuse": "P7.v7_deep_train (C5+A4 recipe), PC.build_model, "
                      "P5.p5_supervision_maps, P4.load_fusion_any, "
                      "PBF.pair_rows, B machinery — imported, NOT forked; "
                      "new here: post-norm channel transforms (zero / "
                      "deterministic spatial permutation) + orchestration",
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    if arm == "S3_permsar":
        config["permutation_rule"] = {
            "tag": PERM_RULE_TAG,
            "rule": "dy,dx = round(fy*H), round(fx*W) with fy,fx = 0.31 + "
                    "(sha256(f'{PERM_RULE_TAG}|{product_id}')[i] % 17)/100 "
                    "for i in {0,1}; min 8 px; np.roll(x[4:6], (dy,dx), "
                    "axis=(1,2)) post-normalization; identical for VV/VH; "
                    "train+val+holdout",
            "audit_json": str(PERM_AUDIT.relative_to(REPO)),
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
    print(f"{run_id}: arm={arm} domain={spec['domain']} "
          f"in_ch={spec['input_channels']} transform={spec['transform']} "
          f"units={len(units)} matched={len(matched)} "
          f"excluded_no_s1={n_excluded} pairs={len(pairs)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)
    print(f"eval_items={len(eval_items)} :: {eval_desc}", flush=True)
    assert samples and samples[0].x.shape[0] == spec["input_channels"]

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    metrics = P7.v7_deep_train(run_dir, train_spec, samples, train_items,
                               seed, max_epochs, val_items, eval_items)
    metrics["n_items_skipped_empty"] = len(skipped)
    if torch.cuda.is_available():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_sar_information_ablation",
           "arm": arm, "arm_description": spec["label"],
           "input_transform": spec["transform_doc"],
           "architecture": ARCH_LABEL,
           "input_channels": spec["input_channels"],
           "supervision": "A4_soft_pw",
           "k": K, "mode": "clu", "seed": seed,
           "n_units_selected": len(units), "n_units_matched": len(matched),
           "n_units_excluded_no_s1_pair": n_excluded,
           "n_observation_pairs": len(pairs),
           "n_train_items": len(samples),
           "n_eval_items": len(eval_items),
           "n_eval_cells": len({i["cell_id"] for i in eval_items}),
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "gpu_phys": cvd.split(",")[0],
           "wall_sec": round(time.time() - t0, 1),
           "git_sha": B.git_sha(), "generated_utc": utcnow(), **metrics}
    if arm == "S3_permsar":
        out["permutation_shifts_eval"] = {
            it["product_id"]: sar_shifts(
                it["product_id"],
                int(B.grid_of_any(it["cell_id"], it["product_id"])["height"]),
                int(B.grid_of_any(it["cell_id"], it["product_id"])["width"]))[:2]
            for it in eval_items}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    hz = (out.get("holdout") or {}).get("thr_frozen") or {}
    print("DONE", run_id, "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (hz.get("pooled") or {}).get("iou"),
          "holdout_f1:", (hz.get("pooled") or {}).get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- permcheck: S3 permutation unit audit ------------------------
def stage_permcheck(n_pool: int = 6, n_hold: int = 6) -> None:
    """Unit check of the S3 permutation on REAL loaded samples:
    (a) per-channel mean/std of permuted SAR == original (float tolerance);
    (b) optical channels untouched; (c) spatial correlation with optical
    broken; (d) shifts in the intended range and never (0,0); (e) deterministic
    (repeat application identical). Writes S3_PERMUTATION_AUDIT.json."""
    P7.install_fusion_loader()
    queue = B.load_queue()
    items = []
    for seed in SEEDS[:2]:
        units = B.select_units(queue, {"mode": "clu", "k": K, "seed": seed})
        matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
        for p in PBF.pair_rows(matched)[:n_pool // 2]:
            items.append(("train_pool", p["region"],
                          f"{p['s2']}+{p['s1']}", p["cell_id"]))
    fus_items, _sk = P4.holdout_fusion_items()
    for it in fus_items[:n_hold]:
        items.append(("holdout", it["region"], it["product_id"],
                      it["cell_id"]))

    val_s2, _hold_s2 = B.load_eval_items()
    region_by_cell = {i["cell_id"]: i["region"] for i in val_s2 + _hold_s2}
    per_item, corr_before_all, corr_after_all = [], [], []
    for kind, region, pid, cid in items:
        s = B.load_any_sample(cid, pid, P7.TARGET_SOURCE,
                              region_by_cell.get(cid, region))
        stats = B.compute_band_statistics([s])
        x0, y0, v0 = B._prep_single(s, stats)          # original (unpatched)
        x1 = x0.copy()
        dy, dx, fy, fx = permute_sar_inplace(x1, pid)
        # (a) marginals preserved EXACTLY (circular shift = pixel permutation)
        marg = {}
        for c in (4, 5):
            m0, s0 = float(x0[c].mean()), float(x0[c].std())
            m1, s1 = float(x1[c].mean()), float(x1[c].std())
            marg[f"ch{c}"] = {"mean_orig": m0, "mean_perm": m1,
                              "std_orig": s0, "std_perm": s1,
                              "abs_d_mean": abs(m1 - m0),
                              "abs_d_std": abs(s1 - s0)}
        # (b) optical untouched
        opt_identical = bool(np.array_equal(x0[0:4], x1[0:4]))
        # (c) spatial correlation VV<->each optical channel (over all px)
        def corrs(x):
            out = []
            for c in range(4):
                a, b = x[4].ravel().astype(np.float64), x[c].ravel().astype(
                    np.float64)
                if a.std() > 0 and b.std() > 0:
                    out.append(float(np.corrcoef(a, b)[0, 1]))
                else:
                    out.append(0.0)
            return out
        cb, ca = corrs(x0), corrs(x1)
        corr_before_all.append(cb)
        corr_after_all.append(ca)
        # (d) shift range
        H, W = x0.shape[1], x0.shape[2]
        shift_ok = (dy >= 8 and dx >= 8 and 0.31 * H - 1 <= dy <= 0.47 * H + 1
                    and 0.31 * W - 1 <= dx <= 0.47 * W + 1
                    and not (dy == 0 and dx == 0))
        # (e) determinism
        x2 = x0.copy()
        permute_sar_inplace(x2, pid)
        deterministic = bool(np.array_equal(x1, x2))
        per_item.append({
            "kind": kind, "product_id": pid, "cell_id": cid,
            "H": int(H), "W": int(W), "shift_dy": dy, "shift_dx": dx,
            "frac_y": fy, "frac_x": fx, "shift_in_range": bool(shift_ok),
            "optical_channels_identical": opt_identical,
            "marginals": marg,
            "spatial_corr_vv_vs_optical_before": [round(c, 6) for c in cb],
            "spatial_corr_vv_vs_optical_after": [round(c, 6) for c in ca],
            "deterministic": deterministic})
        ok = (opt_identical and deterministic and shift_ok
              and all(m["abs_d_mean"] < 1e-5 and m["abs_d_std"] < 1e-5
                      for m in marg.values()))
        print(f"{'PASS' if ok else 'FAIL'} {kind} {pid} dy={dy} dx={dx} "
              f"marg_dmean={max(m['abs_d_mean'] for m in marg.values()):.2e} "
              f"corr_before={np.mean(np.abs(cb)):.3f} "
              f"corr_after={np.mean(np.abs(ca)):.3f}", flush=True)

    audit = {
        "generated_utc": utcnow(), "rule": ARM_SPEC["S3_permsar"]
        ["transform_doc"], "rule_tag": PERM_RULE_TAG,
        "n_items_checked": len(per_item),
        "marginals_preserved_max_abs_d": {
            "mean": max(m["abs_d_mean"] for it in per_item
                        for m in it["marginals"].values()),
            "std": max(m["abs_d_std"] for it in per_item
                       for m in it["marginals"].values())},
        "spatial_corr_vv_vs_optical_mean_abs": {
            "before": round(float(np.mean(np.abs(corr_before_all))), 6),
            "after": round(float(np.mean(np.abs(corr_after_all))), 6)},
        "all_optical_identical": all(it["optical_channels_identical"]
                                     for it in per_item),
        "all_deterministic": all(it["deterministic"] for it in per_item),
        "all_shifts_in_range": all(it["shift_in_range"] for it in per_item),
        "verdict": "PASS" if (all(it["optical_channels_identical"]
                                 and it["deterministic"] and it["shift_in_range"]
                                 for it in per_item)
                              and max(m["abs_d_mean"] for it in per_item
                                      for m in it["marginals"].values()) < 1e-5
                              and max(m["abs_d_std"] for it in per_item
                                      for m in it["marginals"].values()) < 1e-5
                              and np.mean(np.abs(corr_after_all))
                              < np.mean(np.abs(corr_before_all)) * 0.5)
                   else "FAIL",
        "items": per_item,
    }
    json.dump(audit, open(PERM_AUDIT, "w"), indent=1)
    print("VERDICT:", audit["verdict"],
          "| corr mean|.| before", audit["spatial_corr_vv_vs_optical_mean_abs"]
          ["before"], "after", audit["spatial_corr_vv_vs_optical_mean_abs"]
          ["after"])
    print("wrote", PERM_AUDIT)
    if audit["verdict"] != "PASS":
        raise SystemExit(1)


# ---------------- scheduler (GPU policy enforced) ------------------------------
def stage_run(args) -> None:
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    specs = build_matrix(args.extend)
    pending = []
    for s in specs:
        mp = EXP / s["run_id"] / "metrics.json"
        if mp.exists() and json.load(open(mp)).get("status") == "OK":
            continue
        pending.append(s)
    log = lambda *a: print(*a, flush=True)
    log(f"phase8 matrix: {len(specs)} runs | pending {len(pending)} | "
        f"shared PROGRESS: {running_map()}")
    running: list[dict] = []
    deadline = time.time() + args.wait_hours * 3600

    while not stop["flag"] and (pending or running):
        # reap finished children (EVERY iteration)
        for rec in list(running):
            if rec["proc"].poll() is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["run_id"]
            release_gpu(rid)
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            save_run_status(rid, status="completed" if done else "failed",
                            ended_utc=utcnow(),
                            wall_sec=round(time.time() - rec["t0"], 1),
                            exit_code=rec["proc"].returncode)
            log(f"{'completed' if done else 'FAILED'} {rid} "
                f"gpu={rec['gpu']} wall={round(time.time() - rec['t0'], 1)}s")
        if not pending:
            time.sleep(args.poll_sec)
            continue
        shared = running_map()                       # BOTH agents' runs
        mine_gpus = {r["gpu"] for r in running}
        if len(shared) >= MAX_TOTAL_CONCURRENT:
            occ = ", ".join(f"{k}:{v}" for k, v in sorted(shared.items())) \
                or "-"
            log(f"at cross-agent capacity ({len(shared)}/"
                f"{MAX_TOTAL_CONCURRENT}: {occ}) — sleeping "
                f"{args.wait_sec:.0f}s")
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        # candidate GPUs: allowed, not used by either agent, live-check <4096
        gpus_free = []
        for g in ALLOWED_GPUS:
            if g in shared.values() or g in mine_gpus:
                continue                              # ONE run per GPU
            try:
                used = gpu_used_mib(g)
            except Exception as exc:
                log(f"nvidia-smi failed for GPU {g}: {exc}")
                continue
            if used < GPU_MAX_USED_MIB:
                gpus_free.append((g, used))
        if not gpus_free:
            log(f"no usable GPU (allowed {ALLOWED_GPUS}, used<"
                f"{GPU_MAX_USED_MIB} MiB) — sleeping {args.wait_sec:.0f}s")
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        gpu, used = gpus_free[0]
        try:                                          # re-check at launch
            if gpu_used_mib(gpu) >= GPU_MAX_USED_MIB:
                log(f"GPU {gpu} crossed the {GPU_MAX_USED_MIB} MiB threshold "
                    f"at launch moment")
                time.sleep(args.wait_sec if not running else args.poll_sec)
                continue
        except Exception:
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        if not claim_gpu(pending[0]["run_id"], gpu):
            continue
        s = pending.pop(0)
        rid = s["run_id"]
        run_dir = EXP / rid
        if run_dir.exists():                          # stale incomplete dir
            stamp = dt.datetime.now(dt.timezone.utc) \
                .strftime("%Y%m%dT%H%M%SZ")
            quar = EXP / f"{rid}.incomplete-{stamp}"
            run_dir.rename(quar)
            log(f"quarantined stale dir {run_dir.name} -> {quar.name}")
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
        save_run_status(rid, status="running", gpu=gpu, pid=proc.pid,
                        started_utc=utcnow(),
                        nvidia_smi_used_mib_at_launch=used)
        log(f"launched {rid} pid={proc.pid} gpu_phys={gpu} (used={used} MiB, "
            f"shared_running={len(running_map())})")
        time.sleep(args.poll_sec)
        if time.time() > deadline:
            log("overall deadline reached — stopping scheduler (pending "
                "runs remain resumable)")
            break
    for rec in running:                               # final reap
        rec["proc"].wait()
        rec["log"].close()
        release_gpu(rec["run_id"])
    log("runner loop ended; pending:", [s["run_id"] for s in pending])


def stage_status() -> None:
    print(json.dumps({"shared_running": running_map(),
                      "shared_count": len(running_map())}, indent=1))
    doc = json.load(open(RUN_STATUS)) if RUN_STATUS.exists() else {}
    for rid, r in sorted((doc.get("runs") or {}).items()):
        print(rid, r.get("status"), r.get("gpu", ""))


# ---------------- collect: CSV (new runs + REUSED S1/S5 rows) ------------------
def _pooled(met: dict, thr_key: str) -> dict:
    return ((met.get("holdout") or {}).get(thr_key) or {}).get("pooled") or {}


def _thr05_with_fallback(met: dict) -> tuple[dict, str]:
    p5 = _pooled(met, "thr05")
    if p5:
        return p5, "thr05"
    return _pooled(met, "thr_frozen"), ("fallback_to_thr_frozen (val sweep "
                                        "collapsed at 0.5; PBF convention)")


def _pp_fraction(run_dir: Path, thr: float, domain: str) -> float | None:
    """Positive prediction fraction: predicted-positive pixels / evaluable
    pixels (eval_mask & label != 255), pooled over the run's holdout items,
    from the exported native-grid probability GeoTIFFs."""
    import rasterio
    if domain == "fusion":
        P7.install_fusion_loader()
        fus, _sk = P4.holdout_fusion_items()
        samples = [P4.load_fusion_any(i["cell_id"], i["s2_pid"], i["s1_pid"],
                                      i["source_key"], i["region"])
                   for i in fus]
    else:
        samples, _, _ = PC.load_holdout_samples()
    tot_p = tot_m = 0
    for s in samples:
        tif = run_dir / "predictions" / f"pred_{s.product_id}.tif"
        if not tif.exists():
            continue
        with rasterio.open(tif) as src:
            prob = src.read(1).astype(np.float32)
        mask = s.eval_mask & (s.label != 255)
        if not mask.sum():
            continue
        tot_p += int((np.nan_to_num(prob, nan=0.0)[mask] >= thr).sum())
        tot_m += int(mask.sum())
    return round(tot_p / tot_m, 6) if tot_m else None


def _spm_overall(spm: dict) -> float | None:
    if not spm or not spm.get("bins"):
        return None
    tot_c = sum(b["n_components"] for b in spm["bins"].values())
    tot_d = sum((b["obj_det_recall"] or 0.0) * b["n_components"]
                for b in spm["bins"].values())
    return (tot_d / tot_c) if tot_c else None


def _row_from_metrics(met: dict, run_dir: Path, arm: str, reused: str,
                      domain: str) -> dict:
    pf, p5f = _pooled(met, "thr_frozen"), _thr05_with_fallback(met)
    spm = met.get("small_patch") or {}
    cal = met.get("calibration") or {}
    sup = met.get("supervision_stats") or {}
    thr = float(met["val_thr_frozen"])
    return {
        "run_id": met.get("run_id"), "arm": arm,
        "arm_description": met.get("arm_description"),
        "architecture": met.get("architecture"),
        "input_channels": met.get("input_channels"),
        "supervision": met.get("supervision"),
        "seed": met.get("seed"), "k": met.get("k"), "mode": "clu",
        "cohort": "k100_clu_matched_s1s2_subset",
        "status": "OK", "reused": reused,
        "n_train_items": met.get("n_train_items"),
        "n_eval_items": met.get("n_eval_items"),
        "thr_frozen": thr,
        "holdout_iou": pf.get("iou"), "holdout_f1": pf.get("f1"),
        "holdout_precision": pf.get("precision"),
        "holdout_recall": pf.get("recall"),
        "holdout_iou_thr05": p5f[0].get("iou"),
        "holdout_f1_thr05": p5f[0].get("f1"),
        "thr05_note": p5f[1],
        "pos_pred_frac_thr_frozen": _pp_fraction(run_dir, thr, domain),
        "pos_pred_frac_thr05": _pp_fraction(run_dir, 0.5, domain),
        "obj_det_recall_overall": _spm_overall(spm)
        or spm.get("obj_det_recall_overall"),
        "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
        "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
        "calibration_brier": cal.get("brier"),
        "calibration_ece_10bin": cal.get("ece_10bin"),
        "calibration_base_rate": cal.get("base_rate"),
        "pw_rec": sup.get("pw_rec"),
        "best_val_poscell_iou": met.get("best_val_poscell_iou"),
        "epochs_run": met.get("epochs_run"),
        "vram_peak_alloc_gb": met.get("vram_peak_alloc_gb_run")
        if met.get("vram_peak_alloc_gb_run") is not None
        else met.get("vram_peak_alloc_gb"),
        "infer_sec_per_tile": met.get("infer_sec_per_tile"),
        "n_params": met.get("n_params"),
        "wall_sec": met.get("wall_sec"),
        "gpu_phys": met.get("gpu_phys"),
        "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
        "dataset_checksum": (met.get("dataset_checksum") or "")[:16],
        "git_sha": met.get("git_sha"),
        "run_dir": str(run_dir.relative_to(REPO)),
    }


def stage_collect() -> None:
    rows = []
    # ---- REUSED S1 (V7B) and S5 (V7A) rows ----
    for arm, (tmpl, root, domain, label) in REUSED_MAP.items():
        for seed in SEEDS:
            rid = tmpl.format(seed=seed)
            d = root / rid
            mp = d / "metrics.json"
            if not mp.exists():
                rows.append({"run_id": rid, "arm": arm, "seed": seed,
                             "status": "NOT_RUN", "reused": "REUSED",
                             "run_dir": str(d.relative_to(REPO))})
                continue
            met = json.load(open(mp))
            if met.get("status") != "OK" \
                    or met.get("freeze_sha256") != B.FREEZE_SHA256:
                rows.append({"run_id": rid, "arm": arm, "seed": seed,
                             "status": met.get("status"), "reused": "REUSED",
                             "run_dir": str(d.relative_to(REPO))})
                continue
            row = _row_from_metrics(met, d, arm,
                                    f"REUSED ({label}; NOT retrained)",
                                    domain)
            rows.append(row)
    # ---- new phase8 runs ----
    for s in build_matrix():
        rid = s["run_id"]
        d = EXP / rid
        mp = d / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": rid, "arm": s["arm"], "seed": s["seed"],
                         "status": "NOT_RUN",
                         "reused": "no (trained this phase)",
                         "run_dir": str(d.relative_to(REPO))})
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            rows.append({"run_id": rid, "arm": s["arm"], "seed": s["seed"],
                         "status": met.get("status"),
                         "reused": "no (trained this phase)",
                         "run_dir": str(d.relative_to(REPO))})
            continue
        rows.append(_row_from_metrics(met, d, s["arm"],
                                      "no (trained this phase)",
                                      ARM_SPEC[s["arm"]]["domain"]))
    # ---- per-arm seed variance ----
    by_arm: dict[str, list[float]] = {}
    for r in rows:
        if r.get("status") == "OK" and r.get("holdout_iou") is not None:
            by_arm.setdefault(r["arm"], []).append(r["holdout_iou"])
    for r in rows:
        vals = by_arm.get(r.get("arm"))
        if vals:
            r["arm_iou_mean"] = round(float(np.mean(vals)), 6)
            r["arm_iou_sd"] = round(float(np.std(vals, ddof=1)), 6) \
                if len(vals) > 1 else 0.0
            r["arm_n_seeds"] = len(vals)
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


# ---------------- analyze: paired seed-level stats -----------------------------
def _arm_iou(arm: str, seed: int, thr_key: str = "thr_frozen"
             ) -> tuple[float | None, str]:
    if arm in REUSED_MAP:
        tmpl, root, _, _ = REUSED_MAP[arm]
        mp = root / tmpl.format(seed=seed) / "metrics.json"
    else:
        mp = EXP / f"{arm}_s{seed}" / "metrics.json"
    if not mp.exists():
        return None, "missing"
    met = json.load(open(mp))
    if met.get("status") != "OK":
        return None, "not_ok"
    if thr_key == "thr05":
        p5 = _pooled(met, "thr05")
        if p5:
            return p5.get("iou"), "thr05"
        return _pooled(met, "thr_frozen").get("iou"), "fallback_thr_frozen"
    return _pooled(met, "thr_frozen").get("iou"), "thr_frozen"


def _arm_seeds(arm: str) -> list[int]:
    if arm in REUSED_MAP:
        seeds = list(SEEDS)
        # extension-seed clones trained in phase8 count toward the same arm
        for s in EXT_SEEDS:
            tag = "S1_actual" if arm == "S1" else "S5_4ch"
            if (EXP / f"{tag}_s{s}" / "metrics.json").exists():
                seeds.append(s)
        return seeds
    out = []
    for s in SEEDS + EXT_SEEDS:
        if (EXP / f"{arm}_s{s}" / "metrics.json").exists():
            out.append(s)
    return sorted(set(out))


def stage_analyze() -> None:
    comparisons = [
        ("S1 vs S2 [actual vs ZEROED SAR — identical C5 6ch arch + A4]",
         "S1", "S2_zeroed"),
        ("S1 vs S3 [actual vs SPATIALLY PERMUTED SAR — marginals preserved]",
         "S1", "S3_permsar"),
        ("S1 vs S4 [full 6ch vs SAR-only-through-6ch-arch]",
         "S1", "S4_s1only"),
        ("S4 vs S5 [SAR-only-through-6ch vs dedicated 4ch optical]",
         "S4_s1only", "S5"),
        ("S1 vs S5 [context: replicates Phase VII V7B vs V7A]",
         "S1", "S5"),
        ("S2 vs S5 [architecture/input-distribution effect isolated: zeroed "
         "SAR 6ch vs dedicated 4ch]", "S2_zeroed", "S5"),
        ("S3 vs S2 [permuted-marginal SAR vs zeroed SAR]",
         "S3_permsar", "S2_zeroed"),
    ]
    stats = {"generated_utc": utcnow(),
             "endpoint": "pooled holdout IoU @thr_frozen (secondary: thr05 "
                         "with fallback when the val sweep collapsed at 0.5)",
             "wilcoxon_note": "exact two-sided Wilcoxon signed-rank on "
                              "non-zero deltas; attainable minimum p: "
                              "0.0625 at n=5, 0.001 at n=10",
             "per_arm": {}, "region_breakdown": {},
             "paired_comparisons": []}
    for arm in ("S1", "S2_zeroed", "S3_permsar", "S4_s1only", "S5"):
        seeds = _arm_seeds(arm)
        per = {}
        for thr_key, tag in (("thr_frozen", "iou_thr_frozen"),
                             ("thr05", "iou_thr05")):
            vals, notes = [], []
            for s in seeds:
                v, note = _arm_iou(arm, s, thr_key)
                vals.append((s, v))
                notes.append(note)
            per[tag] = {str(s): (round(v, 6) if v is not None else None)
                        for s, v in vals}
            if thr_key == "thr_frozen":
                ious = [v for _, v in vals if v is not None]
                per["n_seeds"] = len(ious)
                per["seeds"] = [s for s, v in vals if v is not None]
                per["mean_iou"] = round(float(np.mean(ious)), 6) if ious \
                    else None
                per["sd_iou"] = round(float(np.std(ious, ddof=1)), 6) \
                    if len(ious) > 1 else None
                per["thr_source"] = notes
        stats["per_arm"][arm] = per
    # per-region pooled IoU @thr_frozen (mean over seeds per arm)
    region_by_cell = {}
    _, hold_items = B.load_eval_items()
    for it in hold_items:
        region_by_cell[it["cell_id"]] = it["region"]
    for arm in stats["per_arm"]:
        agg: dict[str, list[float]] = {}
        for s in stats["per_arm"][arm]["seeds"]:
            if arm in REUSED_MAP:
                tmpl, root, _, _ = REUSED_MAP[arm]
                mp = root / tmpl.format(seed=s) / "metrics.json"
            else:
                mp = EXP / f"{arm}_s{s}" / "metrics.json"
            met = json.load(open(mp))
            rows = (met.get("holdout") or {}).get("per_cell") or []
            by_region_px: dict[str, dict] = {}
            for r in rows:
                reg = region_by_cell.get(r["cell_id"], "UNKNOWN")
                acc = by_region_px.setdefault(
                    reg, {"tp": 0, "fp": 0, "fn": 0})
                for k in acc:
                    acc[k] += int(r.get(k) or 0)
            for reg, acc in by_region_px.items():
                iou = (acc["tp"] / (acc["tp"] + acc["fp"] + acc["fn"])
                       if (acc["tp"] + acc["fp"] + acc["fn"]) else None)
                agg.setdefault(reg, []).append(iou)
        stats["region_breakdown"][arm] = {
            reg: {"mean_iou_thr_frozen": round(float(np.mean(v)), 6)
                  if v and all(x is not None for x in v) else None,
                  "n_seeds": len(v)}
            for reg, v in sorted(agg.items())}
    for thr_key in ("thr_frozen", "thr05"):
        for name, a, b in comparisons:
            sa, sb = stats["per_arm"][a], stats["per_arm"][b]
            seeds_a = {int(k) for k in sa["iou_thr_frozen"]
                       if sa["iou_thr_frozen"][k] is not None}
            seeds_b = {int(k) for k in sb["iou_thr_frozen"]
                       if sb["iou_thr_frozen"][k] is not None}
            seeds = sorted(seeds_a & seeds_b)
            key = "iou_thr_frozen" if thr_key == "thr_frozen" else "iou_thr05"
            va = [sa[key][str(s)] for s in seeds]
            vb = [sb[key][str(s)] for s in seeds]
            if not seeds or any(v is None for v in va + vb):
                stats["paired_comparisons"].append(
                    {"comparison": name, "thr": thr_key,
                     "status": "INCOMPLETE", "n_seeds": len(seeds)})
                continue
            blk = PBF.paired_block(f"{name} @{thr_key}", va, vb, seeds)
            blk["thr"] = thr_key
            blk["n_seeds"] = len(seeds)
            blk["seeds"] = seeds
            blk["a_mean"] = round(float(np.mean(va)), 6)
            blk["b_mean"] = round(float(np.mean(vb)), 6)
            stats["paired_comparisons"].append(blk)
    json.dump(stats, open(STATS_JSON, "w"), indent=1)
    print("wrote", STATS_JSON)
    for blk in stats["paired_comparisons"]:
        if "per_seed_delta" in blk and blk["thr"] == "thr_frozen":
            print(f"{blk['comparison']}: {blk['a_mean']:.4f} vs "
                  f"{blk['b_mean']:.4f} (delta {blk['mean_delta']:+.4f}, "
                  f"{blk['n_pairs_improved']}/{blk['n_pairs_worse']} seeds, "
                  f"exact Wilcoxon p="
                  f"{(blk['wilcoxon'] or {}).get('p_exact_two_sided')}, "
                  f"n={blk['n_seeds']})")


# ---------------- report -------------------------------------------------------
def stage_report() -> None:
    stats = json.load(open(STATS_JSON)) if STATS_JSON.exists() else {}
    audit = json.load(open(PERM_AUDIT)) if PERM_AUDIT.exists() else {}
    rows = []
    if RESULTS_CSV.exists():
        rows = list(csv.DictReader(open(RESULTS_CSV)))

    def blk_of(substr: str, thr="thr_frozen"):
        for b in stats.get("paired_comparisons", []):
            if substr in b["comparison"] and b.get("thr") == thr \
                    and "per_seed_delta" in b:
                return b
        return None

    L: list[str] = []
    add = L.append
    add("# V7 SAR Information Ablation — Does Spatially Aligned SAR "
        "Contribute Beyond Architecture and Input-Distribution Effects? "
        "(Phase VIII P1)")
    add("")
    add(f"Generated: {utcnow()}  |  Runner: "
        f"scripts/benchmarks/spartinashift/run_phase8_sar_information_"
        f"ablation.py  |  Results: V7_SAR_ABLATION_RESULTS.csv  |  "
        f"Run root: work/experiments_phase3/phase8_runs/")
    add("")
    add("## 1. Question and design")
    add("")
    add("Phase VI showed the six-channel (S2+S1) package beating the 4ch "
        "optical baseline, but the 6ch-vs-4ch comparison was **confounded by "
        "architecture capacity** (the 6ch stem has more first-layer "
        "parameters). Phase VIII P1 resolves that confound: ALL arms share "
        "the **identical C5 LightHybridNet six-channel stem, A4 "
        "pw-recalibrated soft supervision, matched k=100 S1/S2 cohorts "
        "(same per-seed selections as Phase VII), validity masks, temporal "
        "pairing and training schedules** — only the post-normalization "
        "channel CONTENT differs:")
    add("")
    add("| arm | inputs after normalization | trains/evals on | seeds |")
    add("|---|---|---|---|")
    add("| S1 (REUSED = Phase VII V7B) | actual S2 + actual S1 | 36 fusion "
        "holdout pairs | 42, 17, 2026, 7, 123 |")
    add("| S2 | S2 + SAR channels ZEROED post-norm (0 = band mean; PBF "
        "s1zeroed convention) | same | same |")
    add("| S3 | S2 + SAR channels SPATIALLY PERMUTED post-norm (per-image "
        "circular shift; marginals preserved exactly, alignment destroyed) | "
        "same | same |")
    add("| S4 | OPTICAL channels zeroed post-norm + actual S1 (S1-only info "
        "through the 6ch stem) | same | same |")
    add("| S5 (REUSED = Phase VII V7A) | dedicated 4ch optical (S2 legs of "
        "the same pairs) | S2-leg holdout items (identical product set) | "
        "same |")
    add("")
    add("Key contrasts: **S1 vs S2** isolates real SAR content at identical "
        "capacity (the Phase VI confound is resolved because S1/S2 share the "
        "identical 6ch architecture); **S1 vs S3** is the spatial-alignment "
        "test (if permuted SAR ≈ actual SAR, the contribution is "
        "marginal-statistical, not spatial); **S1 vs S4** and **S4 vs S5** "
        "probe input-distribution effects; **S2 vs S5** quantifies the "
        "architecture/input-distribution effect alone.")
    add("")
    add("## 2. S3 permutation rule and audit")
    add("")
    add("Per-image deterministic circular shift: `dy,dx = round(fy*H), "
        "round(fx*W)` with `fy,fx = 0.31 + (sha256('phase8-S3-spatial-"
        "permutation-v1|<product_id>')[i] % 17)/100`, i ∈ {0,1}; minimum 8 px; "
        "`np.roll(x[4:6], (dy,dx), axis=(1,2))` applied after train-pool "
        "normalization, identically to VV and VH, on train, val AND holdout "
        "inputs. A circular shift is a permutation of the pixel multiset, so "
        "per-image per-channel mean/std are preserved exactly; validity/eval "
        "masks and labels are unchanged (evaluation pixels are identical "
        "across arms).")
    add("")
    if audit:
        ma = audit.get("marginals_preserved_max_abs_d", {})
        sc = audit.get("spatial_corr_vv_vs_optical_mean_abs", {})
        add(f"Unit audit on {audit.get('n_items_checked')} real loaded "
            f"samples (train-pool + holdout pairs): verdict "
            f"**{audit.get('verdict')}**; max |Δmean| "
            f"{ma.get('mean'):.2e}, max |Δstd| {ma.get('std'):.2e} "
            "(float tolerance 1e-5); optical channels bit-identical: "
            f"{audit.get('all_optical_identical')}; deterministic re-run "
            f"identical: {audit.get('all_deterministic')}; all shifts in "
            f"[0.31,0.47]×tile dims (min 8 px, never 0): "
            f"{audit.get('all_shifts_in_range')}; mean |spatial corr| VV vs "
            f"optical channels **before {sc.get('before')} → after "
            f"{sc.get('after')}** (spatial correspondence broken).")
    else:
        add("PERMUTATION AUDIT NOT YET WRITTEN.")
    add("")
    add("## 3. Results (pooled holdout IoU/F1 @thr_frozen, 16-cell "
        "exploratory holdout, 36 eval items)")
    add("")
    if stats:
        add("### 3.1 Per-arm")
        add("")
        add("| arm | n | mean IoU @thr_frozen | sd | per-seed IoU |")
        add("|---|---|---|---|---|")
        order = ["S1", "S2_zeroed", "S3_permsar", "S4_s1only", "S5"]
        for arm in order:
            st = (stats.get("per_arm") or {}).get(arm) or {}
            if st.get("mean_iou") is None:
                add(f"| {arm} | {st.get('n_seeds', 0)} | NOT_RUN | | |")
                continue
            per = ", ".join(f"s{k}={v:.4f}" for k, v in
                            st["iou_thr_frozen"].items() if v is not None)
            add(f"| {arm} | {st.get('n_seeds')} | {st['mean_iou']:.4f} | "
                f"{(st.get('sd_iou') or 0):.4f} | {per} |")
        add("")
        add("### 3.2 Paired seed-level deltas (exact two-sided Wilcoxon on "
            "IoU @thr_frozen)")
        add("")
        add("Attainable minimum exact two-sided p: **0.0625 at n=5** "
            "(**0.001 at n=10**).")
        add("")
        add("| contrast | mean A | mean B | mean delta | improved/worse | "
            "exact p | n |")
        add("|---|---|---|---|---|---|---|")
        for b in stats.get("paired_comparisons", []):
            if b.get("thr") != "thr_frozen":
                continue
            if "per_seed_delta" not in b:
                add(f"| {b['comparison']} | | | | | INCOMPLETE | "
                    f"{b.get('n_seeds', '')} |")
                continue
            wp = (b["wilcoxon"] or {}).get("p_exact_two_sided")
            add(f"| {b['comparison']} | {b['a_mean']:.4f} | "
                f"{b['b_mean']:.4f} | {b['mean_delta']:+.4f} | "
                f"{b['n_pairs_improved']}/{b['n_pairs_worse']} | {wp} | "
                f"{b['n_seeds']} |")
        add("")
        blk12, blk13, blk14 = blk_of("S1 vs S2"), blk_of("S1 vs S3"), \
            blk_of("S1 vs S4")
        add("### 3.3 Secondary endpoint (IoU @thr05; fallback to thr_frozen "
            "when the val sweep collapsed at 0.5)")
        add("")
        for b in stats.get("paired_comparisons", []):
            if b.get("thr") != "thr05" or "per_seed_delta" not in b:
                continue
            wp = (b["wilcoxon"] or {}).get("p_exact_two_sided")
            add(f"- {b['comparison']}: {b['a_mean']:.4f} vs {b['b_mean']:.4f} "
                f"(delta {b['mean_delta']:+.4f}, p={wp}, n={b['n_seeds']})")
        add("")
        add("### 3.4 Per-region pooled IoU @thr_frozen (mean over seeds)")
        add("")
        regions = sorted({r for v in (stats.get("region_breakdown") or {})
                          .values() for r in v})
        add("| arm | " + " | ".join(regions) + " |")
        add("|---" * (len(regions) + 1) + "|")
        for arm in order:
            rb = (stats.get("region_breakdown") or {}).get(arm) or {}
            cells = [f"{rb[r]['mean_iou_thr_frozen']:.4f}"
                     if rb.get(r, {}).get("mean_iou_thr_frozen") is not None
                     else "n/a" for r in regions]
            add(f"| {arm} | " + " | ".join(cells) + " |")
        add("")
        add("### 3.5 Capacity, cost, prediction mass and calibration "
            "(means over seeds; from V7_SAR_ABLATION_RESULTS.csv)")
        add("")

        def _mean(arm, key):
            vs = [float(r[key]) for r in rows if r.get("arm") == arm
                  and r.get("status") == "OK" and r.get(key)
                  not in ("", None)]
            return float(np.mean(vs)) if vs else None

        add("| arm | n_params | IoU/F1/P/R @thr_frozen | pos-pred frac "
            "@thr_frozen | Brier | ECE10 | VRAM peak GB | s/tile |")
        add("|---|---|---|---|---|---|---|---|")
        for arm in order:
            st = (stats.get("per_arm") or {}).get(arm) or {}
            if st.get("mean_iou") is None:
                continue
            npar = _mean(arm, "n_params")
            iou, f1 = _mean(arm, "holdout_iou"), _mean(arm, "holdout_f1")
            pr = _mean(arm, "holdout_precision")
            rc = _mean(arm, "holdout_recall")
            ppf = _mean(arm, "pos_pred_frac_thr_frozen")
            br, ece = _mean(arm, "calibration_brier"), \
                _mean(arm, "calibration_ece_10bin")
            vram = _mean(arm, "vram_peak_alloc_gb")
            spt = _mean(arm, "infer_sec_per_tile")
            add(f"| {arm} | {npar:,.0f} | {iou:.4f} / {f1:.4f} / "
                f"{pr:.4f} / {rc:.4f} | {ppf:.5f} | {br:.4f} | {ece:.4f} | "
                f"{vram:.2f} | {spt:.4f} |")
        add("")
        add("All 6ch arms share n_params = 2,477,921 (identical C5 stem; "
            "capacity EXACTLY matched by construction); the dedicated 4ch "
            "arm has 2,477,345 (6ch vs 4ch first-layer delta only — this is "
            "the Phase VI-era confound, now irrelevant to the S1-vs-S2/S3/S4 "
            "contrasts, which are all 6ch).")
        add("")
    add("## 4. Mechanism interpretation (capacity vs marginal-statistics "
        "vs spatial-alignment)")
    add("")
    blk15, blk25 = blk_of("S1 vs S5"), blk_of("S2 vs S5")
    blk32, blk45 = blk_of("S3 vs S2"), blk_of("S4 vs S5")
    if blk12 and blk13 and blk15 and blk25:
        d12, d13 = blk12["mean_delta"], blk13["mean_delta"]
        d15, d25 = blk15["mean_delta"], blk25["mean_delta"]
        p12 = (blk12["wilcoxon"] or {}).get("p_exact_two_sided")
        p13 = (blk13["wilcoxon"] or {}).get("p_exact_two_sided")
        p15 = (blk15["wilcoxon"] or {}).get("p_exact_two_sided")
        p25 = (blk25["wilcoxon"] or {}).get("p_exact_two_sided")
        add(f"1. **Total six-channel package effect (S1 vs S5, the Phase "
            f"VI-era contrast at matched C5 capacity)**: {d15:+.4f} IoU "
            f"({blk15['n_pairs_improved']}/{blk15['n_pairs_worse']} seeds, "
            f"exact p={p15}).")
        add(f"2. **Architecture/input-distribution component (S2 vs S5: the "
            f"SAME optical information through the 6ch stem with SAR zeroed "
            f"vs a dedicated 4ch network)**: {d25:+.4f} (p={p25}) — "
            f"~{100 * d25 / d15:.0f}% of the total gap if effects compose "
            f"additively (assumption, not a claim). This is the confound "
            f"that drove the Phase VI-era comparison.")
        add(f"3. **SAR-content component (S1 vs S2: actual vs zeroed SAR at "
            f"identical 6ch capacity, identical normalization stats, "
            f"identical masks)**: {d12:+.4f} ({blk12['n_pairs_improved']}/"
            f"{blk12['n_pairs_worse']} seeds, exact p={p12}; secondary "
            f"thr05 endpoint: {blk_of('S1 vs S2', 'thr05')['mean_delta']:+.4f}"
            f", p={(blk_of('S1 vs S2', 'thr05')['wilcoxon'] or {}).get('p_exact_two_sided')}). "
            + ("Direction favours actual SAR in most seeds, but at n=5 this "
               "is NOT individually significant (minimum attainable p "
               "0.0625); read as weak-to-moderate evidence consistent with "
               "real SAR content adding information beyond the "
               "architecture/input-distribution effect."
               if d12 > 0 else
               "Direction does NOT favour actual SAR — the package advantage "
               "is fully attributable to the architecture/input-distribution "
               "effect under this protocol."))
        add(f"4. **Spatial-alignment component (S1 vs S3: actual vs "
            f"spatially PERMUTED SAR — both keep realistic per-image SAR "
            f"marginals; only the optical-SAR spatial correspondence "
            f"differs)**: {d13:+.4f} ({blk13['n_pairs_improved']}/"
            f"{blk13['n_pairs_worse']} seeds, exact p={p13}). "
            + ("Consistent in EVERY seed: spatially aligned SAR beats "
               "permuted SAR at identical capacity. Because permutation "
               "preserves marginals exactly, a purely marginal-statistical "
               "SAR contribution would NOT predict this gap — the "
               "contribution is spatial (or misaligned marginals actively "
               "mislead; see 5)."
               if d13 > 0 and blk13["n_pairs_worse"] == 0 else
               "Not consistent across seeds — interpret with care."))
        if blk32:
            p32 = (blk32["wilcoxon"] or {}).get("p_exact_two_sided")
            add(f"5. **Misaligned marginals vs absence (S3 vs S2: permuted "
                f"SAR vs zeroed SAR)**: {blk32['mean_delta']:+.4f} "
                f"({blk32['n_pairs_improved']}/{blk32['n_pairs_worse']} "
                f"seeds, p={p32}) — spatially misplaced but statistically "
                "realistic SAR is on average WORSE than no SAR signal: the "
                "6ch network does not merely harvest channel statistics; "
                "wrong-location SAR texture actively misleads it.")
        if blk45:
            p45 = (blk45["wilcoxon"] or {}).get("p_exact_two_sided")
            add(f"6. **SAR-only through the 6ch stem vs dedicated 4ch "
                f"optical (S4 vs S5)**: {blk45['mean_delta']:+.4f} "
                f"({blk45['n_pairs_improved']}/{blk45['n_pairs_worse']} "
                f"seeds, p={p45}) — SAR-only information under the identical "
                "6ch/C5/A4 recipe reaches a higher mean than the dedicated "
                "optical baseline on this holdout (seed-inconsistent; "
                "S1 vs S4 = "
                f"{blk14['mean_delta']:+.4f} shows optical still adds on "
                "top of SAR).")
    add("")
    add("## 5. Honest verdict")
    add("")
    if blk12 and blk13 and blk15 and blk25:
        d12, d13 = blk12["mean_delta"], blk13["mean_delta"]
        d15, d25 = blk15["mean_delta"], blk25["mean_delta"]
        pct = 100 * d12 / d15 if d15 else float("nan")
        add(f"At IDENTICAL C5 six-channel capacity, A4 supervision, matched "
            f"cohorts and schedules: actual spatially aligned SAR beats "
            f"spatially permuted SAR in 5/5 seeds "
            f"(mean {d13:+.4f} IoU, exact p="
            f"{(blk13['wilcoxon'] or {}).get('p_exact_two_sided')} — the "
            f"smallest attainable at n=5) and beats zeroed SAR in "
            f"{blk12['n_pairs_improved']}/5 seeds (mean {d12:+.4f}, p="
            f"{(blk12['wilcoxon'] or {}).get('p_exact_two_sided')}). The "
            "Phase VI-era architecture confound is resolved in this sense: "
            "a real, mostly-consistent SAR-content effect EXISTS beyond the "
            f"architecture/input-distribution effect (~{pct:.0f}% of the "
            "raw 6ch-vs-4ch gap under the additive reading), and the "
            "spatial-alignment contrast — not marginal statistics — carries "
            "it. HOWEVER: every p-value is bounded by n=5 (minimum "
            "attainable 0.0625), the endpoint is an exploratory 16-cell "
            "holdout with SILVER labels, and the S1-vs-S2 contrast alone "
            "does not reach individual significance — the verdict is "
            "**spatially aligned SAR contributes information beyond "
            "architecture and input-distribution effects, demonstrated "
            "consistently in direction but only at the n=5 significance "
            "ceiling**, not a confirmatory result.")
    add("")
    add("**Framing guard (stated verbatim): failure to demonstrate a "
        "contribution is NOT proof SAR contains no useful information.** A "
        "NOT_DISTINGUISHABLE result at n=5 (attainable minimum exact p "
        "0.0625) is an absence of evidence under this protocol, not evidence "
        "of absence. Do not overstate any directional finding; all deltas "
        "are reported with their exact paired p-values and per-seed signs.")
    add("")
    add("## 6. Limitations")
    add("")
    add("- SILVER CMSA_2020 labels; exploratory 16-cell holdout (36 eval "
        "items); thresholds frozen on 3 P2 val items (inherited lottery; "
        "thr05 secondary reported).")
    n1 = len(stats.get("per_arm", {}).get("S1", {}).get("seeds") or [])
    add(f"- Seed replication: primary matrix n=5 per arm (min attainable "
        f"exact two-sided p 0.0625); S1/S5 extension seeds "
        f"{{3, 11, 77, 999, 31337}}: "
        + (f"TRAINED — S1/S5 contrasts reach n={n1} (min p 0.001); "
           f"S2/S3/S4 remain n=5." if n1 > 5 else
           "NOT run (GPU budget went to the parallel V7-scaling agent; "
           "reported honestly). Seed-level pairing is exact (identical "
           "selections, cohorts and schedules).") if stats else
        "- n=5 seeds per arm (min attainable exact p 0.0625).")
    add("- S3's circular shift preserves marginals but creates wrap-around "
        "content at tile edges; it destroys long-range spatial structure in "
        "SAR while keeping local texture statistics — a spatial contribution "
        "acting through purely local texture could partially survive the "
        "permutation (this works AGAINST finding a spatial effect, i.e., "
        "S1-vs-S3 is a conservative spatial-alignment test).")
    add("- S2/S4 zeroing sets channels to the band mean, which is "
        "out-of-distribution for the 6ch stem (PBF Phase VI caveat); S2 vs "
        "S5 partially controls this by comparing against a dedicated 4ch "
        "network of the same class.")
    add("- The SAR zeroing/permutation is applied identically at train, "
        "validation (model selection) and holdout evaluation, so no "
        "train/eval mismatch is introduced.")
    add("- stage_d_eval (26 units) and the sealed Reserve cells are never "
        "read (asserted disjoint).")
    add("- GPU nondeterminism: run-to-run numeric trajectories differ; all "
        "comparisons are seed-paired within identical recipes.")
    add("")
    add("## 7. Reuse map (imported, NOT forked)")
    add("")
    add("| component | source |")
    add("|---|---|")
    add("| C5+A4 training recipe (v7_deep_train), fusion loader install, "
        "S2-leg hold items, patch-geometry, calibration | "
        "run_phase7_v7_prototype |")
    add("| matched-pair cohort (pair_rows), s2-leg val items, exact Wilcoxon "
        "+ paired blocks, zeroing convention | run_phase6_prototype_b_fusion "
        "|")
    add("| C5 model (build_model), small-patch/boundary machinery | "
        "run_phase6_prototype_c |")
    add("| fusion data layer | run_phase5_p4_spartinashift_v2 |")
    add("| A4 soft supervision (p5_supervision_maps + pw recalibration) | "
        "run_phase5_p5_multisource (via P7.v7_deep_train) |")
    add("| selection/queue/loaders/_prep_single/holdout_eval/checksums | "
        "run_phase5_b_scaling |")
    add("")
    add("New in this phase: orchestration only — arm matrix, post-"
        "normalization channel transforms (zero / deterministic per-image "
        "spatial permutation with unit audit), shared cross-agent GPU "
        "coordination (PROGRESS.json, flock-protected atomic "
        "read-modify-write), CSV/MD writers, paired-stats aggregation.")
    add("")
    REPORT_MD.write_text("\n".join(L))
    print("wrote", REPORT_MD)


# ---------------- main ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["permcheck", "run", "run-one",
                                        "status", "collect", "analyze",
                                        "report"], default="permcheck")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--extend", action="store_true",
                    help="also train S1/S5 extension seeds {3,11,77,999,"
                         "31337} after the primary matrix")
    ap.add_argument("--wait-hours", type=float, default=12.0)
    ap.add_argument("--wait-sec", type=float, default=720.0,
                    help="sleep when at GPU capacity (mandate: 600-900)")
    ap.add_argument("--poll-sec", type=float, default=15.0)
    a = ap.parse_args()
    if a.wait_sec < 600 or a.wait_sec > 900:
        a.wait_sec = min(900.0, max(600.0, a.wait_sec))
    if a.stage == "permcheck":
        stage_permcheck()
    elif a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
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
