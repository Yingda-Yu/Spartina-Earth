#!/usr/bin/env python3
"""Phase VII P0-b + P1-a + P1-c: SpartinaFM V7 prototype & owner-mandated
joint ablation (architecture x input channels x supervision).

This is a MINIMAL RESEARCH PROTOTYPE of the V7 concept (C5-class lightweight
hybrid encoder + six-channel input stem + 1/8 windowed attention +
full-resolution conv decoder + skip connections to 1/1 + A4 pool-exact
pw-recalibrated soft supervision) — NOT foundation-model pretraining. The
COMBINATION of these ingredients is not yet validated; that is exactly what
this ablation tests.

Arms (frozen before any evaluation; 5 seeds each {42, 17, 2026, 7, 123}):
  V7-A  C5 architecture (LightHybridNet)   + S2-only 4ch + A4 soft supervision
  V7-B  C5 architecture (LightHybridNet)   + six-channel  + A4 soft supervision
  V7-C  C5 architecture (LightHybridNet)   + six-channel  + A1 CMSA binary
  V7-D  C4 architecture (HighResSkipUNet)  + six-channel  + A4 soft supervision
  V7-E  U-Net resnet18 baseline            + six-channel  + A4 soft supervision
        (= the deployed P2-B U-Net recipe moved to the 6ch matched cohort)

Cohort (identical for ALL arms within a seed): cluster-stratified k=100
selection (B.select_units, mode "clu") restricted to units with VALID
matched S1/S2 sensor support via the fusion runner's matched-pair logic
(P4.fusion_pairs_for_unit: same-cell / year-2020 / same-tertile QA-passed
S1+S2 pairs). Units without a pair are excluded from ALL arms (count
reported). V7-A trains on the S2 legs of the SAME observation pairs
(date-matched control, PB s2only convention).

Supervision (reused, not forked):
  A4  P5.p5_supervision_maps soft targets (mean positive fraction over the 9
      modern sources, geodata-1990 excluded; CM-SSM never used) + pool-exact
      pw recalibration to the weighted-BCE fixed point p*=0.5 with the
      p5_multisource infeasibility hard-error (no silent fallback). The
      supervision maps are derived per CELL and are independent of channel
      count — A4 with 6ch input = p5_deep_train-style PRE construction
      feeding a model with in_ch=6.
  A1  standard binary CMSA_2020 supervision (B-style bce_w with pooled
      pos_weight) — identical to every prior U-Net run's supervision.

Evaluation (identical rules for all arms): frozen 16-cell exploratory holdout
(holdout_freeze.json sha 0a064242...). 6ch arms evaluate on the same-tertile
S2+S1 fusion pairs of those cells (36 items); V7-A evaluates on the S2 legs
of the SAME pairs — verified to be the identical product set as the frozen
P2-B holdout items. Threshold frozen on the P2 val items (fusion-domain
pairs for 6ch arms, S2 legs for V7-A; PB convention), sweep 0.30-0.70.
thr=0.5 reported as secondary. stage_d_eval (26 units) NEVER read; sealed
Reserve cells NEVER read — both asserted disjoint from everything used.
Small-patch metrics reuse prototype C's machinery on the same holdout
geometry (per-domain geometry caches live in THIS run root — the
p6_prototype_c cache is never written).

REUSED (imported, NOT forked):
  run_phase6_prototype_c (PC)      build_model("C4"/"C5", in_ch, seed),
                                   small_patch_metrics, boundary_f1_from_pred,
                                   verify_output_stride
  run_phase6_prototype_b_fusion    pair_rows (matched-pair logic),
                                   s2_leg_val_items, exact_wilcoxon,
                                   paired_block
  run_phase5_p5_multisource (P5)   p5_supervision_maps (A4 soft targets)
  run_phase5_b_scaling (B)         load_queue/select_units/build_items,
                                   load_any_sample/_prep_single, make_model,
                                   grid_of_any, holdout_eval, deep_train
                                   structure, dataset_checksum_b, PROGRESS/GPU
                                   conventions
  run_phase5_p4_spartinashift_v2   load_fusion_any, holdout_fusion_items,
                                   to_fusion_val_items
  phase5_c2_supervision            c2_bce_soft (A4 loss)
  phase2_ablations / train /       loss_value, pad_to_size, THRS,
  phase3_v2_baseline / evaluate    per_cell_metrics
NEW in this file: the orchestration only — arm matrix, generic v7_deep_train
(mirrors B.deep_train/p5_deep_train structure exactly; per-arm delta is the
supervision construction + model builder), phase7 run root, CSV/MD writers,
calibration summary. No training/eval algorithm is re-implemented.

GPU POLICY (owner mandate, HARD, enforced before EVERY launch):
  - physical GPU 0 PROHIBITED; allowed physical GPUs: 1, 2, 3 only; the
    CUDA_VISIBLE_DEVICES actually handed to a child is asserted ∈ {1,2,3}.
  - nvidia-smi used < 4096 MiB on the target GPU at launch moment; ONE
    training run per GPU at a time.
  - cross-agent coordination: (this PROGRESS counts.running) +
    (p6_prototype_c counts.running) + (p6_prototype_b counts.running, GPU
    entries only) <= 2. Foreign jobs NEVER touched.
  - at capacity: sleep 600-900 s and re-check.

Usage:
  python run_phase7_v7_prototype.py --stage plan
  python run_phase7_v7_prototype.py --stage run            # 25-run matrix
  python run_phase7_v7_prototype.py --stage run-one --run-id V7B_k100_s42
  python run_phase7_v7_prototype.py --stage status
  python run_phase7_v7_prototype.py --stage collect        # CSV
  python run_phase7_v7_prototype.py --stage analyze        # paired stats JSON
  python run_phase7_v7_prototype.py --stage report         # MD deliverable
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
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

import run_phase5_b_scaling as B  # noqa: E402  (REUSED machinery, no fork)
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402  (fusion data layer)
import run_phase5_p5_multisource as P5  # noqa: E402  (A4 soft supervision)
import run_phase6_prototype_b_fusion as PBF  # noqa: E402 (matched-pair + stats)
import run_phase6_prototype_c as PC  # noqa: E402  (C4/C5 models + small-patch)

from phase2_ablations import loss_value  # noqa: E402
from phase3_v2_baseline import THRS  # noqa: E402
from phase5_c2_supervision import c2_bce_soft  # noqa: E402
from train import pad_to_size  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase7_runs"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"
RESULTS_CSV = V1B / "phase2" / "V7_ABLATION_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "SPARTINAFM_V7_IMPLEMENTATION.md"
STATS_JSON = EXP / "V7_PAIRED_STATS.json"
GEOM_FUSION = EXP / "holdout_patch_geometry_fusion.json"
GEOM_S2LEG = EXP / "holdout_patch_geometry_s2leg.json"
PC_COST = PC.EXP / "baseline_cost_remeasure.json"

TARGET_SOURCE = B.TARGET_SOURCE          # CMSA_2020
TASK_CONVENTION = B.TASK_CONVENTION      # ID_S2_CMSA2020
K = 100
SEEDS = [42, 17, 2026, 7, 123]
MAX_EPOCHS = 40
PATIENCE = 8

ALLOWED_GPUS = ("1", "2", "3")           # physical; GPU 0 PROHIBITED
FORBIDDEN_GPUS = ("0",)
GPU_MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 2                 # this agent + Phase VI agents (GPU)
P6_PROGRESS_FILES = [
    REPO / "work/experiments_phase3/p6_prototype_c/PROGRESS.json",
    REPO / "work/experiments_phase3/p6_prototype_b/PROGRESS.json",
]
RESERVE_CELLS = V1B / "BENCHMARK_V1_RESERVE_CELLS.txt"

ARM_DESC = {
    "A": "C5 LightHybridNet + S2-only 4ch (S2 legs of the matched pairs, "
         "date-matched control) + A4 pw-recalibrated soft supervision",
    "B": "C5 LightHybridNet + six-channel (S2 B2/B3/B4/B8 + S1 VV/VH) + A4 "
         "pw-recalibrated soft supervision — the full V7 combination",
    "C": "C5 LightHybridNet + six-channel + A1 single-source CMSA_2020 "
         "binary supervision (bce_w, pooled pos_weight)",
    "D": "C4 HighResSkipUNet + six-channel + A4 soft supervision "
         "(deep supervision 0.5@1/1 + 0.25@1/2 via the arm's supervision "
         "semantics, as in prototype C)",
    "E": "U-Net resnet18 (models.make_model, the deployed P2-B baseline) + "
         "six-channel + A4 soft supervision",
}
ARCH_DOC = {
    "C5": PC.CONFIG_IMPL_DOC["C5"],
    "C4": PC.CONFIG_IMPL_DOC["C4"],
    "unet_resnet18": B.MODEL_PROVENANCE["unet"],
}
ARCH_LABEL = {"C5": "C5_LightHybridNet", "C4": "C4_HighResSkipUNet",
              "unet_resnet18": "UNet_resnet18"}
SUPERVISION_DOC = {
    "A4_soft_pw": "A4: C2_soft semantics (soft target = mean positive "
                  "fraction over the 9 modern sources, geodata-1990 "
                  "excluded; CM-SSM never used) with pw recomputed POOL-EXACT "
                  "on the actual matched training pool so the weighted-BCE "
                  "fixed point is p* = 0.5 (p5_multisource formula + "
                  "infeasibility hard error; no clamp, no fallback). Loss "
                  "c2_bce_soft (w = t*pw + (1-t)).",
    "A1_cmsa_binary": "A1: standard single-source CMSA_2020 binary "
                      "supervision (bce_w with pooled train pos_weight, "
                      "min(500, n_neg/n_pos)) — identical to every prior "
                      "U-Net run's supervision.",
}

# REUSED baseline rows (compiled from existing runs, NOT retrained) — the
# P1-c model comparison on the same k=100 clu development cohorts (full clu
# cohort; V7 arms use the matched S1/S2 subset of the same selections).
BASELINES = {
    "unet_s2only": ([f"B_unet_k100_clu_s{s}_20261207" for s in SEEDS],
                    B.EXP, "unet", "UNet_resnet18", 4, "A1_cmsa_binary"),
    "segformer_b0": ([f"B_segformer_k100_clu_s{s}_20261207" for s in SEEDS],
                     B.EXP, "segformer", "SegFormer_b0_scratch", 4,
                     "A1_cmsa_binary"),
    "C4": ([f"PC_C4_k100_s{s}" for s in SEEDS], PC.EXP, "C4",
           "C4_HighResSkipUNet", 4, "A1_cmsa_binary"),
    "C5": ([f"PC_C5_k100_s{s}" for s in SEEDS], PC.EXP, "C5",
           "C5_LightHybridNet", 4, "A1_cmsa_binary"),
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- run matrix -------------------------------------------------
def build_matrix() -> list[dict]:
    specs = []
    for arm in ("A", "B", "C", "D", "E"):
        for seed in SEEDS:
            specs.append({"run_id": f"V7{arm}_k100_s{seed}", "arm": arm,
                          "k": K, "seed": seed})
    return specs


def parse_run_id(run_id: str) -> tuple[str, int, int]:
    assert run_id.startswith("V7") and "_k100_" in run_id, run_id
    arm = run_id[2]
    assert arm in ARM_DESC, run_id
    seed = int(run_id.rsplit("_s", 1)[1])
    return arm, K, seed


# ---------------- safety assertions ------------------------------------------
def reserve_cells() -> set[str]:
    out = set()
    for ln in RESERVE_CELLS.read_text().splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            out.add(ln)
    return out


def assert_eval_safety(eval_items: list[dict], holdout_cells: set[str],
                       stage_d: set[str], reserve: set[str]) -> None:
    """The exploratory 16-cell holdout is the ONLY evaluation set; the
    stage_d_eval confirmation cohort and the sealed Reserve are NEVER used."""
    for it in eval_items:
        cid = it["cell_id"]
        assert cid in holdout_cells, \
            f"eval cell {cid} is NOT in the frozen 16-cell holdout"
        assert cid not in stage_d, f"STAGE_D_EVAL cell {cid} LEAKED"
        assert cid not in reserve, f"RESERVE cell {cid} LEAKED"


# ---------------- eval domain (PB conventions; all arms same cells) ----------
def s2_leg_hold_items(fus_items: list[dict]) -> list[dict]:
    out = sorted(({"cell_id": i["cell_id"], "product_id": i["s2_pid"],
                   "source_key": TARGET_SOURCE, "region": i["region"]}
                  for i in fus_items),
                 key=lambda d: (d["cell_id"], d["product_id"]))
    return out


def install_fusion_loader() -> None:
    """Dispatch '+' product ids to the P4 fusion loader (PBF
    install_loaders pattern; no training code forked)."""
    _orig_load = B.load_any_sample

    def load_any(cell_id, product_id, source_key, region):
        if "+" in product_id:
            s2p, s1p = product_id.split("+", 1)
            return P4.load_fusion_any(cell_id, s2p, s1p, source_key, region)
        return _orig_load(cell_id, product_id, source_key, region)
    B.load_any_sample = load_any


# ---------------- patch geometry (PC machinery, THIS run root's cache) -------
def patch_geometry_for(hold_samples: list, cache_path: Path) -> dict:
    """PC.patch_geometry logic rebuilt here because PC's cache path is owned
    by p6_prototype_c and MUST NOT be written; keyed by product-id sha so a
    domain change (fusion vs S2 legs) can never silently reuse stale
    components."""
    from scipy import ndimage
    pids_sha = hashlib.sha256(
        "|".join(sorted(s.product_id for s in hold_samples)).encode()
    ).hexdigest()[:16]
    if cache_path.exists():
        doc = json.load(open(cache_path))
        if doc.get("products_sha") == pids_sha:
            return doc
    items = {}
    for s in hold_samples:
        pos = (s.label == 1) & s.eval_mask
        if not pos.any():
            continue
        lab_cc, n = ndimage.label(pos, structure=np.ones((3, 3), dtype=int))
        H, W = pos.shape
        comps = []
        for ci in range(1, n + 1):
            flat = np.flatnonzero(lab_cc.ravel() == ci)
            comps.append({"px": [int(v) for v in flat],
                          "area_px": int(flat.size),
                          "area_ha": round(flat.size * PC.PX_HA, 4)})
        items[s.product_id] = {"cell_id": s.cell_id, "H": int(H), "W": int(W),
                               "components": comps}
    doc = {"document": "Phase VII small-patch geometry cache (real holdout "
                       "label components; 8-connectivity; 0.09 ha/px; NO "
                       "synthetic patches; PC.small_patch_metrics machinery)",
           "generated_utc": utcnow(), "n_items": len(hold_samples),
           "products_sha": pids_sha, "items": items}
    json.dump(doc, open(cache_path, "w"))
    return doc


# ---------------- calibration summary (new, thin) ----------------------------
def calibration_summary(prob_by_pid: dict, by_pid: dict) -> dict:
    """Pooled holdout calibration: Brier score + 10-bin ECE + base rate on
    eval-mask pixels (label != 255). Computed at the raw probability level
    (threshold-free)."""
    ps, ys = [], []
    for pid, prob in prob_by_pid.items():
        s = by_pid.get(pid)
        if s is None:
            continue
        mask = s.eval_mask & (s.label != 255)
        if not mask.sum():
            continue
        ps.append(np.nan_to_num(prob, nan=0.0)[mask].astype(np.float64))
        ys.append((s.label[mask] == 1).astype(np.float64))
    if not ps:
        return {}
    p = np.concatenate(ps)
    y = np.concatenate(ys)
    ece = 0.0
    edges = np.linspace(0.0, 1.0, 11)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, 9)
    for b in range(10):
        m = idx == b
        if m.any():
            ece += float(m.mean()) * abs(float(p[m].mean()) - float(y[m].mean()))
    return {"n_px": int(p.size), "base_rate": round(float(y.mean()), 6),
            "mean_prob_on_pos": round(float(p[y == 1].mean()), 6)
            if (y == 1).any() else None,
            "mean_prob_on_neg": round(float(p[y == 0].mean()), 6)
            if (y == 0).any() else None,
            "brier": round(float(((p - y) ** 2).mean()), 6),
            "ece_10bin": round(ece, 6)}


# ---------------- deep training (mirrors B.deep_train / p5_deep_train) -------
def v7_deep_train(run_dir: Path, spec: dict, samples: list, items: list[dict],
                  seed: int, max_epochs: int, val_items: list[dict],
                  hold_items: list[dict]) -> dict:
    """Mirror of B.deep_train (optimizer, balanced sampling, patience 8,
    grad clip 5, val sweep 0.30-0.70 every 5 epochs, holdout at frozen thr +
    0.5) with TWO deltas only: (1) the supervision construction per arm
    (A4 soft via P5.p5_supervision_maps + pool-exact pw_rec, or A1 binary);
    (2) the model builder (PC.build_model C4/C5 or B.make_model unet)."""
    import torch

    device = B.DEVICE
    stats = B.compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items + hold_items:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    soft = spec["supervision"] == "A4_soft_pw"
    has_aux = spec["arch"] == "C4"          # C4 deep supervision (PC recipe)
    PRE, sup_extra = [], {}
    for s in samples:
        x, y, v = B._prep_single(s, stats)   # x normalized; y CMSA binary/-1
        if soft:
            sm = P5.p5_supervision_maps(s.cell_id)
            t = np.where(sm["soft_valid"], sm["soft"], -1.0).astype(np.float32)
            PRE.append((x, t, v.astype(np.float32)))
        else:
            PRE.append((x, y, v))

    torch.manual_seed(seed)
    np.random.seed(seed)
    n_ch = samples[0].x.shape[0]
    assert n_ch == spec["input_channels"], (n_ch, spec["input_channels"])
    if spec["arch"] in ("C4", "C5"):
        model = PC.build_model(spec["arch"], n_ch, seed)
    elif spec["arch"] == "unet_resnet18":
        model = B.make_model("unet", n_ch, seed)
    else:                                                # pragma: no cover
        raise ValueError(spec["arch"])
    model = model.to(device)
    n_params = int(sum(p.numel() for p in model.parameters()))
    stride_check = PC.verify_output_stride(
        spec["arch"] if spec["arch"] in ("C4", "C5") else "C5",
        model, n_ch)

    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    # ---- pos_weight over the supervision domain (p5 formulas verbatim) ----
    if soft:
        # C2-faithful binary-domain counts (diagnostic only; loss uses pw_rec)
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
                "A4 pool infeasible for p*=0.5 recalibration: "
                f"2E[t^2]-E[t]={denom:.6g} <= 0 — soft-target mass too "
                "concentrated; do NOT silently fall back (p5 convention)")
        pw_rec = float((1 - 3 * E_t + 2 * E_t2) / denom)
        p_check = ((pw_rec * E_t2 + E_t - E_t2)
                   / (pw_rec * E_t2 + E_t - E_t2 + pw_rec * (E_t - E_t2)
                      + 1 - 2 * E_t + E_t2))
        sup_extra = {
            "soft_definition": SUPERVISION_DOC["A4_soft_pw"],
            "n_soft_px": int(sum(int(d.sum()) for d in dom)),
            "E_t": E_t, "E_t2": E_t2, "E_t2_over_E_t": E_t2 / E_t,
            "n_binary_pos_px": int(n_pos), "n_binary_neg_px": int(n_neg),
            "pw_binary_domain_diagnostic":
                float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0,
            "pw_rec": pw_rec, "pw_rec_clamped_at_500": False,
            "pw_rec_formula": "(1 - 3E[t] + 2E[t^2]) / (2E[t^2] - E[t])",
            "achieved_fixed_point_p_star": p_check,
        }
        pw = pw_rec
    else:
        n_pos = sum(int(((p[1] == 1) & (p[2] > 0.5)).sum()) for p in PRE)
        n_neg = sum(int(((p[1] == 0) & (p[2] > 0.5)).sum()) for p in PRE)
        pw = float(min(500.0, max(1.0, n_neg / n_pos))) if n_pos else 1.0
        is_pos = [bool(((p[1] == 1) & (p[2] > 0.5)).any()) for p in PRE]
        sup_extra = {"loss": "bce_w (pooled pos_weight, min(500, n_neg/n_pos))"}
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))

    VAL = []
    for it in val_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        x, y, v = B._prep_single(s, stats)
        VAL.append((x, y, v, s))

    def aux_down_soft(t, v, size):
        """Pooled soft target/validity at `size` (C4 aux12 @1/2; generalizes
        PC's binary aux_down to A4 soft targets)."""
        tt = torch.from_numpy(np.where(t >= 0, t, np.float32(0.0)).copy())[
            None, None]
        ig = torch.from_numpy((t < 0).astype(np.float32).copy())[None, None]
        vt = torch.from_numpy((v > 0.5).astype(np.float32).copy())[None, None]
        p = torch.nn.functional.adaptive_avg_pool2d(tt, size)
        ip = torch.nn.functional.adaptive_avg_pool2d(ig, size)
        vp = torch.nn.functional.adaptive_avg_pool2d(vt, size)
        tgt = p[0, 0]
        val = ((vp[0, 0] == 1.0) & (ip[0, 0] == 0.0)).float()
        return tgt, val

    def item_loss(i):
        x, t_or_y, v = PRE[i]
        xt, yt, vt = pad_to_size(
            torch.from_numpy(x.copy()), torch.from_numpy(t_or_y.copy()),
            torch.from_numpy(v.copy()), *pad_hw)
        out = model(xt[None].to(device))
        logits, a11, a12 = (out if isinstance(out, tuple)
                            else (out, None, None))
        if soft:
            l = c2_bce_soft(logits.squeeze(1).squeeze(0), yt.to(device),
                            vt.to(device), pw)
            if a11 is not None:
                l = l + 0.5 * c2_bce_soft(a11.squeeze(1).squeeze(0),
                                          yt.to(device), vt.to(device), pw)
            if a12 is not None:
                tgt, val = aux_down_soft(t_or_y, v, a12.shape[-2:])
                l = l + 0.25 * c2_bce_soft(a12.squeeze(1).squeeze(0),
                                           tgt.to(device), val.to(device), pw)
        else:
            l = loss_value("bce_w", logits.squeeze(1).squeeze(0),
                           yt.to(device), vt.to(device), pw)
        return l

    def val_sweep():
        model.eval()
        probs = []
        with torch.no_grad():
            for x, y, v, s in VAL:
                xt, yt, vt = pad_to_size(
                    torch.from_numpy(x.copy()), torch.from_numpy(y.copy()),
                    torch.from_numpy(v.copy()), *pad_hw)
                out = model(xt[None].to(device))
                logits = out[0] if isinstance(out, tuple) else out
                prob = torch.sigmoid(logits.float().squeeze(1)).cpu().numpy()[0][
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
    pat, t0 = PATIENCE, time.time()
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
                l = item_loss(i)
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
            pat = PATIENCE
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break

    hold, spm, calib = {}, {}, {}
    infer_sec = 0.0
    if best_state is not None:
        model.load_state_dict(best_state)
        torch.save({"state_dict": best_state}, run_dir / "ckpt.pt")
        hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                          it["source_key"], it["region"])
                        for it in hold_items]
        by_pid = {s.product_id: s for s in hold_samples}
        prob_cache: dict[str, np.ndarray] = {}
        n_fresh = {"v": 0}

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

        def predict_fn(s):
            nonlocal infer_sec
            key = s.product_id
            if key not in prob_cache:
                t1 = time.time()
                prob_cache[key] = deep_predict(s)
                infer_sec += time.time() - t1
                n_fresh["v"] += 1
            return prob_cache[key]

        if device.startswith("cuda"):
            torch.cuda.reset_peak_memory_stats()
        hold = B.holdout_eval(predict_fn, hold_samples, float(best_thr),
                              run_dir, grid_fn=B.grid_of_any)
        vram_alloc = vram_reserved = None
        if device.startswith("cuda"):
            vram_alloc = round(torch.cuda.max_memory_allocated() / (1 << 30), 3)
            vram_reserved = round(torch.cuda.max_memory_reserved() / (1 << 30), 3)

        thr = float(best_thr)
        geom_cache = GEOM_FUSION if spec["input_channels"] == 6 else GEOM_S2LEG
        geom = patch_geometry_for(hold_samples, geom_cache)
        spm = PC.small_patch_metrics(prob_cache, geom,
                                     {pid: thr for pid in prob_cache})
        # boundary F1 per item (mean over items) — PC's repo-metrics wrapper
        b1, b2 = [], []
        for pid, prob in prob_cache.items():
            s = by_pid[pid]
            mask = s.eval_mask & (s.label != 255)
            if not (mask.sum() and ((s.label == 1) & mask).any()):
                continue
            pred = (np.nan_to_num(prob, nan=0.0) >= thr)
            r1 = PC.boundary_f1_from_pred(pred, s, 1)
            r2 = PC.boundary_f1_from_pred(pred, s, 2)
            if r1 is not None:
                b1.append(r1)
            if r2 is not None:
                b2.append(r2)
        spm["boundary_f1_1px_mean"] = float(np.mean(b1)) if b1 else None
        spm["boundary_f1_2px_mean"] = float(np.mean(b2)) if b2 else None
        spm["n_items_evaluated"] = len(prob_cache)
        # overall object-detection recall (exact from per-bin rates)
        tot_c = sum(bb["n_components"] for bb in spm["bins"].values())
        tot_d = sum((bb["obj_det_recall"] or 0.0) * bb["n_components"]
                    for bb in spm["bins"].values())
        spm["obj_det_recall_overall"] = (tot_d / tot_c) if tot_c else None
        calib = calibration_summary(prob_cache, by_pid)
        infer_sec = round(infer_sec, 2)
    else:
        vram_alloc = vram_reserved = None

    return {
        "model_impl": (ARCH_DOC[spec["arch"]] +
                       (f" | in_ch={spec['input_channels']} "
                        f"({'S2 B2/B3/B4/B8' if spec['input_channels'] == 4 else 'S2 B2/B3/B4/B8 + S1 VV/VH'})"
                        f" | {spec['supervision']}")),
        "device": device, "pad_hw": list(pad_hw),
        "n_params": n_params, "output_stride": stride_check,
        "n_train_items": len(samples),
        "n_train_pos_px": int(n_pos), "n_train_neg_px": int(n_neg),
        "pos_weight": pw, "supervision_stats": sup_extra,
        "best_val_poscell_iou": best_val,
        "val_thr_frozen": float(best_thr), "epochs_run": len(history),
        "history": history, "holdout": hold, "small_patch": spm,
        "calibration": calib,
        "infer_sec_holdout_total": infer_sec,
        "infer_sec_per_tile": (round(infer_sec / max(n_fresh["v"], 1), 4)
                               if n_fresh["v"] else None),
        "vram_peak_alloc_gb": vram_alloc,
        "vram_peak_reserved_gb": vram_reserved,
    }


# ---------------- run-one ----------------------------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    import torch
    t0 = time.time()
    arm, k, seed = parse_run_id(run_id)
    spec = dict(ARM_DESC=ARM_DESC[arm], **{"arch": {"A": "C5", "B": "C5",
                                                    "C": "C5", "D": "C4",
                                                    "E": "unet_resnet18"}[arm],
                                           "input_channels":
                                               {"A": 4, "B": 6, "C": 6,
                                                "D": 6, "E": 6}[arm],
                                           "supervision":
                                               {"A": "A4_soft_pw",
                                                "B": "A4_soft_pw",
                                                "C": "A1_cmsa_binary",
                                                "D": "A4_soft_pw",
                                                "E": "A4_soft_pw"}[arm]})
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    # GPU policy assertion (owner mandate, HARD)
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    assert cvd.split(",")[0] not in FORBIDDEN_GPUS

    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": k, "seed": seed})
    reserve = reserve_cells()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert not ({u["cell_id"] for u in units} & reserve), "RESERVE cell selected"
    assert not ({u["cell_id"] for u in units} & stage_d), "stage_d_eval selected"

    # matched-pair cohort (PBF/P4 logic — identical for ALL arms)
    matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
    n_excluded = len(units) - len(matched)
    pairs = PBF.pair_rows(matched)
    assert pairs, f"{run_id}: no matched pairs at all"
    if len(samples_chk := pairs) < 5:                     # pragma: no cover
        raise RuntimeError(f"{run_id}: too few matched pairs ({len(pairs)})")

    # eval domain (identical frozen 16-cell holdout for all arms)
    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()
    freeze_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    assert_eval_safety(fus_items, freeze_cells, stage_d, reserve)

    if spec["input_channels"] == 6:
        install_fusion_loader()
        train_items = [{"cell_id": p["cell_id"],
                        "product_id": f"{p['s2']}+{p['s1']}",
                        "source_key": TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = val_fusion
        eval_items = fus_items
        eval_desc = (f"frozen 16-cell holdout same-tertile S2+S1 fusion "
                     f"pairs: {len(fus_items)} items on "
                     f"{len({i['cell_id'] for i in fus_items})} cells "
                     f"(cells without pairs: {fus_skipped})")
    else:
        train_items = [{"cell_id": p["cell_id"], "product_id": p["s2"],
                        "source_key": TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = PBF.s2_leg_val_items(val_fusion)
        eval_items = s2_leg_hold_items(fus_items)
        eval_desc = ("frozen 16-cell holdout, S2 legs of the SAME fusion "
                     f"pairs: {len(eval_items)} items (verified identical "
                     "product set to the frozen P2-B holdout items)")

    d_ck = B.dataset_checksum_b(train_items)
    config = {
        "run_id": run_id, "stage": "phase7_v7_prototype_joint_ablation",
        "arm": arm, "arm_description": spec["ARM_DESC"],
        "architecture": ARCH_LABEL[spec["arch"]],
        "input_channels": spec["input_channels"],
        "supervision": spec["supervision"],
        "supervision_definition": SUPERVISION_DOC[spec["supervision"]],
        "k": k, "mode": "clu", "mode_meaning": B.MODE_CODEBOOK["clu"],
        "seed": seed,
        "task_convention": TASK_CONVENTION, "target_source": TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_cells": 16},
            "stage_d_eval_units": "EXCLUDED (never read, asserted disjoint)",
            "reserve_cells": "EXCLUDED (sealed; asserted disjoint)",
        },
        "selection": {"function": "cluster_stratified_sample(units, k, seed) "
                                  "restricted to units with same-tertile "
                                  "2020 S1+S2 QA-passed pairs "
                                  "(P4.fusion_pairs_for_unit) — identical "
                                  "matched cohort for ALL arms",
                      "n_units_selected": len(units),
                      "n_units_matched_s1s2": len(matched),
                      "n_units_excluded_no_s1_pair": n_excluded,
                      "excluded_cell_ids": [u["cell_id"] for u in units
                                            if u not in matched],
                      "n_observation_pairs": len(pairs)},
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"] for i in train_items}),
                         "item_kind": ("S2+S1 fusion pairs (6ch)"
                                       if spec["input_channels"] == 6
                                       else "S2 legs of the SAME pairs (4ch)")},
        "validation_cohort": (f"{len(val_items)} same-tertile fusion val "
                              f"pairs (dropped without pairs: {val_dropped})"
                              if spec["input_channels"] == 6 else
                              f"{len(val_items)} S2 legs of the fusion val "
                              "pairs (PB s2only convention)"),
        "eval_cohort": eval_desc,
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; NOT the stage_d_eval "
                     "confirmation cohort; Reserve sealed)",
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": ("c2_bce_soft with pool-exact pw_rec (A4)"
                            if spec["supervision"] == "A4_soft_pw" else
                            "bce_w with pooled pos_weight (A1)") +
                          ("; C4 deep supervision 0.5 @1/1 + 0.25 @1/2 "
                           "(arm's supervision semantics)" if spec["arch"] == "C4" else ""),
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the arm's "
                                          "val items (NOT the eval cohort)",
                   "normalization": "train-pool-only band statistics",
                   "balanced_sampling": "pos/neg observation pairs"},
        "code_reuse": "PC.build_model (C4/C5), B.make_model (unet), "
                      "P5.p5_supervision_maps + p5 pw-recal formula, "
                      "P4.load_fusion_any, PBF.pair_rows, B.deep_train "
                      "structure, B.holdout_eval, PC.small_patch_metrics — "
                      "imported, NOT forked; new here: orchestration only",
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in train_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: arm={arm} arch={spec['arch']} in_ch={spec['input_channels']} "
          f"sup={spec['supervision']} units={len(units)} matched={len(matched)} "
          f"excluded_no_s1={n_excluded} pairs={len(pairs)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)
    print(f"eval_items={len(eval_items)} :: {eval_desc}", flush=True)
    assert samples and samples[0].x.shape[0] == spec["input_channels"]

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    metrics = v7_deep_train(run_dir, spec, samples, train_items, seed,
                            max_epochs, val_items, eval_items)
    metrics["n_items_skipped_empty"] = len(skipped)
    if torch.cuda.is_available():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    out = {"run_id": run_id, "status": "OK", "stage": "phase7_v7_prototype",
           "arm": arm, "architecture": ARCH_LABEL[spec["arch"]],
           "input_channels": spec["input_channels"],
           "supervision": spec["supervision"],
           "k": k, "mode": "clu", "seed": seed,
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
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    hz = (out.get("holdout") or {}).get("thr_frozen") or {}
    print("DONE", run_id, "thr:", out.get("val_thr_frozen"),
          "holdout_iou:", (hz.get("pooled") or {}).get("iou"),
          "holdout_f1:", (hz.get("pooled") or {}).get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- GPU policy + scheduler -------------------------------------
def gpu_used_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def foreign_gpu_running() -> int:
    """GPU-attributed 'running' entries in the Phase VI agents' PROGRESS
    files (p6_prototype_c records gpu_phys; p6_prototype_b records gpu)."""
    n = 0
    for p in P6_PROGRESS_FILES:
        try:
            doc = json.load(open(p))
        except Exception:
            continue
        for r in (doc.get("runs") or {}).values():
            if r.get("status") != "running":
                continue
            gpu = str(r.get("gpu_phys") or r.get("gpu") or "").lower()
            if gpu not in ("cpu", "", "none"):
                n += 1
    return n


def load_or_init_progress() -> tuple[dict, list[dict]]:
    specs = build_matrix()
    if PROGRESS.exists():
        p = json.load(open(PROGRESS))
    else:
        p = {"stage": "phase7_v7_prototype_joint_ablation",
             "created_utc": utcnow(), "host": socket.gethostname(),
             "gpu_policy": {"forbidden": list(FORBIDDEN_GPUS),
                            "allowed": list(ALLOWED_GPUS),
                            "max_used_mib": GPU_MAX_USED_MIB,
                            "one_run_per_gpu": True,
                            "max_total_concurrent_all_agents":
                                MAX_TOTAL_CONCURRENT,
                            "cross_agent_gate":
                                "phase7 counts.running + p6_prototype_c + "
                                "p6_prototype_b (GPU entries) <= 2"},
             "arms": ARM_DESC, "seeds": SEEDS,
             "runs": {}, "quarantined": []}
    for s in specs:
        if s["run_id"] not in p["runs"]:
            p["runs"][s["run_id"]] = {"status": "pending", **s}
    _recount(p)
    return p, specs


def _recount(p: dict) -> None:
    p["counts"] = {st: sum(1 for r in p["runs"].values()
                           if r.get("status") == st)
                   for st in ("pending", "running", "completed", "failed")}
    p["updated_utc"] = utcnow()


def save_progress(p: dict) -> None:
    _recount(p)
    tmp = PROGRESS.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    tmp.replace(PROGRESS)


def stage_run(args) -> None:
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    p, specs = load_or_init_progress()
    # resume: any entry with valid metrics is completed; stale running
    # quarantined+pending; failed retried
    for rid, r in p["runs"].items():
        mp = EXP / rid / "metrics.json"
        if mp.exists() and json.load(open(mp)).get("status") == "OK":
            if r.get("status") != "completed":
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
                d = EXP / rid
                if d.exists():
                    stamp = dt.datetime.now(dt.timezone.utc) \
                        .strftime("%Y%m%dT%H%M%SZ")
                    d.rename(EXP / f"{rid}.incomplete-{stamp}")
                    p["quarantined"].append({"run_id": rid,
                                             "moved_to": d.name})
                r["status"] = "pending"
        if r.get("status") == "failed":
            r["status"] = "pending"
    save_progress(p)

    pending = [s for s in specs if p["runs"][s["run_id"]]["status"] == "pending"]
    log = lambda *a: print(*a, flush=True)
    log(f"phase7 matrix: {len(specs)} runs | pending {len(pending)}")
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
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            p["runs"][rid].update(
                status="completed" if done else "failed",
                ended_utc=utcnow(),
                wall_sec=round(time.time() - rec["t0"], 1),
                exit_code=rec["proc"].returncode,
                error=None if done else f"exit={rec['proc'].returncode} "
                                        f"(see train.log)")
            save_progress(p)
            log(f"{'completed' if done else 'FAILED'} {rid} "
                f"gpu={rec['gpu']} wall={round(time.time() - rec['t0'], 1)}s")
        if not pending:
            time.sleep(args.poll_sec)
            continue
        # capacity gate: GPU live-check + cross-agent running counts
        foreign = foreign_gpu_running()
        mine = len(running)
        if foreign + mine >= MAX_TOTAL_CONCURRENT:
            log(f"at cross-agent capacity (foreign={foreign}, mine={mine}) "
                f"— sleeping "
                f"{args.wait_sec if not running else args.poll_sec}s")
            # supervising own children polls fast (p5 convention); the
            # mandated 600-900s wait applies only when fully blocked
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        gpus_free = []
        for g in ALLOWED_GPUS:
            if g in {r["gpu"] for r in running}:
                continue                       # one run per GPU
            try:
                used = gpu_used_mib(g)
            except Exception as exc:
                log(f"nvidia-smi failed for GPU {g}: {exc}")
                continue
            if used < GPU_MAX_USED_MIB:
                gpus_free.append((g, used))
        if not gpus_free:
            log(f"no usable GPU (allowed {ALLOWED_GPUS}) — sleeping "
                f"{args.wait_sec if not running else args.poll_sec}s")
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        gpu, used = gpus_free[0]
        try:                                    # re-check at launch moment
            if gpu_used_mib(gpu) >= GPU_MAX_USED_MIB:
                log(f"GPU {gpu} crossed the 4 GB threshold at launch moment")
                time.sleep(args.wait_sec if not running else args.poll_sec)
                continue
        except Exception:
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        assert gpu in ALLOWED_GPUS and gpu != "0"
        s = pending.pop(0)
        rid = s["run_id"]
        run_dir = EXP / rid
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
        p["runs"][rid].update(status="running", started_utc=utcnow(),
                              pid=proc.pid, gpu=gpu,
                              nvidia_smi_used_mib_at_launch=used,
                              foreign_gpu_running_at_launch=foreign)
        save_progress(p)
        log(f"launched {rid} pid={proc.pid} gpu_phys={gpu} "
            f"(used={used}MiB foreign={foreign} mine={mine})")
        time.sleep(args.poll_sec)
        if time.time() > deadline:
            log("overall deadline reached — stopping scheduler (pending "
                "runs remain resumable)")
            break
    # final reap
    for rec in running:
        rec["proc"].wait()
        rec["log"].close()
    save_progress(p)
    log("runner loop ended:", p["counts"])


def stage_status() -> None:
    p, _ = load_or_init_progress()
    print(json.dumps({"updated_utc": p["updated_utc"], "counts": p["counts"],
                      "foreign_gpu_running": foreign_gpu_running()},
                     indent=1))
    for rid, r in p["runs"].items():
        if r.get("status") != "completed":
            print(rid, r.get("status"), r.get("gpu", ""))


# ---------------- collect: CSV (V7 rows + REUSED baselines) ------------------
def _pooled(met: dict, hold_key: str, thr_key: str) -> dict:
    return ((met.get(hold_key) or {}).get(thr_key) or {}).get("pooled") or {}


def _obj_overall(spm: dict) -> float | None:
    if not spm or not spm.get("bins"):
        return None
    tot_c = sum(b["n_components"] for b in spm["bins"].values())
    tot_d = sum((b["obj_det_recall"] or 0.0) * b["n_components"]
                for b in spm["bins"].values())
    return (tot_d / tot_c) if tot_c else None


def _bin_cols(row: dict, spm: dict) -> None:
    for name, b in (spm.get("bins") or {}).items():
        row[f"bin_{name}_ha_objrecall"] = b.get("obj_det_recall")
        row[f"bin_{name}_ha_recall"] = b.get("recall")


def _verify_reused(run_dir: Path) -> dict | None:
    mp, cp = run_dir / "metrics.json", run_dir / "config.json"
    if not (mp.exists() and cp.exists() and (run_dir / "predictions").is_dir()):
        return None
    try:
        met = json.load(open(mp))
        if met.get("status") != "OK" \
                or met.get("freeze_sha256") != B.FREEZE_SHA256:
            return None
        return met
    except Exception:
        return None


def _reused_cost(rid: str) -> dict:
    if PC_COST.exists():
        doc = json.load(open(PC_COST)).get("models", {})
        if rid in doc:
            return {"vram_peak_alloc_gb": doc[rid].get("vram_peak_alloc_gb"),
                    "vram_peak_reserved_gb":
                        doc[rid].get("vram_peak_reserved_gb"),
                    "infer_sec_per_tile": doc[rid].get("s_per_tile"),
                    "cost_note": "re-measured 2026-12-08 from saved ckpt.pt "
                                 "(Phase V runs did not record them)"}
    return {}


def stage_collect() -> None:
    hold_samples, by_pid, _ = PC.load_holdout_samples()
    rows = []
    # ---- V7 runs ----
    for spec in build_matrix():
        rid = spec["run_id"]
        mp = EXP / rid / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": rid, "arm": spec["arm"], "k": spec["k"],
                         "seed": spec["seed"], "status": "NOT_RUN",
                         "run_dir": str((EXP / rid).relative_to(REPO))})
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            rows.append({"run_id": rid, "arm": spec["arm"], "k": spec["k"],
                         "seed": spec["seed"], "status": met.get("status"),
                         "run_dir": str((EXP / rid).relative_to(REPO))})
            continue
        pf, p5 = _pooled(met, "holdout", "thr_frozen"), \
            _pooled(met, "holdout", "thr05")
        spm = met.get("small_patch") or {}
        cal = met.get("calibration") or {}
        sup = met.get("supervision_stats") or {}
        row = {
            "run_id": rid, "arm": met.get("arm"),
            "architecture": met.get("architecture"),
            "input_channels": met.get("input_channels"),
            "supervision": met.get("supervision"),
            "seed": met.get("seed"), "k": met.get("k"), "mode": "clu",
            "cohort": "k100_clu_matched_s1s2_subset",
            "status": "OK", "reused": "no (trained this phase)",
            "n_units_selected": met.get("n_units_selected"),
            "n_units_matched": met.get("n_units_matched"),
            "n_units_excluded_no_s1_pair":
                met.get("n_units_excluded_no_s1_pair"),
            "n_observation_pairs": met.get("n_observation_pairs"),
            "n_train_items": met.get("n_train_items"),
            "n_eval_items": met.get("n_eval_items"),
            "thr_frozen": met.get("val_thr_frozen"),
            "holdout_iou": pf.get("iou"), "holdout_f1": pf.get("f1"),
            "holdout_precision": pf.get("precision"),
            "holdout_recall": pf.get("recall"),
            "holdout_iou_thr05": p5.get("iou"),
            "holdout_f1_thr05": p5.get("f1"),
            "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
            "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
            "obj_det_recall_overall": spm.get("obj_det_recall_overall"),
            "min_detectable_area_ha": spm.get("min_detectable_area_ha"),
            "calibration_brier": cal.get("brier"),
            "calibration_ece_10bin": cal.get("ece_10bin"),
            "calibration_base_rate": cal.get("base_rate"),
            "vram_peak_alloc_gb": met.get("vram_peak_alloc_gb_run"),
            "infer_sec_per_tile": met.get("infer_sec_per_tile"),
            "n_params": met.get("n_params"),
            "output_stride_px": (met.get("output_stride") or {})
            .get("output_stride_px"),
            "pw_rec": sup.get("pw_rec"),
            "pw_rec_fixed_point_p_star": sup.get("achieved_fixed_point_p_star"),
            "best_val_poscell_iou": met.get("best_val_poscell_iou"),
            "epochs_run": met.get("epochs_run"), "wall_sec": met.get("wall_sec"),
            "gpu_phys": met.get("gpu_phys"),
            "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
            "dataset_checksum": (met.get("dataset_checksum") or "")[:16],
            "git_sha": met.get("git_sha"),
            "run_dir": str((EXP / rid).relative_to(REPO)),
        }
        _bin_cols(row, spm)
        rows.append(row)
    # ---- REUSED baselines (compiled from existing runs, NOT retrained) ----
    assert PC.PATCH_CACHE.exists(), \
        "prototype C geometry cache missing — refusing to recompute in " \
        "the p6_prototype_c root"
    for fam, (rids, root, _cfg, arch_label, in_ch, sup) in BASELINES.items():
        for rid in rids:
            d = root / rid
            met = _verify_reused(d)
            if met is None:
                rows.append({"run_id": rid, "architecture": arch_label,
                             "status": "NOT_VERIFIED", "reused": "yes",
                             "run_dir": str(d.relative_to(REPO))})
                continue
            pf, p5 = _pooled(met, "holdout", "thr_frozen"), \
                _pooled(met, "holdout", "thr05")
            thr = float(met["val_thr_frozen"])
            spm, probs = PC.run_smallpatch_from_tifs(d, thr)
            cal = calibration_summary(probs, by_pid)
            row = {
                "run_id": rid,
                "arm": f"reused_{fam}",
                "architecture": arch_label,
                "input_channels": in_ch, "supervision": sup,
                "seed": met.get("seed"), "k": met.get("k"), "mode": "clu",
                "cohort": "k100_clu_full (NOT the matched S1/S2 subset)",
                "status": "OK",
                "reused": "yes (compiled from existing runs, NOT retrained)",
                "n_train_items": met.get("n_train_items"),
                "n_eval_items": pf.get("n_products") or len(probs),
                "thr_frozen": thr,
                "holdout_iou": pf.get("iou"), "holdout_f1": pf.get("f1"),
                "holdout_precision": pf.get("precision"),
                "holdout_recall": pf.get("recall"),
                "holdout_iou_thr05": p5.get("iou"),
                "holdout_f1_thr05": p5.get("f1"),
                "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
                "boundary_f1_2px": spm.get("boundary_f1_2px_mean"),
                "obj_det_recall_overall": _obj_overall(spm),
                "min_detectable_area_ha": spm.get("min_detectable_area_ha"),
                "calibration_brier": cal.get("brier"),
                "calibration_ece_10bin": cal.get("ece_10bin"),
                "calibration_base_rate": cal.get("base_rate"),
                "n_params": met.get("n_params"),
                "best_val_poscell_iou": met.get("best_val_poscell_iou"),
                "epochs_run": met.get("epochs_run"),
                "wall_sec": met.get("wall_sec"),
                "git_sha": met.get("git_sha"),
                "run_dir": str(d.relative_to(REPO)),
                **(_reused_cost(rid) if root == B.EXP else
                   {"vram_peak_alloc_gb": met.get("vram_peak_alloc_gb"),
                    "vram_peak_reserved_gb": met.get("vram_peak_reserved_gb"),
                    "infer_sec_per_tile": met.get("infer_sec_per_tile")}),
            }
            _bin_cols(row, spm)
            rows.append(row)
    # ---- per-arm seed variance stats ----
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


# ---------------- analyze: paired seed-level stats ---------------------------
def _v7_iou(arm: str, seed: int, thr_key: str = "thr_frozen") -> float | None:
    mp = EXP / f"V7{arm}_k100_s{seed}" / "metrics.json"
    if not mp.exists():
        return None
    met = json.load(open(mp))
    if met.get("status") != "OK":
        return None
    hold = met.get("holdout") or {}
    if thr_key == "thr05" and "thr05" not in hold:
        # val sweep froze exactly 0.5 -> B.holdout_eval records a single
        # collapsed entry; the frozen value IS the 0.5 value (PBF._thr05
        # fallback convention)
        thr_key = "thr_frozen"
    return (_pooled(met, "holdout", thr_key)).get("iou")


def _arm_stats(arm: str) -> dict:
    vals = []
    for s in SEEDS:
        v = _v7_iou(arm, s)
        if v is not None:
            vals.append((s, v))
    ious = [v for _, v in vals]
    return {"arm": f"V7-{arm}", "per_seed": {str(s): round(v, 6)
                                             for s, v in vals},
            "n_seeds": len(ious),
            "mean_iou": round(float(np.mean(ious)), 6) if ious else None,
            "sd_iou": round(float(np.std(ious, ddof=1)), 6)
            if len(ious) > 1 else None,
            "mean_f1": None}


def stage_analyze() -> None:
    stats = {"generated_utc": utcnow(),
             "endpoint": "pooled holdout IoU @thr_frozen (secondary: thr05)",
             "per_arm": {a: _arm_stats(a) for a in "ABCDE"},
             "paired_comparisons": []}
    for thr_key in ("thr_frozen", "thr05"):
        pairs = [
            ("V7-B vs V7-A [six-channel vs S2-only, same C5+A4]",
             "B", "A"),
            ("V7-B vs V7-C [A4 soft vs A1 binary, same C5+6ch]",
             "B", "C"),
            ("V7-B vs V7-D [C5 vs C4 architecture, same 6ch+A4]",
             "B", "D"),
            ("V7-B vs V7-E [C5 vs U-Net resnet18, same 6ch+A4]",
             "B", "E"),
        ]
        for name, a, b in pairs:
            va = [_v7_iou(a, s, thr_key) for s in SEEDS]
            vb = [_v7_iou(b, s, thr_key) for s in SEEDS]
            if not all(v is not None for v in va + vb):
                stats["paired_comparisons"].append(
                    {"comparison": name, "thr": thr_key,
                     "status": "INCOMPLETE"})
                continue
            blk = PBF.paired_block(f"{name} @{thr_key}", va, vb, SEEDS)
            blk["thr"] = thr_key
            blk["a_values"] = va
            blk["b_values"] = vb
            stats["paired_comparisons"].append(blk)
    json.dump(stats, open(STATS_JSON, "w"), indent=1)
    print("wrote", STATS_JSON)
    for blk in stats["paired_comparisons"]:
        if "per_seed_delta" in blk:
            print(f"{blk['comparison']}: mean delta {blk['mean_delta']:+.4f}, "
                  f"wilcoxon p="
                  f"{(blk['wilcoxon'] or {}).get('p_exact_two_sided')}")


# ---------------- report: SPARTINAFM_V7_IMPLEMENTATION.md --------------------
def stage_report() -> None:
    L: list[str] = []
    add = L.append
    cfg0 = json.load(open(EXP / "V7B_k100_s42" / "config.json")) \
        if (EXP / "V7B_k100_s42" / "config.json").exists() else {}
    met0 = json.load(open(EXP / "V7B_k100_s42" / "metrics.json")) \
        if (EXP / "V7B_k100_s42" / "metrics.json").exists() else {}
    stats = json.load(open(STATS_JSON)) if STATS_JSON.exists() else {}

    add("# SpartinaFM V7 — Implementation & Joint Ablation "
        "(Phase VII P0-b + P1-a + P1-c)")
    add("")
    add(f"Generated: {utcnow()}  |  Runner: "
        f"scripts/benchmarks/spartinashift/run_phase7_v7_prototype.py  |  "
        f"Results: V7_ABLATION_RESULTS.csv  |  Run root: "
        f"work/experiments_phase3/phase7_runs/")
    add("")
    add("## 1. Scope")
    add("")
    add("V7 is a **minimal research prototype** of the SpartinaFM concept — "
        "a C5-class lightweight hybrid encoder with a six-channel input "
        "stem, windowed multi-head self-attention at 1/8, a full-resolution "
        "convolutional decoder with skip connections to 1/1, and A4 "
        "pool-exact pw-recalibrated soft supervision. This is **NOT "
        "foundation-model pretraining**. The combined combination was NOT "
        "validated before this phase — the owner-mandated joint ablation "
        "below tests each ingredient's marginal effect.")
    add("")
    add("## 2. V7 architecture spec (V7-B reference implementation)")
    add("")
    add("V7-B = prototype C's **C5 LightHybridNet** "
        "(imported verbatim from run_phase6_prototype_c.build_model, no "
        "fork) with `in_ch=6`:")
    add("")
    add("| stage | block | out channels | output stride |")
    add("|---|---|---|---|")
    add("| stem | Conv3x3-BN-ReLU x2 | 32 | 1/1 |")
    add("| s1 | Conv3x3(s2)-BN-ReLU x2 | 64 | 1/2 |")
    add("| s2 | Conv3x3(s2)-BN-ReLU x2 | 128 | 1/4 |")
    add("| s3 | Conv3x3(s2)-BN-ReLU x2 | 256 | 1/8 |")
    add("| bottleneck | windowed 8x8 MHSA (4 heads) + LayerNorm + FFN(256→512→256) | 256 | 1/8 |")
    add("| d3 | upsample x2 + concat(f3) + Conv3x3-BN-ReLU x2 | 128 | 1/4 |")
    add("| d2 | upsample x2 + concat(f2) + Conv3x3-BN-ReLU x2 | 64 | 1/2 |")
    add("| d1 | upsample x2 + concat(f1) + Conv3x3-BN-ReLU x2 | 32 | 1/1 |")
    add("| head | Conv3x3 → 1 logit | 1 | 1/1 |")
    add("")
    n_par = met0.get("n_params")
    add(f"- Parameters: **{n_par:,}** (6ch input)"
        if n_par else "- Parameters: see per-run metrics.json")
    add("- Output stride: **1 px** (attention bottleneck at 1/8, conv decoder "
        "with skips to 1/1; forward-shape verified per run).")
    if met0:
        add(f"- Memory / latency (V7-B s42, RTX 3090): peak VRAM "
            f"{met0.get('vram_peak_alloc_gb_run')} GB alloc / "
            f"{met0.get('vram_peak_reserved_gb_run')} GB reserved; "
            f"{met0.get('infer_sec_per_tile')} s/tile on the 36-item holdout.")
    add("- Input stem: 4ch (S2 B2/B3/B4/B8) or 6ch (S2 + S1 VV/VH raw bands, "
        "validity = optical & SAR, NaN never synthesized — P4.load_fusion_any "
        "semantics).")
    add("")
    add("## 3. Arms (frozen before any evaluation)")
    add("")
    add("| arm | architecture | input | supervision | seeds |")
    add("|---|---|---|---|---|")
    for a, label in (("A", "C5 LightHybridNet"), ("B", "C5 LightHybridNet"),
                     ("C", "C5 LightHybridNet"), ("D", "C4 HighResSkipUNet"),
                     ("E", "U-Net resnet18")):
        inch = "S2-only 4ch" if a == "A" else "six-channel"
        sup = "A1 CMSA binary" if a == "C" else "A4 pw-soft"
        add(f"| V7-{a} | {label} | {inch} | {sup} | {SEEDS} |")
    add("")
    add("Paired contrasts (primary endpoint: pooled holdout IoU @thr_frozen): "
        "V7-B vs V7-A isolates the six-channel input package; V7-B vs V7-C "
        "isolates A4 soft supervision; V7-B vs V7-D isolates the C5 vs C4 "
        "architecture; V7-B vs V7-E isolates C5 vs the deployed U-Net. "
        "**Framing guard (Phase VI finding): the six-channel package must "
        "not be read as SAR-specific benefit — the Phase VI fusion ablation "
        "showed the 6ch capacity/input-distribution itself, not SAR content, "
        "drove most of the gain (architecture confound).**")
    add("")
    add("## 4. Reuse map (imported, NOT forked)")
    add("")
    add("| component | source |")
    add("|---|---|")
    add("| C4/C5 models, small_patch_metrics, boundary_f1_from_pred, "
        "verify_output_stride | run_phase6_prototype_c.build_model / "
        "small_patch_metrics / boundary_f1_from_pred |")
    add("| matched-pair cohort logic (pair_rows), s2-leg val items, exact "
        "Wilcoxon + paired blocks | run_phase6_prototype_b_fusion |")
    add("| A4 soft supervision maps (p5_supervision_maps) + pool-exact pw "
        "recalibration formula + infeasibility hard error | "
        "run_phase5_p5_multisource |")
    add("| selection/queue/items/loaders/_prep_single/make_model/grid_of_any/"
        "holdout_eval/dataset_checksum | run_phase5_b_scaling |")
    add("| fusion data layer (load_fusion_any, holdout_fusion_items, "
        "to_fusion_val_items) | run_phase5_p4_spartinashift_v2 |")
    add("| c2_bce_soft (A4 loss) | phase5_c2_supervision |")
    add("| loss_value, pad_to_size, THRS, per_cell_metrics | phase2_ablations "
        "/ train / phase3_v2_baseline / evaluate |")
    add("")
    add("New in this phase: orchestration only (arm matrix, generic "
        "v7_deep_train that mirrors B.deep_train/p5_deep_train structure "
        "with per-arm supervision construction + model builder, phase7 run "
        "root, calibration summary, CSV/MD writers, per-domain patch-geometry "
        "caches in the phase7 root).")
    add("")
    add("## 5. Cohort & matching audit")
    add("")
    add("Cluster-stratified k=100 selection (mode `clu`, "
        "cluster_stratified_sample) restricted to units with same-tertile "
        "2020 S1+S2 QA-passed pairs — the fusion runner's matched-pair logic "
        "(P4.fusion_pairs_for_unit via PBF.pair_rows). ALL arms share the "
        "identical matched cohort per seed; V7-A trains on the S2 legs of "
        "the same observation pairs.")
    add("")
    add("| seed | units selected | matched | excluded (no S1 pair) | obs pairs | train items |")
    add("|---|---|---|---|---|---|")
    for s in SEEDS:
        cp = EXP / f"V7B_k100_s{s}" / "config.json"
        if cp.exists():
            c = json.load(open(cp))
            sel = c["selection"]
            add(f"| {s} | {sel['n_units_selected']} | "
                f"{sel['n_units_matched_s1s2']} | "
                f"{sel['n_units_excluded_no_s1_pair']} | "
                f"{sel['n_observation_pairs']} | "
                f"{c['train_cohort']['n_items']} |")
    add("")
    add("Evaluation: the frozen exploratory 16-cell holdout "
        f"(sha {B.FREEZE_SHA256[:16]}…) only. 6ch arms evaluate on the "
        "36 same-tertile fusion pairs; V7-A on the S2 legs of the SAME "
        "pairs — verified to be the identical product set as the frozen "
        "P2-B holdout items. Threshold frozen on the P2 val items "
        "(0.30–0.70 sweep; fusion-domain pairs for 6ch arms, S2 legs for "
        "V7-A). stage_d_eval (26 units) and the sealed Reserve cells are "
        "asserted disjoint from everything used (never read).")
    add("")
    add("## 6. Results")
    add("")
    if stats:
        add("### 6.1 Per-arm pooled holdout IoU @thr_frozen")
        add("")
        add("| arm | mean | sd | per-seed |")
        add("|---|---|---|---|")
        for a in "ABCDE":
            st = (stats.get("per_arm") or {}).get(a) or {}
            if st.get("mean_iou") is not None:
                add(f"| V7-{a} | {st['mean_iou']:.4f} | {st['sd_iou']:.4f} | "
                    f"{', '.join(f's{k}={v:.4f}' for k, v in st['per_seed'].items())} |")
        add("")
        add("### 6.2 Paired seed-level deltas (exact two-sided Wilcoxon)")
        add("")
        for blk in stats.get("paired_comparisons", []):
            if "per_seed_delta" not in blk:
                add(f"- **{blk['comparison']}** — {blk.get('status')}")
                continue
            wp = (blk["wilcoxon"] or {}).get("p_exact_two_sided")
            add(f"- **{blk['comparison']}**: mean delta "
                f"{blk['mean_delta']:+.4f} IoU, improved/worse "
                f"{blk['n_pairs_improved']}/{blk['n_pairs_worse']}, "
                f"p={wp} (n={blk['n_pairs_improved'] + blk['n_pairs_worse']})")
        add("")
    add("## 7. Development decisions")
    add("")
    add("1. **V7 = C5, not a new architecture.** V7 reuses prototype C's C5 "
        "LightHybridNet verbatim (it already implements the 1/8 windowed "
        "attention + full-res decoder + skips to 1/1). The V7 'concept' adds "
        "the six-channel stem and A4 supervision on top — both are data/"
        "supervision deltas, not architecture changes.")
    add("2. **C4 deep supervision kept** (V7-D): the aux heads are part of "
        "the C4 config identity in prototype C; aux losses are applied with "
        "the arm's supervision semantics (c2_bce_soft for A4 arms) so the "
        "aux heads stay trained.")
    add("3. **Matched cohort for all arms, including V7-A** (S2 legs of the "
        "same pairs) — the PB s2only date-matched convention, so the 6ch "
        "contrast is not confounded by cohort changes.")
    add("4. **Eval domain**: 6ch arms evaluate on fusion pairs; V7-A on the "
        "S2 legs of the same pairs (identical product set as the frozen P2-B "
        "holdout). Slight eval-mask difference (optical & SAR intersection "
        "vs optical-only) is inherited from the PB matched design.")
    add("5. **A4 pool-exact recalibration** on the actual matched training "
        "pool (no clamp, no fallback; p5 infeasibility hard error) — pw_rec "
        "and the achieved fixed point p* are recorded per run.")
    add("6. **Patch-geometry caches live in this run root** keyed by "
        "product-id sha; the p6_prototype_c cache is never written.")
    add("7. **Calibration** (new, thin): pooled Brier + 10-bin ECE + base "
        "rate on holdout eval pixels at raw probability level.")
    add("")
    add("## 8. Limitations")
    add("")
    add("- SILVER CMSA_2020 labels; exploratory protocol (no GOLD-verified "
        "confirmation cohort; stage_d_eval untouched).")
    add("- 16-cell holdout, 36 eval products; n=5 seeds per arm — the "
        "smallest attainable exact two-sided Wilcoxon p is 0.0625; "
        "NOT_DISTINGUISHABLE verdicts are expected and are reported as such.")
    add("- Threshold frozen on 3 P2 val items (inherited lottery; thr05 "
        "reported as the secondary that removes that degree of freedom).")
    add("- The matched cohort (≈98/100 units) is a subset of the k=100 clu "
        "selections; REUSED baseline rows (U-Net/SegFormer/C4/C5) come from "
        "the FULL clu cohorts and are therefore NOT strictly cohort-identical "
        "to the V7 arms — marked in the CSV and used only as context.")
    add("- Six-channel results must not be read as SAR information gains "
        "(Phase VI architecture-confound finding).")
    add("- GPU nondeterminism: run-to-run numeric trajectories differ; all "
        "comparisons are seed-paired within identical recipes.")
    add("")
    REPORT_MD.write_text("\n".join(L))
    print("wrote", REPORT_MD)


# ---------------- main -------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["plan", "run", "run-one", "status",
                                        "collect", "analyze", "report"],
                    default="plan")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--wait-hours", type=float, default=12.0)
    ap.add_argument("--wait-sec", type=float, default=600.0,
                    help="sleep when at GPU capacity (mandate: 600-900)")
    ap.add_argument("--poll-sec", type=float, default=15.0)
    a = ap.parse_args()
    if a.wait_sec < 600 or a.wait_sec > 900:
        a.wait_sec = min(900.0, max(600.0, a.wait_sec))
    if a.stage == "plan":
        for s in build_matrix():
            print(s["run_id"], ARM_DESC[s["arm"]][:60])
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
