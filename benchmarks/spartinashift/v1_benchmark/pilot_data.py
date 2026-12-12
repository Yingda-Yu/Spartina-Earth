"""Pilot-83 data layer for the fixed-holdout scaling round (V2).

Mirrors `dataset.py` semantics exactly, but reads the LANDED PILOT bytes:
  EO products:  work/spartinaset/pilot/export/products/
                (index: pilot83_export_index.json, product_id prefix P83_)
  label supports: work/spartinaset/pilot/labels/<short>/<SOURCE>_30m.tif
                (frozen spartinaset_pilot83_label_supports_v1, checksum
                0fefc0bb; PILOT_LABEL_ADAPTER_V1 semantics, grid-aligned to
                the Phase D EO export grid)

Same predeclared target semantics as dataset.binary_label (shared code),
same 30 m analysis grid convention, same >=5/9 sub-pixel validity rule.
No live GEE access; no Reserve cell is ever read.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

import dataset as ds

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]
PILOT_INDEX: Final[Path] = REPO_ROOT / "work/spartinaset/pilot/export/pilot83_export_index.json"
PILOT_PRODUCTS_DIR: Final[Path] = REPO_ROOT / "work/spartinaset/pilot/export/products"
PILOT_LABELS_DIR: Final[Path] = REPO_ROOT / "work/spartinaset/pilot/labels"

ANALYSIS_M: Final[int] = ds.ANALYSIS_M
VALID_SUBPIXEL_FRACTION: Final[float] = ds.VALID_SUBPIXEL_FRACTION

_ROLE_TOKEN: Final[dict[str, str]] = ds._ROLE_TOKEN


@lru_cache(maxsize=1)
def pilot_index() -> dict[str, dict[str, Any]]:
    idx = json.load(open(PILOT_INDEX))
    out = {}
    for p in idx["products"]:
        if p["qa_gate_pass"]:
            out[p["product_id"]] = p
    return out


def pilot_cell_ids() -> list[str]:
    return sorted({p["cell_id"] for p in pilot_index().values()})


def _cell_short(cell_id: str) -> str:
    return cell_id.removeprefix("CNA10K-")


def resolve_pilot_product_path(product_id: str, role: str) -> Path:
    if product_id not in pilot_index():
        raise KeyError(f"{product_id}: not a QA-passed pilot product")
    token = _ROLE_TOKEN[role]
    matches = sorted(PILOT_PRODUCTS_DIR.glob(f"spartinaset_pilot_{product_id}{token}*"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"{product_id} role {role}: expected 1 file, found {len(matches)}")
    return matches[0]


@lru_cache(maxsize=None)
def pilot_label_support_path(cell_id: str, source_key: str) -> Path:
    return PILOT_LABELS_DIR / _cell_short(cell_id) / ds.LABEL_SOURCES[source_key]["file"]


@lru_cache(maxsize=None)
def pilot_analysis_grid_for_cell(cell_id: str) -> dict[str, Any]:
    """30 m analysis grid from the pilot label supports (same convention
    as dataset.analysis_grid_for_cell; *_10m.tif probes excluded)."""
    probe = PILOT_LABELS_DIR / _cell_short(cell_id)
    supports = sorted(p for p in probe.glob("*_30m.tif"))
    if not supports:
        raise FileNotFoundError(f"no 30 m pilot label supports for {cell_id}")
    with rasterio.open(supports[0]) as src:
        return {"transform": src.transform, "crs": src.crs,
                "height": src.height, "width": src.width}


def read_pilot_eo_on_grid(product_id: str, grid: dict[str, Any]) -> dict[str, Any]:
    entry = pilot_index()[product_id]
    sensor = entry["sensor"]
    family = ds.SENSOR_FAMILY[sensor]
    dst_transform, dst_crs = grid["transform"], grid["crs"]
    H, W = grid["height"], grid["width"]

    role = "vvvh" if family == "s1" else "sr"
    src_path = resolve_pilot_product_path(product_id, role)
    with rasterio.open(src_path) as src:
        bands = np.full((src.count, H, W), np.nan, dtype=np.float32)
        for b in range(1, src.count + 1):
            reproject(
                rasterio.band(src, b), bands[b - 1],
                dst_transform=dst_transform, dst_crs=dst_crs,
                dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                resampling=Resampling.average, dst_dtype=np.float32,
                src_nodata=None, dst_nodata=np.nan,
            )
        band_names = (ds.SAR_BANDS if family == "s1" else ds.OPTICAL_BANDS[family])
        assert bands.shape[0] == len(band_names), \
            (product_id, bands.shape[0], band_names)

    valid_role = "dualpol_valid_v2" if family == "s1" else "valid"
    with rasterio.open(resolve_pilot_product_path(product_id, valid_role)) as vsrc:
        valid_native = np.asarray(vsrc.read(1)).astype(np.uint8)
        valid = np.full((H, W), 0.0, dtype=np.float32)
        reproject(
            valid_native, valid,
            src_transform=vsrc.transform, src_crs=vsrc.crs,
            dst_transform=dst_transform, dst_crs=dst_crs,
            dst_resolution=(ANALYSIS_M, ANALYSIS_M),
            resampling=Resampling.average, dst_dtype=np.float32,
        )
        valid = valid >= VALID_SUBPIXEL_FRACTION

    bands[:, ~valid] = np.nan
    if family != "s1":
        bands[bands <= 0] = np.nan  # DN=0 fill-before-scale semantics
    return {"bands": bands, "valid": valid, "band_names": band_names,
            "sensor": sensor, "family": family}


def load_pilot_sample(cell_id: str, product_id: str, source_key: str,
                      region: str) -> ds.Sample:
    grid = pilot_analysis_grid_for_cell(cell_id)
    eo = read_pilot_eo_on_grid(product_id, grid)
    lab = read_pilot_label_on_grid(cell_id, source_key, grid)
    family = ds.LABEL_SOURCES[source_key]["family"]
    label, eval_mask = ds.binary_label(lab["fraction"], lab["occ"], family)
    return ds.Sample(cell_id, product_id, source_key, eo["bands"], label,
                     eval_mask & eo["valid"], eo["valid"], eo["band_names"],
                     eo["sensor"], region)


def unified_load_sample(cell_id: str, product_id: str, source_key: str,
                        region: str) -> ds.Sample:
    """Dispatcher so the existing Phase II/III trainers can consume both
    panel (v0.2/v1 benchmark) and pilot (P83) items unchanged."""
    if product_id.startswith("P83_"):
        return load_pilot_sample(cell_id, product_id, source_key, region)
    return ds.load_sample(cell_id, product_id, source_key, region)


def read_pilot_label_on_grid(cell_id: str, source_key: str,
                             grid: dict[str, Any]) -> dict[str, Any]:
    path = pilot_label_support_path(cell_id, source_key)
    if not path.exists():
        raise FileNotFoundError(f"pilot label support missing: {path}")
    H, W = grid["height"], grid["width"]
    with rasterio.open(path) as src:
        fraction = np.full((H, W), np.nan, dtype=np.float32)
        reproject(
            rasterio.band(src, 1), fraction,
            dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ANALYSIS_M, ANALYSIS_M),
            resampling=Resampling.average, dst_dtype=np.float32,
            src_nodata=float("nan"), dst_nodata=np.nan,
        )
        occ = np.full((H, W), ds.UNKNOWN, dtype=np.uint8)
        reproject(
            rasterio.band(src, 2), occ,
            dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ANALYSIS_M, ANALYSIS_M),
            resampling=Resampling.nearest, dst_dtype=np.uint8,
        )
    return {"fraction": fraction, "occ": occ, "sha256": ds.sha256_file(path),
            "path": str(path)}


def pilot_binary_mask(cell_id: str, source_key: str,
                      grid: dict[str, Any] | None = None):
    """(label {0,1,255}, valid) for a pilot cell/source — same contract as
    phase2_label_disagreement.binary_mask, on the pilot support grid."""
    grid = grid or pilot_analysis_grid_for_cell(cell_id)
    lab = read_pilot_label_on_grid(cell_id, source_key, grid)
    family = ds.LABEL_SOURCES[source_key]["family"]
    return ds.binary_label(lab["fraction"], lab["occ"], family)
