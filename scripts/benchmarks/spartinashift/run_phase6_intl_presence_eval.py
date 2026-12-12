#!/usr/bin/env python3
"""Phase V P6.2 — I2 presence-only evaluation on the 10 international cells.

Frozen-model inference semantics (REUSED, not forked):
  - checkpoint: work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s42_20261207/ckpt.pt
    (smp.Unet resnet18, in_channels=4 — ID_S2_CMSA2020 convention, bands B2/B3/B4/B8),
    built via benchmarks/spartinashift/v1_benchmark/models.make_model("unet", 4, seed).
  - normalization: train-pool-only band statistics of the SAME run, recomputed here by
    the run's own code path (run_phase5_b_scaling.select_units + build_items +
    load_any_sample + dataset.compute_band_statistics) so inference matches training
    preprocessing exactly. No retraining, no fine-tuning, no threshold re-tuning
    (H3 HARD-1/2; thresholds frozen: val_thr_frozen=0.30 plus the 0.5 report threshold).
  - cell preprocessing mirrors run_phase5_b_scaling.read_staged_eo_on_grid: 10 m S2
    aggregated DOWN (average) to a 30 m analysis grid with 30 m-snapped origin
    (H3 HARD-5, no upsampling), valid >= 5/9 sub-pixel fraction, optical bands
    <= 0 -> NaN, NaN -> 0 after normalization, pad to 416x416.

Evaluation semantics (HARD-3 / OQ-3 / OQ-4):
  - PRESENCE-ONLY: occurrence points are never pixel truth. Detection fractions and
    probability responses are the only reported quantities. NO IoU, NO specificity,
    NO accuracy, NO false-positive-rate anywhere.
  - Per-cell semantics flags: UK/AU = different-species (S. anglica / x townsendii /
    maritima) — model response is a Spartina-clade structure response, never a
    S. alterniflora detection; AU cells additionally carry the H1/H3 note that GBIF
    'S. alterniflorus' AU records are misidentification-prone and S. alterniflora is
    considered absent from Australia (negative-control semantics); US Pacific =
    native S. foliosa + invasive S. alterniflora x foliosa hybrid confounder (OQ-4).

Output: benchmarks/spartinashift/v1_benchmark/phase2/INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv
Scratch: work/external/international_species/p6/p6_prob_maps.npz (30 m prob maps),
         work/external/international_species/p6/p6_point_probs.json (point-level probabilities).
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

BASE = "/data/yingda/Spartina-Earth"
P6 = os.path.join(BASE, "work/external/international_species/p6")
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")
PRODUCTS = os.path.join(BASE, "work/spartinaset/intl_h/export/products")
RUN_DIR = os.path.join(BASE, "work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s42_20261207")
V1B = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark")
sys.path.insert(0, V1B)
sys.path.insert(0, os.path.join(BASE, "scripts/benchmarks/spartinashift"))

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "2")   # light inference; GPU 0/3/7 forbidden

CELL_POINTS = json.load(open(os.path.join(P6, "p6_cell_points.json")))
RUN_METRICS = json.load(open(os.path.join(RUN_DIR, "metrics.json")))
THR_FROZEN = float(RUN_METRICS["val_thr_frozen"])      # 0.30
PAD = RUN_METRICS["pad_hw"]                            # [416, 416]
TOLERANCES = [0, 1, 2, 5]                              # 30 m pixels
THRESHOLDS = [THR_FROZEN, 0.5]

ANALYSIS_M = 30
VALID_SUBPIXEL_FRACTION = 5.0 / 9.0
BAND_NAMES = ("B2", "B3", "B4", "B8")                  # dataset.OPTICAL_BANDS["s2"]

SEMANTICS = {
    "US_ATLANTIC_GULF": "NATIVE_TARGET_SPECIES_S3_PRESENCE (primary OOD signal; points are never pixel truth)",
    "UK_NW_EUROPE": "DIFFERENT_SPECIES_NO_SOFT_POSITIVE (S. anglica / x townsendii / maritima; H3 OQ-3: no Spartina-clade soft positive)",
    "US_PACIFIC": "CONFOUNDER_RECORDED (native S. foliosa + invasive S. alterniflora x foliosa hybrid; OQ-4)",
    "AUSTRALIA": "NEGATIVE_CONTROL + ALTERNIFLORUS_MISID_CAVEAT (H1/H3: S. alterniflora absent from AU; AU GBIF alterniflorus records are misidentification-prone; S. anglica is a different species)",
}


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- China train-pool stats
def compute_run_stats() -> dict[str, dict[str, float]]:
    """Recompute the run's train-pool-only band statistics via its own code path."""
    import run_phase5_b_scaling as B
    from dataset import compute_band_statistics

    queue = json.load(open(B.QUEUE))
    spec = {"model": "unet", "k": 200, "mode": "clu", "seed": 42}
    units = B.select_units(queue, spec)
    items = B.build_items(units)
    print(f"train-pool: {len(items)} items from {len(units)} units", flush=True)
    samples = []
    for it in items:
        s = B.load_any_sample(it["cell_id"], it["product_id"], it["source_key"], it["region"])
        if s.eval_mask.any():
            samples.append(s)
    print(f"usable train samples: {len(samples)}", flush=True)
    stats = compute_band_statistics(samples)
    for k, v in stats.items():
        print(f"  {k}: mean={v['mean']:.6f} std={v['std']:.6f} n={v['n']}", flush=True)
    return stats


# ---------------------------------------------------------------- intl cell grids
def cell_products(cell_short: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(PRODUCTS, f"spartinaset_intlh_IH_{cell_short}_S2_*_sr_*.tif"))):
        d = os.path.basename(f)
        year = d.split("_S2_")[1].split("_")[0]
        tert = d.split(f"_S2_{year}_")[1].split("_")[0]
        date = d.split("_sr_")[1].split("_")[0]
        out.append({"product_id": f"IH_{cell_short}_S2_{year}_{tert}", "year": year,
                    "tertile": tert, "date": date, "sr": f, "valid": f.replace("_sr_", "_valid_")})
    return out


def load_cell_30m(sr_path: str, valid_path: str, grid: dict) -> tuple[np.ndarray, np.ndarray]:
    """Mirror of run_phase5_b_scaling.read_staged_eo_on_grid for intl products."""
    H, W = grid["height"], grid["width"]
    bands = np.full((4, H, W), np.nan, dtype=np.float32)
    with rasterio.open(sr_path) as src:
        assert src.count == 4, sr_path
        for b in range(1, 5):
            reproject(rasterio.band(src, b), bands[b - 1],
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32,
                      src_nodata=None, dst_nodata=np.nan)
    with rasterio.open(valid_path) as vsrc:
        valid_native = np.asarray(vsrc.read(1)).astype(np.uint8)
        valid = np.full((H, W), 0.0, dtype=np.float32)
        reproject(valid_native, valid,
                  src_transform=vsrc.transform, src_crs=vsrc.crs,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                  resampling=Resampling.average, dst_dtype=np.float32)
        valid = valid >= VALID_SUBPIXEL_FRACTION
    bands[:, ~valid] = np.nan
    bands[bands <= 0] = np.nan
    return bands, valid


def cell_grid(sr_path: str) -> dict:
    """30 m analysis grid: origin snapped to 30 m multiples inside the cell's UTM zone
    (H3 grid_convention international_adaptation); 333x333 px covers 9990 m of the
    exact 10000 m cell (10 m residual never upsampled)."""
    with rasterio.open(sr_path) as src:
        t = src.transform
        crs, W, H = src.crs, src.width, src.height
    x0 = float(np.ceil(t.c / ANALYSIS_M) * ANALYSIS_M)
    y_top = float(np.floor((t.f) / ANALYSIS_M) * ANALYSIS_M)
    # keep the 30 m lattice inside the cell bounds [t.c, t.c + W*10] x [t.f - H*10, t.f]
    n_cols = int(np.floor((t.c + W * 10.0 - x0) / ANALYSIS_M))
    n_rows = int(np.floor((y_top - (t.f - H * 10.0)) / ANALYSIS_M))
    from rasterio.transform import Affine
    return {"transform": Affine(ANALYSIS_M, 0, x0, 0, -ANALYSIS_M, y_top),
            "crs": crs, "height": n_rows, "width": n_cols}


# ---------------------------------------------------------------- inference
def run_inference(stats: dict) -> dict[str, dict]:
    import torch
    from models import make_model

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = make_model("unet", 4, 42)
    sd = torch.load(os.path.join(RUN_DIR, "ckpt.pt"), map_location="cpu", weights_only=True)
    model.load_state_dict(sd["state_dict"] if "state_dict" in sd else sd)
    model.eval().to(device)
    print("checkpoint loaded; device:", device, flush=True)

    prob_maps = {}
    cell_meta = {}
    for cell_id, cp in sorted(CELL_POINTS.items()):
        if cp["n_points"] == 0:
            continue
        short = cell_id.removeprefix("IH10K-")
        prods = cell_products(short)
        if not prods:
            print(f"no S2 products for {cell_id}", flush=True)
            continue
        g = cell_grid(prods[0]["sr"])
        cell_meta[cell_id] = {"grid": {"transform": list(g["transform"])[:6],
                                       "crs": str(g["crs"]), "height": g["height"], "width": g["width"]},
                              "products": []}
        for p in prods:
            bands, valid = load_cell_30m(p["sr"], p["valid"], g)
            x = bands.copy()
            for i, name in enumerate(BAND_NAMES):
                st = stats[name]
                m = np.isfinite(x[i])
                x[i, m] = (x[i, m] - st["mean"]) / st["std"]
            x = np.nan_to_num(x, nan=0.0)
            xt = torch.from_numpy(x[None]).float().to(device)
            H, W = g["height"], g["width"]
            ph, pw = PAD[0], PAD[1]
            xp = torch.zeros((1, 4, ph, pw), device=device)
            xp[:, :, :H, :W] = xt
            with torch.no_grad():
                logits = model(xp)[0, 0, :H, :W]
                prob = torch.sigmoid(logits).cpu().numpy().astype(np.float32)
            prob[~valid] = np.nan
            prob_maps[f"{p['product_id']}"] = prob
            cell_meta[cell_id]["products"].append(
                {**p, "valid_frac": float(valid.mean()),
                 "mean_prob": float(np.nanmean(prob)),
                 "frac_prob_ge_frozen": float(np.nanmean(prob >= THR_FROZEN)),
                 "frac_prob_ge_05": float(np.nanmean(prob >= 0.5)),
                 "p90_prob": float(np.nanpercentile(prob, 90)),
                 "max_prob": float(np.nanmax(prob))})
            print(f"  {p['product_id']}: valid={valid.mean():.3f} meanP={np.nanmean(prob):.4f} "
                  f"frac>={THR_FROZEN}: {np.nanmean(prob >= THR_FROZEN):.4f}", flush=True)
    return {"prob_maps": prob_maps, "cell_meta": cell_meta}


# ---------------------------------------------------------------- point evaluation
def max_in_window(prob: np.ndarray, row: int, col: int, r: int) -> float:
    if r == 0:
        return float(prob[row, col])
    r0, r1 = max(0, row - r), min(prob.shape[0], row + r + 1)
    c0, c1 = max(0, col - r), min(prob.shape[1], col + r + 1)
    w = prob[r0:r1, c0:c1]
    return float(np.nanmax(w))


def project_points(cp: dict, grid: dict) -> list[dict]:
    from pyproj import Transformer
    tr = Transformer.from_crs("EPSG:4326", grid["crs"], always_xy=True)
    H, W = grid["height"], grid["width"]
    t = grid["transform"]
    out = []
    for p in cp["points"]:
        x, y = tr.transform(p["lon"], p["lat"])
        col = int((x - t.c) / t.a)
        row = int((y - t.f) / t.e)
        if 0 <= row < H and 0 <= col < W:
            out.append({**p, "row": row, "col": col})
    return out


def main() -> None:
    stats_path = os.path.join(P6, "p6_china_train_stats.json")
    if os.path.exists(stats_path):
        stats = json.load(open(stats_path))
        print("reusing recomputed China train-pool stats:", {k: round(v["mean"], 5) for k, v in stats.items()})
    else:
        stats = compute_run_stats()
        json.dump(stats, open(stats_path, "w"), indent=1)

    res = run_inference(stats)
    prob_maps, cell_meta = res["prob_maps"], res["cell_meta"]
    np.savez_compressed(os.path.join(P6, "p6_prob_maps.npz"), **prob_maps)

    rows, point_probs = [], {}
    for cell_id, meta in sorted(cell_meta.items()):
        cp = CELL_POINTS[cell_id]
        region = cp["region"]
        g = {"transform": __import__("rasterio").transform.Affine(*meta["grid"]["transform"]),
             "crs": meta["grid"]["crs"], "height": meta["grid"]["height"], "width": meta["grid"]["width"]}
        pts = project_points(cp, g)
        point_probs[cell_id] = {"n_points_in_grid": len(pts), "points": []}
        by_species = defaultdict(list)
        for p in pts:
            by_species[p["concept"]].append(p)
        cell_prefix = "IH_" + cell_id.removeprefix("IH10K-")
        for pid, prob_map in sorted((k, v) for k, v in prob_maps.items() if k.startswith(cell_prefix)):
            prod = next(x for x in meta["products"] if x["product_id"] == pid)
            for concept, plist in sorted(by_species.items()):
                probs_at = np.array([prob_map[p["row"], p["col"]] for p in plist], dtype=np.float32)
                rec = {"cell_id": cell_id, "region": region,
                       "semantics": SEMANTICS[region],
                       "product_id": pid, "sensor": "sentinel2", "acq_date_utc": prod["date"],
                       "year": prod["year"], "tertile": prod["tertile"],
                       "species_concept": concept,
                       "species_familiar": plist[0]["species_familiar"],
                       "n_points": len(plist),
                       "thr_frozen": THR_FROZEN}
                for thr in THRESHOLDS:
                    tname = "thr_frozen" if thr == THR_FROZEN else "thr05"
                    for r in TOLERANCES:
                        det = [max_in_window(prob_map, p["row"], p["col"], r) >= thr for p in plist]
                        rec[f"det_frac_{tname}_r{r}px"] = round(float(np.mean(det)), 4)
                rec["mean_prob_at_point"] = round(float(np.nanmean(probs_at)), 4)
                rec["median_prob_at_point"] = round(float(np.nanmedian(probs_at)), 4)
                rec["p90_prob_at_point"] = round(float(np.nanpercentile(probs_at, 90)), 4)
                rec["cell_valid_frac"] = round(prod["valid_frac"], 4)
                rec["cell_mean_prob"] = round(prod["mean_prob"], 4)
                rec["cell_p90_prob"] = round(prod["p90_prob"], 4)
                rec["cell_frac_prob_ge_frozen"] = round(prod["frac_prob_ge_frozen"], 4)
                rows.append(rec)
            # point-level probabilities (primary product = latest tertile date) for report
        # point-level: keep per-point mean over products
        for p in pts:
            probs = [float(prob_maps[x["product_id"]][p["row"], p["col"]]) for x in meta["products"]]
            point_probs[cell_id]["points"].append(
                {"concept": p["concept"], "species_familiar": p["species_familiar"],
                 "platform": p["platform"], "provenance": p["provenance"],
                 "lat": p["lat"], "lon": p["lon"],
                 "mean_prob_over_products": round(float(np.mean(probs)), 4),
                 "max_prob_over_products": round(float(np.max(probs)), 4),
                 "per_product": {x["product_id"]: round(v, 4) for x, v in zip(meta["products"], probs)}})

    import csv
    cols = ["cell_id", "region", "semantics", "product_id", "sensor", "acq_date_utc",
            "year", "tertile", "species_concept", "species_familiar", "n_points", "thr_frozen"]
    for thr_name in ("thr_frozen", "thr05"):
        for r in TOLERANCES:
            cols.append(f"det_frac_{thr_name}_r{r}px")
    cols += ["mean_prob_at_point", "median_prob_at_point", "p90_prob_at_point",
             "cell_valid_frac", "cell_mean_prob", "cell_p90_prob", "cell_frac_prob_ge_frozen"]
    out_csv = os.path.join(PHASE2, "INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    json.dump({"generated_utc": utcnow(),
               "checkpoint_run_id": os.path.basename(RUN_DIR),
               "thr_frozen": THR_FROZEN, "thresholds": THRESHOLDS, "tolerances_px": TOLERANCES,
               "analysis_m": ANALYSIS_M,
               "china_train_stats_sha_note": "recomputed via run's own code path (select_units k200 clu s42 + build_items + compute_band_statistics)",
               "china_train_stats": stats,
               "cell_meta": cell_meta,
               "point_probs": point_probs},
              open(os.path.join(P6, "p6_point_probs.json"), "w"), indent=1)

    # headline aggregates
    print("\n=== HEADLINES (per species x region, mean over products) ===")
    agg = defaultdict(lambda: defaultdict(list))
    for rec in rows:
        for r in TOLERANCES:
            agg[(rec["region"], rec["species_familiar"])][f"r{r}"].append(rec[f"det_frac_thr_frozen_r{r}px"])
    for k in sorted(agg):
        d = agg[k]
        n = sum(rec["n_points"] for rec in rows if (rec["region"], rec["species_familiar"]) == k)
        print(k, "n_points", n, {t: round(float(np.mean(v)), 3) for t, v in d.items()})
    print("CSV:", out_csv)


if __name__ == "__main__":
    main()
