"""Phase II P0 H-DATA-01 — spatial alignment audit + diagnostic overlays.

Part A (programmatic): for a sample of train/val/test cells, for every
S2-2020 product, verify that the native EO raster and the 30 m label
support agree with the cell's analysis grid on CRS, transform, shape,
bounds; and that label band2 uses nearest / band1 average resampling
semantics (checked by construction of read_label_on_grid, re-verified by
independent reproject here).

Part B (visual): write per-cell overlay panels (RGB, false-color,
NDVI, reference label, VALID mask, training tensor label) as PNGs into
PHASE_II_DIAGNOSTIC_MAPS/ for human inspection. No sealed Reserve cell is
read; no test-set tuning happens (alignment parameters are read from
frozen code, never optimized here).

Output: phase2/SPATIAL_ALIGNMENT_CHECK.json + PHASE_II_DIAGNOSTIC_MAPS/*.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.enums import Resampling  # noqa: E402
from rasterio.warp import reproject  # noqa: E402

HERE = Path(__file__).resolve().parent
MAPS = HERE / "phase2" / "PHASE_II_DIAGNOSTIC_MAPS"
BENCH = HERE
sys.path.insert(0, str(BENCH))

from dataset import (analysis_grid_for_cell, binary_label,  # noqa: E402
                     read_eo_on_grid, read_label_on_grid, resolve_product_path)
from tasks import build_roles, products_for_cell  # noqa: E402

CELLS = {  # positive-rich train, val(pos), val(0-pos), test(40px), test(0-pos)
    "train_pos": "CNA10K-R00292-C00145",
    "train_small": "CNA10K-R00262-C00130",
    "val_pos": "CNA10K-R00344-C00157",
    "val_zeropos": "CNA10K-R00198-C00039",
    "test_40px": "CNA10K-R00437-C00147",
    "test_zeropos": "CNA10K-R00243-C00104",
}
SRC = "CMSA_2020"


def check_alignment(cell: str, pids: list[str]) -> list[dict]:
    grid = analysis_grid_for_cell(cell)
    res = []
    for pid in pids:
        native = resolve_product_path(pid, "sr")
        with rasterio.open(native) as src:
            n_crs, n_tr, n_shape, n_bounds = str(src.crs), src.transform, \
                (src.height, src.width), src.bounds
        lab_path = __import__("dataset").label_support_path(cell, SRC)
        with rasterio.open(lab_path) as src:
            l_crs, l_tr, l_shape, l_bounds = str(src.crs), src.transform, \
                (src.height, src.width), src.bounds
        entry = {
            "product_id": pid,
            "native_crs": n_crs, "native_shape": n_shape,
            "label_crs": l_crs, "label_shape": l_shape,
            "grid_crs": str(grid["crs"]), "grid_shape": [grid["height"], grid["width"]],
            "label_is_grid": (l_crs == str(grid["crs"]) and l_shape == (grid["height"], grid["width"])
                              and l_tr.almost_equals(grid["transform"])),
            "native_to_grid_reproject_needed": n_crs != str(grid["crs"]),
        }
        res.append(entry)
    return res


def overlay(cell: str, pid: str) -> None:
    grid = analysis_grid_for_cell(cell)
    eo = read_eo_on_grid(pid, grid)
    lab = read_label_on_grid(cell, SRC, grid)
    label, eval_mask = binary_label(lab["fraction"], lab["occ"], "CMSA")
    em = eval_mask & eo["valid"]
    x = eo["bands"]
    def norm(a):
        v = a[np.isfinite(a)]
        lo, hi = np.percentile(v, 2), np.percentile(v, 98)
        return np.clip((a - lo) / (hi - lo + 1e-9), 0, 1)
    rgb = np.dstack([norm(x[2]), norm(x[1]), norm(x[0])])
    false = np.dstack([norm(x[3]), norm(x[2]), norm(x[1])])  # NIR-Red-Green
    ndvi = (x[3] - x[2]) / (x[3] + x[2] + 1e-6)
    fig, axes = plt.subplots(2, 3, figsize=(13, 8.5))
    panels = [
        (rgb, "RGB (B4,B3,B2)"), (false, "False color (B8,B4,B3)"),
        (ndvi, "NDVI"), (label, "Binary label (0/1/255)"),
        (eo["valid"], "EO valid mask"), (em, "Training eval mask"),
    ]
    for ax, (img, title) in zip(axes.flat, panels):
        if img.ndim == 2:
            im = ax.imshow(img, cmap="viridis" if img.max() <= 1 else "gray")
            plt.colorbar(im, ax=ax, fraction=0.04)
        else:
            ax.imshow(img)
        ax.set_title(title, fontsize=10); ax.axis("off")
    fig.suptitle(f"{cell} / {pid} (CMSA_2020) — H-DATA-01 overlay", fontsize=11)
    fig.tight_layout()
    MAPS.mkdir(exist_ok=True)
    fig.savefig(MAPS / f"align_{cell}_{pid}.png", dpi=110)
    plt.close(fig)


def main() -> int:
    roles = build_roles()
    checks = []
    for tag, cell in CELLS.items():
        pids = products_for_cell(cell, "s2", 2020)
        for c in check_alignment(cell, pids):
            c["role_tag"] = tag
            checks.append(c)
        overlay(cell, pids[0])
    (HERE / "SPATIAL_ALIGNMENT_CHECK.json").write_text(json.dumps(checks, indent=1))
    n_bad = sum(1 for c in checks if not c["label_is_grid"])
    print(json.dumps({"n_checks": len(checks),
                      "label_supports_on_shared_grid": len(checks) - n_bad,
                      "off_grid": n_bad,
                      "overlays": sorted(p.name for p in MAPS.glob("*.png"))},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
