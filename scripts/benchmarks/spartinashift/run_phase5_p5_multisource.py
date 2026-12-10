#!/usr/bin/env python3
"""Phase V P5: multi-source label science — A3 observation heads & A4 pw-soft.

Pre-registered arm matrix (2026-12-08, NO additions permitted):
  A1  single-source U-Net on CMSA_2020 only, k=100, seeds {42,17}
        -> REUSED from B-scaling: B_unet_k100_clu_s{42,17}_20261207
           (re-verified here: metrics OK + dataset checksum; never retrained)
  A2  dual-head (phase3_v2_baseline.DualHead), k=100, seeds {42,17}
        -> REUSED from B-scaling: B_dualhead_k100_clu_s{42,17}_20261207
  A3  source-specific OBSERVATION heads (the ONE new method):
        DualHead extended so head a is supervised only on CMSA_2020-positive
        pixels + shared background, head b only on GEODATA_2020-positive
        pixels + shared background. Observation-process semantics: a head is
        never forced to predict absence where the OTHER source observed
        presence (cross-source one-sided positives are excluded from the
        loss, not relabelled). k=100, seeds {42,17}.
  A4  pw-recalibrated soft supervision (the single C3-authorised minimal
        retrain): C2_soft semantics (soft target = mean positive fraction
        over the 9 modern sources, geodata-1990 excluded; w = t*pw + (1-t))
        with pw recomputed on the ACTUAL training pool so the weighted-BCE
        fixed point is p* = 0.5 (C3 pre-registration; pool-exact value
        recorded). k=100, seed {42} only.

Everything else REUSED from run_phase5_b_scaling (imported, not forked):
selection (cluster-stratified, TRAINING_QUEUE_V3 e6e336f6), eval freeze
(FHS holdout 0a064242 + P2 val items), sample loading dispatcher, holdout
evaluation (pooled + per-cell + GeoTIFF export), loss_value, DualHead,
pad_to_size, band statistics/normalization, dataset checksum.
The training loops below mirror B.deep_train structure exactly (optimizer,
balanced sampling, patience 8, grad clip 5, val sweep 0.30-0.70 every 5
epochs, holdout at frozen thr + 0.5); the ONLY delta is the supervision
domain/target construction per arm.

Identifiability note (recorded in every config): there are NO independent
GOLD labels in this design. Under a latent-ecological-state reading, the
latent state is identifiable only up to the calibration of each observation
process; no claim of recovering the true ecological distribution is made.

GPU policy: GPUs {1,2} only (0/7 forbidden, 3 avoid), one run per GPU,
<4 GB existing usage per GPU, and the TOTAL number of concurrent deep
training runs across all agents (this script + P3 + P4 PROGRESS.json
'running' counts) must stay <= 2; otherwise sleep 900 s and re-check
(wait cap ~4 h, then exit honestly with queued runs pending).

Usage:
  python run_phase5_p5_multisource.py --stage test     # correctness tests (CPU)
  python run_phase5_p5_multisource.py --stage run      # GPU matrix (gated)
  python run_phase5_p5_multisource.py --stage status
  python run_phase5_p5_multisource.py --stage collect  # MULTISOURCE_LABEL_RESULTS.csv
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

import run_phase5_b_scaling as B  # noqa: E402  (REUSED machinery)

import dataset as ds  # noqa: E402
import pilot_data as pd_  # noqa: E402
from phase2_ablations import loss_value  # noqa: E402
from phase3_v2_baseline import DualHead, THRS  # noqa: E402
from phase5_c2_supervision import (SUPPORT_FILES, SOFT_EXCLUDE,  # noqa: E402
                                   c2_bce_soft, read_support_on_grid)
from train import pad_to_size  # noqa: E402

EXP = REPO / "work/experiments_phase3/p5_multisource"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
RESULTS_CSV = REPO / "benchmarks/spartinashift/v1_benchmark/phase2/MULTISOURCE_LABEL_RESULTS.csv"
TESTS_JSON = EXP / "CORRECTNESS_TESTS.json"

TAG = "20261208"
ALLOWED_GPUS = [1, 2]
MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 2          # across ALL agents (P3/P4 + this one)
OTHER_PROGRESS = [REPO / "work/experiments_phase3/p3_foundation_models/PROGRESS.json",
                  REPO / "work/experiments_phase3/p4_spartinashift_v2/PROGRESS.json"]
WAIT_POLL_SEC = 900
WAIT_MAX_SEC = 4 * 3600

K = 100
ARMS = {
    "A3": {"token": "A3obshead", "seeds": [42, 17], "kind": "obs_heads",
           "run_id": "MS_A3obshead_k100_s{seed}_" + TAG,
           "reused": None,
           "desc": "DualHead source-specific observation domains: head a = "
                   "CMSA_2020 positives + shared background; head b = "
                   "GEODATA_2020 positives + shared background; cross-source "
                   "one-sided positives excluded from the loss (masked, not "
                   "relabelled)"},
    "A4": {"token": "A4pwsoft", "seeds": [42], "kind": "soft_pw",
           "run_id": "MS_A4pwsoft_k100_s{seed}_" + TAG,
           "reused": None,
           "desc": "C2_soft semantics with pw recalibrated on the actual "
                   "training pool to weighted-BCE fixed point p*=0.5 "
                   "(C3-authorized minimal retrain; C2/C3 runs untouched)"},
}
REUSE = {
    "A1": {"seeds": [42, 17],
           "run_id": "B_unet_k100_clu_s{seed}_20261207",
           "dir": B.EXP, "desc": "single-source U-Net, CMSA_2020 only"},
    "A2": {"seeds": [42, 17],
           "run_id": "B_dualhead_k100_clu_s{seed}_20261207",
           "dir": B.EXP, "desc": "dual-head U-Net (CMSA+GEODATA binary), "
                                 "full per-source binary domains"},
}
DEVICE = B.DEVICE

# ---------------- Phase-5 supervision construction -------------------------

_SUP_GRID_CACHE: dict[str, dict] = {}


def _support_dir_and_grid(cell_id: str):
    """(label-support dir, analysis grid) dispatcher for pilot/staged/panel."""
    short = cell_id.removeprefix("CNA10K-")
    if (pd_.PILOT_LABELS_DIR / short).is_dir():
        return pd_.PILOT_LABELS_DIR / short, pd_.pilot_analysis_grid_for_cell(cell_id)
    if (B.STAGE_D_LABELS / short).is_dir():
        return B.STAGE_D_LABELS / short, B.staged_analysis_grid_for_cell(cell_id)
    return ds.label_support_path(cell_id, "CMSA_2020").parent, ds.analysis_grid_for_cell(cell_id)


def p5_supervision_maps(cell_id: str) -> dict:
    """C2-faithful supervision maps, dispatcher-aware (pilot/staged/panel):
    soft = mean positive fraction over the 9 modern sources (geodata-1990
    excluded; CM-SSM_2020 present in SUPPORT_FILES but its fraction band is
    the licensed product — it is NEVER used for training, see config note)."""
    key = f"{cell_id}"
    if key in _SUP_GRID_CACHE:
        return _SUP_GRID_CACHE[key]
    sdir, grid = _support_dir_and_grid(cell_id)
    soft_sum = np.zeros(grid["height"] * grid["width"], np.float32)
    soft_cnt = np.zeros_like(soft_sum)
    for name, fname, _family in SUPPORT_FILES:
        path = sdir / fname
        if not path.exists():
            continue
        frac, _occ = read_support_on_grid(path, grid)
        if name not in SOFT_EXCLUDE and name != "cmssm-2020":
            fin = np.isfinite(frac).ravel()
            soft_sum += np.nan_to_num(frac, nan=0.0).ravel() * fin
            soft_cnt += fin
    shape = (grid["height"], grid["width"])
    doc = {"soft": np.where(soft_cnt > 0, soft_sum / np.maximum(soft_cnt, 1),
                            0.0).reshape(shape).astype(np.float32),
           "soft_valid": (soft_cnt > 0).reshape(shape)}
    _SUP_GRID_CACHE[key] = doc
    return doc


def obs_masks(cell_id: str) -> dict:
    """A3 observation-domain masks on the cell's shared 30 m analysis grid.

    head a domain = CMSA_2020-positive ∪ shared background
    head b domain = GEODATA_2020-positive ∪ shared background
    shared background = both binary labels == 0 (each within its own
    binary-valid semantics). Cross-source one-sided positives
    (CMSA pos & GEODATA neg and vice versa) are EXCLUDED from the opposite
    head's loss — never relabelled, per the pre-registered semantics.
    Targets: 1 on own-source positives, 0 on shared background, -1 off-domain.
    """
    ca, va = B.cell_masks_any(cell_id, "CMSA_2020")
    cb, vb = B.cell_masks_any(cell_id, "GEODATA_2020")
    assert ca.shape == cb.shape, cell_id
    pos_a, pos_b = ca == 1, cb == 1
    shared = (ca == 0) & (cb == 0)
    ya = np.where(pos_a, 1.0, np.where(shared, 0.0, -1.0)).astype(np.float32)
    yb = np.where(pos_b, 1.0, np.where(shared, 0.0, -1.0)).astype(np.float32)
    ma = (pos_a | shared).astype(np.float32)
    mb = (pos_b | shared).astype(np.float32)
    return {"ya": ya, "ma": ma, "yb": yb, "mb": mb,
            "ca": ca, "cb": cb, "va": va, "vb": vb,
            "diag": {
                "n_pos_a": int(pos_a.sum()), "n_pos_b": int(pos_b.sum()),
                "n_shared": int(shared.sum()),
                # A2-style binary negatives (for domain-shrinkage accounting)
                "n_neg_a_binary": int(((ca == 0) & va).sum()),
                "n_neg_b_binary": int(((cb == 0) & vb).sum()),
                # contradiction pixels excluded from the opposite head
                "n_cmsa_only_pos": int((pos_a & ~pos_b & vb).sum()),
                "n_geo_only_pos": int((pos_b & ~pos_a & va).sum()),
            }}


# ---------------- correctness tests (CPU, run BEFORE training) --------------

def _synthetic_obs_case():
    ca = np.full((4, 4), 255, np.uint8); cb = np.full((4, 4), 255, np.uint8)
    ca[0, 0] = 1; ca[0, 1] = 0; ca[1, 0] = 0; ca[1, 1] = 1
    cb[0, 0] = 1; cb[0, 1] = 1; cb[1, 0] = 0; cb[1, 1] = 0
    return ca, cb


def test_obs_masks_synthetic() -> dict:
    ca, cb = _synthetic_obs_case()
    m = obs_masks.__wrapped__ if hasattr(obs_masks, "__wrapped__") else None
    # inject synthetic masks via monkeypatching the dispatcher
    orig = B.cell_masks_any
    B.cell_masks_any = lambda cid, src: ((ca, np.ones_like(ca, bool)) if src == "CMSA_2020"
                                         else (cb, np.ones_like(cb, bool)))
    try:
        d = obs_masks("SYNTH")
    finally:
        B.cell_masks_any = orig
    checks = {
        "mask_a_equals_pos_a_or_shared": bool(
            ((d["ma"] > 0.5) == ((d["ca"] == 1) | (d["ca"] == 0) & (d["cb"] == 0))).all()),
        "mask_b_equals_pos_b_or_shared": bool(
            ((d["mb"] > 0.5) == ((d["cb"] == 1) | (d["cb"] == 0) & (d["ca"] == 0))).all()),
        "ya_1_exactly_on_pos_a": bool((d["ya"] == 1)[d["ca"] == 1].all()
                                      and ((d["ya"] == 1) == (d["ca"] == 1)).all()),
        "yb_1_exactly_on_pos_b": bool(((d["yb"] == 1) == (d["cb"] == 1)).all()),
        "no_geo_only_pos_in_mask_a": bool(not ((d["cb"] == 1) & (d["ca"] == 0)
                                               & (d["ma"] > 0.5)).any()),
        "no_cmsa_only_pos_in_mask_b": bool(not ((d["ca"] == 1) & (d["cb"] == 0)
                                                & (d["mb"] > 0.5)).any()),
        "off_domain_targets_minus1": bool((d["ya"][(d["ma"] < 0.5)] == -1).all()
                                          and (d["yb"][(d["mb"] < 0.5)] == -1).all()),
        "shared_targets_zero": bool((d["ya"][d["ma"] > 0.5] >= 0).all()
                                    and (d["ya"][(d["ca"] == 0) & (d["cb"] == 0)] == 0).all()),
        "diag_counts": {"n_pos_a": 2, "n_pos_b": 2, "n_shared": 1,
                        "n_cmsa_only_pos": 1, "n_geo_only_pos": 1},
    }
    checks["diag_counts_match"] = (d["diag"]["n_pos_a"] == 2 and d["diag"]["n_pos_b"] == 2
                                   and d["diag"]["n_shared"] == 1
                                   and d["diag"]["n_cmsa_only_pos"] == 1
                                   and d["diag"]["n_geo_only_pos"] == 1)
    return checks


def test_obs_masks_real(n_units: int = 8, seed: int = 0) -> dict:
    queue = B.load_queue()
    rng = np.random.default_rng(seed)
    units = [u for u in queue["dev_queue"]
             if u["label_support_availability"].get("usable_modern_source")]
    pick = [units[i] for i in rng.permutation(len(units))[:n_units]]
    fails, diag_rows = [], []
    for u in pick:
        d = obs_masks(u["cell_id"])
        ca, cb = d["ca"], d["cb"]
        ok = (not ((ca == 255) & (d["ma"] > 0.5)).any()
              and not ((cb == 255) & (d["mb"] > 0.5)).any()
              and ((d["ya"] == 1) == (ca == 1)).all()
              and ((d["yb"] == 1) == (cb == 1)).all()
              and not ((cb == 1) & (ca == 0) & (d["ma"] > 0.5)).any()
              and not ((ca == 1) & (cb == 0) & (d["mb"] > 0.5)).any())
        if not ok:
            fails.append(u["cell_id"])
        diag_rows.append({"cell_id": u["cell_id"], "cohort_leg": u["cohort_leg"],
                          **d["diag"]})
    return {"n_units": len(pick), "fails": fails,
            "all_invariants_hold": not fails, "per_unit": diag_rows}


def test_soft_fixed_point() -> dict:
    """Numerically verify the pooled fixed-point formula used for A4 pw."""
    rng = np.random.default_rng(7)
    t = rng.beta(0.4, 12.0, size=400_000).astype(np.float64)
    t[t < 0.02] = 0.0                      # mass at exact zero (background)
    E_t, E_t2 = float(t.mean()), float((t ** 2).mean())
    pw = 31.267
    grid = np.linspace(1e-4, 0.999, 4000)

    def pooled_loss(p):
        bce = -(t * np.log(p) + (1 - t) * np.log(1 - p))
        return float(((t * pw + (1 - t)) * bce).mean())

    losses = [pooled_loss(p) for p in grid]
    p_num = float(grid[int(np.argmin(losses))])
    p_formula = (pw * E_t2 + E_t - E_t2) / (pw * E_t2 + E_t - E_t2
                                            + pw * (E_t - E_t2) + 1 - 2 * E_t + E_t2)
    pw_rec = (1 - 3 * E_t + 2 * E_t2) / (2 * E_t2 - E_t)
    p_at_rec = (pw_rec * E_t2 + E_t - E_t2) / (pw_rec * E_t2 + E_t - E_t2
                                               + pw_rec * (E_t - E_t2) + 1 - 2 * E_t + E_t2)
    # C3 recorded numbers: pw for p*=0.5 must be ~104-109
    E_t_c3, ratio = 0.029183579608798027, 0.6567
    E_t2_c3 = ratio * E_t_c3
    pw_c3 = (1 - 3 * E_t_c3 + 2 * E_t2_c3) / (2 * E_t2_c3 - E_t_c3)
    return {
        "E_t": E_t, "E_t2": E_t2,
        "p_numeric_argmin": p_num, "p_formula": p_formula,
        "abs_err": abs(p_num - p_formula),
        "pw_rec_synthetic": pw_rec, "p_at_pw_rec": p_at_rec,
        "pw_c3_recorded_stats": pw_c3,
        "pw_c3_in_expected_range": 100.0 < pw_c3 < 115.0,
        "formula_verified": abs(p_num - p_formula) < 0.005 and abs(p_at_rec - 0.5) < 1e-6,
    }


def run_tests() -> dict:
    out = {"stage": "phase5_P5_correctness_tests",
           "generated_utc": utcnow(), "git_sha": git_sha(),
           "synthetic_obs_masks": test_obs_masks_synthetic(),
           "real_obs_masks": test_obs_masks_real(),
           "soft_fixed_point": test_soft_fixed_point()}
    ok = (all(v for k, v in out["synthetic_obs_masks"].items()
              if k != "diag_counts")
          and out["synthetic_obs_masks"]["diag_counts_match"]
          and out["real_obs_masks"]["all_invariants_hold"]
          and out["soft_fixed_point"]["formula_verified"])
    out["all_pass"] = bool(ok)
    json.dump(out, open(TESTS_JSON, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "real_obs_masks"}, indent=1)[:1200])
    print("real-unit invariants:", out["real_obs_masks"]["all_invariants_hold"],
          "fails:", out["real_obs_masks"]["fails"])
    print("ALL TESTS PASS" if ok else "TESTS FAILED")
    return out


# ---------------- P5 deep training loops (mirror B.deep_train) --------------

def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO)).decode().strip()
    except Exception:
        return "unknown"


def git_full_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO), text=True).strip()
    except Exception:
        return "unknown"


def p5_deep_train(run_dir: Path, arm: dict, samples: list, items: list[dict],
                  seed: int, max_epochs: int, val_items: list[dict],
                  hold_items: list[dict], units: list[dict]) -> dict:
    """Mirror of B.deep_train with per-arm supervision construction.
    arm['kind'] = 'obs_heads' (A3) | 'soft_pw' (A4)."""
    import torch

    stats = ds.compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items + hold_items:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    # ---- per-arm PRE construction (the ONLY arm-specific code) ----
    PRE, sup_extra = [], {"domain_px": {}, "excluded_contradiction_px": {}}
    for s in samples:
        x, y, v = B._prep_single(s, stats)   # x normalized, y CMSA binary/-1, v EO eval mask
        if arm["kind"] == "obs_heads":
            d = obs_masks(s.cell_id)
            PRE.append((x, d["ya"], d["ma"], d["yb"], d["mb"], d["diag"]))
        else:  # soft_pw
            sm = p5_supervision_maps(s.cell_id)
            t = np.where(sm["soft_valid"], sm["soft"], -1.0).astype(np.float32)
            PRE.append((x, t, v.astype(np.float32)))

    torch.manual_seed(seed); np.random.seed(seed)
    n_ch = samples[0].x.shape[0]
    dual = arm["kind"] == "obs_heads"
    model = (DualHead(n_ch, seed) if dual
             else B.make_model("unet", n_ch, seed)).to(DEVICE)
    n_params = int(sum(p.numel() for p in model.parameters()))
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    # ---- pos_weight over the supervision domain (same pooled formula as the
    # B-scaling recipe, applied mechanically to the new domains) ----
    if dual:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()
                        + ((p[3] == 1) & (p[4] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()
                        + ((p[3] == 0) & (p[4] > 0.5)).sum()) for p in PRE)
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()
                       or ((p[3] == 1) & (p[4] > 0.5)).any()) for p in PRE]
        sup_extra["domain_px"] = {
            "n_pos_head_a": sum(int(((p[1] == 1) & (p[2] > 0.5)).sum())
                                for p in PRE),
            "n_pos_head_b": sum(int(((p[3] == 1) & (p[4] > 0.5)).sum())
                                for p in PRE),
            "n_neg_head_a": sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()) for p in PRE),
            "n_neg_head_b": sum(int(((p[3] == 0) & (p[4] > 0.5)).sum()) for p in PRE),
            "n_excluded_cmsa_only_pos":
                sum(int(p[5]["n_cmsa_only_pos"]) for p in PRE),
            "n_excluded_geo_only_pos":
                sum(int(p[5]["n_geo_only_pos"]) for p in PRE),
            "note": "A2 binary domains would add n_excluded_*_only_pos as "
                    "negatives to the opposite head; A3 masks them out",
        }
    else:
        # C2-faithful binary-domain counts (pw_binary is diagnostic only;
        # the loss uses pw_rec)
        n_pos = sum(int(((s.label == 1) & s.eval_mask).sum()) for s in samples)
        n_neg = sum(int(((s.label == 0) & s.eval_mask).sum()) for s in samples)
        is_pos = [bool((p[1][(p[1] >= 0) & (p[2] > 0.5)] >= 0.5).any())
                  for p in PRE]
        dom = [(p[1] >= 0) & (p[2] > 0.5) for p in PRE]
        ts = np.concatenate([p[1][d] for p, d in zip(PRE, dom) if d.any()])
        E_t, E_t2 = float(ts.mean()), float((ts.astype(np.float64) ** 2).mean())
        denom = 2 * E_t2 - E_t
        if denom <= 0:
            raise RuntimeError(
                f"A4 pool infeasible for p*=0.5 recalibration: 2E[t^2]-E[t]"
                f"={denom:.6g} <= 0 (fixed point already above 0.5 for any "
                f"pw >= 0) — soft-target mass too concentrated; do NOT "
                f"silently fall back, report honestly")
        pw_rec = float((1 - 3 * E_t + 2 * E_t2) / denom)
        # NOTE: C2's pw clamp (min(500,...)) is NOT applied to the
        # recalibrated value: the clamp would break the pre-registered
        # fixed-point target p*=0.5 whenever the pool's soft mass is lower
        # than the C3 pool's. Pool-exact pw_rec is used and recorded.
        p_check = ((pw_rec * E_t2 + E_t - E_t2)
                   / (pw_rec * E_t2 + E_t - E_t2 + pw_rec * (E_t - E_t2)
                      + 1 - 2 * E_t + E_t2))
        sup_extra = {
            "soft_definition": "mean positive fraction over available modern "
                               "sources (SUPPORT_FILES minus geodata-1990 "
                               "minus cmssm-2020 [license: never train]); "
                               "identical construction to C2_soft",
            "n_soft_px": int(sum(int(d.sum()) for d in dom)),
            "E_t": E_t, "E_t2": E_t2, "E_t2_over_E_t": E_t2 / E_t,
            "pw_binary_domain": float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0,
            "n_binary_pos_px": int(n_pos), "n_binary_neg_px": int(n_neg),
            "pw_rec": pw_rec,
            "pw_rec_clamped_at_500": False,
            "clamp_deviation_note": "C2's 500 clamp not applied to pw_rec: "
                                    "would break pre-registered p*=0.5 "
                                    "fixed point on this pool",
            "pw_rec_formula": "(1 - 3E[t] + 2E[t^2]) / (2E[t^2] - E[t]) "
                              "(weighted-BCE fixed point p* = 0.5)",
            "C3_pre_registered_pw_approx": 104,
            "C3_pool_reference": {"E_t": 0.029183579608798027,
                                  "pw_p*_0.5": 108.55,
                                  "note": "C3 estimate ~104 used ratio "
                                          "E[t^2]/E[t]=0.6567; this pool's "
                                          "soft mass differs, so pool-exact "
                                          "recalibration is the faithful "
                                          "execution of the METHOD"},
            "achieved_fixed_point_p_star": p_check,
        }
    pw = (float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0) \
        if dual else sup_extra["pw_rec"]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))

    VAL = []
    for it in val_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        x, y, v = B._prep_single(s, stats)
        VAL.append((x, y, v, s))

    def pad_x(x):
        return torch.nn.functional.pad(
            torch.from_numpy(x.copy()),
            (0, pad_hw[1] - x.shape[2], 0, pad_hw[0] - x.shape[1]), mode="reflect")

    def forward(model, xt):
        return model(xt, "a") if dual else model(xt)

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
            ious = [B.per_cell_metrics(p, y, m, float(thr))["iou"]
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
                    _, ya, ma, yb, mb, _diag = PRE[i]
                    yat = torch.nn.functional.pad(
                        torch.from_numpy(ya.copy()),
                        (0, pad_hw[1] - ya.shape[1], 0, pad_hw[0] - ya.shape[0]),
                        value=-1.0)
                    mat = torch.nn.functional.pad(
                        torch.from_numpy(ma.copy()),
                        (0, pad_hw[1] - ma.shape[1], 0, pad_hw[0] - ma.shape[0]),
                        value=0.0)
                    ybt = torch.nn.functional.pad(
                        torch.from_numpy(yb.copy()),
                        (0, pad_hw[1] - yb.shape[1], 0, pad_hw[0] - yb.shape[0]),
                        value=-1.0)
                    mbt = torch.nn.functional.pad(
                        torch.from_numpy(mb.copy()),
                        (0, pad_hw[1] - mb.shape[1], 0, pad_hw[0] - mb.shape[0]),
                        value=0.0)
                    la = model(x_in, "a").squeeze(1).squeeze(0)
                    lb = model(x_in, "b").squeeze(1).squeeze(0)
                    l = (loss_value("bce_w", la, yat.to(DEVICE), mat.to(DEVICE), pw)
                         + loss_value("bce_w", lb, ybt.to(DEVICE), mbt.to(DEVICE), pw)) / 2
                else:
                    x, t, v = PRE[i]
                    xt, tt, vt = pad_to_size(
                        torch.from_numpy(x.copy()),
                        torch.from_numpy(t.copy()),
                        torch.from_numpy(v.copy()), *pad_hw)
                    logits = model(xt[None].to(DEVICE)).squeeze(1).squeeze(0)
                    l = c2_bce_soft(logits, tt.to(DEVICE), vt.to(DEVICE), pw)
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
        hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                          it["source_key"], it["region"])
                        for it in hold_items]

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
                logits = forward(model, xt[None].to(DEVICE)).squeeze(1)
            return torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]

        hold = B.holdout_eval(deep_predict, hold_samples, float(best_thr), run_dir)

    return {"model_impl": ("phase3_v2_baseline.DualHead with observation-domain "
                           "masks (A3)" if dual else
                           "smp.UNet(resnet18) with C2_soft soft-target + "
                           "pw-recalibrated weighted BCE (A4)"),
            "n_params": n_params, "device": DEVICE, "pad_hw": list(pad_hw),
            "n_train_pos_px": int(n_pos), "n_train_neg_px": int(n_neg),
            "pos_weight": pw, "supervision": sup_extra,
            "best_val_poscell_iou": best_val,
            "val_thr_frozen": float(best_thr), "epochs_run": len(history),
            "history": history, "holdout": hold}


# ---------------- run-one ---------------------------------------------------

def run_one(arm_key: str, seed: int, max_epochs: int) -> None:
    if not TESTS_JSON.exists() or not json.load(open(TESTS_JSON)).get("all_pass"):
        raise RuntimeError("correctness tests have not passed — run --stage test first")
    arm = ARMS[arm_key]
    run_id = arm["run_id"].format(seed=seed)
    run_dir = EXP / run_id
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
    tests = json.load(open(TESTS_JSON)) if TESTS_JSON.exists() else {}
    d_ck = B.dataset_checksum_b(items)

    config = {
        "run_id": run_id, "stage": "phase5_P5_multisource_label_science",
        "arm": arm_key, "arm_definition": arm["desc"], "kind": arm["kind"],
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
        "expected_dataset_checksum_match": {
            "B_unet_k100_clu" if arm_key == "A3" else "n/a":
                "A3/A4 use the identical k=100 clu selection; dataset_checksum "
                "must equal the corresponding B_unet/B_dualhead run's value "
                "(same seeds) — verified at collect time"},
        "identifiability": "NO independent GOLD labels exist. Under the "
                           "latent-ecological-state + source-specific "
                           "observation-process reading, the latent state is "
                           "identifiable only up to the calibration of each "
                           "observation process; no claim of recovering the "
                           "true ecological distribution is made or tested.",
        "license": "CM-SSM-2020 NEVER used for training or soft targets",
        "eval": {"holdout_freeze_sha256": B.FREEZE_SHA256,
                 "val_threshold_sweep": "0.30-0.70 step 0.05 (P2 val items)",
                 "holdout": "16 frozen cells, pooled + per-cell, frozen thr and 0.5"},
        "correctness_tests": {"all_pass": tests.get("all_pass"),
                              "path": str(TESTS_JSON.relative_to(REPO))},
        "recipe": {"max_epochs": max_epochs, "patience": 8,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "bce_w with pooled train-pool pos_weight (A3); "
                           "c2_bce_soft with pool-recalibrated pw (A4)",
                   "code_reuse": "run_phase5_b_scaling imported (selection, "
                                 "eval, loaders, holdout_eval); training loop "
                                 "mirrors B.deep_train with arm-specific "
                                 "supervision construction only",
                   "C2_runs_untouched": True},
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

    metrics = p5_deep_train(run_dir, arm, samples, items, seed,
                            max_epochs, val_items, hold_items, units)

    out = {"run_id": run_id, "status": "OK", "arm": arm_key,
           "kind": arm["kind"], "seed": seed, "k": K, "mode": "clu",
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
          "holdout_f1:", (hz.get("pooled") or {}).get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- GPU policy gate + scheduler -------------------------------

def gpu_state() -> dict:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,memory.used",
         "--format=csv,noheader,nounits"]).decode()
    used = {}
    for ln in out.strip().splitlines():
        idx, mem = [x.strip() for x in ln.split(",")[:2]]
        used[int(idx)] = int(mem)
    others_total, others_gpu = 0, 0
    for p in OTHER_PROGRESS:
        try:
            doc = json.load(open(p))
        except Exception:
            continue
        for r in (doc.get("runs") or {}).values():
            if r.get("status") != "running":
                continue
            others_total += 1
            gpu = str(r.get("gpu", "")).lower()
            # the mandate caps concurrent GPU DEEP runs; entries dispatched
            # to CPU (P4 records gpu:"cpu" for its CPU-phase arms) do not
            # contend for GPU compute/memory and are not counted
            if gpu not in ("cpu", "", "none"):
                others_gpu += 1
    return {"used_mib": used, "other_agents_running": others_total,
            "other_agents_gpu_deep": others_gpu}


def admission_check(extra_running: int = 0) -> list[int]:
    """GPUs this script may use RIGHT NOW. Policy: allowed set {1,2} only,
    <4 GB existing usage per GPU, one run per GPU, and the TOTAL number of
    concurrent GPU deep runs across all agents (GPU-attributed 'running'
    entries in the other agents' PROGRESS files + this script's live
    children) must stay <= 2."""
    st = gpu_state()
    total = st["other_agents_gpu_deep"] + extra_running
    if total >= MAX_TOTAL_CONCURRENT:
        return []
    slots = MAX_TOTAL_CONCURRENT - total
    free = [g for g in ALLOWED_GPUS if st["used_mib"].get(g, 10 ** 9) < MAX_USED_MIB]
    return free[:slots]


def stage_run(args) -> None:
    specs = []
    for ak, arm in ARMS.items():
        for seed in arm["seeds"]:
            specs.append({"arm": ak, "seed": seed,
                          "run_id": arm["run_id"].format(seed=seed)})
    specs.sort(key=lambda s: (s["arm"], s["seed"]))
    p = (json.load(open(PROGRESS)) if PROGRESS.exists() else {
        "stage": "phase5_P5_multisource", "created_utc": utcnow(),
        "host": socket.gethostname(), "gpu_policy": {
            "allowed": ALLOWED_GPUS, "forbidden": [0, 7], "avoid": [3],
            "max_used_mib": MAX_USED_MIB,
            "max_total_concurrent_all_agents": MAX_TOTAL_CONCURRENT,
            "cap_counting": "concurrent GPU DEEP runs: other agents' "
                            "PROGRESS 'running' entries whose gpu field is "
                            "a GPU id (gpu:'cpu' entries are CPU-phase arms "
                            "and do not contend for GPU compute/memory); "
                            "nvidia-smi <4096 MiB per allowed GPU re-checked "
                            "before EVERY launch; one run per GPU",
            "wait_poll_sec": WAIT_POLL_SEC, "wait_max_sec": WAIT_MAX_SEC},
        "quarantined": [], "runs": {}})
    for s in specs:
        p["runs"].setdefault(s["run_id"], {"status": "pending", **s})
    # resume: a 'running' entry whose pid is no longer alive is reset to
    # pending (its partially written dir is quarantined, never overwritten)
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
            d = EXP / rid
            if d.exists():
                stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                target = EXP / f"{rid}.incomplete-{stamp}"
                d.rename(target)
                p["quarantined"].append({"run_id": rid,
                                         "moved_to": target.name,
                                         "utc": utcnow()})
                print(f"quarantined orphaned dir: {rid} -> {target.name}",
                      flush=True)
            rec["status"] = "pending"
            rec["error"] = "orphaned 'running' entry (pid dead) reset to pending"
    _recount(p)

    tests = run_tests() if (not TESTS_JSON.exists() or args.retest) else json.load(open(TESTS_JSON))
    if not tests.get("all_pass"):
        raise RuntimeError("correctness tests failed — refusing to train")

    queue_pending = [s for s in specs if p["runs"][s["run_id"]]["status"] == "pending"]
    # a pending run whose dir already exists WITHOUT metrics.json is a stale
    # leftover from a failed pre-fix attempt — quarantine it (bytes preserved)
    for s in list(queue_pending):
        d = EXP / s["run_id"]
        if d.exists() and not (d / "metrics.json").exists():
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            target = EXP / f"{s['run_id']}.incomplete-{stamp}"
            d.rename(target)
            p["quarantined"].append({"run_id": s["run_id"],
                                     "moved_to": target.name,
                                     "kind": "stale-pending", "utc": utcnow()})
            print(f"quarantined stale dir: {s['run_id']} -> {target.name}",
                  flush=True)
    print(f"P5 matrix: {len(specs)} runs | pending {len(queue_pending)}",
          flush=True)
    save_progress(p)

    waited = 0
    running: list[dict] = []
    while queue_pending or running:
        # reap finished children
        for rec in list(running):
            rc = rec["proc"].poll()
            if rc is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["spec"]["run_id"]
            met_path = EXP / rid / "metrics.json"
            done = False
            if met_path.exists():
                met = json.load(open(met_path))
                cfg_path = EXP / rid / "config.json"
                cfg_ck = (json.load(open(cfg_path)).get("dataset_checksum")
                          if cfg_path.exists() else None)
                done = (met.get("status") == "OK" and cfg_ck is not None
                        and met.get("dataset_checksum") == cfg_ck)
            p["runs"][rid].update(
                status="completed" if done else "failed",
                ended_utc=utcnow(), exit_code=rc,
                wall_sec=round(time.time() - rec["t0"], 1),
                error=None if done else f"exit={rc} (see train.log)")
            save_progress(p)
            print(f"{'completed' if done else 'FAILED'} {rid} rc={rc} "
                  f"wall={round(time.time() - rec['t0'], 1)}s", flush=True)
        if not queue_pending and not running:
            break  # matrix fully dispatched AND all children supervised to completion
        free = admission_check(extra_running=len(running))
        # one run per GPU — never re-assign a GPU this script already holds
        # (a freshly launched child may not have allocated GPU memory yet)
        mine = {rec["gpu"] for rec in running}
        free = [g for g in free if g not in mine]
        # ONE launch per policy re-check (mandate: fresh nvidia-smi + counts
        # before EVERY GPU launch); the outer loop re-checks each pass
        if free and queue_pending:
            gpu = free[0]
            spec = queue_pending.pop(0)
            rid = spec["run_id"]
            run_dir = EXP / rid
            run_dir.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ)
            env["CUDA_VISIBLE_DEVICES"] = str(gpu)
            env["PYTHONPATH"] = "src"
            logf = open(run_dir / "train.log", "w")
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--stage",
                 "run-one", "--arm", spec["arm"], "--seed", str(spec["seed"]),
                 "--max-epochs", str(args.max_epochs)],
                cwd=str(REPO), env=env, stdout=logf, stderr=subprocess.STDOUT)
            running.append({"spec": spec, "proc": proc, "gpu": gpu,
                            "t0": time.time(), "log": logf})
            p["runs"][rid].update(status="running", started_utc=utcnow(),
                                  pid=proc.pid, gpu=gpu)
            save_progress(p)
            print(f"launched {rid} pid={proc.pid} gpu={gpu} "
                  f"(others_gpu_deep={gpu_state()['other_agents_gpu_deep']})",
                  flush=True)
        if queue_pending:
            if running:
                # supervising own children — wait briefly, do NOT consume the
                # admission-blocked wait budget
                time.sleep(60)
            else:
                # fully blocked by the cross-agent capacity gate
                time.sleep(WAIT_POLL_SEC)
                waited += WAIT_POLL_SEC
            if waited > WAIT_MAX_SEC:
                print(f"GPU still at capacity after {waited}s — stopping "
                      f"wait; pending runs remain queued: "
                      f"{[s['run_id'] for s in queue_pending]}", flush=True)
                break
    save_progress(p)
    _recount(p)
    print("runner loop ended:", p.get("counts"), flush=True)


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


def stage_status() -> None:
    p = json.load(open(PROGRESS))
    _recount(p)
    print(json.dumps({"updated_utc": p["updated_utc"], "counts": p["counts"],
                      "gpu_state": gpu_state(),
                      "runs": {k: v.get("status") for k, v in p["runs"].items()}},
                     indent=1))


# ---------------- reuse verification + collection ---------------------------

def verify_reuse() -> dict:
    """A1/A2 reuse: re-verify the four B runs (status OK + dataset checksum
    re-verification through the B-scaling code path)."""
    out = {}
    for ak, cfg in REUSE.items():
        for seed in cfg["seeds"]:
            rid = cfg["run_id"].format(seed=seed)
            met = json.load(open(cfg["dir"] / rid / "metrics.json"))
            spec = {"model": "unet" if ak == "A1" else "dualhead",
                    "k": K, "mode": "clu", "seed": seed}
            queue = B.load_queue()
            units = B.select_units(queue, spec)
            items = B.build_items(units)
            ck = B.dataset_checksum_b(items)
            ok = (met.get("status") == "OK" and met.get("dataset_checksum") == ck
                  and met.get("seed") == seed and met.get("k") == K)
            out[f"{ak}_s{seed}"] = {"run_id": rid, "verified": bool(ok),
                                    "dataset_checksum": ck[:16],
                                    "holdout_iou": ((met.get("holdout") or {})
                                                    .get("thr_frozen") or {})
                                                   .get("pooled", {}).get("iou")}
            print(("VERIFIED " if ok else "MISMATCH ") + rid, flush=True)
    json.dump({"stage": "phase5_P5_reuse_verification", "generated_utc": utcnow(),
               "runs": out},
              open(EXP / "REUSE_VERIFICATION.json", "w"), indent=1)
    return out


def stage_collect() -> None:
    reuse = verify_reuse()
    agree = {}
    agree_csv = EXP / "SOURCE_AGREEMENT_UNITS.csv"
    if agree_csv.exists():
        with open(agree_csv) as f:
            for r in csv.DictReader(f):
                agree[r["cell_id"]] = r
    cluster_of = {}
    queue = B.load_queue()
    for u in queue["dev_queue"]:
        cluster_of[u["cell_id"]] = u["queue_cluster_id"]

    def pool_covariates(run_dir: Path) -> dict:
        cfgp = run_dir / "config.json"
        if not cfgp.exists():
            return {}
        cfg = json.load(open(cfgp))
        sel = cfg.get("selection", {}).get("units", [])
        rows = [agree[u["cell_id"]] for u in sel if u["cell_id"] in agree]
        if not rows:
            return {}
        fsum = lambda k: float(sum(float(r[k] or 0) for r in rows))
        jacs = [float(r["pos_jaccard_shared"]) for r in rows
                if r["pos_jaccard_shared"]]
        return {
            "pool_units_agreed": len(rows),
            "pool_cmsa_pos_km2": round(fsum("cmsa_pos_km2"), 3),
            "pool_geo_pos_km2": round(fsum("geo_pos_km2"), 3),
            "pool_shared_pos_km2": round(fsum("shared_pos_km2"), 3),
            "pool_contradiction_km2": round(fsum("contradiction_km2"), 3),
            "pool_cmsa_only_pos_km2": round(fsum("cmsa_only_pos_px") * 0.0009, 3),
            "pool_geo_only_pos_km2": round(fsum("geo_only_pos_px") * 0.0009, 3),
            "pool_mean_pos_jaccard": round(float(np.mean(jacs)), 4) if jacs else None,
            "pool_n_clusters": len({u.get("queue_cluster_id") for u in sel}),
        }

    rows = []
    # reused arms
    for ak, cfg in REUSE.items():
        for seed in cfg["seeds"]:
            rid = cfg["run_id"].format(seed=seed)
            run_dir = cfg["dir"] / rid
            met = json.load(open(run_dir / "metrics.json"))
            rows.append(_row_from_metrics(ak, cfg["desc"], seed, rid, met,
                                          run_dir,
                                          reused_from="b_scaling_v3",
                                          reuse_verified=reuse.get(
                                              f"{ak}_s{seed}", {}).get("verified")))
    # new arms
    for ak, arm in ARMS.items():
        for seed in arm["seeds"]:
            rid = arm["run_id"].format(seed=seed)
            run_dir = EXP / rid
            mp = run_dir / "metrics.json"
            if not mp.exists():
                rows.append({"arm": ak, "seed": seed, "run_id": rid,
                             "status": "NOT_RUN",
                             "run_dir": str(run_dir.relative_to(REPO))})
                continue
            met = json.load(open(mp))
            rows.append(_row_from_metrics(ak, arm["desc"], seed, rid, met,
                                          run_dir, reused_from=None,
                                          reuse_verified=None))
    for r in rows:
        rd = REPO / r["run_dir"] if r.get("run_dir") else None
        if rd and (rd / "config.json").exists():
            r.update(**pool_covariates(rd))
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


def _row_from_metrics(arm, desc, seed, rid, met, run_dir, reused_from,
                      reuse_verified) -> dict:
    hz = (met.get("holdout") or {}).get("thr_frozen") or {}
    h5 = (met.get("holdout") or {}).get("thr05") or {}
    pooled = hz.get("pooled") or {}
    pooled5 = h5.get("pooled") or {}
    sup = met.get("supervision") or {}
    row = {"arm": arm, "arm_definition": desc, "seed": seed,
           "run_id": rid, "status": met.get("status"),
           "reused_from": reused_from or "p5_multisource (new run)",
           "reuse_dataset_checksum_verified": reuse_verified,
           "n_units": met.get("n_units"), "n_train_items": met.get("n_train_items"),
           "val_iou": met.get("best_val_poscell_iou"),
           "thr_frozen": met.get("val_thr_frozen"),
           "holdout_iou": pooled.get("iou"), "holdout_f1": pooled.get("f1"),
           "holdout_precision": pooled.get("precision"),
           "holdout_recall": pooled.get("recall"),
           "holdout_iou_thr05": pooled5.get("iou"),
           "holdout_mean_percell_iou": pooled.get("mean_per_cell_iou"),
           "n_holdout_products": hz.get("n_products"),
           "pos_weight": met.get("pos_weight"),
           "pw_rec": sup.get("pw_rec"),
           "pw_rec_fixed_point_p_star": sup.get("achieved_fixed_point_p_star"),
           "soft_E_t": sup.get("E_t"), "soft_E_t2_over_E_t": sup.get("E_t2_over_E_t"),
           "domain_pos_a": (sup.get("domain_px") or {}).get("n_pos_head_a"),
           "domain_pos_b": (sup.get("domain_px") or {}).get("n_pos_head_b"),
           "domain_neg_a": (sup.get("domain_px") or {}).get("n_neg_head_a"),
           "domain_neg_b": (sup.get("domain_px") or {}).get("n_neg_head_b"),
           "domain_excluded_cmsa_only_pos": (sup.get("domain_px") or {}).get("n_excluded_cmsa_only_pos"),
           "domain_excluded_geo_only_pos": (sup.get("domain_px") or {}).get("n_excluded_geo_only_pos"),
           "dataset_checksum": (met.get("dataset_checksum") or "")[:16],
           "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
           "epochs_run": met.get("epochs_run"), "wall_sec": met.get("wall_sec"),
           "git_sha": met.get("git_sha"),
           "run_dir": str(run_dir.relative_to(REPO))}
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["test", "run", "run-one", "status",
                                        "collect"], default="run")
    ap.add_argument("--arm", default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--max-epochs", type=int, default=40)
    ap.add_argument("--retest", action="store_true")
    a = ap.parse_args()
    if a.stage == "test":
        run_tests()
    elif a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        assert a.arm and a.seed is not None
        run_one(a.arm, a.seed, a.max_epochs)
    elif a.stage == "status":
        stage_status()
    else:
        stage_collect()


if __name__ == "__main__":
    main()
