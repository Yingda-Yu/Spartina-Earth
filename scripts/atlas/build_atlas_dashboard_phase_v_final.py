#!/usr/bin/env python3
"""Build ATLAS_DASHBOARD_PHASE_V_FINAL.html — the P7 real-inference upgrade of
the Phase V Atlas dashboard (docs/atlas/ATLAS_DASHBOARD_PHASE_V.html).

EXTENDS the existing generator (scripts/atlas/build_atlas_dashboard_phase_v.py):
reuses its Natural Earth cache, cartographic helpers (setup_axes, graticule,
scale bar, north arrow), dark cartographic palette and page CSS, and embeds the
P7 inference products produced by
scripts/benchmarks/spartinashift/run_phase5_p7_atlas.py:

  - per-region 8-panel inference figures (6 provinces)
  - management-case figures (Chongming M3/M4 + Jiuduansha M4)
  - international exploratory panels (10 cells)
  - REGIONAL_PREDICTION_MANIFEST.json + ATLAS_UNCERTAINTY_REPORT.md

Reads only real, landed project data; every number traces to the manifest.
Self-contained HTML (figures embedded as downscaled JPEG data URIs). CPU-only.
"""
from __future__ import annotations

import base64
import csv
import io
import json
import math
import os
import re
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
warnings.filterwarnings("ignore")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/atlas"))

import build_atlas_dashboard_phase_v as base  # noqa: E402  (helpers + palette)

OUT_HTML = ROOT / "docs/atlas/ATLAS_DASHBOARD_PHASE_V_FINAL.html"
ATLAS = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v"
MANIFEST = ATLAS / "REGIONAL_PREDICTION_MANIFEST.json"
REPORT = ATLAS / "ATLAS_UNCERTAINTY_REPORT.md"
F_STATS = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2/F_ATLAS_REGIONAL_STATISTICS.csv"
OLD_CSS = ROOT / "docs/atlas/ATLAS_DASHBOARD_PHASE_V.html"

MARK_COLORS = {"region": "#9fd86b", "g2": "#e8c469", "intl": "#6fb9e8"}


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT)).decode().strip()
    except Exception:
        return "unknown"


def embed_fig(png_path: Path, width: int = 1700, quality: int = 82) -> str:
    """Downscaled JPEG data URI (keeps the HTML self-contained but small)."""
    img = Image.open(png_path).convert("RGB")
    if img.width > width:
        img = img.resize((width, int(img.height * width / img.width)),
                         Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def cell_centroids() -> dict[str, tuple[float, float]]:
    """cell_id -> (lon, lat) from the landed cells CSVs."""
    out = {}
    for csv_path in (ROOT / "datasets/spartinaset/spartinaset_pilot83_cells.csv",
                     ROOT / "datasets/spartinaset/spartinaset_staged_cells.csv"):
        if not csv_path.exists():
            continue
        with open(csv_path) as f:
            for r in csv.DictReader(f):
                cid = r.get("cell_id") or ""
                lon = r.get("center_lon") or r.get("centroid_lon")
                lat = r.get("center_lat") or r.get("centroid_lat")
                if cid and lon and lat:
                    try:
                        out[cid] = (float(lon), float(lat))
                    except ValueError:
                        pass
    return out


def f_atlas_context() -> dict[str, dict]:
    """province -> F data-collection atlas row (cmsa2020 km2 etc.)."""
    out = {}
    with open(F_STATS) as f:
        for r in csv.DictReader(f):
            if r["region_type"] == "province":
                out[r["region_id"]] = r
    return out


def render_national_overview(man: dict) -> str:
    """China map in the existing dashboard's dark cartographic style, marking
    the six inference regions + management cells + international cells."""
    ocean = base.ne_gdf("ocean_50m")
    countries = base.ne_gdf("countries_50m")
    prov = base.ne_gdf("provinces_50m")
    coast = base.ne_gdf("coast_50m")
    prov_cn = prov[prov["admin"] == "China"]

    lons = [r["extent_wgs84"][0] for r in man["regions"]] + \
        [r["extent_wgs84"][1] for r in man["regions"]]
    lats = [r["extent_wgs84"][2] for r in man["regions"]] + \
        [r["extent_wgs84"][3] for r in man["regions"]]
    extent = (min(lons) - 3.0, max(lons) + 3.0,
              min(lats) - 3.0, max(lats) + 3.0)
    ref_lat = 0.5 * (extent[2] + extent[3])

    centroids = cell_centroids()

    fig, ax = plt.subplots(figsize=(10.4, 8.6))
    fig.patch.set_facecolor("#0e1a20")
    base.setup_axes(ax, extent)
    ocean.plot(ax=ax, color=base.C_OCEAN, zorder=1)
    countries.plot(ax=ax, color=base.C_LAND, edgecolor=base.C_BORDER,
                   linewidth=0.5, zorder=2)
    prov_cn.boundary.plot(ax=ax, color=base.C_BORDER, linewidth=0.55, zorder=3)
    coast.plot(ax=ax, color=base.C_COAST, linewidth=0.5, zorder=4)
    base.add_graticule(ax, 5, 5)
    base.add_scalebar(ax, 0.12, 0.10, 200, ref_lat)
    base.add_north_arrow(ax)

    for r in man["regions"]:
        e = r["extent_wgs84"]
        ax.add_patch(Rectangle((e[0], e[2]), e[1] - e[0], e[3] - e[2],
                               fill=False, ec=MARK_COLORS["region"], lw=1.6,
                               zorder=10))
        cx, cy = 0.5 * (e[0] + e[1]), 0.5 * (e[2] + e[3])
        ax.annotate(f"{r['province']}", xy=(cx, cy), xytext=(6, 6),
                    textcoords="offset points", color=MARK_COLORS["region"],
                    fontsize=8, weight="bold", zorder=12)
    for c in man["management_cases"]:
        xy = centroids.get(c["cell_id"])
        if xy:
            ax.plot([xy[0]], [xy[1]], marker="*", ms=12,
                    color=MARK_COLORS["g2"], zorder=12)
            ax.annotate(c["cell_id"].removeprefix("CNA10K-") +
                        f" ({c['event']})", xy=xy, xytext=(7, -3),
                        textcoords="offset points", fontsize=7,
                        color=MARK_COLORS["g2"], zorder=12)
    ax.annotate(f"international: {len(man['international'])} cells "
                f"(zero-shot, outside this extent)",
                xy=(0.5 * (extent[0] + extent[1]), extent[2] + 0.8),
                fontsize=7, color=MARK_COLORS["intl"], ha="center", zorder=12)
    ax.legend(handles=[
        Line2D([], [], color=MARK_COLORS["region"], lw=2,
               label="P7 inference region (8-panel figure)"),
        Line2D([], [], color=MARK_COLORS["g2"], lw=2,
               label="management cases (G2 2024/2025)"),
        Line2D([], [], color=MARK_COLORS["intl"], lw=2,
               label="international exploratory")],
        loc="lower left", fontsize=7, framealpha=0.85, facecolor="#132630",
        edgecolor=base.C_BORDER)
    ax.set_title("Spartina Atlas Phase V — REAL U-Net inference regions "
                 "(checkpoint B_unet_k200_clu_s42_20261207, thr 0.30)",
                 color=base.C_TEXT, fontsize=10, pad=10)
    return base.fig_to_b64(fig)


def build_html(man: dict, regions: list, cases: list, intl: list,
               fstats: dict) -> str:
    ck = man["checkpoint"]
    gen_ts = now_utc()
    css = re.search(r"<style>(.*?)</style>", OLD_CSS.read_text(), re.S).group(1)

    # ---- headline numbers
    tot_pred = sum(r["predicted_km2"] for r in man["regions"])
    tot_ref = sum(r["reference_cmsa_km2_evaluable"] for r in man["regions"])

    overview_b64 = render_national_overview(man)

    # ---- region cards
    region_cards = []
    region_rows = []
    for r in man["regions"]:
        png = ATLAS / f"ATLAS_REGION_{r['region_key']}_PANELS.png"
        fs = fstats.get(r["province"], {})
        f_cmsa = fs.get("pos_km2_cmsa2020", "n/a")
        unc = r["uncertainty"]
        region_cards.append(f"""
<div class="card regioncard">
  <h3>{esc(r['province'])} — {esc(r['description'])} <span class="sub">cell {esc(r['cell_id'])} · obs {esc(r['observation_date'])}</span></h3>
  <img src="{embed_fig(png, 1750)}" style="width:100%;border:1px solid #24404a;border-radius:6px" alt="{esc(r['region_key'])} 8-panel inference figure"/>
  <table class="mini">
    <tr><th>predicted km² @thr {ck['threshold_frozen']}</th><th>CMSA_2020 km² (evaluable)</th><th>CMSA_2020 km² (full grid)</th><th>F-atlas province CMSA_2020 km² (context)</th><th>seed-disagreement mean</th><th>valid obs %</th></tr>
    <tr><td>{r['predicted_km2']}</td><td>{r['reference_cmsa_km2_evaluable']}</td><td>{r['reference_cmsa_km2_full_grid']}</td><td>{esc(f_cmsa)}</td><td>{(unc['unc_mean_abs_seed_diff'] or 0):.3f}</td><td>{100 * r['valid_frac']:.1f}</td></tr>
  </table>
  <p class="sub">{esc(man['caveats']['prediction_semantics'])} {esc(man['caveats']['missing_observation'])}</p>
</div>""")
        region_rows.append(
            f"<tr><td>{esc(r['province'])}</td><td>{esc(r['cell_id'])}</td>"
            f"<td>{esc(r['product_id'])}</td><td>{esc(r['observation_date'])}</td>"
            f"<td>{r['predicted_km2']}</td><td>{r['reference_cmsa_km2_evaluable']}</td>"
            f"<td>{(unc['unc_mean_abs_seed_diff'] or 0):.3f}</td>"
            f"<td>{100 * (unc['unc_disagree_gt05_frac'] or 0):.1f}%</td>"
            f"<td>{'; '.join(e['kind'].replace('_',' ') + ' ' + str(e['area_km2']) + ' km²' for e in r['top_errors']) or '—'}</td></tr>")

    # ---- management cards
    case_cards = []
    case_rows = []
    for c in man["management_cases"]:
        png = ATLAS / c["figure"]
        series = "".join(
            f"<tr><td>{esc(s['stage'])}</td><td>{esc(s['product_id'])}</td>"
            f"<td>{esc(s['obs_date'])}</td><td>{s['pred_km2_thr_frozen']}</td>"
            f"<td>{100 * s['valid_frac']:.1f}</td></tr>"
            for s in c["series"])
        d24 = next((s for s in c["series"] if "2024" in s["stage"]), None)
        d25 = next((s for s in c["series"] if "2025" in s["stage"]), None)
        delta = (d25["pred_km2_thr_frozen"] - d24["pred_km2_thr_frozen"]) \
            if d24 and d25 else None
        case_cards.append(f"""
<div class="card regioncard">
  <h3>{esc(c['cell_id'])} · event {esc(c['event'])} <span class="sub">2020 pilot83 baseline → G2 2024 → G2 2025</span></h3>
  <img src="{embed_fig(png, 1750)}" style="width:100%;border:1px solid #24404a;border-radius:6px" alt="{esc(c['cell_id'])} management case"/>
  <table class="mini">
    <tr><th>stage</th><th>product</th><th>obs date</th><th>predicted km²</th><th>valid obs %</th></tr>
    {series}
  </table>
  <p class="sub">CMSA_2020 reference (2020 vintage): {c['reference_cmsa_2020_km2']} km² ·
  predicted change 2024→2025: <b>{'%+.3f km²' % delta if delta is not None else 'n/a'}</b> —
  treatment-confounded (M3 2024 = PRE-treatment, M4 2024 = MID-treatment, 2025 = post).</p>
</div>""")
        case_rows.append(
            f"<tr><td>{esc(c['cell_id'])}</td><td>{esc(c['event'])}</td>"
            f"<td>{c['reference_cmsa_2020_km2']}</td>"
            f"<td>{c['series'][0]['pred_km2_thr_frozen']} → "
            f"{(d24['pred_km2_thr_frozen'] if d24 else '—')} → "
            f"{(d25['pred_km2_thr_frozen'] if d25 else '—')}</td></tr>")

    # ---- international cards
    intl_cards = []
    intl_rows = []
    for r in man["international"]:
        png = ATLAS / r["figure"]
        intl_cards.append(f"""
<div class="card intlcard">
  <h3>{esc(r['region'])} <span class="sub">{esc(r['cell_id'])} · obs {esc(r['observation_date'])}</span></h3>
  <img src="{embed_fig(png, 1200)}" style="width:100%;border:1px solid #24404a;border-radius:6px" alt="{esc(r['cell_id'])}"/>
  <p class="sub">predicted {r['predicted_km2']} km² @thr {ck['threshold_frozen']} ·
  presence-only points n={r['n_presence_points']} (GBIF S3, never labels) ·
  seed-disagreement {(r['uncertainty_mean_abs_seed_diff'] or 0):.3f} ·
  EPSG:{r['epsg']}</p>
</div>""")
        intl_rows.append(
            f"<tr><td>{esc(r['region'])}</td><td>{esc(r['cell_id'])}</td>"
            f"<td>{esc(r['observation_date'])}</td><td>{r['predicted_km2']}</td>"
            f"<td>{100 * r['valid_frac']:.1f}</td><td>{r['n_presence_points']}</td>"
            f"<td>{(r['uncertainty_mean_abs_seed_diff'] or 0):.3f}</td></tr>")

    # ---- uncertainty highlights (from the manifest, not prose invention)
    caveats = "".join(
        f"<li><b>{esc(k)}:</b> {esc(v)}</li>" for k, v in man["caveats"].items())
    norm = man["normalization"]

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Spartina Atlas — Phase V FINAL (P7 real inference)</title>
<style>{css}
.regioncard img{{background:#f4f4ef}}
table.mini{{border-collapse:collapse;margin:.5rem 0;width:100%;font-size:.78rem}}
table.mini th,table.mini td{{border:1px solid #24404a;padding:.3rem .45rem;text-align:left;color:#dce8ee}}
table.mini th{{background:#16303a;color:#9fd86b}}
</style></head><body>
<h1>SPARTINA ATLAS — PHASE V FINAL · REAL MODEL INFERENCE MAPS (P7)</h1>
<p class="sub">Upgrade of the F data-collection atlas to actual U-Net inference ·
checkpoint <code>{esc(ck['run_id'])}</code> · frozen threshold {ck['threshold_frozen']} ·
uncertainty vs <code>{esc(man['uncertainty_checkpoint']['run_id'])}</code> ·
generated {gen_ts} · git {esc(git_sha())}</p>

<div class="grid">
  <div class="card"><div class="k">China inference regions</div><div class="v">{len(man['regions'])}</div><div class="sub">provinces with on-disk products + labels</div></div>
  <div class="card"><div class="k">Predicted extent (sum of regions)</div><div class="v">{tot_pred:.2f} km²</div><div class="sub">thr {ck['threshold_frozen']} · model output, NOT species truth</div></div>
  <div class="card"><div class="k">CMSA_2020 reference (evaluable)</div><div class="v">{tot_ref:.2f} km²</div><div class="sub">silver RS-derived labels, not ground truth</div></div>
  <div class="card"><div class="k">Management cases</div><div class="v">{len(man['management_cases'])}</div><div class="sub">Chongming M3/M4 + Jiuduansha, 2020/2024/2025</div></div>
  <div class="card"><div class="k">International cells (zero-shot)</div><div class="v">{len(man['international'])}</div><div class="sub">presence-only evidence, I1 DATA_BOUND</div></div>
</div>

<h2>1 · National overview — where real inference maps exist</h2>
<img src="{overview_b64}" style="width:100%;max-width:1100px;border:1px solid #24404a;border-radius:8px" alt="national overview"/>
<p class="sub">Background Natural Earth 50 m (public domain). Region boxes = 8-panel
inference figures below. Management cases lie in the Shanghai/Chongming–Jiuduansha
neighbourhood. International panels are produced for 10 landed cells in other
continents (not shown at this extent).</p>

<h2>2 · China region inference panels (8 panels each: true colour · CMSA_2020 ref ·
probability · binary @thr · seed-uncertainty · CMSA-vs-GEODATA disagreement ·
observation coverage · largest errors)</h2>
{''.join(region_cards)}

<h3>Region manifest table</h3>
<table class="mini">
<tr><th>region</th><th>cell</th><th>product</th><th>obs date</th><th>pred km²</th><th>ref km² (evaluable)</th><th>seed-disagree mean</th><th>seed &gt;0.5</th><th>top errors</th></tr>
{''.join(region_rows)}
</table>

<h2>3 · Management cases — Chongming (M3) &amp; Jiuduansha (M4), 2020 → 2024 → 2025</h2>
{''.join(case_cards)}
<table class="mini">
<tr><th>cell</th><th>event</th><th>CMSA_2020 ref km² (2020)</th><th>predicted km² 2020 → 2024 → 2025</th></tr>
{''.join(case_rows)}
</table>
<p class="sub">{esc(man['caveats']['management_confound'])}</p>

<h2>4 · International exploratory — zero-shot inference + presence-only evidence</h2>
<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(420px,1fr))">
{''.join(intl_cards)}
</div>
<table class="mini">
<tr><th>region</th><th>cell</th><th>obs date</th><th>pred km²</th><th>valid %</th><th>presence pts</th><th>seed-disagree mean</th></tr>
{''.join(intl_rows)}
</table>
<p class="sub">{esc(man['caveats']['international'])}</p>

<h2>5 · Uncertainty report — highlights</h2>
<ul>{caveats}</ul>
<p>Full detail: <code>benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v/ATLAS_UNCERTAINTY_REPORT.md</code>.
Uncertainty proxy = per-pixel seed disagreement |P(s42)−P(s17)| plus decision
margin |P−0.5| — proxies, not calibrated confidence. Secondary-seed checkpoint:
<code>{esc(man['uncertainty_checkpoint']['run_id'])}</code>.</p>

<h2>6 · Provenance</h2>
<table class="mini">
<tr><th>item</th><th>value</th></tr>
<tr><td>checkpoint</td><td><code>{esc(ck['path'])}</code> · sha256 <code>{esc(ck['sha256'][:32])}…</code></td></tr>
<tr><td>checkpoint config</td><td>sha256 <code>{esc(ck['config_sha256'][:32])}…</code> · impl {esc(ck['model_impl'])}</td></tr>
<tr><td>threshold</td><td>frozen val_thr_frozen = {ck['threshold_frozen']} (P2 positive val items, 0.30–0.70 sweep)</td></tr>
<tr><td>normalization</td><td>train-pool band statistics reproduced via run_phase5_b_scaling; dataset checksum match = <b>{norm.get('dataset_checksum_match')}</b> ({norm.get('n_items')} items)</td></tr>
<tr><td>inference grid</td><td>{esc(man['inference_grid']['note'])}</td></tr>
<tr><td>per-product checksums</td><td>REGIONAL_PREDICTION_MANIFEST.json (sr/valid sha256 per region, case and cell)</td></tr>
<tr><td>map context</td><td>Natural Earth 50 m coastline/countries/provinces (public domain), cache work/atlas/naturalearth</td></tr>
<tr><td>generator</td><td>scripts/atlas/build_atlas_dashboard_phase_v_final.py (extends build_atlas_dashboard_phase_v.py style) · inference scripts/benchmarks/spartinashift/run_phase5_p7_atlas.py · git {esc(git_sha())}</td></tr>
</table>
<p class="sub">ATTRIBUTION: predicted maps are "model-predicted S. alterniflora
probability/extent (CMSA_2020-trained)" — never species coverage; missing
observation ≠ species absence; label products are remote-sensing derived
(usage per datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv), not ground truth.</p>
</body></html>"""
    return html


def main():
    man = json.load(open(MANIFEST))
    fstats = f_atlas_context()
    regions = man["regions"]
    cases = man["management_cases"]
    intl = man["international"]
    print(f"[dash-final] regions={len(regions)} cases={len(cases)} "
          f"intl={len(intl)}")
    html = build_html(man, regions, cases, intl, fstats)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"[dash-final] wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
