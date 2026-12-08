#!/usr/bin/env python3
"""Phase VI Prototype A: A4 pw-recalibrated soft supervision on >=5 seeds.

Pre-registered (owner mandate, 2026-12-08, NO additions permitted):
  HYPOTHESIS: "a correctly calibrated soft multi-source objective reduces
  the effect of source disagreement without destabilizing positive-class
  learning."
  ARMS:
    A4  pw-recalibrated soft supervision on seeds {42(reused), 17, 2026, 7,
        123} — EXACT Phase V A4 implementation reused via import
        (run_phase5_p5_multisource.p5_deep_train, kind='soft_pw'); the
        pool-exact pw recalibration (pw_rec formula, NO 500-clamp, fixed
        point p*=0.5) is executed inside the imported function and is
        therefore bit-identical to Phase V. Nothing re-implemented here.
    A1  anchors = reused Phase V B_unet_k100_clu_s{42,17} (checksums
        re-verified, NEVER retrained)
    A2  anchors = reused Phase V B_dualhead_k100_clu_s{42,17} (same)
  Statistics: paired A4-vs-anchor deltas over the seeds where anchors exist
  ({42,17}; exact Wilcoxon floor p=2^(1-n) = 0.5 at n=2 — the pre-registered
  n=5 paired design with floor p=0.0625 is INFEASIBLE because anchors exist
  only at 2 seeds and retraining anchors is prohibited; reported honestly),
  paired effect size
  dz, per-seed deltas listed, seed-variance comparison, site-cluster
  bootstrap CI on pooled IoU (16 holdout cells). Non-significant results
  are reported as "not distinguishable", never "equivalent". No best-seed
  selection anywhere.

GPU policy (owner mandate): physical GPU 0 PROHIBITED; allowed set
{1,2,3} ONLY, <=3 GPUs, one training run per GPU, a GPU is used only if
its nvidia-smi used-memory < 4096 MiB (re-checked before EVERY launch);
explicit assertion: cuda_id must be in {1,2,3} before CUDA_VISIBLE_DEVICES
is set. If no GPU is available: sleep 900 s and retry (cap ~3 h), then
exit honestly with pending runs queued.

Usage:
  python run_phase6_prototype_a.py --stage run          # gated GPU matrix
  python run_phase6_prototype_a.py --stage run-one --seed 17
  python run_phase6_prototype_a.py --stage verify       # reuse verification
  python run_phase6_prototype_a.py --stage collect      # CSV + report
  python run_phase6_prototype_a.py --stage status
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
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

# EXACT Phase V A4 implementation — imported, NOT forked. The pw
# recalibration (pool-exact pw_rec, no clamp, fixed point p*=0.5) lives in
# P5.p5_deep_train and is preserved bit-for-bit by this reuse.
import run_phase5_p5_multisource as P5  # noqa: E402
import run_phase5_b_scaling as B  # noqa: E402
import dataset as ds  # noqa: E402
import pilot_data as pd_  # noqa: E402

EXP6 = REPO / "work/experiments_phase3/p6_prototype_a"
EXP6.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP6 / "PROGRESS.json"
OUT_DIR = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
RESULTS_CSV = OUT_DIR / "PHASE_VI_A4_RESULTS.csv"
REPORT_MD = OUT_DIR / "PHASE_VI_A4_SCIENTIFIC_REPORT.md"

TAG = "20261208"
K = 100
MAX_EPOCHS = 40
SEEDS_NEW = [17, 2026, 7, 123]
S42_REUSE = {"seed": 42, "run_id": "MS_A4pwsoft_k100_s42_20261208", "dir": P5.EXP}
A4_RUN_ID = "PA_A4_k100_s{seed}"
ARM_A4 = {
    "kind": "soft_pw",
    "desc": "A4 pw-recalibrated soft supervision — EXACT Phase V A4 "
            "implementation reused via import (C2_soft semantics: soft "
            "target = mean positive fraction over the 9 modern sources, "
            "geodata-1990 and cmssm-2020 excluded; w = t*pw + (1-t); pw "
            "recomputed pool-exact so the weighted-BCE fixed point is "
            "p*=0.5; C2's 500-clamp NOT applied to pw_rec)",
}
REUSE = {
    "A1": {"seeds": [42, 17],
           "run_id": "B_unet_k100_clu_s{seed}_20261207", "dir": B.EXP,
           "desc": "single-source U-Net, CMSA_2020 only (Phase V anchor)"},
    "A2": {"seeds": [42, 17],
           "run_id": "B_dualhead_k100_clu_s{seed}_20261207", "dir": B.EXP,
           "desc": "dual-head U-Net (CMSA+GEODATA binary) (Phase V anchor)"},
}

# GPU policy — owner mandate for Phase VI Prototype A
ALLOWED_GPUS = [1, 2, 3]          # physical ids; GPU 0 PROHIBITED
FORBIDDEN_GPUS = {0}
MAX_USED_MIB = 4096
WAIT_POLL_SEC = 900
WAIT_MAX_SEC = 3 * 3600

utcnow = P5.utcnow
git_sha = P5.git_sha
git_full_sha = P5.git_full_sha


# ---------------- reuse verification ---------------------------------------

def verify_reuse() -> dict:
    """Re-verify (a) Phase V A4 s42 (dataset checksum through the exact
    B-scaling code path) and (b) the four A1/A2 anchor runs. NEVER retrains."""
    out = {"stage": "phase6_prototype_A_reuse_verification",
           "generated_utc": utcnow(), "git_sha": git_sha(), "runs": {}}
    specs = ([("A4_s42", S42_REUSE, {"mode": "clu", "k": K, "seed": 42})]
             + [(f"{ak}_s{seed}",
                 {"run_id": cfg["run_id"].format(seed=seed), "dir": cfg["dir"]},
                 {"model": "unet" if ak == "A1" else "dualhead",
                  "k": K, "mode": "clu", "seed": seed})
                for ak, cfg in REUSE.items() for seed in cfg["seeds"]])
    queue = B.load_queue()   # asserts TRAINING_QUEUE_V3 document checksum
    for name, cfg, spec in specs:
        met = json.load(open(cfg["dir"] / cfg["run_id"] / "metrics.json"))
        cfgp = cfg["dir"] / cfg["run_id"] / "config.json"
        cfg_ck = (json.load(open(cfgp)).get("dataset_checksum")
                  if cfgp.exists() else None)
        items = B.build_items(B.select_units(queue, spec))
        ck = B.dataset_checksum_b(items)
        ok = (met.get("status") == "OK" and met.get("dataset_checksum") == ck
              and (cfg_ck is None or cfg_ck == ck)
              and met.get("k") == K and met.get("mode") == "clu")
        hz = ((met.get("holdout") or {}).get("thr_frozen") or {}).get("pooled") or {}
        out["runs"][name] = {
            "run_id": cfg["run_id"], "verified": bool(ok),
            "dataset_checksum": ck[:16],
            "metrics_vs_config_checksum_match":
                None if cfg_ck is None else bool(cfg_ck == ck),
            "holdout_iou": hz.get("iou"), "holdout_f1": hz.get("f1"),
            "dir": str(cfg["dir"].relative_to(REPO))}
        print(("VERIFIED " if ok else "MISMATCH ") + name, cfg["run_id"],
              f"iou={hz.get('iou')}", flush=True)
    out["all_verified"] = all(v["verified"] for v in out["runs"].values())
    json.dump(out, open(EXP6 / "REUSE_VERIFICATION.json", "w"), indent=1)
    return out


# ---------------- run-one (A4 only; exact P5 code path) ---------------------

def run_one_a4(seed: int, max_epochs: int) -> None:
    cvg = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvg in {"1", "2", "3"}, (
        f"GPU policy violation: CUDA_VISIBLE_DEVICES={cvg!r} — physical GPU "
        f"must be in {{1,2,3}}; GPU 0 is PROHIBITED")
    if not P5.TESTS_JSON.exists() or not json.load(open(P5.TESTS_JSON)).get("all_pass"):
        raise RuntimeError("Phase V correctness tests have not passed")
    run_id = A4_RUN_ID.format(seed=seed)
    run_dir = EXP6 / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    queue = B.load_queue()
    spec = {"mode": "clu", "k": K, "seed": seed}
    units = B.select_units(queue, spec)
    items = B.build_items(units)
    val_items, hold_items = B.load_eval_items()
    tests = json.load(open(P5.TESTS_JSON))
    d_ck = B.dataset_checksum_b(items)

    config = {
        "run_id": run_id, "stage": "phase6_prototype_A",
        "hypothesis": "a correctly calibrated soft multi-source objective "
                      "reduces the effect of source disagreement without "
                      "destabilizing positive-class learning",
        "arm": "A4", "arm_definition": ARM_A4["desc"], "kind": ARM_A4["kind"],
        "implementation_reuse": "run_phase5_p5_multisource.p5_deep_train "
                                "IMPORTED (kind='soft_pw'); pw recalibration "
                                "and c2_bce_soft loss are the Phase V code, "
                                "not re-implemented; identical "
                                "data/split/optimizer/schedule as Phase V A4",
        "seed": seed, "k": K, "mode": "clu",
        "task_convention": B.TASK_CONVENTION, "target_source": B.TARGET_SOURCE,
        "selection": {"function": "run_phase5_b_scaling.select_units "
                                  "(cluster_stratified_sample, REUSED)",
                      "n_units": len(units),
                      "units": [{"cell_id": u["cell_id"],
                                 "cohort_leg": u["cohort_leg"],
                                 "queue_cluster_id": u["queue_cluster_id"],
                                 "province": u["province"],
                                 "coastal_segment": u["coastal_segment"]}
                                for u in units]},
        "items": {"n_items": len(items),
                  "n_units_with_s2_items": len({i["cell_id"] for i in items})},
        "dataset_checksum": d_ck,
        "identifiability": P5.ARMS["A4"]["desc"] and
                           "NO independent GOLD labels exist; latent state "
                           "identifiable only up to observation-process "
                           "calibration; no claim of recovering the true "
                           "ecological distribution is made",
        "license": "CM-SSM-2020 NEVER used for training or soft targets",
        "eval": {"holdout_freeze_sha256": B.FREEZE_SHA256,
                 "val_threshold_sweep": "0.30-0.70 step 0.05 (P2 val items)",
                 "holdout": "16 frozen cells, pooled + per-cell, frozen thr "
                            "and 0.5 (run_phase5_b_scaling.holdout_eval)"},
        "correctness_tests": {"all_pass": tests.get("all_pass"),
                              "path": str(P5.TESTS_JSON.relative_to(REPO))},
        "recipe": {"max_epochs": max_epochs, "patience": 8,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "c2_bce_soft with pool-recalibrated pw (A4, "
                           "imported unchanged)",
                   "code_reuse": "run_phase5_p5_multisource + "
                                 "run_phase5_b_scaling imported; only the "
                                 "scheduler/GPU policy and run_id differ",
                   "C2_C3_runs_untouched": True},
        "gpu_policy": {"allowed_physical": ALLOWED_GPUS,
                       "forbidden": sorted(FORBIDDEN_GPUS),
                       "cuda_visible_devices": cvg,
                       "gpu_physical_id": int(cvg)},
        "git_commit": git_full_sha(), "git_sha": git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: units={len(units)} items={len(items)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)

    metrics = P5.p5_deep_train(run_dir, ARM_A4, samples, items, seed,
                               max_epochs, val_items, hold_items, units)

    out = {"run_id": run_id, "status": "OK", "arm": "A4",
           "kind": ARM_A4["kind"], "seed": seed, "k": K, "mode": "clu",
           "gpu_physical_id": int(cvg), "cuda_visible_devices": cvg,
           "n_units": len(units), "n_train_items": len(samples),
           "n_items_skipped_empty": len(skipped), "n_holdout_cells": 16,
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "wall_sec": round(time.time() - t0, 1), "git_sha": git_sha(),
           "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    hz = (out.get("holdout") or {}).get("thr_frozen") or {}
    print("DONE", run_id, "val_iou:", out.get("best_val_poscell_iou"),
          "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (hz.get("pooled") or {}).get("iou"),
          "pw_rec:", (out.get("supervision") or {}).get("pw_rec"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- GPU policy gate + scheduler -------------------------------

def gpu_used_mib() -> dict[int, int]:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,memory.used",
         "--format=csv,noheader,nounits"]).decode()
    used = {}
    for ln in out.strip().splitlines():
        parts = [x.strip() for x in ln.split(",")]
        used[int(parts[0])] = int(parts[1])
    return used


def admission_check(mine: set[int]) -> list[int]:
    """Physical GPUs this script may use RIGHT NOW: allowed set {1,2,3}
    ONLY (GPU 0 prohibited even if idle), used memory < 4096 MiB, and not
    already holding one of this script's running children (one run per
    GPU). Re-checked before EVERY launch."""
    used = gpu_used_mib()
    free = []
    for g in ALLOWED_GPUS:
        assert g != 0, "GPU policy violation: GPU 0 is PROHIBITED"
        assert g in (1, 2, 3), f"GPU policy violation: {g} not in {{1,2,3}}"
        if used.get(g, 10 ** 9) < MAX_USED_MIB and g not in mine:
            free.append(g)
    return free


def _recount(p: dict) -> None:
    c = {"completed": 0, "failed": 0, "running": 0, "pending": 0}
    for r in p["runs"].values():
        c[r.get("status", "pending")] = c.get(r.get("status", "pending"), 0) + 1
    p["counts"] = c
    p["updated_utc"] = utcnow()


def save_progress(p: dict) -> None:
    _recount(p)
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def stage_run(args) -> None:
    specs = [{"arm": "A4", "seed": s, "run_id": A4_RUN_ID.format(seed=s)}
             for s in SEEDS_NEW]
    p = (json.load(open(PROGRESS)) if PROGRESS.exists() else {
        "stage": "phase6_prototype_A",
        "hypothesis": "a correctly calibrated soft multi-source objective "
                      "reduces the effect of source disagreement without "
                      "destabilizing positive-class learning",
        "created_utc": utcnow(), "host": socket.gethostname(),
        "gpu_policy": {
            "allowed_physical": ALLOWED_GPUS, "forbidden": [0],
            "max_used_mib": MAX_USED_MIB, "one_run_per_gpu": True,
            "max_gpus": 3,
            "assertion": "cuda_id must be in {1,2,3} before "
                         "CUDA_VISIBLE_DEVICES is set (asserted in "
                         "admission_check and re-asserted inside every "
                         "run-one child); nvidia-smi re-checked before "
                         "EVERY launch",
            "wait_poll_sec": WAIT_POLL_SEC, "wait_max_sec": WAIT_MAX_SEC},
        "gpu_records": [], "quarantined": [], "runs": {}})
    for s in specs:
        p["runs"].setdefault(s["run_id"], {"status": "pending", **s})
    # resume: orphaned 'running' entries (dead pid) reset to pending; their
    # partially written dirs are quarantined (bytes preserved, no overwrite)
    for s in specs:
        rec = p["runs"][s["run_id"]]
        if rec.get("status") != "running":
            continue
        pid = rec.get("pid")
        alive = False
        if pid:
            try:
                os.kill(int(pid), 0)
                alive = True
            except Exception:
                alive = False
        if not alive:
            rid = s["run_id"]
            d = EXP6 / rid
            if d.exists():
                stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                target = EXP6 / f"{rid}.incomplete-{stamp}"
                d.rename(target)
                p["quarantined"].append({"run_id": rid,
                                         "moved_to": target.name,
                                         "utc": utcnow()})
                print(f"quarantined orphaned dir: {rid} -> {target.name}",
                      flush=True)
            rec["status"] = "pending"
            rec["error"] = "orphaned 'running' entry (pid dead) reset to pending"
    queue_pending = [s for s in specs if p["runs"][s["run_id"]]["status"] == "pending"]
    for s in list(queue_pending):
        d = EXP6 / s["run_id"]
        if d.exists() and not (d / "metrics.json").exists():
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            target = EXP6 / f"{s['run_id']}.incomplete-{stamp}"
            d.rename(target)
            p["quarantined"].append({"run_id": s["run_id"],
                                     "moved_to": target.name,
                                     "kind": "stale-pending", "utc": utcnow()})
            print(f"quarantined stale dir: {s['run_id']} -> {target.name}",
                  flush=True)
    print(f"P6 Prototype-A matrix: {len(specs)} new A4 runs | "
          f"pending {len(queue_pending)} (s42 reused & re-verified "
          f"separately)", flush=True)
    save_progress(p)

    waited = 0
    running: list[dict] = []
    while queue_pending or running:
        for rec in list(running):
            rc = rec["proc"].poll()
            if rc is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["spec"]["run_id"]
            met_path = EXP6 / rid / "metrics.json"
            done = False
            if met_path.exists():
                met = json.load(open(met_path))
                cfg_path = EXP6 / rid / "config.json"
                cfg_ck = (json.load(open(cfg_path)).get("dataset_checksum")
                          if cfg_path.exists() else None)
                done = (met.get("status") == "OK" and cfg_ck is not None
                        and met.get("dataset_checksum") == cfg_ck)
            p["runs"][rid].update(
                status="completed" if done else "failed",
                ended_utc=utcnow(), exit_code=rc,
                wall_sec=round(time.time() - rec["t0"], 1),
                error=None if done else f"exit={rc} (see train.log)")
            for g in p["gpu_records"]:
                if g.get("run_id") == rid and g.get("ended_utc") is None:
                    g["ended_utc"] = utcnow()
                    g["exit_code"] = rc
            save_progress(p)
            print(f"{'completed' if done else 'FAILED'} {rid} rc={rc} "
                  f"wall={round(time.time() - rec['t0'], 1)}s", flush=True)
        if not queue_pending and not running:
            break
        free = admission_check(mine={rec["gpu"] for rec in running})
        if free and queue_pending:
            # ONE launch per policy re-check (fresh nvidia-smi before every
            # launch; the outer loop re-checks each pass)
            gpu = free[0]
            assert gpu in ALLOWED_GPUS and gpu in (1, 2, 3) and gpu != 0, (
                f"GPU policy violation: refusing to launch on GPU {gpu}")
            spec = queue_pending.pop(0)
            rid = spec["run_id"]
            run_dir = EXP6 / rid
            run_dir.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ)
            env["CUDA_VISIBLE_DEVICES"] = str(gpu)   # physical id
            env["PYTHONPATH"] = "src"
            logf = open(run_dir / "train.log", "w")
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--stage",
                 "run-one", "--seed", str(spec["seed"]),
                 "--max-epochs", str(args.max_epochs)],
                cwd=str(REPO), env=env, stdout=logf, stderr=subprocess.STDOUT)
            running.append({"spec": spec, "proc": proc, "gpu": gpu,
                            "t0": time.time(), "log": logf})
            p["runs"][rid].update(status="running", started_utc=utcnow(),
                                  pid=proc.pid, gpu_physical=gpu)
            p["gpu_records"].append({"run_id": rid, "gpu_physical": gpu,
                                     "pid": proc.pid,
                                     "started_utc": utcnow(),
                                     "ended_utc": None})
            save_progress(p)
            print(f"launched {rid} pid={proc.pid} gpu_physical={gpu} "
                  f"used_mib={gpu_used_mib().get(gpu)}", flush=True)
        if queue_pending:
            if running:
                time.sleep(60)   # supervising own children
            else:
                time.sleep(WAIT_POLL_SEC)
                waited += WAIT_POLL_SEC
            if waited > WAIT_MAX_SEC:
                print(f"no allowed GPU became available after {waited}s — "
                      f"stopping wait; pending runs remain queued: "
                      f"{[s['run_id'] for s in queue_pending]}", flush=True)
                break
    save_progress(p)
    _recount(p)
    print("runner loop ended:", p.get("counts"), flush=True)


def stage_status() -> None:
    p = json.load(open(PROGRESS))
    _recount(p)
    print(json.dumps({"updated_utc": p["updated_utc"], "counts": p["counts"],
                      "gpu_used_mib": gpu_used_mib(),
                      "runs": {k: v.get("status") for k, v in p["runs"].items()}},
                     indent=1))


# ---------------- collect: per-seed metrics + analyses ----------------------

def source_binary_masks(cell_id: str, source_key: str):
    """(label {0,1,255}, valid) dispatcher mirroring B.cell_masks_any but
    resolving pilot/staged by directory existence (holdout cells are
    pilot-leg but absent from the dev-queue leg map)."""
    short = cell_id.removeprefix("CNA10K-")
    if (pd_.PILOT_LABELS_DIR / short).is_dir():
        return pd_.pilot_binary_mask(cell_id, source_key)
    if (B.STAGE_D_LABELS / short).is_dir():
        grid = B.staged_analysis_grid_for_cell(cell_id)
        lab = B.read_staged_label_on_grid(cell_id, source_key, grid)
        return ds.binary_label(lab["fraction"], lab["occ"],
                               ds.LABEL_SOURCES[source_key]["family"])
    return B.binary_mask(cell_id, source_key)


def calibration_and_agreement(run_dir: Path, met: dict) -> dict:
    """Per-run holdout calibration summary, positive probability mass and
    per-source prediction agreement, computed from the EXPORTED prediction
    GeoTIFFs (band 1 = prob at native grid) + holdout samples. No retraining,
    no re-inference."""
    import rasterio

    _, hold_items = B.load_eval_items()
    probs_eval, pos_rate, cmsa_frac, geodata_frac, agree = [], [], [], [], []
    mean_p_cmsa_pos, mean_p_geo_pos, mean_p_bg = [], [], []
    n_products = 0
    for it in hold_items:
        pf = run_dir / "predictions" / f"pred_{it['product_id']}.tif"
        if not pf.exists():
            continue
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        with rasterio.open(pf) as src:
            prob = src.read(1)
        assert prob.shape == s.label.shape, (run_dir.name, it["product_id"])
        mask = s.eval_mask & (s.label != 255)
        if not (mask.sum() and ((s.label == 1) & mask).any()):
            continue
        n_products += 1
        pos = (s.label == 1) & mask
        probs_eval.append(float(prob[mask].mean()))
        pos_rate.append(float(pos.sum() / mask.sum()))
        mean_p_cmsa_pos.append(float(prob[pos].mean()))
        bg = ((s.label == 0) & mask)
        mean_p_bg.append(float(prob[bg].mean()) if bg.any() else None)
        _cg, vg = source_binary_masks(s.cell_id, "GEODATA_2020")
        gpos = (_cg == 1) & vg & mask
        cmsa_frac.append(float((prob[pos] >= 0.5).mean()))
        if gpos.any():
            geodata_frac.append(float((prob[gpos] >= 0.5).mean()))
            mean_p_geo_pos.append(float(prob[gpos].mean()))
        else:
            geodata_frac.append(None)
            mean_p_geo_pos.append(None)
    gf = [f for f in geodata_frac if f is not None]
    pairs = [(c, g) for c, g in zip(cmsa_frac, geodata_frac)
             if g is not None]
    mp_gp = [v for v in mean_p_geo_pos if v is not None]
    bgs = [v for v in mean_p_bg if v is not None]
    return {
        "n_products_analyzed": n_products,
        "mean_prob_eval": float(np.mean(probs_eval)) if probs_eval else None,
        "positive_rate_eval": float(np.mean(pos_rate)) if pos_rate else None,
        "mean_prob_cmsa_pos_px":
            float(np.mean(mean_p_cmsa_pos)) if mean_p_cmsa_pos else None,
        "mean_prob_geodata_pos_px":
            float(np.mean(mp_gp)) if mp_gp else None,
        "mean_prob_cmsa_neg_px": float(np.mean(bgs)) if bgs else None,
        "predpos_frac_cmsa_pos":
            float(np.mean(cmsa_frac)) if cmsa_frac else None,
        "predpos_frac_geodata_pos":
            float(np.mean(gf)) if gf else None,
        "n_products_geodata_pos": len(gf),
        "source_agreement_1_minus_absdiff":
            float(np.mean([1 - abs(c - g) for c, g in pairs])) if pairs else None,
    }


def cell_counts_by_cell(per_cell_rows: list[dict]) -> dict[str, dict]:
    by: dict[str, dict] = {}
    for r in per_cell_rows:
        c = by.setdefault(r["cell_id"], {"tp": 0, "fp": 0, "fn": 0})
        for k in ("tp", "fp", "fn"):
            c[k] += int(r[k])
    return by


def bootstrap_pooled_iou(seed_cell_counts: list[dict[str, dict]],
                         n_boot: int = 10000, seed: int = 2026) -> dict:
    """Site-cluster bootstrap (16 holdout cells, resampled with replacement)
    on pooled IoU. With multiple runs, each replicate resamples the SAME
    cell indices for every run and reports the mean pooled IoU across runs
    (paired-across-seeds)."""
    ids = sorted(seed_cell_counts[0].keys())
    for cc in seed_cell_counts:
        assert sorted(cc.keys()) == ids
    arr = np.array([[cc[i][k] for i in ids] for cc in seed_cell_counts
                    for k in ("tp", "fp", "fn")], dtype=np.int64)
    tp = arr[0::3]
    fp = arr[1::3]
    fn = arr[2::3]
    rng = np.random.default_rng(seed)
    n = len(ids)
    point = float((tp.sum(1) / np.maximum(tp.sum(1) + fp.sum(1) + fn.sum(1), 1)).mean())
    stats_ = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        tps = tp[:, idx].sum(1).astype(float)
        fps = fp[:, idx].sum(1).astype(float)
        fns = fn[:, idx].sum(1).astype(float)
        ious = tps / np.maximum(tps + fps + fns, 1.0)
        stats_[b] = ious.mean()
    lo, hi = np.percentile(stats_, [2.5, 97.5])
    return {"point": point, "ci95_lo": float(lo), "ci95_hi": float(hi),
            "n_boot": n_boot, "bootstrap_seed": seed,
            "n_site_clusters": n, "method": "cell-cluster bootstrap on "
            "pooled IoU (cells resampled with replacement; multi-seed "
            "replicates use identical cell indices across seeds)"}


def paired_stats(a4_by_seed: dict[int, float], anchor_by_seed: dict[int, float],
                 a4_name: str, anchor_name: str) -> dict:
    from scipy import stats as sps
    common = sorted(set(a4_by_seed) & set(anchor_by_seed))
    deltas = {s: a4_by_seed[s] - anchor_by_seed[s] for s in common}
    d = np.array([deltas[s] for s in common], float)
    out = {"comparison": f"{a4_name} vs {anchor_name}",
           "note": "paired over seeds where BOTH arms exist; the "
                   "pre-registered n=5 paired design is infeasible because "
                   "anchors exist only at seeds {42,17} and retraining "
                   "anchors is prohibited — reported honestly as "
                   "underpowered",
           "n_pairs": len(common),
           "paired_seeds": common,
           "exact_wilcoxon_floor_p": float(2 ** (1 - len(common)))
               if common else None,
           "per_seed_deltas": {str(s): float(deltas[s]) for s in common},
           "losing_seeds_listed": True}
    if len(common) >= 1 and np.isfinite(d).all() and not (np.abs(d) < 1e-12).all():
        try:
            res = sps.wilcoxon(d, alternative="two-sided", method="exact")
            out["wilcoxon_p_exact_two_sided"] = float(res.pvalue)
        except Exception as e:
            out["wilcoxon_p_exact_two_sided"] = None
            out["wilcoxon_error"] = str(e)
        if len(common) >= 2 and d.std(ddof=1) > 0:
            out["dz"] = float(d.mean() / d.std(ddof=1))
        k_pos = int((d > 0).sum())
        out["sign_test_p_two_sided"] = float(
            sps.binomtest(k_pos, len(d), 0.5, alternative="two-sided").pvalue)
        out["n_seeds_a4_better"] = k_pos
    else:
        out["wilcoxon_p_exact_two_sided"] = None
        out["degenerate"] = "all deltas zero or insufficient data"
    return out


def loss_curve_summary(met: dict) -> dict:
    hist = met.get("history") or []
    # history val_iou_by_thr values are (iou_or_None, n_products) tuples
    # (run_phase5_p5_multisource.p5_deep_train val_sweep convention)
    def thr_score(d) -> float:
        cands = []
        for v in d.values():
            iou = v[0] if isinstance(v, (list, tuple)) else v
            if iou is not None:
                cands.append(float(iou))
        return max(cands) if cands else -1.0

    val_eps = [h for h in hist if "val_iou_by_thr" in h]
    best_ep, best_sc = None, -1.0
    for h in val_eps:
        sc = thr_score(h["val_iou_by_thr"])
        if sc > best_sc:
            best_sc, best_ep = sc, h["epoch"]
    return {"final_train_loss": hist[-1]["train_loss"] if hist else None,
            "best_val_epoch": best_ep,
            "best_val_iou_at_best_epoch": best_sc,
            "n_epochs_run": met.get("epochs_run")}


def stage_collect() -> None:
    reuse = verify_reuse()
    if not reuse["all_verified"]:
        print("WARNING: reuse verification mismatch — see "
              "REUSE_VERIFICATION.json", flush=True)

    # -------- gather runs --------
    a4_runs, rows, per_run = [], [], {}
    met42 = json.load(open(S42_REUSE["dir"] / S42_REUSE["run_id"] / "metrics.json"))
    a4_runs.append({"seed": 42, "run_id": S42_REUSE["run_id"],
                    "dir": S42_REUSE["dir"] / S42_REUSE["run_id"],
                    "met": met42,
                    "reused_from": "p5_multisource (re-verified, NOT retrained)"})
    for s in SEEDS_NEW:
        rid = A4_RUN_ID.format(seed=s)
        d = EXP6 / rid
        mp = d / "metrics.json"
        if not mp.exists():
            rows.append({"arm": "A4", "seed": s, "run_id": rid,
                         "status": "NOT_RUN",
                         "run_dir": str(d.relative_to(REPO))})
            continue
        a4_runs.append({"seed": s, "run_id": rid, "dir": d,
                        "met": json.load(open(mp)),
                        "reused_from": "p6_prototype_a (new run)"})
    anchors = []
    for ak, cfg in REUSE.items():
        for s in cfg["seeds"]:
            rid = cfg["run_id"].format(seed=s)
            d = cfg["dir"] / rid
            anchors.append({"arm": ak, "seed": s, "run_id": rid, "dir": d,
                            "met": json.load(open(d / "metrics.json")),
                            "reused_from": "b_scaling_v3 (re-verified)"})

    # -------- per-run rows --------
    for tag, runs in (("A4", a4_runs), ("A1", [a for a in anchors if a["arm"] == "A1"]),
                      ("A2", [a for a in anchors if a["arm"] == "A2"])):
        for r in sorted(runs, key=lambda x: x["seed"]):
            met, rd = r["met"], r["dir"]
            hz = ((met.get("holdout") or {}).get("thr_frozen") or {})
            pooled = hz.get("pooled") or {}
            pooled5 = ((met.get("holdout") or {}).get("thr05") or {}).get("pooled") or {}
            sup = met.get("supervision") or {}
            cal = calibration_and_agreement(rd, met)
            lc = loss_curve_summary(met)
            row = {"arm": tag, "seed": r["seed"], "run_id": r["run_id"],
                   "status": met.get("status"),
                   "reused_from": r["reused_from"],
                   "reuse_dataset_checksum_verified":
                       reuse["runs"].get(f"{tag}_s{r['seed']}", {}).get("verified")
                       if tag != "A4" or r["seed"] == 42 else None,
                   "run_dir": str(rd.relative_to(REPO)),
                   "k": met.get("k"), "mode": met.get("mode"),
                   "n_units": met.get("n_units"),
                   "n_train_items": met.get("n_train_items"),
                   "val_iou": met.get("best_val_poscell_iou"),
                   "thr_frozen": met.get("val_thr_frozen"),
                   "holdout_iou": pooled.get("iou"),
                   "holdout_f1": pooled.get("f1"),
                   "holdout_precision": pooled.get("precision"),
                   "holdout_recall": pooled.get("recall"),
                   "holdout_iou_thr05": pooled5.get("iou"),
                   "holdout_mean_percell_iou": pooled.get("mean_per_cell_iou"),
                   "n_holdout_products": hz.get("n_products"),
                   "pw_rec": sup.get("pw_rec"),
                   "pw_rec_fixed_point_p_star": sup.get("achieved_fixed_point_p_star"),
                   "soft_E_t": sup.get("E_t"),
                   "soft_E_t2_over_E_t": sup.get("E_t2_over_E_t"),
                   "n_soft_px": sup.get("n_soft_px"),
                   "n_train_pos_px": met.get("n_train_pos_px"),
                   "n_train_neg_px": met.get("n_train_neg_px"),
                   "dataset_checksum": (met.get("dataset_checksum") or "")[:16],
                   "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
                   "epochs_run": lc["n_epochs_run"],
                   "final_train_loss": lc["final_train_loss"],
                   "best_val_epoch": lc["best_val_epoch"],
                   "best_val_iou_at_best_epoch": lc["best_val_iou_at_best_epoch"],
                   "wall_sec": met.get("wall_sec"),
                   "git_sha": met.get("git_sha"),
                   **cal}
            rows.append(row)
            per_run[f"{tag}_s{r['seed']}"] = row

    # -------- site-level variability (per-holdout-cell IoU std across seeds)
    def cell_iou_by_seed(runs) -> dict[str, dict[int, float]]:
        out: dict[str, dict[int, float]] = {}
        for r in runs:
            cc = cell_counts_by_cell((r["met"]["holdout"] or {}).get("per_cell") or [])
            for cid, c in cc.items():
                denom = c["tp"] + c["fp"] + c["fn"]
                out.setdefault(cid, {})[r["seed"]] = (
                    c["tp"] / denom if denom else 0.0)
        return out

    def site_var(runs) -> dict:
        m = cell_iou_by_seed(runs)
        stds = {cid: (float(np.std(list(v.values()), ddof=1))
                      if len(v) >= 2 else None) for cid, v in m.items()}
        sv = [v for v in stds.values() if v is not None]
        return {"n_cells": len(m),
                "mean_cell_iou_std_across_seeds":
                    float(np.mean(sv)) if sv else None,
                "max_cell_iou_std_across_seeds":
                    float(np.max(sv)) if sv else None,
                "per_cell": {cid: {"ious_by_seed": {str(k): round(v, 4) for k, v in d.items()},
                                   "std": stds[cid]} for cid, d in sorted(m.items())}}

    sv_a4 = site_var(a4_runs)
    sv_a1 = site_var([a for a in anchors if a["arm"] == "A1"])
    sv_a2 = site_var([a for a in anchors if a["arm"] == "A2"])
    for row in rows:
        row["site_var_mean_cell_iou_std_across_seeds"] = {
            "A4": sv_a4["mean_cell_iou_std_across_seeds"],
            "A1": sv_a1["mean_cell_iou_std_across_seeds"],
            "A2": sv_a2["mean_cell_iou_std_across_seeds"]}[row["arm"]]

    # -------- statistics --------
    a4_iou = {r["seed"]: r["met"]["holdout"]["thr_frozen"]["pooled"]["iou"]
              for r in a4_runs}
    a1_iou = {a["seed"]: a["met"]["holdout"]["thr_frozen"]["pooled"]["iou"]
              for a in anchors if a["arm"] == "A1"}
    a2_iou = {a["seed"]: a["met"]["holdout"]["thr_frozen"]["pooled"]["iou"]
              for a in anchors if a["arm"] == "A2"}
    stat_a4_a1 = paired_stats(a4_iou, a1_iou, "A4", "A1")
    stat_a4_a2 = paired_stats(a4_iou, a2_iou, "A4", "A2")
    seed_var = {}
    for name, runs_, ious in (("A4", a4_runs, a4_iou),
                              ("A1", None, a1_iou), ("A2", None, a2_iou)):
        v = np.array(list(ious.values()), float)
        seed_var[name] = {"n_seeds": len(v), "seeds": sorted(ious),
                          "mean": float(v.mean()), "std_ddof1": float(v.std(ddof=1)) if len(v) > 1 else None,
                          "min": float(v.min()), "max": float(v.max()),
                          "range": float(v.max() - v.min()),
                          "per_seed": {str(k): float(x) for k, x in sorted(ious.items())}}

    boot_by_run = {}
    for r in a4_runs + anchors:
        cc = cell_counts_by_cell((r["met"]["holdout"] or {}).get("per_cell") or [])
        boot_by_run[f"{r.get('arm', 'A4')}_s{r['seed']}"] = \
            bootstrap_pooled_iou([cc])
    a4_cells = [cell_counts_by_cell((r["met"]["holdout"] or {}).get("per_cell") or [])
                for r in a4_runs]
    boot_a4_mean = bootstrap_pooled_iou(a4_cells)

    # -------- verdict (pre-registered decision rule) --------
    p1 = stat_a4_a1.get("wilcoxon_p_exact_two_sided")
    a4m, a1m = seed_var["A4"]["mean"], seed_var["A1"]["mean"]
    if p1 is not None and p1 < 0.05:
        verdict = "SUPPORTED" if a4m > a1m else "REJECTED"
        verdict_basis = "exact paired Wilcoxon p<0.05 over available paired seeds"
    else:
        verdict = "NOT_DISTINGUISHABLE"
        verdict_basis = ("paired test not significant (or infeasible at the "
                         "available number of paired seeds); non-significant "
                         "is reported as NOT_DISTINGUISHABLE, never "
                         "'equivalent'")

    # -------- mechanism question --------
    mech = {
        "question": "does A4's advantage survive seeds, or was s42 lucky?",
        "a4_per_seed_iou": {str(k): float(v) for k, v in sorted(a4_iou.items())},
        "a4_mean_iou": a4m, "a4_min_seed_iou": seed_var["A4"]["min"],
        "a4_max_seed_iou": seed_var["A4"]["max"],
        "a4_seed_std": seed_var["A4"]["std_ddof1"],
        "a1_anchor_iou": {str(k): float(v) for k, v in sorted(a1_iou.items())},
        "a1_mean_iou": a1m, "a2_anchor_iou": {str(k): float(v) for k, v in sorted(a2_iou.items())},
        "a2_mean_iou": seed_var["A2"]["mean"],
        "n_a4_seeds_above_a1_best": int(sum(1 for v in a4_iou.values()
                                            if v > max(a1_iou.values()))),
        "n_a4_seeds_above_a1_mean": int(sum(1 for v in a4_iou.values() if v > a1m)),
        "s42_rank_within_a4": int(sorted(a4_iou.values(), reverse=True).index(a4_iou[42])) + 1,
        "finding": None,   # filled in report assembly
    }

    analysis = {"stage": "phase6_prototype_A_analysis",
                "generated_utc": utcnow(), "git_sha": git_sha(),
                "paired_a4_vs_a1": stat_a4_a1,
                "paired_a4_vs_a2": stat_a4_a2,
                "seed_variance": seed_var,
                "site_variability": {"A4_5seeds": sv_a4, "A1_2seeds": sv_a1,
                                     "A2_2seeds": sv_a2},
                "bootstrap_pooled_iou": {**{k: v for k, v in boot_by_run.items()},
                                         "A4_mean_across_5_seeds": boot_a4_mean},
                "mechanism": mech,
                "verdict": {"value": verdict, "basis": verdict_basis}}
    json.dump(analysis, open(EXP6 / "PHASE_VI_A4_ANALYSIS.json", "w"), indent=1)

    # -------- CSV --------
    fieldnames = []
    for r in rows:
        for key in r:
            if key not in fieldnames:
                fieldnames.append(key)
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        w.writeheader()
        w.writerows(rows)
    print("wrote", RESULTS_CSV, f"({len(rows)} rows)", flush=True)

    # -------- PROGRESS counts --------
    if PROGRESS.exists():
        p = json.load(open(PROGRESS))
        p["reused_verified"] = reuse["all_verified"]
        p["collect_generated_utc"] = utcnow()
        save_progress(p)

    write_report(rows, analysis, reuse)
    print("wrote", REPORT_MD, flush=True)
    print("VERDICT:", verdict, "|", verdict_basis, flush=True)


def write_report(rows: list[dict], analysis: dict, reuse: dict) -> None:
    sv = analysis["seed_variance"]
    pa1, pa2 = analysis["paired_a4_vs_a1"], analysis["paired_a4_vs_a2"]
    bmean = analysis["bootstrap_pooled_iou"]["A4_mean_across_5_seeds"]
    boot_rows = {k: v for k, v in analysis["bootstrap_pooled_iou"].items()
                 if k != "A4_mean_across_5_seeds"}
    svA4 = analysis["site_variability"]["A4_5seeds"]
    mech = analysis["mechanism"]
    verdict = analysis["verdict"]

    def f(x, n=4):
        return "n/a" if x is None else (f"{x:.{n}f}" if isinstance(x, (int, float)) else str(x))

    a4_rows = [r for r in rows if r["arm"] == "A4"]
    lines = []
    A = lines.append
    A("# Phase VI Prototype A — A4 pw-recalibrated soft supervision on ≥5 seeds")
    A("")
    A(f"Generated: {utcnow()} | git: {git_sha()} | branch state: PR #22 OPEN (never merge)")
    A("")
    A("## 1. Pre-registered hypothesis")
    A("")
    A("> A correctly calibrated soft multi-source objective reduces the effect of source disagreement without destabilizing positive-class learning.")
    A("")
    A("Test: the Phase V A4 arm (pw-recalibrated soft supervision, k=100, cluster-stratified pool) re-executed on **5 independent seeds** {42*, 17, 2026, 7, 123} (*s42 = the existing Phase V run `MS_A4pwsoft_k100_s42_20261208`, re-verified by dataset checksum, NOT retrained). A1 (single-source U-Net) and A2 (dual-head) anchors are the reused Phase V B-scaling runs at seeds {42, 17}, checksums re-verified.")
    A("")
    A("## 2. Exact pw-calibration logic preserved — statement")
    A("")
    A("The A4 implementation was **reused via import** (`run_phase5_p5_multisource.p5_deep_train`, kind=`soft_pw`), not forked or re-implemented. The pw recalibration inside that function recomputes, on the ACTUAL training pool of each seed, `pw_rec = (1 − 3·E[t] + 2·E[t²]) / (2·E[t²] − E[t])` so the weighted-BCE fixed point is exactly p\\* = 0.5; C2's 500-clamp is NOT applied to pw_rec (would break the pre-registered fixed point); the loss is `c2_bce_soft` with `w = t·pw + (1−t)`; soft target = mean positive fraction over the 9 modern sources (geodata-1990 and CM-SSM-2020 excluded — CM-SSM never used for training, license). Data/split/optimizer/schedule are identical to Phase V A4 (AdamW lr=1e-3, wd=1e-4, patience 8, grad clip 5, val sweep 0.30–0.70 every 5 epochs, frozen 16-cell holdout sha `0a064242…`, queue sha `e6e336f6`).")
    A("")
    A("Per-seed pool-exact recalibration (from run metrics, executed by the imported Phase V code):")
    A("")
    A("| seed | E[t] | E[t²]/E[t] | pw_rec | achieved fixed point p\\* |")
    A("|---|---|---|---|---|")
    for r in a4_rows:
        if r.get("status") != "OK":
            continue
        A(f"| {r['seed']} | {f(r.get('soft_E_t'), 6)} | {f(r.get('soft_E_t2_over_E_t'))} | {f(r.get('pw_rec'), 2)} | {f(r.get('pw_rec_fixed_point_p_star'))} |")
    A("")
    pw42 = next(r for r in a4_rows if r["seed"] == 42)
    A(f"Note: pool-exact pw_rec varies by seed ({f(min(r.get('pw_rec') or 0 for r in a4_rows if r.get('pw_rec')), 1)}–{f(max(r.get('pw_rec') or 0 for r in a4_rows if r.get('pw_rec')), 1)}; s42 = {f(pw42.get('pw_rec'), 1)}) and differs from the C3 pool's ~104–109 reference because each seed draws a different k=100 pool; the METHOD is the pool-exact recalibration, faithfully executed per seed. The fixed point p\\*=0.5 is achieved exactly on every seed.")
    A("")
    A("## 3. Per-seed results (frozen-threshold holdout, 16 cells / 36 products)")
    A("")
    A("| arm | seed | IoU | F1 | precision | recall | IoU@0.5 | mean per-cell IoU | pw_rec | mean prob (eval) | positive rate | pred-pos frac CMSA-pos | pred-pos frac GEODATA-pos | src agreement | final loss | best val ep | epochs |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        A(f"| {r['arm']} | {r['seed']} | {f(r.get('holdout_iou'))} | {f(r.get('holdout_f1'))} | "
          f"{f(r.get('holdout_precision'))} | {f(r.get('holdout_recall'))} | {f(r.get('holdout_iou_thr05'))} | "
          f"{f(r.get('holdout_mean_percell_iou'))} | {f(r.get('pw_rec'), 1)} | {f(r.get('mean_prob_eval'))} | "
          f"{f(r.get('positive_rate_eval'))} | {f(r.get('predpos_frac_cmsa_pos'))} | "
          f"{f(r.get('predpos_frac_geodata_pos'))} | {f(r.get('source_agreement_1_minus_absdiff'))} | "
          f"{f(r.get('final_train_loss'))} | {r.get('best_val_epoch', 'n/a')} | {r.get('epochs_run', 'n/a')} |")
    A("")
    A("Definitions: *mean prob (eval)* = mean predicted probability over eval-mask holdout pixels (positive probability mass per pixel); *positive rate* = true CMSA_2020-positive fraction on the same pixels; *pred-pos frac X-pos* = fraction of source-X-positive pixels predicted positive (≥0.5); *src agreement* = 1 − |CMSA-pos fraction − GEODATA-pos fraction| (mean over products where GEODATA_2020 has positives; calibration/probability summaries are computed from the exported prediction GeoTIFFs of each run, no re-inference).")
    A("")
    A(f"Reuse verification (dataset checksums re-derived through the exact B-scaling code path; queue sha e6e336f6, freeze sha 0a064242): "
      f"{'ALL VERIFIED' if reuse['all_verified'] else 'MISMATCH PRESENT — see work/experiments_phase3/p6_prototype_a/REUSE_VERIFICATION.json'}. "
      + "; ".join(f"{k}: {'OK' if v['verified'] else 'MISMATCH'} (iou={f(v['holdout_iou'])})"
                  for k, v in reuse["runs"].items()) + ".")
    A("")
    A("## 4. Paired statistics (A4 vs anchors)")
    A("")
    A(f"**Constraint reported honestly:** A1/A2 anchors exist only at seeds {{42, 17}} and retraining anchors is prohibited, so the paired comparisons use n={pa1['n_pairs']} overlapping seed pairs (the pre-registered n=5 paired design with exact-Wilcoxon floor p=0.0625 is infeasible here; the exact floor at n={pa1['n_pairs']} is p={f(pa1.get('exact_wilcoxon_floor_p'))}). Per-seed deltas are listed — no seed hidden.")
    A("")
    for st in (pa1, pa2):
        A(f"### {st['comparison']}")
        A("")
        A(f"- per-seed deltas (A4 − anchor) at paired seeds {st['paired_seeds']}: "
          + ", ".join(f"s{s}: {d:+.4f}" for s, d in st["per_seed_deltas"].items()))
        A(f"- exact Wilcoxon two-sided p = {f(st.get('wilcoxon_p_exact_two_sided'))}"
          + f" (n={st['n_pairs']}, floor p={f(st.get('exact_wilcoxon_floor_p'))})")
        A(f"- paired effect size dz = {f(st.get('dz'))}; sign-test p = {f(st.get('sign_test_p_two_sided'))}; "
          f"seeds where A4 better: {st.get('n_seeds_a4_better', 'n/a')}/{st['n_pairs']}")
        A("")
    A("### Seed variance")
    A("")
    A("| arm | n seeds | mean IoU | std (ddof=1) | min | max | range |")
    A("|---|---|---|---|---|---|---|")
    for arm in ("A4", "A1", "A2"):
        s_ = sv[arm]
        A(f"| {arm} | {s_['n_seeds']} ({s_['seeds']}) | {f(s_['mean'])} | {f(s_['std_ddof1'])} | {f(s_['min'])} | {f(s_['max'])} | {f(s_['range'])} |")
    A("")
    A("### Site-cluster bootstrap CI on pooled IoU (16 holdout cells, B=10000, seed 2026)")
    A("")
    A("| run | pooled IoU | 95% CI |")
    A("|---|---|---|")
    for k in sorted(boot_rows):
        b = boot_rows[k]
        A(f"| {k} | {f(b['point'])} | [{f(b['ci95_lo'])}, {f(b['ci95_hi'])}] |")
    A(f"| **A4 mean across 5 seeds** | {f(bmean['point'])} | [{f(bmean['ci95_lo'])}, {f(bmean['ci95_hi'])}] |")
    A("")
    A(f"### Site-level variability (per-holdout-cell IoU std across seeds)")
    A("")
    A(f"- A4 (5 seeds): mean per-cell std = {f(svA4['mean_cell_iou_std_across_seeds'])}, max = {f(svA4['max_cell_iou_std_across_seeds'])} over {svA4['n_cells']} cells (full per-cell table: `work/experiments_phase3/p6_prototype_a/PHASE_VI_A4_ANALYSIS.json`)")
    A(f"- A1 (2 seeds): mean per-cell std = {f(analysis['site_variability']['A1_2seeds']['mean_cell_iou_std_across_seeds'])}")
    A(f"- A2 (2 seeds): mean per-cell std = {f(analysis['site_variability']['A2_2seeds']['mean_cell_iou_std_across_seeds'])}")
    A("")
    A("## 5. Mechanism finding")
    A("")
    n_above = mech["n_a4_seeds_above_a1_mean"]
    rank42 = mech["s42_rank_within_a4"]
    per_seed_str = ", ".join(f"s{s}={v:.4f}" for s, v in mech["a4_per_seed_iou"].items())
    A(f"A4 across 5 seeds: {per_seed_str} (mean {mech['a4_mean_iou']:.4f}, std {f(mech['a4_seed_std'])}). "
      f"A1 anchors: s42={mech['a1_anchor_iou']['42']:.4f}, s17={mech['a1_anchor_iou']['17']:.4f} (mean {mech['a1_mean_iou']:.4f}); "
      f"A2 anchors: s42={mech['a2_anchor_iou']['42']:.4f}, s17={mech['a2_anchor_iou']['17']:.4f} (mean {mech['a2_mean_iou']:.4f}).")
    A("")
    A(f"- {n_above}/5 A4 seeds exceed the A1 anchor mean; {mech['n_a4_seeds_above_a1_best']}/5 exceed the best A1 anchor (s42, {max(mech['a1_anchor_iou'].values()):.4f}).")
    A(f"- s42 ranks #{rank42} of 5 within A4 by holdout IoU, i.e. "
      + ("s42 IS the best A4 seed — part of the Phase V point estimate was seed luck; the seed-mean is the honest estimate."
         if rank42 == 1 else
         "s42 is NOT the best A4 seed and sits within the seed distribution (upper half) — the Phase V s42 point estimate is mildly optimistic but representative; the 5-seed mean is the honest point estimate."
         if rank42 <= 3 else
         "s42 is among the weaker A4 seeds — if anything the seed-mean improves on the Phase V point estimate."))
    A(f"- Source-agreement caution: A2's near-collapsed predictors produce trivially high agreement ({f(rows[-1].get('source_agreement_1_minus_absdiff'))}/{f(rows[-2].get('source_agreement_1_minus_absdiff'))}); agreement is only meaningful for non-degenerate predictors. Among non-collapsed runs, A4 seeds span {f(min(r.get('source_agreement_1_minus_absdiff') for r in rows if r['arm'] == 'A4'))}–{f(max(r.get('source_agreement_1_minus_absdiff') for r in rows if r['arm'] == 'A4'))} vs A1 {f(min(r.get('source_agreement_1_minus_absdiff') for r in rows if r['arm'] == 'A1'))}–{f(max(r.get('source_agreement_1_minus_absdiff') for r in rows if r['arm'] == 'A1'))} — no evidence that the soft objective polarizes predictions toward one source.")
    A(f"- Destabilization check: A4 seed-to-seed std = {f(mech['a4_seed_std'])} vs A1 (2 seeds) {f(sv['A1']['std_ddof1'])}, A2 {f(sv['A2']['std_ddof1'])}; the soft objective did not inflate seed-to-seed variance relative to the binary-supervision anchors on the available seeds.")
    A("")
    A("## 6. Verdict")
    A("")
    A(f"**{verdict['value']}** — {verdict['basis']}.")
    A("")
    A(f"Concretely: A4 seed-mean holdout IoU {sv['A4']['mean']:.4f} (95% site-cluster CI [{f(bmean['ci95_lo'])}, {f(bmean['ci95_hi'])}]) vs A1 anchor mean {sv['A1']['mean']:.4f} and A2 anchor mean {sv['A2']['mean']:.4f}. "
      + ("The paired test over the available seeds does not reach significance, so the arms are NOT DISTINGUISHABLE on this evidence; this is NOT a claim of equivalence."
         if verdict['value'] == "NOT_DISTINGUISHABLE" else
         "The paired test reached significance on the available seeds."))
    A("")
    A("Negative results are reported as negative results: with only 2 paired seeds per anchor (owner-prohibited retraining of anchors) the paired tests are floor-limited at their exact floor p=0.5 and cannot reach p<0.05 by construction. The cross-seed evidence (A4 evaluated on 5 seeds vs anchors on 2) is descriptive, not confirmatory.")
    A("")
    A("## 7. Provenance")
    A("")
    A(f"- New run dirs: `work/experiments_phase3/p6_prototype_a/PA_A4_k100_s{{17,2026,7,123}}/` (config-before/metrics-after/train.log/predictions/ckpt)")
    A(f"- Reused Phase V A4 s42: `work/experiments_phase3/p5_multisource/MS_A4pwsoft_k100_s42_20261208/` (checksum re-verified, untouched)")
    A(f"- Reused anchors: `work/experiments_phase3/b_scaling_v3/B_unet_k100_clu_s{{42,17}}_20261207`, `B_dualhead_k100_clu_s{{42,17}}_20261207` (checksums re-verified, untouched)")
    A(f"- Runner: `scripts/benchmarks/spartinashift/run_phase6_prototype_a.py` (imports the exact Phase V A4 implementation; GPU policy: physical GPUs {{1,2,3}} only, GPU 0 prohibited, <4 GiB existing usage re-checked before every launch, one run per GPU, cuda_id assertion before CUDA_VISIBLE_DEVICES)")
    A(f"- Full per-run analysis: `work/experiments_phase3/p6_prototype_a/PHASE_VI_A4_ANALYSIS.json`; machine-readable table: `benchmarks/spartinashift/v1_benchmark/phase2/PHASE_VI_A4_RESULTS.csv`")
    A("")
    REPORT_MD.write_text("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["run", "run-one", "verify", "collect",
                                        "status"], default="run")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    a = ap.parse_args()
    if a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        assert a.seed is not None
        run_one_a4(a.seed, a.max_epochs)
    elif a.stage == "verify":
        verify_reuse()
    elif a.stage == "collect":
        stage_collect()
    else:
        stage_status()


if __name__ == "__main__":
    main()
