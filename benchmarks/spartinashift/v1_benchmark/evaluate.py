"""Evaluation: metrics per BENCHMARK_METRIC_SPEC.md + prediction export.

All threshold selection happens on validation cells (frozen threshold
stored in run config); test cells are evaluated exactly once per frozen
protocol. Cluster bootstrap over cells (B=2000, seed 2026, level 0.95).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "engineering" / "metrics"))
sys.path.insert(0, str(ROOT / "src"))

from spartina.evaluation.metrics import (  # noqa: E402
    boundary_f1, calibration, confusion, negative_log_likelihood, pixel_rates,
    area_metrics,
)
from spatial_bootstrap import cluster_bootstrap_ci  # noqa: E402


def per_cell_metrics(prob: np.ndarray, label: np.ndarray,
                     mask: np.ndarray, threshold: float = 0.5,
                     pixel_area_m2: float = 900.0) -> dict[str, float | None]:
    """Metrics for one cell at native 30 m grid. prob/label/mask: (H,W).
    mask: eval_mask AND valid (pixels that participate)."""
    prob_v = np.where(mask, prob, 0.0)
    c = confusion(prob_v, label.astype(int), mask, threshold=threshold)
    r = pixel_rates(c)
    prob_soft = np.clip(np.where(mask, prob, 0.0), 1e-6, 1 - 1e-6)
    cal = calibration(prob_soft, label.astype(int), mask)
    nll = negative_log_likelihood(prob_soft, label.astype(int), mask)
    pred = prob_v >= threshold
    am = area_metrics(pred.astype(bool), (label == 1) & mask,
                      pixel_area_m2=pixel_area_m2)
    bf = {t: boundary_f1(pred, (label == 1) & mask, tolerance_px=t)
          for t in (1, 2, 4)}
    out = {
        "iou": r["iou"], "f1": r["f1"], "precision": r["precision"],
        "recall": r["recall"],
        "tp": c["tp"], "fp": c["fp"], "fn": c["fn"], "tn": c["tn"],
        "brier": cal["brier"], "ece": cal["ece"], "nll": nll,
        "area_pred_ha": am["pred_area_ha"], "area_ref_ha": am["ref_area_ha"],
        "signed_area_bias": am["signed_area_bias"],
        "abs_area_error_ha": am["abs_area_error_ha"],
    }
    out.update({f"boundary_f1_{t}px": bf[t] for t in (1, 2, 4)})
    return out


def small_patch_recall(pred: np.ndarray, label: np.ndarray, mask: np.ndarray,
                       max_px: int = 9) -> float | None:
    """Recall over connected positive patches of size <= max_px (4-neighbour)."""
    try:
        from scipy import ndimage
    except ImportError:
        return None
    ref = (label == 1) & mask
    pred_p = pred & mask
    lab_cc, n_lab = ndimage.label(ref)
    sizes = ndimage.sum(ref, lab_cc, range(1, n_lab + 1))
    small = {i + 1 for i, s in enumerate(sizes) if s <= max_px}
    if not small:
        return None
    pred_cc, n_pred = ndimage.label(pred_p)
    matched = {lab_cc[p] for p in zip(*np.where(pred_p)) if lab_cc[p] in small}
    hits = len(matched & small)
    return hits / len(small)


def bootstrap_over_cells(per_cell: dict[str, list[float]],
                         cluster_ids: list[str],
                         n_boot: int = 2000, seed: int = 2026) -> dict[str, tuple[float, float, float]]:
    """{metric: (point, lo, hi)} — cluster (cell) bootstrap per spec."""
    out = {}
    for metric, vals in per_cell.items():
        v = np.asarray(vals, dtype=float)
        m = np.isfinite(v)
        if m.sum() < 2:
            out[metric] = (float(v[m][0]) if m.sum() else float("nan"),
                           float("nan"), float("nan"))
            continue
        p, lo, hi, _ = cluster_bootstrap_ci(v[m], np.asarray(cluster_ids)[m],
                                            n_boot=n_boot, seed=seed)
        out[metric] = (p, lo, hi)
    return out


def export_prediction_geotiff(prob: np.ndarray, pred: np.ndarray,
                              grid: dict, path: Path) -> None:
    """Native-grid COG-style GeoTIFF (prob float32 band 1, pred uint8 band 2)."""
    import rasterio
    from rasterio.transform import Affine
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff", "height": prob.shape[0], "width": prob.shape[1],
        "count": 2, "dtype": "float32", "crs": grid["crs"],
        "transform": grid["transform"], "compress": "lzw", "tiled": True,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(prob.astype(np.float32), 1)
        dst.set_band_description(1, "spartina_probability")
        dst.write(pred.astype(np.uint8), 2)
        dst.set_band_description(2, "spartina_binary_at_frozen_threshold")
        dst.update_tags(
            frozen_threshold="validation-selected (see run manifest)",
            native_resolution="30 m analysis grid (never presented as 10 m)")
