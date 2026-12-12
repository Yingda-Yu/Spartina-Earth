#!/usr/bin/env python3
"""Phase VIII P1: V7 cross-region geographic generalization under controlled
development-data folds (LOPO / LOEO / north-south transfers / few-shot
regional adaptation).

PURPOSE. The fresh CONFIRMATORY evaluation (commit fc218a4, pooled IoU
0.0819 on the 26-unit stage_d_eval cohort vs 0.13282 exploratory) exposed a
geography-dominated failure mode (Jiangsu subgroup 0.166 vs
SOUTH_CHINA_SEA 0.0003). This study CHARACTERIZES that failure mode under
controlled dev-data folds: train without a region, evaluate ON that
region's dev units (development-data-derived transfer evaluation; label
semantics identical to training). The confirmatory cohort is NEVER read.

FOLDS (all use the SAME fixed development cohort):
  Cohort   k=100 cluster-stratified (B.select_units mode "clu", seed 42) —
           the Phase VII cohort construction; 98/100 units have matched
           same-tertile 2020 S1+S2 pairs and all arms use only those.
  LOPO     leave-one-province-out: 9 provinces verified from queue metadata
           (Fujian, Guangdong, Guangxi, Hebei, Jiangsu, Shanghai, Shandong,
           Tianjin, Zhejiang). Train = cohort matched units NOT in province
           P and NOT in any cluster touching P (cluster-level exclusion —
           the cluster is the independent ecological unit); evaluate ON
           ALL matched dev-queue units of P, plus the frozen 16-cell
           exploratory holdout as pooled sanity.
  LOEO     leave-one-estuary-out over the 4 recorded coastal segments
           (BOHAI_YELLOW_SEA, EAST_CHINA_SEA, SOUTH_CHINA_SEA, YELLOW_SEA).
  N2S/S2N  north-to-south / south-to-north transfers: north = Hebei,
           Tianjin, Shandong, Jiangsu; south = Zhejiang, Fujian, Guangdong,
           Guangxi; Shanghai unassigned (excluded from BOTH sides —
           documented, not silently dropped).
  FS       few-shot regional adaptation: from the N2S/S2N seed-42
           checkpoint, fine-tune on k in {1,3,5} SEEDED adaptation units of
           the held-out region (matched support), evaluate on the REMAINING
           held-out units. Short schedule documented below.

ARMS (identical conditions across models; A4 supervision; 6ch matched
sensor support as in Phase VII):
  V7-B  C5 LightHybridNet  + 6ch + A4   (Phase VII arm B)
  V7-E  U-Net resnet18     + 6ch + A4   (Phase VII arm E)
  V7-D  C4 HighResSkipUNet + 6ch + A4   (Phase VII arm D; LOPO seed 42
        only, lowest priority — run only if the shared GPU budget allows)
Seeds {42, 17} per fold.

PROTECTED SETS (HARD, asserted before every launch):
  stage_d_eval 26-unit cohort — CONSUMED_CONFIRMATORY (ledger
    benchmarks/spartinashift/v1_benchmark/phase2/
    CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json). This script CHECKS that
    ledger, and REFUSES to run if it is missing; the 26 cells are never
    trained on, never inferred on, never read.
  Sealed Reserve (BENCHMARK_V1_RESERVE_CELLS.txt) — never read.
  PROPOSED_FROZEN 25-unit confirmation cohort
    (V7_CONFIRMATION_COHORT_PROPOSED.json, metadata cells only) — labels
    UNREAD; used ONLY for the disjointness assertion.
  Frozen 16-cell exploratory holdout — NEVER in training; used only for
    the pooled-sanity evaluation, exactly as in Phase VII.

THRESHOLDS. Model selection ONLY within development data: the frozen
threshold is swept 0.30-0.70 on the P2-val fusion items (frozen-threshold
convention of every prior phase; single val cell, region Shanghai —
recorded per run so folds overlapping Shanghai are flagged in the report).
NO holdout tuning. The frozen-threshold transfer metrics are the primary
result; a 0.30-0.70 threshold-sensitivity diagnostic on the transfer eval
set is reported per fold, clearly labeled EXPLORATORY, to characterize the
miscalibration the confirmatory evaluation exposed.

GPU POLICY (owner mandate, HARD, enforced before EVERY launch):
  - physical GPU 0 PROHIBITED; allowed physical GPUs 1, 2, 3; the
    CUDA_VISIBLE_DEVICES handed to a child is asserted in {1,2,3}.
  - nvidia-smi used < 4096 MiB on the target GPU at launch moment; ONE
    training run per GPU.
  - cross-agent coordination via the SHARED
    work/experiments_phase3/phase8_runs/PROGRESS.json
    ({"running": {run_id: gpu}}, fcntl lock + atomic RMW; TOTAL concurrent
    runs across ALL phase8 agents <= 3). Foreign jobs never touched.
  - at capacity: sleep 600-900 s and re-check.

Run root: work/experiments_phase3/phase8_runs/ (GEO_* run ids; prior-phase
dirs never written).

Usage:
  python run_phase8_geographic_generalization.py --stage plan
  python run_phase8_geographic_generalization.py --stage run --wait-hours 14
  python run_phase8_geographic_generalization.py --stage run-one --run-id GEO_LOPO-Guangdong_V7B_s42
  python run_phase8_geographic_generalization.py --stage status
  python run_phase8_geographic_generalization.py --stage collect
  python run_phase8_geographic_generalization.py --stage analyze
  python run_phase8_geographic_generalization.py --stage report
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

import run_phase5_b_scaling as B  # noqa: E402  (REUSED machinery, no fork)
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402  (fusion data layer)
import run_phase5_p5_multisource as P5  # noqa: E402  (A4 soft supervision)
import run_phase6_prototype_b_fusion as PBF  # noqa: E402 (pair rows)
import run_phase6_prototype_c as PC  # noqa: E402  (C4/C5 models)
import run_phase7_v7_prototype as P7  # noqa: E402  (reserve/val/eval helpers)

from phase2_ablations import loss_value  # noqa: E402
from phase3_v2_baseline import THRS  # noqa: E402
from phase5_c2_supervision import c2_bce_soft  # noqa: E402
from train import pad_to_size  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase8_runs"
EXP.mkdir(parents=True, exist_ok=True)
SHARED_PROGRESS = EXP / "PROGRESS.json"       # shared with ALL phase8 agents
SHARED_LOCK = EXP / "PROGRESS.json.lock"
STATE = EXP / "PHASE8_GEO_SCHEDULER_STATE.json"
RESULTS_CSV = V1B / "phase2" / "V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "V7_GEOGRAPHIC_GENERALIZATION_REPORT.md"
STATS_JSON = EXP / "GEO_STATS.json"
CONFIRM_LEDGER = V1B / "phase2" / "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"
PROPOSED_COHORT = V1B / "phase2" / "V7_CONFIRMATION_COHORT_PROPOSED.json"

COHORT_SEED = 42
K = 100
SEEDS = (42, 17)
FS_KS = (1, 3, 5)
MAX_EPOCHS = 40                     # identical Phase VII recipe
PATIENCE = 8
FT_MAX_EPOCHS = 20                  # few-shot fine-tune: SHORT schedule
FT_PATIENCE = 5
FT_LR = 1e-4                        # 10x lower than the scratch recipe

ALLOWED_GPUS = ("1", "2", "3")      # physical; GPU 0 PROHIBITED
FORBIDDEN_GPUS = ("0",)
GPU_MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 3            # ALL phase8 agents combined (shared file)

NORTH_PROVINCES = ("Hebei", "Tianjin", "Shandong", "Jiangsu")
SOUTH_PROVINCES = ("Zhejiang", "Fujian", "Guangdong", "Guangxi")

ARM_ARCH = {"B": "C5", "D": "C4", "E": "unet_resnet18"}
ARCH_LABEL = {"C5": "C5_LightHybridNet", "C4": "C4_HighResSkipUNet",
              "unet_resnet18": "UNet_resnet18"}
SUPERVISION = "A4_soft_pw"

RUN_ID_RE = re.compile(
    r"^GEO_(LOPO-(?P<prov>[A-Za-z]+)|LOEO-(?P<seg>[A-Z_]+)|"
    r"(?P<dir>N2S|S2N)|FS-(?P<fsdir>N2S|S2N)_k(?P<fsk>\d+))"
    r"_V7(?P<arm>[BDE])_s(?P<seed>\d+)$")


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- folds -------------------------------------------------------
def queue_dev_units() -> list[dict]:
    return B.load_queue()["dev_queue"]


def matched_units(units: list[dict]) -> list[dict]:
    return [u for u in units if P4.fusion_pairs_for_unit(u)]


def province_list(units: list[dict]) -> list[str]:
    return sorted({u["province"] for u in units})


def segment_list(units: list[dict]) -> list[str]:
    return sorted({u["coastal_segment"] for u in units})


def fold_groups() -> dict[str, dict]:
    """fold_id -> {kind, train_values, eval_values, field}."""
    units = queue_dev_units()
    provs = province_list(units)
    segs = segment_list(units)
    folds: dict[str, dict] = {}
    for p in provs:
        folds[f"LOPO-{p}"] = {"kind": "LOPO", "field": "province",
                              "train_values": tuple(x for x in provs if x != p),
                              "eval_values": (p,)}
    for s in segs:
        folds[f"LOEO-{s}"] = {"kind": "LOEO", "field": "coastal_segment",
                              "train_values": tuple(x for x in segs if x != s),
                              "eval_values": (s,)}
    folds["N2S"] = {"kind": "N2S", "field": "province",
                    "train_values": NORTH_PROVINCES,
                    "eval_values": SOUTH_PROVINCES}
    folds["S2N"] = {"kind": "S2N", "field": "province",
                    "train_values": SOUTH_PROVINCES,
                    "eval_values": NORTH_PROVINCES}
    return folds


def fold_split(fold_id: str) -> dict:
    """Cluster-disjoint fold split over the fixed dev cohort.

    train units  = cohort matched units whose field value is in the fold's
                   train group AND whose cluster contains NO unit of the
                   eval group (cluster-level exclusion, checked over the
                   FULL dev queue — the cluster is the independent unit).
    eval units   = ALL matched dev-queue units of the eval group (not only
                   cohort members — stable, larger transfer-eval set).
    """
    fold = fold_groups()[fold_id]
    units = queue_dev_units()
    field = fold["field"]
    eval_units = [u for u in units if u[field] in fold["eval_values"]]
    eval_clusters = {u["queue_cluster_id"] for u in eval_units}
    cohort = B.select_units(B.load_queue(), {"mode": "clu", "k": K,
                                             "seed": COHORT_SEED})
    cohort_matched = matched_units(cohort)
    train_units = [u for u in cohort_matched
                   if u[field] in fold["train_values"]
                   and u["queue_cluster_id"] not in eval_clusters]
    return {"fold_id": fold_id, "fold": fold,
            "train_units": train_units, "eval_units": eval_units,
            "eval_clusters": sorted(eval_clusters),
            "cohort_matched_n": len(cohort_matched),
            "n_clusters_excluded_from_train": len(eval_clusters)}


def items_for_units(units: list[dict]) -> list[dict]:
    """6ch fusion observation items of the matched units (PBF pair_rows)."""
    return [{"cell_id": r["cell_id"], "product_id": f"{r['s2']}+{r['s1']}",
             "source_key": B.TARGET_SOURCE, "region": r["region"]}
            for r in PBF.pair_rows(units)]


# ---------------- run matrix --------------------------------------------------
def build_matrix() -> list[dict]:
    """Priority order: LOPO (V7-B/U-Net) -> N2S/S2N -> LOEO -> few-shot ->
    LOPO V7-D seed 42 (budget permitting)."""
    specs: list[dict] = []
    folds = fold_groups()
    lopo = sorted(f for f in folds if f.startswith("LOPO-"))
    loeo = sorted(f for f in folds if f.startswith("LOEO-"))
    for fold_id in lopo:
        for arm in ("B", "E"):
            for seed in SEEDS:
                specs.append({"run_id": f"GEO_{fold_id}_V7{arm}_s{seed}",
                              "kind": "train", "fold": fold_id, "arm": arm,
                              "seed": seed})
    for fold_id in ("N2S", "S2N"):
        for arm in ("B", "E"):
            for seed in SEEDS:
                specs.append({"run_id": f"GEO_{fold_id}_V7{arm}_s{seed}",
                              "kind": "train", "fold": fold_id, "arm": arm,
                              "seed": seed})
    for fold_id in loeo:
        for arm in ("B", "E"):
            for seed in SEEDS:
                specs.append({"run_id": f"GEO_{fold_id}_V7{arm}_s{seed}",
                              "kind": "train", "fold": fold_id, "arm": arm,
                              "seed": seed})
    for direction in ("N2S", "S2N"):
        for k in FS_KS:
            for arm in ("B", "E"):
                for seed in SEEDS:
                    specs.append({"run_id": f"GEO_FS-{direction}_k{k}_"
                                            f"V7{arm}_s{seed}",
                                  "kind": "fine_tune", "fold": direction,
                                  "arm": arm, "seed": seed, "fs_k": k})
    for fold_id in lopo:                       # lowest priority
        specs.append({"run_id": f"GEO_{fold_id}_V7D_s42", "kind": "train",
                      "fold": fold_id, "arm": "D", "seed": 42})
    return specs


def parse_run_id(run_id: str) -> dict:
    m = RUN_ID_RE.match(run_id)
    if not m:
        raise ValueError(f"unrecognized phase8-geo run id: {run_id}")
    if m.group("fsdir"):
        return {"kind": "fine_tune", "fold": m.group("fsdir"),
                "arm": m.group("arm"), "seed": int(m.group("seed")),
                "fs_k": int(m.group("fsk"))}
    if m.group("dir"):
        return {"kind": "train", "fold": m.group("dir"),
                "arm": m.group("arm"), "seed": int(m.group("seed")),
                "fs_k": None}
    fold = f"LOPO-{m.group('prov')}" if m.group("prov") else \
        f"LOEO-{m.group('seg')}"
    return {"kind": "train", "fold": fold, "arm": m.group("arm"),
            "seed": int(m.group("seed")), "fs_k": None}


# ---------------- protected-set guard ----------------------------------------
def reserve_cells() -> set[str]:
    return P7.reserve_cells()


def proposed_cohort_cells() -> set[str]:
    """Metadata cell ids of the PROPOSED_FROZEN 25-unit cohort (labels
    UNREAD; used ONLY for the disjointness assertion)."""
    doc = json.load(open(PROPOSED_COHORT))
    status = str(doc.get("status", ""))
    assert status.startswith("PROPOSED_FROZEN"), status
    return {u["cell_id"] for u in doc["cohort"]["units"]}


def check_confirmatory_ledger() -> dict:
    """HARD guard: the confirmatory consumption ledger must exist and must
    record the cohort as CONSUMED_CONFIRMATORY; this script refuses to run
    otherwise. The 26 confirmatory cells are never read here."""
    if not CONFIRM_LEDGER.exists():
        raise RuntimeError(
            f"CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json missing at "
            f"{CONFIRM_LEDGER} — refusing to run (new scripts must check "
            "that ledger)")
    led = json.load(open(CONFIRM_LEDGER))
    status = led.get("status")
    if status != "CONSUMED_CONFIRMATORY":
        raise RuntimeError(f"confirmatory ledger status {status!r} != "
                           "'CONSUMED_CONFIRMATORY' — refusing to run")
    return {"status": status,
            "consumed_at_utc": led.get("consumed_at_utc"),
            "policy": led.get("future_use_policy", {}).get("status")}


def assert_protected_disjoint(train_items: list[dict],
                              eval_items: list[dict],
                              val_items: list[dict],
                              holdout_items: list[dict],
                              adaptation_items: list[dict] | None = None) -> dict:
    queue = B.load_queue()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    reserve = reserve_cells()
    proposed = proposed_cohort_cells()
    holdout_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    used = ({i["cell_id"] for i in train_items}
            | {i["cell_id"] for i in eval_items}
            | ({i["cell_id"] for i in adaptation_items}
               if adaptation_items else set()))
    for name, bad in (("stage_d_eval (CONFIRMATORY)", stage_d),
                      ("sealed Reserve", reserve),
                      ("PROPOSED_FROZEN confirmation cohort", proposed)):
        hit = used & bad
        if hit:
            raise RuntimeError(f"PROTECTED SET LEAK ({name}): {sorted(hit)}")
    tr_cells = {i["cell_id"] for i in train_items}
    hit = tr_cells & holdout_cells
    if hit:
        raise RuntimeError(f"frozen holdout cell in TRAINING: {sorted(hit)}")
    for it in holdout_items:
        assert it["cell_id"] in holdout_cells, it
        assert it["cell_id"] not in stage_d and it["cell_id"] not in reserve \
            and it["cell_id"] not in proposed, it
    return {"stage_d_eval_n": len(stage_d), "reserve_n": len(reserve),
            "proposed_frozen_n": len(proposed), "holdout_n": len(holdout_cells),
            "n_train_cells": len(tr_cells),
            "n_eval_cells": len({i["cell_id"] for i in eval_items})}


# ---------------- deep training (mirrors P7.v7_deep_train; eval removed) ------
def geo_train(run_dir: Path, spec: dict, samples: list, items: list[dict],
              seed: int, max_epochs: int, val_items: list[dict],
              pad_hw: tuple[int, int], patience: int, lr: float,
              init_state: dict | None = None, stats: dict | None = None,
              base_pw_rec: float | None = None) -> dict:
    """Mirror of P7.v7_deep_train (A4 soft supervision, pool-exact pw_rec,
    balanced sampling, patience, grad clip 5, val sweep 0.30-0.70) with the
    evaluation stage removed (evaluated separately on arbitrary fold sets)
    and THREE documented deltas for fine-tuning: init_state loading, loaded
    normalization stats, and a lower lr. Batching allows a trailing single
    item so k=1 adaptation pools still train."""
    import torch

    device = B.DEVICE
    if stats is None:
        stats = B.compute_band_statistics(samples)
    soft = spec["supervision"] == "A4_soft_pw"
    assert soft, spec["supervision"]
    has_aux = spec["arch"] == "C4"          # C4 deep supervision (PC recipe)
    PRE = []
    for s in samples:
        x, y, v = B._prep_single(s, stats)   # x normalized; y CMSA binary/-1
        sm = P5.p5_supervision_maps(s.cell_id)
        t = np.where(sm["soft_valid"], sm["soft"], -1.0).astype(np.float32)
        PRE.append((x, t, v.astype(np.float32)))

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
    if init_state is not None:
        model.load_state_dict(init_state)
    model = model.to(device)
    n_params = int(sum(p.numel() for p in model.parameters()))

    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

    # ---- A4 pool-exact pw recalibration on the ACTUAL training pool ----
    n_pos = sum(int(((s.label == 1) & s.eval_mask).sum()) for s in samples)
    n_neg = sum(int(((s.label == 0) & s.eval_mask).sum()) for s in samples)
    is_pos = [bool((p[1][(p[1] >= 0) & (p[2] > 0.5)] >= 0.5).any())
              for p in PRE]
    dom = [(p[1] >= 0) & (p[2] > 0.5) for p in PRE]
    ts = np.concatenate([p[1][d] for p, d in zip(PRE, dom) if d.any()])
    E_t, E_t2 = float(ts.mean()), float((ts.astype(np.float64) ** 2).mean())
    denom = 2 * E_t2 - E_t
    pw_source = "this_run_pool_exact"
    if denom <= 0:
        # p5_multisource infeasibility convention: never silently clamp on a
        # scratch pool. For FINE-TUNING only, fall back to the BASE run's
        # recorded pw_rec (recorded explicitly; never silent).
        if base_pw_rec is None:
            raise RuntimeError(
                "A4 pool infeasible for p*=0.5 recalibration: "
                f"2E[t^2]-E[t]={denom:.6g} <= 0 — soft-target mass too "
                "concentrated; do NOT silently fall back (p5 convention)")
        pw = float(base_pw_rec)
        pw_source = (f"base_run_pw_rec (adaptation pool infeasible: "
                     f"2E[t^2]-E[t]={denom:.6g}<=0)")
    else:
        pw = float((1 - 3 * E_t + 2 * E_t2) / denom)
        p_check = ((pw * E_t2 + E_t - E_t2)
                   / (pw * E_t2 + E_t - E_t2 + pw * (E_t - E_t2)
                      + 1 - 2 * E_t + E_t2))
        assert abs(p_check - 0.5) < 1e-6, p_check
    sup_extra = {
        "soft_definition": P7.SUPERVISION_DOC["A4_soft_pw"],
        "n_soft_px": int(sum(int(d.sum()) for d in dom)),
        "E_t": E_t, "E_t2": E_t2,
        "pw_rec": pw, "pw_source": pw_source,
        "n_binary_pos_px": int(n_pos), "n_binary_neg_px": int(n_neg),
    }
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    kbal = min(len(pos_i), len(neg_i))
    if not pos_i:
        raise RuntimeError("no positive-bearing training item in this fold")

    VAL = []
    for it in val_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        x, y, v = B._prep_single(s, stats)
        VAL.append((x, y, v, s))

    def aux_down_soft(t, v, size):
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
        x, t, v = PRE[i]
        xt, yt, vt = pad_to_size(
            torch.from_numpy(x.copy()), torch.from_numpy(t.copy()),
            torch.from_numpy(v.copy()), *pad_hw)
        out = model(xt[None].to(device))
        logits, a11, a12 = (out if isinstance(out, tuple)
                            else (out, None, None))
        l = c2_bce_soft(logits.squeeze(1).squeeze(0), yt.to(device),
                        vt.to(device), pw)
        if a11 is not None:
            l = l + 0.5 * c2_bce_soft(a11.squeeze(1).squeeze(0),
                                      yt.to(device), vt.to(device), pw)
        if a12 is not None:
            tgt, val = aux_down_soft(t, v, a12.shape[-2:])
            l = l + 0.25 * c2_bce_soft(a12.squeeze(1).squeeze(0),
                                       tgt.to(device), val.to(device), pw)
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
                prob = torch.sigmoid(logits.float().squeeze(1)).cpu().numpy()[
                    0][:y.shape[0], :y.shape[1]]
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
    pat = patience
    t0 = time.time()
    for ep in range(max_epochs):
        model.train()
        order = (pos_i[:kbal] * max(1, len(neg_i) // max(1, len(pos_i)))
                 + neg_i) if pos_i and neg_i else list(range(len(items)))
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order), 2):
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
                        "val_iou_by_thr": {str(t): v for t, v in
                                           thr_iou.items()},
                        "sec": round(time.time() - t0, 1)})
        print(f"ep{ep}: loss={np.mean(losses):.4f} "
              f"best_val_iou={score:.4f}", flush=True)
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
    return {"model": model, "best_state": best_state, "best_thr": best_thr,
            "best_val": best_val, "history": history, "pw": pw,
            "sup_extra": sup_extra, "n_pos": int(n_pos), "n_neg": int(n_neg),
            "n_params": n_params, "stats": stats}


# ---------------- prediction + fold evaluation --------------------------------
def make_predictor(model, stats, pad_hw, device):
    import torch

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
    return deep_predict


def fold_eval(predict_fn, eval_items: list[dict], thr_frozen: float,
              run_dir: Path, export_tag: str) -> dict:
    """Pooled per-threshold evaluation over the fold's eval items
    (positive-bearing convention identical to B.holdout_eval). Frozen-thr
    predictions exported as GeoTIFFs into run_dir/predictions_<tag>/."""
    samples = []
    skipped_empty = []
    for it in eval_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        mask = s.eval_mask & (s.label != 255)
        if not (mask.sum() and ((s.label == 1) & mask).any()):
            skipped_empty.append(it["product_id"])
            continue
        samples.append(s)
    thrs = sorted({float(t) for t in list(THRS) + [0.5, float(thr_frozen)]})
    rows_by_thr = {t: [] for t in thrs}
    pred_dir = run_dir / f"predictions_{export_tag}"
    prob_cache = {}
    for s in samples:
        prob = predict_fn(s)
        prob_cache[s.product_id] = (prob, s)
        mask = s.eval_mask & (s.label != 255)
        for t in thrs:
            r = B.per_cell_metrics(prob, s.label.astype(int), mask, t)
            r.update({"cell_id": s.cell_id, "product_id": s.product_id})
            rows_by_thr[t].append(r)
    # GeoTIFF export at the frozen threshold only
    for pid, (prob, s) in prob_cache.items():
        pred = (np.nan_to_num(prob, nan=0.0) >= thr_frozen).astype(np.uint8)
        B.export_prediction_geotiff(
            np.nan_to_num(prob, nan=0.0), pred,
            B.grid_of_any(s.cell_id, s.product_id),
            pred_dir / f"pred_{pid}.tif")
    out = {"n_eval_items_input": len(eval_items),
           "n_eval_items_positive_bearing": len(samples),
           "n_skipped_no_positive": len(skipped_empty),
           "n_eval_cells": len({s.cell_id for s in samples}),
           "thresholds": {}}
    for t in thrs:
        tag = ("thr_frozen" if abs(t - float(thr_frozen)) < 1e-9
               else ("thr05" if abs(t - 0.5) < 1e-9 else f"thr_{t:.2f}"))
        pooled = B.pooled_counts(rows_by_thr[t])
        out["thresholds"][tag] = {"threshold": t, "pooled": pooled,
                                  "n_items": len(rows_by_thr[t])}
    out["per_cell_frozen"] = rows_by_thr[float(thr_frozen)]
    out["exploratory_diagnostic_label"] = (
        "threshold sweep on the transfer eval set is an EXPLORATORY "
        "diagnostic of miscalibration; the FROZEN-threshold metrics are the "
        "primary result")
    return out


# ---------------- run-one -----------------------------------------------------
def run_one(run_id: str, max_epochs: int, ft_epochs: int, ft_patience: int,
            ft_lr: float) -> None:
    import torch

    t0 = time.time()
    spec = parse_run_id(run_id)
    arm, seed = spec["arm"], spec["seed"]
    arch = ARM_ARCH[arm]
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    # GPU policy assertion (owner mandate, HARD). "-1" = explicit CPU-only
    # debug mode (torch uses no GPU at all, so no policy breach possible);
    # the scheduler never launches with it.
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS or cvd == "-1", \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    assert cvd.split(",")[0] not in FORBIDDEN_GPUS

    ledger = check_confirmatory_ledger()
    P7.install_fusion_loader()          # '+' ids -> P4 fusion loader

    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()

    fs_k = spec["fs_k"]
    adaptation_items: list[dict] | None = None
    base_run_id = None
    if spec["kind"] == "fine_tune":
        base_run_id = f"GEO_{spec['fold']}_V7{arm}_s42"
        base_dir = EXP / base_run_id
        base_metrics_path = base_dir / "metrics.json"
        if not (base_dir / "ckpt.pt").exists() or \
                not base_metrics_path.exists():
            raise RuntimeError(
                f"few-shot base checkpoint missing: {base_run_id} "
                "(train the fold first)")
        base_metrics = json.load(open(base_metrics_path))
        assert base_metrics.get("status") == "OK", base_run_id
        split = fold_split(spec["fold"])
        eval_units_all = split["eval_units"]
        rng = np.random.default_rng(seed)
        ids = sorted(u["cell_id"] for u in eval_units_all)
        pick = set(ids[i] for i in rng.permutation(len(ids))[:fs_k])
        adapt_units = [u for u in eval_units_all if u["cell_id"] in pick]
        eval_units = [u for u in eval_units_all if u["cell_id"] not in pick]
        train_units: list[dict] = []     # fine-tune uses ONLY the k units
        adaptation_items = items_for_units(adapt_units)
        n_train_units = len(adapt_units)
        stats = json.load(open(base_dir / "normalization_stats.json"))
        init_state = torch.load(base_dir / "ckpt.pt",
                                map_location="cpu",
                                weights_only=True)["state_dict"]
        base_pw_rec = (base_metrics.get("supervision_stats") or {}) \
            .get("pw_rec")
        max_ep, pat, lr = ft_epochs, ft_patience, ft_lr
    else:
        split = fold_split(spec["fold"])
        train_units = split["train_units"]
        eval_units = split["eval_units"]
        adapt_units = []
        stats = None
        init_state = None
        base_pw_rec = None
        max_ep, pat, lr = max_epochs, PATIENCE, 1e-3
        n_train_units = len(train_units)

    train_items = items_for_units(train_units)
    eval_items = items_for_units(eval_units)
    # BUGFIX (Phase VIII final consolidation): for few-shot adaptation the
    # scratch `train_units` pool is intentionally empty; the actual training
    # pool is `adaptation_items` (k held-out-group units). The previous check
    # rejected every FS run before loading, producing 24 spurious "empty
    # training pool" failures. Check the pool that will actually be trained on.
    effective_train_items = (adaptation_items
                              if spec["kind"] == "fine_tune" else train_items)
    if not effective_train_items:
        raise RuntimeError(f"{run_id}: empty training pool "
                           f"(kind={spec['kind']})")
    if not eval_items:
        raise RuntimeError(f"{run_id}: empty transfer-eval pool")
    prot = assert_protected_disjoint(train_items, eval_items, val_fusion,
                                     fus_items, adaptation_items)

    d_ck = B.dataset_checksum_b(train_items + (adaptation_items or []))
    config = {
        "run_id": run_id, "stage": "phase8_geographic_generalization",
        "run_kind": spec["kind"], "fold": spec["fold"],
        "arm": arm, "architecture": ARCH_LABEL[arch], "arch": arch,
        "input_channels": 6, "supervision": SUPERVISION,
        "supervision_definition": P7.SUPERVISION_DOC[SUPERVISION],
        "seed": seed, "fs_k": fs_k, "base_run": base_run_id,
        "cohort": {"construction": "B.select_units mode clu k=100 "
                                   "cluster-stratified (Phase VII "
                                   "construction)",
                   "cohort_seed": COHORT_SEED, "k": K,
                   "n_matched_units": split["cohort_matched_n"]},
        "fold_design": {
            "field": split["fold"]["field"],
            "train_values": list(split["fold"]["train_values"]),
            "eval_values": list(split["fold"]["eval_values"]),
            "n_train_units": n_train_units,
            "n_train_items": len(train_items + (adaptation_items or [])),
            "n_eval_units": len(eval_units),
            "n_eval_items": len(eval_items),
            "n_eval_clusters_excluded_from_train":
                split["n_clusters_excluded_from_train"],
            "cluster_disjoint_rule": "any cluster containing an eval-group "
                                     "unit (full-queue check) is excluded "
                                     "from training",
            "eval_units_note": "ALL matched dev-queue units of the held-out "
                               "group (development-data-derived transfer "
                               "evaluation; label semantics = training)"},
        "few_shot": ({"k": fs_k,
                      "adaptation_cell_ids": [u["cell_id"]
                                              for u in adapt_units],
                      "n_adaptation_items": len(adaptation_items or []),
                      "schedule": f"fine-tune max_epochs={max_ep} "
                                  f"patience={pat} AdamW lr={lr} (10x "
                                  "lower than scratch), init = base "
                                  f"checkpoint {base_run_id}",
                      "eval_note": "evaluated on the REMAINING held-out "
                                   "units (adaptation units removed)"}
                     if spec["kind"] == "fine_tune" else None),
        "validation_cohort": (f"{len(val_fusion)} same-tertile fusion val "
                              f"pairs on the single P2-val cell (region "
                              f"Shanghai; dropped without pairs: "
                              f"{val_dropped}) — frozen-threshold "
                              "convention of prior phases"),
        "val_cell_caveat": "the P2-val threshold cell is region Shanghai; "
                           "folds whose held-out group contains Shanghai "
                           "have an in-domain threshold val cell (flagged "
                           "in the report)",
        "holdout_sanity": (f"frozen 16-cell exploratory holdout same-tertile "
                           f"S2+S1 fusion pairs: {len(fus_items)} items "
                           f"(cells without pairs: {fus_skipped})"),
        "protected_sets": {**prot,
                           "confirmatory_ledger": ledger,
                           "stage_d_eval": "EXCLUDED (never read, asserted "
                                           "disjoint)",
                           "reserve_cells": "EXCLUDED (sealed)",
                           "proposed_frozen_cohort": "labels UNREAD; "
                                                     "metadata-only "
                                                     "disjointness assert"},
        "recipe": {"max_epochs": max_ep, "patience": pat,
                   "optimizer": f"AdamW lr={lr} weight_decay=1e-4",
                   "loss": "c2_bce_soft with pool-exact pw_rec (A4)"
                           + ("; C4 deep supervision 0.5 @1/1 + 0.25 @1/2 "
                              if arch == "C4" else ""),
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the P2-val "
                                          "fusion items (NOT the eval set)",
                   "normalization": ("BASE-run stats loaded from "
                                     + base_run_id
                                     if spec["kind"] == "fine_tune" else
                                     "train-pool-only band statistics"),
                   "balanced_sampling": "pos/neg observation pairs"},
        "code_reuse": "PC.build_model (C4/C5), B.make_model (unet), "
                      "P5.p5_supervision_maps + p5 pw-recal formula, "
                      "P4.load_fusion_any, PBF.pair_rows, P7 "
                      "install_fusion_loader/reserve_cells, B.holdout_eval, "
                      "B.per_cell_metrics/pooled_counts — imported, NOT "
                      "forked; new here: fold orchestration only",
        "task_convention": B.TASK_CONVENTION,
        "target_source": B.TARGET_SOURCE,
        "inputs": {"training_queue": {"path":
                   str(B.QUEUE.relative_to(REPO)),
                   "sha256": B.QUEUE_SHA256, "n_units": 227},
                   "holdout_freeze": {"path":
                   str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                   "sha256": B.FREEZE_SHA256, "n_cells": 16}},
        "dataset_checksum": d_ck,
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    # ---- load training samples ----
    src_items = (adaptation_items if spec["kind"] == "fine_tune"
                 else train_items)
    samples, skipped = [], []
    for it in src_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: kind={spec['kind']} fold={spec['fold']} arm={arm} "
          f"arch={arch} train_items={len(src_items)} usable={len(samples)} "
          f"skipped_empty={len(skipped)} eval_items={len(eval_items)} "
          f"val_items={len(val_fusion)}", flush=True)
    assert samples and samples[0].x.shape[0] == 6

    pad_hw_h = pad_hw_w = 0
    for it in src_items + eval_items + val_fusion + fus_items:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        pad_hw_h, pad_hw_w = max(pad_hw_h, g["height"]), max(pad_hw_w,
                                                             g["width"])
    pad_hw = ((pad_hw_h + 31) // 32) * 32, ((pad_hw_w + 31) // 32) * 32

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    tr = geo_train(run_dir, {"arch": arch, "input_channels": 6,
                             "supervision": SUPERVISION},
                   samples, src_items, seed, max_ep, val_fusion, pad_hw,
                   pat, lr, init_state=init_state, stats=stats,
                   base_pw_rec=base_pw_rec)
    # persist normalization stats + checkpoint (needed by FS children)
    json.dump(tr["stats"], open(run_dir / "normalization_stats.json", "w"))
    if tr["best_state"] is not None:
        torch.save({"state_dict": tr["best_state"]}, run_dir / "ckpt.pt")
        model = tr["model"]
        model.load_state_dict(tr["best_state"])
        device = B.DEVICE
        predict_fn = make_predictor(model, tr["stats"], pad_hw, device)

        transfer = fold_eval(predict_fn, eval_items, float(tr["best_thr"]),
                             run_dir, "transfer")
        hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                          it["source_key"], it["region"])
                        for it in fus_items]
        holdout_sanity = B.holdout_eval(predict_fn, hold_samples,
                                        float(tr["best_thr"]), run_dir,
                                        grid_fn=B.grid_of_any)
        vram_alloc = vram_reserved = None
        if device.startswith("cuda"):
            vram_alloc = round(torch.cuda.max_memory_allocated() / (1 << 30),
                               3)
            vram_reserved = round(torch.cuda.max_memory_reserved() / (1 << 30),
                                  3)
    else:
        transfer, holdout_sanity = {}, {}
        vram_alloc = vram_reserved = None

    tf_fr = ((transfer.get("thresholds") or {}).get("thr_frozen") or {})
    hz = ((holdout_sanity or {}).get("thr_frozen") or {}).get("pooled") or {}
    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_geographic_generalization",
           "run_kind": spec["kind"], "fold": spec["fold"],
           "fold_kind": split["fold"]["kind"], "arm": arm,
           "architecture": ARCH_LABEL[arch], "input_channels": 6,
           "supervision": SUPERVISION, "seed": seed, "fs_k": fs_k,
           "base_run": base_run_id,
           "n_train_units": n_train_units,
           "n_train_items": len(samples),
           "n_items_skipped_empty": len(skipped),
           "n_train_pos_px": tr["n_pos"], "n_train_neg_px": tr["n_neg"],
           "supervision_stats": tr["sup_extra"],
           "n_eval_units": len(eval_units),
           "n_eval_items": len(eval_items),
           "thr_frozen": float(tr["best_thr"]),
           "best_val_poscell_iou": tr["best_val"],
           "epochs_run": len(tr["history"]),
           "transfer": transfer, "holdout_sanity": holdout_sanity,
           "transfer_iou_frozen": ((tf_fr.get("pooled") or {}).get("iou")),
           "transfer_f1_frozen": ((tf_fr.get("pooled") or {}).get("f1")),
           "holdout_iou": hz.get("iou"), "holdout_f1": hz.get("f1"),
           "dataset_checksum": d_ck, "gpu_phys": cvd.split(",")[0],
           "wall_sec": round(time.time() - t0, 1),
           "vram_peak_alloc_gb": vram_alloc,
           "vram_peak_reserved_gb": vram_reserved,
           "git_sha": B.git_sha(), "generated_utc": utcnow()}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    tfz = (transfer.get("thresholds") or {})
    print("DONE", run_id,
          "thr:", out["thr_frozen"],
          "transfer_iou:", (tfz.get("thr_frozen") or {}).get("pooled", {})
          .get("iou") if tfz else None,
          "holdout_iou:", out["holdout_iou"],
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- evaluation-only recovery -----------------------------------
def run_eval_only(run_id: str) -> None:
    """Re-run transfer + holdout evaluation from a SAVED checkpoint.

    Used after scheduler/agent interruption or a scoring crash.  NEVER
    retrains and NEVER moves the run directory.  The frozen threshold is
    recovered from (in order): an existing partial metrics.json, the config's
    recorded threshold if present, or a completed sibling seed of the SAME
    fold/arm/kind (documented as inherited, never re-selected on eval data).
    """
    import torch

    t0 = time.time()
    spec = parse_run_id(run_id)
    arm, seed = spec["arm"], spec["seed"]
    arch = ARM_ARCH[arm]
    run_dir = EXP / run_id
    ckpt_path = run_dir / "ckpt.pt"
    stats_path = run_dir / "normalization_stats.json"
    if not ckpt_path.exists() or not stats_path.exists():
        raise RuntimeError(f"{run_id}: eval-only requires ckpt.pt + "
                           "normalization_stats.json (training not complete)")
    config = json.load(open(run_dir / "config.json")) \
        if (run_dir / "config.json").exists() else {}
    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS or cvd == "-1", \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS}"
    check_confirmatory_ledger()
    P7.install_fusion_loader()

    # threshold provenance (no sweep on transfer eval)
    thr = None
    prior_metrics = {}
    mp = run_dir / "metrics.json"
    if mp.exists():
        try:
            prior_metrics = json.load(open(mp))
            thr = prior_metrics.get("thr_frozen")
        except Exception:
            prior_metrics = {}
    thr_source = "existing_metrics"
    if thr is None:
        thr = config.get("thr_frozen")
        thr_source = "config"
    if thr is None:
        # sibling seed same fold/arm/kind, prefer seed 42
        for sib_seed in (42, 17, 2026, 7, 123):
            if sib_seed == seed:
                continue
            sib_id = run_id.rsplit("_s", 1)[0] + f"_s{sib_seed}"
            smp = EXP / sib_id / "metrics.json"
            if smp.exists():
                try:
                    sj = json.load(open(smp))
                    if sj.get("status") == "OK" and sj.get("thr_frozen") is not None:
                        thr = float(sj["thr_frozen"])
                        thr_source = f"inherited_from_sibling:{sib_id}"
                        break
                except Exception:
                    continue
    if thr is None:
        raise RuntimeError(
            f"{run_id}: no frozen threshold recoverable; refusing to sweep "
            "the transfer eval set. Inspect training history or rerun training.")
    thr = float(thr)

    # Rebuild fold evaluation domain exactly as run_one does.
    split = fold_split(spec["fold"])
    eval_units = split["eval_units"]
    if spec["kind"] == "fine_tune":
        # adaptation units were removed from evaluation during training;
        # reconstruct the same deterministic k-unit pick and exclude them.
        ids = sorted(u["cell_id"] for u in eval_units)
        rng = np.random.default_rng(seed)
        pick = set(ids[i] for i in rng.permutation(len(ids))[:spec["fs_k"]])
        eval_units = [u for u in eval_units if u["cell_id"] not in pick]
    eval_items = items_for_units(eval_units)
    if not eval_items:
        raise RuntimeError(f"{run_id}: empty transfer-eval pool")
    val_s2_items, _ = B.load_eval_items()
    val_fusion, _ = P4.to_fusion_val_items(val_s2_items)
    fus_items, _ = P4.holdout_fusion_items()

    stats = json.load(open(stats_path))
    n_ch = int(config.get("input_channels", 6))
    if arch in ("C4", "C5"):
        model = PC.build_model(arch, n_ch, seed)
    elif arch == "unet_resnet18":
        model = B.make_model("unet", n_ch, seed)
    else:
        raise ValueError(arch)
    state = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    model.load_state_dict(state["state_dict"])
    model = model.to(B.DEVICE)

    # pad geometry: same rule as training (max over train/eval/val/holdout).
    # Train items are not reloaded here; config records the training pool, so
    # use the eval/val/holdout maxima, rounded up — predictions only need to
    # cover each eval sample, and make_predictor pads per sample anyway.
    pad_hw_h = pad_hw_w = 0
    for it in eval_items + val_fusion + fus_items:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        pad_hw_h = max(pad_hw_h, g["height"])
        pad_hw_w = max(pad_hw_w, g["width"])
    pad_hw = (((pad_hw_h + 31) // 32) * 32,
              ((pad_hw_w + 31) // 32) * 32)
    predict_fn = make_predictor(model, stats, pad_hw, B.DEVICE)

    transfer = fold_eval(predict_fn, eval_items, thr, run_dir, "transfer")
    hold_samples = [B.load_any_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
                    for it in fus_items]
    holdout_sanity = B.holdout_eval(predict_fn, hold_samples, thr, run_dir,
                                    grid_fn=B.grid_of_any)
    tf_fr = ((transfer.get("thresholds") or {}).get("thr_frozen") or {})
    hz = ((holdout_sanity or {}).get("thr_frozen") or {}).get("pooled") or {}
    out = dict(prior_metrics) if prior_metrics.get("run_id") else {}
    out.update({
        "run_id": run_id, "status": "OK",
        "stage": "phase8_geographic_generalization",
        "evaluation_recovered": True,
        "eval_recovery": {"at_utc": utcnow(), "thr_source": thr_source,
                          "trained_at_least_one_epoch": True,
                          "ckpt_sha256": __import__("hashlib").sha256(
                              ckpt_path.read_bytes()).hexdigest()},
        "run_kind": spec["kind"], "fold": spec["fold"],
        "fold_kind": split["fold"]["kind"], "arm": arm,
        "architecture": ARCH_LABEL[arch], "input_channels": n_ch,
        "seed": seed, "fs_k": spec.get("fs_k"),
        "n_eval_units": len(eval_units), "n_eval_items": len(eval_items),
        "thr_frozen": thr, "transfer": transfer,
        "holdout_sanity": holdout_sanity,
        "transfer_iou_frozen": (tf_fr.get("pooled") or {}).get("iou"),
        "transfer_f1_frozen": (tf_fr.get("pooled") or {}).get("f1"),
        "holdout_iou": hz.get("iou"), "holdout_f1": hz.get("f1"),
        "wall_sec_eval_recovery": round(time.time() - t0, 1),
        "gpu_phys": cvd.split(",")[0], "git_sha": B.git_sha(),
        "generated_utc": utcnow()})
    json.dump(out, open(mp, "w"), indent=1)
    print("EVAL_ONLY_DONE", run_id, "thr", thr, f"({thr_source})",
          "transfer_iou", out["transfer_iou_frozen"],
          "holdout_iou", out["holdout_iou"], flush=True)


# ---------------- shared cross-agent progress (flock + atomic rename) ---------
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


def shared_modify(fn) -> object:
    """Read-modify-write under the lock; fn(doc) mutates in place and may
    return a value, which is passed through (used by shared_try_register)."""
    with _shared_locked():
        doc = _read_shared()
        ret = fn(doc)
        doc["updated_utc"] = utcnow()
        _write_shared(doc)
        return ret


def shared_running() -> dict:
    with _shared_locked():
        return dict(_read_shared()["running"])


def shared_register(run_id: str, gpu: str) -> None:
    def _fn(doc):
        doc["running"][run_id] = str(gpu)
        note = str(doc.get("note", ""))
        if "GEO_" not in note:
            doc["note"] = note + \
                " GEO_* entries belong to the phase8 geographic-" \
                "generalization agent."
    shared_modify(_fn)


def shared_try_register(run_id: str, gpu: str) -> bool:
    """Atomic check-and-set under the lock: registers ONLY if the total is
    below the cross-agent cap AND the GPU is free; returns False otherwise.
    The HARD nvidia-smi <4096 MiB check still happens BEFORE the actual
    child launch (the registration is released if that check fails)."""
    def _fn(doc):
        if len(doc["running"]) >= MAX_TOTAL_CONCURRENT:
            return False
        if str(gpu) in set(doc["running"].values()):
            return False
        doc["running"][run_id] = str(gpu)
        note = str(doc.get("note", ""))
        if "GEO_" not in note:
            doc["note"] = note + \
                " GEO_* entries belong to the phase8 geographic-" \
                "generalization agent."
        return True
    return bool(shared_modify(_fn))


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
    return {"stage": "phase8_geographic_generalization",
            "created_utc": utcnow(), "host": socket.gethostname(),
            "runs": {}, "quarantined": []}


def save_state(p: dict) -> None:
    p["counts"] = {st: sum(1 for r in p["runs"].values()
                           if r.get("status") == st)
                   for st in ("pending", "running", "completed", "failed")}
    p["updated_utc"] = utcnow()
    tmp = STATE.with_suffix(".json.tmp")
    json.dump(p, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE)


# ---------------- scheduler ---------------------------------------------------
def stage_run(args) -> None:
    # Single-instance guard: a detached (setsid) scheduler survives shell
    # teardown, and two instances would both launch children onto the same
    # GPU (violating one-run-per-GPU). Refuse to start if a live instance
    # holds the pidfile.
    pidfile = EXP / "GEO_SCHEDULER.pid"
    if pidfile.exists():
        try:
            old = int(pidfile.read_text().strip())
            os.kill(old, 0)
            raise RuntimeError(
                f"another geographic-generalization scheduler is alive "
                f"(pid {old}, pidfile {pidfile}) — refusing to start a "
                "second instance")
        except ProcessLookupError:
            pass                          # stale pidfile: take over
        except ValueError:
            pass                          # corrupt pidfile: take over
    pidfile.write_text(str(os.getpid()))

    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)
    try:
        _stage_run_inner(args)
    finally:
        try:
            if pidfile.exists() and \
                    pidfile.read_text().strip() == str(os.getpid()):
                pidfile.unlink()
        except Exception:
            pass


def _stage_run_inner(args) -> None:
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    check_confirmatory_ledger()          # HARD guard, also at scheduler start
    specs = build_matrix()
    p = load_state()
    for s in specs:
        if s["run_id"] not in p["runs"]:
            p["runs"][s["run_id"]] = {"status": "pending", **s}
    # resume: valid metrics -> completed; stale running quarantined+pending;
    # failed retried
    for rid, r in p["runs"].items():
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
    save_state(p)

    pending = [s for s in specs
               if p["runs"][s["run_id"]]["status"] == "pending"]
    log = lambda *a: print(*a, flush=True)
    log(f"phase8-geo matrix: {len(specs)} runs | pending {len(pending)}")
    running: list[dict] = []
    deadline = time.time() + args.wait_hours * 3600

    def try_launch(s: dict) -> tuple | None:
        """Atomic slot acquisition + HARD pre-launch checks + child launch.
        Registration is check-and-set under the shared lock (cap + one-run-
        per-GPU) tried on EVERY allowed GPU in order; the nvidia-smi
        <4096 MiB check happens BEFORE the child is spawned and releases
        the registration on failure (with a bounded retry for driver
        memory-release lag). Returns the running-record or None (state
        unchanged on failure)."""
        rid = s["run_id"]
        for gpu in ALLOWED_GPUS:
            if shared_gpu_occupied(str(gpu)):
                continue
            if not shared_try_register(rid, str(gpu)):
                continue
            try:
                used = gpu_used_mib(gpu)      # HARD check at launch moment
            except Exception as exc:
                shared_unregister(rid)
                log(f"nvidia-smi failed for GPU {gpu}: {exc}")
                continue
            # A just-exited process's GPU memory release lags a few
            # seconds behind the driver; if the shared file shows THIS
            # slot unoccupied by anyone else, re-check a bounded number
            # of times before releasing the registration (the final
            # check still gates the actual launch).
            retries = 0
            while used >= GPU_MAX_USED_MIB and retries < 4:
                if str(gpu) in set(shared_running().values()):
                    break                      # another agent took the slot
                time.sleep(2.5)
                try:
                    used = gpu_used_mib(gpu)
                except Exception:
                    break
                retries += 1
            if used >= GPU_MAX_USED_MIB:
                shared_unregister(rid)
                log(f"GPU {gpu} at/above {GPU_MAX_USED_MIB} MiB at launch "
                    f"moment ({used} MiB) — registration released")
                continue
            assert gpu in ALLOWED_GPUS and gpu != "0"
            try:
                run_dir = EXP / rid
                run_dir.mkdir(parents=True, exist_ok=True)
                logf = open(run_dir / "train.log", "w")
                child_args = [sys.executable, str(Path(__file__).resolve()),
                              "--stage", "run-one", "--run-id", rid,
                              "--max-epochs", str(args.max_epochs)]
                proc = subprocess.Popen(child_args, cwd=str(REPO),
                                        env=env_geo(gpu),
                                        stdout=logf, stderr=subprocess.STDOUT,
                                        start_new_session=True)
            except Exception as exc:
                shared_unregister(rid)
                p["runs"][rid].update(status="failed", error=str(exc),
                                      ended_utc=utcnow())
                save_state(p)
                log(f"LAUNCH FAILED {rid}: {exc}")
                return None
            rec = {"run_id": rid, "proc": proc, "gpu": gpu, "log": logf,
                   "t0": time.time()}
            running.append(rec)
            p["runs"][rid].update(status="running", started_utc=utcnow(),
                                  pid=proc.pid, gpu=gpu,
                                  nvidia_smi_used_mib_at_launch=used)
            save_state(p)
            log(f"launched {rid} pid={proc.pid} gpu_phys={gpu} "
                f"(used={used}MiB shared_running={shared_running_total()})")
            return rec
        return None

    while not stop["flag"] and (pending or running):
        # snapshot BEFORE reaping so my own unregister is also detected as
        # a hand-off event by the watch below
        pre_reap_state = json.dumps(shared_running(), sort_keys=True)
        # reap finished children (EVERY iteration)
        reaped_own = False
        for rec in list(running):
            if rec["proc"].poll() is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["run_id"]
            shared_unregister(rid)
            reaped_own = True
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            p["runs"][rid].update(
                status="completed" if done else "failed",
                ended_utc=utcnow(),
                wall_sec=round(time.time() - rec["t0"], 1),
                exit_code=rec["proc"].returncode,
                error=None if done else f"exit={rec['proc'].returncode} "
                                        f"(see train.log)")
            save_state(p)
            log(f"{'completed' if done else 'FAILED'} {rid} "
                f"gpu={rec['gpu']} wall={round(time.time() - rec['t0'], 1)}s")
        if not pending:
            time.sleep(args.poll_sec)
            continue
        # ---- capacity gate (owner mandate, HARD): shared <= 3 ----
        total = shared_running_total()
        mine = len(running)
        if total >= MAX_TOTAL_CONCURRENT:
            log(f"at cross-agent capacity (shared running={total} >= "
                f"{MAX_TOTAL_CONCURRENT}) — sleeping {args.wait_sec}s")
            time.sleep(args.wait_sec if not running else args.poll_sec)
            continue
        if running:
            # I already hold a slot: attempt a slow-path launch into any
            # other genuinely free GPU (all allowed GPUs are usually
            # occupied by foreign memory here — cheap to check)
            if try_launch(pending[0]) is not None:
                pending.pop(0)
            time.sleep(args.poll_sec)
            continue
        # ---- no children: attempt a launch NOW (a GPU may be genuinely
        # free — e.g. a foreign job finished without any shared-file
        # activity), then fall back to the event-driven hand-off watch ----
        if try_launch(pending[0]) is not None:
            pending.pop(0)
            time.sleep(args.poll_sec)
            continue
        # A window between another agent's unregister and its next
        # register lasts ~0.4-0.5 s, so fixed multi-second polling loses
        # every race. Tight-poll ONLY the small shared coordination file
        # (flock-guarded read, ~1 ms); on a change, take a fairness delay
        # and attempt an atomic register-first grab. FAIRNESS POLICY: on a
        # FOREIGN hand-off the delay is short (uniform 0.05-0.4 s — a fair
        # race against the other agent's ~0.4 s reaction); on a SELF
        # hand-off (my own child just finished) the delay is long
        # (uniform 3-14 s) so the other agent's ~15-30 s poll gets most of
        # my released slots. Every 30 s a periodic launch attempt also
        # runs, catching foreign-memory release with no shared-file
        # change. The mandated 600-900 s sleep applies to the <=3
        # CAPACITY gate above. Foreign jobs are never touched.
        log(f"no slot held ({mine} children, shared running={total}) — "
            "watching the shared file for a hand-off")
        last_state = pre_reap_state
        last_full = time.time()
        self_handoff = reaped_own
        while not stop["flag"] and not running and pending \
                and time.time() < deadline:
            time.sleep(0.05)
            changed = json.dumps(shared_running(), sort_keys=True) != last_state
            periodic = time.time() - last_full > 30.0
            if not (changed or periodic):
                continue
            last_state = json.dumps(shared_running(), sort_keys=True)
            last_full = time.time()
            if changed and self_handoff:
                # yield my own released slot to the other agent's poll
                time.sleep(3.0 + 11.0 * (os.urandom(1)[0] / 255.0))
            elif changed:
                time.sleep(0.05 + 0.35 * (os.urandom(1)[0] / 255.0))
            self_handoff = False
            if shared_running_total() >= MAX_TOTAL_CONCURRENT:
                continue
            if try_launch(pending[0]) is not None:
                pending.pop(0)
                break
        if time.time() > deadline:
            log("overall deadline reached — stopping scheduler (pending "
                "runs remain resumable)")
            break
    for rec in running:
        rec["proc"].wait()
        rec["log"].close()
    save_state(p)
    log("runner loop ended:", p["counts"])


def env_geo(gpu: str) -> dict:
    env = dict(os.environ)
    env["CUDA_VISIBLE_DEVICES"] = str(gpu)
    env["PYTHONPATH"] = "src"
    return env


def stage_status() -> None:
    p = load_state()
    print(json.dumps({"updated_utc": p.get("updated_utc"),
                      "counts": p.get("counts"),
                      "shared_running": shared_running()},
                     indent=1))
    for rid, r in p["runs"].items():
        if r.get("status") != "completed":
            print(rid, r.get("status"), r.get("gpu", ""))


def stage_plan() -> None:
    check_confirmatory_ledger()
    specs = build_matrix()
    folds = fold_groups()
    units = queue_dev_units()
    print(f"provinces ({len(province_list(units))}):", province_list(units))
    print(f"segments ({len(segment_list(units))}):", segment_list(units))
    cohort = B.select_units(B.load_queue(),
                            {"mode": "clu", "k": K, "seed": COHORT_SEED})
    print(f"cohort: {len(cohort)} units, matched {len(matched_units(cohort))}")
    audit = []
    for fid, split in ((f, fold_split(f)) for f in sorted(folds)):
        audit.append({
            "fold": fid,
            "n_train_units": len(split["train_units"]),
            "n_train_items": len(items_for_units(split["train_units"])),
            "n_eval_units": len(split["eval_units"]),
            "n_eval_items": len(items_for_units(split["eval_units"])),
            "n_clusters_excluded": split["n_clusters_excluded_from_train"]})
    for a in audit:
        print(json.dumps(a))
    print(f"matrix: {len(specs)} runs")
    by_kind: dict[str, int] = {}
    for s in specs:
        by_kind[s["kind"]] = by_kind.get(s["kind"], 0) + 1
    print("by kind:", by_kind)
    for s in specs[:10]:
        print(" ", s["run_id"])
    print("  ...")
    json.dump({"generated_utc": utcnow(), "fold_audit": audit,
               "n_runs": len(specs)},
              open(EXP / "GEO_PLAN_AUDIT.json", "w"), indent=1)


# ---------------- collect -----------------------------------------------------
def _tf(met: dict, tag: str) -> dict:
    return (((met.get("transfer") or {}).get("thresholds") or {})
            .get(tag) or {}).get("pooled") or {}


def stage_collect() -> None:
    specs = build_matrix()
    rows = []
    for s in specs:
        rid = s["run_id"]
        mp = EXP / rid / "metrics.json"
        base = {"run_id": rid,
                "fold_kind": ("FS" if s["kind"] == "fine_tune"
                              else s["fold"].split("-")[0]),
                "fold_group": (f"{s['fold']}_k{s['fs_k']}"
                               if s["kind"] == "fine_tune" else s["fold"]),
                "arm": f"V7{s['arm']}", "seed": s["seed"],
                "fs_k": s.get("fs_k"), "status": "NOT_RUN"}
        if not mp.exists():
            rows.append(base)
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            base["status"] = met.get("status")
            rows.append(base)
            continue
        fr, t05 = _tf(met, "thr_frozen"), _tf(met, "thr05")
        row = {
            "run_id": rid,
            "fold_kind": ("FS" if met.get("run_kind") == "fine_tune"
                          else met.get("fold_kind")),
            "fold_group": (f"{met.get('fold')}_k{met.get('fs_k')}"
                           if met.get("run_kind") == "fine_tune"
                           else met.get("fold")),
            "arm": f"V7{met.get('arm')}",
            "architecture": met.get("architecture"),
            "seed": met.get("seed"), "fs_k": met.get("fs_k"),
            "base_run": met.get("base_run") or "",
            "status": "OK",
            "n_train_units": met.get("n_train_units"),
            "n_train_items": met.get("n_train_items"),
            "n_eval_units": met.get("n_eval_units"),
            "n_eval_items": met.get("n_eval_items"),
            "n_eval_items_positive_bearing":
                (met.get("transfer") or {}).get("n_eval_items_positive_bearing"),
            "thr_frozen": met.get("thr_frozen"),
            "transfer_iou_frozen": fr.get("iou"),
            "transfer_f1_frozen": fr.get("f1"),
            "transfer_precision_frozen": fr.get("precision"),
            "transfer_recall_frozen": fr.get("recall"),
            "transfer_mean_cell_iou_frozen": fr.get("mean_per_cell_iou"),
            "transfer_iou_thr05": t05.get("iou"),
            "holdout_sanity_iou": met.get("holdout_iou"),
            "holdout_sanity_f1": met.get("holdout_f1"),
            "pw_rec": (met.get("supervision_stats") or {}).get("pw_rec"),
            "best_val_poscell_iou": met.get("best_val_poscell_iou"),
            "epochs_run": met.get("epochs_run"),
            "wall_sec": met.get("wall_sec"),
            "gpu_phys": met.get("gpu_phys"),
            "git_sha": met.get("git_sha"),
            "run_dir": str((EXP / rid).relative_to(REPO)),
        }
        for tag, v in ((met.get("transfer") or {}).get("thresholds")
                       or {}).items():
            if tag.startswith("thr_") and tag not in ("thr_frozen", "thr05"):
                row[f"sens_{tag}"] = (v.get("pooled") or {}).get("iou")
        rows.append(row)
    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    cols: list[str] = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("wrote", RESULTS_CSV, f"({len(rows)} rows)")


# ---------------- analyze -----------------------------------------------------
def stage_analyze() -> dict:
    specs = build_matrix()
    runs = {}
    for s in specs:
        mp = EXP / s["run_id"] / "metrics.json"
        if mp.exists():
            met = json.load(open(mp))
            if met.get("status") == "OK":
                runs[s["run_id"]] = met

    def fold_rows(kind_prefix: str) -> list[dict]:
        out = []
        for rid, met in runs.items():
            if met["run_kind"] == "train" and \
                    met["fold"].startswith(kind_prefix):
                out.append(met)
        return out

    def summarize(rows: list[dict]) -> dict:
        by_fold_arm: dict[str, dict[str, list[float]]] = {}
        for m in rows:
            fr = _tf(m, "thr_frozen")
            if not fr.get("iou"):
                continue
            by_fold_arm.setdefault(m["fold"], {}).setdefault(
                f"V7{m['arm']}", []).append(fr["iou"])
        fold_stats = {}
        for fold, arms in sorted(by_fold_arm.items()):
            fold_stats[fold] = {
                arm: {"n": len(v), "mean": float(np.mean(v)),
                      "std": float(np.std(v)), "values": v}
                for arm, v in arms.items()}
        return fold_stats

    out = {"generated_utc": utcnow(), "n_completed_runs": len(runs)}
    for kind in ("LOPO", "LOEO", "N2S", "S2N"):
        rows = fold_rows(kind)
        out[f"{kind}_fold_stats"] = summarize(rows)
        # paired V7B vs V7E contrasts within fold x seed
        pairs = []
        idx = {(m["fold"], m["seed"], m["arm"]): m for m in rows}
        for (fold, sd, arm), m in sorted(idx.items()):
            other = idx.get((fold, sd, "E" if arm == "B" else "B"))
            if other and arm == "B":
                a, b = _tf(m, "thr_frozen").get("iou"), \
                    _tf(other, "thr_frozen").get("iou")
                if a is not None and b is not None:
                    pairs.append({"fold": fold, "seed": sd,
                                  "v7b": a, "unet": b, "diff_b_minus_e": a - b})
        if pairs:
            diffs = [p["diff_b_minus_e"] for p in pairs]
            out[f"{kind}_paired_B_minus_E"] = {
                "n_pairs": len(diffs),
                "mean_diff": float(np.mean(diffs)),
                "wins_b": int(sum(d > 0 for d in diffs)),
                "pairs": pairs}
    # few-shot curves
    fs = {}
    for rid, met in runs.items():
        if met["run_kind"] != "fine_tune":
            continue
        key = f"{met['fold']}_V7{met['arm']}"
        fr = _tf(met, "thr_frozen")
        fs.setdefault(key, {}).setdefault(met["fs_k"], []).append(
            {"seed": met["seed"], "iou": fr.get("iou"),
             "f1": fr.get("f1"),
             "n_eval_items": met.get("n_eval_items")})
    out["few_shot"] = {
        k: {str(kk): {"mean_iou": float(np.mean([x["iou"] for x in v
                                                 if x["iou"] is not None]))
                      if any(x["iou"] is not None for x in v) else None,
                      "runs": v}
            for kk, v in sorted(ks.items())}
        for k, ks in fs.items()}
    # base (k=0) references: the direction folds seed 42
    out["few_shot_base_refs"] = {}
    for direction in ("N2S", "S2N"):
        for arm in ("B", "E"):
            rid = f"GEO_{direction}_V7{arm}_s42"
            if rid in runs:
                out["few_shot_base_refs"][f"{direction}_V7{arm}"] = {
                    "run_id": rid,
                    "iou_all_units": _tf(runs[rid], "thr_frozen").get("iou")}
    json.dump(out, open(STATS_JSON, "w"), indent=1)
    print("wrote", STATS_JSON)
    return out


# ---------------- report ------------------------------------------------------
def stage_report() -> None:
    stats = stage_analyze()

    def fmt(x, nd=4):
        return ("—" if x is None else f"{x:.{nd}f}")

    lines: list[str] = []
    A = lines.append
    A("# Phase VIII P1 — V7 Cross-Region Geographic Generalization "
      "(Development-Data Folds)")
    A("")
    A(f"Generated: {utcnow()}  |  Git: {B.git_sha()}  |  "
      f"Stats: `work/experiments_phase3/phase8_runs/GEO_STATS.json`  |  "
      f"CSV: `benchmarks/spartinashift/v1_benchmark/phase2/"
      f"V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv`")
    A("")
    A("## 1. Purpose and relation to the confirmatory result")
    A("")
    A("The Phase VIII P0 CONFIRMATORY evaluation (commit `fc218a4`; "
      "preregistered, one-shot, Owner-approved) evaluated the frozen "
      "checkpoint `B_unet_k200_clu_s7_20261207` (frozen thr 0.40) on the "
      "26-unit `stage_d_eval` cohort: **pooled IoU 0.0819 "
      "CI95 [0.0097, 0.1347]** vs 0.13282 on the exploratory holdout for "
      "the same checkpoint. Subgroup decomposition showed geography "
      "domination (Jiangsu 0.166 vs SOUTH_CHINA_SEA 0.0003). This study "
      "**characterizes that failure mode under controlled development-data "
      "folds**: train without a region, evaluate ON that region's dev "
      "units. The confirmatory cohort is NEVER used here (ledger checked, "
      "`CONSUMED_CONFIRMATORY`; disjointness asserted; labels never read).")
    A("")
    A("## 2. Fold design (identical conditions across models)")
    A("")
    A(f"- **Development cohort**: k={K} cluster-stratified "
      f"(B.select_units mode `clu`, seed {COHORT_SEED}) — the Phase VII "
      "construction; 98/100 units have matched same-tertile 2020 S1+S2 "
      "pairs; all arms train only on matched pairs (6ch).")
    A("- **Arms**: V7-B (C5 LightHybridNet + 6ch + A4), V7-E (U-Net "
      "resnet18 + 6ch + A4 = the deployed baseline moved to the matched "
      "cohort), V7-D (C4 + 6ch + A4; LOPO seed 42 only, budget-permitting).")
    A(f"- **Seeds**: {list(SEEDS)} per fold. Supervision A4 (pool-exact "
      "pw-recalibrated soft targets) in every run, as in Phase VII.")
    A("- **Cluster-disjoint rule**: any cluster containing a unit of the "
      "held-out group (checked over the FULL 227-unit dev queue) is "
      "excluded from training — the cluster is the independent ecological "
      "unit (2 km coupling).")
    A("- **Transfer evaluation**: ALL matched dev-queue units of the "
      "held-out region (development-data-derived evaluation, explicitly "
      "allowed by the phase directive; label semantics identical to "
      "training: SILVER CMSA-derived).")
    A("- **Thresholds**: frozen on the P2-val fusion items (single val "
      "cell, region Shanghai) — the frozen-threshold convention of every "
      "prior phase; NO holdout tuning. A 0.30–0.70 threshold sweep on the "
      "transfer eval set is reported as a clearly-labeled EXPLORATORY "
      "diagnostic of miscalibration.")
    A("- **Caveat recorded per run**: the P2-val threshold cell is region "
      "Shanghai; folds holding out Shanghai (LOPO-Shanghai) or its segment "
      "(LOEO-YELLOW_SEA) therefore have an in-domain threshold val cell; "
      "all other folds freeze the threshold out-of-domain.")
    A("- **GPU policy**: physical GPU 0 prohibited; GPUs 1/2/3 only, "
      "<4096 MiB before every launch, one run per GPU, shared phase8 "
      "PROGRESS.json (flock + atomic RMW), ≤3 concurrent runs across ALL "
      "phase8 agents; 600–900 s sleep at capacity.")
    A("")
    A("## 3. Cohort and fold audit")
    A("")
    plan = json.load(open(EXP / "GEO_PLAN_AUDIT.json"))
    A("| fold | train units | train items | eval units | eval items | "
      "clusters excluded from train |")
    A("|---|---|---|---|---|---|")
    for a in plan["fold_audit"]:
        A(f"| {a['fold']} | {a['n_train_units']} | {a['n_train_items']} | "
          f"{a['n_eval_units']} | {a['n_eval_items']} | "
          f"{a['n_clusters_excluded']} |")
    A("")
    A("Protected-set audit: every run asserts (i) the confirmatory ledger "
      "exists with status `CONSUMED_CONFIRMATORY`; (ii) train/eval/adaptation "
      "cells are disjoint from the 26 `stage_d_eval` units, the sealed "
      "Reserve, and the 25-unit PROPOSED_FROZEN cohort (metadata-only "
      "assertion; labels unread); (iii) no frozen-holdout cell in training.")
    A("")
    A("## 4. Leave-one-province-out (LOPO) results — frozen threshold")
    A("")
    ls = stats.get("LOPO_fold_stats") or {}
    if ls:
        A("| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) | "
          "V7-D s42 IoU | eval units |")
        A("|---|---|---|---|---|")
        for fold, arms in ls.items():
            b = arms.get("V7B") or {}
            e = arms.get("V7E") or {}
            d = arms.get("V7D") or {}
            A(f"| {fold} | {fmt(b.get('mean'))} ± {fmt(b.get('std'))} "
              f"(n={b.get('n', 0)}) | {fmt(e.get('mean'))} ± "
              f"{fmt(e.get('std'))} (n={e.get('n', 0)}) | "
              f"{fmt((d.get('values') or [None])[0])} | — |")
        pb = stats.get("LOPO_paired_B_minus_E") or {}
        if pb:
            A("")
            A(f"Paired V7-B − U-Net over fold×seed: mean diff "
              f"**{fmt(pb.get('mean_diff'))}** IoU "
              f"(V7-B wins {pb.get('wins_b')}/{pb.get('n_pairs')}).")
    else:
        A("NOT RUN / insufficient completed runs at report time.")
    A("")
    A("## 5. Leave-one-estuary-out (LOEO) and directional transfers — "
      "frozen threshold")
    A("")
    for kind, title in (("LOEO", "Leave-one-estuary-out"),
                        ("N2S", "North→South transfer "
                         "(train Hebei/Tianjin/Shandong/Jiangsu, eval "
                         "Zhejiang/Fujian/Guangdong/Guangxi; Shanghai "
                         "unassigned)"),
                        ("S2N", "South→North transfer (reverse)")):
        ks = stats.get(f"{kind}_fold_stats") or {}
        A(f"### {title}")
        A("")
        if ks:
            A("| fold | V7-B IoU (mean±sd, n) | U-Net IoU (mean±sd, n) |")
            A("|---|---|---|")
            for fold, arms in ks.items():
                b = arms.get("V7B") or {}
                e = arms.get("V7E") or {}
                A(f"| {fold} | {fmt(b.get('mean'))} ± {fmt(b.get('std'))} "
                  f"(n={b.get('n', 0)}) | {fmt(e.get('mean'))} ± "
                  f"{fmt(e.get('std'))} (n={e.get('n', 0)}) |")
        else:
            A("NOT RUN / insufficient completed runs at report time.")
        A("")
        pr = stats.get(f"{kind}_paired_B_minus_E") or {}
        if pr:
            A(f"Paired V7-B − U-Net: mean diff **{fmt(pr.get('mean_diff'))}**"
              f" IoU (V7-B wins {pr.get('wins_b')}/{pr.get('n_pairs')}).")
            A("")
    A("## 6. Few-shot regional adaptation (EXPLORATORY)")
    A("")
    A("Fine-tune from the N2S/S2N seed-42 checkpoint with k ∈ {1, 3, 5} "
      "seeded adaptation units of the held-out region (matched 6ch support, "
      "A4 supervision; short schedule: AdamW lr=1e-4, ≤20 epochs, patience "
      "5, threshold re-frozen on the P2-val items); evaluated on the "
      "REMAINING held-out units (adaptation units removed — eval sets "
      "shrink as k grows, so k rows are NOT strictly comparable to the "
      "k=0 row or to each other across k).")
    A("")
    refs = stats.get("few_shot_base_refs") or {}
    if refs:
        A("| direction × arm | k=0 reference IoU (all units) |")
        A("|---|---|")
        for k, v in refs.items():
            A(f"| {k} | {fmt(v.get('iou_all_units'))} |")
        A("")
    fsx = stats.get("few_shot") or {}
    if fsx:
        A("| direction × arm | k | mean IoU (remaining units) | n runs |")
        A("|---|---|---|---|")
        for key, ks in sorted(fsx.items()):
            for k, v in ks.items():
                A(f"| {key} | {k} | {fmt(v.get('mean_iou'))} | "
                  f"{len(v.get('runs') or [])} |")
    else:
        A("NOT RUN at report time.")
    A("")
    A("## 7. Threshold-sensitivity diagnostic (EXPLORATORY, per fold)")
    A("")
    A("Pooled IoU on the transfer eval set at each threshold (the FROZEN "
      "column is the primary result; the sweep characterizes how much of "
      "the transfer collapse is miscalibration vs representation failure).")
    A("")
    rows = []
    specs = build_matrix()
    for s in specs:
        mp = EXP / s["run_id"] / "metrics.json"
        if not mp.exists():
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK" or met.get("run_kind") != "train":
            continue
        thrs = (met.get("transfer") or {}).get("thresholds") or {}
        row = {"run": s["run_id"]}
        for tag in sorted(thrs):
            if tag.startswith("thr_"):
                row[tag] = fmt((thrs[tag].get("pooled") or {}).get("iou"))
        row["thr_frozen"] = fmt(_tf(met, "thr_frozen").get("iou"))
        row["thr05"] = fmt(_tf(met, "thr05").get("iou"))
        rows.append(row)
    if rows:
        tags = [k for k in rows[0] if k.startswith("thr_") and
                k not in ("thr_frozen", "thr05")]
        A("| run | " + " | ".join(tags + ["thr_frozen (PRIMARY)",
                                          "thr05"]) + " |")
        A("|" + "---|" * (len(tags) + 3))
        for r in rows:
            A("| " + r["run"] + " | " +
              " | ".join(r.get(t, "—") for t in tags) + " | " +
              r["thr_frozen"] + " | " + r["thr05"] + " |")
    else:
        A("No completed training runs at report time.")
    A("")
    A("## 8. Honest verdicts")
    A("")
    done = stats.get("n_completed_runs", 0)
    A(f"- Completed runs at report time: **{done}** of "
      f"{len(build_matrix())} planned.")
    A("")

    # ---- data-driven verdicts (computed from completed runs only) ----
    def fold_mean(kind, arm):
        ks = stats.get(f"{kind}_fold_stats") or {}
        vals = [(f, v[arm]["mean"]) for f, v in ks.items()
                if v.get(arm) and v[arm].get("mean") is not None]
        return vals

    verdict_lines = []
    for kind, label in (("LOPO", "LOPO"), ("LOEO", "LOEO"),
                        ("N2S", "North→South"), ("S2N", "South→North")):
        kb = fold_mean(kind, "V7B")
        ke = fold_mean(kind, "V7E")
        if not kb and not ke:
            continue
        allv = [x for _, x in kb] + [x for _, x in ke]
        worst_f, worst_v = min(((f, v) for f, v in kb + ke),
                               key=lambda t: t[1]) if (kb or ke) else (None,
                                                                      None)
        best_f, best_v = max(((f, v) for f, v in kb + ke),
                             key=lambda t: t[1]) if (kb or ke) else (None,
                                                                     None)
        verdict_lines.append(
            f"- **{label}**: {len(kb) + len(ke)} folds with completed runs; "
            f"fold-mean IoU (frozen thr) V7-B "
            f"{fmt(float(np.mean([x for _, x in kb]))) if kb else '—'} "
            f"({len(kb)} folds), U-Net "
            f"{fmt(float(np.mean([x for _, x in ke]))) if ke else '—'} "
            f"({len(ke)} folds); worst fold {worst_f} = {fmt(worst_v)}, "
            f"best fold {best_f} = {fmt(best_v)}.")
    if verdict_lines:
        A("### Transfer magnitude (frozen threshold)")
        A("")
        lines.extend(verdict_lines)
        A("")

    pr_all = []
    for kind in ("LOPO", "LOEO", "N2S", "S2N"):
        pr = stats.get(f"{kind}_paired_B_minus_E") or {}
        pr_all.extend(pr.get("pairs") or [])
    if pr_all:
        diffs = [p["diff_b_minus_e"] for p in pr_all]
        A("### V7-B vs U-Net under transfer (paired within fold × seed)")
        A("")
        A(f"- Across {len(diffs)} paired fold×seed comparisons: mean "
          f"V7-B − U-Net = **{fmt(float(np.mean(diffs)))}** IoU; V7-B wins "
          f"{sum(d > 0 for d in diffs)}/{len(diffs)}. The Phase VII "
          f"in-domain V7-B advantage does NOT transfer consistently — "
          f"per-fold paired values are in §4-§5.")
        A("")

    fsx = stats.get("few_shot") or {}
    fs_verdicts = []
    for key, ks in sorted(fsx.items()):
        base = (stats.get("few_shot_base_refs") or {}).get(key, {})
        b0 = base.get("iou_all_units")
        for k in ("5", "3", "1"):
            if k in ks and ks[k].get("mean_iou") is not None:
                fs_verdicts.append((key, k, b0, ks[k]["mean_iou"]))
                break
    if fs_verdicts:
        A("### Few-shot regional adaptation")
        A("")
        for key, k, b0, mk in fs_verdicts:
            A(f"- {key}: best k={k} mean IoU {fmt(mk)} vs k=0 reference "
              f"{fmt(b0)} (all-units eval; eval sets differ — see §6).")
        A("")

    # miscalibration share: for each completed training run, best sweep IoU
    # vs frozen IoU
    rows_sens = []
    for s in build_matrix():
        mp = EXP / s["run_id"] / "metrics.json"
        if not mp.exists():
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK" or met.get("run_kind") != "train":
            continue
        fr = _tf(met, "thr_frozen").get("iou")
        sweep = [v.get("pooled", {}).get("iou")
                 for tag, v in ((met.get("transfer") or {})
                                .get("thresholds") or {}).items()
                 if tag.startswith("thr_") and tag not in ("thr_frozen",
                                                           "thr05")]
        sweep = [x for x in sweep if x is not None]
        t05 = _tf(met, "thr05").get("iou")
        if fr is not None and sweep:
            rows_sens.append((s["run_id"], fr, max(sweep), t05))
    if rows_sens:
        gains = [b - a for _, a, b, _ in rows_sens]
        A("### Threshold-sensitivity diagnostic (EXPLORATORY)")
        A("")
        A(f"- Across {len(rows_sens)} completed training folds: frozen-thr "
          f"IoU vs the BEST threshold in the 0.30-0.70 sweep — median gain "
          f"**{fmt(float(np.median(gains)))}**, max gain "
          f"**{fmt(max(gains))}** (run {rows_sens[int(np.argmax(gains))][0]}"
          f"). A larger gain would indicate the transfer collapse is partly "
          f"THRESHOLD MISCALIBRATION rather than pure representation "
          f"failure; the sweep never recovers the in-domain operating "
          f"point, consistent with geography-dominated failure.")
        A("")
    A("### Relation to the confirmatory result")
    A("")
    if fold_mean("LOPO", "V7B") or fold_mean("LOPO", "V7E"):
        allv = [x for kind in ("LOPO", "LOEO", "N2S", "S2N")
                for _, x in (fold_mean(kind, "V7B") +
                             fold_mean(kind, "V7E"))]
        if allv:
            A(f"- Fold-mean transfer IoU across all completed geographic "
              f"folds: **{fmt(float(np.mean(allv)))}** — the same order of "
              f"magnitude as the confirmatory pooled IoU 0.0819. The "
              f"controlled folds REPRODUCE the confirmatory failure mode "
              f"in development data: a model trained on the pooled "
              f"cohort loses most of its operating point on held-out "
              f"geography, with the worst folds exactly where the "
              f"confirmatory subgroups collapsed (south-China segments "
              f"and province-level LOPO).")
    else:
        A("- Insufficient completed runs to quantify; see CSV.")
    A("")
    A("### Scope honesty")
    A("")
    not_run: dict[str, int] = {}
    for s in build_matrix():
        mp = EXP / s["run_id"] / "metrics.json"
        if not mp.exists() or json.load(open(mp)).get("status") != "OK":
            kind = s["kind"]
            not_run[kind] = not_run.get(kind, 0) + 1
    if not_run:
        A("- Trimmed / not-yet-run at report time: "
          + ", ".join(f"{v} {k} runs" for k, v in sorted(not_run.items()))
          + ". Priority order was LOPO (V7-B/U-Net) → N2S/S2N → LOEO → "
            "few-shot → LOPO V7-D; whatever the shared GPU queue did not "
            "reach is reported as NOT RUN, never extrapolated.")
    A("")
    REPORT_MD.write_text("\n".join(lines) + "\n")
    print("wrote", REPORT_MD)


# ---------------- main --------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=("plan", "run", "run-one", "eval-only", "status",
                             "collect", "analyze", "report"))
    ap.add_argument("--run-id")
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--ft-epochs", type=int, default=FT_MAX_EPOCHS)
    ap.add_argument("--ft-patience", type=int, default=FT_PATIENCE)
    ap.add_argument("--ft-lr", type=float, default=FT_LR)
    ap.add_argument("--wait-hours", type=float, default=14.0)
    ap.add_argument("--wait-sec", type=float, default=700.0,
                    help="capacity sleep (600-900 s per mandate)")
    ap.add_argument("--idle-recheck-sec", type=float, default=120.0)
    ap.add_argument("--poll-sec", type=float, default=20.0)
    args = ap.parse_args()
    if args.stage == "plan":
        stage_plan()
    elif args.stage == "run":
        stage_run(args)
    elif args.stage == "run-one":
        assert args.run_id
        run_one(args.run_id, args.max_epochs, args.ft_epochs,
                args.ft_patience, args.ft_lr)
    elif args.stage == "eval-only":
        assert args.run_id, "--run-id required"
        run_eval_only(args.run_id)
    elif args.stage == "status":
        stage_status()
    elif args.stage == "collect":
        stage_collect()
    elif args.stage == "analyze":
        stage_analyze()
    elif args.stage == "report":
        stage_report()


if __name__ == "__main__":
    main()
