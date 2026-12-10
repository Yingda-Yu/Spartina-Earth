#!/usr/bin/env python3
"""Phase VI (P2 international research) — Priority 3: SF Bay historical Landsat 5/7
trajectory over the ISP treatment sub-areas, 2004–2009 growing seasons.

GEE computations ONLY (project project-795fc21c-e217-47f3-adb); NO Drive export, NO
scene staging, NO downloads — per-year median composites and reduceRegions statistics
come back as small getInfo() payloads (AGENTS.md M0: no bulk GEE downloads).

What is computed (exploratory context for the ISP eradication program; NEVER species
monitoring; polygons are administrative units whose positions say nothing about where
infested m² sits inside them — SF_BAY_MANAGEMENT_CASE_STUDY.md semantics guard):
  collections: LANDSAT/LT05/C02/T1_L2 (TM, gap-free) + LANDSAT/LE07/C02/T1_L2
  (ETM+; every 2004–2009 scene is post-SLC-off, wedge gaps removed by raw-DN==0 mask);
  growing season Apr–Oct; metadata cloud CLOUD_COVER_LAND < 20; per-pixel QA_PIXEL
  cloud/cloud-shadow/dilated-cloud mask; surface reflectance scaled
  (x*0.0000275 − 0.2); 30 m native resolution (never upsampled; NOT comparable to the
  10 m S2 products and NEVER mixed with them);
  per year: median composite -> NDVI = (NIR−red)/(NIR+red), NDWI(green−NIR) =
  (green−NIR)/(green+NIR); per ISP sub-area (224, 2025 layer) and reporting region
  (12): n_valid 30 m px, water fraction (NDWI >= 0), vegetation-proxy fraction
  (NDWI < 0 & NDVI >= 0.2), median NDVI over vegetation-proxy pixels and over all
  non-water pixels.

Outputs (benchmarks/spartinashift/v1_benchmark/phase2/):
  PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv
  PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_SUBAREAS.csv
  PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_REGIONS.csv
Scratch: work/external/international_species/p6/p6vi_sfbay_gee.json
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone

BASE = "/data/yingda/Spartina-Earth"
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")
ISP = os.path.join(BASE, "work/external/international_species/governance/isp_sfbay")
P6 = os.path.join(BASE, "work/external/international_species/p6")

GEE_PROJECT = "project-795fc21c-e217-47f3-adb"
BBOX = [-122.65, 37.15, -121.60, 38.35]   # Phase V P6.4 metadata query bbox
YEARS = [2004, 2005, 2006, 2007, 2008, 2009]
SCALE_M = 30                              # native Landsat resolution; NEVER upsampled
CLOUD_MAX = 20

SUBAREAS_FILE = os.path.join(ISP, "PublicWebMap2025Layers_layer20_Split25Subareas_publicwebmap.geojson")
REGIONS_FILE = os.path.join(ISP, "PublicWebMap2025Layers_layer10_ReportingRegions25_publicvwebmap.geojson")

SEMANTICS_NOTE = ("ISP polygons are administrative treatment/monitoring units (S4 program "
                  "attributes), never vegetation distribution; trajectory stats are exploratory "
                  "peak-era context (program peak years 2004-2009 verified from peakyear "
                  "attributes), not species monitoring; 30 m Landsat lineage, never mixed with "
                  "10 m S2 claims; L7 SLC-off gaps masked by raw-DN==0 (all 2004-2009 L7 "
                  "scenes are post-SLC-off); results are pixel-fraction statistics inside "
                  "management units, not mapped Spartina extent.")


def load_fc(path: str) -> list[dict]:
    d = json.load(open(path))
    out = []
    for feat in d["features"]:
        props = feat["properties"]
        out.append({"id": props.get("subareacode") or props.get("objectid"),
                    "peakyear": props.get("peakyear"),
                    "geom": feat["geometry"]})
    return out


def main() -> None:
    import ee
    ee.Initialize(project=GEE_PROJECT)

    bbox = ee.Geometry.Rectangle(BBOX)
    l5 = (ee.ImageCollection("LANDSAT/LT05/C02/T1_L2")
          .filterBounds(bbox).filterDate("2004-01-01", "2010-01-01")
          .filter(ee.Filter.calendarRange(4, 10, "month")))
    l7 = (ee.ImageCollection("LANDSAT/LE07/C02/T1_L2")
          .filterBounds(bbox).filterDate("2004-01-01", "2010-01-01")
          .filter(ee.Filter.calendarRange(4, 10, "month")))

    def prep(img: ee.Image) -> ee.Image:
        qa = img.select("QA_PIXEL")
        clear = (qa.bitwiseAnd(1 << 3).eq(0)
                 .And(qa.bitwiseAnd(1 << 4).eq(0))
                 .And(qa.bitwiseAnd(1 << 1).eq(0)))
        gaps = img.select("SR_B3").gt(0)      # ETM+ SLC-off gaps: raw DN == 0
        mask = clear.And(gaps)
        sr = (img.select(["SR_B2", "SR_B3", "SR_B4"])
              .multiply(0.0000275).add(-0.2).updateMask(mask))
        ndvi = sr.select("SR_B4").subtract(sr.select("SR_B3")) \
                 .divide(sr.select("SR_B4").add(sr.select("SR_B3"))).rename("NDVI")
        ndwi = sr.select("SR_B2").subtract(sr.select("SR_B4")) \
                 .divide(sr.select("SR_B2").add(sr.select("SR_B4"))).rename("NDWI")
        water = ndwi.gte(0)
        veg = ndwi.lt(0).And(ndvi.gte(0.2))
        nonwater = ndwi.lt(0)
        return (ndvi.updateMask(veg).rename("ndvi_veg")
                .addBands(ndvi.updateMask(nonwater).rename("ndvi_nonwater"))
                .addBands(water.rename("water"))
                .addBands(veg.rename("veg"))
                .addBands(ee.Image.constant(1).updateMask(mask).rename("validpx")))

    subareas = load_fc(SUBAREAS_FILE)
    regions = load_fc(REGIONS_FILE)
    fc_sub = ee.FeatureCollection([ee.Feature(ee.Geometry(s["geom"], "EPSG:4326"),
                                              {"unit": str(s["id"]), "peakyear": str(s["peakyear"])})
                                   for s in subareas])
    fc_reg = ee.FeatureCollection([ee.Feature(ee.Geometry(s["geom"], "EPSG:4326"),
                                              {"unit": "REPORTING_REGION_" + str(s["id"]),
                                               "peakyear": str(s["peakyear"])})
                                   for s in regions])
    print(f"features: {len(subareas)} sub-areas, {len(regions)} reporting regions", flush=True)

    # ---- scene counts (growing season, per year per platform, cloud filter steps)
    scene_rows = []
    for y in YEARS:
        for name, col in (("LANDSAT_5_TM", l5), ("LANDSAT_7_ETM", l7)):
            cy = col.filterDate(f"{y}-01-01", f"{y + 1}-01-01")
            n_gs = cy.size().getInfo()
            n_cloud = cy.filter(ee.Filter.lt("CLOUD_COVER_LAND", CLOUD_MAX)).size().getInfo()
            scene_rows.append({"year": y, "platform": name, "bbox": "SF Bay P6.4 bbox",
                               "growing_season_scenes": n_gs,
                               "growing_season_cloud_lt20": n_cloud})
            print("scenes", y, name, n_gs, n_cloud, flush=True)

    # ---- per-year composite stats per unit
    def run_year(y: int) -> list[dict]:
        col_year = (l5.merge(l7).filterDate(f"{y}-01-01", f"{y + 1}-01-01")
                    .filter(ee.Filter.lt("CLOUD_COVER_LAND", CLOUD_MAX)))
        # per-image QA/gap masking BEFORE compositing (QA_PIXEL bitwise ops need integer input)
        stats_img = col_year.map(prep).median()
        rows = []
        for fc, tag in ((fc_sub, "subarea"), (fc_reg, "region")):
            sums = stats_img.select(["validpx", "water", "veg"]) \
                .reduceRegions(collection=fc, reducer=ee.Reducer.sum(), scale=SCALE_M) \
                .getInfo()
            meds = stats_img.select(["ndvi_veg", "ndvi_nonwater"]) \
                .reduceRegions(collection=fc, reducer=ee.Reducer.median(), scale=SCALE_M) \
                .getInfo()
            med_by_id = {f["properties"]["unit"]: f["properties"] for f in meds["features"]}
            for f in sums["features"]:
                p = f["properties"]
                n_valid = p.get("validpx") or 0.0
                wsum = p.get("water") or 0.0
                vsum = p.get("veg") or 0.0
                m = med_by_id.get(p["unit"], {})
                rows.append({"unit_type": tag, "unit_id": p["unit"],
                             "peakyear": p.get("peakyear"), "year": y,
                             "n_valid_30m_px": round(n_valid),
                             "water_frac": round(wsum / n_valid, 4) if n_valid else None,
                             "vegproxy_frac_ndwi_lt0_ndvi_ge0.2": round(vsum / n_valid, 4) if n_valid else None,
                             "ndvi_median_vegproxy_px": m.get("ndvi_veg"),
                             "ndvi_median_nonwater_px": m.get("ndvi_nonwater"),
                             "n_vegproxy_px": round(vsum)})
        return rows

    all_rows = []
    for y in YEARS:
        rr = run_year(y)
        all_rows.extend(rr)
        print(f"year {y}: {len(rr)} unit-rows", flush=True)

    def dump(rows, fname):
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(os.path.join(PHASE2, fname), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    dump(scene_rows, "PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv")
    dump([r for r in all_rows if r["unit_type"] == "subarea"],
         "PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_SUBAREAS.csv")
    dump([r for r in all_rows if r["unit_type"] == "region"],
         "PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_REGIONS.csv")

    json.dump({"generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "gee_project": GEE_PROJECT, "collections": ["LANDSAT/LT05/C02/T1_L2",
                                                           "LANDSAT/LE07/C02/T1_L2"],
               "years": YEARS, "growing_season": "Apr-Oct", "cloud_filter": f"CLOUD_COVER_LAND<{CLOUD_MAX}",
               "scale_m": SCALE_M, "semantics": SEMANTICS_NOTE,
               "scene_counts": scene_rows},
              open(os.path.join(P6, "p6vi_sfbay_gee.json"), "w"), indent=1)

    # console headline: region-level trajectory (robust unit)
    print("\n== reporting-region trajectory (median NDVI over veg-proxy px; water frac) ==")
    for r in all_rows:
        if r["unit_type"] == "region" and r["ndvi_median_vegproxy_px"] is not None:
            print(f"  {r['unit_id'][:28]:28s} {r['year']} npx={r['n_valid_30m_px']:5d} "
                  f"water={r['water_frac']:.2f} veg={r['vegproxy_frac_ndwi_lt0_ndvi_ge0.2']:.2f} "
                  f"NDVIveg={r['ndvi_median_vegproxy_px']:.3f}")


if __name__ == "__main__":
    main()
