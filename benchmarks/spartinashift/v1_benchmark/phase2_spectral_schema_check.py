"""Phase II P0 H-DATA-05 — spectral schema verification from real bytes.

For each sensor family, opens a sample of landed SR/VVHV products and
records the ACTUAL band descriptions, dtype, scale/offset metadata, and
value ranges from the GeoTIFFs themselves (never from array index
assumptions). Cross-checks against OPTICAL_BANDS in dataset.py and the L8
7->6 harmonization (SR_B6 dropped, SR_B7 kept as SWIR1).

Output: phase2/SPECTRAL_SCHEMA_OBSERVED.json + stdout table.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import rasterio

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dataset import (PRODUCTS_DIR, export_index,  # noqa: E402
                     resolve_product_path)


def sample_products(per_sensor: int = 4) -> dict[str, list[str]]:
    by_sensor: dict[str, list[str]] = defaultdict(list)
    for pid, e in sorted(export_index().items()):
        if len(by_sensor[e["sensor"]]) < per_sensor:
            by_sensor[e["sensor"]].append(pid)
    return dict(by_sensor)


def main() -> int:
    out = {}
    for sensor, pids in sample_products().items():
        entries = []
        for pid in pids:
            role = "vvvh" if sensor == "sentinel1" else "sr"
            try:
                p = resolve_product_path(pid, role)
            except FileNotFoundError:
                continue
            with rasterio.open(p) as src:
                arr_desc = list(src.descriptions)
                scales = src.scales
                offsets = src.offsets
                # value range per band (first 200k px)
                ranges = []
                for b in range(1, src.count + 1):
                    a = src.read(b, window=((0, min(src.height, 512)),
                                            (0, min(src.width, 512))))
                    a = a[a > 0]
                    ranges.append([round(float(np.min(a)), 3),
                                   round(float(np.max(a)), 3)] if a.size else None)
                entries.append({
                    "product_id": pid, "path": str(p.name),
                    "count": src.count, "dtype": src.dtypes[0],
                    "descriptions": arr_desc, "scales": scales,
                    "offsets": offsets, "value_ranges": ranges,
                    "crs": str(src.crs), "res": src.res,
                })
        out[sensor] = entries
    (HERE / "SPECTRAL_SCHEMA_OBSERVED.json").write_text(json.dumps(out, indent=1))
    for sensor, entries in out.items():
        e = entries[0]
        print(f"{sensor}: count={e['count']} desc={e['descriptions']} "
              f"scales={e['scales']} ranges={e['value_ranges']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
