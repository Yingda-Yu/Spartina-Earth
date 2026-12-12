#!/usr/bin/env python3
"""Build the Benchmark V1 development-cell panel CSV (29 dev cells).

Derives, from the frozen v0.2 panel and Reserve (no outcome statistics
read), the development cells = 53 panel cells MINUS 24 sealed Reserve
cells, with Albers-cell centroids in lon/lat. Emits
datasets/manifests/benchmark_v1_dev_cells.csv.

Reserve cells are hard-excluded: their labels are never built or read.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from pyproj import Transformer  # noqa: E402

from spartina.data.national.grid import (  # noqa: E402
    CHINA_ALBERS_PROJ4,
    GridKind,
    GridSpec,
    parse_cell_id,
)

ALBERS = None  # CHINA_ALBERS_PROJ4 imported from the grid module below
PANEL = REPO_ROOT / "benchmarks/spartinashift/v0_2/SPARTINASHIFT_V0_2_CELL_PANEL.json"
RESERVE = REPO_ROOT / "benchmarks/spartinashift/v0_2/V0_2_FRESH_TEST_RESERVE.json"
OUT = REPO_ROOT / "datasets/manifests/benchmark_v1_dev_cells.csv"

spec = GridSpec(GridKind.CHINA_ALBERS)
fwd = Transformer.from_proj(CHINA_ALBERS_PROJ4, "EPSG:4326", always_xy=True)

reserve = json.load(open(RESERVE))
reserve_ids = {m["cell_id"] for m in reserve["members"]}
panel_ids = json.load(open(PANEL))["selected_cell_ids"]

dev = [c for c in panel_ids if c not in reserve_ids]
assert len(dev) == 29, f"expected 29 dev cells, got {len(dev)}"
overlap = reserve_ids & set(panel_ids)
assert len(overlap) == 24, overlap

rows = []
for cell_id in sorted(dev):
    ref = parse_cell_id(cell_id)
    assert ref.kind is GridKind.CHINA_ALBERS
    xmin, ymin, xmax, ymax = spec.cell_bounds_projected(ref.row, ref.col)
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    lon, lat = fwd.transform(cx, cy)
    rows.append({"cell_id": cell_id, "center_lon": f"{lon:.6f}",
                 "center_lat": f"{lat:.6f}"})

with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["cell_id", "center_lon", "center_lat"])
    w.writeheader()
    w.writerows(rows)

print(f"dev cells: {len(rows)} (reserve excluded: {len(overlap)}) -> {OUT}")
for r in rows[:3]:
    print(r)
