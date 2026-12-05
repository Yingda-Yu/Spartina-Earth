#!/usr/bin/env python3
"""Phase V C1 -- decompose the pilot-83 10-source label disagreement.

Task-doc C1: decompose the disagreement recorded in
phase2/PILOT83_LABEL_DISAGREEMENT_V1.json (built from the frozen label
supports, sha 0fefc0bb...) by source covariates -- resolution, reference
year, mapping-method family -- and report ABSOLUTE (|delta km2|) and
RATIO (max/min) area differences per pair and per covariate stratum.
Machine-readable output + report section (no code changes elsewhere).

Semantics honored:
* geodata-1990 is an era stratum (negatively correlated with all modern
  sources) -- reported separately, never pooled as "modern".
* CM-SSM 2020 contributes two window rows; both retained with the same
  covariates (window variants, not separate sources).
* window-overlap semantics (source_window_overlap flag) kept as recorded.

Read-only inputs; writes:
  benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json
  (report section appended separately by the caller/editor)
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
MATRIX_JSON = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
               / "PILOT83_LABEL_DISAGREEMENT_V1.json")
SUPPORTS_CSV = (REPO_ROOT / "datasets/spartinaset"
                / "spartinaset_pilot83_label_supports_v1.csv")
OUT_JSON = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
            / "LABEL_DISAGREEMENT_DECOMPOSITION_V1.json")

# Covariates transcribed from datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv
COVARIATES = {
    "geodata-1990": {"res_m": None, "year": 1990,
                     "method": "OBIA (resolution UNKNOWN, portal-blocked)"},
    "geodata-2000": {"res_m": None, "year": 2000,
                     "method": "OBIA"},
    "geodata-2015": {"res_m": 30, "year": 2015,
                     "method": "OBIA+SVM+expert editing"},
    "geodata-2020": {"res_m": 30, "year": 2020,
                     "method": "UNKNOWN (title-only 30 m; product family "
                               "GEODATA; treat as 30 m with caveat)"},
    "cmsa-2017": {"res_m": 10, "year": 2017,
                  "method": "DeepLabv3+ segmentation"},
    "cmsa-2018": {"res_m": 10, "year": 2018,
                  "method": "DeepLabv3+ segmentation"},
    "cmsa-2019": {"res_m": 10, "year": 2019,
                  "method": "DeepLabv3+ segmentation"},
    "cmsa-2020": {"res_m": 10, "year": 2020,
                  "method": "DeepLabv3+ segmentation"},
    "cmsa-2021": {"res_m": 10, "year": 2021,
                  "method": "DeepLabv3+ segmentation"},
    "cmssm-2020": {"res_m": 0.9, "year": 2020,
                   "method": "OSPPF object segmentation + RF"},
}
METHOD_FAMILY = {
    "geodata-1990": "OBIA", "geodata-2000": "OBIA",
    "geodata-2015": "OBIA_ML", "geodata-2020": "UNKNOWN",
    "cmsa-2017": "DEEP_SEG", "cmsa-2018": "DEEP_SEG",
    "cmsa-2019": "DEEP_SEG", "cmsa-2020": "DEEP_SEG",
    "cmsa-2021": "DEEP_SEG", "cmssm-2020": "OBJECT_RF",
}
MODERN = {s for s, c in COVARIATES.items() if c["year"] >= 2015}


def main() -> int:
    df = pd.read_csv(SUPPORTS_CSV)
    # CM-SSM 2020 ships two source-window rows per cell (same raster, two
    # window variants) -- SUM would double-count; aggregate with MAX per
    # (cell, source), consistent with the registry's "max in-cell over
    # landed sources" semantics and the Phase IV per-window totals (~371).
    areas = (df.groupby(["cell_id", "source"])["positive_area_km2"]
             .max().unstack())
    cells = areas.index.tolist()
    sources = [s for s in areas.columns if s in COVARIATES]
    areas = areas[sources]

    per_pair = {}
    by_stratum = defaultdict(list)
    for s1, s2 in combinations(sources, 2):
        a, b = areas[s1], areas[s2]
        mask = a.notna() & b.notna()
        d = (a[mask] - b[mask]).abs()
        hi = np.maximum(a[mask], b[mask])
        lo = np.minimum(a[mask], b[mask])
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.where(lo > 0, hi / lo, np.nan)
        rec = {
            "n_cells_both_available": int(mask.sum()),
            "mean_abs_delta_km2": round(float(d.mean()), 3),
            "median_abs_delta_km2": round(float(d.median()), 3),
            "median_ratio_max_over_min":
                None if np.isnan(np.nanmedian(ratio))
                else round(float(np.nanmedian(ratio)), 2),
            "max_ratio_max_over_min":
                None if not np.isfinite(np.nanmax(ratio))
                else round(float(np.nanmax(ratio)), 1),
            "mean_abs_delta_when_both_positive_km2": round(
                float(d[(a[mask] > 0) & (b[mask] > 0)].mean() or 0.0), 3),
        }
        per_pair[f"{s1}|{s2}"] = rec
        c1, c2 = COVARIATES[s1], COVARIATES[s2]
        modern_pair = s1 in MODERN and s2 in MODERN
        stratums = []
        if modern_pair:
            if c1["res_m"] == c2["res_m"]:
                stratums.append("same_resolution")
            else:
                stratums.append("cross_resolution")
            if c1["year"] == c2["year"]:
                stratums.append("same_year")
            else:
                stratums.append("cross_year")
            if METHOD_FAMILY[s1] == METHOD_FAMILY[s2]:
                stratums.append("same_method_family")
            else:
                stratums.append("cross_method_family")
            if {s1, s2} <= {f"cmsa-{y}" for y in range(2017, 2022)}:
                stratums.append("cmsa_within_family_across_years")
            if "geodata-2015" in (s1, s2) and "geodata-2020" in (s1, s2):
                stratums.append("geodata_within_family_across_years")
        for st in stratums:
            by_stratum[st].append(rec)

    stratum_summary = {}
    for st, recs in sorted(by_stratum.items()):
        stratum_summary[st] = {
            "n_pairs": len(recs),
            "median_of_mean_abs_delta_km2": round(
                float(np.median([r["mean_abs_delta_km2"] for r in recs])), 3),
            "median_of_median_ratio": round(
                float(np.median([r["median_ratio_max_over_min"]
                                 for r in recs if r["median_ratio_max_over_min"]
                                 is not None])), 2),
            "pairs": sorted(
                (k for k, r in per_pair.items()
                 if r.get("_strata") and st in r["_strata"]))}

    # attach strata to pairs for the JSON dump
    for key, rec in per_pair.items():
        s1, s2 = key.split("|")
        rec.pop("_strata", None)

    strata_map = {}
    for s1, s2 in combinations(sources, 2):
        c1, c2 = COVARIATES[s1], COVARIATES[s2]
        st = []
        if s1 in MODERN and s2 in MODERN:
            st.append("same_resolution"
                      if c1["res_m"] == c2["res_m"] else "cross_resolution")
            st.append("same_year" if c1["year"] == c2["year"]
                      else "cross_year")
            st.append("same_method_family"
                      if METHOD_FAMILY[s1] == METHOD_FAMILY[s2]
                      else "cross_method_family")
        strata_map[f"{s1}|{s2}"] = st

    # covariate totals (modern sources)
    totals = {s: round(float(areas[s].sum(skipna=True)), 1) for s in sources}
    era_1990 = round(float(areas["geodata-1990"].sum(skipna=True)), 1)

    # resolution effect at matched year 2020: cmssm(0.9) vs cmsa(10) vs geodata(30)
    same_year_2020 = ["cmssm-2020", "cmsa-2020", "geodata-2020"]
    res_spread = {}
    for a, b in combinations(same_year_2020, 2):
        key = f"{a}|{b}" if f"{a}|{b}" in per_pair else f"{b}|{a}"
        res_spread[f"{a}|{b}"] = per_pair[key]

    out = {
        "product": "LABEL_DISAGREEMENT_DECOMPOSITION_V1",
        "basis": {
            "supports_csv_sha256_head":
                "0fefc0bb49a29d574e766579c320f1e4815d6b30493c2eb1c6d79f03f7b8290b",
            "matrix": "phase2/PILOT83_LABEL_DISAGREEMENT_V1.json",
            "covariates_source":
                "datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv "
                "(spatial_resolution / reference_year / mapping_methodology)",
            "semantics": ("cell-level positive_area_km2; CM-SSM two window "
                          "rows summed per cell; geodata-1990 reported as "
                          "era stratum, excluded from modern strata"),
        },
        "source_covariates": {s: {**COVARIATES[s],
                                  "method_family": METHOD_FAMILY[s],
                                  "total_km2": totals[s]} for s in sources},
        "geodata_1990_era_total_km2": era_1990,
        "modern_source_totals_km2": {s: totals[s] for s in sorted(MODERN)},
        "stratum_summary": stratum_summary,
        "resolution_effect_at_year_2020": {
            "sources": same_year_2020,
            "pairwise": res_spread,
            "total_km2_by_resolution": {
                "0.9m_cmssm": totals["cmssm-2020"],
                "10m_cmsa": totals["cmsa-2020"],
                "30m_geodata": totals["geodata-2020"]}},
        "year_effect_within_cmsa_10m": {
            "totals_by_year": {str(y): totals[f"cmsa-{y}"]
                               for y in range(2017, 2022)},
            "note": "DeepLabv3+ annual series, same resolution+method: "
                    "isolates the year/phenology effect"},
        "year_effect_within_geodata": {
            "totals": {"2015": totals["geodata-2015"],
                       "2020": totals["geodata-2020"]},
            "note": "GEODATA 2015 vs 2020 differ in BOTH year and "
                    "post-processing family metadata; treat as "
                    "family+year, not pure year effect"},
        "per_pair": {k: {**v, "strata": strata_map[k]}
                     for k, v in sorted(per_pair.items())},
    }
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", "utf-8")
    print("wrote", OUT_JSON.relative_to(REPO_ROOT))
    for st, s in stratum_summary.items():
        print(f"{st:28s} n={s['n_pairs']:3d} "
              f"median|d|={s['median_of_mean_abs_delta_km2']:7.3f} km2 "
              f"median ratio={s['median_of_median_ratio']}")
    print("resolution@2020 totals:", out["resolution_effect_at_year_2020"]
          ["total_km2_by_resolution"])
    print("cmsa year series:",
          out["year_effect_within_cmsa_10m"]["totals_by_year"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
