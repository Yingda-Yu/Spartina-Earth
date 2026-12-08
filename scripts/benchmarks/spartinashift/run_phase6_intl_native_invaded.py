#!/usr/bin/env python3
"""Phase VI (P2 international research) — Priority 2 (native vs invaded representation)
and Priority 5 (cross-region salt-marsh representation).

Extends Phase V P6.3/P6.5 (INTERNATIONAL_REPRESENTATION_ANALYSIS.md) on the SAME
10 INTERNATIONAL_OOD_EVAL cells / frozen intl_h S2 export / 30 m analysis grids.
Environment characterization ONLY — no species identification, no IoU/FPR anywhere.

Priority 2 — native vs invaded representation:
  species-conditioned marsh strata (150 m buffer around THAT species' dedup points)
  per nativity group:
    anglica NATIVE-UK        : Z31N-R00576 (Essex; anglica arose in England c. 1870)
    anglica INVaded-AU       : Z55S-R00542, Z55S-R00572 (introduced)
    anglica EU-INTRODUCED    : Z31N-R00566 (FR), R00569/R00588 (NL) (introduced)
    alterniflora NATIVE-USATL: Z17N-R00362-C00060, Z18N-R00419-C00046
    foliosa NATIVE-USPAC     : Z11N-R00360, Z11N-R00362
    (an alterniflora INVaded-WestCoast stratum does NOT exist in the 10 cells —
     the US Pacific cells hold native S. foliosa + hybrid confounder (OQ-4);
     a true alterniflora native-vs-invaded contrast is NOT_RUN.)
  shift magnitudes = Δmedian (invaded − native) per feature (B2/B3/B4/B8/NDVI/NDWI)
  with 2,000-resample pixel-level percentile bootstrap CIs (pixel pooling across
  products/cells; cell-level n is 1–4 per side → CIs describe pixel dispersion, NOT
  an inference about populations).

Priority 5 — cross-region salt-marsh representation (assets on disk, generic-marsh
background, never species truth):
  asset marsh masks per cell: C-CAP 2016 class 18 (US cells), Worthington 2020
  (UK + US cells), DEA 2021 class 4 (AU cells), McOwen 2017 polygons (all cells;
  CC-BY-NC → internal evaluation only);
  per-region marsh-vs-non-marsh separability (Cohen's d + overlap coefficient) per
  feature, asset-based AND distance-based (marsh = 150 m point buffer; far background
  = valid pixels >510 m from any point) — distance-based covers cells with zero asset
  marsh (Calais);
  region-pair feature-space overlap matrix (histogram intersection over the marsh
  stratum, uniform distance-based definition — Phase V §3 continuity).

Outputs (benchmarks/spartinashift/v1_benchmark/phase2/):
  PHASE_VI_INTL_PERCELL_ENV_STATS.csv
  PHASE_VI_INTL_NATIVE_INVADDED_SHIFTS.csv
  PHASE_VI_INTL_MARSH_SEPARABILITY.csv
  PHASE_VI_INTL_FEATURE_OVERLAP_MATRIX.csv
  PHASE_VI_INTL_FIG_OVERLAP_MATRIX.png
Scratch: work/external/international_species/p6/p6vi_native_invaded_separability.json
"""
from __future__ import annotations

import glob
import gzip
import json
import os
import zipfile
from collections import defaultdict

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

BASE = "/data/yingda/Spartina-Earth"
P6 = os.path.join(BASE, "work/external/international_species/p6")
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")
PRODUCTS = os.path.join(BASE, "work/spartinaset/intl_h/export/products")
WORTH_ZIP = os.path.join(BASE, "work/external/international/worthington_2020/tidal_marsh_v2_6.zip")
DEA_CLS = os.path.join(BASE, "work/external/international/dea_coastal_ecosystems/ga_s2_coastalecosystems_cyear_3_v1-0-0_AU_2021--P1Y_final_classification.tif")
CCAP = os.path.join(BASE, "work/external/international/noaa_ccap_30m/conus_2016_ccap_landcover_20200311.tif")
MCOWEN = os.path.join(BASE, "work/external/international/mcowen_saltmarsh_2017/saltmarsh_polygons_offset0.geojson.gz")

CELL_POINTS = json.load(open(os.path.join(P6, "p6_cell_points.json")))

ANALYSIS_M = 30
VALID_SUBPIXEL_FRACTION = 5.0 / 9.0
BAND_NAMES = ("B2", "B3", "B4", "B8")
CAP = 20_000           # pixel subsample cap per cell-product pool
SEED = 42
N_BOOT = 2_000
CCAP_MARSH_CLASS = 18  # Estuarine Emergent Wetland (H3 species_label_verification, OQ-1 resolved)

WORTH_LICENSE = "Tidal marsh extent (c) Worthington et al. 2024, Global tidal marshes 2020 v2_6, Zenodo DOI 10.5281/zenodo.8420753, CC-BY 4.0"
DEA_LICENSE = "Derived from Digital Earth Australia Coastal Ecosystems v1.0 (c) Commonwealth of Australia (Geoscience Australia) 2021, CC-BY 4.0, DOI 10.26186/150770"
CCAP_LICENSE = "NOAA C-CAP CONUS 2016 Land Cover, 30 m - public domain (US Government/NOAA OCM)"
MCOWEN_LICENSE = "Global Distribution of Saltmarsh (c) UNEP-WCMC, McOwen et al. 2017, Data DOI 10.34892/07vk-ws51, CC-BY-NC 4.0 - internal evaluation use only"

WORTH_TILE = {
    "IH10K-Z17N-R00362-C00060": "tidal_marsh_80W_30N_v2_6.tif",
    "IH10K-Z18N-R00419-C00046": "tidal_marsh_80W_30N_v2_6.tif",
    "IH10K-Z11N-R00360-C00048": "tidal_marsh_120W_30N_v2_6.tif",
    "IH10K-Z11N-R00362-C00047": "tidal_marsh_120W_30N_v2_6.tif",
    "IH10K-Z31N-R00566-C00048": "tidal_marsh_0E_50N_v2_6.tif",
    "IH10K-Z31N-R00569-C00052": "tidal_marsh_0E_50N_v2_6.tif",
    "IH10K-Z31N-R00576-C00038": "tidal_marsh_0E_50N_v2_6.tif",
    "IH10K-Z31N-R00588-C00062": "tidal_marsh_0E_50N_v2_6.tif",
    "IH10K-Z55S-R00542-C00050": "tidal_marsh_140E_50S_v2_6.tif",
    "IH10K-Z55S-R00572-C00039": "tidal_marsh_140E_40S_v2_6.tif",
}

NATIVITY = {
    "Sporobolus anglicus": {"NATIVE_UK": ["IH10K-Z31N-R00576-C00038"],
                            "INVaded_AU": ["IH10K-Z55S-R00542-C00050", "IH10K-Z55S-R00572-C00039"],
                            "EU_INTRODUCED": ["IH10K-Z31N-R00566-C00048", "IH10K-Z31N-R00569-C00052",
                                              "IH10K-Z31N-R00588-C00062"]},
    "Sporobolus alterniflorus": {"NATIVE_USATL": ["IH10K-Z17N-R00362-C00060", "IH10K-Z18N-R00419-C00046"]},
    "Sporobolus foliosus": {"NATIVE_USPAC": ["IH10K-Z11N-R00360-C00048", "IH10K-Z11N-R00362-C00047"]},
}

REGIONS = ["US_ATLANTIC_GULF", "UK_NW_EUROPE", "US_PACIFIC", "AUSTRALIA"]
REGION_ASSET = {"US_ATLANTIC_GULF": "CCAP2016_class18",
                "US_PACIFIC": "CCAP2016_class18",
                "UK_NW_EUROPE": "Worthington2020",
                "AUSTRALIA": "DEA2021_class4"}


def utcnow() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cell_products(cell_short: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(PRODUCTS, f"spartinaset_intlh_IH_{cell_short}_S2_*_sr_*.tif"))):
        d = os.path.basename(f)
        year = d.split("_S2_")[1].split("_")[0]
        tert = d.split(f"_S2_{year}_")[1].split("_")[0]
        out.append({"product_id": f"IH_{cell_short}_S2_{year}_{tert}", "year": year,
                    "tertile": tert, "sr": f, "valid": f.replace("_sr_", "_valid_")})
    return out


def cell_grid(sr_path: str) -> dict:
    with rasterio.open(sr_path) as src:
        t = src.transform
        crs, W, H = src.crs, src.width, src.height
    x0 = float(np.ceil(t.c / ANALYSIS_M) * ANALYSIS_M)
    y_top = float(np.floor(t.f / ANALYSIS_M) * ANALYSIS_M)
    n_cols = int(np.floor((t.c + W * 10.0 - x0) / ANALYSIS_M))
    n_rows = int(np.floor((y_top - (t.f - H * 10.0)) / ANALYSIS_M))
    from rasterio.transform import Affine
    return {"transform": Affine(ANALYSIS_M, 0, x0, 0, -ANALYSIS_M, y_top),
            "crs": crs, "height": n_rows, "width": n_cols}


def dilate(mask: np.ndarray, r: int) -> np.ndarray:
    out = mask.copy()
    for dr in range(-r, r + 1):
        for dc in range(-r, r + 1):
            out |= np.roll(np.roll(mask, dr, axis=0), dc, axis=1)
    return out


def load_cell(cell_id: str) -> dict:
    """Per product: 30 m bands, valid, NDVI, NDWI (Phase V reader, reused)."""
    short = cell_id.removeprefix("IH10K-")
    prods = cell_products(short)
    g = cell_grid(prods[0]["sr"])
    H, W, t, crs = g["height"], g["width"], g["transform"], g["crs"]
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    sp_pt = defaultdict(lambda: np.zeros((H, W), dtype=bool))
    any_pt = np.zeros((H, W), dtype=bool)
    for p in CELL_POINTS[cell_id]["points"]:
        x, y = tr.transform(p["lon"], p["lat"])
        col, row = int((x - t.c) / t.a), int((y - t.f) / t.e)
        if 0 <= row < H and 0 <= col < W:
            sp_pt[p["concept"]][row, col] = True
            any_pt[row, col] = True
    data = {"grid": g, "products": []}
    for p in prods:
        bands = np.full((4, H, W), np.nan, dtype=np.float32)
        with rasterio.open(p["sr"]) as src:
            for b in range(1, 5):
                reproject(rasterio.band(src, b), bands[b - 1],
                          dst_transform=t, dst_crs=crs,
                          dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                          resampling=Resampling.average, dst_dtype=np.float32,
                          src_nodata=None, dst_nodata=np.nan)
        with rasterio.open(p["valid"]) as vsrc:
            vn = np.asarray(vsrc.read(1)).astype(np.uint8)
            vv = np.full((H, W), 0.0, dtype=np.float32)
            reproject(vn, vv, src_transform=vsrc.transform, src_crs=vsrc.crs,
                      dst_transform=t, dst_crs=crs,
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32)
            valid = vv >= VALID_SUBPIXEL_FRACTION
        bands[:, ~valid] = np.nan
        bands[bands <= 0] = np.nan
        b2, b3, b4, b8 = bands
        ndvi = np.full((H, W), np.nan, dtype=np.float32)
        ndwi = np.full((H, W), np.nan, dtype=np.float32)
        m = valid & np.isfinite(b4) & np.isfinite(b8) & (np.abs(b4 + b8) > 1e-6)
        ndvi[m] = (b8[m] - b4[m]) / (b8[m] + b4[m])
        m2 = valid & np.isfinite(b3) & np.isfinite(b8) & (np.abs(b3 + b8) > 1e-6)
        ndwi[m2] = (b3[m2] - b8[m2]) / (b3[m2] + b8[m2])
        data["products"].append({**p, "bands": bands, "valid": valid,
                                 "ndvi": ndvi, "ndwi": ndwi})
    data["species_pt"] = {k: dilate(v, 5) for k, v in sp_pt.items()}
    data["all_pt_stratum"] = dilate(any_pt, 5)
    data["far_bg"] = valid & ~dilate(any_pt, 17)          # >510 m from any point
    return data


# ------------------------------------------------------------- generic-marsh assets
def worth_mask(cell_id: str, g: dict) -> np.ndarray | None:
    tile = WORTH_TILE[cell_id]
    member = f"Final_Rasters/{tile}"
    try:
        with zipfile.ZipFile(WORTH_ZIP) as z:
            if member not in z.namelist():
                return None
        frac = np.full((g["height"], g["width"]), np.nan, dtype=np.float32)
        with rasterio.open(f"/vsizip/{WORTH_ZIP}/{member}") as src:
            reproject(rasterio.band(src, 1), frac, src_nodata=2,
                      dst_transform=g["transform"], dst_crs=g["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32,
                      dst_nodata=np.nan)
        return frac >= 0.5
    except Exception as e:  # noqa: BLE001
        print("worthington fail", cell_id, repr(e))
        return None


def dea_mask(g: dict) -> np.ndarray | None:
    try:
        cls = np.full((g["height"], g["width"]), 255, dtype=np.uint8)
        with rasterio.open(DEA_CLS) as src:
            reproject(rasterio.band(src, 1), cls,
                      dst_transform=g["transform"], dst_crs=g["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.nearest, dst_dtype=np.uint8)
        return cls == 4
    except Exception as e:  # noqa: BLE001
        print("dea fail", repr(e))
        return None


def ccap_mask(g: dict) -> tuple[np.ndarray | None, dict]:
    """C-CAP 2016 class-18 mask on the cell grid (nearest warp EPSG:5070 -> UTM)."""
    try:
        cls = np.full((g["height"], g["width"]), 0, dtype=np.uint8)
        with rasterio.open(CCAP) as src:
            reproject(rasterio.band(src, 1), cls,
                      dst_transform=g["transform"], dst_crs=g["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.nearest, dst_dtype=np.uint8)
        vals, cnts = np.unique(cls, return_counts=True)
        hist = {int(v): int(c) for v, c in zip(vals, cnts)}
        mask = cls == CCAP_MARSH_CLASS
        return mask, {"class_histogram": hist,
                      "class18_present": bool(hist.get(CCAP_MARSH_CLASS, 0) > 0),
                      "class18_fraction": float(mask.mean())}
    except Exception as e:  # noqa: BLE001
        print("ccap fail", repr(e))
        return None, {}


_MCOWEN_CACHE: list | None = None


def _load_mcowen_features() -> list:
    """Load the McOwen offset0 FeatureCollection ONCE (828 MB uncompressed)."""
    global _MCOWEN_CACHE
    if _MCOWEN_CACHE is None:
        import shapely.geometry as sg
        with gzip.open(MCOWEN) as f:
            gj = json.load(f)
        _MCOWEN_CACHE = [sg.shape(feat["geometry"]) for feat in gj["features"]]
        print(f"mcowen loaded: {len(_MCOWEN_CACHE)} polygons", flush=True)
    return _MCOWEN_CACHE


def mcowen_mask(cell_id: str, g: dict) -> np.ndarray | None:
    """Rasterize McOwen offset0 polygons intersecting the cell bbox onto the 30 m grid."""
    try:
        from rasterio.features import rasterize
        import shapely.geometry as sg
        from shapely.ops import transform as shp_transform
        t = g["transform"]
        inv = ~t
        lon0, lat0 = inv * (t.c, t.f)
        lon1, lat1 = inv * (t.c + g["width"] * ANALYSIS_M, t.f - g["height"] * ANALYSIS_M)
        bbox = sg.box(min(lon0, lon1) - 0.05, min(lat0, lat1) - 0.05,
                      max(lon0, lon1) + 0.05, max(lat0, lat1) + 0.05)
        geoms = [gm for gm in _load_mcowen_features() if gm.intersects(bbox)]
        if not geoms:
            return np.zeros((g["height"], g["width"]), dtype=bool)
        tr = __import__("pyproj").Transformer.from_crs("EPSG:4326", g["crs"], always_xy=True)
        geoms = [shp_transform(lambda x, y, z=None: tr.transform(x, y), gm) for gm in geoms]
        mask = rasterize([(gm, 1) for gm in geoms], out_shape=(g["height"], g["width"]),
                         transform=t, fill=0, dtype="uint8", all_touched=False)
        return mask.astype(bool)
    except Exception as e:  # noqa: BLE001
        print("mcowen fail", cell_id, repr(e))
        return None


# ------------------------------------------------------------- stats helpers
def subsample(v: np.ndarray, cap: int, rng: np.random.Generator) -> np.ndarray:
    return v if v.size <= cap else rng.choice(v, size=cap, replace=False)


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    n1, n2 = a.size, b.size
    s = np.sqrt(((n1 - 1) * a.var() + (n2 - 1) * b.var()) / (n1 + n2 - 2))
    return float((a.mean() - b.mean()) / s) if s > 0 else 0.0


def overlap_coef(a: np.ndarray, b: np.ndarray, bins: int = 100) -> float:
    lo = min(a.min(), b.min())
    hi = max(a.max(), b.max())
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        return 0.0
    h1, _ = np.histogram(a, bins=bins, range=(lo, hi), density=False)
    h2, _ = np.histogram(b, bins=bins, range=(lo, hi), density=False)
    h1, h2 = h1 / max(1, h1.sum()), h2 / max(1, h2.sum())
    return float(np.minimum(h1, h2).sum())


def main() -> None:
    rng0 = np.random.default_rng(SEED)
    FEATURES = ("B2", "B3", "B4", "B8", "ndvi", "ndwi")

    # ------------------------------------------------ build per-cell data + asset masks
    cells = {}
    asset_info = {}
    for cell_id, cp in sorted(CELL_POINTS.items()):
        short = cell_id.removeprefix("IH10K-")
        prods = cell_products(short)
        if not prods:
            continue
        d = load_cell(cell_id)
        g = d["grid"]
        rec_assets = {}
        region = cp["region"]
        wm = worth_mask(cell_id, g)
        rec_assets["worthington2020_fraction"] = round(float(wm.mean()), 5) if wm is not None else None
        if region == "AUSTRALIA":
            dm = dea_mask(g)
            rec_assets["dea2021_class4_fraction"] = round(float(dm.mean()), 5) if dm is not None else None
            rec_assets["asset"] = "DEA2021_class4"
            asset = dm
        elif region in ("US_ATLANTIC_GULF", "US_PACIFIC"):
            cm, info = ccap_mask(g)
            rec_assets.update({k: (round(v, 5) if isinstance(v, float) else v) for k, v in info.items()})
            rec_assets["asset"] = "CCAP2016_class18"
            rec_assets["worthington_mask_available"] = wm is not None
            asset = cm
        else:
            rec_assets["asset"] = "Worthington2020"
            asset = wm
        mm = mcowen_mask(cell_id, g)
        rec_assets["mcowen2017_fraction"] = round(float(mm.mean()), 5) if mm is not None else None
        asset_info[cell_id] = rec_assets
        cells[cell_id] = {**d, "asset_mask": asset, "mcowen_mask": mm}
        print(cell_id, region, "assets:", {k: v for k, v in rec_assets.items() if "fraction" in k or k == "class18_present"}, flush=True)

    # ------------------------------------------------ Priority 2: native vs invaded
    # species-conditioned stratum pixel pools per nativity group (all products pooled,
    # <=CAP per cell-product), per feature
    group_pool = defaultdict(lambda: defaultdict(list))   # group -> feature -> pixels
    percell_stats = []
    for cell_id, d in cells.items():
        region = CELL_POINTS[cell_id]["region"]
        # focal species per cell = the concept anchoring the nativity group of this cell
        focal = None
        for concept, groups in NATIVITY.items():
            for gname, cl in groups.items():
                if cell_id in cl:
                    focal = (concept, gname)
        for p in d["products"]:
            stratum = d["species_pt"][focal[0]] if focal else d["all_pt_stratum"]
            row = {"cell_id": cell_id, "region": region,
                   "product_id": p["product_id"], "tertile": p["tertile"],
                   "valid_frac": round(float(p["valid"].mean()), 4),
                   "stratum": f"{focal[1]}_species_150m_buffer" if focal else "all_points_150m_buffer",
                   "n_stratum_px": int((stratum & p["valid"]).sum())}
            for i, name in enumerate(BAND_NAMES):
                v = p["bands"][i]
                a = v[p["valid"] & np.isfinite(v)]
                sv = v[stratum & np.isfinite(v)]
                row[f"{name}_all_q50"] = round(float(np.percentile(a, 50)), 4) if a.size else None
                row[f"{name}_stratum_q50"] = round(float(np.percentile(sv, 50)), 4) if sv.size else None
            for nm in ("ndvi", "ndwi"):
                v = p[nm]
                a = v[np.isfinite(v)]
                sv = v[stratum & np.isfinite(v)]
                row[f"{nm}_all_q50"] = round(float(np.percentile(a, 50)), 4) if a.size else None
                row[f"{nm}_stratum_q50"] = round(float(np.percentile(sv, 50)), 4) if sv.size else None
            percell_stats.append(row)
            # pixel pools for the nativity group of this cell
            if focal:
                gname = focal[1]
                for i, name in enumerate(BAND_NAMES):
                    v = p["bands"][i][stratum & np.isfinite(p["bands"][i])]
                    if v.size:
                        group_pool[gname][name].extend(subsample(v, CAP, rng0).tolist())
                for nm in ("ndvi", "ndwi"):
                    v = p[nm][stratum & np.isfinite(p[nm])]
                    if v.size:
                        group_pool[gname][nm].extend(subsample(v, CAP, rng0).tolist())

    def pooled(gname: str, feat: str) -> np.ndarray:
        return np.array(group_pool[gname][feat], dtype=float)

    comparisons = [
        ("anglica_INVaded_AU_minus_NATIVE_UK", "INVaded_AU", "NATIVE_UK",
         "S. anglica introduced (AU VIC/TAS) vs origin region (UK Essex); SAME sensor/season-window/"
         "stratum-definition controlled; hemisphere phenology + platform + habitat confounds remain"),
        ("anglica_EU_INTRODUCED_minus_NATIVE_UK", "EU_INTRODUCED", "NATIVE_UK",
         "S. anglica introduced NW-Europe (FR/NL cells) vs origin region (UK Essex)"),
        ("anglica_INVaded_AU_minus_EU_INTRODUCED", "INVaded_AU", "EU_INTRODUCED",
         "the two introduced-range strata of S. anglica"),
        ("foliosa_NATIVE_USPAC_vs_alterniflora_NATIVE_USATL", "NATIVE_USPAC", "NATIVE_USATL",
         "DIFFERENT native species — descriptive marsh-context contrast only, never a population claim"),
        ("alterniflora_NATIVE_USATL_vs_anglica_NATIVE_UK", "NATIVE_USATL", "NATIVE_UK",
         "native-range marshes of the two most-relevant species; descriptive only"),
    ]
    shift_rows = []
    for name, ga, gb, note in comparisons:
        for feat in FEATURES:
            a, b = pooled(ga, feat), pooled(gb, feat)
            if a.size < 50 or b.size < 50:
                shift_rows.append({"comparison": name, "feature": feat, "note": note,
                                   "n_a": int(a.size), "n_b": int(b.size), "status": "NOT_RUN (n<50 px)"})
                continue
            # point estimates on the full pools; bootstrap on a deterministic <=50k subsample
            sa = subsample(a, 50_000, np.random.default_rng(SEED + 7))
            sb = subsample(b, 50_000, np.random.default_rng(SEED + 8))
            boot = np.empty(N_BOOT)
            br = np.random.default_rng(SEED)
            for i in range(N_BOOT):
                da = np.median(br.choice(sa, sa.size, replace=True))
                db = np.median(br.choice(sb, sb.size, replace=True))
                boot[i] = da - db
            shift_rows.append({"comparison": name, "feature": feat, "note": note,
                               "group_a": ga, "group_b": gb,
                               "median_a": round(float(np.median(a)), 4),
                               "median_b": round(float(np.median(b)), 4),
                               "delta_median_a_minus_b": round(float(np.median(a) - np.median(b)), 4),
                               "boot_ci95_lo": round(float(np.percentile(boot, 2.5)), 4),
                               "boot_ci95_hi": round(float(np.percentile(boot, 97.5)), 4),
                               "n_a_px": int(a.size), "n_b_px": int(b.size),
                               "status": "RUN (pixel-level bootstrap; NOT a population inference)"})

    # ------------------------------------------------ Priority 5: separability + overlap
    sep_rows = []
    region_pool = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    # region_pool[region]["asset_marsh"|"asset_bg"|"pt_marsh"|"far_bg"][feature]
    for cell_id, d in cells.items():
        region = CELL_POINTS[cell_id]["region"]
        asset, mcow = d["asset_mask"], d["mcowen_mask"]
        for p in d["products"]:
            feats = {**{name: p["bands"][i] for i, name in enumerate(BAND_NAMES)},
                     "ndvi": p["ndvi"], "ndwi": p["ndwi"]}
            # asset-based marsh/non-marsh
            if asset is not None and asset.any():
                marsh_px = asset & p["valid"]
                bg_px = p["valid"] & ~asset
                tag_marsh, tag_bg = "asset_marsh", "asset_bg"
            else:
                marsh_px = bg_px = None
            if marsh_px is not None:
                for f, v in feats.items():
                    mv = v[marsh_px & np.isfinite(v)]
                    bv = v[bg_px & np.isfinite(v)]
                    if mv.size:
                        region_pool[region][tag_marsh][f].extend(subsample(mv, CAP, rng0).tolist())
                    if bv.size:
                        region_pool[region][tag_bg][f].extend(subsample(bv, CAP, rng0).tolist())
            # distance-based stratum (uniform definition across all cells)
            pm = d["all_pt_stratum"] & p["valid"]
            fb = d["far_bg"] & np.isfinite(p["ndvi"])
            for f, v in feats.items():
                mv = v[pm & np.isfinite(v)]
                bv = v[d["far_bg"] & np.isfinite(v)]
                if mv.size:
                    region_pool[region]["pt_marsh"][f].extend(subsample(mv, CAP, rng0).tolist())
                if bv.size:
                    region_pool[region]["far_bg"][f].extend(subsample(bv, CAP, rng0).tolist())
            # mcowen
            if mcow is not None and mcow.any():
                mv = feats["ndvi"][mcow & np.isfinite(feats["ndvi"])]
                if mv.size:
                    region_pool[region]["mcowen_marsh"]["ndvi"].extend(subsample(mv, CAP, rng0).tolist())

    for region in REGIONS:
        asset_kind = REGION_ASSET[region]
        for f in FEATURES:
            am = np.array(region_pool[region]["asset_marsh"][f], dtype=float)
            ab = np.array(region_pool[region]["asset_bg"][f], dtype=float)
            if am.size >= 50 and ab.size >= 50:
                sep_rows.append({"region": region, "feature": f, "marsh_def": f"asset:{asset_kind}",
                                 "n_marsh_px": am.size, "n_bg_px": ab.size,
                                 "median_marsh": round(float(np.median(am)), 4),
                                 "median_bg": round(float(np.median(ab)), 4),
                                 "cohens_d_marsh_minus_bg": round(cohens_d(am, ab), 3),
                                 "overlap_coefficient": round(overlap_coef(am, ab), 4),
                                 "note": "generic-marsh asset background, NEVER species truth"})
            else:
                sep_rows.append({"region": region, "feature": f, "marsh_def": f"asset:{asset_kind}",
                                 "n_marsh_px": int(am.size), "n_bg_px": int(ab.size),
                                 "status": "NOT_RUN (insufficient asset marsh pixels in this region's cells)"})
            pm = np.array(region_pool[region]["pt_marsh"][f], dtype=float)
            fbv = np.array(region_pool[region]["far_bg"][f], dtype=float)
            sep_rows.append({"region": region, "feature": f, "marsh_def": "point_buffer_150m",
                             "n_marsh_px": pm.size, "n_bg_px": fbv.size,
                             "median_marsh": round(float(np.median(pm)), 4),
                             "median_bg": round(float(np.median(fbv)), 4),
                             "cohens_d_marsh_minus_bg": round(cohens_d(pm, fbv), 3),
                             "overlap_coefficient": round(overlap_coef(pm, fbv), 4),
                             "note": "presence-stratified stratum vs >510 m far background; "
                                     "environment separation only"})

    # overlap matrix between regions (marsh stratum, uniform distance-based definition)
    ov_rows = []
    for f in ("ndvi", "ndwi", "B4", "B8"):
        for ra in REGIONS:
            for rb in REGIONS:
                if ra >= rb:
                    continue
                a = np.array(region_pool[ra]["pt_marsh"][f], dtype=float)
                b = np.array(region_pool[rb]["pt_marsh"][f], dtype=float)
                ov_rows.append({"feature": f, "region_a": ra, "region_b": rb,
                                "n_a_px": a.size, "n_b_px": b.size,
                                "median_a": round(float(np.median(a)), 4),
                                "median_b": round(float(np.median(b)), 4),
                                "overlap_coefficient": round(overlap_coef(a, b), 4),
                                "abs_median_shift": round(abs(float(np.median(a)) - float(np.median(b))), 4)})

    # ------------------------------------------------ write outputs
    import csv
    def dump(rows, fname):
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(os.path.join(PHASE2, fname), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    dump(percell_stats, "PHASE_VI_INTL_PERCELL_ENV_STATS.csv")
    dump(shift_rows, "PHASE_VI_INTL_NATIVE_INVADDED_SHIFTS.csv")
    dump(sep_rows, "PHASE_VI_INTL_MARSH_SEPARABILITY.csv")
    dump(ov_rows, "PHASE_VI_INTL_FEATURE_OVERLAP_MATRIX.csv")

    json.dump({"generated_utc": utcnow(),
               "asset_info": asset_info,
               "licenses": {"worthington": WORTH_LICENSE, "dea": DEA_LICENSE,
                            "ccap": CCAP_LICENSE, "mcowen": MCOWEN_LICENSE},
               "seed": SEED, "n_boot": N_BOOT, "pixel_cap_per_cell_product": CAP},
              open(os.path.join(P6, "p6vi_native_invaded_separability.json"), "w"), indent=1)

    # figure: overlap matrix heatmaps per feature
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.2), facecolor="white")
    for ax, f in zip(axes, ("ndvi", "ndwi", "B4", "B8")):
        M = np.full((4, 4), np.nan)
        for r in ov_rows:
            if r["feature"] == f:
                i = REGIONS.index(r["region_a"])
                j = REGIONS.index(r["region_b"])
                M[i, j] = M[j, i] = r["overlap_coefficient"]
        im = ax.imshow(M, vmin=0, vmax=1, cmap="viridis")
        ax.set_xticks(range(4)); ax.set_yticks(range(4))
        ax.set_xticklabels([x.replace("_", "\n") for x in REGIONS], fontsize=5.5)
        ax.set_yticklabels([x.replace("_", "\n") for x in REGIONS], fontsize=5.5)
        for i in range(4):
            for j in range(4):
                if not np.isnan(M[i, j]):
                    ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center",
                            fontsize=7, color="white" if M[i, j] < 0.6 else "black")
        ax.set_title(f, fontsize=9)
        plt.colorbar(im, ax=ax, fraction=0.046)
    fig.suptitle("Phase VI I5: marsh-stratum feature-space overlap between regions "
                 "(histogram intersection; marsh stratum = 150 m buffer of dedup occurrence points — "
                 "environment sample, NOT species masks)", fontsize=9.5)
    fig.tight_layout(rect=[0, 0, 1, 0.9])
    fig.savefig(os.path.join(PHASE2, "PHASE_VI_INTL_FIG_OVERLAP_MATRIX.png"), dpi=130, facecolor="white")
    plt.close(fig)

    # console headlines
    print("\n== native vs invaded Δmedian (bootstrap CI) ==")
    for r in shift_rows:
        if "boot_ci95_lo" in r:
            print(f"  {r['comparison']} {r['feature']}: Δ={r['delta_median_a_minus_b']:+.3f} "
                  f"CI[{r['boot_ci95_lo']:+.3f},{r['boot_ci95_hi']:+.3f}] "
                  f"(n {r['n_a_px']}/{r['n_b_px']})")
    print("== separability (asset-based) ==")
    for r in sep_rows:
        if r["marsh_def"].startswith("asset") and "cohens_d_marsh_minus_bg" in r:
            print(f"  {r['region']} {r['feature']}: d={r['cohens_d_marsh_minus_bg']:+.2f} "
                  f"ovl={r['overlap_coefficient']:.2f} (n {r['n_marsh_px']}/{r['n_bg_px']})")
        elif r["marsh_def"].startswith("asset"):
            print(f"  {r['region']} {r['feature']}: {r['status']}")
    print("== overlap matrix ==")
    for r in ov_rows:
        print(f"  {r['feature']} {r['region_a']}~{r['region_b']}: {r['overlap_coefficient']:.3f}")


if __name__ == "__main__":
    main()
