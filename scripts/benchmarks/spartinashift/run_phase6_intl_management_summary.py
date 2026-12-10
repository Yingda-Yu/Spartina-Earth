#!/usr/bin/env python3
"""Phase VI (P2 international research) — Priority 4: management-related ecological
changes. NO new acquisition: existing G2/pilot83 products (China M3/M4 predicted-extent
series from the Phase V atlas manifest) + verified ISP program attributes (Phase V P6.4)
+ the Phase VI GEE Landsat trajectory (if executed).

Everything here is treatment-confounded by construction: predicted km² mixes model
behaviour with real treatment-driven vegetation change (SPARTINASHIFT_V2 binding
caveat); ISP net-m² are program attributes, never vegetation distribution; the SF Bay
Landsat trajectory is exploratory peak-era context inside administrative units.

Output: benchmarks/spartinashift/v1_benchmark/phase2/PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv
Scratch: work/external/international_species/p6/p6vi_management_summary.json
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone

BASE = "/data/yingda/Spartina-Earth"
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")
P6 = os.path.join(BASE, "work/external/international_species/p6")

MANIFEST = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json")
SFBAY = os.path.join(P6, "p6_4_sfbay_case_data.json")
GEE_TRAJ = os.path.join(PHASE2, "PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_REGIONS.csv")

TIMELINE = {
    "CNA10K-R00348-C00155": ("M3 Chongming N-coast", "沪绿容〔2024〕149号 approved 2024-04-11 (4,408 ha); actual treatment start 2024-12; 2025 self-eval reports the 4,408 ha complete (除治率>=95%)"),
    "CNA10K-R00348-C00156": ("M3 Chongming N-coast", "same project as R00348-C00155"),
    "CNA10K-R00342-C00158": ("M4 Jiuduansha NNR", "沪绿容〔2024〕117号 approved 2024-03-19 (7,161 ha; 刈割+围淹 ~1,562 ha; herbicide ~5,599 ha); 2024 herbicide treatment 3,159.48 ha (44.12% of target); 2025 self-eval 7,834 ha > 7,161 ha approved"),
}


def main() -> None:
    rows = []
    man = json.load(open(MANIFEST))
    for c in man["management_cases"]:
        cell = c["cell_id"]
        ev, timeline = TIMELINE[cell]
        ref = c.get("reference_cmsa_2020_km2")
        for s in c["series"]:
            rows.append({
                "side": "CHINA_G2_PILOT83 (no new acquisition)",
                "case": ev, "cell_id": cell, "unit": "cell", "year_stage": s["stage"],
                "obs_date": s["obs_date"], "product_id": s["product_id"],
                "value": s["pred_km2_thr_frozen"], "value_unit": "predicted km2 at frozen thr 0.30",
                "valid_frac": s.get("valid_frac"), "reference_cmsa_2020_km2": ref,
                "verified_timeline": timeline,
                "semantics": "treatment-confounded predicted extent (model behaviour + real "
                             "vegetation change mixed); NEVER a temporal-drift or accuracy claim; "
                             "stage labels quoted verbatim from the Phase V atlas manifest"})
        rows.append({"side": "CHINA_G2_PILOT83", "case": ev, "cell_id": cell,
                     "unit": "cell", "year_stage": "change 2020->2025",
                     "value": round(c["series"][-1]["pred_km2_thr_frozen"] - c["series"][0]["pred_km2_thr_frozen"], 4),
                     "value_unit": "delta predicted km2 (treatment-confounded)",
                     "valid_frac": None, "reference_cmsa_2020_km2": ref,
                     "verified_timeline": timeline,
                     "semantics": "descriptive only; confounds: valid_frac drop, phenology/tide, "
                                  "2020-vintage reference label (see atlas caveat)"})

    sf = json.load(open(SFBAY))
    isp = sf["isp"]
    py = isp["reporting_regions_2025"]["peakyear_counts"]
    rows.append({"side": "SF_BAY_ISP (S4 program attributes)",
                 "case": "ISP peak years", "cell_id": "12 reporting regions",
                 "unit": "program", "year_stage": "peakyear attribute counts",
                 "value": json.dumps(py, sort_keys=True), "value_unit": "count of regions per peakyear",
                 "verified_timeline": "peak window 2004-2009 verified from ISP's own attributes "
                                      "(Phase V P6.4); per-treatment DATES are null in the layers (MISSING, not invented)",
                 "semantics": "program statistics, never vegetation distribution"})
    rows.append({"side": "SF_BAY_ISP (S4 program attributes)",
                 "case": "ISP 2025 residue", "cell_id": "12 reporting regions",
                 "unit": "program", "year_stage": "2025 net infested area",
                 "value": isp["reporting_regions_2025"]["netarea_total_m2"],
                 "value_unit": "m2 (netarea2025 total; axf 852.8 m2, dxf 0.1, den 0, ang 0)",
                 "verified_timeline": "decline since peak 94-100% per region (program attributes)",
                 "semantics": "sub-area layer independently totals 73,122.3 m2 over 224 units "
                              "(axf 7,174.8 m2 there) — layer discrepancy recorded as delivered, not resolved"})
    rows.append({"side": "SF_BAY_ISP (S4 program attributes)",
                 "case": "ISP sub-area categories", "cell_id": "224 sub-areas",
                 "unit": "program", "year_stage": "2025 infestation-level categories",
                 "value": json.dumps(isp["subareas_2025"]["categories"], sort_keys=True),
                 "value_unit": "count of sub-areas per category",
                 "verified_timeline": "peak years 2004-2009 (region attribute counts above)",
                 "semantics": "administrative units; positions say nothing about where the "
                              "measured infested m2 sits inside them"})

    # link the Phase VI GEE trajectory if it ran
    if os.path.exists(GEE_TRAJ):
        traj = list(csv.DictReader(open(GEE_TRAJ)))
        years = {}
        for r in traj:
            y = int(r["year"])
            years.setdefault(y, []).append(r)

        def stat(y: int, key: str, cast=float) -> float | None:
            vals = [cast(r[key]) for r in years.get(y, []) if r[key] not in ("", None)]
            return sum(vals) / len(vals) if vals else None

        for y in sorted(years):
            rows.append({"side": "SF_BAY_LANDSAT (GEE, Phase VI)",
                         "case": "peak-era growing-season composite inside ISP reporting regions",
                         "cell_id": "12 reporting regions (mean over regions)",
                         "unit": "program", "year_stage": str(y),
                         "value": round(stat(y, "vegproxy_frac_ndwi_lt0_ndvi_ge0.2") or float("nan"), 4),
                         "value_unit": "mean vegetation-proxy fraction (NDWI<0 & NDVI>=0.2) per region",
                         "verified_timeline": "ISP peak 2004-2009",
                         "semantics": "exploratory imagery context inside administrative units; "
                                      "30 m Landsat lineage; L7 SLC-off gap-masked; not species monitoring"})
        rows.append({"side": "SF_BAY_LANDSAT (GEE, Phase VI)",
                     "case": "peak-era trajectory 2004->2009",
                     "cell_id": "12 reporting regions", "unit": "program",
                     "year_stage": "delta",
                     "value": round((stat(2009, "vegproxy_frac_ndwi_lt0_ndvi_ge0.2") or float("nan"))
                                    - (stat(2004, "vegproxy_frac_ndwi_lt0_ndvi_ge0.2") or float("nan")), 4),
                     "value_unit": "delta mean vegetation-proxy fraction (2009 minus 2004)",
                     "verified_timeline": "ISP treatment peaked inside this window",
                     "semantics": "exploratory; NOT an attributable treatment effect (tide/season/"
                                  "composite-composition confounds unresolved)"})
    else:
        rows.append({"side": "SF_BAY_LANDSAT (GEE, Phase VI)", "case": "peak-era trajectory",
                     "unit": "program", "year_stage": "2004-2009",
                     "value": None, "value_unit": "NOT_RUN (GEE trajectory CSV absent)"})

    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    out = os.path.join(PHASE2, "PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

    json.dump({"generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "rows": rows}, open(os.path.join(P6, "p6vi_management_summary.json"), "w"), indent=1)
    print("rows:", len(rows))
    for r in rows[:14]:
        print(" ", r["case"][:44], "|", str(r["year_stage"])[:24], "|", r["value"])
    print("CSV:", out)


if __name__ == "__main__":
    main()
