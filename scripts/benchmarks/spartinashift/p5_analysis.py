#!/usr/bin/env python3
"""Phase V P5 — analysis: UNKNOWN-pixel handling sensitivity + cross-source
disagreement as predictor of per-cell/holdout error.

Runs on SAVED prediction GeoTIFFs (prob band 1) of any P5-family run
(B-scaling A1/A2 reuse runs and MS_A3/MS_A4 runs) + the label supports.
No training, no GPU.

Analyses (pre-registered in the P5 mandate):
 1. UNKNOWN sensitivity — pooled holdout metrics at each run's frozen
    threshold under two protocols:
      unknown-excluded  : mask = EO-valid & binary-valid (repo standard)
      unknown-as-background : additionally treats EO-valid non-binary-valid
      pixels (UNKNOWN + MIXED) as label 0.
    Reported per run and per seed (mean across seeds where n>=2).
 2. Disagreement-as-predictor — per holdout cell: CMSA_2020 vs GEODATA_2020
    agreement covariates (pos Jaccard, contradiction share of positive px,
    one-sided coverage) vs the run's mean per-cell IoU at the frozen
    threshold; Pearson + Spearman with exact permutation p-values
    (n cells ~16, n products ~36).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

import run_phase5_b_scaling as B  # noqa: E402
from evaluate import per_cell_metrics  # noqa: E402

OUT_DIR = REPO / "work/experiments_phase3/p5_multisource"
PX_KM2 = 0.0009

RUNS = {
    "A1": {"seeds": [42, 17],
           "dir": lambda s: B.EXP / f"B_unet_k100_clu_s{s}_20261207"},
    "A2": {"seeds": [42, 17],
           "dir": lambda s: B.EXP / f"B_dualhead_k100_clu_s{s}_20261207"},
    "A3": {"seeds": [42, 17],
           "dir": lambda s: OUT_DIR / f"MS_A3obshead_k100_s{s}_20261208"},
    "A4": {"seeds": [42],
           "dir": lambda s: OUT_DIR / f"MS_A4pwsoft_k100_s{s}_20261208"},
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def cell_masks_p5(cell_id: str, source_key: str):
    """Dispatcher-aware (label, valid) for ANY cell — pilot dir first, then
    staged, then panel (holdout cells are NOT in the dev queue, so
    B.cell_masks_any's queue-leg dispatch falls through to panel and fails
    for pilot holdout cells; this local dispatcher fixes that)."""
    short = cell_id.removeprefix("CNA10K-")
    if (B.pd_.PILOT_LABELS_DIR / short).is_dir():
        return B.pd_.pilot_binary_mask(cell_id, source_key)
    if (B.STAGE_D_LABELS / short).is_dir():
        grid = B.staged_analysis_grid_for_cell(cell_id)
        lab = B.read_staged_label_on_grid(cell_id, source_key, grid)
        return ds_binary_label(lab, source_key)
    return B.binary_mask(cell_id, source_key)


def ds_binary_label(lab, source_key):
    return B.ds.binary_label(lab["fraction"], lab["occ"],
                             B.ds.LABEL_SOURCES[source_key]["family"])


def cell_disagreement(cell_id: str) -> dict:
    """CMSA vs GEODATA covariates for a holdout cell (shared grid)."""
    ca, va = cell_masks_p5(cell_id, "CMSA_2020")
    cb, vb = cell_masks_p5(cell_id, "GEODATA_2020")
    both = va & vb
    caD, cbD = ca[both], cb[both]
    cpos, gpos = int((caD == 1).sum()), int((cbD == 1).sum())
    bpos = int(((caD == 1) & (cbD == 1)).sum())
    contra = int(((caD == 1) & (cbD == 0)).sum() + ((caD == 0) & (cbD == 1)).sum())
    union = cpos + gpos - bpos
    pos_any = int(((ca == 1) | (cb == 1)).sum())
    return {
        "n_px": ca.size,
        "n_shared_valid": int(both.sum()),
        "cmsa_pos_km2": int((ca == 1).sum()) * PX_KM2,
        "geo_pos_km2": int((cb == 1).sum()) * PX_KM2,
        "pos_jaccard_shared": bpos / union if union else None,
        "contradiction_share_of_pos_px":
            contra / max(1, cpos + gpos),
        "geo_pos_not_cmsa_valid_km2": int(((cb == 1) & ~va).sum()) * PX_KM2,
        "cmsa_pos_not_geo_valid_km2": int(((ca == 1) & ~vb).sum()) * PX_KM2,
        "pos_px_any_source": pos_any,
    }


def load_pred(run_dir: Path, product_id: str):
    import rasterio
    p = run_dir / "predictions" / f"pred_{product_id}.tif"
    if not p.exists():
        return None
    with rasterio.open(p) as src:
        return src.read(1).astype(np.float32)


def pooled(tp, fp, fn):
    if tp + fp + fn == 0:
        return None
    iou = tp / (tp + fp + fn)
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    return {"iou": iou, "f1": f1, "precision": prec, "recall": rec,
            "tp": int(tp), "fp": int(fp), "fn": int(fn)}


def eval_run_protocol(run_dir: Path, hold_items: list[dict], thr: float,
                      unknown_as_background: bool) -> dict:
    """Pooled holdout metrics under a UNKNOWN-handling protocol."""
    tp = fp = fn = 0
    per_cell: dict[str, list[float]] = {}
    for it in hold_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"],
                              it["region"])
        prob = load_pred(run_dir, it["product_id"])
        if prob is None:
            continue
        eo_valid = s.valid
        if unknown_as_background:
            # label 0 wherever EO-valid but not binary-valid; binary-valid
            # pixels keep their frozen labels
            mask = eo_valid.copy()
            lab = np.where(s.label == 255, 0, s.label).astype(int)
        else:
            mask = eo_valid & (s.label != 255)
            lab = s.label.astype(int)
        if not (mask.sum() and ((lab == 1) & mask).any()):
            continue
        m = per_cell_metrics(prob, lab, mask, float(thr))
        tp += m["tp"]; fp += m["fp"]; fn += m["fn"]
        per_cell.setdefault(it["cell_id"], []).append(m["iou"])
    return {"threshold": float(thr),
            "n_cells": len(per_cell),
            "pooled": pooled(tp, fp, fn),
            "mean_per_cell_iou": (float(np.mean([np.mean(v) for v in
                                                 per_cell.values()]))
                                  if per_cell else None)}


def perm_p(x, y, n_perm: int = 20000, seed: int = 42) -> float:
    rng = np.random.default_rng(seed)
    obs = abs(np.corrcoef(x, y)[0, 1])
    hits = 0
    for _ in range(n_perm):
        r = abs(np.corrcoef(rng.permutation(x), y)[0, 1])
        hits += r >= obs - 1e-12
    return hits / n_perm


def disagreement_analysis(run_key: str, seed: int, run_dir: Path,
                          agree: dict) -> dict:
    met = json.load(open(run_dir / "metrics.json"))
    thr = met["val_thr_frozen"]
    per_cell_rows = (met.get("holdout") or {}).get("per_cell") or []
    cells = sorted({r["cell_id"] for r in per_cell_rows})
    if len(cells) < 6:
        return {"run_id": met["run_id"], "skipped": f"only {len(cells)} cells"}
    mean_iou = {}
    for c in cells:
        v = [r["iou"] for r in per_cell_rows if r["cell_id"] == c]
        mean_iou[c] = float(np.mean(v))
    xs = {k: [] for k in ("pos_jaccard_shared", "contradiction_share_of_pos_px",
                          "geo_pos_not_cmsa_valid_km2", "cmsa_pos_km2")}
    ys = []
    for c in cells:
        cov = agree.get(c) or cell_disagreement(c)
        agree[c] = cov
        if cov["pos_jaccard_shared"] is None:
            continue
        for k in xs:
            xs[k].append(cov[k])
        ys.append(mean_iou[c])
    from scipy import stats as sps
    out = {"run_id": met["run_id"], "arm": run_key, "seed": seed,
           "thr": thr, "n_cells": len(ys),
           "mean_per_cell_iou": float(np.mean(ys))}
    for k, x in xs.items():
        x = np.asarray(x, float); y = np.asarray(ys, float)
        if np.std(x) == 0:
            continue
        pr, pp = sps.pearsonr(x, y)
        sr, sp = sps.spearmanr(x, y)
        out[k] = {"pearson_r": float(pr), "pearson_p_perm": perm_p(x, y),
                  "spearman_rho": float(sr), "spearman_p": float(sp)}
    out["per_cell"] = [{"cell_id": c, "mean_iou": mean_iou[c],
                        **{k: (agree[c][k]) for k in xs}} for c in cells]
    return out


def main() -> None:
    val_items, hold_items = B.load_eval_items()
    agree: dict[str, dict] = {}
    out = {"stage": "phase5_P5_analysis", "generated_utc": utcnow(),
           "unknown_sensitivity": {}, "disagreement_predictor": {}}

    for rk, cfg in RUNS.items():
        for seed in cfg["seeds"]:
            rd = cfg["dir"](seed)
            if not (rd / "metrics.json").exists():
                out["unknown_sensitivity"][f"{rk}_s{seed}"] = "NOT_RUN"
                continue
            met = json.load(open(rd / "metrics.json"))
            thr = met["val_thr_frozen"]
            rows = {}
            for tag, uab in (("unknown_excluded", False),
                             ("unknown_as_background", True)):
                rows[tag] = eval_run_protocol(rd, hold_items, thr, uab)
            out["unknown_sensitivity"][f"{rk}_s{seed}"] = {
                "run_id": met["run_id"], "thr_frozen": thr, **rows}
            dp = disagreement_analysis(rk, seed, rd, agree)
            out["disagreement_predictor"][f"{rk}_s{seed}"] = dp
            print(f"{rk} s{seed}: excl IoU="
                  f"{rows['unknown_excluded']['pooled']['iou']:.4f} "
                  f"unkbg IoU={rows['unknown_as_background']['pooled']['iou']:.4f}",
                  flush=True)

    json.dump(out, open(OUT_DIR / "P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json", "w"),
              indent=1)
    print("wrote", OUT_DIR / "P5_ANALYSIS_UNKNOWN_AND_DISAGREEMENT.json")


if __name__ == "__main__":
    main()
