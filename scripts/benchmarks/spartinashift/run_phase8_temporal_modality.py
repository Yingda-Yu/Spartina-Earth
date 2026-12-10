#!/usr/bin/env python3
"""Phase VIII P2: temporal & missing-modality CONTROLLED PROTOTYPES over the
SAME matched cohort / C5 6ch + A4 configuration as V7-B (so contrasts are
attributable). Deliberately small: these are prototypes to decide whether any
component is justified for PERMANENT V7 inclusion — not V7 changes.

Arms (seeds {42, 17, 2026, 7, 123} — identical to V7-B for exact seed pairing;
run root work/experiments_phase3/phase8_runs/, run ids prefixed TMP_TM*):

  T0  REUSED = Phase VII V7B_k100_s{seed} (C5 6ch + A4, actual S2+S1;
      verified from existing run dirs, NOT retrained) — baseline control.
  T1  TMP_TM1_s{seed}: STOCHASTIC MODALITY DROPOUT — during training only,
      each per-sample forward zeroes the 2 SAR channels post-normalization
      (0 = band mean, PBF s1zeroed convention) with prob p=0.3 (Bernoulli,
      fresh draw per sample per epoch); model selection (val sweep) and ALL
      inference use the FULL 6ch input. Same C5/A4/cohort/schedule as V7-B.
  T2  TMP_TM2_s{seed}: EXPLICIT AVAILABILITY-MASK TRAINING — 7-channel C5
      (6ch + 1 constant SAR-availability flag plane, 2-valued {0,1});
      during training each per-sample forward draws Bernoulli(p=0.3): missing
      => SAR zeroed post-norm + flag 0, else flag 1. In-run holdout eval uses
      full inputs (flag=1). Missing-SAR inference (flag=0 + SAR zeroed) is
      run separately as TMP_TM3_T2_s{seed}.
  T3  TMP_TM3_T0/T1/T2_s{seed}: MISSING-MODALITY INFERENCE ONLY — evaluate the
      T0 (REUSED V7B) / T1 / T2 checkpoints with SAR channels zeroed
      post-normalization at inference (NO retraining; T2 additionally sets
      flag=0). Source run's val-frozen threshold reused (no refitting).
      Measures robustness of full-input models to test-time missing SAR.
  T4  IRREGULAR OBSERVATION INTERVALS: DATA_BOUND (honest). Evidence: the
      training queue's products carry ONLY {product_id, sensor, year, tertile,
      qa_gate_pass, n_bytes} — no acquisition DOY/date at product granularity
      (verified: 0/414 pilot-index entries carry date/doy/month); training
      items are SINGLE same-tertile 2020 S2+S1 composites (P4.fusion_pairs_
      for_unit), so there is no observation sequence with intervals to jitter.
      The only temporal structure is the predeclared phenology-tertile slot
      geometry (EARLY/MID/LATE). True irregular-interval training would need a
      new multi-date data layer; NOT faked here. The closest implementable
      analog (dropped seasonal-observation availability) is covered by T5B's
      slot-availability flags.
  T5A TMP_TM5A_s{seed}: MULTI-OBSERVATION SEASONAL REPRESENTATION,
      inference-level (late fusion): mean of a holdout cell's 1-3 per-season
      pair PROBABILITY rasters (from the T0 checkpoint's exported predictions)
      scored on the union availability domain. CPU-only; no retraining.
  T5B TMP_TM5B_s{seed}: MULTI-OBSERVATION SEASONAL REPRESENTATION, trained
      (early fusion): per-unit slot-stacked input = 3 seasonal slots x 6ch
      (missing slot = NaN planes -> post-norm 0 = band mean) + 3 per-slot
      availability flag planes = 21ch C5 + A4 soft supervision (pool-exact pw
      recalibration on the stacked pool). Holdout evaluated on per-cell stacked
      items (same cells; union availability domain — pixel domain shared with
      T5A so T5B-vs-T5A isolates trained-early-fusion vs inference-late-fusion).

Paired endpoints: pooled holdout IoU/F1/precision/recall @ source-frozen thr,
per-seed paired sign tests (exact two-sided binomial) + exact two-sided
Wilcoxon (PBF.paired_block, as in Phases VI-VIII) vs T0; positive prediction
fraction (PPF) reported for every arm.

REUSED (imported, NOT forked): P7.v7_deep_train (C5+A4 recipe — T1/T2 inject
their stochastic deltas via a thin wrapper module around the C5 net built by
PC.build_model, monkey-patched per arm, exactly the PBF/P7 install_* pattern),
P7.install_fusion_loader / assert_eval_safety / reserve_cells /
calibration_summary / patch_geometry_for, P4 fusion data layer, PBF.pair_rows
stats (exact_wilcoxon/paired_block), B selection/queue/loaders/_prep_single/
holdout_eval/checksums, PC.build_model/small_patch_metrics.
NEW here: orchestration only — arm matrix, wrapper modules (SARDropoutNet /
SARAvailFlagNet), slot-stack builder (per-cell 3-tertile stacking with
availability flags), missing-modality inference evaluator, seasonal late
fusion evaluator, ledger gate, shared cross-agent GPU coordination
(phase8_runs/PROGRESS.json flock; total concurrent <= 3 across ALL agents),
CSV/MD writers, paired sign+Wilcoxon stats.

PROTECTED DATA (hard): CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json gated at
startup and per run-one (status must be CONSUMED_CONFIRMATORY, 26 units) —
the 26 stage_d_eval units are NEVER read; sealed Reserve cells NEVER read
(asserted disjoint); the Phase VIII PROPOSED_FROZEN 25-unit successor cohort
is NOT touched (no label reads, no inference). Evaluation uses ONLY the frozen
exploratory 16-cell holdout (freeze sha asserted) with the P2-val frozen
threshold protocol.

GPU POLICY (HARD, owner mandate): physical GPU 0 PROHIBITED; allowed 1,2,3;
before EVERY launch nvidia-smi memory.free >= 4096 MiB on the target GPU;
ONE run per GPU; total concurrent training runs across ALL agents <= 3 via
the shared PROGRESS.json ({"running": {run_id: gpu}}, flock-protected atomic
read-modify-write); at capacity sleep 600-900 s and recheck; foreign jobs
(glaucoma/ComfyUI/other agents) NEVER touched.

Usage:
  python run_phase8_temporal_modality.py --stage plan
  python run_phase8_temporal_modality.py --stage run            # 20 GPU runs
  python run_phase8_temporal_modality.py --stage run-one --run-id TMP_TM1_s42
      [--max-epochs N]
  python run_phase8_temporal_modality.py --stage t5a            # CPU-only T5A
  python run_phase8_temporal_modality.py --stage status
  python run_phase8_temporal_modality.py --stage collect        # CSV
  python run_phase8_temporal_modality.py --stage analyze        # paired stats
  python run_phase8_temporal_modality.py --stage report         # MD
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fcntl
import json
import math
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
import dataset as ds  # noqa: E402  (Sample, apply_normalization)

EXP = REPO / "work/experiments_phase3/phase8_runs"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"            # shared cross-agent coordination
PROGRESS_LOCK = EXP / "PROGRESS.json.lock"  # same lock path as the other agents
RUN_STATUS = EXP / "TMP_TM_RUN_STATUS.json"  # this agent only
RESULTS_CSV = V1B / "phase2" / "V7_TEMPORAL_MODALITY_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "V7_TEMPORAL_AND_MISSING_MODALITY_REPORT.md"
STATS_JSON = EXP / "TMP_TM_PAIRED_STATS.json"
LEDGER = V1B / "phase2" / "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"
GEOM_FUSION_TM = EXP / "TMP_TM_holdout_patch_geometry_fusion.json"
GEOM_STACK_TM = EXP / "TMP_TM_holdout_patch_geometry_stack.json"
SCHED_PIDFILE = EXP / "TMP_TM_SCHEDULER.pid"

K = P7.K
SEEDS = P7.SEEDS                            # {42, 17, 2026, 7, 123}
MAX_EPOCHS = P7.MAX_EPOCHS
PATIENCE = P7.PATIENCE
ARCH_LABEL = P7.ARCH_LABEL["C5"]

ALLOWED_GPUS = ("1", "2", "3")              # physical; GPU 0 PROHIBITED
FORBIDDEN_GPUS = ("0",)
GPU_MIN_FREE_MIB = 4096                     # memory.free requirement at launch
MAX_TOTAL_CONCURRENT = 3                    # across ALL phase8 agents

RUN_PREFIX = "TMP"                          # run dirs: TMP_TM*_s<seed> etc.
P_DROPOUT = 0.3                             # T1/T2 missing-SAR probability
TERTILE_ORDER = ("EARLY", "MID", "LATE")
TERTILE_SUFFIX = {"E": "EARLY", "M": "MID", "L": "LATE"}
STACK_PREFIX = "STACK|"
SLOT_DATA_BANDS = ("S2_B2", "S2_B3", "S2_B4", "S2_B8", "S1_VV", "S1_VH")
FLAG_BANDS = tuple(f"AVAIL_{t}" for t in TERTILE_ORDER)
STACK_IN_CH = 3 * len(SLOT_DATA_BANDS) + len(FLAG_BANDS)   # 21

TRAIN_ARMS = ("TM1", "TM2", "TM5B")
INFER_ARMS = ("TM3_T0", "TM3_T1", "TM3_T2")
EVAL_ARM = "TM5A"                           # CPU-only, run via --stage t5a
ALL_ARMS = TRAIN_ARMS + INFER_ARMS + (EVAL_ARM,)

ARM_DOC = {
    "TM1": {
        "label": "T1 stochastic SAR modality dropout p=0.3 in training "
                 "(per-sample Bernoulli zeroing of SAR channels post-norm); "
                 "full-6ch model selection and inference",
        "kind": "train", "domain": "fusion", "in_ch_samples": 6,
        "in_ch_model": 6,
    },
    "TM2": {
        "label": "T2 explicit SAR availability-mask training: 7ch C5 "
                 "(6ch + constant 2-valued availability flag plane); "
                 "stochastic missing-SAR p=0.3 in training (SAR zeroed "
                 "post-norm + flag 0 when missing); in-run eval with-SAR "
                 "(flag=1); missing-SAR inference = TM3_T2",
        "kind": "train", "domain": "fusion", "in_ch_samples": 6,
        "in_ch_model": 7,
    },
    "TM5B": {
        "label": "T5B trained multi-observation seasonal representation: "
                 "per-unit slot-stacked input (3 tertile slots x 6ch, missing "
                 "slot = NaN planes -> post-norm band-mean zeros) + 3 "
                 "per-slot availability flags = 21ch C5 + A4 (pool-exact pw "
                 "recalibration on the stacked pool); per-cell stacked "
                 "holdout eval on the union availability domain",
        "kind": "train", "domain": "stack", "in_ch_samples": STACK_IN_CH,
        "in_ch_model": STACK_IN_CH,
    },
    "TM3_T0": {
        "label": "T3 missing-modality INFERENCE ONLY on the T0 (REUSED V7B) "
                 "checkpoint: SAR channels zeroed post-norm at test time, "
                 "no retraining, source-frozen threshold reused",
        "kind": "infer", "domain": "fusion", "source": "T0",
    },
    "TM3_T1": {
        "label": "T3 missing-modality INFERENCE ONLY on the T1 "
                 "(modality-dropout) checkpoint: SAR zeroed post-norm at "
                 "test time, no retraining, source-frozen threshold reused",
        "kind": "infer", "domain": "fusion", "source": "TM1",
    },
    "TM3_T2": {
        "label": "T2 missing-SAR inference (completes T2's two-condition "
                 "eval): T2 checkpoint, SAR zeroed post-norm AND flag=0 at "
                 "test time, no retraining, source-frozen threshold reused",
        "kind": "infer", "domain": "fusion", "source": "TM2",
    },
    "TM5A": {
        "label": "T5A multi-observation seasonal late fusion (inference-"
                 "level, CPU-only): mean of a holdout cell's 1-3 per-season "
                 "pair probability rasters from the T0 checkpoint's exported "
                 "predictions, scored on the union availability domain at "
                 "the source-frozen threshold",
        "kind": "cpu", "domain": "stack", "source": "T0",
    },
}

SOURCE_RUN = {  # T3/T5A source checkpoints: arm -> (run_id template, root)
    "T0": ("V7B_k100_s{seed}", P7.EXP),
    "TM1": (RUN_PREFIX + "_TM1_s{seed}", EXP),
    "TM2": (RUN_PREFIX + "_TM2_s{seed}", EXP),
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


# ---------------- safety gates ------------------------------------------------
def confirmatory_ledger_gate() -> dict:
    """HARD gate: the confirmatory-cohort consumption ledger must exist and
    record CONSUMED_CONFIRMATORY with exactly 26 units; this runner never
    reads those units' labels and never runs inference on them."""
    if not LEDGER.exists():
        raise RuntimeError(
            "REFUSING to run: CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json "
            "missing — cannot verify stage_d_eval protection")
    doc = json.load(open(LEDGER))
    if doc.get("status") != "CONSUMED_CONFIRMATORY":
        raise RuntimeError(
            f"REFUSING to run: unexpected ledger status {doc.get('status')!r}")
    n_protected = doc["cohort"]["n_units"]
    if n_protected != 26:
        raise RuntimeError(f"REFUSING: ledger cohort size {n_protected} != 26")
    return {"status": doc["status"], "n_protected_units": n_protected,
            "ledger_sha256": ds.sha256_file(LEDGER), "checked_utc": utcnow()}


def verify_reused_t0(seed: int) -> tuple[Path, dict]:
    """T0 REUSED guard: the Phase VII V7B run for this seed must be complete,
    freeze-matched, and config-identical (C5 6ch + A4, k100 clu)."""
    rid = f"V7B_k100_s{seed}"
    d = P7.EXP / rid
    mp, cp = d / "metrics.json", d / "config.json"
    if not (mp.exists() and cp.exists()):
        raise RuntimeError(f"T0 REUSED source missing: {d}")
    met = json.load(open(mp))
    cfg = json.load(open(cp))
    if met.get("status") != "OK" or met.get("freeze_sha256") != B.FREEZE_SHA256:
        raise RuntimeError(f"T0 REUSED source not usable: {rid}")
    if not (cfg.get("architecture") == ARCH_LABEL
            and cfg.get("input_channels") == 6
            and cfg.get("supervision") == "A4_soft_pw"
            and cfg.get("mode") == "clu" and cfg.get("k") == K):
        raise RuntimeError(f"T0 REUSED config mismatch: {rid}")
    if not (d / "ckpt.pt").exists():
        raise RuntimeError(f"T0 REUSED checkpoint missing: {d}/ckpt.pt")
    return d, met


# ---------------- arm matrix ---------------------------------------------------
def build_matrix() -> list[dict]:
    specs = []
    for arm in TRAIN_ARMS + INFER_ARMS:      # training first, then inference
        for seed in SEEDS:
            specs.append({"run_id": f"{RUN_PREFIX}_{arm}_s{seed}", "arm": arm,
                          "k": K, "seed": seed})
    return specs


def parse_run_id(run_id: str) -> tuple[str, int]:
    body = run_id[len(RUN_PREFIX) + 1:]
    for arm in ALL_ARMS:
        if body.startswith(arm + "_s"):
            return arm, int(body[len(arm) + 2:])
    raise ValueError(f"unparseable phase8-TM run_id: {run_id}")


# ---------------- cross-agent GPU coordination (shared PROGRESS.json) ----------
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


def purge_own_stale() -> list[str]:
    """Remove ONLY this agent's prefix (TMP_TM*) from the shared running map —
    safe because at scheduler start nothing of ours is running. Foreign
    entries (V7*/B_*/GEO_*/S[1-5]_*/native_res_*/...) are never touched."""
    removed = []
    with _progress_lock():
        doc = json.load(open(PROGRESS)) if PROGRESS.exists() else {}
        running = dict(doc.get("running") or {})
        for rid in [r for r in running if r.startswith(RUN_PREFIX)]:
            del running[rid]
            removed.append(rid)
        if removed:
            doc["running"] = running
            _atomic_write(PROGRESS, doc)
    return removed


def gpu_free_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.free",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def claim_gpu(run_id: str, gpu: str) -> bool:
    """Atomic read-modify-write of the shared PROGRESS.json (schema
    {"running": {run_id: gpu}}); foreign keys preserved. Enforces: run not
    already registered, GPU not already taken by ANY agent, total concurrent
    (all agents) < MAX_TOTAL_CONCURRENT."""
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


def save_run_status(rid: str, **fields) -> None:
    doc = json.load(open(RUN_STATUS)) if RUN_STATUS.exists() else {}
    doc.setdefault("agent", "phase8_temporal_modality")
    doc.setdefault("created_utc", utcnow())
    doc.setdefault("host", socket.gethostname())
    doc.setdefault("runs", {})
    doc["runs"][rid] = {**doc["runs"].get(rid, {}), **fields,
                        "updated_utc": utcnow()}
    _atomic_write(RUN_STATUS, doc)


# ---------------- wrappers (T1/T2 stochastic deltas) ---------------------------
def _make_wrapper(kind: str, net, p: float):
    """Thin wrapper module around the C5 net; state-dict keys are 'net.*'
    (rebuild with the SAME kind for checkpoint reload). T1 ('TM1'): train-mode
    per-forward Bernoulli(p) zeroing of SAR channels 4:6 post-normalization
    (0 = band mean); eval mode = identity (full 6ch); fresh draw per sample
    per epoch (batch size is 1 here). T2 ('TM2'): appends a constant 2-valued
    SAR-availability flag plane (6ch -> 7ch net); train mode: Bernoulli(p)
    missing => SAR zeroed post-norm + flag 0; eval mode: eval_sar_present
    controls both (default True = full inputs; TM3_T2 sets False)."""
    import torch
    import torch.nn as nn

    class SARWrapper(nn.Module):
        def __init__(self, net, p):
            super().__init__()
            self.net = net
            self.p = p
            self.kind = kind
            self.eval_sar_present = True

        def forward(self, x):
            if self.kind == "TM1":
                if self.training and float(torch.rand(()).item()) < self.p:
                    x = torch.cat([x[:, :4],
                                   torch.zeros_like(x[:, 4:6])], dim=1)
                return self.net(x)
            if self.training:
                present = float(torch.rand(()).item()) >= self.p
            else:
                present = bool(self.eval_sar_present)
            if not present:
                x = torch.cat([x[:, :4], torch.zeros_like(x[:, 4:6])], dim=1)
            flag = torch.full((x.shape[0], 1, *x.shape[2:]),
                              1.0 if present else 0.0,
                              device=x.device, dtype=x.dtype)
            return self.net(torch.cat([x, flag], dim=1))

    return SARWrapper(net, p)


def install_arm_model(arm: str) -> None:
    """Monkey-patch PC.build_model for THIS run-one process so
    P7.v7_deep_train builds the arm's wrapped network (PBF/P7 install_*
    pattern; no training-code fork)."""
    orig = PC.build_model

    if arm == "TM1":
        def build(cfg, in_ch, seed):
            assert cfg == "C5" and in_ch == 6, (cfg, in_ch)
            return _make_wrapper("TM1", orig(cfg, in_ch, seed), P_DROPOUT)
    elif arm == "TM2":
        def build(cfg, in_ch, seed):
            assert cfg == "C5" and in_ch == 6, (cfg, in_ch)
            return _make_wrapper("TM2", orig(cfg, in_ch + 1, seed),
                                 P_DROPOUT)
    else:                                                  # pragma: no cover
        raise ValueError(arm)
    PC.build_model = build


def restore_arm_model() -> None:
    PC.build_model = _ORIG_BUILD_MODEL


_ORIG_BUILD_MODEL = PC.build_model


# ---------------- T5B slot-stack data plumbing ---------------------------------
def tertile_of_pid(pid: str) -> str:
    """Tertile from the product-id suffix (E/M/L), cross-checked against the
    pilot index when the product is registered there (all 414 entries and all
    36 holdout pair legs verified consistent)."""
    sfx = pid.rsplit("_", 1)[-1]
    if sfx not in TERTILE_SUFFIX:
        raise ValueError(f"no tertile suffix in product id: {pid}")
    t = TERTILE_SUFFIX[sfx]
    reg = B.pd_.pilot_index().get(pid)
    if reg is not None and reg.get("tertile") != t:
        raise RuntimeError(f"tertile mismatch for {pid}: "
                           f"{reg.get('tertile')} vs suffix {t}")
    return t


def stack_band_names() -> tuple[str, ...]:
    return (tuple(f"{t}_{b}" for t in TERTILE_ORDER for b in SLOT_DATA_BANDS)
            + FLAG_BANDS)


def _norm_pair_row(p: dict) -> dict:
    """Accept both pair-row key shapes (PBF.pair_rows: s2/s1; P4 items:
    s2_pid/s1_pid)."""
    return {"s2": p.get("s2") or p["s2_pid"],
            "s1": p.get("s1") or p["s1_pid"],
            "tertile": p.get("tertile")}


def build_stack_sample(cell_id: str, pairs: list[dict], source_key: str,
                       region: str) -> ds.Sample:
    """Per-cell slot-stacked sample: 3 seasonal slots x 6ch + 3 availability
    flags. Present slot = the pair's raw fusion tensor (NaN outside its
    validity — normalizes to 0 = band mean via _prep_single); absent slot =
    NaN planes + flag 0 (post-norm band-mean zeros — the established zeroing
    convention). eval_mask = union of the present pairs' eval masks (cell
    label domain & at least one valid seasonal observation)."""
    loaded = {}
    for p in pairs:
        t = p.get("tertile") or tertile_of_pid(p["s2"])
        assert tertile_of_pid(p["s1"]) == t, (p["s1"], t)
        loaded[t] = P4.load_fusion_any(cell_id, p["s2"], p["s1"], source_key,
                                       region)
    ref = next(loaded[t] for t in TERTILE_ORDER if t in loaded)
    H, W = ref.label.shape
    xs, masks = [], []
    for t in TERTILE_ORDER:
        flag = np.full((1, H, W), np.nan if t not in loaded else 1.0,
                       dtype=np.float32)
        if t in loaded:
            s = loaded[t]
            assert s.label.shape == (H, W), (cell_id, s.label.shape)
            assert np.array_equal(s.label, ref.label), cell_id
            xs.append(s.x.astype(np.float32))
            masks.append(s.eval_mask)
        else:
            xs.append(np.full((6, H, W), np.nan, dtype=np.float32))
        xs.append(flag)
    x = np.concatenate(xs, axis=0)
    eval_mask = np.zeros((H, W), dtype=bool)
    for m in masks:
        eval_mask |= m
    valid = eval_mask.copy()
    return ds.Sample(cell_id, f"{STACK_PREFIX}{cell_id}", source_key, x,
                     ref.label, eval_mask, valid, stack_band_names(),
                     "s2+s1x3stack", region)


def install_stack_loaders() -> None:
    """Dispatch STACK| product ids to the stack builder (install_fusion_loader
    pattern): B.load_any_sample for samples, B.grid_of_any for the per-cell
    grid (STACK ids are per-cell; grid is a per-cell property)."""
    P7.install_fusion_loader()               # '+' dispatch first (innermost)
    _orig_load, _orig_grid = B.load_any_sample, B.grid_of_any

    def load_any(cell_id, product_id, source_key, region):
        if product_id.startswith(STACK_PREFIX):
            pairs = _stack_pairs_by_cell.get(cell_id)
            if pairs is None:
                raise RuntimeError(f"no registered stack pairs for {cell_id}")
            return build_stack_sample(cell_id, pairs, source_key, region)
        return _orig_load(cell_id, product_id, source_key, region)

    def grid_of_any(cell_id, product_id):
        if product_id.startswith(STACK_PREFIX):
            pairs = _stack_pairs_by_cell.get(cell_id)
            if not pairs:
                raise RuntimeError(f"no registered stack pairs for {cell_id}")
            return _orig_grid(cell_id, pairs[0]["s2"])
        return _orig_grid(cell_id, product_id)

    B.load_any_sample = load_any
    B.grid_of_any = grid_of_any


_stack_pairs_by_cell: dict[str, list[dict]] = {}


def register_stack_pairs(pairs: list[dict]) -> None:
    """pairs: rows with cell_id + s2/s1 (or s2_pid/s1_pid) pids (+ optional
    tertile); grouped per cell in canonical TERTILE_ORDER for the STACK|
    loader."""
    grouped: dict[str, list[dict]] = {}
    for p in pairs:
        r = _norm_pair_row(p)
        r["tertile"] = r["tertile"] or tertile_of_pid(r["s2"])
        grouped.setdefault(p["cell_id"], []).append(r)
    for cid, rows in grouped.items():
        rows.sort(key=lambda r: TERTILE_ORDER.index(r["tertile"]))
        assert len({r["tertile"] for r in rows}) == len(rows), cid
    _stack_pairs_by_cell.update(grouped)


def install_stack_stats() -> None:
    """Availability-flag planes must pass through normalization UNCHANGED.
    compute_band_statistics is patched (this process only) to force the three
    flag bands' stats to mean=0/std=1, so apply_normalization is the identity
    on them (raw 0/1 preserved). Data channels keep their true pool stats."""
    orig = B.compute_band_statistics

    def stats_of(samples):
        st = orig(samples)
        for nm in FLAG_BANDS:
            st[nm] = {"mean": 0.0, "std": 1.0, "n": -1}
        return st

    B.compute_band_statistics = stats_of


def restore_stack_patches() -> None:
    B.compute_band_statistics = _ORIG_BAND_STATS


_ORIG_BAND_STATS = B.compute_band_statistics


def zero_sar_prep() -> None:
    """Missing-modality inference (TM3_T0/TM3_T1): zero the SAR channels
    post-normalization (0 = band mean; PBF s1zeroed convention) EVERYWHERE
    _prep_single is used — here, the holdout deep_predict path."""
    orig = B._prep_single

    def prep(s, stats):
        x, y, v = orig(s, stats)
        x[4:6] = 0.0
        return x, y, v

    B._prep_single = prep


def restore_prep() -> None:
    B._prep_single = _ORIG_PREP


_ORIG_PREP = B._prep_single


# ---------------- shared cohort / eval plumbing --------------------------------
def fusion_cohort(seed: int) -> dict:
    """The identical matched cohort machinery as Phase VII V7 arms for this
    seed (P7.run_one logic, verbatim): clu k=100 selection restricted to
    same-tertile 2020 S1+S2 QA-passed pairs; frozen 16-cell holdout fusion
    eval items; reserve/stage_d/holdout asserts."""
    P7.install_fusion_loader()
    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": K, "seed": seed})
    reserve = P7.reserve_cells()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert not ({u["cell_id"] for u in units} & reserve), "RESERVE cell selected"
    assert not ({u["cell_id"] for u in units} & stage_d), "stage_d_eval selected"

    matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
    n_excluded = len(units) - len(matched)
    pairs = PBF.pair_rows(matched)
    assert pairs, f"no matched pairs for seed {seed}"

    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()
    freeze_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    P7.assert_eval_safety(fus_items, freeze_cells, stage_d, reserve)

    def unit_region(u):
        return B.REGION_BY_SEGMENT[u["coastal_segment"]]

    unit_pairs = [{"cell_id": u["cell_id"], "s2": p["s2"], "s1": p["s1"],
                   "tertile": p["tertile"], "region": unit_region(u)}
                  for u in matched
                  for p in P4.fusion_pairs_for_unit(u)]
    train_items = [{"cell_id": p["cell_id"],
                    "product_id": f"{p['s2']}+{p['s1']}",
                    "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                   for p in pairs]
    return {"queue": queue, "units": units, "reserve": reserve,
            "stage_d": stage_d, "matched": matched, "n_excluded": n_excluded,
            "pairs": pairs, "unit_pairs": unit_pairs,
            "train_items": train_items, "val_fusion": val_fusion,
            "val_dropped": val_dropped, "fus_items": fus_items,
            "fus_skipped": fus_skipped}


def load_train_samples(train_items: list[dict]) -> tuple[list, list]:
    samples, skipped = [], []
    for it in train_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    return samples, skipped


def hold_fusion_samples(fus_items: list[dict]) -> list:
    return [B.load_any_sample(i["cell_id"], i["product_id"], i["source_key"],
                              i["region"]) for i in fus_items]


def deep_predict_factory(model, stats, device, pad_hw):
    """Mirror of P7.v7_deep_train.deep_predict (pad to /32, sigmoid, crop)."""
    import torch
    from train import pad_to_size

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


def ppf_from_preds(run_dir: Path, thr: float, samples: list,
                   mask_of=None) -> float | None:
    """Positive prediction fraction: predicted-positive / evaluable pixels
    (eval_mask & label != 255), pooled over the run's exported probability
    GeoTIFFs (native-grid, band 1)."""
    import rasterio
    tot_p = tot_m = 0
    for s in samples:
        tif = run_dir / "predictions" / f"pred_{s.product_id}.tif"
        if not tif.exists():
            continue
        with rasterio.open(tif) as src:
            prob = src.read(1).astype(np.float32)
        mask = (mask_of(s) if mask_of else s.eval_mask) & (s.label != 255)
        if not mask.sum():
            continue
        tot_p += int((np.nan_to_num(prob, nan=0.0)[mask] >= thr).sum())
        tot_m += int(mask.sum())
    return round(tot_p / tot_m, 6) if tot_m else None


def pooled_of(met: dict, thr_key: str) -> dict:
    return ((met.get("holdout") or {}).get(thr_key) or {}).get("pooled") or {}


def spm_overall(spm: dict) -> float | None:
    if not spm or not spm.get("bins"):
        return None
    tot_c = sum(b["n_components"] for b in spm["bins"].values())
    tot_d = sum((b["obj_det_recall"] or 0.0) * b["n_components"]
                for b in spm["bins"].values())
    return (tot_d / tot_c) if tot_c else None


def exact_sign_test(deltas: list[float]) -> dict | None:
    """Exact two-sided binomial sign test on non-zero paired deltas."""
    n_pos = sum(d > 0 for d in deltas)
    n_neg = sum(d < 0 for d in deltas)
    n = n_pos + n_neg
    if n == 0:
        return None
    k = max(n_pos, n_neg)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / (2 ** n)
    return {"n_nonzero": n, "n_pos": n_pos, "n_neg": n_neg,
            "p_exact_two_sided": round(min(1.0, 2 * tail), 4)}


# ---------------- run-one: training arms (T1/T2/T5B) ---------------------------
def run_one_train(run_id: str, arm: str, seed: int, max_epochs: int) -> None:
    import torch

    t0 = time.time()
    spec_doc = ARM_DOC[arm]
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    assert cvd.split(",")[0] not in FORBIDDEN_GPUS
    gate = confirmatory_ledger_gate()

    coh = fusion_cohort(seed)
    install_geometry_cache_for(arm)

    train_spec = {"arch": "C5",
                  "input_channels": spec_doc["in_ch_samples"],
                  "supervision": "A4_soft_pw"}

    if arm == "TM5B":
        register_stack_pairs(coh["unit_pairs"])
        register_stack_pairs(coh["val_fusion"])
        register_stack_pairs(coh["fus_items"])
        install_stack_loaders()
        install_stack_stats()
        seen_cells, train_items = set(), []
        for p in coh["unit_pairs"]:          # ONE stacked item per UNIT
            if p["cell_id"] in seen_cells:
                continue
            seen_cells.add(p["cell_id"])
            train_items.append({"cell_id": p["cell_id"],
                                "product_id": f"{STACK_PREFIX}{p['cell_id']}",
                                "source_key": P7.TARGET_SOURCE,
                                "region": p["region"]})
        val_items = [{"cell_id": i["cell_id"],
                      "product_id": f"{STACK_PREFIX}{i['cell_id']}",
                      "source_key": i["source_key"], "region": i["region"]}
                     for i in coh["val_fusion"]]
        seen, eval_items = set(), []
        for i in coh["fus_items"]:
            if i["cell_id"] in seen:
                continue
            seen.add(i["cell_id"])
            eval_items.append({"cell_id": i["cell_id"],
                               "product_id": f"{STACK_PREFIX}{i['cell_id']}",
                               "source_key": i["source_key"],
                               "region": i["region"]})
        eval_desc = (f"frozen 16-cell holdout, PER-CELL slot-stacked items "
                     f"(3 tertile slots x 6ch + 3 availability flags): "
                     f"{len(eval_items)} cells (cells without pairs: "
                     f"{coh['fus_skipped']}); union availability domain "
                     f"(>=1 valid seasonal observation)")
        P7.assert_eval_safety(eval_items,
                              set(json.load(open(
                                  B.HOLDOUT_FREEZE))["holdout_cells"]),
                              coh["stage_d"], coh["reserve"])
    else:
        install_arm_model(arm)
        train_items = coh["train_items"]
        val_items = coh["val_fusion"]
        eval_items = coh["fus_items"]
        eval_desc = (f"frozen 16-cell holdout same-tertile S2+S1 fusion "
                     f"pairs: {len(eval_items)} items on "
                     f"{len({i['cell_id'] for i in eval_items})} cells "
                     f"(cells without pairs: {coh['fus_skipped']})")

    d_ck = B.dataset_checksum_b(train_items)
    config = {
        "run_id": run_id, "stage": "phase8_temporal_modality",
        "arm": arm, "arm_description": spec_doc["label"],
        "arm_kind": spec_doc["kind"], "input_domain": spec_doc["domain"],
        "architecture": ARCH_LABEL,
        "input_channels_samples": spec_doc["in_ch_samples"],
        "input_channels_model": spec_doc["in_ch_model"],
        "supervision": "A4_soft_pw",
        "supervision_definition": P7.SUPERVISION_DOC["A4_soft_pw"],
        "p_dropout_missing_sar": P_DROPOUT if arm in ("TM1", "TM2") else None,
        "availability_flag_semantics":
            "T2/T5B: constant per-sample plane, 1 = SAR/seasonal-slot "
            "present, 0 = absent; absent data channels are band-mean zeros "
            "post-normalization (PBF zeroing convention)"
            if arm in ("TM2", "TM5B") else None,
        "stack_spec": ("3 tertile slots (EARLY/MID/LATE canonical order) x "
                       "6ch (S2 B2/B3/B4/B8 + S1 VV/VH) + 3 per-slot "
                       "availability flags = 21ch; per-cell analysis grid "
                       "(shared across a cell's products); eval_mask = union "
                       "of present pairs' eval masks"
                       if arm == "TM5B" else None),
        "k": K, "mode": "clu", "mode_meaning": B.MODE_CODEBOOK["clu"],
        "seed": seed,
        "task_convention": P7.TASK_CONVENTION,
        "target_source": P7.TARGET_SOURCE,
        "confirmatory_ledger_gate": gate,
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
                        "to units with same-tertile 2020 S1+S2 QA-passed "
                        "pairs — identical matched cohort as Phase VII V7 "
                        "arms for this seed",
            "n_units_selected": len(coh["units"]),
            "n_units_matched_s1s2": len(coh["matched"]),
            "n_units_excluded_no_s1_pair": coh["n_excluded"],
            "n_observation_pairs": len(coh["pairs"]),
            "tertile_pairs_per_unit_hist": _pairs_hist(coh["unit_pairs"])},
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"]
                                         for i in train_items}),
                         "item_kind": ("per-unit 3-slot seasonal stacks "
                                       "(21ch)" if arm == "TM5B" else
                                       "S2+S1 fusion pairs (6ch)")},
        "validation_cohort": (f"{len(val_items)} per-cell stacked val items "
                              f"(from {len(coh['val_fusion'])} fusion val "
                              f"pairs; dropped: {coh['val_dropped']})"
                              if arm == "TM5B" else
                              f"{len(val_items)} same-tertile fusion val "
                              f"pairs (dropped: {coh['val_dropped']})"),
        "eval_cohort": eval_desc,
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; NOT the stage_d_eval "
                     "confirmation cohort; Reserve sealed; PROPOSED_FROZEN "
                     "successor cohort untouched)",
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": "c2_bce_soft with pool-exact pw_rec (A4)",
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the arm's "
                                          "val items (NOT the eval cohort)",
                   "normalization": "train-pool-only band statistics "
                                    "(identical raw pool across T0/T1/T2; "
                                    "flag planes excluded from stats)",
                   "balanced_sampling": "pos/neg observation units"},
        "code_reuse": "P7.v7_deep_train (C5+A4 recipe; T1/T2 stochastic "
                      "deltas injected via thin wrapper modules around the "
                      "PC.build_model product), P5.p5_supervision_maps, "
                      "P4.load_fusion_any, PBF stats, B machinery — "
                      "imported, NOT forked; new here: orchestration + "
                      "wrappers + slot-stack builder",
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = load_train_samples(train_items)
    print(f"{run_id}: arm={arm} in_ch_samples={spec_doc['in_ch_samples']} "
          f"in_ch_model={spec_doc['in_ch_model']} "
          f"units={len(coh['units'])} matched={len(coh['matched'])} "
          f"excluded_no_s1={coh['n_excluded']} pairs={len(coh['pairs'])} "
          f"train_items={len(train_items)} usable={len(samples)} "
          f"skipped_empty={len(skipped)}", flush=True)
    print(f"eval_items={len(eval_items)} :: {eval_desc}", flush=True)
    assert samples and samples[0].x.shape[0] == spec_doc["in_ch_samples"]

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    try:
        metrics = P7.v7_deep_train(run_dir, train_spec, samples, train_items,
                                   seed, max_epochs, val_items, eval_items)
    finally:
        restore_arm_model()
        if arm == "TM5B":
            restore_stack_patches()
    metrics["n_items_skipped_empty"] = len(skipped)
    if torch.cuda.is_available():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_temporal_modality", "arm": arm,
           "arm_description": spec_doc["label"],
           "architecture": ARCH_LABEL,
           "input_channels_samples": spec_doc["in_ch_samples"],
           "input_channels_model": spec_doc["in_ch_model"],
           "input_domain": spec_doc["domain"],
           "supervision": "A4_soft_pw", "k": K, "mode": "clu", "seed": seed,
           "n_units_selected": len(coh["units"]),
           "n_units_matched": len(coh["matched"]),
           "n_units_excluded_no_s1_pair": coh["n_excluded"],
           "n_observation_pairs": len(coh["pairs"]),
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


def _pairs_hist(unit_pairs: list[dict]) -> dict:
    import collections
    cnt = collections.Counter(p["cell_id"] for p in unit_pairs)
    return {str(k): v for k, v in sorted(cnt.items())}


def install_geometry_cache_for(arm: str) -> None:
    """Point P7's per-domain geometry-cache paths at THIS phase's copies
    (products-sha keyed; phase7 caches are copied read-only sources — a cache
    MISS writes HERE, never into a prior-phase root). TM5B's STACK domain gets
    its own cache (new product-id space => guaranteed MISS => fresh build)."""
    src = P7.EXP / "holdout_patch_geometry_fusion.json"
    if src.exists() and not GEOM_FUSION_TM.exists():
        GEOM_FUSION_TM.write_bytes(src.read_bytes())
    P7.GEOM_FUSION = GEOM_FUSION_TM
    P7.GEOM_S2LEG = (GEOM_STACK_TM if arm == "TM5B"
                     else EXP / "TMP_TM_unused_s2leg.json")


# ---------------- run-one: T3 missing-modality inference -----------------------
def run_one_tm3(run_id: str, arm: str, seed: int) -> None:
    """Missing-modality INFERENCE ONLY (no retraining): rebuild the source
    run's model from ckpt.pt, evaluate the frozen holdout with SAR channels
    zeroed post-normalization (T2: additionally flag=0), at the SOURCE run's
    val-frozen threshold (no refitting)."""
    import torch

    t0 = time.time()
    spec_doc = ARM_DOC[arm]
    src_tmpl, src_root = SOURCE_RUN[spec_doc["source"]]
    src_id = src_tmpl.format(seed=seed)
    src_dir = src_root / src_id
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    gate = confirmatory_ledger_gate()

    if spec_doc["source"] == "T0":
        src_dir, src_met = verify_reused_t0(seed)
    else:
        mp = src_dir / "metrics.json"
        if not mp.exists():
            raise RuntimeError(f"T3 source run missing: {src_dir}")
        src_met = json.load(open(mp))
        if src_met.get("status") != "OK":
            raise RuntimeError(f"T3 source run not OK: {src_id}")
    thr = float(src_met["val_thr_frozen"])
    src_sha = src_met.get("git_sha")

    coh = fusion_cohort(seed)
    install_geometry_cache_for("TM3")
    train_samples, _skipped = load_train_samples(coh["train_items"])
    stats = B.compute_band_statistics(train_samples)   # deterministic rebuild

    device = B.DEVICE
    if arm == "TM3_T0":
        model = _ORIG_BUILD_MODEL("C5", 6, seed).to(device)
        sd = torch.load(src_dir / "ckpt.pt", map_location="cpu")["state_dict"]
        model.load_state_dict(sd)
        zero_sar_prep()
    elif arm == "TM3_T1":
        net = _ORIG_BUILD_MODEL("C5", 6, seed)
        model = _make_wrapper("TM1", net, P_DROPOUT).to(device)
        sd = torch.load(src_dir / "ckpt.pt", map_location="cpu")["state_dict"]
        model.load_state_dict(sd)
        model.eval()                    # wrapper eval = identity anyway
        zero_sar_prep()
    else:                              # TM3_T2: flag=0 + SAR zeroed in wrapper
        net = _ORIG_BUILD_MODEL("C5", 7, seed)
        model = _make_wrapper("TM2", net, P_DROPOUT).to(device)
        sd = torch.load(src_dir / "ckpt.pt", map_location="cpu")["state_dict"]
        model.load_state_dict(sd)
        model.eval_sar_present = False
        model.eval()

    hold_samples = hold_fusion_samples(coh["fus_items"])
    H = W = 0
    for it in coh["fus_items"]:
        g = B.grid_of_any(it["cell_id"], it["product_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32
    deep_predict = deep_predict_factory(model, stats, device, pad_hw)
    prob_cache, infer_sec = {}, {"v": 0.0}

    def predict_fn(s):
        t1 = time.time()
        if s.product_id not in prob_cache:
            prob_cache[s.product_id] = deep_predict(s)
        infer_sec["v"] += time.time() - t1
        return prob_cache[s.product_id]

    if device.startswith("cuda"):
        torch.cuda.reset_peak_memory_stats()
    hold = B.holdout_eval(predict_fn, hold_samples, thr, run_dir,
                          grid_fn=B.grid_of_any)
    by_pid = {s.product_id: s for s in hold_samples}
    geom = P7.patch_geometry_for(hold_samples, GEOM_FUSION_TM)
    spm = PC.small_patch_metrics(prob_cache, geom,
                                 {pid: thr for pid in prob_cache})
    spm["obj_det_recall_overall"] = spm_overall(spm)
    calib = P7.calibration_summary(prob_cache, by_pid)
    vram = None
    if device.startswith("cuda"):
        vram = round(torch.cuda.max_memory_allocated() / (1 << 30), 3)

    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_temporal_modality", "arm": arm,
           "arm_description": spec_doc["label"], "architecture": ARCH_LABEL,
           "input_channels_model": 7 if arm == "TM3_T2" else 6,
           "input_domain": "fusion-missingSAR",
           "source_run_id": src_id, "source_run_git_sha": src_sha,
           "source_val_thr_frozen": thr, "seed": seed, "k": K, "mode": "clu",
           "n_train_items": len(train_samples),
           "n_eval_items": len(coh["fus_items"]),
           "n_eval_cells": len({i["cell_id"] for i in coh["fus_items"]}),
           "eval_flag": "exploratory; missing-SAR inference only; source "
                        "frozen threshold reused (no refitting)",
           "confirmatory_ledger_gate": gate,
           "freeze_sha256": B.FREEZE_SHA256,
           "holdout": hold, "small_patch": spm, "calibration": calib,
           "thr05_ppf": ppf_from_preds(run_dir, 0.5, hold_samples),
           "infer_sec_holdout_total": round(infer_sec["v"], 2),
           "vram_peak_alloc_gb_run": vram,
           "gpu_phys": cvd.split(",")[0],
           "wall_sec": round(time.time() - t0, 1),
           "git_sha": B.git_sha(), "generated_utc": utcnow()}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    pf = pooled_of(out, "thr_frozen")
    print("DONE", run_id, "src:", src_id, "thr:", thr,
          "missingSAR_iou:", pf.get("iou"), "f1:", pf.get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- run-one dispatcher -------------------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    arm, seed = parse_run_id(run_id)
    if ARM_DOC[arm]["kind"] == "train":
        run_one_train(run_id, arm, seed, max_epochs)
    else:
        run_one_tm3(run_id, arm, seed)


# ---------------- T5A: seasonal late fusion (CPU-only) -------------------------
def run_one_t5a(seed: int) -> None:
    """T5A: mean of a holdout cell's 1-3 per-season pair probability rasters
    from the T0 (REUSED V7B) run's exported predictions, scored on the union
    availability domain (identical pixel domain to T5B) at the source-frozen
    threshold. CPU-only; no retraining; thresholds never refitted."""
    import rasterio

    run_id = f"{RUN_PREFIX}_TM5A_s{seed}"
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log"
                                for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)
    gate = confirmatory_ledger_gate()

    src_dir, src_met = verify_reused_t0(seed)
    thr = float(src_met["val_thr_frozen"])

    P7.install_fusion_loader()
    coh = fusion_cohort(seed)
    by_cell: dict[str, list] = {}
    for it in coh["fus_items"]:
        by_cell.setdefault(it["cell_id"], []).append(it)
    region = coh["fus_items"][0]["region"]

    rows_by_thr: dict[float, list[dict]] = {thr: [], 0.5: []}
    late_rows: dict[float, list[dict]] = {thr: [], 0.5: []}
    pp_tot = {"thr": [0, 0], "05": [0, 0]}
    for cid, items in sorted(by_cell.items()):
        probs, masks = [], []
        slot_probs: dict[str, np.ndarray] = {}
        for it in items:
            s = B.load_any_sample(it["cell_id"], it["product_id"],
                                  it["source_key"], it["region"])
            tif = src_dir / "predictions" / f"pred_{s.product_id}.tif"
            if not tif.exists():
                raise RuntimeError(f"missing T0 prediction raster: {tif}")
            with rasterio.open(tif) as src:
                prob = src.read(1).astype(np.float32)
            assert prob.shape == s.label.shape, (tif, prob.shape)
            probs.append(np.nan_to_num(prob, nan=0.0))
            masks.append(s.eval_mask)
            slot_probs[tertile_of_pid(it["s2_pid"])] = \
                np.nan_to_num(prob, nan=0.0)
        prob_mean = np.mean(probs, axis=0)          # available-slot mean
        mask = np.zeros(prob_mean.shape, dtype=bool)
        for m in masks:
            mask |= m
        mask = mask & (s.label != 255)
        if not (mask.sum() and ((s.label == 1) & mask).any()):
            continue
        # single-observation control: fixed LATE-precedence rule (LATE, else
        # MID, else EARLY — pre-declared), SAME union availability domain
        late_prob = slot_probs.get("LATE")
        if late_prob is None:
            late_prob = slot_probs.get("MID")
        if late_prob is None:
            late_prob = slot_probs.get("EARLY")
        for t, tag in ((thr, "thr"), (0.5, "05")):
            m = B.per_cell_metrics(prob_mean, s.label.astype(int), mask,
                                   float(t))
            rows_by_thr[t].append({"cell_id": cid,
                                   "product_id": f"{STACK_PREFIX}{cid}",
                                   **{k: m[k] for k in
                                      ("tp", "fp", "fn", "iou", "f1",
                                       "precision", "recall")}})
            ml = B.per_cell_metrics(late_prob, s.label.astype(int), mask,
                                    float(t))
            late_rows[t].append({**{k: ml[k] for k in
                                    ("tp", "fp", "fn", "iou", "f1",
                                     "precision", "recall")}})
            pp_tot[tag][0] += int((prob_mean[mask] >= t).sum())
            pp_tot[tag][1] += int(mask.sum())

    def pooled(rows):
        tp = sum(r["tp"] for r in rows)
        fp = sum(r["fp"] for r in rows)
        fn = sum(r["fn"] for r in rows)
        iou = tp / (tp + fp + fn) if (tp + fp + fn) else None
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else None
        pr = tp / (tp + fp) if (tp + fp) else None
        rc = tp / (tp + fn) if (tp + fn) else None
        return {"iou": iou, "f1": f1, "precision": pr, "recall": rc,
                "tp": tp, "fp": fp, "fn": fn}

    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_temporal_modality", "arm": "TM5A",
           "arm_description": ARM_DOC["TM5A"]["label"],
           "architecture": ARCH_LABEL + " (T0 ckpt, inference-level late "
                          "fusion)", "input_domain": "stack-latefusion",
           "source_run_id": f"V7B_k100_s{seed}",
           "source_val_thr_frozen": thr, "seed": seed, "k": K, "mode": "clu",
           "n_eval_items": len(rows_by_thr[thr]),
           "n_eval_cells": len({r["cell_id"] for r in rows_by_thr[thr]}),
           "eval_flag": "exploratory; seasonal late fusion of T0 exported "
                        "probabilities; union availability domain (identical "
                        "pixel domain to T5B); source frozen threshold "
                        "reused (no refitting)",
           "confirmatory_ledger_gate": gate,
           "freeze_sha256": B.FREEZE_SHA256,
           "holdout": {("thr_frozen" if t == thr else "thr05"):
                       {"threshold": float(t),
                        "n_cells": len({r["cell_id"] for r in rows}),
                        "n_products": len(rows), "pooled": pooled(rows),
                        "per_cell": rows}
                       for t, rows in rows_by_thr.items()},
           "holdout_single_late": {("thr_frozen" if t == thr else "thr05"):
                                   {"threshold": float(t),
                                    "n_products": len(rows),
                                    "pooled": pooled(rows),
                                    "per_cell": rows}
                                   for t, rows in late_rows.items()},
           "single_season_rule": "LATE, else MID, else EARLY (fixed "
                                 "pre-declared precedence); same union "
                                 "availability domain as the late fusion",
           "ppf_thr_frozen": round(pp_tot["thr"][0] / pp_tot["thr"][1], 6)
           if pp_tot["thr"][1] else None,
           "ppf_thr05": round(pp_tot["05"][0] / pp_tot["05"][1], 6)
           if pp_tot["05"][1] else None,
           "device": "cpu", "wall_sec": None,
           "git_sha": B.git_sha(), "generated_utc": utcnow()}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    pf = pooled_of(out, "thr_frozen")
    print("DONE", run_id, "src:", src_dir.name, "thr:", thr,
          "latefusion_iou:", pf.get("iou"), "f1:", pf.get("f1"),
          f"cells={out['n_eval_items']}", flush=True)


# ---------------- scheduler (GPU policy enforced) -------------------------------
def scheduler_alive() -> bool:
    if not SCHED_PIDFILE.exists():
        return False
    try:
        pid = int(SCHED_PIDFILE.read_text().strip())
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError, ValueError):
        return False


def stage_run(args) -> None:
    stop = {"flag": False}

    def _on_sig(signum, frame):
        stop["flag"] = True
        print(f"received signal {signum} — stopping after current children",
              flush=True)

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    if scheduler_alive():
        raise SystemExit(f"another TMP_TM scheduler is alive "
                         f"(pidfile {SCHED_PIDFILE})")
    SCHED_PIDFILE.write_text(str(os.getpid()))
    purged = purge_own_stale()
    if purged:
        print(f"purged own stale PROGRESS entries: {purged}", flush=True)

    specs = build_matrix()
    pending = []
    for s in specs:
        mp = EXP / s["run_id"] / "metrics.json"
        if mp.exists() and json.load(open(mp)).get("status") == "OK":
            continue
        pending.append(s)
    log = lambda *a: print(*a, flush=True)
    log(f"phase8-TM matrix: {len(specs)} runs | pending {len(pending)} | "
        f"shared PROGRESS: {running_map()}")
    running: list[dict] = []
    deadline = time.time() + args.wait_hours * 3600

    def reap() -> None:
        """Reap finished children, release their GPU claims, record status."""
        for rec in list(running):
            if rec["proc"].poll() is None:
                continue
            running.remove(rec)
            rec["log"].close()
            rid = rec["run_id"]
            release_gpu(rid)
            mp = EXP / rid / "metrics.json"
            done = mp.exists() and json.load(open(mp)).get("status") == "OK"
            save_run_status(rid,
                            status="completed" if done else "failed",
                            ended_utc=utcnow(),
                            wall_sec=round(time.time() - rec["t0"], 1),
                            exit_code=rec["proc"].returncode)
            log(f"{'completed' if done else 'FAILED'} {rid} "
                f"gpu={rec['gpu']} wall={round(time.time() - rec['t0'], 1)}s")

    def nap(sec: float) -> None:
        """Bounded wait that keeps reaping every poll_sec so finished children
        release their GPU claims promptly (the scheduler must never wait on
        its own unreaped children)."""
        end = time.time() + sec
        while time.time() < end and not stop["flag"]:
            reap()
            time.sleep(min(args.poll_sec, max(0.1, end - time.time())))

    try:
        while not stop["flag"] and (pending or running):
            reap()                                    # reap finished children
            if not pending:
                time.sleep(args.poll_sec)
                continue
            shared = running_map()                    # ALL agents' runs
            mine_gpus = {r["gpu"] for r in running}
            if len(shared) >= MAX_TOTAL_CONCURRENT:
                occ = ", ".join(f"{k}:{v}" for k, v in sorted(shared.items())) \
                    or "-"
                log(f"at cross-agent capacity ({len(shared)}/"
                    f"{MAX_TOTAL_CONCURRENT}: {occ}) — sleeping "
                    f"{args.wait_sec:.0f}s")
                nap(args.wait_sec if not running else args.poll_sec)
                continue
            gpus_free = []
            for g in ALLOWED_GPUS:
                if g in shared.values() or g in mine_gpus:
                    continue                          # ONE run per GPU
                try:
                    free = gpu_free_mib(g)
                except Exception as exc:
                    log(f"nvidia-smi failed for GPU {g}: {exc}")
                    continue
                if free >= GPU_MIN_FREE_MIB:
                    gpus_free.append((g, free))
            if not gpus_free:
                log(f"no usable GPU (allowed {ALLOWED_GPUS}, free>="
                    f"{GPU_MIN_FREE_MIB} MiB) — sleeping {args.wait_sec:.0f}s")
                nap(args.wait_sec if not running else args.poll_sec)
                continue
            gpu, free = gpus_free[0]
            try:                                      # re-check at launch
                if gpu_free_mib(gpu) < GPU_MIN_FREE_MIB:
                    log(f"GPU {gpu} fell below {GPU_MIN_FREE_MIB} MiB free "
                        f"at launch moment")
                    nap(args.wait_sec if not running else args.poll_sec)
                    continue
            except Exception:
                nap(args.wait_sec if not running else args.poll_sec)
                continue
            if not claim_gpu(pending[0]["run_id"], gpu):
                continue
            s = pending.pop(0)
            rid = s["run_id"]
            run_dir = EXP / rid
            if run_dir.exists():                      # stale incomplete dir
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
                            gpu_free_mib_at_launch=free)
            log(f"launched {rid} pid={proc.pid} gpu_phys={gpu} "
                f"(free={free} MiB, shared_running={len(running_map())})")
            time.sleep(args.poll_sec)
            if time.time() > deadline:
                log("overall deadline reached — stopping scheduler (pending "
                    "runs remain resumable)")
                break
        for rec in running:                           # final reap
            rec["proc"].wait()
            rec["log"].close()
            release_gpu(rec["run_id"])
        log("runner loop ended; pending:",
            [s["run_id"] for s in pending])
    finally:
        SCHED_PIDFILE.unlink(missing_ok=True)


def stage_status() -> None:
    print(json.dumps({"shared_running": running_map(),
                      "shared_count": len(running_map()),
                      "scheduler_alive": scheduler_alive()}, indent=1))
    doc = json.load(open(RUN_STATUS)) if RUN_STATUS.exists() else {}
    for rid, r in sorted((doc.get("runs") or {}).items()):
        print(rid, r.get("status"), r.get("gpu", ""))


# ---------------- collect: CSV --------------------------------------------------
def _row(run_id: str, arm: str, seed: int, met: dict, run_dir: Path,
         reused: str, domain: str) -> dict:
    pf, p5 = pooled_of(met, "thr_frozen"), pooled_of(met, "thr05")
    thr = float(met["val_thr_frozen"]) if "val_thr_frozen" in met \
        else float(met["source_val_thr_frozen"])
    samples_cache = _hold_samples_cached(domain, seed)
    if met.get("ppf_thr_frozen") is not None:      # T5A stores its own
        ppf, ppf05 = met["ppf_thr_frozen"], met.get("ppf_thr05")
    else:
        ppf = ppf_from_preds(run_dir, thr, samples_cache)
        ppf05 = ppf_from_preds(run_dir, 0.5, samples_cache)
    spm = met.get("small_patch") or {}
    cal = met.get("calibration") or {}
    sup = met.get("supervision_stats") or {}
    return {
        "run_id": run_id, "arm": arm, "seed": seed, "k": met.get("k"),
        "mode": met.get("mode", "clu"), "status": met.get("status"),
        "reused": reused,
        "arm_description": met.get("arm_description"),
        "architecture": met.get("architecture"),
        "input_domain": met.get("input_domain", domain),
        "input_channels_model": met.get("input_channels_model",
                                        met.get("input_channels")),
        "thr_frozen": thr,
        "thr_source": ("own val-frozen" if "val_thr_frozen" in met
                       else f"source {met.get('source_run_id')} val-frozen"),
        "holdout_iou": pf.get("iou"), "holdout_f1": pf.get("f1"),
        "holdout_precision": pf.get("precision"),
        "holdout_recall": pf.get("recall"),
        "holdout_iou_thr05": p5.get("iou"), "holdout_f1_thr05": p5.get("f1"),
        "pos_pred_frac_thr_frozen": ppf, "pos_pred_frac_thr05": ppf05,
        "n_eval_items": met.get("n_eval_items"),
        "n_eval_cells": met.get("n_eval_cells"),
        "obj_det_recall_overall": spm.get("obj_det_recall_overall")
        or spm_overall(spm),
        "boundary_f1_1px": spm.get("boundary_f1_1px_mean"),
        "calibration_brier": cal.get("brier"),
        "calibration_ece_10bin": cal.get("ece_10bin"),
        "pw_rec": sup.get("pw_rec"),
        "best_val_poscell_iou": met.get("best_val_poscell_iou"),
        "epochs_run": met.get("epochs_run"),
        "vram_peak_alloc_gb": met.get("vram_peak_alloc_gb_run"),
        "wall_sec": met.get("wall_sec"), "gpu_phys": met.get("gpu_phys"),
        "source_run_id": met.get("source_run_id"),
        "freeze_sha256": (met.get("freeze_sha256") or "")[:16],
        "git_sha": met.get("git_sha"),
        "run_dir": str(run_dir.relative_to(REPO)),
    }


_hold_cache: dict[tuple, list] = {}


def _hold_samples_cached(domain: str, seed: int) -> list:
    key = (domain, seed)
    if key not in _hold_cache:
        if domain == "stack":
            P7.install_fusion_loader()
            fus, _sk = P4.holdout_fusion_items()
            register_stack_pairs(fus)
            install_stack_loaders()
            seen, out = set(), []
            for i in fus:
                if i["cell_id"] in seen:
                    continue
                seen.add(i["cell_id"])
                out.append(B.load_any_sample(i["cell_id"],
                                             f"{STACK_PREFIX}{i['cell_id']}",
                                             i["source_key"], i["region"]))
            _hold_cache[key] = out
        else:
            P7.install_fusion_loader()
            fus, _sk = P4.holdout_fusion_items()
            _hold_cache[key] = hold_fusion_samples(fus)
    return _hold_cache[key]


def stage_collect() -> None:
    rows = []
    for seed in SEEDS:                                # T0 REUSED rows
        try:
            d, met = verify_reused_t0(seed)
        except RuntimeError as exc:
            rows.append({"run_id": f"V7B_k100_s{seed}", "arm": "T0",
                         "seed": seed, "status": "REUSED_UNVERIFIED",
                         "reused": "REUSED", "error": str(exc)})
            continue
        rows.append(_row(f"V7B_k100_s{seed}", "T0", seed, met, d,
                         "REUSED (Phase VII V7B; NOT retrained)", "fusion"))
    for spec in build_matrix():                       # TMP_TM* rows
        rid, d = spec["run_id"], EXP / spec["run_id"]
        mp = d / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": rid, "arm": spec["arm"],
                         "seed": spec["seed"], "status": "NOT_RUN",
                         "reused": "no", "run_dir":
                             str(d.relative_to(REPO))})
            continue
        met = json.load(open(mp))
        if met.get("status") != "OK":
            rows.append({"run_id": rid, "arm": spec["arm"],
                         "seed": spec["seed"], "status": met.get("status"),
                         "reused": "no", "run_dir":
                             str(d.relative_to(REPO))})
            continue
        domain = ARM_DOC[spec["arm"]]["domain"]
        rows.append(_row(rid, spec["arm"], spec["seed"], met, d,
                         "no (T0 rows are REUSED; this run trained/held "
                         "this phase)" if spec["arm"] != "TM3_T0"
                         else "inference on REUSED T0 ckpt", domain))
    for seed in SEEDS:                                # T5A rows
        rid = f"{RUN_PREFIX}_TM5A_s{seed}"
        mp = EXP / rid / "metrics.json"
        if not mp.exists():
            rows.append({"run_id": rid, "arm": "TM5A", "seed": seed,
                         "status": "NOT_RUN", "reused": "inference on "
                         "REUSED T0 predictions",
                         "run_dir": str((EXP / rid).relative_to(REPO))})
            continue
        met = json.load(open(mp))
        rows.append(_row(rid, "TM5A", seed, met, EXP / rid,
                         "inference on REUSED T0 predictions (CPU-only)",
                         "stack"))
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


# ---------------- analyze: paired seed-level stats ------------------------------
COMPARISONS = [
    ("T1 vs T0 [stochastic SAR modality dropout p=0.3 in training; "
     "full-6ch inference]", "T0", "TM1"),
    ("T2full vs T0 [availability-flag 7ch training; with-SAR inference]",
     "T0", "TM2"),
    ("T3@T0 vs T0 [missing-SAR inference on the full-input baseline — "
     "test-time robustness]", "T0", "TM3_T0"),
    ("T3@T1 vs T3@T0 [does modality-dropout training improve missing-SAR "
     "inference?]", "TM3_T1", "TM3_T0"),
    ("T3@T2 vs T3@T0 [does availability-flag training improve missing-SAR "
     "inference?]", "TM3_T2", "TM3_T0"),
    ("T2full vs T3@T2 [with vs without SAR, flag-trained model]",
     "TM2", "TM3_T2"),
    ("T5B vs T5A [trained slot-stack vs inference late fusion — cell-level "
     "union-domain endpoint]", "TM5B", "TM5A"),
    ("T5A vs T5A_LATE [seasonal late fusion vs fixed single-season "
     "(LATE-precedence) rule — same union-domain endpoint]", "TM5A",
     "T5A_LATE"),
]


def _arm_iou(arm: str, seed: int, thr_key: str = "thr_frozen"
             ) -> float | None:
    if arm == "T0":
        _, met = verify_reused_t0(seed)
    elif arm == "T5A_LATE":
        mp = EXP / f"{RUN_PREFIX}_TM5A_s{seed}" / "metrics.json"
        if not mp.exists():
            return None
        met = json.load(open(mp))
        if met.get("status") != "OK":
            return None
        hold = met.get("holdout_single_late") or {}
        if thr_key == "thr05":
            p5 = hold.get("thr05") or {}
            if p5:
                return (p5.get("pooled") or {}).get("iou")
        return ((hold.get("thr_frozen") or {}).get("pooled") or {}).get("iou")
    else:
        mp = EXP / f"{RUN_PREFIX}_{arm}_s{seed}" / "metrics.json"
        if not mp.exists():
            return None
        met = json.load(open(mp))
        if met.get("status") != "OK":
            return None
    if thr_key == "thr05":
        p5 = pooled_of(met, "thr05")
        if p5:
            return p5.get("iou")
    return pooled_of(met, "thr_frozen").get("iou")


def stage_analyze() -> None:
    stats = {"generated_utc": utcnow(),
             "endpoint": "pooled holdout IoU @frozen threshold (primary; "
                         "per-seed paired; T5A/T5B on the cell-level union "
                         "availability domain)",
             "sign_test": "exact two-sided binomial sign test on non-zero "
                          "paired deltas",
             "wilcoxon_note": "exact two-sided Wilcoxon signed-rank "
                              "(PBF.paired_block); attainable minimum p: "
                              "0.0625 at n=5",
             "per_arm": {}, "paired_comparisons": []}
    for arm in ("T0",) + ALL_ARMS + ("T5A_LATE",):
        per = {}
        ious = []
        for s in SEEDS:
            v = _arm_iou(arm, s)
            if v is not None:
                ious.append(v)
            per[str(s)] = round(v, 6) if v is not None else None
        stats["per_arm"][arm] = {
            "per_seed_iou_thr_frozen": per, "n_seeds": len(ious),
            "mean_iou": round(float(np.mean(ious)), 6) if ious else None,
            "sd_iou": round(float(np.std(ious, ddof=1)), 6)
            if len(ious) > 1 else None}
    for thr_key in ("thr_frozen", "thr05"):
        for name, a, b_ in COMPARISONS:
            va = [_arm_iou(a, s, thr_key) for s in SEEDS]
            vb = [_arm_iou(b_, s, thr_key) for s in SEEDS]
            seeds = [s for s, x, y in zip(SEEDS, va, vb)
                     if x is not None and y is not None]
            va = [x for x in va if x is not None]
            vb = [y for y in vb if y is not None]
            if len(seeds) < 2:
                stats["paired_comparisons"].append(
                    {"comparison": name, "thr": thr_key,
                     "status": "INCOMPLETE", "n_seeds": len(seeds),
                     "a": a, "b": b_})
                continue
            blk = PBF.paired_block(f"{name} @{thr_key}", va, vb, seeds)
            blk.update({"thr": thr_key, "n_seeds": len(seeds),
                        "seeds": seeds, "a": a, "b": b_,
                        "a_mean": round(float(np.mean(va)), 6),
                        "b_mean": round(float(np.mean(vb)), 6),
                        "sign_test": exact_sign_test(
                            [x - y for x, y in zip(va, vb)])})
            stats["paired_comparisons"].append(blk)
    json.dump(stats, open(STATS_JSON, "w"), indent=1)
    print("wrote", STATS_JSON)
    for blk in stats["paired_comparisons"]:
        if "per_seed_delta" in blk and blk["thr"] == "thr_frozen":
            st = blk["sign_test"] or {}
            print(f"{blk['comparison']}: {blk['a_mean']:.4f} vs "
                  f"{blk['b_mean']:.4f} (delta {blk['mean_delta']:+.4f}, "
                  f"signs {st.get('n_pos')}/{st.get('n_neg')}, "
                  f"sign p={st.get('p_exact_two_sided')}, wilcoxon p="
                  f"{(blk['wilcoxon'] or {}).get('p_exact_two_sided')}, "
                  f"n={blk['n_seeds']})")


# ---------------- report ---------------------------------------------------------
def stage_report() -> None:
    stats = json.load(open(STATS_JSON)) if STATS_JSON.exists() else {}
    rows = list(csv.DictReader(open(RESULTS_CSV))) if RESULTS_CSV.exists() \
        else []
    led = confirmatory_ledger_gate()

    def blk(substr: str, thr="thr_frozen"):
        for b_ in stats.get("paired_comparisons", []):
            if substr in b_["comparison"] and b_.get("thr") == thr \
                    and "per_seed_delta" in b_:
                return b_
        return None

    def _mean(arm, key):
        vs = [float(r[key]) for r in rows if r.get("arm") == arm
              and r.get("status") == "OK" and r.get(key) not in ("", None)]
        return round(float(np.mean(vs)), 6) if vs else None

    L: list[str] = []
    add = L.append
    add("# V7 Temporal & Missing-Modality Controlled Prototypes "
        "(Phase VIII P2)")
    add("")
    add(f"Generated: {utcnow()}  |  Runner: "
        f"scripts/benchmarks/spartinashift/run_phase8_temporal_modality.py  "
        f"|  Results: V7_TEMPORAL_MODALITY_RESULTS.csv  |  Run root: "
        f"work/experiments_phase3/phase8_runs/ (run ids TMP_TM*)")
    add("")
    add(f"Confirmatory ledger gate: status={led['status']}, "
        f"n_protected_units={led['n_protected_units']} "
        f"(26 stage_d_eval units NEVER read; sealed Reserve NEVER read; "
        f"PROPOSED_FROZEN successor cohort untouched).")
    add("")
    add("## 1. Question and design")
    add("")
    add("Phase VIII directive (P2): where valid supervision exists, implement "
        "small controlled prototypes for **stochastic modality dropout; "
        "explicit modality availability masks; missing-modality inference; "
        "irregular observation intervals; multi-observation seasonal "
        "representation** — then decide, with evidence, whether any component "
        "is justified for permanent V7 inclusion. ALL arms run over the SAME "
        "matched k=100 clu cohorts (identical per-seed selections as Phase "
        "VII), the SAME C5 LightHybridNet + A4 pool-exact pw-recalibrated "
        "soft supervision, the SAME schedules (AdamW lr=1e-3 wd=1e-4, max 40 "
        "epochs, patience 8, val sweep 0.30-0.70, batch-of-2 balanced "
        "sampling) and the SAME frozen 16-cell exploratory holdout with the "
        "P2-val frozen-threshold protocol, so contrasts are attributable to "
        "the arm delta alone. Seeds {42, 17, 2026, 7, 123} — identical to "
        "V7-B for exact seed pairing.")
    add("")
    add("| arm | intervention | trains? | eval domain | seeds |")
    add("|---|---|---|---|---|")
    add("| T0 (REUSED V7B) | none — baseline control | no (REUSED, verified) "
        "| 36 fusion pairs / 16 cells | 5 |")
    add(f"| T1 | stochastic SAR modality dropout p={P_DROPOUT} in training "
        "(per-sample Bernoulli zeroing post-norm); full-6ch inference "
        "| yes | 36 fusion pairs | 5 |")
    add(f"| T2 | explicit availability mask: 7ch C5 (6ch + SAR-presence flag "
        f"plane); missing-SAR p={P_DROPOUT} in training | yes | with-SAR "
        "(in-run) + without-SAR (TM3_T2) | 5 |")
    add("| T3@T0/T1/T2 | missing-modality INFERENCE ONLY (SAR zeroed "
        "post-norm; T2 also flag=0); source ckpt + source-frozen threshold, "
        "no retraining | no | 36 fusion pairs | 5 each |")
    add("| T4 | irregular observation intervals | — | — | DATA_BOUND (see §6) "
        "|")
    add("| T5A | multi-observation seasonal representation, inference-level: "
        "mean of a cell's 1-3 seasonal pair probability rasters (T0 ckpt) "
        "| no (CPU-only) | per-cell union availability domain | 5 |")
    add("| T5B | multi-observation seasonal representation, trained: per-unit "
        "3-slot x 6ch stack + 3 slot-availability flags = 21ch C5 + A4 "
        "| yes | per-cell union availability domain | 5 |")
    add("")
    add("T1/T2 inject their stochastic delta via a thin wrapper module around "
        "the C5 net built by PC.build_model (per-forward Bernoulli draw, "
        "fresh per sample per epoch; eval mode untouched) — P7.v7_deep_train "
        "is reused unchanged, so optimizer/schedule/loss are bit-identical to "
        "T0. T3 never retrains: it reloads the source checkpoint and re-runs "
        "the holdout eval with SAR zeroed post-normalization (0 = band mean, "
        "the established PBF s1zeroed convention), reusing the SOURCE run's "
        "val-frozen threshold (no refitting). T5A never retrains: it reads "
        "the T0 run's exported per-pair probability rasters, averages them "
        "per cell over available seasonal slots, and scores on the union "
        "availability domain — the SAME pixel domain T5B is scored on, so "
        "T5B-vs-T5A isolates trained-early-fusion vs inference-late-fusion.")
    add("")
    add("## 2. Results (pooled holdout IoU/F1/P/R @frozen threshold)")
    add("")
    if not stats:
        add("ANALYZE NOT YET RUN.")
    else:
        add("| arm | n | mean IoU | sd | per-seed IoU @thr_frozen |")
        add("|---|---|---|---|---|")
        for arm in ("T0", "TM1", "TM2", "TM3_T0", "TM3_T1", "TM3_T2",
                    "TM5A", "T5A_LATE", "TM5B"):
            st = stats["per_arm"].get(arm) or {}
            if not st.get("n_seeds"):
                add(f"| {arm} | 0 | NOT_RUN | | |")
                continue
            per = ", ".join(f"s{k}={v:.4f}" for k, v in
                            st["per_seed_iou_thr_frozen"].items()
                            if v is not None)
            add(f"| {arm} | {st['n_seeds']} | {st['mean_iou']:.4f} | "
                f"{(st.get('sd_iou') or 0):.4f} | {per} |")
        add("")
        add("Endpoint note: T0/T1/T2/T3* are pooled over the 36 per-pair "
            "holdout items; T5A/T5A_LATE/T5B are pooled over the 16 per-cell "
            "stacked items on the union availability domain — the two "
            "endpoint families are reported separately and never mixed into "
            "one sign test. T5A_LATE is the fixed single-season control "
            "(LATE, else MID, else EARLY) scored on the SAME union domain as "
            "T5A, isolating the marginal value of seasonal aggregation.")
        add("")
        add("### 2.1 Full-metric means (from V7_TEMPORAL_MODALITY_RESULTS.csv)")
        add("")
        add("| arm | IoU | F1 | precision | recall | PPF @thr | PPF @0.5 | "
            "Brier | ECE10 |")
        add("|---|---|---|---|---|---|---|---|---|")
        for arm in ("T0", "TM1", "TM2", "TM3_T0", "TM3_T1", "TM3_T2",
                    "TM5A", "TM5B"):
            if not (stats["per_arm"].get(arm) or {}).get("n_seeds"):
                continue
            vals = [_mean(arm, k) for k in
                    ("holdout_iou", "holdout_f1", "holdout_precision",
                     "holdout_recall", "pos_pred_frac_thr_frozen",
                     "pos_pred_frac_thr05", "calibration_brier",
                     "calibration_ece_10bin")]
            fmt = lambda v: f"{v:.4f}" if v is not None else "n/a"
            add(f"| {arm} | " + " | ".join(fmt(v) for v in vals) + " |")
        add("")
        add("### 2.2 Paired seed-level deltas vs T0 (sign test + exact "
            "two-sided Wilcoxon, IoU @thr_frozen)")
        add("")
        add("Attainable minimum exact p at n=5: **0.0625** (sign test and "
            "Wilcoxon alike).")
        add("")
        add("| contrast | mean A | mean B | mean delta | improved/worse | "
            "sign p | wilcoxon p | n |")
        add("|---|---|---|---|---|---|---|---|")
        for b_ in stats.get("paired_comparisons", []):
            if b_.get("thr") != "thr_frozen":
                continue
            if "per_seed_delta" not in b_:
                add(f"| {b_['comparison']} | | | | | | | INCOMPLETE |")
                continue
            st = b_["sign_test"] or {}
            add(f"| {b_['comparison']} | {b_['a_mean']:.4f} | "
                f"{b_['b_mean']:.4f} | {b_['mean_delta']:+.4f} | "
                f"{b_['n_pairs_improved']}/{b_['n_pairs_worse']} | "
                f"{st.get('p_exact_two_sided')} | "
                f"{(b_['wilcoxon'] or {}).get('p_exact_two_sided')} | "
                f"{b_['n_seeds']} |")
        add("")
    add("## 3. Interpretation guide (pre-registered decision rule)")
    add("")
    add("A component is **justified** for permanent V7 inclusion only if it "
        "(a) improves its primary paired endpoint vs T0 in most seeds with "
        "exact p at/near the n=5 attainable floor AND (b) has a mechanism "
        "that matters for the deployment question (missing inputs at test "
        "time / multi-season observations), not merely a noisy exploratory "
        "win. Otherwise **not-yet-justified** (kept as a documented "
        "prototype, not added to V7).")
    add("")
    if stats:
        b1, b2, b3 = blk("T1 vs T0"), blk("T2full vs T0"), blk("T3@T0 vs T0")
        b4, b5, b6 = blk("T3@T1 vs T3@T0"), blk("T3@T2 vs T3@T0"), \
            blk("T2full vs T3@T2")
        b7 = blk("T5B vs T5A")
        for b_, tag in ((b1, "T1 modality dropout"), (b2, "T2 availability "
                                                    "flag"),
                        (b3, "T3 missing-SAR on baseline"),
                        (b4, "dropout training -> missing-SAR robustness"),
                        (b5, "flag training -> missing-SAR robustness"),
                        (b6, "T2 with vs without SAR"),
                        (b7, "T5B trained stacking vs T5A late fusion")):
            if not b_:
                add(f"- **{tag}**: INCOMPLETE.")
                continue
            st = b_["sign_test"] or {}
            add(f"- **{tag}**: {b_['mean_delta']:+.4f} IoU "
                f"({b_['n_pairs_improved']}/{b_['n_pairs_worse']} seeds; "
                f"sign p={st.get('p_exact_two_sided')}, wilcoxon p="
                f"{(b_['wilcoxon'] or {}).get('p_exact_two_sided')}).")
    add("")
    add("## 4. T5 endpoint detail (cell-level union availability domain)")
    add("")
    add("The holdout has 36 same-tertile fusion pairs over 16 cells; the "
        "per-cell pair-count histogram is {1 pair: 3 cells, 2 pairs: 6 "
        "cells, 3 pairs: 7 cells} — 13/16 cells carry 2-3 seasonal "
        "composites. T5A/T5A_LATE/T5B score ONE prediction per cell on the "
        "union of its pairs' eval masks (pixel evaluable iff the cell label "
        "domain is on AND >=1 seasonal observation is valid) — a strictly "
        "harder, cell-level endpoint that matches how a seasonal product "
        "would be consumed. T0's own per-pair pooled numbers are NOT "
        "directly comparable to this endpoint and are never mixed into it.")
    add("")
    add("## 5. Honest limitations")
    add("")
    add("- DATA_BOUND — T4 (irregular observation intervals): the training "
        "queue's products carry ONLY {product_id, sensor, year, tertile, "
        "qa_gate_pass, n_bytes}; 0/414 pilot-index entries carry any "
        "date/doy/month field; every training item is a SINGLE same-tertile "
        "2020 S2+S1 composite. There is no observation sequence with "
        "intervals to jitter, and inventing synthetic timestamps would "
        "violate the no-fabrication rule. True irregular-interval training "
        "requires a multi-date data layer that does not exist in this "
        "benchmark. The closest implementable analog — dropped seasonal-"
        "observation availability — is exercised by T5B's slot-availability "
        "flags (in the dev queue 41/227 units carry 1 pair and 37/227 carry "
        "2, so stacked cohorts contain many <3-slot units).")
    add("- DATA_BOUND (partial) — T5 is an inference-level + slot-stack "
        "prototype: the data layer HAS multiple seasonal composites per unit "
        "(135/227 dev units carry 3 pairs, 37 carry 2), so T5B could be "
        "built honestly; but a true temporal encoder (observation-order / "
        "interval-aware) remains future work because acquisition dates do "
        "not exist in this layer (see T4). T5B's slots are unordered "
        "seasonal composites identified only by availability flags.")
    add("- n=5 seeds per arm: the smallest attainable exact two-sided p is "
        "0.0625; NOT_DISTINGUISHABLE verdicts are expected and reported as "
        "such. All endpoints are the exploratory 16-cell holdout with SILVER "
        "CMSA_2020 labels; thresholds frozen on the 3 P2 val fusion pairs "
        "(one val cell).")
    add("- T5A/T5B change the eval unit (pair -> cell-stack); their numbers "
        "are comparable to each other (identical union pixel domain, same "
        "seeds) but NOT to the per-pair endpoint of T0/T1/T2/T3.")
    add("- T1/T2's stochastic draws are CPU-RNG-seeded (torch.manual_seed at "
        "train start) but run-to-run numeric trajectories still vary with "
        "GPU nondeterminism (inherited from every prior phase); all "
        "comparisons are seed-paired within identical recipes.")
    add("- GPU_BOUND: runs were scheduled under the shared cross-agent GPU "
        "policy (allowed GPUs 1/2/3 only, GPU 0 prohibited, memory.free >= "
        "4096 MiB, one run per GPU, <= 3 concurrent across ALL agents); any "
        "run not completed within the scheduler's bounded wait remains "
        "NOT_RUN in the CSV and is resumable.")
    add("- stage_d_eval (26 units; CONSUMED_CONFIRMATORY) and the sealed "
        "Reserve cells are never read (asserted disjoint); the PROPOSED_"
        "FROZEN successor cohort is not touched.")
    add("")
    add("## 6. Reuse map (imported, NOT forked)")
    add("")
    add("| component | source |")
    add("|---|---|")
    add("| C5+A4 training recipe (v7_deep_train), fusion loader install, "
        "patch geometry, calibration, safety asserts | run_phase7_v7_"
        "prototype |")
    add("| matched-pair cohort (pair_rows), exact Wilcoxon + paired blocks | "
        "run_phase6_prototype_b_fusion |")
    add("| C5 model (build_model), small-patch/boundary machinery | "
        "run_phase6_prototype_c |")
    add("| fusion data layer (load_fusion_any, holdout_fusion_items, "
        "to_fusion_val_items) | run_phase5_p4_spartinashift_v2 |")
    add("| A4 soft supervision (via P7.v7_deep_train) | "
        "run_phase5_p5_multisource |")
    add("| selection/queue/loaders/_prep_single/holdout_eval/checksums/"
        "per_cell_metrics | run_phase5_b_scaling + evaluate/dataset |")
    add("")
    add("New in this phase: orchestration only — arm matrix, T1/T2 wrapper "
        "modules (per-forward Bernoulli modality dropout / availability-flag "
        "conditioning), per-cell 3-slot seasonal stack builder with "
        "availability flags, missing-modality inference evaluator (source "
        "ckpt + source-frozen thr), seasonal late-fusion evaluator, "
        "confirmatory-ledger gate, shared cross-agent GPU coordination, "
        "CSV/MD writers, paired sign+Wilcoxon stats.")
    add("")
    add("## 7. Verdict")
    add("")
    add(_verdict(stats, rows))
    add("")
    REPORT_MD.write_text("\n".join(L))
    print("wrote", REPORT_MD)


def _verdict(stats: dict, rows: list) -> str:
    if not stats:
        return "ANALYZE NOT YET RUN."
    def blk(substr):
        for b_ in stats.get("paired_comparisons", []):
            if substr in b_["comparison"] and b_.get("thr") == "thr_frozen" \
                    and "per_seed_delta" in b_:
                return b_
        return None
    b1, b2, b3 = blk("T1 vs T0"), blk("T2full vs T0"), blk("T3@T0 vs T0")
    b4, b5, b6 = (blk("T3@T1 vs T3@T0"), blk("T3@T2 vs T3@T0"),
                  blk("T2full vs T3@T2"))
    b7, b8 = blk("T5B vs T5A"), blk("T5A vs T5A_LATE")

    def sig(b_):
        st = b_["sign_test"] or {}
        return (f"{b_['mean_delta']:+.4f} IoU, {b_['n_pairs_improved']}/"
                f"{b_['n_pairs_worse']} seeds, sign p="
                f"{st.get('p_exact_two_sided')}")

    L = []
    L.append("Per the pre-registered decision rule (§3), component-by-"
             "component conclusion for PERMANENT V7 inclusion (evidence "
             "refers to primary pooled-IoU endpoints, n=5 seed-paired):")
    L.append("")
    L.append("| component | evidence | verdict |")
    L.append("|---|---|---|")
    if b1:
        L.append(f"| T1 stochastic modality dropout | full-input inference "
                 f"WORSE than T0 ({sig(b1)}); missing-SAR robustness gain "
                 f"tiny ({sig(b4) if b4 else 'n/a'}, still ~10x below the "
                 f"T0 baseline) | **not-yet-justified** |")
    if b2:
        L.append(f"| T2 explicit availability mask (7ch flag) | with-SAR "
                 f"inference WORSE than T0 ({sig(b2)}); missing-SAR "
                 f"robustness gain small ({sig(b5) if b5 else 'n/a'}) and "
                 f"without-SAR stays far below with-SAR "
                 f"({sig(b6) if b6 else 'n/a'}) | **not-yet-justified** |")
    L.append(f"| T3 missing-modality inference | NOT a component to add — a "
             f"documented RISK finding: the full-input T0 baseline collapses "
             f"without SAR at test time ({sig(b3) if b3 else 'n/a'}; "
             f"0.1830 -> 0.0017 IoU); neither prototype mitigation recovers "
             f"more than ~0.03 IoU | **risk recorded; no component added** |")
    L.append("| T4 irregular observation intervals | not implementable in "
             "this data layer (no acquisition dates; single-composite "
             "train items — §5 DATA_BOUND) | **DATA_BOUND** |")
    if b7:
        L.append(f"| T5 multi-observation seasonal representation | trained "
                 f"slot-stack severely underperforms inference-level late "
                 f"fusion ({sig(b7)}); late fusion does NOT beat the fixed "
                 f"single-season rule ({sig(b8) if b8 else 'n/a'}) | "
                 f"**not-yet-justified** (T5A kept as an inference-level "
                 f"option; trained temporal encoder is future work) |")
    L.append("")
    L.append("BOTTOM LINE: no P2 component is justified for permanent V7 "
             "inclusion on the current evidence. The load-bearing result is "
             "the T3 risk finding: V7-B is catastrophically fragile to "
             "missing SAR at test time, and neither lightweight mitigation "
             "(modality dropout, availability flag) comes close to "
             "recovering full-input performance — SAR availability must be "
             "treated as a hard deployment dependency (or addressed with a "
             "stronger cross-modal fallback in a future phase). All "
             "prototype run dirs, metrics, CSV and this report are retained "
             "for the Phase VIII review.")
    return "\n".join(L)


# ---------------- main -----------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["plan", "run", "run-one", "t5a",
                                        "status", "collect", "analyze",
                                        "report"], default="plan")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--wait-hours", type=float, default=8.0)
    ap.add_argument("--wait-sec", type=float, default=720.0,
                    help="sleep when at GPU capacity (mandate: 600-900)")
    ap.add_argument("--poll-sec", type=float, default=15.0)
    a = ap.parse_args()
    if a.wait_sec < 600 or a.wait_sec > 900:
        a.wait_sec = min(900.0, max(600.0, a.wait_sec))
    if a.stage == "plan":
        confirmatory_ledger_gate()
        for s in build_matrix():
            print(s["run_id"], ARM_DOC[s["arm"]]["label"][:72])
        print(f"{RUN_PREFIX}_TM5A_s<seed> " +
              ARM_DOC["TM5A"]["label"][:72] + " (CPU-only, --stage t5a)")
    elif a.stage == "run":
        stage_run(a)
    elif a.stage == "run-one":
        run_one(a.run_id, a.max_epochs)
    elif a.stage == "t5a":
        for s in SEEDS:
            run_one_t5a(s)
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
