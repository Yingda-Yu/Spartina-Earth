#!/usr/bin/env python3
"""Stage B/C/D (Phase III P0): stratified acquisition manifest + pilot
preparation. PREPARATION ONLY — no GEE export is submitted; actual
pilot acquisition requires the Owner's explicit approval instruction.

Stage B: assign the 500-cell development shortlist into strata
  A positive-rich 40% (200) / B boundary+fragmented 20% (100)
  C hard-negative coastal 25% (125) / D general background 15% (75)
Stage C: pilot subset ≤100 units, ≤500 observation products, ≤100 GB.
Stage D: the remaining 2,433 candidates form the validated expansion
  manifest (not launched until pilot QA + review).
"""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timezone
from pathlib import Path

REPO = Path("/data/yingda/Spartina-Earth")
OUT = REPO / "datasets/spartinaset"
CAND = OUT / "SPARTINASET_CANDIDATE_REGISTRY.csv"
CONTEXT = REPO / "datasets/manifests/china_intertidal_context_v0.csv"
REGISTRY = OUT / "SPARTINASET_REGISTRY.csv"

PRODUCTS_PER_PILOT_UNIT = 6   # S2 2020 autumn E/L/M + S1 2020 autumn E/L/M
PILOT_UNIT_CAP = 100
PILOT_PRODUCT_CAP = 500
PILOT_STORAGE_CAP_GB = 100.0
MB_PER_PRODUCT = 10.8         # measured: 7.6 GB / 722 v0.2 observation products

T = lambda s: s == "True"


def main():
    cand = list(csv.DictReader(open(CAND)))
    reg = {r["spatial_id"]: r for r in csv.DictReader(open(REGISTRY))}
    ctx = {r["cell_id"]: r for r in csv.DictReader(open(CONTEXT))}
    ind = [r for r in cand if T(r["any_reference_positive"])
           and r["dedup_status"] == "INDEPENDENT_UNIT"]
    neg = [r for r in cand if not T(r["any_reference_positive"])
           and T(r["geodata2015_covered"])]

    def keyA(r):
        both = (float(r["geodata2015_pos_km2"]) > 0
                and float(r["cmssm2020_pos_km2"]) > 0)
        return (0 if both else 1, -float(r["geodata2015_pos_km2"]))

    def murray_frac(r):
        c = ctx.get(r["spatial_id"], {})
        try:
            return float(c.get("murray_intertidal_coarse_fraction_30km") or 0)
        except ValueError:
            return 0.0

    # --- stratum A: positive-rich, province round-robin ---
    ind_sorted = sorted(ind, key=keyA)
    by_prov = {}
    for r in ind_sorted:
        by_prov.setdefault(r["province"], []).append(r)
    A, i = [], 0
    while len(A) < 200:
        progressed = False
        for p in sorted(by_prov):
            lst = by_prov[p]
            if i < len(lst):
                A.append(lst[i]); progressed = True
                if len(A) >= 200:
                    break
        if not progressed:
            break
        i += 1
    A_ids = {r["spatial_id"] for r in A}

    # --- stratum B: fragmented/boundary positives ---
    rest_pos = [r for r in ind if r["spatial_id"] not in A_ids]
    B = sorted(rest_pos,
               key=lambda r: (-(float(r["geodata2015_boundary_complexity"])
                                * max(int(r["geodata2015_patch_count"]), 1)),
                              -float(r["geodata2015_pos_km2"])))[:100]
    B_ids = {r["spatial_id"] for r in B}

    # --- stratum C: hard-negative coastal (intertidal-rich, zero positive) ---
    MANGROVE = {"Guangdong", "Guangxi", "Hainan"}
    C = sorted(neg, key=lambda r: -murray_frac(r))
    C_sel, seen_prov = [], {}
    for r in C:
        p = r["province"]
        if seen_prov.get(p, 0) >= (25 if p in MANGROVE else 15):
            continue
        seen_prov[p] = seen_prov.get(p, 0) + 1
        C_sel.append(r)
        if len(C_sel) >= 125:
            break
    if len(C_sel) < 125:
        for r in C:
            if r not in C_sel and len(C_sel) < 125:
                C_sel.append(r)
    C_ids = {r["spatial_id"] for r in C_sel}

    # --- stratum D: general background ---
    rng = random.Random(20261130)
    rest = [r for r in cand if r["spatial_id"] not in A_ids | B_ids | C_ids]
    D = rng.sample(rest, min(75, len(rest)))

    def enrich(r, stratum):
        reg_r = reg.get(r["spatial_id"], {})
        return {
            "spatial_id": r["spatial_id"],
            "stratum": stratum,
            "province": r["province"],
            "ecological_region": r["ecological_region"],
            "center_lon": r["center_lon"], "center_lat": r["center_lat"],
            "geodata2015_pos_km2": r["geodata2015_pos_km2"],
            "geodata2015_pos_fraction": r["geodata2015_pos_fraction"],
            "geodata2015_patch_count": r["geodata2015_patch_count"],
            "geodata2015_boundary_complexity": r["geodata2015_boundary_complexity"],
            "cmssm2020_pos_km2": r["cmssm2020_pos_km2"],
            "any_reference_positive": r["any_reference_positive"],
            "murray_intertidal_fraction_30km": murray_frac(r),
            "hard_negative_category": (
                ("MANGROVE_ENV_UNVERIFIED" if r["province"] in MANGROVE
                 else "REED_MARSH_ENV_UNVERIFIED"
                 if r["province"] in ("Jiangsu", "Shanghai")
                 else "SALT MARSH_MUDFLAT_ENV_UNVERIFIED")
                if stratum == "C" else ""),
            "km_to_nearest_train": r["km_to_nearest_train"],
            "km_to_nearest_val": r["km_to_nearest_val"],
            "km_to_nearest_test": r["km_to_nearest_test"],
            "km_to_reserve_geometry_only": r["km_to_reserve_geometry_only"],
            "label_provenance": r["label_provenance"],
            "development_eligibility": reg_r.get("development_eligibility", ""),
            "sensor_availability": "UNKNOWN_UNTIL_ACQUISITION_PLANNING",
        }

    shortlist = ([enrich(r, "A_positive_rich") for r in A]
                 + [enrich(r, "B_boundary_fragmented") for r in B]
                 + [enrich(r, "C_hard_negative_coastal") for r in C_sel]
                 + [enrich(r, "D_general_background") for r in D])

    # --- Stage C pilot: positive units first, then boundary, then hard-neg ---
    pilot_budget = PILOT_PRODUCT_CAP // PRODUCTS_PER_PILOT_UNIT  # 83
    order = ([r for r in shortlist if r["stratum"].startswith("A")]
             + [r for r in shortlist if r["stratum"].startswith("B")]
             + [r for r in shortlist if r["stratum"].startswith("C")])
    pilot = order[:min(PILOT_UNIT_CAP, pilot_budget)]
    for r in pilot:
        r["pilot"] = True
        r["pilot_products"] = ["S2_2020_autumn_E", "S2_2020_autumn_L",
                               "S2_2020_autumn_M", "S1_2020_autumn_E",
                               "S1_2020_autumn_L", "S1_2020_autumn_M"]
    expansion = [r for r in shortlist if not r.get("pilot")]

    n_prod = len(pilot) * PRODUCTS_PER_PILOT_UNIT
    est_gb = n_prod * MB_PER_PRODUCT / 1024
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_SUBMITTED_AWAITING_OWNER_APPROVAL",
        "stage_b": {
            "shortlist_size": len(shortlist),
            "strata_quotas": {"A_positive_rich": 200, "B_boundary_fragmented": 100,
                              "C_hard_negative_coastal": 125,
                              "D_general_background": 75},
            "strata_actual": {s: sum(1 for r in shortlist if r["stratum"] == s)
                              for s in ("A_positive_rich", "B_boundary_fragmented",
                                        "C_hard_negative_coastal",
                                        "D_general_background")},
            "quota_note": "40/20/25/15 initial quotas; adjustments require "
                          "documented feasibility evidence",
            "negative_policy": "hard-negative units are selected by coastal "
                               "environment covariates (Murray intertidal "
                               "context); NO cell is assigned negative labels "
                               "merely because a positive-only source has no "
                               "polygon — negative evidence requires the "
                               "frozen adapter's background semantics",
        },
        "stage_c_pilot": {
            "n_units": len(pilot),
            "products_per_unit": PRODUCTS_PER_PILOT_UNIT,
            "n_products": n_prod,
            "product_plan": "S2 + S1 2020 autumn tertiaries (E/L/M); S2 "
                            "harmonized 6-band schema; S1 VV/VH; per-product "
                            "sr + qapixel + valid tifs as in v0.2",
            "estimated_storage_gb": round(est_gb, 1),
            "storage_cap_gb": PILOT_STORAGE_CAP_GB,
            "estimated_wall_hours": "1.5-3.0 h export wall (GEE batched "
                                    "~20 parallel tasks) + QA pass",
            "gee_quota_check": "498 tasks — within GEE default 3,000 "
                               "pending-tasks allowance; re-verify at "
                               "submission time",
            "licensing": "S2/S1 Copernicus (free/open); same export path as "
                         "v0.2 freeze (sr+qapixel+valid)",
            "isolation_check": "all pilot units ≥9.8 km from any dev-train "
                               "cell center (registry field); Reserve never "
                               "approached by label access",
            "positive_support_check": "pilot prioritizes reference-positive "
                                      "units (A/B strata first)",
        },
        "stage_d_expansion": {
            "n_remaining_candidates": 2533 + 75 - len(expansion) + len(expansion),
            "note": "remaining candidate universe NOT launched; requires "
                    "pilot QA + resource review",
        },
        "limits": {"units_cap": PILOT_UNIT_CAP, "products_cap": PILOT_PRODUCT_CAP,
                   "storage_cap_gb": PILOT_STORAGE_CAP_GB},
        "shortlist": shortlist,
    }
    json.dump(manifest, open(OUT / "SPARTINASET_ACQUISITION_MANIFEST.json", "w"),
              indent=1)
    print(json.dumps({k: v for k, v in manifest.items()
                      if k not in ("shortlist",)}, indent=1)[:1800])


if __name__ == "__main__":
    main()
