#!/usr/bin/env python3
"""Phase VI confirmatory evaluation of the 26-unit stage_d_eval cohort.

Implements EXACTLY the protocol frozen in
benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_PREREGISTRATION.md.

HARD GATE: the evaluation (label reading + model inference on the 26
confirmation units) executes ONLY when SPARTINA_CONFIRMATORY_APPROVED=1 is
set (one-time Owner approval). --dry-run verifies manifests, checksums and
preprocessing ONLY and must never open a 26-unit label raster (enforced by
a process-wide rasterio.open audit hook that hard-fails on any such open
outside the gated path).

Modes:
  --apply-selection  Apply the frozen selection rule to EXPLORATORY evidence
                     (16-cell holdout + P2 val metrics) and print the pick.
  --dry-run          Verify manifests/checksums/grids/preprocessing; no
                     confirmation-label reading; no inference.
  (gate set)         One-shot confirmatory evaluation; refuses to re-run.

CPU-only by design (CUDA_VISIBLE_DEVICES may be set externally; no GPU is
required and none is requested).

PHASE IX FUTURE-INTEGRATION NOTE (comments only; A3 executable semantics are
preserved).  This script is the historical consumed-cohort runner.  Do NOT
execute it against stage_d_eval again, including with --execute.  For a FUTURE
NEW, Owner-approved cohort, copy/adapt this runner under a new protocol version
and use ``src/spartina/evaluation/confirmation_guard.py`` at these points:

1. main() before selection/preprocessing: assert the cohort is unconsumed,
   build the execution bundle (checkpoint, cohort/preregistration, runner,
   dataset/loader/metrics/bootstrap/model code, thresholds, environment), and
   AttemptGuard.start() in PREFLIGHT.  Capture raw stdout/stderr externally.
2. verify_manifests() below verifies only product-manifest grids and their
   within-cell uniqueness.  It is NOT whole-cohort label/prediction equality.
   Before complete_preflight(), inspect every expected item's reference,
   label-header and prediction/output grid with audit_grid_contract() using
   the complete expected-item set; declare any permitted resampling explicitly.
   Header inspection is metadata-only and must not read label pixels.
3. After ALL F1-F5/preflight checks pass and the immutable bundle verifies,
   call lock_label_access(OwnerApproval(...)) before the first confirmation
   label-pixel read.  Then inference_started(); run_gated_evaluation() is the
   future integration point for model/inference work.  F6 cohort sufficiency
   is determined after item evaluation and recorded with the verdict.  The
   OwnerApproval must carry both the frozen protocol version and exact
   bundle_sha256; complete_preflight() requires expected_item_ids and PASS
   evidence for every bundle-required F1-F5 check.
4. aggregation_started() must precede pooled aggregation near the bottom of
   run_gated_evaluation().  Immediately after per-item rows and both pooled
   dictionaries exist, call write_first_aggregation_checkpoint() BEFORE
   cluster_bootstrap(); this preserves evidence if bootstrap later crashes.
5. Replace direct RESULTS_DIR json/csv/audit writes in the future adapter with
   one persist_results(files=..., output_dir=...) call.  It stages/fsyncs and
   exclusively links results, then writes the durable PERSISTED marker.

The historical results-path existence check below is insufficient for failed
attempts: it does not prevent post-label-access code edits or a retry after a
crash before RESULTS.json exists.  The new journal closes that gap.  Any code
or frozen-input mutation after LOCKED_LABEL_ACCESS requires a NEW protocol
version and NEW Owner approval; a consumed cohort is never unlocked by a
version bump.  See CONFIRMATORY_PROTOCOL_HARDENING_REPORT.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "benchmarks" / "spartinashift" / "v1_benchmark"))
sys.path.insert(0, str(REPO / "scripts" / "benchmarks" / "spartinashift"))
sys.path.insert(0, str(REPO / "engineering" / "metrics"))
sys.path.insert(0, str(REPO / "src"))

REGISTRY = REPO / "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"
QUEUE = REPO / "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
QUEUE_SHA256 = "e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b"
HOLDOUT_FREEZE = REPO / "work/experiments_phase3/scaling_v2/holdout_freeze.json"
FREEZE_SHA256 = "0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d"
RESERVE_CELLS_TXT = REPO / "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_RESERVE_CELLS.txt"
PREREG = REPO / "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_PREREGISTRATION.md"

# ---- frozen protocol constants (CONFIRMATORY_EVALUATION_PREREGISTRATION.md) ----
FROZEN_RUN_ID = "B_unet_k200_clu_s7_20261207"
FROZEN_RUN_DIR = REPO / "work/experiments_phase3/b_scaling_v3" / FROZEN_RUN_ID
FROZEN_CKPT_SHA256 = "50c18825e4a1773cce1aaaf5990a670ea3d267d8060d73531c2b244c47786fda"
FROZEN_CKPT_BYTES = 57417176
FROZEN_METRICS_SHA256 = "6537461d9c6e01be55074a5e3833e7763bec5b26677c35e05130fbdb4b3786fc"
FROZEN_CONFIG_SHA256 = "eeaffac0cb394bface510a8f5f14150bd250b30e24fc3ce28767f9c99007f84e"
FROZEN_THRESHOLD = 0.40          # checkpoint's own frozen P2-val threshold
SECONDARY_THRESHOLD = 0.5
PAD_HW = (416, 416)              # recorded in frozen run metrics.json
BOOTSTRAP_B = 10_000
BOOTSTRAP_SEED = 20261208
# scouting positive-support quartile cuts across the 26 units
# (statistics.quantiles(..., n=4) on pos_km2_cmssm2020; EXTERNAL_REFERENCE_ONLY)
QUARTILE_CUTS = (0.0443, 0.1407, 0.739025)
TARGET_SOURCE = "CMSA_2020"
RESULTS_DIR = REPO / "work/experiments_phase3/phase6_confirmatory_eval"

# exploratory candidate-population roots (Phase V) + Phase VI roots (future)
CANDIDATE_ROOTS = [
    REPO / "work/experiments_phase3/b_scaling_v3",
    REPO / "work/experiments_phase3/p2_geographic_diversity",
    REPO / "work/experiments_phase3/p3_foundation_models",
    REPO / "work/experiments_phase3/p4_spartinashift_v2",
    REPO / "work/experiments_phase3/p5_multisource",
    REPO / "work/experiments_phase3/phase6_runs",   # Phase VI prototypes, if any
]
VOLATILE_KEYS = frozenset({"generated_utc", "git_commit", "document_checksum", "checksum"})

AUDIT: list[dict] = []


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def document_checksum(document) -> str:
    body = {k: v for k, v in document.items() if k not in VOLATILE_KEYS}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def install_label_audit(eval26_ids: set[str], gated: bool) -> None:
    """Process-wide rasterio.open audit: the 26-unit label rasters are never
    opened outside the gated path (hard assertion) and every open is logged."""
    import rasterio
    orig = rasterio.open
    stage_d_labels = (REPO / "work/spartinaset/stage_d/labels").resolve()

    def audited_open(*a, **kw):
        path = None
        if a and isinstance(a[0], (str, Path, os.PathLike)):
            path = Path(str(a[0]))
        elif isinstance(kw.get("paths"), (str, Path)):
            path = Path(kw["paths"])
        rec = {"path": str(path) if path else None, "gated": gated}
        if path is not None:
            rp = path.resolve()
            if stage_d_labels in rp.parents:
                short = rp.relative_to(stage_d_labels).parts[0]
                cell = f"CNA10K-{short}"
                rec["kind"] = "stage_d_label_support"
                rec["cell_id"] = cell
                if cell in eval26_ids:
                    rec["confirmation_unit"] = True
                    if not gated:
                        rec["violation"] = "CONFIRMATION_LABEL_OPEN_OUTSIDE_GATE"
                        AUDIT.append(rec)
                        raise RuntimeError(
                            "LABEL-AUDIT VIOLATION: opened a 26-unit label "
                            f"raster outside the gated path: {rp}")
        AUDIT.append(rec)
        return orig(*a, **kw)

    rasterio.open = audited_open


def load_eval26() -> tuple[list[dict], str]:
    """Registry metadata for the 26 confirmation units (metadata only)."""
    reg = json.load(open(REGISTRY))
    dcs = reg.get("document_checksum")
    live = document_checksum({k: v for k, v in reg.items()
                              if k != "document_checksum"})
    elig = reg["eligibility"]["eval_eligibility"]
    assert elig["n_units"] == 26, elig
    units = [u for u in reg["units"] if u.get("dev_eval_role") == "stage_d_eval"]
    assert len(units) == 26, len(units)
    return units, f"registry_document_checksum_recorded={dcs} (recomputed {live})"


def load_queue_units() -> dict:
    q = json.load(open(QUEUE))
    live = document_checksum({k: v for k, v in q.items()
                              if k not in VOLATILE_KEYS})
    if live != QUEUE_SHA256:
        raise RuntimeError(f"TRAINING_QUEUE_V3 checksum mismatch: {live}")
    return q


def verify_disjointness(units: list[dict]) -> dict:
    ids = {u["cell_id"] for u in units}
    hold = set(json.load(open(HOLDOUT_FREEZE))["holdout_cells"])
    reserve = {ln.strip() for ln in open(RESERVE_CELLS_TXT)
               if ln.strip().startswith("CNA10K-")}
    q = load_queue_units()
    dev = {u["cell_id"] for u in q["dev_queue"]}
    assert not (ids & hold), f"eval units collide with holdout: {ids & hold}"
    assert not (ids & reserve), f"eval units collide with Reserve: {ids & reserve}"
    assert not (ids & dev), "eval units leaked into dev queue"
    qeval = {u["cell_id"] for u in q["stage_d_eval_excluded"]["units"]}
    assert qeval == ids, f"queue stage_d_eval set differs from registry: {qeval ^ ids}"
    return {"n_reserve_cells": len(reserve), "n_holdout_cells": len(hold),
            "n_dev_units": len(dev), "all_disjoint": True}


# ---------------- frozen selection rule (exploratory evidence only) ---------

def apply_selection_rule() -> dict:
    """Frozen rule (see preregistration §1). Reads ONLY exploratory metrics:
    16-cell holdout thr_frozen pooled IoU + P2-val positive-cell IoU + final
    train loss. Never touches confirmation labels."""
    pop = []
    for root in CANDIDATE_ROOTS:
        if not root.exists():
            continue
        for d in sorted(root.iterdir()):
            if not d.is_dir() or ".incomplete" in d.name or "quarantined" in d.name:
                continue
            mj = d / "metrics.json"
            if not mj.exists():
                continue
            try:
                m = json.load(open(mj))
            except Exception:
                continue
            impl = str(m.get("model_impl", ""))
            if "smp.Unet" not in impl:
                continue
            if m.get("status") != "OK" or not (d / "ckpt.pt").exists():
                continue
            hold = (m.get("holdout") or {}).get("thr_frozen") or {}
            pooled = hold.get("pooled") or {}
            if pooled.get("iou") is None or m.get("freeze_sha256") != FREEZE_SHA256:
                continue
            hist = m.get("history") or []
            pop.append({
                "run_id": m.get("run_id", d.name),
                "root": root.name,
                "k": m.get("k"),
                "seed": m.get("seed"),
                "holdout_iou_frozen": pooled["iou"],
                "best_val_poscell_iou": m.get("best_val_poscell_iou"),
                "val_thr_frozen": m.get("val_thr_frozen"),
                "final_train_loss": hist[-1].get("train_loss") if hist else None,
                "dir": str(d),
                "phase6": "phase6" in root.name,
            })
    # cohort restriction: maximum dev-support tier k>=200, cluster-stratified
    pool = [c for c in pop if (c["k"] or 0) >= 200]
    phase5 = [c for c in pool if not c["phase6"]]
    phase6 = [c for c in pool if c["phase6"]]
    branch = "PHASE6_ACTIVE" if phase6 else "PHASE_V_ONLY (Phase VI branch inactive at freeze)"
    rank_key = lambda c: (
        -c["holdout_iou_frozen"],
        -(c["best_val_poscell_iou"] or -1.0),
        c["final_train_loss"] if c["final_train_loss"] is not None else float("inf"),
        c["run_id"],
    )
    ranked = sorted(pool, key=rank_key)
    if not ranked:
        raise RuntimeError("no eligible candidate in the frozen cohort")
    top = ranked[0]
    ties = [c["run_id"] for c in ranked
            if abs(c["holdout_iou_frozen"] - top["holdout_iou_frozen"]) < 1e-12]
    return {"selected_run_id": top["run_id"], "selected_dir": top["dir"],
            "val_thr_frozen": top["val_thr_frozen"],
            "holdout_iou_frozen": top["holdout_iou_frozen"],
            "ties_at_top": ties, "cohort_size_k200plus": len(pool),
            "population_size_unet_fam": len(pop),
            "phase6_candidates": len(phase6), "branch": branch,
            "ranking": ranked[:10]}


def verify_checkpoint(sel: dict) -> dict:
    d = Path(sel["selected_dir"])
    ck = d / "ckpt.pt"
    out = {"run_id": sel["run_id"] if "run_id" in sel else sel["selected_run_id"]}
    for name, frozen in (("ckpt.pt", FROZEN_CKPT_SHA256),
                         ("metrics.json", FROZEN_METRICS_SHA256),
                         ("config.json", FROZEN_CONFIG_SHA256)):
        p = d / name
        live = sha256_file(p)
        ok = live == frozen
        out[name] = {"sha256": live, "frozen": frozen, "match": ok}
        if not ok:
            raise RuntimeError(f"CHECKSUM MISMATCH for {p}: {live} != {frozen}")
    if ck.stat().st_size != FROZEN_CKPT_BYTES:
        raise RuntimeError("checkpoint byte size mismatch")
    m = json.load(open(d / "metrics.json"))
    thr = m["val_thr_frozen"]
    if abs(thr - FROZEN_THRESHOLD) > 1e-9:
        raise RuntimeError(f"frozen threshold mismatch: {thr} != {FROZEN_THRESHOLD}")
    if tuple(m["pad_hw"]) != PAD_HW:
        raise RuntimeError(f"pad_hw mismatch: {m['pad_hw']}")
    out["val_thr_frozen"] = thr
    out["pad_hw"] = m["pad_hw"]
    out["n_train_items_recorded"] = m["n_train_items"]
    out["holdout_iou_frozen_exploratory"] = m["holdout"]["thr_frozen"]["pooled"]["iou"]
    return out


def eval_items_26(queue_units: list[dict], registry_units: list[dict]) -> tuple[list[dict], list[dict]]:
    """All QA-passed S2 items of the 26 units (NO label reads). Returns
    (items, missing_unit_rows). Metadata fields come from the REGISTRY
    (cluster id, scouting support); product lists from the queue; both are
    cross-checked."""
    sys.path.insert(0, str(REPO / "scripts" / "benchmarks" / "spartinashift"))
    import run_phase5_b_scaling as rb
    reg_by_id = {u["cell_id"]: u for u in registry_units}
    assert set(reg_by_id) == {u["cell_id"] for u in queue_units}
    items, missing = [], []
    for u in sorted(queue_units, key=lambda x: x["cell_id"]):
        ru = reg_by_id[u["cell_id"]]
        assert u["coastal_segment"] == ru["coastal_segment"]
        assert u["province"] == ru["province"]
        s2 = [p for p in u["products"]
              if p["sensor"] == "sentinel2" and p["qa_gate_pass"]]
        if not s2:
            missing.append({"cell_id": u["cell_id"], "status": "MISSING_NO_2020_EO",
                            "n_s2_items": 0})
            continue
        region = rb.REGION_BY_SEGMENT[u["coastal_segment"]]
        for p in s2:
            items.append({"cell_id": u["cell_id"], "product_id": p["product_id"],
                          "source_key": TARGET_SOURCE, "region": region,
                          "province": u["province"],
                          "coastal_segment": u["coastal_segment"],
                          "ecological_site_cluster_id": ru["ecological_site_cluster_id"],
                          "ecological_site_cluster_size": ru["ecological_site_cluster_size"],
                          "scouting_pos_km2_cmssm2020":
                              ru["scouting_positives_km2"]["pos_km2_cmssm2020"]})
    return items, missing


def manifest_grid(product_id: str) -> dict:
    """30 m analysis grid derived from the product manifest (NO raster open):
    30 m snapped envelope of the native 10 m product grid."""
    short = product_id.split("_")[1]
    mf = json.load(open(REPO / f"work/spartinaset/stage_d/export/manifests/{product_id}.json"))
    g = mf["bundle"]["payload"]["grid"]
    x0, y0, x1, y1 = g["bounds"]
    assert g["pixel_size_m"] == [10.0, 10.0], g
    ox, oy = math.floor(x0 / 30) * 30, math.ceil(y1 / 30) * 30
    return {"crs": g["crs"], "origin": (ox, oy),
            "width": math.ceil((x1 - ox) / 30), "height": math.ceil((oy - y0) / 30)}


def verify_manifests(items: list[dict]) -> dict:
    sys.path.insert(0, str(REPO / "scripts" / "benchmarks" / "spartinashift"))
    import run_phase5_b_scaling as rb
    idx = rb.staged_index()
    per_cell_grids: dict[str, set] = {}
    n_ok = 0
    for it in items:
        pid = it["product_id"]
        if pid not in idx:
            raise RuntimeError(f"{pid}: not a QA-passed Stage D product")
        for role in ("sr", "valid"):
            rb.resolve_staged_product_path(pid, role)   # existence only
        g = manifest_grid(pid)
        per_cell_grids.setdefault(it["cell_id"], set()).add(json.dumps(g, sort_keys=True))
        n_ok += 1
    mixed = {c: v for c, v in per_cell_grids.items() if len(v) > 1}
    if mixed:
        raise RuntimeError(f"per-cell manifest grids disagree: {mixed}")
    return {"n_items_manifest_verified": n_ok,
            "n_cells": len(per_cell_grids),
            "per_cell_grids_unique": True,
            "grids": {c: json.loads(next(iter(v))) for c, v in per_cell_grids.items()}}


def reproduce_train_pool_stats() -> dict:
    """Preprocessing reproduction path of the frozen run (DEV units only)."""
    import dataset as ds
    import run_phase5_b_scaling as rb
    spec = {"model": "unet", "k": 200, "mode": "clu", "seed": 7}
    q = rb.load_queue()
    units = rb.select_units(q, spec)
    items = rb.build_items(units)
    samples, skipped = [], []
    for it in items:
        s = rb.load_any_sample(it["cell_id"], it["product_id"],
                               it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    frozen = json.load(open(FROZEN_RUN_DIR / "metrics.json"))
    if len(samples) != frozen["n_train_items"]:
        raise RuntimeError(
            f"train-item reproduction mismatch: {len(samples)} != "
            f"{frozen['n_train_items']}")
    stats = ds.compute_band_statistics(samples)
    return {"n_units": len(units), "n_items": len(items),
            "n_usable_samples": len(samples),
            "n_skipped_empty": len(skipped),
            "band_stats": stats}


# ---------------- gated confirmatory evaluation ----------------------------

def pooled_metrics(tp: int, fp: int, fn: int) -> dict:
    den_i = tp + fp + fn
    den_p = tp + fp
    den_r = tp + fn
    return {"iou": (tp / den_i) if den_i else None,
            "f1": (2 * tp / (den_p + den_r)) if (den_p + den_r) else None,
            "precision": (tp / den_p) if den_p else None,
            "recall": (tp / den_r) if den_r else None,
            "tp": int(tp), "fp": int(fp), "fn": int(fn)}


def cluster_bootstrap(rows: list[dict], key: str = "cluster_id",
                      suffix: str = "") -> dict:
    """Site-cluster bootstrap over ecological-site clusters: resample clusters
    with replacement, recompute pooled confusion-count metrics, percentile CIs."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    by_cluster: dict[str, dict[str, int]] = {}
    for r in rows:
        c = by_cluster.setdefault(r[key], {"tp": 0, "fp": 0, "fn": 0})
        # fix 2026-12-09 (execution attempt 2 crashed here after all 62
        # inferences completed, before any aggregation/write): per-item rows
        # carry threshold-suffixed confusion keys (tp_<tag>); plain-key rows
        # are handled by suffix="". Frozen bootstrap semantics unchanged.
        for k in c:
            c[k] += r[k + suffix]
    clusters = sorted(by_cluster)
    mats = np.array([[by_cluster[c][k] for k in ("tp", "fp", "fn")]
                     for c in clusters], dtype=np.int64)
    draws = {"iou": [], "f1": [], "precision": [], "recall": []}
    for _ in range(BOOTSTRAP_B):
        idx = rng.integers(0, len(clusters), len(clusters))
        tp, fp, fn = mats[idx].sum(axis=0)
        m = pooled_metrics(int(tp), int(fp), int(fn))
        for k in draws:
            if m[k] is not None:
                draws[k].append(m[k])
    point = pooled_metrics(int(mats.sum(axis=0)[0]), int(mats.sum(axis=0)[1]),
                           int(mats.sum(axis=0)[2]))
    out = {"n_clusters": len(clusters), "n_resamples": BOOTSTRAP_B,
           "seed": BOOTSTRAP_SEED, "method": "site-cluster percentile bootstrap"}
    for k in draws:
        lo, hi = np.percentile(draws[k], [2.5, 97.5])
        out[k] = {"point": point[k], "ci95": [float(lo), float(hi)]}
    return out


def run_gated_evaluation(items: list[dict], missing: list[dict],
                         sel: dict, ck: dict, stats: dict) -> dict:
    """THE one-time confirmation. Requires SPARTINA_CONFIRMATORY_APPROVED=1."""
    import torch
    import dataset as ds
    import evaluate as ev
    import run_phase5_b_scaling as rb
    from models import make_model
    from train import pad_to_size
    from phase2_ablations import loss_value  # noqa: F401  (recipe parity)

    results_path = RESULTS_DIR / "RESULTS.json"
    if results_path.exists():
        raise RuntimeError(
            f"one-shot guard: {results_path} already exists; the confirmatory "
            "evaluation is single-use and must never be re-run")

    device = "cpu"
    seed = 7
    torch.manual_seed(seed)
    model = make_model("unet", 4, seed).to(device)
    sd = torch.load(FROZEN_RUN_DIR / "ckpt.pt", map_location=device)["state_dict"]
    model.load_state_dict(sd)
    model.eval()

    def pad_x(x):
        return torch.nn.functional.pad(
            torch.from_numpy(x.copy()),
            (0, PAD_HW[1] - x.shape[2], 0, PAD_HW[0] - x.shape[1]),
            mode="reflect")

    quart = lambda v: (0 if v < QUARTILE_CUTS[0] else
                       1 if v < QUARTILE_CUTS[1] else
                       2 if v < QUARTILE_CUTS[2] else 3)

    per_item, exclusions = [], []
    used = sorted(items, key=lambda d: (d["cell_id"], d["product_id"]))
    for it in used:
        try:
            s = rb.load_staged_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
        except Exception as exc:                              # noqa: BLE001
            exclusions.append({"cell_id": it["cell_id"],
                               "product_id": it["product_id"],
                               "status": "EXCLUDED_LOAD_FAILURE",
                               "reason": str(exc)[:200]})
            continue
        if not s.eval_mask.any():
            exclusions.append({"cell_id": it["cell_id"],
                               "product_id": it["product_id"],
                               "status": "EXCLUDED_NO_VALID_OBSERVATION"})
            continue
        # fix 2026-12-09 (execution attempt 1 crashed here before any
        # inference or metric): apply_normalization expects the per-band
        # stats dict itself; reproduce_train_pool_stats wraps it as
        # {"band_stats": ...}. Frozen preprocessing SEMANTICS unchanged.
        x = np.nan_to_num(ds.apply_normalization(s, stats["band_stats"]),
                          nan=0.0)
        y = s.label.astype(np.int32)
        v = s.eval_mask.astype(bool)
        xt = pad_x(x)
        with torch.no_grad():
            logits = model(xt[None].to(device)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][:y.shape[0],
                                                                 :y.shape[1]]
        row = {"cell_id": it["cell_id"], "product_id": it["product_id"],
               "province": it["province"], "coastal_segment": it["coastal_segment"],
               "cluster_id": it["ecological_site_cluster_id"],
               "cluster_size": it["ecological_site_cluster_size"],
               "support_quartile": quart(it["scouting_pos_km2_cmssm2020"]),
               "sensor_tertile": it["product_id"].split("_")[-1],
               "year": 2020,
               "label_support_pixels": int(((y == 1) & v).sum()),
               "valid_pixels": int(v.sum())}
        for tag, thr in (("frozen", FROZEN_THRESHOLD), ("thr05", SECONDARY_THRESHOLD)):
            mc = ev.per_cell_metrics(prob.astype(np.float64), y, v, threshold=thr)
            row[f"tp_{tag}"], row[f"fp_{tag}"], row[f"fn_{tag}"] = \
                mc["tp"], mc["fp"], mc["fn"]
            for k in ("iou", "f1", "precision", "recall"):
                row[f"{k}_{tag}"] = mc[k]
        per_item.append(row)
        print(f"evaluated {it['product_id']}", flush=True)

    usable_units = sorted({r["cell_id"] for r in per_item})
    n_units_missing = len(missing)
    n_units_excluded = len({e["cell_id"] for e in exclusions} - set(usable_units))
    n_unusable = n_units_missing + n_units_excluded
    if n_unusable > 5:
        verdict = "FAILED_INSUFFICIENT_COHORT"
    elif n_unusable >= 3:
        verdict = "CONFIRMATION_INCOMPLETE"
    else:
        verdict = "CONFIRMATION_EXECUTED"

    pooled = {tag: pooled_metrics(sum(r[f"tp_{tag}"] for r in per_item),
                                  sum(r[f"fp_{tag}"] for r in per_item),
                                  sum(r[f"fn_{tag}"] for r in per_item))
              for tag in ("frozen", "thr05")}
    boot = {tag: cluster_bootstrap(per_item, key="cluster_id",
                                   suffix=f"_{tag}")
            for tag in ("frozen", "thr05")}

    def subgroup(field):
        out = {}
        for val in sorted({r[field] for r in per_item}):
            rows = [r for r in per_item if r[field] == val]
            out[str(val)] = {
                "n_units": len({r["cell_id"] for r in rows}),
                "n_items": len(rows),
                "frozen": pooled_metrics(sum(r["tp_frozen"] for r in rows),
                                         sum(r["fp_frozen"] for r in rows),
                                         sum(r["fn_frozen"] for r in rows)),
                "mean_per_item_iou_frozen": float(np.nanmean(
                    [r["iou_frozen"] for r in rows])) if rows else None}
        return out

    unit_rows = {}
    for r in per_item:
        u = unit_rows.setdefault(r["cell_id"], {"tp": 0, "fp": 0, "fn": 0,
                                                "ious": []})
        u["tp"] += r["tp_frozen"]; u["fp"] += r["fp_frozen"]; u["fn"] += r["fn_frozen"]
        if r["iou_frozen"] is not None and np.isfinite(r["iou_frozen"]):
            u["ious"].append(r["iou_frozen"])
    unit_table = {c: {**pooled_metrics(u["tp"], u["fp"], u["fn"]),
                      "mean_iou_over_items": float(np.mean(u["ious"]))
                      if u["ious"] else None}
                  for c, u in sorted(unit_rows.items())}

    results = {
        "product": "PHASE6_CONFIRMATORY_EVALUATION_RESULTS",
        "preregistration": str(PREREG.relative_to(REPO)),
        "preregistration_sha256": sha256_file(PREREG),
        "gate": "SPARTINA_CONFIRMATORY_APPROVED=1",
        "frozen_checkpoint": {"run_id": ck["ckpt.pt"] and FROZEN_RUN_ID,
                              "sha256": FROZEN_CKPT_SHA256,
                              "checksum_verified": True,
                              "threshold_frozen": FROZEN_THRESHOLD,
                              "pad_hw": list(PAD_HW)},
        "preprocessing": {"normalization": "train-pool-only band statistics "
                          "(reproduction path of the frozen run)",
                          "band_stats": stats["band_stats"],
                          "n_usable_train_samples": stats["n_usable_samples"],
                          "analysis_grid": "30 m, 10 m aggregated DOWN "
                          "(average, >=5/9 validity), never upsampled"},
        "cohort": {"n_units_registered": 26,
                   "n_units_usable": len(usable_units),
                   "n_units_missing": n_units_missing,
                   "missing": missing,
                   "exclusions": exclusions,
                   "n_items_expected": len(items),
                   "n_items_evaluated": len(per_item),
                   "verdict": verdict},
        "pooled": pooled,
        "bootstrap": boot,
        "per_unit_frozen": unit_table,
        "subgroups": {"coastal_segment": subgroup("coastal_segment"),
                      "province": subgroup("province"),
                      "cluster_size": subgroup("cluster_size"),
                      "positive_support_quartile": subgroup("support_quartile"),
                      "sensor_tertile_vintage": subgroup("sensor_tertile")},
        "label_access_audit": {"n_opens": len(AUDIT),
                               "confirmation_label_opens_gated":
                                   sum(1 for a in AUDIT
                                       if a.get("confirmation_unit")),
                               "note": "confirmation-unit label rasters were "
                                       "opened ONLY inside this gated path"},
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    json.dump(results, open(results_path, "w"), indent=1, default=str)
    with open(RESULTS_DIR / "RESULTS.csv", "w") as f:
        cols = sorted(per_item[0].keys())
        f.write(",".join(cols) + "\n")
        for r in per_item:
            f.write(",".join(str(r[c]) for c in cols) + "\n")
    json.dump(AUDIT, open(RESULTS_DIR / "LABEL_ACCESS_AUDIT.json", "w"),
              indent=1, default=str)
    print(json.dumps({"verdict": verdict, "pooled_frozen": pooled["frozen"],
                      "bootstrap_frozen_iou": boot["frozen"]["iou"]}, indent=1))
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--apply-selection", action="store_true")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--execute", action="store_true")
    args = ap.parse_args()

    units, reg_note = load_eval26()
    eval26_ids = {u["cell_id"] for u in units}
    gate = os.environ.get("SPARTINA_CONFIRMATORY_APPROVED") == "1"
    if args.execute and not gate:
        print("REFUSED: SPARTINA_CONFIRMATORY_APPROVED=1 is required to run "
              "the confirmatory evaluation (Owner approval). Nothing was "
              "read, inferred or written.", file=sys.stderr)
        return 2
    install_label_audit(eval26_ids, gated=args.execute)

    sel = apply_selection_rule()
    if args.apply_selection:
        print(json.dumps(sel, indent=1, default=str))
        return 0

    q = load_queue_units()
    disj = verify_disjointness(units)
    qeval = {u["cell_id"]: u for u in q["stage_d_eval_excluded"]["units"]}
    items, missing = eval_items_26([qeval[c] for c in sorted(eval26_ids)], units)
    man = verify_manifests(items)
    ck = verify_checkpoint(sel)

    print(f"registry: {reg_note}")
    print(f"disjointness: {json.dumps(disj)}")
    print(f"selection: {sel['selected_run_id']} (branch {sel['branch']}, "
          f"holdout_iou={sel['holdout_iou_frozen']:.4f}, ties={sel['ties_at_top']})")
    print(f"checkpoint checksum: VERIFIED {ck['ckpt.pt']['sha256'][:16]}…, "
          f"val_thr_frozen={ck['val_thr_frozen']}, pad_hw={ck['pad_hw']}")
    print(f"items: {len(items)} S2 QA-passed over {len(items) and len({i['cell_id'] for i in items})} units; "
          f"missing units: {[m['cell_id'] for m in missing]}")

    if args.dry_run:
        stats = reproduce_train_pool_stats()
        conf_opens = [a for a in AUDIT if a.get("confirmation_unit")]
        print("train-pool stats reproduction: "
              f"n_samples={stats['n_usable_samples']} "
              f"skipped={stats['n_skipped_empty']} "
              f"B2_mean={stats['band_stats']['B2']['mean']:.4f} "
              f"B8_mean={stats['band_stats']['B8']['mean']:.4f}")
        assert not conf_opens, conf_opens
        print(f"LABEL-AUDIT SELF-CHECK PASS: {len(AUDIT)} raster opens logged, "
              "0 opens of 26-unit label rasters outside the gated path "
              "(assertion enforced in-hook).")
        print("DRY-RUN PASS: manifests, checksums, disjointness, grids and "
              "preprocessing verified. No inference performed. awaiting "
              "SPARTINA_CONFIRMATORY_APPROVED=1.")
        return 0

    stats = reproduce_train_pool_stats()
    run_gated_evaluation(items, missing, sel, ck, stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
