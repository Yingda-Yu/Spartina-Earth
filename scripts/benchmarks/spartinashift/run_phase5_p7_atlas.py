#!/usr/bin/env python3
"""Phase V P7 — Spartina Atlas REAL model inference maps (China regions,
management cases, international exploratory).

Upgrades the F data-collection atlas (docs/atlas/F_CHINA_COASTAL_ATLAS.md) to
actual U-Net inference:

  * checkpoint  work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s42_20261207/ckpt.pt
    (smp.Unet resnet18, k=200 cluster-stratified cohort, frozen thr)
  * secondary   B_unet_k200_clu_s17_20261207/ckpt.pt (seed-agreement uncertainty)
  * normalization = train-pool band statistics REPRODUCED via the exact
    run_phase5_b_scaling code path (selection -> items -> dataset checksum
    verified against the run config), cached to
    benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v/NORM_STATS_<run>.json
  * inference grid = the frozen 30 m analysis grid recipe (dataset.ANALYSIS_M),
    identical to training; 10 m products are aggregated DOWN, never upsampled.

Outputs (benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v/):
  ATLAS_<REGION>_<YYYYMM>_P1..P8_*.png   per-region panels (stable names)
  ATLAS_REGION_<REGION>_PANELS.png       combined per-region figure (8 panels)
  ATLAS_CASE_<CELL>_PANELS.png           management-case figures
  ATLAS_INTL_<CELL>_PANELS.png           international panels (simplified)
  REGIONAL_PREDICTION_MANIFEST.json
  ATLAS_UNCERTAINTY_REPORT.md

Provenance rules honoured: predicted maps are labelled "model-predicted
S. alterniflora probability/extent (CMSA_2020-trained)" — NEVER species truth;
missing observation is rendered as NO_VALID_OBSERVATION (distinct grey), never
as absence; presence-only points are labelled as such.

CPU-only inference (no GPU required; resnet18 U-Net on 30 m grids).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
warnings.filterwarnings("ignore")

REPO = Path("/data/yingda/Spartina-Earth")
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.colors as mcolors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as TF  # noqa: E402
import geopandas as gpd  # noqa: E402
import rasterio  # noqa: E402
import rasterio.warp  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from rasterio.enums import Resampling  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from rasterio.warp import transform as warp_transform  # noqa: E402
from scipy import ndimage  # noqa: E402

import dataset as ds  # noqa: E402
import models as bench_models  # noqa: E402
import pilot_data as pd_  # noqa: E402
import run_phase5_b_scaling as bsc  # noqa: E402

V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
PHASE2 = V1B / "phase2"
OUT = PHASE2 / "atlas_phase_v"
OUT.mkdir(parents=True, exist_ok=True)

CKPT_PRIMARY = bsc.EXP / "B_unet_k200_clu_s42_20261207"
CKPT_SECOND = bsc.EXP / "B_unet_k200_clu_s17_20261207"
THR_FROZEN = 0.30  # both runs froze val_thr_frozen=0.30 (metrics.json)
DEVICE = "cpu"
PX_KM2 = (ds.ANALYSIS_M ** 2) / 1e6

G2_INDEX = REPO / "work/spartinaset/g2/export/g2_export_index.json"
G2_MANIFESTS = REPO / "work/spartinaset/g2/export/manifests"
G2_PRODUCTS = REPO / "work/spartinaset/g2/export/products"
INTL_INDEX = REPO / "work/spartinaset/intl_h/export/intl_h_export_index.json"
INTL_PRODUCTS = REPO / "work/spartinaset/intl_h/export/products"
INTL_PLAN = REPO / "work/spartinaset/intl_h/plan/H_INTERNATIONAL_ACQUISITION_PLAN.json"
NE_CACHE = REPO / "work/atlas/naturalearth"

REGION_PROVINCES = [
    ("SHANGHAI", "Shanghai", "Yangtze estuary (Chongming/Jiuduansha)"),
    ("JIANGSU", "Jiangsu", "Jiangsu central coast"),
    ("SHANDONG", "Shandong", "Yellow River delta coast"),
    ("FUJIAN", "Fujian", "Fujian estuary/bay coast"),
    ("GUANGDONG", "Guangdong", "Pearl estuary / Guangdong coast"),
    ("GUANGXI", "Guangxi", "Beibu Gulf (Guangxi) coast"),
]
# G2 management cells are excluded from generic region panels (dedicated
# management-case section)
G2_CELL_IDS = {"CNA10K-R00342-C00158", "CNA10K-R00348-C00155",
               "CNA10K-R00348-C00156"}
REGION_KEY_BY_SEGMENT = bsc.REGION_BY_SEGMENT

# cartographic palette (docs/atlas/CARTOGRAPHIC_DESIGN_STANDARD.md family,
# matching scripts/atlas/build_atlas_dashboard_phase_v.py)
C_OCEAN = "#0b1f2c"
C_LAND = "#eef0e9"
C_COAST = "#4a7a8c"
C_PROV = "#9db4bd"
C_GRAT = "#8aa0aa"
C_TEXT = "#1a2a33"
SPARTINA_C = "#2e8b57"
NOOBS_GREY = "#c9c9c9"
FP_C = "#d1495b"
FN_C = "#1f77b4"

CAVEAT_PRED = ("Model-predicted S. alterniflora probability/extent "
               "(CMSA_2020-trained U-Net) — NOT species ground truth.")
CAVEAT_NOOBS = ("Missing observation ≠ species absence (grey = "
                "NO_VALID_OBSERVATION, not zero).")
ATTRIB = ("Source: Sentinel-2 L2A SR (10 m native, aggregated to the 30 m "
          "analysis grid) · labels CMSA_2020/GEODATA_2020 (remote-sensing "
          "derived, not ground truth) · context: Natural Earth 50 m · "
          "checkpoint B_unet_k200_clu_s42_20261207 · inference "
          "run_phase5_p7_atlas.py.")

_NE: dict[str, gpd.GeoDataFrame] = {}


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path, buf: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# ---------------- checkpoints + normalization -----------------------------

def load_model(ckpt_dir: Path, in_channels: int = 4):
    ck = torch.load(ckpt_dir / "ckpt.pt", map_location="cpu")
    model = bench_models.make_model("unet", in_channels, 0)
    model.load_state_dict(ck["state_dict"])
    model.eval()
    return model


def reproduce_train_stats() -> tuple[dict, dict]:
    """Recompute the train-pool band statistics through the exact P2-B code
    path and cache them. The cache is only reused when the run config's
    dataset checksum re-verifies against the frozen queue."""
    cfg = json.load(open(CKPT_PRIMARY / "config.json"))
    run_id = cfg["run_id"]
    cache = OUT / f"NORM_STATS_{run_id}.json"
    spec = {"mode": cfg["mode"], "k": cfg["k"], "seed": cfg["seed"]}
    queue = bsc.load_queue()
    units = bsc.select_units(queue, spec)
    items = bsc.build_items(units)
    d_ck = bsc.dataset_checksum_b(items)
    provenance = {
        "run_id": run_id,
        "selection": {"mode": spec["mode"], "k": spec["k"], "seed": spec["seed"]},
        "dataset_checksum_recomputed": d_ck,
        "dataset_checksum_in_config": cfg.get("dataset_checksum"),
        "dataset_checksum_match": d_ck == cfg.get("dataset_checksum"),
        "n_items": len(items),
        "threshold_frozen": THR_FROZEN,
        "recipe": "compute_band_statistics over usable train items "
                  "(run_phase5_b_scaling.deep_train convention)",
    }
    if cache.exists():
        doc = json.load(open(cache))
        if doc["provenance"]["dataset_checksum_recomputed"] == d_ck:
            print(f"norm stats cache hit: {cache}")
            return doc["stats"], provenance
    if not provenance["dataset_checksum_match"]:
        raise RuntimeError(
            f"dataset checksum mismatch for {run_id}: {d_ck} != "
            f"{cfg.get('dataset_checksum')} — normalization provenance broken")
    samples, skipped = [], []
    for it in items:
        s = bsc.load_any_sample(it["cell_id"], it["product_id"],
                                it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    stats = ds.compute_band_statistics(samples)
    print(f"reproduced train stats over {len(samples)} usable items "
          f"(skipped {len(skipped)} empty)")
    json.dump({"stats": stats, "provenance": {**provenance,
               "n_usable_samples": len(samples), "generated_utc": utcnow()}},
              open(cache, "w"), indent=1)
    return stats, provenance


def predict_prob(bands: np.ndarray, valid: np.ndarray, band_names,
                 model, stats) -> np.ndarray:
    """Mirror of run_phase5_b_scaling.deep_train.deep_predict (normalize with
    train stats, reflect-pad to /32, sigmoid, crop, NaN restored)."""
    x = bands.copy()
    for i, name in enumerate(band_names):
        st = stats[name]
        m = np.isfinite(x[i])
        x[i][m] = (x[i][m] - st["mean"]) / st["std"]
    x = np.nan_to_num(x.astype(np.float32), nan=0.0)
    h = ((x.shape[1] + 31) // 32) * 32
    w = ((x.shape[2] + 31) // 32) * 32
    xt = TF.pad(torch.from_numpy(x.copy()),
                (0, w - x.shape[2], 0, h - x.shape[1]), mode="reflect")
    with torch.no_grad():
        logits = model(xt[None].to(DEVICE)).squeeze(1)
    prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
        :bands.shape[1], :bands.shape[2]].astype(np.float32)
    prob[~valid] = np.nan
    return prob


# ---------------- generic loaders (30 m analysis grid) ----------------------

def grid_30m_from_bounds(west: float, north: float, east: float,
                         south: float, crs) -> dict:
    """30 m analysis grid over a native footprint (aggregation DOWN only)."""
    w = int((east - west) // ds.ANALYSIS_M)
    h = int((north - south) // ds.ANALYSIS_M)
    return {"transform": from_origin(west, north, ds.ANALYSIS_M, ds.ANALYSIS_M),
            "crs": crs, "height": h, "width": w}


def read_s2_role_on_grid(src_dir: Path, product_id: str, role: str,
                         grid: dict, crs):
    """Reproject an S2 product role onto the 30 m grid: bands averaged (like
    read_eo_on_grid), validity averaged with the frozen subpixel gate."""
    token = {"sr": "_sr_", "valid": "_valid_"}[role]
    matches = sorted(src_dir.glob(f"*{product_id}{token}*"))
    if len(matches) != 1:
        raise FileNotFoundError(f"{product_id}{token}: {len(matches)} matches")
    H, W = grid["height"], grid["width"]
    if role == "valid":
        with rasterio.open(matches[0]) as vsrc:
            valid = np.full((H, W), 0.0, dtype=np.float32)
            rasterio.warp.reproject(
                rasterio.band(vsrc, 1), valid, src_transform=vsrc.transform,
                src_crs=vsrc.crs, dst_transform=grid["transform"], dst_crs=crs,
                dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                resampling=Resampling.average, dst_dtype=np.float32)
        return valid >= ds.VALID_SUBPIXEL_FRACTION
    with rasterio.open(matches[0]) as src:
        bands = np.full((src.count, H, W), np.nan, dtype=np.float32)
        for b in range(1, src.count + 1):
            rasterio.warp.reproject(
                rasterio.band(src, b), bands[b - 1],
                src_transform=src.transform, src_crs=src.crs,
                dst_transform=grid["transform"], dst_crs=crs,
                dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
                resampling=Resampling.average, dst_dtype=np.float32,
                src_nodata=None, dst_nodata=np.nan)
    bands[bands <= 0] = np.nan
    return bands


def load_label_on_grid(cell_id: str, source_key: str, grid: dict,
                       labels_dir: Path) -> dict:
    path = labels_dir / ds._cell_short(cell_id) / \
        ds.LABEL_SOURCES[source_key]["file"]
    if not path.exists():
        raise FileNotFoundError(path)
    H, W = grid["height"], grid["width"]
    fraction = np.full((H, W), np.nan, dtype=np.float32)
    occ = np.full((H, W), ds.UNKNOWN, dtype=np.uint8)
    with rasterio.open(path) as src:
        rasterio.warp.reproject(
            rasterio.band(src, 1), fraction, src_transform=src.transform,
            src_crs=src.crs, dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
            resampling=Resampling.average, dst_dtype=np.float32,
            src_nodata=float("nan"), dst_nodata=np.nan)
        rasterio.warp.reproject(
            rasterio.band(src, 2), occ, src_transform=src.transform,
            src_crs=src.crs, dst_transform=grid["transform"], dst_crs=grid["crs"],
            dst_resolution=(ds.ANALYSIS_M, ds.ANALYSIS_M),
            resampling=Resampling.nearest, dst_dtype=np.uint8)
    return {"fraction": fraction, "occ": occ}


# ---------------- product path / date helpers -------------------------------

def product_paths(product_id: str) -> dict[str, Path]:
    """Resolve sr/valid files for any product family (SD_/P83_/G2_/IH_)."""
    if product_id.startswith("SD_"):
        base, prefix = bsc.STAGE_D_PRODUCTS, "spartinaset_staged_"
    elif product_id.startswith("P83_"):
        base, prefix = pd_.PILOT_PRODUCTS_DIR, "spartinaset_pilot_"
    elif product_id.startswith("G2_"):
        base, prefix = G2_PRODUCTS, "spartinaset_g2_"
    elif product_id.startswith("IH_"):
        base, prefix = INTL_PRODUCTS, "spartinaset_intlh_"
    else:
        raise ValueError(product_id)
    out = {}
    for role, token in (("sr", "_sr_"), ("valid", "_valid_")):
        m = sorted(base.glob(f"{prefix}{product_id}{token}*"))
        if len(m) == 1:
            out[role] = m[0]
    if "sr" not in out:
        raise FileNotFoundError(f"sr file not found for {product_id}")
    return out


def obs_date_of_sr(sr_path: Path) -> str:
    """Actual observation date embedded in the sr filename (YYYYMMDD)."""
    m = re.search(r"_(sr|vvvh)_(\d{8})_", sr_path.name)
    if not m:
        return "UNKNOWN"
    d = m.group(2)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def obs_month_of_sr(sr_path: Path) -> str:
    d = obs_date_of_sr(sr_path).replace("-", "")
    return d[:6] if d != "UNKNOWN" else "UNKNOWN"


def g2_obs_date(pid: str) -> str:
    m = json.load(open(G2_MANIFESTS / f"{pid}.json"))
    for s in m["bundle"]["payload"].get("source_scene_ids", []):
        mm = re.match(r"^(\d{8})T", s)
        if mm:
            d = mm.group(1)
            return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return "UNKNOWN"


# ---------------- region selection ------------------------------------------

def cmsa_positive_px(lab_dir: Path) -> int:
    with rasterio.open(lab_dir / "CMSA_2020_30m.tif") as src:
        frac = src.read(1).astype(np.float32)
    return int((frac >= 0.90).sum())


def label_dir_of(cell_id: str) -> Path:
    short = ds._cell_short(cell_id)
    if (pd_.PILOT_LABELS_DIR / short).is_dir():
        return pd_.PILOT_LABELS_DIR / short
    return bsc.STAGE_D_LABELS / short


def select_region_cells() -> list[dict]:
    """Deterministic: per province, the dev unit with the largest CMSA_2020
    positive area among units having BOTH label supports on disk and ≥1
    on-disk QA-passed S2 product (sr+valid); G2 management cells excluded."""
    queue = bsc.load_queue()
    chosen = []
    for key, prov, label in REGION_PROVINCES:
        best = None
        for u in queue["dev_queue"]:
            if u["province"] != prov or u["cell_id"] in G2_CELL_IDS:
                continue
            lab_dir = label_dir_of(u["cell_id"])
            if not (lab_dir / "CMSA_2020_30m.tif").exists() or \
               not (lab_dir / "GEODATA_2020_30m.tif").exists():
                continue
            s2 = [p["product_id"] for p in u["products"]
                  if p["sensor"] == "sentinel2" and p["qa_gate_pass"]
                  and _product_on_disk(p["product_id"])]
            if not s2:
                continue
            pos = cmsa_positive_px(lab_dir)
            if pos <= 0:
                continue
            if best is None or pos > best[0]:
                best = (pos, u, s2, lab_dir)
        if best is None:
            print(f"[select] {prov}: NO eligible unit — DATA_BOUND")
            continue
        pos, u, s2, lab_dir = best
        order = {"MID": 0, "LATE": 1, "EARLY": 2}
        ter = {re.search(r"_S2_\d{4}_([EMLE])$", p).group(1): p for p in s2
               if re.search(r"_S2_\d{4}_([EMLE])$", p)}
        pid = ter.get("MID") or ter.get("LATE") or ter.get("EARLY") or s2[0]
        chosen.append({"region_key": key, "province": prov, "label": label,
                       "cell_id": u["cell_id"], "product_id": pid,
                       "labels_dir": lab_dir, "cmsa_pos_px": int(pos),
                       "coastal_segment": u["coastal_segment"]})
        print(f"[select] {key}: {u['cell_id']} {pid} cmsa_pos_px={pos}")
    return chosen


def _product_on_disk(product_id: str) -> bool:
    try:
        product_paths(product_id)
        return True
    except FileNotFoundError:
        return False


# ---------------- geometry / cartography helpers ----------------------------

def grid_bounds_wgs84(grid: dict) -> tuple[float, float, float, float, float]:
    """(lon0, lon1, lat0, lat1, center_lat) of the analysis grid."""
    t = grid["transform"]
    H, W = grid["height"], grid["width"]
    xs = [t.c, t.c + t.a * W, t.c, t.c + t.a * W]
    ys = [t.f, t.f, t.f + t.e * H, t.f + t.e * H]
    lons, lats = warp_transform(grid["crs"], "EPSG:4326", xs, ys)
    return (min(lons), max(lons), min(lats), max(lats), float(np.mean(lats)))


def ne_layer(key: str) -> gpd.GeoDataFrame:
    if key not in _NE:
        _NE[key] = gpd.read_file(NE_CACHE / key)
    return _NE[key]


def setup_map_ax(ax, extent):
    ax.set_facecolor(C_LAND)
    ocean = ne_layer("ocean_50m")
    if len(ocean):
        ocean.plot(ax=ax, color=C_OCEAN, zorder=0)
    lon0, lon1, lat0, lat1 = extent
    prov = ne_layer("provinces_50m").cx[lon0 - 1:lon1 + 1, lat0 - 1:lat1 + 1]
    if len(prov):
        prov.boundary.plot(ax=ax, color=C_PROV, linewidth=0.5, zorder=7,
                           alpha=0.85)
    coast = ne_layer("coast_50m").cx[lon0 - 1:lon1 + 1, lat0 - 1:lat1 + 1]
    if len(coast):
        coast.plot(ax=ax, color="#ff9d45", linewidth=1.0, zorder=8)
    step = 0.05 if (lon1 - lon0) < 0.45 else 0.1
    ax.set_xticks(np.arange(np.ceil(lon0 / step) * step, lon1, step))
    ax.set_yticks(np.arange(np.ceil(lat0 / step) * step, lat1, step))
    ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f°E"))
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f°N"))
    ax.tick_params(labelsize=5.5, colors=C_TEXT, length=2)
    ax.grid(color=C_GRAT, linewidth=0.4, alpha=0.5, zorder=6)
    for s in ax.spines.values():
        s.set_color(C_COAST)
    ax.set_xlim(lon0, lon1)
    ax.set_ylim(lat0, lat1)
    ax.set_aspect("equal")


def add_scalebar(ax, km, ref_lat, x_frac=0.10, y_frac=0.075):
    lon0, lon1, lat0, lat1 = ax.get_xlim() + ax.get_ylim()
    deg_per_km = 1.0 / (111.32 * np.cos(np.deg2rad(ref_lat)))
    w = km * deg_per_km
    x = lon0 + (lon1 - lon0) * x_frac
    y = lat0 + (lat1 - lat0) * y_frac
    ax.plot([x, x + w], [y, y], color="black", lw=2.2, zorder=10)
    for xx in (x, x + w):
        ax.plot([xx, xx], [y - w * 0.08, y + w * 0.08], color="black",
                lw=1.4, zorder=10)
    ax.text(x + w / 2, y + w * 0.12, f"{km:g} km", ha="center", va="bottom",
            fontsize=5.5, color="black", zorder=10)


def add_north_arrow(ax, x_frac=0.94, y_frac=0.90):
    lon0, lon1 = ax.get_xlim()
    lat0, lat1 = ax.get_ylim()
    x = lon0 + (lon1 - lon0) * x_frac
    y = lat0 + (lat1 - lat0) * y_frac
    d = (lat1 - lat0) * 0.06
    ax.annotate("", xy=(x, y + d), xytext=(x, y - d),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.4),
                zorder=10)
    ax.text(x, y + d * 1.12, "N", ha="center", fontsize=7, color="black",
            weight="bold", zorder=10)


def obs_stamp(ax, obs_date: str, extra: str = ""):
    lon0, lon1 = ax.get_xlim()
    lat0, lat1 = ax.get_ylim()
    ax.text(lon0 + (lon1 - lon0) * 0.02, lat1 - (lat1 - lat0) * 0.015,
            f"Sentinel-2 · obs {obs_date} · 10 m native → 30 m grid{extra}",
            fontsize=5, va="top", ha="left", color=C_TEXT,
            bbox=dict(fc="white", ec="none", alpha=0.8, pad=1.2), zorder=11)


def add_inset(fig, extent, rect=(0.045, 0.045, 0.115, 0.19)):
    ax = fig.add_axes(rect, zorder=20)
    countries = ne_layer("countries_50m")
    countries.cx[72:136, 16:55].plot(ax=ax, color="#dfe7e2", ec="#8aa0aa",
                                     lw=0.3)
    prov = ne_layer("provinces_50m")
    prov.cx[72:136, 16:55].boundary.plot(ax=ax, color="#b8c8cf", lw=0.2)
    lon0, lon1, lat0, lat1 = extent
    ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0,
                           fill=False, ec=FP_C, lw=1.1, zorder=5))
    ax.set_xlim(72, 136)
    ax.set_ylim(16, 55)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor(C_COAST)
    ax.set_title("location", fontsize=5, color=C_TEXT)
    return ax


def true_color_rgb(bands, valid):
    """(H,W,3) 2%-stretched B4/B3/B2; invalid px neutral grey."""
    tc = np.stack([np.nan_to_num(bands[2], nan=0.0),
                   np.nan_to_num(bands[1], nan=0.0),
                   np.nan_to_num(bands[0], nan=0.0)], axis=-1)
    for i in range(3):
        v = tc[..., i][valid]
        lo, hi = np.nanpercentile(v, [2, 98]) if v.size else (0, 1)
        tc[..., i] = np.clip((tc[..., i] - lo) / max(hi - lo, 1e-6), 0, 1)
    tc[~valid] = 0.42
    return tc


def rgba_layer(shape, color, mask, alpha=0.9):
    """(H,W,4) RGBA with mask-True pixels colored, others transparent."""
    img = np.zeros(shape + (4,), dtype=np.float32)
    img[mask] = (*mcolors.to_rgb(color), alpha)
    return img


def noobs_overlay(ax, valid, extent, H, W):
    bad = ~valid
    if bad.any():
        img = rgba_layer((H, W), NOOBS_GREY, bad, alpha=0.55)
        ax.imshow(img, extent=extent, origin="upper", zorder=5,
                  interpolation="nearest")


def legend_north(ax, handles):
    ax.legend(handles=handles, loc="lower right", fontsize=4.8,
              framealpha=0.85)


def fig_caveat_footer(fig, note: str = ""):
    if note:
        fig.text(0.5, 0.012, note, ha="center", va="bottom", fontsize=5.4,
                 color="#6b4b3a", style="italic", wrap=True)
    fig.text(0.005, 0.045, ATTRIB, fontsize=4.8, color="#55636b", wrap=True)


# ---------------- region panel pipeline --------------------------------------

def grid_for_product(cell_id: str, product_id: str) -> dict:
    if product_id.startswith("SD_"):
        return bsc.staged_analysis_grid_for_cell(cell_id)
    if product_id.startswith("P83_"):
        return pd_.pilot_analysis_grid_for_cell(cell_id)
    raise ValueError(product_id)


def render_region_panel(kind, fig, ax, D, sel):
    """Draw one region panel onto ax. kind in P1..P8."""
    extent, H, W = D["extent"], D["H"], D["W"]
    s = D["sample"]
    setup_map_ax(ax, extent)
    if kind == "P1":
        ax.imshow(D["tc"], extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        obs_stamp(ax, D["obs_date"])
        ax.set_title("P1 · Sentinel-2 true colour (B4/B3/B2)", fontsize=7,
                     color=C_TEXT)
        add_north_arrow(ax)
        add_scalebar(ax, 2.0, D["ref_lat"])
        add_inset(fig, extent)
    elif kind == "P2":
        img = np.zeros((H, W, 4), dtype=np.float32)
        img[s.label == 1] = (*mcolors.to_rgb(SPARTINA_C), 0.85)
        img[s.label == 0] = (*mcolors.to_rgb("#f2e9c9"), 0.30)
        img[s.label == 255] = (*mcolors.to_rgb(NOOBS_GREY), 0.40)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        legend_north(ax, [Patch(fc=SPARTINA_C, label="CMSA_2020 positive"),
                          Patch(fc="#f2e9c9", label="background (weak)"),
                          Patch(fc=NOOBS_GREY, label="no label / unknown")])
        ax.set_title("P2 · CMSA_2020 reference (silver, RS-derived)",
                     fontsize=7, color=C_TEXT)
    elif kind == "P3":
        pm = np.ma.masked_where(~s.valid, D["p42"])
        im = ax.imshow(pm, extent=extent, origin="upper", cmap="viridis",
                       vmin=0, vmax=1, zorder=4, interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=5)
        cb.set_label("P(S. alterniflora)", fontsize=5.5)
        ax.set_title("P3 · predicted probability (U-Net s42)", fontsize=7,
                     color=C_TEXT)
    elif kind == "P4":
        ax.imshow(rgba_layer((H, W), SPARTINA_C, D["b42"], 0.9), extent=extent,
                  origin="upper", zorder=4, interpolation="nearest")
        legend_north(ax, [Patch(fc=SPARTINA_C, label=
                    f"predicted @thr={THR_FROZEN:.2f} "
                    f"({D['pred_km2']:.2f} km²)")])
        ax.set_title(f"P4 · binary segmentation @ frozen thr "
                     f"({D['pred_km2']:.2f} km²)", fontsize=7, color=C_TEXT)
    elif kind == "P5":
        um = np.ma.masked_where(~s.valid, D["unc"])
        im = ax.imshow(um, extent=extent, origin="upper", cmap="magma",
                       vmin=0, vmax=1, zorder=4, interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=5)
        cb.set_label("|P(s42) − P(s17)|", fontsize=5.5)
        ax.set_title(f"P5 · uncertainty: seed disagreement "
                     f"(>0.5: {100 * D['dis_frac']:.1f}% of valid px)",
                     fontsize=7, color=C_TEXT)
    elif kind == "P6":
        img = np.zeros((H, W, 4), dtype=np.float32)
        g2s = D["geodata"]
        both = s.eval_mask & g2s.eval_mask
        img[both & (s.label == 1) & (g2s.label == 1)] = \
            (*mcolors.to_rgb("#2a9d8f"), 0.9)
        img[both & (s.label == 1) & (g2s.label != 1)] = \
            (*mcolors.to_rgb(FP_C), 0.9)
        img[both & (s.label != 1) & (g2s.label == 1)] = \
            (*mcolors.to_rgb(FN_C), 0.9)
        img[both & (s.label == 0) & (g2s.label == 0)] = \
            (*mcolors.to_rgb("#e8e3d1"), 0.35)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        legend_north(ax, [Patch(fc="#2a9d8f", label="both positive"),
                          Patch(fc=FP_C, label="CMSA_2020 only"),
                          Patch(fc=FN_C, label="GEODATA_2020 only"),
                          Patch(fc="#e8e3d1", label="both background")])
        ax.set_title("P6 · reference disagreement CMSA_2020 vs GEODATA_2020",
                     fontsize=7, color=C_TEXT)
    elif kind == "P7":
        img = np.zeros((H, W, 4), dtype=np.float32)
        img[s.valid] = (*mcolors.to_rgb("#cfe3ef"), 1.0)
        img[s.eval_mask] = (*mcolors.to_rgb("#7fb2c9"), 1.0)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        legend_north(ax, [Patch(fc="#cfe3ef", label="S2 observed (valid)"),
                          Patch(fc="#7fb2c9", label="label-evaluable (CMSA)"),
                          Patch(fc=NOOBS_GREY,
                                label="NO_VALID_OBSERVATION")])
        ax.set_title(f"P7 · effective observation coverage "
                     f"({100 * D['cov_frac']:.1f}% valid)", fontsize=7,
                     color=C_TEXT)
    elif kind == "P8":
        ax.imshow(D["tc"], extent=extent, origin="upper", zorder=3,
                  interpolation="nearest")
        for mask, kind_lbl, color in (
                (D["is_fp"], "FP", FP_C), (D["is_fn"], "FN", FN_C)):
            if not mask.any():
                continue
            cc, n = ndimage.label(mask)
            if not n:
                continue
            sizes = ndimage.sum(mask, cc, range(1, n + 1))
            for idx in np.argsort(sizes)[::-1][:3]:
                if sizes[idx] < 5:
                    continue
                cmask = cc == (idx + 1)
                ys, xs = np.where(cmask)
                lon_c = extent[0] + (xs.mean() / W) * (extent[1] - extent[0])
                lat_c = extent[3] - (ys.mean() / H) * (extent[3] - extent[2])
                ax.contour(np.ma.masked_where(~cmask, np.ones((H, W))),
                           levels=[0.5], colors=color, linewidths=1.2,
                           extent=extent, origin="upper", zorder=7)
                ax.annotate(
                    f"{'FP model-only' if kind_lbl == 'FP' else 'FN ref-only'} "
                    f"{sizes[idx] * PX_KM2:.3f} km²",
                    xy=(lon_c, lat_c), xytext=(8, 10),
                    textcoords="offset points", fontsize=5, color=color,
                    weight="bold",
                    bbox=dict(fc="white", ec=color, lw=0.5, alpha=0.85,
                              pad=1.0),
                    arrowprops=dict(arrowstyle="->", color=color, lw=0.7),
                    zorder=12)
        legend_north(ax, [Patch(fc=FP_C, label="FP: model-only"),
                          Patch(fc=FN_C, label="FN: reference-only")])
        ax.set_title("P8 · largest prediction-vs-reference errors "
                     "(valid, labelled px)", fontsize=7, color=C_TEXT)
    noobs_overlay(ax, s.valid, extent, H, W)
    add_scalebar(ax, 2.0, D["ref_lat"]) if kind != "P1" else None


PANEL_SPECS = [
    ("P1", "TRUECOLOR"), ("P2", "CMSA_REF"), ("P3", "PROB"),
    ("P4", "BINARY"), ("P5", "UNCERTAINTY"), ("P6", "REF_DISAGREEMENT"),
    ("P7", "COVERAGE"), ("P8", "ERRORS"),
]


def region_pipeline(sel: dict, model42, model17, stats) -> tuple[dict, dict]:
    cell, pid = sel["cell_id"], sel["product_id"]
    paths = product_paths(pid)
    region = REGION_KEY_BY_SEGMENT[sel["coastal_segment"]]
    print(f"[region] {sel['region_key']}: {cell} {pid}")
    s = bsc.load_any_sample(cell, pid, "CMSA_2020", region)
    g2s = bsc.load_any_sample(cell, pid, "GEODATA_2020", region)
    grid = grid_for_product(cell, pid)
    ext = grid_bounds_wgs84(grid)
    extent, ref_lat = ext[:4], ext[4]
    H, W = s.label.shape

    p42 = predict_prob(s.x, s.valid, s.band_names, model42, stats)
    p17 = predict_prob(s.x, s.valid, s.band_names, model17, stats)
    b42 = (p42 >= THR_FROZEN) & s.valid
    unc = np.abs(p42 - p17)
    valid_finite = s.valid & np.isfinite(p42) & np.isfinite(p17)
    dis_frac = float(np.mean((unc > 0.5)[valid_finite])) if valid_finite.any() \
        else 0.0

    D = {
        "sample": s, "geodata": g2s, "extent": extent, "ref_lat": ref_lat,
        "H": H, "W": W, "p42": p42, "p17": p17, "b42": b42, "unc": unc,
        "tc": true_color_rgb(s.x, s.valid), "obs_date": obs_date_of_sr(paths["sr"]),
        "pred_km2": float(np.nansum(b42) * PX_KM2),
        "cov_frac": float(s.valid.mean()),
        "dis_frac": dis_frac,
        "is_fp": s.valid & (s.label != 255) & (s.label != 1) & b42,
        "is_fn": s.valid & (s.label == 1) & ~b42,
    }

    # individual stable-name panels (300 dpi)
    month = obs_month_of_sr(paths["sr"])
    for kind, name in PANEL_SPECS:
        f = plt.figure(figsize=(6.2, 6.0))
        f.subplots_adjust(left=0.03, right=0.97, top=0.92, bottom=0.145)
        ax = f.add_subplot(111)
        render_region_panel(kind, f, ax, D, sel)
        fig_caveat_footer(f, CAVEAT_PRED + " " + CAVEAT_NOOBS)
        out = OUT / f"ATLAS_{sel['region_key']}_{month}_{kind}_{name}.png"
        f.savefig(out, dpi=300, facecolor="white")
        plt.close(f)

    # combined 8-panel figure
    f = plt.figure(figsize=(19.0, 10.4))
    f.subplots_adjust(left=0.03, right=0.97, top=0.90, bottom=0.095,
                      wspace=0.24, hspace=0.34)
    f.suptitle(
        f"Spartina alterniflora — model inference atlas: {sel['province']} "
        f"({sel['label']}) · cell {cell.removeprefix('CNA10K-')} · product "
        f"{pid} · obs {D['obs_date']}", fontsize=11.5, color=C_TEXT,
        weight="bold")
    for i, (kind, name) in enumerate(PANEL_SPECS):
        ax = f.add_subplot(2, 4, i + 1)
        render_region_panel(kind, f, ax, D, sel)
    fig_caveat_footer(f, CAVEAT_PRED + " " + CAVEAT_NOOBS)
    combined = OUT / f"ATLAS_REGION_{sel['region_key']}_PANELS.png"
    f.savefig(combined, dpi=300, facecolor="white")
    plt.close(f)

    metrics = {
        "cell_id": cell, "product_id": pid, "region": sel["region_key"],
        "province": sel["province"], "obs_date": D["obs_date"],
        "thr_frozen": THR_FROZEN,
        "pred_km2_thr_frozen": round(D["pred_km2"], 4),
        "ref_cmsa_km2_grid": round(float((s.label == 1).sum() * PX_KM2), 4),
        "ref_cmsa_km2_eval": round(float(((s.label == 1) & s.eval_mask).sum()
                                         * PX_KM2), 4),
        "valid_frac": round(D["cov_frac"], 4),
        "unc_mean_abs_seed_diff": (float(np.nanmean(unc[s.valid]))
                                   if s.valid.any() else None),
        "unc_disagree_gt05_frac": dis_frac,
        "unc_margin_stats": _margin_stats(p42, s.valid),
        "top_errors": _top_errors(D["is_fp"], D["is_fn"]),
        "extent_wgs84": [round(v, 5) for v in extent],
    }
    return sel, {"metrics": metrics, "paths": paths}


def _margin_stats(p, valid) -> dict:
    if not valid.any():
        return {}
    m = np.abs(p[valid] - 0.5)
    return {"mean": round(float(np.nanmean(m)), 4),
            "p90": round(float(np.nanpercentile(m, 90)), 4),
            "frac_near_05_lt0p1": round(float(np.mean(m < 0.1)), 4)}


def _top_errors(is_fp, is_fn) -> list[dict]:
    out = []
    for mask, kind in ((is_fp, "false_positive"), (is_fn, "false_negative")):
        if not mask.any():
            continue
        cc, n = ndimage.label(mask)
        if not n:
            continue
        sizes = ndimage.sum(mask, cc, range(1, n + 1))
        for idx in np.argsort(sizes)[::-1][:3]:
            if sizes[idx] < 5:
                continue
            out.append({"kind": kind, "area_km2": round(
                float(sizes[idx]) * PX_KM2, 4), "n_px": int(sizes[idx])})
    return out[:4]


# ---------------- management cases -------------------------------------------

def load_g2_on_pilot_grid(cell_id: str, pid: str) -> dict:
    """G2 2024/2025 product reprojected onto the pilot 30 m label-support
    grid (same analysis-grid recipe as training)."""
    grid = pd_.pilot_analysis_grid_for_cell(cell_id)
    bands = read_s2_role_on_grid(G2_PRODUCTS, pid, "sr", grid, grid["crs"])
    valid = read_s2_role_on_grid(G2_PRODUCTS, pid, "valid", grid, grid["crs"])
    out = {"cell_id": cell_id, "product_id": pid, "bands": bands,
           "valid": valid, "grid": grid, "band_names": ds.OPTICAL_BANDS["s2"]}
    try:
        lab = load_label_on_grid(cell_id, "CMSA_2020", grid,
                                 pd_.PILOT_LABELS_DIR)
        out["label"], out["eval_mask"] = ds.binary_label(
            lab["fraction"], lab["occ"], "CMSA")
    except FileNotFoundError:
        out["label"], out["eval_mask"] = None, None
    return out


def management_case(cell_id: str, event: str, models, stats) -> dict:
    """pilot83 2020 baseline vs G2 2024 (pre/mid caveat) vs G2 2025 (post)."""
    print(f"[case] {cell_id} ({event})")
    stages = []
    pilot = pd_.pilot_index()
    p83_ids = sorted(p["product_id"] for p in pilot.values()
                     if p["cell_id"] == cell_id and
                     p["sensor"] == "sentinel2" and
                     "_S2_2020_" in p["product_id"])
    ter = {}
    for p in p83_ids:
        m = re.search(r"_S2_2020_([EMLE])$", p)
        if m:
            ter.setdefault(m.group(1), p)
    base_pid = ter.get("M") or ter.get("L") or ter.get("E")
    if not base_pid:
        raise RuntimeError(f"no pilot83 2020 S2 product for {cell_id}")
    s0 = pd_.load_pilot_sample(cell_id, base_pid, "CMSA_2020",
                               "East_China_Sea")
    stages.append({"label": "2020 baseline (pilot83)", "product_id": base_pid,
                   "smp": s0, "obs": obs_date_of_sr(
                       product_paths(base_pid)["sr"])})

    g2 = json.load(open(G2_INDEX))
    for year in (2024, 2025):
        cands = sorted(p["product_id"] for p in g2["products"]
                       if p["cell_id"] == cell_id and
                       p["sensor"] == "sentinel2" and p["qa_gate_pass"] and
                       p["year"] == year)
        pid = next((x for x in cands if x.endswith("_M")), None) or \
            next((x for x in cands if x.endswith("_L")), None) or cands[0]
        stages.append({"label": f"{year} (G2, {'MID' if pid.endswith('_M') else 'LATE'})",
                       "product_id": pid, "smp": load_g2_on_pilot_grid(cell_id, pid),
                       "obs": g2_obs_date(pid)})

    rows, panels = [], []
    for st in stages:
        smp = st["smp"]
        if isinstance(smp, dict):
            bands, valid = smp["bands"], smp["valid"]
            names, grid = smp["band_names"], smp["grid"]
        else:
            bands, valid, names = smp.x, smp.valid, smp.band_names
            grid = grid_for_product(cell_id, st["product_id"])
        p42 = predict_prob(bands, valid, names, models[0], stats)
        p17 = predict_prob(bands, valid, names, models[1], stats)
        b42 = (p42 >= THR_FROZEN) & valid
        rows.append({"stage": st["label"], "product_id": st["product_id"],
                     "obs_date": st["obs"],
                     "pred_km2_thr_frozen": round(float(np.nansum(b42) * PX_KM2), 4),
                     "pred_px": int(np.nansum(b42)),
                     "valid_frac": round(float(valid.mean()), 4),
                     "unc_mean_abs_seed_diff": (float(np.nanmean(
                         np.abs(p42 - p17)[valid])) if valid.any() else None)})
        ext = grid_bounds_wgs84(grid)
        panels.append({"stage": st, "prob": p42, "binary": b42, "smp": smp,
                       "extent": ext[:4], "ref_lat": ext[4]})
    s0 = stages[0]["smp"]
    return {"cell_id": cell_id, "event": event, "rows": rows,
            "ref_cmsa_2020_km2": round(float((s0.label == 1).sum() * PX_KM2), 4),
            "panels": panels}


def render_case_figure(case: dict) -> Path:
    cell = case["cell_id"].removeprefix("CNA10K-")
    n = len(case["panels"])
    fig, axes = plt.subplots(n, 4, figsize=(16.6, 4.2 * n))
    axes = np.atleast_2d(axes)
    fig.subplots_adjust(left=0.055, right=0.965, top=0.90, bottom=0.135,
                        wspace=0.26, hspace=0.36)
    fig.suptitle(
        f"Management case {cell} · event {case['event']} — 2020 baseline "
        f"(pilot83) vs G2 2024 vs G2 2025 (model inference, CMSA_2020-trained)",
        fontsize=10.5, weight="bold", color=C_TEXT)
    for r, p in enumerate(case["panels"]):
        extent = p["extent"]
        smp = p["smp"]
        if isinstance(smp, dict):
            bands, valid = smp["bands"], smp["valid"]
            lab = smp["label"]
        else:
            bands, valid, lab = smp.x, smp.valid, smp.label
        for c in range(4):
            setup_map_ax(axes[r, c], extent)
            add_scalebar(axes[r, c], 2.0, p["ref_lat"])
            if r == 0:
                add_north_arrow(axes[r, c])
        axes[r, 0].imshow(true_color_rgb(bands, valid), extent=extent,
                          origin="upper", zorder=4, interpolation="nearest")
        obs_stamp(axes[r, 0], p["stage"]["obs"])
        axes[r, 0].set_ylabel(
            f"{p['stage']['label']}\n{p['stage']['product_id']}", fontsize=6.5)
        if r == 0:
            for c, t in enumerate(("true colour", "predicted probability",
                                   f"predicted extent @thr={THR_FROZEN:.2f}",
                                   "CMSA_2020 reference (2020 vintage)")):
                axes[r, c].set_title(t, fontsize=7.5, color=C_TEXT)
        pm = np.ma.masked_where(~valid, p["prob"])
        im = axes[r, 1].imshow(pm, extent=extent, origin="upper", cmap="viridis",
                               vmin=0, vmax=1, zorder=4, interpolation="nearest")
        if r == 0:
            cb = fig.colorbar(im, ax=axes[r, 1], fraction=0.04, pad=0.02)
            cb.ax.tick_params(labelsize=5)
        axes[r, 2].imshow(rgba_layer(valid.shape, SPARTINA_C, p["binary"], 0.9),
                          extent=extent, origin="upper", zorder=4,
                          interpolation="nearest")
        axes[r, 2].text(0.02, 0.02, f"{float(np.nansum(p['binary']) * PX_KM2):.2f} km²",
                        transform=axes[r, 2].transAxes, fontsize=6,
                        bbox=dict(fc="white", alpha=0.85, ec="none"))
        ref_img = np.zeros(valid.shape + (4,), dtype=np.float32)
        if lab is not None:
            ref_img[lab == 1] = (*mcolors.to_rgb(SPARTINA_C), 0.85)
            ref_img[lab == 0] = (*mcolors.to_rgb("#f2e9c9"), 0.30)
            ref_img[lab == 255] = (*mcolors.to_rgb(NOOBS_GREY), 0.40)
            axes[r, 3].imshow(ref_img, extent=extent, origin="upper", zorder=4,
                              interpolation="nearest")
        if r == n - 1:
            axes[r, 3].legend(handles=[
                Patch(fc=SPARTINA_C, label="CMSA_2020 positive (2020)"),
                Patch(fc=NOOBS_GREY, label="no label")],
                loc="lower right", fontsize=5, framealpha=0.85)
        for c in range(4):
            noobs_overlay(axes[r, c], valid, extent, *valid.shape)
    fig_caveat_footer(
        fig, CAVEAT_PRED + " Change between dates may be treatment-driven "
        "AND phenology/tide-driven; M3 2024-autumn = PRE-treatment (treatment "
        "started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); "
        "2025 = post-treatment; reference is the 2020-vintage CMSA_2020 — "
        "not contemporaneous. " + CAVEAT_NOOBS)
    out = OUT / f"ATLAS_CASE_{cell}_PANELS.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    return out


# ---------------- international ----------------------------------------------

def intl_points_for_cell(cell_doc: dict) -> list[dict]:
    """S3 presence-only occurrence points inside the cell bounds, extracted
    from the landed GBIF evidence bundles."""
    import gzip
    lon0, lat0, lon1, lat1 = cell_doc["bounds_wgs84"]
    pts = []
    for ev in cell_doc.get("evidence_paths_sha256", []):
        path = REPO / ev.split(":")[0]
        if not path.exists():
            continue
        doc = json.load(gzip.open(path))
        for r in doc.get("records", []):
            la, lo = r.get("decimalLatitude"), r.get("decimalLongitude")
            if la is None or lo is None:
                continue
            if lon0 <= lo <= lon1 and lat0 <= la <= lat1:
                pts.append({"lon": lo, "lat": la, "year": r.get("year"),
                            "species": r.get("species") or
                            r.get("acceptedScientificName")})
    return pts


def load_intl_sample(cell_doc: dict, pid: str) -> dict:
    """Intl cell: native per-region UTM sr/valid aggregated DOWN to the 30 m
    analysis grid (training-resolution-consistent inference)."""
    matches = sorted(INTL_PRODUCTS.glob(f"spartinaset_intlh_{pid}_sr_*"))
    assert len(matches) == 1, (pid, len(matches))
    with rasterio.open(matches[0]) as src:
        west, south, east, north = src.bounds
        crs = src.crs
    grid = grid_30m_from_bounds(west, north, east, south, crs)
    return {"cell_id": cell_doc["cell_id"], "product_id": pid,
            "bands": read_s2_role_on_grid(INTL_PRODUCTS, pid, "sr", grid, crs),
            "valid": read_s2_role_on_grid(INTL_PRODUCTS, pid, "valid", grid, crs),
            "grid": grid, "band_names": ds.OPTICAL_BANDS["s2"],
            "region": cell_doc["region"], "epsg": cell_doc.get("epsg")}


def intl_pipeline(models, stats) -> list[dict]:
    idx = json.load(open(INTL_INDEX))
    plan = json.load(open(INTL_PLAN))
    plan_cells = {c["cell_id"]: c for c in plan["cells"]}
    landed = sorted({p["cell_id"] for p in idx["products"]
                     if p["sensor"] == "sentinel2" and p["qa_gate_pass"]})
    out = []
    for cell_id in landed:
        cd = plan_cells.get(cell_id)
        if cd is None:
            print(f"[intl] {cell_id}: not in plan — skipped (DATA_BOUND)")
            continue
        pids = sorted(p["product_id"] for p in idx["products"]
                      if p["cell_id"] == cell_id and
                      p["sensor"] == "sentinel2" and p["qa_gate_pass"])
        pid = next((x for x in pids if x.endswith("_M")), None) or \
            next((x for x in pids if x.endswith("_L")), None) or pids[0]
        print(f"[intl] {cell_id} ({cd['region']}) {pid}")
        smp = load_intl_sample(cd, pid)
        valid = smp["valid"]
        p42 = predict_prob(smp["bands"], valid, smp["band_names"], models[0], stats)
        p17 = predict_prob(smp["bands"], valid, smp["band_names"], models[1], stats)
        b42 = (p42 >= THR_FROZEN) & valid
        pts = intl_points_for_cell(cd)
        ext = grid_bounds_wgs84(smp["grid"])
        rec = {"cell_id": cell_id, "region": cd["region"],
               "epsg": cd.get("epsg"), "product_id": pid,
               "obs_date": obs_date_of_sr(product_paths(pid)["sr"]),
               "pred_km2_thr_frozen": round(float(np.nansum(b42) * PX_KM2), 4),
               "valid_frac": round(float(valid.mean()), 4),
               "n_presence_points": len(pts),
               "presence_points_semantics": "PRESENCE_ONLY_OCCURRENCE_POINTS "
                                            "(GBIF S3 evidence) — never "
                                            "pixel or segmentation labels",
               "unc_mean_abs_seed_diff": (float(np.nanmean(
                   np.abs(p42 - p17)[valid])) if valid.any() else None),
               "sample": smp, "prob": p42, "binary": b42, "points": pts,
               "extent": ext[:4], "ref_lat": ext[4]}
        render_intl_figure(rec)
        out.append(rec)
    return out


def render_intl_figure(rec: dict) -> Path:
    cell = rec["cell_id"].removeprefix("IH10K-")
    extent = rec["extent"]
    smp = rec["sample"]
    bands, valid = smp["bands"], smp["valid"]
    H, W = valid.shape
    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.6))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.84, bottom=0.155,
                        wspace=0.26)
    fig.suptitle(
        f"International exploratory · {rec['region']} · cell {cell} · UTM "
        f"EPSG:{rec['epsg']} (shown in WGS84) · obs {rec['obs_date']} · "
        f"zero-shot CMSA_2020-trained inference", fontsize=9, weight="bold",
        color=C_TEXT)
    for c, ax in enumerate(axes):
        setup_map_ax(ax, extent)
        add_scalebar(ax, 2.0, rec["ref_lat"])
        if c == 0:
            add_north_arrow(ax)
    axes[0].imshow(true_color_rgb(bands, valid), extent=extent, origin="upper",
                   zorder=4, interpolation="nearest")
    axes[0].set_title("S2 true colour", fontsize=7.5, color=C_TEXT)
    obs_stamp(axes[0], rec["obs_date"])
    pm = np.ma.masked_where(~valid, rec["prob"])
    im = axes[1].imshow(pm, extent=extent, origin="upper", cmap="viridis",
                        vmin=0, vmax=1, zorder=4, interpolation="nearest")
    cb = fig.colorbar(im, ax=axes[1], fraction=0.04, pad=0.02)
    cb.ax.tick_params(labelsize=5)
    axes[1].set_title("predicted probability (CMSA_2020-trained)", fontsize=7.5,
                      color=C_TEXT)
    axes[2].imshow(rgba_layer((H, W), SPARTINA_C, rec["binary"], 0.9),
                   extent=extent, origin="upper", zorder=4,
                   interpolation="nearest")
    if rec["points"]:
        axes[2].scatter([p["lon"] for p in rec["points"]],
                        [p["lat"] for p in rec["points"]], s=16,
                        facecolors="none", edgecolors="#e07a1f", linewidths=1.0,
                        zorder=8,
                        label=f"presence-only points (n={len(rec['points'])}, "
                              f"GBIF S3)")
        axes[2].legend(loc="lower right", fontsize=5, framealpha=0.85)
    axes[2].set_title(f"binary @thr={THR_FROZEN:.2f} "
                      f"({rec['pred_km2_thr_frozen']:.2f} km²)", fontsize=7.5,
                      color=C_TEXT)
    for ax in axes:
        noobs_overlay(ax, valid, extent, H, W)
    fig_caveat_footer(
        fig, "EXPLORATORY ZERO-SHOT transfer: model trained on China coast "
        "2020 (CMSA_2020) only — no international segmentation labels exist; "
        "orange rings are PRESENCE_ONLY occurrence points, never "
        "species-truth labels. " + CAVEAT_NOOBS)
    out = OUT / f"ATLAS_INTL_{cell}_PANELS.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    return out


# ---------------- manifest + report ------------------------------------------

def write_manifest(regions: list, cases: list, intl: list,
                   norm_prov: dict) -> dict:
    ck_cfg = CKPT_PRIMARY / "config.json"
    ck_pt = CKPT_PRIMARY / "ckpt.pt"
    cfg42 = json.load(open(ck_cfg))
    doc = {
        "stage": "phase5_P7_spartina_atlas_inference",
        "generated_utc": utcnow(),
        "checkpoint": {
            "path": str(ck_pt.relative_to(REPO)),
            "sha256": sha256_file(ck_pt),
            "config_path": str(ck_cfg.relative_to(REPO)),
            "config_sha256": sha256_file(ck_cfg),
            "run_id": cfg42["run_id"],
            "model_impl": cfg42["model_impl"],
            "threshold_frozen": THR_FROZEN,
        },
        "uncertainty_checkpoint": {
            "path": str((CKPT_SECOND / "ckpt.pt").relative_to(REPO)),
            "sha256": sha256_file(CKPT_SECOND / "ckpt.pt"),
            "run_id": json.load(open(CKPT_SECOND / "config.json"))["run_id"],
        },
        "normalization": norm_prov,
        "inference_grid": {
            "analysis_m": ds.ANALYSIS_M,
            "note": "frozen 30 m analysis grid recipe (dataset.ANALYSIS_M); "
                    "10 m products aggregated DOWN, never upsampled",
        },
        "regions": [], "management_cases": [], "international": [],
        "caveats": {
            "prediction_semantics": CAVEAT_PRED,
            "missing_observation": CAVEAT_NOOBS,
            "management_confound": "predicted-extent change between 2020/2024/"
                "2025 may be treatment-driven AND phenology/tide-driven; M3 "
                "2024-autumn = PRE-treatment (treatment started 2024-12); M4 "
                "2024-autumn = MID-treatment (herbicide active); 2025 = "
                "post-treatment.",
            "international": "exploratory zero-shot transfer; presence-only "
                             "points are not segmentation labels; no "
                             "international reference rasters exist.",
        },
    }
    for sel, res in regions:
        pid = sel["product_id"]
        paths = res["paths"]
        m = res["metrics"]
        month = obs_month_of_sr(paths["sr"])
        doc["regions"].append({
            "region_key": sel["region_key"], "province": sel["province"],
            "description": sel["label"], "cell_id": sel["cell_id"],
            "product_id": pid, "sensor": "sentinel2",
            "observation_date": m["obs_date"],
            "product_paths": {r: str(p.relative_to(REPO))
                              for r, p in paths.items()},
            "product_sha256": {r: sha256_file(p) for r, p in paths.items()},
            "label_supports_dir": str(sel["labels_dir"].relative_to(REPO)),
            "checkpoint": doc["checkpoint"]["run_id"],
            "threshold": THR_FROZEN,
            "predicted_km2": m["pred_km2_thr_frozen"],
            "reference_cmsa_km2_evaluable": m["ref_cmsa_km2_eval"],
            "reference_cmsa_km2_full_grid": m["ref_cmsa_km2_grid"],
            "valid_frac": m["valid_frac"],
            "uncertainty": {k: m[k] for k in ("unc_mean_abs_seed_diff",
                                              "unc_disagree_gt05_frac",
                                              "unc_margin_stats")},
            "top_errors": m["top_errors"],
            "extent_wgs84": m["extent_wgs84"],
            "figures": [f"ATLAS_{sel['region_key']}_{month}_{k}_{n}.png"
                        for k, n in PANEL_SPECS] +
                       [f"ATLAS_REGION_{sel['region_key']}_PANELS.png"],
        })
    for case in cases:
        rows = []
        for r in case["rows"]:
            paths = product_paths(r["product_id"])
            rows.append({**r, "product_sha256": {k: sha256_file(p)
                                                 for k, p in paths.items()}})
        doc["management_cases"].append({
            "cell_id": case["cell_id"], "event": case["event"],
            "reference_cmsa_2020_km2": case["ref_cmsa_2020_km2"],
            "series": rows,
            "figure": "ATLAS_CASE_" +
                      case["cell_id"].removeprefix("CNA10K-") + "_PANELS.png",
        })
    for rec in intl:
        paths = product_paths(rec["product_id"])
        doc["international"].append({
            "cell_id": rec["cell_id"], "region": rec["region"],
            "epsg": rec["epsg"], "product_id": rec["product_id"],
            "observation_date": rec["obs_date"],
            "product_paths": {r: str(p.relative_to(REPO))
                              for r, p in paths.items()},
            "product_sha256": {r: sha256_file(p) for r, p in paths.items()},
            "predicted_km2": rec["pred_km2_thr_frozen"],
            "valid_frac": rec["valid_frac"],
            "n_presence_points": rec["n_presence_points"],
            "presence_points_semantics": rec["presence_points_semantics"],
            "uncertainty_mean_abs_seed_diff": rec["unc_mean_abs_seed_diff"],
            "figure": "ATLAS_INTL_" +
                      rec["cell_id"].removeprefix("IH10K-") + "_PANELS.png",
        })
    path = OUT / "REGIONAL_PREDICTION_MANIFEST.json"
    json.dump(doc, open(path, "w"), indent=1, ensure_ascii=False)
    print("manifest:", path)
    return doc


def write_report(manifest: dict, regions: list, cases: list,
                 intl: list) -> Path:
    L = []
    L.append("# ATLAS UNCERTAINTY REPORT — Phase V P7 real-inference maps\n\n")
    L.append(f"Generated: {manifest['generated_utc']}  \n\n")
    ck = manifest["checkpoint"]
    L.append(f"Checkpoint: `{ck['run_id']}` (sha256 `{ck['sha256'][:16]}…`), "
             f"frozen threshold **{ck['threshold_frozen']}**; uncertainty "
             f"proxy vs `{manifest['uncertainty_checkpoint']['run_id']}`.  \n\n")
    L.append("Normalization: train-pool band statistics reproduced through the "
             "run_phase5_b_scaling code path; dataset checksum re-verified: "
             f"**{manifest['normalization'].get('dataset_checksum_match')}** "
             f"(n_items={manifest['normalization'].get('n_items')}).\n\n")
    L.append("## Standing caveats\n\n")
    for k, v in manifest["caveats"].items():
        L.append(f"- **{k}**: {v}\n")
    L.append("\n## 1. China regions — predicted extent vs reference\n\n")
    L.append("| region | cell | obs date | pred km² (thr) | CMSA_2020 km² "
             "(evaluable) | CMSA_2020 km² (full grid) | valid % | seed "
             "disagreement mean | seed >0.5 % |\n")
    L.append("|---|---|---|---|---|---|---|---|---|\n")
    for sel, res in regions:
        m = res["metrics"]
        L.append(
            f"| {sel['province']} ({sel['label']}) | {m['cell_id']} | "
            f"{m['obs_date']} | {m['pred_km2_thr_frozen']} | "
            f"{m['ref_cmsa_km2_eval']} | {m['ref_cmsa_km2_grid']} | "
            f"{100 * m['valid_frac']:.1f} | "
            f"{(m['unc_mean_abs_seed_diff'] or 0):.3f} | "
            f"{100 * m['unc_disagree_gt05_frac']:.1f} |\n")
    L.append("\nInterpretation: predicted extent is the U-Net response to the "
             "2020-vintage image; the CMSA_2020 reference is an independent "
             "remote-sensing product of the same vintage — differences are "
             "model + label error, NOT species change. Pixels with "
             "NO_VALID_OBSERVATION are excluded from both and never count as "
             "absence.\n\n")
    L.append("### Largest error components per region\n\n")
    for sel, res in regions:
        m = res["metrics"]
        errs = ", ".join(f"{e['kind'].replace('_', ' ')} {e['area_km2']} km² "
                         f"({e['n_px']} px)" for e in m["top_errors"]) \
            or "none ≥5 px"
        L.append(f"- **{sel['province']}** `{m['cell_id']}`: {errs}\n")
    L.append("\n## 2. Management cases (Chongming / Jiuduansha)\n\n")
    L.append("Timeline semantics: **M3 2024-autumn = PRE-treatment** (treatment "
             "started 2024-12); **M4 2024-autumn = MID-treatment** (herbicide "
             "active); 2025 = post-treatment. Predicted-extent change is "
             "**confounded** with phenology, tide state and sensor conditions "
             "— no counterfactual control.\n\n")
    for case in cases:
        L.append(f"### {case['cell_id']} (event {case['event']})\n\n")
        L.append(f"Reference CMSA_2020 positive (2020 vintage, baseline grid): "
                 f"**{case['ref_cmsa_2020_km2']} km²**\n\n")
        L.append("| stage | product | obs date | predicted km² | valid % | "
                 "seed-disagreement mean |\n")
        L.append("|---|---|---|---|---|---|\n")
        for r in case["rows"]:
            L.append(f"| {r['stage']} | {r['product_id']} | {r['obs_date']} | "
                     f"{r['pred_km2_thr_frozen']} | "
                     f"{100 * r['valid_frac']:.1f} | "
                     f"{(r['unc_mean_abs_seed_diff'] or 0):.3f} |\n")
        d20, d24 = case["rows"][0], next(
            (r for r in case["rows"] if "2024" in r["stage"]), None)
        d25 = next((r for r in case["rows"] if "2025" in r["stage"]), None)
        if d24 and d25:
            L.append(f"\nPredicted-extent change 2024→2025: "
                     f"**{d25['pred_km2_thr_frozen'] - d24['pred_km2_thr_frozen']:+.3f} km²** "
                     f"(2020 baseline {d20['pred_km2_thr_frozen']} km²). "
                     "Treatment confound applies.\n\n")
    L.append("\n## 3. International exploratory (zero-shot)\n\n")
    L.append("| region | cell | obs date | predicted km² | valid % | presence "
             "points | seed-disagreement mean |\n")
    L.append("|---|---|---|---|---|---|---|\n")
    for rec in intl:
        L.append(f"| {rec['region']} | {rec['cell_id']} | {rec['obs_date']} | "
                 f"{rec['pred_km2_thr_frozen']} | "
                 f"{100 * rec['valid_frac']:.1f} | {rec['n_presence_points']} | "
                 f"{(rec['unc_mean_abs_seed_diff'] or 0):.3f} |\n")
    L.append("\nPresence points are PRESENCE_ONLY occurrence evidence (GBIF S3) "
             "overlaid for plausibility screening only — generic marsh or model "
             "probability is never species truth (H3 HARD-3). International "
             "results are I1 **DATA_BOUND** (no segmentation labels).\n\n")
    L.append("## 4. Uncertainty-proxy notes\n\n")
    L.append("- Primary proxy: per-pixel **seed disagreement** "
             "|P(s42)−P(s17)| between the two k=200 cohort checkpoints (same "
             "recipe, seeds 42/17). High disagreement traces banding/tide/"
             "phenology ambiguity — this is NOT a calibrated confidence.\n")
    L.append("- Secondary proxy: decision margin |P−0.5| (mean, p90, and "
             "fraction of valid px with margin <0.1 recorded per region in "
             "REGIONAL_PREDICTION_MANIFEST.json).\n")
    L.append("- Both are proxies; no reliability diagram or calibration is "
             "claimed.\n")
    path = OUT / "ATLAS_UNCERTAINTY_REPORT.md"
    path.write_text("".join(L), encoding="utf-8")
    print("report:", path)
    return path


# ---------------- main --------------------------------------------------------

def main():
    skip_regions = "--skip-regions" in sys.argv
    skip_cases = "--skip-cases" in sys.argv
    print("[P7] reproducing normalization + loading checkpoints ...")
    stats, norm_prov = reproduce_train_stats()
    m42 = load_model(CKPT_PRIMARY)
    m17 = load_model(CKPT_SECOND)
    print("[P7] checkpoints loaded (CPU)")

    if skip_regions:
        print("[P7] skipping regions (resume)")
        sel_list = select_region_cells()
        regions = []
        for sel in sel_list:
            paths = product_paths(sel["product_id"])
            grid = grid_for_product(sel["cell_id"], sel["product_id"])
            ext = grid_bounds_wgs84(grid)
            regions.append((sel, {"paths": paths, "metrics": {
                "cell_id": sel["cell_id"], "product_id": sel["product_id"],
                "obs_date": obs_date_of_sr(paths["sr"]),
                "extent_wgs84": ext[:4]}}))
        # metrics from the previous completed run are re-derived cheaply:
        for sel, res in regions:
            s = bsc.load_any_sample(
                sel["cell_id"], sel["product_id"], "CMSA_2020",
                REGION_KEY_BY_SEGMENT[sel["coastal_segment"]])
            g2s = bsc.load_any_sample(
                sel["cell_id"], sel["product_id"], "GEODATA_2020",
                REGION_KEY_BY_SEGMENT[sel["coastal_segment"]])
            m42p = predict_prob(s.x, s.valid, s.band_names, m42, stats)
            m17p = predict_prob(s.x, s.valid, s.band_names, m17, stats)
            b42 = (m42p >= THR_FROZEN) & s.valid
            unc = np.abs(m42p - m17p)
            vf = s.valid & np.isfinite(m42p) & np.isfinite(m17p)
            res["metrics"].update({
                "region": sel["region_key"], "province": sel["province"],
                "thr_frozen": THR_FROZEN,
                "pred_km2_thr_frozen": round(float(np.nansum(b42) * PX_KM2), 4),
                "ref_cmsa_km2_grid": round(float((s.label == 1).sum() * PX_KM2), 4),
                "ref_cmsa_km2_eval": round(float(((s.label == 1) & s.eval_mask).sum() * PX_KM2), 4),
                "valid_frac": round(float(s.valid.mean()), 4),
                "unc_mean_abs_seed_diff": (float(np.nanmean(unc[s.valid]))
                                           if s.valid.any() else None),
                "unc_disagree_gt05_frac": (float(np.mean((unc > 0.5)[vf]))
                                           if vf.any() else 0.0),
                "unc_margin_stats": _margin_stats(m42p, s.valid),
                "top_errors": _top_errors(
                    s.valid & (s.label != 255) & (s.label != 1) & b42,
                    s.valid & (s.label == 1) & ~b42)})
    else:
        print("[P7] region selection ...")
        sel_list = select_region_cells()
        regions = []
        for sel in sel_list:
            regions.append(region_pipeline(sel, m42, m17, stats))

    cases = []
    if skip_cases:
        print("[P7] skipping case figures (resume)")
        for cell, ev in (("CNA10K-R00348-C00155", "M3"),
                         ("CNA10K-R00348-C00156", "M3"),
                         ("CNA10K-R00342-C00158", "M4")):
            cases.append(management_case(cell, ev, (m42, m17), stats))
    else:
        print("[P7] management cases ...")
        for cell, ev in (("CNA10K-R00348-C00155", "M3"),
                         ("CNA10K-R00348-C00156", "M3"),
                         ("CNA10K-R00342-C00158", "M4")):
            case = management_case(cell, ev, (m42, m17), stats)
            render_case_figure(case)
            cases.append(case)

    print("[P7] international panels ...")
    intl = intl_pipeline((m42, m17), stats)

    manifest = write_manifest(regions, cases, intl, norm_prov)
    write_report(manifest, regions, cases, intl)
    print("[P7] DONE — outputs in", OUT)


if __name__ == "__main__":
    main()
