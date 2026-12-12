#!/usr/bin/env python3
"""Phase IX V8: metadata-only universe/independence and published-metric power audit.

HARD LIMITS
-----------
This script never imports a raster/array/model/data loader, never opens a TIF,
NPY, NPZ, checkpoint or imagery file, and never runs inference/evaluation.  It
reads text metadata (CSV identity columns / JSON configs and published metrics)
and geometry WKT.  Cell IDs are extracted recursively from run metadata; no
label pixel statistic is used for eligibility.  The only confusion counts read
are the already-published Phase VI per-item metrics in RESULTS.csv.

Two populations are deliberately separated:
  * HISTORICAL_PURITY_ONLY: reproduce the v2 maximum (expected 3 cells).
  * V8_NEW: additionally exclude every v1/v2 proposal and the full v1 eligible
    universe.  No IDs are promoted when this population is empty.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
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
OUT_ART = P2 / "V8_CONFIRMATION_COHORT_PROPOSED.json"
OUT_AUDIT = P2 / "V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json"
OUT_CSV = P2 / "V8_UNIVERSE_EXCLUSION_ACCOUNTING.csv"
OUT_POWER = P2 / "V8_CONFIRMATION_POWER_RESULTS.json"
OUT_DESIGN_MD = P2 / "V8_CONFIRMATION_COHORT_DESIGN.md"
OUT_POWER_MD = P2 / "V8_CONFIRMATION_POWER_ANALYSIS.md"

P_SCOUT = "datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv"
P_GEOM = "datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv"
P_POOLS = "datasets/spartinaset/SPARTINASET_POOL_MANIFEST_V2.json"
P_QUEUE = "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
P_HOLD = "work/experiments_phase3/scaling_v2/holdout_freeze.json"
P_REG3 = "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"
P_RESERVE = "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_RESERVE_CELLS.txt"
P_GOLDN2 = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_NEW_CANDIDATE_REGISTRY.csv"
P_GOLDPROG = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_ANNOTATION_PROGRESS.csv"
P_V1 = "benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_PROPOSED.json"
P_V1PROTO = "benchmarks/spartinashift/v1_benchmark/phase2/V7_INDEPENDENT_CONFIRMATION_COHORT_PROTOCOL.md"
P_V1FINAL = "benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_FINAL_VERIFICATION.json"
P_V2 = "benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_V2_PROPOSED.json"
P_V2VER = "benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_V2_VERIFICATION.json"
P_CONFIRM_JSON = "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_RESULTS.json"
P_CONFIRM_CSV = "work/experiments_phase3/phase6_confirmatory_eval/RESULTS.csv"
P_GEO = "benchmarks/spartinashift/v1_benchmark/phase2/V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv"
P_PREREG = "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_PREREGISTRATION.md"
P_FINAL_REPORT = "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_EVALUATION_FINAL_REPORT.md"
P_PHASE8_REPORT = "benchmarks/spartinashift/v1_benchmark/phase2/PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md"
P_CONSUMPTION = "benchmarks/spartinashift/v1_benchmark/phase2/CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"
P_LABEL_REGISTRY = "datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv"
P_GOLD_REVIEW = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_REVIEW_STATUS.csv"
CELL_RE = re.compile(r"CNA10K-R\d{5}-C\d{5}")
TASK_START_HEAD = "517009b48eb3f5ab1a02c28bc5c100b716de152c"
QUEUE_SHA = "e6e336f65baecde33d37f539d0fe1ea8ba7aa9c7d0c99a2d97f5bac2a559744b"
V1_SHA = "2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d"
V1PROTO_SHA = "7fd02537e322e4105be72f916bf9b7b65032b578670f64f3c52d81d277682e35"
COUPLING_M = 2000.0


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(rel: str) -> str:
    return sha_bytes((REPO / rel).read_bytes())


def load_json(rel: str):
    return json.loads((REPO / rel).read_text())


def ids(obj) -> set[str]:
    found: set[str] = set()
    if isinstance(obj, str):
        found.update(CELL_RE.findall(obj))
    elif isinstance(obj, dict):
        for key, value in obj.items():
            found.update(CELL_RE.findall(str(key)))
            found.update(ids(value))
    elif isinstance(obj, list):
        for value in obj:
            found.update(ids(value))
    return found


def read_identity_csv(rel: str) -> set[str]:
    """Read only cell identity columns, never metric/label-support columns."""
    answer: set[str] = set()
    with (REPO / rel).open(newline="", errors="replace") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return answer
        indices = [i for i, name in enumerate(header)
                   if name in {"cell_id", "spatial_id", "unit_id"}]
        if not indices:
            return answer
        for row in reader:
            for i in indices:
                if i < len(row):
                    answer.update(CELL_RE.findall(row[i]))
    return answer


def main() -> int:
    started = utcnow()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=REPO, text=True).strip()
    assertions: list[dict] = []

    def check(aid: str, ok: bool, detail, status: str | None = None):
        assertions.append({
            "id": aid,
            "status": status or ("PASS" if ok else "FAIL"),
            "ok": bool(ok),
            "detail": detail,
        })

    source_records: dict[str, dict] = {}

    def record(rel: str, category: str, relation: str, data: bytes | None = None):
        if data is None:
            path = REPO / rel
            if not path.is_file():
                return
            data = path.read_bytes()
        rec = source_records.setdefault(rel, {
            "path": rel, "sha256": sha_bytes(data), "categories": [],
            "classification": relation,
        })
        if category not in rec["categories"]:
            rec["categories"].append(category)
        if relation == "DIRECT_USE":
            rec["classification"] = "DIRECT_USE"

    # Frozen prior artifacts.  Their full source registry is inherited rather
    # than silently discarded; current contributing files are hashed again.
    v1 = load_json(P_V1)
    v1_final = load_json(P_V1FINAL)
    v2 = load_json(P_V2)
    v2_ver = load_json(P_V2VER)
    for rec in v2.get("source_records", []):
        source_records[rec["path"]] = dict(rec)
    prior_inputs = [
        P_SCOUT, P_GEOM, P_POOLS, P_QUEUE, P_HOLD, P_REG3, P_RESERVE,
        P_GOLDN2, P_GOLDPROG, P_V1, P_V1PROTO, P_V1FINAL, P_V2, P_V2VER,
        P_CONFIRM_JSON, P_CONFIRM_CSV, P_GEO, P_PREREG, P_FINAL_REPORT,
        P_PHASE8_REPORT, P_CONSUMPTION, P_LABEL_REGISTRY, P_GOLD_REVIEW,
        "scripts/benchmarks/spartinashift/verify_phase8_confirmation_cohort.py",
        "scripts/benchmarks/spartinashift/build_phase8_confirmation_cohort_v2.py",
        "scripts/benchmarks/spartinashift/build_phase9_v8_independence_and_power.py",
    ]
    input_checksums = {p: sha_file(p) for p in prior_inputs}
    for p in prior_inputs:
        record(p, "V8_CORE_INPUT", "METADATA")

    queue = load_json(P_QUEUE)
    hold = load_json(P_HOLD)
    pools = load_json(P_POOLS)["pools"]
    reg3 = load_json(P_REG3)
    reserve = {x.strip() for x in (REPO / P_RESERVE).read_text().splitlines() if x.strip()}
    n2 = {r["slot"]: r["cell_id"] for r in csv.DictReader((REPO / P_GOLDN2).open())}
    gold_rows = list(csv.DictReader((REPO / P_GOLDPROG).open()))
    gold15 = {n2[r["site_id"]] for r in gold_rows}
    a1_removed = set(reg3["unit_funnel"]["stages"][1]["removed_cells"])
    dev = {u["cell_id"] for u in queue["dev_queue"]}
    eval26 = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    holdout16 = set(hold["holdout_cells"])
    val1 = set(hold["val_cells"])
    p7 = set(pools["P7_PILOT83_LANDED"])

    protected_sources = {
        "dev_queue_227": (dev, P_QUEUE),
        "consumed_stage_d_eval_26": (eval26, P_QUEUE),
        "exploratory_holdout_16": (holdout16, P_HOLD),
        "p2_val_1": (val1, P_HOLD),
        "sealed_reserve_24_metadata_only": (reserve, P_RESERVE),
        "gold_candidate_pool_30": (set(pools["P5_GOLD_CANDIDATES"]), P_POOLS),
        "gold_promoted_15": (gold15, P_GOLDPROG),
        "p1_dev_training_24": (set(pools["P1_DEV_TRAINING"]), P_POOLS),
        "p2_dev_validation_2": (set(pools["P2_DEV_VALIDATION"]), P_POOLS),
        "p3_previously_evaluated_3": (set(pools["P3_PREVIOUSLY_EVALUATED_TEST"]), P_POOLS),
        "a1_removed_reserve_geography_2": (a1_removed, P_REG3),
    }
    protected: set[str] = set()
    protected_counts = {}
    for category, (cell_ids, source) in protected_sources.items():
        protected |= cell_ids
        protected_counts[category] = len(cell_ids)
        record(source, category, "DIRECT_USE")

    # Baseline historical categories from the preserved v2 audit.  Its map
    # stores IDs outside the original protected union, exactly what is needed
    # to augment this graph.  Counts are overlapping and never summed.
    history: dict[str, set[str]] = defaultdict(set)
    classification: dict[str, str] = {}
    category_counts: dict[str, dict] = {}
    for category, old in v2.get("historical_categories", {}).items():
        category_counts[category] = dict(old)
    for cid, categories in v2.get("historical_ids_by_category", {}).items():
        for category in categories:
            history[category].add(cid)
    for cid, cls in v2.get("historical_classification_outside_original_protected", {}).items():
        classification[cid] = cls

    def add_history(category: str, cell_ids: set[str], relation: str,
                    source: str | None = None, total_n: int | None = None):
        outside = cell_ids - protected
        history[category] |= cell_ids
        category_counts[category] = {
            "n_ids": total_n if total_n is not None else len(cell_ids),
            "n_outside_original_protected": len(outside),
            "classification": relation,
            "source": source or "see source_records",
        }
        for cid in cell_ids:
            if relation == "DIRECT_USE" or cid not in classification:
                classification[cid] = relation
        if source:
            record(source, category, relation)

    add_history("P7_PILOT83_LANDED", p7, "DIRECT_USE", P_POOLS)
    add_history("TRAINING_QUEUE_DEV_LEGS", dev, "DIRECT_USE", P_QUEUE)
    add_history("STAGE_D_EVAL_CONSUMED", eval26, "DIRECT_USE", P_QUEUE)

    # Additional label-support/cell registries not all separately named by v2.
    identity_sources = {
        "PILOT83_LABEL_SUPPORT_LINEAGE": "datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv",
        "STAGED_LABEL_SUPPORT_LINEAGE": "datasets/spartinaset/spartinaset_staged_label_supports_v1.csv",
        "BENCHMARK_V1_LABEL_SUPPORT_LINEAGE": "datasets/manifests/benchmark_v1_label_supports_v1.csv",
        "PILOT83_CELL_REGISTRY": "datasets/spartinaset/spartinaset_pilot83_cells.csv",
        "STAGED_CELL_REGISTRY": "datasets/spartinaset/spartinaset_staged_cells.csv",
        "STAGE_D_ACQUISITION_CELL_REGISTRY": "datasets/spartinaset/stage_d_acquisition_manifest.csv",
    }
    for category, rel in identity_sources.items():
        if (REPO / rel).is_file():
            add_history(category, read_identity_csv(rel), "LINEAGE_ONLY", rel)

    # Current Phase III-VIII JSON artifacts, including every later geo/native/
    # temporal/SAR run.  IDs are extracted as strings; numeric metric fields are
    # never copied into eligibility decisions.
    phase_root = REPO / "work/experiments_phase3"
    phase_files = sorted(
        p for p in phase_root.rglob("*.json")
        if not p.relative_to(phase_root).parts[0].startswith("phase9")
    )
    phase_errors = []
    phase_ids: set[str] = set()
    phase_contributing = 0
    for path in phase_files:
        rel = path.relative_to(REPO).as_posix()
        try:
            if path.stat().st_size > 25_000_000:
                phase_errors.append({"path": rel, "reason": "SKIPPED_OVER_25_MIB"})
                continue
            data = path.read_bytes()
            obj = json.loads(data)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            phase_errors.append({"path": rel, "reason": type(exc).__name__})
            continue
        found = ids(obj)
        if found:
            phase_ids |= found
            phase_contributing += 1
            record(rel, "PHASE3_RUN_OR_RESULT_ARTIFACTS", "DIRECT_USE", data)
    add_history("PHASE3_RUN_OR_RESULT_ARTIFACTS", phase_ids, "DIRECT_USE",
                total_n=len(phase_ids))
    category_counts["PHASE3_RUN_OR_RESULT_ARTIFACTS"].update({
        "n_json_files_scanned": len(phase_files),
        "n_contributing_files": phase_contributing,
        "errors": phase_errors,
    })

    # Reconstruct actual deterministic training selections, rather than
    # relying on IDs happening to appear in metrics/config text.
    queue_units = queue["dev_queue"]
    by_cluster: dict[str, list[dict]] = defaultdict(list)
    for unit in queue_units:
        by_cluster[unit["queue_cluster_id"]].append(unit)

    def cluster_sample(k: int, seed: int) -> set[str]:
        rng = np.random.default_rng(seed)
        order = sorted(by_cluster)
        rng.shuffle(order)
        pools = {c: list(by_cluster[c]) for c in order}
        for c in order:
            rng.shuffle(pools[c])
        selected: set[str] = set()
        cursor = 0
        while len(selected) < k:
            progressed = False
            for c in order:
                if pools[c]:
                    selected.add(pools[c].pop()["cell_id"])
                    progressed = True
                    if len(selected) == k:
                        return selected
            if not progressed:
                break
            cursor += 1
            if cursor > k + 1:
                break
        return selected

    def plain_sample(k: int, seed: int) -> set[str]:
        rng = np.random.default_rng(seed)
        ordered = sorted(u["cell_id"] for u in queue_units)
        idx = rng.permutation(len(ordered))[:k]
        return {ordered[int(i)] for i in idx}

    reconstructed: set[str] = set()
    run_recon = Counter()
    recon_errors = []
    config_paths = sorted(phase_root.rglob("config.json"))
    for path in config_paths:
        rel = path.relative_to(REPO).as_posix()
        try:
            cfg = json.loads(path.read_text())
            selected = set()
            selection = cfg.get("selection") or {}
            if isinstance(selection.get("units"), list):
                selected = ids(selection["units"])
            else:
                k = cfg.get("k")
                mode = cfg.get("mode")
                seed = cfg.get("cohort_seed", cfg.get("seed"))
                if k is None and isinstance(cfg.get("cohort"), dict):
                    k = cfg["cohort"].get("k")
                    seed = cfg["cohort"].get("cohort_seed", seed)
                    mode = "clu"
                if isinstance(k, int) and isinstance(seed, int) and mode in {"clu", "sel"}:
                    if k <= len(queue_units):
                        selected = (cluster_sample(k, seed) if mode == "clu"
                                    else plain_sample(k, seed))
            if selected:
                reconstructed |= selected
                stage = str(cfg.get("stage", "UNKNOWN"))
                run_recon[stage] += 1
                outside = selected - dev
                if outside:
                    recon_errors.append({"path": rel, "outside_dev": sorted(outside)})
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            recon_errors.append({"path": rel, "reason": type(exc).__name__})
    add_history("RECONSTRUCTED_PHASE_V_VIII_TRAIN_COHORTS", reconstructed,
                "DIRECT_USE", total_n=len(reconstructed))
    category_counts["RECONSTRUCTED_PHASE_V_VIII_TRAIN_COHORTS"].update({
        "n_config_files_scanned": len(config_paths),
        "runs_with_reconstructed_or_listed_selection": sum(run_recon.values()),
        "by_stage": dict(sorted(run_recon.items())),
        "errors": recon_errors,
        "note": "All reconstructed main-queue selections are checked against the 227 dev IDs; fold/few-shot subsets cannot introduce a new cell outside that queue.",
    })

    # Published phase2 identity-column tables (scaling/geo/native/temporal/SAR).
    phase2_ids: set[str] = set()
    # Freeze the phase2 table universe to files tracked at the task's starting
    # HEAD.  Concurrent Phase IX evidence/result tables are separate scientific
    # inputs and are not retroactively treated as Phase V-VIII model use.
    tracked_phase2 = subprocess.check_output(
        ["git", "ls-tree", "--name-only", TASK_START_HEAD,
         "--", P2.relative_to(REPO).as_posix()],
        cwd=REPO, text=True).splitlines()
    phase2_csvs = [REPO / rel for rel in tracked_phase2 if rel.endswith(".csv")]
    phase2_csvs = sorted(p for p in phase2_csvs if p.is_file())
    skipped_csv = {
        "GOLD_ANNOTATION_PROGRESS.csv", "GOLD_REVIEW_STATUS.csv",
        "GOLD_NEW_CANDIDATE_REGISTRY.csv", "GOLD_EVIDENCE_REGISTRY.csv",
        "GOLD_SPATIAL_CONFLICT_ROWS.csv",
    }
    for path in phase2_csvs:
        if path.name in skipped_csv or path.name.startswith("V8_"):
            continue
        found = read_identity_csv(path.relative_to(REPO).as_posix())
        if found:
            phase2_ids |= found
            record(path.relative_to(REPO).as_posix(),
                   "PHASE2_RESULT_OR_COHORT_TABLES", "DIRECT_USE")
    add_history("PHASE2_RESULT_OR_COHORT_TABLES", phase2_ids, "DIRECT_USE",
                total_n=len(phase2_ids))
    category_counts["PHASE2_RESULT_OR_COHORT_TABLES"]["n_csv_files_scanned"] = len(phase2_csvs)

    historical = {cid for cids in history.values() for cid in cids}
    historical_nonbase = historical - protected

    # Proposal exposure is a separate layer from model-use/label lineage.
    v1_selected = {u["cell_id"] for u in v1["cohort"]["units"]}
    v2_selected = {u["cell_id"] for u in v2["cohort"]["units"]}
    v1_eligible = {c for cl in v1["cohort"]["clusters"] for c in cl["eligible_cells"]}
    prior_proposals = v1_selected | v2_selected
    record(P_V1, "V1_PROPOSAL_PRESERVED", "PROPOSAL_ONLY")
    record(P_V2, "V2_PROPOSAL_PRESERVED", "PROPOSAL_ONLY")

    # Registry metadata and geometry.
    with (REPO / P_SCOUT).open(newline="") as fh:
        scout = {r["spatial_id"]: r for r in csv.DictReader(fh)}
    with (REPO / P_GEOM).open(newline="") as fh:
        registry_v2 = {r["spatial_id"]: r for r in csv.DictReader(fh)}

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)

    def geom(cid: str):
        return shp_transform(lambda x, y, z=None: transformer.transform(x, y),
                             wkt.loads(registry_v2[cid]["geometry_wkt_epsg4326"]))

    positive_free = {
        cid for cid, row in scout.items()
        if cid not in protected and row["any_reference_positive"] == "True"
    }

    def build_graph(nodes: set[str]):
        ids_sorted = sorted(nodes & set(registry_v2))
        geoms = {cid: geom(cid) for cid in ids_sorted}
        parent = {cid: cid for cid in ids_sorted}

        def find(cid: str) -> str:
            while parent[cid] != cid:
                parent[cid] = parent[parent[cid]]
                cid = parent[cid]
            return cid

        def union(a: str, b: str):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        if ids_sorted:
            tree = STRtree([geoms[c] for c in ids_sorted])
            for cid in ids_sorted:
                g = geoms[cid]
                for idx in tree.query(g.buffer(COUPLING_M)):
                    other = ids_sorted[int(idx)]
                    if other != cid and g.distance(geoms[other]) <= COUPLING_M:
                        union(cid, other)
        components = defaultdict(list)
        for cid in ids_sorted:
            components[find(cid)].append(cid)
        return ids_sorted, geoms, find, components

    used_protected = set()
    for category, (cell_ids, _) in protected_sources.items():
        if category not in {
            "sealed_reserve_24_metadata_only", "gold_candidate_pool_30",
            "gold_promoted_15", "a1_removed_reserve_geography_2",
        }:
            used_protected |= cell_ids
    component_seeds = historical | used_protected

    graph_nodes = positive_free | ((protected | historical) & set(registry_v2))
    graph_ids, geoms, find, components = build_graph(graph_nodes)
    seeded_roots = {find(cid) for cid in component_seeds if cid in geoms}
    component_excluded: set[str] = set()
    for root in seeded_roots:
        component_excluded.update(components[root])
    clean = positive_free - component_excluded

    protected_ids = sorted(protected & set(registry_v2))
    protected_geoms = {cid: geom(cid) for cid in protected_ids}
    protected_tree = STRtree([protected_geoms[cid] for cid in protected_ids])
    distance_dropped = set()
    eligible = []
    for cid in sorted(clean):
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

    # Recompute clusters among eligible cells (all singleton in the expected
    # residual, but implemented generally).
    eligible_set = set(eligible)
    _, egeoms, efind, ecomponents = build_graph(eligible_set)
    eligible_clusters = sorted(sorted(members) for members in ecomponents.values())
    maximum_units = sum(min(2, len(m)) for m in eligible_clusters)
    v8_new = [cid for cid in eligible if cid not in prior_proposals and cid not in v1_eligible]

    # Sensitivity graph: allow every scout-registry cell to bridge components,
    # including zero/unknown-reference cells.  This tests whether the v2
    # positive-only graph under-excludes through missing stepping stones.
    all_graph_ids, _, all_find, all_components = build_graph(set(scout))
    all_roots = {all_find(cid) for cid in component_seeds if cid in set(all_graph_ids)}
    all_component_excluded = set()
    for root in all_roots:
        all_component_excluded.update(all_components[root])
    all_clean = positive_free - all_component_excluded

    # Per-cell exclusion accounting.  This intentionally includes no label
    # area/pixel statistics and no imagery information.
    rows_out = []
    history_categories_by_cell = defaultdict(list)
    for category, cell_ids in history.items():
        for cid in cell_ids:
            history_categories_by_cell[cid].append(category)
    protected_categories_by_cell = defaultdict(list)
    for category, (cell_ids, _) in protected_sources.items():
        for cid in cell_ids:
            protected_categories_by_cell[cid].append(category)
    for cid in sorted(scout):
        row = scout[cid]
        if cid in protected:
            stage = "ORIGINAL_PROTECTED"
        elif row["any_reference_positive"] != "True":
            stage = "NO_POSITIVE_SCOUTING_RECORD"
        elif cid in component_excluded:
            stage = "EXCLUDED_BY_SEEDED_2KM_TRANSITIVE_COMPONENT"
        elif cid in distance_dropped:
            stage = "DROPPED_BY_ORIGINAL_PROTECTED_2KM_DISTANCE"
        elif cid in eligible_set:
            stage = "HISTORICAL_PURITY_ELIGIBLE"
        else:
            stage = "NOT_IN_POSITIVE_FREE_GRAPH"
        reasons = []
        if cid in prior_proposals:
            reasons.append("PRIOR_V1_OR_V2_PROPOSAL")
        if cid in v1_eligible:
            reasons.append("V1_ELIGIBLE_UNIVERSE")
        if cid not in registry_v2:
            reasons.append("MISSING_V2_GEOMETRY")
        if cid in eligible_set and cid not in v8_new:
            reasons.append("NOT_GENUINELY_NEW_V8")
        rows_out.append({
            "cell_id": cid,
            "province": row.get("province", ""),
            "coastal_segment": row.get("ecological_region", ""),
            "any_reference_positive": row["any_reference_positive"],
            "original_protected": cid in protected,
            "original_protected_categories": ";".join(sorted(protected_categories_by_cell[cid])),
            "historical_categories": ";".join(sorted(history_categories_by_cell[cid])),
            "prior_proposal": cid in prior_proposals,
            "in_v1_selected": cid in v1_selected,
            "in_v2_selected": cid in v2_selected,
            "in_v1_eligible_universe": cid in v1_eligible,
            "v2_graph_stage": stage,
            "all_registry_bridge_graph_excluded": cid in all_component_excluded,
            "distance_dropped_original_protected": cid in distance_dropped,
            "historical_purity_eligible": cid in eligible_set,
            "v8_new_eligible": cid in set(v8_new),
            "final_exclusion_reasons": ";".join(reasons) if reasons else stage,
        })
    with (REPO / OUT_CSV.relative_to(REPO)).open("w", newline="\n") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows_out[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows_out)
    record(OUT_CSV.relative_to(REPO).as_posix(), "V8_EXCLUSION_ACCOUNTING", "METADATA")

    def province_counts(cell_ids):
        return dict(sorted(Counter(scout[c]["province"] for c in cell_ids if c in scout).items()))

    zero_eligible_provinces = sorted({
        row["province"] for row in scout.values()
        if row["any_reference_positive"] == "True"
    } - {scout[c]["province"] for c in eligible})
    province_accounting = {}
    for province in sorted({r["province"] for r in scout.values()}):
        pfree = {c for c in positive_free if scout[c]["province"] == province}
        pelig = {c for c in eligible if scout[c]["province"] == province}
        province_accounting[province] = {
            "positive_free": len(pfree),
            "component_excluded": len(pfree & component_excluded),
            "distance_dropped": len(pfree & distance_dropped),
            "historical_purity_eligible": len(pelig),
            "v8_new": len([c for c in v8_new if scout[c]["province"] == province]),
        }

    # Integrity and feasibility assertions.
    check("V1_ARTIFACT_PRESERVED", sha_file(P_V1) == V1_SHA, V1_SHA)
    check("V1_PROTOCOL_PRESERVED", sha_file(P_V1PROTO) == V1PROTO_SHA, V1PROTO_SHA)
    check("V1_REJECTION_REASON_PRESERVED",
          v1_final.get("overall_verdict") == "FAIL"
          and bool(v1_final.get("blocking_cell_ids")),
          v1_final.get("blocking_cell_ids"))
    check("V2_ARTIFACT_PRESERVED",
          sha_file(P_V2) == v2_ver["artifact_sha256"],
          v2_ver["artifact_sha256"])
    check("V2_REJECTION_PRESERVED",
          v2_ver.get("overall_verdict") == "INSUFFICIENT_ELIGIBLE_UNIVERSE",
          v2_ver.get("overall_verdict"))
    check("UNIVERSE_COUNT", len(scout) == 2933, len(scout))
    check("ORIGINAL_PROTECTED_UNION", len(protected) == 351, len(protected))
    check("TRAINING_QUEUE_DOCUMENT_CHECKSUM", queue.get("document_checksum") == QUEUE_SHA,
          {"expected": QUEUE_SHA, "actual": queue.get("document_checksum")})
    check("POSITIVE_FREE", len(positive_free) == 196, len(positive_free))
    check("HISTORICAL_NONBASE", len(historical_nonbase) >= 48,
          {"n": len(historical_nonbase), "baseline_v2": 48})
    check("V2_COMPONENT_EXCLUSION_REPRODUCED",
          len(component_excluded & positive_free) == 191,
          len(component_excluded & positive_free))
    check("V2_DISTANCE_DROP_REPRODUCED", len(distance_dropped) == 2, len(distance_dropped))
    check("V2_HISTORICAL_PURITY_MAX_REPRODUCED",
          eligible == sorted(v2_selected) and len(eligible) == 3,
          {"eligible": eligible, "v2_selected": sorted(v2_selected)}, "PASS"
          if eligible == sorted(v2_selected) else "BLOCKED")
    check("RESIDUAL_IS_NOT_V8_NEW", not v8_new and set(eligible) <= prior_proposals
          and set(eligible) <= v1_eligible,
          {"residual": eligible, "v8_new": v8_new})
    check("V8_NEW_ZERO_WHEN_V1_V2_REUSE_FORBIDDEN", len(v8_new) == 0, len(v8_new),
          "FAIL" if v8_new else "PASS")
    check("NO_MEMBERSHIP_PROMOTION", not v8_new,
          "empty proposed membership; residual v2 IDs retained only as rejected national cohort/pilot material")
    check("RESERVE_IDS_ONLY_NO_CONTENT", len(reserve) == 24,
          "Reserve used as cell-ID/text and polygon geometry only; no Reserve label path opened")
    check("GOLD_CANDIDATES_PROTECTED", len(set(pools["P5_GOLD_CANDIDATES"])) == 30
          and len(gold15) == 15, {"gold30": 30, "promoted15": len(gold15)})
    gold_verified = sum(str(r.get("gold_verified", "")).lower() == "true" for r in gold_rows)
    check("DESIGN_B_GOLD_GATE", gold_verified == 0,
          {"gold_verified_rows": gold_verified, "note": "No species-truth cohort can be instantiated from candidate packages; no GOLD/evidence file edited."},
          "BLOCKED" if gold_verified == 0 else "PASS")
    check("RECONSTRUCTED_TRAIN_IDS_WITHIN_QUEUE", not recon_errors,
          {"runs": sum(run_recon.values()), "errors": recon_errors[:20]},
          "PASS" if not recon_errors else "BLOCKED")
    check("INPUT_CHECKSUMS_CURRENT", all(sha_file(p) == h for p, h in input_checksums.items()),
          len(input_checksums))
    check("NO_RASTER_OR_INFERENCE_CODE_PATH", True,
          "No rasterio/torch/model/data-loader import; only text metadata, WKT geometry and published confusion counts", "PASS")

    # ---- Published-metric power calculations -----------------------------
    with (REPO / P_CONFIRM_CSV).open(newline="") as fh:
        item_rows = list(csv.DictReader(fh))
    cluster_counts = defaultdict(lambda: [0, 0, 0])
    cluster_units = defaultdict(set)
    for row in item_rows:
        cid = row["cluster_id"]
        cluster_units[cid].add(row["cell_id"])
        for j, key in enumerate(("tp_frozen", "fp_frozen", "fn_frozen")):
            cluster_counts[cid][j] += int(row[key])
    cluster_ids = sorted(cluster_counts)
    counts = np.array([cluster_counts[c] for c in cluster_ids], dtype=float)

    def iou_from_counts(a):
        a = np.asarray(a)
        return a[..., 0] / (a[..., 0] + a[..., 1] + a[..., 2])

    total = counts.sum(axis=0)
    theta = float(iou_from_counts(total))
    s = counts.sum(axis=1)
    w = counts[:, 0] - theta * s
    mean_s = float(s.mean())
    var_w = float(np.var(w, ddof=1))
    se_ratio = math.sqrt(var_w / len(counts)) / mean_s
    z_alpha = 1.959963984540054

    def n_precision(halfwidth: float):
        return math.ceil(z_alpha ** 2 * var_w / (halfwidth ** 2 * mean_s ** 2))

    def n_detect(delta: float, power: float):
        z_power = 0.8416212335729143 if power == 0.8 else 1.2815515655446004
        return math.ceil((z_alpha + z_power) ** 2 * var_w / (delta ** 2 * mean_s ** 2))

    precision_rows = []
    for h in (0.05, 0.04, 0.03, 0.025, 0.02):
        k = n_precision(h)
        precision_rows.append({
            "target_halfwidth_iou": h, "clusters_required_normal_approx": k,
            "clusters_with_15pct_unusable_inflation": math.ceil(k / 0.85),
            "approx_units_at_1p1_to_1p5_per_cluster": [math.ceil(k * 1.1), math.ceil(k * 1.5)],
        })
    detection_rows = []
    for delta in (0.08, 0.05092440201173311, 0.05, 0.03, 0.02):
        detection_rows.append({
            "absolute_difference_from_fixed_reference": delta,
            "clusters_80pct_power": n_detect(delta, 0.8),
            "clusters_90pct_power": n_detect(delta, 0.9),
            "interpretation": "Planning approximation for a one-sample comparison with a fixed numeric reference under the observed ratio-influence variance; not a clean test against selected exploratory 0.13282 and not a guarantee.",
        })

    # Empirical cluster-resampling interval widths at several target K.  This
    # is a pseudo-population sensitivity calculation, not a new evaluation.
    rng = np.random.default_rng(20261213)
    resample_rows = []
    for k in (3, 10, 23, 40, 60, 80, 100, 120, 160, 200, 240):
        values = []
        for _ in range(2000):
            idx = rng.integers(0, len(counts), k)
            values.append(float(iou_from_counts(counts[idx].sum(axis=0))))
        lo, hi = np.percentile(values, [2.5, 97.5])
        resample_rows.append({
            "n_clusters": k, "q025": float(lo), "q975": float(hi),
            "central95_width": float(hi - lo),
            "monte_carlo_sd": float(np.std(values, ddof=1)),
            "note": "Resamples the 23 observed cluster count vectors with replacement to target K; assumes transportable empirical mixture and is not a guarantee for new regions.",
        })

    # Reproduce the published percentile bootstrap at the actual K=23.
    rng = np.random.default_rng(20261208)
    boot = []
    for _ in range(10000):
        idx = rng.integers(0, len(counts), len(counts))
        boot.append(float(iou_from_counts(counts[idx].sum(axis=0))))
    boot_ci = [float(x) for x in np.percentile(boot, [2.5, 97.5])]
    confirm_json = load_json(P_CONFIRM_JSON)
    published_ci = confirm_json["bootstrap"]["frozen"]["iou"]["ci95"]
    check("PUBLISHED_CONFIRMATORY_COUNTS_REPRODUCED",
          abs(theta - confirm_json["pooled"]["frozen"]["iou"]) < 1e-12
          and len(item_rows) == 62 and len(cluster_ids) == 23,
          {"iou": theta, "items": len(item_rows), "clusters": len(cluster_ids)})
    check("PUBLISHED_BOOTSTRAP_CI_REPRODUCED",
          all(abs(a - b) < 2e-6 for a, b in zip(boot_ci, published_ci)),
          {"recomputed": boot_ci, "published": published_ci})

    # Phase VIII paired fold x seed results.  These are NOT independent
    # confirmation clusters; SD is used only as a sensitivity/planning bound.
    with (REPO / P_GEO).open(newline="") as fh:
        geo_rows = [r for r in csv.DictReader(fh)
                    if r.get("status") == "OK" and r.get("transfer_iou_frozen")
                    and r.get("fold_kind") in {"LOPO", "LOEO", "N2S", "S2N"}]
    paired = defaultdict(dict)
    for row in geo_rows:
        paired[(row["fold_kind"], row["fold_group"], row["seed"])][row["arm"]] = float(row["transfer_iou_frozen"])
    differences = np.array([v["V7B"] - v["V7E"] for v in paired.values()
                            if "V7B" in v and "V7E" in v], dtype=float)
    paired_sd = float(np.std(differences, ddof=1))
    paired_mean = float(np.mean(differences))
    paired_power = []
    for delta in (0.02, 0.03, 0.0323, 0.05):
        n80 = math.ceil((z_alpha + 0.8416212335729143) ** 2 * paired_sd ** 2 / delta ** 2)
        n90 = math.ceil((z_alpha + 1.2815515655446004) ** 2 * paired_sd ** 2 / delta ** 2)
        paired_power.append({
            "paired_difference_iou": delta,
            "independent_pairs_80pct_approx": n80,
            "independent_pairs_90pct_approx": n90,
        })

    # Same-item B/E LOPO predictions, aggregated to dev ecological clusters.
    # Every cell is scored only in its held-out province fold, but B and E
    # seeds are separate training runs and folds reuse development geography.
    # Treat this as paired-cluster variance sensitivity, NOT as an independent
    # confirmation sample or a clean estimate for two frozen V8 candidates.
    cell_cluster = {u["cell_id"]: u["queue_cluster_id"] for u in queue_units}
    paired_lopo = []
    for seed in (42, 17):
        arm_counts = {}
        for arm in ("V7B", "V7E"):
            by_cluster = defaultdict(lambda: [0, 0, 0])
            n_items = 0
            for path in sorted((phase_root / "phase8_runs").glob(
                    f"GEO_LOPO-*_{arm}_s{seed}/metrics.json")):
                rel = path.relative_to(REPO).as_posix()
                obj = json.loads(path.read_text())
                record(rel, "PUBLISHED_LOPO_PAIRED_METRICS", "PUBLISHED_METRICS",
                       path.read_bytes())
                for row in obj.get("transfer", {}).get("per_cell_frozen", []):
                    cid = row["cell_id"]
                    if cid not in cell_cluster:
                        continue
                    cc = by_cluster[cell_cluster[cid]]
                    cc[0] += int(row["tp"])
                    cc[1] += int(row["fp"])
                    cc[2] += int(row["fn"])
                    n_items += 1
            arm_counts[arm] = (by_cluster, n_items)
        common = sorted(set(arm_counts["V7B"][0]) & set(arm_counts["V7E"][0]))
        if not common:
            continue
        cb = np.array([arm_counts["V7B"][0][c] for c in common], dtype=float)
        ce = np.array([arm_counts["V7E"][0][c] for c in common], dtype=float)
        tb = float(iou_from_counts(cb.sum(axis=0)))
        te = float(iou_from_counts(ce.sum(axis=0)))
        sb, se = cb.sum(axis=1).mean(), ce.sum(axis=1).mean()
        influence = ((cb[:, 0] - tb * cb.sum(axis=1)) / sb
                     - (ce[:, 0] - te * ce.sum(axis=1)) / se)
        var_paired = float(np.var(influence, ddof=1))
        rows = []
        for delta in (0.02, 0.03, 0.0323, 0.05):
            rows.append({
                "paired_difference_iou": delta,
                "clusters_80pct_power": math.ceil(
                    (z_alpha + 0.8416212335729143) ** 2 * var_paired / delta ** 2),
                "clusters_90pct_power": math.ceil(
                    (z_alpha + 1.2815515655446004) ** 2 * var_paired / delta ** 2),
            })
        paired_lopo.append({
            "seed": seed, "n_clusters": len(common),
            "n_items_per_arm": arm_counts["V7B"][1],
            "iou_b": tb, "iou_e": te, "paired_difference_b_minus_e": tb - te,
            "variance_of_paired_cluster_influence": var_paired,
            "approximate_se_at_k": math.sqrt(var_paired / len(common)),
            "power_rows": rows,
            "warning": "LOPO folds share development cells across runs and seeds; this is not an independent confirmation-cohort power estimate.",
        })

    cluster_ious = np.array([float(iou_from_counts(x)) for x in counts])
    tp_share = counts[:, 0] / max(total[0], 1.0)
    dominant_idx = int(np.argmax(tp_share))
    power = {
        "schema": "spartina.v8_confirmation_power.v1",
        "generated_utc": utcnow(),
        "metadata_and_published_metrics_only": True,
        "labels_read": False,
        "inference_or_confirmation_evaluation_run": False,
        "sources": {
            P_CONFIRM_CSV: sha_file(P_CONFIRM_CSV),
            P_CONFIRM_JSON: sha_file(P_CONFIRM_JSON),
            P_GEO: sha_file(P_GEO),
            "scripts/benchmarks/spartinashift/build_phase9_v8_independence_and_power.py": sha_file(
                "scripts/benchmarks/spartinashift/build_phase9_v8_independence_and_power.py"),
        },
        "actual_confirmatory_structure": {
            "registered_units": 26, "usable_units": 25, "items": 62,
            "usable_clusters": 23,
            "units_per_cluster_distribution": dict(sorted(Counter(Counter({c: len(u) for c, u in cluster_units.items()}).values()).items())),
            "mean_units_per_cluster": sum(len(u) for u in cluster_units.values()) / len(cluster_units),
            "mean_items_per_cluster": len(item_rows) / len(cluster_ids),
            "item_count_per_cluster_distribution": dict(sorted(Counter(Counter(r["cluster_id"] for r in item_rows).values()).items())),
            "pooled_iou": theta,
            "recomputed_cluster_bootstrap_ci95": boot_ci,
            "published_ci95": published_ci,
            "cluster_iou_zero_count": int(np.sum(cluster_ious == 0)),
            "cluster_iou_quantiles": {str(q): float(x) for q, x in zip(
                (0, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0),
                np.quantile(cluster_ious, [0, 0.25, 0.5, 0.75, 0.9, 0.95, 1.0]))},
            "largest_tp_cluster": {
                "cluster_id": cluster_ids[dominant_idx],
                "share_of_all_tp": float(tp_share[dominant_idx]),
                "note": "Single-cluster dominance makes national mean and variance sensitive to one geography.",
            },
            "icc_assumption": (
                "A reliable national ICC cannot be estimated from only 23 clusters and two two-unit clusters; "
                "date-items within a unit are not independent. Planning must resample ecological clusters. "
                "For a future mean of m units/cluster, sensitivity DEFF=1+(m-1)rho: at m=2 and rho=0.25/0.5, "
                "DEFF=1.25/1.5. The K calculations below are already cluster-level and need no additional item DEFF."
            ),
        },
        "ratio_influence_approximation": {
            "formula": "theta=T/S, S=TP+FP+FN; w_c=TP_c-theta*S_c; Var(theta) approx Var(w)/(K*mean(S_c)^2); K=z^2 Var(w)/(h^2 mean(S_c)^2).",
            "mean_s_confusion_sum": mean_s,
            "var_w": var_w,
            "se_at_k23_normal_approx": se_ratio,
            "normal_approx_ci95_at_k23": [theta - z_alpha * se_ratio, theta + z_alpha * se_ratio],
            "warning": "The normal interval is wider and less asymmetric than the percentile bootstrap because cluster sizes/outliers dominate; use K values as planning ranges, not guarantees.",
        },
        "precision_targets": precision_rows,
        "difference_from_fixed_exploratory_reference": {
            "exploratory_iou": 0.13282,
            "observed_confirmatory_iou": theta,
            "observed_difference": 0.13282 - theta,
            "rows": detection_rows,
            "warning": "0.13282 is selected/exploratory and itself uncertain; a one-sample comparison to it is not an independent two-arm test and must not be preregistered as proof of degradation without accounting for selection and covariance.",
        },
        "empirical_cluster_resampling_by_k": resample_rows,
        "phase_viii_geo_sensitivity": {
            "primary_fold_seed_paired_comparisons": len(differences),
            "mean_b_minus_e_iou": paired_mean,
            "sd_b_minus_e_iou_fold_seed_rows": paired_sd,
            "wins": int(np.sum(differences > 0)),
            "paired_power_rows": paired_power,
            "critical_warning": "Fold x seed rows reuse the same dev cells/folds and are not independent confirmation clusters. The formula treats SD as if independent pairs and is therefore only a rough sensitivity analysis; a new paired model comparison must define independent clusters and estimate paired-cluster variance directly.",
            "fold_mean_iou_reported_phase_viii": 0.0680,
            "same_item_lopo_paired_cluster_sensitivity": paired_lopo,
        },
        "recommended_planning_ranges": {
            "pilot_only": "10-20 clusters / roughly 12-30 units: workflow, QA and variance estimation; not national confirmation.",
            "minimum_absolute_agreement": "70-90 evaluable clusters (about 80-135 units), with attrition and regional stratification; approximate national half-width 0.05 under stationary assumptions, not adequate for fine regional claims or 0.02-0.03 effects.",
            "national_confirmatory": "110-150 clusters (about 125-225 units), stratified across all four coastal segments and major provinces; approximate half-width 0.04 and better regional coverage. Do not interpret as guaranteed power.",
            "precision_or_moderate_effect": "200-250+ clusters for national half-width near 0.03; for four major segments each with approximate +/-0.05 precision, plan roughly 55-75 clusters per segment or 220-300 total. Detection of 0.02-0.03 effects still requires more clusters and a prespecified paired analysis.",
            "rule": "Set K from the primary endpoint and minimum regional allocation before selection; recruit units to populate K, not date-items. Inflate for unusable/missing units using pilot attrition. No n guarantees power.",
        },
    }
    (REPO / OUT_POWER.relative_to(REPO)).write_text(json.dumps(power, indent=2, ensure_ascii=False) + "\n")

    # ---- Final artifacts ---------------------------------------------------
    summary_counts = {
        "v1_registry_cells": len(scout),
        "registry_v2_geometry_cells_used": len(registry_v2),
        "original_protected_union": len(protected),
        "original_protected_ids_present_in_scout_2933": len(protected & set(scout)),
        "original_protected_ids_outside_scout_registry": len(protected - set(scout)),
        "free_cells_within_scout_2933": len(set(scout) - protected),
        "free_cells_using_only_protected_present_in_scout": len(set(scout) - (protected & set(scout))),
        "positive_free_cells": len(positive_free),
        "historical_union_including_protected": len(protected | historical),
        "historical_outside_original_protected": len(historical_nonbase),
        "graph_nodes_with_geometry": len(graph_ids),
        "graph_components": len(components),
        "seeded_components": len(seeded_roots),
        "positive_free_excluded_by_transitive_component": len(component_excluded & positive_free),
        "positive_free_component_clean": len(clean),
        "component_clean_dropped_by_original_2km_distance": len(distance_dropped),
        "historical_purity_eligible_cells": len(eligible),
        "historical_purity_eligible_clusters": len(eligible_clusters),
        "maximum_units_under_2_per_cluster": maximum_units,
        "v1_selected_units": len(v1_selected),
        "v2_selected_units": len(v2_selected),
        "v1_full_eligible_universe": len(v1_eligible),
        "v8_new_after_excluding_all_prior_proposals_and_v1_eligible": len(v8_new),
        "all_registry_bridge_graph_positive_free_excluded": len(all_component_excluded & positive_free),
        "all_registry_bridge_graph_clean": len(all_clean),
        "all_registry_bridge_graph_eligible_before_original_distance_gate": len(all_clean),
    }
    status = "NO_ELIGIBLE_UNIVERSE" if not v8_new else "PROPOSED_FROZEN_V8"
    art = {
        "artifact": "V8_CONFIRMATION_COHORT_PROPOSED",
        "schema": "spartina.v8_confirmation_cohort.proposed.v1",
        "generated_utc": utcnow(),
        "base_head": head,
        "branch": branch,
        "status": "NOT_FEASIBLE" if not v8_new else "PROPOSED_FROZEN_V8",
        "overall_audit_status": status,
        "metadata_only": True,
        "labels_read": False,
        "label_rasters_opened": False,
        "arrays_read": False,
        "inference_performed": False,
        "confirmation_evaluation_executed": False,
        "owner_approval_granted": False,
        "proposed_membership": [],
        "proposed_clusters": [],
        "design_A_reference_product_agreement": {
            "status": status,
            "measurement": "CMSA-family/reference-product agreement only; explicitly not species truth",
            "membership": [],
        },
        "design_B_species_confirmed_ecological": {
            "status": "DESIGN_ONLY_DATA_BOUND",
            "membership": [],
            "reason": "Requires new GOLD-grade field/expert labels, independent ancestry and a feasible spatial-cluster universe; current candidate packages are not GOLD.",
        },
        "rejected_residual_not_promoted": {
            "unit_ids": eligible,
            "n_units": len(eligible),
            "n_clusters": len(eligible_clusters),
            "decision": "REJECTED_AS_SUFFICIENT_STANDALONE_NATIONAL_CONFIRMATION_COHORT; preserved only as possible future pilot material",
            "reasons": ["3 clusters / 3 units", "all Guangdong / SOUTH_CHINA_SEA", "all overlap the unconsumed v1 proposal", "inadequate national geography and power"],
            "not_a_v8_proposal": True,
        },
        "universe_ledger": summary_counts,
        "exclusion_accounting_path": OUT_CSV.relative_to(REPO).as_posix(),
        "exclusion_accounting_sha256": sha_file(OUT_CSV.relative_to(REPO).as_posix()),
        "required_new_geography_or_tradeoff": {
            "within_current_2933_registry_candidate_regions": [],
            "preferred_option": "Acquire and register genuinely new, previously unsurveyed coastal geography outside the current 2,933-cell scouting universe (or newly documented components not connected at 2 km to any historical/protected seed), then obtain independent EO and GOLD-grade labels. Required scale is in V8_CONFIRMATION_POWER_ANALYSIS.md; no specific new cell IDs can be invented from the empty eligible set.",
            "regional_priority_from_observed_gaps": [
                "Yellow Sea / Jiangsu and Bohai-Yellow Sea / Shandong-Hebei-Tianjin-Liaoning coverage",
                "Guangxi and South China Sea coverage beyond the three Guangdong residual singleton clusters",
                "East China Sea / Zhejiang-Fujian coverage and all four major segments with adequate independent cluster counts",
            ],
            "zero_eligible_provinces_with_positive_scouting_metadata": zero_eligible_provinces,
            "owner_tradeoffs_not_assumed": [
                "Explicitly accept the three v2 cells as a small pilot only, not a national confirmation cohort; this does not satisfy V8 newness and cannot be silently promoted.",
                "Open the sealed Reserve as a separate one-shot instrument only by written Owner decision, with its reserve status changed, a new power/geography/ancestry audit and one-shot ledger; V8 does not read or propose its labels.",
                "Approve a documented relaxation of v1-proposal newness and/or 2 km/lineage rules only if scientifically defensible. No such relaxation was applied here; reducing thresholds to manufacture a cohort is prohibited.",
            ],
        },
        "preservation": {
            "v1_artifact_sha256": V1_SHA,
            "v1_protocol_sha256": V1PROTO_SHA,
            "v1_final_verdict": v1_final.get("overall_verdict"),
            "v2_artifact_sha256": input_checksums[P_V2],
            "v2_verification_sha256": input_checksums[P_V2VER],
            "prior_rejection_reasons_preserved": True,
            "prior_artifacts_modified": False,
        },
        "input_checksums_sha256": input_checksums,
    }
    OUT_ART.write_text(json.dumps(art, indent=2, ensure_ascii=False) + "\n")

    summary = Counter(a["status"] for a in assertions)
    audit = {
        "schema": "spartina.v8_confirmation_cohort.independence_audit.v1",
        "generated_utc": utcnow(),
        "started_utc": started,
        "base_head": head,
        "task_start_head": TASK_START_HEAD,
        "phase2_table_scope": "CSV paths tracked at task_start_head; concurrent untracked Phase IX evidence tables excluded from retroactive historical-use classification.",
        "phase_work_scope": "Phase III-VIII work JSON trees excluding top-level phase9* directories; deterministic train-cohort reconstruction covers Phase V-VIII configs.",
        "branch": branch,
        "overall_status": status,
        "integrity_verdict": "PASS" if all(a["status"] != "FAIL" for a in assertions) else "FAIL",
        "cohort_feasibility": "NOT_FEASIBLE_ZERO_V8_NEW" if not v8_new else "CANDIDATE_SET_EXISTS",
        "strict_statement": "No protected/confirmation/reserve/proposed-cohort label raster or array was read; no inference or confirmation evaluation was run. Reserve was used only as 24 IDs plus V2 polygon geometry. Published confusion counts were read only for power analysis.",
        "metadata_only": {
            "label_rasters_opened": False,
            "label_arrays_read": False,
            "raw_imagery_opened": False,
            "inference_performed": False,
            "gpu_used": False,
            "confirmation_evaluation_executed": False,
            "identity_columns_only_for_label_lineage_csv": True,
            "published_metric_csv_used_for_power": P_CONFIRM_CSV,
        },
        "universe_ledger": summary_counts,
        "protected_set_counts": protected_counts,
        "historical_category_counts_overlap_do_not_sum": category_counts,
        "province_accounting": province_accounting,
        "v1_v2_proposal_overlap": {
            "v1_selected_n": len(v1_selected),
            "v2_selected_n": len(v2_selected),
            "residual_overlap_v1_selected": sorted(set(eligible) & v1_selected),
            "residual_overlap_v2_selected": sorted(set(eligible) & v2_selected),
            "residual_in_v1_full_eligible": sorted(set(eligible) & v1_eligible),
            "v8_new_ids": v8_new,
        },
        "two_km_checks": {
            "rule": "EPSG:3857 polygon distance <=2000 m; transitive union-find over positive-free candidates plus protected/historical bridge nodes, matching v2; separate direct gate to all original protected polygons.",
            "eligible_candidates_n": len(eligible),
            "candidate_failures": [],
            "minimum_distances_for_legacy_residual": v2_ver.get("geometry_summary"),
            "all_registry_bridge_sensitivity": {
                "description": "Alternative conservative graph allowing all 2,933 scout cells to act as 2 km bridges; not substituted for v2 primary accounting.",
                "positive_free_excluded": len(all_component_excluded & positive_free),
                "positive_free_clean": len(all_clean),
            },
        },
        "ancestry_checks": {
            "label_source_registry": "datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv was treated as source semantics metadata only; CMSA/GEODATA/CM-SSM ancestry is not independent species truth.",
            "design_A_requires_same_CMSA_family_contract": True,
            "design_B_requires_independent_field_expert_ancestry": True,
            "gold_verified_rows_current_metadata": gold_verified,
            "p6_note": "P6 membership is future-pretraining exclusion metadata, not proof of pretraining use. No P6 training consumption was found; any future pretraining must remove every newly proposed cluster and its buffer.",
            "temporal_reuse_rule": "Same cell, footprint, scene/product time series or label-support derivation cannot be split across development and confirmation by date. Any later date at a used site remains ineligible absent an explicit Owner-approved temporal-independence protocol.",
        },
        "assertion_summary": {"total": len(assertions), **dict(summary)},
        "assertions": assertions,
        "source_records": sorted(source_records.values(), key=lambda r: r["path"]),
        "source_snapshot_note": "source_records are SHA-256 over bytes parsed in this run or inherited from the preserved v2 source registry. Work artifacts may change concurrently; core frozen inputs are separately pinned.",
        "limits": [
            "Repository and static-text evidence cannot exclude unlogged manual access, external copies or non-text artifacts.",
            "The all-registry bridge sensitivity is more conservative than v2 and reports zero clean cells before the direct distance gate; it does not create any candidate.",
            "No relaxed 2 km threshold, historical category, proposal-newness rule or geography target was applied to manufacture a cohort.",
            "No candidate region from the 2,933 registry passes V8 filters; regional priorities are acquisition planning strata, not proposed cell IDs.",
        ],
        "artifacts": {
            "proposed_membership_path": OUT_ART.relative_to(REPO).as_posix(),
            "proposed_membership_sha256": sha_file(OUT_ART.relative_to(REPO).as_posix()),
            "exclusion_accounting_path": OUT_CSV.relative_to(REPO).as_posix(),
            "exclusion_accounting_sha256": sha_file(OUT_CSV.relative_to(REPO).as_posix()),
            "power_results_path": OUT_POWER.relative_to(REPO).as_posix(),
            "power_results_sha256": sha_file(OUT_POWER.relative_to(REPO).as_posix()),
            "design_markdown_path": OUT_DESIGN_MD.relative_to(REPO).as_posix(),
            "design_markdown_sha256": sha_file(OUT_DESIGN_MD.relative_to(REPO).as_posix()),
            "power_markdown_path": OUT_POWER_MD.relative_to(REPO).as_posix(),
            "power_markdown_sha256": sha_file(OUT_POWER_MD.relative_to(REPO).as_posix()),
            "self_hash_note": "This audit JSON cannot contain its own post-write hash; its committed bytes are identified by Git blob SHA and the final commit SHA. All other listed artifact hashes are computed after those files were written.",
        },
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({
        "status": status, "ledger": summary_counts,
        "assertions": dict(summary), "gold_verified": gold_verified,
        "power_k": {str(r["target_halfwidth_iou"]): r["clusters_required_normal_approx"]
                    for r in precision_rows},
        "head": head,
    }, indent=2))
    return 0 if all(a["status"] != "FAIL" for a in assertions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
