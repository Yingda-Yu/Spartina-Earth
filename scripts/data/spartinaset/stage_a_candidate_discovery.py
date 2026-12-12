#!/usr/bin/env python3
"""Stage A candidate discovery (Phase III P0 — SpartinaSet).

Discovers candidate coastal spatial units from LOCAL licensed reference
products only (no GEE, no new exports, no sealed-label access):

  REF-A  GEODATA-SPARTINA-2015 national 30 m raster
         (old datasets/30mSpartinaChina/...2015...tif, EPSG:32650,
          value 1 = Spartina, nodata 255; local-copy use for strata
          geometry established in china_spartina_label_products_v0.csv)
  REF-B  CM-SSM-2020 national vectors (Zenodo record, byte-verified,
          SOURCE_LICENSE_CONFLICT -> EXTERNAL_REFERENCE_ONLY: used for
          research comparison/strata geometry only, never training)

Candidate universe: production-eligible cells of the frozen 3,319-cell
pool MINUS the 53-cell v0.2 panel (labels landed) MINUS the 24-cell
sealed Reserve (geometry-only distance checks permitted) MINUS the 30
existing GOLD candidates.

Outputs (datasets/spartinaset/):
  SPARTINASET_CANDIDATE_REGISTRY.csv   all computed candidate cells
  SPARTINASET_SPATIAL_SUPPORT_REPORT.md
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform as warp_transform
from scipy import ndimage

REPO = Path("/data/yingda/Spartina-Earth")
OUT = REPO / "datasets/spartinaset"
GEODATA_TIF = (REPO / "old datasets/30mSpartinaChina/"
               "30m分辨率中国互花米草空间分布数据集(2015年)-数据实体/"
               "30m中国互花米草空间分布数据集(2015年)-数据实体.tif")
CMSSM_SHP = REPO / "old datasets/30mSpartinaChina/2020/CM-SSM/CM-SSM.shp"
CELLS_CSV = REPO / "datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv"
REGISTRY_CSV = OUT / "SPARTINASET_REGISTRY.csv"
RESERVE_TXT = (REPO / "benchmarks/spartinashift/v1_benchmark/"
               "BENCHMARK_V1_RESERVE_CELLS.txt")
PANEL_CSV = REPO / "benchmarks/spartinashift/v0_2/v02_cell_panel.csv"
GOLD_CSV = (REPO / "benchmarks/spartinashift/v1_benchmark/phase2/"
            "GOLD_NEW_CANDIDATE_REGISTRY.csv")

CELL_M = 10000.0
HALF = CELL_M / 2
MARGIN_PX = 60          # ±1800 m margin around the 10 km window
POS_VALUE = 1
NODATA = 255


def parse_rc(cell_id: str):
    # CNA10K-R{row}-C{col} with zero padding
    r, c = cell_id.split("-")[1], cell_id.split("-")[2]
    return int(r[1:]), int(c[1:])


def haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(math.radians, (lon1, lat1, lon2, lat2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def main():
    t0 = datetime.now(timezone.utc)
    cells = [c for c in csv.DictReader(open(CELLS_CSV))
             if c["production_eligible"] in ("True", "true", "TRUE")]
    panel = {r["cell_id"] for r in csv.DictReader(open(PANEL_CSV))}
    reserve = {l.strip() for l in open(RESERVE_TXT) if l.strip()}
    gold = {r.get("cell_id") or r.get("candidate_id")
            for r in csv.DictReader(open(GOLD_CSV))}
    reg = {r["spatial_id"]: r for r in csv.DictReader(open(REGISTRY_CSV))}
    exclude = panel | reserve | gold
    universe = [c for c in cells if c["cell_id"] not in exclude]
    print(f"universe: {len(universe)} cells "
          f"(eligible {len(cells)} - panel {len(panel)} - reserve {len(reserve)}"
          f" - gold {len(gold)})")

    # reference geometry for distances
    by_id = {c["cell_id"]: c for c in csv.DictReader(open(CELLS_CSV))}
    panel_ids = list(panel)
    dev_train = [r["spatial_id"] for r in reg.values()
                 if r["development_eligibility"] == "YES"
                 and r["evaluation_eligibility"] == "NO_TRAIN_ONLY"]
    dev_val = [r["spatial_id"] for r in reg.values()
               if r["evaluation_eligibility"] == "YES_DEV_VAL"]
    dev_test = [r["spatial_id"] for r in reg.values()
                if r["evaluation_eligibility"] == "EXPLORATORY_ONLY"]

    def dmin(cid, others):
        if not others:
            return ""
        lon, lat = (float(by_id[cid]["center_lon"]),
                    float(by_id[cid]["center_lat"]))
        return round(min(haversine_km(lon, lat,
                                      float(by_id[o]["center_lon"]),
                                      float(by_id[o]["center_lat"]))
                         for o in others), 3)

    # ---------------- raster pass (cached) ----------------
    CACHE = REPO / "work/cache/stage_a_raster_pass.json"
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    src = rasterio.open(GEODATA_TIF)
    pos_by_cell: dict[str, dict] = {}
    strips: dict[str, dict] = defaultdict(lambda: defaultdict(set))
    if CACHE.exists():
        blob = json.load(open(CACHE))
        pos_by_cell = blob["pos_by_cell"]
        strips = defaultdict(lambda: defaultdict(set),
                             {k: defaultdict(set, {kk: set(vv) if vv else set()
                                                   for kk, vv in v.items()})
                              for k, v in blob["strips"].items()})
        print(f"loaded raster-pass cache ({len(pos_by_cell)} cells)")
    else:
        order = sorted(range(len(universe)),
                       key=lambda i: float(universe[i]["center_lat"]), reverse=True)
        n_cov = 0
        for k, i in enumerate(order):
            c = universe[i]
            cid = c["cell_id"]
            xs, ys = warp_transform("EPSG:4326", src.crs,
                                    [float(c["center_lon"])],
                                    [float(c["center_lat"])])
            x0, y0 = xs[0], ys[0]
            row, col = src.index(x0, y0)
            w = 333 + 2 * MARGIN_PX
            r0, c0 = row - w // 2, col - w // 2
            if (r0 + w < 0 or c0 + w < 0 or r0 > src.height or c0 > src.width):
                pos_by_cell[cid] = {"covered": False}
                continue
            win = rasterio.windows.Window(max(c0, 0), max(r0, 0),
                                          min(w, src.width - max(c0, 0)),
                                          min(w, src.height - max(r0, 0)))
            a = src.read(1, window=win)
            pos = (a == POS_VALUE)
            if not pos.any():
                pos_by_cell[cid] = {"covered": True, "pos_px": 0}
                continue
            n_cov += 1
            oy = max(r0, 0) - r0
            ox = max(c0, 0) - c0
            inner = pos[oy:oy + 333, ox:ox + 333]
            npos = int(inner.sum())
            lbl, nlab = ndimage.label(inner, structure=np.ones((3, 3)))
            sizes = np.bincount(lbl.ravel())[1:] if nlab else np.array([])
            n_bnd = int((inner & ~ndimage.binary_erosion(inner,
                                                         np.ones((3, 3)))).sum())
            pos_by_cell[cid] = {
                "covered": True, "pos_px": npos,
                "pos_km2": npos * 900 / 1e6,
                "pos_frac": npos / inner.size,
                "patch_count": int(nlab),
                "patch_median_px": float(np.median(sizes)) if len(sizes) else 0,
                "patch_max_px": int(sizes.max()) if len(sizes) else 0,
                "boundary_px": n_bnd,
                "boundary_complexity": n_bnd / max(math.sqrt(npos), 1.0),
            }
            iy0, iy1 = oy, oy + 333
            def strip(cols):
                sub = pos[iy0:iy1, cols[0]:cols[1]]
                rows = np.where(sub.any(axis=1))[0]
                return set((rows + iy0).tolist())
            strips[cid]["W"] = strip((ox - 2, ox))
            strips[cid]["E"] = strip((ox + 333, ox + 333 + 2))
            subn = pos[max(oy - 2, 0):oy, ox:ox + 333]
            subs = pos[oy + 333:oy + 335, ox:ox + 333]
            strips[cid]["N"] = set((np.where(subn.any(axis=1))[0]
                                    + max(oy - 2, 0)).tolist())
            strips[cid]["S"] = set((np.where(subs.any(axis=1))[0]
                                    + oy + 333).tolist())
            if k % 300 == 0:
                print(f"  raster {k}/{len(order)}", flush=True)
        src.close()
        json.dump({"pos_by_cell": pos_by_cell,
                   "strips": {k: {kk: sorted(vv) for kk, vv in v.items()}
                              for k, v in strips.items()}},
                  open(CACHE, "w"))
        print("raster-pass cache saved")
    print(f"raster pass: {sum(1 for v in pos_by_cell.values() if v.get('covered'))} cells in raster footprint, "
          f"{sum(1 for v in pos_by_cell.values() if v.get('pos_px'))} with GEODATA positives")

    # ---------------- complex union-find (same Spartina complex) ----------------
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    cids = [c["cell_id"] for c in universe]
    idset = set(cids)
    OPP = {"E": "W", "W": "E", "N": "S", "S": "N"}
    for cid in cids:
        if cid not in pos_by_cell or not pos_by_cell[cid].get("pos_px"):
            continue
        r, col = parse_rc(cid)
        for edge, (dr, dc) in {"E": (0, 1), "W": (0, -1),
                               "N": (-1, 0), "S": (1, 0)}.items():
            nb = f"CNA10K-R{r + dr:05d}-C{col + dc:05d}"
            if nb not in idset or nb not in pos_by_cell \
                    or not pos_by_cell[nb].get("pos_px"):
                continue
            mine, theirs = strips[cid][edge], strips[nb][OPP[edge]]
            if not mine or not theirs:
                continue
            if min(abs(a - b) for a in mine for b in theirs) <= 2:
                union(cid, nb)

    complexes = defaultdict(list)
    for cid in cids:
        if cid in pos_by_cell and pos_by_cell[cid].get("pos_px"):
            complexes[find(cid)].append(cid)

    # ---------------- CM-SSM vector pass ----------------
    import geopandas as gpd
    cmssm = gpd.read_file(CMSSM_SHP)[["geometry", "name"]]
    cmssm["area_km2"] = cmssm.geometry.area / 1e6
    sindex = cmssm.sindex
    cand = []
    for c in universe:
        cid = c["cell_id"]
        lon, lat = float(c["center_lon"]), float(c["center_lat"])
        dx = HALF / (111320.0 * max(math.cos(math.radians(lat)), 1e-6))
        dy = HALF / 110574.0
        xs, ys = warp_transform("EPSG:4326", cmssm.crs,
                                [lon - dx, lon + dx, lon, lon],
                                [lat - dy, lat + dy, lat + dy, lat - dy])
        bbox = (min(xs), min(ys), max(xs), max(ys))
        from shapely.geometry import box as sbox
        gbox = sbox(*bbox)
        hit = list(sindex.query(gbox, predicate="intersects"))
        cm_area, cm_n, cm_prov = 0.0, 0, ""
        if hit:
            sub = cmssm.iloc[hit]
            inter = sub.geometry.intersection(gbox)
            cm_area = float(inter.area.sum()) / 1e6
            cm_n = int((inter.area > 0).sum())
            names = sub.loc[inter.area > 0, "name"]
            cm_prov = "|".join(sorted(set(names))) if len(names) else ""
        d = pos_by_cell.get(cid, {"covered": False})
        gpos = d.get("pos_px", 0) or 0
        cand.append({
            "spatial_id": cid,
            "province": reg.get(cid, {}).get("province", "UNKNOWN"),
            "ecological_region": reg.get(cid, {}).get("coastal_ecological_region",
                                                      "UNKNOWN"),
            "center_lon": lon, "center_lat": lat,
            "geodata2015_covered": d.get("covered", False),
            "geodata2015_pos_px": gpos,
            "geodata2015_pos_km2": d.get("pos_km2", 0.0),
            "geodata2015_pos_fraction": d.get("pos_frac", 0.0),
            "geodata2015_patch_count": d.get("patch_count", 0),
            "geodata2015_patch_median_px": d.get("patch_median_px", 0.0),
            "geodata2015_patch_max_px": d.get("patch_max_px", 0),
            "geodata2015_boundary_px": d.get("boundary_px", 0),
            "geodata2015_boundary_complexity": d.get("boundary_complexity", 0.0),
            "cmssm2020_pos_km2": round(cm_area, 6),
            "cmssm2020_patch_count": cm_n,
            "cmssm2020_provinces": cm_prov,
            "any_reference_positive": bool(gpos > 0 or cm_area > 0),
            "complex_id": find(cid) if (cid in parent) else "",
            "km_to_nearest_train": dmin(cid, dev_train),
            "km_to_nearest_val": dmin(cid, dev_val),
            "km_to_nearest_test": dmin(cid, dev_test),
            "km_to_reserve_geometry_only": dmin(cid, sorted(reserve)),
            "km_to_nearest_panel_cell": dmin(cid, sorted(panel)),
            "sensor_availability": "UNKNOWN_UNTIL_ACQUISITION_PLANNING",
            "temporal_coverage": (
                f"murray_intertidal_frac={reg.get(cid, {}).get('positive_area_km2', '')}"
                if False else "INTERMITTENT_CONTEXT_ONLY"),
            "label_provenance": (
                "GEODATA-SPARTINA-2015 (portal terms, read-only strata geometry); "
                "CM-SSM-2020 (EXTERNAL_REFERENCE_ONLY, research comparison)"),
            "dedup_status": "",
            "complex_member_count": 0,
            "complex_pos_km2": 0.0,
        })

    # ---------------- dedup: keep independent units within complexes ----------------
    for comp, members in complexes.items():
        area = sum(pos_by_cell[m].get("pos_km2", 0) or 0 for m in members)
        quota = max(1, int(math.ceil(area / 4.0)))  # 1 unit per ≥4 km² complex
        ranked = sorted(members,
                        key=lambda m: pos_by_cell[m].get("pos_km2", 0) or 0,
                        reverse=True)
        kept = set()
        for m in ranked:
            if len(kept) >= quota:
                break
            r1, c1 = parse_rc(m)
            far = True
            for k2 in kept:
                r2, c2 = parse_rc(k2)
                if abs(r1 - r2) + abs(c1 - c2) <= 2:  # ≥2 km grid separation
                    far = False
                    break
            if far:
                kept.add(m)
        for m in members:
            row = next(x for x in cand if x["spatial_id"] == m)
            row["dedup_status"] = ("INDEPENDENT_UNIT" if m in kept
                                   else "SAME_COMPLEX_NEIGHBOR")
            row["complex_member_count"] = len(members)
            row["complex_pos_km2"] = round(area, 4)

    with open(OUT / "SPARTINASET_CANDIDATE_REGISTRY.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cand[0].keys()))
        w.writeheader()
        w.writerows(cand)

    n_pos = sum(1 for x in cand if x["any_reference_positive"]
                and x["dedup_status"] == "INDEPENDENT_UNIT")
    n_pos_all = sum(1 for x in cand if x["any_reference_positive"])
    summary = {
        "generated_utc": t0.isoformat(),
        "universe_cells": len(cand),
        "cells_with_reference_positive": n_pos_all,
        "independent_positive_units": n_pos,
        "complexes": len(complexes),
        "target": {"candidates": 500, "positive_supported_min": 200},
        "reference_products": {
            "GEODATA-SPARTINA-2015": "local national 30 m raster (EPSG:32650)",
            "CM-SSM-2020": "local verified national vectors (EPSG:32650, 593.71 km2)",
            "CMSA": "local CMSA zip contains a Taizhou demo subset only — "
                    "national CMSA requires purpose-registered download "
                    "(recorded, NOT used here)",
        },
        "coverage_limits": "single-UTM-zone products cover lon ≈108.1-120.9°E; "
                           "far-Liaoning cells outside this footprint recorded "
                           "as geodata2015_covered=false",
    }
    json.dump(summary, open(OUT / "SPARTINASET_STAGE_A_SUMMARY.json", "w"),
              indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k != "reference_products"}, indent=1))


if __name__ == "__main__":
    main()
