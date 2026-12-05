"""Phase II P0 H-DATA-02 — per-source label semantics matrix.

For every dev cell x benchmark label source, reads the frozen 30 m label
support (band1 fraction, band2 occ_class) and measures, on the cell's
analysis grid:
  occ class counts (0/1/2/3), fraction finite/zero/positive/mixed,
  and the derived binary_label() outputs (positive / background / valid /
  masked) exactly as the training pipeline sees them.

Output: phase2/LABEL_SEMANTICS_MATRIX.csv (29 cells x 5 sources).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dataset import (LABEL_SOURCES, analysis_grid_for_cell, binary_label,  # noqa: E402
                     label_support_path, read_label_on_grid)
from tasks import build_roles  # noqa: E402

FIELDS = ["cell_id", "role", "source_key", "family", "year",
          "n_total", "occ_0_unknown", "occ_1_pure_pos", "occ_2_mixed",
          "occ_3_pure_neg", "frac_notfinite", "frac_zero", "frac_low",
          "frac_high", "bin_positive", "bin_background", "bin_valid",
          "bin_masked", "pos_frac_of_valid"]


def main() -> int:
    roles = build_roles()
    cell_roles = {c: "train" for c in roles["cells"]["train"]}
    cell_roles.update({c: "validation" for c in roles["cells"]["validation"]})
    cell_roles.update({c: "test" for c in roles["cells"]["test"]})
    dev_cells = sorted(cell_roles.keys())
    assert dev_cells, "no dev cells"
    rows = []
    for cell in dev_cells:
        grid = analysis_grid_for_cell(cell)
        n = grid["height"] * grid["width"]
        for src in LABEL_SOURCES:
            p = label_support_path(cell, src)
            fam = LABEL_SOURCES[src]["family"]
            if not p.exists():
                continue
            lab = read_label_on_grid(cell, src, grid)
            frac, occ = lab["fraction"], lab["occ"]
            y = frac >= 0.90
            mixed = (frac > 0.0) & (frac < 0.90)
            notfinite = ~np.isfinite(frac)
            if fam == "GEODATA":
                background = occ == 3
                unknown = (occ == 0) | notfinite
            else:
                background = np.isfinite(frac) & (frac <= 0.0)
                unknown = notfinite
            valid = (y | background) & ~mixed & ~unknown
            nv = int(valid.sum())
            rows.append({
                "cell_id": cell, "role": cell_roles.get(cell, "?"),
                "source_key": src, "family": fam,
                "year": LABEL_SOURCES[src]["year"], "n_total": n,
                "occ_0_unknown": int((occ == 0).sum()),
                "occ_1_pure_pos": int((occ == 1).sum()),
                "occ_2_mixed": int((occ == 2).sum()),
                "occ_3_pure_neg": int((occ == 3).sum()),
                "frac_notfinite": int(notfinite.sum()),
                "frac_zero": int((np.isfinite(frac) & (frac == 0)).sum()),
                "frac_low": int(((frac > 0) & (frac < 0.9)).sum()),
                "frac_high": int((y).sum()),
                "bin_positive": int(y.sum()),
                "bin_background": int(background.sum()),
                "bin_valid": nv,
                "bin_masked": int(n - nv),
                "pos_frac_of_valid": round(float(y.sum()) / nv, 6) if nv else "",
            })
    out = HERE / "LABEL_SEMANTICS_MATRIX.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
