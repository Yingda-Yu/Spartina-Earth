#!/usr/bin/env python3
"""Phase V P1: publication figures for the 180-run spatial scaling matrix.

Reads SPATIAL_SCALING_FINAL_RESULTS.csv + SCALING_ANALYSIS_SUMMARY.json + fit CSVs
(written by phase5_p1_scaling_analysis.py) and writes 300-dpi PNG + PDF figures to
SCALING_PUBLICATION_FIGURES/. CPU-only; clean style, no chartjunk.
"""
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

REPO = "/data/yingda/Spartina-Earth"
PHASE2 = f"{REPO}/benchmarks/spartinashift/v1_benchmark/phase2"
FIGDIR = f"{PHASE2}/SCALING_PUBLICATION_FIGURES"
os.makedirs(FIGDIR, exist_ok=True)

MODELS = ["rf", "unet", "segformer", "dualhead"]
LABEL = {"rf": "RF (features)", "unet": "U-Net", "segformer": "SegFormer-B0", "dualhead": "DualHead (S1+S2)"}
KS = [5, 10, 20, 50, 100, 150, 200]
CLR = {"rf": "#0072B2", "unet": "#D55E00", "segformer": "#009E73", "dualhead": "#CC79A7"}

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 10,
    "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 120, "savefig.dpi": 300, "axes.grid": False,
})

res = pd.read_csv(f"{PHASE2}/SPATIAL_SCALING_FINAL_RESULTS.csv")
summary = json.load(open(f"{PHASE2}/SCALING_ANALYSIS_SUMMARY.json"))
curves = pd.read_csv(f"{PHASE2}/SCALING_CURVES_MEAN_STD.csv")
fits = pd.read_csv(f"{PHASE2}/SCALING_LAW_FITS.csv")
clu = res[res["mode"] == "clu"]
selc = res[res["mode"] == "sel"]

def save(fig, name):
    fig.savefig(f"{FIGDIR}/{name}.png", bbox_inches="tight")
    fig.savefig(f"{FIGDIR}/{name}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)

def curve_panel(ax, metric, ylab, title):
    for m in MODELS:
        g = curves[(curves.model == m) & (curves.metric == metric)].set_index("k").loc[KS]
        ax.plot(g.index, g.mean_val, "-o", color=CLR[m], label=LABEL[m], ms=4, lw=1.4)
        ax.fill_between(g.index, g.mean_val - g.std_val, g.mean_val + g.std_val,
                        color=CLR[m], alpha=0.15, lw=0)
    ax.set_xticks(KS)
    ax.set_xlabel("Training cells k (cluster-stratified, 5 seeds)")
    ax.set_ylabel(ylab)
    ax.set_title(title)
    ax.annotate("mean ± s.d., n = 5 seeds per point", xy=(0.02, 0.02), xycoords="axes fraction",
                fontsize=7.5, color="0.35")

# FIG 1: IoU & F1 scaling curves
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6))
curve_panel(axes[0], "iou_thr_frozen", "Holdout pooled IoU", "IoU vs training cells (frozen thr = 0.30)")
curve_panel(axes[1], "f1_thr_frozen", "Holdout pooled F1", "F1 vs training cells (frozen thr = 0.30)")
axes[0].legend(frameon=False, loc="upper left")
save(fig, "FIG01_SCALING_CURVES_IOU_F1")

# FIG 2: IoU vs ecological-site-cluster count (support only at 5/10/20/44)
fig, ax = plt.subplots(figsize=(4.6, 3.6))
nclust = [5, 10, 20, 44]
for m in MODELS:
    g = curves[(curves.model == m) & (curves.metric == "iou_thr_frozen")]
    by_n = {}
    for k, row in g.set_index("k").iterrows():
        n = 5 if k == 5 else 10 if k == 10 else 20 if k == 20 else 44
        by_n.setdefault(n, []).append(row.mean_val)
    # 5/10/20 map 1:1; 44 pools k=50..200 means
    xs = [5, 10, 20, 44]
    ys = [by_n[5][0], by_n[10][0], by_n[20][0], np.mean(by_n[44])]
    ax.plot(xs, ys, "-o", color=CLR[m], label=LABEL[m], ms=4, lw=1.4)
ax.set_xticks(nclust)
ax.set_xlabel("Independent ecological-site clusters in training set")
ax.set_ylabel("Holdout pooled IoU (frozen thr)")
ax.set_title("Performance vs site-cluster count\n(cluster count saturates at 44 for k ≥ 50)")
ax.legend(frameon=False, fontsize=7)
ax.annotate("x-axis support only at 5, 10, 20, 44 clusters;\nthe 44-cluster point pools k = 50–200 (20 runs/model)",
            xy=(0.02, 0.02), xycoords="axes fraction", fontsize=7, color="0.35")
save(fig, "FIG02_CLUSTER_COUNT_CURVES")

# FIG 3: positive-pixel support vs IoU
fig, ax = plt.subplots(figsize=(4.8, 3.6))
for m in MODELS:
    g = clu[clu.model == m]
    ax.scatter(g.positive_support_km2, g.iou_thr_frozen, s=14, alpha=0.6, color=CLR[m], label=LABEL[m], edgecolors="none")
ax.set_xscale("log")
ax.set_xlabel("Positive training support (km², CMSA2020 max-dual-window)")
ax.set_ylabel("Holdout pooled IoU (frozen thr)")
ax.set_title("Performance vs positive-pixel support\n(one point = one run; 35 runs/model)")
ax.legend(frameon=False, fontsize=7)
save(fig, "FIG03_SUPPORT_VS_PERFORMANCE")

# FIG 4: clu vs sel at k = 20 and 100
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.5), sharey=True)
for ax, k in zip(axes, [20, 100]):
    x = np.arange(len(MODELS))
    for i, m in enumerate(MODELS):
        a = clu[(clu.model == m) & (clu.k == k)].set_index("seed")["iou_thr_frozen"]
        b = selc[(selc.model == m) & (selc.k == k)].set_index("seed")["iou_thr_frozen"]
        seeds = sorted(set(a.index) & set(b.index))
        ax.plot([i - 0.18] * len(seeds), a.loc[seeds], "o", color=CLR[m], ms=4, alpha=0.75)
        ax.plot([i + 0.18] * len(seeds), b.loc[seeds], "o", color=CLR[m], ms=4, alpha=0.35, mfc="none")
        for s in seeds:
            ax.plot([i - 0.18, i + 0.18], [a[s], b[s]], color=CLR[m], lw=0.6, alpha=0.4)
        ax.bar(i - 0.18, a.loc[seeds].mean(), width=0.34, color=CLR[m], alpha=0.85)
        ax.bar(i + 0.18, b.loc[seeds].mean(), width=0.34, color=CLR[m], alpha=0.35)
    ax.set_xticks(x)
    ax.set_xticklabels([LABEL[m].split(" ")[0] for m in MODELS])
    ax.set_title(f"k = {k}")
axes[0].set_ylabel("Holdout pooled IoU")
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
axes[1].legend(handles=[Patch(facecolor="0.4", alpha=0.85, label="clu (cluster-stratified, filled)"),
                        Patch(facecolor="0.4", alpha=0.35, label="sel (plain random, open)")],
               frameon=False, fontsize=7, loc="upper right")
fig.suptitle("Geographic diversity control: cluster-stratified vs plain-random unit selection\n"
             "(bars = means; dots = the same 5 seeds; n = 5 pairs per model)", y=1.02, fontsize=9)
save(fig, "FIG04_CLU_VS_SEL")

# FIG 5: seed variance vs k
fig, ax = plt.subplots(figsize=(4.8, 3.6))
sv = pd.read_csv(f"{PHASE2}/SCALING_SEED_STD.csv")
for m in MODELS:
    g = sv[sv.model == m].set_index("k").loc[KS]
    ax.plot(g.index, g.iou_std, "-o", color=CLR[m], label=LABEL[m], ms=4, lw=1.4)
ax.set_xticks(KS)
ax.set_xlabel("Training cells k")
ax.set_ylabel("s.d. of holdout IoU across 5 seeds")
ax.set_title("Seed variance vs data scale (clu mode)")
ax.legend(frameon=False, fontsize=7)
save(fig, "FIG05_SEED_VARIANCE")

# FIG 6: variance decomposition
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.5), sharey=True)
srcs = ["model", "k_training_units", "model_x_k", "residual_seed_within_cell"]
lbls = ["model", "k (units)", "model × k", "seed (residual)"]
for ax, met, ttl in zip(axes, ["iou_thr_frozen", "iou_thr05"],
                        ["IoU frozen thr = 0.30", "IoU thr = 0.50 (sensitivity)"]):
    vd = {r["source"]: r for r in summary["variance_decomposition"][met]}
    vals = [vd[s]["pct_total"] for s in srcs]
    ps = [vd[s].get("p_F") for s in srcs]
    bars = ax.bar(lbls, vals, color=["#4C72B0", "#55A868", "#C44E52", "#8172B2"])
    for b, v, p in zip(bars, vals, ps):
        ptxt = f", p = {p:.3g}" if (p is not None and p == p) else ""
        ax.annotate(f"{v:.1f}%{ptxt}", (b.get_x() + b.get_width() / 2, v), ha="center", va="bottom", fontsize=7)
    ax.set_title(ttl)
    ax.set_ylim(0, 80)
axes[0].set_ylabel("% of total SS (two-way ANOVA, clu grid n = 140)")
save(fig, "FIG06_VARIANCE_DECOMPOSITION")

# FIG 7: scaling-law fits (1-IoU vs k) with uncertainty band from param covariance
def f_power(x, a, b, c): return a + b * np.power(np.asarray(x, float), -c)
def f_log(x, a, b): return a + b * np.log(np.asarray(x, float))
def f_sat(x, a, b, c): return a - b * np.exp(-c * np.asarray(x, float))
FITFN = {"power": f_power, "log": f_log, "sat": f_sat}

fig, axes = plt.subplots(2, 2, figsize=(9.2, 7.0), sharex=True, sharey=True)
xs_grid = np.linspace(5, 200, 300)
for ax, m in zip(axes.ravel(), MODELS):
    sub = fits[fits.model == m]
    nul = sub[sub.fit.str.startswith("null")].aic.iloc[0]
    cand = sub[(~sub.fit.str.startswith("null")) & sub.converged].copy()
    # identifiability: every parameter must have finite relative SE < 1.0
    def rel_se_ok(row):
        se = json.loads(row.param_se.replace("'", '"'))
        pr = json.loads(row.params.replace("'", '"'))
        return all(np.isfinite(se[p]) and abs(pr[p]) > 0 and se[p] / abs(pr[p]) < 1.0 for p in pr)
    cand["identifiable"] = cand.apply(rel_se_ok, axis=1)
    idf = cand[cand.identifiable]
    if len(idf):
        best_row = idf.loc[idf.aic.idxmin()]
        degenerate = False
    else:
        best_row = cand.loc[cand.aic.idxmin()]
        degenerate = True
    name = best_row.fit
    key = "power" if "power" in name else ("log" if "logarithmic" in name else "sat")
    params = json.loads(best_row.params.replace("'", '"'))
    se = json.loads(best_row.param_se.replace("'", '"'))
    order = list(params.keys())
    popt = [params[p] for p in order]
    cov = np.diag([se[p] ** 2 for p in order])
    # parametric MC band, draws filtered to a sane numeric range
    draws = np.random.default_rng(20261208).multivariate_normal(popt, cov, size=4000)
    ys = np.vstack([FITFN[key](xs_grid, *d[:len(popt)]) for d in draws])
    ys = ys[np.all(np.isfinite(ys), axis=1)]
    ys = ys[np.all((ys > -0.5) & (ys < 1.5), axis=1)]
    lo, hi = np.percentile(ys, [2.5, 97.5], axis=0)
    # data
    g = clu[clu.model == m]
    ax.scatter(g.k + np.random.default_rng(1).normal(0, 1.2, len(g)), 1 - g.iou_thr_frozen,
               s=10, color=CLR[m], alpha=0.45, edgecolors="none", label="runs (1−IoU)")
    gm = g.groupby("k")["iou_thr_frozen"].mean()
    ax.plot(gm.index, 1 - gm.values, "-o", color="k", ms=4, lw=1.2, label="seed mean")
    ax.plot(xs_grid, FITFN[key](xs_grid, *popt), color=CLR[m], lw=1.6, label="fit")
    ax.fill_between(xs_grid, lo, hi, color=CLR[m], alpha=0.18, lw=0, label="fit 95% band")
    dAIC = float(best_row.aic - nul)
    r2 = float(best_row.r2)
    tag = " (DEGENERATE — params not identifiable)" if degenerate else ""
    ax.set_title(f"{LABEL[m]} — {name.split(' y=')[0]}{tag}\nR² = {r2:.2f}, ΔAIC vs null = {dAIC:+.1f}", fontsize=8)
    ax.set_ylim(0.85, 1.02)
    ax.legend(frameon=False, fontsize=6.5, loc="lower right")
for ax in axes[1, :]:
    ax.set_xlabel("Training cells k")
for ax in axes[:, 0]:
    ax.set_ylabel("Error  1 − IoU (frozen thr)")
fig.suptitle("Scaling-law fits per model (clu mode, 35 runs per panel; n = 7 k values, 5 seeds each)\n"
             "Shown: best-AIC fit with identifiable parameters (log form). Power-law and saturating fits are\n"
             "non-identifiable on this grid (parameter SE ≥ estimate; see SCALING_LAW_FITS.csv). Cluster count\n"
             "co-varies with k below k = 50 — no scaling law is supported.", y=1.00, fontsize=8.5)
save(fig, "FIG07_SCALING_LAW_FITS")

print("All figures written to", FIGDIR)
