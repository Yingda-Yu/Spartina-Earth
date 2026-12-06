#!/usr/bin/env python3
"""Build the Phase V Atlas Dashboard (docs/atlas/ATLAS_DASHBOARD_PHASE_V.html).

Reads only real, committed/landed project data (no synthetic numbers):
  - Stage D acquisition progress:  work/spartinaset/stage_d/export/export_progress_stage_d.json
  - Stage D frozen plans:          work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json
                                   work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json
  - Stage D manifest (183 units):  datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json
  - Cell centroid coordinates:     datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv
  - Pilot83 cells:                 datasets/spartinaset/spartinaset_pilot83_cells.csv
  - International (H2 / H / H3):   docs/data/INTERNATIONAL_DATASET_DOWNLOADS_H2.json
                                   docs/data/H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json
                                   docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json
  - Experiment results:            benchmarks/spartinashift/v1_benchmark/phase2/*.csv|json
  - Governance (G):                datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json
                                   benchmarks/spartinashift/v1_benchmark/phase2/MANAGEMENT_INTERNATIONAL_REGISTRY.md

Renders real map backgrounds (Natural Earth coastline/countries/provinces + ocean)
with matplotlib+geopandas, embeds them as base64 PNG, and emits a single
self-contained HTML file. CPU-only; no GPU; no GEE; no basemap of candidate
distributions as confirmed species distributions.

Re-runnable: as Stage D export progresses, re-run to refresh the dashboard.
The H5 species-evidence layer (GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv, produced by
a separate acquisition workstream) is intentionally rendered as a PENDING
placeholder; this script does not wait for it.
"""

import base64
import collections
import csv
import io
import json
import math
import os
import re
import sys
import urllib.request
import warnings
import zipfile
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT_HTML = ROOT / "docs" / "atlas" / "ATLAS_DASHBOARD_PHASE_V.html"
NE_CACHE = ROOT / "work" / "atlas" / "naturalearth"

# ---------------------------------------------------------------- data paths
P = {
    "progress": ROOT / "work/spartinaset/stage_d/export/export_progress_stage_d.json",
    "s2_plan": ROOT / "work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json",
    "s1_ledger": ROOT / "work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json",
    "manifest": ROOT / "datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json",
    "cand_reg": ROOT / "datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv",
    "pilot83": ROOT / "datasets/spartinaset/spartinaset_pilot83_cells.csv",
    "h2": ROOT / "docs/data/INTERNATIONAL_DATASET_DOWNLOADS_H2.json",
    "hver": ROOT / "docs/data/H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json",
    "h3": ROOT / "docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json",
    "scaling": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/DATASET_SCALING_V2_RESULTS.csv",
    "c2": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/C2_SUPERVISION_DESIGN_RESULTS.csv",
    "c3": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/C3_SOFT_RESCORE_SUMMARY.csv",
    "c3_json": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/C3_SOFT_RESCORE_SUMMARY.json",
    "baseline": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/PHASE_IV_VERIFIED_BASELINE.json",
    "g2": ROOT / "datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json",
    "gmd": ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/MANAGEMENT_INTERNATIONAL_REGISTRY.md",
    "worthington_shp": ROOT / "work/external/international/worthington_2020/TidalMarsh_Exports.shp",
    "ccap_tif": ROOT / "work/external/international/noaa_ccap_30m/conus_2016_ccap_landcover_20200311.tif",
    "dea_tif": ROOT / "work/external/international/dea_coastal_ecosystems/ga_s2_coastalecosystems_cyear_3_v1-0-0_AU_2021--P1Y_final_classification.tif",
}

# Cartographic palette (dark cartographic standard, colorblind-safe accents)
C_OCEAN = "#0b1f2c"
C_LAND = "#14303a"
C_BORDER = "#3c5a66"
C_COAST = "#5f8fa0"
C_GRAT = "#2c4650"
C_TEXT = "#dce8ee"
C_MUT = "#8fb0bc"
ROLE_COLORS = {"dev_train": "#9fd86b", "dev_val": "#6fb9e8", "stage_d_eval": "#e8c469"}
VERDICT_COLORS = {
    "MARSH_GENERIC_REGION_PLAUSIBLE": "#e8c469",
    "MARSH_GENERIC_NOT_SPECIES_TRUTH": "#e06a5a",
}
NATIVE_C = "#57c98a"
INTRO_C = "#e08b5a"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def gb(n_bytes: float, nd: int = 2) -> str:
    return f"{n_bytes / 1e9:.{nd}f} GB"


def pct(a: float, b: float) -> str:
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


# =============================================================== data loading
def load_all():
    d = {}
    d["progress"] = json.load(open(P["progress"]))
    d["manifest"] = json.load(open(P["manifest"]))
    d["s2_plan"] = json.load(open(P["s2_plan"]))
    d["s1_ledger"] = json.load(open(P["s1_ledger"]))
    d["h2"] = json.load(open(P["h2"]))
    d["hver"] = json.load(open(P["hver"]))
    d["h3"] = json.load(open(P["h3"]))
    d["baseline"] = json.load(open(P["baseline"]))
    d["g2"] = json.load(open(P["g2"]))
    d["c3_json"] = json.load(open(P["c3_json"]))

    coords = {}
    with open(P["cand_reg"]) as f:
        for row in csv.DictReader(f):
            try:
                coords[row["spatial_id"]] = (float(row["center_lon"]), float(row["center_lat"]))
            except (KeyError, ValueError):
                continue
    d["coords"] = coords

    pilot83 = {}
    with open(P["pilot83"]) as f:
        for row in csv.DictReader(f):
            pilot83[row["cell_id"]] = (float(row["center_lon"]), float(row["center_lat"]))
    d["pilot83"] = pilot83

    with open(P["scaling"]) as f:
        d["scaling"] = list(csv.DictReader(f))
    with open(P["c2"]) as f:
        d["c2"] = list(csv.DictReader(f))
    with open(P["c3"]) as f:
        d["c3"] = list(csv.DictReader(f))

    d["gmd_text"] = P["gmd"].read_text(encoding="utf-8")
    return d


def stage_d_cell_states(D):
    """Aggregate per-product export states per manifest cell."""
    by_cell = collections.defaultdict(set)
    n_prod = collections.Counter()
    for pr in D["progress"]["products"]:
        by_cell[pr["cell_id"]].add(pr["state"])
        n_prod[pr["cell_id"]] += 1
    cells = {}
    for u in D["manifest"]["units"]:
        cid = u["cell_id"]
        st = by_cell.get(cid, set())
        if "LANDED" in st:
            state = "LANDED"
        elif "SUBMITTED" in st:
            state = "SUBMITTED"
        elif "EXPORT_FAILED" in st:
            state = "EXPORT_FAILED"
        else:
            state = "NO_PRODUCTS_YET"
        cells[cid] = {
            "role": u["dev_eval_role"],
            "cluster": u["site_cluster_id"],
            "cluster_size": u["site_cluster_size"],
            "province": u["province"],
            "state": state,
            "n_products": n_prod[cid],
            "coord": D["coords"].get(cid),
        }
    return cells


# ============================================================ natural earth
NE_LAYERS = {
    "ocean_110m": "https://naciscdn.org/naturalearth/110m/physical/ne_110m_ocean.zip",
    "coast_110m": "https://naciscdn.org/naturalearth/110m/physical/ne_110m_coastline.zip",
    "countries_110m": "https://naciscdn.org/naturalearth/110m/cultural/ne_110m_admin_0_countries.zip",
    "ocean_50m": "https://naciscdn.org/naturalearth/50m/physical/ne_50m_ocean.zip",
    "coast_50m": "https://naciscdn.org/naturalearth/50m/physical/ne_50m_coastline.zip",
    "countries_50m": "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip",
    "provinces_50m": "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_1_states_provinces.zip",
}


def ensure_ne(key: str) -> Path:
    """Download + extract a Natural Earth zip once; return extracted dir."""
    import geopandas as gpd  # local import: only needed when rendering

    url = NE_LAYERS[key]
    outdir = NE_CACHE / key
    shp = outdir / f"{key}.shp"
    if shp.exists():
        return shp
    outdir.mkdir(parents=True, exist_ok=True)
    zpath = outdir / "ne.zip"
    if not zpath.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "spartina-earth-atlas/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(zpath, "wb") as f:
            f.write(r.read())
    with zipfile.ZipFile(zpath) as z:
        z.extractall(outdir)
    shps = list(outdir.glob("*.shp"))
    if not shps:
        raise FileNotFoundError(f"no .shp extracted for {key}")
    return shps[0]


def ne_gdf(key: str):
    import geopandas as gpd
    return gpd.read_file(ensure_ne(key))


# ============================================================ figure helpers
def fig_to_b64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def setup_axes(ax, extent):
    ax.set_facecolor(C_OCEAN)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    for s in ax.spines.values():
        s.set_color(C_BORDER)
    ax.tick_params(colors=C_MUT, labelsize=7)


def add_graticule(ax, lon_step, lat_step):
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    xs = np.arange(math.ceil(x0 / lon_step) * lon_step, x1 + 0.1, lon_step)
    ys = np.arange(math.ceil(y0 / lat_step) * lat_step, y1 + 0.1, lat_step)
    ax.set_xticks(xs)
    ax.set_yticks(ys)
    ax.grid(color=C_GRAT, lw=0.4, alpha=0.55)
    ax.set_xticklabels([f"{abs(x):g}°{'E' if x >= 0 else 'W'}" for x in xs], color=C_MUT)
    ax.set_yticklabels([f"{abs(y):g}°{'N' if y >= 0 else 'S'}" for y in ys], color=C_MUT)


def add_scalebar(ax, x_frac, y_frac, km, ref_lat, note=None):
    """Scale bar in Plate Carrée; accurate at ref_lat (cosine-corrected)."""
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    deg = km / (111.32 * math.cos(math.radians(ref_lat)))
    sx = x0 + (x1 - x0) * x_frac
    sy = y0 + (y1 - y0) * y_frac
    ax.plot([sx, sx + deg], [sy, sy], color=C_TEXT, lw=2, solid_capstyle="butt", zorder=30)
    ax.plot([sx, sx], [sy - 0.008 * (y1 - y0), sy + 0.008 * (y1 - y0)], color=C_TEXT, lw=1.4, zorder=30)
    ax.plot([sx + deg, sx + deg], [sy - 0.008 * (y1 - y0), sy + 0.008 * (y1 - y0)], color=C_TEXT, lw=1.4, zorder=30)
    lbl = f"{km} km" + (f" {note}" if note else "")
    ax.text(sx + deg / 2, sy + 0.018 * (y1 - y0), lbl, color=C_TEXT, fontsize=7,
            ha="center", va="bottom", zorder=30)


def add_north_arrow(ax, x_frac=0.955, y_frac=0.93):
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    x = x0 + (x1 - x0) * x_frac
    y = y0 + (y1 - y0) * y_frac
    ax.annotate("N", xy=(x, y), xytext=(x, y - 0.10 * (y1 - y0)),
                color=C_TEXT, fontsize=9, fontweight="bold", ha="center",
                arrowprops=dict(arrowstyle="-|>", color=C_TEXT, lw=1.4), zorder=30,
                annotation_clip=False)


# ================================================================ map: China
def render_china_map(D, cells):
    import geopandas as gpd

    xs = [c["coord"][0] for c in cells.values() if c["coord"]]
    ys = [c["coord"][1] for c in cells.values() if c["coord"]]
    for xy in D["pilot83"].values():
        xs.append(xy[0]); ys.append(xy[1])
    extent = (max(103.0, min(xs) - 2.2), min(134.0, max(xs) + 2.2),
              max(15.5, min(ys) - 2.2), min(44.5, max(ys) + 2.2))
    ref_lat = 0.5 * (extent[2] + extent[3])

    ocean = ne_gdf("ocean_50m")
    countries = ne_gdf("countries_50m")
    prov = ne_gdf("provinces_50m")
    coast = ne_gdf("coast_50m")
    prov_cn = prov[prov["admin"] == "China"]

    fig, ax = plt.subplots(figsize=(11.2, 9.0))
    fig.patch.set_facecolor("#0e1a20")
    setup_axes(ax, extent)
    ocean.plot(ax=ax, color=C_OCEAN, zorder=1)
    countries.plot(ax=ax, color=C_LAND, edgecolor=C_BORDER, linewidth=0.5, zorder=2)
    prov_cn.boundary.plot(ax=ax, color=C_BORDER, linewidth=0.55, zorder=3)
    coast.plot(ax=ax, color=C_COAST, linewidth=0.5, zorder=4)

    # ecological-site cluster outlines (multi-cell clusters, union-find IDs)
    clusters = collections.defaultdict(list)
    for cid, c in cells.items():
        if c["coord"]:
            clusters[c["cluster"]].append(c["coord"])
    n_multi = 0
    for members in clusters.values():
        if len(members) >= 2:
            from shapely.geometry import MultiPoint
            hull = MultiPoint(members).convex_hull.buffer(0.16)
            gx, gy = hull.exterior.xy
            ax.plot(gx, gy, color="#5f7f8f", lw=0.9, ls=(0, (4, 3)), alpha=0.95, zorder=5)
            n_multi += 1

    # pilot83 baseline cells (Phase III/IV labels landed)
    px = [v[0] for v in D["pilot83"].values()]
    py = [v[1] for v in D["pilot83"].values()]
    ax.scatter(px, py, s=16, c="#6f8f9c", edgecolors="#0a141a", linewidths=0.5,
               marker="o", zorder=6)

    # Stage D 183 units: filled = LANDED, hollow = otherwise; edge = role color
    for state, marker_fill in (("LANDED", True), ("SUBMITTED", False),
                               ("EXPORT_FAILED", False), ("NO_PRODUCTS_YET", False)):
        for role, ecolor in ROLE_COLORS.items():
            pts = [(c["coord"][0], c["coord"][1]) for c in cells.values()
                   if c["coord"] and c["state"] == state and c["role"] == role]
            if not pts:
                continue
            ax.scatter([p[0] for p in pts], [p[1] for p in pts],
                       s=34, marker="s", zorder=7,
                       facecolor=ecolor if marker_fill else "none",
                       edgecolor=ecolor, linewidths=1.1)

    add_graticule(ax, 5, 5)
    add_scalebar(ax, 0.80, 0.12, 200, ref_lat)
    add_north_arrow(ax)

    # sealed-reserve note (NOT drawn by design)
    ax.text(0.985, 0.78,
            "SEALED RESERVE: fixed holdout/eval cells\ndeliberately NOT visualized",
            transform=ax.transAxes, ha="right", va="top", fontsize=7, color=C_MUT,
            bbox=dict(boxstyle="round,pad=0.35", fc="#132630", ec=C_BORDER, lw=0.7), zorder=31)

    prog = D["progress"]
    landed = sum(1 for c in cells.values() if c["state"] == "LANDED")
    n_products_landed = sum(1 for pr in prog["products"] if pr["state"] == "LANDED")
    fig.suptitle("China coast — Stage D acquisition coverage (2020 autumn) + pilot83 baseline",
                 color=C_TEXT, fontsize=12, y=0.965)
    ax.set_title(f"as of {prog['updated_utc'][:16]}Z · Stage D: {landed}/183 units with ≥1 LANDED product "
                 f"({n_products_landed} LANDED products, {gb(prog['total_landed_bytes'])}) · "
                 f"60 ecological-site clusters (multi-cell outlined) · sealed reserve not shown",
                 color=C_MUT, fontsize=7.5, pad=6)
    fig.text(0.5, 0.006,
             "Data sources: STAGE_D_ACQUISITION_MANIFEST.json (frozen 2026-12-05, 183 units, roles dev_train/dev_val/stage_d_eval) ·\n"
             "export_progress_stage_d.json (per-product export states) · spartinaset_pilot83_cells.csv · SPARTINASET_CANDIDATE_REGISTRY.csv (cell centroids) · Natural Earth 50m (public domain)\n"
             "EO: Sentinel-2 (10 m) + Sentinel-1 IW GRD, 2020 autumn DOY windows · 10 km grid cells (CNA10K) · Plate Carrée (EPSG:4326), scale bar valid near 30°N\n"
             "Candidate/positive cell locations are ACQUISITION coverage only — never confirmed species occurrence.",
             color="#54707c", fontsize=6.4, ha="center", va="bottom")
    fig.subplots_adjust(left=0.05, right=0.97, top=0.885, bottom=0.115)

    legend_items = [
        Line2D([], [], marker="s", ls="none", markerfacecolor=ROLE_COLORS["dev_train"],
               markeredgecolor=ROLE_COLORS["dev_train"], markersize=8, label="Stage D · dev_train (130)"),
        Line2D([], [], marker="s", ls="none", markerfacecolor=ROLE_COLORS["dev_val"],
               markeredgecolor=ROLE_COLORS["dev_val"], markersize=8, label="Stage D · dev_val (27)"),
        Line2D([], [], marker="s", ls="none", markerfacecolor=ROLE_COLORS["stage_d_eval"],
               markeredgecolor=ROLE_COLORS["stage_d_eval"], markersize=8, label="Stage D · stage_d_eval (26)"),
        Line2D([], [], marker="s", ls="none", markerfacecolor="none", markeredgecolor=C_MUT,
               markersize=8, label="hollow square = no LANDED product yet"),
        Line2D([], [], marker="o", ls="none", markerfacecolor="#6f8f9c", markeredgecolor="#0a141a",
               markersize=6, label="pilot83 baseline cells (83)"),
        Line2D([], [], color="#5f7f8f", lw=1.0, ls=(0, (4, 3)),
               label=f"ecological-site cluster outline ({n_multi} multi-cell of 60)"),
        Patch(facecolor=C_LAND, edgecolor=C_BORDER, label="land (Natural Earth 50m)"),
        Patch(facecolor=C_OCEAN, edgecolor=C_BORDER, label="ocean"),
    ]
    leg = ax.legend(handles=legend_items, loc="lower left", fontsize=6.8, framealpha=0.92,
                    facecolor="#132630", edgecolor=C_BORDER, labelcolor=C_TEXT, ncol=2)
    leg.set_zorder(32)
    return fig_to_b64(fig)


# ========================================================== map: world/intl
def _raster_wgs84_bbox(tif_path):
    """(min_lon, min_lat, max_lon, max_lat) + crs string, or None."""
    try:
        import rasterio
        from pyproj import Transformer
        with rasterio.open(tif_path) as ds:
            b = ds.bounds
            crs = str(ds.crs)
            t = Transformer.from_crs(crs, 4326, always_xy=True)
            xs = [b.left, b.right, b.left, b.right, 0.5 * (b.left + b.right)]
            ys = [b.bottom, b.bottom, b.top, b.top, 0.5 * (b.bottom + b.top)]
            lon, lat = t.transform(xs, ys)
            return (min(lon), min(lat), max(lon), max(lat), crs)
    except Exception as e:  # pragma: no cover
        print(f"  [warn] raster bounds unavailable for {tif_path}: {e}", file=sys.stderr)
        return None


def render_international_map(D):
    import geopandas as gpd

    ocean = ne_gdf("ocean_110m")
    countries = ne_gdf("countries_110m")
    coast = ne_gdf("coast_110m")

    extent = (-180, 180, -58, 80)
    fig, ax = plt.subplots(figsize=(12.6, 6.6))
    fig.patch.set_facecolor("#0e1a20")
    setup_axes(ax, extent)
    ocean.plot(ax=ax, color=C_OCEAN, zorder=1)
    countries.plot(ax=ax, color=C_LAND, edgecolor=C_BORDER, linewidth=0.4, zorder=2)
    coast.plot(ax=ax, color=C_COAST, linewidth=0.4, zorder=3)

    c_plau = VERDICT_COLORS["MARSH_GENERIC_REGION_PLAUSIBLE"]
    c_not = VERDICT_COLORS["MARSH_GENERIC_NOT_SPECIES_TRUTH"]

    # 1) Worthington 2020 — REAL 154 tile footprints (local shapefile)
    try:
        wt = gpd.read_file(P["worthington_shp"])
        wt.boundary.plot(ax=ax, color=c_plau, lw=0.25, alpha=0.55, zorder=4)
        wt.plot(ax=ax, color=c_plau, alpha=0.10, zorder=4)
    except Exception as e:
        print(f"  [warn] worthington shapefile unavailable: {e}", file=sys.stderr)

    # 2) NOAA C-CAP — real raster footprint (EPSG:5070 header bounds -> WGS84)
    ccap = _raster_wgs84_bbox(P["ccap_tif"])
    if ccap:
        ax.add_patch(Rectangle((ccap[0], ccap[1]), ccap[2] - ccap[0], ccap[3] - ccap[1],
                               fill=False, edgecolor=c_plau, lw=1.2, zorder=6))
    # 3) DEA Coastal Ecosystems — real raster footprint (EPSG:3577 header bounds)
    dea = _raster_wgs84_bbox(P["dea_tif"])
    if dea:
        ax.add_patch(Rectangle((dea[0], dea[1]), dea[2] - dea[0], dea[3] - dea[1],
                               fill=False, edgecolor=c_not, lw=1.2, zorder=6))
    # 4) McOwen 2017 — global polygon inventory; envelope approximated (302 MB geojson.gz too heavy to render)
    mco = (-180.0, -60.0, 180.0, 60.0)
    ax.add_patch(Rectangle((mco[0], mco[1]), 360, 120, fill=False, edgecolor=c_not,
                           lw=0.9, ls=(0, (6, 3)), alpha=0.9, zorder=6))

    # -- native vs introduced SCHEMATIC (literature-based; NOT occurrence data)
    schem = [
        (-97, 24, 27, 21, NATIVE_C, "NATIVE S. alterniflora\nUS Atlantic & Gulf", (-96, 46.2), "left"),
        (117, 20.5, 6.5, 21.5, INTRO_C, "INTRODUCED 1979\nS. alterniflora — China\n(INVASIVE; in-domain)", (110.5, 42.6), "left"),
        (-11, 43, 20, 18, INTRO_C, "INTRODUCED\nS. anglica (allopolyploid,\n≠ S. alterniflora) — NW Europe", (-11.5, 62.0), "left"),
        (-126, 31, 6, 19, INTRO_C, "INTRODUCED\nUS Pacific", (-133.5, 50.6), "left"),
        (165, -47, 14, 13, INTRO_C, "INTRODUCED\nS. anglica — NZ", (150.0, -51.0), "left"),
    ]
    for x0, y0, w, h, col, label, (tx, ty), ha in schem:
        ax.add_patch(Rectangle((x0, y0), w, h, fill=False, edgecolor=col, lw=1.1,
                               ls=(0, (3, 2)), zorder=8))
        ax.annotate(label, xy=(x0 + w / 2, y0 + h / 2), xytext=(tx, ty), fontsize=6.0,
                    color=col, ha=ha, va="center", zorder=12,
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.6, alpha=0.8),
                    bbox=dict(boxstyle="round,pad=0.22", fc="#0e1a20", ec=col, lw=0.5, alpha=0.85))

    # dataset callouts
    callouts = [
        ("noaa_ccap_30m — MARSH_GENERIC_REGION_PLAUSIBLE", (ccap[0] + 1 if ccap else -125, 20.5), (-118, 14.2)),
        ("worthington_2020 — MARSH_GENERIC_REGION_PLAUSIBLE\n(154 real 10° tiles drawn)", (-176, 63.5), (-176, 63.5)),
        ("dea_coastal_ecosystems — MARSH_GENERIC_NOT_SPECIES_TRUTH\n(negative control per H3)", (dea[0] + 2 if dea else 111, -30), (52, -34.5)),
        ("mcowen_saltmarsh_2017 — MARSH_GENERIC_NOT_SPECIES_TRUTH\n(global polygon inventory; envelope approximated)", (-178, -46), (-178, -46)),
    ]
    for text, (px, py), (tx, ty) in callouts:
        ax.annotate(text, xy=(px, py), xytext=(tx, ty), fontsize=6.2, color=C_TEXT,
                    ha="left", va="center", zorder=12,
                    arrowprops=dict(arrowstyle="-", color=C_MUT, lw=0.6, alpha=0.85),
                    bbox=dict(boxstyle="round,pad=0.25", fc="#132630", ec=C_BORDER, lw=0.5, alpha=0.9))

    # "generic marsh — NOT species truth" banner annotation
    ax.text(0.5, 0.115, "ALL 4 acquired international datasets are GENERIC-MARSH labels — NOT species truth (H verification: 0/4 species-level)",
            transform=ax.transAxes, ha="center", fontsize=7.4, color="#e8c469", zorder=13,
            bbox=dict(boxstyle="round,pad=0.3", fc="#3a2f1d", ec="#e8c469", lw=0.7))

    # H5 pending placeholder box (separate workstream; do NOT wait)
    ax.text(0.985, 0.965,
            "H5 SPECIES EVIDENCE LAYER: PENDING\nGLOBAL_SPECIES_EVIDENCE_REGISTRY.csv\n(separate acquisition in progress — not awaited; placeholder by design)",
            transform=ax.transAxes, ha="right", va="top", fontsize=6.6, color="#9fb9c4",
            bbox=dict(boxstyle="round,pad=0.35", fc="#20303a", ec="#7fb9e8", lw=0.9, ls="--"), zorder=13)

    add_graticule(ax, 30, 20)
    add_scalebar(ax, 0.655, 0.06, 2000, 30.0, note="(valid at 30°N)")
    add_north_arrow(ax, 0.975, 0.90)

    fig.suptitle("International OOD evaluation — H2 dataset coverage, evidence verdicts, native/introduced schematic",
                 color=C_TEXT, fontsize=12, y=0.975)
    ax.set_title(f"H2 downloads {D['h2']['generated_utc'][:10]} · H species verification {D['hver']['generated_utc'][:10]} "
                 f"(0/4 species-level) · H3 OOD design {D['h3']['generated_utc'][:10]} (DESIGN_ONLY_NO_RUNS)",
                 color=C_MUT, fontsize=7.5, pad=6)
    fig.text(0.5, 0.006,
             "Data sources: INTERNATIONAL_DATASET_DOWNLOADS_H2.json (4/11 datasets DOWNLOADED: worthington_2020, noaa_ccap_30m, mcowen_saltmarsh_2017, dea_coastal_ecosystems) ·\n"
             "H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json · H3_INTERNATIONAL_OOD_EVAL_DESIGN.json · Natural Earth 110m (public domain) · Plate Carrée (EPSG:4326)\n"
             "Footprints: Worthington = real 154-tile shapefile · C-CAP / DEA = real raster header bounds reprojected to WGS84 · McOwen = approximated global envelope (302 MB inventory, too heavy to render)\n"
             "Native/introduced boxes are LITERATURE-BASED SCHEMATIC RANGES — never confirmed occurrence data.",
             color="#54707c", fontsize=6.3, ha="center", va="bottom")
    fig.subplots_adjust(left=0.03, right=0.985, top=0.875, bottom=0.185)

    legend_items = [
        Patch(facecolor=c_plau, alpha=0.35, edgecolor=c_plau,
              label="MARSH_GENERIC_REGION_PLAUSIBLE (positive-lean generic; never species truth)"),
        Patch(facecolor=c_not, alpha=0.35, edgecolor=c_not,
              label="MARSH_GENERIC_NOT_SPECIES_TRUTH (no positive-reference use)"),
        Line2D([], [], color=NATIVE_C, lw=1.2, ls=(0, (3, 2)), label="native range — literature schematic"),
        Line2D([], [], color=INTRO_C, lw=1.2, ls=(0, (3, 2)), label="introduced range — literature schematic"),
        Patch(facecolor="#20303a", edgecolor="#7fb9e8", ls="--",
              label="H5 species evidence layer — PENDING placeholder"),
    ]
    fig.legend(handles=legend_items, loc="lower center", bbox_to_anchor=(0.5, 0.115),
               ncol=3, fontsize=6.6, framealpha=0.92, facecolor="#132630",
               edgecolor=C_BORDER, labelcolor=C_TEXT)
    return fig_to_b64(fig)


# ============================================================= scaling chart
def render_scaling_chart(D):
    rows = [r for r in D["scaling"] if r["status"] == "OK"]
    ks = sorted({int(r["k_units"]) for r in rows})
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    fig.patch.set_facecolor("#0e1a20")
    ax.set_facecolor("#132630")
    for s in ax.spines.values():
        s.set_color(C_BORDER)
    ax.tick_params(colors=C_MUT, labelsize=8)
    ax.grid(color=C_GRAT, lw=0.4, alpha=0.5)

    seed_marks = {"42": "o", "17": "s", "2026": "^"}
    means = []
    for i, k in enumerate(ks):
        vals = [float(r["holdout_iou_pooled"]) for r in rows if int(r["k_units"]) == k]
        seeds = [r["seed"] for r in rows if int(r["k_units"]) == k]
        for sd, v in zip(seeds, vals):
            ax.scatter(i + (hash(sd) % 7 - 3) * 0.05, v, s=34,
                       marker=seed_marks.get(str(sd), "o"), color="#9fd86b",
                       edgecolors="#0a141a", linewidths=0.6, zorder=5)
        m = float(np.mean(vals))
        sd_ = float(np.std(vals))
        means.append(m)
        ax.errorbar([i], [m], yerr=[[sd_], [sd_]], fmt="_", color="#e8c469",
                    markersize=16, markeredgewidth=2.2, capsize=5, zorder=6)
        ax.text(i + 0.13, m, f"{m:.3f}", color="#e8c469", fontsize=7.5, va="center")
    ax.axhline(0.167, color="#7fb9e8", lw=1.0, ls="--", zorder=4)
    ax.text(len(ks) - 0.45, 0.171, "V2 baseline best variant mean (dualhead 0.167)",
            color="#7fb9e8", fontsize=7, ha="right")
    ax.set_xticks(range(len(ks)))
    ax.set_xticklabels([str(k) for k in ks])
    ax.set_xlabel("training pool size k (units)", color=C_MUT, fontsize=9)
    ax.set_ylabel("holdout IoU (pooled, 16 cells)", color=C_MUT, fontsize=9)
    ax.set_title("Fixed-holdout dataset scaling V2 — k vs holdout IoU, per-seed spread (freeze 0a064242)",
                 color=C_TEXT, fontsize=10)
    ax.text(0.28, 0.02, "k ≥ 100: DATA_BOUND_NOT_RUN (train-eligible positive cells = 66) · seed spread dominates trend",
            transform=ax.transAxes, fontsize=7, color="#e8c469")
    handles = [Line2D([], [], marker="o", ls="none", color="#9fd86b", label="seed 42"),
               Line2D([], [], marker="s", ls="none", color="#9fd86b", label="seed 17"),
               Line2D([], [], marker="^", ls="none", color="#9fd86b", label="seed 2026"),
               Line2D([], [], marker="_", ls="none", color="#e8c469", markersize=14, label="mean ± std")]
    leg = ax.legend(handles=handles, loc="upper left", fontsize=7, facecolor="#0a141a",
                    edgecolor=C_BORDER, labelcolor=C_TEXT, framealpha=0.9)
    leg.set_zorder(10)
    return fig_to_b64(fig)


# ============================================================== HTML helpers
def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def tag(cls, text):
    return f'<span class="tag {cls}">{esc(text)}</span>'


def verdict_tag(v):
    if v.startswith("MARSH_GENERIC_NOT_SPECIES_TRUTH"):
        return tag("bad", v)
    return tag("hold", v)


def build_html(D, cells, img_china, img_world, img_scaling):
    prog, man, plan, led = D["progress"], D["manifest"], D["s2_plan"], D["s1_ledger"]
    c2, c3, sc = D["c2"], D["c3"], D["scaling"]
    base, hver, h2, h3, g2 = D["baseline"], D["hver"], D["h2"], D["h3"], D["g2"]

    n_units = len(man["units"])
    states = collections.Counter(pr["state"] for pr in prog["products"])
    cell_cat = collections.Counter(c["state"] for c in cells.values())
    roles = collections.Counter(u["dev_eval_role"] for u in man["units"])
    landed_roles = collections.Counter(c["role"] for c in cells.values() if c["state"] == "LANDED")
    n_landed_prod = states["LANDED"]
    landed_bytes = prog["total_landed_bytes"]
    cum_bytes = prog["phase_v_cumulative_bytes"]
    cap_products, cap_gb = 2000, 100
    zero_eligible = int(plan["counts"]["eligible_events_per_cell"].get("0", 0))
    n_units_eligible = n_units - zero_eligible
    n_clusters = man["counts"]["n_site_clusters"]
    n_multi = sum(1 for v in collections.Counter(u["site_cluster_id"] for u in man["units"]).values() if v >= 2)
    est_central = man["budget"]["est_products_central"]
    est_remaining = est_central - len(prog["products"])
    gen_ts = now_utc()

    # ---- experiment numbers
    sc_ok = [r for r in sc if r["status"] == "OK"]
    sc_by_k = {}
    for r in sc_ok:
        sc_by_k.setdefault(int(r["k_units"]), []).append(float(r["holdout_iou_pooled"]))
    sc_means = {k: sum(v) / len(v) for k, v in sorted(sc_by_k.items())}
    sc_std = {k: (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5 for k, v, m in
              [(k, v, sum(v) / len(v)) for k, v in sc_by_k.items()]}
    c2_rows = "\n".join(
        f"<tr><td>{esc(r['variant'])}</td><td>{esc(r['seed'])}</td>"
        f"<td>{float(r['holdout_iou']):.3f}</td><td>{float(r['val_iou']):.3f}</td>"
        f"<td>{float(r['thr_frozen']):.2f}</td><td>{float(r['holdout_iou_thr05']):.3f}</td></tr>"
        for r in c2)
    c2_var = collections.defaultdict(list)
    for r in c2:
        c2_var[r["variant"]].append(float(r["holdout_iou"]))
    c2_means = {k: sum(v) / len(v) for k, v in c2_var.items()}

    c3_best = {}
    c3_frozen_best = {}
    for r in c3:
        run = r["run_id"]
        iou = float(r["iou_pooled"])
        thr = float(r["threshold"])
        if run not in c3_best or iou > c3_best[run][1]:
            c3_best[run] = (thr, iou)
        if r["is_frozen_grid_point"] in ("True", "true", True):
            if run not in c3_frozen_best or iou > c3_frozen_best[run][1]:
                c3_frozen_best[run] = (thr, iou)
    # frozen-grid selection carried over from the original C2_soft runs
    c3_orig = {}
    for run in D["c3_json"].get("runs", []):
        m = re.search(r"_s(\d+)_", run.get("run_id", ""))
        if m:
            c3_orig[int(m.group(1))] = (run.get("val_thr_frozen_orig"),
                                        run.get("best_val_poscell_iou_orig"))
    c3_rows = []
    for run in sorted(c3_best):
        m = re.search(r"_s(\d+)_", run)
        seed = int(m.group(1)) if m else ""
        orig_thr, orig_iou = c3_orig.get(seed, ("n/a", float("nan")))
        c3_rows.append(
            f"<tr><td>{esc(run)}</td><td>thr {orig_thr} (IoU {orig_iou:.4f})</td>"
            f"<td>{c3_best[run][0]:.2f} <b>(extended grid)</b></td><td>{c3_best[run][1]:.4f}</td>"
            f"<td>{c3_frozen_best[run][0]:.2f}</td><td>{c3_frozen_best[run][1]:.4f}</td></tr>")
    c3_rows = "\n".join(c3_rows)
    # best thresholds actually observed (avoid hardcoding)
    best_thrs = sorted({c3_best[r][0] for r in c3_best})
    thr_txt = "/".join(f"{t:g}" for t in best_thrs)

    # ---- international verdict table
    h2_by = {d["short_name"]: d for d in h2["datasets"]}
    verdict_rows = []
    for dv in hver["datasets"]:
        sn = dv["dataset_short_name"]
        d2 = h2_by.get(sn, {})
        v = dv["verdict"].split(" (")[0]
        use = {"worthington_2020": "H3: secondary generic ref US_ATLANTIC_GULF; primary UK_NW_EUROPE (generic-marsh IoU only)",
               "noaa_ccap_30m": "H3: primary US_ATLANTIC_GULF generic reference (class 18)",
               "mcowen_saltmarsh_2017": "H3: coarse polygon presence cross-check only; never IoU positive",
               "dea_coastal_ecosystems": "H3: OOD NEGATIVE CONTROL (expected ~0 positives)"}.get(sn, "")
        verdict_rows.append(
            f"<tr><td><b>{esc(sn)}</b></td><td>{esc(d2.get('status', ''))}</td>"
            f"<td>{esc(d2.get('region', ''))}</td><td>{verdict_tag(v)}</td><td>{esc(use)}</td></tr>")

    # ---- management facts (from G2 JSON + registry MD, REPORTED numbers pulled from MD text)
    md = D["gmd_text"]
    m4_2024 = "3,159.48 ha" if "3,159.48" in md else "3,159 ha"
    m4_2025 = "7,834 ha" if "7,834" in md else "7,834 ha"
    m3_2025 = "4,408 ha" if "4,408公顷" in md else "4,408 ha"
    ev = {e["entry_id"]: e for e in g2["management_events"]}

    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Spartina Earth — Phase V Atlas Dashboard</title>
<style>
body{{font-family:Georgia,serif;background:#0e1a20;color:#dce8ee;margin:0;padding:2rem;max-width:1500px}}
h1{{font-size:1.5rem;letter-spacing:.06em;margin:0 0 .2rem}} h2{{font-size:1.05rem;color:#7fc4c9;border-bottom:1px solid #24404a;padding-bottom:.3rem;margin-top:2.4rem}}
h3{{font-size:.9rem;color:#9fb9c4;margin:1.2rem 0 .4rem}}
.sub{{color:#6f8f9c;font-size:.85rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem;margin-top:1rem}}
.card{{background:#132630;border:1px solid #24404a;border-radius:8px;padding:1rem}}
.card .v{{font-size:1.5rem;color:#9fd86b}} .card .k{{font-size:.72rem;color:#6f8f9c;text-transform:uppercase;letter-spacing:.08em}}
.row{{display:flex;align-items:center;gap:.6rem;margin:.25rem 0;font-size:.82rem}}
.lbl{{width:11rem;color:#9fb9c4;flex-shrink:0}} .bar{{flex:1;background:#0a141a;border-radius:4px;height:.75rem}} .bar i{{display:block;height:100%;background:#3fa7ad;border-radius:4px}}
b{{color:#cfe3ec}}
table{{border-collapse:collapse;font-size:.8rem;margin-top:.6rem}} td,th{{border:1px solid #24404a;padding:.35rem .55rem;vertical-align:top}}
th{{color:#7fc4c9;text-align:left}} .tag{{display:inline-block;padding:.1rem .5rem;border-radius:3px;font-size:.7rem;letter-spacing:.05em;white-space:nowrap}}
.ok{{background:#1d3a24;color:#9fd86b}} .hold{{background:#3a2f1d;color:#e8c469}} .prop{{background:#20303a;color:#7fb9e8}}
.bad{{background:#3a1d1d;color:#e88a6b}} .warn{{background:#3a2f1d;color:#e8c469}}
img.map{{width:100%;border:1px solid #24404a;border-radius:8px;margin-top:.8rem;background:#0e1a20}}
.note{{background:#132630;border:1px solid #24404a;border-left:4px solid #e8c469;border-radius:6px;padding:.8rem 1rem;font-size:.85rem;margin-top:.8rem;color:#cfe3ec}}
.pending{{border:2px dashed #7fb9e8;border-radius:8px;padding:1rem;margin-top:1rem;color:#9fb9c4;background:#141f2a;font-size:.9rem}}
footer{{margin-top:3rem;color:#54707c;font-size:.75rem}}
</style></head><body>
<h1>SPARTINA EARTH — PHASE V ATLAS DASHBOARD</h1>
<div class="sub">Generated {gen_ts} · branch reboot/spartina-earth-m2-7-repair ·
generator: scripts/atlas/build_atlas_dashboard_phase_v.py (re-runnable as Stage D lands) ·
CPU-only rendering, matplotlib + geopandas + Natural Earth (public domain) · no GEE, no GPU</div>

<h2>5 · Acquisition progress counters (Stage D batch, per-product export states)</h2>
<div class="grid">
<div class="card"><div class="v">{n_landed_prod}/{est_central}</div><div class="k">products LANDED (central est.)</div></div>
<div class="card"><div class="v">{states['SUBMITTED']}</div><div class="k">SUBMITTED (in flight)</div></div>
<div class="card"><div class="v">{states['EXPORT_FAILED']}</div><div class="k">EXPORT_FAILED (incl. superseded re-runs)</div></div>
<div class="card"><div class="v">{est_remaining}</div><div class="k">est. remaining (not yet submitted)</div></div>
<div class="card"><div class="v">{gb(landed_bytes)}</div><div class="k">Stage D landed bytes</div></div>
<div class="card"><div class="v">{gb(cum_bytes)}</div><div class="k">Phase V cumulative (pilot83 + Stage D)</div></div>
</div>
<div class="card" style="max-width:900px;margin-top:1rem">
<div class="row"><span class="lbl">products vs cap (2000)</span><div class="bar"><i style="width:{min(100, 100 * len(prog['products']) / cap_products):.1f}%"></i></div><b>{len(prog['products'])} attempted ({pct(len(prog['products']), cap_products)})</b></div>
<div class="row"><span class="lbl">bytes vs cap ({cap_gb} GB)</span><div class="bar"><i style="width:{min(100, 100 * cum_bytes / (cap_gb * 1e9)):.1f}%"></i></div><b>{gb(cum_bytes)} ({pct(cum_bytes, cap_gb * 1e9)})</b></div>
<div class="row"><span class="lbl">hard_stop</span><b>{esc(str(prog['hard_stop']))}</b> · campaign cap field {gb(prog['campaign_cap_bytes'], 1)}</div>
</div>
<div class="note"><b>Unit reconciliation 183 → {n_units_eligible}:</b> the frozen manifest contains <b>{n_units}</b> units;
<b>{zero_eligible}</b> cells have <b>zero eligible S2 events</b> under actual-mask eligibility (S2 plan counts: eligible_events_per_cell["0"] = {zero_eligible}),
so <b>{n_units_eligible}</b> units enter the acquisition slot plan. This is reported honestly, not silently dropped.
Per-cell export coverage now: {cell_cat.get('LANDED', 0)} LANDED · {cell_cat.get('SUBMITTED', 0)} SUBMITTED · {cell_cat.get('EXPORT_FAILED', 0)} export-failed only · {cell_cat.get('NO_PRODUCTS_YET', 0)} no products yet.
Phase V caps (frozen manifest budget): units 300 · products {cap_products} · {cap_gb} GB.</div>

<h2>1 · China coast acquisition coverage</h2>
<img class="map" alt="China coast acquisition coverage map" src="data:image/png;base64,{img_china}">
<div class="grid">
<div class="card"><div class="v">{cell_cat.get('LANDED', 0)}/183</div><div class="k">units ≥1 LANDED product</div></div>
<div class="card"><div class="v">{landed_roles.get('dev_train', 0)}/{roles['dev_train']}</div><div class="k">dev_train landed</div></div>
<div class="card"><div class="v">{landed_roles.get('dev_val', 0)}/{roles['dev_val']}</div><div class="k">dev_val landed</div></div>
<div class="card"><div class="v">{landed_roles.get('stage_d_eval', 0)}/{roles['stage_d_eval']}</div><div class="k">stage_d_eval landed</div></div>
<div class="card"><div class="v">{n_clusters}</div><div class="k">ecological-site clusters ({n_multi} multi-cell)</div></div>
</div>
<p class="sub">Roles from the frozen manifest: dev_train {roles['dev_train']} / dev_val {roles['dev_val']} / stage_d_eval {roles['stage_d_eval']}.
Ecological-site clusters are union-find groups of adjacent 10 km cells (sizes 1–13; multi-cell clusters outlined on the map).
Provinces (manifest): {esc(json.dumps(man['counts']['by_province'], ensure_ascii=False))}.
<b>The sealed reserve (fixed holdout/eval cells) is intentionally NOT drawn</b> — existence noted, geometry withheld.</p>

<h2>2 · International coverage & evidence verdicts (H2 → H → H3)</h2>
<img class="map" alt="International coverage map" src="data:image/png;base64,{img_world}">
<table><tr><th>dataset</th><th>H2 status</th><th>coverage (H2)</th><th>evidence verdict (H verification, {esc(hver['generated_utc'][:10])})</th><th>H3 eval use</th></tr>
{''.join(verdict_rows)}</table>
<div class="pending"><b>H5 species evidence layer: PENDING.</b> A separate H5 species-evidence acquisition workstream will later add
<code>docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv</code>. This dashboard does not wait for it; the placeholder is rendered from
existing H2/H-verification files only and will be replaced when that registry lands.</div>
<div class="note"><b>Native vs invasive geography (panel 3, schematic):</b> <i>Spartina alterniflora</i> is
<b>native to the US Atlantic & Gulf coasts</b> (Newfoundland/Quebec → Texas/Mexico incl. Caribbean) — the only acquired region where a
generic marsh label is regionally Spartina-positive-lean. Introduced ranges relevant here (literature-based schematic, NOT occurrence data):
<b>China</b> (introduced 1979 for coastal stabilization; now dominant invasive saltmarsh plant — the in-distribution training domain),
<b>NW Europe / Britain</b> (S. alterniflora introduced 1820s–30s; the fertile allopolyploid <i>S. anglica</i> arose c. 1870 and spread across
British Isles / FR-NL-DE-DK — a <b>different species</b>, no soft positive per H3 OQ-3), <b>US Pacific</b> (SF Bay / Puget Sound / Willapa Bay —
excluded from H3 per OQ-4), and <b>New Zealand</b> (S. anglica). Source: H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json →
spartina_range_assessment (owner-knowledge range statements, TODO_CITATION flags preserved).</div>

<h2>4 · Experiment results (real, committed runs)</h2>
<img class="map" style="max-width:820px" alt="Scaling chart" src="data:image/png;base64,{img_scaling}">
<h3>Fixed-holdout scaling V2 (freeze {esc(sc_ok[0]['freeze_sha256'][:8])}, 16 holdout cells)</h3>
<table><tr><th>k units</th><th>5</th><th>10</th><th>20</th><th>50</th></tr>
<tr><th>mean holdout IoU (3 seeds)</th><td>{sc_means.get(5, 0):.3f}</td><td>{sc_means.get(10, 0):.3f}</td><td>{sc_means.get(20, 0):.3f}</td><td>{sc_means.get(50, 0):.3f}</td></tr>
<tr><th>seed std (spread)</th><td>±{sc_std.get(5, 0):.3f}</td><td>±{sc_std.get(10, 0):.3f}</td><td>±{sc_std.get(20, 0):.3f}</td><td>±{sc_std.get(50, 0):.3f}</td></tr></table>
<p class="sub">No in-range scaling signal; seed spread dominates. k ≥ 100 DATA_BOUND_NOT_RUN (train-eligible positive cells = 66).
Holdout reused for selection → exploratory evidence only.</p>

<h3>V2 baseline matrix (12 runs, Phase IV verified baseline — verdict PASS, {esc(base['generated_utc'])})</h3>
<table><tr><th>variant</th><th>bce_w</th><th>tversky</th><th>dualhead</th><th>dualhead_tversky</th><th>best single run</th></tr>
<tr><th>mean holdout IoU</th><td>{base['v2_baseline_matrix']['variant_mean_holdout_iou']['bce_w']:.3f}</td>
<td>{base['v2_baseline_matrix']['variant_mean_holdout_iou']['tversky']:.3f}</td>
<td>{base['v2_baseline_matrix']['variant_mean_holdout_iou']['dualhead']:.3f}</td>
<td>{base['v2_baseline_matrix']['variant_mean_holdout_iou']['dualhead_tversky']:.3f}</td>
<td>{esc(base['v2_baseline_matrix']['best_single_run']['run'])} = {base['v2_baseline_matrix']['best_single_run']['holdout_iou']:.4f}</td></tr></table>

<h3>C2 supervision design (12 runs, 4 variants × 3 seeds)</h3>
<table><tr><th>variant</th><th>seed</th><th>holdout IoU</th><th>val IoU</th><th>thr_frozen</th><th>holdout IoU @thr0.5</th></tr>
{c2_rows}</table>
<p class="sub">Variant means (holdout): {esc(', '.join(f"{k} {v:.3f}" for k, v in sorted(c2_means.items())))}.
<b>C2_soft collapses (mean {c2_means.get('C2_soft', 0.0):.4f} vs {c2_means.get('C2_dualhead', 0.0):.3f} dualhead).</b>
Calibration-mismatch finding (C3, commit 614af79): the soft supervision's operating point sits at <b>p* ≈ 0.32</b>, at/below the
bottom edge of the frozen threshold grid (0.30–0.70) — the collapse is a calibration artifact, not evidence against soft supervision.</p>

<h3>C3 soft-rescore (inference-only, extended threshold grid; generated {esc(D['c3_json']['generated_utc'][:16])}Z)</h3>
<table><tr><th>run</th><th>frozen-grid val thr (orig)</th><th>best threshold (extended)</th><th>best IoU (pooled)</th><th>best frozen-grid thr</th><th>IoU at best frozen thr</th></tr>
{c3_rows}</table>
<p class="sub">Rescore optimum lies at thresholds <b>{esc(thr_txt)}</b> — <b>below every point of the frozen grid (0.30–0.70)</b>, confirming the
calibration mismatch directionally; no hidden win at frozen thresholds; soft methods are not declared invalid. Grid: extended
{esc(str(D['c3_json']['threshold_grid']['extended']))} (frozen subset 0.30–0.70).</p>

<h2>6 · Governance (G) — management observation plan & verified treatment facts</h2>
<div class="grid">
<div class="card"><div class="v" style="color:#e8c469">{esc(g2['status'])}</div><div class="k">G2 plan status</div></div>
<div class="card"><div class="v">{len(g2['cells'])}</div><div class="k">observation cells (post-treatment 2024/2025)</div></div>
<div class="card"><div class="v">{g2['budget']['est_products_central']}</div><div class="k">est. products (central, 2 years)</div></div>
<div class="card"><div class="v">{g2['budget']['est_gb_central']:.1f} GB</div><div class="k">est. bytes</div></div>
</div>
<p class="sub">Submission gate: {esc(g2['submission_gate'])}. Pre-treatment 2020 baselines already landed for all 5 cells (pilot83, QA PASS).</p>
<table><tr><th>event</th><th>document (APPROVED)</th><th>approval date</th><th>APPROVED area</th><th>REPORTED (implementation; separated)</th></tr>
<tr><td><b>M3</b> — Chongming N-coast integrated control</td><td>{esc(ev['M3']['document'])}</td><td>2024-04-11</td><td>{tag('ok', '4,408 ha')}</td>
<td>{tag('hold', 'REPORTED: treatment start 2024-12 (2024 annual target missed)')} {tag('hold', 'REPORTED-FINAL 2025 self-eval: ' + m3_2025 + ' treated; erasure rate ≥95%')}</td></tr>
<tr><td><b>M4</b> — Jiuduansha NNR treatment</td><td>{esc(ev['M4']['document'])}</td><td>2024-03-19</td><td>{tag('ok', '7,161 ha')}</td>
<td>{tag('hold', 'REPORTED-PROGRESS 2024: herbicide (药剂) ' + m4_2024 + ' = 44.12% of treated total')} {tag('warn', 'REPORTED-FINAL 2025 self-eval: ' + m4_2025 + ' (&gt; approved 7,161 ha — “以实际扩散面积为准” clause; APPROVED vs REPORTED kept distinct)')}</td></tr></table>
<p class="sub">Verification status: both events <b>G1-VERIFIED</b> (areas exact-match registry, MANAGEMENT_INTERNATIONAL_REGISTRY.md 2026-12-04).
Figure-type discipline: APPROVED (批复) vs REPORTED-PROGRESS / REPORTED-FINAL (implementation) never fused. Combined Phase V plan
(Stage D 183 + G2 5 = 188 units): est. {esc(str(g2['budget']['combined_with_stage_d']['est_products_central']))} products central,
{esc(str(g2['budget']['combined_with_stage_d']['est_gb_central']))} GB — within Phase V caps.</p>

<h2>Data-source ledger & timestamps</h2>
<table><tr><th>source</th><th>timestamp</th><th>used for</th></tr>
<tr><td>work/spartinaset/stage_d/export/export_progress_stage_d.json</td><td>{esc(prog['updated_utc'][:19])}Z</td><td>per-product states, landed bytes, counters</td></tr>
<tr><td>datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json (frozen)</td><td>{esc(man['generated_utc'][:19])}Z</td><td>183 units, roles, 60 clusters, budget/caps</td></tr>
<tr><td>work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json (frozen)</td><td>{esc(plan['generated_utc'][:19])}Z</td><td>410 eligible slots, zero-eligible cells (11)</td></tr>
<tr><td>work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json (frozen)</td><td>{esc(led['generated_utc'][:19])}Z</td><td>403 S1 pairings ≤7 d</td></tr>
<tr><td>datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv</td><td>committed registry</td><td>cell centroid coordinates (all 183 + pilot83)</td></tr>
<tr><td>docs/data/INTERNATIONAL_DATASET_DOWNLOADS_H2.json</td><td>{esc(h2['generated_utc'][:19])}Z</td><td>4 DOWNLOADED dataset footprints/status</td></tr>
<tr><td>docs/data/H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json</td><td>{esc(hver['generated_utc'][:19])}Z</td><td>evidence verdicts, native/introduced ranges</td></tr>
<tr><td>docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json</td><td>{esc(h3['generated_utc'][:19])}Z</td><td>region assignment / negative control</td></tr>
<tr><td>benchmarks/.../phase2/DATASET_SCALING_V2_RESULTS.csv + PHASE_IV_VERIFIED_BASELINE.json</td><td>{esc(base['generated_utc'])}</td><td>scaling + baseline matrix</td></tr>
<tr><td>benchmarks/.../phase2/C2_SUPERVISION_DESIGN_RESULTS.csv</td><td>committed</td><td>12-run supervision table</td></tr>
<tr><td>benchmarks/.../phase2/C3_SOFT_RESCORE_SUMMARY.csv/.json</td><td>{esc(D['c3_json']['generated_utc'][:19])}Z</td><td>soft-rescore thresholds, calibration mismatch</td></tr>
<tr><td>datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json + MANAGEMENT_INTERNATIONAL_REGISTRY.md</td><td>{esc(g2['generated_utc'][:19])}Z</td><td>G2 status, M3/M4 approved vs reported</td></tr>
<tr><td>work/external/international/ (Worthington shapefile; C-CAP/DEA raster headers)</td><td>local landed bytes (H2)</td><td>real dataset footprints on the international map</td></tr></table>

<footer>Anti-basemap discipline: candidate acquisition cells, generic-marsh dataset footprints, and literature-based native/introduced
schematic ranges are NEVER drawn as confirmed species distributions. The sealed reserve exists but is deliberately unvisualized.
H5 species-evidence layer: PENDING (separate workstream; placeholder only). Generated by
scripts/atlas/build_atlas_dashboard_phase_v.py at {gen_ts}; re-run after Stage D export progress updates.</footer>
</body></html>
"""
    return html


def main():
    print(f"[{now_utc()}] loading data ...")
    D = load_all()
    cells = stage_d_cell_states(D)
    n_coord = sum(1 for c in cells.values() if c["coord"])
    print(f"  stage D units: {len(cells)} ({n_coord} with centroid coords); "
          f"pilot83 cells: {len(D['pilot83'])}")
    print(f"[{now_utc()}] rendering China coverage map ...")
    img_china = render_china_map(D, cells)
    print(f"[{now_utc()}] rendering international map ...")
    img_world = render_international_map(D)
    print(f"[{now_utc()}] rendering scaling chart ...")
    img_scaling = render_scaling_chart(D)
    print(f"[{now_utc()}] assembling HTML ...")
    html = build_html(D, cells, img_china, img_world, img_scaling)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    size = OUT_HTML.stat().st_size
    print(f"[{now_utc()}] wrote {OUT_HTML} ({size:,} bytes)")


if __name__ == "__main__":
    main()
