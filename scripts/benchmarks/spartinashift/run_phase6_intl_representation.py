#!/usr/bin/env python3
"""Phase V P6.3 (+P6.5) — international environmental representation analysis.

Environment characterization over the 10 INTERNATIONAL_OOD_EVAL cells, strictly
distinguished from species identification:
  - per-cell S2 band statistics (B2/B3/B4/B8, 30 m analysis grid) and NDVI/NDWI
    distributions over (a) all valid cell pixels and (b) the "marsh-plausible"
    stratum = pixels within 5 px (150 m) of the deduplicated species occurrence
    points (a presence-stratified environment sample, NOT a species mask);
  - cross-region comparison: US Atlantic/Gulf (native S. alterniflora),
    UK/NW Europe (introduced S. anglica / x townsendii / maritima),
    US Pacific (native S. foliosa + hybrid confounder),
    Australia (introduced S. anglica; negative-control semantics);
  - generic-marsh background cross-checks (S5 assets, never species truth):
    Worthington 2020 tidal-marsh fraction per cell (CC-BY 4.0, read in place
    from the stored zip), DEA 2021 saltmarsh class fraction for AU cells
    (CC-BY 4.0);
  - I5 native-vs-invaded representation: DESCRIPTIVE ONLY (establishmentMeans
    / origin-region structure of the deduplicated point evidence), no causal
    or population-genetic claim.

Outputs:
  benchmarks/spartinashift/v1_benchmark/phase2/INTERNATIONAL_REPRESENTATION_ANALYSIS.md
  benchmarks/spartinashift/v1_benchmark/phase2/INTL_REPRESENTATION_FIG1_SPECTRAL.png
  benchmarks/spartinashift/v1_benchmark/phase2/INTL_REPRESENTATION_FIG2_MARSH_BACKGROUND.png
  work/external/international_species/p6/p6_3_representation_data.json
"""
from __future__ import annotations

import glob
import json
import os
import zipfile
from collections import defaultdict
from datetime import datetime, timezone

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
DEA_PROB = os.path.join(BASE, "work/external/international/dea_coastal_ecosystems/ga_s2_coastalecosystems_cyear_3_v1-0-0_AU_2021--P1Y_final_saltmarsh-prob.tif")

ANALYSIS_M = 30
VALID_SUBPIXEL_FRACTION = 5.0 / 9.0
BAND_NAMES = ("B2", "B3", "B4", "B8")
CELL_POINTS = json.load(open(os.path.join(P6, "p6_cell_points.json")))
PROB = np.load(os.path.join(P6, "p6_prob_maps.npz"))

WORTH_LICENSE = "Tidal marsh extent (c) Worthington et al. 2024, Global tidal marshes 2020 v2_6, Zenodo DOI 10.5281/zenodo.8420753, CC-BY 4.0"
DEA_LICENSE = "Derived from Digital Earth Australia Coastal Ecosystems v1.0 (c) Commonwealth of Australia (Geoscience Australia) 2021, CC-BY 4.0, DOI 10.26186/150770"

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


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def cell_products(cell_short: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(PRODUCTS, f"spartinaset_intlh_IH_{cell_short}_S2_*_sr_*.tif"))):
        d = os.path.basename(f)
        year = d.split("_S2_")[1].split("_")[0]
        tert = d.split(f"_S2_{year}_")[1].split("_")[0]
        out.append({"product_id": f"IH_{cell_short}_S2_{year}_{tert}", "year": year,
                    "tertile": tert, "sr": f, "valid": f.replace("_sr_", "_valid_")})
    return out


def dilate5(mask: np.ndarray, r: int = 5) -> np.ndarray:
    """Square dilation via iterative shifts (scipy-free)."""
    out = mask.copy()
    for dr in range(-r, r + 1):
        for dc in range(-r, r + 1):
            out |= np.roll(np.roll(mask, dr, axis=0), dc, axis=1)
    return out


def ndvi_ndwi(bands: np.ndarray, valid: np.ndarray):
    b2, b3, b4, b8 = bands
    def ratio(a, b):
        denom = a + b
        r = np.full(a.shape, np.nan, dtype=np.float32)
        m = valid & np.isfinite(a) & np.isfinite(b) & (np.abs(denom) > 1e-6)
        r[m] = (a[m] - b[m]) / denom[m]
        return r
    return ratio(b8, b4), ratio(b3, b8)


def worth_fraction(cell_id: str, grid: dict) -> float | None:
    tile = WORTH_TILE[cell_id]
    member = f"Final_Rasters/{tile}"
    try:
        with zipfile.ZipFile(WORTH_ZIP) as z:
            if member not in z.namelist():
                return None
        with rasterio.open(f"/vsizip/{WORTH_ZIP}/{member}") as src:
            H, W = grid["height"], grid["width"]
            marsh = np.full((H, W), np.nan, dtype=np.float32)
            # tile is 8-bit binary (1 = tidal marsh) with nodata=0 doubling as
            # non-marsh; force src_nodata=2 (absent from data) so 0 stays 0
            # and the marsh fraction = mean(v==1) is unbiased
            reproject(rasterio.band(src, 1), marsh,
                      src_nodata=2,
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32,
                      dst_nodata=np.nan)
        return float((marsh == 1).mean())
    except Exception as e:  # noqa: BLE001
        print("worthington fail", cell_id, repr(e))
        return None


def dea_fraction(cell_id: str, grid: dict) -> dict | None:
    """AU cells: DEA class-4 saltmarsh fraction + mean saltmarsh-prob on the cell's
    30 m UTM grid (Albers -> UTM nearest for class, average for prob)."""
    try:
        H, W = grid["height"], grid["width"]
        cls = np.full((H, W), 255, dtype=np.uint8)
        with rasterio.open(DEA_CLS) as src:
            reproject(rasterio.band(src, 1), cls,
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.nearest, dst_dtype=np.uint8)
        prob = np.full((H, W), np.nan, dtype=np.float32)
        with rasterio.open(DEA_PROB) as src:
            reproject(rasterio.band(src, 1), prob,
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                      resampling=Resampling.average, dst_dtype=np.float32)
        cls_valid = cls != 255
        return {"class4_saltmarsh_fraction": float((cls == 4).mean()),
                "classified_fraction": float(cls_valid.mean()),
                "mean_saltmarsh_prob_valid": float(np.nanmean(prob[cls_valid])) if cls_valid.any() else None,
                "class_histogram_top": {int(k): int(v) for k, v in
                                        zip(*np.unique(cls[cls_valid], return_counts=True))} if cls_valid.any() else {}}
    except Exception as e:  # noqa: BLE001
        print("dea fail", cell_id, repr(e))
        return None


def main() -> None:
    data = {"generated_utc": utcnow(), "cells": {}, "region_aggregates": {}}
    region_strata = defaultdict(lambda: defaultdict(list))

    for cell_id, cp in sorted(CELL_POINTS.items()):
        short = cell_id.removeprefix("IH10K-")
        prods = cell_products(short)
        if not prods:
            continue
        g = cell_grid(prods[0]["sr"])
        H, W = g["height"], g["width"]
        t = g["transform"]
        # marsh-plausible stratum: 5 px (150 m) around deduped occurrence points
        from pyproj import Transformer
        tr = Transformer.from_crs("EPSG:4326", g["crs"], always_xy=True)
        pt_mask = np.zeros((H, W), dtype=bool)
        for p in cp["points"]:
            x, y = tr.transform(p["lon"], p["lat"])
            col = int((x - t.c) / t.a)
            row = int((y - t.f) / t.e)
            if 0 <= row < H and 0 <= col < W:
                pt_mask[row, col] = True
        marsh_mask = dilate5(pt_mask, 5)

        rec = {"region": cp["region"], "n_points": cp["n_points"],
               "products": [], "grid": {"crs": str(g["crs"]),
                                        "transform": list(g["transform"])[:6]}}
        for p in prods:
            bands = np.full((4, H, W), np.nan, dtype=np.float32)
            with rasterio.open(p["sr"]) as src:
                for b in range(1, 5):
                    reproject(rasterio.band(src, b), bands[b - 1],
                              dst_transform=t, dst_crs=g["crs"],
                              dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                              resampling=Resampling.average, dst_dtype=np.float32,
                              src_nodata=None, dst_nodata=np.nan)
            with rasterio.open(p["valid"]) as vsrc:
                vn = np.asarray(vsrc.read(1)).astype(np.uint8)
                vv = np.full((H, W), 0.0, dtype=np.float32)
                reproject(vn, vv, src_transform=vsrc.transform, src_crs=vsrc.crs,
                          dst_transform=t, dst_crs=g["crs"],
                          dst_resolution=(ANALYSIS_M, ANALYSIS_M),
                          resampling=Resampling.average, dst_dtype=np.float32)
                valid = vv >= VALID_SUBPIXEL_FRACTION
            bands[:, ~valid] = np.nan
            bands[bands <= 0] = np.nan
            ndvi, ndwi = ndvi_ndwi(bands, valid)

            prod_rec = {"product_id": p["product_id"], "tertile": p["tertile"],
                        "valid_frac": round(float(valid.mean()), 4)}
            for i, name in enumerate(BAND_NAMES):
                band = bands[i]
                prod_rec[f"mean_{name}_all"] = round(float(np.nanmean(band)), 5)
                mv = band[marsh_mask & np.isfinite(band)]
                prod_rec[f"mean_{name}_marsh"] = round(float(np.nanmean(mv)), 5) if mv.size else None
            for nm, idx in (("ndvi", ndvi), ("ndwi", ndwi)):
                a = idx[valid & np.isfinite(idx)]
                m = idx[marsh_mask & np.isfinite(idx)]
                prod_rec[f"{nm}_all_q25_50_75"] = [round(float(np.percentile(a, q)), 4)
                                                   for q in (25, 50, 75)] if a.size else None
                prod_rec[f"{nm}_marsh_q25_50_75"] = [round(float(np.percentile(m, q)), 4)
                                                     for q in (25, 50, 75)] if m.size else None
            # model response in stratum (descriptive link to P6.2)
            pid = p["product_id"]
            if pid in PROB:
                pm = PROB[pid]
                prod_rec["mean_prob_all"] = round(float(np.nanmean(pm)), 5)
                mp = pm[marsh_mask & np.isfinite(pm)]
                prod_rec["mean_prob_marsh"] = round(float(np.nanmean(mp)), 5) if mp.size else None
            rec["products"].append(prod_rec)
            # region strata (per product marsh stratum NDVI/NDWI medians)
            for nm, idx in (("ndvi", ndvi), ("ndwi", ndwi)):
                m = idx[marsh_mask & np.isfinite(idx)]
                if m.size:
                    region_strata[cp["region"]][nm].extend(m[:: max(1, m.size // 20000)].tolist())
            for i, name in enumerate(BAND_NAMES):
                band = bands[i]
                mv = band[marsh_mask & np.isfinite(band)]
                if mv.size:
                    region_strata[cp["region"]][name].extend(mv[:: max(1, mv.size // 20000)].tolist())

        wf = worth_fraction(cell_id, g)
        rec["worthington_tidal_marsh_fraction"] = round(wf, 4) if wf is not None else None
        if cp["region"] == "AUSTRALIA":
            rec["dea"] = dea_fraction(cell_id, g)
        data["cells"][cell_id] = rec
        print(cell_id, "worth:", rec["worthington_tidal_marsh_fraction"],
              "dea:", (rec.get("dea") or {}).get("class4_saltmarsh_fraction"), flush=True)

    for region, d in region_strata.items():
        agg = {}
        for k, vals in d.items():
            v = np.asarray(vals, dtype=np.float64)
            agg[k] = {"mean": round(float(v.mean()), 5), "std": round(float(v.std()), 5),
                      "q10": round(float(np.percentile(v, 10)), 4),
                      "q50": round(float(np.percentile(v, 50)), 4),
                      "q90": round(float(np.percentile(v, 90)), 4), "n": int(v.size)}
        data["region_aggregates"][region] = agg

    json.dump(data, open(os.path.join(P6, "p6_3_representation_data.json"), "w"), indent=1)
    print("data written")

    # ---------------------------------------------------------------- figures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    regions = ["US_ATLANTIC_GULF", "UK_NW_EUROPE", "US_PACIFIC", "AUSTRALIA"]
    labels = {"US_ATLANTIC_GULF": "US Atlantic/Gulf\n(native S. alterniflora)",
              "UK_NW_EUROPE": "UK/NW Europe\n(introduced S. anglica / x townsendii)",
              "US_PACIFIC": "US Pacific\n(native S. foliosa + hybrid)",
              "AUSTRALIA": "Australia\n(introduced S. anglica)"}
    colors = {"US_ATLANTIC_GULF": "#1a9641", "UK_NW_EUROPE": "#2c7bb6",
              "US_PACIFIC": "#d7191c", "AUSTRALIA": "#e08214"}

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), facecolor="white")
    for reg in regions:
        ndvi = np.array(region_strata[reg]["ndvi"], dtype=np.float64)
        ndwi = np.array(region_strata[reg]["ndwi"], dtype=np.float64)
        axes[0].hist(np.clip(ndvi, -0.2, 0.95), bins=60, histtype="step", density=True,
                     color=colors[reg], lw=1.6, label=labels[reg].replace("\n", " "))
        axes[1].hist(np.clip(ndwi, -0.6, 0.6), bins=60, histtype="step", density=True,
                     color=colors[reg], lw=1.6)
    axes[0].set_title("NDVI over marsh-plausible stratum\n(≤150 m of species occurrence points)", fontsize=9)
    axes[1].set_title("NDWI (green-NIR) over marsh-plausible stratum", fontsize=9)
    for ax in axes:
        ax.tick_params(labelsize=7)
    axes[0].legend(fontsize=6.5, loc="upper left")
    fig.suptitle("P6.3 environment characterization — 10 INTERNATIONAL_OOD_EVAL cells, S2 2021/2024, "
                 "30 m analysis grid (presence-stratified sample, NOT species masks)", fontsize=10)
    fig.text(0.5, 0.005, "Imagery: Sentinel-2 L2A via the frozen INTERNATIONAL_OOD_EVAL export (H plan). "
             "Marsh-plausible stratum = 5 px dilated occurrence-point buffer; occurrence points are evidence of presence, never pixel labels (H3 HARD-3).",
             ha="center", fontsize=6.5)
    fig.tight_layout(rect=[0, 0.05, 1, 0.93])
    fig.savefig(os.path.join(PHASE2, "INTL_REPRESENTATION_FIG1_SPECTRAL.png"), dpi=130, facecolor="white")
    plt.close(fig)

    # fig2: per-cell Worthington fraction + DEA saltmarsh + model mean prob in stratum
    cells = list(data["cells"].keys())
    worth = [data["cells"][c].get("worthington_tidal_marsh_fraction") or 0.0 for c in cells]
    prob_marsh = []
    for c in cells:
        vals = [p.get("mean_prob_marsh") for p in data["cells"][c]["products"] if p.get("mean_prob_marsh") is not None]
        prob_marsh.append(float(np.mean(vals)) if vals else 0.0)
    x = np.arange(len(cells))
    fig, ax = plt.subplots(figsize=(12, 4.4), facecolor="white")
    ax.bar(x - 0.2, worth, width=0.4, color="#2c7bb6", label="Worthington 2020 tidal-marsh fraction of cell (S5 background)")
    ax.bar(x + 0.2, prob_marsh, width=0.4, color="#d7191c",
           label="China-trained model mean P(Spartina-positive) in marsh stratum (presence-only response)")
    ax.set_xticks(x)
    ax.set_xticklabels([c.replace("IH10K-", "") for c in cells], rotation=55, fontsize=6.5, ha="right")
    ax.set_ylabel("fraction / mean probability", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.legend(fontsize=7)
    ax.set_title("P6.3/I2 per-cell: generic-marsh background coverage vs frozen-model response\n"
                 "generic-marsh fraction is environmental background (never species truth); model response is presence-only, never IoU", fontsize=9.5)
    fig.text(0.5, 0.005, WORTH_LICENSE, ha="center", fontsize=6)
    fig.tight_layout(rect=[0, 0.04, 1, 0.92])
    fig.savefig(os.path.join(PHASE2, "INTL_REPRESENTATION_FIG2_MARSH_BACKGROUND.png"), dpi=130, facecolor="white")
    plt.close(fig)
    print("figures written")


if __name__ == "__main__":
    main()
