#!/usr/bin/env python3
"""Phase V P3 small-patch resolution analysis (research Q3).

Measures the REAL patch-size distribution of positive S. alterniflora
regions on the 30 m analysis grid from the binary labels of the actual
P3 training items (the k=100_s42 cluster-stratified selection, identical
item set to FM_*/B_*_k100_clu_s42 runs) and the 16 frozen holdout cells,
then compares against foundation-model token footprints:

  Prithvi-EO-2.0-300M: 16 px x 30 m = 480 m token side -> 256 px / 23.04 ha
  AnySat (patch_size=30 m): 1 px x 30 m = 30 m token side -> 1 px / 0.09 ha

CPU-only; reuses run_phase5_b_scaling loaders (no fork).

Usage: python run_phase5_p3_small_patch.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

import run_phase5_b_scaling as bs  # noqa: E402

OUT = REPO / "work/experiments_phase3/p3_foundation_models"
OUT.mkdir(parents=True, exist_ok=True)

PX_HA = 0.09                     # 30 m x 30 m = 900 m2 = 0.09 ha
PRITHVI_TOKEN_PX = 256           # 16 px token side on the 30 m grid
ANYSAT_TOKEN_PX = 1
AREA_THRESHOLDS_PX = [1, 4, 16, 64, 128, 256, 1024]


def patch_stats(items: list[dict], tag: str) -> dict:
    from scipy import ndimage
    areas_all: list[int] = []
    per_region: dict[str, list[int]] = {}
    per_cell: dict[str, dict] = {}
    n_pos_px = 0
    n_pos_px_subtoken = 0
    for it in items:
        s = bs.load_any_sample(it["cell_id"], it["product_id"],
                               it["source_key"], it["region"])
        pos = (s.label == 1) & s.eval_mask
        if not pos.any():
            continue
        lab_cc, n = ndimage.label(pos, structure=np.ones((3, 3), dtype=int))
        if n == 0:
            continue
        sizes = np.bincount(lab_cc.ravel())[1:]
        areas_all.extend(int(a) for a in sizes)
        per_region.setdefault(it["region"], []).extend(
            int(a) for a in sizes)
        n_pos_px += int(pos.sum())
        n_pos_px_subtoken += int(sizes[sizes < PRITHVI_TOKEN_PX].sum())
        cell = per_cell.setdefault(it["cell_id"], {"n_components": 0,
                                                   "areas_px": []})
        cell["n_components"] += n
        cell["areas_px"].extend(int(a) for a in sizes)

    def dist(areas: list[int]) -> dict:
        a = np.asarray(areas, dtype=np.int64)
        if a.size == 0:
            return {"n_components": 0}
        return {
            "n_components": int(a.size),
            "area_ha_mean": round(float(a.mean() * PX_HA), 4),
            "area_ha_p50": round(float(np.percentile(a, 50) * PX_HA), 4),
            "area_ha_p90": round(float(np.percentile(a, 90) * PX_HA), 4),
            "area_ha_p95": round(float(np.percentile(a, 95) * PX_HA), 4),
            "area_ha_p99": round(float(np.percentile(a, 99) * PX_HA), 4),
            "area_ha_max": round(float(a.max() * PX_HA), 4),
            "frac_components_below_token": {
                str(t): round(float((a < t).mean()), 4)
                for t in AREA_THRESHOLDS_PX},
        }

    a = np.asarray(areas_all, dtype=np.int64)
    return {
        "tag": tag,
        "n_items": len(items),
        "n_items_with_positive": sum(
            1 for c in per_cell.values() if c["areas_px"]),
        "n_components": int(a.size),
        "n_positive_px": n_pos_px,
        "distribution": dist(areas_all),
        "by_region": {r: dist(v) for r, v in sorted(per_region.items())},
        "positive_px_fraction_below_1_prithvi_token": (
            round(n_pos_px_subtoken / n_pos_px, 4) if n_pos_px else None),
        "per_cell_summary": {
            cid: {"n_components": c["n_components"],
                  "area_ha_max": round(float(max(c["areas_px"]) * PX_HA), 3),
                  "area_ha_median": round(
                      float(np.median(c["areas_px"]) * PX_HA), 3)}
            for cid, c in sorted(per_cell.items())},
    }


def main() -> None:
    t0 = dt.datetime.now(dt.timezone.utc)
    queue = bs.load_queue()
    units = bs.select_units(queue, {"mode": "clu", "k": 100, "seed": 42})
    train_items = bs.build_items(units)
    _val, hold_items = bs.load_eval_items()

    print(f"measuring {len(train_items)} train items + {len(hold_items)} "
          "holdout items ...", flush=True)
    tr = patch_stats(train_items, "P3_train_items_k100_clu_s42")
    ho = patch_stats(hold_items, "frozen_holdout16")

    doc = {
        "document": "P3 small-patch resolution analysis (research Q3)",
        "generated_utc": t0.isoformat(),
        "git_sha": bs.git_sha(),
        "analysis_grid": "30 m (ANALYSIS_M), labels via dataset.binary_label "
                         "(CMSA_2020, y=fraction>=0.90), 8-connectivity "
                         "connected components on (label==1)&eval_mask",
        "token_reference": {
            "prithvi_eo_2_0_300m": {
                "patch_px_on_30m_grid": 16,
                "token_side_m": 480,
                "token_area_px": PRITHVI_TOKEN_PX,
                "token_area_ha": round(PRITHVI_TOKEN_PX * PX_HA, 2),
                "note": "Prithvi token decisions are upsampled x16 bilinear "
                        "to the 30 m grid in the P3 harness; any positive "
                        "region smaller than one token cannot occupy a "
                        "distinct prediction token"},
            "anysat_base": {
                "patch_px_on_30m_grid": 1,
                "token_side_m": 30,
                "token_area_px": ANYSAT_TOKEN_PX,
                "token_area_ha": PX_HA,
                "note": "patch_size=30 m maps one token to one 30 m "
                        "analysis pixel (D2 audit convention)"},
        },
        "train_items": tr,
        "holdout16": ho,
    }
    out = OUT / "small_patch_stats.json"
    json.dump(doc, open(out, "w"), indent=1)
    print("wrote", out)
    for tag, st in (("TRAIN", tr), ("HOLDOUT", ho)):
        d = st["distribution"]
        print(f"{tag}: components={d['n_components']} "
              f"p50={d['area_ha_p50']} ha p90={d['area_ha_p90']} "
              f"p95={d['area_ha_p95']} max={d['area_ha_max']} ha "
              f"| frac<1 token(<256px)={d['frac_components_below_token']['256']} "
              f"| pos_px<1 token={st['positive_px_fraction_below_1_prithvi_token']}",
              flush=True)


if __name__ == "__main__":
    main()
