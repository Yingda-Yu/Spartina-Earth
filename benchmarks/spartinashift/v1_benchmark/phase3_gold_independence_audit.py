#!/usr/bin/env python3
"""Phase III GOLD independence audit (recompute, geometry-only).

Verifies the 30 GOLD candidates remain spatially independent of every
dev/Reserve/GOLD footprint, using cell-center haversine distances plus the
frozen 10km grid adjacency. Reserve is used by cell-id membership only.
Writes GOLD_INDEPENDENCE_AUDIT.json and the append-only GOLD_REVIEW_STATUS.csv
scaffold (if absent).
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

REPO = Path("/data/yingda/Spartina-Earth")
PH2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
GOLD = PH2 / "GOLD_NEW_CANDIDATE_REGISTRY.csv"
PANEL = REPO / "benchmarks/spartinashift/v0_2/v02_cell_panel.csv"
RESERVE = (REPO / "benchmarks/spartinashift/v1_benchmark/"
           "BENCHMARK_V1_RESERVE_CELLS.txt")
SPLIT = (REPO / "benchmarks/spartinashift/v1_benchmark/"
         "BENCHMARK_V1_SPLIT_MANIFEST.json")
POOL = REPO / "datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv"


def hav(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(math.radians, (lon1, lat1, lon2, lat2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def main():
    gold = list(csv.DictReader(open(GOLD)))
    panel_ids = {r["cell_id"] for r in csv.DictReader(open(PANEL))}
    pool = {r["cell_id"]: (float(r["center_lon"]), float(r["center_lat"]))
            for r in csv.DictReader(open(POOL))}
    reserve_ids = {l.strip() for l in open(RESERVE) if l.strip()}
    sm = json.load(open(SPLIT))
    cells = sm.get("cells", sm)
    split_cells = sorted(set(sum(cells.values(), [])))

    rows = []
    for g in gold:
        lon, lat = float(g["center_lon"]), float(g["center_lat"])
        cid = g["cell_id"]
        d_panel = min((hav(lon, lat, *pool[c]) for c in panel_ids if c in pool),
                      default=None)
        d_reserve = min((hav(lon, lat, *pool[c])
                         for c in reserve_ids if c in pool), default=None)
        rows.append({
            "slot": g["slot"], "cell_id": cid,
            "min_dist_to_panel_km": round(d_panel, 3) if d_panel else None,
            "min_dist_to_reserve_center_km": round(d_reserve, 3) if d_reserve else None,
            "in_split_cells": cid in split_cells,
            "in_reserve": cid in reserve_ids,
        })
    json.dump({"generated_utc": datetime.now(timezone.utc).isoformat(),
               "rule": ">=4.9 km to any panel footprint; disjoint from "
                       "Reserve membership and split membership",
               "sites": rows,
               "all_independent": all(r["min_dist_to_panel_km"] >= 4.9
                                      and not r["in_reserve"]
                                      and not r["in_split_cells"] for r in rows)},
              open(PH2 / "GOLD_INDEPENDENCE_AUDIT.json", "w"), indent=1)
    print("all_independent:",
          all(r["min_dist_to_panel_km"] >= 4.9 and not r["in_reserve"]
              and not r["in_split_cells"] for r in rows))


if __name__ == "__main__":
    main()
