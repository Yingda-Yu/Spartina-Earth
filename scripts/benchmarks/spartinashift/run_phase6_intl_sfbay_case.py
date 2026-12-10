#!/usr/bin/env python3
"""Phase V P6.4 — SF Bay invasive Spartina management case study (I4).

Data verified here (metadata/attribute level ONLY — no imagery download):
  1. ISP (portal.spartina.org) reporting-region + sub-area attributes: peak years,
     decline-since-peak, species-resolved net infested m2 (axf/dxf/den/ang),
     treatment-area attributes for 2024/2025 layers;
  2. Landsat 5 / 7 Collection-2 Level-2 metadata availability over SF Bay for the
     ISP peak window 2004-2009, queried from the public USGS LandsatLook STAC API
     (metadata-only; numberMatched counts per platform/year/season; no pixels).

Hard semantics (H5/H3): administrative treatment areas and program statistics are
NEVER vegetation distribution; peak-era coverage feasibility is reported as
metadata counts only, with cloud-affected usable-scene counts as TODO_EXPERIMENT
until actual scenes are staged.

Output: work/external/international_species/p6/p6_4_sfbay_case_data.json
"""
from __future__ import annotations

import json
import os
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone

BASE = "/data/yingda/Spartina-Earth"
P6 = os.path.join(BASE, "work/external/international_species/p6")
ISP = os.path.join(BASE, "work/external/international_species/governance/isp_sfbay")

FILES = {
    "reporting_regions_2025": os.path.join(ISP, "PublicWebMap2025Layers_layer10_ReportingRegions25_publicvwebmap.geojson"),
    "reporting_regions_2024": os.path.join(ISP, "PublicWebMap2024Layers_layer10_ReportingRegions_publicwebmap.geojson"),
    "subareas_2025": os.path.join(ISP, "PublicWebMap2025Layers_layer20_Split25Subareas_publicwebmap.geojson"),
    "subareas_2024": os.path.join(ISP, "PublicWebMap2024Layers_layer20_Split24Subareas_publicwebmap.geojson"),
    "castro_cove_2024": os.path.join(ISP, "Castro_Cove_Spartina_2024_layer0_castrocove_allspartina241021.geojson"),
}


def num(v) -> float:
    """Tolerant numeric parse: ISP attributes carry units/symbols ('95 m²', '>99%')."""
    if v is None:
        return 0.0
    import re
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"[\d.]+", str(v))
    return float(m.group(0)) if m else 0.0


def isp_summary() -> dict:
    out = {}
    for key, path in FILES.items():
        d = json.load(open(path))
        feats = d["features"]
        props = [f["properties"] for f in feats]
        rec = {"n_features": len(feats), "layer": os.path.basename(path)}
        if "reporting" in key:
            yr = key.split("_")[-1]
            rec["peakyear_counts"] = dict(Counter(p.get("peakyear") for p in props))
            rec["species_net_m2_totals"] = {
                "axf (S. alterniflora x foliosa)": round(sum(num(p.get(f"net_m2_axf_{yr}")) for p in props), 1),
                "dxf (S. densiflora x foliosa)": round(sum(num(p.get(f"net_m2_dxf_{yr}")) for p in props), 1),
                "den (S. densiflora)": round(sum(num(p.get(f"net_m2_den_{yr}")) for p in props), 1),
                "ang (S. anglica)": round(sum(num(p.get(f"net_m2_ang_{yr}")) for p in props), 1),
            }
            rec["netarea_total_m2"] = round(sum(num(p.get(f"netm2_{yr}")) for p in props), 1)
            rec["treatment_area_attr"] = [p.get(f"treatmentarea{yr}") for p in props]
            rec["decline_since_peak"] = [p.get("netareadeclinesincepeak") for p in props]
            rec["decline_since_prev_year"] = [p.get(f"netareadeclinesince{yr}") for p in props]
            rec["categories"] = [p.get("category") for p in props]
        elif "subareas" in key:
            yr = key.split("_")[-1]
            rec["species_net_m2_totals"] = {
                "axf (S. alterniflora x foliosa)": round(sum(num(p.get(f"net_m2_axf_{yr}")) for p in props), 1),
                "dxf (S. densiflora x foliosa)": round(sum(num(p.get(f"net_m2_dxf_{yr}")) for p in props), 1),
                "den (S. densiflora)": round(sum(num(p.get(f"net_m2_den_{yr}")) for p in props), 1),
                "ang (S. anglica)": round(sum(num(p.get(f"net_m2_ang_{yr}")) for p in props), 1),
            }
            rec["categories"] = dict(Counter(p.get("category") for p in props))
            rec["infested_subareas_nonzero"] = sum(1 for p in props if num(p.get(f"netm2_{yr}")) > 0)
            rec["total_net_m2"] = round(sum(num(p.get(f"netm2_{yr}")) for p in props), 1)
        else:  # castro cove
            rec["species_attribute"] = sorted({p.get("sppfinal") for p in props})
            areas = [num(p.get("SHAPE__Area")) for p in props]
            rec["patch_area_m2_total"] = round(sum(areas), 1)
            rec["patch_area_m2_min_max"] = [round(min(areas), 1), round(max(areas), 1)]
        out[key] = rec
    return out


# ---------------------------------------------------------------- Landsat STAC (metadata only)
STAC = "https://landsatlook.usgs.gov/stac-server/search"
SFBAY_BBOX = [-122.65, 37.15, -121.60, 38.35]   # SF Bay + Delta, Suisun to South Bay


def stac_year(collection: str, year: int, page: int = 1) -> dict:
    import subprocess
    import time
    body = {"collections": [collection], "bbox": SFBAY_BBOX,
            "datetime": f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z",
            "limit": 200, "page": page}
    last_err = None
    for attempt in range(4):
        try:
            p = subprocess.run(
                ["curl", "-s", "--max-time", "120", "-X", "POST", STAC,
                 "-H", "Content-Type: application/json",
                 "-d", json.dumps(body)],
                capture_output=True, text=True, check=True, timeout=150)
            d = json.loads(p.stdout)
            if "features" in d:
                return d
            last_err = p.stdout[:200]
        except Exception as e:  # noqa: BLE001 — honest retry evidence
            last_err = repr(e)
        time.sleep(5)
    raise RuntimeError(f"STAC year {year} page {page} failed after retries: {last_err}")


def stac_search(collection: str, dt_range: str) -> dict:
    """Server rejects multi-year ranges with large limits ('Internal server error'),
    so the caller paginates single years via stac_year; this fn is kept for single-page use."""
    d = stac_year(collection, int(dt_range[:4]))
    feats = d.get("features", [])
    scenes = []
    for ft in feats:
        pr = ft.get("properties", {})
        scenes.append({
            "id": ft.get("id"),
            "platform": pr.get("platform") or pr.get(" mission"),
            "datetime": pr.get("datetime"),
            "path": pr.get("wrs_path") or pr.get("landsat:wrs_path"),
            "row": pr.get("wrs_row") or pr.get("landsat:wrs_row"),
            "cloud_cover_land": pr.get("cloud_cover_land") if "cloud_cover_land" in pr
                                else (pr.get("eo:cloud_cover")),
        })
    return {"collection": collection, "numberMatched": d.get("numberMatched"),
            "n_returned": len(scenes), "scenes": scenes}


def landsat_availability() -> dict:
    scenes = []
    n_matched = 0
    for year in range(2004, 2010):
        page = 1
        while True:
            d = stac_year("landsat-c2l2-sr", year, page)
            feats = d.get("features", [])
            if page == 1:
                n_matched += d.get("numberMatched") or 0
            for ft in feats:
                pr = ft.get("properties", {})
                scenes.append({
                    "id": ft.get("id"),
                    "platform": pr.get("platform"),
                    "datetime": pr.get("datetime"),
                    "path": pr.get("wrs_path") or pr.get("landsat:wrs_path"),
                    "row": pr.get("wrs_row") or pr.get("landsat:wrs_row"),
                    "cloud_cover_land": pr.get("cloud_cover_land") if "cloud_cover_land" in pr
                                        else (pr.get("eo:cloud_cover")),
                })
            if len(feats) < 200:
                break
            page += 1
    out = {}
    by_platform = Counter(s["platform"] for s in scenes)
    by_year = Counter((s["datetime"] or "")[:4] for s in scenes)
    by_year_platform = Counter(((s["datetime"] or "")[:4], s["platform"]) for s in scenes)
    by_pr = Counter((s["path"], s["row"]) for s in scenes)
    # growing-season (Apr-Oct) scene counts — the Spartina phenology window
    gs = [s for s in scenes if (s["datetime"] or "")[5:7] in
          ("04", "05", "06", "07", "08", "09", "10")]
    by_year_gs = Counter((s["datetime"] or "")[:4] for s in gs)
    cc_land = [s["cloud_cover_land"] for s in scenes if isinstance(s["cloud_cover_land"], (int, float))]
    gs_cc = [s["cloud_cover_land"] for s in gs if isinstance(s["cloud_cover_land"], (int, float))]
    out["landsat-c2l2-sr"] = {
        "stac_numberMatched_total_2004_2009": n_matched,
        "n_scenes_metadata_returned": len(scenes),
        "by_platform": dict(by_platform),
        "by_year": dict(sorted(by_year.items())),
        "by_year_platform": {" ".join(k) if isinstance(k, tuple) else k: v
                             for k, v in sorted(by_year_platform.items())},
        "by_wrs_path_row": {f"{p}/{r:02d}" if isinstance(r, int) else f"{p}/{r}": v
                            for (p, r), v in sorted(by_pr.items())},
        "growing_season_AprOct_by_year": dict(sorted(by_year_gs.items())),
        "median_cloud_cover_land_pct_all": sorted(cc_land)[len(cc_land) // 2] if cc_land else None,
        "median_cloud_cover_land_pct_growing_season": sorted(gs_cc)[len(gs_cc) // 2] if gs_cc else None,
        "growing_season_scenes_low_cloud_lt20pct": sum(1 for c in gs_cc if c < 20),
        "growing_season_scenes_low_cloud_lt10pct": sum(1 for c in gs_cc if c < 10),
        "semantics": "metadata-level availability only (STAC counts over SF Bay bbox); "
                     "usable-scene verification requires staging scenes = TODO_EXPERIMENT",
    }
    return out


def main() -> None:
    doc = {
        "product": "P6_4_SF_BAY_MANAGEMENT_CASE_DATA",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_layers": {k: {"sha256_manifest": "work/external/international_species/governance/isp_sfbay/_isp_download_manifest.json"}
                          for k in FILES},
        "isp": isp_summary(),
        "landsat_metadata": landsat_availability(),
        "semantics_guard": [
            "administrative treatment areas (treatmentarea attr) and program statistics are NOT vegetation distribution",
            "ISP sub-area polygons = management units; net_m2_* = measured infested area attribute per unit",
            "peak-era (2004-2009) imagery feasibility = metadata counts only; no pixels downloaded (budget cap respected)",
            "peak-year attribution is per reporting region (peakyear attribute), program-derived, not imagery-derived",
        ],
    }
    json.dump(doc, open(os.path.join(P6, "p6_4_sfbay_case_data.json"), "w"), indent=2)
    print(json.dumps({k: v for k, v in doc["isp"].items()}, indent=1)[:2200])
    print(json.dumps(doc["landsat_metadata"], indent=1)[:2600])


if __name__ == "__main__":
    main()
