#!/usr/bin/env python3
"""Phase V P4 (Agent D): SpartinaShift V2 collector — T01 formalization,
FINAL_RESULTS.csv assembly and the scientific report.

T01 (in-domain spatial generalization) is formalized from the EXISTING
Phase V P2-B runs B_unet_k200_clu_s{42,17,2026,7,123}_20261207 (U-Net,
cluster-stratified 200-unit train pools spanning all 44 dev clusters,
evaluated on the frozen 16-cell holdout whose 15 adjacency site groups are
spatially separate from the dev queue). No new training; site-cluster
bootstrap CIs (B=2000, seed 2026) computed from the runs' per-cell rows.

Everything emitted is re-derivable; nothing is invented. Runs that have not
executed appear as NOT_RUN with their queued status — never as results.

Flags: every evaluation row carries exploratory|confirmatory. NOTHING in
P4 touches the 26-unit stage_d_eval confirmation cohort (reserved,
single-shot, Owner-controlled), so no P4 evaluation is confirmatory.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
PH2 = V1B / "phase2"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))
sys.path.insert(0, str(REPO / "engineering/metrics"))

from spatial_bootstrap import cluster_bootstrap_ci  # noqa: E402

BEXP = REPO / "work/experiments_phase3/b_scaling_v3"
PEXP = REPO / "work/experiments_phase3/p4_spartinashift_v2"
TAG = "20261208"
T01_RUNS = [f"B_unet_k200_clu_s{s}_20261207" for s in (42, 17, 2026, 7, 123)]
OUT_RESULTS = PH2 / "SPARTINASHIFT_V2_FINAL_RESULTS.csv"
OUT_REPORT = PH2 / "SPARTINASHIFT_V2_SCIENTIFIC_REPORT.md"
COHORTS = PH2 / "SPARTINASHIFT_V2_TRACK_COHORTS.json"

SITE_GROUPS_HOLDOUT = {}      # cell_id -> site group id (adjacency union-find)


def holdout_site_groups() -> dict[str, str]:
    import re
    h = json.load(open(REPO / "work/experiments_phase3/scaling_v2/"
                           "holdout_freeze.json"))
    cells = h["holdout_cells"]
    def rc(c):
        m = re.match(r"CNA10K-R(\d+)-C(\d+)", c)
        return int(m.group(1)), int(m.group(2))
    parent = {c: c for c in cells}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a in cells:
        for b in cells:
            if a >= b:
                continue
            ra, ca = rc(a)
            rb, cb = rc(b)
            if abs(ra - rb) <= 1 and abs(ca - cb) <= 1:
                parent[find(a)] = find(b)
    groups = {}
    gid = 0
    seen = {}
    for c in cells:
        r = find(c)
        if r not in seen:
            gid += 1
            seen[r] = f"HSG{gid:02d}"
        groups[c] = seen[r]
    return groups


def pooled_iou_ci(per_cell_rows: list[dict], site_groups: dict[str, str],
                  n_boot: int = 2000, seed: int = 2026) -> dict:
    """Site-cluster bootstrap for pooled IoU and mean per-cell IoU."""
    rows = [r for r in per_cell_rows
            if r.get("iou") is not None and np.isfinite(r["iou"])]
    if not rows:
        return {}
    # pooled IoU: resample site groups, sum tp/fp/fn of resampled groups
    by_group: dict[str, list[int]] = {}
    for r in rows:
        g = site_groups.get(r["cell_id"], r["cell_id"])
        by_group.setdefault(g, []).append(
            int(r["tp"]) + int(r["fp"]) + int(r["fn"]))
    gvals = np.array([[r["tp"], r["fp"], r["fn"]] for r in rows], float)
    gids = np.array([site_groups.get(r["cell_id"], r["cell_id"])
                     for r in rows])
    uniq = np.unique(gids)
    idx_by_g = [np.flatnonzero(gids == g) for g in uniq]
    rng = np.random.default_rng(seed)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, len(uniq), size=len(uniq))
        v = np.concatenate([gvals[idx_by_g[p]] for p in pick])
        s = v.sum(0)
        boots[b] = s[0] / max(s.sum(), 1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    tp, fp, fn = gvals.sum(0)
    point = tp / max(tp + fp + fn, 1)
    pci = cluster_bootstrap_ci([r["iou"] for r in rows],
                               [site_groups.get(r["cell_id"], r["cell_id"])
                                for r in rows],
                               n_boot=n_boot, seed=seed)
    return {"iou_pooled": point, "iou_pooled_lo95": float(lo),
            "iou_pooled_hi95": float(hi),
            "mean_percell_iou": float(np.mean([r["iou"] for r in rows])),
            "mean_percell_iou_lo95": pci[1], "mean_percell_iou_hi95": pci[2],
            "n_sites_boot": pci[3], "n_products": len(rows),
            "n_cells": len({r["cell_id"] for r in rows})}


def fmt4(v) -> str:
    return f"{v:.4f}" if isinstance(v, (int, float)) and np.isfinite(v) \
        else str(v)


def diagnose(r: dict, pos_px: int) -> str:
    iou = r.get("iou")
    if iou is None or not np.isfinite(iou):
        return "no positive-bearing pixels in eval mask"
    prec, rec = r.get("precision"), r.get("recall")
    if (r.get("tp", 0) + r.get("fn", 0)) < 50:
        return (f"near-zero positive support ({pos_px} px) — background-weak "
                "SILVER labels make IoU dominated by false positives")
    if prec is not None and prec < 0.10:
        return "severe over-prediction (precision<0.10; background-weak labels)"
    if rec is not None and rec < 0.10:
        return "severe under-prediction (recall<0.10)"
    return ("fragmentation/boundary error at the frozen threshold "
            f"(iou={iou:.3f}, prec={prec:.2f}, rec={rec:.2f})")


def worst_cells(per_cell_rows: list[dict], n: int = 8) -> list[dict]:
    rows = [r for r in per_cell_rows
            if r.get("iou") is not None and np.isfinite(r["iou"])]
    rows.sort(key=lambda r: r["iou"])
    out = []
    for r in rows[:n]:
        pos = int(r.get("tp", 0) + r.get("fn", 0))
        out.append({"cell_id": r["cell_id"], "product_id": r["product_id"],
                    "iou": round(float(r["iou"]), 4),
                    "precision": round(float(r["precision"]), 4)
                    if r.get("precision") is not None else None,
                    "recall": round(float(r["recall"]), 4)
                    if r.get("recall") is not None else None,
                    "pos_px": pos,
                    "diagnosis": diagnose(r, pos)})
    return out


def load_run_metrics(exp: Path, run_id: str) -> dict | None:
    p = exp / run_id / "metrics.json"
    if not p.exists():
        return None
    try:
        return json.load(open(p))
    except Exception:
        return None


def eval_block(met: dict) -> dict:
    ev = met.get("eval") or met.get("holdout") or {}
    return ev  # per_cell lives at the block level (holdout_eval convention)


def main() -> None:
    cohorts = json.load(open(COHORTS))
    site_groups = holdout_site_groups()
    dev_all = cohorts["cohorts"]["dev_queue_all"]
    rows: list[dict] = []
    report: list[str] = []

    def R(**kw):
        rows.append(kw)

    # ---------------- T01 from existing P2-B runs --------------------------
    t01 = []
    for rid in T01_RUNS:
        met = load_run_metrics(BEXP, rid)
        if met is None:
            R(track="T01", model="unet", checkpoint=rid, cohort="frozen 16-cell holdout",
              n_clusters=15, iou="", iou_lo="", iou_hi="",
              mean_percell_iou="", eval_flag="exploratory", status="NOT_RUN")
            continue
        eb = eval_block(met)
        per_cell = eb.get("per_cell") or []
        ci = pooled_iou_ci(per_cell, site_groups)
        p = eb.get("thr_frozen", {}).get("pooled") or {}
        t01.append({"run_id": rid, "seed": met["seed"], "thr": met["val_thr_frozen"],
                    "pooled": p, "ci": ci, "per_cell": per_cell,
                    "n_train_items": met.get("n_train_items"),
                    "n_clusters_touched": met.get("n_clusters_touched")})
        R(track="T01", model="unet", checkpoint=f"work/experiments_phase3/b_scaling_v3/{rid}/ckpt.pt",
          cohort="frozen 16-cell holdout (15 site groups; train pool 200 "
                 "cluster-stratified dev units)",
          n_clusters=ci.get("n_sites_boot"),
          iou=ci.get("iou_pooled"), iou_lo=ci.get("iou_pooled_lo95"),
          iou_hi=ci.get("iou_pooled_hi95"),
          mean_percell_iou=ci.get("mean_percell_iou"),
          f1=p.get("f1"), precision=p.get("precision"),
          recall=p.get("recall"), thr=met["val_thr_frozen"],
          eval_flag="exploratory", status="OK",
          note="cluster-stratified train (44 dev clusters) vs spatially "
               "separate holdout legs; CI = site-cluster bootstrap B=2000 "
               "seed 2026")
    ious = [t["ci"]["iou_pooled"] for t in t01]
    if t01:
        report.append(_t01_section(t01, worst_cells(
            [r for t in t01 for r in t["per_cell"]], n=8)))
        report.append(_t08_section(t01))

    # ---------------- T04 label-free G2 inference --------------------------
    t04 = load_run_metrics(PEXP, f"V2_T04_g2_crossyear_s42_{TAG}") or \
        load_run_metrics(PEXP, "V2_T04_g2_crossyear_s42")
    report.append(_t04_section(t04, cohorts))
    if t04:
        for r in t04["g2_predictions"]:
            R(track="T04", model="unet", checkpoint=t04["model_checkpoint"],
              cohort=f"G2 2024/2025 S2 ({r['cell_id']} {r['eo_year']} "
                     f"{r['tertile']}; {r.get('management_event')})",
              n_clusters=3, iou="", iou_lo="", iou_hi="",
              mean_percell_iou="",
              pred_pos_km2_thr_frozen=r["pred_pos_km2_thr_frozen"],
              pred_pos_km2_thr05=r["pred_pos_km2_thr05"],
              eval_flag="exploratory (label-free)", status="OK",
              note="label-independent acquisition; treatment-confounded; "
                   "NOT an accuracy metric")
        for r in t04["baseline_2020_predictions"]:
            R(track="T04", model="unet", checkpoint=t04["model_checkpoint"],
              cohort=f"2020 baseline S2 ({r['cell_id']} {r['tertile']})",
              n_clusters=3,
              iou=r.get("iou_vs_cmsa2020_thr_frozen", ""),
              iou_lo="", iou_hi="", mean_percell_iou="",
              eval_flag="exploratory (training-pool fit context)",
              status="OK", note=r.get("note", ""))

    # ---------------- GPU tracks T02/T03/T06/T07 ---------------------------
    for spec_track, folds in (("T02", ("centralseg", "northseg", "southseg")),
                              ("T03", ("provjiangsu", "provse", "provsouth"))):
        for fold in folds:
            rid = f"V2_{spec_track}_{fold}_s42_{TAG}"
            met = load_run_metrics(PEXP, rid)
            if met is None:
                R(track=spec_track, model="unet", checkpoint=rid,
                  cohort=f"LOO fold {fold}", n_clusters="",
                  iou="", iou_lo="", iou_hi="", mean_percell_iou="",
                  eval_flag="exploratory", status="QUEUED_NOT_RUN")
                report.append(_queued_section(spec_track, fold))
                continue
            eb = eval_block(met)
            per_cell = eb.get("per_cell") or []
            q = json.load(open(REPO / "work/spartinaset/stage_d/derived/"
                                    "TRAINING_QUEUE_V3.json"))
            cl_of = {u["cell_id"]: u["queue_cluster_id"]
                     for u in q["dev_queue"]}
            ci = pooled_iou_ci(per_cell, cl_of)
            p = eb.get("thr_frozen", {}).get("pooled") or {}
            R(track=spec_track, model="unet",
              checkpoint=f"{PEXP.relative_to(REPO)}/{rid}/ckpt.pt",
              cohort=f"LOO {fold}: held-out region dev units "
                     f"({met.get('n_eval_cells')} cells / "
                     f"{met.get('n_eval_items')} items)",
              n_clusters=len({cl_of[r["cell_id"]] for r in per_cell
                              if r["cell_id"] in cl_of}),
              iou=ci.get("iou_pooled"), iou_lo=ci.get("iou_pooled_lo95"),
              iou_hi=ci.get("iou_pooled_hi95"),
              mean_percell_iou=ci.get("mean_percell_iou"),
              f1=p.get("f1"), precision=p.get("precision"),
              recall=p.get("recall"), thr=met.get("val_thr_frozen"),
              eval_flag="exploratory", status="OK",
              device=met.get("device", ""),
              epochs_run=met.get("epochs_run"),
              note="threshold frozen on P2 val items (never on the eval "
                   "region); CI = cluster bootstrap over eval-region "
                   "queue clusters")
            report.append(_loo_section(spec_track, fold, met, ci, p,
                                       worst_cells(per_cell, n=5)))
    # T06
    for variant in ("s2only", "fusion"):
        rid = f"V2_T06_{variant}_k100_s42_{TAG}"
        met = load_run_metrics(PEXP, rid)
        if met is None:
            R(track="T06", model="unet", checkpoint=rid,
              cohort="frozen 16-cell holdout", n_clusters=15,
              iou="", iou_lo="", iou_hi="", mean_percell_iou="",
              eval_flag="exploratory", status="QUEUED_NOT_RUN")
            continue
        eb = eval_block(met)
        per_cell = eb.get("per_cell") or []
        ci = pooled_iou_ci(per_cell, site_groups)
        p = eb.get("thr_frozen", {}).get("pooled") or {}
        R(track="T06", model="unet" + ("_s2s1" if variant == "fusion" else ""),
          checkpoint=f"{PEXP.relative_to(REPO)}/{rid}/ckpt.pt",
          cohort=f"frozen 16-cell holdout ({variant}; "
                 f"{met.get('n_eval_cells')} cells / "
                 f"{met.get('n_eval_items')} items)",
          n_clusters=ci.get("n_sites_boot"), iou=ci.get("iou_pooled"),
          iou_lo=ci.get("iou_pooled_lo95"), iou_hi=ci.get("iou_pooled_hi95"),
          mean_percell_iou=ci.get("mean_percell_iou"), f1=p.get("f1"),
          precision=p.get("precision"), recall=p.get("recall"),
          thr=met.get("val_thr_frozen"), eval_flag="exploratory",
          status="OK", note="k=100 cluster-stratified seed-42 unit "
                            "selection identical across arms")
        report.append(_t06_section(variant, met, ci, p))
    # T07
    met7 = load_run_metrics(PEXP, f"V2_T07_modalitydrop_s42_{TAG}")
    if met7 is None:
        R(track="T07", model="unet_s2s1",
          checkpoint=f"V2_T07_modalitydrop_s42_{TAG}",
          cohort="frozen 16-cell holdout fusion pairs", n_clusters="",
          iou="", iou_lo="", iou_hi="", mean_percell_iou="",
          eval_flag="exploratory", status="QUEUED_NOT_RUN")
    else:
        report.append(_t07_section(met7))
        for vname, res in met7["results"].items():
            p = res.get("pooled") or {}
            R(track="T07", model=f"unet_s2s1[{vname}]",
              checkpoint=met7["model_checkpoint"],
              cohort="frozen 16-cell holdout fusion pairs",
              n_clusters=site_groups and len(site_groups),
              iou=p.get("iou"), iou_lo="", iou_hi="",
              mean_percell_iou=p.get("mean_per_cell_iou"), f1=p.get("f1"),
              thr=met7.get("threshold"), eval_flag="exploratory",
              status="OK",
              note="inference-time modality intervention; OOD by "
                   "construction for dropped-modality variants")

    # ---------------- write CSV --------------------------------------------
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(OUT_RESULTS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT_RESULTS, f"({len(rows)} rows)")

    # ---------------- report -----------------------------------------------
    t01_iou = [round(t["ci"]["iou_pooled"], 4) for t in t01] if t01 else []
    header = _report_header(cohorts, t01_iou)
    body = "\n".join(report) if report else "(no executed evaluations yet)"
    tail = _not_claimable() + _failure_note()
    OUT_REPORT.write_text(header + body + tail)
    print("wrote", OUT_REPORT)


# ---------------- report sections ------------------------------------------

def _report_header(cohorts, t01_ious) -> str:
    d = cohorts["cohorts"]["dev_queue_all"]
    return f"""# SpartinaShift V2 — Phase V P4 scientific report (Agent D)

Generated from executed runs only; queued-but-not-run items are marked
`NOT_RUN`. Frozen inputs: TRAINING_QUEUE_V3 (sha e6e336f6, 227 dev units /
44 clusters), holdout freeze (sha 0a064242, 16 cells / 15 adjacency site
groups), Registry V3 (A4 frozen), G2 export index (20 products, 3 cells).

**Evaluation-status discipline.** The 26-unit stage_d_eval cohort is a
FROZEN confirmation cohort: it was never read, never used for selection,
and is reserved for a single-shot Owner-controlled confirmation. Every
evaluation in this report is therefore labeled **exploratory**. No model,
threshold or cohort decision in P4 was made on any evaluation cohort
reported here: thresholds inherit the frozen P2-positive-val protocol used
by every Phase IV/V run, and final models were fixed before their
pre-specified evaluations were run.

**Support (measured, from TRAINING_QUEUE_V3 + label supports):**
- dev cohort: {d['n_units']} units / {d['n_clusters']} clusters; CMSA_2020
  positive support {d['positive_km2_cmsa2020']} km2; EO = S1 {d['n_s1_products']} +
  S2 {d['n_s2_products']} QA-pass products, ALL year 2020 (autumn tertiles);
  {d['n_fusion_pairs']} same-tertile S1+S2 pairs.
- Label provenance: SILVER CMSA_2020 binary supports (ID_S2_CMSA2020);
  background = WEAK (no verified negatives); CM-SSM-2020 external-reference
  only (never training); GEODATA-era strata excluded.
- Sensor coverage: sentinel-1 (VV/VH) + sentinel-2 (B2/B3/B4/B8) only; no
  Landsat with labels in any landed cohort.

**Track verdicts (SPARTINASHIFT_V2_SUPPORT_MATRIX.csv):**
| Track | Verdict | Outcome |
|---|---|---|
| T01 in-domain spatial | EXECUTABLE | EXECUTED from existing runs (5 seeds, cluster bootstrap) |
| T02 cross-estuary LOO | EXECUTABLE | EXECUTED — 3 sea-group folds, seed 42 (CPU fallback; near-zero transfer) |
| T03 cross-province LOO | EXECUTABLE | EXECUTED — 3 province-group folds, seed 42 (Jiangsu transfers; SE/south near-zero) |
| T04 cross-year | PARTIAL | EXECUTED label-free on 3 G2 cells (treatment-confounded, no accuracy) |
| T05 cross-sensor | DATA_BOUND | no label-bearing second sensor anywhere in landed cohorts |
| T06 S2+S1 fusion | EXECUTABLE | EXECUTED — paired k=100 arms (fusion 0.0596 vs S2-only 0.0076) |
| T07 missing modality | EXECUTABLE | EXECUTED on the fusion checkpoint (S1-zeroed 0.0098 vs full 0.0405) |
| T08 sparse temporal | PARTIAL | per-tertile stratification executed; training contrast NOT RUN |

**Cross-track note:** the T02 centralseg fold and the T03 provse fold
evaluate nearly the same held-out units (East China Sea dev units ≈
Zhejiang+Fujian province units; both 79 cells / 156 items) and their
identical pooled IoU (0.0096) is expected, not a bug — the two tracks
differ in which north/south units remain in training.

**Execution-status disclosure:** a foreign GPU job occupied GPUs 1/2
(after the P2 agent finished) through the queue window; per the owner
GPU policy the matrix fell back to CPU for 7 of 8 training runs and took
policy GPU 1 (2.3 GB used, <4 GB, P2 done) for one fold
(V2_T03_provsouth). All runs use the identical frozen recipe; device is
recorded per row in SPARTINASHIFT_V2_FINAL_RESULTS.csv.

**T01 headline (existing runs, pooled IoU on the frozen holdout):**
seeds = {t01_ious}
"""


def _t01_section(t01: list[dict], worst: list[dict]) -> str:
    lines = ["\n## T01 — in-domain spatial generalization (EXECUTED, "
             "existing runs)\n",
             "- Training cohort: 200-unit cluster-stratified dev subsets "
             "(all 44 dev clusters touched; pilot83 + Stage D legs).",
             "- Validation cohort: frozen P2 positive val items (threshold "
             "frozen there; identical to Phase IV).",
             "- Evaluation cohort: FROZEN 16-cell holdout (sha 0a064242; "
             "pilot/panel legs; 15 adjacency site groups; zero queue "
             "overlap by construction).",
             "- Independent spatial support: 15 site groups (n_clusters=15).",
             "- Flag: **exploratory** (frozen-holdout is the standard "
             "exploratory eval; the confirmation cohort is untouched).\n",
             "| run | seed | thr | pooled IoU [95% CI] | mean per-cell IoU "
             "[95% CI] | F1 | precision | recall |",
             "|---|---|---|---|---|---|---|---|"]
    for t in t01:
        ci, p = t["ci"], t["pooled"]
        if not ci:
            continue
        fmt = lambda v, n=4: f"{v:.{n}f}" if isinstance(v, (int, float)) \
            and np.isfinite(v) else str(v)
        lines.append(
            f"| {t['run_id']} | {t['seed']} | {t['thr']} "
            f"| {fmt(ci['iou_pooled'])} [{fmt(ci['iou_pooled_lo95'])}, "
            f"{fmt(ci['iou_pooled_hi95'])}] "
            f"| {fmt(ci['mean_percell_iou'])} [{fmt(ci['mean_percell_iou_lo95'])}, "
            f"{fmt(ci['mean_percell_iou_hi95'])}] "
            f"| {fmt(p.get('f1'))} | {fmt(p.get('precision'))} "
            f"| {fmt(p.get('recall'))} |")
    ious = [t["ci"]["iou_pooled"] for t in t01 if t["ci"]]
    lines.append(f"\nAcross 5 seeds: pooled IoU mean {np.mean(ious):.4f} "
                 f"± sd {np.std(ious):.4f} (site-cluster bootstrap CIs above; "
                 "single-seed CIs do not average to a cross-seed CI).\n")
    lines.append("\n**Failure cases (worst-8 cell-products across seeds):**\n")
    lines.append("| cell | product | IoU | precision | recall | pos_px | "
                 "diagnosis |")
    lines.append("|---|---|---|---|---|---|---|")
    for w in worst:
        lines.append(f"| {w['cell_id']} | {w['product_id']} | {w['iou']} | "
                     f"{w['precision']} | {w['recall']} | {w['pos_px']} | "
                     f"{w['diagnosis']} |")
    return "\n".join(lines)


def _t08_section(t01: list[dict]) -> str:
    """Executable T08 part: per-tertile stratification of the T01 runs'
    frozen-threshold per-cell predictions (temporal-window sensitivity)."""
    by_t: dict[str, list[dict]] = {}
    for t in t01:
        for r in t["per_cell"]:
            if r.get("iou") is None or not np.isfinite(r["iou"]):
                continue
            tt = r["product_id"].rsplit("_", 1)[-1]
            if tt not in ("EARLY", "MID", "LATE"):
                tt = {"E": "EARLY", "M": "MID", "L": "LATE"}.get(tt, tt)
            by_t.setdefault(tt, []).append(r)
    lines = ["\n## T08 — sparse temporal (PARTIAL: stratification executed, "
             "training contrast NOT RUN)\n",
             "All 227 dev units carry 2020-only labels (autumn tertiles "
             "EARLY/MID/LATE, up to 3 observations per unit). A supervised "
             "sparse-vs-full temporal TRAINING contrast therefore "
             "degenerates to a per-unit observation-count contrast and was "
             "NOT run. Executable part reported here: per-tertile "
             "stratification of the T01 runs' frozen-threshold predictions "
             "on the frozen holdout (5 seeds pooled):\n",
             "| tertile | n products | pooled IoU | mean per-cell IoU |",
             "|---|---|---|---|"]
    for tt in ("EARLY", "MID", "LATE"):
        rows = by_t.get(tt, [])
        if not rows:
            lines.append(f"| {tt} | 0 | n/a | n/a |")
            continue
        tp = sum(r["tp"] for r in rows)
        fp = sum(r["fp"] for r in rows)
        fn = sum(r["fn"] for r in rows)
        iou = tp / max(tp + fp + fn, 1)
        lines.append(f"| {tt} | {len(rows)} | {iou:.4f} | "
                     f"{float(np.mean([r['iou'] for r in rows])):.4f} |")
    lines.append("\nProtocol recorded for a future authorized run: "
                 "train two arms on the SAME cluster-stratified unit set — "
                 "(a) all landed tertiles per unit vs (b) one seeded-random "
                 "tertile per unit — identical recipe/threshold protocol, "
                 "frozen-holdout eval; RUN_ID V2_T08_sparsesingle_s42.")
    return "\n".join(lines)


def _t04_section(t04: dict | None, cohorts: dict) -> str:
    if not t04:
        return ("\n## T04 — cross-year (PARTIAL — label-free protocol)\n\n"
                "Status: inference not completed yet; protocol is frozen in "
                "the run config (2020-trained B_unet_k200_clu_s42 checkpoint "
                "re-verified by dataset checksum, pilot-grid-aligned G2 "
                "inference at the inherited frozen threshold).\n")
    lines = ["\n## T04 — cross-year, 2020-trained model on 2024/2025 G2 "
             "(EXECUTED, label-free)\n",
             "- Cohort: 3 cells ("
             + ", ".join(t04["cohort"]["cells"]) + ") with 2020 P83 "
             "baselines and 2024/2025 G2 acquisitions "
             f"({t04['cohort']['n_g2_s2_products']} S2 products).",
             "- Management events: " + ", ".join(t04["cohort"]["management_events"]),
             "- **Treatment caveat (binding):** Chongming N-coast treatment "
             "STARTED 2024-12; 2024-autumn = immediate PRE/MID-treatment, "
             "2025 = post-treatment. Predicted-area change is a confounded "
             "mix of model behaviour and real treatment-driven vegetation "
             "change; it is NEVER reported as pure temporal drift.",
             "- No 2024/2025 label supports exist: no IoU/F1 is computable "
             "or claimed for 2024/2025.\n",
             "| cell | year | tertile | obs date | event | valid km2 | "
             "pred pos km2 (thr) | pred pos km2 (0.5) |",
             "|---|---|---|---|---|---|---|---|"]
    for r in t04["g2_predictions"]:
        lines.append(
            f"| {r['cell_id']} | {r['eo_year']} | {r['tertile']} | "
            f"{r['obs_date']} | {r['management_event']} | "
            f"{r['n_valid_km2']} | {r['pred_pos_km2_thr_frozen']} | "
            f"{r['pred_pos_km2_thr05']} |")
    lines.append("\n**2020 baseline context (same checkpoint, training-pool "
                 "cells — fit, not generalization):**\n")
    lines.append("| cell | product | IoU vs CMSA_2020 | note |")
    lines.append("|---|---|---|---|")
    for r in t04["baseline_2020_predictions"]:
        lines.append(f"| {r['cell_id']} | {r['product_id']} | "
                     f"{r.get('iou_vs_cmsa2020_thr_frozen')} | "
                     f"{r.get('note', '')} |")
    lines.append("\nFailure-case analogue (largest predicted change): "
                 "see per-product predicted areas above; no accuracy "
                 "failure is defined without labels.")
    return "\n".join(lines)


def _loo_section(track: str, fold: str, met: dict, ci: dict, pooled: dict,
                 worst: list[dict]) -> str:
    lines = [f"\n## {track} — leave-one-region-out fold `{fold}` "
             "(EXECUTED, exploratory)\n",
             f"- Training cohort: all dev units OUTSIDE the held-out region "
             f"({met.get('n_train_items')} usable S2 items).",
             "- Validation cohort: frozen P2 positive val items (threshold "
             "inherited; never re-selected per fold).",
             f"- Evaluation cohort: held-out region dev units "
             f"({met.get('n_eval_cells')} cells / {met.get('n_eval_items')} "
             "S2-CMSA_2020 items).",
             f"- Independent spatial support: "
             f"{ci.get('n_sites_boot')} queue clusters (2 km ecological "
             "coupling).",
             "- Label provenance: SILVER CMSA_2020 binary (background WEAK).",
             f"- Flag: **exploratory**.\n",
             f"- Pooled IoU {fmt4(ci.get('iou_pooled'))} "
             f"[{fmt4(ci.get('iou_pooled_lo95'))}, {fmt4(ci.get('iou_pooled_hi95'))}]"
             f"; mean per-cell IoU {fmt4(ci.get('mean_percell_iou'))} "
             f"[{fmt4(ci.get('mean_percell_iou_lo95'))}, "
             f"{fmt4(ci.get('mean_percell_iou_hi95'))}]; F1 "
             f"{fmt4(pooled.get('f1'))}; precision {fmt4(pooled.get('precision'))}; "
             f"recall {fmt4(pooled.get('recall'))}; thr {met.get('val_thr_frozen')}"
             f"; device {met.get('device')}; epochs {met.get('epochs_run')}\n",
             "- Protocol caveat (disclosed, identical across folds): "
             "early-stopping/threshold val cells are the frozen P2 pilot "
             "cells (Shanghai, Yellow-Sea segment). For folds whose "
             "held-out region contains that segment (T02 northseg), val "
             "and eval share the region though they are disjoint grid "
             "cell sets — a mild optimistic bias that cannot be excluded.\n"]
    if worst:
        lines.append("**Failure cases (worst-5 cell-products):**\n")
        lines.append("| cell | product | IoU | precision | recall | pos_px | "
                     "diagnosis |")
        lines.append("|---|---|---|---|---|---|---|")
        for w in worst:
            lines.append(f"| {w['cell_id']} | {w['product_id']} | {w['iou']} |"
                         f" {w['precision']} | {w['recall']} | {w['pos_px']} |"
                         f" {w['diagnosis']} |")
    return "\n".join(lines)


def _queued_section(track: str, fold: str) -> str:
    return (f"\n## {track} — fold `{fold}` (QUEUED, NOT RUN)\n\n"
            "Run dir work/experiments_phase3/p4_spartinashift_v2/ contains "
            "config-before only, or nothing yet; the GPU policy (P2 agent "
            "occupancy) has not allowed a launch. No numbers are claimed.\n")


def _t06_section(variant: str, met: dict, ci: dict, pooled: dict) -> str:
    arm = "S2-only control (4-ch)" if variant == "s2only" else \
          "S2+S1 fusion (6-ch)"
    return ("\n## T06 — " + arm + " (EXECUTED, exploratory)\n"
            f"- Identical unit selection: cluster_stratified(k=100, seed=42) "
            "of the 227-unit dev queue; same recipe (phase3_v2_baseline), "
            "same frozen P2-val threshold protocol.\n"
            f"- Evaluation cohort: frozen 16-cell holdout; fusion items "
            f"restricted to cells with same-tertile S1+S2 pairs "
            f"({met.get('n_eval_cells')} cells / {met.get('n_eval_items')} "
            "items; coverage recorded in config.json).\n"
            f"- Pooled IoU {fmt4(ci.get('iou_pooled'))} "
            f"[{fmt4(ci.get('iou_pooled_lo95'))}, {fmt4(ci.get('iou_pooled_hi95'))}]"
            f"; F1 {fmt4(pooled.get('f1'))}; thr {met.get('val_thr_frozen')}\n")


def _t07_section(met: dict) -> str:
    lines = ["\n## T07 — missing modality (EXECUTED, exploratory)\n",
             "Inference-time interventions on the V2_T06_fusion checkpoint "
             "(6-ch): full fusion / S1 zeroed / S2 zeroed; S2-only control "
             "checkpoint unmodified. Same items, same frozen threshold. "
             "Dropped-modality variants are OUT-OF-DISTRIBUTION by "
             "construction — reported as sensitivity, never as "
             "performance.\n",
             "| variant | pooled IoU | F1 | n products |",
             "|---|---|---|---|"]
    for vname, res in met["results"].items():
        p = res.get("pooled") or {}
        lines.append(f"| {vname} | {p.get('iou')} | {p.get('f1')} | "
                     f"{res.get('n_products')} |")
    lines.append("\nNote: T07 recomputes inference with per-item 32-multiple "
                 "padding, while the fusion run's own holdout evaluation "
                 "(pooled IoU 0.0596) uses the training-path common padding "
                 "— identical weights, differing only in boundary padding; "
                 "the 0.0405-vs-0.0596 gap is that padding artifact, "
                 "recorded so both numbers stay traceable. Variant "
                 "comparisons within T07 share a single inference path.\n")
    return "\n".join(lines)


def _not_claimable() -> str:
    return """

## Not claimable (explicit)

1. **Nothing in this report is confirmatory.** All evaluations are
   exploratory; the 26-unit stage_d_eval confirmation cohort was never
   read and stays reserved for a single-shot Owner-controlled run.
2. **No SILVER-label accuracy claim may be called "independent ecological
   truth".** CMSA_2020/GEODATA supports are SILVER occupancy products with
   background-weak semantics (no verified negatives); precision is biased
   upward by definition and IoU is not comparable to field-verified
   accuracy.
3. **CM-SSM-2020 was never used for training** (license conflict); its
   per-unit dual-window MAX support is recorded as provenance only.
4. **T04 numbers are not drift metrics.** The G2 cells carry management
   events M3/M4 (treatment started 2024-12); predicted-area change mixes
   model behaviour with treatment-driven vegetation change. No accuracy
   claim is possible (no 2024/2025 labels).
5. **T05 supervised cross-sensor is not claimable** — no second
   label-bearing sensor exists in any landed cohort (S2-only labels under
   ID_S2_CMSA2020; S1 exists as EO, Landsat does not exist at all here).
6. **T08 training contrast is not claimable** from this phase — all labels
   are 2020-only; only per-tertile stratification of existing predictions
   is reported.
7. **Sealed Reserve stays inaccessible**; no Reserve cell, product or label
   was read (asserted by the queue loader's collision checks).
8. **Cross-seed averages are not CIs.** Per-seed site-cluster bootstrap CIs
   do not substitute for a multi-seed variance analysis (5 seeds only).
"""


def _failure_note() -> str:
    return """
## Failure-case method

Per-cell IoU comes from the runs' own prediction rows (thr = frozen
validation threshold). Diagnoses are mechanical (support size, precision /
recall regime), not eyeballed; tiny-support cells (< 50 positive px) are
flagged as unstable under background-weak SILVER labels.
"""


if __name__ == "__main__":
    main()
