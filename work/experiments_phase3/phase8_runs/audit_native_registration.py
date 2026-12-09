#!/usr/bin/env python3
"""Phase VIII P1 (native-resolution): measure ACTUAL S1<->S2 co-registration
offset on native staged products (R4 gate).

Method: for same-cell/same-tertile 2020 pairs, the S1 VV raster is resampled
bilinearly onto the cell's S2 native 10 m grid, gradient-magnitude maps of
S2 (B8 near-IR) and S1 VV are cross-correlated over integer shifts
dy,dx in [-8, 8], and the NCC peak shift is the measured registration offset
(shift (0,0) = geometric registration as exported). Also reports each
product's pixel spacing (posting) separately from GEE S1_GRD sensor
resolution (~20 m IW GRD) for the report.

CPU-only; writes work/experiments_phase3/phase8_runs/native_res_REGISTRATION_AUDIT.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

REPO = Path("/data/yingda/Spartina-Earth")
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase5_b_scaling as B  # noqa: E402

OUT = REPO / "work/experiments_phase3/phase8_runs/native_res_REGISTRATION_AUDIT.json"


def gradient(a: np.ndarray) -> np.ndarray:
    gy, gx = np.gradient(np.nan_to_num(a, nan=0.0))
    return np.hypot(gy, gx)


def ncc(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def measure_pair(s2_pid: str, s1_pid: str) -> dict:
    grid = B.staged_analysis_grid_for_cell(
        "CNA10K-" + s2_pid.split("_")[1])
    # native S2 on its own grid
    p_s2 = B.resolve_staged_product_path(s2_pid, "sr")
    p_s1 = B.resolve_staged_product_path(s1_pid, "vvvh")
    with rasterio.open(p_s2) as ds:
        s2 = ds.read(4).astype(np.float32)  # B8
        s2_t, s2_crs, s2_shape = ds.transform, ds.crs, (ds.height, ds.width)
        s2_spacing = ds.res
    with rasterio.open(p_s1) as ds:
        s1_native = ds.read(1).astype(np.float32)
        s1_spacing = ds.res
        s1_shape = (ds.height, ds.width)
        s1_crs = ds.crs
    # S1 onto the S2 native grid (bilinear)
    s1_on_s2 = np.full(s2_shape, np.nan, dtype=np.float32)
    reproject(rasterio.open(p_s1).read(1).astype(np.float32), s1_on_s2,
              src_transform=rasterio.open(p_s1).transform,
              src_crs=s1_crs, dst_transform=s2_t, dst_crs=s2_crs,
              dst_resolution=(10.0, 10.0), resampling=Resampling.bilinear,
              dst_dtype=np.float32)
    g1 = gradient(s2)
    g2 = gradient(s1_on_s2)
    best, best_shift = -2.0, (0, 0)
    surf = {}
    for dy in range(-8, 9):
        for dx in range(-8, 9):
            if abs(dy) < 3 and abs(dx) < 3:
                continue  # interior crop window; see below
            pass
    # interior windows so shifted comparisons use the same valid core
    Hc = slice(300, min(s2_shape[0], 800))
    Wc = slice(300, min(s2_shape[1], 800))
    core1 = g1[Hc, Wc]
    for dy in range(-8, 9):
        for dx in range(-8, 9):
            ys = slice(300 + dy, min(s2_shape[0], 800) + dy)
            xs = slice(300 + dx, min(s2_shape[1], 800) + dx)
            core2 = g2[ys, xs]
            if core2.shape != core1.shape or not np.isfinite(core2).all():
                continue
            v = ncc(core1, core2)
            surf[f"{dy},{dx}"] = round(v, 5)
            if v > best:
                best, best_shift = v, (dy, dx)
    return {
        "s2_pid": s2_pid, "s1_pid": s1_pid,
        "s2_pixel_spacing_m": [float(s2_spacing[0]), float(s2_spacing[1])],
        "s1_pixel_spacing_m": [float(s1_spacing[0]), float(s1_spacing[1])],
        "s2_shape": list(s2_shape), "s1_shape_native": list(s1_shape),
        "s2_crs": str(s2_crs), "s1_crs": str(s1_crs),
        "ncc_peak": round(best, 5), "peak_shift_dydx_px": list(best_shift),
        "ncc_at_identity_1px_min_excluded": True,
        "surface_top5": dict(sorted(surf.items(), key=lambda kv: -kv[1])[:5]),
    }


def main() -> None:
    idx = B.staged_index()
    pairs = {}
    for pid, e in idx.items():
        if e["year"] != 2020 or not e["qa_gate_pass"]:
            continue
        pairs.setdefault(e["cell_id"], {}).setdefault(e["tertile"], {})[
            e["sensor"]] = pid
    measured = []
    cells = sorted(pairs)
    # deterministic spread: every 24th cell, up to 8 measurements
    sel = [c for i, c in enumerate(cells) if i % 24 == 0][:8]
    for cid in sel:
        for t, d in sorted(pairs[cid].items()):
            if "sentinel1" in d and "sentinel2" in d:
                try:
                    r = measure_pair(d["sentinel2"], d["sentinel1"])
                    r["cell_id"] = cid
                    r["tertile"] = t
                    measured.append(r)
                    print(cid, t, "peak_shift", r["peak_shift_dydx_px"],
                          "ncc", r["ncc_peak"], flush=True)
                    break
                except Exception as exc:  # noqa: BLE001
                    print(cid, t, "FAIL", repr(exc), flush=True)
    shifts = [tuple(m["peak_shift_dydx_px"]) for m in measured]
    doc = {
        "document": "Phase VIII P1 native-resolution R4 gate: measured S1<->S2 "
                    "registration offset on native staged 10 m products "
                    "(gradient NCC over integer shifts [-8,8] px; shift (0,0) "
                    "= registration as exported by the shared GEE pipeline)",
        "n_pairs_measured": len(measured),
        "shifts_dy_dx": [list(s) for s in shifts],
        "abs_max_offset_px": max((max(abs(a), abs(b)) for a, b in shifts),
                                 default=None),
        "pairs": measured,
        "resolution_note": {
            "s2": "Sentinel-2 L2A SR B2/B3/B4/B8: native 10 m pixel spacing "
                  "AND ~10 m spatial resolution (MSI bands at 10 m native).",
            "s1": "Sentinel-1 IW GRD via GEE: 10 m PIXEL SPACING (posting), "
                  "actual spatial resolution ~20 m (x) x ~22 m (azimuth) "
                  "multilooked IW GRD; the staged rasters carry 10 m posting, "
                  "NOT 10 m spatial resolution. Pixel spacing != resolution.",
        },
    }
    OUT.write_text(json.dumps(doc, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
