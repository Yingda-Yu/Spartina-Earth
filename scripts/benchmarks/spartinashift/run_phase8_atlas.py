#!/usr/bin/env python3
"""Phase VIII — Spartina Atlas VIII: cartographic honesty update.

Extends (never redoes) the Phase VI Atlas (scripts/benchmarks/spartinashift/
run_phase6_atlas.py — its loaders, guard, inference and case machinery are
IMPORTED AND REUSED, not forked). The Phase VIII change is CARTOGRAPHIC:

1.  Professional multi-layer regional panels (NE 50 m basemap/coastline/admin
    boundaries, scale bar, north arrow, legend, obs dates, coverage layer,
    uncertainty layer, title/caption blocks) for the Phase VI region set
    (Jiangsu, Shanghai, Zhejiang, Fujian, Guangdong, Guangxi) + the M3/M4
    management cases (Chongming, Jiuduansha) + San Francisco Bay DATA_BOUND,
    PLUS a NEW region: native US Atlantic S. alterniflora populations
    (presence-only occurrence points on a coastline context panel).
2.  Every prediction panel carries the badge "MODEL PREDICTION — NOT
    CONFIRMED AREA" and a geographic confidence qualification derived from
    the Phase VIII one-shot confirmatory result (pooled IoU 0.0819
    CI[0.0097, 0.1347] @ thr 0.40 vs exploratory 0.13282; Jiangsu 0.166 is
    the ONLY province at exploratory level; SOUTH_CHINA_SEA ≈ 0).
3.  Layer semantics are visually distinguished on every panel: satellite
    observation coverage / reference product / model prediction / model
    uncertainty / confirmed management evidence. Generic salt-marsh habitat
    is never rendered as confirmed S. alterniflora.

Protected sets: the confirmatory consumption ledger
(CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json) is checked at startup; the
script refuses to run unless the cohort is CONSUMED_CONFIRMATORY, and the
stage_d_eval HARD GUARD is asserted before every inference call (no label
read, no inference on the 26 confirmatory units).

CPU-only; inference on the FROZEN Phase V/VI checkpoints exactly as Phase VI
(deterministic CPU forward passes; no new training, no new checkpoints).
SF Bay gets NO model inference (DATA_BOUND_NO_10M_INFERENCE) — its panel
carries the Landsat 8/9 extension patch plan (documented, NOT executed).

Outputs (benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_viii/):
ATLAS_VIII_REGION_<KEY>.png, ATLAS_VIII_CASE_<cell>_<event>.png,
ATLAS_VIII_SFBAY_DATA_BOUND_PATCH_PLAN.png,
ATLAS_VIII_NATIVE_US_ATLANTIC_PRESENCE.png,
ATLAS_PANEL_INDEX.csv, REGIONAL_PREDICTION_MANIFEST_VIII.json.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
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
# CJK fallback so G1-VERIFIED document names (沪绿容〔2024〕…号) render on
# case panels instead of tofu boxes (fonts verified present on this host).
matplotlib.rcParams["font.sans-serif"] = ["DejaVu Sans", "Noto Sans CJK JP",
                                          "AR PL UMing CN"]
matplotlib.rcParams["axes.unicode_minus"] = False
import matplotlib.colors as mcolors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import textwrap  # noqa: E402
from matplotlib.gridspec import GridSpec  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

import run_phase5_b_scaling as bsc  # noqa: E402
import run_phase5_p7_atlas as P7  # noqa: E402  (REUSED Phase V machinery)
import run_phase6_atlas as P6  # noqa: E402  (REUSED Phase VI machinery)

OUT = REPO / "benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_viii"
OUT.mkdir(parents=True, exist_ok=True)
PH2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
LEDGER_PATH = PH2 / "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"
CONF_RESULTS = PH2 / "CONFIRMATORY_EVALUATION_RESULTS.json"
SPECIES_CSV = PH2 / "GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv"
NE10_COUNTRIES = REPO / ("work/external/naturalearth_10m_admin0/extracted/"
                         "ne_10m_admin_0_countries.shp")
SFBAY_TRAJ_CSV = P6.SFBAY_CSVS["trajectory_regions"]

SPARTINA = P7.SPARTINA_C          # model prediction (V5) colour
C5_ORANGE = "#e0801f"             # model prediction (PC_C5) colour
REF_TAN = "#f2e9c9"               # reference-product background
MGMT_GOLD = "#c9a227"             # confirmed management evidence colour
BADGE = "MODEL PREDICTION — NOT CONFIRMED AREA"
FOOTER = ("MODEL PREDICTION — NOT CONFIRMED AREA. Predicted extent is a "
          "CMSA_2020-trained model output at frozen thresholds — never "
          "confirmed S. alterniflora area (GOLD = 0 repo-wide). Grey = "
          "NO_VALID_OBSERVATION (missing ≠ absence). Generic salt-marsh "
          "habitat is never rendered as confirmed S. alterniflora.")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------- confirmatory ledger gate -----------------------------------

def check_confirmatory_ledger() -> dict:
    """Phase VIII directive: any atlas script must check the consumption
    ledger and refuse label access / inference on the 26 confirmatory units."""
    led = json.load(open(LEDGER_PATH))
    if led.get("status") != "CONSUMED_CONFIRMATORY":
        raise RuntimeError(
            f"confirmatory ledger gate: status={led.get('status')!r} — "
            "expected CONSUMED_CONFIRMATORY; refusing to run")
    if led["cohort"]["n_units"] != 26 or len(P6.EVAL_IDS) != 26:
        raise RuntimeError("confirmatory ledger gate: cohort size mismatch")
    return led


# ---------------- confirmatory confidence qualifications ---------------------

CONF = json.load(open(CONF_RESULTS))
POOLED_IOU = CONF["pooled"]["frozen"]["iou"]
POOLED_CI = CONF["bootstrap"]["frozen"]["iou"]["ci95"]
EXPLORATORY_IOU = 0.13282
PROV_IOU = {k: v["frozen"]["iou"] for k, v in
            CONF["subgroups"]["province"].items()}
SEG_IOU = {k: v["frozen"]["iou"] for k, v in
           CONF["subgroups"]["coastal_segment"].items()}

CONF_BASE = (f"Confirmatory basis: one-shot 26-unit stage_d_eval evaluation "
             f"(CONSUMED_CONFIRMATORY), pooled IoU @thr 0.40 = "
             f"{POOLED_IOU:.4f} CI95[{POOLED_CI[0]:.4f}, {POOLED_CI[1]:.4f}] "
             f"vs exploratory holdout {EXPLORATORY_IOU:.5f} — cross-region "
             f"generalization did NOT carry over.")


def confidence_qualification(region_key: str, province: str,
                             segment: str, short: bool = False) -> str:
    """Geographic confidence qualification per panel, derived ONLY from the
    published confirmatory results (descriptive re-analysis of recorded
    metrics — the confirmatory cohort itself is never re-read)."""
    seg_name = {"YELLOW_SEA": "Yellow Sea", "EAST_CHINA_SEA": "East China Sea",
                "SOUTH_CHINA_SEA": "South China Sea",
                "BOHAI_YELLOW_SEA": "Bohai/Yellow Sea"}.get(segment, segment)
    pooled_txt = (f"Pooled confirmatory IoU {POOLED_IOU:.4f} "
                  f"CI95[{POOLED_CI[0]:.4f}, {POOLED_CI[1]:.4f}] "
                  f"@thr 0.40 vs exploratory {EXPLORATORY_IOU:.5f}.")
    if region_key == "JIANGSU":
        txt = (f"SUPPORTED AT EXPLORATORY LEVEL — Jiangsu province pooled "
               f"IoU {PROV_IOU['Jiangsu']:.3f} (2 units, YELLOW_SEA) ≈ the "
               f"exploratory level; the ONLY supported province. Even here "
               f"extents are model-vs-reference agreement on a 2020-vintage "
               f"SILVER product, not confirmed species area.")
    elif region_key == "SHANGHAI":
        seg_iou = SEG_IOU.get(segment)
        seg_txt = (f"{seg_name} segment IoU {seg_iou:.3f}"
                   if seg_iou is not None else
                   f"{seg_name} segment not in cohort")
        extra = ("; adjacent to the only supported province (Jiangsu 0.166) "
                 "but these estuary cells were NOT in the confirmatory cohort"
                 if seg_iou is not None and seg_iou >= 0.10 else
                 "; weak — do not treat extents as verified")
        txt = (f"NOT DIRECTLY CONFIRMED — Shanghai province has no "
               f"confirmatory-cohort units; nearest segment evidence: "
               f"{seg_txt}{extra}. Predictions here are exploratory model "
               f"outputs.")
    elif region_key == "ZHEJIANG":
        txt = (f"NOT SUPPORTED — Zhejiang province confirmatory IoU "
               f"{PROV_IOU['Zhejiang']:.3f}, far below exploratory level; "
               f"treat every predicted patch as unverified exploratory "
               f"output.")
    elif region_key == "FUJIAN":
        txt = (f"NOT SUPPORTED — Fujian province confirmatory IoU "
               f"{PROV_IOU['Fujian']:.3f}, well below exploratory level; the "
               f"model over-predicts on unseen geography (pooled precision "
               f"0.094).")
    elif region_key == "GUANGDONG":
        txt = (f"NOT SUPPORTED — Guangdong province confirmatory IoU "
               f"{PROV_IOU['Guangdong']:.4f} ≈ 0; SOUTH_CHINA_SEA segment "
               f"{SEG_IOU['SOUTH_CHINA_SEA']:.4f} ≈ 0; predicted patches are "
               f"likely dominated by false positives.")
    elif region_key == "GUANGXI":
        txt = (f"NOT SUPPORTED — Guangxi province confirmatory IoU "
               f"{PROV_IOU['Guangxi']:.1f} (zero TP); SOUTH_CHINA_SEA segment "
               f"{SEG_IOU['SOUTH_CHINA_SEA']:.4f} ≈ 0; predictions here must "
               f"be treated as unvalidated noise, not Spartina maps.")
    else:
        txt = pooled_txt
    if short:
        return f"GEOGRAPHIC CONFIDENCE: {txt} {pooled_txt}"
    return (f"GEOGRAPHIC CONFIDENCE: {txt}\n{CONF_BASE}")


# ---------------- small-file figure saving -----------------------------------

def save_small(fig, path: Path, dpi: int = 150,
               max_bytes: int = 1_000_000) -> int:
    """Save a figure as a quantized PNG kept under ~1 MiB (palette 256 →
    progressively fewer colours if needed)."""
    tmp = path.with_suffix(".tmp.png")
    fig.savefig(tmp, dpi=dpi, facecolor="white")
    plt.close(fig)
    size = path.stat().st_size if path.exists() else 0
    for colors in (256, 192, 128, 96):
        img = Image.open(tmp).convert("RGB")
        img.quantize(colors=colors,
                     dither=Image.FLOYDSTEINBERG).save(path, optimize=True)
        size = path.stat().st_size
        if size <= max_bytes:
            break
    tmp.unlink()
    return size


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO,
            stderr=subprocess.DEVNULL).decode().strip()[:12]
    except Exception:
        return "UNKNOWN"


# ---------------- shared map decoration (Phase VIII style) -------------------

def decorate_map_ax(ax, extent, ref_lat, scale_km=2.0, north=True):
    """NE 50 m ocean/land basemap + province boundaries + coastline (all
    local Natural Earth files), graticule, scale bar, north arrow."""
    P7.setup_map_ax(ax, extent)
    P7.add_scalebar(ax, scale_km, ref_lat)
    if north:
        P7.add_north_arrow(ax)


def draw_badge(ax, text: str, color: str = "#b04a3a", y=0.985):
    ax.text(0.5, y, text, transform=ax.transAxes, ha="center", va="top",
            fontsize=6.4, weight="bold", color="white", zorder=14,
            bbox=dict(fc=color, ec="none", pad=2.0, alpha=0.92))


def draw_noobs_legend(ax):
    P7.legend_north(ax, [Patch(fc=P7.NOOBS_GREY, alpha=0.55,
                               label="NO_VALID_OBSERVATION (missing ≠ absence)")])


# ---------------- region data (reuses Phase VI computation) ------------------

def region_data(sel: dict, v5, c5, stats_v5, stats_c5) -> dict:
    """Computation-only mirror of P6.region_pipeline (no Phase VI rendering).
    Deterministic CPU inference on the frozen checkpoints."""
    (m_v5, thr_v5, meta_v5), (m_c5, thr_c5, meta_c5) = v5, c5
    cell, pid = sel["cell_id"], sel["product_id"]
    P6.guard_eval(cell, f"phase8 region {sel['region_key']}")
    paths = P7.product_paths(pid)
    region = P6.REGION_KEY_BY_SEGMENT[sel["coastal_segment"]]
    print(f"[phase8 region] {sel['region_key']}: {cell} {pid} ({region})")
    s = bsc.load_any_sample(cell, pid, "CMSA_2020", region)
    g2s = bsc.load_any_sample(cell, pid, "GEODATA_2020", region)
    grid = P7.grid_for_product(cell, pid)
    ext = P7.grid_bounds_wgs84(grid)
    H, W = s.label.shape
    p_v5 = P6.predict_prob_gen(s.x, s.valid, s.band_names, m_v5, stats_v5,
                               meta_v5["pad_hw"])
    p_c5 = P6.predict_prob_gen(s.x, s.valid, s.band_names, m_c5, stats_c5,
                               meta_c5["pad_hw"])
    b_v5 = (p_v5 >= thr_v5) & s.valid
    b_c5 = (p_c5 >= thr_c5) & s.valid
    unc = np.abs(p_v5 - p_c5)
    vf = s.valid & np.isfinite(p_v5) & np.isfinite(p_c5)
    dis_frac = float(np.mean((unc > 0.5)[vf])) if vf.any() else 0.0
    return {
        "sel": sel, "region": region, "sample": s, "geodata": g2s,
        "extent": ext[:4], "ref_lat": ext[4], "H": H, "W": W,
        "p_v5": p_v5, "p_c5": p_c5, "b_v5": b_v5, "b_c5": b_c5, "unc": unc,
        "thr_v5": thr_v5, "thr_c5": thr_c5,
        "pred_v5_km2": float(np.nansum(b_v5) * P6.PX_KM2),
        "pred_c5_km2": float(np.nansum(b_c5) * P6.PX_KM2),
        "cmsa_km2_eval": float(((s.label == 1) & s.eval_mask).sum()
                               * P6.PX_KM2),
        "geodata_km2_eval": float(((g2s.label == 1) & s.eval_mask).sum()
                                  * P6.PX_KM2),
        "tc": P7.true_color_rgb(s.x, s.valid),
        "obs_date": P7.obs_date_of_sr(paths["sr"]),
        "cov_frac": float(s.valid.mean()),
        "dis_frac": dis_frac,
        "dis_mean": (float(np.nanmean(unc[s.valid])) if s.valid.any()
                     else None),
    }


def render_region_viii(D: dict) -> Path:
    sel = D["sel"]
    extent, H, W = D["extent"], D["H"], D["W"]
    s = D["sample"]
    fig = plt.figure(figsize=(13.8, 8.9))
    gs = GridSpec(2, 3, figure=fig, left=0.03, right=0.985, top=0.895,
                  bottom=0.115, wspace=0.16, hspace=0.26)
    fig.suptitle(
        f"Spartina alterniflora — Atlas PHASE VIII · {sel['province']} "
        f"({sel['label']}) · cell {sel['cell_id'].removeprefix('CNA10K-')}\n"
        f"product {sel['product_id']} · obs {D['obs_date']} · segment "
        f"{sel['coastal_segment']} · dual frozen checkpoints (V5 thr "
        f"{D['thr_v5']:.2f} / PC_C5 thr {D['thr_c5']:.2f})",
        fontsize=10.5, weight="bold", color=P7.C_TEXT)
    axes = [fig.add_subplot(gs[r, c]) for r in range(2) for c in range(3)]

    # A — satellite observation
    ax = axes[0]
    decorate_map_ax(ax, extent, D["ref_lat"])
    ax.imshow(D["tc"], extent=extent, origin="upper", zorder=4,
              interpolation="nearest")
    P7.noobs_overlay(ax, s.valid, extent, H, W)
    P7.obs_stamp(ax, D["obs_date"])
    ax.set_title(f"A · satellite observation — S2 true colour, "
                 f"{100*D['cov_frac']:.0f}% valid", fontsize=7.5,
                 color=P7.C_TEXT)
    P7.legend_north(ax, [Patch(fc=P7.NOOBS_GREY, alpha=0.55,
                               label="grey = NO_VALID_OBSERVATION")])

    # B — valid observation coverage layer (dedicated)
    ax = axes[1]
    decorate_map_ax(ax, extent, D["ref_lat"])
    img = np.zeros((H, W, 4), dtype=np.float32)
    img[s.valid] = (*mcolors.to_rgb("#cfe3ef"), 1.0)
    img[s.eval_mask] = (*mcolors.to_rgb("#7fb2c9"), 1.0)
    img[~s.valid] = (*mcolors.to_rgb(P7.NOOBS_GREY), 0.9)
    ax.imshow(img, extent=extent, origin="upper", zorder=4,
              interpolation="nearest")
    ax.set_title(f"B · valid observation coverage — grey cells carry NO "
                 f"inference ({100*D['cov_frac']:.1f}% valid)", fontsize=7.5,
                 color=P7.C_TEXT)
    P7.legend_north(ax, [Patch(fc="#cfe3ef", label="S2 observed (valid)"),
                         Patch(fc="#7fb2c9", label="label-evaluable (CMSA)"),
                         Patch(fc=P7.NOOBS_GREY,
                               label="NO_VALID_OBSERVATION")])

    # C — reference product (clearly NOT model output)
    ax = axes[2]
    decorate_map_ax(ax, extent, D["ref_lat"])
    img = np.zeros((H, W, 4), dtype=np.float32)
    img[s.label == 1] = (*mcolors.to_rgb(P7.SPARTINA_C), 0.85)
    img[s.label == 0] = (*mcolors.to_rgb(REF_TAN), 0.30)
    img[s.label == 255] = (*mcolors.to_rgb(P7.NOOBS_GREY), 0.40)
    ax.imshow(img, extent=extent, origin="upper", zorder=4,
              interpolation="nearest")
    ax.set_title("C · reference product — CMSA_2020 (SILVER, RS-derived, "
                 "2020 vintage)", fontsize=7.5, color=P7.C_TEXT)
    P7.legend_north(ax, [Patch(fc=P7.SPARTINA_C,
                               label=f"CMSA_2020 positive "
                                     f"({D['cmsa_km2_eval']:.2f} km² eval)"),
                         Patch(fc=REF_TAN, alpha=0.3, label="background"),
                         Patch(fc=P7.NOOBS_GREY, alpha=0.4,
                               label="no label / unknown")])

    # D — model prediction (dual) + badge
    ax = axes[3]
    decorate_map_ax(ax, extent, D["ref_lat"])
    ax.imshow(P7.rgba_layer((H, W), SPARTINA, D["b_v5"], 0.85), extent=extent,
              origin="upper", zorder=4, interpolation="nearest")
    if D["b_c5"].any():
        ax.contour(np.ma.masked_where(~D["b_c5"],
                                      np.ones((H, W))), levels=[0.5],
                   colors=C5_ORANGE, linewidths=1.1, extent=extent,
                   origin="upper", zorder=7)
    P7.noobs_overlay(ax, s.valid, extent, H, W)
    draw_badge(ax, BADGE)
    ax.set_title(f"D · MODEL PREDICTION — V5 fill + PC_C5 outline "
                 f"(km² in legend)", fontsize=7.5, color=P7.C_TEXT)
    P7.legend_north(ax, [Patch(fc=SPARTINA, alpha=0.85,
                               label=f"V5 binary ({D['pred_v5_km2']:.2f} km²)"),
                         Patch(fc="none", ec=C5_ORANGE, lw=1.1,
                               label=f"PC_C5 boundary "
                                     f"({D['pred_c5_km2']:.2f} km²)")])

    # E — model uncertainty (dual-checkpoint disagreement)
    ax = axes[4]
    decorate_map_ax(ax, extent, D["ref_lat"])
    um = np.ma.masked_where(~s.valid, D["unc"])
    im = ax.imshow(um, extent=extent, origin="upper", cmap="magma",
                   vmin=0, vmax=1, zorder=4, interpolation="nearest")
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cb.ax.tick_params(labelsize=5)
    cb.set_label("|P(V5) − P(PC_C5)|", fontsize=5.5)
    ax.set_title(f"E · model uncertainty — dual-checkpoint disagreement "
                 f"(mean {D['dis_mean']:.3f}, >0.5: {100*D['dis_frac']:.1f}%)",
                 fontsize=7.5, color=P7.C_TEXT)

    # F — layer ledger + metrics + confidence qualification (text panel)
    ax = axes[5]
    ax.axis("off")
    ax.text(0.0, 1.0, "LAYER LEDGER (what is on this panel)", fontsize=7.5,
            weight="bold", color=P7.C_TEXT, va="top")
    ledger_lines = [
        ("satellite observation coverage", "panel A + grey overlay (S2 "
         f"{sel['product_id']}, obs {D['obs_date']}, 10 m → 30 m grid)"),
        ("reference product", "panel C — CMSA_2020 (SILVER, RS-derived, "
         "2020 vintage; NOT ground truth, NOT management evidence)"),
        ("model prediction", f"panel D — frozen V5 (thr {D['thr_v5']:.2f}, "
         f"{D['pred_v5_km2']:.2f} km²) + PC_C5 (thr {D['thr_c5']:.2f}, "
         f"{D['pred_c5_km2']:.2f} km²) — " + BADGE),
        ("model uncertainty", "panel E — dual-checkpoint disagreement "
         "|P(V5)−P(PC_C5)| (proxy, NOT calibrated confidence)"),
        ("confirmed management evidence", "NONE on this panel (this cell is "
         "not a G2 management case; confirmed facts live on case panels)"),
    ]
    y = 0.93
    for name, desc in ledger_lines:
        wrapped = textwrap.fill(f"{name}: {desc}", width=78,
                                subsequent_indent="    ")
        ax.text(0.0, y, wrapped, fontsize=6.0, va="top", color=P7.C_TEXT)
        y -= 0.052 * (wrapped.count("\n") + 1) + 0.018
    ax.text(0.0, y - 0.02, "METRICS (valid pixels only)", fontsize=7.5,
            weight="bold", color=P7.C_TEXT, va="top")
    ax.text(0.0, y - 0.09,
            textwrap.fill(
                f"valid {100*D['cov_frac']:.1f}% · CMSA_2020 eval "
                f"{D['cmsa_km2_eval']:.2f} km² · GEODATA_2020 eval "
                f"{D['geodata_km2_eval']:.2f} km² · dual disagreement mean "
                f"{D['dis_mean']:.3f} · thresholds V5 {D['thr_v5']:.2f} / "
                f"PC_C5 {D['thr_c5']:.2f}", width=78),
            fontsize=6.0, va="top", color="#3d4c55")
    qual_s = confidence_qualification(sel["region_key"], sel["province"],
                                      sel["coastal_segment"], short=True)
    ax.text(0.0, 0.24, textwrap.fill(qual_s, width=80), fontsize=6.0,
            va="top", color="#6b4b3a",
            bbox=dict(fc="white", ec=MGMT_GOLD, lw=1.0, alpha=0.95, pad=4))
    fig.text(0.5, 0.075, FOOTER, ha="center", va="bottom", fontsize=6.0,
             color="#6b4b3a", style="italic", wrap=True)
    fig.text(0.5, 0.012,
             "Sources: Sentinel-2 L2A SR (10 m native, aggregated DOWN to the "
             "30 m analysis grid) · labels CMSA_2020/GEODATA_2020 (SILVER) · "
             "basemap/admin boundaries: Natural Earth 50 m (local) · "
             "checkpoints B_unet_k200_clu_s7_20261207 (Phase V frozen) + "
             "PC_C5_k100_s42 (Phase VI) · render run_phase8_atlas.py · "
             f"commit {git_commit()}", ha="center", fontsize=5.0,
             color="#55636b")
    out = OUT / f"ATLAS_VIII_REGION_{sel['region_key']}.png"
    size = save_small(fig, out, dpi=150)
    print(f"  -> {out.name} ({size/1024:.0f} KiB)")
    return out


# ---------------- management case panels (M3/M4) -----------------------------

def render_case_viii(case: dict, timeline: dict) -> Path:
    cell = case["cell_id"].removeprefix("CNA10K-")
    ev = case["event"]
    panels = case["panels"]
    n = len(panels)
    tl = timeline[ev]
    fig = plt.figure(figsize=(17.0, 4.05 * n + 4.6))
    gs = GridSpec(n + 1, 4, figure=fig, left=0.045, right=0.98, top=0.90,
                  bottom=0.085, wspace=0.22, hspace=0.30,
                  height_ratios=[1] * n + [0.95])
    fig.suptitle(
        f"Confirmed management evidence vs model signal — {cell} · event "
        f"{ev} · 2020 baseline (pilot83) vs G2 2024 vs G2 2025 · "
        f"dual frozen checkpoints (CMSA_2020-trained)", fontsize=11,
        weight="bold", color=P7.C_TEXT)
    cols = ("satellite observation (true colour)",
            "model prediction — V5 frozen",
            "model prediction — Phase VI PC_C5",
            "model uncertainty — dual-checkpoint disagreement")
    for r, p in enumerate(panels):
        extent = p["extent"]
        smp = p["smp"]
        if isinstance(smp, dict):
            bands, valid = smp["bands"], smp["valid"]
            H, W = valid.shape
        else:
            bands, valid = smp.x, smp.valid
            H, W = valid.shape
        axes_r = [fig.add_subplot(gs[r, c]) for c in range(4)]
        for c, ax in enumerate(axes_r):
            decorate_map_ax(ax, extent, p["ref_lat"])
        axes_r[0].imshow(P7.true_color_rgb(bands, valid), extent=extent,
                         origin="upper", zorder=4, interpolation="nearest")
        P7.obs_stamp(axes_r[0], p["stage"]["obs"])
        axes_r[0].set_ylabel(
            f"{p['stage']['label']}\n{p['stage']['product_id']}", fontsize=6.5)
        axes_r[1].imshow(P7.rgba_layer(valid.shape, SPARTINA,
                                       p["binary_v5"], 0.85),
                         extent=extent, origin="upper", zorder=4,
                         interpolation="nearest")
        P7.noobs_overlay(axes_r[1], valid, extent, *valid.shape)
        draw_badge(axes_r[1], BADGE, y=0.02)
        axes_r[1].text(0.98, 0.02,
                       f"{float(np.nansum(p['binary_v5']) * P6.PX_KM2):.2f} km²",
                       transform=axes_r[1].transAxes, ha="right", fontsize=6,
                       bbox=dict(fc="white", alpha=0.85, ec="none"))
        axes_r[2].imshow(P7.rgba_layer(valid.shape, C5_ORANGE,
                                       p["binary_c5"], 0.85),
                         extent=extent, origin="upper", zorder=4,
                         interpolation="nearest")
        P7.noobs_overlay(axes_r[2], valid, extent, *valid.shape)
        draw_badge(axes_r[2], BADGE, y=0.02)
        axes_r[2].text(0.98, 0.02,
                       f"{float(np.nansum(p['binary_c5']) * P6.PX_KM2):.2f} km²",
                       transform=axes_r[2].transAxes, ha="right", fontsize=6,
                       bbox=dict(fc="white", alpha=0.85, ec="none"))
        um = np.ma.masked_where(~valid, p["unc"])
        im = axes_r[3].imshow(um, extent=extent, origin="upper", cmap="magma",
                              vmin=0, vmax=1, zorder=4,
                              interpolation="nearest")
        if r == 0:
            cb = fig.colorbar(im, ax=axes_r[3], fraction=0.04, pad=0.02)
            cb.ax.tick_params(labelsize=5)
            for c, t in enumerate(cols):
                axes_r[c].set_title(t, fontsize=8, color=P7.C_TEXT)
        draw_noobs_legend(axes_r[0])

    # bottom row — trajectory table + confirmed-evidence box
    ax_tab = fig.add_subplot(gs[n, 0:2])
    ax_tab.axis("off")
    rows = case["rows"]
    ax_tab.text(0, 1.02, "PREDICTED-EXTENT TRAJECTORY (model outputs at "
                "frozen thresholds — NOT confirmed area)", fontsize=8,
                weight="bold", color=P7.C_TEXT, va="top")
    hdr = f"{'stage':<22}{'obs':<12}{'V5 km²':>9}{'PC_C5 km²':>11}{'valid %':>9}"
    ax_tab.text(0, 0.88, hdr, fontsize=6.6, family="monospace", va="top")
    for i, r_ in enumerate(rows):
        line = (f"{r_['stage']:<22}{r_['obs_date']:<12}"
                f"{r_['pred_km2_v5_thr']:>9.4f}"
                f"{r_['pred_km2_pc_c5_thr']:>11.4f}"
                f"{100 * r_['valid_frac']:>8.1f}%")
        ax_tab.text(0, 0.78 - 0.11 * i, line, fontsize=6.6,
                    family="monospace", va="top")
    ax_tab.text(0, 0.30,
                f"Reference CMSA_2020 positive (2020 vintage): "
                f"{case['ref_cmsa_2020_km2']:.4f} km² — same-vintage only; it "
                f"cannot validate a 2024/2025 state.",
                fontsize=6.2, va="top", color="#3d4c55", wrap=True)
    ax_tab.text(0, 0.10,
                "UNCONTROLLED BEFORE–AFTER: no management causality is "
                "inferable from these numbers.",
                fontsize=7, weight="bold", color="#b04a3a", va="top",
                bbox=dict(fc="#fdf3f2", ec="#b04a3a", pad=3))

    ax_ev = fig.add_subplot(gs[n, 2:4])
    ax_ev.axis("off")
    ax_ev.text(0, 1.02, "CONFIRMED MANAGEMENT EVIDENCE (the ONLY confirmed "
               "facts — G1-VERIFIED documents)", fontsize=8, weight="bold",
               color=MGMT_GOLD, va="top")
    ax_ev.text(0, 0.88,
               textwrap.fill(
                   f"{tl['document']} · approval {tl['approval_date']} · "
                   f"approved {tl['approved_area_ha_total']} ha "
                   f"({tl['verification_status']}) · "
                   f"{tl['treatment_semantics']}", width=88),
               fontsize=6.6, va="top", color="#3d4c55",
               fontfamily=["DejaVu Sans", "Noto Sans CJK JP"],
               bbox=dict(fc="#fffbe8", ec=MGMT_GOLD, lw=1.2, pad=5))
    ax_ev.text(0, 0.52,
               textwrap.fill(
                   "Timing/coverage honesty: M3 2024-10-11 obs physically "
                   "PREcedes the 2024-12 treatment start (conservative stage "
                   "label kept verbatim); M4 2024 obs is MID-treatment "
                   "(disturbance/regrowth/phenology/tide confounds "
                   "unresolved); C00156 2025 obs has valid_frac 0.22 (78% "
                   "NO_VALID_OBSERVATION — weakest series). No 2024/2025 "
                   "labels exist → no accuracy of the predicted decline can "
                   "be computed; GOLD = 0.", width=90),
               fontsize=6.0, va="top", color="#6b4b3a")
    ax_ev.text(0, 0.14,
               textwrap.fill(
                   "GEOGRAPHIC CONFIDENCE: Shanghai province not in the "
                   "confirmatory cohort; " + CONF_BASE, width=92),
               fontsize=6.0, va="top", color="#6b4b3a",
               bbox=dict(fc="white", ec=MGMT_GOLD, lw=0.8, pad=3))
    fig.text(0.5, 0.048,
             FOOTER + " Treatment areas ≠ vegetation distribution; "
             "predicted-extent change between dates is treatment- AND "
             "phenology/tide-confounded. Reference is the 2020-vintage "
             "CMSA_2020 — not contemporaneous.",
             ha="center", va="bottom", fontsize=6.0, color="#6b4b3a",
             style="italic", wrap=True)
    fig.text(0.5, 0.008,
             "Sources: pilot83 + G2 staged S2 products · G1-VERIFIED "
             "treatment registry · basemap: Natural Earth 50 m (local) · "
             f"render run_phase8_atlas.py · commit {git_commit()}",
             ha="center", fontsize=5.0, color="#55636b")
    out = OUT / f"ATLAS_VIII_CASE_{cell}_{ev}.png"
    size = save_small(fig, out, dpi=130)
    print(f"  -> {out.name} ({size/1024:.0f} KiB)")
    return out


# ---------------- San Francisco Bay (DATA_BOUND + patch plan) ----------------

SFBAY_PATCH_PLAN = (
    "L8/9 EXTENSION — PATCH PLAN (documented, NOT executed):\n"
    "1. The existing script run_phase6_intl_sfbay_gee.py HARDCODES\n"
    "   YEARS=[2004..2009] + LT05/LE07 collections (2004-2010 filter\n"
    "   dates) → NOT ready; no ready already-authorized script exists,\n"
    "   so per the P2 mandate NO new GEE job was run.\n"
    "2. Required diff: collections LANDSAT/LC08/C02/T1_L2 +\n"
    "   LANDSAT/LC09/C02/T1_L2; per-year median composites +\n"
    "   reduceRegions design unchanged; QA_PIXEL bits 1/3/4 masked;\n"
    "   SR scaling ×0.0000275 − 0.2; Apr–Oct; CLOUD_COVER_LAND<20;\n"
    "   30 m native (never mixed with 10 m S2); L8/9 SLC-equivalent\n"
    "   gap masking not needed (no SLC-off) but keep raw-DN==0 guard.\n"
    "3. Recompute rule: Phase VI masking/compositing semantics reused\n"
    "   VERBATIM so 2004-2009 and 2013-2025 eras are comparable.\n"
    "4. Prerequisites: live GEE auth verification + Owner authorisation\n"
    "   (M0 bulk-download rule); per-treatment DATES are MISSING in\n"
    "   ISP layers → BACI design blocked until program tables obtained;\n"
    "   ISP layer discrepancy (72,869.1 vs 73,122.3 m²) unresolved.\n"
    "5. Model-output precondition: no Landsat-lineage transfer\n"
    "   evaluation of any frozen checkpoint exists — none may be\n"
    "   claimed from this panel.")


def render_sfbay_viii(entry: dict) -> Path:
    import csv as _csv
    from shapely.geometry import shape as shp_shape
    extent = (P6.SFBAY_BBOX[0] - 0.3, P6.SFBAY_BBOX[2] + 0.3,
              P6.SFBAY_BBOX[1] - 0.3, P6.SFBAY_BBOX[3] + 0.3)
    fig = plt.figure(figsize=(15.0, 7.6))
    gs = GridSpec(1, 2, figure=fig, left=0.045, right=0.985, top=0.87,
                  bottom=0.16, wspace=0.16, width_ratios=[1.5, 1.0])
    fig.suptitle(
        "San Francisco Bay — Atlas PHASE VIII · DATA_BOUND_NO_10M_INFERENCE "
        "· NO model inference\nLandsat 30 m era context (2004-2009 complete; "
        "2013-2025 = L8/9 patch plan only, NOT executed)", fontsize=10.5,
        weight="bold", color=P7.C_TEXT)
    ax = fig.add_subplot(gs[0, 0])
    decorate_map_ax(ax, extent, 37.7, scale_km=10.0)
    doc = json.load(open(P6.ISP_SFBAY_GJ))
    geoms, rows = [], []
    for ft in doc.get("features", []):
        geoms.append(shp_shape(ft["geometry"]))
        rows.append(ft.get("properties") or {})
    gj = gpd.GeoDataFrame(rows, geometry=geoms, crs="EPSG:4326")
    pk_bins = [("<2005", "#f2e9c9"), ("2005-2009", "#f4c95d"),
               ("2010-2014", "#e0801f"), (">=2015", "#b04a3a")]
    # FIX vs the Phase VI renderer: "peak" substring matched
    # netareadeclinesincepeak (a percent-decline field) before peakyear, so
    # Phase VI's SF Bay panel coloured NO regions. Prefer peakyear explicitly.
    peak_field = ("peakyear" if "peakyear" in gj.columns else
                  next((c for c in gj.columns
                        if "peakyear" in str(c).lower() or
                        (c != "netareadeclinesincepeak" and
                         "peak" in str(c).lower())), None))
    ax.set_xticks(np.arange(-122.6, -121.5, 0.2))
    ax.set_yticks(np.arange(37.0, 38.5, 0.2))

    def bin_of(v):
        try:
            y = int(v)
        except (TypeError, ValueError):
            return None
        return ("<2005" if y < 2005 else "2005-2009" if y < 2010
                else "2010-2014" if y < 2015 else ">=2015")

    if peak_field:
        for label, color in pk_bins:
            sel = gj[gj[peak_field].apply(
                lambda v: bin_of(v) == label if v is not None else False)]
            if len(sel):
                sel.plot(ax=ax, color=color, alpha=0.55, zorder=6)
    ax.add_patch(Rectangle((P6.SFBAY_BBOX[0], P6.SFBAY_BBOX[1]),
                           P6.SFBAY_BBOX[2] - P6.SFBAY_BBOX[0],
                           P6.SFBAY_BBOX[3] - P6.SFBAY_BBOX[1], fill=False,
                           ec=P7.FP_C, lw=1.6, ls="--", zorder=9))
    ax.text(0.02, 0.02,
            "ISP reporting regions (2025 layer, n="
            f"{len(gj)}) — program bookkeeping, NOT species truth",
            transform=ax.transAxes, fontsize=5.6, va="bottom",
            bbox=dict(fc="white", alpha=0.85, ec="none"), zorder=12)
    handles = [Patch(fc=c, label=f"ISP reported peak year {l}")
               for l, c in pk_bins] + [
        Patch(fc="none", ec=P7.FP_C, ls="--", label="P6.4 SF Bay bbox")]
    ax.legend(handles=handles, loc="upper left", fontsize=6,
              framealpha=0.9)
    ax.set_title("A · management context layer — ISP reporting regions "
                 "(NO model prediction layer exists for SF Bay)",
                 fontsize=8, color=P7.C_TEXT)

    sub_r = gs[0, 1].subgridspec(2, 1, height_ratios=[1.0, 1.25])
    ax_t = fig.add_subplot(sub_r[0])
    traj = list(_csv.DictReader(open(SFBAY_TRAJ_CSV)))
    yrs = sorted({int(r["year"]) for r in traj})
    means = []
    for y in yrs:
        vals = [float(r["vegproxy_frac_ndwi_lt0_ndvi_ge0.2"]) for r in traj
                if int(r["year"]) == y]
        means.append(float(np.mean(vals)))
    ax_t.plot(yrs, means, "-o", color="#2a9d8f", lw=1.6, markersize=4)
    ax_t.set_xticks(yrs)
    ax_t.tick_params(labelsize=6.5)
    ax_t.set_ylabel("region-mean vegetation-proxy fraction\n(NDWI<0 & "
                    "NDVI≥0.2, 30 m)", fontsize=6.5)
    ax_t.set_xlabel("year (growing-season composites, Apr–Oct)", fontsize=6.5)
    ax_t.set_title(f"B · Landsat 5/7 trajectory — {len(yrs)} years "
                   f"({yrs[0]}–{yrs[-1]}), 12 reporting regions · "
                   f"Δ{yrs[-1]}−{yrs[0]} = {means[-1]-means[0]:+.4f} · NO "
                   "treatment-era signal at region scale", fontsize=7.5,
                   color=P7.C_TEXT)
    ax_t.text(0.02, 0.04,
              "Exploratory peak-era context ONLY — never vegetation "
              "distribution, never species monitoring, no model output.",
              transform=ax_t.transAxes, fontsize=5.8, color="#6b4b3a",
              bbox=dict(fc="white", alpha=0.85, ec="none"))

    ax_p = fig.add_subplot(sub_r[1])
    ax_p.axis("off")
    ax_p.text(0, 1.0, SFBAY_PATCH_PLAN, fontsize=5.4, va="top",
              family="monospace", color="#3d4c55",
              bbox=dict(fc="#f5f8fa", ec="#4a7a8c", lw=0.8, pad=4))
    fig.text(0.5, 0.105,
             "STATUS: DATA_BOUND_NO_10M_INFERENCE — no on-disk 10 m S2 "
             "product covers the SF Bay bbox; nothing is fabricated. "
             "Landsat 30 m context only (NO 10 m claims). "
             f"Landsat scene availability (metadata): "
             f"{entry['evidence_on_disk']['landsat_scene_counts']['n_years']} "
             f"years {entry['evidence_on_disk']['landsat_scene_counts']['years']}",
             ha="center", fontsize=6.2, color="#6b4b3a")
    fig.text(0.5, 0.055, FOOTER, ha="center", fontsize=6.0, color="#6b4b3a",
             style="italic", wrap=True)
    fig.text(0.5, 0.008,
             "Sources: ISP PublicWebMap2025 layer10 (portal.spartina.org, "
             "program attributes) · PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_"
             f"REGIONS.csv · basemap: Natural Earth 50 m (local) · "
             f"render run_phase8_atlas.py · commit {git_commit()}",
             ha="center", fontsize=5.0, color="#55636b")
    out = OUT / "ATLAS_VIII_SFBAY_DATA_BOUND_PATCH_PLAN.png"
    size = save_small(fig, out, dpi=150)
    print(f"  -> {out.name} ({size/1024:.0f} KiB)")
    return out


# ---------------- native US Atlantic (NEW region, presence-only) -------------

ERA_BINS = [(1822, 1959, "1822–1959 (historical specimens)", "#4a4a4a"),
            (1960, 1999, "1960–1999", "#1f77b4"),
            (2000, 2009, "2000–2009", "#2a9d8f"),
            (2010, 2019, "2010–2019", "#e0801f"),
            (2020, 2026, "2020–2026 (current)", "#b04a3a")]


def native_atlantic_data() -> dict:
    """Metadata-level re-count of the Phase V/VI deduplicated species-evidence
    CSV (no rasters, no inference). Species-specific S. alterniflora records
    on the native US Atlantic/Gulf range: US records east of -100° + Canadian
    east-coast records (region N_ATLANTIC_NATIVE east of -100°)."""
    df = pd.read_csv(SPECIES_CSV)
    sa = df[(df.species_familiar == "Spartina alterniflora") &
            (df.dedup_status == "kept_primary")].copy()
    for c in ("lat", "lon", "year", "coord_unc_m"):
        sa[c] = pd.to_numeric(sa[c], errors="coerce")
    us = sa[(sa.country == "US") &
            (sa.region_hint == "US_ATLANTIC_GULF_or_US_PACIFIC") &
            (sa.lon > -100)]
    ca = sa[(sa.country == "CA") & (sa.lon > -100)]
    pts = pd.concat([us, ca], ignore_index=True)
    pts["platform"] = pts["source_file"].fillna("UNKNOWN").apply(
        lambda p: p.split("/")[3] if p.startswith("work/external/"
                                                "international_species/")
        and len(p.split("/")) > 3 else "unknown")
    era_counts = {lbl: int(((pts.year >= a) & (pts.year <= b)).sum())
                  for a, b, lbl, _ in ERA_BINS}
    return {
        "n_kept_primary_target": int(len(sa)),
        "n_native_atlantic": int(len(pts)),
        "n_us_east": int(len(us)), "n_ca_east": int(len(ca)),
        "era_counts": era_counts,
        "year_min": int(pts.year.min()), "year_max": int(pts.year.max()),
        "bbox": [float(pts.lon.min()), float(pts.lat.min()),
                 float(pts.lon.max()), float(pts.lat.max())],
        "basis": {k: int(v) for k, v in
                  pts["basis"].fillna("UNSPECIFIED").value_counts().items()},
        "establishment": {k or "unlabelled": int(v) for k, v in
                          pts["establishment"].fillna("").value_counts()
                          .items()},
        "source_platform": {k: int(v) for k, v in
                            pts["platform"].value_counts().items()},
        "points": pts[["lat", "lon", "year", "basis", "country",
                       "event_date"]].to_dict("records"),
    }


def render_native_atlantic_viii(rec: dict) -> Path:
    pts = pd.DataFrame(rec["points"])
    pts["year"] = pd.to_numeric(pts["year"], errors="coerce")
    fig = plt.figure(figsize=(15.0, 8.2))
    gs = GridSpec(1, 2, figure=fig, left=0.04, right=0.985, top=0.865,
                  bottom=0.17, wspace=0.14, width_ratios=[1.7, 1.0])
    fig.suptitle(
        "Native US Atlantic/Gulf populations of Spartina alterniflora (model "
        f"target species) — Atlas PHASE VIII NEW region\n"
        f"presence-only occurrence records n={rec['n_native_atlantic']} "
        f"({rec['year_min']}–{rec['year_max']}) · NO model prediction layer",
        fontsize=10.5, weight="bold", color=P7.C_TEXT)
    ax = fig.add_subplot(gs[0, 0])
    countries = gpd.read_file(NE10_COUNTRIES)
    countries.cx[-101:-52, 22:52].plot(ax=ax, color="#eef0e9", ec="#8aa0aa",
                                       lw=0.4, zorder=1)
    prov = P7.ne_layer("provinces_50m")
    prov.cx[-101:-52, 22:52].boundary.plot(ax=ax, color="#9db4bd", lw=0.5,
                                           zorder=2, alpha=0.9)
    coast = P7.ne_layer("coast_50m")
    coast.cx[-101:-52, 22:52].plot(ax=ax, color="#4a7a8c", lw=1.0, zorder=3)
    ax.set_facecolor("#0b1f2c")
    for (a, b, lbl, color) in ERA_BINS:
        sub = pts[(pts.year >= a) & (pts.year <= b)]
        if len(sub):
            ax.scatter(sub.lon, sub.lat, s=7, c=color, alpha=0.45, lw=0,
                       zorder=5, label=f"{lbl}  (n={len(sub)})")
    ax.set_xlim(-101, -52)
    ax.set_ylim(22, 52)
    ax.set_xticks(np.arange(-100, -50, 10))
    ax.set_yticks(np.arange(25, 55, 5))
    ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%d°W"))
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%d°N"))
    ax.tick_params(labelsize=6)
    ax.grid(color="#8aa0aa", lw=0.4, alpha=0.5)
    for s_ in ax.spines.values():
        s_.set_color("#4a7a8c")
    ax.set_aspect("equal")
    P7.add_north_arrow(ax)
    P7.add_scalebar(ax, 300.0, 35.0, x_frac=0.60)
    ax.legend(loc="lower left", fontsize=6, framealpha=0.9,
              title="observation date (event_date/year) — GBIF-style "
                    "deduplicated records", title_fontsize=6.5)
    ax.set_title("A · species-specific occurrence points — S. alterniflora "
                 "ONLY (US east of −100° + Canadian east coast); basemap NE "
                 "10 m countries + NE 50 m states/coastline (local)",
                 fontsize=8, color=P7.C_TEXT)

    sub_r = gs[0, 1].subgridspec(2, 1, height_ratios=[0.9, 1.3])
    ax_h = fig.add_subplot(sub_r[0])
    pts_d = pts.dropna(subset=["year"])
    decades = ((pts_d.year // 10) * 10).astype(int)
    counts = decades.value_counts().sort_index()
    ax_h.bar(counts.index.astype(str), counts.values, color="#2a9d8f",
             width=0.8)
    ax_h.tick_params(labelsize=6, axis="x", rotation=60)
    ax_h.set_ylabel("records", fontsize=6.5)
    ax_h.set_title("B · records per decade — point counts are evidence "
                   "density, NOT mapped extent (points ≠ area)", fontsize=7.5,
                   color=P7.C_TEXT)

    ax_s = fig.add_subplot(sub_r[1])
    ax_s.axis("off")
    basis = rec["basis"]
    est = rec["establishment"]
    summary = (
        f"REPRESENTATION SUMMARY\n"
        f"• records (kept_primary, S. alterniflora): "
        f"{rec['n_kept_primary_target']} global; native US Atlantic/Gulf "
        f"subset {rec['n_native_atlantic']} "
        f"(US east of −100°: {rec['n_us_east']}; Canadian east coast: "
        f"{rec['n_ca_east']}).\n"
        f"• basis: " + ", ".join(f"{k} {v}" for k, v in basis.items()) +
        "\n• establishmentMeans usable on only "
        f"{sum(v for k, v in est.items() if k != 'unlabelled')} records — "
        "GBIF nativity labels remain unusable as a nativity reference "
        "(Phase V §5).\n"
        f"• provenance: deduplicated GBIF/iNat/OBIS/EDI/Dryad/Zenodo "
        f"species-evidence set (GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv; "
        f"top sources: " + ", ".join(
            f"{k} {v}" for k, v in list(rec["source_platform"].items())[:3]) +
        ").\n"
        "• semantics: PRESENCE-ONLY occurrence evidence — never pixel or "
        "segmentation labels; species concepts never merged (S. foliosa/"
        "anglica/maritima/townsendii excluded here).\n"
        "• zero records of the target species exist for CHINA in this set — "
        "all China evidence lives in the separate STAGE_D SILVER namespace.")
    ax_s.text(0, 1.0,
              "\n".join(textwrap.fill(line, width=62)
                        for line in summary.split("\n")),
              fontsize=6.2, va="top", color="#3d4c55",
              bbox=dict(fc="#f5f8fa", ec="#4a7a8c", lw=0.8, pad=4))
    ax_s.text(0, 0.34,
              "\n".join(textwrap.fill(line, width=64) for line in [
                  "GEOGRAPHIC CONFIDENCE: OCCURRENCE CONTEXT ONLY — no model",
                  "prediction, no reference product, no confirmed area.",
                  "Records are sampling-effort-biased (2020s dominate) and",
                  "coordinate uncertainty varies by record."]),
              fontsize=6.2, va="top", color="#6b4b3a",
              bbox=dict(fc="white", ec=MGMT_GOLD, lw=0.8, pad=3))
    fig.text(0.5, 0.115,
             "PRESENCE-ONLY OCCURRENCE EVIDENCE — NEVER PIXEL LABELS · "
             "OCCURRENCE RECORDS ≠ MAPPED EXTENT · native-range context for "
             "the model target species; no on-disk 10 m imagery for these "
             "coasts → no prediction layer exists and none is implied.",
             ha="center", fontsize=6.4, weight="bold", color="#b04a3a")
    fig.text(0.5, 0.05, FOOTER, ha="center", fontsize=6.0, color="#6b4b3a",
             style="italic", wrap=True)
    fig.text(0.5, 0.008,
             f"Source: {SPECIES_CSV.name} (metadata-level re-count "
             f"{utcnow()[:10]}; Phase V P6.3 semantics unchanged) · basemap: "
             f"Natural Earth 10 m admin-0 + 50 m admin-1/coastline (local, no "
             f"download) · render run_phase8_atlas.py · commit {git_commit()}",
             ha="center", fontsize=5.0, color="#55636b")
    out = OUT / "ATLAS_VIII_NATIVE_US_ATLANTIC_PRESENCE.png"
    size = save_small(fig, out, dpi=150)
    print(f"  -> {out.name} ({size/1024:.0f} KiB)")
    return out


# ---------------- panel index + manifest -------------------------------------

def layer_ledger_region():
    return ("satellite observation coverage; reference product "
            "(CMSA_2020); model prediction (V5+PC_C5 dual); model "
            "uncertainty (dual-checkpoint disagreement); Natural Earth "
            "basemap/admin boundaries; scale bar; north arrow; legend; "
            "confidence qualification")


def write_panel_index(rows: list[dict]) -> Path:
    cols = ["region", "file", "layers_included", "obs_dates",
            "uncertainty_source", "confidence_qualification"]
    path = OUT / "ATLAS_PANEL_INDEX.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            clean = {c: " ".join(str(r.get(c, "")).split())
                     for c in cols}
            w.writerow(clean)
    print("panel index:", path)
    return path


def write_manifest(regions, cases, sfbay_entry, atl, panel_rows, led) -> Path:
    doc = {
        "stage": "phase8_spartina_atlas_viii",
        "generated_utc": utcnow(),
        "git_branch": "reboot/spartina-earth-m2-7-repair",
        "git_commit": git_commit(),
        "extends": "atlas_phase_vi (Phase VI atlas extended, not redone)",
        "confirmatory_ledger_gate": {
            "path": str(LEDGER_PATH.relative_to(REPO)),
            "status_checked": led["status"],
            "n_forbidden_units": len(P6.EVAL_IDS),
            "rule": "atlas script refuses to run unless the confirmatory "
                    "cohort is CONSUMED_CONFIRMATORY; stage_d_eval HARD "
                    "GUARD asserted before every inference call; no label "
                    "read on the 26 units.",
        },
        "checkpoints_used": {
            "primary_phase5_frozen": {
                "run_id": "B_unet_k200_clu_s7_20261207",
                "val_thr_frozen": float(
                    json.load(open(P6.CKPT_V5 / "metrics.json"))
                    ["val_thr_frozen"])},
            "secondary_phase6_validated": {
                "run_id": "PC_C5_k100_s42",
                "val_thr_frozen": float(
                    json.load(open(P6.CKPT_C5 / "metrics.json"))
                    ["val_thr_frozen"])},
            "note": "FROZEN Phase V/VI checkpoints reused through the "
                    "existing Phase VI atlas machinery (deterministic CPU "
                    "inference); no new checkpoints, no retraining.",
        },
        "confirmatory_context": {
            "pooled_iou_thr040": POOLED_IOU,
            "ci95": POOLED_CI,
            "exploratory_holdout_iou": EXPLORATORY_IOU,
            "province_iou": PROV_IOU,
            "segment_iou": SEG_IOU,
            "source": "CONFIRMATORY_EVALUATION_RESULTS.json (published "
                      "evidence — cohort not re-read)",
        },
        "regions": [{
            "region_key": D["sel"]["region_key"],
            "province": D["sel"]["province"],
            "cell_id": D["sel"]["cell_id"],
            "product_id": D["sel"]["product_id"],
            "coastal_segment": D["sel"]["coastal_segment"],
            "obs_date": D["obs_date"],
            "pred_km2_v5": round(D["pred_v5_km2"], 4),
            "pred_km2_pc_c5": round(D["pred_c5_km2"], 4),
            "cmsa_km2_eval": round(D["cmsa_km2_eval"], 4),
            "geodata_km2_eval": round(D["geodata_km2_eval"], 4),
            "valid_frac": round(D["cov_frac"], 4),
            "dual_disagreement_mean": D["dis_mean"],
            "dual_disagreement_gt05_frac": D["dis_frac"],
            "confidence_qualification": confidence_qualification(
                D["sel"]["region_key"], D["sel"]["province"],
                D["sel"]["coastal_segment"]),
            "figure": f"ATLAS_VIII_REGION_{D['sel']['region_key']}.png",
        } for D in regions],
        "management_cases": [{
            "cell_id": c["cell_id"], "event": c["event"],
            "reference_cmsa_2020_km2": c["ref_cmsa_2020_km2"],
            "series": c["rows"],
            "causality_annotation": "UNCONTROLLED BEFORE–AFTER — no "
                                    "management causality inferable; "
                                    "confirmed facts are ONLY the "
                                    "G1-VERIFIED document figures.",
            "figure": f"ATLAS_VIII_CASE_"
                      f"{c['cell_id'].removeprefix('CNA10K-')}_{c['event']}"
                      f".png",
        } for c in cases],
        "sfbay_data_bound": sfbay_entry,
        "sfbay_l89_patch_plan": SFBAY_PATCH_PLAN,
        "native_us_atlantic": {k: v for k, v in atl.items() if k != "points"},
        "panel_index": panel_rows,
        "caveats": {
            "prediction_semantics":
                "Model-predicted S. alterniflora probability/extent "
                "(CMSA_2020-trained, frozen thresholds) — NOT species "
                "ground truth, NOT confirmed area. " + BADGE + " applies to "
                "every prediction layer.",
            "missing_observation":
                "Missing observation ≠ species absence (grey = "
                "NO_VALID_OBSERVATION, not zero).",
            "management_area_semantics":
                "Never publish unverified predicted area as confirmed "
                "Spartina area: predicted km² are model outputs at frozen "
                "thresholds; confirmed management facts are only the "
                "G1-VERIFIED approved/reported document figures "
                "(沪绿容〔2024〕149号 M3 Chongming 4,408 ha; 沪绿容〔2024〕117号 "
                "M4 Jiuduansha 7,161 ha).",
            "management_cases_causality":
                "UNCONTROLLED BEFORE–AFTER — no management causality "
                "inferable; predicted-extent change is treatment- AND "
                "phenology/tide/coverage-confounded (C00156 2025 "
                "valid_frac 0.22; M3 2024 obs physically PREcedes the "
                "2024-12 treatment start; M4 2024 obs is MID-treatment).",
            "confirmatory_qualification":
                CONF_BASE + " Per-region qualifications on panels are "
                "descriptive re-analysis of published results only; the "
                "confirmatory cohort is never re-read.",
            "international":
                "exploratory zero-shot transfer only (see Phase VI for the "
                "US_PACIFIC San Diego cells); presence-only points are not "
                "segmentation labels; no international reference rasters "
                "exist.",
            "sfbay":
                "SF Bay is DATA_BOUND for 10 m inference; Landsat 30 m "
                "stats and ISP program attributes only — NO 10 m claims; "
                "L8/9 extension is a patch plan, NOT executed.",
            "native_us_atlantic":
                "Presence-only occurrence context (species-specific "
                "S. alterniflora); points ≠ mapped extent; sampling-effort "
                "bias (2020s dominate); no model prediction, no reference "
                "product, no confirmed area.",
        },
    }
    path = OUT / "REGIONAL_PREDICTION_MANIFEST_VIII.json"
    json.dump(doc, open(path, "w"), indent=1, ensure_ascii=False)
    print("manifest:", path)
    return path


# ---------------- main --------------------------------------------------------

def main():
    led = check_confirmatory_ledger()
    print(f"[VIII] confirmatory ledger gate OK "
          f"(status={led['status']}, {len(P6.EVAL_IDS)} eval units guarded)")

    print("[VIII] reproducing normalization for BOTH frozen checkpoints "
          "(Phase VI machinery) ...")
    stats_v5, _ = P6.reproduce_train_stats(P6.CKPT_V5)
    stats_c5, _ = P6.reproduce_train_stats(P6.CKPT_C5)
    print("[VIII] loading frozen checkpoints (CPU) ...")
    v5 = P6.load_v5_model()
    c5 = P6.load_c5_model()

    panel_rows = []

    print("[VIII] region selection (Phase VI deterministic rule) ...")
    sel_list = P6.select_region_cells()
    regions = []
    for sel in sel_list:
        D = region_data(sel, v5, c5, stats_v5, stats_c5)
        fig_path = render_region_viii(D)
        regions.append(D)
        qual = confidence_qualification(sel["region_key"], sel["province"],
                                        sel["coastal_segment"])
        panel_rows.append({
            "region": f"{sel['province']} ({sel['region_key']})",
            "file": fig_path.name,
            "layers_included": layer_ledger_region(),
            "obs_dates": D["obs_date"],
            "uncertainty_source": "dual-checkpoint disagreement "
                                  "|P(V5)-P(PC_C5)| (frozen Phase V/VI "
                                  "checkpoints)",
            "confidence_qualification": qual,
        })

    print("[VIII] management cases (M3 Chongming, M4 Jiuduansha) ...")
    timeline = P6.g2_verified_timeline()
    cases = []
    for cell, ev in [(c, "M3") for c in P6.M3_CELLS] + \
            [(c, "M4") for c in P6.M4_CELLS]:
        case = P6.management_case_vi(cell, ev, v5, c5, stats_v5, stats_c5)
        fig_path = render_case_viii(case, timeline)
        cases.append(case)
        stages = "; ".join(f"{r['stage']} obs {r['obs_date']}" for r in
                           case["rows"])
        panel_rows.append({
            "region": ("Chongming M3" if ev == "M3" else "Jiuduansha M4") +
                      f" ({cell.removeprefix('CNA10K-')})",
            "file": fig_path.name,
            "layers_included": "satellite observation coverage (per stage); "
                               "model prediction (V5+PC_C5 per stage); model "
                               "uncertainty; confirmed management evidence "
                               "(G1-VERIFIED documents, gold box); "
                               "trajectory table; Natural Earth basemap; "
                               "scale bar; north arrow",
            "obs_dates": stages,
            "uncertainty_source": "dual-checkpoint disagreement per stage + "
                                  "per-stage valid_frac in trajectory table",
            "confidence_qualification": "Shanghai province not in "
                                        "confirmatory cohort; UNCONTROLLED "
                                        "BEFORE-AFTER — no management "
                                        "causality inferable; confirmed "
                                        "facts = G1-VERIFIED document "
                                        "figures only",
        })

    print("[VIII] San Francisco Bay DATA_BOUND + L8/9 patch plan ...")
    sfbay_entry = P6.sfbay_data_bound_entry()
    sfbay_path = render_sfbay_viii(sfbay_entry)
    panel_rows.append({
        "region": "San Francisco Bay (DATA_BOUND)",
        "file": sfbay_path.name,
        "layers_included": "ISP reporting regions (program peak-year "
                           "attribute); SF Bay bbox; Landsat 5/7 2004-2009 "
                           "trajectory inset; L8/9 extension patch-plan text; "
                           "Natural Earth basemap; scale bar; north arrow — "
                           "NO model prediction / NO reference / NO "
                           "uncertainty layer (none exists)",
        "obs_dates": "Landsat 5/7 growing-season composites 2004-2009 "
                     "(30 m); ISP 2025 layer attributes",
        "uncertainty_source": "NONE — DATA_BOUND_NO_10M_INFERENCE; "
                              "trajectory is program-region vegetation-proxy "
                              "context, not model output",
        "confidence_qualification": "NO model inference (no on-disk 10 m S2 "
                                    "product); L8/9 extension = patch plan "
                                    "only, NOT executed",
    })

    print("[VIII] native US Atlantic occurrence panel ...")
    atl = native_atlantic_data()
    atl_path = render_native_atlantic_viii(atl)
    panel_rows.append({
        "region": "Native US Atlantic S. alterniflora (NEW in Phase VIII)",
        "file": atl_path.name,
        "layers_included": "presence-only occurrence points (species-"
                           "specific, era-coloured); NE 10 m admin-0 + 50 m "
                           "admin-1/coastline basemap; decade histogram; "
                           "representation summary; scale bar; north arrow — "
                           "NO model prediction / NO reference product",
        "obs_dates": f"{atl['year_min']}-{atl['year_max']} "
                     f"(n={atl['n_native_atlantic']}: US east "
                     f"{atl['n_us_east']} + CA east {atl['n_ca_east']})",
        "uncertainty_source": "NONE — presence-only occurrence evidence "
                              "(coord_unc_m varies by record; sampling-effort "
                              "bias visible in decade histogram)",
        "confidence_qualification": "OCCURRENCE CONTEXT ONLY — points ≠ "
                                    "mapped extent; no on-disk imagery → no "
                                    "prediction layer exists or implied",
    })

    write_panel_index(panel_rows)
    write_manifest(regions, cases, sfbay_entry, atl, panel_rows, led)
    print(f"[VIII] DONE — {len(panel_rows)} panels indexed in {OUT}")


if __name__ == "__main__":
    main()