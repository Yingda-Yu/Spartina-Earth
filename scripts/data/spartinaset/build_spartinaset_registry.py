#!/usr/bin/env python3
"""Build the SpartinaSet authoritative dataset registry (Phase III P0).

Outputs (datasets/spartinaset/):
  SPARTINASET_REGISTRY.csv          one row per spatial unit (21 mandated fields)
  SPARTINASET_REGISTRY_SCHEMA.md    field + pool definitions
  SPARTINASET_POOL_MANIFEST.json    pool memberships + counts
  SPARTINASET_LEAKAGE_AUDIT.json    cross-pool disjointness + min distances
  SPARTINASET_REGISTRY_CHECKSUM.json

Read-only inputs; Reserve is used by cell-id membership ONLY (labels never read).
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import geopandas as gpd
import numpy as np

REPO = Path("/data/yingda/Spartina-Earth")
OUT = REPO / "datasets/spartinaset"
OUT.mkdir(parents=True, exist_ok=True)

CELLS_CSV = REPO / "datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv"
PANEL_CSV = REPO / "benchmarks/spartinashift/v0_2/v02_cell_panel.csv"
SUPPORTS_CSV = REPO / "datasets/manifests/benchmark_v1_label_supports_v1.csv"
DEV_CELLS = REPO / "datasets/manifests/benchmark_v1_dev_cells.csv"
SPLIT_MANIFEST = REPO / ("benchmarks/spartinashift/v1_benchmark/"
                         "BENCHMARK_V1_SPLIT_MANIFEST.json")
RESERVE_TXT = REPO / ("benchmarks/spartinashift/v1_benchmark/"
                      "BENCHMARK_V1_RESERVE_CELLS.txt")
GOLD_CSV = (REPO / "benchmarks/spartinashift/v1_benchmark/phase2/"
            "GOLD_NEW_CANDIDATE_REGISTRY.csv")
DISAGREE_CSV = (REPO / "benchmarks/spartinashift/v1_benchmark/phase2/"
                "LABEL_DISAGREEMENT_ROWS.csv")
NE_ADMIN1 = REPO / "work/external/naturalearth_10m_admin1/ne_10m_admin_1_states_provinces.zip"
LABEL_PRODUCTS = REPO / "datasets/manifests/china_spartina_label_products_v0.csv"

REGISTRY_CRS = "EPSG:4326"
CELL_HALF_M = 5000.0  # 10 km grid

REGION_BY_PROVINCE = {
    "Liaoning": "Bohai_Sea", "Hebei": "Bohai_Sea", "Tianjin": "Bohai_Sea",
    "Shandong": "Bohai_Sea",
    "Jiangsu": "Yellow_Sea", "Shanghai": "Yellow_Sea",
    "Zhejiang": "East_China_Sea", "Fujian": "East_China_Sea",
    "Guangdong": "South_China_Sea", "Guangxi": "South_China_Sea",
    "Hainan": "South_China_Sea", "Hong Kong": "South_China_Sea",
    "Macao": "South_China_Sea", "Taiwan": "East_China_Sea",
}


def haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0088 * 2 * np.arcsin(np.sqrt(a))


def bbox_wkt(lon, lat):
    dx = CELL_HALF_M / (111320.0 * max(math.cos(math.radians(lat)), 1e-6))
    dy = CELL_HALF_M / 110574.0
    x0, x1 = lon - dx, lon + dx
    y0, y1 = lat - dy, lat + dy
    return (f"POLYGON(({x0:.6f} {y0:.6f},{x1:.6f} {y0:.6f},"
            f"{x1:.6f} {y1:.6f},{x0:.6f} {y1:.6f},{x0:.6f} {y0:.6f}))")


def main():
    cells = list(csv.DictReader(open(CELLS_CSV)))
    panel = {r["cell_id"]: r for r in csv.DictReader(open(PANEL_CSV))}
    supports = defaultdict(dict)
    for r in csv.DictReader(open(SUPPORTS_CSV)):
        supports[r["cell_id"]][r["source"]] = r
    dev = {r["cell_id"] for r in csv.DictReader(open(DEV_CELLS))}
    sm = json.load(open(SPLIT_MANIFEST))
    roles = sm.get("cells", sm)
    reserve_ids = [l.strip() for l in open(RESERVE_TXT) if l.strip()]
    gold = list(csv.DictReader(open(GOLD_CSV)))
    gold_ids = {r.get("cell_id") or r.get("candidate_id") for r in gold}
    disagree = defaultdict(dict)
    for r in csv.DictReader(open(DISAGREE_CSV)):
        c = r["cell_id"]
        disagree[c][r["pair"]] = r.get("disagreement_fraction") or r.get("jaccard")

    # province for every cell via NE admin1 point-in-polygon (panel CSV
    # values take precedence; NE used only for non-panel cells)
    gdf = gpd.GeoDataFrame(
        [c["cell_id"] for c in cells],
        geometry=gpd.points_from_xy([float(c["center_lon"]) for c in cells],
                                    [float(c["center_lat"]) for c in cells]),
        crs=REGISTRY_CRS, columns=["cell_id"])
    admin = gpd.read_file(NE_ADMIN1)[["name", "geometry"]]
    admin_all = gpd.read_file(NE_ADMIN1)
    if "admin" in admin_all.columns:
        admin = admin_all.loc[admin_all["admin"] == "China", ["name", "geometry"]]
    joined = gpd.sjoin(gdf, admin, how="left", predicate="within")
    prov_by_cell = dict(zip(joined["cell_id"], joined["name"]))
    # nearest-province fallback for offshore points (within ~20 km of land)
    def _has_prov(cid):
        v = prov_by_cell.get(cid)
        return v is not None and v == v

    miss = gdf[~gdf["cell_id"].isin({k for k in prov_by_cell if _has_prov(k)})]
    if len(miss):
        jn = gpd.sjoin_nearest(miss, admin, how="left", max_distance=0.5)
        for cid, nm in zip(jn["cell_id"], jn["name"]):
            if not _has_prov(cid) and nm == nm:
                prov_by_cell[cid] = nm

    rows = []
    pool_of = {}
    for c in cells:
        cid = c["cell_id"]
        if cid in reserve_ids:
            pool = "P4_SEALED_RESERVE"
        elif cid in dev and cid in (roles.get("test") or []):
            pool = "P3_PREVIOUSLY_EVALUATED_TEST"
        elif cid in dev and cid in (roles.get("validation") or []):
            pool = "P2_DEV_VALIDATION"
        elif cid in dev:
            pool = "P1_DEV_TRAINING"
        elif cid in gold_ids:
            pool = "P5_GOLD_CANDIDATES"
        elif c.get("production_eligible") in ("True", "true", "TRUE"):
            pool = "P6_UNLABELED_PRETRAIN_POOL"
        else:
            pool = "P0_NOT_ELIGIBLE"
        pool_of[cid] = pool

        lon, lat = float(c["center_lon"]), float(c["center_lat"])
        prov = panel.get(cid, {}).get("province") or prov_by_cell.get(cid) or "UNKNOWN"
        if not isinstance(prov, str) or prov in ("nan", ""):
            prov = "UNKNOWN"
        p = panel.get(cid)
        sup = supports.get(cid, {})
        ref_sources = sorted(sup.keys()) if sup else (
            ["CMSA_2020", "GEODATA_2015", "GEODATA_2020", "CMSA_2021",
             "CM-SSM_2020"] if p else [])
        pos_area = max((float(v["positive_area_km2_in_cell"] or 0)
                        for v in sup.values()), default="")
        pos_frac = ""
        n_unknown_px = sum(int(v.get("n_unknown") or 0) for v in sup.values())
        n_total_px = sum(int(v.get("n_total") or 0) for v in sup.values())
        unknown_km2 = (n_unknown_px * 900 / 1e6) if n_total_px else ""
        if p:
            pos_area = p.get("max_pos_area_km2") or pos_area
        sens = []
        if p:
            for col, name in (("s2_autumn_full_2020", "S2_2020"),
                              ("s2_autumn_full_2021", "S2_2021"),
                              ("s1_autumn_full_2020", "S1_2020"),
                              ("s1_autumn_full_2021", "S1_2021"),
                              ("landsat_autumn_full_2015", "L8_2015"),
                              ("landsat_autumn_full_2020", "L8_2020")):
                if (p.get(col) or "").lower() in ("true", "1"):
                    sens.append(name)
        # license from the source registry (per-source; join names)
        lic = "SEE_LABEL_SOURCE_REGISTRY" if ref_sources else "NONE"
        dis = disagree.get(cid, {})
        dis_str = ";".join(f"{k}={v}" for k, v in sorted(dis.items())) or (
            "NOT_COMPUTED" if pool != "P6_UNLABELED_PRETRAIN_POOL" else "NO_LABEL")
        qa = "PASS_GRID_ALIGNED" if sup and all(
            v.get("grid_alignment") == "ALIGNED" for v in sup.values()) else (
            "LABELS_NOT_LANDED" if not sup else "QA_INCOMPLETE")
        rec = {
            "spatial_id": cid,
            "geometry_wkt_epsg4326": bbox_wkt(lon, lat),
            "crs": f"registry={REGISTRY_CRS};analysis_utm={c.get('utm_zone') or 'UNKNOWN'}",
            "province": prov,
            "coastal_ecological_region": REGION_BY_PROVINCE.get(prov, "UNKNOWN"),
            "reference_label_source": "|".join(ref_sources) or "NONE",
            "reference_year": "|".join(s.split("_")[-1] for s in ref_sources) or "NONE",
            "label_tier": ("SILVER" if sup else
                           ("RESERVED_SEALED" if pool == "P4_SEALED_RESERVE" else
                            ("CANDIDATE" if pool == "P5_GOLD_CANDIDATES" else "NONE"))),
            "label_license": lic,
            "positive_area_km2": pos_area,
            "positive_fraction": pos_frac,
            "negative_evidence": ("source-background-defined" if sup else
                                  ("SEALED_NOT_READ" if pool == "P4_SEALED_RESERVE" else "NONE")),
            "unknown_area_km2": unknown_km2,
            "source_disagreement": dis_str,
            "available_sensors": "|".join(sens) or "UNKNOWN",
            "available_acquisition_dates": (
                "2020+2021 autumn tertiaries E/L/M" if sens else "UNKNOWN"),
            "qa_status": qa,
            "development_eligibility": "YES" if pool in ("P1_DEV_TRAINING", "P2_DEV_VALIDATION") else (
                "NO_SEALED" if pool == "P4_SEALED_RESERVE" else
                ("NO_PREVIOUSLY_EVALUATED" if pool == "P3_PREVIOUSLY_EVALUATED_TEST" else
                 "PENDING_ACQUISITION_QA")),
            "evaluation_eligibility": (
                "INDEPENDENT_CONFIRMATORY_ONLY" if pool == "P4_SEALED_RESERVE" else
                "EXPLORATORY_ONLY" if pool == "P3_PREVIOUSLY_EVALUATED_TEST" else
                "GOLD_ADJUDICATION_REQUIRED" if pool == "P5_GOLD_CANDIDATES" else
                "YES_DEV_VAL" if pool == "P2_DEV_VALIDATION" else
                "NO_TRAIN_ONLY" if pool == "P1_DEV_TRAINING" else
                "PENDING_ACQUISITION_QA"),
            "spatial_isolation_status": "",  # filled after distances
            "file_checksum": "",
        }
        rows.append(rec)

    # distances between pools (cell-center haversine, geometry-only for Reserve)
    lons = np.array([float(c["center_lon"]) for c in cells])
    lats = np.array([float(c["center_lat"]) for c in cells])
    idx = {c["cell_id"]: i for i, c in enumerate(cells)}
    pool_members = defaultdict(list)
    for r in rows:
        pool_members[r["development_eligibility"] and pool_of[r["spatial_id"]]].append(r["spatial_id"])
    pools = ["P1_DEV_TRAINING", "P2_DEV_VALIDATION", "P3_PREVIOUSLY_EVALUATED_TEST",
             "P4_SEALED_RESERVE", "P5_GOLD_CANDIDATES", "P6_UNLABELED_PRETRAIN_POOL"]
    audit = {"pool_sizes": {p: len(pool_members[p]) for p in pools},
             "pairwise_disjoint": True, "overlaps": [],
             "min_center_distance_km": {}}
    for i, a in enumerate(pools):
        for b in pools[i + 1:]:
            sa, sb = set(pool_members[a]), set(pool_members[b])
            ov = sa & sb
            if ov:
                audit["pairwise_disjoint"] = False
                audit["overlaps"].append({"a": a, "b": b, "cells": sorted(ov)})
            if sa and sb:
                ia = [idx[c] for c in sa]
                ib = [idx[c] for c in sb]
                d = haversine_km(lons[ia][:, None], lats[ia][:, None],
                                 lons[ib][None, :], lats[ib][None, :])
                audit["min_center_distance_km"][f"{a}|{b}"] = round(float(d.min()), 3)
    # per-cell isolation: min distance to any cell of a DIFFERENT restricted pool
    restricted = ["P1_DEV_TRAINING", "P2_DEV_VALIDATION",
                  "P3_PREVIOUSLY_EVALUATED_TEST", "P4_SEALED_RESERVE"]
    for r in rows:
        cid = r["spatial_id"]
        i = idx[cid]
        mypool = pool_of[cid]
        others = [idx[c] for p in restricted + ["P5_GOLD_CANDIDATES"]
                  if p != mypool for c in pool_members[p]]
        if others:
            d = haversine_km(lons[i], lats[i], lons[others], lats[others])
            r["spatial_isolation_status"] = f"min_dist_to_other_pool_km={float(d.min()):.2f}"
        else:
            r["spatial_isolation_status"] = "NO_OTHER_RESTRICTED_POOL_WITHIN_REGISTRY"
        payload = json.dumps({k: v for k, v in r.items()
                              if k != "file_checksum"}, sort_keys=True,
                             ensure_ascii=False).encode()
        r["file_checksum"] = hashlib.sha256(payload).hexdigest()

    fields = list(rows[0].keys())
    with open(OUT / "SPARTINASET_REGISTRY.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    json.dump({"pools": {p: sorted(pool_members[p]) for p in pools},
               "audit": audit,
               "generated_utc": __import__("datetime").datetime.now(
                   __import__("datetime").timezone.utc).isoformat(),
               "registry_sha256": hashlib.sha256(
                   (OUT / "SPARTINASET_REGISTRY.csv").read_bytes()).hexdigest()},
              open(OUT / "SPARTINASET_POOL_MANIFEST.json", "w"), indent=1)
    json.dump(audit, open(OUT / "SPARTINASET_LEAKAGE_AUDIT.json", "w"), indent=1)
    reg_sha = hashlib.sha256((OUT / "SPARTINASET_REGISTRY.csv").read_bytes()).hexdigest()
    json.dump({"sha256": reg_sha,
               "n_rows": len(rows), "crs": REGISTRY_CRS,
               "geometry_note": "center-derived 10km bbox approximation; "
                                "exact cell geometry for the 53-cell panel in "
                                "BENCHMARK_V1_CELL_GEOMETRY.geojson"},
              open(OUT / "SPARTINASET_REGISTRY_CHECKSUM.json", "w"), indent=1)
    print("rows:", len(rows))
    print("pool sizes:", audit["pool_sizes"])
    print("pairwise disjoint:", audit["pairwise_disjoint"])
    if audit["overlaps"]:
        print("OVERLAPS:", audit["overlaps"][:5])
    print("registry sha256:", reg_sha[:16])


if __name__ == "__main__":
    main()
