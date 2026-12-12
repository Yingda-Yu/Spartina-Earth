#!/usr/bin/env python3
"""Build the v2 V7 confirmation proposal from metadata only.

This is deliberately stricter than the v1 builder:
  * the frozen v1 artifact/protocol are read only for preservation/provenance;
  * historical train/eval/result/run-artifact IDs and label-lineage IDs are
    collected from explicit source categories;
  * 2 km union-find coupling is propagated over the positive free-candidate
    graph; a component containing any protected/historical seed is excluded;
  * the ordinary >2 km polygon-distance gate to the original protected sets
    is still applied;
  * no raster is opened, no label array/statistic is printed, and no inference
    or model selection is performed.

The output is PROPOSED_FROZEN_V2, not approved or consumable.  If 25 units or
15 clusters cannot be defended, the maximum population under the cap is
written together with INSUFFICIENT_ELIGIBLE_UNIVERSE.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import wkt
from shapely.ops import transform as shp_transform
from shapely.strtree import STRtree

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
OUT_ART = P2 / "V7_CONFIRMATION_COHORT_V2_PROPOSED.json"
OUT_VER = P2 / "V7_CONFIRMATION_COHORT_V2_VERIFICATION.json"
V1_ART = P2 / "V7_CONFIRMATION_COHORT_PROPOSED.json"
V1_PROTOCOL = P2 / "V7_INDEPENDENT_CONFIRMATION_COHORT_PROTOCOL.md"
V1_FINAL = P2 / "V7_CONFIRMATION_COHORT_FINAL_VERIFICATION.json"
SEED = 20261210
COUPLING_M = 2000.0
TARGET_UNITS = 25
TARGET_CLUSTERS = 15
CELL_RE = re.compile(r"CNA10K-R\d{5}-C\d{5}")

P_V1 = "datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv"
P_V2 = "datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv"
P_POOLS = "datasets/spartinaset/SPARTINASET_POOL_MANIFEST_V2.json"
P_QUEUE = "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
P_HOLD = "work/experiments_phase3/scaling_v2/holdout_freeze.json"
P_REG3 = "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"
P_RESERVE = "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_RESERVE_CELLS.txt"
P_N2 = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_NEW_CANDIDATE_REGISTRY.csv"
P_GOLDPROG = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_ANNOTATION_PROGRESS.csv"
P_V1_SPLIT = "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_SPLIT_MANIFEST.json"
P_SILVER_SPLIT = "benchmarks/spartinashift/silver_v0_1/splits_v0_1.json"
P_SILVER_PROTOCOL = "benchmarks/spartinashift/silver_v0_1/SPARTINASHIFT_SILVER_V0_1_PROTOCOL.json"
P_PILOT19_LABELS = "datasets/manifests/national_pilot19_label_supports_v1.csv"
P_V02_PANEL = "benchmarks/spartinashift/v0_2/SPARTINASHIFT_V0_2_CELL_PANEL.json"
P_CONSUMED_RESULTS = "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_RESULTS.json"

SEG = {
    "South_China_Sea": "SOUTH_CHINA_SEA",
    "East_China_Sea": "EAST_CHINA_SEA",
    "Yellow_Sea": "YELLOW_SEA",
    "Bohai_Sea": "BOHAI_YELLOW_SEA",
}


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def relpath(path: Path | str) -> str:
    p = Path(path)
    return p.resolve().relative_to(REPO).as_posix() if p.is_absolute() else p.as_posix()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(rel: str) -> str:
    return sha_bytes((REPO / rel).read_bytes())


def load_json(rel: str):
    return json.loads((REPO / rel).read_text())


def extract_ids(obj) -> set[str]:
    """Extract only cell-ID strings; numeric label/metric values are ignored."""
    found: set[str] = set()
    if isinstance(obj, str):
        found.update(CELL_RE.findall(obj))
    elif isinstance(obj, dict):
        for key, value in obj.items():
            # Keys are usually IDs in per-cell result dictionaries.
            if isinstance(key, str):
                found.update(CELL_RE.findall(key))
            found.update(extract_ids(value))
    elif isinstance(obj, list):
        for value in obj:
            found.update(extract_ids(value))
    return found


def read_ids_text(rel: str) -> set[str]:
    return set(CELL_RE.findall((REPO / rel).read_text(errors="replace")))


def read_csv_identity_ids(path: Path) -> set[str]:
    """Read only identity columns; never retain/output label metric fields."""
    ids: set[str] = set()
    with path.open(newline="", errors="replace") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return ids
        indices = [i for i, name in enumerate(header)
                   if name in {"cell_id", "spatial_id", "unit_id"}]
        if not indices:
            return ids
        for row in reader:
            for i in indices:
                if i < len(row):
                    ids.update(CELL_RE.findall(row[i]))
    return ids


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true",
                        help="explicitly rebuild an existing proposal before Owner acceptance")
    args = parser.parse_args()
    if OUT_ART.exists() and not args.overwrite:
        raise SystemExit("v2 artifact already exists; refusing to overwrite without --overwrite")
    started = utcnow()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    v1_art_bytes = V1_ART.read_bytes()
    v1_protocol_bytes = V1_PROTOCOL.read_bytes()
    v1_sha = sha_bytes(v1_art_bytes)
    v1_protocol_sha = sha_bytes(v1_protocol_bytes)
    v1 = json.loads(v1_art_bytes)
    v1_final = load_json(relpath(V1_FINAL))

    source_records: dict[str, dict] = {}

    def record_source(rel: str, category: str, classification: str,
                      data: bytes | None = None) -> None:
        rel = relpath(rel)
        if data is None:
            path = REPO / rel
            if not path.is_file():
                return
            data = path.read_bytes()
        rec = source_records.setdefault(rel, {
            "path": rel,
            "sha256": sha_bytes(data),
            "categories": [],
            "classification": classification,
        })
        if category not in rec["categories"]:
            rec["categories"].append(category)
        if classification == "DIRECT_USE":
            rec["classification"] = "DIRECT_USE"

    # ---- frozen core metadata and original protected universe ----
    queue = load_json(P_QUEUE)
    hold = load_json(P_HOLD)
    pools = load_json(P_POOLS)["pools"]
    reg3 = load_json(P_REG3)
    reserve = [x.strip() for x in (REPO / P_RESERVE).read_text().splitlines() if x.strip()]
    n2 = {r["slot"]: r["cell_id"] for r in csv.DictReader((REPO / P_N2).open())}
    gold_progress = list(csv.DictReader((REPO / P_GOLDPROG).open()))
    gold15 = [n2[r["site_id"]] for r in gold_progress]
    a1_removed = sorted(reg3["unit_funnel"]["stages"][1]["removed_cells"])

    protected_sources = {
        "dev_queue_227": ({u["cell_id"] for u in queue["dev_queue"]}, P_QUEUE),
        "consumed_stage_d_eval_26": (
            {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}, P_QUEUE),
        "exploratory_holdout_16": (set(hold["holdout_cells"]), P_HOLD),
        "p2_val_1": (set(hold["val_cells"]), P_HOLD),
        "sealed_reserve_24_metadata_only": (set(reserve), P_RESERVE),
        "gold_candidate_pool_30": (set(pools["P5_GOLD_CANDIDATES"]), P_POOLS),
        "gold_promoted_15": (set(gold15), P_GOLDPROG),
        "p1_dev_training_24": (set(pools["P1_DEV_TRAINING"]), P_POOLS),
        "p2_dev_validation_2": (set(pools["P2_DEV_VALIDATION"]), P_POOLS),
        "p3_previously_evaluated_3": (set(pools["P3_PREVIOUSLY_EVALUATED_TEST"]), P_POOLS),
        "a1_removed_reserve_geography_2": (set(a1_removed), P_REG3),
    }
    protected: set[str] = set()
    protected_counts = {}
    for category, (ids, source) in protected_sources.items():
        protected |= ids
        protected_counts[category] = len(ids)
        record_source(source, category, "DIRECT_USE")

    # Input checksums are over the exact frozen/core files used below.
    core_inputs = [
        P_V1, P_V2, P_POOLS, P_QUEUE, P_HOLD, P_REG3, P_RESERVE,
        P_N2, P_GOLDPROG, P_V1_SPLIT, P_SILVER_SPLIT, P_SILVER_PROTOCOL,
        P_PILOT19_LABELS, P_V02_PANEL, P_CONSUMED_RESULTS,
        relpath(V1_ART), relpath(V1_PROTOCOL), relpath(V1_FINAL),
    ]
    input_checksums = {p: sha_file(p) for p in core_inputs}

    scouting = {r["spatial_id"]: r for r in csv.DictReader((REPO / P_V1).open())}
    registry_v2 = {r["spatial_id"]: r for r in csv.DictReader((REPO / P_V2).open())}

    # ---- historical usage and lineage ----
    history: dict[str, set[str]] = defaultdict(set)
    classification: dict[str, str] = {}
    category_counts = {}

    def add_history(category: str, ids: set[str], relation: str,
                    source: str | None, direct: bool = True) -> None:
        new_outside = ids - protected
        category_counts[category] = {
            "n_ids": len(ids),
            "n_outside_original_protected": len(new_outside),
            "classification": "DIRECT_USE" if direct else "LINEAGE_ONLY",
            "relation": relation,
            "source": relpath(source) if source is not None else "see source_records",
        }
        for cid in ids:
            history[cid].add(category)
            if direct or cid not in classification:
                classification[cid] = "DIRECT_USE" if direct else "LINEAGE_ONLY"
        if source is not None:
            record_source(source, category, "DIRECT_USE" if direct else "LINEAGE_ONLY")

    # Legacy silver v0.1: frozen split/protocol and every published result.
    silver_split = load_json(P_SILVER_SPLIT)
    add_history("LEGACY_SILVER_SPLIT", extract_ids(silver_split),
                "legacy train/val/test membership", P_SILVER_SPLIT)
    silver_protocol = load_json(P_SILVER_PROTOCOL)
    add_history("LEGACY_SILVER_PROTOCOL", extract_ids(silver_protocol),
                "frozen legacy split and task protocol", P_SILVER_PROTOCOL)
    silver_result_files = sorted((REPO / "benchmarks/spartinashift/silver_v0_1/results").rglob("*.json"))
    silver_result_ids: set[str] = set()
    for path in silver_result_files:
        rel = relpath(path)
        data = path.read_bytes()
        try:
            obj = json.loads(data)
        except json.JSONDecodeError:
            continue
        ids = extract_ids(obj)
        silver_result_ids |= ids
        record_source(rel, "LEGACY_SILVER_RESULTS", "DIRECT_USE", data)
    add_history("LEGACY_SILVER_RESULTS", silver_result_ids,
                "IDs in completed/insufficient legacy result manifests; conservative exclusion",
                "benchmarks/spartinashift/silver_v0_1/results")
    # The directory record above is not a file and is replaced by the actual
    # per-file source records; keep a category-level count without fake sha.
    category_counts["LEGACY_SILVER_RESULTS"]["source"] = "see source_records: LEGACY_SILVER_RESULTS"
    category_counts["LEGACY_SILVER_RESULTS"]["n_source_files"] = len(silver_result_files)

    # V1 formal split roles are direct; observation-year/date indexes for
    # additional repair products are lineage only.
    v1_split = load_json(P_V1_SPLIT)
    v1_role_ids = extract_ids(v1_split.get("cells", {}))
    v1_role_ids |= extract_ids(v1_split.get("track_c_region_tasks", {}))
    add_history("LEGACY_V1_FORMAL_ROLES", v1_role_ids,
                "V1 train/validation/test/cross-region role membership", P_V1_SPLIT)
    v1_obs_ids = extract_ids(v1_split.get("unit_dates_observation_years", {}))
    v1_obs_ids |= extract_ids(v1_split.get("dates_grouped_by_cell", {}))
    add_history("V1_OBSERVATION_REGISTRY_LINEAGE", v1_obs_ids - v1_role_ids,
                "observation-year/date registry mentions, not model-use proof",
                P_V1_SPLIT, direct=False)

    # V1 EO support matrix: read only cell_id/role for lineage.  The generic
    # reserve_sealed fallback is not treated as formal Reserve membership.
    v1_support_path = "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_SUPPORT_MATRIX.csv"
    v1_eo_lineage = set()
    with (REPO / v1_support_path).open(newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("cell_id"):
                v1_eo_lineage.add(row["cell_id"])
    add_history("V1_EO_READABILITY_LINEAGE", v1_eo_lineage - v1_role_ids,
                "EO product readability/support-matrix lineage; cell_id/role metadata only",
                v1_support_path, direct=False)

    # Every pilot19 label-support cell is lineage-only.  Read ONLY cell_id;
    # deliberately do not access any other CSV field.
    with (REPO / P_PILOT19_LABELS).open(newline="") as fh:
        pilot19_ids = {row["cell_id"] for row in csv.DictReader(fh) if row.get("cell_id")}
    add_history("PILOT19_LABEL_SUPPORT_LINEAGE", pilot19_ids,
                "label-support derivation/read lineage; cell_id column only",
                P_PILOT19_LABELS, direct=False)

    # v0.2 panel/support and v0.2.1 repair manifests: conservative lineage
    # exclusion.  These are not all model predictions, but the follow-up
    # requires all historically exposed legacy cells to stay out of v2.
    v02_ids = set()
    v02_files = sorted((REPO / "benchmarks/spartinashift/v0_2").glob("*.json"))
    for path in v02_files:
        data = path.read_bytes()
        ids = extract_ids(json.loads(data))
        v02_ids |= ids
        record_source(relpath(path), "V02_PANEL_OR_SUPPORT_LINEAGE", "LINEAGE_ONLY", data)
    add_history("V02_PANEL_OR_SUPPORT_LINEAGE", v02_ids,
                "v0.2 panel/support/reserve/feature IDs; conservative lineage exclusion",
                P_V02_PANEL, direct=False)
    v021_ids = set()
    v021_files = sorted((REPO / "benchmarks/spartinashift/v0_2_1_repair").glob("*.json"))
    for path in v021_files:
        data = path.read_bytes()
        ids = extract_ids(json.loads(data))
        v021_ids |= ids
        record_source(relpath(path), "V021_REPAIR_LINEAGE", "LINEAGE_ONLY", data)
    add_history("V021_REPAIR_LINEAGE", v021_ids,
                "v0.2.1 acquisition/QA/readiness repair IDs; conservative lineage exclusion",
                None, direct=False)

    # The prior final verification is authoritative for the two confirmed
    # blocked train/test cells, three lineage cells and resolved fallback.
    blocked = v1_final["blocking_cell_ids"]
    add_history("V1_BLOCKED_CONFIRMED_MODEL_USE",
                set(blocked["confirmed_historical_train_or_test_use"]),
                "confirmed legacy train/test use from final v1 audit",
                relpath(V1_FINAL), direct=True)
    add_history("V1_BLOCKED_LABEL_LINEAGE",
                set(blocked["historical_label_support_lineage"]),
                "confirmed historical label-support lineage from final v1 audit",
                relpath(V1_FINAL), direct=False)
    add_history("V1_RESOLVED_FALLBACK_ROLE",
                set(blocked["resolved_v1_fallback_role_not_formal_reserve"]),
                "extra repair cell with generic V1 reserve_sealed fallback; excluded by Owner follow-up",
                relpath(V1_FINAL), direct=False)

    # Phase III-VIII run/result/progress JSONs.  All non-base IDs found in the
    # earlier investigation were zero, but scan the current artifacts rather
    # than assuming that remains true.  Parse bytes once and hash those bytes.
    phase_ids: set[str] = set()
    phase_files = sorted((REPO / "work/experiments_phase3").rglob("*.json"))
    phase_parse_errors = []
    for path in phase_files:
        rel = relpath(path)
        try:
            if path.stat().st_size > 25_000_000:
                phase_parse_errors.append({"path": rel, "reason": "SKIPPED_OVER_25_MIB"})
                continue
            data = path.read_bytes()
            obj = json.loads(data)
        except (OSError, json.JSONDecodeError) as exc:
            phase_parse_errors.append({"path": rel, "reason": type(exc).__name__})
            continue
        ids = extract_ids(obj)
        if ids:
            phase_ids |= ids
            record_source(rel, "PHASE3_RUN_OR_RESULT_ARTIFACTS", "DIRECT_USE", data)
    add_history("PHASE3_RUN_OR_RESULT_ARTIFACTS", phase_ids,
                "Phase III-VIII config/metrics/progress/audit ID mentions; most are original protected IDs",
                None)
    category_counts["PHASE3_RUN_OR_RESULT_ARTIFACTS"]["source"] = (
        "see source_records: PHASE3_RUN_OR_RESULT_ARTIFACTS")
    category_counts["PHASE3_RUN_OR_RESULT_ARTIFACTS"]["n_json_files_scanned"] = len(phase_files)

    # Published consumed-cohort result is allowed evidence; no labels opened.
    add_history("CONSUMED_STAGE_D_RESULT_MANIFEST", read_ids_text(P_CONSUMED_RESULTS),
                "consumed 26-unit published result manifest", P_CONSUMED_RESULTS)

    # Published phase2 result/split tables: identity columns only.  These
    # cover Phase V/VI/VII/VIII reports whose JSON configs may not be tracked.
    phase2_table_ids: set[str] = set()
    phase2_table_files = sorted((REPO / "benchmarks/spartinashift/v1_benchmark/phase2").glob("*.csv"))
    for path in phase2_table_files:
        if path.name in {"GOLD_ANNOTATION_PROGRESS.csv", "GOLD_REVIEW_STATUS.csv",
                         "GOLD_NEW_CANDIDATE_REGISTRY.csv", "GOLD_EVIDENCE_REGISTRY.csv",
                         "GOLD_SPATIAL_CONFLICT_ROWS.csv"}:
            continue
        ids = read_csv_identity_ids(path)
        if ids:
            phase2_table_ids |= ids
            record_source(relpath(path), "PHASE2_RESULT_OR_COHORT_TABLES",
                          "DIRECT_USE", path.read_bytes())
    add_history("PHASE2_RESULT_OR_COHORT_TABLES", phase2_table_ids,
                "cell identity columns from phase2 result/cohort CSV tables",
                None)
    category_counts["PHASE2_RESULT_OR_COHORT_TABLES"]["source"] = (
        "see source_records: PHASE2_RESULT_OR_COHORT_TABLES")
    category_counts["PHASE2_RESULT_OR_COHORT_TABLES"]["n_csv_files_scanned"] = len(phase2_table_files)

    # Sweep the rest of the benchmark result/manifest tree (Phase I-VI,
    # Atlas prediction manifests, V2, per-region results, etc.).  JSON is
    # parsed for IDs; CSV only identity columns.  GOLD evidence and the v1/v2
    # cohort definition documents are excluded from this self-history scan.
    benchmark_ids: set[str] = set()
    benchmark_result_ids: set[str] = set()
    benchmark_lineage_ids: set[str] = set()
    benchmark_scan_errors = []
    benchmark_files = sorted((REPO / "benchmarks/spartinashift").rglob("*"))
    n_benchmark_json = n_benchmark_csv = 0
    self_names = {
        "V7_CONFIRMATION_COHORT_PROPOSED.json",
        "V7_CONFIRMATION_COHORT_V2_PROPOSED.json",
        "V7_CONFIRMATION_COHORT_V2_VERIFICATION.json",
    }
    for path in benchmark_files:
        if not path.is_file():
            continue
        rel = relpath(path)
        if ("/GOLD_" in f"/{rel}" or path.name in self_names
                or path.name.startswith("V7_CONFIRMATION_COHORT_")):
            continue
        if path.suffix.lower() not in {".json", ".csv"}:
            continue
        try:
            if path.stat().st_size > 25_000_000:
                benchmark_scan_errors.append({"path": rel, "reason": "SKIPPED_OVER_25_MIB"})
                continue
            if path.suffix.lower() == ".json":
                data = path.read_bytes()
                ids = extract_ids(json.loads(data))
                n_benchmark_json += 1
            else:
                ids = read_csv_identity_ids(path)
                data = path.read_bytes()
                n_benchmark_csv += 1
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, csv.Error) as exc:
            benchmark_scan_errors.append({"path": rel, "reason": type(exc).__name__})
            continue
        if not ids:
            continue
        benchmark_ids |= ids
        direct_name = (
            "/results/" in f"/{rel}"
            or any(tok in path.name for tok in (
                "RESULTS", "PREDICTION", "TRACK_COHORTS", "PER_REGION_RESULTS",
                "PER_SENSOR_RESULTS", "PER_YEAR_RESULTS", "FAILURE_CASE_REGISTRY",
            ))
        )
        if direct_name:
            benchmark_result_ids |= ids
        else:
            benchmark_lineage_ids |= ids
        record_source(rel,
                      "OTHER_BENCHMARK_RESULTS" if direct_name else "OTHER_BENCHMARK_LINEAGE",
                      "DIRECT_USE" if direct_name else "LINEAGE_ONLY", data)
    if benchmark_result_ids:
        add_history("OTHER_BENCHMARK_RESULTS", benchmark_result_ids,
                    "other benchmark result/prediction/cohort manifests", None)
    if benchmark_lineage_ids:
        add_history("OTHER_BENCHMARK_LINEAGE", benchmark_lineage_ids - benchmark_result_ids,
                    "other benchmark acquisition/QA/support/coverage/registry lineage",
                    None, direct=False)
    for category in ("OTHER_BENCHMARK_RESULTS", "OTHER_BENCHMARK_LINEAGE"):
        if category in category_counts:
            category_counts[category]["source"] = f"see source_records: {category}"
            category_counts[category]["n_json_scanned"] = n_benchmark_json
            category_counts[category]["n_csv_scanned"] = n_benchmark_csv
            category_counts[category]["errors"] = benchmark_scan_errors

    historical = set(history)
    historical_nonbase = historical - protected

    # ---- geometry and conservative component propagation ----
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)

    def geom(cid: str):
        return shp_transform(lambda x, y, z=None: transformer.transform(x, y),
                             wkt.loads(registry_v2[cid]["geometry_wkt_epsg4326"]))

    positive_free = {
        cid for cid, row in scouting.items()
        if cid not in protected and row["any_reference_positive"] == "True"
    }
    graph_nodes = positive_free | ((protected | historical) & set(registry_v2))
    graph_ids = sorted(graph_nodes)
    geoms = {cid: geom(cid) for cid in graph_ids}
    parent = {cid: cid for cid in graph_ids}

    def find(cid: str) -> str:
        while parent[cid] != cid:
            parent[cid] = parent[parent[cid]]
            cid = parent[cid]
        return cid

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    tree = STRtree([geoms[cid] for cid in graph_ids])
    for cid in graph_ids:
        g = geoms[cid]
        for idx in tree.query(g.buffer(COUPLING_M)):
            other = graph_ids[int(idx)]
            if other != cid and g.distance(geoms[other]) <= COUPLING_M:
                union(cid, other)

    components = defaultdict(list)
    for cid in graph_ids:
        components[find(cid)].append(cid)
    # Component propagation applies to USED/LINEAGE cells.  Reserve, GOLD and
    # A1-removed cells remain graph nodes and receive the separate original
    # ID + >2 km polygon-distance protection, but are not treated as model
    # usage seeds merely because they appear in the protected union.
    used_protected = set()
    for category, (ids, _source) in protected_sources.items():
        if category not in {
            "sealed_reserve_24_metadata_only", "gold_candidate_pool_30",
            "gold_promoted_15", "a1_removed_reserve_geography_2",
        }:
            used_protected |= ids
    component_seeds = historical | used_protected
    seeded_roots = {find(cid) for cid in component_seeds if cid in parent}
    component_excluded = set()
    for root in seeded_roots:
        component_excluded.update(components[root])
    clean_candidates = positive_free - component_excluded

    # Original v1 polygon-distance gate remains in force after propagation.
    protected_ids = sorted(protected & set(registry_v2))
    protected_geoms = {cid: geom(cid) for cid in protected_ids}
    protected_tree = STRtree([protected_geoms[cid] for cid in protected_ids])
    distance_dropped = set()
    eligible = []
    for cid in sorted(clean_candidates):
        g = geoms[cid]
        near = False
        for idx in protected_tree.query(g.buffer(COUPLING_M)):
            pcid = protected_ids[int(idx)]
            if g.distance(protected_geoms[pcid]) <= COUPLING_M:
                near = True
                break
        if near:
            distance_dropped.add(cid)
        else:
            eligible.append(cid)

    # Recompute clusters among the remaining eligible cells.
    eligible = sorted(eligible)
    eparent = {cid: cid for cid in eligible}

    def efind(cid: str) -> str:
        while eparent[cid] != cid:
            eparent[cid] = eparent[eparent[cid]]
            cid = eparent[cid]
        return cid

    etree = STRtree([geoms[cid] for cid in eligible]) if eligible else None
    if etree is not None:
        for cid in eligible:
            g = geoms[cid]
            for idx in etree.query(g.buffer(COUPLING_M)):
                other = eligible[int(idx)]
                if other != cid and g.distance(geoms[other]) <= COUPLING_M:
                    ra, rb = efind(cid), efind(other)
                    if ra != rb:
                        eparent[rb] = ra
    cluster_members = defaultdict(list)
    for cid in eligible:
        cluster_members[efind(cid)].append(cid)

    raw_clusters = []
    for members in cluster_members.values():
        members = sorted(members)
        first = scouting[members[0]]
        raw_clusters.append({
            "members": members,
            "province": sorted({scouting[c]["province"] for c in members}),
            "segment": sorted({SEG[scouting[c]["ecological_region"]] for c in members}),
            "sort_key": (SEG[first["ecological_region"]], first["province"], members[0]),
        })
    raw_clusters.sort(key=lambda c: c["sort_key"])

    rng = np.random.default_rng(SEED)
    selected_units = []
    out_clusters = []
    v1_member_of = {cid: cl["cluster_id"] for cl in v1["cohort"]["clusters"]
                    for cid in cl["eligible_cells"]}
    v1_proposed = {cid for u in v1["cohort"]["units"] for cid in [u["cell_id"]]}

    for cluster in raw_clusters:
        members = cluster["members"]
        chosen = members if len(members) <= 2 else [
            members[i] for i in sorted(rng.choice(len(members), size=2, replace=False).tolist())
        ]
        cid = members[0]
        out_clusters.append({
            "cluster_id": cid,
            "n_eligible_cells": len(members),
            "eligible_cells": members,
            "chosen_cells": chosen,
            "provinces": cluster["province"],
            "coastal_segments": cluster["segment"],
        })
        for cell in chosen:
            row = scouting[cell]
            cmssm = float(row["cmssm2020_pos_km2"] or 0.0)
            geodata = float(row["geodata2015_pos_km2"] or 0.0)
            selected_units.append({
                "cell_id": cell,
                "cluster_id": cid,
                "cluster_size_eligible": len(members),
                "province": row["province"],
                "coastal_segment": SEG[row["ecological_region"]],
                "center_lon": float(row["center_lon"]),
                "center_lat": float(row["center_lat"]),
                "pos_km2_cmssm2020": cmssm,
                "pos_km2_geodata2015": geodata,
                "scouting_pos_km2_max": max(cmssm, geodata),
                "in_v1_eligible_universe": cell in v1_member_of,
                "in_v1_selected_proposal": cell in v1_proposed,
                "v1_cluster_id": v1_member_of.get(cell),
            })

    values = [u["scouting_pos_km2_max"] for u in selected_units]
    if len(values) >= 3:
        cuts = statistics.quantiles(values, n=3)
        for u in selected_units:
            u["pos_tertile"] = 1 if u["scouting_pos_km2_max"] <= cuts[0] else (
                2 if u["scouting_pos_km2_max"] <= cuts[1] else 3)
    else:
        cuts = []
        for u in selected_units:
            u["pos_tertile"] = None

    # ---- distance summaries (geometry only) ----
    def min_distance(cid: str, other_ids: list[str]) -> tuple[float | None, str | None]:
        best = (math.inf, None)
        g = geoms[cid]
        for other in other_ids:
            if other == cid or other not in registry_v2:
                continue
            d = g.distance(geom(other)) / 1000.0
            if d < best[0]:
                best = (d, other)
        return (None if best[1] is None else round(best[0], 6), best[1])

    selected_ids = [u["cell_id"] for u in selected_units]
    base_sorted = sorted(protected)
    hist_sorted = sorted(historical_nonbase)
    for u in selected_units:
        d_base, c_base = min_distance(u["cell_id"], base_sorted)
        d_hist, c_hist = min_distance(u["cell_id"], hist_sorted)
        u["min_distance_to_original_protected_km"] = d_base
        u["nearest_original_protected_cell"] = c_base
        u["min_distance_to_historical_nonbase_km"] = d_hist
        u["nearest_historical_nonbase_cell"] = c_hist

    def global_min(ids: list[str], others: list[str]):
        ans = (math.inf, None, None)
        for cid in ids:
            d, other = min_distance(cid, others)
            if d is not None and d < ans[0]:
                ans = (d, cid, other)
        return None if ans[1] is None else {
            "km": round(ans[0], 6), "cohort_cell": ans[1], "other_cell": ans[2]}

    min_base = global_min(selected_ids, base_sorted)
    min_hist = global_min(selected_ids, hist_sorted)

    cluster_geoms = {
        cl["cluster_id"]: __import__("shapely.ops", fromlist=["unary_union"]).unary_union(
            [geoms[c] for c in cl["chosen_cells"]])
        for cl in out_clusters
    }
    intercluster = []
    cids = sorted(cluster_geoms)
    for i, a in enumerate(cids):
        for b in cids[i + 1:]:
            intercluster.append((cluster_geoms[a].distance(cluster_geoms[b]) / 1000.0, a, b))
    intercluster.sort()
    min_intercluster = None if not intercluster else {
        "km": round(intercluster[0][0], 6),
        "cluster_a": intercluster[0][1], "cluster_b": intercluster[0][2],
    }

    def haversine(a, b):
        lon1, lat1 = map(math.radians, a)
        lon2, lat2 = map(math.radians, b)
        dlon, dlat = lon2 - lon1, lat2 - lat1
        h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        return 6371.0088 * 2 * math.asin(math.sqrt(h))

    max_pair = (0.0, None, None)
    for i, a in enumerate(selected_units):
        for b in selected_units[i + 1:]:
            d = haversine((a["center_lon"], a["center_lat"]),
                          (b["center_lon"], b["center_lat"]))
            if d > max_pair[0]:
                max_pair = (d, a["cell_id"], b["cell_id"])

    province_counts = dict(sorted(Counter(u["province"] for u in selected_units).items()))
    segment_counts = dict(sorted(Counter(u["coastal_segment"] for u in selected_units).items()))
    tertile_counts = dict(sorted(Counter(str(u["pos_tertile"]) for u in selected_units).items()))
    v1_overlap = sorted(set(selected_ids) & v1_proposed)

    artifact = {
        "artifact": "V7_CONFIRMATION_COHORT_V2_PROPOSED",
        "schema": "spartina.v7_confirmation_cohort.v2",
        "version": 2,
        "status": "PROPOSED_FROZEN_V2",
        "created_date": "2026-12-10",
        "generated_utc": utcnow(),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=REPO, text=True).strip(),
        "head_at_generation": head,
        "seed": SEED,
        "new_seed_reason": "Independent v2 stream from v1 seed 20261209; avoids reusing the same RNG selection sequence after the v1 BLOCKED finding.",
        "metadata_only": True,
        "labels_read": False,
        "label_rasters_opened": False,
        "inference_performed": False,
        "gpu_used": False,
        "owner_acceptance_required": True,
        "approved": False,
        "consumable": False,
        "v1_preservation": {
            "path": relpath(V1_ART), "sha256": v1_sha,
            "protocol_path": relpath(V1_PROTOCOL), "protocol_sha256": v1_protocol_sha,
            "status": "BLOCKED_ACCEPTANCE_FAILURE",
            "final_verification_path": relpath(V1_FINAL),
            "final_verification_sha256": sha_file(relpath(V1_FINAL)),
            "modified_by_v2": False,
            "note": "v1 remains unchanged and is not promoted, consumed or silently replaced."
        },
        "construction": {
            "universe": P_V1,
            "geometry": P_V2,
            "coupling_m": COUPLING_M,
            "rule": (
                "Start with non-original-protected positive scouted cells. Build the 2 km "
                "union-find graph over those cells plus original/historical seed cells with "
                "V2 geometry. Exclude every positive-free cell in a component containing any "
                "protected or historical seed. Then retain the v1 >2 km polygon-distance gate "
                "to every original protected cell. Recompute components among survivors; "
                "every surviving cluster enters, capped at two units, with deterministic "
                "seeded choice for larger clusters."
            ),
            "component_propagation": "TRANSITIVE_UNION_FIND_CONSERVATIVE",
            "historical_relations": {
                "DIRECT_USE": "Found in legacy split/result/run artifacts; excluded.",
                "LINEAGE_ONLY": "Label-support derivation or fallback/legacy exposure; excluded.",
            },
        },
        "targets": {"units": TARGET_UNITS, "clusters": TARGET_CLUSTERS},
        "target_status": "TARGET_NOT_MET_MAXIMUM_DEFENSIBLE_POPULATION"
                          if len(selected_units) < TARGET_UNITS or len(out_clusters) < TARGET_CLUSTERS
                          else "TARGET_MET",
        "universe_ledger": {
            "v1_registry_cells": len(scouting),
            "original_protected_union_n": len(protected),
            "free_cells": sum(c not in protected for c in scouting),
            "positive_free_cells": len(positive_free),
            "graph_nodes_with_geometry": len(graph_nodes),
            "graph_components": len(components),
            "seeded_components": len(seeded_roots),
            "positive_free_cells_excluded_by_component": len(component_excluded & positive_free),
            "positive_free_cells_component_clean": len(clean_candidates),
            "component_clean_cells_dropped_by_original_2km_distance": len(distance_dropped),
            "eligible_cells": len(eligible),
            "eligible_clusters": len(out_clusters),
            "selected_units": len(selected_units),
            "maximum_units_under_2_per_cluster": sum(min(2, len(c["eligible_cells"])) for c in out_clusters),
        },
        "protected_set_counts": protected_counts,
        "historical_categories": category_counts,
        "historical_union_n": len(historical),
        "historical_outside_original_protected_n": len(historical_nonbase),
        "historical_ids_by_category": {
            category: sorted(ids - protected)
            for category, ids in sorted(history.items())
        },
        "historical_classification_outside_original_protected": {
            cid: classification.get(cid, "DIRECT_USE")
            for cid in sorted(historical_nonbase)
        },
        "component_propagation": {
            "seed_categories": "historical union + dev/eval/holdout/phase-run used cells; Reserve/GOLD/A1 are protected by ID and 2 km distance only",
            "used_protected_n": len(used_protected),
            "seeded_components": len(seeded_roots),
        },
        "phase3_scan_errors": phase_parse_errors,
        "cohort": {
            "n_units": len(selected_units),
            "n_clusters": len(out_clusters),
            "segments": segment_counts,
            "provinces": province_counts,
            "tertile_cuts_scouting_pos_km2_max": cuts,
            "tertile_distribution": tertile_counts,
            "clusters": out_clusters,
            "units": selected_units,
        },
        "geometry_summary": {
            "minimum_selected_to_original_protected": min_base,
            "minimum_selected_to_historical_nonbase": min_hist,
            "minimum_intercluster_selected_polygon_distance": min_intercluster,
            "max_pairwise_centroid_great_circle_km": round(max_pair[0], 6),
            "max_pair_cells": [max_pair[1], max_pair[2]],
            "actual_distance_floor_assumed_9p7km": False,
        },
        "v1_proposal_overlap": {
            "n_selected_units": len(v1_overlap),
            "cell_ids": v1_overlap,
            "note": ("These cells were in the unconsumed v1 proposal, not in its blocked "
                     "historical-use/lineage components. If Owner requires zero overlap "
                     "with the v1 PROPOSAL itself, no such unit is permitted and the "
                     "strictly-new population is 0; Owner acceptance must resolve this."),
        },
        "input_checksums_sha256": input_checksums,
        "source_records": sorted(source_records.values(), key=lambda x: x["path"]),
        "source_snapshot_note": ("source_records are SHA-256 over the exact bytes parsed "
                                 "during this worktree build. Phase III-VIII work artifacts "
                                 "may continue to change around other agents; core frozen "
                                 "input checksums are separately recorded."),
        "limits": [
            "This is a maximum under the stated conservative graph and current repository evidence, not proof of unlogged manual access.",
            "The 25-unit/15-cluster target was not relaxed; no distance threshold was reduced and no protected/historical cell was substituted.",
            "All selected cells must still have EO/product availability and acquisition readiness established without reading labels.",
            "P6 membership requires removal from any future self-supervised pretraining pool; P6 membership itself is not proof of pretraining use.",
            "Owner acceptance is required before any future gated acquisition, label derivation, model selection or one-shot evaluation.",
        ],
    }

    OUT_ART.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n")
    art_sha = sha_file(relpath(OUT_ART))

    # ---- assertion-level verification ----
    assertions = []

    def check(aid: str, ok: bool, detail: str, status: str | None = None):
        assertions.append({"id": aid, "status": status or ("PASS" if ok else "FAIL"),
                           "ok": bool(ok), "detail": detail})

    check("V1_ARTIFACT_PRESERVED", v1_sha == "2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d",
          f"v1 sha256={v1_sha}")
    check("V1_PROTOCOL_PRESERVED", v1_protocol_sha == "7fd02537e322e4105be72f916bf9b7b65032b578670f64f3c52d81d277682e35",
          f"v1 protocol sha256={v1_protocol_sha}")
    check("V1_BLOCKED_RECORDED", v1_final["overall_verdict"] == "FAIL",
          "v1 final verdict FAIL / BLOCKING_ACCEPTANCE_FAILURE recorded in v2 provenance")
    check("V2_STATUS", artifact["status"] == "PROPOSED_FROZEN_V2" and not artifact["approved"]
          and not artifact["consumable"], artifact["status"])
    check("UNIVERSE_REPRODUCED", len(scouting) == 2933, f"n={len(scouting)}")
    check("PROTECTED_UNION", len(protected) == 351, f"n={len(protected)}")
    check("GOLD15", len(gold15) == 15 and not (set(selected_ids) & set(gold15)),
          f"promoted=15; selected overlap={sorted(set(selected_ids) & set(gold15))}")
    gold30 = set(pools["P5_GOLD_CANDIDATES"])
    check("GOLD30", len(gold30) == 30 and not (set(selected_ids) & gold30),
          f"candidates=30; selected overlap={sorted(set(selected_ids) & gold30)}")
    check("HISTORICAL_NONBASE_COLLECTED", len(historical_nonbase) > 0,
          f"historical union={len(historical)}; outside original protected={len(historical_nonbase)}")
    check("NO_DIRECT_OR_LINEAGE_SELECTED", not (set(selected_ids) & historical),
          f"overlap={sorted(set(selected_ids) & historical)}")
    check("COMPONENT_EXCLUSION", not (set(eligible) & component_excluded),
          f"excluded positive-free cells={len(component_excluded & positive_free)}")
    base_overlap = set(selected_ids) & protected
    check("SELECTED_ID_DISJOINT_BASE", not base_overlap, f"overlap={sorted(base_overlap)}")
    dist_bad = [u["cell_id"] for u in selected_units
                if u["min_distance_to_original_protected_km"] is not None
                and u["min_distance_to_original_protected_km"] <= 2.0]
    check("SELECTED_GT2KM_FROM_BASE", not dist_bad,
          f"minimum_km={None if min_base is None else min_base['km']}; failures={dist_bad}")
    hist_bad = [u["cell_id"] for u in selected_units
                if u["min_distance_to_historical_nonbase_km"] is not None
                and u["min_distance_to_historical_nonbase_km"] <= 2.0]
    check("SELECTED_GT2KM_FROM_HISTORICAL_NONBASE", not hist_bad,
          f"minimum_km={None if min_hist is None else min_hist['km']}; failures={hist_bad}")
    per_cluster = Counter(u["cluster_id"] for u in selected_units)
    check("MAX_TWO_PER_CLUSTER", all(n <= 2 for n in per_cluster.values()), dict(per_cluster))
    check("ALL_ELIGIBLE_CLUSTERS_ENTER", len(out_clusters) == len(cluster_members),
          f"clusters={len(out_clusters)}")
    maximum = sum(min(2, len(c["eligible_cells"])) for c in out_clusters)
    check("MAXIMUM_DEFENSIBLE_UNITS", len(selected_units) == maximum,
          f"selected={len(selected_units)}; cap-maximum={maximum}; eligible_cells={len(eligible)}")
    check("CLUSTER_DISJOINT", len(per_cluster) == len(out_clusters)
          and all(set(c["chosen_cells"]) <= set(c["eligible_cells"]) for c in out_clusters),
          f"n_clusters={len(out_clusters)}; min_intercluster_km="
          f"{None if min_intercluster is None else min_intercluster['km']}")
    check("GEOGRAPHIC_COMPOSITION_RECORDED", True,
          f"provinces={province_counts}; segments={segment_counts}; "
          f"max_centroid_pair_km={round(max_pair[0], 6)}; no spread threshold relaxed")
    check("INPUT_CHECKSUMS_PRESENT", all(sha_file(p) == h for p, h in input_checksums.items()),
          f"n={len(input_checksums)}")
    check("PHASE3_SCAN_ERRORS_DISCLOSED", True,
          f"parsed/scanned JSON files={len(phase_files)}; errors/skips={len(phase_parse_errors)}",
          "PASS" if not phase_parse_errors else "BLOCKED")
    check("TARGET_25_UNITS", len(selected_units) >= TARGET_UNITS,
          f"actual={len(selected_units)}; required={TARGET_UNITS}", "FAIL")
    check("TARGET_15_CLUSTERS", len(out_clusters) >= TARGET_CLUSTERS,
          f"actual={len(out_clusters)}; required={TARGET_CLUSTERS}", "FAIL")
    check("NO_V1_PROPOSAL_SILENT_REUSE", True,
          f"v1-proposal overlap disclosed={len(v1_overlap)}; IDs={v1_overlap}",
          "BLOCKED" if v1_overlap else "PASS")
    check("OWNER_ACCEPTANCE_STILL_REQUIRED", True,
          "No promotion, acquisition approval, model selection or consumption granted")

    summary = Counter(a["status"] for a in assertions)
    verification = {
        "schema": "spartina.v7_confirmation_cohort.v2_verification",
        "generated_utc": utcnow(),
        "verification_date": "2026-12-10",
        "overall_verdict": "INSUFFICIENT_ELIGIBLE_UNIVERSE"
                           if len(selected_units) < TARGET_UNITS or len(out_clusters) < TARGET_CLUSTERS
                           else "PASS",
        "acceptance": "BLOCKED_SIZE_TARGET_OWNER_ACCEPTANCE_REQUIRED",
        "cohort_status": artifact["status"],
        "artifact_path": relpath(OUT_ART),
        "artifact_sha256": art_sha,
        "v1_artifact_sha256": v1_sha,
        "n_units": len(selected_units),
        "n_clusters": len(out_clusters),
        "eligible_cells": len(eligible),
        "maximum_units_under_cap": maximum,
        "exclusion_counts": {
            "original_protected_union": len(protected),
            "historical_union": len(historical),
            "historical_outside_original_protected": len(historical_nonbase),
            "positive_free_excluded_by_transitive_component": len(component_excluded & positive_free),
            "component_clean_dropped_by_2km_distance": len(distance_dropped),
            "historical_by_category": {k: v["n_outside_original_protected"]
                                        for k, v in category_counts.items()},
        },
        "geometry_summary": artifact["geometry_summary"],
        "assertion_summary": {"total": len(assertions), **dict(summary)},
        "assertions": assertions,
        "limits": artifact["limits"],
    }
    OUT_VER.write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n")

    print(f"v2 units={len(selected_units)} clusters={len(out_clusters)} eligible_cells={len(eligible)}")
    print(f"protected_union={len(protected)} historical_nonbase={len(historical_nonbase)} "
          f"component_excluded={len(component_excluded & positive_free)} "
          f"distance_dropped={len(distance_dropped)}")
    print("historical_nonbase_by_category=" + json.dumps(
        {k: v["n_outside_original_protected"] for k, v in category_counts.items()},
        sort_keys=True))
    print(f"min_protected_km={None if min_base is None else min_base['km']} "
          f"min_historical_km={None if min_hist is None else min_hist['km']} "
          f"min_intercluster_km={None if min_intercluster is None else min_intercluster['km']}")
    print("selected_ids=" + ",".join(selected_ids))
    print(f"verdict={verification['overall_verdict']} artifact_sha256={art_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
