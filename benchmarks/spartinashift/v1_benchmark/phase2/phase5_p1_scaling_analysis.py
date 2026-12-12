#!/usr/bin/env python3
"""Phase V P1: full scientific analysis of the 180-run spatial scaling matrix.

Inputs (all real, no retraining):
  - benchmarks/spartinashift/v1_benchmark/phase2/PHASE5_B_SCALING_RESULTS.csv
  - work/experiments_phase3/b_scaling_v3/<RUN_ID>/{config.json, metrics.json, predictions/, train.log}
  - work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json
  - work/experiments_phase3/b_scaling_v3/eval_items_frozen_v1.json

Outputs (this script): derived results CSV + statistics tables + analysis summary JSON.
Figures and the report are produced by phase5_p1_figures_report.py / hand-written MD
using the summary JSON, so every number in the report is traceable to data.

CPU-only analysis: torch is never imported here.
"""
import os
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
import csv
import json
import glob
import math
import collections
import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.optimize import curve_fit

REPO = "/data/yingda/Spartina-Earth"
PHASE2 = f"{REPO}/benchmarks/spartinashift/v1_benchmark/phase2"
RUNS = f"{REPO}/work/experiments_phase3/b_scaling_v3"
CSV_IN = f"{PHASE2}/PHASE5_B_SCALING_RESULTS.csv"
QUEUE_JSON = f"{REPO}/work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
EVAL_JSON = f"{RUNS}/eval_items_frozen_v1.json"

MODELS = ["rf", "unet", "segformer", "dualhead"]
KS = [5, 10, 20, 50, 100, 150, 200]
SEEDS = [42, 17, 2026, 7, 123]

rng = np.random.default_rng(20261208)

# ---------------------------------------------------------------- load inputs
df = pd.read_csv(CSV_IN)
queue = json.load(open(QUEUE_JSON))
qunits = {u["cell_id"]: u for u in queue["dev_queue"]}
evalf = json.load(open(EVAL_JSON))
region_of_cell = {}
for it in evalf["holdout_items"]:
    region_of_cell[it["cell_id"]] = it["region"]
assert len(region_of_cell) == 16, len(region_of_cell)

# ---------------------------------------------------------------- per-run enrichment
records = []
verification = {
    "n_csv_rows": len(df),
    "config_present": 0, "metrics_present": 0, "train_log_present": 0,
    "ckpt_present": 0, "predictions_dir_present": 0, "n_prediction_files": 0,
    "seed_mismatch": [], "queue_sha_ok": 0, "freeze_sha_ok": 0,
    "dataset_checksum_ok": 0, "missing_train_log": [],
    "units_match_k": 0, "units_mismatch": [],
    "status_not_OK": [],
}
QS_PREFIX = "e6e336f6"   # TRAINING_QUEUE_V3.json sha256 prefix
FZ_PREFIX = "0a064242"   # holdout freeze sha256 prefix

for _, row in df.iterrows():
    rid = row["run_id"]
    rdir = os.path.join(RUNS, rid)
    cfg_p = os.path.join(rdir, "config.json")
    met_p = os.path.join(rdir, "metrics.json")
    log_p = os.path.join(rdir, "train.log")
    ckpt_p = os.path.join(rdir, "ckpt.pt")
    pred_d = os.path.join(rdir, "predictions")

    rec = dict(run_id=rid, model=row["model"], k=int(row["k"]), mode=row["mode"],
               seed=int(row["seed"]), status=row["status"],
               n_units_csv=int(row["n_units"]), n_train_items=int(row["n_train_items"]),
               val_iou_csv=row["val_iou"], thr_frozen_csv=row["thr_frozen"],
               freeze_sha256=row["freeze_sha256"], dataset_checksum=row["dataset_checksum"],
               wall_sec_csv=row["wall_sec"], git_sha=row["git_sha"],
               has_config=os.path.exists(cfg_p), has_metrics=os.path.exists(met_p),
               has_train_log=os.path.exists(log_p), has_ckpt=os.path.exists(ckpt_p),
               has_predictions=os.path.isdir(pred_d),
               n_prediction_files=len(glob.glob(os.path.join(pred_d, "*"))) if os.path.isdir(pred_d) else 0)

    verification["config_present"] += int(rec["has_config"])
    verification["metrics_present"] += int(rec["has_metrics"])
    verification["train_log_present"] += int(rec["has_train_log"])
    verification["ckpt_present"] += int(rec["has_ckpt"])
    verification["predictions_dir_present"] += int(rec["has_predictions"])
    verification["n_prediction_files"] += rec["n_prediction_files"]
    if not rec["has_train_log"]:
        verification["missing_train_log"].append(rid)
    if rec["status"] != "OK":
        verification["status_not_OK"].append(rid)

    cfg = json.load(open(cfg_p)) if rec["has_config"] else {}
    met = json.load(open(met_p)) if rec["has_metrics"] else {}

    # config-derived
    sel = cfg.get("selection", {})
    units = sel.get("units", [])
    rec["n_clusters"] = sel.get("n_clusters_touched")
    rec["n_units_config"] = len(units)
    rec["positive_support_km2"] = sum(u.get("cmssm2020_positive_km2_max_dual_window", 0.0) or 0.0
                                      for u in units)
    rec["n_provinces_touched"] = len({u.get("province") for u in units})
    rec["coastal_segments_touched"] = ";".join(sorted({u.get("coastal_segment") or "" for u in units} - {""}))
    rec["train_cell_ids"] = ";".join(u.get("cell_id", "") for u in units)
    rec["queue_cluster_ids"] = ";".join(u.get("queue_cluster_id", "") for u in units)
    tq = cfg.get("inputs", {}).get("training_queue", {})
    hfz = cfg.get("inputs", {}).get("holdout_freeze", {})
    rec["queue_sha256"] = tq.get("sha256", "")
    rec["holdout_freeze_sha256"] = hfz.get("sha256", "")
    rec["queue_sha_ok"] = str(rec["queue_sha256"]).startswith(QS_PREFIX)
    rec["freeze_sha_ok"] = str(rec["holdout_freeze_sha256"]).startswith(FZ_PREFIX)
    verification["queue_sha_ok"] += int(rec["queue_sha_ok"])
    verification["freeze_sha_ok"] += int(rec["freeze_sha_ok"])
    if rec["n_units_config"] == rec["k"]:
        verification["units_match_k"] += 1
    else:
        verification["units_mismatch"].append(rid)
    if int(cfg.get("seed", -1)) != int(row["seed"]):
        verification["seed_mismatch"].append(rid)
    if str(rec["dataset_checksum"]) == str(met.get("dataset_checksum", ""))[:16]:
        verification["dataset_checksum_ok"] += 1

    # metrics-derived (frozen threshold 0.3 + thr05)
    h = met.get("holdout", {})
    tf = h.get("thr_frozen", {}).get("pooled", {})
    t5 = h.get("thr05", {}).get("pooled", {})
    rec["thr_frozen_value"] = h.get("thr_frozen", {}).get("threshold")
    rec["iou_thr_frozen"] = tf.get("iou")
    rec["f1_thr_frozen"] = tf.get("f1")
    rec["precision_thr_frozen"] = tf.get("precision")
    rec["recall_thr_frozen"] = tf.get("recall")
    rec["mean_per_cell_iou_thr_frozen"] = tf.get("mean_per_cell_iou")
    rec["tp_thr_frozen"] = tf.get("tp")
    rec["fp_thr_frozen"] = tf.get("fp")
    rec["fn_thr_frozen"] = tf.get("fn")
    rec["iou_thr05"] = t5.get("iou")
    rec["f1_thr05"] = t5.get("f1")
    rec["mean_per_cell_iou_thr05"] = t5.get("mean_per_cell_iou")
    rec["n_train_pixels"] = met.get("n_train_pixels")
    rec["n_train_pos_px"] = met.get("n_train_pos_px")
    rec["n_params"] = met.get("n_params")
    rec["device"] = met.get("device")
    rec["wall_sec_metrics"] = met.get("wall_sec")
    rec["epochs_run"] = met.get("epochs_run")
    rec["model_impl"] = met.get("model_impl", "")

    # per-product entries -> per-cell and per-region aggregation (tp/fp/fn sums)
    per_cell = h.get("per_cell", [])
    agg_cell = collections.defaultdict(lambda: dict(tp=0, fp=0, fn=0, n_prod=0))
    for pc in per_cell:
        c = agg_cell[pc["cell_id"]]
        c["tp"] += pc.get("tp", 0); c["fp"] += pc.get("fp", 0); c["fn"] += pc.get("fn", 0)
        c["n_prod"] += 1
    rec["n_per_cell_entries"] = len(per_cell)
    rec["per_cell_regions"] = ";".join(
        f"{cid}:{region_of_cell.get(cid, '?')}" for cid in sorted(agg_cell))
    # region-level pooled IoU from summed tp/fp/fn
    region_tpfp = collections.defaultdict(lambda: dict(tp=0, fp=0, fn=0))
    for cid, c in agg_cell.items():
        r = region_of_cell.get(cid)
        if r is None:
            continue
        region_tpfp[r]["tp"] += c["tp"]; region_tpfp[r]["fp"] += c["fp"]; region_tpfp[r]["fn"] += c["fn"]
    for r in ["South_China_Sea", "East_China_Sea", "Yellow_Sea", "Jiangsu", "Bohai_Sea", "Zhejiang"]:
        d = region_tpfp.get(r, dict(tp=0, fp=0, fn=0))
        denom = d["tp"] + d["fp"] + d["fn"]
        rec[f"iou_{r}"] = (d["tp"] / denom) if denom else np.nan
    # cell-level IoU list for cluster bootstrap (16 cells)
    rec["_cell_tpfp"] = {cid: dict(agg_cell[cid]) for cid in sorted(agg_cell)}
    records.append(rec)

runs = pd.DataFrame([{k: v for k, v in r.items() if k != "_cell_tpfp"} for r in records])
cell_tpfp = {r["run_id"]: r["_cell_tpfp"] for r in records}

# ---------------------------------------------------------------- write main CSV
out_cols = ["run_id", "model", "k", "mode", "seed", "status", "n_units_config",
            "n_clusters", "positive_support_km2", "n_provinces_touched",
            "coastal_segments_touched", "n_train_items", "n_train_pixels", "n_train_pos_px",
            "iou_thr_frozen", "f1_thr_frozen", "precision_thr_frozen", "recall_thr_frozen",
            "mean_per_cell_iou_thr_frozen", "thr_frozen_value",
            "iou_thr05", "f1_thr05", "mean_per_cell_iou_thr05",
            "n_per_cell_entries", "n_params", "epochs_run", "wall_sec_metrics", "device",
            "queue_sha_ok", "freeze_sha_ok", "freeze_sha256", "dataset_checksum",
            "git_sha", "has_train_log", "has_ckpt", "n_prediction_files", "model_impl",
            "train_cell_ids"]
main = runs[out_cols].copy()
for c in ["wall_sec_metrics"]:
    main[c] = main[c].astype(float)
main.to_csv(f"{PHASE2}/SPATIAL_SCALING_FINAL_RESULTS.csv", index=False, float_format="%.8g")

summary = {"verification": verification, "n_runs": len(runs)}

# ================================================================ P1.1 curves
clu = runs[runs["mode"] == "clu"].copy()
selc = runs[runs["mode"] == "sel"].copy()

def curve_table(frame, metric):
    rows = []
    for m in MODELS:
        for k in KS:
            g = frame[(frame["model"] == m) & (frame["k"] == k)][metric].dropna().values
            if len(g) == 0:
                continue
            rows.append(dict(model=m, k=k, metric=metric, n=len(g),
                             mean_val=float(np.mean(g)), std_val=float(np.std(g, ddof=1)) if len(g) > 1 else 0.0,
                             sem=float(np.std(g, ddof=1) / np.sqrt(len(g))) if len(g) > 1 else 0.0,
                             min_val=float(np.min(g)), max_val=float(np.max(g))))
    return pd.DataFrame(rows)

curves = pd.concat([curve_table(clu, "iou_thr_frozen"), curve_table(clu, "f1_thr_frozen"),
                    curve_table(clu, "precision_thr_frozen"), curve_table(clu, "recall_thr_frozen"),
                    curve_table(clu, "iou_thr05"), curve_table(clu, "f1_thr05")])
curves.to_csv(f"{PHASE2}/SCALING_CURVES_MEAN_STD.csv", index=False, float_format="%.6g")
summary["curves"] = {m: {str(k): {
    "iou_mean": float(curves[(curves.model == m) & (curves.k == k) & (curves.metric == 'iou_thr_frozen')].mean_val.iloc[0]),
    "iou_std": float(curves[(curves.model == m) & (curves.k == k) & (curves.metric == 'iou_thr_frozen')]["std_val"].iloc[0]),
    "f1_mean": float(curves[(curves.model == m) & (curves.k == k) & (curves.metric == 'f1_thr_frozen')].mean_val.iloc[0]),
    "f1_std": float(curves[(curves.model == m) & (curves.k == k) & (curves.metric == 'f1_thr_frozen')]["std_val"].iloc[0]),
} for k in KS} for m in MODELS}

# PR-AUC availability check
prauc_keys = set()
for m in MODELS:
    met = json.load(open(os.path.join(RUNS, runs[runs.model == m].run_id.iloc[0], "metrics.json")))
    def walk(d, p=""):
        if isinstance(d, dict):
            for k, v in d.items(): walk(v, p + k + ".")
        else:
            if "auc" in p.lower() or "ap" == p.strip(".").lower():
                prauc_keys.add(p.strip("."))
    walk(met)
summary["pr_auc_fields_found"] = sorted(prauc_keys)

# cluster-count view (clu mode)
clcount = clu.groupby(["model", "n_clusters"])["iou_thr_frozen"].agg(["mean", "std", "count"]).reset_index()
clcount.to_csv(f"{PHASE2}/SCALING_VS_CLUSTER_COUNT.csv", index=False, float_format="%.6g")
summary["cluster_count_view"] = clcount.to_dict("records")

# positive-support view: Spearman corr of support vs IoU per model (clu, n=35)
support_corr = {}
for m in MODELS:
    g = clu[clu.model == m]
    rho, p = st.spearmanr(g["positive_support_km2"], g["iou_thr_frozen"])
    support_corr[m] = dict(spearman_rho=float(rho), p=float(p),
                           support_min=float(g.positive_support_km2.min()),
                           support_max=float(g.positive_support_km2.max()))
summary["support_view"] = support_corr

# clu vs sel at k=20 / k=100 (paired over seeds)
clu_vs_sel = {}
for k in [20, 100]:
    for m in MODELS:
        a = clu[(clu.model == m) & (clu.k == k)].set_index("seed")["iou_thr_frozen"]
        b = selc[(selc.model == m) & (selc.k == k)].set_index("seed")["iou_thr_frozen"]
        common = sorted(set(a.index) & set(b.index))
        d = a.loc[common].values - b.loc[common].values
        try:
            wp = st.wilcoxon(a.loc[common].values, b.loc[common].values, mode="exact").pvalue
        except Exception:
            wp = float("nan")
        tt = st.ttest_rel(a.loc[common].values, b.loc[common].values)
        clu_vs_sel[f"{m}_k{k}"] = dict(
            n=len(common), seeds=common,
            clu_mean=float(a.loc[common].mean()), sel_mean=float(b.loc[common].mean()),
            diff_mean=float(d.mean()),
            diff_per_seed={str(s): float(v) for s, v in zip(common, d)},
            dz=float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else float("nan"),
            t_p=float(tt.pvalue), wilcoxon_exact_p=float(wp))
summary["clu_vs_sel"] = clu_vs_sel

# seed variance vs k
seedvar = clu.groupby(["model", "k"])["iou_thr_frozen"].std(ddof=1).reset_index(name="iou_std")
seedvar.to_csv(f"{PHASE2}/SCALING_SEED_STD.csv", index=False, float_format="%.6g")
summary["seed_std"] = {m: {str(k): float(seedvar[(seedvar.model == m) & (seedvar.k == k)].iou_std.iloc[0]) for k in KS} for m in MODELS}
# Spearman(std vs k) per model
summary["seed_std_trend"] = {}
for m in MODELS:
    g = seedvar[seedvar.model == m]
    rho, p = st.spearmanr(g["k"], g["iou_std"])
    summary["seed_std_trend"][m] = dict(rho=float(rho), p=float(p))

# regional consistency (region-level pooled IoU, mean over seeds)
regcols = ["iou_South_China_Sea", "iou_East_China_Sea", "iou_Yellow_Sea", "iou_Jiangsu", "iou_Bohai_Sea", "iou_Zhejiang"]
regrows = []
for m in MODELS:
    for k in KS:
        g = clu[(clu.model == m) & (clu.k == k)]
        for rc in regcols:
            v = g[rc].dropna().values
            if len(v) == 0:
                continue
            regrows.append(dict(model=m, k=k, region=rc.replace("iou_", ""), n=len(v),
                                mean=float(np.mean(v)), std=float(np.std(v, ddof=1)) if len(v) > 1 else 0.0))
reg = pd.DataFrame(regrows)
reg.to_csv(f"{PHASE2}/SCALING_REGIONAL_IOU.csv", index=False, float_format="%.6g")
# region spread per model at k=200 and pooled over k
summary["regional"] = {}
for m in MODELS:
    per_region = {rc.replace("iou_", ""): float(reg[(reg.model == m) & (reg.k == 200) & (reg.region == rc.replace("iou_", ''))]["mean"].iloc[0]) for rc in regcols}
    vals = [v for v in per_region.values() if not math.isnan(v)]
    summary["regional"][m] = dict(k200_mean_by_region=per_region,
                                  spread_max_minus_min=float(max(vals) - min(vals)))

# ================================================================ P1.2 statistics
# --- paired model comparisons at same k (paired over 5 shared seeds)
pair_rows = []
for k in KS:
    for thr, ioucol, f1col in [("thr_frozen", "iou_thr_frozen", "f1_thr_frozen"),
                               ("thr05", "iou_thr05", "f1_thr05")]:
        tab = {}
        for m in MODELS:
            g = clu[(clu.model == m) & (clu.k == k)].set_index("seed")
            tab[m] = g[ioucol]
        for i in range(len(MODELS)):
            for j in range(i + 1, len(MODELS)):
                a, b = MODELS[i], MODELS[j]
                xa = tab[a].loc[SEEDS]; yb = tab[b].loc[SEEDS]
                ok = xa.notna() & yb.notna()
                seeds_used = [int(s) for s in SEEDS if ok[s]]
                x = xa[ok].values; y = yb[ok].values
                d = x - y
                sd = d.std(ddof=1)
                dz = d.mean() / sd if sd > 0 else float("nan")
                tt = st.ttest_rel(x, y)
                ci_lo = d.mean() - st.t.ppf(0.975, len(d) - 1) * sd / math.sqrt(len(d))
                ci_hi = d.mean() + st.t.ppf(0.975, len(d) - 1) * sd / math.sqrt(len(d))
                try:
                    wp = st.wilcoxon(x, y, mode="exact").pvalue
                except Exception:
                    wp = float("nan")
                pair_rows.append(dict(k=k, threshold=thr, metric="iou", model_a=a, model_b=b,
                                      n_seeds_used=len(seeds_used),
                                      mean_a=float(x.mean()), mean_b=float(y.mean()),
                                      diff_mean=float(d.mean()), dz=float(dz),
                                      t_p=float(tt.pvalue), wilcoxon_exact_p=float(wp),
                                      ci95_lo=float(ci_lo), ci95_hi=float(ci_hi),
                                      per_seed_diff=";".join(f"{s}:{v:.5f}" for s, v in zip(seeds_used, d))))
        # F1 headline for same pair set
        tabf = {m: clu[(clu.model == m) & (clu.k == k)].set_index("seed")[f1col] for m in MODELS}
        for i in range(len(MODELS)):
            for j in range(i + 1, len(MODELS)):
                a, b = MODELS[i], MODELS[j]
                xa = tabf[a].loc[SEEDS]; yb = tabf[b].loc[SEEDS]
                ok = xa.notna() & yb.notna()
                seeds_used = [int(s) for s in SEEDS if ok[s]]
                x = xa[ok].values; y = yb[ok].values
                d = x - y
                sd = d.std(ddof=1)
                tt = st.ttest_rel(x, y)
                try:
                    wp = st.wilcoxon(x, y, mode="exact").pvalue
                except Exception:
                    wp = float("nan")
                pair_rows.append(dict(k=k, threshold=thr, metric="f1", model_a=a, model_b=b,
                                      n_seeds_used=len(seeds_used),
                                      mean_a=float(x.mean()), mean_b=float(y.mean()),
                                      diff_mean=float(d.mean()), dz=float(d.mean() / sd) if sd > 0 else float("nan"),
                                      t_p=float(tt.pvalue), wilcoxon_exact_p=float(wp),
                                      ci95_lo=float("nan"), ci95_hi=float("nan"),
                                      per_seed_diff=";".join(f"{s}:{v:.5f}" for s, v in zip(seeds_used, d))))
pairs = pd.DataFrame(pair_rows)
pairs.to_csv(f"{PHASE2}/SCALING_PAIRED_MODEL_COMPARISONS.csv", index=False, float_format="%.6g")

# Holm correction across the 42 IoU thr_frozen tests (fixed famiy = all k, pairs)
# Holm step-down correction across the 42 IoU thr_frozen tests (family = all k, pairs)
def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * p[idx])
        prev = max(prev, val)
        adj[idx] = prev
    return adj
fam = pairs[(pairs.metric == "iou") & (pairs.threshold == "thr_frozen")].copy()
fam["p_holm"] = holm(fam["t_p"].values)
pairs = pairs.merge(fam[["k", "model_a", "model_b", "p_holm"]].rename(columns={"p_holm": "p_holm_iou_thr_frozen"}),
                    on=["k", "model_a", "model_b"], how="left")
pairs.to_csv(f"{PHASE2}/SCALING_PAIRED_MODEL_COMPARISONS.csv", index=False, float_format="%.6g")

def headline_pairs(thr):
    out = []
    sub = pairs[(pairs.metric == "iou") & (pairs.threshold == thr)]
    for k in KS:
        s = sub[sub.k == k].dropna(subset=["diff_mean"])
        best = s.loc[s["diff_mean"].idxmax()]
        nsig = int(((s["t_p"] < 0.05)).sum())
        out.append(dict(k=k, n_tests=len(s), n_sig_t=nsig,
                        largest_diff_pair=f"{best.model_a}>{best.model_b}",
                        largest_diff=float(best.diff_mean), largest_t_p=float(best.t_p),
                        largest_dz=float(best.dz)))
    return out
summary["headline_pairs"] = {"thr_frozen": headline_pairs("thr_frozen"), "thr05": headline_pairs("thr05")}

# --- cluster-level bootstrap over the 16 holdout cells
B = 10000
boot_rows = []
for m in MODELS:
    for k in KS:
        ids = clu[(clu.model == m) & (clu.k == k)]["run_id"].tolist()
        # stack cell-level (tp,fp,fn) per cell_id across the 5 seeds -> mean per cell for point est; bootstrap cells jointly
        cell_ids = sorted(cell_tpfp[ids[0]].keys())
        arrs = []
        for rid in ids:
            arrs.append([[cell_tpfp[rid][c]["tp"], cell_tpfp[rid][c]["fp"], cell_tpfp[rid][c]["fn"]] for c in cell_ids])
        arrs = np.array(arrs, dtype=float)  # (5 seeds, 16 cells, 3)
        seed_boot = []
        for s in range(arrs.shape[0]):
            A = arrs[s]  # (16,3)
            idx = rng.integers(0, 16, size=(B, 16))
            S = A[idx].sum(axis=1)  # (B,3)
            iou_b = S[:, 0] / (S[:, 0] + S[:, 1] + S[:, 2])
            seed_boot.append(np.percentile(iou_b, [2.5, 50, 97.5]))
        seed_boot = np.array(seed_boot)  # (5,3) per-seed bootstrap median/CI
        boot_rows.append(dict(model=m, k=k, metric="iou_thr_frozen",
                              point_pooled=float(clu[(clu.model == m) & (clu.k == k)]["iou_thr_frozen"].mean()),
                              boot_median_mean=float(seed_boot[:, 1].mean()),
                              ci_lo_mean_across_seeds=float(seed_boot[:, 0].mean()),
                              ci_hi_mean_across_seeds=float(seed_boot[:, 2].mean()),
                              note="cluster-level resample of 16 holdout cells; CI averaged over the 5 training seeds"))
boot = pd.DataFrame(boot_rows)
boot.to_csv(f"{PHASE2}/SCALING_BOOTSTRAP_CELL_CI.csv", index=False, float_format="%.6g")
summary["bootstrap_example"] = boot.to_dict("records")

# --- two-way ANOVA-style variance decomposition (balanced clu grid 4x7x5)
def anova_decomp(frame, col):
    y = frame.set_index(["model", "k", "seed"])[col]
    GM = y.mean()
    ss_model = sum(len(y[m]) * (y[m].mean() - GM) ** 2 for m in MODELS)
    ss_k = sum(len(y[:, k]) * (y[:, k].mean() - GM) ** 2 for k in KS)
    ss_int = sum(len(y[m, k]) * (y[m, k].mean() - y[m].mean() - y[:, k].mean() + GM) ** 2
                 for m in MODELS for k in KS)
    ss_res = sum((v - y[m, k].mean()) ** 2 for (m, k, _), v in y.items())
    ss_tot = sum((v - GM) ** 2 for v in y.values)
    df_m, df_k, df_i, df_r = 3, 6, 18, 112
    rows = [
        dict(source="model", df=df_m, ss=float(ss_model), ms=float(ss_model / df_m), pct_total=float(100 * ss_model / ss_tot)),
        dict(source="k_training_units", df=df_k, ss=float(ss_k), ms=float(ss_k / df_k), pct_total=float(100 * ss_k / ss_tot)),
        dict(source="model_x_k", df=df_i, ss=float(ss_int), ms=float(ss_int / df_i), pct_total=float(100 * ss_int / ss_tot)),
        dict(source="residual_seed_within_cell", df=df_r, ss=float(ss_res), ms=float(ss_res / df_r), pct_total=float(100 * ss_res / ss_tot)),
        dict(source="total", df=df_m + df_k + df_i + df_r, ss=float(ss_tot), ms=float("nan"), pct_total=100.0),
    ]
    # F tests for fixed effects against residual
    ms_res = ss_res / df_r
    for r in rows[:3]:
        r["F_vs_residual"] = r["ms"] / ms_res
        r["p_F"] = float(1 - st.f.cdf(r["F_vs_residual"], r["df"], df_r))
    return rows
vd = {
    "iou_thr_frozen": anova_decomp(clu, "iou_thr_frozen"),
    # thr05: 3 clu runs have no thr05 block in metrics.json -> complete-case (slightly unbalanced)
    "iou_thr05": anova_decomp(clu.dropna(subset=["iou_thr05"]), "iou_thr05"),
}
vd_out = []
for met, rows in vd.items():
    for r in rows:
        vd_out.append(dict(metric=met, **r))
pd.DataFrame(vd_out).to_csv(f"{PHASE2}/SCALING_VARIANCE_DECOMPOSITION.csv", index=False, float_format="%.6g")
summary["variance_decomposition"] = vd
# seed-residual SD estimate
summary["sigma_seed_iou_thr_frozen"] = float(math.sqrt(vd["iou_thr_frozen"][3]["ms"]))

# ================================================================ P1.3 scaling-law fits
def f_power(x, a, b, c): return a + b * np.power(x.astype(float), -c)
def f_log(x, a, b): return a + b * np.log(x.astype(float))
def f_sat(x, a, b, c): return a - b * np.exp(-c * x.astype(float))

fit_rows = []
fit_curves = {}
for m in MODELS:
    g = clu[clu.model == m].sort_values("k")
    x = g["k"].values.astype(float)
    y = (1.0 - g["iou_thr_frozen"].values).astype(float)
    xs, ys = [], []
    for k in KS:
        gg = g[g.k == k]
        xs += [k] * len(gg); ys += list(1.0 - gg["iou_thr_frozen"].values)
    xs = np.array(xs, float); ys = np.array(ys, float)
    n = len(xs)
    fit_curves[m] = {"x": x.tolist(), "y_mean_err": (1.0 - g.groupby("k")["iou_thr_frozen"].mean()).tolist(),
                     "k_vals": sorted(g.k.unique().tolist())}
    specs = [
        ("power_law y=a+b*x^-c", f_power, [min(ys) - 0.05, 0.5, 1.0], (-10, [10, 10, 10])),
        ("logarithmic y=a+b*ln(x)", f_log, [min(ys), 0.1], (-10, [10, 10])),
        ("saturating y=a-b*exp(-c*x)", f_sat, [min(ys) + 0.5 * (max(ys) - min(ys)), 0.3, 0.01], (-10, [10, 10, 10])),
        ("null constant y=mean", None, None, None),
    ]
    for name, fn, p0, bnds in specs:
        if fn is None:
            rss = float(np.sum((ys - ys.mean()) ** 2))
            fit_rows.append(dict(model=m, fit=name, param_count=1, n_points=n, rss=rss,
                                 aic=float(n * math.log(rss / n) + 2 * 2),
                                 bic=float(n * math.log(rss / n) + 1 * math.log(n)),
                                 r2=0.0, params=json.dumps({"a_mean": float(ys.mean())}),
                                 param_se=json.dumps({}), converged=True))
            continue
        best = None
        for scale in [0.25, 1.0, 4.0]:
            try:
                p0s = [p0[0], p0[1] * scale, p0[2] * scale] if len(p0) == 3 else p0
                popt, pcov = curve_fit(fn, xs, ys, p0=p0s, bounds=bnds, maxfev=40000)
                rss = float(np.sum((ys - fn(xs, *popt)) ** 2))
                if best is None or rss < best[2]:
                    best = (popt, pcov, rss)
            except Exception:
                continue
        if best is None:
            fit_rows.append(dict(model=m, fit=name, param_count=len(p0), n_points=n, rss=float("nan"),
                                 aic=float("nan"), bic=float("nan"), r2=float("nan"),
                                 params=json.dumps({}), param_se=json.dumps({}), converged=False))
            continue
        popt, pcov, rss = best
        npar = len(popt)
        yhat = fn(xs, *popt)
        ss_tot = np.sum((ys - ys.mean()) ** 2)
        r2 = 1 - rss / ss_tot
        aic = n * math.log(rss / n) + 2 * (npar + 1)
        bic = n * math.log(rss / n) + npar * math.log(n)
        se = np.sqrt(np.diag(pcov))
        fit_rows.append(dict(model=m, fit=name, param_count=npar, n_points=n, rss=rss,
                             aic=aic, bic=bic, r2=float(r2),
                             params=json.dumps({p: float(v) for p, v in zip(["a", "b", "c"][:npar], popt)}),
                             param_se=json.dumps({p: float(v) for p, v in zip(["a", "b", "c"][:npar], se)}),
                             converged=True))
fits = pd.DataFrame(fit_rows)
fits.to_csv(f"{PHASE2}/SCALING_LAW_FITS.csv", index=False, float_format="%.6g")
summary["fits"] = fits.to_dict("records")
summary["fit_curves"] = fit_curves

# delta-AIC vs null for each model (thr_frozen)
summary["fit_dAIC_vs_null"] = {}
for m in MODELS:
    sub = fits[(fits.model == m) & (fits.converged)]
    null_aic = float(sub[sub.fit.str.startswith("null")].aic.iloc[0])
    summary["fit_dAIC_vs_null"][m] = {r["fit"]: float(r["aic"] - null_aic) for _, r in sub.iterrows() if not r["fit"].startswith("null")}

# ================================================================ dump summary
with open(f"{PHASE2}/SCALING_ANALYSIS_SUMMARY.json", "w") as f:
    json.dump(summary, f, indent=1, default=float)

print("=== VERIFICATION ===")
print(json.dumps({k: v for k, v in verification.items() if k not in ("units_mismatch",)}, indent=1))
print("\n=== CURVES (iou_thr_frozen mean±std, clu) ===")
print(curves[curves.metric == "iou_thr_frozen"].to_string(index=False))
print("\n=== CLU VS SEL ===")
for kk, v in clu_vs_sel.items():
    print(kk, {kk2: vv for kk2, vv in v.items() if kk2 != "diff_per_seed"})
print("\n=== VARIANCE DECOMP (iou_thr_frozen) ===")
for r in vd["iou_thr_frozen"]:
    print(r)
print("\n=== FITS ===")
print(fits.to_string(index=False))
print("\n=== PR-AUC fields found:", summary["pr_auc_fields_found"])
print("\n=== regional k200 ===")
print(json.dumps(summary["regional"], indent=1))
print("\nDone.")
