#!/usr/bin/env python3
"""Build SPARTINASET registry V2: incorporate the landed 83-cell pilot.

Registry v1 (SPARTINASET_REGISTRY.csv, sha256 f49de5a6...) is IMMUTABLE —
this builder never touches it. It reads v1 and produces:

  datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv
      3,319 rows; the 83 pilot rows updated from the frozen label supports
      (spartinaset_pilot83_label_supports_v1.csv, checksum 0fefc0bb...) and
      the acquisition-manifest shortlist isolation fields; all other rows
      byte-identical to v1 (asserted).
  datasets/spartinaset/SPARTINASET_POOL_MANIFEST_V2.json
      P6 loses the 83 pilot cells (2933 -> 2850); new pool
      P7_PILOT83_LANDED = 83.
  datasets/spartinaset/SPARTINASET_LEAKAGE_AUDIT_V2.json
      pairwise disjointness + min center distances including P7.
  datasets/spartinaset/SPARTINASET_REGISTRY_CHECKSUM_V2.json

Pilot-row semantics (V2 addendum):
  label_tier=SILVER; reference_label_source = 10 landed reference products
  (11 support rows per cell: CM-SSM 2020 at both 10 m and 30 m);
  positive_area_km2 = max over sources of in-cell positive area;
  positive_fraction = that max / 100 km2 cell area;
  unknown_area_km2 = max over the landed 30 m sources of n_unknown x 900 m2
  (single 30 m analysis grid; the 10 m CM-SSM row excluded to avoid mixing
  pixel sizes);
  source_disagreement = NOT_COMPUTED (honest: no pairwise computation run
  for pilot cells);
  available_sensors = S2|S1; available_acquisition_dates = 2020 autumn
  tertiaries E/L/M; qa_status = PASS_GRID_ALIGNED;
  development_eligibility = YES, evaluation_eligibility = YES_DEV_VAL
  (scaling experiments treat pilot cells as dev units with an internal
  20% positive-cell holdout; they are NOT independent confirmatory tests);
  spatial_isolation_status = km_to_nearest_train/val/test/reserve from the
  acquisition-manifest shortlist.

Read-only inputs; Reserve cells are never opened.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path("/data/yingda/Spartina-Earth")
OUT = REPO / "datasets/spartinaset"

REGISTRY_V1 = OUT / "SPARTINASET_REGISTRY.csv"
SUPPORTS_V1 = OUT / "spartinaset_pilot83_label_supports_v1.csv"
PILOT_CELLS = OUT / "spartinaset_pilot83_cells.csv"
ACQ_MANIFEST = OUT / "SPARTINASET_ACQUISITION_MANIFEST.json"
POOL_MANIFEST_V1 = OUT / "SPARTINASET_POOL_MANIFEST.json"
CELLS_CSV = REPO / "datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv"

SRC_DISPLAY = {  # lowercase supports key -> v1 registry naming convention
    "cmsa-2017": "CMSA_2017", "cmsa-2018": "CMSA_2018",
    "cmsa-2019": "CMSA_2019", "cmsa-2020": "CMSA_2020",
    "cmsa-2021": "CMSA_2021", "cmssm-2020": "CM-SSM_2020",
    "geodata-1990": "GEODATA_1990", "geodata-2000": "GEODATA_2000",
    "geodata-2015": "GEODATA_2015", "geodata-2020": "GEODATA_2020",
}
REGISTRY_CRS = "EPSG:4326"


def haversine_km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0088 * 2 * np.arcsin(np.sqrt(a))


def row_checksum(r):
    payload = json.dumps({k: v for k, v in r.items() if k != "file_checksum"},
                         sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def main():
    v1_bytes = REGISTRY_V1.read_bytes()
    v1_sha = hashlib.sha256(v1_bytes).hexdigest()
    assert v1_sha.startswith("f49de5a6"), f"v1 registry sha mismatch: {v1_sha}"

    rows = list(csv.DictReader(v1_bytes.decode().splitlines()))
    assert len(rows) == 3319, len(rows)

    # ---- inputs ----
    supports = defaultdict(list)
    for r in csv.DictReader(open(SUPPORTS_V1)):
        supports[r["cell_id"]].append(r)
    pilot_cells = {r["cell_id"]: r for r in csv.DictReader(open(PILOT_CELLS))}
    assert len(pilot_cells) == 83
    am = json.load(open(ACQ_MANIFEST))
    shortlist = {r["spatial_id"]: r for r in am["shortlist"]}
    pools_v1 = json.load(open(POOL_MANIFEST_V1))["pools"]

    # every pilot cell currently sits in P6 (no pool re-membership conflicts)
    for cid in pilot_cells:
        assert cid in pools_v1["P6_UNLABELED_PRETRAIN_POOL"], cid
        assert cid not in pools_v1["P4_SEALED_RESERVE"]

    centers = {c["cell_id"]: (float(c["center_lon"]), float(c["center_lat"]))
               for c in csv.DictReader(open(CELLS_CSV))}

    # ---- update pilot rows ----
    n_updated = 0
    for r in rows:
        cid = r["spatial_id"]
        if cid not in pilot_cells:
            continue
        sup = supports[cid]
        assert len(sup) == 11, (cid, len(sup))
        assert all(s["grid_alignment"] == sup[0]["grid_alignment"] for s in sup)

        srcs30 = [s for s in sup if s["support_m"] == "30"]
        srcs10 = [s for s in sup if s["support_m"] == "10"]
        assert srcs30 and srcs10

        best = max(sup, key=lambda s: float(s["positive_area_km2_in_cell"]))
        pos_area = float(best["positive_area_km2_in_cell"])
        unknown_km2 = (max(int(s["n_unknown"]) for s in srcs30) * 900) / 1e6
        utm = sup[0]["utm_zone"]
        display_names = sorted({SRC_DISPLAY[s["source"]] for s in sup})
        years = sorted({s["year"] for s in sup})
        sh = shortlist[cid]

        r["crs"] = f"registry={REGISTRY_CRS};analysis_utm={utm}"
        r["reference_label_source"] = "|".join(display_names)
        r["reference_year"] = "|".join(years)
        r["label_tier"] = "SILVER"
        r["label_license"] = "SEE_LABEL_SOURCE_REGISTRY"
        r["positive_area_km2"] = f"{pos_area:.4f}"
        r["positive_fraction"] = f"{pos_area / 100.0:.6f}"
        r["negative_evidence"] = "source-background-defined"
        r["unknown_area_km2"] = f"{unknown_km2:.4f}"
        r["source_disagreement"] = "NOT_COMPUTED"
        r["available_sensors"] = "S2|S1"
        r["available_acquisition_dates"] = "2020 autumn tertiaries E/L/M"
        r["qa_status"] = "PASS_GRID_ALIGNED"
        r["development_eligibility"] = "YES"
        r["evaluation_eligibility"] = "YES_DEV_VAL"
        r["spatial_isolation_status"] = (
            f"km_to_nearest_train={sh['km_to_nearest_train']};"
            f"km_to_nearest_val={sh['km_to_nearest_val']};"
            f"km_to_nearest_test={sh['km_to_nearest_test']};"
            f"km_to_reserve_geometry_only={sh['km_to_reserve_geometry_only']}")
        r["file_checksum"] = row_checksum(r)
        n_updated += 1
    assert n_updated == 83, n_updated

    # non-pilot rows must be byte-identical to v1 (recompute their checksums
    # from unchanged fields 1-20 and compare)
    v1_by_id = {r["spatial_id"]: r for r in csv.DictReader(
        v1_bytes.decode().splitlines())}
    for r in rows:
        if r["spatial_id"] in pilot_cells:
            continue
        v = v1_by_id[r["spatial_id"]]
        assert r == v, (r["spatial_id"],
                        [k for k in v if r[k] != v[k]])

    fields = list(rows[0].keys())
    with open(OUT / "SPARTINASET_REGISTRY_V2.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    # ---- pool manifest V2 ----
    pools_v2 = {p: sorted(v) for p, v in pools_v1.items()}
    pools_v2["P6_UNLABELED_PRETRAIN_POOL"] = sorted(
        c for c in pools_v2["P6_UNLABELED_PRETRAIN_POOL"]
        if c not in pilot_cells)
    pools_v2["P7_PILOT83_LANDED"] = sorted(pilot_cells)
    pool_sizes = {p: len(v) for p, v in pools_v2.items()}
    assert pool_sizes["P6_UNLABELED_PRETRAIN_POOL"] == 2850
    assert pool_sizes["P7_PILOT83_LANDED"] == 83
    json.dump({"pools": pools_v2,
               "generated_utc": __import__("datetime").datetime.now(
                   __import__("datetime").timezone.utc).isoformat(),
               "registry_v2_sha256": hashlib.sha256(
                   (OUT / "SPARTINASET_REGISTRY_V2.csv").read_bytes()).hexdigest(),
               "registry_v1_sha256_immutable": v1_sha},
              open(OUT / "SPARTINASET_POOL_MANIFEST_V2.json", "w"), indent=1)

    # ---- leakage audit V2 ----
    idx = {c: i for i, c in enumerate(centers)}
    lons = np.array([centers[c][0] for c in idx])
    lats = np.array([centers[c][1] for c in idx])
    pool_members = {p: set(v) for p, v in pools_v2.items()
                    if p != "P0_NOT_ELIGIBLE"}
    audit = {"pool_sizes": pool_sizes, "pairwise_disjoint": True,
             "overlaps": [], "min_center_distance_km": {}}
    plist = sorted(pool_members)
    for i, a in enumerate(plist):
        for b in plist[i + 1:]:
            ov = pool_members[a] & pool_members[b]
            if ov:
                audit["pairwise_disjoint"] = False
                audit["overlaps"].append({"a": a, "b": b, "cells": sorted(ov)})
            ia = [idx[c] for c in pool_members[a]]
            ib = [idx[c] for c in pool_members[b]]
            d = haversine_km(lons[ia][:, None], lats[ia][:, None],
                             lons[ib][None, :], lats[ib][None, :])
            audit["min_center_distance_km"][f"{a}|{b}"] = round(float(d.min()), 3)
    json.dump(audit, open(OUT / "SPARTINASET_LEAKAGE_AUDIT_V2.json", "w"),
              indent=1)

    # ---- checksum V2 ----
    reg_v2_sha = hashlib.sha256(
        (OUT / "SPARTINASET_REGISTRY_V2.csv").read_bytes()).hexdigest()
    json.dump({"sha256": reg_v2_sha, "n_rows": len(rows), "crs": REGISTRY_CRS,
               "supersedes": "SPARTINASET_REGISTRY.csv (v1, sha256 "
                             f"{v1_sha}, immutable)",
               "pilot_rows_updated": 83,
               "label_supports_source": "spartinaset_pilot83_label_supports_v1.csv",
               "isolation_source": "SPARTINASET_ACQUISITION_MANIFEST.json shortlist",
               "geometry_note": "center-derived 10km bbox approximation"},
              open(OUT / "SPARTINASET_REGISTRY_CHECKSUM_V2.json", "w"), indent=1)

    # ---- final verification prints ----
    print("v1 sha (immutable):", v1_sha[:16])
    print("v2 sha:", reg_v2_sha[:16])
    print("rows:", len(rows), "updated:", n_updated)
    print("pool sizes:", pool_sizes)
    print("pairwise disjoint:", audit["pairwise_disjoint"])
    p7 = {k: v for k, v in audit["min_center_distance_km"].items()
          if "P7" in k}
    print("P7 min distances:", json.dumps(p7, indent=1))
    sample = next(r for r in rows if r["spatial_id"] in pilot_cells)
    for k in ("reference_label_source", "label_tier", "positive_area_km2",
              "unknown_area_km2", "qa_status", "development_eligibility",
              "evaluation_eligibility", "spatial_isolation_status"):
        print(f"  sample {k}: {sample[k]}")
    # v1 files untouched on disk
    assert hashlib.sha256(REGISTRY_V1.read_bytes()).hexdigest() == v1_sha


if __name__ == "__main__":
    main()
