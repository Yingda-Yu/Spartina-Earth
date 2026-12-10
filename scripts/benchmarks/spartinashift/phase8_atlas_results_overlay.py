#!/usr/bin/env python3
"""Atlas VIII accepted-results overlay (CPU, no inference).

Produces a publication-quality multi-panel figure summarizing ACCEPTED
Phase VIII scientific results for the Atlas/dashboard: geographic transfer
by LOPO region, architecture-pair transfer, and the modality/native
contrasts.  These are performance/uncertainty graphics, NOT species maps and
NOT predicted area.  Also appends panel-index rows (idempotently) and a short
report appendix markdown fragment.
"""

from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
OUTDIR = P2 / "atlas_phase_viii"
GEO_CSV = P2 / "V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv"
OUT_PNG = OUTDIR / "ATLAS_VIII_ACCEPTED_RESULTS_OVERLAY.png"
OUT_MD = P2 / "ATLAS_VIII_RESULTS_OVERLAY_APPENDIX.md"

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10,
                     "figure.dpi": 150, "savefig.dpi": 200})


def read_rows(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def main():
    rows = [r for r in read_rows(GEO_CSV)
            if r["status"] == "OK" and r["transfer_iou_frozen"]]
    lopo = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["fold_kind"] != "LOPO":
            continue
        prov = r["fold_group"].replace("LOPO-", "")
        lopo[prov][r["arm"]].append(float(r["transfer_iou_frozen"]))
    provs = sorted(lopo, key=lambda p: -statistics.mean(lopo[p].get("V7B", [0])))

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.4))
    fig.suptitle("Spartina Atlas VIII — accepted Phase VIII result overlays\n"
                 "Agreement with SILVER reference labels, NOT verified species accuracy; "
                 "no consumed-cohort reuse", fontsize=11)

    # ---- A: LOPO per-province B vs E -------------------------------------
    ax = axes[0, 0]
    x = np.arange(len(provs)); w = 0.38
    bm = [statistics.mean(lopo[p].get("V7B", [np.nan])) for p in provs]
    em = [statistics.mean(lopo[p].get("V7E", [np.nan])) for p in provs]
    ax.bar(x - w/2, bm, w, label="V7-B (C5/6ch/A4)", color="#1f6f8b")
    ax.bar(x + w/2, em, w, label="V7-E (U-Net/6ch/A4)", color="#b8b8b8")
    ax.set_xticks(x); ax.set_xticklabels(provs, rotation=40, ha="right")
    ax.set_ylabel("LOPO transfer IoU (frozen thr)")
    ax.set_title("A. Leave-one-province-out: large geography effect")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(bm + em) * 1.18)
    for i, v in enumerate(bm):
        if np.isfinite(v):
            ax.text(i - w/2, v + 0.004, f"{v:.2f}", ha="center", fontsize=6.5)

    # ---- B: fold-kind paired means --------------------------------------
    ax = axes[0, 1]
    kinds = ["LOPO", "LOEO", "N2S", "S2N"]
    kb = defaultdict(list); ke = defaultdict(list)
    for r in rows:
        if r["fold_kind"] not in kinds:
            continue
        v = float(r["transfer_iou_frozen"])
        (kb if r["arm"] == "V7B" else ke)[r["fold_kind"]].append(v)
    xx = np.arange(len(kinds))
    ax.bar(xx - w/2, [statistics.mean(kb[k]) for k in kinds], w,
           color="#1f6f8b", label="V7-B")
    ax.bar(xx + w/2, [statistics.mean(ke[k]) for k in kinds], w,
           color="#b8b8b8", label="U-Net")
    ax.set_xticks(xx); ax.set_xticklabels(kinds)
    ax.set_ylabel("mean transfer IoU")
    ax.set_title("B. Regional folds: inconsistent direction (S2N reverses)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)

    # ---- C: modality dependency -----------------------------------------
    ax = axes[1, 0]
    labels = ["V7-B\nSAR available", "V7-B\nSAR zeroed", "V7-A\noptical only"]
    vals = [0.1830, 0.0017, 0.0488]
    colors = ["#1f6f8b", "#b23a48", "#d9a441"]
    bars = ax.bar(labels, vals, color=colors, width=0.58)
    ax.set_ylabel("exploratory holdout IoU")
    ax.set_title("C. Missing SAR is a hard dependency of current V7-B")
    ax.spines[["top", "right"]].set_visible(False)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width()/2, v + 0.005, f"{v:.4f}",
                ha="center", fontsize=8)
    ax.set_ylim(0, 0.22)

    # ---- D: native-resolution contrasts ---------------------------------
    ax = axes[1, 1]
    contrasts = ["R3−V7A\nnative optical\nvs 30 m optical",
                 "R4−V7B\nnative fusion\nvs 30 m fusion",
                 "R3−V7A\n<0.1 ha recall"]
    deltas = [0.0357, -0.0784, 0.0031]
    pvals = ["5/5, p=0.0625", "0/5, p=0.0625", "sign-mixed, p=1.0"]
    colors = ["#2a9d8f" if v > 0 else "#b23a48" for v in deltas]
    bars = ax.bar(contrasts, deltas, color=colors, width=0.55)
    ax.axhline(0, color="#333", lw=0.8)
    ax.set_ylabel("paired mean Δ (30 m-comparable)")
    ax.set_title("D. Native resolution: optical gain, fusion loss, patch null")
    ax.spines[["top", "right"]].set_visible(False)
    for b, v, p in zip(bars, deltas, pvals):
        ax.text(b.get_x() + b.get_width()/2,
                v + (0.006 if v >= 0 else -0.012), p,
                ha="center", fontsize=7.5,
                va="bottom" if v >= 0 else "top")
    ax.set_ylim(-0.11, 0.075)

    fig.text(0.01, 0.005,
             "Sources: V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv (93/93); "
             "V7_TEMPORAL_AND_MISSING_MODALITY_REPORT.md; "
             "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md. "
             "Exploratory/dev SILVER-label evaluation; n=2 seeds/fold geo, "
             "n=5 native. Not independent species accuracy (GOLD=0).",
             fontsize=6.5, color="#444")
    fig.tight_layout(rect=(0, 0.025, 1, 0.94))
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, bbox_inches="tight")
    plt.close(fig)

    # idempotent panel-index append
    idx = OUTDIR / "ATLAS_PANEL_INDEX.csv"
    if idx.exists():
        with open(idx, newline="") as fh:
            existing = list(csv.DictReader(fh))
        fields = list(existing[0].keys()) if existing else [
            "region", "file", "layers_included", "obs_dates",
            "uncertainty_source", "confidence_qualification"]
        if not any("ACCEPTED_RESULTS_OVERLAY" in (r.get("file") or "")
                   for r in existing):
            row = {k: "" for k in fields}
            row.update({
                "region": "China coast — LOPO summary (NON-MAP AUDIT GRAPHIC)",
                "file": OUT_PNG.name,
                "layers_included": "scientific result overlays only: LOPO/LOEO/"
                                   "N2S/S2N transfer, missing-SAR dependency, "
                                   "native-resolution contrasts; NO species/"
                                   "area/prediction map layer",
                "obs_dates": "2020 reference labels; Phase VIII dev folds",
                "uncertainty_source": "per-fold seed means; n=2 seeds/fold "
                                      "geo, n=5 native; see source reports",
                "confidence_qualification": "SILVER-reference agreement on "
                    "exploratory/dev holdouts; NOT confirmed species accuracy; "
                    "GOLD=0; consumed confirmation cohort not reused"})
            with open(idx, "a", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=fields)
                w.writerow(row)

    OUT_MD.write_text(
        "## 8. Accepted-results overlay (final consolidation)\n\n"
        f"![Phase VIII accepted results overlay](atlas_phase_viii/{OUT_PNG.name})\n\n"
        "This non-map panel is an Atlas audit graphic, not a species-distribution "
        "layer. It summarises: (A) LOPO transfer IoU by province for V7-B vs "
        "U-Net; (B) fold-kind means incl. the S2N reversal; (C) the missing-SAR "
        "dependency; (D) native optical/fusion and smallest-patch contrasts. "
        "All values are development/exploratory agreement with SILVER reference "
        "labels; GOLD=0, no verified species-area claim. Sources and exact "
        "limitations: PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md §§4–7 and the "
        "per-workstream reports.\n")
    print("wrote", OUT_PNG, OUT_MD)


if __name__ == "__main__":
    main()
