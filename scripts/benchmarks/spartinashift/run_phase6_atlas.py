#!/usr/bin/env python3
"""Phase VI — Spartina Atlas VI: updated regional maps, 9 regions, DUAL-checkpoint
uncertainty. Extends (does not redo) the Phase V atlas
(scripts/benchmarks/spartinashift/run_phase5_p7_atlas.py — its loaders and
cartography are imported and reused, not forked).

Regions (owner mandate):
  Jiangsu, Shanghai (Yangtze estuary), Zhejiang (NEW in Phase VI), Fujian,
  Guangdong, Guangxi, Chongming (M3), Jiuduansha (M4), San Francisco Bay.

Checkpoints (exactly 2, stated in the manifest):
  1. Phase V FROZEN, preregistered CONFIRMATORY:
     work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s7_20261207/ckpt.pt
     (sha256 50c18825…; val_thr_frozen from its metrics.json). USED ONLY on
     training-cohort / exploratory cells; an explicit GUARD raises if any
     inference cell is one of the 26 stage_d_eval units.
  2. Phase VI VALIDATED:
     work/experiments_phase3/p6_prototype_c/PC_C5_k100_s42/ckpt.pt
     (C5 family mean pooled holdout IoU 0.0570 across the pre-registered
     5-seed stage-2 replication; best small-patch recall vs U-Net;
     val_thr_frozen from its metrics.json). Construction/normalization
     reproduced from PC_C5 config.json via the run_phase6_prototype_c
     build_model("C5") path.

Normalization: per-checkpoint train-pool band statistics REPRODUCED through
the exact run_phase5_b_scaling code path (selection -> items -> dataset
checksum verified against the run config) — never loaded from unverified
caches. Inference grid: frozen 30 m analysis grid (dataset.ANALYSIS_M);
10 m products aggregated DOWN, never upsampled.

San Francisco Bay: NO on-disk 10 m S2 product covers the SF Bay bbox —
recorded DATA_BOUND in the manifest. The two on-disk US_PACIFIC intl_h cells
(IH10K-Z11N-*, San Diego County estuaries) are rendered as the nearest
available US_PACIFIC zero-shot inference cells (clearly labelled NOT SF Bay,
presence-only GBIF overlays); SF Bay context uses Landsat 30 m statistics
from the Phase VI P6.4 case (ISP reporting regions + Landsat trajectory
CSVs) — NO 10 m claims.

CPU-only inference. Outputs (benchmarks/spartinashift/v1_benchmark/phase2/
atlas_phase_vi/): ATLAS_<REGION>_<YYYYMM>_P*.png, ATLAS_REGION_*_PANELS.png,
ATLAS_CASE_*_PANELS.png, ATLAS_USPACIFIC_*_PANELS.png,
ATLAS_SFBAY_CONTEXT_DATA_BOUND.png, REGIONAL_PREDICTION_MANIFEST_VI.json,
ATLAS_VI_UNCERTAINTY_REPORT.md.
"""
from __future__ import annotations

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
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as TF  # noqa: E402
import geopandas as gpd  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from scipy import ndimage  # noqa: E402

import dataset as ds  # noqa: E402
import run_phase5_b_scaling as bsc  # noqa: E402
import run_phase5_p7_atlas as P7  # noqa: E402  (REUSED Phase V machinery)

OUT = REPO / "benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_vi"
OUT.mkdir(parents=True, exist_ok=True)

CKPT_V5 = bsc.EXP / "B_unet_k200_clu_s7_20261207"          # Phase V frozen
CKPT_C5 = REPO / "work/experiments_phase3/p6_prototype_c/PC_C5_k100_s42"
DEVICE = "cpu"
PX_KM2 = (ds.ANALYSIS_M ** 2) / 1e6

QUEUE = bsc.load_queue()
EVAL_IDS = {u["cell_id"] for u in QUEUE["stage_d_eval_excluded"]["units"]}
G2_CELL_IDS = P7.G2_CELL_IDS
REGION_KEY_BY_SEGMENT = bsc.REGION_BY_SEGMENT

REGION_PROVINCES_VI = [
    ("JIANGSU", "Jiangsu", "Jiangsu central coast"),
    ("SHANGHAI", "Shanghai", "Yangtze estuary (Chongming/Jiuduansha)"),
    ("ZHEJIANG", "Zhejiang", "Zhejiang coast (NEW in Phase VI)"),
    ("FUJIAN", "Fujian", "Fujian estuary/bay coast"),
    ("GUANGDONG", "Guangdong", "Pearl estuary / Guangdong coast"),
    ("GUANGXI", "Guangxi", "Beibu Gulf (Guangxi) coast"),
]
M3_CELLS = ["CNA10K-R00348-C00155", "CNA10K-R00348-C00156"]
M4_CELLS = ["CNA10K-R00342-C00158"]

G2_PLAN = REPO / "datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json"
ISP_SFBAY_GJ = REPO / ("work/external/international_species/governance/"
                       "isp_sfbay/PublicWebMap2025Layers_layer10_"
                       "ReportingRegions25_publicvwebmap.geojson")
SFBAY_BBOX = [-122.65, 37.15, -121.60, 38.35]  # Phase VI P6.4 case bbox
SFBAY_CSVS = {
    "trajectory_regions": REPO / ("benchmarks/spartinashift/v1_benchmark/"
                                  "phase2/PHASE_VI_INTL_SFBAY_LANDSAT_"
                                  "TRAJECTORY_REGIONS.csv"),
    "trajectory_subareas": REPO / ("benchmarks/spartinashift/v1_benchmark/"
                                   "phase2/PHASE_VI_INTL_SFBAY_LANDSAT_"
                                   "TRAJECTORY_SUBAREAS.csv"),
    "scene_counts": REPO / ("benchmarks/spartinashift/v1_benchmark/phase2/"
                            "PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv"),
}

CAVEAT_PRED = ("Model-predicted S. alterniflora probability/extent "
               "(CMSA_2020-trained) — NOT species ground truth.")
CAVEAT_NOOBS = ("Missing observation ≠ species absence (grey = "
                "NO_VALID_OBSERVATION, not zero).")
CAVEAT_MGMT = ("Treatment areas ≠ vegetation distribution: management-case "
               "extent changes are confounded with phenology/tide and are "
               "NOT confirmed species-area changes.")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def guard_eval(cell_id: str, where: str = "") -> None:
    """HARD GUARD: the preregistered confirmatory checkpoint must never run
    on a stage_d_eval unit."""
    if cell_id in EVAL_IDS:
        raise RuntimeError(
            f"stage_d_eval guard tripped: {cell_id} is one of the 26 "
            f"stage_d_eval units ({where}) — confirmatory checkpoint must "
            "never be applied to eval units")


# ---------------- checkpoints + normalization -----------------------------

def _torch_load_state(ckpt: Path):
    try:
        return torch.load(ckpt, map_location="cpu", weights_only=True)
    except TypeError:
        return torch.load(ckpt, map_location="cpu")


def reproduce_train_stats(ckpt_dir: Path) -> tuple[dict, dict]:
    """Recompute the train-pool band statistics through the exact P2-B code
    path for ANY frozen run; cache reuse only when the recomputed dataset
    checksum matches the cached provenance."""
    cfg = json.load(open(ckpt_dir / "config.json"))
    run_id = cfg["run_id"]
    cache = OUT / f"NORM_STATS_{run_id}.json"
    spec = {"mode": cfg["mode"], "k": cfg["k"], "seed": cfg["seed"]}
    units = bsc.select_units(QUEUE, spec)
    items = bsc.build_items(units)
    d_ck = bsc.dataset_checksum_b(items)
    provenance = {
        "run_id": run_id,
        "selection": {"mode": spec["mode"], "k": spec["k"], "seed": spec["seed"]},
        "dataset_checksum_recomputed": d_ck,
        "dataset_checksum_in_config": cfg.get("dataset_checksum"),
        "dataset_checksum_match": d_ck == cfg.get("dataset_checksum"),
        "n_items": len(items),
        "recipe": "compute_band_statistics over usable train items "
                  "(run_phase5_b_scaling.deep_train convention)",
    }
    if cache.exists():
        doc = json.load(open(cache))
        if doc["provenance"]["dataset_checksum_recomputed"] == d_ck and \
                doc["provenance"]["dataset_checksum_match"]:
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
    print(f"[{run_id}] reproduced train stats over {len(samples)} usable "
          f"items (skipped {len(skipped)} empty)")
    json.dump({"stats": stats, "provenance": {**provenance,
               "n_usable_samples": len(samples), "generated_utc": utcnow()}},
              open(cache, "w"), indent=1)
    return stats, provenance


def load_v5_model() -> tuple:
    """Phase V frozen confirmatory U-Net (smp.Unet resnet18, k200 clu s7)."""
    met = json.load(open(CKPT_V5 / "metrics.json"))
    thr = float(met["val_thr_frozen"])
    model = P7.load_model(CKPT_V5)
    return model, thr, {"kind": "unet_resnet18_k200", "pad_hw": None}


def load_c5_model() -> tuple:
    """Phase VI validated PC_C5 via the exact run_phase6_prototype_c path."""
    from run_phase6_prototype_c import build_model
    cfg = json.load(open(CKPT_C5 / "config.json"))
    met = json.load(open(CKPT_C5 / "metrics.json"))
    assert cfg["config"] == "C5" and cfg["k"] == 100 and cfg["seed"] == 42
    torch.manual_seed(cfg["seed"])
    model = build_model("C5", 4, cfg["seed"])
    sd = _torch_load_state(CKPT_C5 / "ckpt.pt")
    model.load_state_dict(sd["state_dict"] if "state_dict" in sd else sd,
                          strict=True)
    model.eval()
    return model, float(met["val_thr_frozen"]), {
        "kind": "PC_C5_light_hybrid", "pad_hw": met.get("pad_hw"),
        "n_params": met.get("n_params")}


def predict_prob_gen(bands: np.ndarray, valid: np.ndarray, band_names,
                     model, stats, pad_hw=None) -> np.ndarray:
    """Generic inference: per-checkpoint train-stats normalization, reflect
    pad to /32 (PC runs pad to max(shape, pad_hw) as in their predict_fn),
    sigmoid, crop, invalid -> NaN. Mirrors run_phase5_b_scaling.deep_predict
    and run_phase6_prototype_c predict_fn."""
    x = bands.copy()
    for i, name in enumerate(band_names):
        st = stats[name]
        m = np.isfinite(x[i])
        x[i][m] = (x[i][m] - st["mean"]) / st["std"]
    x = np.nan_to_num(x.astype(np.float32), nan=0.0)
    h_min = max(x.shape[1], pad_hw[0]) if pad_hw else x.shape[1]
    w_min = max(x.shape[2], pad_hw[1]) if pad_hw else x.shape[2]
    h = ((h_min + 31) // 32) * 32
    w = ((w_min + 31) // 32) * 32
    xt = TF.pad(torch.from_numpy(x.copy()),
                (0, w - x.shape[2], 0, h - x.shape[1]), mode="reflect")
    with torch.no_grad():
        out = model(xt[None].to(DEVICE))
        logits = out[0] if isinstance(out, tuple) else out
    logits = logits.squeeze(1)
    prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
        :bands.shape[1], :bands.shape[2]].astype(np.float32)
    prob[~valid] = np.nan
    return prob


# ---------------- region selection ------------------------------------------

def select_region_cells() -> list[dict]:
    """Phase V deterministic rule, Phase VI province list + eval guard:
    per province the dev unit with the largest CMSA_2020 positive area among
    units having BOTH label supports on disk and >=1 on-disk QA-passed S2
    product; G2 management cells and stage_d_eval units excluded."""
    chosen = []
    for key, prov, label in REGION_PROVINCES_VI:
        best = None
        for u in QUEUE["dev_queue"]:
            if u["province"] != prov or u["cell_id"] in G2_CELL_IDS:
                continue
            guard_eval(u["cell_id"], f"region selection {key}")
            lab_dir = P7.label_dir_of(u["cell_id"])
            if not (lab_dir / "CMSA_2020_30m.tif").exists() or \
               not (lab_dir / "GEODATA_2020_30m.tif").exists():
                continue
            s2 = [p["product_id"] for p in u["products"]
                  if p["sensor"] == "sentinel2" and p["qa_gate_pass"]
                  and P7._product_on_disk(p["product_id"])]
            if not s2:
                continue
            pos = P7.cmsa_positive_px(lab_dir)
            if pos <= 0:
                continue
            if best is None or pos > best[0]:
                best = (pos, u, s2, lab_dir)
        if best is None:
            print(f"[select] {prov}: NO eligible unit — DATA_BOUND")
            continue
        pos, u, s2, lab_dir = best
        ter = {re.search(r"_S2_\d{4}_([EMLE])$", p).group(1): p for p in s2
               if re.search(r"_S2_\d{4}_([EMLE])$", p)}
        pid = ter.get("MID") or ter.get("LATE") or ter.get("EARLY") or s2[0]
        chosen.append({"region_key": key, "province": prov, "label": label,
                       "cell_id": u["cell_id"], "product_id": pid,
                       "labels_dir": lab_dir, "cmsa_pos_px": int(pos),
                       "coastal_segment": u["coastal_segment"]})
        print(f"[select] {key}: {u['cell_id']} {pid} cmsa_pos_px={pos}")
    return chosen


# ---------------- panel rendering (Phase VI, 10 panels) ---------------------

PANEL_SPECS_VI = [
    ("P1", "TRUECOLOR"), ("P2", "CMSA_REF"), ("P3", "PROB_V5"),
    ("P4", "BINARY_V5"), ("P5", "DUAL_UNCERTAINTY"), ("P6", "REF_DISAGREEMENT"),
    ("P7", "COVERAGE"), ("P8", "ERRORS"), ("P9", "PROB_PC_C5"),
    ("P10", "BINARY_PC_C5"),
]


def render_region_panel(kind, fig, ax, D, sel):
    extent, H, W = D["extent"], D["H"], D["W"]
    s = D["sample"]
    P7.setup_map_ax(ax, extent)
    if kind == "P1":
        ax.imshow(D["tc"], extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.obs_stamp(ax, D["obs_date"])
        ax.set_title("P1 · satellite observation — Sentinel-2 true colour "
                     "(B4/B3/B2)", fontsize=7, color=P7.C_TEXT)
        P7.add_north_arrow(ax)
        P7.add_scalebar(ax, 2.0, D["ref_lat"])
        P7.add_inset(fig, extent)
    elif kind == "P2":
        img = np.zeros((H, W, 4), dtype=np.float32)
        img[s.label == 1] = (*mcolors.to_rgb(P7.SPARTINA_C), 0.85)
        img[s.label == 0] = (*mcolors.to_rgb("#f2e9c9"), 0.30)
        img[s.label == 255] = (*mcolors.to_rgb(P7.NOOBS_GREY), 0.40)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.legend_north(ax, [
            Patch(fc=P7.SPARTINA_C, label="CMSA_2020 positive (reference "
                  "product, RS-derived)"),
            Patch(fc="#f2e9c9", label="background (weak)"),
            Patch(fc=P7.NOOBS_GREY, label="no label / unknown")])
        ax.set_title("P2 · reference product — CMSA_2020 (silver, "
                     "RS-derived; not ground truth)", fontsize=7,
                     color=P7.C_TEXT)
    elif kind == "P3":
        pm = np.ma.masked_where(~s.valid, D["p_v5"])
        im = ax.imshow(pm, extent=extent, origin="upper", cmap="viridis",
                       vmin=0, vmax=1, zorder=4, interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=5)
        cb.set_label("P(S. alterniflora)", fontsize=5.5)
        ax.set_title(f"P3 · model prediction probability (V5 frozen "
                     f"B_unet_k200_clu_s7 @thr {D['thr_v5']:.2f})",
                     fontsize=7, color=P7.C_TEXT)
    elif kind == "P4":
        ax.imshow(rgba := P7.rgba_layer((H, W), P7.SPARTINA_C, D["b_v5"], 0.9),
                  extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.legend_north(ax, [Patch(fc=P7.SPARTINA_C, label=
                    f"V5 predicted @thr={D['thr_v5']:.2f} "
                    f"({D['pred_v5_km2']:.2f} km²)")])
        ax.set_title(f"P4 · model prediction binary (V5) "
                     f"({D['pred_v5_km2']:.2f} km²)", fontsize=7,
                     color=P7.C_TEXT)
    elif kind == "P5":
        um = np.ma.masked_where(~s.valid, D["unc"])
        im = ax.imshow(um, extent=extent, origin="upper", cmap="magma",
                       vmin=0, vmax=1, zorder=4, interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=5)
        cb.set_label("|P(V5) − P(PC_C5)|", fontsize=5.5)
        ax.set_title(f"P5 · model uncertainty — dual-checkpoint disagreement "
                     f"(>0.5: {100 * D['dis_frac']:.1f}% of valid px)",
                     fontsize=7, color=P7.C_TEXT)
    elif kind == "P6":
        img = np.zeros((H, W, 4), dtype=np.float32)
        g2s = D["geodata"]
        both = s.eval_mask & g2s.eval_mask
        img[both & (s.label == 1) & (g2s.label == 1)] = \
            (*mcolors.to_rgb("#2a9d8f"), 0.9)
        img[both & (s.label == 1) & (g2s.label != 1)] = \
            (*mcolors.to_rgb(P7.FP_C), 0.9)
        img[both & (s.label != 1) & (g2s.label == 1)] = \
            (*mcolors.to_rgb(P7.FN_C), 0.9)
        img[both & (s.label == 0) & (g2s.label == 0)] = \
            (*mcolors.to_rgb("#e8e3d1"), 0.35)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.legend_north(ax, [Patch(fc="#2a9d8f", label="both positive"),
                             Patch(fc=P7.FP_C, label="CMSA_2020 only"),
                             Patch(fc=P7.FN_C, label="GEODATA_2020 only"),
                             Patch(fc="#e8e3d1", label="both background")])
        ax.set_title("P6 · source disagreement — CMSA_2020 vs GEODATA_2020 "
                     "(two reference products)", fontsize=7, color=P7.C_TEXT)
    elif kind == "P7":
        img = np.zeros((H, W, 4), dtype=np.float32)
        img[s.valid] = (*mcolors.to_rgb("#cfe3ef"), 1.0)
        img[s.eval_mask] = (*mcolors.to_rgb("#7fb2c9"), 1.0)
        ax.imshow(img, extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.legend_north(ax, [Patch(fc="#cfe3ef", label="S2 observed (valid)"),
                             Patch(fc="#7fb2c9", label="label-evaluable (CMSA)"),
                             Patch(fc=P7.NOOBS_GREY,
                                   label="NO_VALID_OBSERVATION")])
        ax.set_title(f"P7 · valid observation coverage "
                     f"({100 * D['cov_frac']:.1f}% valid)", fontsize=7,
                     color=P7.C_TEXT)
    elif kind == "P8":
        ax.imshow(D["tc"], extent=extent, origin="upper", zorder=3,
                  interpolation="nearest")
        for mask, kind_lbl, color in (
                (D["is_fp"], "FP", P7.FP_C), (D["is_fn"], "FN", P7.FN_C)):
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
        P7.legend_north(ax, [Patch(fc=P7.FP_C, label="FP: model-only"),
                             Patch(fc=P7.FN_C, label="FN: reference-only")])
        ax.set_title("P8 · largest prediction-vs-reference errors (V5; valid, "
                     "labelled px)", fontsize=7, color=P7.C_TEXT)
    elif kind == "P9":
        pm = np.ma.masked_where(~s.valid, D["p_c5"])
        im = ax.imshow(pm, extent=extent, origin="upper", cmap="viridis",
                       vmin=0, vmax=1, zorder=4, interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=5)
        cb.set_label("P(S. alterniflora)", fontsize=5.5)
        ax.set_title(f"P9 · model prediction probability (Phase VI PC_C5 "
                     f"@thr {D['thr_c5']:.2f})", fontsize=7, color=P7.C_TEXT)
    elif kind == "P10":
        ax.imshow(P7.rgba_layer((H, W), "#e0801f", D["b_c5"], 0.9),
                  extent=extent, origin="upper", zorder=4,
                  interpolation="nearest")
        P7.legend_north(ax, [Patch(fc="#e0801f", label=
                    f"PC_C5 predicted @thr={D['thr_c5']:.2f} "
                    f"({D['pred_c5_km2']:.2f} km²)")])
        ax.set_title(f"P10 · model prediction binary (Phase VI PC_C5) "
                     f"({D['pred_c5_km2']:.2f} km²)", fontsize=7,
                     color=P7.C_TEXT)
    P7.noobs_overlay(ax, s.valid, extent, H, W)
    if kind != "P1":
        P7.add_scalebar(ax, 2.0, D["ref_lat"])


ATTRIB_VI = ("Source: Sentinel-2 L2A SR (10 m native, aggregated to the 30 m "
             "analysis grid) · labels CMSA_2020/GEODATA_2020 (remote-sensing "
             "derived, not ground truth) · context: Natural Earth 50 m · "
             "checkpoints B_unet_k200_clu_s7_20261207 (Phase V frozen) + "
             "PC_C5_k100_s42 (Phase VI) · inference run_phase6_atlas.py.")


def region_pipeline(sel: dict, v5, c5, stats_v5, stats_c5) -> tuple[dict, dict]:
    (m_v5, thr_v5, meta_v5), (m_c5, thr_c5, meta_c5) = v5, c5
    cell, pid = sel["cell_id"], sel["product_id"]
    guard_eval(cell, f"region inference {sel['region_key']}")
    paths = P7.product_paths(pid)
    region = REGION_KEY_BY_SEGMENT[sel["coastal_segment"]]
    print(f"[region] {sel['region_key']}: {cell} {pid}")
    s = bsc.load_any_sample(cell, pid, "CMSA_2020", region)
    g2s = bsc.load_any_sample(cell, pid, "GEODATA_2020", region)
    grid = P7.grid_for_product(cell, pid)
    ext = P7.grid_bounds_wgs84(grid)
    extent, ref_lat = ext[:4], ext[4]
    H, W = s.label.shape

    p_v5 = predict_prob_gen(s.x, s.valid, s.band_names, m_v5, stats_v5,
                            meta_v5["pad_hw"])
    p_c5 = predict_prob_gen(s.x, s.valid, s.band_names, m_c5, stats_c5,
                            meta_c5["pad_hw"])
    b_v5 = (p_v5 >= thr_v5) & s.valid
    b_c5 = (p_c5 >= thr_c5) & s.valid
    unc = np.abs(p_v5 - p_c5)
    valid_finite = s.valid & np.isfinite(p_v5) & np.isfinite(p_c5)
    dis_frac = float(np.mean((unc > 0.5)[valid_finite])) if valid_finite.any() \
        else 0.0
    geodata_km2 = float(((g2s.label == 1) & s.eval_mask).sum() * PX_KM2)

    D = {
        "sample": s, "geodata": g2s, "extent": extent, "ref_lat": ref_lat,
        "H": H, "W": W, "p_v5": p_v5, "p_c5": p_c5, "b_v5": b_v5,
        "b_c5": b_c5, "unc": unc, "thr_v5": thr_v5, "thr_c5": thr_c5,
        "pred_v5_km2": float(np.nansum(b_v5) * PX_KM2),
        "pred_c5_km2": float(np.nansum(b_c5) * PX_KM2),
        "tc": P7.true_color_rgb(s.x, s.valid),
        "obs_date": P7.obs_date_of_sr(paths["sr"]),
        "cov_frac": float(s.valid.mean()), "dis_frac": dis_frac,
        "is_fp": s.valid & (s.label != 255) & (s.label != 1) & b_v5,
        "is_fn": s.valid & (s.label == 1) & ~b_v5,
    }

    month = P7.obs_month_of_sr(paths["sr"])
    for kind, name in PANEL_SPECS_VI:
        f = plt.figure(figsize=(6.2, 6.0))
        f.subplots_adjust(left=0.03, right=0.97, top=0.92, bottom=0.145)
        ax = f.add_subplot(111)
        render_region_panel(kind, f, ax, D, sel)
        P7.fig_caveat_footer(f, CAVEAT_PRED + " " + CAVEAT_NOOBS)
        out = OUT / f"ATLAS_{sel['region_key']}_{month}_{kind}_{name}.png"
        f.savefig(out, dpi=300, facecolor="white")
        plt.close(f)

    # combined 10-panel figure (2 x 5)
    f = plt.figure(figsize=(23.0, 10.4))
    f.subplots_adjust(left=0.025, right=0.975, top=0.90, bottom=0.095,
                      wspace=0.22, hspace=0.34)
    f.suptitle(
        f"Spartina alterniflora — Phase VI atlas: {sel['province']} "
        f"({sel['label']}) · cell {cell.removeprefix('CNA10K-')} · product "
        f"{pid} · obs {D['obs_date']} · dual-checkpoint inference",
        fontsize=11.5, color=P7.C_TEXT, weight="bold")
    for i, (kind, name) in enumerate(PANEL_SPECS_VI):
        ax = f.add_subplot(2, 5, i + 1)
        render_region_panel(kind, f, ax, D, sel)
    P7.fig_caveat_footer(f, CAVEAT_PRED + " " + CAVEAT_NOOBS + " " +
                         CAVEAT_MGMT)
    combined = OUT / f"ATLAS_REGION_{sel['region_key']}_PANELS.png"
    f.savefig(combined, dpi=300, facecolor="white")
    plt.close(f)

    metrics = {
        "cell_id": cell, "product_id": pid, "region": sel["region_key"],
        "province": sel["province"], "obs_date": D["obs_date"],
        "thr_v5": thr_v5, "thr_pc_c5": thr_c5,
        "pred_km2_v5": round(D["pred_v5_km2"], 4),
        "pred_km2_pc_c5": round(D["pred_c5_km2"], 4),
        "ref_cmsa_km2_grid": round(float((s.label == 1).sum() * PX_KM2), 4),
        "ref_cmsa_km2_eval": round(float(((s.label == 1) & s.eval_mask).sum()
                                         * PX_KM2), 4),
        "ref_geodata_km2_eval": round(geodata_km2, 4),
        "valid_frac": round(D["cov_frac"], 4),
        "dual_disagreement_mean": (float(np.nanmean(unc[s.valid]))
                                   if s.valid.any() else None),
        "dual_disagreement_gt05_frac": dis_frac,
        "margin_stats_v5": P7._margin_stats(p_v5, s.valid),
        "top_errors_v5": P7._top_errors(D["is_fp"], D["is_fn"]),
        "extent_wgs84": [round(v, 5) for v in extent],
    }
    return sel, {"metrics": metrics, "paths": paths}


# ---------------- management cases (confirmed evidence) ---------------------

def g2_verified_timeline() -> dict:
    g = json.load(open(G2_PLAN))
    out = {}
    for e in g["management_events"]:
        out[e["entry_id"]] = {
            "document": e["document"],
            "approval_date": e.get("approval_date"),
            "approved_area_ha_total": e.get("approved_area_ha_total"),
            "verification_status": e.get("verification_status"),
            "treatment_semantics": {
                "M3": "treatment start 2024-12 (REPORTED; 2024 annual target "
                      "missed) — 2024 autumn G2 obs = PRE-treatment",
                "M4": "2024 = herbicide treatment active (REPORTED-PROGRESS "
                      "3,159.48 ha 药剂) — 2024 autumn G2 obs = "
                      "MID-treatment; 2025 = post-treatment",
            }[e["entry_id"]],
        }
    return out


def management_case_vi(cell_id: str, event: str, v5, c5,
                       stats_v5, stats_c5) -> dict:
    (m_v5, thr_v5, meta_v5), (m_c5, thr_c5, meta_c5) = v5, c5
    guard_eval(cell_id, f"management case {event}")
    print(f"[case] {cell_id} ({event})")
    stages = []
    pilot = P7.pd_.pilot_index()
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
    s0 = P7.pd_.load_pilot_sample(cell_id, base_pid, "CMSA_2020",
                                  "East_China_Sea")
    stages.append({"label": "2020 baseline (pilot83)", "product_id": base_pid,
                   "smp": s0, "obs": P7.obs_date_of_sr(
                       P7.product_paths(base_pid)["sr"])})
    g2 = json.load(open(P7.G2_INDEX))
    for year in (2024, 2025):
        cands = sorted(p["product_id"] for p in g2["products"]
                       if p["cell_id"] == cell_id and
                       p["sensor"] == "sentinel2" and p["qa_gate_pass"] and
                       p["year"] == year)
        if not cands:
            print(f"[case] {cell_id}: no G2 {year} product — stage skipped")
            continue
        pid = next((x for x in cands if x.endswith("_M")), None) or \
            next((x for x in cands if x.endswith("_L")), None) or cands[0]
        stages.append({"label": f"{year} (G2, {'MID' if pid.endswith('_M') else 'LATE'})",
                       "product_id": pid,
                       "smp": P7.load_g2_on_pilot_grid(cell_id, pid),
                       "obs": P7.g2_obs_date(pid)})

    rows, panels = [], []
    for st in stages:
        smp = st["smp"]
        if isinstance(smp, dict):
            bands, valid = smp["bands"], smp["valid"]
            names, grid = smp["band_names"], smp["grid"]
        else:
            bands, valid, names = smp.x, smp.valid, smp.band_names
            grid = P7.grid_for_product(cell_id, st["product_id"])
        pv5 = predict_prob_gen(bands, valid, names, m_v5, stats_v5,
                               meta_v5["pad_hw"])
        pc5 = predict_prob_gen(bands, valid, names, m_c5, stats_c5,
                               meta_c5["pad_hw"])
        bv5 = (pv5 >= thr_v5) & valid
        bc5 = (pc5 >= thr_c5) & valid
        unc = np.abs(pv5 - pc5)
        vf = valid & np.isfinite(pv5) & np.isfinite(pc5)
        rows.append({
            "stage": st["label"], "product_id": st["product_id"],
            "obs_date": st["obs"],
            "pred_km2_v5_thr": round(float(np.nansum(bv5) * PX_KM2), 4),
            "pred_km2_pc_c5_thr": round(float(np.nansum(bc5) * PX_KM2), 4),
            "thr_v5": thr_v5, "thr_pc_c5": thr_c5,
            "valid_frac": round(float(valid.mean()), 4),
            "dual_disagreement_mean": (float(np.nanmean(unc[valid]))
                                       if valid.any() else None)})
        ext = P7.grid_bounds_wgs84(grid)
        panels.append({"stage": st, "prob_v5": pv5, "prob_c5": pc5,
                       "binary_v5": bv5, "binary_c5": bc5, "unc": unc,
                       "smp": smp, "extent": ext[:4], "ref_lat": ext[4]})
    s0 = stages[0]["smp"]
    return {"cell_id": cell_id, "event": event, "rows": rows,
            "ref_cmsa_2020_km2": round(float((s0.label == 1).sum() * PX_KM2), 4),
            "panels": panels}


def render_case_figure_vi(case: dict) -> Path:
    cell = case["cell_id"].removeprefix("CNA10K-")
    n = len(case["panels"])
    fig, axes = plt.subplots(n, 5, figsize=(19.5, 4.2 * n))
    axes = np.atleast_2d(axes)
    fig.subplots_adjust(left=0.05, right=0.97, top=0.90, bottom=0.135,
                        wspace=0.28, hspace=0.36)
    ev = case["event"]
    fig.suptitle(
        f"Confirmed management evidence — {cell} · event {ev} — 2020 baseline "
        f"(pilot83) vs G2 2024 vs G2 2025 (dual-checkpoint inference, "
        f"CMSA_2020-trained)", fontsize=10.5, weight="bold", color=P7.C_TEXT)
    cols = ("satellite observation (true colour)",
            "predicted binary — V5 frozen (s7, k200)",
            "predicted binary — Phase VI PC_C5",
            "dual-checkpoint disagreement",
            "CMSA_2020 reference (2020 vintage)")
    for r, p in enumerate(case["panels"]):
        extent = p["extent"]
        smp = p["smp"]
        if isinstance(smp, dict):
            bands, valid = smp["bands"], smp["valid"]
            lab = smp["label"]
        else:
            bands, valid, lab = smp.x, smp.valid, smp.label
        for c in range(5):
            P7.setup_map_ax(axes[r, c], extent)
            P7.add_scalebar(axes[r, c], 2.0, p["ref_lat"])
            if r == 0:
                P7.add_north_arrow(axes[r, c])
        axes[r, 0].imshow(P7.true_color_rgb(bands, valid), extent=extent,
                          origin="upper", zorder=4, interpolation="nearest")
        P7.obs_stamp(axes[r, 0], p["stage"]["obs"])
        axes[r, 0].set_ylabel(
            f"{p['stage']['label']}\n{p['stage']['product_id']}", fontsize=6.5)
        if r == 0:
            for c, t in enumerate(cols):
                axes[r, c].set_title(t, fontsize=7.2, color=P7.C_TEXT)
        axes[r, 1].imshow(P7.rgba_layer(valid.shape, P7.SPARTINA_C,
                                        p["binary_v5"], 0.9),
                          extent=extent, origin="upper", zorder=4,
                          interpolation="nearest")
        axes[r, 1].text(0.02, 0.02,
                        f"{float(np.nansum(p['binary_v5']) * PX_KM2):.2f} km²",
                        transform=axes[r, 1].transAxes, fontsize=6,
                        bbox=dict(fc="white", alpha=0.85, ec="none"))
        axes[r, 2].imshow(P7.rgba_layer(valid.shape, "#e0801f",
                                        p["binary_c5"], 0.9),
                          extent=extent, origin="upper", zorder=4,
                          interpolation="nearest")
        axes[r, 2].text(0.02, 0.02,
                        f"{float(np.nansum(p['binary_c5']) * PX_KM2):.2f} km²",
                        transform=axes[r, 2].transAxes, fontsize=6,
                        bbox=dict(fc="white", alpha=0.85, ec="none"))
        um = np.ma.masked_where(~valid, p["unc"])
        im = axes[r, 3].imshow(um, extent=extent, origin="upper", cmap="magma",
                               vmin=0, vmax=1, zorder=4,
                               interpolation="nearest")
        if r == 0:
            cb = fig.colorbar(im, ax=axes[r, 3], fraction=0.04, pad=0.02)
            cb.ax.tick_params(labelsize=5)
        ref_img = np.zeros(valid.shape + (4,), dtype=np.float32)
        if lab is not None:
            ref_img[lab == 1] = (*mcolors.to_rgb(P7.SPARTINA_C), 0.85)
            ref_img[lab == 0] = (*mcolors.to_rgb("#f2e9c9"), 0.30)
            ref_img[lab == 255] = (*mcolors.to_rgb(P7.NOOBS_GREY), 0.40)
            axes[r, 4].imshow(ref_img, extent=extent, origin="upper",
                              zorder=4, interpolation="nearest")
        if r == n - 1:
            axes[r, 4].legend(handles=[
                Patch(fc=P7.SPARTINA_C, label="CMSA_2020 positive (2020)"),
                Patch(fc=P7.NOOBS_GREY, label="no label")],
                loc="lower right", fontsize=5, framealpha=0.85)
        for c in range(5):
            P7.noobs_overlay(axes[r, c], valid, extent, *valid.shape)
    P7.fig_caveat_footer(
        fig, CAVEAT_MGMT + " Change between dates may be treatment-driven "
        "AND phenology/tide-driven; M3 2024-autumn = PRE-treatment (treatment "
        "started 2024-12); M4 2024-autumn = MID-treatment (herbicide active); "
        "2025 = post-treatment; reference is the 2020-vintage CMSA_2020 — "
        "not contemporaneous. " + CAVEAT_NOOBS)
    out = OUT / f"ATLAS_CASE_{cell}_PANELS.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    return out


# ---------------- international (US_PACIFIC) + SF Bay DATA_BOUND ------------

def uspacific_pipeline(v5, c5, stats_v5, stats_c5) -> list[dict]:
    (m_v5, thr_v5, meta_v5), (m_c5, thr_c5, meta_c5) = v5, c5
    idx = json.load(open(P7.INTL_INDEX))
    plan = json.load(open(P7.INTL_PLAN))
    plan_cells = {c["cell_id"]: c for c in plan["cells"]}
    landed = sorted({p["cell_id"] for p in idx["products"]
                     if p["sensor"] == "sentinel2" and p["qa_gate_pass"] and
                     plan_cells.get(p["cell_id"], {}).get("region")
                     == "US_PACIFIC"})
    out = []
    for cell_id in landed:
        cd = plan_cells[cell_id]
        pids = sorted(p["product_id"] for p in idx["products"]
                      if p["cell_id"] == cell_id and
                      p["sensor"] == "sentinel2" and p["qa_gate_pass"])
        pid = next((x for x in pids if x.endswith("_M")), None) or \
            next((x for x in pids if x.endswith("_L")), None) or pids[0]
        print(f"[uspacific] {cell_id} {pid}")
        smp = P7.load_intl_sample(cd, pid)
        valid = smp["valid"]
        pv5 = predict_prob_gen(smp["bands"], valid, smp["band_names"], m_v5,
                               stats_v5, meta_v5["pad_hw"])
        pc5 = predict_prob_gen(smp["bands"], valid, smp["band_names"], m_c5,
                               stats_c5, meta_c5["pad_hw"])
        bv5 = (pv5 >= thr_v5) & valid
        bc5 = (pc5 >= thr_c5) & valid
        unc = np.abs(pv5 - pc5)
        vf = valid & np.isfinite(pv5) & np.isfinite(pc5)
        pts = P7.intl_points_for_cell(cd)
        ext = P7.grid_bounds_wgs84(smp["grid"])
        rec = {"cell_id": cell_id, "region": cd["region"],
               "region_label": "US_PACIFIC — San Diego County estuaries "
                               "(nearest on-disk US_PACIFIC cells; NOT San "
                               "Francisco Bay — SF Bay itself is DATA_BOUND)",
               "epsg": cd.get("epsg"), "product_id": pid,
               "obs_date": P7.obs_date_of_sr(P7.product_paths(pid)["sr"]),
               "pred_km2_v5": round(float(np.nansum(bv5) * PX_KM2), 4),
               "pred_km2_pc_c5": round(float(np.nansum(bc5) * PX_KM2), 4),
               "thr_v5": thr_v5, "thr_pc_c5": thr_c5,
               "valid_frac": round(float(valid.mean()), 4),
               "n_presence_points": len(pts),
               "presence_points_semantics":
                   "PRESENCE_ONLY_OCCURRENCE_POINTS (GBIF S3 evidence) — "
                   "never pixel or segmentation labels",
               "dual_disagreement_mean": (float(np.nanmean(unc[valid]))
                                          if valid.any() else None),
               "dual_disagreement_gt05_frac": (float(np.mean((unc > 0.5)[vf]))
                                               if vf.any() else 0.0),
               "sample": smp, "prob_v5": pv5, "binary_c5": bc5,
               "unc": unc, "points": pts,
               "extent": ext[:4], "ref_lat": ext[4]}
        render_uspacific_figure(rec)
        out.append(rec)
    return out


def render_uspacific_figure(rec: dict) -> Path:
    cell = rec["cell_id"].removeprefix("IH10K-")
    extent = rec["extent"]
    smp = rec["sample"]
    bands, valid = smp["bands"], smp["valid"]
    H, W = valid.shape
    fig, axes = plt.subplots(1, 4, figsize=(17.0, 4.6))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.80, bottom=0.165,
                        wspace=0.26)
    fig.suptitle(
        f"US_PACIFIC zero-shot (San Diego County estuaries — NOT SF Bay) · "
        f"cell {cell} · UTM EPSG:{rec['epsg']} (shown in WGS84) · obs "
        f"{rec['obs_date']} · dual-checkpoint", fontsize=9, weight="bold",
        color=P7.C_TEXT)
    for c, ax in enumerate(axes):
        P7.setup_map_ax(ax, extent)
        P7.add_scalebar(ax, 2.0, rec["ref_lat"])
        if c == 0:
            P7.add_north_arrow(ax)
    axes[0].imshow(P7.true_color_rgb(bands, valid), extent=extent,
                   origin="upper", zorder=4, interpolation="nearest")
    axes[0].set_title("satellite observation (S2 true colour)", fontsize=7.2,
                      color=P7.C_TEXT)
    P7.obs_stamp(axes[0], rec["obs_date"])
    pm = np.ma.masked_where(~valid, rec["prob_v5"])
    im = axes[1].imshow(pm, extent=extent, origin="upper", cmap="viridis",
                        vmin=0, vmax=1, zorder=4, interpolation="nearest")
    cb = fig.colorbar(im, ax=axes[1], fraction=0.04, pad=0.02)
    cb.ax.tick_params(labelsize=5)
    axes[1].set_title(f"model prediction (V5 frozen @thr "
                      f"{rec['thr_v5']:.2f}, {rec['pred_km2_v5']:.2f} km²)",
                      fontsize=7.2, color=P7.C_TEXT)
    axes[2].imshow(P7.rgba_layer((H, W), "#e0801f", rec["binary_c5"], 0.9),
                   extent=extent, origin="upper", zorder=4,
                   interpolation="nearest")
    axes[2].set_title(f"model prediction (Phase VI PC_C5 @thr "
                      f"{rec['thr_pc_c5']:.2f}, "
                      f"{rec['pred_km2_pc_c5']:.2f} km²)", fontsize=7.2,
                      color=P7.C_TEXT)
    um = np.ma.masked_where(~valid, rec["unc"])
    im2 = axes[3].imshow(um, extent=extent, origin="upper", cmap="magma",
                         vmin=0, vmax=1, zorder=4, interpolation="nearest")
    cb2 = fig.colorbar(im2, ax=axes[3], fraction=0.04, pad=0.02)
    cb2.ax.tick_params(labelsize=5)
    cb2.set_label("|P(V5)−P(C5)|", fontsize=5.5)
    axes[3].set_title("dual-checkpoint disagreement + presence-only points",
                      fontsize=7.2, color=P7.C_TEXT)
    if rec["points"]:
        axes[3].scatter([p["lon"] for p in rec["points"]],
                        [p["lat"] for p in rec["points"]], s=16,
                        facecolors="none", edgecolors="#e07a1f",
                        linewidths=1.0, zorder=8,
                        label=f"presence-only points (n="
                              f"{len(rec['points'])}, GBIF S3)")
        axes[3].legend(loc="lower right", fontsize=5, framealpha=0.85)
    for ax in axes:
        P7.noobs_overlay(ax, valid, extent, H, W)
    P7.fig_caveat_footer(
        fig, "EXPLORATORY ZERO-SHOT transfer: models trained on China coast "
        "2020 (CMSA_2020) only; presence rings are PRESENCE_ONLY occurrence "
        "points, never species-truth labels. NO international reference "
        "rasters exist. " + CAVEAT_NOOBS)
    out = OUT / f"ATLAS_USPACIFIC_{cell}_PANELS.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    return out


def sfbay_data_bound_entry() -> dict:
    """San Francisco Bay: DATA_BOUND for 10 m model inference (no on-disk S2
    sr/valid product over the SF Bay bbox). Attach the real on-disk Phase VI
    P6.4 evidence: ISP reporting-region peak years + Landsat 30 m stats."""
    import csv as _csv
    entry = {
        "region_key": "SAN_FRANCISCO_BAY",
        "status": "DATA_BOUND_NO_10M_INFERENCE",
        "why": ("No Sentinel-2 sr/valid product on disk covers the SF Bay "
                "bbox — no Phase VI 10 m model inference was run for SF Bay; "
                "nothing is fabricated."),
        "bbox_wgs84": SFBAY_BBOX,
        "evidence_on_disk": {},
    }
    counts = list(_csv.DictReader(open(SFBAY_CSVS["scene_counts"])))
    entry["evidence_on_disk"]["landsat_scene_counts"] = {
        "path": str(SFBAY_CSVS["scene_counts"].relative_to(REPO)),
        "n_years": len(counts),
        "years": sorted({r["year"] for r in counts}),
        "platforms": sorted({r["platform"] for r in counts}),
        "note": "Landsat 5/7 Collection-2 L2 metadata availability over the "
                "SF Bay bbox — 30 m Landsat context; NO 10 m claims.",
    }
    traj = list(_csv.DictReader(open(SFBAY_CSVS["trajectory_regions"])))
    peakyears = [r["peakyear"] for r in traj if r.get("peakyear")]
    entry["evidence_on_disk"]["landsat_trajectory_regions"] = {
        "path": str(SFBAY_CSVS["trajectory_regions"].relative_to(REPO)),
        "n_regions": len(traj),
        "peakyear_counts": dict(sorted(
            __import__("collections").Counter(peakyears).items())),
        "semantics": "ISP (portal.spartina.org) program-reported peak-year "
                     "attributes per reporting region — program-derived "
                     "management bookkeeping, NOT imagery-derived and NOT "
                     "species truth.",
    }
    sub = list(_csv.DictReader(open(SFBAY_CSVS["trajectory_subareas"])))
    entry["evidence_on_disk"]["landsat_trajectory_subareas"] = {
        "path": str(SFBAY_CSVS["trajectory_subareas"].relative_to(REPO)),
        "n_subareas": len(sub),
    }
    entry["nearest_on_disk_uspacific_cells"] = [
        "IH10K-Z11N-R00360-C00048", "IH10K-Z11N-R00362-C00047"]
    return entry


def render_sfbay_context_figure(entry: dict, uspacific: list) -> Path:
    """SF Bay DATA_BOUND context: NE 50 m basemap + SF Bay bbox + ISP
    reporting regions coloured by program peak year; annotation states
    DATA_BOUND and no-10 m semantics."""
    extent = (SFBAY_BBOX[0] - 0.25, SFBAY_BBOX[2] + 0.25,
              SFBAY_BBOX[1] - 0.25, SFBAY_BBOX[3] + 0.25)
    fig = plt.figure(figsize=(8.6, 7.6))
    fig.subplots_adjust(left=0.06, right=0.96, top=0.90, bottom=0.16)
    ax = fig.add_subplot(111)
    P7.setup_map_ax(ax, extent)
    P7.add_scalebar(ax, 10.0, 37.7)
    P7.add_north_arrow(ax)
    ax.add_patch(Rectangle((SFBAY_BBOX[0], SFBAY_BBOX[1]),
                           SFBAY_BBOX[2] - SFBAY_BBOX[0],
                           SFBAY_BBOX[3] - SFBAY_BBOX[1], fill=False,
                           ec=P7.FP_C, lw=1.6, ls="--", zorder=9))
    pk_bins = [("<2005", "#f2e9c9"), ("2005-2009", "#f4c95d"),
               ("2010-2014", "#e0801f"), (">=2015", "#b04a3a")]
    # ISP export is a wrapper doc ({"features": [...]}) — parse manually and
    # build the GeoDataFrame from the real geometries/properties.
    doc = json.load(open(ISP_SFBAY_GJ))
    feats = doc.get("features", [])
    from shapely.geometry import shape as shp_shape
    rows, geoms = [], []
    for ft in feats:
        prop = ft.get("properties") or {}
        geoms.append(shp_shape(ft["geometry"]))
        rows.append(prop)
    gj = gpd.GeoDataFrame(rows, geometry=geoms, crs="EPSG:4326")
    peak_field = next((c for c in gj.columns
                       if "peak" in str(c).lower()), None)
    if peak_field:
        def bin_of(v):
            try:
                y = int(v)
            except (TypeError, ValueError):
                return None
            if y < 2005:
                return "<2005"
            if y < 2010:
                return "2005-2009"
            if y < 2015:
                return "2010-2014"
            return ">=2015"
        for label, color in pk_bins:
            sel = gj[gj[peak_field].apply(
                lambda v: bin_of(v) == label if v is not None else False)]
            if len(sel):
                sel.plot(ax=ax, color=color, alpha=0.55, zorder=6)
        handles = [Patch(fc=c, label=f"ISP reported peak year {l}")
                   for l, c in pk_bins]
        ax.legend(handles=handles, loc="lower right", fontsize=6,
                  framealpha=0.9,
                  title=f"peakyear field: {peak_field} (program attribute)",
                  title_fontsize=6)
    ax.text(0.02, 0.97,
            "SAN FRANCISCO BAY — DATA_BOUND: no on-disk 10 m S2 product;\n"
            "no model inference run for SF Bay. Landsat 30 m context only\n"
            "(NO 10 m claims). ISP peak years are program bookkeeping,\n"
            "NOT species truth.",
            transform=ax.transAxes, fontsize=6.4, va="top", color="#6b4b3a",
            bbox=dict(fc="white", ec="#c9a227", alpha=0.9, pad=3), zorder=12)
    obs = f"Landsat 30 m (2004-2020) · ISP reporting regions (2025 layer, n={len(gj)})"
    ax.set_title("San Francisco Bay — Phase VI P6.4 management context "
                 "(DATA_BOUND)", fontsize=9, color=P7.C_TEXT)
    ax.text(0.5, 0.008, obs, transform=fig.transFigure, ha="center",
            fontsize=5.5, color="#55636b")
    P7.fig_caveat_footer(fig, CAVEAT_NOOBS)
    out = OUT / "ATLAS_SFBAY_CONTEXT_DATA_BOUND.png"
    fig.savefig(out, dpi=300, facecolor="white")
    plt.close(fig)
    return out


# ---------------- manifest + report ------------------------------------------

def ckpt_provenance(ckpt_dir: Path, stats_prov: dict) -> dict:
    ck, cf = ckpt_dir / "ckpt.pt", ckpt_dir / "config.json"
    cfg = json.load(open(cf))
    met = json.load(open(ckpt_dir / "metrics.json"))
    return {
        "path": str(ck.relative_to(REPO)),
        "sha256": P7.sha256_file(ck),
        "config_path": str(cf.relative_to(REPO)),
        "config_sha256": P7.sha256_file(cf),
        "run_id": cfg["run_id"],
        "model_impl": cfg.get("model_impl") or met.get("model_impl"),
        "val_thr_frozen": float(met["val_thr_frozen"]),
        "normalization": stats_prov,
    }


def write_manifest(regions, cases, uspacific, sfbay, norm_v5, norm_c5,
                   timeline) -> dict:
    doc = {
        "stage": "phase6_spartina_atlas_vi",
        "generated_utc": utcnow(),
        "git_branch": "reboot/spartina-earth-m2-7-repair",
        "baseline_extended": "benchmarks/spartinashift/v1_benchmark/phase2/"
                             "atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json "
                             "(Phase V; extended, not redone)",
        "checkpoints_used": {
            "primary_phase5_frozen": {
                **ckpt_provenance(CKPT_V5, norm_v5),
                "selection_rationale":
                    "Phase V FROZEN preregistered CONFIRMATORY checkpoint "
                    "(sha256 50c18825…); continuity with the Phase V atlas. "
                    "Used ONLY on training-cohort/exploratory cells; HARD "
                    "GUARD asserts every inference cell is NOT one of the 26 "
                    "stage_d_eval units.",
            },
            "secondary_phase6_validated": {
                **ckpt_provenance(CKPT_C5, norm_c5),
                "selection_rationale":
                    "Phase VI validated best small-patch config: PC_C5 "
                    "family mean pooled holdout IoU 0.0570 across the "
                    "pre-registered 5-seed stage-2 replication "
                    "(HIGH_RESOLUTION_REPRESENTATION_RESULTS.csv); "
                    "construction/normalization reproduced from config.json "
                    "via run_phase6_prototype_c.build_model('C5').",
            },
        },
        "stage_d_eval_guard": {
            "n_forbidden_units": len(EVAL_IDS),
            "rule": "every inference call asserts cell_id not in "
                    "TRAINING_QUEUE_V3.stage_d_eval_excluded.units",
        },
        "inference_grid": {
            "analysis_m": ds.ANALYSIS_M,
            "note": "frozen 30 m analysis grid recipe (dataset.ANALYSIS_M); "
                    "10 m products aggregated DOWN, never upsampled",
        },
        "regions": [], "management_cases": [],
        "international_uspacific": [], "sfbay_data_bound": sfbay,
        "management_verified_timeline": timeline,
        "caveats": {
            "prediction_semantics": CAVEAT_PRED,
            "missing_observation": CAVEAT_NOOBS,
            "management_confound": CAVEAT_MGMT + " M3 2024-autumn = "
                "PRE-treatment (treatment started 2024-12); M4 2024-autumn = "
                "MID-treatment (herbicide active); 2025 = post-treatment.",
            "management_area_semantics": "Never publish unverified predicted "
                "area as confirmed Spartina area: predicted km² are model "
                "outputs at frozen thresholds; confirmed management facts "
                "are only the G1-VERIFIED approved/reported document figures "
                "in management_verified_timeline.",
            "international": "exploratory zero-shot transfer; presence-only "
                             "points are not segmentation labels; no "
                             "international reference rasters exist.",
            "sfbay": "SF Bay is DATA_BOUND for 10 m inference; Landsat 30 m "
                     "stats and ISP program attributes only — NO 10 m "
                     "claims.",
            "zhejiang": "Zhejiang is NEW in Phase VI: verified on-disk "
                        "support (staged S2 products + CMSA/GEODATA label "
                        "supports) before inclusion.",
        },
    }
    for sel, res in regions:
        pid = sel["product_id"]
        paths = res["paths"]
        m = res["metrics"]
        month = P7.obs_month_of_sr(paths["sr"])
        doc["regions"].append({
            "region_key": sel["region_key"], "province": sel["province"],
            "description": sel["label"], "cell_id": sel["cell_id"],
            "product_id": pid, "sensor": "sentinel2",
            "observation_date": m["obs_date"],
            "product_paths": {r: str(p.relative_to(REPO))
                              for r, p in paths.items()},
            "product_sha256": {r: P7.sha256_file(p) for r, p in paths.items()},
            "label_supports_dir": str(sel["labels_dir"].relative_to(REPO)),
            "thresholds": {"v5_frozen": m["thr_v5"],
                           "pc_c5": m["thr_pc_c5"]},
            "predicted_km2": {"v5_frozen": m["pred_km2_v5"],
                              "pc_c5": m["pred_km2_pc_c5"]},
            "reference_km2": {
                "cmsa_2020_evaluable": m["ref_cmsa_km2_eval"],
                "cmsa_2020_full_grid": m["ref_cmsa_km2_grid"],
                "geodata_2020_evaluable": m["ref_geodata_km2_eval"]},
            "valid_frac": m["valid_frac"],
            "uncertainty": {
                "dual_checkpoint_disagreement_mean":
                    m["dual_disagreement_mean"],
                "dual_checkpoint_disagreement_gt05_frac":
                    m["dual_disagreement_gt05_frac"],
                "margin_stats_v5": m["margin_stats_v5"]},
            "top_errors_v5": m["top_errors_v5"],
            "extent_wgs84": m["extent_wgs84"],
            "figures": [f"ATLAS_{sel['region_key']}_{month}_{k}_{n}.png"
                        for k, n in PANEL_SPECS_VI] +
                       [f"ATLAS_REGION_{sel['region_key']}_PANELS.png"],
        })
    for case in cases:
        rows = []
        for r in case["rows"]:
            paths = P7.product_paths(r["product_id"])
            rows.append({**r, "product_sha256": {k: P7.sha256_file(p)
                         for k, p in paths.items()}})
        doc["management_cases"].append({
            "cell_id": case["cell_id"], "event": case["event"],
            "reference_cmsa_2020_km2": case["ref_cmsa_2020_km2"],
            "series": rows,
            "figure": "ATLAS_CASE_" +
                      case["cell_id"].removeprefix("CNA10K-") + "_PANELS.png",
        })
    for rec in uspacific:
        paths = P7.product_paths(rec["product_id"])
        doc["international_uspacific"].append({
            "cell_id": rec["cell_id"], "region": rec["region"],
            "region_label": rec["region_label"],
            "epsg": rec["epsg"], "product_id": rec["product_id"],
            "observation_date": rec["obs_date"],
            "product_paths": {r: str(p.relative_to(REPO))
                              for r, p in paths.items()},
            "product_sha256": {r: P7.sha256_file(p) for r, p in paths.items()},
            "thresholds": {"v5_frozen": rec["thr_v5"],
                           "pc_c5": rec["thr_pc_c5"]},
            "predicted_km2": {"v5_frozen": rec["pred_km2_v5"],
                              "pc_c5": rec["pred_km2_pc_c5"]},
            "valid_frac": rec["valid_frac"],
            "n_presence_points": rec["n_presence_points"],
            "presence_points_semantics": rec["presence_points_semantics"],
            "uncertainty": {
                "dual_checkpoint_disagreement_mean":
                    rec["dual_disagreement_mean"],
                "dual_checkpoint_disagreement_gt05_frac":
                    rec["dual_disagreement_gt05_frac"]},
            "figure": ("ATLAS_USPACIFIC_" +
                       rec["cell_id"].removeprefix("IH10K-") + "_PANELS.png"),
        })
    path = OUT / "REGIONAL_PREDICTION_MANIFEST_VI.json"
    json.dump(doc, open(path, "w"), indent=1, ensure_ascii=False)
    print("manifest:", path)
    return doc


def write_report(manifest: dict, regions, cases, uspacific, sfbay) -> Path:
    L = []
    L.append("# ATLAS VI UNCERTAINTY REPORT — Phase VI dual-checkpoint maps\n\n")
    L.append(f"Generated: {manifest['generated_utc']}  \n\n")
    cps = manifest["checkpoints_used"]
    for k in ("primary_phase5_frozen", "secondary_phase6_validated"):
        c = cps[k]
        L.append(f"- **{k}**: `{c['run_id']}` (sha256 `{c['sha256'][:16]}…`), "
                 f"frozen threshold **{c['val_thr_frozen']}**; normalization "
                 f"checksum match: "
                 f"**{c['normalization']['dataset_checksum_match']}** "
                 f"(n_items={c['normalization']['n_items']}).\n")
    L.append(f"\nstage_d_eval guard: {len(EVAL_IDS)} units forbidden; asserted "
             "before every inference call.\n\n")
    L.append("## Standing caveats\n\n")
    for k, v in manifest["caveats"].items():
        L.append(f"- **{k}**: {v}\n")
    L.append("\n## 1. China regions — dual-checkpoint predicted extent vs "
             "references\n\n")
    L.append("| region | cell | obs | pred km² (V5 thr) | pred km² (PC_C5 "
             "thr) | CMSA_2020 km² (eval) | GEODATA_2020 km² (eval) | valid % "
             "| dual disagree mean | >0.5 % |\n")
    L.append("|---|---|---|---|---|---|---|---|---|---|\n")
    for sel, res in regions:
        m = res["metrics"]
        L.append(
            f"| {m['province']} | {m['cell_id']} | {m['obs_date']} | "
            f"{m['pred_km2_v5']} | {m['pred_km2_pc_c5']} | "
            f"{m['ref_cmsa_km2_eval']} | {m['ref_geodata_km2_eval']} | "
            f"{100 * m['valid_frac']:.1f} | "
            f"{(m['dual_disagreement_mean'] or 0):.3f} | "
            f"{100 * m['dual_disagreement_gt05_frac']:.1f} |\n")
    L.append("\nInterpretation: predicted extent is each model's response to "
             "the 2020-vintage image; CMSA_2020/GEODATA_2020 are independent "
             "reference products of the same vintage — differences are model "
             "+ label error, NOT species change. NO_VALID_OBSERVATION pixels "
             "are excluded from everything and never count as absence.\n\n")
    L.append("### Largest error components per region (V5 vs CMSA_2020)\n\n")
    for sel, res in regions:
        m = res["metrics"]
        errs = ", ".join(f"{e['kind'].replace('_', ' ')} {e['area_km2']} km² "
                         f"({e['n_px']} px)" for e in m["top_errors_v5"]) \
            or "none ≥5 px"
        L.append(f"- **{m['province']}** `{m['cell_id']}`: {errs}\n")
    L.append("\n## 2. Dual-checkpoint disagreement as the uncertainty panel "
             "upgrade\n\n")
    L.append("Phase V used seed disagreement between two k=200 U-Net seeds. "
             "Phase VI upgrades the proxy to **architecture+cohort "
             "disagreement** |P(V5 frozen U-Net k200 s7) − P(PC_C5 Phase VI "
             "light hybrid k100 s42)| at each checkpoint's own frozen "
             "threshold — the two models differ in architecture, training "
             "cohort size and calibration, so disagreement spans a wider, "
             "more honest ambiguity band than seed noise alone. It remains a "
             "proxy, NOT calibrated confidence.\n\n")
    L.append("## 3. Management cases (Chongming M3 / Jiuduansha M4)\n\n")
    tl = manifest["management_verified_timeline"]
    for ev, t in tl.items():
        L.append(f"- **{ev}** — {t['document']}; approval {t['approval_date']}; "
                 f"approved {t['approved_area_ha_total']} ha "
                 f"({t['verification_status']}); {t['treatment_semantics']}.\n")
    L.append("\n")
    for case in cases:
        L.append(f"### {case['cell_id']} (event {case['event']})\n\n")
        L.append(f"Reference CMSA_2020 positive (2020 vintage, baseline grid): "
                 f"**{case['ref_cmsa_2020_km2']} km²**\n\n")
        L.append("| stage | product | obs | pred km² V5 | pred km² PC_C5 | "
                 "valid % | dual disagree mean |\n")
        L.append("|---|---|---|---|---|---|---|\n")
        for r in case["rows"]:
            L.append(f"| {r['stage']} | {r['product_id']} | {r['obs_date']} | "
                     f"{r['pred_km2_v5_thr']} | {r['pred_km2_pc_c5_thr']} | "
                     f"{100 * r['valid_frac']:.1f} | "
                     f"{(r['dual_disagreement_mean'] or 0):.3f} |\n")
        L.append("\nPredicted-extent change is confounded with treatment, "
                 "phenology and tide; the confirmed facts are ONLY the "
                 "G1-VERIFIED document figures above.\n\n")
    L.append("## 4. US_PACIFIC zero-shot cells (San Diego County — NOT SF "
             "Bay)\n\n")
    L.append("| cell | obs | pred km² V5 | pred km² PC_C5 | valid % | presence "
             "points | dual disagree mean |\n")
    L.append("|---|---|---|---|---|---|---|\n")
    for rec in uspacific:
        L.append(f"| {rec['cell_id']} | {rec['obs_date']} | "
                 f"{rec['pred_km2_v5']} | {rec['pred_km2_pc_c5']} | "
                 f"{100 * rec['valid_frac']:.1f} | "
                 f"{rec['n_presence_points']} | "
                 f"{(rec['dual_disagreement_mean'] or 0):.3f} |\n")
    L.append("\nPresence points are PRESENCE_ONLY occurrence evidence (GBIF "
             "S3) — plausibility screening only, never species truth. These "
             "are the nearest ON-DISK US_PACIFIC cells; **San Francisco Bay "
             "itself has no on-disk 10 m product** (see §5).\n\n")
    L.append("## 5. San Francisco Bay — DATA_BOUND\n\n")
    ev = sfbay["evidence_on_disk"]
    L.append(f"Status: **{sfbay['status']}** — {sfbay['why']}\n\n")
    lr = ev["landsat_trajectory_regions"]
    L.append(f"- Landsat 30 m trajectory over {lr['n_regions']} ISP reporting "
             f"regions (program-reported peak years {lr['peakyear_counts']}) — "
             f"{lr['semantics']}\n")
    L.append(f"- Landsat scene availability: {ev['landsat_scene_counts']['n_years']} "
             f"years, platforms "
             f"{ev['landsat_scene_counts']['platforms']} (metadata-level "
             f"counts over the SF Bay bbox) — **NO 10 m claims**.\n")
    L.append(f"- Nearest on-disk US_PACIFIC inference cells (San Diego): "
             f"{', '.join(sfbay['nearest_on_disk_uspacific_cells'])}.\n\n")
    L.append("## 6. Error cases and honest failure notes\n\n")
    L.append("- Regions where the deterministic selection found no eligible "
             "unit would be recorded DATA_BOUND rather than substituted.\n")
    L.append("- Phase VI PC_C5 operates at a much higher frozen threshold "
             "(0.7) than the Phase V U-Net (0.4); its extent numbers are "
             "conservative and NOT directly comparable to Phase V atlas "
             "numbers without the threshold context.\n")
    L.append("- Normalization caches are reused only when the recomputed "
             "dataset checksum re-verifies; otherwise stats are recomputed "
             "from raw rasters.\n")
    path = OUT / "ATLAS_VI_UNCERTAINTY_REPORT.md"
    path.write_text("".join(L), encoding="utf-8")
    print("report:", path)
    return path


# ---------------- main --------------------------------------------------------

def main():
    skip = "--skip-figures" in sys.argv
    print("[VI] reproducing normalization for BOTH checkpoints ...")
    stats_v5, norm_v5 = reproduce_train_stats(CKPT_V5)
    stats_c5, norm_c5 = reproduce_train_stats(CKPT_C5)
    print("[VI] loading checkpoints (CPU) ...")
    v5 = load_v5_model()
    c5 = load_c5_model()
    print(f"[VI] V5 thr={v5[1]}  PC_C5 thr={c5[1]}")

    print("[VI] region selection ...")
    sel_list = select_region_cells()
    regions = []
    if not skip:
        for sel in sel_list:
            regions.append(region_pipeline(sel, v5, c5, stats_v5, stats_c5))
    else:
        raise SystemExit("--skip-figures not supported in Phase VI runner")

    print("[VI] management cases (M3 Chongming, M4 Jiuduansha) ...")
    cases = []
    for cell, ev in [(c, "M3") for c in M3_CELLS] + [(c, "M4") for c in M4_CELLS]:
        case = management_case_vi(cell, ev, v5, c5, stats_v5, stats_c5)
        render_case_figure_vi(case)
        cases.append(case)

    print("[VI] US_PACIFIC zero-shot cells ...")
    uspacific = uspacific_pipeline(v5, c5, stats_v5, stats_c5)

    print("[VI] SF Bay DATA_BOUND context ...")
    sfbay = sfbay_data_bound_entry()
    render_sfbay_context_figure(sfbay, uspacific)

    timeline = g2_verified_timeline()
    manifest = write_manifest(regions, cases, uspacific, sfbay, norm_v5,
                              norm_c5, timeline)
    write_report(manifest, regions, cases, uspacific, sfbay)
    print("[VI] DONE — outputs in", OUT)


if __name__ == "__main__":
    main()
