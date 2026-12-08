#!/usr/bin/env python3
"""Phase V P5 (multi-source label science) — source-agreement analysis.

Deep analysis of CMSA_2020 vs GEODATA_2020 label structure over the frozen
227-unit dev cohort (TRAINING_QUEUE_V3.json, document_checksum e6e336f6...):

  per-unit  — overlap, contradiction, one-sided coverage, positive-support
              (km²) per source, agreement rates, on the shared 30 m analysis
              grid of the cell (both sources reprojected to the SAME grid,
              so pixels are aligned by construction);
  pooled    — per-pixel CMSA×GEODATA confusion over the shared binary-valid
              domain, per cohort leg / coastal segment / province / cluster;
  metadata  — observation-process differences (vector-positive vs binary
              raster, background/unknown semantics, year, resolution) from
              the staged label supports manifest + dataset.LABEL_SOURCES.

CPU-only, read-only over the label supports. Outputs:
  work/experiments_phase3/p5_multisource/SOURCE_AGREEMENT_UNITS.csv
  work/experiments_phase3/p5_multisource/SOURCE_AGREEMENT_SUMMARY.json

Full census (all 227 units — cell grids are small 30 m rasters; no sampling).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))
sys.path.insert(0, str(REPO / "benchmarks/spartinashift/v1_benchmark"))

import run_phase5_b_scaling as B  # noqa: E402  (REUSED machinery, not forked)

OUT_DIR = REPO / "work/experiments_phase3/p5_multisource"
UNITS_CSV = OUT_DIR / "SOURCE_AGREEMENT_UNITS.csv"
SUMMARY_JSON = OUT_DIR / "SOURCE_AGREEMENT_SUMMARY.json"

PX_KM2 = 0.0009  # 30 m analysis pixel


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO)).decode().strip()
    except Exception:
        return "unknown"


def unit_agreement(cell_id: str) -> dict:
    """CMSA_2020 vs GEODATA_2020 on the cell's shared 30 m analysis grid."""
    ca, va = B.cell_masks_any(cell_id, "CMSA_2020")
    cb, vb = B.cell_masks_any(cell_id, "GEODATA_2020")
    assert ca.shape == cb.shape, cell_id
    n = ca.size
    both = va & vb                       # shared binary-valid domain D
    n_both = int(both.sum())
    caD, cbD = ca[both], cb[both]
    c_pos_D = int((caD == 1).sum())
    g_pos_D = int((cbD == 1).sum())
    both_pos = int(((caD == 1) & (cbD == 1)).sum())
    c_pos_g_neg = int(((caD == 1) & (cbD == 0)).sum())   # contradiction
    c_neg_g_pos = int(((caD == 0) & (cbD == 1)).sum())   # contradiction
    agree = int((caD == cbD).sum())
    union_pos = c_pos_D + g_pos_D - both_pos
    # one-sided coverage: positive in one source, not binary-valid in the other
    c_pos_geo_unknown = int(((ca == 1) & ~vb).sum())
    g_pos_cmsa_unknown = int(((cb == 1) & ~va).sum())
    c_pos_total = int((ca == 1).sum())
    g_pos_total = int((cb == 1).sum())
    return {
        "cell_id": cell_id,
        "n_px": n,
        "n_cmsa_valid": int(va.sum()), "n_geo_valid": int(vb.sum()),
        "n_both_valid": n_both,
        "frac_both_valid": n_both / n if n else None,
        "cmsa_pos_px": c_pos_total, "geo_pos_px": g_pos_total,
        "cmsa_pos_km2": c_pos_total * PX_KM2,
        "geo_pos_km2": g_pos_total * PX_KM2,
        "shared_pos_px": both_pos, "shared_pos_km2": both_pos * PX_KM2,
        "cmsa_only_pos_px": c_pos_g_neg,
        "geo_only_pos_px": c_neg_g_pos,
        "contradiction_px": c_pos_g_neg + c_neg_g_pos,
        "contradiction_km2": (c_pos_g_neg + c_neg_g_pos) * PX_KM2,
        "cmsa_pos_share_in_geo_only": c_pos_g_neg / c_pos_D if c_pos_D else None,
        "geo_pos_share_in_cmsa_only": c_neg_g_pos / g_pos_D if g_pos_D else None,
        "pos_jaccard_shared": both_pos / union_pos if union_pos else None,
        "agree_rate_shared": agree / n_both if n_both else None,
        "cmsa_pos_not_geo_valid_px": c_pos_geo_unknown,
        "geo_pos_not_cmsa_valid_px": g_pos_cmsa_unknown,
        "cmsa_pos_px_shared": c_pos_D, "geo_pos_px_shared": g_pos_D,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    queue = B.load_queue()
    units = queue["dev_queue"]
    meta_by_cell = {u["cell_id"]: u for u in units}

    rows, conf = [], defaultdict(int)
    for u in units:
        r = unit_agreement(u["cell_id"])
        r.update({
            "cohort_leg": u["cohort_leg"],
            "province": u["province"],
            "coastal_segment": u["coastal_segment"],
            "queue_cluster_id": u["queue_cluster_id"],
            "n_s2_products_qa": u["sensor_product_counts"].get("sentinel2", 0),
            "cmssm2020_pos_km2_max_dual_window":
                u["label_support_availability"].get(
                    "cmssm2020_positive_km2_max_dual_window"),
        })
        rows.append(r)
        # pooled per-pixel confusion over the shared domain
        ca, va = B.cell_masks_any(u["cell_id"], "CMSA_2020")
        cb, vb = B.cell_masks_any(u["cell_id"], "GEODATA_2020")
        both = va & vb
        for a, b in zip(ca[both].ravel().tolist(), cb[both].ravel().tolist()):
            conf[(int(a), int(b))] += 1

    fieldnames = list(rows[0].keys())
    with open(UNITS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        w.writeheader()
        w.writerows(rows)

    def agg(subset):
        if not subset:
            return None
        tot = lambda k: float(sum(r[k] or 0.0 for r in subset))
        n_share = tot("n_both_valid")
        cpos, gpos, bothpos = tot("cmsa_pos_px_shared"), tot("geo_pos_px_shared"), tot("shared_pos_px")
        union = cpos + gpos - bothpos
        contra = tot("contradiction_px")
        n_both_pos_px = cpos + gpos  # denominator-free shares
        return {
            "n_units": len(subset),
            "cmsa_pos_km2": tot("cmsa_pos_km2"),
            "geo_pos_km2": tot("geo_pos_km2"),
            "shared_pos_km2": tot("shared_pos_km2"),
            "contradiction_km2": tot("contradiction_km2"),
            "cmsa_only_pos_km2": tot("cmsa_only_pos_px") * PX_KM2,
            "geo_only_pos_km2": tot("geo_only_pos_px") * PX_KM2,
            "cmsa_pos_not_geo_valid_km2": tot("cmsa_pos_not_geo_valid_px") * PX_KM2,
            "geo_pos_not_cmsa_valid_km2": tot("geo_pos_not_cmsa_valid_px") * PX_KM2,
            "pooled_pos_jaccard_shared": bothpos / union if union else None,
            "pooled_contradiction_share_of_pos_px":
                contra / n_both_pos_px if n_both_pos_px else None,
            "mean_per_unit_agree_rate_shared": float(np.mean(
                [r["agree_rate_shared"] for r in subset
                 if r["agree_rate_shared"] is not None])),
            "mean_per_unit_pos_jaccard_shared": float(np.mean(
                [r["pos_jaccard_shared"] for r in subset
                 if r["pos_jaccard_shared"] is not None])),
        }

    by_leg, by_seg, by_prov, by_cluster = {}, {}, {}, {}
    for r in rows:
        by_leg.setdefault(r["cohort_leg"], []).append(r)
        by_seg.setdefault(r["coastal_segment"], []).append(r)
        by_prov.setdefault(r["province"], []).append(r)
        by_cluster.setdefault(r["queue_cluster_id"], []).append(r)

    n_both_px = sum(conf.values())
    pos_any = sum(v for (a, b), v in conf.items() if a == 1 or b == 1)
    doc = {
        "stage": "phase5_P5_multisource_source_agreement",
        "generated_utc": utcnow(), "git_sha": git_sha(),
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "document_checksum": B.QUEUE_SHA256,
                               "n_units": len(units)},
            "grid": "shared per-cell 30 m analysis grid (both sources "
                    "reprojected to the SAME grid; pixel-aligned)",
            "pixel_area_km2": PX_KM2,
        },
        "source_metadata": {
            "CMSA_2020": {"kind": "POSITIVE_POLYGONS (vector→30 m raster)",
                          "year": 2020, "resolution_m": 30,
                          "positive_rule": "polygon gridcode==2; gridcode 0 burned UNKNOWN (UNKNOWN_GRIDCODE_ZERO_TODO_VERIFY)",
                          "background_semantics": "finite fraction<=0 → WEAK background (no verified negatives)",
                          "unknown": "notfinite / mixed fraction excluded from binary-valid"},
            "GEODATA_2020": {"kind": "BINARY_RASTER", "year": 2020, "resolution_m": 30,
                             "positive_rule": "raster class 1 (互花米草) = Spartina",
                             "background_semantics": "in-window non-positive = PURE_NEGATIVE (WEAK negative; product documents no verified-negative class)",
                             "unknown": "file nodata 255 + outside data window = UNKNOWN"},
            "shared_analysis_grid_m": 30,
            "note": "same nominal year (2020) and nominal 30 m support; "
                    "differences are observation-process (vector positive-only "
                    "product vs binary raster product), not resolution",
        },
        "pooled_shared_domain_confusion": {
            "cmsa1_geo1": conf[(1, 1)], "cmsa1_geo0": conf[(1, 0)],
            "cmsa0_geo1": conf[(0, 1)], "cmsa0_geo0": conf[(0, 0)],
            "n_px_shared": n_both_px,
        },
        "pooled_shared_domain": {
            "pos_jaccard": conf[(1, 1)] / max(1, conf[(1, 1)] + conf[(1, 0)] + conf[(0, 1)]),
            "contradiction_share_of_pos_px":
                (conf[(1, 0)] + conf[(0, 1)]) / max(1, pos_any),
            "cmsa_pos_precision_vs_geo": conf[(1, 1)] / max(1, conf[(1, 1)] + conf[(1, 0)]),
            "geo_pos_precision_vs_cmsa": conf[(1, 1)] / max(1, conf[(1, 1)] + conf[(0, 1)]),
        },
        "by_cohort_leg": {k: agg(v) for k, v in sorted(by_leg.items())},
        "by_coastal_segment": {k: agg(v) for k, v in sorted(by_seg.items())},
        "by_province": {k: agg(v) for k, v in sorted(by_prov.items())},
        "by_cluster_top12_cmsa_pos": {
            k: agg(v) for k, v in sorted(
                by_cluster.items(),
                key=lambda kv: -sum(r["cmsa_pos_km2"] for r in kv[1]))[:12]},
        "units_csv": str(UNITS_CSV.relative_to(REPO)),
        "n_units_total": len(rows),
        "n_units_zero_cmsa_pos": sum(1 for r in rows if r["cmsa_pos_px"] == 0),
        "n_units_zero_geo_pos": sum(1 for r in rows if r["geo_pos_px"] == 0),
        "n_units_zero_shared_valid": sum(1 for r in rows if r["n_both_valid"] == 0),
    }
    json.dump(doc, open(SUMMARY_JSON, "w"), indent=1)
    print("wrote", UNITS_CSV, f"({len(rows)} units)")
    pooled = doc["pooled_shared_domain"]
    print("pooled shared-domain: pos_jaccard=%.4f contradiction_share_of_pos=%.4f"
          % (pooled["pos_jaccard"], pooled["contradiction_share_of_pos_px"]))
    for k, v in doc["by_cohort_leg"].items():
        print(k, "cmsa_km2=%.2f geo_km2=%.2f shared_km2=%.2f contra_km2=%.2f"
              % (v["cmsa_pos_km2"], v["geo_pos_km2"], v["shared_pos_km2"],
                 v["contradiction_km2"]))


if __name__ == "__main__":
    main()
