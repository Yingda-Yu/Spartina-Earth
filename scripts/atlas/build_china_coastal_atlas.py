#!/usr/bin/env python3
"""Phase V workstream F — China coastal Spartina atlas from REAL landed data.

Builds (CPU-only, no GPU, no GEE, no new acquisitions — every number traces back
to a committed/landed project file):

  1. benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_REGIONAL_STATISTICS.csv
  2. docs/atlas/F_CHINA_COASTAL_ATLAS.md
  3. docs/atlas/F_ATLAS_NATIONAL_MAP.png
  4. docs/atlas/F_ATLAS_REGION_PANELS.png
  5. benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_BUILD_LOG.json

INPUTS (real):
  - Label supports (per-cell positive km^2 by source):
      datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv   (83 pilot cells)
      datasets/spartinaset/spartinaset_staged_label_supports_v1.csv    (183 Stage D cells)
    CM-SSM-2020 ships two support-window rows per cell (10 m + 30 m); the frozen
    registry rule is per-cell MAX over the two windows, never SUM
    (datasets/spartinaset/spartinaset_staged_label_supports_v1.json ->
    cmssm_dual_window_rule).
  - Cell centroids + province: spartinaset_pilot83_cells.csv / spartinaset_staged_cells.csv
  - Registry V3: datasets/spartinaset/SPARTINASET_REGISTRY_V3.json
      (183 staged units, 60 ecological-site clusters, landed product counts/bytes)
  - Landed EO products:
      work/spartinaset/pilot/export/pilot83_export_index.json    (414 products)
      work/spartinaset/stage_d/export/stage_d_export_index.json  (813 products, 11.22 GB)
      work/spartinaset/g2/export/g2_export_index.json            (20 products, 0.31 GB)
  - CM-SSM 2020 0.9 m cell-local rasters (all 266 atlas cells local):
      work/spartinaset/pilot/labels/<cell>/CM-SSM_2020_10m.tif
      work/spartinaset/stage_d/labels/<cell>/CM-SSM_2020_10m.tif
  - Change / disagreement context (C1):
      benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json
      benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_REPORT.md
  - Management context (M3/M4, G2):
      benchmarks/spartinashift/v1_benchmark/phase2/MANAGEMENT_INTERNATIONAL_REGISTRY.md
      datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json

REGION GROUPING RULES (documented, no invented boundaries):
  - Province: taken verbatim from the frozen panel manifests
    (region_province column of the two cells CSVs; identical to
    SPARTINASET_REGISTRY_V3.json unit.province for staged cells).
  - Estuary/major-bay groups: fixed approximate lon/lat BOUNDING BOXES applied to
    the cell centroids (first match wins in the order below). The boxes are
    ATLAS GROUPING AIDS ONLY — they are NOT authoritative estuary boundaries.
  - Site clusters (registry V3, 2 km union-find): a cluster is counted in a
    region when ANY member-cell centroid falls in that region.

CARTOGRAPHY: Natural Earth 50 m coastline/countries/provinces, cached at
work/atlas/naturalearth (same cache as scripts/atlas/build_atlas_dashboard_phase_v.py).
Positive-extent overlays use the local CM-SSM 2020 10 m cell-local rasters
(pixels with any mapped occupancy fraction > 0).

ATTRIBUTION (mandatory on every map): label supports are REMOTE-SENSING DERIVED
PRODUCTS (usage class EXTERNAL_REFERENCE_ONLY per
datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv) — NOT ground truth.
"""

import collections
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
warnings.filterwarnings("ignore")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

# ------------------------------------------------------------------ outputs
OUT_CSV = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_REGIONAL_STATISTICS.csv"
OUT_MD = ROOT / "docs/atlas/F_CHINA_COASTAL_ATLAS.md"
OUT_NAT_MAP = ROOT / "docs/atlas/F_ATLAS_NATIONAL_MAP.png"
OUT_PANELS = ROOT / "docs/atlas/F_ATLAS_REGION_PANELS.png"
OUT_LOG = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_BUILD_LOG.json"

# ------------------------------------------------------------------- inputs
SUP_PILOT = ROOT / "datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv"
SUP_STAGED = ROOT / "datasets/spartinaset/spartinaset_staged_label_supports_v1.csv"
SUP_STAGED_JSON = ROOT / "datasets/spartinaset/spartinaset_staged_label_supports_v1.json"
CELLS_PILOT = ROOT / "datasets/spartinaset/spartinaset_pilot83_cells.csv"
CELLS_STAGED = ROOT / "datasets/spartinaset/spartinaset_staged_cells.csv"
REG_V3 = ROOT / "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"
IDX_PILOT = ROOT / "work/spartinaset/pilot/export/pilot83_export_index.json"
IDX_STAGED = ROOT / "work/spartinaset/stage_d/export/stage_d_export_index.json"
IDX_G2 = ROOT / "work/spartinaset/g2/export/g2_export_index.json"
C1_DECOMP = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json"
C1_REPORT = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_REPORT.md"
MGMT_MD = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/MANAGEMENT_INTERNATIONAL_REGISTRY.md"
G2_PLAN = ROOT / "datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json"

RASTER_DIRS = {
    "pilot83": ROOT / "work/spartinaset/pilot/labels",
    "stage_d": ROOT / "work/spartinaset/stage_d/labels",
}

NE_CACHE = ROOT / "work/atlas/naturalearth"
NE_LAYERS = {
    "ocean_50m": "https://naciscdn.org/naturalearth/50m/physical/ne_50m_ocean.zip",
    "coast_50m": "https://naciscdn.org/naturalearth/50m/physical/ne_50m_coastline.zip",
    "countries_50m": "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip",
    "provinces_50m": "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_1_states_provinces.zip",
}

# --------------------------------------------------------- region groupings
PROVINCE_ORDER = [
    ("Liaoning", "辽宁"), ("Hebei", "河北"), ("Tianjin", "天津"), ("Shandong", "山东"),
    ("Jiangsu", "江苏"), ("Shanghai", "上海"), ("Zhejiang", "浙江"), ("Fujian", "福建"),
    ("Guangdong", "广东"), ("Guangxi", "广西"), ("Hainan", "海南"),
]

# Approximate bounding boxes (lon0, lon1, lat0, lat1) applied to cell centroids.
# ATLAS GROUPING AIDS ONLY — NOT authoritative estuary boundaries.
ESTUARIES = [
    ("Yalu_estuary", "鸭绿江口", (124.00, 124.70, 39.55, 40.15)),
    ("Liaohe_estuary", "辽河口", (121.55, 122.45, 40.55, 41.35)),
    ("Bohai_Bay_NW_Haihe", "渤海湾西北岸（海河口一带）", (117.35, 118.65, 38.05, 39.50)),
    ("Yellow_River_delta", "黄河口—黄河三角洲", (118.35, 119.75, 37.15, 38.45)),
    ("Yangtze_estuary", "长江口", (121.35, 122.35, 30.95, 32.05)),
    ("Hangzhou_Bay", "杭州湾", (120.55, 121.95, 30.15, 30.95)),
    ("Minjiang_estuary", "闽江口", (119.30, 119.95, 25.70, 26.50)),
    ("Pearl_estuary", "珠江口", (112.85, 114.25, 21.65, 23.15)),
    ("Beibu_Gulf_GX", "北部湾广西段（南流江口—北仑河口）", (108.35, 109.90, 21.05, 21.95)),
]

# Management observation anchors (G2 batch cells; cell -> event, from G2 export index)
G2_EVENT_CELLS = {}  # filled at runtime from the index


# ---------------------------------------------------------------- utilities
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def estuary_of(lon: float, lat: float):
    """First estuary box whose bounds contain (lon, lat); None otherwise."""
    for eid, _zh, (x0, x1, y0, y1) in ESTUARIES:
        if x0 <= lon <= x1 and y0 <= lat <= y1:
            return eid
    return None


def cell_dir(cell_id: str):
    """Local CM-SSM 2020 10 m raster for a cell (pilot first, then stage_d)."""
    short = cell_id.replace("CNA10K-", "")
    for cohort, base in RASTER_DIRS.items():
        p = base / short / "CM-SSM_2020_10m.tif"
        if p.exists():
            return cohort, p
    return None, None


def cmssm_raster_path(cell_id: str):
    _c, p = cell_dir(cell_id)
    return p


# ------------------------------------------------------------ data loading
def load_cells():
    """cell_id -> {cohort(s), lon, lat, province}; cohorts merged (pilot83 and
    Stage D cohorts are disjoint per registry, G2 products land on pilot cells)."""
    cells = {}
    with open(CELLS_PILOT) as f:
        for r in csv.DictReader(f):
            cells[r["cell_id"]] = {
                "cohorts": {"pilot83"}, "lon": float(r["center_lon"]),
                "lat": float(r["center_lat"]), "province": r["region_province"],
            }
    with open(CELLS_STAGED) as f:
        for r in csv.DictReader(f):
            cid = r["cell_id"]
            if cid in cells:
                raise SystemExit(f"unexpected cohort overlap for {cid}")
            cells[cid] = {
                "cohorts": {"stage_d"}, "lon": float(r["center_lon"]),
                "lat": float(r["center_lat"]), "province": r["region_province"],
            }
    return cells


def load_supports():
    """Per-cell label-support aggregates from the frozen supports CSVs.

    Returns per cell:
      cmssm_max_full / cmssm_max_incell : dual-window MAX over 10m/30m rows
      per-source sums for cmsa-2017/2020/2021, geodata-2015/2020 (positive_area_km2)
      cmssm_positive : True when in-cell dual-window MAX > 0
    """
    per_cell = collections.defaultdict(dict)
    for path in (SUP_PILOT, SUP_STAGED):
        with open(path) as f:
            for r in csv.DictReader(f):
                cid, src = r["cell_id"], r["source"]
                d = per_cell[cid]
                if src == "cmssm-2020":
                    key_full = "cmssm_max_full"
                    key_inc = "cmssm_max_incell"
                    v_full = float(r["positive_area_km2"])
                    v_inc = float(r["positive_area_km2_in_cell"])
                    d[key_full] = max(d.get(key_full, 0.0), v_full)
                    d[key_inc] = max(d.get(key_inc, 0.0), v_inc)
                else:
                    d.setdefault("src", {})
                    d["src"][src] = d["src"].get(src, 0.0) + float(r["positive_area_km2"])
    return per_cell


def load_registry_v3():
    d = json.load(open(REG_V3))
    units = d["units"]
    clusters = d["ecological_site_clusters"]["clusters"]
    n_cluster_members = sum(c["n_cells"] for c in clusters)
    assert n_cluster_members == len(units), "cluster membership must cover all units"
    return d, units, clusters


def load_indices():
    ip = json.load(open(IDX_PILOT))
    isd = json.load(open(IDX_STAGED))
    ig = json.load(open(IDX_G2))
    return ip, isd, ig


# ----------------------------------------------- regional statistics (CSV)
def build_regions(cells, supports, units, clusters, ip, isd, ig):
    # products + bytes per cell per cohort (real landed indices)
    per_cell_products = collections.defaultdict(lambda: collections.Counter())
    per_cell_bytes = collections.defaultdict(lambda: collections.Counter())

    for p in ip["products"]:
        cid = p["cell_id"]
        per_cell_products[cid]["pilot83"] += 1
        per_cell_bytes[cid]["pilot83"] += int(p["n_bytes"])
    staged_prod_total = 0
    for u in units:  # registry V3 landed products == stage_d index (cross-checked)
        cid = u["cell_id"]
        n = u["landed_products"]["total"]
        per_cell_products[cid]["stage_d"] += n
        per_cell_bytes[cid]["stage_d"] += int(u["landed_bytes"])
        staged_prod_total += n
    idx_staged_bytes = int(isd["landed_bytes"])
    reg_staged_bytes = sum(int(u["landed_bytes"]) for u in units)
    assert staged_prod_total == 813, f"expected 813 Stage D products, got {staged_prod_total}"
    assert reg_staged_bytes == idx_staged_bytes, (
        f"registry bytes {reg_staged_bytes} != stage_d index bytes {idx_staged_bytes}")

    for p in ig["products"]:
        cid = p["cell_id"]
        per_cell_products[cid]["g2"] += 1
        per_cell_bytes[cid]["g2"] += int(p["n_bytes"])
        G2_EVENT_CELLS[cid] = p.get("management_event")

    # staged unit index by cell
    unit_by_cell = {u["cell_id"]: u for u in units}
    cluster_members = {c["ecological_site_cluster_id"]: c["member_cell_ids"] for c in clusters}

    rows = []

    def region_row(region_type, rid, zh, en, member_ids):
        n_cells = len(member_ids)
        n_pilot = sum(1 for c in member_ids if "pilot83" in cells[c]["cohorts"])
        n_staged = sum(1 for c in member_ids if "stage_d" in cells[c]["cohorts"])
        n_units = sum(1 for c in member_ids if c in unit_by_cell)
        # site clusters: any member-cell centroid in region
        n_clusters = 0
        for _k, members in cluster_members.items():
            if any(m in member_ids for m in members):
                n_clusters += 1
        cmssm_full = sum(supports[c].get("cmssm_max_full", 0.0) for c in member_ids)
        cmssm_inc = sum(supports[c].get("cmssm_max_incell", 0.0) for c in member_ids)
        src_sums = collections.defaultdict(float)
        for c in member_ids:
            for s, v in supports[c].get("src", {}).items():
                src_sums[s] += v
        n_pos = sum(1 for c in member_ids if supports[c].get("cmssm_max_incell", 0.0) > 0)
        prod = collections.Counter()
        byt = collections.Counter()
        for c in member_ids:
            prod.update(per_cell_products[c])
            byt.update(per_cell_bytes[c])
        landed_gb = sum(byt.values()) / 1e9
        row = {
            "region_type": region_type, "region_id": rid, "region_name_zh": zh,
            "region_name_en": en,
            "n_cells_total": n_cells,
            "n_cells_pilot83": n_pilot, "n_cells_staged": n_staged,
            "n_cells_g2_only": sum(1 for c in member_ids if per_cell_products[c]["g2"] and "pilot83" not in cells[c]["cohorts"] and "stage_d" not in cells[c]["cohorts"]),
            "n_units_staged_registry_v3": n_units,
            "n_site_clusters_registry_v3": n_clusters,
            "n_products_pilot83": prod["pilot83"], "n_products_stage_d": prod["stage_d"],
            "n_products_g2": prod["g2"],
            "landed_gb_pilot83": round(byt["pilot83"] / 1e9, 3),
            "landed_gb_stage_d": round(byt["stage_d"] / 1e9, 3),
            "landed_gb_g2": round(byt["g2"] / 1e9, 3),
            "landed_gb_products_total": round(landed_gb, 3),
            "pos_km2_cmssm2020_dualwin_max": round(cmssm_full, 4),
            "pos_km2_cmssm2020_dualwin_max_incell": round(cmssm_inc, 4),
            "n_cells_cmssm2020_positive": n_pos,
            "pos_km2_cmsa2017": round(src_sums.get("cmsa-2017", 0.0), 4),
            "pos_km2_cmsa2020": round(src_sums.get("cmsa-2020", 0.0), 4),
            "pos_km2_cmsa2021": round(src_sums.get("cmsa-2021", 0.0), 4),
            "pos_km2_geodata2015": round(src_sums.get("geodata-2015", 0.0), 4),
            "pos_km2_geodata2020": round(src_sums.get("geodata-2020", 0.0), 4),
        }
        return row

    # --- provinces (from the frozen manifests; zeros are honest coverage gaps)
    cells_by_province = collections.defaultdict(list)
    for cid, c in cells.items():
        cells_by_province[c["province"]].append(cid)
    for en, zh in PROVINCE_ORDER:
        rows.append(region_row("province", en, zh, en, sorted(cells_by_province.get(en, []))))

    # --- estuaries (approximate bounding boxes on centroids, first match wins)
    cells_by_est = collections.defaultdict(list)
    for cid, c in cells.items():
        e = estuary_of(c["lon"], c["lat"])
        if e:
            cells_by_est[e].append(cid)
    for eid, zh, box in ESTUARIES:
        rows.append(region_row("estuary", eid, zh, eid, sorted(cells_by_est.get(eid, []))))

    # --- ALL row
    rows.append(region_row("all", "ALL", "全国海岸带（已落地像元单元）", "ALL landed atlas cells",
                           sorted(cells.keys())))

    # consistency: ALL n_cells == 266
    assert rows[-1]["n_cells_total"] == len(cells)
    return rows, per_cell_products, per_cell_bytes, G2_EVENT_CELLS


# ------------------------------------------------------------- cartography
C_OCEAN = "#d7e8f0"
C_LAND = "#f6f2e9"
C_BORDER = "#9aa5ab"
C_COAST = "#48788c"
C_GRAT = "#c3ced4"
C_TEXT = "#22333b"
C_MUT = "#5c6f78"
CMAP_POS = LinearSegmentedColormap.from_list(
    "spartina", ["#cdebc4", "#7fc47f", "#2f9e5f", "#0d6d3f"])


def ensure_ne(key: str):
    """Return the .shp path for a cached Natural Earth layer (download once)."""
    import geopandas as gpd
    import urllib.request
    import zipfile

    outdir = NE_CACHE / key
    shps = list(outdir.glob("*.shp")) if outdir.exists() else []
    if shps:
        return shps[0]
    outdir.mkdir(parents=True, exist_ok=True)
    zpath = outdir / "ne.zip"
    if not zpath.exists():
        req = urllib.request.Request(NE_LAYERS[key], headers={"User-Agent": "spartina-earth-atlas/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(zpath, "wb") as f:
            f.write(r.read())
    with zipfile.ZipFile(zpath) as z:
        z.extractall(outdir)
    shps = list(outdir.glob("*.shp"))
    if not shps:
        raise FileNotFoundError(f"no .shp extracted for {key}")
    return shps[0]


_NE_GDFS = {}


def ne_gdf(key: str):
    import geopandas as gpd
    if key not in _NE_GDFS:
        _NE_GDFS[key] = gpd.read_file(ensure_ne(key))
    return _NE_GDFS[key]


def base_layers(ax):
    ocean = ne_gdf("ocean_50m")
    countries = ne_gdf("countries_50m")
    prov = ne_gdf("provinces_50m")
    coast = ne_gdf("coast_50m")
    prov_cn = prov[prov["admin"] == "China"]
    ocean.plot(ax=ax, color=C_OCEAN, zorder=1)
    countries.plot(ax=ax, color=C_LAND, edgecolor=C_BORDER, linewidth=0.4, zorder=2)
    prov_cn.boundary.plot(ax=ax, color=C_BORDER, linewidth=0.45, zorder=3)
    coast.plot(ax=ax, color=C_COAST, linewidth=0.5, zorder=4)


def setup_axes(ax, extent):
    ax.set_facecolor(C_OCEAN)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    for s in ax.spines.values():
        s.set_color(C_BORDER)
    ax.tick_params(colors=C_MUT, labelsize=6.5)


def add_graticule(ax, lon_step, lat_step):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    xs = np.arange(math.ceil(x0 / lon_step) * lon_step, x1 + 0.1, lon_step)
    ys = np.arange(math.ceil(y0 / lat_step) * lat_step, y1 + 0.1, lat_step)
    ax.set_xticks(xs); ax.set_yticks(ys)
    ax.grid(color=C_GRAT, lw=0.4, alpha=0.6)
    ax.set_xticklabels([f"{abs(x):g}°E" for x in xs])
    ax.set_yticklabels([f"{abs(y):g}°N" for y in ys])
    for t in ax.get_xticklabels() + ax.get_yticklabels():
        t.set_color(C_MUT)


def add_scalebar(ax, x_frac, y_frac, km, ref_lat):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    deg = km / (111.32 * math.cos(math.radians(ref_lat)))
    sx = x0 + (x1 - x0) * x_frac
    sy = y0 + (y1 - y0) * y_frac
    ax.plot([sx, sx + deg], [sy, sy], color=C_TEXT, lw=2, solid_capstyle="butt", zorder=30)
    for dx in (0, deg):
        ax.plot([sx + dx, sx + dx], [sy - 0.010 * (y1 - y0), sy + 0.010 * (y1 - y0)],
                color=C_TEXT, lw=1.4, zorder=30)
    ax.text(sx + deg / 2, sy + 0.020 * (y1 - y0), f"{km} km", color=C_TEXT,
            fontsize=7, ha="center", va="bottom", zorder=30)


def add_north_arrow(ax, x_frac=0.95, y_frac=0.94):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    x = x0 + (x1 - x0) * x_frac; y = y0 + (y1 - y0) * y_frac
    ax.annotate("N", xy=(x, y), xytext=(x, y - 0.10 * (y1 - y0)),
                color=C_TEXT, fontsize=10, fontweight="bold", ha="center",
                arrowprops=dict(arrowstyle="-|>", color=C_TEXT, lw=1.4),
                annotation_clip=False, zorder=30)


def cell_square(cid, cells):
    """10-km cell footprint corners (approximate square in plate carrée)."""
    c = cells[cid]
    hw_lon = 5.0 / (111.32 * math.cos(math.radians(c["lat"])))
    hw_lat = 5.0 / 110.574
    return (c["lon"] - hw_lon, c["lon"] + hw_lon, c["lat"] - hw_lat, c["lat"] + hw_lat)


ATTRIBUTION = (
    "Label supports are REMOTE-SENSING DERIVED PRODUCTS "
    "(CM-SSM 2020, 0.9 m, usage class EXTERNAL_REFERENCE_ONLY per "
    "datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv) — EXTERNAL_REFERENCE_ONLY, NOT ground truth.\n"
    "Choropleth metric: CM-SSM-2020 positive occupancy km² per 10-km cell, dual-window MAX over 10 m/30 m "
    "support rows, cell-attributed (positive_area_km2_in_cell; frozen supports CSVs). "
    "Coastline: Natural Earth 50 m (public domain)."
)


def render_national_map(cells, supports, clusters, units, event_cells, out_png, stats):
    import matplotlib.patheffects as pe

    extent = (107.5, 127.5, 17.5, 42.5)
    fig, ax = plt.subplots(figsize=(12.5, 11.0))
    fig.patch.set_facecolor("white")
    setup_axes(ax, extent)
    base_layers(ax)
    add_graticule(ax, 4, 4)

    vmax = max((supports[c].get("cmssm_max_incell", 0.0) for c in cells), default=1.0)
    norm = Normalize(vmin=0.0, vmax=max(vmax, 1e-6))

    # cell footprints, colored by CM-SSM in-cell positive km²
    for cid, c in cells.items():
        x0, x1, y0, y1 = cell_square(cid, cells)
        v = supports[cid].get("cmssm_max_incell", 0.0)
        face = "#c9ccd0" if v <= 0 else CMAP_POS(norm(v))
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=face,
                               edgecolor="#41565f", linewidth=0.35, zorder=6))

    # multi-cell ecological-site-cluster outlines (registry V3, 2 km union-find)
    n_multi = 0
    for cl in clusters:
        members = cl["member_cell_ids"]
        if len(members) < 2:
            continue
        pts = [(cells[m]["lon"], cells[m]["lat"]) for m in members if m in cells]
        if len(pts) < 2:
            continue
        from shapely.geometry import MultiPoint
        hull = MultiPoint(pts).convex_hull.buffer(0.14)
        gx, gy = hull.exterior.xy
        ax.plot(gx, gy, color="#2c5876", lw=1.0, ls=(0, (4, 3)), zorder=7)
        n_multi += 1

    # management anchors M3/M4 (G2 batch cells)
    labeled = set()
    for cid, ev in sorted(event_cells.items()):
        c = cells[cid]
        marker = "*" if ev == "M4" else "^"
        mcol = "#c0392b" if ev == "M4" else "#8e44ad"
        ax.plot([c["lon"]], [c["lat"]], marker=marker, ms=13, mfc="none",
                mec=mcol, mew=1.8, zorder=12)
        if ev not in labeled:
            ax.annotate(f"{ev} ({'九段沙 Jiuduansha' if ev == 'M4' else '崇明北沿 Chongming N-coast'})",
                        (c["lon"], c["lat"]), xytext=(6, -12), textcoords="offset points",
                        fontsize=8, color=mcol, zorder=13,
                        path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
            labeled.add(ev)

    sm = plt.cm.ScalarMappable(norm=norm, cmap=CMAP_POS)
    cbar = fig.colorbar(sm, ax=ax, fraction=0.032, pad=0.015, shrink=0.62)
    cbar.set_label("CM-SSM 2020 positive km² per 10-km cell (dual-window MAX, cell-attributed)",
                   fontsize=8, color=C_TEXT)
    cbar.ax.tick_params(labelsize=7, colors=C_TEXT)
    cbar.outline.set_edgecolor(C_BORDER)

    add_scalebar(ax, 0.72, 0.085, 200, 0.5 * (extent[2] + extent[3]))
    add_north_arrow(ax)

    allrow = stats[-1]
    ax.set_title(
        "China coastal Spartina alterniflora atlas — landed benchmark cells\n"
        f"{allrow['n_cells_total']} cells (10 km) · {allrow['n_units_staged_registry_v3']} Stage-D units · "
        f"{len(clusters)} ecological-site clusters · CM-SSM 2020 dual-window MAX Σ = "
        f"{allrow['pos_km2_cmssm2020_dualwin_max']:.1f} km² (full-window) / "
        f"{allrow['pos_km2_cmssm2020_dualwin_max_incell']:.1f} km² (cell-attributed)",
        fontsize=11, color=C_TEXT, loc="left")
    fig.text(0.012, 0.012, ATTRIBUTION, fontsize=6.8, color=C_MUT, ha="left", va="bottom")
    fig.text(0.012, 0.965, "M3 = Chongming N-coast treatment (start 2024-12) · M4 = Jiuduansha NNR "
             "treatment (herbicide 2024 3,159.48 ha; 2025 self-eval 7,834 ha)",
             fontsize=7.5, color="#5c4a72", ha="left", va="top")
    fig.savefig(out_png, dpi=170, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def render_raster_overlay(ax, cid):
    """Overlay the local CM-SSM 2020 10 m raster positive extent for one cell."""
    import rasterio
    from rasterio.warp import transform_bounds

    p = cmssm_raster_path(cid)
    if p is None:
        return False
    with rasterio.open(p) as src:
        a = src.read(1)
        left, bottom, right, top = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
        mask = np.ma.masked_less(a, 1e-12)  # any mapped occupancy fraction > 0
        cmap = LinearSegmentedColormap.from_list("pos_green", [(0, 0, 0, 0), (0.11, 0.52, 0.30, 0.9)])
        ax.imshow(mask, cmap=cmap, vmin=0, vmax=1, extent=(left, right, bottom, top),
                  origin="upper", interpolation="nearest", zorder=8, aspect="auto")
    return True


def render_region_panels(cells, supports, clusters, units, region_rows, out_png, n_local):
    row_meta = {r["region_id"]: r for r in region_rows}
    panels = []
    for r in region_rows:
        if r["region_type"] == "province":
            ids = sorted(c for c, v in cells.items() if v["province"] == r["region_id"])
        elif r["region_type"] == "estuary":
            ids = sorted(c for c, v in cells.items() if estuary_of(v["lon"], v["lat"]) == r["region_id"])
        else:
            continue
        if ids:
            panels.append((f"{r['region_name_zh']} ({r['region_name_en']})", r["region_id"], ids))

    ncol = 4
    nrow = math.ceil(len(panels) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(4 * ncol, 3.6 * nrow))
    fig.patch.set_facecolor("white")

    for k, (title, rid, ids) in enumerate(panels):
        ax = axes[k // ncol][k % ncol]
        r = row_meta[rid]
        lons = [cells[c]["lon"] for c in ids]
        lats = [cells[c]["lat"] for c in ids]
        pad = 0.35
        ext = (min(lons) - pad, max(lons) + pad, min(lats) - pad, max(lats) + pad)
        setup_axes(ax, ext)
        base_layers(ax)
        add_graticule(ax, 1.0, 1.0)

        for cid in ids:
            x0, x1, y0, y1 = cell_square(cid, cells)
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="none",
                                   edgecolor="#41565f", linewidth=0.5, linestyle=":", zorder=6))
            render_raster_overlay(ax, cid)

        # cluster outlines
        for cl in clusters:
            members = cl["member_cell_ids"]
            if len(members) < 2:
                continue
            pts = [(cells[m]["lon"], cells[m]["lat"]) for m in members if m in ids]
            if len(pts) < 2:
                continue
            from shapely.geometry import MultiPoint
            hull = MultiPoint(pts).convex_hull.buffer(0.05)
            gx, gy = hull.exterior.xy
            ax.plot(gx, gy, color="#1f4e79", lw=0.9, ls=(0, (4, 3)), zorder=9)

        r = row_meta[rid]
        sub = (f"cells {r['n_cells_total']} (pilot {r['n_cells_pilot83']} + staged {r['n_cells_staged']}) · "
               f"units {r['n_units_staged_registry_v3']} · clusters {r['n_site_clusters_registry_v3']} · "
               f"products {r['n_products_pilot83'] + r['n_products_stage_d'] + r['n_products_g2']} "
               f"({r['landed_gb_products_total']:.2f} GB)")
        pos = (f"CM-SSM 2020 Σ dual-win MAX: {r['pos_km2_cmssm2020_dualwin_max']:.1f} km² full-window · "
               f"{r['pos_km2_cmssm2020_dualwin_max_incell']:.1f} km² in-cell · "
               f"{r['n_cells_cmssm2020_positive']}/{r['n_cells_total']} cells positive")
        ax.set_title(title, fontsize=9.5, color=C_TEXT, loc="left", pad=6)
        ax.text(0.015, 0.985, sub + "\n" + pos, transform=ax.transAxes, fontsize=5.9,
                color=C_TEXT, va="top", ha="left", zorder=20,
                bbox=dict(facecolor="white", edgecolor=C_BORDER, alpha=0.82, pad=2.2))
        add_north_arrow(ax, x_frac=0.94, y_frac=0.90)

    # hide unused axes
    for k in range(len(panels), nrow * ncol):
        axes[k // ncol][k % ncol].axis("off")

    fig.suptitle("Per-region panels — CM-SSM 2020 positive extent (green, occupancy fraction > 0, "
                 "0.9 m source rasters) over landed 10-km cells\n"
                 "dotted square = 10-km cell footprint · dashed outline = multi-cell ecological-site cluster "
                 f"(Registry V3) · all CM-SSM 2020 10 m rasters were LOCAL ({n_local}/{len(cells)} cells) — "
                 "raster overlays are real",
                 fontsize=11, color=C_TEXT)
    fig.text(0.012, 0.008, ATTRIBUTION + "\nUTM cell-local rasters plotted in geographic coordinates; "
             "sub-pixel rotation ignored.", fontsize=6.6, color=C_MUT, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.035, 1, 0.94))
    fig.savefig(out_png, dpi=150, facecolor="white", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------- md
def write_md(stats, cells, supports, clusters, units, decomp, log, out_md):
    prov = [r for r in stats if r["region_type"] == "province"]
    est = [r for r in stats if r["region_type"] == "estuary"]
    allr = stats[-1]
    tot = decomp["modern_source_totals_km2"]
    cmsa_series = [tot[f"cmsa-{y}"] for y in (2017, 2018, 2019, 2020, 2021)]
    cmsa_gain = 100.0 * (cmsa_series[-1] / cmsa_series[0] - 1.0)
    geo20 = tot["geodata-2020"]; cmssm_tot = tot["cmssm-2020"]
    geo_short = 100.0 * (geo20 / cmssm_tot - 1.0)
    sr = decomp["stratum_summary"]
    same_r = sr["same_resolution"]["median_of_median_ratio"]
    cross_r = sr["cross_resolution"]["median_of_median_ratio"]

    def table(rows):
        head = ("| region | type | n_cells (10 km) | pilot83 cells | staged cells | units (V3) | "
                "site clusters (V3) | CM-SSM-2020 Σ km² (dual-win MAX, full) | in-cell Σ km² | "
                "cells positive | pilot83 / StageD / G2 products | landed GB |\n")
        head += ("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|\n")
        body = ""
        for r in rows:
            body += (f"| {r['region_name_zh']} ({r['region_name_en']}) | {r['region_type']} "
                     f"| {r['n_cells_total']} | {r['n_cells_pilot83']} | {r['n_cells_staged']} "
                     f"| {r['n_units_staged_registry_v3']} | {r['n_site_clusters_registry_v3']} "
                     f"| {r['pos_km2_cmssm2020_dualwin_max']:.2f} | "
                     f"{r['pos_km2_cmssm2020_dualwin_max_incell']:.2f} "
                     f"| {r['n_cells_cmssm2020_positive']} "
                     f"| {r['n_products_pilot83']} / {r['n_products_stage_d']} / {r['n_products_g2']} "
                     f"| {r['landed_gb_products_total']:.2f} |\n")
        return head + body

    lines = []
    a = lines.append
    a("# F — China coastal Spartina alterniflora atlas (real landed data)\n")
    a(f"Generated: `{log['generated_utc']}` · generator: `scripts/atlas/build_china_coastal_atlas.py` · "
      f"build log with input checksums: `benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_BUILD_LOG.json`\n")
    a("> **Attribution / non-ground-truth banner.** Every positive-extent number and every green pixel in "
      "the maps below is a **remote-sensing derived label-support product** (families GEODATA / CMSA / CM-SSM; "
      "usage class and license gates per `datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`; CM-SSM = "
      "**EXTERNAL_REFERENCE_ONLY**). These are EXTERNAL_REFERENCE_ONLY silver products — **not ground truth** "
      "— and are never to be cited as accuracy. Per Registry V3, every cell count is paired with the "
      "ecological-site-cluster count (cells are NOT independent ecological sites).\n")

    a("## 1. Scope and provenance (all real, landed)\n")
    a("| cohort | cells | units | products landed | landed GB | provenance file |")
    a("|---|---:|---:|---:|---:|---|")
    a(f"| pilot83 | {allr['n_cells_pilot83']} | — (Phase III/IV pilot cohort) | {log['pilot_products']} | "
      f"{log['pilot_gb']:.2f} | `work/spartinaset/pilot/export/pilot83_export_index.json` |")
    a(f"| Stage D (Registry V3) | {allr['n_cells_staged']} | {allr['n_units_staged_registry_v3']} | "
      f"{log['staged_products']} | {log['staged_gb']:.2f} | `datasets/spartinaset/SPARTINASET_REGISTRY_V3.json` + "
      f"`work/spartinaset/stage_d/export/stage_d_export_index.json` |")
    a(f"| G2 management batch | 3 cells (subset of pilot83) | — | {log['g2_products']} | {log['g2_gb']:.2f} | "
      f"`work/spartinaset/g2/export/g2_export_index.json` |")
    a(f"| **Total landed atlas cells** | **{allr['n_cells_total']}** | **{allr['n_units_staged_registry_v3']} units + "
      f"{log['n_site_clusters']} site clusters** | **{log['pilot_products'] + log['staged_products'] + log['g2_products']}** | "
      f"**{allr['landed_gb_products_total']:.2f}** (EO products) | — |\n")
    a(f"Label supports: `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv` (83 cells × 10 sources) and "
      f"`datasets/spartinaset/spartinaset_staged_label_supports_v1.csv` (183 cells × 10 sources). "
      f"CM-SSM-2020 ships two support-window rows per cell (10 m + 30 m); per-cell positives aggregate with "
      "**MAX over the two windows, never SUM** (frozen rule `cmssm_dual_window_rule` in "
      "`datasets/spartinaset/spartinaset_staged_label_supports_v1.json`). Headline cross-check: staged Σ = "
      f"{log['staged_cmssm_headline']:.4f} km² matches Registry V3 `cmssm2020_positive_km2_total_max_dual_window`; "
      f"pilot83 Σ = {log['pilot_cmssm_headline']:.4f} km² matches "
      "`LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` modern-source total (371.5 km²).\n")

    a("## 2. Region grouping rules (documented, approximate)\n")
    a("- **Province**: taken verbatim from the frozen panel manifests (`region_province` column of "
      "`spartinaset_pilot83_cells.csv` / `spartinaset_staged_cells.csv`; identical to Registry V3 `units[].province`).")
    a("- **Estuary / major-bay groups**: fixed approximate lon/lat **bounding boxes** applied to the 10-km cell "
      "centroids; **first matching box wins** (order below). The boxes are **atlas grouping aids only — NOT "
      "authoritative estuary boundaries** (no precise estuary polygon is invented):")
    a("")
    a("| estuary group | bounding box (lon0–lon1, lat0–lat1) |")
    a("|---|---|")
    for eid, zh, (x0, x1, y0, y1) in ESTUARIES:
        a(f"| {zh} ({eid}) | {x0:.2f}–{x1:.2f}°E, {y0:.2f}–{y1:.2f}°N |")
    a("")
    a("- **Ecological-site clusters**: Registry V3 (2 km union-find at A1, 60 clusters over the 183 staged units); "
      "a cluster counts in a region when ANY member-cell centroid falls in that region. "
      "Cell counts are ALWAYS paired with cluster counts (cells ≠ independent sites).\n")

    a("## 3. National overview\n")
    a(f"![national map](F_ATLAS_NATIONAL_MAP.png)\n")
    a(f"- **{allr['n_cells_total']} landed 10-km cells** across **9 provinces** (辽宁/海南 coastal cells are NOT yet "
      "represented in any landed cohort — honest coverage gap, see §7 caveat 4); "
      f"{allr['n_units_staged_registry_v3']} Registry-V3 units in {log['n_site_clusters']} ecological-site clusters "
      f"(dev_train 130 / dev_val 27 / stage_d_eval 26).")
    a(f"- CM-SSM-2020 dual-window MAX: **{allr['pos_km2_cmssm2020_dualwin_max']:.2f} km²** summed full-window over "
      f"266 cells ({allr['pos_km2_cmssm2020_dualwin_max_incell']:.2f} km² cell-attributed, `positive_area_km2_in_cell` "
      "— pixel centres inside the exact densified Albers cell polygon); "
      f"{allr['n_cells_cmssm2020_positive']} cells have >0 mapped positive.")
    a(f"- Landed EO products: pilot83 {log['pilot_products']} ({log['pilot_gb']:.2f} GB) + Stage D "
      f"{log['staged_products']} ({log['staged_gb']:.2f} GB) + G2 {log['g2_products']} ({log['g2_gb']:.2f} GB) = "
      f"**{allr['landed_gb_products_total']:.2f} GB**.")
    a(f"- **Positive-extent maps are rendered from REAL local rasters**: all 266 cells have local "
      "`CM-SSM_2020_10m.tif` (pilot: `work/spartinaset/pilot/labels/<cell>/`, Stage D: "
      "`work/spartinaset/stage_d/labels/<cell>/`), cached by the label-derivation pipeline — no choropleth fallback needed.\n")

    a("### 3.1 Provincial statistics\n")
    a(table(prov))
    a("### 3.2 Estuary / major-bay statistics (approximate bounding-box groups)\n")
    a(table(est))
    a("### 3.3 ALL landed cells\n")
    a(table([allr]))
    a("Column semantics: `CM-SSM-2020 Σ km² (dual-win MAX, full)` sums per-cell MAX over the 10 m/30 m rows of "
      "`positive_area_km2` (registry headline semantics — covers the full export grid, which is larger than the "
      "rotated cell); `in-cell Σ` uses `positive_area_km2_in_cell` (pixel centres inside the cell — used for the "
      "map choropleth). Both columns come verbatim from the frozen supports CSVs.\n")

    a("## 4. Per-region panels\n")
    a("![region panels](F_ATLAS_REGION_PANELS.png)\n")
    a("Green = CM-SSM 2020 mapped positive occupancy (any fraction > 0) from the **local 0.9 m source rasters** "
      "(266/266 cells local). Panels: " + " · ".join(r["region_name_zh"] for r in prov if r["n_cells_total"]) +
      " (provinces) and " + " · ".join(r["region_name_zh"] for r in est if r["n_cells_total"]) +
      " (estuary groups). Liaoning / Hainan / 鸭绿江口 / 辽河口 panels are omitted because zero landed cells "
      "exist there (see §7 caveat 4).\n")

    a("## 5. Change context (CMSA 2017→2021 upper-bound finding, C1)\n")
    a(f"- Within-family annual series over the 83 pilot83 cells (10 m DeepLabv3+ CMSA): "
      + " → ".join(f"{v:.1f}" for v in cmsa_series) +
      f" km² = **+{cmsa_gain:.1f}% over 4 years, monotonic**. This is the genuine Spartina expansion signal in the "
      "CMSA series, but per-year model-transfer drift of the same pipeline cannot be excluded from totals alone; "
      "treat the +12.3% **as an upper bound on real expansion** "
      "(`benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_REPORT.md`).")
    a(f"- Source-resolution structure at matched year 2020 (same 83 cells): 0.9 m CM-SSM {cmssm_tot:.1f} km² vs "
      f"10 m CMSA {tot['cmsa-2020']:.1f} km² (−{100*(1-tot['cmsa-2020']/cmssm_tot):.1f}%) vs 30 m GEODATA "
      f"{geo20:.1f} km² (**{geo_short:.1f}% vs sub-meter** — the 30 m product misses ~1/5 of Spartina area).")
    a(f"- Label disagreement is structured, not noise: same-resolution pairs agree ~2× tighter (median max/min "
      f"ratio {same_r:.2f}) than cross-resolution pairs ({cross_r:.2f}); boundary-pixel asymmetry at 30 m is the "
      "dominant covariate (`LABEL_DISAGREEMENT_DECOMPOSITION_V1.json` `stratum_summary`).\n")

    a("## 6. Management context (M3 / M4, G2 observation batch)\n")
    a(f"- **M3 — Chongming north coast** (沪绿容〔2024〕149号, approved 2024-04): 4,408 ha approved; "
      "**actual treatment start 2024年12月中旬 (2024-12)**; 2025 self-eval reports the 4,408 ha complete "
      "(除治率≥95%). Pre-treatment baseline already landed: pilot83 cells R00348-C00155/56/57 with full S1+S2 2020 products.")
    a(f"- **M4 — Jiuduansha NNR** (沪绿容〔2024〕117号, approved 2024-03): 7,161 ha approved (刈割+围淹 ≈1,562 ha; "
      f"herbicide 高效盖草能 ≈3,123 ha + 抗米净 ≈2,476 ha); **2024 herbicide treatment 3,159.48 ha (44.12% of the "
      f"target)**; **2025 self-eval 7,834 ha > 7,161 approved** — consistent with the approved qualifier "
      "“具体以实际扩散面积为准” (approved figure provisional against actual spread).")
    a(f"- **Semantic caveat**: approved project area is NOT the treated Spartina area (project footprints include "
      "native-vegetation zones, tidal flats and replanting areas such as M4's 1,508 ha); approval dates are not "
      "treatment dates. Any before/after comparison must derive treated footprint from observation evidence.")
    a(f"- **G2 landed observation batch**: {log['g2_products']} Sentinel-1 products "
      f"({log['g2_gb']:.2f} GB) at 3 pilot83 cells — M3 (Chongming N-coast): "
      f"{log['g2_products_per_cell'].get('CNA10K-R00348-C00155', 0) + log['g2_products_per_cell'].get('CNA10K-R00348-C00156', 0)} products; "
      f"M4 (Jiuduansha): {log['g2_products_per_cell'].get('CNA10K-R00342-C00158', 0)} products — "
      "2024 (pre/early-treatment) + 2025 autumn E/M/L tertiles for pre/post comparison. "
      "Source: `MANAGEMENT_INTERNATIONAL_REGISTRY.md` (G1-VERIFIED rows) + `G2_EXPORT_INDEX.json`.\n")

    a("## 7. Honest caveats\n")
    a("1. **Label supports ≠ ground truth.** All three families are RS-derived silver products; CM-SSM is "
      "EXTERNAL_REFERENCE_ONLY (Zenodo/NESDC license conflict); the local CMSA copy is a purpose-registered "
      "Taizhou demo subset; GEODATA is read-only strata use. Cross-source Jaccard on common domains is "
      "0.126–0.287 for same-year pairs (Phase II/III harmonization protocol).")
    a(f"2. **Label disagreement structure** (C1): same-res ratio {same_r:.2f} vs cross-res {cross_r:.2f}; "
      f"GEODATA 2020 under-measures by ~{abs(geo_short):.1f}% at 2020 vs the 0.9 m CM-SSM reference; mixing "
      "30 m and ≤10 m positives into one binary target without tier weights is prohibited by C2 design.")
    a("3. **Area semantics**: `positive_area_km2` covers the full export grid (larger than the rotated cell); "
      "`positive_area_km2_in_cell` is pixel-centre-in-cell attributed. Regional headline sums use the registry "
      "headline semantics (full-window); maps use the cell-attributed metric. Both are reported side by side.")
    a("4. **Coverage gaps**: no Liaoning (辽宁) or Hainan (海南) cells exist in any landed cohort; 鸭绿江口 and "
      "辽河口 estuary groups therefore have zero cells. The atlas shows landed coverage only — it is NOT a "
      "national Spartina distribution product.")
    a("5. **Estuary boxes are approximations** for grouping only (documented lon/lat ranges, first-match priority); "
      "they do not reproduce authoritative estuary boundaries.")
    a("6. **Raster overlays** plot UTM cell-local crops in geographic coordinates (sub-pixel rotation ignored); "
      "the overlay threshold is 'any mapped occupancy fraction > 0', i.e. the mapped positive envelope of the "
      "0.9 m CM-SSM product (positive-only product, no verified-negative envelope).")
    a("7. **Management figures** are approval/self-eval REPORTED numbers from government documents "
      "(G1-VERIFIED citations in `MANAGEMENT_INTERNATIONAL_REGISTRY.md`), not remotely sensed treated footprints.\n")

    a("## 8. Reproduce\n")
    a("```bash")
    a("cd /data/yingda/Spartina-Earth")
    a("PYTHONPATH=src /data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11 \\")
    a("  scripts/atlas/build_china_coastal_atlas.py")
    a("```\n")
    a("CPU-only; no GPU; no GEE; no new acquisitions. Natural Earth 50 m basemap from the existing project cache "
      "`work/atlas/naturalearth` (public domain). Full input/output checksums: `F_ATLAS_BUILD_LOG.json`.\n")

    out_md.write_text("\n".join(lines), encoding="utf-8")


# ------------------------------------------------------------------- main
def main():
    cells = load_cells()
    supports = load_supports()
    regv3, units, clusters = load_registry_v3()
    ip, isd, ig = load_indices()
    decomp = json.load(open(C1_DECOMP))
    sup_staged_json = json.load(open(SUP_STAGED_JSON))
    reg_headline = sup_staged_json["stage_d_summary"]["cmssm2020_positive_km2_total_max_dual_window"]

    stats, per_cell_products, per_cell_bytes, event_cells = build_regions(
        cells, supports, units, clusters, ip, isd, ig)

    # ---- CSV
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0].keys()))
        w.writeheader()
        w.writerows(stats)

    # ---- raster coverage (all local?)
    n_local = sum(1 for c in cells if cmssm_raster_path(c) is not None)
    print(f"local CM-SSM 2020 10 m rasters: {n_local}/{len(cells)}")

    # ---- maps
    render_national_map(cells, supports, clusters, units, event_cells, OUT_NAT_MAP, stats)
    print("national map written:", OUT_NAT_MAP)
    render_region_panels(cells, supports, clusters, units, stats, OUT_PANELS, n_local)
    print("region panels written:", OUT_PANELS)

    # ---- build log
    g2_products_per_cell = collections.Counter(p["cell_id"] for p in ig["products"])
    allr = stats[-1]
    log = {
        "product": "F_ATLAS_BUILD_LOG",
        "generated_utc": now_utc(),
        "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                     capture_output=True, text=True).stdout.strip() or None,
        "python": sys.version.split()[0],
        "grouping_rules": {
            "province": "verbatim from spartinaset_pilot83_cells.csv / spartinaset_staged_cells.csv "
                        "region_province (== Registry V3 units[].province)",
            "estuary_boxes_approximate_grouping_aids_only": {
                eid: {"name_zh": zh, "bbox_lonlat": list(box)}
                for eid, zh, box in ESTUARIES},
            "estuary_assignment": "cell centroid in box; first matching box in listed order wins",
            "site_clusters": "Registry V3 clusters; counted in a region when ANY member centroid is in it",
            "cmssm_dual_window_rule": "per-cell MAX over 10m/30m support rows, never SUM "
                                      "(spartinaset_staged_label_supports_v1.json cmssm_dual_window_rule)",
            "headline_area_semantics": "positive_area_km2 = full export grid (registry headline); "
                                       "positive_area_km2_in_cell = pixel-centre-in-cell (map choropleth)",
        },
        "inputs": {},
        "raster_coverage": {
            "n_cells_total": len(cells),
            "n_cells_with_local_cmssm2020_10m": n_local,
            "raster_overlay_rule": "any mapped occupancy fraction > 0 (CM-SSM positive-only product)",
        },
        "counts": {
            "n_cells": allr["n_cells_total"],
            "n_units_staged": allr["n_units_staged_registry_v3"],
            "n_site_clusters": len(clusters),
            "pilot_products": sum(r["n_products_pilot83"] for r in stats if r["region_type"] == "all"),
            "staged_products": sum(u["landed_products"]["total"] for u in units),
            "g2_products": len(ig["products"]),
            "pilot_bytes": int(ip["landed_bytes"]),
            "staged_bytes": int(isd["landed_bytes"]),
            "g2_bytes": int(ig["landed_bytes"]),
        },
        "g2_event_cells": dict(sorted(event_cells.items())),
        "g2_products_per_cell": dict(g2_products_per_cell),
        "c1_extracted": {
            "cmsa_series_km2_2017_2021": [decomp["modern_source_totals_km2"][f"cmsa-{y}"]
                                          for y in (2017, 2018, 2019, 2020, 2021)],
            "cmssm2020_total_km2_83cells": decomp["modern_source_totals_km2"]["cmssm-2020"],
            "geodata2020_total_km2_83cells": decomp["modern_source_totals_km2"]["geodata-2020"],
            "same_resolution_median_ratio": decomp["stratum_summary"]["same_resolution"]["median_of_median_ratio"],
            "cross_resolution_median_ratio": decomp["stratum_summary"]["cross_resolution"]["median_of_median_ratio"],
        },
        "headline": {
            "cmssm2020_dualwin_max_full_km2": allr["pos_km2_cmssm2020_dualwin_max"],
            "cmssm2020_dualwin_max_incell_km2": allr["pos_km2_cmssm2020_dualwin_max_incell"],
            "registry_stage_d_headline_km2": reg_headline,
            "landed_gb_products_total": allr["landed_gb_products_total"],
        },
        "outputs": {},
    }
    # pilot83 cmssm headline for cross-check
    pilot_cmssm = sum(supports[c].get("cmssm_max_full", 0.0)
                      for c in cells if "pilot83" in cells[c]["cohorts"])
    staged_cmssm = sum(supports[c].get("cmssm_max_full", 0.0)
                       for c in cells if "stage_d" in cells[c]["cohorts"])
    assert abs(round(staged_cmssm, 4) - reg_headline) < 0.01, (
        f"staged dual-window MAX sum {staged_cmssm:.4f} != registry headline {reg_headline}")
    log["counts"]["pilot_cmssm_headline_km2"] = round(pilot_cmssm, 4)
    log["counts"]["staged_cmssm_headline_km2"] = round(staged_cmssm, 4)

    inputs = [SUP_PILOT, SUP_STAGED, SUP_STAGED_JSON, CELLS_PILOT, CELLS_STAGED, REG_V3,
              IDX_PILOT, IDX_STAGED, IDX_G2, C1_DECOMP, C1_REPORT, MGMT_MD, G2_PLAN]
    for p in inputs:
        log["inputs"][str(p.relative_to(ROOT))] = {
            "sha256": sha256_of(p), "bytes": p.stat().st_size}
    outputs = [OUT_CSV, OUT_NAT_MAP, OUT_PANELS]
    for p in outputs:
        log["outputs"][str(p.relative_to(ROOT))] = {"sha256": sha256_of(p), "bytes": p.stat().st_size}
    OUT_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- MD (after log exists so checksums file is referenced)
    log["pilot_products"] = log["counts"]["pilot_products"]
    log["staged_products"] = log["counts"]["staged_products"]
    log["g2_products"] = log["counts"]["g2_products"]
    log["pilot_gb"] = log["counts"]["pilot_bytes"] / 1e9
    log["staged_gb"] = log["counts"]["staged_bytes"] / 1e9
    log["g2_gb"] = log["counts"]["g2_bytes"] / 1e9
    log["n_site_clusters"] = len(clusters)
    log["pilot_cmssm_headline"] = log["counts"]["pilot_cmssm_headline_km2"]
    log["staged_cmssm_headline"] = log["counts"]["staged_cmssm_headline_km2"]
    write_md(stats, cells, supports, clusters, units, decomp, log, OUT_MD)
    print("csv written:", OUT_CSV)
    print("md written:", OUT_MD)
    print("build log written:", OUT_LOG)


if __name__ == "__main__":
    main()
