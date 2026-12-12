#!/usr/bin/env python3
"""Phase V P5 — figures (300 dpi PNG).

  --stage agreement : source-agreement structure of the 227-unit cohort
                      (per-unit Jaccard by segment, CMSA-vs-GEODATA positive
                      support scatter, contradiction shares)
  --stage arms      : arm comparison bars with seed points + seed spread
                      (requires A3/A4 metrics; A1/A2 from B-scaling reuse)

Outputs under benchmarks/spartinashift/v1_benchmark/phase2/MULTISOURCE_LABEL_FIGURES/.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

EXP = REPO / "work/experiments_phase3/p5_multisource"
FIG = REPO / "benchmarks/spartinashift/v1_benchmark/phase2/MULTISOURCE_LABEL_FIGURES"
FIG.mkdir(parents=True, exist_ok=True)

C_SEG = {"BOHAI_YELLOW_SEA": "#7fb3d5", "YELLOW_SEA": "#2e86c1",
         "EAST_CHINA_SEA": "#117a65", "SOUTH_CHINA_SEA": "#b03a2e"}


def fig_agreement() -> Path:
    rows = list(csv.DictReader(open(EXP / "SOURCE_AGREEMENT_UNITS.csv")))
    seg_of = {r["cell_id"]: r["coastal_segment"] for r in rows}
    by_seg = defaultdict(list)
    for r in rows:
        by_seg[r["coastal_segment"]].append(r)
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
    ax = axes[0]
    segs = sorted(by_seg)
    data = [[float(r["pos_jaccard_shared"]) for r in by_seg[s]
             if r["pos_jaccard_shared"]] for s in segs]
    bp = ax.boxplot(data, tick_labels=[s.replace("_", "\n") for s in segs],
                    patch_artist=True, widths=0.55, showfliers=True,
                    flierprops={"markersize": 3, "alpha": 0.5})
    for patch, s in zip(bp["boxes"], segs):
        patch.set_facecolor(C_SEG[s]); patch.set_alpha(0.7)
    ax.set_ylabel("per-unit positive Jaccard\n(CMSA_2020 vs GEODATA_2020, shared valid domain)")
    ax.set_title("(a) Positive agreement by coastal segment")

    ax = axes[1]
    for s in segs:
        xs = [float(r["cmsa_pos_km2"]) + 1e-2 for r in by_seg[s]]
        ys = [float(r["geo_pos_km2"]) + 1e-2 for r in by_seg[s]]
        ax.scatter(xs, ys, s=14, alpha=0.65, color=C_SEG[s], label=s.replace("_", " "))
    lim = [2e-2, 40]
    ax.plot(lim, lim, "k--", lw=0.8, alpha=0.6)
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("CMSA_2020 positive support (km², +0.01)")
    ax.set_ylabel("GEODATA_2020 positive support (km²)")
    ax.legend(fontsize=7, frameon=False)
    ax.set_title("(b) Per-unit positive-support balance")

    ax = axes[2]
    pooled = json.load(open(EXP / "SOURCE_AGREEMENT_SUMMARY.json"))
    segstats = pooled["by_coastal_segment"]
    ys = [segstats[s]["pooled_pos_jaccard_shared"] for s in segs]
    cs = [segstats[s]["pooled_contradiction_share_of_pos_px"] for s in segs]
    x = np.arange(len(segs))
    ax.bar(x - 0.2, ys, 0.4, color="#2e86c1", label="pos Jaccard (pooled)")
    ax.bar(x + 0.2, cs, 0.4, color="#b03a2e", label="contradiction share of pos px")
    ax.set_xticks(x, [s.replace("_", "\n") for s in segs], fontsize=7)
    ax.set_ylim(0, 0.85)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("(c) Pool-level agreement vs contradiction")
    fig.suptitle("SpartinaSet 227-unit dev cohort: CMSA_2020 vs GEODATA_2020 "
                 "label-source agreement (30 m shared grid)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    out = FIG / "FIG_SOURCE_AGREEMENT_227UNITS.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def _arm_metrics():
    arms = {"A1": [], "A2": [], "A3": [], "A4": []}
    for arm, sub in (("A1", "B_unet_k100_clu_s{}_20261207"),
                     ("A2", "B_dualhead_k100_clu_s{}_20261207")):
        for s in (42, 17):
            p = REPO / "work/experiments_phase3/b_scaling_v3" / sub.format(s) / "metrics.json"
            if p.exists():
                m = json.load(open(p))
                arms[arm].append((s, m["holdout"]["thr_frozen"]["pooled"]["iou"],
                                  m["holdout"]["thr_frozen"]["pooled"]["f1"]))
    for arm, sub in (("A3", "MS_A3obshead_k100_s{}_20261208"),
                     ("A4", "MS_A4pwsoft_k100_s{}_20261208")):
        for s in ((42, 17) if arm == "A3" else (42,)):
            p = EXP / sub.format(s) / "metrics.json"
            if p.exists():
                m = json.load(open(p))
                arms[arm].append((s, m["holdout"]["thr_frozen"]["pooled"]["iou"],
                                  m["holdout"]["thr_frozen"]["pooled"]["f1"]))
    return arms


def fig_arms() -> Path:
    arms = _arm_metrics()
    labels = {"A1": "A1\nsingle-source\n(CMSA only)",
              "A2": "A2\ndual-head\n(binary domains)",
              "A3": "A3\nobservation\nheads (new)",
              "A4": "A4\npw-soft\nrecal."}
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    colors = {"A1": "#2e86c1", "A2": "#7fb3d5", "A3": "#117a65", "A4": "#b03a2e"}
    x = np.arange(4)
    for i, arm in enumerate(("A1", "A2", "A3", "A4")):
        rows = arms[arm]
        if not rows:
            continue
        ious = [r[1] for r in rows]
        mean = float(np.mean(ious))
        spread = (max(ious) - min(ious)) / 2 if len(ious) > 1 else 0.0
        ax.bar(i, mean, 0.62, color=colors[arm], alpha=0.75)
        ax.errorbar(i, mean, yerr=[[spread], [spread]], fmt="none",
                    ecolor="k", capsize=4, lw=1)
        for s, iou, _f1 in rows:
            ax.scatter(i, iou, color="k", s=22, zorder=5)
            ax.annotate(f"s{s}", (i, iou), textcoords="offset points",
                        xytext=(10, -3), fontsize=7)
        ax.annotate(f"mean {mean:.3f}", (i, mean),
                    textcoords="offset points", xytext=(0, 6),
                    ha="center", fontsize=8)
    ax.set_xticks(x, [labels[a] for a in ("A1", "A2", "A3", "A4")], fontsize=8)
    ax.set_ylabel("Frozen-holdout pooled IoU @ frozen threshold")
    ax.set_title("P5 arm comparison, k=100 cluster-stratified, seeds 42/17\n"
                 "(bars = seed mean, whiskers = seed spread, dots = seeds)")
    ax.set_ylim(bottom=0)
    fig.tight_layout()
    out = FIG / "FIG_ARM_COMPARISON_HOLDOUT_IOU.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["agreement", "arms"], required=True)
    a = ap.parse_args()
    if a.stage == "agreement":
        print("wrote", fig_agreement())
    else:
        print("wrote", fig_arms())
