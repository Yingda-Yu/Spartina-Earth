#!/usr/bin/env python3
"""Phase II P2-B: label-source disagreement research.

Compares binary Spartina reference masks between legal reference sources
on their common temporal/spatial/semantic domain, for all 29 development
cells (Reserve never read). Pairs:
  CMSA_2020  vs GEODATA_2020   (same year, raster vs vector-positive)
  CMSA_2020  vs CM-SSM_2020    (same year; CM-SSM EXTERNAL_REFERENCE_ONLY)
  CMSA_2020  vs CMSA_2021      (temporal drift within one source)
  GEODATA_2015 vs GEODATA_2020 (temporal drift within one source)

Binary semantics are the frozen ones (dataset.binary_label). The common
domain of a pair = pixels where BOTH sources define a valid binary value
(positive or background; mixed/unknown excluded from that pair's
denominator). Metrics per cell: intersection, union, agreement,
disagreement, boundary disagreement (disagreement within 1 px dilation of
either source's positive boundary), area difference. No source is assumed
ground truth.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import (LABEL_SOURCES, analysis_grid_for_cell,
                     binary_label, read_label_on_grid)
from tasks import build_roles

PHASE2 = HERE / "phase2"
MAPS = PHASE2 / "PHASE_II_DIAGNOSTIC_MAPS"

PAIRS = [
    ("CMSA_2020", "GEODATA_2020"),
    ("CMSA_2020", "CM-SSM_2020"),
    ("CMSA_2020", "CMSA_2021"),
    ("GEODATA_2015", "GEODATA_2020"),
]


def binary_mask(cell_id: str, source_key: str):
    grid = analysis_grid_for_cell(cell_id)
    lab = read_label_on_grid(cell_id, source_key, grid)
    family = LABEL_SOURCES[source_key]["family"]
    label, valid = binary_label(lab["fraction"], lab["occ"], family)
    return label, valid  # {0,1,255}; valid = eval domain


def boundary_disagreement(pos_a: np.ndarray, pos_b: np.ndarray,
                          dom: np.ndarray) -> int:
    """Disagreement pixels within 1 px of either positive boundary."""
    from scipy import ndimage
    disagree = dom & (pos_a != pos_b)
    band = ndimage.binary_dilation(pos_a, iterations=1) | \
        ndimage.binary_dilation(pos_b, iterations=1)
    return int((disagree & band).sum())


def main() -> int:
    roles = build_roles()
    cells = sorted(roles["cells"]["train"] + roles["cells"]["validation"]
                   + roles["cells"]["test"])
    rows = []
    maps_dir = MAPS
    maps_dir.mkdir(parents=True, exist_ok=True)
    map_cells = {"CNA10K-R00292-C00145", "CNA10K-R00344-C00157",
                 "CNA10K-R00377-C00131"}
    for cell in cells:
        cache: dict[str, tuple] = {}
        for a, b in PAIRS:
            for k in (a, b):
                if k not in cache:
                    cache[k] = binary_mask(cell, k)
            la, va = cache[a]
            lb, vb = cache[b]
            dom = va & vb
            pa, pb = (la == 1) & dom, (lb == 1) & dom
            n_dom = int(dom.sum())
            inter = int((pa & pb).sum())
            union = int((pa | pb).sum())
            rec = {
                "cell_id": cell,
                "pair": f"{a}_vs_{b}",
                "n_common_domain_px": n_dom,
                "pos_a": int(pa.sum()), "pos_b": int(pb.sum()),
                "intersection": inter, "union": union,
                "jaccard": inter / union if union else None,
                "agreement_px": int((~(pa ^ pb) & dom).sum()),
                "disagreement_px": int((pa ^ pb).sum()),
                "disagreement_frac": (int((pa ^ pb).sum()) / n_dom)
                if n_dom else None,
                "boundary_disagreement_px":
                    boundary_disagreement(pa, pb, dom),
                "area_diff_px": int(pa.sum()) - int(pb.sum()),
                "a_only": int((pa & ~pb).sum()),
                "b_only": int((pb & ~pa).sum()),
            }
            rows.append(rec)
        # diagnostic maps for chosen cells (CMSA_2020 vs GEODATA_2020)
        if cell in map_cells:
            la, va = cache["CMSA_2020"]
            lb, vb = cache["GEODATA_2020"]
            dom = va & vb
            rgb_map = np.zeros((*la.shape, 3), dtype=np.uint8)
            rgb_map[dom & (la == 1) & (lb == 1)] = (255, 255, 255)   # both
            rgb_map[dom & ((la == 1) & (lb != 1))] = (255, 80, 40)   # CMSA only
            rgb_map[dom & ((lb == 1) & (la != 1))] = (60, 130, 255)  # GEODATA only
            rgb_map[~dom] = (30, 30, 30)
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6, 6), dpi=150)
            ax.imshow(rgb_map, interpolation="nearest")
            ax.set_title(f"{cell}\nCMSA_2020 vs GEODATA_2020 "
                         "(white=both red=CMSA-only blue=GEODATA-only)")
            ax.axis("off")
            fig.savefig(maps_dir / f"disagree_{cell}_CMSA2020_vs_GEODATA2020.png",
                        bbox_inches="tight")
            plt.close(fig)
    out = PHASE2 / "LABEL_DISAGREEMENT_ROWS.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out} ({len(rows)} rows)")
    # aggregate per pair
    import json
    agg = {}
    for a, b in PAIRS:
        key = f"{a}_vs_{b}"
        rs = [r for r in rows if r["pair"] == key]
        n_cells_pos = sum(1 for r in rs if (r["pos_a"] or 0) + (r["pos_b"] or 0) > 0)
        agg[key] = {
            "n_cells": len(rs),
            "n_cells_with_any_positive": n_cells_pos,
            "cells_with_both_positive": sum(1 for r in rs
                                            if r["pos_a"] > 0 and r["pos_b"] > 0),
            "cells_a_only_positive": sum(1 for r in rs
                                         if r["pos_a"] > 0 and r["pos_b"] == 0),
            "cells_b_only_positive": sum(1 for r in rs
                                         if r["pos_b"] > 0 and r["pos_a"] == 0),
            "pooled_intersection": sum(r["intersection"] for r in rs),
            "pooled_union": sum(r["union"] for r in rs),
            "pooled_a_only": sum(r["a_only"] for r in rs),
            "pooled_b_only": sum(r["b_only"] for r in rs),
            "pooled_disagreement_px": sum(r["disagreement_px"] for r in rs),
            "pooled_boundary_disagreement_px":
                sum(r["boundary_disagreement_px"] for r in rs),
        }
        u = agg[key]["pooled_union"]
        agg[key]["pooled_jaccard"] = (agg[key]["pooled_intersection"] / u) if u else None
    json.dump(agg, open(PHASE2 / "LABEL_DISAGREEMENT_AGGREGATE.json", "w"),
              indent=1)
    for k, v in agg.items():
        print(k, {kk: v[kk] for kk in
                  ("n_cells_with_any_positive", "cells_with_both_positive",
                   "cells_a_only_positive", "cells_b_only_positive",
                   "pooled_jaccard")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
