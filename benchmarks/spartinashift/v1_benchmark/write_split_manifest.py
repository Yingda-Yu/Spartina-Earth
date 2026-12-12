#!/usr/bin/env python3
"""Write BENCHMARK_V1_SPLIT_MANIFEST.json and run the real leakage audit
(A1/A2/A3/A5) via engineering/dataset_validation/validate_splits.py."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO_ROOT / "src"))

from tasks import build_roles, region_task_cells  # noqa: E402
from dataset import sha256_file  # noqa: E402
from spartina.data.national.grid import GridKind, GridSpec, parse_cell_id  # noqa: E402

spec = GridSpec(GridKind.CHINA_ALBERS)


def cell_geojson(cells: list[str]) -> dict:
    feats = []
    for cid in sorted(cells):
        ref = parse_cell_id(cid)
        xmin, ymin, xmax, ymax = spec.cell_bounds_projected(ref.row, ref.col)
        feats.append({
            "type": "Feature",
            "properties": {"cell_id": cid},
            "geometry": {"type": "Polygon", "coordinates": [
                [[xmin, ymin], [xmax, ymin], [xmax, ymax], [xmin, ymax],
                 [xmin, ymin]]]},
        })
    return {"type": "FeatureCollection", "features": feats}


def main() -> int:
    roles = build_roles()
    all_cells = (roles["cells"]["train"] + roles["cells"]["validation"]
                 + roles["cells"]["test"])
    gj = cell_geojson(all_cells)
    geom_path = HERE / "BENCHMARK_V1_CELL_GEOMETRY.geojson"
    json.dump(gj, open(geom_path, "w"))

    reserve_txt = HERE / "BENCHMARK_V1_RESERVE_CELLS.txt"
    reserve_txt.write_text("\n".join(roles["reserve_cells_sealed"]) + "\n")

    # unit_dates for A3 temporal-grouping evidence (products per cell, all
    # dates of a cell share the cell's role by construction)
    from dataset import export_index
    unit_dates = {}
    for pid, e in export_index().items():
        unit_dates.setdefault(e["cell_id"], []).append(str(e["year"]))
    manifest = {
        "split_id": roles["split_id"],
        "revision": roles["revision"],
        "protocol": "v0.2.2 (EFFECTIVE) + LABEL_USAGE_POLICY_V1",
        "seed": roles["seed"],
        "cells": roles["cells"],
        "cross_region_holdout_provinces": roles["cross_region_holdout_provinces"],
        "track_c_region_tasks": region_task_cells(roles),
        "cell_provinces": roles["cell_provinces"],
        "reserve_cells_sealed": roles["reserve_cells_sealed"],
        "assignment_rule": roles["assignment_rule"],
        "geometry_hash": hashlib.sha256(
            json.dumps(gj, sort_keys=True).encode()).hexdigest(),
        "unit_dates_observation_years": unit_dates,
        "dates_grouped_by_cell": True,
    }
    out = HERE / "BENCHMARK_V1_SPLIT_MANIFEST.json"
    json.dump(manifest, open(out, "w"), indent=1)

    # real leakage audit (A1/A2/A3/A5)
    r = subprocess.run(
        [sys.executable,
         str(REPO_ROOT / "engineering/dataset_validation/validate_splits.py"),
         "--split-manifest", str(out),
         "--geometry-json", str(geom_path),
         "--reserve", str(reserve_txt), "--buffer-m", "250"],
        capture_output=True, text=True, cwd=REPO_ROOT)
    print(r.stdout, r.stderr)
    if r.returncode != 0:
        return r.returncode

    checksum = {
        "product": "BENCHMARK_V1_DATASET_CHECKSUM",
        "split_manifest_sha256": sha256_file(out),
        "cell_geometry_sha256": sha256_file(geom_path),
        "leakage_audit_exit_code": r.returncode,
        "leakage_audit_output": r.stdout.strip().splitlines()[-1],
    }
    prev = json.load(open(HERE / "BENCHMARK_V1_FREEZE_SUMMARY.json"))
    prev["split_manifest_sha256"] = checksum["split_manifest_sha256"]
    json.dump(checksum, open(HERE / "BENCHMARK_V1_DATASET_CHECKSUM.json", "w"),
              indent=1)
    json.dump(prev, open(HERE / "BENCHMARK_V1_FREEZE_SUMMARY.json", "w"),
              indent=1)
    print("split manifest written:", out)
    print("checksum:", checksum["split_manifest_sha256"][:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
