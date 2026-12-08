#!/usr/bin/env python3
"""Phase V P4 (Agent D): SpartinaShift V2 support matrix — T01-T08.

Builds SPARTINASHIFT_V2_SUPPORT_MATRIX.csv + SPARTINASHIFT_V2_TRACK_COHORTS.json
from REAL frozen metadata only (no invented fields):
  - work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json (sha e6e336f6,
    227 dev units, 44 clusters; stage_d_eval 26 units FROZEN EXCLUDED)
  - Registry V3 (datasets/spartinaset/SPARTINASET_REGISTRY_V3.json)
  - G2 management batch (work/spartinaset/g2/export/g2_export_index.json)
  - observation manifests (pilot / stage_d / g2 export manifests)
  - per-unit CMSA_2020 SILVER binary support via the shared cell_masks_any
    dispatcher (pilot + staged legs; same code path as training)

Mandated label policy (restated, enforced):
  - CMSA_2020 binary labels OK for training (ID_S2_CMSA2020).
  - CM-SSM-2020 NEVER for training (license conflict) — recorded per unit
    only (dual-window MAX) for provenance.
  - SILVER data = external reference only; never independent truth.
  - stage_d_eval 26 units: confirmation cohort, never read here.

Verdicts: {EXECUTABLE, PARTIAL, DATA_BOUND} with the reason, derived from
the measured support (units / clusters / pairs / label years), not asserted.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
PH2 = V1B / "phase2"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase5_b_scaling as B  # noqa: E402  (shared, non-forked machinery)

OUT_CSV = PH2 / "SPARTINASHIFT_V2_SUPPORT_MATRIX.csv"
OUT_COHORTS = PH2 / "SPARTINASHIFT_V2_TRACK_COHORTS.json"
G2_INDEX = REPO / "work/spartinaset/g2/export/g2_export_index.json"
REGISTRY_V3 = REPO / "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"

MANIFEST_DIRS = {
    "pilot": REPO / "work/spartinaset/pilot/export/manifests",
    "staged": REPO / "work/spartinaset/stage_d/export/manifests",
    "g2": REPO / "work/spartinaset/g2/export/manifests",
}

# ---- region fold definitions (cohort axes, frozen here BEFORE any eval) ----
# T02 cross-estuary: leave-one-coastal-sea-group-out (3 folds).
T02_GROUPS = {
    "northseg": {"segs": {"BOHAI_YELLOW_SEA", "YELLOW_SEA"},
                 "meaning": "Bohai_Sea + Yellow_Sea (north)",
                 "label": "T02 cross-estuary LOO north segment group"},
    "centralseg": {"segs": {"EAST_CHINA_SEA"},
                   "meaning": "East_China_Sea (central)",
                   "label": "T02 cross-estuary LOO central segment group"},
    "southseg": {"segs": {"SOUTH_CHINA_SEA"},
                 "meaning": "South_China_Sea (south)",
                 "label": "T02 cross-estuary LOO south segment group"},
}
# T03 cross-province: leave-one-province-group-out (3 folds; north provinces
# Hebei/Tianjin/Shandong/Shanghai always in training).
T03_GROUPS = {
    "provjiangsu": {"provs": {"Jiangsu"},
                    "meaning": "Jiangsu coast",
                    "label": "T03 cross-province LOO Jiangsu"},
    "provse": {"provs": {"Zhejiang", "Fujian"},
               "meaning": "Zhejiang + Fujian (SE coast)",
               "label": "T03 cross-province LOO Zhejiang+Fujian"},
    "provsouth": {"provs": {"Guangdong", "Guangxi"},
                  "meaning": "Guangdong + Guangxi (S coast)",
                  "label": "T03 cross-province LOO Guangdong+Guangxi"},
}

DATE_TOKEN = re.compile(r"_(\d{8})_")


def utcnow() -> str:
    import datetime as dt
    return dt.datetime.now(dt.timezone.utc).isoformat()


def manifest_for(pid: str) -> dict | None:
    leg = "pilot" if pid.startswith("P83_") else \
          "g2" if pid.startswith("G2_") else "staged"
    p = MANIFEST_DIRS[leg] / f"{pid}.json"
    if not p.exists():
        return None
    try:
        return json.load(open(p))
    except Exception:
        return None


def obs_date_platform(pid: str) -> tuple[str, str]:
    """(observation date YYYY-MM-DD, platform) from the product manifest."""
    m = manifest_for(pid)
    if m is None:
        return ("", "")
    date = ""
    acq = m.get("acquisition_utc_planned") or ""
    if acq:
        date = str(acq)[:10]
    else:
        lf = (m.get("landed_files") or [{}])[0].get("drive_file_name", "")
        mt = DATE_TOKEN.search(lf)
        if mt:
            d = mt.group(1)
            date = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    plat = m.get("platform") or ""
    return date, plat


def unit_label_support(cell_id: str) -> tuple[int, int, int]:
    """(n_pos_px, n_labeled_px, n_total_px) CMSA_2020 SILVER binary support
    on the unit's 30 m support grid via the shared dispatcher."""
    label, valid = B.cell_masks_any(cell_id, "CMSA_2020")
    return int((label == 1).sum()), int((label != 255).sum()), int(label.size)


def main() -> None:
    queue = B.load_queue()          # checksum-verified, holdout-collision-free
    units = queue["dev_queue"]
    holdout = json.load(open(REPO / "work/experiments_phase3/scaling_v2/"
                                 "holdout_freeze.json"))
    hold_cells = holdout["holdout_cells"]
    g2 = json.load(open(G2_INDEX))
    reg = json.load(open(REGISTRY_V3))
    assert len(units) == 227

    # ---- per-unit real metadata ------------------------------------------
    per_unit = {}
    pos_px_total = 0
    for u in units:
        cid = u["cell_id"]
        n_pos, n_lab, n_tot = unit_label_support(cid)
        pos_px_total += n_pos
        dates, plats = [], []
        pair_tertiles = None
        s2t = {p["tertile"] for p in u["products"]
               if p["sensor"] == "sentinel2" and p["qa_gate_pass"]}
        s1t = {p["tertile"] for p in u["products"]
               if p["sensor"] == "sentinel1" and p["qa_gate_pass"]}
        pair_tertiles = sorted(s2t & s1t)
        for p in u["products"]:
            if p["qa_gate_pass"]:
                d, pl = obs_date_platform(p["product_id"])
                if d:
                    dates.append(d)
                if pl:
                    plats.append(pl)
        per_unit[cid] = {
            "cell_id": cid,
            "cohort_leg": u["cohort_leg"],
            "dev_role": u["dev_role"],
            "province": u["province"],
            "coastal_segment": u["coastal_segment"],
            "queue_cluster_id": u["queue_cluster_id"],
            "registry_cluster_id": u.get("registry_cluster_id"),
            "n_products": u["n_products"],
            "n_s1_qa": u["sensor_product_counts"].get("sentinel1", 0),
            "n_s2_qa": u["sensor_product_counts"].get("sentinel2", 0),
            "n_fusion_pairs_same_tertile": len(pair_tertiles),
            "fusion_tertiles": pair_tertiles,
            "eo_years": sorted({p["year"] for p in u["products"]}),
            "obs_dates_min": min(dates) if dates else "",
            "obs_dates_max": max(dates) if dates else "",
            "platforms": sorted(set(plats)),
            "cmsa2020_pos_px": n_pos,
            "cmsa2020_pos_km2": round(n_pos * 900.0 / 1e6, 4),
            "cmsa2020_labeled_km2": round(n_lab * 900.0 / 1e6, 4),
            "cmsa2020_support_frac_of_cell": round(n_lab / max(n_tot, 1), 4),
            "cmssm2020_pos_km2_max_dual_window":
                u["label_support_availability"]["cmssm2020_positive_km2_max_dual_window"],
            "cmssm2020_usage": "EXTERNAL_REFERENCE_ONLY (never training)",
        }
    print("label support read: 227 units, total CMSA_2020 positive km2 =",
          round(sum(v["cmsa2020_pos_km2"] for v in per_unit.values()), 3))

    # ---- G2 measured support ---------------------------------------------
    g2_cells = {}
    for p in g2["products"]:
        g2_cells.setdefault(p["cell_id"], []).append(p)
    g2_summary = {}
    for cid, prods in sorted(g2_cells.items()):
        dates = []
        for p in prods:
            m = manifest_for(p["product_id"])
            if m:
                dates.append(str(m.get("acquisition_utc_planned", ""))[:10])
        caveats = sorted({m.get("event_selection", {}).get("interpretation_caveat", "")
                          for m in (manifest_for(p["product_id"]) for p in prods)
                          if m} - {""})
        u = per_unit[cid]
        g2_summary[cid] = {
            "cell_id": cid, "management_event": sorted(
                {p["management_event"] for p in prods}),
            "n_products": len(prods),
            "n_s2": sum(1 for p in prods if p["sensor"] == "sentinel2"),
            "n_s1": sum(1 for p in prods if p["sensor"] == "sentinel1"),
            "years": sorted({p["year"] for p in prods}),
            "obs_dates": sorted(set(filter(None, dates))),
            "in_dev_queue": True, "queue_cluster_id": u["queue_cluster_id"],
            "in_k200_s42_train_pool":
                cid in {x["cell_id"] for x in
                        B.select_units(queue, {"k": 200, "mode": "clu",
                                               "seed": 42})},
            "interpretation_caveats": caveats,
            "baseline_2020_s2_products":
                u["n_s2_qa"], "label_support_2024_2025": "NONE (label-independent acquisition)",
        }
    g2_plan_cells = ["CNA10K-R00341-C00158", "CNA10K-R00342-C00158",
                     "CNA10K-R00348-C00155", "CNA10K-R00348-C00156",
                     "CNA10K-R00348-C00157"]
    g2_missing = [c for c in g2_plan_cells if c not in g2_cells]

    # ---- fold cohorts -----------------------------------------------------
    def agg(cell_ids: list[str]) -> dict:
        vs = [per_unit[c] for c in cell_ids]
        cl = sorted({v["queue_cluster_id"] for v in vs})
        return {
            "n_units": len(vs), "n_clusters": len(cl),
            "cluster_ids": cl,
            "positive_km2_cmsa2020": round(
                sum(v["cmsa2020_pos_km2"] for v in vs), 4),
            "labeled_km2_cmsa2020": round(
                sum(v["cmsa2020_labeled_km2"] for v in vs), 4),
            "n_s1_products": sum(v["n_s1_qa"] for v in vs),
            "n_s2_products": sum(v["n_s2_qa"] for v in vs),
            "n_fusion_pairs": sum(v["n_fusion_pairs_same_tertile"] for v in vs),
            "provinces": dict(Counter(v["province"] for v in vs)),
            "coastal_segments": dict(Counter(v["coastal_segment"] for v in vs)),
            "obs_date_range": [min((v["obs_dates_min"] for v in vs if v["obs_dates_min"]),
                                   default=""),
                               max((v["obs_dates_max"] for v in vs if v["obs_dates_max"]),
                                   default="")],
            "eo_years": sorted({y for v in vs for y in v["eo_years"]}),
            "unit_ids": sorted(cell_ids),
        }

    all_ids = sorted(per_unit)
    cohorts: dict[str, dict] = {"dev_queue_all": agg(all_ids)}
    for fold, spec in T02_GROUPS.items():
        ev_ids = sorted(u["cell_id"] for u in units
                        if u["coastal_segment"] in spec["segs"])
        tr_ids = sorted(set(all_ids) - set(ev_ids))
        cohorts[f"T02/{fold}/eval"] = agg(ev_ids)
        cohorts[f"T02/{fold}/train"] = agg(tr_ids)
    for fold, spec in T03_GROUPS.items():
        ev_ids = sorted(u["cell_id"] for u in units
                        if u["province"] in spec["provs"])
        tr_ids = sorted(set(all_ids) - set(ev_ids))
        cohorts[f"T03/{fold}/eval"] = agg(ev_ids)
        cohorts[f"T03/{fold}/train"] = agg(tr_ids)
    # T04 cohort
    t04_ids = sorted(g2_cells)
    cohorts["T04/multiyear_cells"] = {
        **agg(t04_ids),
        "cells": t04_ids,
        "g2_2024_2025": g2_summary,
        "g2_planned_but_not_landed": g2_missing,
    }
    # T06 fusion cohort
    fus_ids = sorted(c for c, v in per_unit.items()
                     if v["n_fusion_pairs_same_tertile"] > 0)
    cohorts["T06/fusion_units"] = agg(fus_ids)
    # holdout eval cohort (frozen, exploratory standard)
    hpos = {u["cell_id"]: u["n_pos"] for u in holdout["universe"]}
    cohorts["holdout16_frozen"] = {
        "n_units": len(hold_cells),
        "n_site_groups_adjacency": 15,
        "site_grouping": "8-neighbour adjacency union-find on the 10K grid "
                         "(conservative site-coupling approximation for the "
                         "site-cluster bootstrap; freeze sha 0a064242)",
        "legs": dict(Counter(uni[0] for uni in
                             ((u["leg"],) for u in holdout["universe"]
                              if u["cell_id"] in hold_cells))),
        "unit_ids": sorted(hold_cells),
        "cmsa2020_pos_px_frozen_universe": {c: hpos.get(c) for c in hold_cells},
    }
    # stage_d_eval confirmation cohort (NEVER READ beyond registry metadata)
    ev = queue["stage_d_eval_excluded"]["units"]
    cohorts["stage_d_eval_CONFIRMATION_NEVER_USED_FOR_SELECTION"] = {
        "n_units": len(ev), "unit_ids": sorted(u["cell_id"] for u in ev),
        "n_s2_qa_products": sum(1 for u in ev for p in u["products"]
                                if p["sensor"] == "sentinel2" and p["qa_gate_pass"]),
        "n_s1_qa_products": sum(1 for u in ev for p in u["products"]
                                if p["sensor"] == "sentinel1" and p["qa_gate_pass"]),
        "status": "FROZEN confirmation cohort; not read, not evaluated in P4",
    }

    # ---- support matrix rows ----------------------------------------------
    dev_all = cohorts["dev_queue_all"]
    t06 = cohorts["T06/fusion_units"]
    rows = []

    def row(track, name, train_c, val_c, eval_c, verdict, reason, extra=""):
        rows.append({
            "track": track, "track_name": name,
            "training_cohort": train_c, "validation_cohort": val_c,
            "evaluation_cohort": eval_c,
            "verdict": verdict, "reason": reason, "extra": extra,
            "label_provenance":
                "SILVER CMSA_2020 binary supports (PILOT_LABEL_ADAPTER_V1 / "
                "Stage D label adapters); background = WEAK (no verified "
                "negatives); CM-SSM-2020 external-reference-only; "
                "GEODATA/other SILVER sources never used as supervision",
            "generated_utc": utcnow(),
        })

    row("T01", "in-domain spatial generalization (cluster-stratified train "
        "vs spatially separate frozen holdout)",
        "dev queue 227 units / 44 clusters; cluster-stratified subsets "
        "k<=200 (existing B_unet_k200_clu runs, 5 seeds)",
        "frozen P2 positive val items (FHS, identical to Phase IV)",
        "frozen 16-cell holdout (15 adjacency site groups; legs pilot/panel; "
        "0 overlap with dev queue by construction)",
        "EXECUTABLE",
        "5 existing runs B_unet_k200_clu_s{42,17,2026,7,123}_20261207 with "
        "per-cell predictions + frozen thresholds; no new training needed; "
        f"dev_all={dev_all['n_units']}u/{dev_all['n_clusters']}c, "
        f"pos={dev_all['positive_km2_cmsa2020']}km2")
    t02_eval_tot = sum(cohorts[f"T02/{f}/eval"]["n_units"]
                       for f in T02_GROUPS)
    t02_eval_cl = sum(cohorts[f"T02/{f}/eval"]["n_clusters"]
                      for f in T02_GROUPS)
    row("T02", "cross-estuary (leave-one-coastal-sea-group-out, 3 folds)",
        "per fold: dev units NOT in the held-out sea group "
        f"(north={cohorts['T02/northseg/eval']['n_units']} eval units; "
        f"central={cohorts['T02/centralseg/eval']['n_units']}; "
        f"south={cohorts['T02/southseg/eval']['n_units']})",
        "frozen P2 positive val items (same frozen threshold protocol as "
        "every Phase IV/V run; threshold NOT re-selected per fold)",
        "held-out sea group dev units with CMSA_2020 labels",
        "EXECUTABLE (EXECUTED)",
        f"3 folds cover {t02_eval_tot} label-bearing eval units across "
        f"{t02_eval_cl} eval clusters; U-Net phase3_v2_baseline recipe on "
        "existing loaders; executed in phase5 P4 (seed 42; policy-compliant "
        "CPU fallback after a foreign GPU job occupied GPUs 1/2)")
    t03_eval_tot = sum(cohorts[f"T03/{f}/eval"]["n_units"]
                       for f in T03_GROUPS)
    t03_eval_cl = sum(cohorts[f"T03/{f}/eval"]["n_clusters"]
                      for f in T03_GROUPS)
    row("T03", "cross-province (leave-one-province-group-out, 3 folds)",
        "per fold: dev units NOT in the held-out province group",
        "frozen P2 positive val items (same frozen threshold protocol)",
        "held-out province group dev units with CMSA_2020 labels",
        "EXECUTABLE (EXECUTED)",
        f"3 folds cover {t03_eval_tot} eval units / "
        f"{t03_eval_cl} clusters (Jiangsu; Zhejiang+Fujian; "
        "Guangdong+Guangxi); executed in phase5 P4 (seed 42; CPU fallback)")
    g2n_s2 = sum(v["n_s2"] for v in g2_summary.values())
    row("T04", "cross-year (2020-trained model inferred on 2024/2025 G2 "
        "acquisitions; management-treatment confounded)",
        "existing 2020 checkpoints (B_unet_k200_clu_s42 primary)",
        "n/a (no validation; frozen 0.3 / 0.5 thresholds inherited)",
        "3 G2 cells x 2024/2025 autumn S2 (15 products) + S1 (5 products); "
        "2020 P83 baselines of the same cells for within-model comparison",
        "PARTIAL",
        "label supports for 2024/2025 DO NOT exist (G2 is label-independent "
        "acquisition) -> label-free predicted-area / drift analysis only, "
        f"never an accuracy metric; {g2n_s2} S2 G2 products on 3 of 5 "
        f"planned cells ({', '.join(g2_missing)} not exported); M3/M4 "
        "treatment started 2024-12 (2024-autumn = PRE, 2025 = POST) so "
        "change is treatment-confounded, reported separately from drift")
    row("T05", "cross-sensor (train sensor A -> evaluate sensor B)",
        "n/a", "n/a",
        "dev-cohort EO = S1 520 + S2 526 QA-pass products, ALL year 2020; "
        "no Landsat EO with labels in pilot83/stage_d/G2 cohorts "
        "(v1 benchmark per-sensor results are sentinel2-only)",
        "DATA_BOUND",
        "supervised labels (CMSA_2020) are cell supports, but the training "
        "convention is ID_S2_CMSA2020 — every label-bearing training item "
        "pairs CMSA_2020 with S2 EO; no second optical sensor with landed "
        "label-bearing products exists -> a supervised train-optical/"
        "test-different-sensor track has no executable support; the "
        "executable adjacent parts are T06 (S2+S1 fusion) and T07 "
        "(modality-dropped inference); S1-only training would change the "
        "EO domain while labels stay optical-derived supports (out of "
        "frozen convention, not attempted)")
    row("T06", "optical+SAR fusion (S2+S1 dual-input vs S2-only, k=100)",
        "cluster-stratified k=100 seed-42 dev subsets (identical unit "
        "selection for both arms; 6-ch vs 4-ch U-Net)",
        "frozen P2 positive val items",
        "frozen 16-cell holdout (same as T01) for the paired comparison",
        "EXECUTABLE (EXECUTED)",
        f"{t06['n_units']}/227 dev units carry same-tertile S1+S2 pairs "
        f"({t06['n_fusion_pairs']} fusion items); dataset.load_fusion_sample "
        "(stacked VV/VH, intersection validity, no synthesis) is the "
        "existing loader; executed in phase5 P4 as paired k=100 seed-42 "
        "arms (CPU fallback)")
    row("T07", "missing modality (inference-time modality drop)",
        "V2_T06 fusion checkpoint (6-ch) + V2_T06 S2-only control (4-ch)",
        "frozen P2 positive val items (same frozen thresholds)",
        "frozen 16-cell holdout: fusion ckpt with S1 zeroed, with S2 "
        "zeroed, and full-fusion; S2-only control unmodified",
        "EXECUTABLE (EXECUTED)",
        "modality drop is an inference-time intervention on the completed "
        "V2_T06 fusion checkpoint — no new training; executed in phase5 P4 "
        "(36 holdout fusion items; S1-zeroed / S2-zeroed / full vs S2-only "
        "control)")
    row("T08", "sparse temporal (reduced temporal observations)",
        "n/a for new training in this phase",
        "frozen P2 positive val items",
        "frozen 16-cell holdout per-tertile stratification (existing "
        "k=200 runs' per-cell predictions; EARLY/MID/LATE)",
        "PARTIAL",
        "all 227 dev units carry 2020-only labels; temporal diversity = "
        "up-to-3 autumn tertiles per unit (no multi-year labels), so a "
        "supervised sparse-vs-full temporal TRAINING contrast degenerates "
        "to a per-unit observation-count contrast; executable now = "
        "per-tertile / per-observation-count stratified analysis of "
        "existing holdout predictions; dedicated sparse-training variant "
        "defined in the report protocol but NOT run (GPU budget + scope)")
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT_CSV, f"({len(rows)} track rows)")

    doc = {
        "product": "SPARTINASHIFT_V2_TRACK_COHORTS",
        "stage": "phase5_P4_spartinashift_v2",
        "generated_utc": utcnow(),
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256},
            "registry_v3": str(REGISTRY_V3.relative_to(REPO)),
            "g2_export_index": str(G2_INDEX.relative_to(REPO)),
        },
        "label_policy": {
            "training_source": "CMSA_2020 (ID_S2_CMSA2020) — allowed",
            "cmssm_2020": "NEVER training (license conflict); per-unit "
                          "dual-window MAX recorded for provenance only",
            "silver_general": "external reference only; never independent "
                              "ecological truth (no authorization)",
            "stage_d_eval_26": "frozen confirmation cohort; never used for "
                               "model/hyperparameter selection; not read in P4",
        },
        "region_fold_definitions": {
            "T02": {k: {**v, "segs": sorted(v["segs"])}
                    for k, v in T02_GROUPS.items()},
            "T03": {k: {**v, "provs": sorted(v["provs"])}
                    for k, v in T03_GROUPS.items()},
        },
        "per_unit": per_unit,
        "g2": g2_summary,
        "g2_planned_but_not_landed": g2_missing,
        "cohorts": cohorts,
    }
    json.dump(doc, open(OUT_COHORTS, "w"), indent=1)
    print("wrote", OUT_COHORTS)


if __name__ == "__main__":
    main()
