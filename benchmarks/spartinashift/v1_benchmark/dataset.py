"""SpartinaShift Benchmark V1 data layer.

Reads ONLY frozen landed bytes (work/issue21/export{,_repair}) and
frozen label supports (work/issue21/labels_v1, PILOT_LABEL_ADAPTER_V1
semantics). Everything is aligned to the per-cell native 30 m analysis
grid (covering_grid on the cell's UTM zone) — the SAME grid the v0.2
exporter used, so label supports and EO products share transform/shape.

Semantics (predeclared, from the frozen pilot adapter):
  - occupancy classes: 1 PURE_POSITIVE, 2 MIXED, 3 PURE_NEGATIVE, 0 UNKNOWN
  - training/eval binary pixels: class 1 -> 1, class 3 -> 0, all others
    masked out (never silently collapsed)
  - 10 m EO is aggregated DOWN to the 30 m grid (average resampling,
    >=5/9 sub-pixel validity); 30 m is never upsampled
  - normalization statistics computed from TRAINING cells only

No live GEE access; no Reserve cell is ever read.
"""
from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]
EXPORT_INDEX: Final[Path] = REPO_ROOT / "work/issue21/export/v02_export_index.json"
PRODUCTS_DIR: Final[Path] = REPO_ROOT / "work/issue21/export/products"
REPAIR_PRODUCTS_DIR: Final[Path] = REPO_ROOT / "work/issue21/export_repair/products"
LABELS_DIR: Final[Path] = REPO_ROOT / "work/issue21/labels_v1"

ANALYSIS_M: Final[int] = 30
VALID_SUBPIXEL_FRACTION: Final[float] = 5.0 / 9.0

PURE_POSITIVE, MIXED, PURE_NEGATIVE, UNKNOWN = 1, 2, 3, 0

SENSOR_FAMILY: Final[dict[str, str]] = {
    "landsat8": "landsat", "landsat7": "landsat",
    "sentinel2": "s2", "sentinel1": "s1",
    "s2+s1": "s2",  # fusion stack: optical feature family + raw VV/VH
}

OPTICAL_BANDS: Final[dict[str, tuple[str, ...]]] = {
    "landsat": ("SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"),
    "s2": ("B2", "B3", "B4", "B8"),
}
SAR_BANDS: Final[tuple[str, ...]] = ("VV", "VH")

LABEL_SOURCES: Final[dict[str, dict[str, Any]]] = {
    # source_key -> {file, kind, year, family, license gate (LABEL_USAGE_POLICY_V1)}
    "GEODATA_2015": {"file": "GEODATA_2015_30m.tif", "kind": "raster",
                     "family": "GEODATA", "year": 2015,
                     "training_use": "yes"},
    "GEODATA_2020": {"file": "GEODATA_2020_30m.tif", "kind": "raster",
                     "family": "GEODATA", "year": 2020,
                     "training_use": "yes"},
    "CMSA_2020": {"file": "CMSA_2020_30m.tif", "kind": "vector_positive",
                  "family": "CMSA", "year": 2020,
                  "training_use": "yes"},
    "CMSA_2021": {"file": "CMSA_2021_30m.tif", "kind": "vector_positive",
                  "family": "CMSA", "year": 2021,
                  "training_use": "yes"},
    "CM-SSM_2020": {"file": "CM-SSM_2020_30m.tif", "kind": "vector_positive",
                    "family": "CM-SSM", "year": 2020,
                    "training_use": "no"},  # EXTERNAL_REFERENCE_ONLY (license conflict)
}


def _cell_short(cell_id: str) -> str:
    return cell_id.removeprefix("CNA10K-")


@lru_cache(maxsize=1)
def export_index() -> dict[str, dict[str, Any]]:
    """product_id -> {sensor, year, cell_id, qa_gate_pass} (merged panel+repair)."""
    out: dict[str, dict[str, Any]] = {}
    for index_path in (EXPORT_INDEX,
                       REPO_ROOT / "work/issue21/export_repair/v021_export_index.json"):
        idx = json.load(open(index_path))
        for p in idx["products"]:
            out[p["product_id"]] = p
    return out


_ROLE_TOKEN: Final[dict[str, str]] = {
    "sr": "_sr_", "valid": "_valid_", "qapixel": "_qapixel_",
    "vvvh": "_vvvh_", "dualpol_valid_v2": "_dualpol_valid",
}


def resolve_product_path(product_id: str, role: str) -> Path:
    entry = export_index()[product_id]
    products_dir = (REPAIR_PRODUCTS_DIR if product_id.startswith("V021_")
                    else PRODUCTS_DIR)
    token = _ROLE_TOKEN[role]
    matches = sorted(products_dir.glob(f"spartina_v02_{product_id}{token}*"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"{product_id} role {role}: expected 1 file, found {len(matches)}")
    return matches[0]


@lru_cache(maxsize=None)
def label_support_path(cell_id: str, source_key: str) -> Path:
    return LABELS_DIR / _cell_short(cell_id) / LABEL_SOURCES[source_key]["file"]


def sha256_file(path: Path, buf: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(buf), b""):
            h.update(chunk)
    return h.hexdigest()


def read_eo_on_grid(product_id: str, analysis_grid: dict[str, Any]) -> dict[str, Any]:
    """Read one EO product onto the 30 m analysis grid.

    Returns dict with bands (C,H,W) float32 (NaN where invalid), valid
    (H,W) bool, band_names. 10 m sources are aggregated down with the
    >=5/9 sub-pixel validity rule; NaN propagates from invalid pixels.
    """
    entry = export_index()[product_id]
    sensor = entry["sensor"]
    family = SENSOR_FAMILY[sensor]
    dst_transform = analysis_grid["transform"]
    dst_crs = analysis_grid["crs"]
    H, W = analysis_grid["height"], analysis_grid["width"]

    if family == "s1":
        role = "vvvh"
    else:
        role = "sr"
    src_path = resolve_product_path(product_id, role)
    with rasterio.open(src_path) as src:
        if family == "landsat" and src.count == len(OPTICAL_BANDS[family]) + 1:
            # L8 SR landed with 7 bands (incl. SR_B6 SWIR1); L7 with 6.
            # Harmonize to the frozen 6-band schema (drop SR_B6) so L7/L8
            # share identical features (SWIR1-only indices NDMI/MNDWI are
            # NOT computed for landsat — recorded as a preprocessing V1
            # decision, applied identically to train and eval).
            want = list(OPTICAL_BANDS[family])
            desc = {d: i + 1 for i, d in enumerate(src.descriptions) if d}
            sel = [desc[w] for w in want]
            bands = np.full((len(sel), H, W), np.nan, dtype=np.float32)
            for k, b in enumerate(sel):
                reproject(
                    rasterio.band(src, b), bands[k],
                    dst_transform=dst_transform, dst_crs=dst_crs,
                    dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                    resampling=Resampling.average, dst_dtype=np.float32,
                    src_nodata=None, dst_nodata=np.nan,
                )
        else:
            bands = np.full((src.count, H, W), np.nan, dtype=np.float32)
            for b in range(1, src.count + 1):
                reproject(
                    rasterio.band(src, b), bands[b - 1],
                    dst_transform=dst_transform, dst_crs=dst_crs,
                    dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                    resampling=Resampling.average, dst_dtype=np.float32,
                    src_nodata=None, dst_nodata=np.nan,
                )
        band_names = (SAR_BANDS if family == "s1" else OPTICAL_BANDS[family])
        assert bands.shape[0] == len(band_names), \
            (product_id, bands.shape[0], band_names)

    # validity
    if family == "s1":
        valid_path = resolve_product_path(product_id, "dualpol_valid_v2")
    else:
        valid_path = resolve_product_path(product_id, "valid")
    with rasterio.open(valid_path) as vsrc:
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

    # NaN where invalid; NaN where nodata value present (SR=0 fill)
    bands[:, ~valid] = np.nan
    if family != "s1":
        bands[bands <= 0] = np.nan  # DN=0 fill-before-scale semantics

    # scale: landed SR is scaled reflectance; keep raw values (indices
    # and normalization are scale-consistent; ratios unaffected)
    return {"bands": bands, "valid": valid, "band_names": band_names,
            "sensor": sensor, "family": family}


def read_label_on_grid(cell_id: str, source_key: str,
                       analysis_grid: dict[str, Any]) -> dict[str, Any]:
    """Read a label support (band 1 fraction, band 2 occupancy_class) on
    the analysis grid; native 30 m supports never move to finer grids."""
    path = label_support_path(cell_id, source_key)
    if not path.exists():
        raise FileNotFoundError(f"label support missing: {path}")
    H, W = analysis_grid["height"], analysis_grid["width"]
    with rasterio.open(path) as src:
        fraction = np.full((H, W), np.nan, dtype=np.float32)
        reproject(
            rasterio.band(src, 1), fraction,
            dst_transform=analysis_grid["transform"], dst_crs=analysis_grid["crs"],
            dst_resolution=(ANALYSIS_M, ANALYSIS_M),
            resampling=Resampling.average, dst_dtype=np.float32,
            src_nodata=float("nan"), dst_nodata=np.nan,
        )
        occ = np.full((H, W), UNKNOWN, dtype=np.uint8)
        reproject(
            rasterio.band(src, 2), occ,
            dst_transform=analysis_grid["transform"], dst_crs=analysis_grid["crs"],
            dst_resolution=(ANALYSIS_M, ANALYSIS_M),
            resampling=Resampling.nearest, dst_dtype=np.uint8,
        )
    return {"fraction": fraction, "occ": occ, "sha256": sha256_file(path),
            "path": str(path)}


@lru_cache(maxsize=None)
def analysis_grid_for_cell(cell_id: str) -> dict[str, Any]:
    """The 30 m analysis grid for a cell — derived from a 30 m label
    support (built by the frozen label builder on covering_grid). All
    30 m supports of a cell share this grid; 10 m sources are aggregated
    DOWN to it (never the reverse)."""
    short = _cell_short(cell_id)
    probe = LABELS_DIR / short
    supports = sorted(probe.glob("*_30m.tif"))
    if not supports:
        raise FileNotFoundError(f"no 30 m label supports for {cell_id}")
    with rasterio.open(supports[0]) as src:
        return {"transform": src.transform, "crs": src.crs,
                "height": src.height, "width": src.width}


def binary_label(fraction: np.ndarray[Any, Any], occ: np.ndarray[Any, Any],
                 family: str) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    """Frozen target semantics (src/spartina/benchmark/silver/data.py
    `target_masks`, unchanged): binary_valid = (y | background) & ~mixed
    & ~unknown, y = fraction >= 0.90.
    GEODATA background = occ_class==3 (adapter in-window weak background);
    CMSA/CM-SSM whitelisted years: background = finite fraction<=0
    (SOURCE_BACKGROUND_WEAK)."""
    y = fraction >= 0.90
    mixed = (fraction > 0.0) & (fraction < 0.90)
    notfinite = ~np.isfinite(fraction)
    if family == "GEODATA":
        background = occ == PURE_NEGATIVE
        unknown = (occ == UNKNOWN) | notfinite
    else:
        if family not in ("CMSA", "CM-SSM"):
            raise ValueError(f"family {family}: no binary semantics")
        background = np.isfinite(fraction) & (fraction <= 0.0)
        unknown = notfinite
    binary_valid = (y | background) & ~mixed & ~unknown
    label = np.full(occ.shape, 255, dtype=np.uint8)
    label[binary_valid] = y[binary_valid].astype(np.uint8)
    return label, binary_valid


@dataclass
class Sample:
    cell_id: str
    product_id: str
    source_key: str
    x: np.ndarray[Any, Any]           # (C,H,W) float32, NaN=invalid
    label: np.ndarray[Any, Any]       # (H,W) uint8 {0,1,255}
    eval_mask: np.ndarray[Any, Any]   # (H,W) bool
    valid: np.ndarray[Any, Any]       # (H,W) bool EO validity
    band_names: tuple[str, ...]
    sensor: str
    region: str


def load_sample(cell_id: str, product_id: str, source_key: str,
                region: str) -> Sample:
    if "+" in product_id:
        # fusion item "s2pid+s1pid": same cell, same year, same tertile
        s2_pid, s1_pid = product_id.split("+", 1)
        return load_fusion_sample(cell_id, s2_pid, s1_pid, source_key, region)
    grid = analysis_grid_for_cell(cell_id)
    eo = read_eo_on_grid(product_id, grid)
    lab = read_label_on_grid(cell_id, source_key, grid)
    family = LABEL_SOURCES[source_key]["family"]
    label, eval_mask = binary_label(lab["fraction"], lab["occ"], family)
    return Sample(cell_id, product_id, source_key, eo["bands"], label,
                  eval_mask & eo["valid"], eo["valid"], eo["band_names"],
                  eo["sensor"], region)


def load_fusion_sample(cell_id: str, s2_pid: str, s1_pid: str,
                       source_key: str, region: str) -> Sample:
    """Optical + SAR fusion sample: stack raw VV/VH onto the optical
    bands. Validity = optical_valid & sar_valid (natural missing modality
    yields NaN -> excluded from features/metrics; never synthesized)."""
    grid = analysis_grid_for_cell(cell_id)
    eo_o = read_eo_on_grid(s2_pid, grid)
    eo_s = read_eo_on_grid(s1_pid, grid)
    lab = read_label_on_grid(cell_id, source_key, grid)
    family = LABEL_SOURCES[source_key]["family"]
    label, eval_mask = binary_label(lab["fraction"], lab["occ"], family)
    valid = eo_o["valid"] & eo_s["valid"]
    x = np.concatenate([eo_o["bands"], eo_s["bands"]], axis=0)
    x[:, ~valid] = np.nan
    band_names = eo_o["band_names"] + eo_s["band_names"]
    return Sample(cell_id, f"{s2_pid}+{s1_pid}", source_key, x, label,
                  eval_mask & valid, valid, band_names, "s2+s1", region)


# ---------- normalization (train-only statistics) ----------

def compute_band_statistics(samples: list[Sample]) -> dict[str, dict[str, float]]:
    """Per-band mean/std computed ONLY over training samples' valid pixels."""
    acc: dict[str, list[float]] = {}
    for s in samples:
        for i, name in enumerate(s.band_names):
            band = s.x[i]
            vals = band[s.valid & np.isfinite(band)]
            if vals.size:
                acc.setdefault(name, []).extend(vals[:: max(1, vals.size // 200000)].tolist())
    stats = {}
    for name, vals in acc.items():
        v = np.asarray(vals, dtype=np.float64)
        stats[name] = {"mean": float(v.mean()), "std": float(v.std() + 1e-6),
                       "n": int(v.size)}
    return stats


def apply_normalization(sample: Sample, stats: dict[str, dict[str, float]]) -> np.ndarray[Any, Any]:
    x = sample.x.copy()
    for i, name in enumerate(sample.band_names):
        st = stats[name]
        band = x[i]
        m = np.isfinite(band)
        band[m] = (band[m] - st["mean"]) / st["std"]
    return x
