#!/usr/bin/env python3
"""Phase III P0 label science: harmonized cross-source agreement.

Extends the Phase II disagreement study (phase2_label_disagreement.py,
reusing its frozen-semantics binary mask loader) with:
  - Dice, precision, recall, specificity, NPV (not just Jaccard)
  - negative-agreement metrics
  - area disagreement ratio
  - patch-size-dependent disagreement (bins of source-A patch size)
  - regional (province) aggregation
  - native-resolution note (per-cell supports are the frozen 30 m
    reduction; native-resolution support areas come from
    benchmark_v1_label_supports_v1.csv and are compared separately)

All comparisons on the common valid domain (year + coverage controlled;
species-definition control documented in the protocol). Reserve never read.
Output: phase2/LABEL_AGREEMENT_GEODATA/ (per-pair CSVs + AGGREGATE.json).
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import binary_label, analysis_grid_for_cell, read_label_on_grid, LABEL_SOURCES
from tasks import build_roles
from phase2_label_disagreement import binary_mask, PAIRS as P2_PAIRS

OUT = HERE / "phase2" / "LABEL_AGREEMENT_GEODATA"
OUT.mkdir(parents=True, exist_ok=True)

# same-year cross-source pairs + within-source drift pairs
PAIRS = sorted({*P2_PAIRS,
                ("GEODATA_2020", "CM-SSM_2020"),
                ("GEODATA_2015", "CM-SSM_2020"),
                ("GEODATA_2015", "CMSA_2020")  # year-mismatched: reported
                })                             # separately, flagged
YEAR_PAIRS = {("CMSA_2020", "GEODATA_2020"), ("CMSA_2020", "CM-SSM_2020"),
              ("GEODATA_2020", "CM-SSM_2020"), ("GEODATA_2015", "CM-SSM_2020"),
              ("CMSA_2020", "CMSA_2021"), ("GEODATA_2015", "GEODATA_2020")}
PATCH_BINS = [(1, 10, "<10px"), (10, 100, "10-100px"), (100, 1000, "100-1000px"),
              (1000, 10 ** 9, ">1000px")]


def patch_size_disagreement(pa, pb, dom):
    """Disagreement fraction binned by source-A patch size."""
    lbl, n = ndimage.label(pa, structure=np.ones((3, 3)))
    if n == 0:
        return {}
    sizes = np.bincount(lbl.ravel())
    dis = dom & (pa != pb)
    out = {}
    for lo, hi, name in PATCH_BINS:
        m = np.isin(lbl, np.where((sizes[1:] >= lo) & (sizes[1:] < hi))[0] + 1)
        if m.sum() == 0:
            continue
        out[name] = {
            "pos_px": int(m.sum()),
            "disagreement_px": int((dis & m).sum()),
            "disagreement_frac": float((dis & m).sum() / m.sum()),
        }
    return out


def main() -> int:
    sm = json.load(open(HERE / "BENCHMARK_V1_SPLIT_MANIFEST.json"))
    prov = sm["cell_provinces"]
    roles = build_roles()
    cells = sorted(roles["cells"]["train"] + roles["cells"]["validation"]
                   + roles["cells"]["test"])
    rows = []
    cache: dict[tuple, tuple] = {}

    def mask(cell, src):
        if (cell, src) not in cache:
            cache[(cell, src)] = binary_mask(cell, src)
        return cache[(cell, src)]

    for cell in cells:
        for a, b in PAIRS:
            la, va = mask(cell, a)
            lb, vb = mask(cell, b)
            dom = va & vb
            pa, pb = (la == 1) & dom, (lb == 1) & dom
            n_dom = int(dom.sum())
            if n_dom == 0:
                continue
            tp = int((pa & pb).sum()); fp = int((pa & ~pb).sum())
            fn = int((~pa & pb).sum()); tn = int((~pa & ~pb).sum())
            inter, union = tp, tp + fp + fn
            dis = int(fp + fn)
            band = ndimage.binary_dilation(pa) | ndimage.binary_dilation(pb)
            bnd = int((dom & (pa != pb) & band).sum())
            area_a = pa.sum(); area_b = pb.sum()
            row = {
                "cell_id": cell, "province": prov.get(cell, "UNKNOWN"),
                "pair": f"{a}_vs_{b}",
                "pair_class": ("SAME_YEAR_CROSS_SOURCE"
                               if (a, b) in YEAR_PAIRS and a.split("_")[0] != b.split("_")[0]
                               else "SAME_YEAR_CROSS_SOURCE" if (a, b) in YEAR_PAIRS and "CM-SSM" in (a, b)
                               else "YEAR_MISMATCHED" if (a, b) == ("GEODATA_2015", "CMSA_2020")
                               else "WITHIN_SOURCE_DRIFT"),
                "n_common_domain_px": n_dom,
                "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                "jaccard": inter / union if union else None,
                "dice": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
                "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn) if tp + fn else None,
                "specificity": tn / (tn + fp) if tn + fp else None,
                "npv": tn / (tn + fn) if tn + fn else None,
                "positive_agreement_fleiss": (2 * tp / (2 * tp + fp + fn)
                                              if (2 * tp + fp + fn) else None),
                "negative_agreement_fleiss": (2 * tn / (2 * tn + fp + fn)
                                              if (2 * tn + fp + fn) else None),
                "disagreement_px": dis,
                "disagreement_frac": dis / n_dom,
                "boundary_disagreement_px": bnd,
                "boundary_disagreement_frac": bnd / max(dis, 1),
                "area_a_px": int(area_a), "area_b_px": int(area_b),
                "area_disagreement_ratio": (abs(int(area_a) - int(area_b))
                                            / max(int(area_a) + int(area_b), 1)),
                "area_a_ha": area_a * 0.09, "area_b_ha": area_b * 0.09,
            }
            rows.append(row)
        print(f"  {cell} done", flush=True)

    # patch-size-dependent disagreement (only meaningful where positives exist)
    psd_rows = []
    for cell in cells:
        for a, b in PAIRS:
            la, va = mask(cell, a)
            lb, vb = mask(cell, b)
            dom = va & vb
            pa, pb = (la == 1) & dom, (lb == 1) & dom
            if not pa.any():
                continue
            for bin_name, m in patch_size_disagreement(pa, pb, dom).items():
                psd_rows.append({"cell_id": cell, "pair": f"{a}_vs_{b}",
                                 "patch_bin": bin_name, **m})

    # write per-pair CSVs + aggregate
    json_rows = defaultdict(list)
    for r in rows:
        json_rows[r["pair"]].append(r)
    agg = {}
    for pair, rs in json_rows.items():
        with open(OUT / f"pair_{pair}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0].keys()))
            w.writeheader(); w.writerows(rs)
        def mmean(k):
            vals = [r[k] for r in rs if r[k] is not None]
            return (sum(vals) / len(vals)) if vals else None
        pos_rs = [r for r in rs if r["area_a_px"] + r["area_b_px"] > 0]
        agg[pair] = {
            "n_cells": len(rs),
            "cells_with_any_positive": len(pos_rs),
            "pooled_tp": sum(r["tp"] for r in rs),
            "pooled_fp": sum(r["fp"] for r in rs),
            "pooled_fn": sum(r["fn"] for r in rs),
            "pooled_tn": sum(r["tn"] for r in rs),
            "pooled_jaccard": (sum(r["tp"] for r in rs)
                               / max(sum(r["tp"] + r["fp"] + r["fn"] for r in rs), 1)),
            "pooled_dice": (2 * sum(r["tp"] for r in rs)
                            / max(2 * sum(r["tp"] for r in rs)
                                  + sum(r["fp"] for r in rs)
                                  + sum(r["fn"] for r in rs), 1)),
            "mean_cell_jaccard": mmean("jaccard"),
            "mean_cell_dice": mmean("dice"),
            "mean_precision": mmean("precision"),
            "mean_recall": mmean("recall"),
            "mean_specificity": mmean("specificity"),
            "mean_negative_agreement": mmean("negative_agreement_fleiss"),
            "boundary_frac_of_disagreement": mmean("boundary_disagreement_frac"),
            "mean_area_disagreement_ratio": mmean("area_disagreement_ratio"),
            "disagreement_px_total": sum(r["disagreement_px"] for r in rs),
        }
        # regional disagreement
        reg = defaultdict(lambda: [0, 0])
        for r in rs:
            reg[r["province"]][0] += r["disagreement_px"]
            reg[r["province"]][1] += r["n_common_domain_px"]
        agg[pair]["regional_disagreement"] = {
            p: {"disagreement_px": v[0], "domain_px": v[1],
                "frac": v[0] / max(v[1], 1)} for p, v in sorted(reg.items())}

    with open(OUT / "patch_size_disagreement.csv", "w", newline="") as f:
        if psd_rows:
            w = csv.DictWriter(f, fieldnames=list(psd_rows[0].keys()))
            w.writeheader(); w.writerows(psd_rows)
    # pooled patch bins per pair
    psd_agg = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in psd_rows:
        psd_agg[r["pair"]][r["patch_bin"]][0] += r["disagreement_px"]
        psd_agg[r["pair"]][r["patch_bin"]][1] += r["pos_px"]
    agg["patch_size_pooled"] = {
        p: {b: {"disagreement_px": v[0], "pos_px": v[1],
                "frac": v[0] / max(v[1], 1)} for b, v in bins.items()}
        for p, bins in psd_agg.items()}

    json.dump(agg, open(OUT / "AGGREGATE.json", "w"), indent=1)
    print(json.dumps({p: {k: round(v, 4) if isinstance(v, float) else v
                          for k, v in d.items()
                          if k in ("pooled_jaccard", "pooled_dice",
                                   "mean_precision", "mean_recall",
                                   "mean_specificity", "cells_with_any_positive")}
                      for p, d in agg.items() if p.startswith(("CMSA", "GEODATA"))},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
