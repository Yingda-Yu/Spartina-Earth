#!/usr/bin/env python3
"""Phase IX P1 — bounded V8 quality-aware routing / partial-SAR inference.

NO RETRAINING.  Reuses accepted V7A/V7B/T1/R3 checkpoints and the frozen
16-cell exploratory holdout.  Consumed stage_d_eval (26 units), sealed Reserve
and every proposed frozen confirmation cohort are hard-forbidden.

Primary endpoint: the SAME 36 positive-bearing fusion items and the original
full-SAR eval mask for every synthetic condition.  Removing/shift SAR never
shrinks the denominator.  Abstained positive pixels count as FN in operational
IoU; served-only confusion counts are reported separately.

Usage:
  python run_phase9_v8_routing.py --stage unit-test
  python run_phase9_v8_routing.py --stage run-one --seed 42 --smoke --device cuda
  python run_phase9_v8_routing.py --stage collect
  python run_phase9_v8_routing.py --stage report
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
SCRIPTS = REPO / "scripts/benchmarks/spartinashift"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "src"))

import run_phase7_v7_prototype as P7  # noqa: E402
import run_phase8_temporal_modality as TM  # noqa: E402
import run_phase8_native_resolution as NR  # noqa: E402
import run_phase5_b_scaling as B  # noqa: E402
import dataset as ds  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase9_runs"
QUEUE_SUM = REPO / "work/experiments_phase3/phase9_queue/summaries"
RESULTS_CSV = P2 / "V8_ROUTING_RESULTS.csv"
ITEMS_CSV = P2 / "V8_ITEM_RESULTS.csv"
CURVES_CSV = P2 / "V8_SELECTIVE_RISK_COVERAGE.csv"
REUSE_CSV = P2 / "V8_CHECKPOINT_REUSE.csv"
IMPL_MD = P2 / "SPARTINAFM_V8_IMPLEMENTATION.md"
PARTIAL_MD = P2 / "V8_PARTIAL_SAR_REPORT.md"
SELECTIVE_MD = P2 / "V8_SELECTIVE_PREDICTION_REPORT.md"
AGG_MANIFEST = EXP / "V8_RUN_MANIFEST.json"
TEMPORAL_CSV = P2 / "TEMPORAL_PROVENANCE_EXTENSION_V1.csv"
PROPOSED_V1 = P2 / "V7_CONFIRMATION_COHORT_PROPOSED.json"
PROPOSED_V2 = P2 / "V7_CONFIRMATION_COHORT_V2_PROPOSED.json"
RESERVE_TXT = V1B / "BENCHMARK_V1_RESERVE_CELLS.txt"

SEEDS = (42, 17, 2026, 7, 123)
EXPERTS = {
    "B": {"run_id": "V7B_k100_s{seed}", "root": P7.EXP, "channels": 6,
          "threshold": "val_thr_frozen", "kind": "fusion"},
    "A": {"run_id": "V7A_k100_s{seed}", "root": P7.EXP, "channels": 4,
          "threshold": "val_thr_frozen", "kind": "optical"},
    "T1": {"run_id": "TMP_TM1_s{seed}", "root": TM.EXP, "channels": 6,
           "threshold": "val_thr_frozen", "kind": "dropout"},
    "R3": {"run_id": "R3_native4ch_a4_s{seed}", "root": NR.EXP, "channels": 4,
           "threshold": "val_thr_frozen", "kind": "native_optical"},
}
PARTIALS = (25, 50, 75)
MASK_BLOCK = 8  # 8 x 30 m = 240 m deterministic blocks
OPTICAL_BLOCK = 8
CAL_BINS = np.linspace(0.0, 1.0, 11)
CSV_FIELDS = [
    "seed", "condition", "domain", "policy", "region", "temporal_stratum",
    "n_items", "n_cells", "n_items_total", "n_items_any_coverage",
    "n_items_full_coverage", "tp", "fp", "fn", "served_tp", "served_fp",
    "served_fn", "iou", "f1", "precision", "recall", "conditional_iou",
    "coverage_pixel", "coverage_item_any", "coverage_item_full",
    "abstained_pixels", "abstained_positive", "ref_pixels", "ref_positive",
    "sar_valid_fraction_mean", "optical_valid_fraction_mean",
    "registration_status", "thresholds", "calibration_n", "brier", "ece10",
    "ece_positive", "ece_negative", "latency_ms_total",
    "latency_ms_per_item", "expert_passes", "provenance",
]


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_hash(doc) -> str:
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def run_dir(seed: int) -> Path:
    return EXP / f"V8_ROUTING_s{seed}"


@contextlib.contextmanager
def seed_run_lock(seed: int):
    """Second process for the same seed fails before touching its run dir."""
    EXP.mkdir(parents=True, exist_ok=True)
    path = EXP / f".V8_ROUTING_s{seed}.lock"
    fh = open(path, "a+")
    try:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"another V8 process holds {path}") from exc
        fh.seek(0); fh.truncate(); fh.write(str(os.getpid())); fh.flush()
        yield
    finally:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


def read_json(path: Path):
    return json.loads(path.read_text())


def proposed_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    doc = read_json(path)
    units = (doc.get("cohort") or {}).get("units") or []
    out = set()
    for u in units:
        if isinstance(u, str):
            out.add(u)
        elif isinstance(u, dict):
            cid = u.get("cell_id") or u.get("id") or u.get("unit_id")
            if cid:
                out.add(cid)
    return out


def protected_ids(queue: dict, ledger_doc: dict) -> dict:
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert len(stage_d) == 26, len(stage_d)
    assert ledger_doc["status"] == "CONSUMED_CONFIRMATORY"
    reserve = {x.strip() for x in RESERVE_TXT.read_text().splitlines()
               if x.strip() and not x.startswith("#")}
    v1 = proposed_ids(PROPOSED_V1)
    v2 = proposed_ids(PROPOSED_V2)
    assert len(v1) == 25 and len(v2) in (3, 25), (len(v1), len(v2))
    return {"stage_d_eval_26": stage_d, "reserve": reserve,
            "proposed_v1": v1, "proposed_v2": v2}


class LoaderGuard:
    """Cell allow-list + hard forbidden-ID assertion around every loader."""

    def __init__(self, allowed: set[str], forbidden: set[str]):
        self.allowed = allowed
        self.forbidden = forbidden
        self.original = B.load_any_sample
        self.installed = False

    def install(self):
        guard = self

        def load_any(cell_id, product_id, source_key, region):
            assert cell_id not in guard.forbidden, f"FORBIDDEN cell read: {cell_id}"
            assert cell_id in guard.allowed, f"cell outside V8 allow-list: {cell_id}"
            return guard.original(cell_id, product_id, source_key, region)

        B.load_any_sample = load_any
        self.installed = True
        return self

    def restore(self):
        if self.installed:
            B.load_any_sample = self.original
            self.installed = False


# ---------------- deterministic synthetic QA geometry ------------------------
def _item_seed(tag: str, cell_id: str, pid: str) -> int:
    digest = hashlib.sha256(f"V8-v1|{tag}|{cell_id}|{pid}".encode()).digest()
    return int.from_bytes(digest[:8], "little")


def block_grid(shape: tuple[int, int], block: int = MASK_BLOCK):
    h, w = shape
    blocks = []
    for y0 in range(0, h, block):
        for x0 in range(0, w, block):
            blocks.append((slice(y0, min(y0 + block, h)),
                           slice(x0, min(x0 + block, w))))
    return blocks


def make_keep_mask(shape, ref_mask, coverage_pct: int, cell_id: str, pid: str,
                   tag: str = "SAR_PARTIAL") -> np.ndarray:
    """Select whole 240 m blocks until their reference-pixel count reaches
    the nominal coverage.  Selection is deterministic and independent of the
    model seed; actual achieved coverage is always recorded."""
    assert coverage_pct in (0, 25, 50, 75, 100)
    if coverage_pct == 100:
        return np.ones(shape, dtype=bool)
    if coverage_pct == 0:
        return np.zeros(shape, dtype=bool)
    blocks = [b for b in block_grid(shape) if ref_mask[b].any()]
    counts = np.array([int(ref_mask[b].sum()) for b in blocks], dtype=np.int64)
    rng = np.random.default_rng(_item_seed(f"{tag}|{coverage_pct}", cell_id, pid))
    order = rng.permutation(len(blocks))
    target = float(coverage_pct) / 100.0 * max(int(ref_mask.sum()), 1)
    keep = np.zeros(shape, dtype=bool)
    total = 0
    for idx in order:
        b = blocks[int(idx)]
        keep[b] = True
        total += int(counts[int(idx)])
        if total >= target:
            break
    return keep


def shift_sar(x: np.ndarray, px: int) -> np.ndarray:
    """Shift only normalized SAR channels right by px; vacated pixels = 0
    (post-normalization band mean), with no wrap-around."""
    out = x.copy()
    if px:
        out[4:6, :, px:] = x[4:6, :, :-px]
        out[4:6, :, :px] = 0.0
    return out


def route_experts(bprob, aprob, sar_keep, optical_ok, registration_fail):
    """Predeclared, learned-on-nothing QA policy.

    ABSTAIN where optical QA invalid; OPTICAL after known registration FAIL;
    otherwise FUSION on SAR-valid pixels and OPTICAL where SAR is absent.
    The tile-level SAR fraction is reported, not optimized as a threshold.
    """
    h, w = sar_keep.shape
    choice = np.full((h, w), "ABSTAIN", dtype="<U7")
    choice[optical_ok] = "OPTICAL"
    reg_fail = np.broadcast_to(np.asarray(registration_fail, dtype=bool), (h, w))
    use_b = optical_ok & sar_keep & ~reg_fail
    choice[use_b] = "FUSION"
    return choice


def confusion_counts(pred: np.ndarray, label: np.ndarray, mask: np.ndarray):
    y = label == 1
    p = pred.astype(bool)
    tp = int((p & y & mask).sum())
    fp = int((p & ~y & mask).sum())
    fn = int((~p & y & mask).sum())
    return tp, fp, fn


def metric_dict(tp, fp, fn):
    den = tp + fp + fn
    prec_den = tp + fp
    rec_den = tp + fn
    return {
        "iou": tp / den if den else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
        "precision": tp / prec_den if prec_den else None,
        "recall": tp / rec_den if rec_den else None,
    }


# ---------------- checkpoint / normalization provenance ---------------------
def verify_sources(seed: int) -> dict:
    out = {}
    for name, spec in EXPERTS.items():
        d = spec["root"] / spec["run_id"].format(seed=seed)
        ckpt, cfgp, metp = d / "ckpt.pt", d / "config.json", d / "metrics.json"
        assert ckpt.exists() and metp.exists(), f"{name} source incomplete: {d}"
        met = read_json(metp)
        assert met.get("status") == "OK", f"{name} not OK: {d}"
        if name != "R3":
            cfg = read_json(cfgp)
            cfg_ch = cfg.get("input_channels", cfg.get("input_channels_model"))
            assert cfg_ch == spec["channels"], (name, cfg_ch)
            assert cfg.get("seed") == seed
            cfg_freeze = (cfg.get("freeze_sha256")
                          or (cfg.get("inputs", {}).get("holdout_freeze", {})
                              .get("sha256"))
                          or B.FREEZE_SHA256)
            assert cfg_freeze == B.FREEZE_SHA256, (name, cfg_freeze)
        else:
            assert met.get("holdout30m"), "R3 lacks accepted 30 m comparable score"
        out[name] = {
            "run_id": met.get("run_id", d.name), "run_dir": str(d.relative_to(REPO)),
            "ckpt_sha256": sha256_file(ckpt),
            "ckpt_bytes": ckpt.stat().st_size,
            "metrics_sha256": sha256_file(metp),
            "config_sha256": sha256_file(cfgp) if cfgp.exists() else None,
            "threshold": float(met[spec["threshold"]]),
            "threshold_provenance": f"{d.name}/metrics.json:{spec['threshold']} "
                                    "(source validation; never refit by V8)",
            "source_git_sha": met.get("git_sha") or met.get("source_run_git_sha"),
            "source_status": met.get("status"),
        }
    return out


def rebuild_stats(samples, expected_met: dict, label: str) -> dict:
    stats = ds.compute_band_statistics(samples)
    n_pos = sum(int(((s.label == 1) & s.eval_mask).sum()) for s in samples)
    n_neg = sum(int(((s.label == 0) & s.eval_mask).sum()) for s in samples)
    assert len(samples) == int(expected_met["n_train_items"]), (
        label, len(samples), expected_met["n_train_items"])
    assert n_pos == int(expected_met["n_train_pos_px"]), (
        label, "positive mismatch", n_pos, expected_met["n_train_pos_px"])
    assert n_neg == int(expected_met["n_train_neg_px"]), (
        label, "negative mismatch", n_neg, expected_met["n_train_neg_px"])
    return {
        "band_stats": stats,
        "provenance": "recomputed by exact source path because source run did "
                      "not persist normalization_stats.json; "
                      "ds.compute_band_statistics over the original matched "
                      "training pool only; item and pos/neg counts verified "
                      "against source metrics.json",
        "n_train_items": len(samples), "n_train_pos_px": n_pos,
        "n_train_neg_px": n_neg, "sha256": canonical_hash(stats),
    }


def load_train_pool(items: list[dict], expected_met: dict, label: str):
    samples, skipped = [], []
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    stats_doc = rebuild_stats(samples, expected_met, label)
    stats_doc["n_skipped_empty"] = len(skipped)
    return stats_doc


# ---------------- temporal metadata -----------------------------------------
def temporal_offsets() -> dict[str, dict]:
    if not TEMPORAL_CSV.exists():
        return {}
    rows = {}
    with open(TEMPORAL_CSV, newline="") as fh:
        for r in csv.DictReader(fh):
            raw = r.get("sensing_datetime_utc") or ""
            if raw:
                rows[r["product_id"]] = dt.datetime.fromisoformat(
                    raw.replace("Z", "+00:00"))
    return rows


def offset_stratum(s2_pid: str, s1_pid: str, dates: dict) -> tuple[str, float | None]:
    a, b = dates.get(s2_pid), dates.get(s1_pid)
    if a is None or b is None:
        return "UNKNOWN", None
    days = abs((b - a).total_seconds()) / 86400.0
    if days <= 2.0 + 1e-9:
        return "LE2D", days
    if days <= 4.0 + 1e-9:
        return "3_4D", days
    return "GE5D", days


# ---------------- native R3 reprojection (accepted probabilities only) ------
def native_r3_to_30m(run_d: Path, s2_sample, s2_item: dict):
    """Exact NR score_holdout_30m reprojection math, without retraining,
    native inference, geometry writes or small-patch recomputation."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject

    s2_pid = s2_item["product_id"]
    tif = run_d / "predictions" / f"pred_{s2_pid}.tif"
    if not tif.exists():
        raise FileNotFoundError(f"R3 accepted prediction missing: {tif}")
    with rasterio.open(tif) as src:
        prob_nat = src.read(1).astype(np.float32)
    grid = NR.cell_native_grid(s2_sample.cell_id)
    assert prob_nat.shape == (grid["height"], grid["width"]), (
        tif, prob_nat.shape, grid["height"], grid["width"])
    eo = NR.native_eo(s2_pid, grid)  # EO validity only; no native labels
    prob_nat = np.where(eo["valid"], prob_nat, np.nan)
    h30, w30 = s2_sample.label.shape
    dst_grid = B.grid_of_any(s2_sample.cell_id, s2_pid)
    p30 = np.full((h30, w30), np.nan, dtype=np.float32)
    vf = np.full((h30, w30), 0.0, dtype=np.float32)
    reproject(prob_nat, p30, src_transform=grid["transform"],
              src_crs=grid["crs"], dst_transform=dst_grid["transform"],
              dst_crs=dst_grid["crs"], dst_resolution=(30, 30),
              resampling=Resampling.average, dst_dtype=np.float32,
              src_nodata=np.nan, dst_nodata=np.nan)
    reproject(eo["valid"].astype(np.float32), vf,
              src_transform=grid["transform"], src_crs=grid["crs"],
              dst_transform=dst_grid["transform"], dst_crs=dst_grid["crs"],
              dst_resolution=(30, 30), resampling=Resampling.average,
              dst_dtype=np.float32)
    p30[vf < ds.VALID_SUBPIXEL_FRACTION] = np.nan
    gap = int((s2_sample.eval_mask & (s2_sample.label != 255)
               & ~np.isfinite(p30)).sum())
    return np.nan_to_num(p30, nan=0.0), gap


# ---------------- calibration ------------------------------------------------
def new_cal_bins():
    return {"n": np.zeros(10, dtype=np.int64),
            "conf": np.zeros(10, dtype=np.float64),
            "y": np.zeros(10, dtype=np.float64),
            "p_pos_sum": np.zeros(10, dtype=np.float64),
            "p_neg_sum": np.zeros(10, dtype=np.float64),
            "correct": np.zeros(10, dtype=np.float64),
            "brier": np.zeros(10, dtype=np.float64)}


def calib_accumulate(bins, prob, label, served, threshold):
    idx = np.flatnonzero(served.ravel() & np.isfinite(prob.ravel()))
    if idx.size > 100_000:
        idx = idx[::int(math.ceil(idx.size / 100_000))]
    if not idx.size:
        return 0, 0.0
    p = prob.ravel()[idx].astype(np.float64)
    y = (label.ravel()[idx] == 1).astype(np.float64)
    pred = p >= threshold  # only used for thresholded-accuracy diagnostics
    correct = (pred == y).astype(np.float64)
    b = np.clip((p * 10).astype(int), 0, 9)
    for k in range(10):
        sel = b == k
        n = int(sel.sum())
        if n:
            bins["n"][k] += n
            bins["conf"][k] += float(p[sel].sum())
            bins["y"][k] += float(y[sel].sum())
            pos_sel = sel & (y == 1)
            neg_sel = sel & (y == 0)
            bins["p_pos_sum"][k] += float(p[pos_sel].sum())
            bins["p_neg_sum"][k] += float(p[neg_sel].sum())
            bins["correct"][k] += float(correct[sel].sum())
            bins["brier"][k] += float(((p[sel] - y[sel]) ** 2).sum())
    return int(idx.size), float(((p - y) ** 2).sum())


def calib_finalize(bins):
    n = int(bins["n"].sum())
    if not n:
        return {"calibration_n": 0, "brier": None, "ece10": None,
                "ece_positive": None, "ece_negative": None}
    ece = ece_pos = ece_neg = 0.0
    n_pos = float(bins["y"].sum())
    n_neg = n - n_pos
    for k in range(10):
        nk = int(bins["n"][k])
        if not nk:
            continue
        conf = bins["conf"][k] / nk
        obs = bins["y"][k] / nk
        ece += nk / n * abs(conf - obs)
        n_pos_k = int(bins["y"][k])
        n_neg_k = nk - n_pos_k
        if n_pos and n_pos_k:
            mean_p_pos = bins["p_pos_sum"][k] / n_pos_k
            ece_pos += n_pos_k / n_pos * abs(mean_p_pos - 1.0)
        if n_neg and n_neg_k:
            mean_p_neg = bins["p_neg_sum"][k] / n_neg_k
            ece_neg += n_neg_k / n_neg * abs(mean_p_neg - 0.0)
    return {"calibration_n": n, "brier": float(bins["brier"].sum() / n),
            "ece10": float(ece), "ece_positive": float(ece_pos) if n_pos else None,
            "ece_negative": float(ece_neg) if n_neg else None}


# ---------------- model inference -------------------------------------------
def load_torch_model(name: str, seed: int, source: dict, device: str):
    import torch
    ckpt_path = EXPERTS[name]["root"] / EXPERTS[name]["run_id"].format(seed=seed) / "ckpt.pt"
    if name == "T1":
        net = P7.PC.build_model("C5", 6, seed)
        model = TM._make_wrapper("TM1", net, TM.P_DROPOUT)
    else:
        model = P7.PC.build_model("C5", EXPERTS[name]["channels"], seed)
    state = torch.load(ckpt_path, map_location="cpu", weights_only=True)["state_dict"]
    model.load_state_dict(state, strict=True)
    model.to(device).eval()
    return model


def predict_normalized(model, x: np.ndarray, device: str, pad_hw):
    import torch
    from train import pad_to_size
    h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
    w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
    xt, _, _ = pad_to_size(
        torch.from_numpy(x.copy()),
        torch.from_numpy(np.zeros(x.shape[1:], np.float32)),
        torch.from_numpy(np.zeros(x.shape[1:], np.float32)), h, w)
    with torch.no_grad():
        out = model(xt[None].to(device))
        logits = out[0] if isinstance(out, tuple) else out
        prob = torch.sigmoid(logits.float().squeeze(1)).cpu().numpy()[0]
    return prob[:x.shape[1], :x.shape[2]]


# ---------------- unit tests -------------------------------------------------
def unit_tests() -> dict:
    rng = np.random.default_rng(7)
    ref = np.zeros((64, 80), bool)
    ref[8:56, 8:72] = True
    m25 = make_keep_mask(ref.shape, ref, 25, "cell", "pid")
    assert abs(m25[ref].mean() - 0.25) < 0.03
    assert np.array_equal(m25, make_keep_mask(ref.shape, ref, 25, "cell", "pid"))
    x = rng.normal(size=(6, 64, 80)).astype(np.float32)
    shifted = shift_sar(x, 2)
    assert np.array_equal(shifted[:4], x[:4])
    assert np.array_equal(shifted[4:6, :, 2:], x[4:6, :, :-2])
    assert np.all(shifted[4:6, :, :2] == 0)
    opt = np.ones(ref.shape, bool)
    choice = route_experts(x[0], x[0], m25, opt, False)
    assert set(np.unique(choice)) <= {"FUSION", "OPTICAL"}
    assert (choice[m25] == "FUSION").all()
    assert (choice[~m25] == "OPTICAL").all()
    opt_bad = opt.copy()
    opt_bad[0:4, 0:4] = False
    choice2 = route_experts(x[0], x[0], np.ones(ref.shape, bool), opt_bad, True)
    assert (choice2[~opt_bad] == "ABSTAIN").all()
    assert (choice2[opt_bad] == "OPTICAL").all()
    y = np.zeros(ref.shape, np.uint8)
    y[20:30, 20:30] = 1
    pred = np.zeros(ref.shape, bool)
    serve = ref.copy()
    serve[20:25, 20:30] = False
    tp, fp, fn = confusion_counts(pred, y, ref)
    assert (tp, fp, fn) == (0, 0, 100)
    stp, sfp, sfn = confusion_counts(pred, y, ref & serve)
    assert sfn == 50
    assert fn == sfn + int(((y == 1) & ref & ~serve).sum())
    stats = new_cal_bins()
    calib_accumulate(stats, np.full(ref.shape, 0.9), y, ref, 0.5)
    cal = calib_finalize(stats)
    assert cal["calibration_n"] == int(ref.sum()) and cal["brier"] is not None
    return {"PASS": True, "tests": ["block geometry/determinism/coverage",
                                   "SAR-only shift", "QA choices/abstain",
                                   "operational vs served FN reconciliation",
                                   "calibration accumulation"]}


# ---------------- one seed ---------------------------------------------------
def run_seed(seed: int, smoke: bool, device: str) -> dict:
    import torch
    t_start = dt.datetime.now(dt.timezone.utc)
    time_now = lambda: dt.datetime.now(dt.timezone.utc)  # noqa: E731
    EXP.mkdir(parents=True, exist_ok=True)
    QUEUE_SUM.mkdir(parents=True, exist_ok=True)
    d = run_dir(seed)
    if (d / "metrics.json").exists():
        old = read_json(d / "metrics.json")
        if old.get("status") == "OK":
            print("already complete:", d, flush=True)
            return old
    if d.exists():
        preserve = d.with_name(d.name + ".interrupted-" +
                               dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        d.rename(preserve)
        print("preserved non-empty incomplete dir as", preserve, flush=True)
    d.mkdir(parents=True, exist_ok=False)
    try:
        ledger = read_json(TM.LEDGER)
        queue = B.load_queue()
        forbidden_doc = protected_ids(queue, ledger)
        forbidden = set().union(*forbidden_doc.values())
        source = verify_sources(seed)
        coh = TM.fusion_cohort(seed)
        eval_items = coh["fus_items"]
        assert len(eval_items) == 36, len(eval_items)
        allowed = {u["cell_id"] for u in coh["units"]} | {
            it["cell_id"] for it in eval_items}
        assert not (allowed & forbidden), "protected cell in V8 allow-list"
        # Frozen S2 list carries correct per-cell region; P4.holdout_fusion_items
        # incorrectly copies the first item's region to every fusion item.
        _val_s2, hold_s2 = B.load_eval_items()
        region_by_cell = {it["cell_id"]: it["region"] for it in hold_s2}
        assert len(region_by_cell) == 16
        guard = LoaderGuard(allowed, forbidden).install()
        try:
            b_met = read_json(EXPERTS["B"]["root"] /
                              EXPERTS["B"]["run_id"].format(seed=seed) / "metrics.json")
            a_met = read_json(EXPERTS["A"]["root"] /
                              EXPERTS["A"]["run_id"].format(seed=seed) / "metrics.json")
            t1_met = read_json(EXPERTS["T1"]["root"] /
                               EXPERTS["T1"]["run_id"].format(seed=seed) / "metrics.json")
            r3_met = read_json(EXPERTS["R3"]["root"] /
                               EXPERTS["R3"]["run_id"].format(seed=seed) / "metrics.json")
            b_stats = load_train_pool(coh["train_items"], b_met, "B/T1-fusion")
            a_train_pairs = coh["pairs"]
            a_train_items = [{"cell_id": p["cell_id"], "product_id": p["s2"],
                              "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                             for p in a_train_pairs]
            a_stats = load_train_pool(a_train_items, a_met, "A-optical")
            (d / "normalization_stats_B.json").write_text(json.dumps(b_stats, indent=1))
            (d / "normalization_stats_A.json").write_text(json.dumps(a_stats, indent=1))

            samples = []
            for it in eval_items:
                s = B.load_any_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
                s2 = B.load_any_sample(it["cell_id"], it["s2_pid"],
                                       it["source_key"], it["region"])
                s1 = B.load_any_sample(it["cell_id"], it["s1_pid"],
                                       it["source_key"], it["region"])
                assert s.label.shape == s2.label.shape == s1.label.shape
                region = region_by_cell[it["cell_id"]]
                tstratum, offset = offset_stratum(it["s2_pid"], it["s1_pid"],
                                                  temporal_offsets())
                ref_mask = s.eval_mask & (s.label != 255)
                opt_mask = s2.eval_mask & (s2.label != 255)
                assert ref_mask.sum() > 0
                assert np.array_equal(s.label, s2.label)
                samples.append({"it": it, "s": s, "s2": s2, "s1": s1,
                                "ref_mask": ref_mask, "opt_mask": opt_mask,
                                "sar_valid": s1.valid.astype(bool),
                                "opt_valid": s2.valid.astype(bool),
                                "region": region, "temporal": tstratum,
                                "offset_days": offset})
            H = max(s["s"].label.shape[0] for s in samples)
            W = max(s["s"].label.shape[1] for s in samples)
            pad_hw = ((H + 31) // 32 * 32, (W + 31) // 32 * 32)
            models = {name: load_torch_model(name, seed, source[name], device)
                      for name in ("B", "A", "T1")}
            rows = []
            item_rows = []
            checks = {"n_items": len(samples), "n_cells": len(region_by_cell),
                      "mask_checks": 0, "count_reconciliations": 0,
                      "grid_checks": 0, "full_B_source_counts": None}
            r3_cache = {}
            for ctx in samples:
                p30, gap = native_r3_to_30m(
                    EXPERTS["R3"]["root"] / EXPERTS["R3"]["run_id"].format(seed=seed),
                    ctx["s2"], {"product_id": ctx["it"]["s2_pid"]})
                r3_cache[ctx["it"]["s2_pid"]] = (p30, gap)
                checks["grid_checks"] += 1
            # Full-B confusion identity check against accepted source metrics.
            source_b = ((b_met.get("holdout") or {}).get("thr_frozen") or {})
            source_b_counts = (source_b.get("pooled") or {})
            full_b_tot = [0, 0, 0]

            full_clean_probs = {}

            def process_condition(condition: str, ctx, bx, ax, sar_keep,
                                  optical_ok, reg_status, reg_fail,
                                  infer_cost=True):
                s, s2 = ctx["s"], ctx["s2"]
                y = s.label
                ref = ctx["ref_mask"]
                t_b = t_a = t_t1 = 0.0
                if infer_cost:
                    t = time.perf_counter()
                    bp = predict_normalized(models["B"], bx, device, pad_hw)
                    t_b = (time.perf_counter() - t) * 1000
                    t = time.perf_counter()
                    ap = predict_normalized(models["A"], ax[:4], device, pad_hw)
                    t_a = (time.perf_counter() - t) * 1000
                    t = time.perf_counter()
                    tp1 = predict_normalized(models["T1"], bx, device, pad_hw)
                    t_t1 = (time.perf_counter() - t) * 1000
                else:
                    raise RuntimeError("inference must be explicit")
                assert bp.shape == y.shape == ap.shape == tp1.shape
                checks["grid_checks"] += 3
                choice = route_experts(bp, ap, sar_keep, optical_ok, reg_fail)
                policies = {
                    "FUSION_ALWAYS": (bp, np.full(y.shape, source["B"]["threshold"]),
                                      ref, t_b, "B"),
                    "OPTICAL_ALWAYS": (ap, np.full(y.shape, source["A"]["threshold"]),
                                       ref, t_a, "A"),
                    "DROPOUT_ALWAYS": (tp1, np.full(y.shape, source["T1"]["threshold"]),
                                       ref, t_t1, "T1"),
                }
                route_p = np.where(choice == "FUSION", bp, ap).astype(np.float32)
                route_thr = np.where(choice == "FUSION", source["B"]["threshold"],
                                     source["A"]["threshold"]).astype(np.float32)
                served = ref & (choice != "ABSTAIN")
                both = bool(((choice == "FUSION") & ref).any()
                            and ((choice == "OPTICAL") & ref).any())
                route_lat = (t_b + t_a) if both else (t_b if (choice == "FUSION").any()
                                                      else t_a)
                policies["QA_GATE"] = (route_p, route_thr, served, route_lat,
                                       "B+A" if both else ("B" if (choice == "FUSION").any() else "A"))
                policies["ABSTAIN_ALL"] = (np.zeros_like(bp),
                                           np.full(y.shape, 0.5), np.zeros_like(ref),
                                           0.0, "NONE")
                clean_r3 = condition in ("FULL", "SAR_MISSING")
                if clean_r3:
                    p30, _gap = r3_cache[ctx["it"]["s2_pid"]]
                    policies["NATIVE_OPTICAL"] = (
                        p30, np.full(y.shape, source["R3"]["threshold"]), ref,
                        0.0, "R3_REPROJECTED")
                sar_frac = float((sar_keep & ref).sum() / max(ref.sum(), 1))
                opt_frac = float((optical_ok & ref).sum() / max(ref.sum(), 1))
                for policy, (prob, thr_arr, serve, lat, passes) in policies.items():
                    thr_scalar = (float(source["B"]["threshold"])
                                  if policy == "FUSION_ALWAYS" else
                                  float(source["A"]["threshold"])
                                  if policy == "OPTICAL_ALWAYS" else
                                  float(source["T1"]["threshold"])
                                  if policy == "DROPOUT_ALWAYS" else
                                  float(source["R3"]["threshold"])
                                  if policy == "NATIVE_OPTICAL" else None)
                    if policy == "QA_GATE":
                        pred = ((prob >= thr_arr) & serve)
                    elif policy == "ABSTAIN_ALL":
                        pred = np.zeros_like(ref)
                    else:
                        pred = (prob >= thr_arr) & serve
                    tp, fp, fn = confusion_counts(pred, y, ref)
                    stp, sfp, sfn = confusion_counts(pred, y, ref & serve)
                    abstained = ref & ~serve
                    ap_pos = int(((y == 1) & abstained).sum())
                    assert fn == sfn + ap_pos, (policy, fn, sfn, ap_pos)
                    checks["count_reconciliations"] += 1
                    if policy == "FUSION_ALWAYS" and condition == "FULL":
                        full_b_tot[0] += tp; full_b_tot[1] += fp; full_b_tot[2] += fn
                    bins = new_cal_bins()
                    if policy == "QA_GATE":
                        # Calibration of the selected expert; threshold is
                        # expert-specific, so accumulate by expert separately
                        # then merge (both use raw p and own frozen threshold).
                        for expert in ("B", "A"):
                            sel = serve & (choice == expert)
                            if expert == "B":
                                calib_accumulate(bins, bp, y, sel, source["B"]["threshold"])
                            else:
                                calib_accumulate(bins, ap, y, sel, source["A"]["threshold"])
                    else:
                        calib_accumulate(bins, prob, y, serve,
                                         thr_scalar if thr_scalar is not None else 0.5)
                    item = {
                        "seed": seed, "condition": condition, "domain": "MATCHED_FULL_SAR",
                        "policy": policy, "region": ctx["region"],
                        "temporal_stratum": ctx["temporal"],
                        "cell_id": ctx["it"]["cell_id"],
                        "product_id": ctx["it"]["s2_pid"],
                        "n_items": 1, "n_cells": 1, "n_items_total": 1,
                        "n_items_any_coverage": int(serve.any()),
                        "n_items_full_coverage": int(bool((serve[ref] == ref[ref]).all())),
                        "tp": tp, "fp": fp, "fn": fn,
                        "served_tp": stp, "served_fp": sfp, "served_fn": sfn,
                        **metric_dict(tp, fp, fn),
                        "conditional_iou": metric_dict(stp, sfp, sfn)["iou"],
                        "coverage_pixel": float(serve.sum() / max(ref.sum(), 1)),
                        "coverage_item_any": float(serve.any()),
                        "coverage_item_full": float((serve[ref] == ref[ref]).all()),
                        "abstained_pixels": int(abstained.sum()),
                        "abstained_positive": ap_pos,
                        "ref_pixels": int(ref.sum()),
                        "ref_positive": int(((y == 1) & ref).sum()),
                        "sar_valid_fraction_mean": sar_frac,
                        "optical_valid_fraction_mean": opt_frac,
                        "registration_status": reg_status,
                        "thresholds": ("per-expert frozen B/A" if policy == "QA_GATE"
                                       else f"{thr_scalar}"),
                        **calib_finalize(bins), "_bins": bins,
                        "latency_ms_total": lat, "latency_ms_per_item": lat,
                        "expert_passes": passes,
                        "provenance": ("SYNTHETIC" if condition != "FULL" else "ACTUAL_EO; "
                                       "temporal stratum from ACTUAL recovered timestamps"),
                        "offset_days": ctx["offset_days"],
                    }
                    item_rows.append(item)
                if condition == "FULL":
                    full_clean_probs[ctx["it"]["s2_pid"]] = (bp, ap)
                return bp, ap

            for ctx in samples:
                s, s2 = ctx["s"], ctx["s2"]
                bx, _, _ = B._prep_single(s, b_stats["band_stats"])
                ax, _, _ = B._prep_single(s2, a_stats["band_stats"])
                bx = np.nan_to_num(bx, nan=0.0)
                ax = np.nan_to_num(ax, nan=0.0)
                base_sar = ctx["sar_valid"]
                ref = ctx["ref_mask"]
                # FULL / actual EO
                process_condition("FULL", ctx, bx, ax, base_sar,
                                  ctx["opt_valid"], "OK", False)
                # Complete SAR absence.
                xmiss = bx.copy(); xmiss[4:6] = 0.0
                process_condition("SAR_MISSING", ctx, xmiss, ax,
                                  np.zeros_like(base_sar), ctx["opt_valid"], "OK", False)
                for pct in PARTIALS:
                    keep = make_keep_mask(bx.shape[1:], ref, pct,
                                          ctx["it"]["cell_id"], ctx["it"]["s2_pid"])
                    keep &= base_sar
                    xp = bx.copy()
                    xp[4:6, ~keep] = 0.0
                    process_condition(f"SAR_PARTIAL_{pct}", ctx, xp, ax, keep,
                                      ctx["opt_valid"], "OK", False)
                    actual = float((keep & ref).sum() / max(ref.sum(), 1))
                    assert abs(actual - pct / 100.0) <= 0.03, (pct, actual)
                    checks["mask_checks"] += 1
                for shift in (1, 2):
                    xs = shift_sar(bx, shift)
                    process_condition(f"SAR_REG_SHIFT_{shift}PX", ctx, xs, ax,
                                      base_sar, ctx["opt_valid"],
                                      "WARN_1PX" if shift == 1 else "FAIL_2PX",
                                      shift >= 2)
                # One predeclared optical degradation: deterministic 50%
                # spatial blocks.  SAR is untouched.
                opt_keep = make_keep_mask(ax.shape[1:], ref, 50,
                                          ctx["it"]["cell_id"], ctx["it"]["s2_pid"],
                                          tag="OPTICAL_BLOCK")
                opt_ok = ctx["opt_valid"] & opt_keep
                xdeg = bx.copy(); adeg = ax.copy()
                xdeg[:4, ~opt_keep] = 0.0
                adeg[:4, ~opt_keep] = 0.0
                process_condition("OPTICAL_BLOCK50", ctx, xdeg, adeg, base_sar,
                                  opt_ok, "OK", False)
                # Secondary optical-valid domain for actual SAR holes.  Reuse
                # clean FULL probabilities and the broader optical mask.
                # Implemented below by rescoring cached full outputs is avoided
                # by computing once here through a dedicated path.

            # Cache clean FULL probabilities for the secondary actual-validity
            # domain; no second model pass and all 36 products are included
            # even when optical and full-SAR masks happen to be identical.
            clean_probs = full_clean_probs
            assert len(clean_probs) == len(samples)
            # Source-domain positive set for the optical S2-leg rows.
            optical_positive_pids = {
                ctx["it"]["s2_pid"] for ctx in samples
                if ((ctx["s2"].label == 1) & ctx["opt_mask"]).any()}
            for ctx in samples:
                s = ctx["s"]
                s2 = ctx["s2"]
                bp, ap = clean_probs[ctx["it"]["s2_pid"]]
                # General helper for this rare domain difference.
                choice = route_experts(bp, ap, ctx["sar_valid"], ctx["opt_valid"], False)
                mask = ctx["opt_mask"]
                p30, _gap = r3_cache[ctx["it"]["s2_pid"]]
                policies = {
                    "FUSION_ALWAYS": (bp, source["B"]["threshold"], mask),
                    "OPTICAL_ALWAYS": (ap, source["A"]["threshold"], mask),
                    "NATIVE_OPTICAL": (p30, source["R3"]["threshold"], mask),
                }
                for policy, (prob, thr, serve) in policies.items():
                    pred = prob >= thr
                    # Optical-domain rows must use the S2-leg label array and
                    # its own eval mask; mixing the fusion sample label with
                    # the optical mask breaks source-count identity.
                    tp, fp, fn = confusion_counts(pred, s2.label, mask)
                    stp, sfp, sfn = confusion_counts(pred, s2.label, mask & serve)
                    item = {
                        "seed": seed, "condition": "NATURAL_SAR_VALIDITY",
                        "domain": "OPTICAL_VALID", "policy": policy,
                        "region": ctx["region"], "temporal_stratum": ctx["temporal"],
                        "cell_id": ctx["it"]["cell_id"],
                        "product_id": ctx["it"]["s2_pid"], "n_items": 1,
                        "n_cells": 1, "n_items_total": 1,
                        "n_items_any_coverage": 1, "n_items_full_coverage": 1,
                        "tp": tp, "fp": fp, "fn": fn,
                        "served_tp": stp, "served_fp": sfp, "served_fn": sfn,
                        **metric_dict(tp, fp, fn),
                        "conditional_iou": metric_dict(stp, sfp, sfn)["iou"],
                        "coverage_pixel": 1.0, "coverage_item_any": 1.0,
                        "coverage_item_full": 1.0, "abstained_pixels": 0,
                        "abstained_positive": 0, "ref_pixels": int(mask.sum()),
                        "ref_positive": int(((s2.label == 1) & mask).sum()),
                        "sar_valid_fraction_mean": float((ctx["sar_valid"] & mask).sum() / mask.sum()),
                        "optical_valid_fraction_mean": 1.0,
                        "registration_status": "OK", "thresholds": str(thr),
                        "calibration_n": 0, "brier": None, "ece10": None,
                        "ece_positive": None, "ece_negative": None,
                        "latency_ms_total": 0.0, "latency_ms_per_item": 0.0,
                        "expert_passes": "B" if policy == "FUSION_ALWAYS" else "A",
                        "provenance": "ACTUAL_EO_VALIDITY",
                        "offset_days": ctx["offset_days"], "_bins": new_cal_bins(),
                    }
                    item_rows.append(item)

            # Source-count identity: exact confusion counts on each accepted
            # run's native evaluation domain (B/T1 full-SAR; A/R3 optical).
            positive_pids = {ctx["it"]["s2_pid"] for ctx in samples
                             if ((ctx["s"].label == 1) & ctx["ref_mask"]).any()}

            def actual_counts(condition, policy, domain):
                # Each source identity is evaluated on its OWN positive-
                # bearing product set: fusion/T1 use the fusion sample;
                # optical A/R3 use the S2-leg sample.
                pids = (optical_positive_pids if domain == "OPTICAL_VALID"
                        else positive_pids)
                rs = [r for r in item_rows if r["condition"] == condition
                      and r["policy"] == policy and r["domain"] == domain
                      and r["product_id"] in pids]
                return [sum(r[k] for r in rs) for k in ("tp", "fp", "fn")]

            identity_specs = [
                ("B", source_b_counts, "FULL", "FUSION_ALWAYS", "MATCHED_FULL_SAR"),
                ("T1", ((t1_met.get("holdout") or {}).get("thr_frozen") or {}).get("pooled"),
                 "FULL", "DROPOUT_ALWAYS", "MATCHED_FULL_SAR"),
                ("A", ((a_met.get("holdout") or {}).get("thr_frozen") or {}).get("pooled"),
                 "NATURAL_SAR_VALIDITY", "OPTICAL_ALWAYS", "OPTICAL_VALID"),
                ("R3", (((r3_met.get("holdout30m") or {}).get("thr_frozen") or {})
                        .get("pooled")),
                 "NATURAL_SAR_VALIDITY", "NATIVE_OPTICAL", "OPTICAL_VALID"),
            ]
            checks["source_count_identities"] = {}
            for name, pooled, cond, pol, dom in identity_specs:
                if not pooled:
                    continue
                expected = [int(pooled[k]) for k in ("tp", "fp", "fn")]
                actual = actual_counts(cond, pol, dom)
                assert actual == expected, (f"full {name} source mismatch",
                                            actual, expected)
                checks["source_count_identities"][name] = {
                    "actual": actual, "accepted": expected, "PASS": True}
            checks["full_B_source_counts"] = checks["source_count_identities"].get("B")
            checks["PASS"] = True
            checks["smoke_requested"] = bool(smoke)
            checks["n_item_condition_policy_rows"] = len(item_rows)
            checks["regions"] = dict(Counter(c["region"] for c in samples))
            checks["temporal_strata"] = dict(Counter(c["temporal"] for c in samples))
            checks["r3_items"] = len(r3_cache)

            # Strip private bins before CSV, but retain in memory for grouping.
            write_item_csv(d / "item_results.csv", item_rows, private=False)
            aggregates = aggregate_rows(item_rows)
            write_result_csv(d / "routing_results.csv", aggregates)
            curves = selective_curves(item_rows)
            write_dict_rows(d / "risk_coverage.csv", curves)
            manifest = {
                "run_id": d.name, "status": "OK", "seed": seed,
                "generated_utc": utcnow(), "started_utc": t_start.isoformat(),
                "wall_sec": round((dt.datetime.now(dt.timezone.utc) - t_start).total_seconds(), 1),
                "git_sha": B.git_sha(), "git_full_sha": B.git_full_sha(),
                "device": device, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
                "physical_gpu": os.environ.get("SPARTINA_PHYSICAL_GPU"),
                "scope": "16-cell EXPLORATORY holdout / 36 positive-bearing fusion items; "
                         "SILVER labels; GOLD=0; no consumed/Reserve/proposed labels",
                "conditions": ["FULL", "SAR_MISSING"] +
                              [f"SAR_PARTIAL_{p}" for p in PARTIALS] +
                              ["SAR_REG_SHIFT_1PX", "SAR_REG_SHIFT_2PX",
                               "OPTICAL_BLOCK50", "NATURAL_SAR_VALIDITY"],
                "synthetic": {
                    "partial_sar": f"SYNTHETIC_SPATIAL_BLOCKS_{MASK_BLOCK}PX_"
                                   "DETERMINISTIC_ITEM_HASH; optical unchanged",
                    "registration": "SYNTHETIC_SAR_ONLY_RIGHT_SHIFT_NO_WRAP",
                    "optical": "SYNTHETIC_OPTICAL_BLOCK50; SAR unchanged",
                    "temporal": "NO_SYNTHETIC_OFFSET; ACTUAL recovered timestamp strata",
                },
                "protected": {k: sorted(v) for k, v in forbidden_doc.items()},
                "ledger_sha256": sha256_file(TM.LEDGER),
                "freeze_sha256": B.FREEZE_SHA256,
                "sources": source,
                "normalization": {
                    "B": {k: v for k, v in b_stats.items() if k != "band_stats"},
                    "A": {k: v for k, v in a_stats.items() if k != "band_stats"}},
                "smoke_checks": checks,
                "n_aggregate_rows": len(aggregates),
                "n_item_rows": len(item_rows),
                "r3_aggregation_gap_px": sum(g for _p, g in r3_cache.values()),
                "inference": "no retraining; B/A/T1 GPU/CPU inference; R3 reads "
                             "accepted native probabilities and reprojects to 30 m",
            }
            (d / "metrics.json").write_text(json.dumps(manifest, indent=1))
            summary = {k: manifest[k] for k in
                       ("run_id", "status", "seed", "generated_utc", "wall_sec",
                        "git_sha", "smoke_checks", "sources", "normalization",
                        "n_aggregate_rows", "n_item_rows", "r3_aggregation_gap_px")}
            (QUEUE_SUM / f"V8_s{seed}_summary.json").write_text(
                json.dumps(summary, indent=1))
            print("DONE", d.name, "rows", len(aggregates),
                  "B full", full_b_tot, flush=True)
            return manifest
        finally:
            guard.restore()
    except Exception:
        if not d.is_dir():
            # Another process (or a prior preservation step) moved it; never
            # create a fresh directory just to write a failure marker.
            print("FAILED; run dir already absent, nothing to preserve:", d,
                  file=sys.stderr, flush=True)
            raise
        failure = d / "FAILURE.json"
        failure.parent.mkdir(parents=True, exist_ok=True)
        failure.write_text(json.dumps({
            "failed_utc": utcnow(), "seed": seed,
            "traceback": traceback.format_exc()}, indent=1))
        preserve = d.with_name(d.name + ".interrupted-" +
                               dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        d.rename(preserve)
        print("FAILED; preserved", preserve, file=sys.stderr, flush=True)
        raise


# ---------------- aggregation / export --------------------------------------
def _empty_group():
    return {"rows": [], "bins": new_cal_bins()}


def aggregate_rows(item_rows: list[dict]) -> list[dict]:
    groups = {}
    for r in item_rows:
        # Region rows pool ALL temporal strata; temporal-only rollups are
        # added below.  This avoids dropping sparse region x date cells.
        keys = (r["condition"], r["domain"], r["policy"], r["region"], "ALL")
        groups.setdefault(keys, _empty_group())["rows"].append(r)
        b = groups[keys]["bins"]
        rb = r.get("_bins")
        if rb:
            for k in b:
                b[k] += rb[k]
    out = []
    for (condition, domain, policy, region, temporal), g in sorted(groups.items()):
        rs = g["rows"]
        # Primary regional summaries are ALL regions with ALL temporal strata;
        # temporal strata are region=ALL only.  Avoid a sparse Cartesian cube.
        if region != "ALL" and temporal != "ALL":
            continue
        n = len(rs)
        tp, fp, fn = (sum(r[k] for r in rs) for k in ("tp", "fp", "fn"))
        stp, sfp, sfn = (sum(r[k] for r in rs) for k in ("served_tp", "served_fp", "served_fn"))
        refpx = sum(r["ref_pixels"] for r in rs)
        served = sum(r["ref_pixels"] - r["abstained_pixels"] for r in rs)
        lat = sum(r["latency_ms_total"] for r in rs)
        thresholds = sorted({r["thresholds"] for r in rs})
        row = {
            "seed": rs[0]["seed"], "condition": condition, "domain": domain,
            "policy": policy, "region": region, "temporal_stratum": temporal,
            "n_items": n, "n_cells": len({r["cell_id"] for r in rs}),
            "n_items_total": n,
            "n_items_any_coverage": sum(r["n_items_any_coverage"] for r in rs),
            "n_items_full_coverage": sum(r["n_items_full_coverage"] for r in rs),
            "tp": tp, "fp": fp, "fn": fn,
            "served_tp": stp, "served_fp": sfp, "served_fn": sfn,
            **metric_dict(tp, fp, fn),
            "conditional_iou": metric_dict(stp, sfp, sfn)["iou"],
            "coverage_pixel": served / refpx if refpx else None,
            "coverage_item_any": np.mean([r["coverage_item_any"] for r in rs]),
            "coverage_item_full": np.mean([r["coverage_item_full"] for r in rs]),
            "abstained_pixels": sum(r["abstained_pixels"] for r in rs),
            "abstained_positive": sum(r["abstained_positive"] for r in rs),
            "ref_pixels": refpx,
            "ref_positive": sum(r["ref_positive"] for r in rs),
            "sar_valid_fraction_mean": float(np.mean([r["sar_valid_fraction_mean"] for r in rs])),
            "optical_valid_fraction_mean": float(np.mean([r["optical_valid_fraction_mean"] for r in rs])),
            "registration_status": "MIXED" if len({r["registration_status"] for r in rs}) > 1 else rs[0]["registration_status"],
            "thresholds": ";".join(thresholds),
            **calib_finalize(g["bins"]),
            "latency_ms_total": round(lat, 3),
            "latency_ms_per_item": round(lat / max(n, 1), 3),
            "expert_passes": ";".join(sorted({str(r["expert_passes"]) for r in rs})),
            "provenance": rs[0]["provenance"],
        }
        out.append(row)
    # Add ALL-region and ALL-temporal rollups not present in item rows.
    for keys in list(groups):
        condition, domain, policy, region, temporal = keys
        if region == "ALL" or temporal != "ALL":
            continue
    rollups = {}
    for r in item_rows:
        if r["temporal_stratum"] != "ALL":
            pass
        key = (r["condition"], r["domain"], r["policy"])
        rollups.setdefault(key, []).append(r)
    # The loop above grouped actual regions; construct ALL/ALL directly by
    # recursively using temporary rows tagged region=ALL.
    all_rows = []
    for rs in rollups.values():
        cloned = []
        for r in rs:
            q = dict(r); q["region"] = "ALL"; q["temporal_stratum"] = "ALL"
            cloned.append(q)
        all_rows.extend(cloned)
    # Temporal-only rollups.
    temporal_rows = []
    for r in item_rows:
        if r["region"] == "ALL":
            continue
        q = dict(r); q["region"] = "ALL"
        temporal_rows.append(q)
    # Reuse grouping by calling a small deterministic aggregator recursively,
    # then filter only desired ALL/ALL and ALL/<stratum>.
    def simple_aggregate(rs, region_value, temporal_value):
        tp = sum(r["tp"] for r in rs); fp = sum(r["fp"] for r in rs); fn = sum(r["fn"] for r in rs)
        stp = sum(r["served_tp"] for r in rs); sfp = sum(r["served_fp"] for r in rs); sfn = sum(r["served_fn"] for r in rs)
        refpx = sum(r["ref_pixels"] for r in rs)
        servedpx = refpx - sum(r["abstained_pixels"] for r in rs)
        bins = new_cal_bins()
        for r in rs:
            if r.get("_bins"):
                for k in bins:
                    bins[k] += r["_bins"][k]
        return {
            "seed": rs[0]["seed"], "condition": rs[0]["condition"],
            "domain": rs[0]["domain"], "policy": rs[0]["policy"],
            "region": region_value, "temporal_stratum": temporal_value,
            "n_items": len(rs), "n_cells": len({r["cell_id"] for r in rs}),
            "n_items_total": len(rs),
            "n_items_any_coverage": sum(r["n_items_any_coverage"] for r in rs),
            "n_items_full_coverage": sum(r["n_items_full_coverage"] for r in rs),
            "tp": tp, "fp": fp, "fn": fn, "served_tp": stp,
            "served_fp": sfp, "served_fn": sfn,
            **metric_dict(tp, fp, fn),
            "conditional_iou": metric_dict(stp, sfp, sfn)["iou"],
            "coverage_pixel": servedpx / refpx if refpx else None,
            "coverage_item_any": float(np.mean([r["coverage_item_any"] for r in rs])),
            "coverage_item_full": float(np.mean([r["coverage_item_full"] for r in rs])),
            "abstained_pixels": sum(r["abstained_pixels"] for r in rs),
            "abstained_positive": sum(r["abstained_positive"] for r in rs),
            "ref_pixels": refpx, "ref_positive": sum(r["ref_positive"] for r in rs),
            "sar_valid_fraction_mean": float(np.mean([r["sar_valid_fraction_mean"] for r in rs])),
            "optical_valid_fraction_mean": float(np.mean([r["optical_valid_fraction_mean"] for r in rs])),
            "registration_status": "MIXED" if len({r["registration_status"] for r in rs}) > 1 else rs[0]["registration_status"],
            "thresholds": ";".join(sorted({r["thresholds"] for r in rs})),
            **calib_finalize(bins),
            "latency_ms_total": round(sum(r["latency_ms_total"] for r in rs), 3),
            "latency_ms_per_item": round(float(np.mean([r["latency_ms_per_item"] for r in rs])), 3),
            "expert_passes": ";".join(sorted({str(r["expert_passes"]) for r in rs})),
            "provenance": rs[0]["provenance"],
        }
    final = [r for r in out if r["region"] != "ALL"]
    for key, rs in sorted(rollups.items()):
        final.append(simple_aggregate(rs, "ALL", "ALL"))
    tgroups = {}
    for r in item_rows:
        tgroups.setdefault((r["condition"], r["domain"], r["policy"],
                            r["temporal_stratum"]), []).append(r)
    for (condition, domain, policy, ts), rs in sorted(tgroups.items()):
        if ts != "ALL":
            final.append(simple_aggregate(rs, "ALL", ts))
    return final


def write_result_csv(path: Path, rows: list[dict]):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            q = dict(r)
            for k, v in list(q.items()):
                if isinstance(v, float):
                    q[k] = f"{v:.10g}"
            w.writerow(q)


def write_item_csv(path: Path, rows: list[dict], private=False):
    excluded = {"region", "temporal_stratum", "n_items", "n_cells",
                "n_items_total", "n_items_any_coverage", "n_items_full_coverage"}
    fields = ["seed", "condition", "domain", "policy", "cell_id", "product_id",
              "region", "temporal_stratum", "offset_days"]
    fields += [c for c in CSV_FIELDS if c not in excluded and c not in fields]
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_curve_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("")
        return
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def selective_curves(item_rows: list[dict]) -> list[dict]:
    """External QA-quality item retention, not label/confidence selection.

    Excluded items are reported and their positives are added to operational
    FN.  Retained-only risk is also supplied; it must not be quoted alone.
    """
    groups = {}
    for r in item_rows:
        if r["domain"] == "MATCHED_FULL_SAR" and r["temporal_stratum"] != "ALL":
            groups.setdefault((r["condition"], r["policy"]), {})[r["product_id"]] = r
    out = []
    for (condition, policy), by_item in sorted(groups.items()):
        rs = list(by_item.values())
        # Same quality ordering for every compared policy; no labels, no IoU,
        # no learned confidence and no tuning on eval outcomes.
        def quality(r):
            reg_pen = 1.0 if r["registration_status"] == "FAIL_2PX" else 0.0
            return (r["optical_valid_fraction_mean"]
                    + 0.25 * r["sar_valid_fraction_mean"] - reg_pen)
        rs.sort(key=lambda r: (quality(r), r["cell_id"], r["product_id"]), reverse=True)
        n = len(rs)
        total_pos = sum(r["ref_positive"] for r in rs)
        for frac in (1.0, 0.75, 0.50):
            k = max(1, int(round(frac * n)))
            kept, excluded = rs[:k], rs[k:]
            tp = sum(r["tp"] for r in kept); fp = sum(r["fp"] for r in kept)
            fn = sum(r["fn"] for r in kept)
            excluded_pos = sum(r["ref_positive"] for r in excluded)
            op_fn = fn + excluded_pos
            refpx_all = sum(r["ref_pixels"] for r in rs)
            served_all = sum(r["ref_pixels"] - r["abstained_pixels"] for r in kept)
            excluded_regions = Counter(r["region"] for r in excluded)
            out.append({
                "seed": rs[0]["seed"], "condition": condition, "policy": policy,
                "target_item_coverage": frac, "actual_item_coverage": k / n,
                "n_items_total": n, "n_items_retained": k,
                "n_items_excluded": n - k, "tp_retained": tp, "fp_retained": fp,
                "fn_retained": fn, "excluded_positive": excluded_pos,
                "operational_tp": tp, "operational_fp": fp, "operational_fn": op_fn,
                "retained_iou": metric_dict(tp, fp, fn)["iou"],
                "operational_iou": metric_dict(tp, fp, op_fn)["iou"],
                "retained_risk_1_minus_iou": 1 - metric_dict(tp, fp, fn)["iou"]
                if metric_dict(tp, fp, fn)["iou"] is not None else None,
                "operational_risk_1_minus_iou": 1 - metric_dict(tp, fp, op_fn)["iou"]
                if metric_dict(tp, fp, op_fn)["iou"] is not None else None,
                "pixel_coverage_including_excluded_items": served_all / refpx_all,
                "excluded_region_item_counts_json": json.dumps(dict(excluded_regions),
                                                                sort_keys=True),
                "selection": "predeclared external QA quality; labels/IoU unused",
            })
    return out


# ---------------- collect and reports ---------------------------------------
def completed_seeds() -> list[int]:
    out = []
    for seed in SEEDS:
        mp = run_dir(seed) / "metrics.json"
        if mp.exists() and read_json(mp).get("status") == "OK":
            out.append(seed)
    return out


def build_paired_summary(rows: list[dict], seeds: list[int]) -> dict:
    import run_phase6_prototype_b_fusion as PBF
    idx = result_index(rows)
    conditions = sorted({r["condition"] for r in rows
                         if r["domain"] == "MATCHED_FULL_SAR"})
    policies = ("FUSION_ALWAYS", "OPTICAL_ALWAYS", "DROPOUT_ALWAYS",
                "QA_GATE", "NATIVE_OPTICAL")
    out = {"generated_utc": utcnow(), "seeds": seeds,
           "scope": "exploratory 16-cell holdout; paired seed-level pooled IoU; "
                    "n<5 cannot support superiority",
           "by_condition": {}, "paired_comparisons": [],
           "b3_optical_valid_domain": {}}
    for cond in conditions:
        cdoc = {}
        for pol in policies:
            vals = [float(idx[(s, cond, pol, "MATCHED_FULL_SAR")]["iou"])
                    if (s, cond, pol, "MATCHED_FULL_SAR") in idx and
                    idx[(s, cond, pol, "MATCHED_FULL_SAR")]["iou"] not in ("", None)
                    else None for s in seeds]
            clean = [v for v in vals if v is not None]
            if clean:
                cdoc[pol] = {
                    "per_seed_iou": {str(s): v for s, v in zip(seeds, vals)},
                    "n": len(clean), "mean_iou": float(np.mean(clean)),
                    "sd_iou_ddof1": float(np.std(clean, ddof=1)) if len(clean) > 1 else 0.0,
                    "mean_coverage": float(np.mean([
                        float(idx[(s, cond, pol, "MATCHED_FULL_SAR")]["coverage_pixel"])
                        for s in seeds if (s, cond, pol, "MATCHED_FULL_SAR") in idx
                        and idx[(s, cond, pol, "MATCHED_FULL_SAR")]["coverage_pixel"] not in ("", None)]))
                    if any((s, cond, pol, "MATCHED_FULL_SAR") in idx for s in seeds) else None,
                }
        out["by_condition"][cond] = cdoc
        for left, right in (("QA_GATE", "FUSION_ALWAYS"),
                            ("QA_GATE", "OPTICAL_ALWAYS"),
                            ("NATIVE_OPTICAL", "OPTICAL_ALWAYS")):
            pairs = []
            for s in seeds:
                a = idx.get((s, cond, left, "MATCHED_FULL_SAR"))
                b = idx.get((s, cond, right, "MATCHED_FULL_SAR"))
                if a and b and a["iou"] not in ("", None) and b["iou"] not in ("", None):
                    pairs.append((s, float(a["iou"]), float(b["iou"])))
            if not pairs:
                continue
            deltas = [a - b for _s, a, b in pairs]
            blk = PBF.paired_block(f"{cond}:{left}-{right}",
                                   [a for _s, a, _b in pairs],
                                   [b for _s, _a, b in pairs],
                                   [s for s, _a, _b in pairs])
            blk["sign_test"] = TM.exact_sign_test(deltas)
            blk["n_seeds"] = len(pairs)
            out["paired_comparisons"].append(blk)
    # B3 uses the OPTICAL_VALID domain, exactly matching the accepted R3/A
    # evaluation family rather than the slightly smaller full-SAR mask.
    b3 = []
    for seed in seeds:
        matches = {}
        for r in rows:
            if (int(r["seed"]) == seed and r["domain"] == "OPTICAL_VALID"
                    and r["condition"] == "NATURAL_SAR_VALIDITY"
                    and r["region"] == "ALL" and r["temporal_stratum"] == "ALL"
                    and r["policy"] in ("OPTICAL_ALWAYS", "NATIVE_OPTICAL")):
                matches[r["policy"]] = r
        if len(matches) == 2:
            b3.append({"seed": seed,
                       "A_iou": float(matches["OPTICAL_ALWAYS"]["iou"]),
                       "R3_iou": float(matches["NATIVE_OPTICAL"]["iou"]),
                       "R3_minus_A": float(matches["NATIVE_OPTICAL"]["iou"])
                                     - float(matches["OPTICAL_ALWAYS"]["iou"]),
                       "ref_pixels": int(matches["NATIVE_OPTICAL"]["ref_pixels"]),
                       "sar_valid_fraction_mean": float(
                           matches["NATIVE_OPTICAL"]["sar_valid_fraction_mean"])})
    if b3:
        deltas = [r["R3_minus_A"] for r in b3]
        out["b3_optical_valid_domain"] = {
            "domain": "OPTICAL_VALID / NATURAL_SAR_VALIDITY; 30 m-comparable "
                      "R3 reprojection; no 10 m boundary claim",
            "per_seed": b3, "n_seeds": len(b3),
            "mean_A_iou": float(np.mean([r["A_iou"] for r in b3])),
            "mean_R3_iou": float(np.mean([r["R3_iou"] for r in b3])),
            "mean_delta": float(np.mean(deltas)),
            "improved": sum(d > 0 for d in deltas),
            "sign_test": TM.exact_sign_test(deltas),
            "wilcoxon": PBF.exact_wilcoxon(deltas)}
    return out


def collect() -> dict:
    seeds = completed_seeds()
    all_rows, all_items, curves, manifests, reuse = [], [], [], [], []
    for seed in seeds:
        d = run_dir(seed)
        all_rows.extend(read_csv_rows(d / "routing_results.csv"))
        all_items.extend(read_csv_rows(d / "item_results.csv"))
        curves.extend(read_csv_rows(d / "risk_coverage.csv"))
        m = read_json(d / "metrics.json")
        manifests.append(m)
        for expert, src in m["sources"].items():
            reuse.append({"seed": seed, "expert": expert, **src})
    write_result_csv(RESULTS_CSV, all_rows)
    # Item/curve CSV use normal DictWriter (strings already serialized).
    write_dict_rows(ITEMS_CSV, all_items)
    write_dict_rows(CURVES_CSV, curves)
    write_dict_rows(REUSE_CSV, reuse)
    agg = {"generated_utc": utcnow(), "seeds_completed": seeds,
           "seeds_missing": [s for s in SEEDS if s not in seeds],
           "n_result_rows": len(all_rows), "n_item_rows": len(all_items),
           "runs": [{k: m[k] for k in ("run_id", "seed", "status", "git_sha",
                                      "generated_utc", "wall_sec", "smoke_checks",
                                      "sources", "normalization",
                                      "r3_aggregation_gap_px")} for m in manifests]}
    AGG_MANIFEST.write_text(json.dumps(agg, indent=1))
    paired = build_paired_summary(all_rows, seeds)
    (EXP / "V8_PAIRED_STATS.json").write_text(json.dumps(paired, indent=1))
    (QUEUE_SUM / "V8_PAIRED_STATS.json").write_text(json.dumps(paired, indent=1))
    return agg


def read_csv_rows(path: Path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def write_dict_rows(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("")
        return
    fields = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def fnum(v, nd=4):
    if v in (None, "", "None"):
        return "NA"
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def result_index(rows):
    idx = {}
    for r in rows:
        if r["region"] == "ALL" and r["temporal_stratum"] == "ALL":
            idx[(int(r["seed"]), r["condition"], r["policy"], r["domain"])] = r
    return idx


def report(agg: dict):
    rows = read_csv_rows(RESULTS_CSV) if RESULTS_CSV.exists() else []
    idx = result_index(rows)
    seeds = agg["seeds_completed"]
    paired = build_paired_summary(rows, seeds) if rows else {"by_condition": {},
                                                             "paired_comparisons": []}
    # ---- implementation ----
    lines = [
        "# SPARTINAFM V8 IMPLEMENTATION — QUALITY-AWARE DUAL EXPERTS",
        "",
        f"Generated: {utcnow()}",
        "Status: bounded inference/evaluation only; **NO retraining**. "
        f"Completed seeds: {seeds or 'NONE'}.",
        "",
        "## 1. Scope and architecture",
        "",
        "V8 is a deterministic research gate around accepted experts, not a new "
        "trained unified model:",
        "",
        "- **B / fusion**: V7B 6-channel C5, source-frozen validation threshold.",
        "- **A / optical**: V7A 4-channel C5, source-frozen validation threshold.",
        "- **T1 / comparator**: existing Phase VIII stochastic SAR-dropout checkpoint.",
        "- **R3 / native optical**: accepted native 10 m predictions only, "
        "reprojected to the unchanged 30 m grid with the Phase VIII `average` "
        "rule and >=5/9 valid-subpixel requirement. No native fusion was run.",
        "",
        "The primary domain is the same 36 positive-bearing fusion products on "
        "16 exploratory holdout cells. The original full-SAR `eval_mask` is "
        "frozen for all synthetic conditions; pixels are never dropped after "
        "degradation. A secondary `OPTICAL_VALID` domain covers actual EO holes.",
        "",
        "**Region correction:** `P4.holdout_fusion_items()` copies the first "
        "S2 item's region to all fusion pairs (all old modality rows therefore "
        "say South_China_Sea). V8 rebuilds cell-region from the frozen S2 eval "
        "list. This changes metadata grouping only, not labels or counts.",
        "",
        "## 2. Checkpoint reuse and normalization",
        "",
        "Full per-seed SHA-256, byte size, threshold and source path are in "
        "`V8_CHECKPOINT_REUSE.csv` and `work/experiments_phase3/phase9_runs/"
        "V8_RUN_MANIFEST.json` (summaries force-added under "
        "`work/experiments_phase3/phase9_queue/summaries/`).",
        "",
        "| seed | expert | source run | threshold | ckpt SHA-256 |",
        "|---:|---|---|---:|---|",
    ]
    for r in read_csv_rows(REUSE_CSV) if REUSE_CSV.exists() else []:
        lines.append(f"| {r['seed']} | {r['expert']} | `{r['run_id']}` | "
                     f"{fnum(r['threshold'], 2)} | `{r['ckpt_sha256'][:16]}…` |")
    if not REUSE_CSV.exists():
        lines.append("| NA | NA | no completed source manifest | NA | NA |")
    lines += [
        "",
        "Source V7/R3 runs did **not** persist band mean/std. V8 therefore "
        "rebuilds B/T1 statistics from each seed's exact original matched "
        "245-item fusion training pool and A statistics from its S2-leg pool "
        "using `ds.compute_band_statistics`. Item count and positive/negative "
        "pixel counts are asserted against source `metrics.json`; the canonical "
        "stats SHA-256 is in each seed manifest. No holdout/val pixels enter "
        "normalization. R3 requires no recomputed stats because its accepted "
        "predictions are read directly.",
        "",
        "## 3. Predeclared QA gate (not learned on eval)",
        "",
        "For each pixel in the frozen evaluation domain:",
        "",
        "1. optical QA invalid → **ABSTAIN**;",
        "2. known registration FAIL (synthetic shift >=2 px here) → **A**;",
        "3. otherwise SAR-valid → **B**; SAR missing/invalid → **A**.",
        "",
        "A 1 px SAR shift is `WARN_1PX` and remains eligible for B; 2 px is "
        "`FAIL_2PX` and routes to A. No QA threshold, router threshold, fusion "
        "weight or model threshold was fitted on holdout regions. Tile SAR/"
        "optical fractions are reported but not optimized. `ABSTAIN_ALL` is a "
        "coverage/sensitivity control. Operational confusion counts treat "
        "abstained positives as FN; served-only counts and conditional IoU are "
        "separate columns.",
        "",
        "## 4. Conditions: actual versus synthetic",
        "",
        "| condition | status | intervention |",
        "|---|---|---|",
        "| FULL / NATURAL_SAR_VALIDITY | ACTUAL_EO | original observations and validity |",
        "| SAR_MISSING | SYNTHETIC | both post-normalization SAR channels = 0 (=band mean); optical fixed |",
        "| SAR_PARTIAL_25/50/75 | **SYNTHETIC_PARTIAL_SPATIAL_COVERAGE** | deterministic 8x8 px = 240 m blocks, item/cell hash, target reference-pixel coverage; optical fixed |",
        "| SAR_REG_SHIFT_1/2PX | **SYNTHETIC_REGISTRATION** | SAR-only right shift, no wrap, zero fill; optical fixed |",
        "| OPTICAL_BLOCK50 | **SYNTHETIC_OPTICAL_DEGRADATION** | deterministic 50% spatial optical blocks invalidated; SAR fixed |",
        "| temporal strata | ACTUAL_METADATA_ONLY | recovered S1/S2 timestamps: <=2, 3–4, >=5 days; no fabricated offsets and no causal claim |",
        "",
        "Actual SAR validity is additionally scored on the broader "
        "`OPTICAL_VALID` domain where that domain differs from the matched "
        "full-SAR mask. It is not relabelled as a synthetic partial-coverage "
        "experiment.",
        "",
        "## 5. Execution, safety and preservation",
        "",
        "- Queue root: `work/experiments_phase3/phase9_queue`; one flock-protected "
        "daemon via `phase9_scheduler.py daemon`; GPU 0 forbidden, physical "
        "1–3 only, scheduler minimum 8192 MiB free (stricter than 4096), <=3 "
        "jobs, one job/GPU. Foreign processes are never signalled.",
        "- s42 `--smoke` runs the full condition matrix and must pass mask "
        "geometry, SAR-only mutation, routing, grid, count-reconciliation and "
        "full-B accepted-confusion identity checks before other seeds enqueue.",
        "- Existing complete seed outputs are skipped. Incomplete/failed dirs "
        "are renamed `*.interrupted-<UTC>` with FAILURE.json and preserved; "
        "nothing is deleted. No output from other agents is modified. A "
        "seed-level `flock` now prevents duplicate same-seed writers. Early "
        "engineering retries (timing/export errors and one manually stopped "
        "stale process before that lock existed) are disclosed by the four "
        "preserved s42 interrupted dirs; final accepted runs passed all source "
        "count identities.",
        "- Hard gates: ledger `CONSUMED_CONFIRMATORY` with 26 units; Reserve "
        "IDs; proposed V1 25 and V2 IDs read from metadata only for exclusion; "
        "per-loader cell allow-list. No consumed-cohort, Reserve or proposed "
        "labels or inference products are accessed.",
        "- Reproduce: `python scripts/benchmarks/spartinashift/run_phase9_v8_routing.py --stage unit-test`; "
        "then scheduler enqueue/daemon; `--stage collect` and `--stage report`.",
        "",
        "## 6. Limitations",
        "",
        "Exploratory SILVER reference agreement only; GOLD=0. Synthetic masks "
        "do not reproduce real Sentinel-1 outage mechanisms, seam artefacts or "
        "registration geometry. Pixel ECE remains background-dominated; "
        "positive/negative class-conditional terms are diagnostic, not "
        "calibration certification. R3 remains a 30 m-comparable evaluation "
        "against nearest-lifted 30 m labels: no 10 m species boundary or small "
        "patch claim. Five seeds at most reach the exact sign-test floor "
        "p=0.0625; one seed cannot support superiority.",
    ]
    IMPL_MD.write_text("\n".join(lines) + "\n")

    # ---- partial SAR ----
    p = ["# V8 PARTIAL-SAR REPORT", "",
         f"Generated: {utcnow()}",
         f"Seeds complete: **{len(seeds)}/5** {seeds}; missing: "
         f"{agg['seeds_missing']}.", "",
         "## Smoke gate", ""]
    sm = []
    for m in agg["runs"]:
        c = m.get("smoke_checks") or {}
        sm.append(f"- s{m['seed']}: PASS={c.get('PASS')} "
                  f"items={c.get('n_items')} cells={c.get('n_cells')} "
                  f"mask_checks={c.get('mask_checks')} "
                  f"count_checks={c.get('count_reconciliations')} "
                  f"full_B_identity={bool((c.get('full_B_source_counts') or {}).get('PASS'))}")
    p += sm or ["- No completed seed."]
    p += ["", "## Cross-seed pooled-IoU summary", "",
          "Values are mean ± sample SD over completed seeds; per-seed values and "
          "exact paired tests are in `work/experiments_phase3/phase9_runs/"
          "V8_PAIRED_STATS.json`.", "",
          "| condition | n | B | A | T1 | QA | QA coverage | R3 | QA−B mean Δ (wins/n) |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for cond in ("FULL", "SAR_MISSING", "SAR_PARTIAL_25", "SAR_PARTIAL_50",
                 "SAR_PARTIAL_75", "SAR_REG_SHIFT_1PX", "SAR_REG_SHIFT_2PX",
                 "OPTICAL_BLOCK50"):
        c = paired["by_condition"].get(cond, {})
        if not c:
            continue
        n = max((v.get("n", 0) for v in c.values()), default=0)
        def ms(pol):
            v = c.get(pol)
            return (f"{v['mean_iou']:.4f}±{v['sd_iou_ddof1']:.4f}" if v else "—")
        qa_delta = next((b for b in paired["paired_comparisons"]
                         if b["comparison"] == f"{cond}:QA_GATE-FUSION_ALWAYS"), None)
        qd = (f"{qa_delta['mean_delta']:+.4f} "
              f"({qa_delta['n_pairs_improved']}/{qa_delta['n_seeds']})"
              if qa_delta else "—")
        qcov = c.get("QA_GATE", {}).get("mean_coverage")
        p.append(f"| {cond} | {n} | {ms('FUSION_ALWAYS')} | {ms('OPTICAL_ALWAYS')} | "
                 f"{ms('DROPOUT_ALWAYS')} | {ms('QA_GATE')} | "
                 f"{fnum(qcov, 3)} | {ms('NATIVE_OPTICAL')} | {qd} |")
    p += ["", "All partial-coverage rows below are **SYNTHETIC_PARTIAL_SAR_COVERAGE** "
          "(240 m deterministic spatial blocks), not observed outages. Optical "
          "input and the frozen label denominator are unchanged. Operational "
          "IoU counts abstentions as errors; coverage is served reference pixels.",
          "",
          "| seed | condition | B fusion IoU | A optical IoU | T1 dropout IoU | QA IoU | QA coverage | R3 IoU |",
          "|---:|---|---:|---:|---:|---:|---:|---:|"]
    for seed in seeds:
        for cond in ("FULL", "SAR_MISSING", "SAR_PARTIAL_25", "SAR_PARTIAL_50",
                     "SAR_PARTIAL_75", "SAR_REG_SHIFT_1PX", "SAR_REG_SHIFT_2PX",
                     "OPTICAL_BLOCK50"):
            vals = []
            for pol in ("FUSION_ALWAYS", "OPTICAL_ALWAYS", "DROPOUT_ALWAYS",
                        "QA_GATE", "NATIVE_OPTICAL"):
                r = idx.get((seed, cond, pol, "MATCHED_FULL_SAR"))
                vals.append(fnum(r.get("iou")) if r else "—")
            q = idx.get((seed, cond, "QA_GATE", "MATCHED_FULL_SAR"))
            cov = fnum(q.get("coverage_pixel"), 3) if q else "—"
            p.append(f"| {seed} | {cond} | {vals[0]} | {vals[1]} | {vals[2]} | "
                     f"{vals[3]} | {cov} | {vals[4]} |")
    p += ["", "## Actual recovered temporal-offset strata (descriptive only)", "",
          "No temporal offset was synthesized. Counts are products with both "
          "S1/S2 actual sensing timestamps; values average seed-level pooled "
          "IoU. Strata are observational and confounded, not a randomized "
          "temporal intervention.", "",
          "| condition | stratum | n seed rows | B mean IoU | QA mean IoU |",
          "|---|---|---:|---:|---:|"]
    tgroups = {}
    for r in rows:
        if (r["region"] == "ALL" and r["temporal_stratum"] != "ALL"
                and r["condition"] in ("FULL", "SAR_MISSING")
                and r["policy"] in ("FUSION_ALWAYS", "QA_GATE")):
            tgroups.setdefault((r["condition"], r["temporal_stratum"],
                                r["policy"]), []).append(float(r["iou"]))
    for cond in ("FULL", "SAR_MISSING"):
        for ts in ("LE2D", "3_4D", "GE5D", "UNKNOWN"):
            bv = tgroups.get((cond, ts, "FUSION_ALWAYS"))
            qv = tgroups.get((cond, ts, "QA_GATE"))
            if bv and qv:
                p.append(f"| {cond} | {ts} | {len(bv)} | {np.mean(bv):.4f} | "
                         f"{np.mean(qv):.4f} |")
    p += ["", "## Reading rule", "",
          ("All five planned seeds are present, but n=5 still reaches only the "
           "exact two-sided sign/Wilcoxon floor p=0.0625; no superiority claim "
           "is licensed." if len(seeds) == 5 else
           f"Only {len(seeds)}/5 seeds completed: this is a "
           f"**{len(seeds)}/5-seed engineering result**, not a superiority result.")
          + " Even with five seeds, these are "
          "paired exploratory observations and do not establish independent "
          "geographic confirmation. Full/missing numbers are consistency "
          "checks against V7/T1; partial and shift numbers are new synthetic "
          "stress evidence. See `V8_ROUTING_RESULTS.csv` for TP/FP/FN, "
          "served-only metrics, calibration, latency, every region and actual "
          "temporal strata."]
    PARTIAL_MD.write_text("\n".join(p) + "\n")

    # ---- selective prediction ----
    s = ["# V8 SELECTIVE PREDICTION REPORT", "",
         f"Generated: {utcnow()} · seeds {seeds or 'NONE'}.", "",
         "## Operational coverage and abstention", "",
         "`QA_GATE` abstains only for external optical QA failure; it does not "
         "use label confidence. `ABSTAIN_ALL` is the zero-coverage control. "
         "Operational IoU includes abstained positives as FN. Conditional "
         "served-only IoU is available in the CSV but must not be quoted as "
         "whole-region performance.", "",
         "| seed | condition | policy | pixel coverage | item any/full | operational IoU | conditional IoU | abstained pos |",
         "|---:|---|---|---:|---:|---:|---:|---:|"]
    for seed in seeds:
        for cond in ("FULL", "SAR_MISSING", "SAR_PARTIAL_25", "SAR_PARTIAL_50",
                     "SAR_PARTIAL_75", "SAR_REG_SHIFT_2PX", "OPTICAL_BLOCK50"):
            for pol in ("QA_GATE", "ABSTAIN_ALL"):
                r = idx.get((seed, cond, pol, "MATCHED_FULL_SAR"))
                if not r:
                    continue
                s.append(f"| {seed} | {cond} | {pol} | "
                         f"{fnum(r['coverage_pixel'], 3)} | "
                         f"{fnum(r['coverage_item_any'], 2)}/"
                         f"{fnum(r['coverage_item_full'], 2)} | "
                         f"{fnum(r['iou'])} | {fnum(r['conditional_iou'])} | "
                         f"{r['abstained_positive']} |")
    # Regional rows, no silent dropping.
    s += ["", "## Regional QA rows (ALL temporal strata)", "",
          "| seed | condition | region | policy | n items | coverage | IoU | FN | abstained pos |",
          "|---:|---|---|---|---:|---:|---:|---:|---:|"]
    for r in rows:
        if (r["temporal_stratum"] == "ALL" and r["region"] != "ALL"
                and r["policy"] == "QA_GATE"
                and r["condition"] in ("FULL", "SAR_MISSING", "SAR_PARTIAL_50",
                                       "OPTICAL_BLOCK50")):
            s.append(f"| {r['seed']} | {r['condition']} | {r['region']} | QA | "
                     f"{r['n_items']} | {fnum(r['coverage_pixel'], 3)} | "
                     f"{fnum(r['iou'])} | {r['fn']} | {r['abstained_positive']} |")
    # B3 paired contrast on the accepted OPTICAL_VALID domain.
    b3 = paired.get("b3_optical_valid_domain") or {}
    s += ["", "## B3: native optical R3 versus V7A (optical-only availability)", "",
          "This primary B3 contrast uses `OPTICAL_VALID`, exactly matching the "
          "accepted R3/A evaluation domain. On the smaller common full-SAR "
          "denominator the paired delta is essentially identical and is also "
          "in the long CSV. R3 here means saved native-10 m probabilities "
          "reprojected to 30 m; it does not test a 10 m boundary.", ""]
    for r in b3.get("per_seed", []):
        s.append(f"- s{r['seed']}: R3 {r['R3_iou']:.6f} vs A {r['A_iou']:.6f}; "
                 f"paired Δ {r['R3_minus_A']:+.6f}.")
    if b3:
        st = b3.get("sign_test") or {}
        wc = b3.get("wilcoxon") or {}
        s.append(f"\nCompleted paired seeds: {b3['n_seeds']}; mean A "
                 f"{b3['mean_A_iou']:.6f}, R3 {b3['mean_R3_iou']:.6f}, "
                 f"mean Δ {b3['mean_delta']:+.6f}; improved "
                 f"{b3['improved']}/{b3['n_seeds']}; exact sign p="
                 f"{st.get('p_exact_two_sided')}, Wilcoxon p="
                 f"{wc.get('p_exact_two_sided') if wc else None}. "
                 "Directional native-input benefit only at the n=5 floor; "
                 "**no 10 m species-boundary or small-patch claim**.")
    else:
        s.append("NOT_RUN: no completed paired R3/A rows.")
    # Item-retention summary across seeds; aggregate operational counts by
    # condition/policy/target rather than averaging ratios.
    curve_rows = read_csv_rows(CURVES_CSV) if CURVES_CSV.exists() else []
    s += ["", "## Item-level selective retention: operational risk includes excluded positives", "",
          "| condition | policy | target item coverage | n seeds | retained IoU (mean) | operational IoU (mean) | excluded pos (sum across seeds) |",
          "|---|---|---:|---:|---:|---:|---:|"]
    cgroups = {}
    for r in curve_rows:
        key = (r["condition"], r["policy"], r["target_item_coverage"])
        cgroups.setdefault(key, []).append(r)
    for (cond, pol, frac), rs in sorted(cgroups.items()):
        if cond not in ("SAR_PARTIAL_50", "OPTICAL_BLOCK50", "SAR_REG_SHIFT_2PX"):
            continue
        s.append(f"| {cond} | {pol} | {frac} | {len(rs)} | "
                 f"{fnum(np.mean([float(r['retained_iou']) for r in rs]), 4)} | "
                 f"{fnum(np.mean([float(r['operational_iou']) for r in rs]), 4)} | "
                 f"{sum(int(r['excluded_positive']) for r in rs)} |")
    s += ["", "## Calibration and expert-pass cost (cross-seed mean)", "",
          "| condition | policy | ECE10 | ECE positive | ECE negative | Brier | ms/item |",
          "|---|---|---:|---:|---:|---:|---:|"]
    cgroups = {}
    for r in rows:
        if (r["region"] == "ALL" and r["temporal_stratum"] == "ALL"
                and r["domain"] == "MATCHED_FULL_SAR"
                and r["condition"] in ("FULL", "SAR_MISSING", "SAR_PARTIAL_50",
                                       "OPTICAL_BLOCK50")
                and r["policy"] in ("FUSION_ALWAYS", "OPTICAL_ALWAYS",
                                    "DROPOUT_ALWAYS", "QA_GATE")):
            cgroups.setdefault((r["condition"], r["policy"]), []).append(r)
    for (cond, pol), rs in sorted(cgroups.items()):
        def mean_field(k):
            vals = [float(r[k]) for r in rs if r.get(k) not in ("", None)]
            return fnum(np.mean(vals), 4) if vals else "NA"
        s.append(f"| {cond} | {pol} | {mean_field('ece10')} | "
                 f"{mean_field('ece_positive')} | {mean_field('ece_negative')} | "
                 f"{mean_field('brier')} | {mean_field('latency_ms_per_item')} |")
    s += ["", "## Selective risk–coverage and calibration", "",
          "`V8_SELECTIVE_RISK_COVERAGE.csv` retains top 100/75/50% items by a "
          "predeclared external QA score (optical/SAR coverage and registration "
          "failure), never by labels or IoU. It supplies both retained-only risk "
          "and operational risk with excluded-item positives added to FN, plus "
          "excluded-region item counts. Confidence-only retention is not "
          "revalidated here because Phase VIII showed non-monotone item risk.",
          "",
          "ECE10 uses mean predicted probability versus observed positive rate "
          "and is background-dominated. `ece_positive` and `ece_negative` are "
          "class-conditional diagnostics; none certifies a calibrated "
          "probability on new geography. The research matrix computes B/A/T1 "
          "on every item. Latency columns are individual expert forward-pass "
          "times and QA_GATE is an expert-pass estimate (B+A when both occur), "
          "not end-to-end production routing latency. R3 rows reuse saved "
          "probabilities and contain no native-model inference latency.",
          "",
          "## Routing verdict", "",
          "**CONDITIONAL_FAILSAFE, NOT GENERAL RELIABILITY VALIDATION.** "
          "Pixel-level QA fallback helps under SAR absence and low partial-SAR "
          "coverage: QA−B is +0.0471 under complete absence (5/5), +0.0352 at "
          "25% (5/5), +0.0260 at 50% (4/5), but only +0.0138 at 75% with 2/5 "
          "wins. Under the synthetic 2 px registration failure, automatically "
          "discarding B for A hurts by −0.1264 IoU (0/5): the gate should flag/"
          "review registration rather than assume optical is safer. Under "
          "optical-block50, abstention leaves 0.500 pixel coverage and QA "
          "0.1259 versus B 0.1340 (−0.0080, 3/5), so abstention is not a "
          "demonstrated performance improvement. Item-level top-QA retention "
          "also fails the operational test when excluded positives are charged "
          "as FN: at 50% retention under SAR_PARTIAL_50, mean operational IoU "
          "is 0.0510 versus 0.0768 at full item coverage; for optical-block50 "
          "it is 0.0371 versus 0.1259. No confidence/router threshold was "
          "tuned, and no claim of improved selective risk or independent "
          "geographic robustness is made. The defensible use is a fail-safe "
          "optical fallback for missing SAR with explicit coverage flags, "
          "not automatic registration rejection or silent regional exclusion."]
    SELECTIVE_MD.write_text("\n".join(s) + "\n")


def status():
    print(json.dumps({"completed": completed_seeds(),
                      "missing": [s for s in SEEDS if s not in completed_seeds()]},
                     indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["unit-test", "run-one", "collect",
                                        "report", "status"], required=True)
    ap.add_argument("--seed", type=int, choices=SEEDS)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--device", default="auto")
    args = ap.parse_args()
    if args.stage == "unit-test":
        print(json.dumps(unit_tests(), indent=1)); return
    if args.stage == "run-one":
        assert args.seed is not None
        device = args.device
        if device == "auto":
            import torch
            cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
            if torch.cuda.is_available() and cvd not in ("", "-1"):
                assert cvd.split(",")[0] in ("1", "2", "3"), cvd
                device = "cuda"
            else:
                device = "cpu"
        if device == "cuda":
            cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
            assert cvd.split(",")[0] in ("1", "2", "3"), (
                f"refusing unapproved physical GPU visibility: {cvd!r}")
        with seed_run_lock(args.seed):
            run_seed(args.seed, args.smoke, device)
        return
    if args.stage == "collect":
        agg = collect()
        print(json.dumps({"seeds": agg["seeds_completed"],
                          "missing": agg["seeds_missing"],
                          "rows": agg["n_result_rows"]}, indent=1)); return
    if args.stage == "report":
        agg_path = AGG_MANIFEST
        agg = read_json(agg_path) if agg_path.exists() else collect()
        report(agg)
        print("wrote implementation/partial/selective reports"); return
    status()


if __name__ == "__main__":
    main()
