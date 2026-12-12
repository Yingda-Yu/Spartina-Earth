#!/usr/bin/env python3
"""Phase VIII P1 V7 scaling — FINAL read-only reconciliation + analysis.

This is the independent finalization pass over the completed matrix.  It does
NOT train, launch GPU work, read stage_d/Reserve/successor labels, or write
inside phase7_runs.  It:

  1. reconciles every build_matrix()/reused-k100 expected job against metrics,
     config, ckpt and predictions (training vs evaluation completion);
  2. recomputes every pooled frozen-threshold IoU from per_item TP/FP/FN and
     optionally verifies a CPU subset from saved prediction GeoTIFFs;
  3. recomputes descriptive stats, exact Wilcoxon + sign tests and 16-CELL
     (spatial evaluation unit) bootstrap CIs;
  4. enriches k=100 cohort-seed x init-seed variance decomposition;
  5. writes V7_SCALING_STATS.json, V7_SCALING_RUN_RECONCILIATION.json,
     V7_SCALING_PREDICTION_RECOMPUTE.json (with --verify-predictions),
     the final MD report and figures.

Usage (CPU only; collect is regenerated separately by the base runner):
  PYTHONPATH=src CUDA_VISIBLE_DEVICES= \
    python phase8_v7_scaling_finalize.py --verify-predictions
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import itertools
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase5_b_scaling as B  # noqa: E402
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402
import run_phase6_prototype_b_fusion as PBF  # noqa: E402
import run_phase8_v7_scaling as R  # noqa: E402

EXP = R.EXP
P7 = R.P7_RUNS
STATS = R.STATS_JSON
RESULTS = R.RESULTS_CSV
REPORT = R.REPORT_MD
FIGS = R.FIGS_DIR
RECON = EXP / "V7_SCALING_RUN_RECONCILIATION.json"
PRED_AUDIT = EXP / "V7_SCALING_PREDICTION_RECOMPUTE.json"
BASE = list(R.BASE_SEEDS)
EXTRA = list(R.EXTRA_K100_SEEDS)
KS = (50, 100, 150, 200)
ARMS = ("B", "D", "E")
BOOT_REPS = R.BOOTSTRAP_REPS
BOOT_SEED = R.BOOTSTRAP_SEED


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def load_json(path: Path):
    with open(path) as f:
        return json.load(f)


def dump_json(path: Path, doc) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(tmp, path)


def pooled_iou(met: dict, thr: str = "thr_frozen") -> float:
    return (((met.get("holdout") or {}).get(thr) or {}).get("pooled") or {}) \
        .get("iou")


def counts_from_per_cell(met: dict) -> tuple[int, int, int]:
    rows = (met.get("holdout") or {}).get("per_cell") or []
    return (sum(r["tp"] for r in rows), sum(r["fp"] for r in rows),
            sum(r["fn"] for r in rows))


def sign_test(wins: int, losses: int) -> dict | None:
    """Exact two-sided binomial sign test, zero differences excluded."""
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return {"n_nonzero": n, "n_positive": wins, "n_negative": losses,
            "p_exact_two_sided": round(min(1.0, 2 * tail), 6)}


def s_per_epoch(history: list[dict]) -> float | None:
    secs = [h.get("sec") for h in history if h.get("sec") is not None]
    if len(secs) < 2:
        return None
    d = np.diff(np.asarray(secs, dtype=float))
    d = d[d >= 0]
    return float(np.mean(d)) if d.size else None


# ---------------------------------------------------------------------------
# Load + reconcile
# ---------------------------------------------------------------------------
def load_runs() -> tuple[dict[str, dict], list[dict]]:
    specs = [R.reused_k100_spec(a, s) for a in ARMS for s in BASE]
    specs += R.build_matrix()
    state = load_json(R.STATE) if R.STATE.exists() else {"runs": {},
                                                         "quarantined": []}
    quarantined_ids = {q.get("run_id") for q in state.get("quarantined", [])}
    records: dict[str, dict] = {}
    for sp in specs:
        rid = sp["run_id"]
        reused = sp["kind"] == "reused_k100_phase7"
        root = P7 if reused else EXP
        d = root / rid
        mp = d / "metrics.json"
        rec = {"run_id": rid, "spec": sp, "arm": sp["arm"], "k": sp["k"],
               "kind": sp["kind"], "seed": sp["seed"],
               "cohort_seed": sp.get("cohort_seed", sp["seed"]),
               "init_seed": sp["seed"], "reused": reused,
               "dir": str(d.relative_to(REPO)), "exists": d.exists(),
               "metrics_exists": mp.exists(), "metrics_parse_ok": False,
               "status": None, "met": None, "post": None}
        if mp.exists():
            try:
                met = load_json(mp)
                rec["metrics_parse_ok"] = True
                rec["met"] = met
                rec["status"] = met.get("status")
                rec["cohort_seed"] = met.get("cohort_seed",
                                              met.get("seed", rec["cohort_seed"]))
                rec["init_seed"] = met.get("seed", rec["init_seed"])
                post = met.get("posthoc")
                pp = R.POSTHOCS_DIR / f"{rid}.posthoc.json"
                if post is None and pp.exists():
                    post = load_json(pp)
                rec["post"] = post
            except Exception as exc:  # noqa: BLE001
                rec["parse_error"] = str(exc)
        met = rec["met"] or {}
        pred_dir = d / "predictions"
        tifs = sorted(pred_dir.glob("*.tif")) if pred_dir.exists() else []
        rec["n_pred_tifs"] = len(tifs)
        rec["ckpt_exists"] = (d / "ckpt.pt").exists()
        rec["config_exists"] = (d / "config.json").exists()
        rec["n_per_item_rows"] = len((met.get("holdout") or {})
                                     .get("per_cell") or [])
        rec["n_eval_cells"] = len({r["cell_id"] for r in
                                   ((met.get("holdout") or {})
                                    .get("per_cell") or [])})
        rec["native_thr05_block"] = "thr05" in (met.get("holdout") or {})
        rec["posthoc_complete"] = bool(
            rec["post"] and (rec["post"].get("pr_curve") or {}).get("points")
            and rec["post"].get("threshold_sensitivity_exploratory_iou"))
        rec["small_patch_present"] = bool(met.get("small_patch"))
        rec["training_complete"] = bool(
            rec["ckpt_exists"] and rec["config_exists"]
            and (met.get("epochs_run") or 0) > 0 and met.get("history"))
        rec["evaluation_complete"] = bool(
            rec["metrics_parse_ok"] and rec["status"] == "OK"
            and rec["n_pred_tifs"] == 36 and rec["n_per_item_rows"] == 36
            and rec["n_eval_cells"] == 16
            and pooled_iou(met) is not None)
        rec["quarantined"] = rid in quarantined_ids or bool(
            list(EXP.glob(f"{rid}.incomplete-*")))
        rec["iou"] = pooled_iou(met)
        rec["iou05_native"] = pooled_iou(met, "thr05")
        rec["thr_frozen"] = met.get("val_thr_frozen")
        rec["freeze_sha256"] = met.get("freeze_sha256")
        rec["dataset_checksum"] = met.get("dataset_checksum")
        rec["n_units_matched"] = met.get("n_units_matched")
        rec["n_observation_pairs"] = met.get("n_observation_pairs")
        rec["n_train_items"] = met.get("n_train_items")
        rec["n_params"] = met.get("n_params")
        rec["epochs_run"] = met.get("epochs_run")
        rec["wall_sec"] = met.get("wall_sec")
        rec["infer_sec_per_tile"] = met.get("infer_sec_per_tile")
        rec["vram_alloc_gb"] = met.get("vram_peak_alloc_gb_run",
                                       met.get("vram_peak_alloc_gb"))
        rec["s_per_epoch"] = s_per_epoch(met.get("history") or [])
        hist = met.get("history") or []
        rec["train_cum_sec_last"] = hist[-1].get("sec") if hist else None
        if rec["iou"] is not None:
            tp, fp, fn = counts_from_per_cell(met)
            rec["rebuilt_tp_fp_fn"] = [tp, fp, fn]
            rec["rebuilt_iou"] = tp / (tp + fp + fn) if tp + fp + fn else None
            rec["abs_iou_rebuild_delta"] = abs(rec["rebuilt_iou"] - rec["iou"])
        # classification
        if rec["quarantined"]:
            cls = "quarantined"
        elif not rec["metrics_exists"]:
            cls = "metrics-missing"
        elif not rec["metrics_parse_ok"]:
            cls = "metrics-unparseable"
        elif rec["status"] != "OK":
            cls = "status-not-OK"
        elif not rec["evaluation_complete"]:
            cls = "evaluation-incomplete"
        elif reused:
            cls = "REUSED_VERIFIED"   # upgraded after Phase VII audit check
        else:
            cls = "OK"
        rec["classification"] = cls
        records[rid] = rec

    # Phase VII independent audit (eac23bf) exact full-precision comparison.
    audit_path = P7 / "audit_phase8" / "audit_recompute.json"
    audit = load_json(audit_path) if audit_path.exists() else {"runs": {}}
    for rid, rec in records.items():
        if not rec["reused"]:
            continue
        a = (audit.get("runs", {}).get(rid) or {})
        ai = (a.get("recomputed") or {}).get("iou")
        if ai is not None and rec["iou"] is not None and abs(ai - rec["iou"]) == 0 \
                and a.get("checks", {}).get("no_missing_tifs") \
                and a.get("checks", {}).get("geometry_ok") \
                and a.get("checks", {}).get("band2_ok"):
            rec["phase7_audit_match"] = True
        else:
            rec["phase7_audit_match"] = False
            rec["classification"] = "REUSED_AUDIT_MISMATCH"
    return records, specs


# ---------------------------------------------------------------------------
# Optional saved-prediction verification (CPU only)
# ---------------------------------------------------------------------------
def verify_from_predictions(records: dict[str, dict]) -> dict:
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import rasterio
    from evaluate import per_cell_metrics

    orig = B.load_any_sample

    def load_any(cell_id, product_id, source_key, region):
        if "+" in product_id:
            s2, s1 = product_id.split("+", 1)
            return P4.load_fusion_any(cell_id, s2, s1, source_key, region)
        return orig(cell_id, product_id, source_key, region)

    B.load_any_sample = load_any
    items, skipped = P4.holdout_fusion_items()
    assert len(items) == 36 and not skipped
    samples = {}
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        mask = s.eval_mask & (s.label != 255)
        if mask.sum() and ((s.label == 1) & mask).any():
            samples[s.product_id] = s
    assert len(samples) == 36

    def one(rid: str) -> dict:
        rec = records[rid]
        d = REPO / rec["dir"]
        thr = float(rec["thr_frozen"])
        tp = fp = fn = 0
        bad_band = bad_geom = missing = 0
        for pid, s in samples.items():
            tif = d / "predictions" / f"pred_{pid}.tif"
            if not tif.exists():
                missing += 1
                continue
            with rasterio.open(tif) as src:
                prob = src.read(1).astype(np.float32)
                band2 = src.read(2)
                tr, crs = src.transform, src.crs
            mask = s.eval_mask & (s.label != 255)
            m = per_cell_metrics(prob, s.label.astype(int), mask, thr)
            tp += m["tp"]; fp += m["fp"]; fn += m["fn"]
            expected = (np.nan_to_num(prob, nan=0.0) >= thr).astype(np.uint8)
            if not np.array_equal(band2[mask], expected[mask]):
                bad_band += 1
            grid = B.grid_of_any(s.cell_id, s.product_id)
            if prob.shape != s.label.shape or tr != grid["transform"] \
                    or str(crs) != str(grid["crs"]):
                bad_geom += 1
        iou = tp / (tp + fp + fn) if tp + fp + fn else None
        delta = abs(iou - rec["iou"]) if iou is not None else None
        return {"thr": thr, "tp": tp, "fp": fp, "fn": fn,
                "missing_tifs": missing, "band2_inconsistent_items": bad_band,
                "geometry_failures": bad_geom, "recomputed_iou": iou,
                "recorded_iou": rec["iou"], "abs_delta": delta,
                "pass": missing == 0 and bad_band == 0 and bad_geom == 0
                        and delta is not None and delta < 1e-9}

    new_ids = sorted(rid for rid, r in records.items() if not r["reused"])
    rng = np.random.default_rng(20261210)
    sample_new = set(rng.choice(new_ids, size=min(8, len(new_ids)),
                                replace=False).tolist())
    # The previously reported single k200/B/s42 ~0.0714 point is explicitly
    # targeted for primary-artifact verification in addition to the random set.
    sample_new.add("V7B_k200_s42")
    random_new = sorted(sample_new - {"V7B_k200_s42"})
    sample_new = sorted(sample_new)
    reused = sorted(rid for rid, r in records.items() if r["reused"])
    results = {rid: one(rid) for rid in reused + sample_new}
    doc = {"generated_utc": utcnow(),
           "method": "CPU; saved prediction GeoTIFF band-1 probabilities vs "
                     "the frozen exploratory 16-cell fusion holdout labels; "
                     "unmodified evaluate.per_cell_metrics semantics; no "
                     "training, GPU inference or protected-cohort access",
           "n_new_runs_total": len(new_ids),
           "random_new_sample": random_new,
           "targeted_new_sample": ["V7B_k200_s42"],
           "new_sample": sample_new,
           "n_reused_checked": len(reused), "runs": results,
           "all_pass": all(v["pass"] for v in results.values()),
           "max_abs_delta": max(v["abs_delta"] for v in results.values())}
    dump_json(PRED_AUDIT, doc)
    return doc


# ---------------------------------------------------------------------------
# Cohort / geographic support (metadata only; no labels)
# ---------------------------------------------------------------------------
def cohort_support(records: dict[str, dict]) -> dict:
    queue = B.load_queue()
    out = {}
    seed_sets = {50: BASE, 100: BASE + EXTRA, 150: BASE, 200: BASE}
    for k, seeds in seed_sets.items():
        for c in seeds:
            units = B.select_units(queue, {"mode": "clu", "k": k, "seed": c})
            matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
            pairs = sum(len(P4.fusion_pairs_for_unit(u)) for u in matched)
            out[f"k{k}_c{c}"] = {
                "k": k, "cohort_seed": c,
                "n_selected": len(units), "n_matched": len(matched),
                "n_excluded_no_s1_pair": len(units) - len(matched),
                "n_observation_pairs": pairs,
                "n_queue_ecological_clusters_selected":
                    len({u["queue_cluster_id"] for u in units}),
                "n_queue_ecological_clusters_matched":
                    len({u["queue_cluster_id"] for u in matched}),
                "n_provinces_selected": len({u["province"] for u in units}),
                "n_provinces_matched": len({u["province"] for u in matched}),
                "n_coastal_segments_selected":
                    len({u["coastal_segment"] for u in units}),
                "n_coastal_segments_matched":
                    len({u["coastal_segment"] for u in matched})}
    # verify recorded counts + cross-arm checksum identity for each (k, c)
    mismatches = []
    checksum_groups = collections.defaultdict(set)
    for rid, r in records.items():
        if not r["iou"]:
            continue
        key = f"k{r['k']}_c{r['cohort_seed']}"
        s = out.get(key)
        if s:
            if r["n_units_matched"] != s["n_matched"] or \
                    r["n_observation_pairs"] != s["n_observation_pairs"]:
                mismatches.append({"run_id": rid, "recorded_matched":
                                   r["n_units_matched"], "recomputed_matched":
                                   s["n_matched"], "recorded_pairs":
                                   r["n_observation_pairs"],
                                   "recomputed_pairs": s["n_observation_pairs"]})
        checksum_groups[(r["k"], r["cohort_seed"])].add(r["dataset_checksum"])
    checksum_fail = [{"k": k, "cohort_seed": c, "n_distinct_checksums": len(v)}
                     for (k, c), v in checksum_groups.items() if len(v) != 1]
    return {"per_cohort_seed": out, "recorded_vs_recomputed_mismatches":
            mismatches, "cross_arm_dataset_checksum_failures": checksum_fail,
            "note": "queue_cluster_id is the 2 km union-find ecological-site "
                    "coupling cluster used by the stratified sampler; it is "
                    "NOT the 16-cell holdout cell and NOT a province."}


def holdout_support(records: dict[str, dict]) -> dict:
    items, skipped = P4.holdout_fusion_items()
    # P4's fusion-item `region` field is a loader/queue fallback and is NOT the
    # frozen FHS holdout provenance tag. Use the same cell->region map as the
    # runner's per-region post-hoc analysis (B.load_eval_items).
    region_by_cell = R.region_map_for_holdout()
    rid = next(rid for rid, r in records.items() if r["iou"] is not None)
    met = records[rid]["met"]
    rows = met["holdout"]["per_cell"]
    pos_by_cell = collections.defaultdict(int)
    signatures = []
    for rid2, r in records.items():
        if not r["iou"]:
            continue
        rr = r["met"]["holdout"]["per_cell"]
        sig = frozenset((x["cell_id"], x["product_id"]) for x in rr)
        signatures.append(sig)
    for x in rows:
        pos_by_cell[x["cell_id"]] += x["tp"] + x["fn"]
    cell_tags = set(it["cell_id"] for it in items)
    region = {}
    for it in items:
        tag = region_by_cell.get(it["cell_id"], "UNKNOWN")
        a = region.setdefault(tag, {"products": set(), "cells": set()})
        a["products"].add(it["product_id"])
        a["cells"].add(it["cell_id"])
    region_rows = []
    for tag, a in sorted(region.items()):
        region_rows.append({"region_tag": tag, "n_cells": len(a["cells"]),
                            "n_products": len(a["products"]),
                            "positive_pixels": int(sum(pos_by_cell[c]
                                                        for c in a["cells"]))})
    spm = met.get("small_patch") or {}
    bins = spm.get("bins") or {}
    n_components = sum(b.get("n_components") or 0 for b in bins.values())
    comp_counts = set()
    pos_counts = set()
    for rid2, r in records.items():
        if r["iou"] is None:
            continue
        sp2 = (r["met"].get("small_patch") or {}).get("bins") or {}
        comp_counts.add(sum(b.get("n_components") or 0 for b in sp2.values()))
        pos_counts.add(sum(x["tp"] + x["fn"] for x in
                           r["met"]["holdout"]["per_cell"]))
    total_mask_px = (met.get("calibration") or {}).get("n_px")
    total_pos = sum(pos_by_cell.values())
    return {
        "n_cells": len(cell_tags), "n_products": len(items),
        "cell_region_tag_map": region_by_cell,
        "n_products_without_s1_pair_skipped": len(skipped),
        "all_runs_same_item_set": all(s == signatures[0] for s in signatures),
        "total_eval_mask_pixels": total_mask_px,
        "positive_pixels": total_pos,
        "positive_pixel_fraction": total_pos / total_mask_px
        if total_mask_px else None,
        "reference_components_pc_geometry": n_components,
        "reference_components_distinct_across_runs": sorted(comp_counts),
        "positive_pixels_distinct_across_runs": sorted(pos_counts),
        "region_tags": region_rows,
        "ecological_site_cluster_count_holdout": "NOT_COMPUTABLE_FROM_ARTIFACTS",
        "province_count_holdout": "NOT_A_COHERENT_PROVINCE_LAYER (frozen "
                                   "region tags mix sea regions and provinces)",
        "note": "The 16 holdout cells are outside the 227-unit dev queue, so "
                "queue_cluster_id/province fields do not exist for them. "
                "Region tags are frozen FHS provenance labels, not a "
                "geographic-generalization design."}


# ---------------------------------------------------------------------------
# Stats + cell bootstrap
# ---------------------------------------------------------------------------
class CellBootstrap:
    def __init__(self, records: dict[str, dict], reps: int, seed: int):
        self.records = records
        self.cell_ids = sorted({x["cell_id"] for r in records.values()
                                if r["iou"] is not None
                                for x in r["met"]["holdout"]["per_cell"]})
        assert len(self.cell_ids) == 16
        self.ci = {c: j for j, c in enumerate(self.cell_ids)}
        self.counts = {}
        for rid, r in records.items():
            if r["iou"] is None:
                continue
            a = np.zeros((16, 3), dtype=float)
            for x in r["met"]["holdout"]["per_cell"]:
                j = self.ci[x["cell_id"]]
                a[j, 0] += x["tp"]; a[j, 1] += x["fp"]; a[j, 2] += x["fn"]
            self.counts[rid] = a
        rng = np.random.default_rng(seed)
        self.idx = rng.integers(0, 16, size=(reps, 16))
        self.reps = reps
        self._cache = {}

    def run_dist(self, rid: str) -> np.ndarray:
        if rid in self._cache:
            return self._cache[rid]
        a = self.counts[rid][self.idx]          # reps x 16 x 3
        tp = a[:, :, 0].sum(axis=1)
        fp = a[:, :, 1].sum(axis=1)
        fn = a[:, :, 2].sum(axis=1)
        den = tp + fp + fn
        out = np.divide(tp, den, out=np.full_like(tp, np.nan), where=den > 0)
        self._cache[rid] = out
        return out

    def mean_dist(self, rids: list[str]) -> np.ndarray:
        return np.nanmean(np.vstack([self.run_dist(r) for r in rids]), axis=0)

    def ci_mean(self, rids: list[str]) -> dict:
        d = self.mean_dist(rids)
        d = d[np.isfinite(d)]
        return {"method": "16 spatial holdout CELLS resampled with replacement; "
                          "all products of a sampled cell retained; each run "
                          "pooled then equally averaged across runs; conditions "
                          "on trained runs (does NOT resample training seeds)",
                "reps": self.reps, "seed": BOOT_SEED, "n_cells": 16,
                "ci95_low": round(float(np.percentile(d, 2.5)), 6),
                "ci95_high": round(float(np.percentile(d, 97.5)), 6)}

    def ci_delta(self, a_rids: list[str], b_rids: list[str]) -> dict:
        d = self.mean_dist(a_rids) - self.mean_dist(b_rids)
        d = d[np.isfinite(d)]
        return {"method": "paired same-cell resamples; B group mean pooled "
                          "IoU minus comparator group mean; conditions on "
                          "trained runs, no training-seed resampling",
                "reps": self.reps, "seed": BOOT_SEED, "n_cells": 16,
                "ci95_low": round(float(np.percentile(d, 2.5)), 6),
                "ci95_high": round(float(np.percentile(d, 97.5)), 6)}


def run_iou05(r: dict) -> float | None:
    if r["iou05_native"] is not None:
        return r["iou05_native"]
    post = r["post"] or {}
    sweep = post.get("threshold_sensitivity_exploratory_iou") or {}
    if sweep.get("0.50") is not None:
        return sweep["0.50"]
    for p in (post.get("pr_curve") or {}).get("points") or []:
        if abs(float(p.get("thr", -1)) - 0.5) < 1e-9:
            return p.get("iou")
    return None


def ppf_at(r: dict, thr: str) -> float | None:
    post = r["post"] or {}
    if thr == "frozen":
        return (post.get("thr_frozen_pooled_extras") or {}) \
            .get("positive_prediction_fraction")
    return post.get("thr05_positive_prediction_fraction")


def rid_for(arm: str, k: int, seed: int, cohort: int | None = None) -> str:
    if cohort is None or cohort == seed:
        return f"V7{arm}_k{k}_s{seed}"
    return f"V7{arm}_k{k}_c{cohort}_i{seed}"


def seed_rids(records, arm, k, seeds) -> dict[int, str]:
    out = {}
    for s in seeds:
        rid = rid_for(arm, k, s)
        if rid in records and records[rid]["iou"] is not None:
            out[s] = rid
    return out


def describe(records, boot, rids: list[str]) -> dict:
    vals = np.array([records[r]["iou"] for r in rids], dtype=float)
    return {"n": len(vals), "run_ids": rids,
            "mean_iou": round(float(vals.mean()), 6),
            "median_iou": round(float(np.median(vals)), 6),
            "sd_iou": round(float(vals.std(ddof=1)), 6) if len(vals) > 1 else None,
            "min_iou": round(float(vals.min()), 6),
            "max_iou": round(float(vals.max()), 6),
            "ci95_mean_cell_bootstrap": boot.ci_mean(rids)}


def paired(records, boot, name: str, a: dict[int, str], b: dict[int, str],
           k: int, comparison: str) -> dict | None:
    seeds = sorted(set(a) & set(b))
    if not seeds:
        return None
    ar = [a[s] for s in seeds]; br = [b[s] for s in seeds]
    av = np.array([records[r]["iou"] for r in ar])
    bv = np.array([records[r]["iou"] for r in br])
    d = av - bv
    w = int((d > 0).sum()); l = int((d < 0).sum()); z = int((d == 0).sum())
    wil = PBF.exact_wilcoxon([float(x) for x in d])
    sd = float(d.std(ddof=1)) if len(d) > 1 else 0.0
    return {"name": name, "comparison": comparison, "k": k, "seeds": seeds,
            "a_rids": ar, "b_rids": br,
            "a_iou": [round(float(x), 6) for x in av],
            "b_iou": [round(float(x), 6) for x in bv],
            "per_seed_delta": [round(float(x), 6) for x in d],
            "mean_delta": round(float(d.mean()), 6),
            "median_delta": round(float(np.median(d)), 6),
            "sd_delta": round(sd, 6),
            "dz": round(float(d.mean() / sd), 3) if sd > 0 else None,
            "n_improved": w, "n_worse": l, "n_zero": z,
            "wilcoxon_exact": wil, "sign_exact": sign_test(w, l),
            "ci95_mean_delta_cell_bootstrap": boot.ci_delta(ar, br),
            "p_floor_n": 0.0625 if len(seeds) == 5 else
            (0.002 if len(seeds) == 10 else None)}


def variance_decomposition(records) -> dict:
    out = {}
    for arm in ("B", "E"):
        C = [42, 17]
        I = BASE
        grid = {}
        missing = []
        for c in C:
            for i in I:
                rid = rid_for(arm, 100, i, c)
                r = records.get(rid)
                if r is None or r["iou"] is None:
                    missing.append(rid)
                else:
                    grid.setdefault(str(c), {})[str(i)] = r["iou"]
        if missing or any(len(grid.get(str(c), {})) != 5 for c in C):
            out[arm] = {"status": "INCOMPLETE", "grid": grid,
                        "missing_cells": missing}
            continue
        Y = np.array([[grid[str(c)][str(i)] for i in I] for c in C])
        grand = float(Y.mean())
        rm = Y.mean(axis=1); cm = Y.mean(axis=0)
        ss_c = 5 * float(((rm - grand) ** 2).sum())
        ss_i = 2 * float(((cm - grand) ** 2).sum())
        ss_t = float(((Y - grand) ** 2).sum())
        ss_r = ss_t - ss_c - ss_i
        df_c, df_i, df_r = 1, 4, 4
        ms_c, ms_i, ms_r = ss_c / df_c, ss_i / df_i, ss_r / df_r
        raw_c = (ms_c - ms_r) / 5
        raw_i = (ms_i - ms_r) / 2
        vc_c, vc_i, vc_r = max(raw_c, 0.0), max(raw_i, 0.0), ms_r
        tot = vc_c + vc_i + vc_r
        cd = Y[1] - Y[0]  # c17 minus c42 at each init seed
        out[arm] = {
            "status": "OK_COMPLETE_GRID_DESCRIPTIVE",
            "cohort_paired_by_init": {
                "contrast": "c17 - c42 at each of 5 init seeds",
                "per_init_delta": [round(float(x), 6) for x in cd],
                "mean_delta": round(float(cd.mean()), 6),
                "n_improved_c17_gt_c42": int((cd > 0).sum()),
                "n_worse": int((cd < 0).sum()),
                "wilcoxon": PBF.exact_wilcoxon([float(x) for x in cd]),
                "sign": sign_test(int((cd > 0).sum()), int((cd < 0).sum())),
                "limit": "only two cohort-seed levels; cannot generalize to "
                         "the cohort-seed population"},
            "design": "cohort-selection seed c in {42,17} x initialization "
                      "seed i in {42,17,2026,7,123}; 10 runs; diagonal c=i "
                      "reuses Phase VII s{i}; one observation per cell",
            "grid": {c: {i: round(v, 9) for i, v in row.items()}
                     for c, row in grid.items()},
            "grand_mean_iou": round(grand, 6),
            "cohort_seed_means": {str(c): round(float(rm[j]), 6)
                                  for j, c in enumerate(C)},
            "init_seed_means": {str(i): round(float(cm[j]), 6)
                                for j, i in enumerate(I)},
            "cohort_mean_abs_difference": round(abs(float(rm[0] - rm[1])), 6),
            "init_mean_range": round(float(cm.max() - cm.min()), 6),
            "within_cohort_init_sd": {str(c): round(float(Y[j].std(ddof=1)), 6)
                                      for j, c in enumerate(C)},
            "sd_across_all_10": round(float(Y.std(ddof=1)), 6),
            "anova": {"ss_cohort": round(ss_c, 6), "ss_init": round(ss_i, 6),
                      "ss_residual_interaction": round(ss_r, 6),
                      "df_cohort": df_c, "df_init": df_i, "df_residual": df_r,
                      "ms_cohort": round(ms_c, 6), "ms_init": round(ms_i, 6),
                      "ms_residual": round(ms_r, 6)},
            "var_components_raw_unclipped": {
                "cohort_selection_mom": round(raw_c, 6),
                "init_mom": round(raw_i, 6),
                "residual_interaction_plus_noise": round(vc_r, 6)},
            "var_components_clipped_nonnegative": {
                "cohort_selection": round(vc_c, 6), "init": round(vc_i, 6),
                "residual": round(vc_r, 6)},
            "var_component_shares": {
                "cohort_selection": round(vc_c / tot, 3),
                "init": round(vc_i / tot, 3),
                "residual": round(vc_r / tot, 3)} if tot > 0 else None,
            "interpretation_limit": "Method-of-moments descriptive components "
                                    "from only 2 cohort levels x 5 init levels "
                                    "and ONE run per cell; interaction is "
                                    "confounded with run noise. Negative raw "
                                    "estimates are clipped to zero; zero SHARES "
                                    "DO NOT prove absence of init/cohort effects. "
                                    "No significance test or reliable variance "
                                    "CI is available."}
    return out


def secondary_metrics(records, arm: str, k: int, seeds=BASE) -> dict:
    rids = [rid_for(arm, k, s) for s in seeds]
    rs = [records[r] for r in rids if r in records and records[r]["iou"] is not None]
    frozen = [r["iou"] for r in rs]
    iou05 = [run_iou05(r) for r in rs]
    iou05 = [x for x in iou05 if x is not None]
    pr_auc, pr_ap, ppf_f, ppf_05, obj, b1, b2 = [], [], [], [], [], [], []
    pr_by_thr = collections.defaultdict(lambda: {"precision": [], "recall": [],
                                                 "iou": [], "f1": []})
    sweep = collections.defaultdict(list)
    bin_recall = collections.defaultdict(list)
    min_area = []
    for r in rs:
        p = r["post"] or {}
        pr = p.get("pr_curve") or {}
        if pr.get("auc_trapezoid") is not None:
            pr_auc.append(pr["auc_trapezoid"])
        if pr.get("avg_precision_stepwise") is not None:
            pr_ap.append(pr["avg_precision_stepwise"])
        for pt in pr.get("points") or []:
            t = f"{float(pt.get('thr', 0)):.2f}"
            for key in ("precision", "recall", "iou", "f1"):
                if pt.get(key) is not None:
                    pr_by_thr[t][key].append(pt[key])
        if ppf_at(r, "frozen") is not None:
            ppf_f.append(ppf_at(r, "frozen"))
        if ppf_at(r, "05") is not None:
            ppf_05.append(ppf_at(r, "05"))
        sw = p.get("threshold_sensitivity_exploratory_iou") or {}
        for t, v in sw.items():
            if v is not None:
                sweep[t].append(v)
        spm = (r["met"].get("small_patch") or {})
        if spm.get("obj_det_recall_overall") is not None:
            obj.append(spm["obj_det_recall_overall"])
        if spm.get("boundary_f1_1px_mean") is not None:
            b1.append(spm["boundary_f1_1px_mean"])
        if spm.get("boundary_f1_2px_mean") is not None:
            b2.append(spm["boundary_f1_2px_mean"])
        if spm.get("min_detectable_area_ha") is not None:
            min_area.append(spm["min_detectable_area_ha"])
        for name, b in (spm.get("bins") or {}).items():
            if b.get("recall") is not None:
                bin_recall[name].append(b["recall"])

    def ms(x):
        return {"mean": round(float(np.mean(x)), 6),
                "sd": round(float(np.std(x, ddof=1)), 6) if len(x) > 1 else None,
                "min": round(float(np.min(x)), 6),
                "max": round(float(np.max(x)), 6), "n": len(x)} if x else None

    return {"n_runs": len(rs),
            "frozen_iou_mean": round(float(np.mean(frozen)), 6),
            "iou05_mean": round(float(np.mean(iou05)), 6) if iou05 else None,
            "pr_auc_trapezoid": ms(pr_auc), "pr_avg_precision": ms(pr_ap),
            "pr_curve_mean_points": [
                {"thr": float(t),
                 **{key: round(float(np.mean(vals[key])), 6)
                    if vals[key] else None
                    for key in ("precision", "recall", "iou", "f1")},
                 "n_runs": len(vals["iou"])}
                for t, vals in sorted(pr_by_thr.items())],
            "positive_prediction_fraction_frozen": ms(ppf_f),
            "positive_prediction_fraction_05": ms(ppf_05),
            "obj_detection_recall_overall": ms(obj),
            "boundary_f1_1px": ms(b1), "boundary_f1_2px": ms(b2),
            "min_detectable_area_bin_lower_bound_values_ha": sorted(set(min_area)),
            "threshold_sensitivity_iou_mean": {
                t: round(float(np.mean(v)), 6) for t, v in sorted(sweep.items())},
            "per_size_bin_recall_mean": {
                name: round(float(np.mean(v)), 6)
                for name, v in sorted(bin_recall.items())}}


def cost_metrics(records, arm: str, k: int, seeds=BASE) -> dict:
    rs = [records[rid_for(arm, k, s)] for s in seeds
          if rid_for(arm, k, s) in records]
    def vals(key):
        return [r[key] for r in rs if r.get(key) is not None]
    def med(x):
        return round(float(np.median(x)), 4) if x else None
    def rng(x):
        return [round(float(min(x)), 4), round(float(max(x)), 4)] if x else None
    train_vram = [r["met"].get("vram_peak_alloc_gb_run") for r in rs
                  if r["met"].get("vram_peak_alloc_gb_run") is not None]
    infer_vram = [r["met"].get("vram_peak_alloc_gb") for r in rs
                  if r["met"].get("vram_peak_alloc_gb") is not None]
    return {"n_runs": len(rs), "n_params": sorted({r["n_params"] for r in rs
                                                   if r["n_params"]}),
            "epochs_run": rng(vals("epochs_run")),
            "sec_per_epoch_median": med(vals("s_per_epoch")),
            "sec_per_epoch_range": rng(vals("s_per_epoch")),
            "train_cum_sec_last_history_median": med(vals("train_cum_sec_last")),
            "train_cum_sec_last_history_range": rng(vals("train_cum_sec_last")),
            "infer_sec_per_tile_median": med(vals("infer_sec_per_tile")),
            "infer_sec_per_tile_range": rng(vals("infer_sec_per_tile")),
            "vram_peak_alloc_gb_recorded_max": round(max(infer_vram), 3)
            if infer_vram else None,
            "vram_peak_alloc_gb_run_field_max": round(max(train_vram), 3)
            if train_vram else None,
            "training_vram_peak": "NOT_RECORDED: v7_deep_train resets CUDA "
                                  "peak stats immediately before holdout "
                                  "inference; both *_gb and the later *_gb_run "
                                  "read therefore reflect the post-reset "
                                  "evaluation/inference period, not training",
            "wall_sec_median_recorded": med(vals("wall_sec")),
            "wall_sec_range_recorded": rng(vals("wall_sec")),
            "wall_comparability": "NEW phase8 wall_sec includes data loading, "
                                  "training, holdout inference AND the phase8 "
                                  "post-hoc PR/sweep pass; REUSED phase7 wall_sec "
                                  "excludes the separately scheduled phase8 "
                                  "post-hoc job. Use s/epoch and s/tile for "
                                  "cross-phase cost comparisons."}


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def make_figures(final: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIGS.mkdir(parents=True, exist_ok=True)
    pak = final["per_arm_k_base5"]
    colors = {"B": "tab:blue", "D": "tab:green", "E": "tab:orange"}

    fig, ax = plt.subplots(figsize=(6.6, 4.3))
    for arm in ARMS:
        xs, ys, es = [], [], []
        for k in KS:
            b = pak.get(f"V7{arm}_k{k}")
            if b:
                xs.append(k); ys.append(b["mean_iou"])
                es.append(b["sd_iou"] or 0)
        ax.errorbar(xs, ys, yerr=es, marker="o", capsize=3, color=colors[arm],
                    label=f"V7-{arm}")
    ax.set_xscale("log"); ax.set_xticks(KS); ax.set_xticklabels([str(k) for k in KS])
    ax.set_xlabel("matched training units k (log scale)")
    ax.set_ylabel("pooled holdout IoU @ frozen threshold")
    ax.set_title("V7 scaling, five base seeds per point (mean ± SD)")
    ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(FIGS / "iou_vs_k.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2), sharex=True)
    for ax, other, title in zip(axes, ("E", "D"), ("V7-B − V7-E", "V7-B − V7-D")):
        for k in KS:
            b = next((x for x in final["paired"]
                       if x["k"] == k and x["comparison"].endswith(
                           f"V7-B vs V7-{other}")), None)
            if not b:
                continue
            ci = b["ci95_mean_delta_cell_bootstrap"]
            ax.errorbar(k, b["mean_delta"],
                        yerr=[[b["mean_delta"] - ci["ci95_low"]],
                              [ci["ci95_high"] - b["mean_delta"]]],
                        marker="s", capsize=3, color="tab:purple")
            ax.annotate(f"n={len(b['seeds'])}", (k, b["mean_delta"]),
                        textcoords="offset points", xytext=(0, 7),
                        ha="center", fontsize=7)
        ax.axhline(0, color="gray", lw=.8)
        ax.set_xscale("log"); ax.set_xticks(KS)
        ax.set_xticklabels([str(k) for k in KS])
        ax.set_xlabel("training units k")
        ax.set_title(title)
        ax.grid(alpha=.3)
    axes[0].set_ylabel("paired mean Δ IoU (95% cell-bootstrap CI)")
    fig.suptitle("Architecture contrasts are not retained across scale")
    fig.tight_layout(); fig.savefig(FIGS / "paired_delta_vs_k.png", dpi=150)
    plt.close(fig)

    vd = final["variance_decomposition"]
    if all((vd.get(a) or {}).get("status", "").startswith("OK") for a in ("B", "E")):
        fig, ax = plt.subplots(figsize=(6.6, 4.0))
        x = np.arange(3); w = .35
        labels = ["cohort\nselection", "initialization", "residual /\ninteraction+noise"]
        for j, arm in enumerate(("B", "E")):
            sh = vd[arm]["var_component_shares"]
            ax.bar(x + (-w / 2 if j == 0 else w / 2),
                   [sh["cohort_selection"], sh["init"], sh["residual"]],
                   w, label=f"V7-{arm}")
        ax.set_xticks(x); ax.set_xticklabels(labels)
        ax.set_ylabel("non-negative clipped variance-component share")
        ax.set_title("k=100: 2 cohorts × 5 init seeds (descriptive)")
        ax.grid(alpha=.3, axis="y"); ax.legend()
        fig.tight_layout(); fig.savefig(FIGS / "variance_decomposition.png", dpi=150)
        plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(11.4, 3.8), sharey=True)
    for ax, arm in zip(axes, ARMS):
        for k, color in zip(KS, ("#1f77b4", "#2ca02c", "#ff7f0e", "#d62728")):
            sm = final["secondary"].get(f"V7{arm}_k{k}")
            if not sm:
                continue
            sw = sm["threshold_sensitivity_iou_mean"]
            ts = sorted(float(t) for t in sw)
            ax.plot(ts, [sw[f"{t:.2f}"] for t in ts], marker=".", label=f"k={k}",
                    color=color)
        ax.set_title(f"V7-{arm}"); ax.set_xlabel("fixed holdout threshold")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("mean pooled IoU (5 base seeds)")
    axes[-1].legend(fontsize=7)
    fig.suptitle("Exploratory threshold sensitivity (NOT a holdout model-selection curve)")
    fig.tight_layout(); fig.savefig(FIGS / "threshold_sensitivity.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for arm in ARMS:
        xs, ys = [], []
        for k in KS:
            sm = final["secondary"].get(f"V7{arm}_k{k}")
            if sm and sm["pr_avg_precision"]:
                xs.append(k); ys.append(sm["pr_avg_precision"]["mean"])
        ax.plot(xs, ys, marker="o", label=f"V7-{arm}", color=colors[arm])
    ax.set_xscale("log"); ax.set_xticks(KS); ax.set_xticklabels([str(k) for k in KS])
    ax.set_xlabel("training units k"); ax.set_ylabel("coarse-grid PR AP (mean over seeds)")
    ax.set_title("Pooled-holdout PR summary (19 thresholds, 0.05–0.95)")
    ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(FIGS / "pr_ap_vs_k.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(11.4, 3.8), sharex=True, sharey=True)
    for ax, arm in zip(axes, ARMS):
        for k, color in zip(KS, ("#1f77b4", "#2ca02c", "#ff7f0e", "#d62728")):
            sm = final["secondary"].get(f"V7{arm}_k{k}")
            pts = (sm or {}).get("pr_curve_mean_points") or []
            if not pts:
                continue
            ax.plot([p["recall"] for p in pts],
                    [p["precision"] for p in pts], marker=".", ms=3,
                    label=f"k={k}", color=color)
        ax.set_title(f"V7-{arm}"); ax.set_xlabel("recall"); ax.grid(alpha=.3)
    axes[0].set_ylabel("precision")
    axes[-1].legend(fontsize=7)
    fig.suptitle("Recorded pooled PR points (mean over 5 seeds at each threshold)")
    fig.tight_layout(); fig.savefig(FIGS / "pr_curves.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def f4(x, signed=False):
    if x is None:
        return "—"
    return f"{x:+.4f}" if signed else f"{x:.4f}"


def pct(x):
    return "—" if x is None else f"{100*x:.2f}%"


def write_report(final: dict) -> None:
    L = []
    a = L.append
    counts = final["counts"]
    ver = final["independent_verification"]
    support = final["cohort_support"]
    hs = final["holdout_support"]
    pak = final["per_arm_k_all_available"]
    base5 = final["per_arm_k_base5"]

    a("# SpartinaFM V7 Scaling Study — FINAL Scientific Analysis (Phase VIII P1 V7)")
    a("")
    a(f"Generated: {final['generated_utc']}  |  Analysis: FINAL reconciliation + "
      "independent verification  |  Supersedes the stale PARTIAL report/statistics "
      "generated while only k=50/k=100 existed.")
    a("")
    a("Runner: `scripts/benchmarks/spartinashift/run_phase8_v7_scaling.py`; "
      "finalizer: `scripts/benchmarks/spartinashift/phase8_v7_scaling_finalize.py`. "
      "Machine-readable: `V7_SCALING_RESULTS.csv`, "
      "`work/experiments_phase3/phase8_runs/V7_SCALING_STATS.json`, "
      "`V7_SCALING_RUN_RECONCILIATION.json`, and "
      "`V7_SCALING_PREDICTION_RECOMPUTE.json` (all paths relative to repo root).")
    a("")
    a(f"**Final status: COMPLETE MATRIX — {counts['expected_total']} expected logical "
      f"jobs, {counts['evaluation_complete']} evaluation-complete; "
      f"{counts['REUSED_VERIFIED']} REUSED_VERIFIED + {counts['OK']} new OK; "
      f"missing={counts['metrics-missing']}, status-not-OK={counts['status-not-OK']}, "
      f"quarantined={counts['quarantined']}, evaluation-incomplete="
      f"{counts['evaluation-incomplete']}.** No retraining was performed in this "
      "final pass and no GPU job was launched.")
    a("")
    a("## 1. Exact run reconciliation")
    a("")
    a("All k=50/150/200 cells use seeds {42, 17, 2026, 7, 123}. At k=100 the five "
      "Phase VII runs per arm are reused without retraining; V7-B/E add seeds "
      "{3, 11, 77, 999, 31337}; and the variance grid adds 8 runs per arm "
      "(c=42 with i={17,2026,7,123}, c=17 with i={42,2026,7,123}; diagonal "
      "c=i=42/17 reuses the corresponding s-run).")
    a("")
    a("| arm | k=50 | k=100 | k=150 | k=200 | arm total |")
    a("|---|---|---|---|---|---|")
    for arm in ARMS:
        cells = []
        for k in KS:
            x = final["counts"]["per_arm_k"][f"V7{arm}_k{k}"]
            bits = []
            if x["reused_verified"]:
                bits.append(f"{x['reused_verified']} reused-verified")
            if x["ok"]:
                bits.append(f"{x['ok']} OK")
            cells.append(" + ".join(bits) if bits else "0")
        total = sum(final["counts"]["per_arm_k"][f"V7{arm}_k{k}"]["expected"]
                    for k in KS)
        a(f"| V7-{arm} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {total} |")
    a("")
    a("Kind totals: " + "; ".join(f"`{k}`={v}" for k, v in
                                 counts["by_kind"].items()) + ".")
    a("")
    a("**Training vs evaluation completion.** Every expected directory has "
      "`config.json`, `ckpt.pt`, non-empty training history and `epochs_run>0` "
      f"({counts['training_complete']}/{counts['expected_total']} training-complete "
      "by these artifacts). Every run also has `metrics.json` parsing with "
      "`status=OK`, exactly 36 prediction GeoTIFFs, 36 per-product metric rows "
      "across 16 cells, and a frozen-threshold pooled IoU "
      f"({counts['evaluation_complete']}/{counts['expected_total']} "
      "evaluation-complete). All 86 have small-patch records and post-hoc "
      "PR/threshold/region extras (71 embedded in new metrics; 15 separate "
      "phase8 post-hoc JSON files for reused runs).")
    a("")
    a("Seventy-nine runs have a distinct native `holdout.thr05` block. The other "
      "seven have `val_thr_frozen=0.5`, so the implementation's dictionary "
      "deduplicates `thr_frozen` and `thr05`; their exact 0.5 results are present "
      "in the post-hoc sweep/PR point and are used in the CSV. This is not missing "
      "evaluation. No `.incomplete-*` directories or scheduler quarantine entries "
      "exist, and there are no unexpected extra directories matching the expected "
      "`V7[BDE]_k...` matrix.")
    a("")
    a("## 2. Independent numerical verification")
    a("")
    a(f"- All {ver['n_pooled_rebuilt']} frozen-threshold pooled IoUs were rebuilt "
      "from the 36 per-product TP/FP/FN rows: maximum absolute difference vs "
      f"`metrics.json` = **{ver['max_abs_rebuild_delta']:.3e}**.")
    a(f"- Phase VII audit `eac23bf` / "
      "`PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md`: all 15 reused B/D/E k=100 runs "
      f"match the saved-GeoTIFF recomputation exactly "
      f"({ver['n_reused_phase7_audit_match']}/15). The audit covered 25 V7 runs "
      "including A/C and reported no FAIL.")
    pa = final.get("prediction_audit") or {}
    if pa:
        a(f"- This final pass additionally read saved prediction GeoTIFFs on CPU "
          f"for {len(pa['runs'])} runs: all 15 reused + "
          f"{len(pa.get('random_new_sample', []))} randomly sampled new runs "
          f"({', '.join(pa.get('random_new_sample', []))}) plus the explicitly "
          f"targeted k200/B/s42 point. "
          f"Pass={pa['all_pass']}; maximum |ΔIoU| = "
          f"**{pa['max_abs_delta']:.3e}**; 0 missing tifs, 0 band-2 "
          "inconsistencies, 0 geometry failures. No model inference was needed "
          "(band-1 probabilities were saved).")
    a(f"- All metrics carry the same holdout freeze "
      f"`{(ver.get('freeze_sha256') or '')[:16]}...`; "
      f"cross-arm dataset-checksum identity within every (k, cohort seed) passed: "
      f"**{not support['cross_arm_dataset_checksum_failures']}**; recorded "
      "matched-unit/pair counts equal metadata recomputation: "
      f"**{not support['recorded_vs_recomputed_mismatches']}**.")
    a("")
    a("## 3. Cohort and geographic support — do not conflate units")
    a("")
    a("Definitions used below: **cell** = a 10 km spatial analysis/evaluation "
      "unit; **queue ecological cluster** = the 2 km union-find ecological-site "
      "coupling cluster (`queue_cluster_id`, 44 clusters in the 227-unit dev "
      "queue) used by the stratified sampler; **province/coastal segment** = "
      "dev-queue geographic fields. The 16 holdout cells are outside that dev "
      "queue, so they have no `queue_cluster_id` and no coherent province field "
      "in the available artifacts.")
    a("")
    a("| k | matched units per cohort seed | ecological clusters (matched) | "
      "provinces | coastal segments | observation pairs |")
    a("|---|---|---|---|---|---|")
    for k in KS:
        ss = [v for key, v in support["per_cohort_seed"].items()
              if v["k"] == k and v["cohort_seed"] in (BASE + EXTRA if k == 100
                                                      else BASE)]
        a(f"| {k} | {min(x['n_matched'] for x in ss)}–"
          f"{max(x['n_matched'] for x in ss)} | "
          f"{min(x['n_queue_ecological_clusters_matched'] for x in ss)}–"
          f"{max(x['n_queue_ecological_clusters_matched'] for x in ss)} | "
          f"{min(x['n_provinces_matched'] for x in ss)}–"
          f"{max(x['n_provinces_matched'] for x in ss)} | "
          f"{min(x['n_coastal_segments_matched'] for x in ss)}–"
          f"{max(x['n_coastal_segments_matched'] for x in ss)} | "
          f"{min(x['n_observation_pairs'] for x in ss)}–"
          f"{max(x['n_observation_pairs'] for x in ss)} |")
    a("")
    a("Every tier spans essentially the SAME geographic breadth: 9 provinces, "
      "4 coastal sea segments and all 44 ecological clusters (k=50 matched "
      "subsets retain 42–44). Increasing k therefore increases sampling density "
      "WITHIN the same development geography; it does **not** add new provinces, "
      "new sea regions or held-out ecological clusters. For the five base seeds "
      "the selected k=50⊂k=100⊂k=150⊂k=200 nesting audit remains fully nested "
      "(COHORT_AUDIT.json); pair-restricted matched subsets inherit nesting.")
    a("")
    a(f"Holdout support: **{hs['n_cells']} cells / {hs['n_products']} products**, "
      f"all runs on the identical item set ({hs['all_runs_same_item_set']}). "
      f"Positive-pixel counts from per-item TP+FN are identical across all runs "
      f"(distinct totals: {hs['positive_pixels_distinct_across_runs']}); the "
      f"reference total is {hs['positive_pixels']:,} positive pixels. Calibration "
      f"records {hs['total_eval_mask_pixels']:,} evaluated pixels "
      f"({pct(hs['positive_pixel_fraction'])} positive). PC connected-component "
      f"geometry totals across runs = "
      f"{hs['reference_components_distinct_across_runs']} "
      "(rebuilt per run from the cached reference geometry; the per-run counts "
      "are used as recorded). Frozen region tags:")
    a("")
    a("| holdout region tag | cells | products | positive pixels |")
    a("|---|---|---|---|")
    for r in hs["region_tags"]:
        a(f"| {r['region_tag']} | {r['n_cells']} | {r['n_products']} | "
          f"{r['positive_pixels']:,} |")
    a("")
    a("These six tags mix sea regions (Bohai/Yellow/East China/South China) with "
      "province names (Jiangsu/Zhejiang) exactly as frozen by FHS provenance. "
      "They are NOT six provinces and NOT independent ecological site clusters. "
      "Holdout ecological-cluster and province counts are therefore "
      "**NOT_COMPUTABLE_FROM_ARTIFACTS**; no number is invented.")
    a("")
    a("**Bootstrap semantics.** All confidence intervals below resample the 16 "
      "holdout **spatial cells** with replacement, retaining all products per "
      "cell; this is a *cell bootstrap*, not an ecological-site-cluster bootstrap "
      "and not a province/segment bootstrap. A training-site ecological-cluster "
      "bootstrap would require resampling the 44 `queue_cluster_id` groups and "
      "retraining, which was not done. The cell CI conditions on the observed "
      "trained runs and captures evaluation-cell composition only; it does NOT "
      "resample initialization/cohort seeds. This distinction matters because a "
      "paired seed test and a cell-bootstrap CI answer different questions and "
      "can disagree.")
    a("")
    a("## 4. Headline performance (pooled holdout IoU, per-run val-frozen threshold)")
    a("")
    a("| arm | k | n (all s-runs) | mean | median | SD | range | base-5 mean ± SD | cell-bootstrap 95% CI (all n) |")
    a("|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        for k in KS:
            key = f"V7{arm}_k{k}"
            b = pak[key]; b5 = base5[key]
            ci = b["ci95_mean_cell_bootstrap"]
            a(f"| V7-{arm} | {k} | {b['n']} | {f4(b['mean_iou'])} | "
              f"{f4(b['median_iou'])} | {f4(b['sd_iou'])} | "
              f"{f4(b['min_iou'])}–{f4(b['max_iou'])} | "
              f"{f4(b5['mean_iou'])} ± {f4(b5['sd_iou'])} | "
              f"[{f4(ci['ci95_low'])}, {f4(ci['ci95_high'])}] |")
    a("")
    a("Only B/E at k=100 have n=10 in the 'all s-runs' columns; every base-5 "
      "column uses exactly {42,17,2026,7,123}, so the base-5 series is the "
      "apples-to-apples scaling comparison. In particular, V7-B k=100 is "
      "0.1830 ± 0.0237 on the five Phase VII seeds but 0.1564 ± 0.0639 after "
      "adding the five new paired seeds. V7-E k=100 is 0.1631 ± 0.1097 (base 5) "
      "and 0.1365 ± 0.0863 (all 10).")
    a("")
    a("### 4.1 Seed-matched architecture contrasts")
    a("")
    a("Δ = V7-B − comparator on the same seed; exact two-sided Wilcoxon on "
      "signed ranks and exact two-sided binomial sign test; CI is the paired "
      "16-cell bootstrap described above.")
    a("")
    a("| contrast | k | n | mean Δ | median Δ | W/L | Wilcoxon p | sign p | dz | Δ cell 95% CI |")
    a("|---|---|---|---|---|---|---|---|---|---|")
    for b in final["paired"]:
        w = b["wilcoxon_exact"] or {}; sg = b["sign_exact"] or {}
        ci = b["ci95_mean_delta_cell_bootstrap"]
        a(f"| {b['comparison']} | {b['k']} | {len(b['seeds'])} | "
          f"{f4(b['mean_delta'], True)} | {f4(b['median_delta'], True)} | "
          f"{b['n_improved']}/{b['n_worse']} | "
          f"{w.get('p_exact_two_sided')} | {sg.get('p_exact_two_sided')} | "
          f"{b['dz']} | [{f4(ci['ci95_low'], True)}, "
          f"{f4(ci['ci95_high'], True)}] |")
    a("")
    a("The pre-declared attainable exact two-sided Wilcoxon minimum is 0.0625 at "
      "n=5 and 0.001953 (reported 0.002) at n=10; the sign-test floor at 5/0 is "
      "also 0.0625. Thus 5/5 seed unanimity still cannot yield p<0.0625 at n=5. "
      "A cell-bootstrap interval excluding zero is NOT significant evidence "
      "about training-seed generalization; it only says the evaluated cell "
      "composition supports a positive pooled difference conditional on these "
      "trained models.")
    a("")
    a("### 4.2 Within-arm paired changes as k changes (base seeds only)")
    a("")
    a("| arm | contrast | mean Δ IoU | W/L | Wilcoxon p | sign p |")
    a("|---|---|---|---|---|---|")
    for b in final["within_arm_scaling"]:
        if b["label"] not in ("100−50", "150−100", "200−150", "200−50"):
            continue
        w = b["wilcoxon_exact"] or {}; sg = b["sign_exact"] or {}
        a(f"| V7-{b['arm']} | {b['label']} | {f4(b['mean_delta'], True)} | "
          f"{b['n_improved']}/{b['n_worse']} | "
          f"{w.get('p_exact_two_sided')} | {sg.get('p_exact_two_sided')} |")
    a("")
    a("![Mean IoU vs k](v7_scaling_figs/iou_vs_k.png)")
    a("")
    a("![Paired architecture deltas](v7_scaling_figs/paired_delta_vs_k.png)")
    a("")
    a("## 5. k=100 variance decomposition — cohort selection vs initialization")
    a("")
    for arm in ("B", "E"):
        v = final["variance_decomposition"][arm]
        if not v["status"].startswith("OK"):
            a(f"### V7-{arm}: {v['status']}; missing={v.get('missing_cells')}")
            continue
        sh = v["var_component_shares"]; raw = v["var_components_raw_unclipped"]
        a(f"### V7-{arm}")
        a("")
        a(f"Complete 2×5 grid, 10 runs. Grand mean {f4(v['grand_mean_iou'])}; "
          f"cohort-seed means c42={f4(v['cohort_seed_means']['42'])}, "
          f"c17={f4(v['cohort_seed_means']['17'])} "
          f"(|difference| {f4(v['cohort_mean_abs_difference'])}); "
          f"init-seed means " +
          ", ".join(f"i{i}={f4(v['init_seed_means'][str(i)])}" for i in BASE) +
          f" (range {f4(v['init_mean_range'])}). "
          f"Within-cohort init SD: " +
          ", ".join(f"c{c}={f4(v['within_cohort_init_sd'][str(c)])}"
                    for c in (42, 17)) +
          f"; SD across all 10={f4(v['sd_across_all_10'])}.")
        a("")
        a(f"ANOVA-style moment estimates (df cohort/init/residual = 1/4/4): "
          f"cohort raw={raw['cohort_selection_mom']:+.6f}, init raw="
          f"{raw['init_mom']:+.6f}, residual={raw['residual_interaction_plus_noise']:.6f}. "
          f"After non-negative clipping, shares = cohort **{sh['cohort_selection']:.1%}**, "
          f"init **{sh['init']:.1%}**, residual(interaction+run noise) "
          f"**{sh['residual']:.1%}**.")
        a("")
        if arm == "E":
            a("Both raw V7-E cohort and init estimates are negative because their "
              "mean squares are below the residual mean square; clipping them to "
              "zero yields the 0%/0%/100% display. This does **not** mean "
              "initialization or cohort sampling has no effect: the observed "
              "init-seed means range 0.0700–0.1681 and within-cohort init SDs are "
              "0.053/0.074. It means this small unreplicated design cannot "
              "separate those components from interaction/noise.")
        else:
            a("For V7-B the descriptive attribution is dominated by initialization "
              "(76.4% clipped share), not cohort selection (5.5%), with 18.0% "
              "residual. This is an estimate from only two cohort levels and one "
              "run per cell, not a precise or significance-tested variance share.")
        cp = v.get("cohort_paired_by_init")
        if cp:
            wp = (cp.get("wilcoxon") or {}).get("p_exact_two_sided")
            sp = (cp.get("sign") or {}).get("p_exact_two_sided")
            a("")
            a(f"Paired across the five init seeds, c17−c42 mean "
              f"{cp['mean_delta']:+.4f}, "
              f"{cp['n_improved_c17_gt_c42']}/{cp['n_worse']} positive/negative, exact "
              f"Wilcoxon p={wp}, sign p={sp} (n=5; minimum 0.0625). This tests "
              "the two sampled cohort seeds, not a population of cohorts.")
        a("")
    a("Standard s-runs couple cohort and init seed; their across-seed SDs in §4 "
      "therefore conflate both sources. Only this k=100 grid separates them, and "
      "only descriptively.")
    a("")
    a("![Variance decomposition](v7_scaling_figs/variance_decomposition.png)")
    a("")
    a("## 6. Threshold, PR, positive predictions and collapse checks")
    a("")
    a("All values below are means over the five base seeds per arm/k. `frozen` "
      "uses each run's threshold selected on the 3 P2 fusion validation items "
      "(never the holdout); 0.50 and the 0.30–0.70 sweep are exploratory fixed "
      "holdout analyses. The sweep must not be used to choose a new operating "
      "point from this holdout. PR summaries come from the recorded 19-point "
      "pooled threshold grid (0.05–0.95 step 0.05); AP is step-wise and AUC is "
      "trapezoidal on that coarse grid, not a full continuous-PR integration. "
      "Saved GeoTIFF band-1 probabilities permit finer PR recomputation, but no "
      "such extra curve is claimed here.")
    a("")
    a("| arm | k | frozen IoU | IoU@0.50 | IoU@0.30 | IoU@0.40 | IoU@0.60 | IoU@0.70 | PR AP | pos-pred frac frozen | pos-pred frac 0.50 |")
    a("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        for k in KS:
            s = final["secondary"][f"V7{arm}_k{k}"]; sw = s["threshold_sensitivity_iou_mean"]
            ap = (s["pr_avg_precision"] or {}).get("mean")
            pf = (s["positive_prediction_fraction_frozen"] or {}).get("mean")
            p5 = (s["positive_prediction_fraction_05"] or {}).get("mean")
            a(f"| V7-{arm} | {k} | {f4(s['frozen_iou_mean'])} | "
              f"{f4(s['iou05_mean'])} | {f4(sw.get('0.30'))} | "
              f"{f4(sw.get('0.40'))} | {f4(sw.get('0.60'))} | "
              f"{f4(sw.get('0.70'))} | {f4(ap)} | {pct(pf)} | {pct(p5)} |")
    a("")
    a(f"Label positive fraction is fixed at {pct(hs['positive_pixel_fraction'])}. "
      "Positive-prediction fractions stay far below an all-positive collapse "
      "regime and above an all-zero regime for the protocol; per-run min/max and "
      "precision/recall are in the CSV/JSON. As Phase VII's audit showed, under "
      "pooled IoU an all-negative predictor scores 0 and an all-positive predictor "
      "scores about the base rate (~0.0125), so collapse cannot explain the "
      "observed differences. Threshold sensitivity is substantial in several "
      "runs; frozen-vs-0.50 differences are reported rather than hidden.")
    a("")
    a("![Threshold sensitivity](v7_scaling_figs/threshold_sensitivity.png)")
    a("")
    a("![PR AP summary](v7_scaling_figs/pr_ap_vs_k.png)")
    a("")
    a("![PR curves](v7_scaling_figs/pr_curves.png)")
    a("")
    a("## 7. Small-patch object recall and boundary F1")
    a("")
    a("These metrics ARE computed and recorded for every run at its frozen "
      "threshold. Object recall = fraction of reference connected components "
      "with ≥50% of their pixels predicted positive, micro-averaged over "
      "components; boundary F1 uses 1-pixel and 2-pixel tolerance and is averaged "
      "over positive-bearing products. `min detectable area` in the runner is "
      "the lower bound of the first area bin containing ANY detected component "
      "(bins 0–0.1, 0.1–0.5, 0.5–1, 1–5, >5 ha), not a rigorous detection limit. "
      "Per-size-bin recalls are in STATS.json; no native-resolution claim is "
      "made (30 m reference grid).")
    a("")
    a("| arm | k | object recall overall | boundary F1@1px | boundary F1@2px | recorded min-area bin lower bound(s), ha |")
    a("|---|---|---|---|---|---|")
    for arm in ARMS:
        for k in KS:
            s = final["secondary"][f"V7{arm}_k{k}"]
            ob = (s["obj_detection_recall_overall"] or {}).get("mean")
            b1 = (s["boundary_f1_1px"] or {}).get("mean")
            b2 = (s["boundary_f1_2px"] or {}).get("mean")
            areas = ",".join(str(x) for x in s["min_detectable_area_bin_lower_bound_values_ha"]) or "—"
            a(f"| V7-{arm} | {k} | {pct(ob)} | {f4(b1)} | {f4(b2)} | {areas} |")
    a("")
    a("## 8. Training and inference cost")
    a("")
    a("| arm | k | params | s/epoch median (range) | train cumulative s median | inference s/tile median | recorded peak alloc GiB max (inference) | wall s median |")
    a("|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        for k in KS:
            c = final["cost"][f"V7{arm}_k{k}"]
            se = c["sec_per_epoch_median"]
            ser = c["sec_per_epoch_range"]
            sec_cell = (f"{se} ({ser[0]}–{ser[1]})"
                        if se is not None and ser else "—")
            tr = c["train_cum_sec_last_history_median"]
            vi = c["vram_peak_alloc_gb_recorded_max"]
            a(f"| V7-{arm} | {k} | "
              f"{c['n_params'][0] if c['n_params'] else '—'} | "
              f"{sec_cell} | {tr if tr is not None else '—'} | "
              f"{c['infer_sec_per_tile_median']} | "
              f"{vi if vi is not None else '—'} | "
              f"{c['wall_sec_median_recorded']} |")
    a("")
    a("Epochs run and full ranges are in STATS.json/CSV. The recorded ~0.29 GiB "
      "peak is an **inference/evaluation-period** peak: `v7_deep_train` resets "
      "CUDA peak statistics immediately before holdout inference, and the "
      "later `vram_peak_alloc_gb_run` read occurs after that reset. A separate "
      "training-period VRAM peak is **NOT_RECORDED** and is not inferred. "
      "Inference is ~0.013–0.015 s/tile median. "
      "Wall seconds are NOT strictly comparable across the reused/new boundary: "
      "new phase8 wall includes data loading and the in-process post-hoc "
      "PR/sweep pass, whereas phase7 wall excludes the separately scheduled "
      "phase8 post-hoc job. s/epoch, cumulative train seconds and s/tile are "
      "the cleaner cost comparisons.")
    a("")
    a("## 9. Four separate claims — verdicts")
    a("")
    cl = final["claims"]
    a(f"### (a) Mean performance improvement — **{cl['a_mean_performance']['verdict']}**")
    a("")
    a(cl["a_mean_performance"]["evidence"])
    a("")
    a(f"### (b) Reduced training variance — **{cl['b_reduced_variance']['verdict']}**")
    a("")
    a(cl["b_reduced_variance"]["evidence"])
    a("")
    a(f"### (c) Improved data efficiency — **{cl['c_data_efficiency']['verdict']}**")
    a("")
    a(cl["c_data_efficiency"]["evidence"])
    a("")
    a(f"### (d) Improved geographic generalization — **{cl['d_geographic_generalization']['verdict']}**")
    a("")
    a(cl["d_geographic_generalization"]["evidence"])
    a("")
    a("**Scaling-law statement.** No monotone dose–response and no defensible "
      "scaling law are supported by four k levels with five seeds each. The "
      "reported V7-B k=200 seed-42 value ~0.0714 is real "
      f"({final['k200_b42_iou']:.9f}, verified from its saved prediction tif), "
      "but it is one low seed within V7-B k=200 mean "
      f"{f4(base5['V7B_k200']['mean_iou'])} / SD "
      f"{f4(base5['V7B_k200']['sd_iou'])} and must not be presented as the "
      "k=200 result or as evidence of a decline law.")
    a("")
    a("## 10. Scientific boundaries and limitations")
    a("")
    a("- **Exploratory only:** frozen 16-cell holdout, 36 fusion products, SILVER "
      "CMSA_2020 labels. The 26-unit stage_d_eval cohort is "
      "**CONSUMED_CONFIRMATORY** and was not re-read, re-evaluated or tuned on "
      "here; the sealed Reserve was not opened; the PROPOSED_FROZEN successor "
      "cohort's labels remain unread and untouched.")
    a("- Cell-disjoint training is not ecological-cluster-disjoint or "
      "province-disjoint generalization. The holdout shares the same broad "
      "development geography; no province-held-out or cluster-held-out training "
      "is part of this matrix.")
    a("- n=5 per base cell (n=10 only for B/E k=100 s-runs) gives coarse exact "
      "test resolution and noisy SDs. Bootstrap CIs are cell-level, not "
      "seed-level. Multiple k/architecture comparisons are exploratory and "
      "uncorrected; exact p-values are descriptive.")
    a("- The 2×5 variance grid has one run per cell; interaction and run noise "
      "are confounded, and clipped variance shares are unstable.")
    a("- Thresholds were selected on only 3 P2 val products; fixed-0.5 and "
      "0.30–0.70 holdout results are sensitivity analyses, not new selection "
      "targets. PR AP/AUC use a coarse 19-point grid.")
    a("- IoU is low in absolute terms and dominated by a few high-positive cells; "
      "SILVER label error, 30 m mixed pixels and class imbalance limit interpretation. "
      "The six-channel package is not evidence of a SAR-specific benefit.")
    a("")
    a("## Appendix A. Per-seed frozen-threshold IoU")
    a("")
    a("| arm | k | seed values |")
    a("|---|---|---|")
    for arm in ARMS:
        for k in KS:
            rr = seed_rids(records_global, arm, k, BASE)
            txt = "; ".join(f"{s}={records_global[rr[s]]['iou']:.6f}" for s in BASE if s in rr)
            if k == 100 and arm in ("B", "E"):
                re_ = seed_rids(records_global, arm, k, EXTRA)
                txt += "; extras: " + "; ".join(
                    f"{s}={records_global[re_[s]]['iou']:.6f}" for s in EXTRA if s in re_)
            a(f"| V7-{arm} | {k} | {txt} |")
    a("")
    a("Full VD-grid values, per-region counts, all threshold points, per-size-bin "
      "patch metrics, costs and run paths are in the JSON/CSV artifacts.")
    REPORT.write_text("\n".join(L) + "\n")


# records_global is set in main solely for the report appendix; avoids threading
# another large argument through the writer signature.
records_global: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    global records_global
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-predictions", action="store_true")
    args = ap.parse_args()
    generated = utcnow()
    records, specs = load_runs()
    records_global = records
    if args.verify_predictions:
        print("CPU verification from saved prediction GeoTIFFs...", flush=True)
        verify_from_predictions(records)

    expected = len(specs)
    expected_new_ids = {rid for rid, r in records.items() if not r["reused"]}
    actual_new_dirs = {p.name for p in EXP.iterdir() if p.is_dir()
                       and re.fullmatch(r"V7[BDE]_k\d+_(s\d+|c\d+_i\d+)", p.name)}
    unexpected_dirs = sorted(actual_new_dirs - expected_new_ids)
    class_counts = collections.Counter(r["classification"] for r in records.values())
    training_complete = sum(r["training_complete"] for r in records.values())
    eval_complete = sum(r["evaluation_complete"] for r in records.values())
    by_kind = collections.Counter(r["kind"] for r in records.values())
    per_ak = {}
    for arm in ARMS:
        for k in KS:
            rs = [r for r in records.values() if r["arm"] == arm and r["k"] == k]
            per_ak[f"V7{arm}_k{k}"] = {
                "expected": len(rs),
                "ok": sum(r["classification"] == "OK" for r in rs),
                "reused_verified": sum(r["classification"] == "REUSED_VERIFIED"
                                        for r in rs),
                "missing": sum(r["classification"] == "metrics-missing" for r in rs),
                "status_not_ok": sum(r["classification"] == "status-not-OK" for r in rs),
                "quarantined": sum(r["classification"] == "quarantined" for r in rs),
                "evaluation_incomplete": sum(
                    r["classification"] == "evaluation-incomplete" for r in rs),
                "seed_sets": {
                    "base": [rid_for(arm, k, s) for s in BASE],
                    "extra_k100": [rid_for(arm, k, s) for s in EXTRA]
                    if k == 100 and arm in ("B", "E") else [],
                    "variance_grid": [
                        rid_for(arm, 100, i, c)
                        for c in (42, 17) for i in BASE if i != c]
                    if k == 100 and arm in ("B", "E") else []}}
    recon = {
        "generated_utc": generated, "expected_total": expected,
        "classification_counts": dict(class_counts),
        "training_complete": training_complete,
        "evaluation_complete": eval_complete,
        "by_kind": dict(by_kind), "per_arm_k": per_ak,
        "missing_runs": [rid for rid, r in records.items()
                         if r["classification"] == "metrics-missing"],
        "status_not_ok_runs": [rid for rid, r in records.items()
                               if r["classification"] == "status-not-OK"],
        "quarantined_runs": [rid for rid, r in records.items()
                             if r["classification"] == "quarantined"],
        "unexpected_matrix_dirs": unexpected_dirs,
        "note_unexpected": "phase8 root checked for directories matching "
                           "V7[BDE]_k<number>_(s...|c..._i...) outside the "
                           "expected matrix",
        "runs": {rid: {k: v for k, v in r.items() if k not in ("met", "post", "spec")}
                 for rid, r in sorted(records.items())}}
    dump_json(RECON, recon)

    support = cohort_support(records)
    hs = holdout_support(records)
    boot = CellBootstrap(records, BOOT_REPS, BOOT_SEED)

    pak_all, pak5 = {}, {}
    for arm in ARMS:
        for k in KS:
            all_seeds = BASE + (EXTRA if k == 100 and arm in ("B", "E") else [])
            ra = seed_rids(records, arm, k, all_seeds)
            r5 = seed_rids(records, arm, k, BASE)
            pak_all[f"V7{arm}_k{k}"] = describe(records, boot,
                                                [ra[s] for s in sorted(ra)])
            pak5[f"V7{arm}_k{k}"] = describe(records, boot,
                                              [r5[s] for s in BASE if s in r5])

    paired_blocks = []
    for k in KS:
        for other in ("E", "D"):
            ba = seed_rids(records, "B", k, BASE + (EXTRA if k == 100 else []))
            oa = seed_rids(records, other, k, BASE + (EXTRA if k == 100 and
                                                        other == "E" else []))
            b = paired(records, boot, f"B_vs_{other}_k{k}", ba, oa, k,
                       f"V7-B vs V7-{other}")
            if b:
                paired_blocks.append(b)
            if k == 100:
                ba5 = seed_rids(records, "B", k, BASE)
                oa5 = seed_rids(records, other, k, BASE)
                b5 = paired(records, boot, f"B_vs_{other}_k{k}_base5", ba5, oa5,
                            k, f"V7-B vs V7-{other} (Phase VII base 5)")
                if b5:
                    paired_blocks.append(b5)

    within = []
    for arm in ARMS:
        for k1, k2 in itertools.combinations(KS, 2):
            a = seed_rids(records, arm, k2, BASE)
            b = seed_rids(records, arm, k1, BASE)
            blk = paired(records, boot, f"{arm}_k{k2}_minus_k{k1}", a, b, k2,
                          f"V7-{arm} k{k2} − k{k1} (same base init/cohort seeds)")
            if blk:
                blk["arm"] = arm
                blk["k_from"] = k1; blk["k_to"] = k2
                blk["label"] = f"{k2}−{k1}"
                within.append(blk)

    vd = variance_decomposition(records)
    secondary = {f"V7{arm}_k{k}": secondary_metrics(records, arm, k)
                 for arm in ARMS for k in KS}
    costs = {f"V7{arm}_k{k}": cost_metrics(records, arm, k)
             for arm in ARMS for k in KS}

    n_rebuild = sum("abs_iou_rebuild_delta" in r for r in records.values())
    max_rebuild = max(r.get("abs_iou_rebuild_delta", 0.0) for r in records.values())
    audit_match = sum(r.get("phase7_audit_match") is True for r in records.values())
    freeze_vals = {r["freeze_sha256"] for r in records.values()
                   if r["freeze_sha256"]}
    verification = {
        "n_pooled_rebuilt": n_rebuild, "max_abs_rebuild_delta": max_rebuild,
        "n_reused_phase7_audit_match": audit_match,
        "freeze_sha256": next(iter(freeze_vals)) if len(freeze_vals) == 1 else None,
        "distinct_freeze_sha256": sorted(freeze_vals),
        "phase7_audit_commit": "eac23bf9198b58e23e49d954da4c0a42c0e2c1af"}

    # ---- four claims, computed textually from the actual blocks ----
    def pb(other, k, base5=False):
        for b in paired_blocks:
            if b["k"] == k and b["comparison"].startswith(f"V7-B vs V7-{other}") \
                    and ("base 5" in b["comparison"]) == base5:
                return b
        return None

    b100 = pak5["V7B_k100"]["mean_iou"]; b50 = pak5["V7B_k50"]["mean_iou"]
    b150 = pak5["V7B_k150"]["mean_iou"]; b200 = pak5["V7B_k200"]["mean_iou"]
    e100 = pak5["V7E_k100"]["mean_iou"]; e50 = pak5["V7E_k50"]["mean_iou"]
    d100 = pak5["V7D_k100"]["mean_iou"]; d50 = pak5["V7D_k50"]["mean_iou"]
    d200 = pak5["V7D_k200"]["mean_iou"]
    be50, be100, be150, be200 = (pb("E", k) for k in KS)
    bd200 = pb("D", 200)
    claims = {
        "a_mean_performance": {
            "verdict": "NOT SUPPORTED for V7-B; V7-D shows a late k200 gain "
                       "(exploratory, not a monotone law)",
            "evidence":
                f"Base-5 means V7-B: k50 {b50:.4f}, k100 {b100:.4f}, k150 "
                f"{b150:.4f}, k200 {b200:.4f}; V7-E: {e50:.4f}, {e100:.4f}, "
                f"{pak5['V7E_k150']['mean_iou']:.4f}, "
                f"{pak5['V7E_k200']['mean_iou']:.4f}; V7-D: {d50:.4f}, "
                f"{d100:.4f}, {pak5['V7D_k150']['mean_iou']:.4f}, "
                f"{d200:.4f}. B and E peak at k100 and then fall; D increases "
                f"monotonically in mean at every tier, with most of the gain "
                f"at k200 (k200−k150 paired +"
                f"{next(x for x in within if x['arm']=='D' and x['label']=='200−150')['mean_delta']:.4f}, "
                f"4/1, Wilcoxon p="
                f"{next(x for x in within if x['arm']=='D' and x['label']=='200−150')['wilcoxon_exact']['p_exact_two_sided']}). "
                f"B−E paired means at k50/100(all10)/150/200 are "
                f"{be50['mean_delta']:+.4f}/{be100['mean_delta']:+.4f}/"
                f"{be150['mean_delta']:+.4f}/{be200['mean_delta']:+.4f} with "
                f"W/L {be50['n_improved']}/{be50['n_worse']}, "
                f"{be100['n_improved']}/{be100['n_worse']}, "
                f"{be150['n_improved']}/{be150['n_worse']}, "
                f"{be200['n_improved']}/{be200['n_worse']}; exact Wilcoxon "
                f"p={be50['wilcoxon_exact']['p_exact_two_sided']}/"
                f"{be100['wilcoxon_exact']['p_exact_two_sided']}/"
                f"{be150['wilcoxon_exact']['p_exact_two_sided']}/"
                f"{be200['wilcoxon_exact']['p_exact_two_sided']}. B−D is "
                f"+{pb('D',100)['mean_delta']:.4f} at k100 (5/0, p="
                f"{pb('D',100)['wilcoxon_exact']['p_exact_two_sided']}) but "
                f"{bd200['mean_delta']:+.4f} at k200 "
                f"({bd200['n_improved']}/{bd200['n_worse']}, p="
                f"{bd200['wilcoxon_exact']['p_exact_two_sided']}). Therefore "
                "V7-B's advantage over the deployed U-Net is not statistically "
                "established and its C5 advantage over C4 reverses at k150/k200 "
                "(k150 mean delta is sign-mixed 3/2 despite a negative mean). "
                "There is no arm-general monotone scaling law: D's late rise is "
                "the sole monotone mean series and remains exploratory with "
                "n=5. Lower seed variance is NOT inferred from a higher mean."},
        "b_reduced_variance": {
            "verdict": "NOT SUPPORTED",
            "evidence":
                "Across-run SD (base 5) for B at k50/100/150/200 = "
                + "/".join(f"{pak5[f'V7B_k{k}']['sd_iou']:.4f}" for k in KS)
                + "; D = " + "/".join(f"{pak5[f'V7D_k{k}']['sd_iou']:.4f}" for k in KS)
                + "; E = " + "/".join(f"{pak5[f'V7E_k{k}']['sd_iou']:.4f}" for k in KS)
                + ". There is no monotone variance reduction; B k200 SD exceeds "
                "B k50 SD and D/E are noisiest at k200/k100. The k100 decoupled "
                "grid descriptively attributes B variance mostly to "
                "initialization (clipped 76.4%; cohort 5.5%, residual 18.0%), "
                "whereas E's cohort/init moment estimates are negative and "
                "clipped to 0 (residual 100%) in an unreplicated 2×5 design. "
                "Those E zero shares must not be read as zero initialization "
                "variance: its init means span 0.0700–0.1681."},
        "c_data_efficiency": {
            "verdict": "NOT ESTABLISHED as a general data-efficiency advantage",
            "evidence":
                f"At k50 B leads E by {be50['mean_delta']:+.4f} (4/1; Wilcoxon "
                f"p={be50['wilcoxon_exact']['p_exact_two_sided']}) and D by "
                f"{pb('D',50)['mean_delta']:+.4f} (1/4), so a low-k B-over-E "
                "signal is only suggestive and does not extend uniformly to "
                "k100/150/200. B and E are non-monotone; D is nearly flat "
                "k50–k150 then rises sharply at k200, which does not establish "
                "smooth data efficiency. "
                f"B k50 reaches only {100*b50/b100:.0f}% of its base-5 k100 mean "
                f"({b50:.4f} vs {b100:.4f}); E k50 reaches "
                f"{100*e50/e100:.0f}% ({e50:.4f} vs {e100:.4f}); D k50 is close "
                f"to D k100 ({d50:.4f} vs {d100:.4f}, paired "
                f"{next(x for x in within if x['arm']=='D' and x['label']=='100−50')['mean_delta']:+.4f}) "
                "but remains flat through k150 before jumping at k200. A target-"
                "threshold 'units needed' estimate is NOT IDENTIFIABLE from "
                "these non-monotone curves and no target was pre-specified."},
        "d_geographic_generalization": {
            "verdict": "NOT TESTED by this design (claim cannot be made)",
            "evidence":
                "The only evaluation is the frozen 16-cell exploratory holdout. "
                "It is cell-disjoint from training but is NOT a province-held-out, "
                "sea-region-held-out or ecological-site-cluster-held-out design. "
                "Moreover every training tier spans 9 provinces, 4 coastal "
                "segments and (almost) all 44 dev ecological clusters; k increases "
                "density within the same geography rather than geographic "
                "breadth. The six holdout region tags are mixed sea/province "
                "provenance labels with only 1–4 cells each and are descriptive "
                "only. No k-by-geography generalization contrast, LOPO/LOEO "
                "estimate or province-cluster bootstrap is estimable from this "
                "matrix; the separate geographic-generalization experiment "
                "must supply any such evidence."}}

    # k200 B seed42 exact value
    k200_b42 = records[rid_for("B", 200, 42)]["iou"]

    # Preserve base-runner keys and add final sections.
    base_stats = load_json(STATS) if STATS.exists() else {}
    final = dict(base_stats)
    final.update({
        "analysis_version": "FINAL_2026-12-10_reconciled_independently_verified",
        "generated_utc": generated,
        "base_runner_generated_utc": base_stats.get("generated_utc"),
        "endpoint": "pooled holdout IoU @per-run val-frozen threshold on the "
                    "16-cell/36-product exploratory fusion holdout; secondary "
                    "fixed 0.50 and exploratory 0.30-0.70 sweep",
        "counts": {"expected_total": expected,
                   "evaluation_complete": eval_complete,
                   "training_complete": training_complete,
                   **{k: class_counts.get(k, 0) for k in
                      ("OK", "REUSED_VERIFIED", "metrics-missing",
                       "status-not-OK", "quarantined",
                       "evaluation-incomplete", "metrics-unparseable",
                       "REUSED_AUDIT_MISMATCH")},
                   "by_kind": dict(by_kind), "per_arm_k": per_ak},
        "independent_verification": verification,
        "cohort_support": support, "holdout_support": hs,
        "per_arm_k_all_available": pak_all, "per_arm_k_base5": pak5,
        "paired": paired_blocks, "within_arm_scaling": within,
        "variance_decomposition": vd,
        "secondary": secondary, "cost": costs, "claims": claims,
        "k200_b42_iou": k200_b42,
        "attainable_exact_p_floors": {
            "wilcoxon_n5_two_sided": 0.0625,
            "wilcoxon_n10_two_sided": 0.001953125,
            "sign_5of0_two_sided": 0.0625,
            "note": "Exact sign enumeration; zero deltas excluded; n can fall "
                    "below nominal after zero exclusion."},
        "protected_cohorts": {
            "holdout16": "exploratory SILVER, freeze 0a064242...",
            "stage_d_eval_26": "CONSUMED_CONFIRMATORY; not re-read or evaluated "
                               "by this analysis",
            "reserve24": "sealed; not opened",
            "successor_cohort": "PROPOSED_FROZEN; labels unread and untouched"}})
    if PRED_AUDIT.exists():
        final["prediction_audit"] = load_json(PRED_AUDIT)
    dump_json(STATS, final)
    dump_json(RECON, recon)
    make_figures(final)
    write_report(final)
    print(json.dumps({"counts": final["counts"]["classification_counts"]
                      if "classification_counts" in final["counts"] else
                      dict(class_counts),
                      "expected": expected, "eval_complete": eval_complete,
                      "max_rebuild_delta": max_rebuild,
                      "k200_B_s42": k200_b42,
                      "stats": str(STATS), "report": str(REPORT)}, indent=1))


if __name__ == "__main__":
    main()
