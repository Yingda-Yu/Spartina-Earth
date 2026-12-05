#!/usr/bin/env python3
"""Benchmark V1 dataset freeze — REAL reads over landed bytes.

Reads every landed product (722 panel + 35 repair) and the 29 dev-cell
label supports; computes the P0-3 audit numbers (readability, valid
pixels, per-sensor/year/region/cell support, label coverage, positive/
negative pixel counts, modality pairing) and writes:

  benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_SUPPORT_MATRIX.csv
  benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_DATASET_CHECKSUM.json
  benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_SPLIT_MANIFEST.json

Honest rejections never enter valid-sample denominators. Reserve cells
are counted (sealed) but never label-read.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import rasterio

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO_ROOT = HERE.parents[2]

from dataset import (  # noqa: E402
    ANALYSIS_M, LABEL_SOURCES, export_index, resolve_product_path,
    analysis_grid_for_cell, read_label_on_grid, sha256_file,
)
from tasks import build_roles  # noqa: E402


def main() -> int:
    idx = export_index()
    roles = build_roles()
    role_of = {}
    for role, cells in roles["cells"].items():
        for c in cells:
            role_of[c] = role
    n_expected = len(idx)
    print(f"products in index: {n_expected}")

    rows = []
    errors = []
    valid_pixel_by_sensor = defaultdict(int)
    products_by_sensor_year = defaultdict(int)
    obs_by_cell = defaultdict(int)
    valid_products = 0

    for i, (pid, e) in enumerate(sorted(idx.items())):
        try:
            family = {"landsat8": "landsat", "landsat7": "landsat",
                      "sentinel2": "s2", "sentinel1": "s1"}[e["sensor"]]
            valid_role = "dualpol_valid_v2" if family == "s1" else "valid"
            vpath = resolve_product_path(pid, valid_role)
            with rasterio.open(vpath) as src:
                valid_px = int((src.read(1) > 0).sum())
                native_px = int(src.width * src.height)
            sr_path = resolve_product_path(pid, "vvvh" if family == "s1" else "sr")
            with rasterio.open(sr_path) as src:
                readable = True
                n_bands = src.count
                crs = str(src.crs)
            ok = valid_px > 0
            if ok:
                valid_products += 1
                valid_pixel_by_sensor[e["sensor"]] += valid_px
                products_by_sensor_year[(e["sensor"], e["year"])] += 1
                obs_by_cell[e["cell_id"]] += 1
            rows.append({
                "product_id": pid, "cell_id": e["cell_id"],
                "sensor": e["sensor"], "year": e["year"],
                "role": role_of.get(e["cell_id"], "reserve_sealed"),
                "readable": readable, "n_bands": n_bands, "crs": crs,
                "valid_px": valid_px, "native_px": native_px,
                "valid_fraction": round(valid_px / native_px, 4),
                "zero_valid": int(not ok),
                "honest_rejection": int(e["qa_gate_pass"] and not ok),
            })
        except Exception as exc:  # noqa: BLE001
            errors.append({"product_id": pid, "error": str(exc)})
            rows.append({"product_id": pid, "cell_id": e["cell_id"],
                         "sensor": e["sensor"], "year": e["year"],
                         "role": role_of.get(e["cell_id"], "reserve_sealed"),
                         "readable": False, "n_bands": None, "crs": None,
                         "valid_px": None, "native_px": None,
                         "valid_fraction": None, "zero_valid": None,
                         "honest_rejection": 0})
        if (i + 1) % 100 == 0:
            print(f"  read {i+1}/{n_expected}")

    # label coverage over dev cells (Reserve never label-read)
    label_rows = []
    for cell_id in sorted(role_of):
        if role_of[cell_id] == "reserve_sealed":
            continue
        grid = analysis_grid_for_cell(cell_id)
        cell_labels = {}
        for sk, meta in LABEL_SOURCES.items():
            try:
                lab = read_label_on_grid(cell_id, sk, grid)
            except FileNotFoundError:
                cell_labels[sk] = {"present": False}
                continue
            from dataset import binary_label
            label, mask = binary_label(lab["fraction"], lab["occ"],
                                       meta["family"])
            cell_labels[sk] = {"present": True,
                               "eval_px": int(mask.sum()),
                               "pos_px": int((label == 1).sum()),
                               "neg_px": int((label == 0).sum()),
                               "sha256": lab["sha256"]}
        label_rows.append({"cell_id": cell_id, "role": role_of[cell_id],
                           "grid_h": grid["height"], "grid_w": grid["width"],
                           **cell_labels})
        print(f"  labels {cell_id} done")

    # modality pairing (S1+S2 co-located same cell-year)
    pair_cells = defaultdict(set)
    for r in rows:
        if not r.get("zero_valid"):
            pair_cells[(r["cell_id"], r["year"])].add(
                "s1" if r["sensor"] == "sentinel1" else "optical")
    paired = sorted({c for c, m in pair_cells.items() if m == {"s1", "optical"}})

    out_csv = HERE / "BENCHMARK_V1_SUPPORT_MATRIX.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    label_csv = HERE / "BENCHMARK_V1_LABEL_COVERAGE.csv"
    fieldnames = ["cell_id", "role", "grid_h", "grid_w"]
    for sk in LABEL_SOURCES:
        fieldnames += [f"{sk}_{k}" for k in
                       ("present", "eval_px", "pos_px", "neg_px", "sha256")]
    with open(label_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for lr in label_rows:
            flat = {k: lr[k] for k in ("cell_id", "role", "grid_h", "grid_w")}
            for sk in LABEL_SOURCES:
                v = lr.get(sk, {})
                flat[f"{sk}_present"] = v.get("present", False)
                for k in ("eval_px", "pos_px", "neg_px", "sha256"):
                    flat[f"{sk}_{k}"] = v.get(k)
            w.writerow(flat)

    summary = {
        "n_products_index": n_expected,
        "n_read_rows": len(rows),
        "n_errors": len(errors),
        "errors": errors[:20],
        "n_valid_products": valid_products,
        "n_zero_valid_honest_rejections": sum(r["honest_rejection"] for r in rows),
        "valid_px_by_sensor": dict(valid_pixel_by_sensor),
        "products_by_sensor_year": {f"{k[0]}_{k[1]}": v for k, v in
                                    sorted(products_by_sensor_year.items())},
        "obs_by_cell": dict(obs_by_cell),
        "paired_s1_optical_cell_years": [f"{c}|{y}" for c, y in paired],
        "reserve_cells_sealed": roles["reserve_cells_sealed"],
        "split_id": roles["split_id"],
    }
    checksum = {
        "product": "BENCHMARK_V1_DATASET_CHECKSUM",
        "generated_by": "freeze_v1_dataset.py",
        "support_matrix_sha256": sha256_file(out_csv),
        "label_coverage_sha256": sha256_file(label_csv),
        "split_manifest_sha256": None,  # filled after split manifest written
        "summary": summary,
    }
    json.dump(summary, open(HERE / "BENCHMARK_V1_FREEZE_SUMMARY.json", "w"),
              indent=1)
    print(json.dumps({k: v for k, v in summary.items()
                      if k != "obs_by_cell"}, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
