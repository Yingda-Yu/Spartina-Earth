#!/usr/bin/env python3
"""Regional Atlas pilot (P2) — REAL model predictions on a pilot cell.

Pilot cell selection rule (Owner constraint): highest EO data coverage
among dev cells with CMSA 2020 labels — NOT best model performance.
Layers produced (all real):
  RGB reference, reference label, ensemble probability, binary prediction,
  VALID mask, uncertainty (1-|2p-1|), model disagreement (std across
  seeds), false-positive map, false-negative map, area statistics CSV.

Cartography per CARTOGRAPHIC_DESIGN_STANDARD.md: real Natural Earth
coastline/admin context, graticule, scale bar, north arrow, legend,
native-resolution statement, data-source line. This is a REGIONAL PILOT —
never presented as a national Atlas.

Usage:
  python atlas_pilot.py --run-dirs work/experiments/e03_unet_trackA_s42 ... \
      --seed 42
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

from dataset import (analysis_grid_for_cell, apply_normalization,  # noqa: E402
                     compute_band_statistics, load_sample)
from models import make_model  # noqa: E402
from tasks import build_roles, samples_for_task  # noqa: E402

REPO = HERE.parents[2]
OUT_DIR = REPO / "work/atlas_pilot"


def pick_pilot_cell() -> tuple[str, str]:
    """Dev cell with most valid S2 2020 observations that carries a CMSA
    2020 label (coverage-first rule; performance never consulted)."""
    roles = build_roles()
    items = samples_for_task("ID_S2_CMSA2020", "train", roles)
    by_cell = {}
    for it in items:
        by_cell.setdefault(it["cell_id"], []).append(it["product_id"])
    cell = max(by_cell, key=lambda c: len(by_cell[c]))
    return cell, items[0]["region"]


def load_models(run_dirs: list[Path], seed_hint: int):
    models = []
    for rd in run_dirs:
        ck_path = rd / "ckpt.pt"
        if not ck_path.exists():
            continue
        ck = torch.load(ck_path, map_location="cpu", weights_only=False)
        cfg = ck["config"]
        m = make_model(cfg["model"]["type"], 4, ck.get("seed", seed_hint),
                       cfg["model"].get("variant"))
        m.load_state_dict(ck["model"])
        m.eval()
        models.append((rd.name, m))
    return models


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dirs", nargs="+", required=True,
                    help="e03 unet run dirs (one per seed)")
    ap.add_argument("--out", default=str(OUT_DIR))
    args = ap.parse_args()

    cell, region = pick_pilot_cell()
    print(f"pilot cell (coverage-first): {cell} ({region})")
    roles = build_roles()
    items = [it for it in samples_for_task("ID_S2_CMSA2020", "train", roles)
             if it["cell_id"] == cell]
    grid = analysis_grid_for_cell(cell)
    H, W = grid["height"], grid["width"]

    models = load_models([Path(d) for d in args.run_dirs], 42)
    if not models:
        print("ERROR: no checkpoints found", file=sys.stderr)
        return 2
    print(f"models loaded: {[n for n, _ in models]}")

    samples = [load_sample(it["cell_id"], it["product_id"], it["source_key"],
                           it["region"]) for it in items]
    stats = compute_band_statistics(samples)

    # ensemble inference per observation (padding to model grid)
    from train import pad_to_32
    probs = []          # (n_obs, H, W)
    labels = []
    valids = []
    for s in samples:
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        xt, lt, vt, H0, W0 = pad_to_32(
            torch.from_numpy(x.astype(np.float32).copy()),
            torch.from_numpy(np.where(s.label == 255, -1.0,
                                      s.label.astype(np.float32)).copy()),
            torch.from_numpy(s.eval_mask.astype(np.float32)))
        seed_probs = []
        with torch.no_grad():
            for name, m in models:
                logits = m(xt[None]).squeeze(1)
                seed_probs.append(torch.sigmoid(logits)[0, :H0, :W0].numpy())
        probs.append(np.mean(seed_probs, axis=0))
        labels.append(s.label)
        valids.append(s.eval_mask)
    probs = np.stack(probs)
    labels = np.stack(labels)
    valids = np.stack(valids)

    threshold = 0.5
    mean_prob = probs.mean(axis=0)
    model_disagreement = probs.std(axis=0)
    uncertainty = 1.0 - np.abs(2 * mean_prob - 1.0)
    binary = (mean_prob >= threshold)
    any_valid = valids.any(axis=0)
    no_valid_observation = not bool(any_valid.any())

    # reference layers
    label_frac = (labels == 1).mean(axis=0)
    ref_label = (labels == 1).any(axis=0).astype(np.uint8)
    neg_label = (labels == 0).all(axis=0)
    fp_map = (binary & (ref_label == 0) & neg_label).astype(np.uint8)
    fn_map = (~binary & (ref_label == 1)).astype(np.uint8)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # GeoTIFF stack (native 30 m grid; COG-style LZW)
    import rasterio
    stack_path = out / f"atlas_pilot_{cell}_S2_2020_layers.tif"
    profile = {"driver": "GTiff", "height": H, "width": W, "count": 8,
               "dtype": "float32", "crs": grid["crs"],
               "transform": grid["transform"], "compress": "lzw", "tiled": True}
    with rasterio.open(stack_path, "w", **profile) as dst:
        dst.write(mean_prob.astype(np.float32), 1)
        dst.set_band_description(1, "ensemble_mean_probability")
        dst.write(binary.astype(np.float32), 2)
        dst.set_band_description(2, "binary_prediction_thr0.5")
        dst.write(uncertainty.astype(np.float32), 3)
        dst.set_band_description(3, "uncertainty_1_minus_abs2p_minus_1")
        dst.write(model_disagreement.astype(np.float32), 4)
        dst.set_band_description(4, "model_disagreement_std_across_seeds")
        dst.write(any_valid.astype(np.float32), 5)
        dst.set_band_description(5, "VALID_mask_any_obs")
        dst.write(fp_map.astype(np.float32), 6)
        dst.set_band_description(6, "false_positive_map")
        dst.write(fn_map.astype(np.float32), 7)
        dst.set_band_description(7, "false_negative_map")
        dst.write(ref_label.astype(np.float32), 8)
        dst.set_band_description(8, "reference_label_CMSA2020_any_pos")
        dst.update_tags(pilot_cell=cell, region=region,
                        native_resolution="30 m analysis grid",
                        result_class="SILVER-SUPERVISED (Class 1)",
                        scope="REGIONAL_PILOT_not_national_atlas",
                        no_valid_observation=str(no_valid_observation))

    # area statistics (real counts)
    px_km2 = 0.0009  # 30 m x 30 m = 900 m2 = 0.0009 km2
    stats_rows = [{
        "pilot_cell": cell, "region": region,
        "n_observations": int(probs.shape[0]),
        "ref_positive_px": int(ref_label.sum()),
        "ref_positive_km2": round(float(ref_label.sum()) * px_km2, 4),
        "pred_positive_px": int(binary.sum()),
        "pred_positive_km2": round(float(binary.sum()) * px_km2, 4),
        "signed_area_bias_km2": round(float(binary.sum() - ref_label.sum())
                                      * px_km2, 4),
        "fp_px": int(fp_map.sum()), "fn_px": int(fn_map.sum()),
        "mean_uncertainty": round(float(uncertainty[valids.any(axis=0)].mean()), 4),
        "mean_model_disagreement": round(float(model_disagreement[valids.any(axis=0)].mean()), 4),
        "n_seeds": len(models),
        "threshold": threshold,
        "no_valid_observation": no_valid_observation,
        "result_class": "SILVER-SUPERVISED",
    }]
    with open(out / f"atlas_pilot_{cell}_area_stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stats_rows[0].keys()))
        w.writeheader()
        w.writerows(stats_rows)

    # cartographic figure (real Natural Earth context)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patches as mpatches
    import matplotlib.pyplot as plt

    try:
        import geopandas as gpd
        ne = REPO / "work/external/naturalearth_10m_admin0"
        shp = list(ne.glob("*.shp"))
        world = gpd.read_file(shp[0]) if shp else None
        ad1_dir = REPO / "work/external/naturalearth_10m_admin1"
        shp1 = list(ad1_dir.glob("*.shp"))
        ad1 = gpd.read_file(shp1[0]) if shp1 else None
    except Exception as exc:  # noqa: BLE001
        print(f"context layers unavailable ({exc}); draft map only")
        world = ad1 = None

    bounds = rasterio.open(stack_path).bounds

    # RGB reference PNG (true color from first observation, B4/B3/B2)
    rgb = np.dstack([samples[0].x[2], samples[0].x[1], samples[0].x[0]])
    for c in range(3):
        band = rgb[..., c]
        lo, hi = np.nanpercentile(band[any_valid], 2), np.nanpercentile(band[any_valid], 98)
        rgb[..., c] = np.clip((band - lo) / max(hi - lo, 1e-6), 0, 1)
    rgb[~any_valid] = 0.0
    fig_rgb, ax_rgb = plt.subplots(figsize=(8, 8))
    ax_rgb.imshow(rgb, interpolation="nearest")
    ax_rgb.set_title(f"RGB reference — {cell} ({region}), S2 2020 "
                     f"first observation", fontsize=9)
    ax_rgb.axis("off")
    fig_rgb.savefig(out / f"atlas_pilot_{cell}_rgb_reference.png", dpi=200,
                    bbox_inches="tight")
    plt.close(fig_rgb)

    fig, ax = plt.subplots(figsize=(10, 10))
    if world is not None:
        world.plot(ax=ax, color="#f2efe9", edgecolor="#999999", linewidth=0.4)
    if ad1 is not None:
        ad1.boundary.plot(ax=ax, color="#777777", linewidth=0.6)
    ax.imshow(mean_prob, extent=[bounds.left, bounds.right, bounds.bottom,
                                 bounds.top], cmap="viridis", alpha=0.85,
              interpolation="nearest")
    ax.set_xlim(bounds.left, bounds.right)
    ax.set_ylim(bounds.bottom, bounds.top)
    # graticule ticks
    import pyproj
    tr = pyproj.Transformer.from_crs(grid["crs"], "EPSG:4326", always_xy=True)
    for x in np.linspace(bounds.left, bounds.right, 4):
        lon, _ = tr.transform(x, (bounds.bottom + bounds.top) / 2)
        ax.text(x, bounds.bottom, f"{lon:.2f}°E", rotation=90, fontsize=6,
                va="bottom")
    for y in np.linspace(bounds.bottom, bounds.top, 4):
        _, lat = tr.transform((bounds.left + bounds.right) / 2, y)
        ax.text(bounds.left, y, f"{lat:.2f}°N", fontsize=6, ha="right")
    # scale bar 1 km + north arrow
    x0 = bounds.left + 0.08 * (bounds.right - bounds.left)
    y0 = bounds.bottom + 0.05 * (bounds.top - bounds.bottom)
    ax.plot([x0, x0 + 1000], [y0, y0], "k-", lw=2)
    ax.text(x0 + 500, y0, "1 km", ha="center", fontsize=7)
    ax.annotate("N", xy=(0.96, 0.96), xytext=(0.96, 0.88),
                xycoords="axes fraction",
                arrowprops=dict(facecolor="black", width=3, headwidth=10),
                ha="center")
    ax.legend(handles=[
        mpatches.Patch(color="purple", label="Spartina probability (viridis)"),
        mpatches.Patch(facecolor="lightgrey", label="NO_VALID_OBSERVATION: none in pilot cell"),
    ], loc="upper left", fontsize=7)
    ax.set_title(f"Regional Atlas pilot — {cell} ({region}), Sentinel-2 2020\n"
                 f"ensemble of {len(models)} seeds | SILVER-SUPERVISED "
                 f"(not accuracy; LABEL_USAGE_POLICY_V1 Class 1)", fontsize=9)
    fig.text(0.01, 0.01,
             f"Source: SpartinaShift Benchmark V1 frozen dataset | "
             f"Native resolution: 30 m analysis grid (S2 10 m aggregated down) | "
             f"Model: U-Net ensemble {', '.join(n for n, _ in models)} | "
             f"REGIONAL PILOT — not a national Atlas", fontsize=6)
    fig.savefig(out / f"atlas_pilot_{cell}_map.png", dpi=300,
                bbox_inches="tight")

    summary = {"pilot_cell": cell, "region": region,
               "layers_tif": str(stack_path),
               "selection_rule": "coverage-first (not performance-based)",
               "stats": stats_rows[0],
               "git_sha": subprocess.check_output(
                   ["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()}
    json.dump(summary, open(out / "atlas_pilot_summary.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
