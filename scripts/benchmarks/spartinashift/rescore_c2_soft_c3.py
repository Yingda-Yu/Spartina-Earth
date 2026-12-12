#!/usr/bin/env python3
"""Phase V workstream C3: INFERENCE-ONLY re-scoring of the C2_soft checkpoints.

Why this exists (verification follow-up to phase5_c2_supervision.py):
  The C2_soft variant trains a single-head U-Net on 9-source soft targets
  (geodata-1990 excluded) with weighted BCE (w = t*pw + (1-t), pw = 31.267,
  denominator n_valid). Measured supervision statistics: mean soft mass
  E[t] = 0.029, E[t^2]/E[t] ~= 0.65, weighted-BCE fixed point p* ~= 0.32.
  The frozen eval threshold grid was 0.30-0.70, so the soft runs appear
  collapsed (holdout IoU 0.0048-0.0069). This script tests the calibration-
  mismatch hypothesis WITHOUT any training: it reloads the existing
  checkpoints strictly, rebuilds the eval pipeline exactly as the harness
  does (frozen 16-cell holdout, same binary_valid masks, train-pool-only
  normalization stats), and re-scores at an EXTENDED threshold grid
  0.05-0.70 step 0.05 (superset of the frozen 0.30-0.70 points).

Targets scored per threshold per seed:
  1. PRIMARY: CMSA_2020 binary eval label (s.label), identical to the
     harness holdout protocol (mask = eval_mask & label != 255).
  2. SECONDARY DIAGNOSTIC: 9-source CONSENSUS binarization
     (soft >= 5/9 where soft_valid), clearly labelled as diagnostic only —
     CMSA_2020 remains the primary eval label.

Outputs (never overwrite — fails if a target path exists):
  work/experiments_phase3/c2_supervision_c3_rescore/<run_id>/
    per_threshold_metrics.csv   pooled metrics + predicted-positive-fraction
    per_cell_iou.csv            per-cell IoU/tp/fp/fn per threshold per target
    summary.json                provenance + per-target best rows + curves
  work/experiments_phase3/c2_supervision_c3_rescore/C3_RESCORE_SUMMARY.csv
  work/experiments_phase3/c2_supervision_c3_rescore/summary.json
  (and copies at benchmarks/spartinashift/v1_benchmark/phase2/
   C3_SOFT_RESCORE_SUMMARY.{csv,json} for Git — non-work paths)

The C2 harness, its run directories and everything under
work/experiments_phase3/c2_supervision/ are treated READ-ONLY.

Usage:
  python rescore_c2_soft_c3.py [--date YYYYMMDD] [--seeds 42,17,2026]
  CUDA_VISIBLE_DEVICES=4 required (GPU 0 forbidden; GPU 7 shared).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[3]
VB = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(VB))
sys.path.insert(0, str(REPO / "src"))

import dataset as ds  # noqa: E402
import phase3_fixed_holdout_scaling as fhs  # noqa: E402
import phase5_c2_supervision as p5  # noqa: E402  (READ-ONLY reuse: adapters,
#                                   supervision_maps, universe, frozen grid)
import pilot_data as pd_  # noqa: E402
from dataset import apply_normalization, compute_band_statistics  # noqa: E402
from evaluate import per_cell_metrics  # noqa: E402
from models import make_model  # noqa: E402
from phase2_controlled_learning import split_checksum  # noqa: E402
from train import pad_to_size  # noqa: E402

C2_DIR = REPO / "work/experiments_phase3/c2_supervision"          # read-only
OUT_ROOT = REPO / "work/experiments_phase3/c2_supervision_c3_rescore"
BENCH_OUT = VB / "phase2"

VARIANT = "C2_soft"
SEEDS = [42, 17, 2026]
# extended grid 0.05-0.70 step 0.05 already CONTAINS the frozen 0.30-0.70
# grid (p5.THRS); the union is explicit for the audit trail.
FROZEN_GRID = list(p5.THRS)                       # 0.30 ... 0.70 (frozen)
EXTENDED_GRID = [round(0.05 * i, 2) for i in range(1, 15)]  # 0.05 ... 0.70
THRESHOLDS = sorted(set(EXTENDED_GRID) | set(FROZEN_GRID))
CONSENSUS_T = 5.0 / 9.0   # 9-source consensus: soft target >= 5/9
PRIMARY = "cmsa2020_binary"
SECONDARY = "consensus_t5of9_diagnostic"
NOTE = ("inference-only re-scoring; no training. C2 harness, its run dirs "
        "and work/experiments_phase3/c2_supervision/ are read-only.")
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"


def git_commit() -> tuple[str, str]:
    try:
        full = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO)).decode().strip()
        short = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO)).decode().strip()
        return full, short
    except Exception:
        return "unknown", "unknown"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def refuse_existing(path: Path) -> None:
    if path.exists():
        raise SystemExit(f"REFUSING to overwrite existing path: {path}")


def env_versions() -> dict:
    import segmentation_models_pytorch
    return {"torch": torch.__version__,
            "cuda_available": torch.cuda.is_available(),
            "gpu_name": (torch.cuda.get_device_name(0)
                         if torch.cuda.is_available() else None),
            "segmentation_models_pytorch":
                segmentation_models_pytorch.__version__,
            "numpy": np.__version__}


def pooled(tp: int, fp: int, fn: int) -> dict:
    d_iou, d_f1 = tp + fp + fn, 2 * tp + fp + fn
    d_p, d_r = tp + fp, tp + fn
    return {"iou": tp / d_iou if d_iou else None,
            "f1": 2 * tp / d_f1 if d_f1 else None,
            "precision": tp / d_p if d_p else None,
            "recall": tp / d_r if d_r else None}


def rescore_seed(seed: int, date_tag: str, commit_full: str,
                 commit_short: str) -> tuple[dict, list[dict]]:
    run_id = f"C3_rescore_{VARIANT}_s{seed}_{date_tag}"
    run_dir = OUT_ROOT / run_id
    refuse_existing(run_dir)

    ckpt_path = C2_DIR / f"{VARIANT}_s{seed}" / "ckpt.pt"
    orig_sum_path = C2_DIR / f"{VARIANT}_s{seed}" / "summary.json"
    if not ckpt_path.exists():
        raise SystemExit(f"missing checkpoint: {ckpt_path}")
    orig = json.load(open(orig_sum_path))
    assert orig["variant"] == VARIANT and orig["seed"] == seed
    t0 = time.time()

    # ---- rebuild the eval pipeline EXACTLY as the harness does ----
    universe, pos_items, pilot_items, val_pos_items = p5.build_universe_cached()
    doc = fhs.freeze_holdout(universe, val_pos_items)
    assert doc["freeze_sha256"] == orig["freeze_sha256"], \
        "holdout freeze changed vs C2 run"
    holdout = set(doc["holdout_cells"])
    assert sorted(holdout) == orig["holdout_cells"], "holdout cells differ"
    all_items = pos_items + pilot_items
    tr_items = [i for i in all_items if i["cell_id"] not in holdout]
    hold_items = [i for i in all_items if i["cell_id"] in holdout]

    d_ck = fhs.dataset_checksum(tr_items)
    s_ck = split_checksum(tr_items)
    assert d_ck == orig["config_provenance"]["dataset_checksum"], \
        "dataset checksum differs from C2 run"
    assert s_ck == orig["config_provenance"]["split_checksum"], \
        "split checksum differs from C2 run"

    from dataset import analysis_grid_for_cell

    def grid_of(it):
        return (pd_.pilot_analysis_grid_for_cell(it["cell_id"])
                if it["product_id"].startswith("P83_")
                else analysis_grid_for_cell(it["cell_id"]))

    samples = [pd_.unified_load_sample(i["cell_id"], i["product_id"],
                                       i["source_key"], i["region"])
               for i in tr_items]
    stats = compute_band_statistics(samples)   # identical train-pool-only stats
    H = W = 0
    for it in tr_items + hold_items + val_pos_items:
        g = grid_of(it)
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32
    n_ch = samples[0].x.shape[0]
    del samples

    # ---- strict checkpoint load (single head, as trained for C2_soft) ----
    model = make_model("unet", n_ch, seed).to(DEVICE)
    sd = torch.load(ckpt_path, map_location="cpu")
    assert set(sd.keys()) == {"state_dict"}, f"unexpected ckpt keys: {sd.keys()}"
    model.load_state_dict(sd["state_dict"], strict=True)
    model.eval()

    # ---- verification sweep on the P2 positive val cells (frozen grid) ----
    # reproduces orig["best_val_poscell_iou"] = max over the frozen grid;
    # a mismatch would mean the rebuilt pipeline is not the harness pipeline.
    val_iou = {t: [] for t in FROZEN_GRID}
    with torch.no_grad():
        for it in val_pos_items:
            s = pd_.unified_load_sample(it["cell_id"], it["product_id"],
                                        it["source_key"], it["region"])
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            y = s.label.astype(np.float32)
            y[s.label == 255] = -1.0
            h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
            w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
            xt, yt, vt = pad_to_size(
                torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                torch.from_numpy(s.eval_mask.astype(np.float32)), h, w)
            logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]
            mask = s.eval_mask & (s.label != 255)
            if mask.sum() and ((s.label == 1) & mask).any():
                for t in FROZEN_GRID:
                    val_iou[t].append(
                        per_cell_metrics(prob, s.label.astype(int),
                                         mask, float(t))["iou"])
    val_mean = {t: float(np.mean(v)) for t, v in val_iou.items() if v}
    val_reproduced = max(val_mean.values()) if val_mean else None
    val_diff = (abs(val_reproduced - orig["best_val_poscell_iou"])
                if val_reproduced is not None else None)
    if val_diff is None or val_diff > 1e-5:
        raise SystemExit(
            f"val sweep does not reproduce the C2 run "
            f"(reproduced={val_reproduced}, recorded="
            f"{orig['best_val_poscell_iou']}) — pipeline rebuild mismatch")

    # ---- holdout inference (once per item) + dual-target scoring ----
    # per item: (cell_id, prob, primary[label,mask], secondary[cons,mask])
    preds = []
    with torch.no_grad():
        for it in hold_items:
            s = pd_.unified_load_sample(it["cell_id"], it["product_id"],
                                        it["source_key"], it["region"])
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            y = s.label.astype(np.float32)
            y[s.label == 255] = -1.0
            h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
            w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
            xt, yt, vt = pad_to_size(
                torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                torch.from_numpy(s.eval_mask.astype(np.float32)), h, w)
            logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]

            # PRIMARY: CMSA_2020 binary — identical to the harness protocol
            lab = s.label
            mask_p = s.eval_mask & (s.label != 255)
            has_p = bool(mask_p.sum() and ((lab == 1) & mask_p).any())

            # SECONDARY DIAGNOSTIC: 9-source consensus t >= 5/9 where defined
            sm = p5.supervision_maps(it["cell_id"])
            cons = (sm["soft"] >= CONSENSUS_T) & sm["soft_valid"]
            mask_c = sm["soft_valid"] & s.valid   # EO-valid & consensus-defined
            has_c = bool(mask_c.sum() and (cons & mask_c).any())
            if has_p or has_c:
                preds.append((it["cell_id"], prob, lab.astype(int), mask_p,
                              has_p, cons.astype(int), mask_c, has_c))

    # score every threshold x every target, pooled (tp/fp/fn summed over
    # cells — same convention as the harness) + predicted-positive-fraction
    curves = {PRIMARY: [], SECONDARY: []}
    per_cell_rows = []
    ti = {PRIMARY: (2, 3, 4), SECONDARY: (5, 6, 7)}  # idx in preds tuple
    for target in (PRIMARY, SECONDARY):
        li, mi, hi = ti[target]
        for thr in THRESHOLDS:
            tp = fp = fn = 0
            n_px = 0
            n_pred_pos = 0
            n_cells = 0
            for cell_id, prob, lab, mask, has, cons, mask_c, has_c in preds:
                if not has:
                    continue
                y = lab if target == PRIMARY else cons
                m = mask if target == PRIMARY else mask_c
                mc = per_cell_metrics(prob, y, m, float(thr))
                tp += mc["tp"]; fp += mc["fp"]; fn += mc["fn"]
                n_px += int(m.sum())
                n_pred_pos += int(((prob >= thr) & m).sum())
                n_cells += 1
                per_cell_rows.append({
                    "run_id": run_id, "seed": seed, "target": target,
                    "cell_id": cell_id, "threshold": thr,
                    "iou": mc["iou"], "tp": mc["tp"], "fp": mc["fp"],
                    "fn": mc["fn"]})
            pm = pooled(tp, fp, fn)
            curves[target].append({
                "threshold": thr,
                "is_frozen_grid_point": thr in FROZEN_GRID,
                "iou_pooled": pm["iou"], "f1_pooled": pm["f1"],
                "precision_pooled": pm["precision"],
                "recall_pooled": pm["recall"],
                "tp": tp, "fp": fp, "fn": fn,
                "ppf_pooled": (n_pred_pos / n_px) if n_px else None,
                "n_cells": n_cells, "n_eval_px": n_px})

    best = {}
    for target in (PRIMARY, SECONDARY):
        scored = [r for r in curves[target] if r["iou_pooled"] is not None]
        b = max(scored, key=lambda r: r["iou_pooled"]) if scored else None
        best[target] = ({"best_threshold": b["threshold"],
                         "best_iou_pooled": b["iou_pooled"],
                         "best_f1_pooled": b["f1_pooled"],
                         "best_precision_pooled": b["precision_pooled"],
                         "best_recall_pooled": b["recall_pooled"],
                         "best_ppf_pooled": b["ppf_pooled"]}
                        if b else {"best_threshold": None,
                                   "best_iou_pooled": None})

    ck_sha = sha256_file(ckpt_path)
    summary = {
        "run_id": run_id, "stage": "phase5_c3_soft_rescore",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "note": NOTE,
        "seed": seed, "variant": VARIANT,
        "checkpoint_path": str(ckpt_path.relative_to(REPO)),
        "checkpoint_sha256": ck_sha,
        "git_commit": commit_full, "git_commit_short": commit_short,
        "task": fhs.TASK, "source_key": fhs.SOURCE_KEY,
        "freeze_sha256": doc["freeze_sha256"],
        "dataset_checksum": d_ck, "split_checksum": s_ck,
        "checksums_verified_vs_c2_run": True,
        "holdout_cells": sorted(holdout), "n_holdout_items": len(hold_items),
        "val_thr_frozen_orig": orig["val_thr_frozen"],
        "best_val_poscell_iou_orig": orig["best_val_poscell_iou"],
        "best_val_poscell_iou_reproduced": val_reproduced,
        "val_reproduction_max_abs_diff": val_diff,
        "threshold_grid": {"extended": EXTENDED_GRID,
                           "frozen_subset": FROZEN_GRID,
                           "used": THRESHOLDS},
        "primary_target":
            "CMSA_2020 binary eval label (harness protocol, primary)",
        "secondary_target":
            "9-source consensus soft>=5/9 where soft_valid & EO-valid — "
            "DIAGNOSTIC reference only; CMSA_2020 remains the primary eval "
            "label",
        "device": DEVICE,
        "gpu_visibility": "CUDA_VISIBLE_DEVICES=4",
        "env": env_versions(),
        "wall_sec": round(time.time() - t0, 1),
        "results": {k: {"best": best[k], "curve": curves[k]}
                    for k in (PRIMARY, SECONDARY)},
    }

    # ---- write outputs (never overwrite) ----
    run_dir.mkdir(parents=True)
    thr_csv = run_dir / "per_threshold_metrics.csv"
    refuse_existing(thr_csv)
    with open(thr_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "seed", "target", "threshold", "is_frozen_grid_point",
            "iou_pooled", "f1_pooled", "precision_pooled", "recall_pooled",
            "ppf_pooled", "tp", "fp", "fn", "n_cells", "n_eval_px"])
        w.writeheader()
        for target in (PRIMARY, SECONDARY):
            for r in curves[target]:
                w.writerow({"seed": seed, "target": target, **r})
    cell_csv = run_dir / "per_cell_iou.csv"
    refuse_existing(cell_csv)
    with open(cell_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "run_id", "seed", "target", "cell_id", "threshold",
            "iou", "tp", "fp", "fn"])
        w.writeheader()
        w.writerows(per_cell_rows)
    run_json = run_dir / "summary.json"
    refuse_existing(run_json)
    json.dump(summary, open(run_json, "w"), indent=1)
    print(f"[{run_id}] primary best IoU {best[PRIMARY]['best_iou_pooled']:.4f} "
          f"@ thr {best[PRIMARY]['best_threshold']} | consensus best IoU "
          f"{best[SECONDARY]['best_iou_pooled']:.4f} "
          f"@ thr {best[SECONDARY]['best_threshold']} "
          f"({round(time.time() - t0, 1)}s)", flush=True)

    # flat rows for the global summary CSV
    flat = []
    for target in (PRIMARY, SECONDARY):
        for r in curves[target]:
            flat.append({"run_id": run_id, "seed": seed, "target": target,
                         **{k: r[k] for k in r}})
    return summary, flat


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.now(timezone.utc)
                    .strftime("%Y%m%d"))
    ap.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    a = ap.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA not available")
    assert "CUDA_VISIBLE_DEVICES" in __import__("os").environ, \
        "set CUDA_VISIBLE_DEVICES=4"
    commit_full, commit_short = git_commit()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    summaries, all_flat = [], []
    for seed in [int(x) for x in a.seeds.split(",")]:
        s, flat = rescore_seed(seed, a.date, commit_full, commit_short)
        summaries.append(s)
        all_flat.extend(flat)

    glob_csv = OUT_ROOT / "C3_RESCORE_SUMMARY.csv"
    glob_json = OUT_ROOT / "summary.json"
    bench_csv = BENCH_OUT / "C3_SOFT_RESCORE_SUMMARY.csv"
    bench_json = BENCH_OUT / "C3_SOFT_RESCORE_SUMMARY.json"
    for p in (glob_csv, glob_json, bench_csv, bench_json):
        refuse_existing(p)

    with open(glob_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_flat[0].keys()))
        w.writeheader()
        w.writerows(all_flat)

    global_doc = {
        "stage": "phase5_c3_soft_rescore",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "note": NOTE,
        "git_commit": commit_full, "git_commit_short": commit_short,
        "gpu_visibility": "CUDA_VISIBLE_DEVICES=4",
        "env": env_versions(),
        "threshold_grid": {"extended": EXTENDED_GRID,
                           "frozen_subset": FROZEN_GRID,
                           "used": THRESHOLDS},
        "primary_target":
            "CMSA_2020 binary eval label (harness protocol, primary)",
        "secondary_target":
            "9-source consensus soft>=5/9 where soft_valid & EO-valid — "
            "DIAGNOSTIC reference only",
        "checkpoints": [{"seed": s["seed"],
                         "path": s["checkpoint_path"],
                         "sha256": s["checkpoint_sha256"]}
                        for s in summaries],
        "runs": [{k: s[k] for k in
                  ("run_id", "seed", "generated_utc", "freeze_sha256",
                   "val_thr_frozen_orig", "best_val_poscell_iou_orig",
                   "best_val_poscell_iou_reproduced", "holdout_cells",
                   "results")} for s in summaries],
        "summary_files": {
            "csv_work": str(glob_csv.relative_to(REPO)),
            "json_work": str(glob_json.relative_to(REPO)),
            "csv_bench": str(bench_csv.relative_to(REPO)),
            "json_bench": str(bench_json.relative_to(REPO))},
    }
    json.dump(global_doc, open(glob_json, "w"), indent=1)
    json.dump(global_doc, open(bench_json, "w"), indent=1)
    with open(bench_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_flat[0].keys()))
        w.writeheader()
        w.writerows(all_flat)

    for s in summaries:
        for tgt in (PRIMARY, SECONDARY):
            b = s["results"][tgt]["best"]
            print(f"{s['run_id']} {tgt}: IoU={b['best_iou_pooled']:.4f} "
                  f"thr={b['best_threshold']} ppf={b.get('best_ppf_pooled')}")
    print("wrote", glob_csv)
    print("wrote", glob_json)
    print("wrote", bench_csv)
    print("wrote", bench_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
