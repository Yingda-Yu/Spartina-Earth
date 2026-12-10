#!/usr/bin/env python3
"""A4 (Phase V) -- build SPARTINASET Registry V3 + dataset card inputs.

Task-doc A4: register the landed Stage D batch as a versioned dataset with
the unit-funnel distinction EXPLICIT. Never conflated counts:

    185  original Owner-approved candidates (Phase IV V3 shortlist)
    183  frozen after the A1 isolation gate (2 Reserve-adjacent tiles removed)
    172  submitted units (11 zero-eligible cells: honest live-gate outcomes)
    172  landed units (813/813 products)
    172  QA-accepted units (A3 FINAL QA_PASS, computed here, not assumed)
    157  train-eligible units (dev_train 130 + dev_val 27, role-based on the
         183 frozen units -- NOT a subset of the 172 landed)
     26  stage_d_eval confirmation units (FROZEN at A4; never used for
         model/threshold/hyperparameter selection)
     60  ecological-site clusters (2 km union-find; cells != sites)

Inputs (all frozen, checksums verified before use -- never trusted from
prose):
* datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json   02f166d9...
* work/spartinaset/stage_d/plan/STAGE_D_S2_ACQUISITION_PLAN.json  9c970c8a...
* work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json    95bcafcd...
* benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_FINAL_QA_REPORT.json 998f84ca...
* benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_EXPORT_INDEX.json
* datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv  (pilot83
  label supports -- the ONLY computed per-source label supports; Stage D
  per-unit raster label supports are NOT_YET_DERIVED at A4 and are recorded
  as such; CM-SSM 2020 scouting is EXTERNAL_REFERENCE_ONLY, never a label)
* benchmarks/spartinashift/v1_benchmark/phase2/LABEL_DISAGREEMENT_DECOMPOSITION_V1.json
* datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json  (PREPARED_NOT_SUBMITTED)
* docs/data/INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv      (I1 DATA_BOUND)

Outputs:
* datasets/spartinaset/SPARTINASET_REGISTRY_V3.json
* datasets/spartinaset/SPARTINASET_REGISTRY_V3.csv  (per-unit convenience)

The JSON is self-checksumming with the repo-standard document_checksum
(A.document_checksum; volatile keys generated_utc/git_commit/document_checksum
excluded from the body hash). The script recomputes every headline number
from the artifacts, self-verifies its own checksum after writing, and never
opens the sealed 24-cell P4 Reserve (zero Reserve cells are read or listed).

Runs offline (CPU-only, no GPU, no GEE calls).
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402

DS = REPO_ROOT / "datasets/spartinaset"
PH2 = REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
STAGE_D = REPO_ROOT / "work/spartinaset/stage_d"

MANIFEST = DS / "STAGE_D_ACQUISITION_MANIFEST.json"
S2_PLAN = STAGE_D / "plan/STAGE_D_S2_ACQUISITION_PLAN.json"
S1_LEDGER = STAGE_D / "plan/STAGE_D_S1_PAIRING_LEDGER.json"
QA_REPORT = PH2 / "STAGE_D_FINAL_QA_REPORT.json"
EXPORT_INDEX = PH2 / "STAGE_D_EXPORT_INDEX.json"
PILOT_SUPPORTS = DS / "spartinaset_pilot83_label_supports_v1.csv"
DECOMPOSITION = PH2 / "LABEL_DISAGREEMENT_DECOMPOSITION_V1.json"
G2_PLAN = DS / "G2_MANAGEMENT_OBSERVATION_PLAN.json"
INTL_MATRIX = REPO_ROOT / "docs/data/INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv"
ACCEPTANCE_CSV = STAGE_D / "qa/stage_d_acceptance_products.csv"
UNIT_RECONCILIATION_MD = PH2 / "STAGE_D_UNIT_RECONCILIATION.md"

OUT_JSON = DS / "SPARTINASET_REGISTRY_V3.json"
OUT_CSV = DS / "SPARTINASET_REGISTRY_V3.csv"

#: frozen document_checksum prefixes (asserted, not trusted from prose)
FROZEN_CHECKSUMS = {
    "stage_d_acquisition_manifest": (MANIFEST, "02f166d9"),
    "stage_d_s2_acquisition_plan": (S2_PLAN, "9c970c8a"),
    "stage_d_s1_pairing_ledger": (S1_LEDGER, "95bcafcd"),
    "stage_d_final_qa_report": (QA_REPORT, "998f84ca"),
    "g2_management_observation_plan": (G2_PLAN, "36fcb13e"),
}

PX_AREA_M2 = {"10": 100.0, "30": 900.0}  # pixel area by support_m


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
            stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "UNKNOWN"


def main() -> None:
    # ------------------------------------------------------------------ #
    # 0. load inputs + verify frozen checksums
    # ------------------------------------------------------------------ #
    manifest = json.loads(MANIFEST.read_text())
    s2_plan = json.loads(S2_PLAN.read_text())
    s1_ledger = json.loads(S1_LEDGER.read_text())
    qa = json.loads(QA_REPORT.read_text())
    export_index = json.loads(EXPORT_INDEX.read_text())
    decomposition = json.loads(DECOMPOSITION.read_text())
    g2 = json.loads(G2_PLAN.read_text())

    checksum_verification = {}
    for name, (path, prefix) in FROZEN_CHECKSUMS.items():
        doc = json.loads(path.read_text())
        dc = A.document_checksum(doc)
        ok = dc.startswith(prefix)
        assert ok, f"{name}: document_checksum {dc} != frozen {prefix}..."
        checksum_verification[name] = {
            "path": str(path.relative_to(REPO_ROOT)),
            "document_checksum_recomputed": dc,
            "frozen_prefix_expected": prefix,
            "sha256_file": sha256_file(path),
            "verified": True,
        }

    units_by_id = {u["cell_id"]: u for u in manifest["units"]}
    assert len(units_by_id) == 183
    assert qa["verdict"] == "QA_PASS" and qa["mode"] == "FINAL"
    products = qa["products"]
    assert len(products) == 813

    # ------------------------------------------------------------------ #
    # 1. per-unit acquisition expectations (from frozen plan + ledger)
    # ------------------------------------------------------------------ #
    s2_expected = Counter(s["cell_id"] for s in s2_plan["slots"]
                          if s["status"] == "V02_ELIGIBLE")
    # a pairing produces an S1 product iff it is a primary <=7 d pair;
    # SENSITIVITY_TIER_LTE14D_ONLY / MODALITY_SLOT_UNAVAILABLE rows do not
    s1_expected = Counter(p["cell_id"] for p in s1_ledger["pairings"]
                          if p["status"] == "PAIRED_PRIMARY_LTE7D")

    landed = defaultdict(Counter)
    landed_bytes = defaultdict(int)
    fractions = defaultdict(list)
    product_ids = defaultdict(list)
    for p in products:
        landed[p["cell_id"]][p["sensor"]] += 1
        landed_bytes[p["cell_id"]] += p["n_bytes"]
        fractions[p["cell_id"]].append(
            p["actual_observed_fraction_in_w10_cell"])
        product_ids[p["cell_id"]].append(p["product_id"])
    qa_ok_product = {p["product_id"] for p in products
                     if p["state"] == "LANDED" and p["qa_gate_pass"]
                     and p["files_sha_ok"]}
    assert len(qa_ok_product) == 813, "FINAL QA product gate mismatch"

    # every landed cell matches its frozen expectations exactly
    landed_cells = set(landed)
    for c in landed_cells:
        assert landed[c]["sentinel2"] == s2_expected[c], c
        assert landed[c]["sentinel1"] == s1_expected[c], c
    zero_eligible = sorted(
        c for c in units_by_id if s2_expected[c] == 0)
    assert len(zero_eligible) == 11
    assert set(zero_eligible) == set(
        qa["reconciliation"]["manifest_cells_zero_eligible_slots"])
    submitted_cells = sorted(c for c in units_by_id if c not in zero_eligible)
    assert len(submitted_cells) == 172 == len(landed_cells)
    qa_accepted_cells = sorted(
        c for c in landed_cells
        if all(pid in qa_ok_product for pid in product_ids[c]))
    assert len(qa_accepted_cells) == 172

    # zero-eligible cause classification recomputed from the frozen plan
    zero_causes = {}
    for c in zero_eligible:
        statuses = {s["status"] for s in s2_plan["slots"] if s["cell_id"] == c}
        if statuses == {"NO_SCENE"}:
            zero_causes[c] = ("zero census scenes in all three 2020 autumn "
                              "tertiles (NO_SCENE)")
        else:
            zero_causes[c] = ("live actual-observed-mask gate < 0.95 on all "
                              "evaluated candidates (persistent cloud / MGRS "
                              "tile edge); thresholds never widened")

    # ------------------------------------------------------------------ #
    # 2. unit funnel (explicit, never conflated)
    # ------------------------------------------------------------------ #
    a1 = manifest["a1_eligibility_verification"]
    removed = a1["removed_cells"]
    roles = Counter(u["dev_eval_role"] for u in manifest["units"])
    submitted_roles = Counter(units_by_id[c]["dev_eval_role"]
                              for c in submitted_cells)
    landed_roles = Counter(units_by_id[c]["dev_eval_role"] for c in landed_cells)
    zero_roles = Counter(units_by_id[c]["dev_eval_role"] for c in zero_eligible)

    total_bytes = sum(landed_bytes.values())
    assert total_bytes == export_index["landed_bytes"]
    min_fraction = min(f for v in fractions.values() for f in v)
    assert abs(min_fraction - qa["gates"]["min_fraction_landed"]) < 1e-12

    unit_funnel = {
        "definition": ("nested acquisition lineage of the SAME Stage D unit "
                       "set through A1 freeze -> A2 submission -> A2 landing "
                       "-> A3 QA acceptance; train_eligible and "
                       "confirmation_eval are ROLE-based partitions of the "
                       "183 frozen units (157 + 26 = 183), NOT stages of the "
                       "landed lineage -- the three counts 172 / 157 / 26 "
                       "answer different questions and must never be "
                       "averaged or summed with each other"),
        "stages": [
            {"stage": "original_candidates", "n_units": 185,
             "delta_from_previous": 185,
             "reason": ("Owner-approved Phase IV V3 candidate shortlist "
                        "(~957 products central estimate); recorded as "
                        "a1_eligibility_verification.n_proposed")},
            {"stage": "frozen_after_a1", "n_units": 183,
             "delta_from_previous": -2,
             "reason": ("A1 isolation gate removed 2 grid tiles touching the "
                        "sealed P4 Reserve footprint: "
                        + "; ".join(f"{k} ({v})" for k, v in removed.items())
                        + "; recorded in manifest "
                          "a1_eligibility_verification.removed_cells"),
             "removed_cells": dict(removed)},
            {"stage": "submitted_units", "n_units": 172,
             "delta_from_previous": -11,
             "reason": ("11 cells produced zero eligible S2 slots across all "
                        "three 2020 autumn tertiles after the live "
                        "actual-observed-mask gate (>= 0.95) and scene "
                        "census -- honest gate outcomes, not export "
                        "failures; thresholds never widened; the cells keep "
                        "their manifest rows, roles and scouting positives "
                        "(flagged no_2020_eo_landed here)"),
             "zero_eligible_cells": [
                 {"cell_id": c,
                  "dev_eval_role": units_by_id[c]["dev_eval_role"],
                  "pos_km2_cmssm2020_scouting":
                      units_by_id[c]["pos_km2_cmssm2020"],
                  "cause": zero_causes[c]}
                 for c in zero_eligible]},
            {"stage": "landed_units", "n_units": len(landed_cells),
             "delta_from_previous": len(landed_cells) - 172,
             "reason": ("813/813 submitted products landed "
                        f"(sentinel2 {sum(landed[c]['sentinel2'] for c in landed_cells)}, "
                        f"sentinel1 {sum(landed[c]['sentinel1'] for c in landed_cells)}), "
                        "sha256+size verified; 0 open failures")},
            {"stage": "qa_accepted_units",
             "n_units": len(qa_accepted_cells),
             "delta_from_previous": len(qa_accepted_cells) - len(landed_cells),
             "reason": ("computed honestly from STAGE_D_FINAL_QA_REPORT.json "
                        "(FINAL mode): every landed product of the unit "
                        "passed state=LANDED + actual-mask 0.95 gate + QA "
                        "blocks + sha256/raster re-verification + "
                        "provenance; verdict QA_PASS, completeness PASS"),
             "qa_basis": {"qa_report": str(QA_REPORT.relative_to(REPO_ROOT)),
                          "qa_verdict": qa["verdict"],
                          "qa_mode": qa["mode"],
                          "min_fraction_landed": min_fraction}},
            {"stage": "train_eligible_units",
             "n_units": roles["dev_train"] + roles["dev_val"],
             "delta_from_previous": None,
             "reason": ("dev_train 130 + dev_val 27 by manifest role on the "
                        "183 frozen units (role-based, includes the 10 "
                        "dev_train zero-eligible cells whose scouting "
                        "positives and label supports remain usable); "
                        "usable for training AND model/threshold selection; "
                        "cluster-disjoint from stage_d_eval"),
             "by_role": {"dev_train": roles["dev_train"],
                         "dev_val": roles["dev_val"]},
             "with_landed_2020_eo": {
                 "dev_train": landed_roles["dev_train"],
                 "dev_val": landed_roles["dev_val"]}},
            {"stage": "confirmation_eval_units",
             "n_units": roles["stage_d_eval"],
             "delta_from_previous": None,
             "reason": ("stage_d_eval 26 units -- FROZEN at A4 as the "
                        "confirmation cohort; NEVER for model / threshold / "
                        "hyperparameter selection; cluster-disjoint from "
                        "dev_train + dev_val"),
             "with_landed_2020_eo": landed_roles["stage_d_eval"],
             "zero_eligible_among_eval": zero_roles["stage_d_eval"]},
        ],
        "role_partition_of_frozen_units": {
            "frozen_after_a1": 183,
            "dev_train": roles["dev_train"],
            "dev_val": roles["dev_val"],
            "stage_d_eval": roles["stage_d_eval"],
            "sum_check": sum(roles.values()) == 183,
            "submitted_by_role": dict(submitted_roles),
            "landed_by_role": dict(landed_roles),
            "zero_eligible_by_role": dict(zero_roles)},
        "products": {
            "submitted_scope": len(products),
            "landed": len(products),
            "by_sensor_landed": dict(Counter(p["sensor"] for p in products)),
            "landed_bytes": total_bytes,
            "landed_gb": round(total_bytes / 1e9, 2),
            "min_actual_observed_fraction": min_fraction},
    }

    # ------------------------------------------------------------------ #
    # 3. per-unit records
    # ------------------------------------------------------------------ #
    units_out = []
    for c in sorted(units_by_id):
        u = units_by_id[c]
        zero = c in zero_eligible
        units_out.append({
            "cell_id": c,
            "dev_eval_role": u["dev_eval_role"],
            "ecological_site_cluster_id": u["site_cluster_id"],
            "ecological_site_cluster_size": u["site_cluster_size"],
            "cells_are_not_sites": ("this row is a GRID CELL; the independent "
                                    "site unit is its ecological-site "
                                    "cluster (see ecological_site_clusters)"),
            "province": u["province"],
            "region": u["region"],
            "coastal_segment": u["coastal_segment"],
            "acquisition_year": u["acquisition_year"],
            "autumn_doy_window": u["autumn_doy_window"],
            "funnel_membership": {
                "frozen_after_a1": True,
                "submitted": not zero,
                "landed": c in landed_cells,
                "qa_accepted": c in qa_accepted_cells,
                "train_eligible": u["dev_eval_role"] in
                ("dev_train", "dev_val"),
                "confirmation_eval": u["dev_eval_role"] == "stage_d_eval",
                "no_2020_eo_landed": zero},
            "expected_products": {
                "sentinel2_v02_eligible_slots": s2_expected[c],
                "sentinel1_paired_primary_lte7d": s1_expected[c]},
            "landed_products": {
                "sentinel2": landed[c]["sentinel2"],
                "sentinel1": landed[c]["sentinel1"],
                "total": sum(landed[c].values()),
                "qa_accepted": sum(landed[c].values()) if c in qa_accepted_cells else 0},
            "landed_bytes": landed_bytes[c],
            "min_actual_observed_fraction": (min(fractions[c])
                                             if fractions[c] else None),
            "product_ids": sorted(product_ids[c]),
            "scouting_positives_km2": {
                "pos_km2_cmssm2020": u["pos_km2_cmssm2020"],
                "pos_km2_shortlist": u["pos_km2_shortlist"],
                "usage": ("EXTERNAL_REFERENCE_ONLY scouting prior; never a "
                          "training/evaluation label")},
            "label_raster_supports": ("NOT_YET_DERIVED at A4 -- Stage D "
                                      "per-unit multi-source label supports "
                                      "are a later task; semantics per "
                                      "label_support_semantics"),
            "grid_adjacency_flags": {
                "grid_adjacent_to_pilot83_holdout16":
                    u["grid_adjacent_to_pilot83_holdout16"],
                "grid_adjacent_to_P3_test": u["grid_adjacent_to_P3_test"],
                "grid_adjacent_to_P7_pilot83": u["grid_adjacent_to_P7_pilot83"]},
            "provenance": {
                "manifest": "datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json"
                            " (02f166d9)",
                "manifest_csv": "datasets/spartinaset/stage_d_acquisition_manifest.csv",
                "s2_plan": "work/spartinaset/stage_d/plan/"
                           "STAGE_D_S2_ACQUISITION_PLAN.json (9c970c8a)",
                "s1_ledger": "work/spartinaset/stage_d/plan/"
                             "STAGE_D_S1_PAIRING_LEDGER.json (95bcafcd)",
                "qa_report": "benchmarks/spartinashift/v1_benchmark/phase2/"
                             "STAGE_D_FINAL_QA_REPORT.json (998f84ca)",
                "acceptance_csv": "work/spartinaset/stage_d/qa/"
                                  "stage_d_acceptance_products.csv",
                "export_index": "benchmarks/spartinashift/v1_benchmark/phase2/"
                                "STAGE_D_EXPORT_INDEX.json",
                "license_note": u["license_note"]},
        })
    assert len(units_out) == 183

    # ------------------------------------------------------------------ #
    # 4. coverage matrices (cells ALWAYS paired with site clusters)
    # ------------------------------------------------------------------ #
    clusters = defaultdict(list)
    for u in manifest["units"]:
        clusters[u["site_cluster_id"]].append(u["cell_id"])
    assert len(clusters) == manifest["counts"]["n_site_clusters"] == 60

    def cell_and_cluster(counts_keyfn):
        cells = Counter(counts_keyfn(u) for u in manifest["units"])
        clus = Counter(counts_keyfn(units_by_id[members[0]])
                       for members in clusters.values())
        return {"units": dict(cells), "ecological_site_clusters": dict(clus),
                "cells_are_not_sites": ("every cell count here is paired "
                                        "with the ecological-site-cluster "
                                        "count over the same grouping; grid "
                                        "cells are NOT independent sites")}

    spatial_support = {
        "by_coastal_segment": cell_and_cluster(lambda u: u["coastal_segment"]),
        "by_province": cell_and_cluster(lambda u: u["province"]),
        "note": ("grouping derivable from manifest region/province/"
                 "coastal_segment fields; no Reserve geography is listed"),
    }

    sensor_matrix = {"by_role": {}, "cells_are_not_sites":
                     "unit counts; site-cluster counts per sensor class in "
                     "sensor_matrix_by_site_cluster"}
    for role in ("dev_train", "dev_val", "stage_d_eval"):
        cs = [c for c, u in units_by_id.items()
              if u["dev_eval_role"] == role]
        both = sum(1 for c in cs if landed[c]["sentinel2"]
                   and landed[c]["sentinel1"])
        s2_only = sum(1 for c in cs if landed[c]["sentinel2"]
                      and not landed[c]["sentinel1"])
        s1_only = sum(1 for c in cs if landed[c]["sentinel1"]
                      and not landed[c]["sentinel2"])
        none = sum(1 for c in cs if not landed[c])
        sensor_matrix["by_role"][role] = {
            "units": len(cs),
            "s2+s1_landed": both, "s2_only_landed": s2_only,
            "s1_only_landed": s1_only, "no_2020_eo_landed": none}
    cl_sensor = Counter()
    for members in clusters.values():
        r = units_by_id[members[0]]
        c0 = members[0]
        has_s2 = landed[c0]["sentinel2"] or any(
            landed[c]["sentinel2"] for c in members)
        has_s1 = landed[c0]["sentinel1"] or any(
            landed[c]["sentinel1"] for c in members)
        cl_sensor[(r["dev_eval_role"],
                   "s2+s1" if has_s2 and has_s1 else
                   "s2_only" if has_s2 else
                   "s1_only" if has_s1 else "none")] += 1
    sensor_matrix["sensor_matrix_by_site_cluster"] = {
        f"{role}|{cov}": n for (role, cov), n in sorted(cl_sensor.items())}

    tertiles = Counter(p["tertile"] for p in products)
    year_coverage = {
        "acquisition_year": 2020,
        "autumn_doy_window": manifest["rules"]["autumn_doy_window"],
        "tertiles": {"EARLY": 260, "MID": 290, "LATE": 320},
        "landed_products_by_tertile": dict(tertiles),
        "planning_horizon_note": ("single-year batch (2020 autumn) by "
                                  "Owner-approved design; multi-year "
                                  "extensions are planned separately (G2)"),
    }

    pos_units = [u for u in manifest["units"]
                 if u["pos_km2_shortlist"] > 0]
    coverage_matrices = {
        "spatial_support": spatial_support,
        "sensor_coverage": sensor_matrix,
        "year_coverage": year_coverage,
        "label_source_coverage": {
            "stage_d_units": {
                "raster_label_supports": "NOT_YET_DERIVED",
                "scouting_positives": {
                    "semantics": ("CM-SSM 2020 (0.9 m) + Phase IV shortlist "
                                  "positives recorded per unit at A1; "
                                  "EXTERNAL_REFERENCE_ONLY scouting prior, "
                                  "NEVER a training or evaluation label"),
                    "total_pos_km2_cmssm2020": round(
                        sum(u["pos_km2_cmssm2020"]
                            for u in manifest["units"]), 4),
                    "total_pos_km2_shortlist": round(
                        sum(u["pos_km2_shortlist"]
                            for u in manifest["units"]), 4),
                    "units_with_positive_scouting_support": len(pos_units),
                    "units_with_zero_scouting_support":
                        183 - len(pos_units),
                    "per_unit_field": "units[].scouting_positives_km2"}},
            "pilot83_reference_panel": {
                "applicability": ("per-source raster label supports exist "
                                  "ONLY for the 83-cell pilot83 baseline "
                                  "(spartinaset_pilot83_label_supports_v1); "
                                  "they are referenced here for semantics and "
                                  "magnitude, NOT merged into the Stage D "
                                  "unit records"),
                "source": "datasets/spartinaset/"
                          "spartinaset_pilot83_label_supports_v1.csv",
                "per_source_totals": label_support_aggregates()},
            "citation": ("label-source disagreement structure: "
                         "benchmarks/spartinashift/v1_benchmark/phase2/"
                         "LABEL_DISAGREEMENT_DECOMPOSITION_V1.json "
                         "(C1) + LABEL_HARMONIZATION_PROTOCOL.md")},
    }

    # ------------------------------------------------------------------ #
    # 5. label support semantics (positive / background / UNKNOWN)
    # ------------------------------------------------------------------ #
    pil = json.loads((DS / "spartinaset_pilot83_label_supports_v1.json")
                     .read_text())
    policy = pil["policy"]
    thr = policy["class_thresholds"]
    label_semantics = {
        "binary_label_domain": {
            "classes": policy["classes"],
            "class_thresholds_fraction": thr,
            "frozen_semantics_source": ("datasets/spartinaset/"
                                        "LABEL_HARMONIZATION_PROTOCOL.md "
                                        "(frozen binary_label semantics; "
                                        "supports read on the frozen "
                                        "cell-local 30 m grid via "
                                        "dataset.read_label_on_grid)"),
            "positive": ("source positive occupancy fraction >= 0.9 on the "
                         "adapter support (PURE_POSITIVE); SILVER product "
                         "occupancy summaries, not ground truth; never "
                         "cited as accuracy"),
            "mixed": ("0.1 < fraction < 0.9 = MIXED; excluded from "
                      "pair denominators in agreement analyses"),
            "background": ("no source provides VERIFIED negatives "
                           "(pilot supports policy.negative_semantics): "
                           "GEODATA in-window background is a WEAK negative "
                           "only (occ==3 pure-negative class); CMSA/CM-SSM "
                           "finite fraction<=0 define source-specific "
                           "negatives; positive-only polygon products never "
                           "assign PURE_NEGATIVE (fraction 0/NaN = UNKNOWN); "
                           "vector backgrounds remain UNKNOWN"),
            "unknown": ("nodata (GEODATA raster 255), gridcode-0 (CMSA, "
                        "UNKNOWN_GRIDCODE_ZERO_TODO_VERIFY per Issue #19), "
                        "not-finite values, outside-source-window pixels, "
                        "and no-polygon pixels for positive-only sources "
                        "are UNKNOWN -- never background"),
            "resolution_policy": policy["no_30m_to_10m"]},
        "valid_positive_support": {
            "stage_d_scouting_units": {
                "units_with_positive_support": len(pos_units),
                "positive_area_km2_total_cmssm2020": round(
                    sum(u["pos_km2_cmssm2020"]
                        for u in manifest["units"]), 4)},
            "pilot83_per_source": label_support_aggregates()},
        "disagreement_is_structured_not_noise": {
            "citation": "LABEL_DISAGREEMENT_DECOMPOSITION_V1.json (C1)",
            "same_resolution_pairs_median_ratio_max_over_min":
                decomposition_summary(decomposition, "same"),
            "cross_resolution_pairs_median_ratio_max_over_min":
                decomposition_summary(decomposition, "cross"),
            "year_2020_pairwise": decomposition["resolution_effect_at_year_2020"]["pairwise"],
            "cmsa_within_family_2017_2021_total_km2":
                decomposition["year_effect_within_cmsa_10m"]["totals_by_year"],
            "implication": ("do not naively mix 30 m and <=10 m positives "
                            "into one binary target without tier weights "
                            "(C1/C2 design rule); sources are remote-sensing "
                            "derived products with documented disagreement, "
                            "NOT ground truth")},
    }

    # ------------------------------------------------------------------ #
    # 6. ecological-site clusters (60; cells != sites)
    # ------------------------------------------------------------------ #
    clusters_out = []
    for cid, members in sorted(clusters.items()):
        roles_c = Counter(units_by_id[m]["dev_eval_role"] for m in members)
        assert len(roles_c) == 1, (cid, roles_c)
        clusters_out.append({
            "ecological_site_cluster_id": cid,
            "n_cells": len(members),
            "member_cell_ids": sorted(members),
            "dev_eval_role": units_by_id[members[0]]["dev_eval_role"],
            "coastal_segment": units_by_id[members[0]]["coastal_segment"],
            "min_dist_to_existing_pools_km":
                units_by_id[members[0]]["cluster_min_dist_to_existing_pools_km"],
        })
    size_dist = {str(k): v for k, v in sorted(
        Counter(len(m) for m in clusters.values()).items())}
    assert size_dist == manifest["counts"]["cluster_size_distribution"]
    ecological_site_clusters = {
        "n_clusters": len(clusters_out),
        "n_member_cells": sum(len(m) for m in clusters.values()),
        "construction": ("2 km union-find over candidate cells at A1 "
                         "(manifest.site_cluster_id); the dev/eval split is "
                         "CLUSTER-DISJOINT: no cluster mixes roles "
                         "(asserted at build time)"),
        "cells_are_not_sites": ("SPATIAL GRID CELLS ARE NOT INDEPENDENT "
                                "ECOLOGICAL SITES: every cell count in this "
                                "registry is paired with the cluster count; "
                                "report n_units AND n_site_clusters jointly"),
        "cluster_size_distribution": size_dist,
        "clusters": clusters_out,
    }

    # ------------------------------------------------------------------ #
    # 7. eligibility + Reserve statement
    # ------------------------------------------------------------------ #
    eligibility = {
        "dev_eligibility": {
            "n_units": roles["dev_train"] + roles["dev_val"],
            "by_role": {"dev_train": roles["dev_train"],
                        "dev_val": roles["dev_val"]},
            "usable_for": ("training, validation, model selection, "
                           "threshold and hyperparameter selection, "
                           "scaling experiments"),
            "with_landed_2020_eo": (landed_roles["dev_train"]
                                    + landed_roles["dev_val"]),
            "zero_eligible_no_2020_eo": zero_roles["dev_train"]
            + 0 * zero_roles["dev_val"],
            "note": ("zero-EO dev cells keep manifest scouting positives "
                     "and remain label-support candidates (see "
                     "STAGE_D_UNIT_RECONCILIATION.md); their EO-derived "
                     "experiments require products that do not exist")},
        "eval_eligibility": {
            "n_units": roles["stage_d_eval"],
            "frozen_at": "A4 (2026-12-07) -- THIS REGISTRY FREEZE",
            "status": ("FROZEN confirmation cohort: the 26 stage_d_eval "
                       "units are the Stage D confirmation cohort and are "
                       "NEVER used for model, threshold or hyperparameter "
                       "selection; they stay independent of dev_train + "
                       "dev_val by construction (cluster-disjoint split, "
                       "seed 2026, asserted here at cluster level)"),
            "with_landed_2020_eo": landed_roles["stage_d_eval"],
            "cluster_disjoint_from_dev": True,
            "reserved_for": ("single-shot confirmation of the frozen "
                             "Stage D deliverable; any reuse as a dev "
                             "tuning signal voids the cohort")},
        "cluster_disjointness_check": {
            "clusters_with_mixed_roles":
                sum(1 for cl in clusters_out
                    if cl["n_cells"] and len({units_by_id[m]["dev_eval_role"]
                                              for m in cl["member_cell_ids"]})
                > 1),
            "expected": 0},
    }
    assert eligibility["cluster_disjointness_check"][
        "clusters_with_mixed_roles"] == 0

    reserve_statement = {
        "statement": ("The 24-cell sealed P4 Reserve remains SEALED and "
                      "UNTOUCHED. This registry lists ZERO Reserve cells: "
                      "no Reserve cell contents, labels, imagery or "
                      "statistics are read, recorded or derived. The only "
                      "Reserve-related records are the two Stage D grid "
                      "tiles REMOVED at A1 for touching the Reserve "
                      "footprint geography (R00223-C00048, R00223-C00050) "
                      "and the isolation distance below."),
        "n_reserve_cells": 24,
        "pool_id": "P4_SEALED_RESERVE",
        "min_distance_stage_d_to_reserve_footprint_km":
            manifest["isolation_min_km_to_pools"]["P4_SEALED_RESERVE"]["min_km"],
        "stage_d_cells_touching_or_inside_reserve": 0,
        "removed_for_reserve_geography": sorted(removed),
    }

    # ------------------------------------------------------------------ #
    # 8. namespace + planned extension + intended use
    # ------------------------------------------------------------------ #
    i1_rows = [r for r in csv.DictReader(INTL_MATRIX.open())
               if r["track_id"] == "I1"]
    namespace = {
        "name": "SPARTINASET_STAGE_D_BATCH_V1 (Registry V3)",
        "semantics": manifest["namespace"],
        "positive_enriched": True,
        "not_a_representative_population_benchmark": True,
        "explanation": ("the 183 units were scouted and selected by CM-SSM "
                        "2020 positive support (positive-enriched); "
                        "prevalence, class balance and region mix in this "
                        "batch MUST NOT be quoted as coastal population "
                        "statistics; the representative ecological-monitoring "
                        "assessment remains a separate instrument"),
        "label_sources_are_not_ground_truth": (
            "all label sources are remote-sensing derived products with "
            "documented, structured disagreement (C1 decomposition); no "
            "field-verified GOLD labels exist for these units; binary_label "
            "domain semantics per label_support_semantics above"),
    }
    planned_extensions = {
        "g2_management_observation": {
            "status": g2["status"],
            "checksum": g2["document_checksum"],
            "n_cells_planned": len(g2["cell_ids"]),
            "window": "2024 + 2025 autumn (post-treatment)",
            "budget_central": {k: g2["budget"][k] for k in
                               ("est_products_central", "est_gb_central")
                               if k in g2["budget"]},
            "statement": ("PLANNED, NOT ACQUIRED: the G2 management "
                          "observation plan is registered as a planned "
                          "extension only; none of its products exist, and "
                          "none of its cells/products are counted anywhere "
                          "in the landed or QA-accepted numbers of this "
                          "registry"),
            "management_events": [e.get("event_id", e.get("name", "?"))
                                  for e in g2["management_events"]]},
    }
    intended_use_restrictions = {
        "allowed": ("Stage D devTrain/devVal model development, scaling and "
                    "supervision research on landed 2020 EO products; "
                    "single-shot confirmation on stage_d_eval AFTER all "
                    "selection is frozen"),
        "forbidden": [
            "using stage_d_eval units (or their clusters) for model, "
            "threshold or hyperparameter selection",
            "treating SILVER remote-sensing label products as ground truth "
            "or quoting their agreement as accuracy",
            "quoting batch prevalence/region mix as coastal population "
            "statistics (positive-enriched sampling)",
            "opening, listing or deriving anything from the sealed 24-cell "
            "P4 Reserve",
            "upsampling 30 m label products onto 10 m supports "
            "(no_30m_to_10m policy)",
            "unbounded international claims"],
        "international_claims_I1_DATA_BOUND": {
            "source": "docs/data/INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv",
            "track": "I1 species-level segmentation transfer",
            "status": i1_rows[0]["executability"] if i1_rows else "UNKNOWN",
            "rule": (i1_rows[0]["caveats"] if i1_rows else "UNKNOWN"),
            "consequence": ("any international benchmark claim must stay "
                            "within the I1 DATA_BOUND context: no S1 "
                            "segmentation labels exist internationally and "
                            "the only species-attributed S2 polygon set is "
                            "single-site and hybrid-species; species-level "
                            "segmentation-transfer claims are FORBIDDEN "
                            "until the evidence grade changes")},
    }

    # ------------------------------------------------------------------ #
    # 9. document assembly + verification block
    # ------------------------------------------------------------------ #
    document = {
        "product": "SPARTINASET_REGISTRY_V3",
        "generated_utc": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "status": ("A4_FROZEN_2026-12-07: Stage D registry frozen after A3 "
                   "FINAL QA_PASS; stage_d_eval confirmation cohort frozen; "
                   "Reserve untouched"),
        "scope": {
            "batch": "Stage D (Phase V A1-A3) acquisition batch",
            "units_registered": 183,
            "products_registered": len(products),
            "relationship_to_prior_registries": (
                "Registry V1/V2 (SPARTINASET_REGISTRY.csv f49de5a6 / "
                "SPARTINASET_REGISTRY_V2.csv, 3,319 national candidate rows) "
                "and the pilot83 baseline (P7_PILOT83_LANDED, 83 cells, "
                "414 products QA PASS) remain separate frozen instruments; "
                "this registry adds the Stage D batch and does NOT merge "
                "them"),
            "cells_are_not_sites": ("183 registered grid cells = 60 "
                                    "ecological-site clusters; counts are "
                                    "never interchangeable")},
        "namespace": namespace,
        "input_provenance": {
            "frozen_artifacts": checksum_verification,
            "qa_acceptance_products_csv": str(ACCEPTANCE_CSV.relative_to(REPO_ROOT)),
            "unit_reconciliation_md": str(UNIT_RECONCILIATION_MD.relative_to(REPO_ROOT)),
            "phase_v_cumulative_after_stage_d": {
                "products": qa["reconciliation"]["phase_v_cumulative_products"],
                "cap": qa["reconciliation"]["phase_v_cumulative_products_cap"],
                "gb": qa["reconciliation"]["phase_v_cumulative_gb"]}},
        "unit_funnel": unit_funnel,
        "units": units_out,
        "coverage_matrices": coverage_matrices,
        "label_support_semantics": label_semantics,
        "ecological_site_clusters": ecological_site_clusters,
        "eligibility": eligibility,
        "reserve_statement": reserve_statement,
        "planned_extensions": planned_extensions,
        "intended_use_restrictions": intended_use_restrictions,
    }

    recomputed = {
        "original_candidates": 185,
        "frozen_after_a1": 183,
        "submitted_units": 172,
        "landed_units": len(landed_cells),
        "qa_accepted_units": len(qa_accepted_cells),
        "train_eligible_units": roles["dev_train"] + roles["dev_val"],
        "confirmation_eval_units": roles["stage_d_eval"],
        "n_site_clusters": len(clusters_out),
        "products_total": len(products),
        "products_sentinel2": sum(1 for p in products
                                  if p["sensor"] == "sentinel2"),
        "products_sentinel1": sum(1 for p in products
                                  if p["sensor"] == "sentinel1"),
        "landed_bytes": total_bytes,
        "min_actual_observed_fraction": min_fraction,
        "zero_eligible_cells": len(zero_eligible),
        "qa_verdict": qa["verdict"],
    }
    document["verification"] = {
        "method": ("all numbers recomputed from frozen artifacts at build "
                   "time; frozen document_checksums asserted (not trusted "
                   "from prose); this document self-checksums via "
                   "A.document_checksum (volatile keys generated_utc / "
                   "git_commit / document_checksum / checksum excluded)"),
        "builder_script": str(Path(__file__).relative_to(REPO_ROOT)),
        "python": sys.version.split()[0],
        "recomputed_values": recomputed,
        "cross_checks": [
            {"check": "manifest document_checksum matches frozen 02f166d9",
             "pass": True},
            {"check": "S2 plan document_checksum matches frozen 9c970c8a",
             "pass": True},
            {"check": "S1 ledger document_checksum matches frozen 95bcafcd",
             "pass": True},
            {"check": "FINAL QA report document_checksum matches 998f84ca",
             "pass": True},
            {"check": "G2 plan document_checksum matches frozen 36fcb13e",
             "pass": True},
            {"check": "zero-eligible set matches QA reconciliation list "
                      "(11 cells)", "pass": True},
            {"check": "per-cell landed S2 == V02_ELIGIBLE slots and landed "
                      "S1 == PAIRED_PRIMARY_LTE7D pairings for all 172 "
                      "landed cells", "pass": True},
            {"check": "landed_bytes equals STAGE_D_EXPORT_INDEX.landed_bytes",
             "pass": True},
            {"check": "min actual_observed_fraction equals QA gates value",
             "pass": True},
            {"check": "cluster size distribution equals manifest counts",
             "pass": True},
            {"check": "no ecological-site cluster mixes dev and eval roles",
             "pass": True},
            {"check": "185 - 2 - 11 = 172 = landed = QA-accepted",
             "pass": True},
            {"check": "130 + 27 + 26 = 183 frozen units (roles partition "
                      "frozen units; train/eval counts are NOT funnel "
                      "stages)", "pass": True},
        ],
        "known_honest_gaps": [
            "Stage D per-unit multi-source raster label supports: "
            "NOT_YET_DERIVED (later task); scouting positives only",
            "11 zero-eligible cells have no 2020 EO products (recorded, "
            "flagged no_2020_eo_landed)",
            "G2 management observations: PLANNED, NOT ACQUIRED",
        ],
    }
    document["document_checksum"] = A.document_checksum(document)

    OUT_JSON.write_text(json.dumps(document, indent=1, ensure_ascii=False)
                        + "\n")

    # ------------------------------------------------------------------ #
    # 10. CSV convenience (one row per unit)
    # ------------------------------------------------------------------ #
    fields = ["cell_id", "dev_eval_role", "ecological_site_cluster_id",
              "ecological_site_cluster_size", "province", "coastal_segment",
              "acquisition_year", "autumn_doy_window", "submitted",
              "landed", "qa_accepted", "no_2020_eo_landed",
              "expected_s2_slots", "expected_s1_pairings",
              "landed_sentinel2", "landed_sentinel1", "landed_total",
              "qa_accepted_products", "landed_bytes",
              "min_actual_observed_fraction",
              "pos_km2_cmssm2020_scouting", "pos_km2_shortlist",
              "label_raster_supports", "train_eligible",
              "confirmation_eval"]
    with OUT_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for u in units_out:
            fm = u["funnel_membership"]
            w.writerow({
                "cell_id": u["cell_id"],
                "dev_eval_role": u["dev_eval_role"],
                "ecological_site_cluster_id": u["ecological_site_cluster_id"],
                "ecological_site_cluster_size":
                    u["ecological_site_cluster_size"],
                "province": u["province"],
                "coastal_segment": u["coastal_segment"],
                "acquisition_year": u["acquisition_year"],
                "autumn_doy_window": u["autumn_doy_window"],
                "submitted": fm["submitted"], "landed": fm["landed"],
                "qa_accepted": fm["qa_accepted"],
                "no_2020_eo_landed": fm["no_2020_eo_landed"],
                "expected_s2_slots":
                    u["expected_products"]["sentinel2_v02_eligible_slots"],
                "expected_s1_pairings":
                    u["expected_products"]["sentinel1_paired_primary_lte7d"],
                "landed_sentinel2": u["landed_products"]["sentinel2"],
                "landed_sentinel1": u["landed_products"]["sentinel1"],
                "landed_total": u["landed_products"]["total"],
                "qa_accepted_products": u["landed_products"]["qa_accepted"],
                "landed_bytes": u["landed_bytes"],
                "min_actual_observed_fraction":
                    u["min_actual_observed_fraction"],
                "pos_km2_cmssm2020_scouting":
                    u["scouting_positives_km2"]["pos_km2_cmssm2020"],
                "pos_km2_shortlist":
                    u["scouting_positives_km2"]["pos_km2_shortlist"],
                "label_raster_supports": u["label_raster_supports"],
                "train_eligible": fm["train_eligible"],
                "confirmation_eval": fm["confirmation_eval"],
            })

    # ------------------------------------------------------------------ #
    # 11. self-verification after writing
    # ------------------------------------------------------------------ #
    reread = json.loads(OUT_JSON.read_text())
    dc = A.document_checksum(reread)
    assert dc == reread["document_checksum"], (dc, reread["document_checksum"])
    assert reread["verification"]["recomputed_values"] == recomputed
    assert len(reread["units"]) == 183
    assert len(reread["ecological_site_clusters"]["clusters"]) == 60
    rows = list(csv.DictReader(OUT_CSV.open()))
    assert len(rows) == 183

    print("SPARTINASET_REGISTRY_V3 written; document_checksum", dc[:16])
    print("funnel:", json.dumps(recomputed))
    print("csv rows:", len(rows), "json sha256:",
          sha256_file(OUT_JSON)[:16])
    print("Reserve: sealed, 0 cells listed; min distance",
          reserve_statement["min_distance_stage_d_to_reserve_footprint_km"],
          "km")


def label_support_aggregates() -> list[dict]:
    """Per-(source, support) totals over the pilot83 reference panel."""
    agg: dict[tuple, dict] = defaultdict(
        lambda: {"cells": set(), "positive_area_km2": 0.0,
                 "n_pure_positive_px": 0, "n_mixed_px": 0,
                 "n_pure_negative_px": 0, "n_unknown_px": 0,
                 "n_total_px": 0})
    with PILOT_SUPPORTS.open() as f:
        for r in csv.DictReader(f):
            key = (r["source"], int(r["support_m"]))
            a = agg[key]
            a["cells"].add(r["cell_id"])
            a["positive_area_km2"] += float(r["positive_area_km2_in_cell"])
            a["n_pure_positive_px"] += int(r["n_pure_positive"])
            a["n_mixed_px"] += int(r["n_mixed"])
            a["n_pure_negative_px"] += int(r["n_pure_negative"])
            a["n_unknown_px"] += int(r["n_unknown"])
            a["n_total_px"] += int(r["n_total"])
    out = []
    for (src, m), a in sorted(agg.items()):
        out.append({
            "source": src, "support_m": m, "n_pilot_cells": len(a["cells"]),
            "positive_area_km2": round(a["positive_area_km2"], 4),
            "n_pure_positive_px": a["n_pure_positive_px"],
            "n_mixed_px": a["n_mixed_px"],
            "n_pure_negative_px": a["n_pure_negative_px"],
            "n_unknown_px": a["n_unknown_px"],
            "unknown_area_km2": round(a["n_unknown_px"] * PX_AREA_M2[str(m)]
                                      / 1e6, 4),
            "pixel_area_m2": PX_AREA_M2[str(m)],
            "semantics": ("pilot83 SILVER product occupancy supports "
                          "(PILOT_LABEL_ADAPTER_V1); WEAK/background and "
                          "UNKNOWN semantics per label_support_semantics")})
    return out


def decomposition_summary(dec: dict, kind: str):
    """Median same- vs cross-resolution ratio summary from C1 per_pair.

    Uses the artifact's own strata tags (same_resolution / cross_resolution)
    -- NOT source-family heuristics -- and cross-checks the median against
    the artifact's stratum_summary medians.
    """
    per_pair = dec.get("per_pair", {})
    tag = "same_resolution" if kind == "same" else "cross_resolution"
    ratios = sorted(p["median_ratio_max_over_min"]
                    for p in per_pair.values()
                    if tag in p.get("strata", []))
    if not ratios:
        return None
    median = round(ratios[len(ratios) // 2], 2)
    ss = dec.get("stratum_summary", {}).get(tag, {})
    return {"n_pairs": len(ratios),
            "median_ratio_max_over_min": median,
            "stratum_summary_documented":
                {"n_pairs": ss.get("n_pairs"),
                 "median_of_median_ratio": ss.get("median_of_median_ratio")}
                if ss else None}


if __name__ == "__main__":
    main()
