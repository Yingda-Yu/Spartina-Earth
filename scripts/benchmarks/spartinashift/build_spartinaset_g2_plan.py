#!/usr/bin/env python3
"""SpartinaSet G2 (Phase V management observation) -- acquisition selection.

Stage D analog of build_spartinaset_stage_d_plan.py, scoped to the frozen
management-observation plan `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json`
(checksum 36fcb13e..., 5 pilot cells x years [2024, 2025] autumn). Selects,
for each cell-year, with no model or label input:

* S2: up to 3 same-datatake events, one per predeclared phenology tertile
  (E/M/L, DOY 260-320), each passing the >= 0.95 ACTUAL observed-mask gate
  on the locked export grid -- the exact v0.2 Phase D rule set (pilot83
  conventions copied verbatim except years; thresholds never widened).
* S1: per selected S2 event, the ASC/DESC pairing scan with primary
  <= 7 d and s1_dualpol_valid_v2 actual-mask gate >= 0.95 -- the exact
  v0.2 Phase G rule set.

No Landsat selection (matches pilot83 / Stage D label-support eras).
Reuses the Issue #19 V2 primitives and v0.2 selection code paths verbatim
-- nothing is forked. GEE is used for metadata-scale reduceRegion coverage
evidence only. Runs only with SPARTINA_G2_SELECT=1 and SPARTINA_GEE_PROJECT.

Outputs (resumable per cell-year progress; freeze is a separate step):
  work/spartinaset/g2/plan/G2_S2_ACQUISITION_PLAN.{json,csv}
  work/spartinaset/g2/plan/G2_S1_PAIRING_LEDGER.{json,csv}
  work/spartinaset/g2/derived/g2_acquisition_progress.json
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts/data/national"))

import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402

from spartina.benchmark.v02 import acquisition as A  # noqa: E402
from spartina.data.gee.auth import configured_project, initialize  # noqa: E402
from spartina.data.national.geometry import cell_polygon_wgs84  # noqa: E402
from spartina.data.national.grid import GridKind, GridSpec, parse_cell_id  # noqa: E402

PLAN_JSON = (REPO_ROOT / "datasets/spartinaset"
             / "G2_MANAGEMENT_OBSERVATION_PLAN.json")
REGISTRY_CSV = (REPO_ROOT / "datasets/manifests"
                / "china_coastal_cells_v1_1_core_frozen.csv")
CENSUS_DIR = REPO_ROOT / "work/national/census_r1/products"
CELL_EVENTS = CENSUS_DIR / "china_cell_event_census_v0_1.parquet"
SCENE_TABLE = CENSUS_DIR / "china_eo_scene_census_v0_1.parquet"
SUPERSESSION_DOC = (
    REPO_ROOT / "docs/data/national/CHINA_EO_CENSUS_SUPERSESSION_v0_1.json")
MGRS_GPKG = REPO_ROOT / "work/national/footprints/mgrs_china_coast_v0_1.gpkg"

WORK = REPO_ROOT / "work/spartinaset/g2"
CACHE_JSON = WORK / "g2_coverage_cache.json"
PROGRESS_JSON = WORK / "derived/g2_acquisition_progress.json"
PLAN_DIR = WORK / "plan"
OUT_S2_JSON = PLAN_DIR / "G2_S2_ACQUISITION_PLAN.json"
OUT_S2_CSV = PLAN_DIR / "g2_s2_acquisition_plan.csv"
OUT_G_JSON = PLAN_DIR / "G2_S1_PAIRING_LEDGER.json"
OUT_G_CSV = PLAN_DIR / "g2_s1_pairing_ledger.csv"

G2_SELECTION = "SPARTINASET_G2_MANAGEMENT_OBSERVATION"
#: Owner authorization recorded verbatim from the Phase V task addendum.
OWNER_AUTHORIZATION = (
    "Phase V addendum 2026-12-06/07: G2 submission authorized after Stage D "
    "export campaign completion (813/813 landed, QA_PASS)")

LANDSAT_SENSORS = ("landsat5", "landsat7", "landsat8")  # census lookup only

S2_CSV_COLUMNS = [
    "cell_id", "management_event", "year", "tertile", "status", "event_id",
    "event_utc", "doy", "cloud_fraction", "actual_observed_fraction",
    "evidence_source", "scene_ids", "product_ids_source", "mgrs_tiles",
    "member_scene_count", "platform", "n_candidates_evaluated"]
G_CSV_COLUMNS = [
    "cell_id", "management_event", "year", "tertile", "s2_event_id",
    "s2_doy", "status", "pair_token", "s1_event_id", "s1_scene_id",
    "s1_doy", "gap_days", "pass", "relative_orbit", "platform",
    "actual_observed_fraction", "evidence_source",
    "best_primary_window_gap_days", "n_evaluated_asc", "n_evaluated_desc"]


def _load_module(name: str, rel_path: str) -> Any:
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, check=True,
            capture_output=True, text=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "UNKNOWN"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _g_csv_row(rec: dict[str, Any]) -> dict[str, Any]:
    scans = {p["pass"]: p for p in rec["pass_scans"]}
    row = {k: rec.get(k) for k in G_CSV_COLUMNS}
    row["n_evaluated_asc"] = scans.get("ASC", {}).get("n_evaluated", 0)
    row["n_evaluated_desc"] = scans.get("DESC", {}).get("n_evaluated", 0)
    return row


def process_cell_year(
    cell_id: str, year: int, management_event: str, *,
    ee: Any, v2: Any, p19: Any,
    ce: pd.DataFrame, scene_lookup: dict[str, pd.DataFrame],
    tiles_by_cell: dict[str, set[str]], tile_geom: dict[str, Any],
    s2_scenes: pd.DataFrame, panel: pd.DataFrame, cache: Any,
) -> dict[str, Any]:
    grid, region, _zone = p19.product_grid(
        {"cell_id": cell_id, "sensor": "sentinel2"}, panel)
    grid_s1, region_s1, _z1 = p19.product_grid(
        {"cell_id": cell_id, "sensor": "sentinel1"}, panel)

    def eval_s2(cand: dict[str, Any]) -> dict[str, Any]:
        scenes = str(cand["scene_ids"]).split("|")
        date = str(cand["utc"])[:10]
        key = f"G2S2|{cell_id}|{year}|" + "|".join(scenes)
        hit: dict[str, Any] | None = cache.get(key)
        if hit is None:
            hit = v2.live_s2_fraction(ee, scenes, date, grid, region)
            hit["evidence_source"] = "LIVE_GEE_EXPORT_GRID"
            cache.put(key, hit)
        return hit

    def eval_s1(cand: dict[str, Any]) -> dict[str, Any]:
        scene = str(cand["scene_id"])
        date = str(cand["utc"])[:10]
        key = f"G2S1|{cell_id}|{year}|{scene}"
        hit: dict[str, Any] | None = cache.get(key)
        if hit is None:
            hit = v2.live_s1_fraction(ee, scene, date, grid_s1, region_s1)
            hit["evidence_source"] = "LIVE_GEE_EXPORT_GRID"
            cache.put(key, hit)
        frac = float(hit["fraction"])
        floor_frac = float(hit["s1_floor_check_fraction"])
        if (frac >= A.ACTUAL_MASK_GATE) != (
                floor_frac >= A.ACTUAL_MASK_GATE):
            raise RuntimeError(
                f"STOP_OWNER_REVIEW: S1 dualpol mask ({frac:.4f}) and "
                f"literal > -70 dB check ({floor_frac:.4f}) disagree on "
                f"the {A.ACTUAL_MASK_GATE:.2f} gate for {cell_id} {scene}")
        return hit

    pool_df = v2.s2_candidate_pool(
        cell_id, year, ce=ce, tiles_by_cell=tiles_by_cell,
        tile_geom=tile_geom, s2_scenes=s2_scenes)
    candidates = pool_df.to_dict("records") if not pool_df.empty else []
    slots = A.select_tertile_slots(
        cell_id, year, "sentinel2", candidates, A.s2_slot_rank, eval_s2)
    by_event = {str(c["event_id"]): c for c in candidates}
    for ev in (e for s in slots for e in s["evaluated"]):
        c0 = by_event.get(ev["event_id"])
        if c0 is not None:
            ev["scene_ids"] = str(c0["scene_ids"])
    for slot in slots:
        if slot["status"] == A.STATUS_ELIGIBLE:
            c = by_event[slot["event_id"]]
            slot["scene_ids"] = str(c["scene_ids"])
            slot["product_ids_source"] = str(c["product_ids"])
            slot["mgrs_tiles"] = str(c["mgrs_tiles"])
            slot["member_scene_count"] = int(c["member_scene_count"])
            slot["platform"] = str(c["platform"])
        else:
            slot.update({"scene_ids": "", "product_ids_source": "",
                         "mgrs_tiles": "", "member_scene_count": None,
                         "platform": ""})

    pools_pass: dict[str, list[A.S1Candidate]] = {}
    for pass_dir in ("ASC", "DESC"):
        df = v2.s1_candidate_pool(
            cell_id, year, pass_dir, ce=ce, scene_lookup=scene_lookup)
        cands: list[A.S1Candidate] = []
        if not df.empty:
            for r in df.itertuples(index=False):
                cands.append(A.S1Candidate(
                    event_id=str(r.event_id), scene_id=str(r.scene_id),
                    utc=str(r.utc), doy=int(r.doy),
                    pass_direction=pass_dir,
                    relative_orbit=(int(r.relative_orbit)
                                    if pd.notna(r.relative_orbit) else None),
                    platform=str(r.platform)))
        pools_pass[pass_dir] = cands
    pairings = []
    for slot in slots:
        if slot["status"] == A.STATUS_ELIGIBLE:
            pairings.append(A.pair_s2_event(slot, pools_pass, eval_s1))

    return {"cell_id": cell_id, "year": year,
            "management_event": management_event,
            "s2_slots": slots, "pairings": pairings}


def gap_distribution(pairings: list[dict[str, Any]]) -> dict[str, Any]:
    primary = [p for p in pairings if p["status"] == A.STATUS_PAIRED]
    hist: dict[str, int] = {}
    for p in primary:
        g = int(p["gap_days"])
        hist[str(g)] = hist.get(str(g), 0) + 1
    return {
        "n_selected_s2_events": len(pairings),
        "n_paired_lte7d": len(primary),
        "n_same_day_gap0": sum(1 for p in primary if p["gap_days"] == 0),
        "n_sensitivity_lte14d_only": sum(
            1 for p in pairings if p["status"] == A.STATUS_SENSITIVITY),
        "n_modality_slot_unavailable": sum(
            1 for p in pairings if p["status"] == A.STATUS_UNAVAILABLE),
        "primary_gap_histogram_days": dict(sorted(hist.items(),
                                                  key=lambda kv: int(kv[0]))),
        "min_gap": min((int(p["gap_days"]) for p in primary), default=None),
        "max_gap": max((int(p["gap_days"]) for p in primary), default=None)}


def build_documents(
    progress: dict[str, Any], *, plan_doc: dict[str, Any],
    plan_json_sha256: str, input_checksums: dict[str, str],
    finished_keys: list[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    records = [progress["cells"][k] for k in finished_keys]
    s2_slots: list[dict[str, Any]] = []
    pairings: list[dict[str, Any]] = []
    for r in records:
        for s in r["s2_slots"]:
            slot = dict(s)
            slot["management_event"] = r["management_event"]
            s2_slots.append(slot)
        for p in r["pairings"]:
            pairing = dict(p)
            pairing["management_event"] = r["management_event"]
            pairings.append(pairing)
    years = [int(y) for y in plan_doc["rules"]["acquisition_years_post_treatment"]]

    s2_doc = {
        "product": "SPARTINASET_G2_S2_ACQUISITION_PLAN",
        "workstream": "Phase V G2 (management before/after observation)",
        "g2_management_observation_plan":
            "datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json",
        "phases": ["D"],
        "owner_authorization": OWNER_AUTHORIZATION,
        "status": "FROZEN_SELECTION; actual-mask eligibility on locked "
                  "export grids; export is the separately capped G2 batch "
                  "(Phase V cumulative ceilings; pilot83 + Stage D landed "
                  "bytes subtracted)",
        "rules": {
            "years": years,
            "phenology_window_doy": [260, 320],
            "tertiles": [
                {"name": n, "doy_min": lo, "doy_max": hi,
                 "preferred_center_doy": c}
                for n, lo, hi, c in A.TERTILES],
            "max_datatakes_per_cell_year": A.MAX_DATATAKES_PER_CELL_YEAR,
            "one_event_per_tertile": True,
            "no_cross_tertile_borrowing": True,
            "composite": "same-datatake ordered union; no cross-date",
            "scene_cloud_max": A.OPTICAL_CLOUD_MAX,
            "required_bands_for_observed_mask": ["B2", "B3", "B4", "B8"],
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "valid_qa_policy_preserved_for_export": "s2_scl_qa_v1_1",
            "nominal_geometry_role": "discovery_prefilter_only",
            "within_tertile_rank": ["cloud_fraction asc",
                                    "|doy - tertile_center| asc",
                                    "event_id asc"],
            "label_independent": True,
            "threshold_relaxation_forbidden": True},
        "n_cell_years": len(records),
        "counts": {
            "eligible_slots": sum(
                1 for s in s2_slots if s["status"] == A.STATUS_ELIGIBLE),
            "no_eligible_slots": sum(
                1 for s in s2_slots if s["status"] == A.STATUS_NO_ELIGIBLE),
            "no_scene_slots": sum(
                1 for s in s2_slots if s["status"] == A.STATUS_NO_SCENE),
            "eligible_events_per_cell_year": {
                str(n): sum(1 for c in records
                            if sum(1 for s in c["s2_slots"]
                                   if s["status"] == A.STATUS_ELIGIBLE) == n)
                for n in range(0, 4)},
            "eligible_by_tertile": {
                t: sum(1 for s in s2_slots
                       if s["tertile"] == t
                       and s["status"] == A.STATUS_ELIGIBLE)
                for t in A.TERTILE_ORDER}},
        "input_checksums": {
            "g2_plan_json_sha256": plan_json_sha256,
            "g2_plan_document_checksum":
                plan_doc["document_checksum"],
            **input_checksums},
        "cell_year_keys": finished_keys,
        "slots": s2_slots,
    }
    g_doc = {
        "product": "SPARTINASET_G2_S1_PAIRING_LEDGER",
        "workstream": "Phase V G2 (management before/after observation)",
        "g2_management_observation_plan":
            "datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json",
        "phases": ["G"],
        "owner_authorization": OWNER_AUTHORIZATION,
        "status": "FROZEN_LEDGER; optical slots preserved when no <= 7 d "
                  "pair exists; threshold never widened post hoc",
        "rules": {
            "primary_gap_days_max": A.S1_PRIMARY_GAP_DAYS,
            "sensitivity_gap_days_frozen": A.S1_SENSITIVITY_GAP_DAYS,
            "sensitivity_usage": "predeclared sensitivity tier only; "
                                 "never back-fills the primary view",
            "mode": "IW", "polarization": "VV+VH",
            "validity_token": "s1_dualpol_valid_v2",
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "asc_desc_preserved": True,
            "relative_orbit_preserved": True,
            "pass_fusion": "FORBIDDEN",
            "gap_convention": "absolute difference of UTC calendar dates",
            "simultaneous_token_requires_gap_zero": True,
            "rank": ["min |gap| among gate-passing candidates",
                     "higher actual observed fraction",
                     "ASC before DESC", "deterministic source id"]},
        "counts": gap_distribution(pairings),
        "input_checksums": s2_doc["input_checksums"],
        "cell_year_keys": finished_keys,
        "pairings": pairings,
    }
    for doc in (s2_doc, g_doc):
        doc["generated_utc"] = _now()
        doc["git_commit"] = git_commit()
        doc["document_checksum"] = A.document_checksum(doc)
    return s2_doc, g_doc


def freeze_document(doc: dict[str, Any], out_json: Path,
                    out_csv: Path | None, rows: list[dict[str, Any]],
                    columns: list[str]) -> None:
    if out_csv is not None:
        pd.DataFrame(rows, columns=columns).to_csv(out_csv, index=False)
        doc["plan_csv_sha256"] = sha256(out_csv)
        doc["document_checksum"] = A.document_checksum(doc)
    if out_json.exists():
        old = json.loads(out_json.read_text("utf-8"))
        if old.get("document_checksum") != doc["document_checksum"]:
            raise SystemExit(
                f"REFUSING TO MUTATE FROZEN ARTIFACT {out_json.name}: "
                "existing freeze differs")
        print(f"{out_json.name}: already frozen and identical")
        return
    out_json.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    print(f"wrote {out_json.name} "
          f"(checksum {doc['document_checksum'][:12]})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cell-years", nargs="*",
                        help="optional explicit CELL|YEAR subset (smoke)")
    parser.add_argument("--reset-progress", action="store_true")
    parser.add_argument("--freeze", action="store_true",
                        help="assemble and freeze final artifacts")
    args = parser.parse_args()

    if os.environ.get("SPARTINA_G2_SELECT") != "1":
        raise SystemExit(
            "live G2 selection needs SPARTINA_G2_SELECT=1 "
            "(explicit operator opt-in; reduceRegion coverage only)")
    if configured_project() is None:
        raise SystemExit("export SPARTINA_GEE_PROJECT=<project-id> first")
    initialize()
    import ee  # imported after auth gate

    plan_doc = json.loads(PLAN_JSON.read_text("utf-8"))
    if A.document_checksum(plan_doc) != plan_doc["document_checksum"]:
        raise SystemExit("G2 plan document_checksum mismatch")
    plan_json_sha256 = sha256(PLAN_JSON)
    cell_events_meta = {c["cell_id"]: c["event"]
                        for c in plan_doc["cells"]}
    g2_cells = list(cell_events_meta)
    years = [int(y) for y in
             plan_doc["rules"]["acquisition_years_post_treatment"]]
    cell_years = [(c, y) for c in g2_cells for y in years]
    wanted = {cy for cy in (args.cell_years or [])}
    if wanted:
        parsed = set()
        for w in wanted:
            cell, yr = w.rsplit("|", 1)
            parsed.add((cell, int(yr)))
        unknown = parsed - set(cell_years)
        if unknown:
            raise SystemExit(f"not G2 plan cell-years: {sorted(unknown)}")
        cell_years = sorted(parsed, key=lambda cy: (cy[0], cy[1]))

    fingerprints = json.loads(
        SUPERSESSION_DOC.read_text("utf-8"))["product_fingerprints_sha256"]
    for name, expected in fingerprints.items():
        if sha256(CENSUS_DIR / name) != expected:
            raise SystemExit(f"frozen census checksum mismatch: {name}")

    registry = pd.read_csv(REGISTRY_CSV)
    center = registry.set_index("cell_id")[["center_lon", "center_lat"]]
    missing_reg = [c for c in g2_cells if c not in center.index]
    if missing_reg:
        raise SystemExit(f"cells missing from frozen registry: {missing_reg}")
    driver_panel = center.loc[center.index.intersection(g2_cells)].copy()

    spec = GridSpec(GridKind.CHINA_ALBERS)
    polys = gpd.GeoDataFrame(
        {"cell_id": g2_cells},
        geometry=[cell_polygon_wgs84(
            spec, *(lambda cid: (lambda r: (r.row, r.col))(
                parse_cell_id(cid)))(cid)) for cid in g2_cells],
        crs=4326)

    v2 = _load_module("issue19_v2_plan",
                      "scripts/data/national/build_pilot_event_plan_v2.py")
    v2.CELL_POLYS = dict(zip(polys["cell_id"], polys.geometry, strict=True))
    p19 = v2._load_driver()

    ce_all = pd.read_parquet(CELL_EVENTS)
    ce = ce_all[ce_all["cell_id"].isin(g2_cells)].copy()
    scenes = pd.read_parquet(SCENE_TABLE)
    scene_lookup = {
        sensor: scenes[scenes["sensor"] == sensor].set_index("event_id")
        for sensor in (*LANDSAT_SENSORS, "sentinel1", "sentinel2")}
    mgrs = gpd.read_file(MGRS_GPKG)[["mgrs_tile", "geometry"]]
    tile_geom = dict(zip(mgrs["mgrs_tile"], mgrs.geometry, strict=True))
    cell_tiles = gpd.sjoin(polys, mgrs, how="left",
                           predicate="intersects")[
        ["cell_id", "mgrs_tile"]].dropna()
    tiles_by_cell: dict[str, set[str]] = {
        cid: set(g["mgrs_tile"])
        for cid, g in cell_tiles.groupby("cell_id")}
    s2_scenes = scenes[scenes["sensor"] == "sentinel2"].copy()
    s2_scenes["utc_day"] = pd.to_datetime(
        s2_scenes["utc"], utc=True, format="ISO8601").dt.date.astype(str)
    s2_scenes["s2_event_group"] = [
        v2.s2_event_group_id(str(d), str(day))
        for d, day in zip(s2_scenes["datatake_identifier"],
                          s2_scenes["utc_day"], strict=True)]

    cache = v2.CoverageCache(CACHE_JSON)
    if CACHE_JSON.exists() and "product" in cache.doc:
        cache.doc["product"] = "spartinaset_g2_coverage_cache"

    PROGRESS_JSON.parent.mkdir(parents=True, exist_ok=True)
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    if PROGRESS_JSON.exists() and not args.reset_progress:
        progress = json.loads(PROGRESS_JSON.read_text("utf-8"))
    else:
        progress = {"product": "SPARTINASET_G2_ACQUISITION_PROGRESS",
                    "cells": {}}

    for cell_id, year in cell_years:
        key = f"{cell_id}|{year}"
        if key in progress["cells"]:
            print(f"{key}: cached", flush=True)
            continue
        rec = process_cell_year(
            cell_id, year, cell_events_meta[cell_id], ee=ee, v2=v2, p19=p19,
            ce=ce, scene_lookup=scene_lookup, tiles_by_cell=tiles_by_cell,
            tile_geom=tile_geom, s2_scenes=s2_scenes, panel=driver_panel,
            cache=cache)
        progress["cells"][key] = rec
        PROGRESS_JSON.write_text(
            json.dumps(progress, indent=2, default=str), "utf-8")
        n_s2 = sum(1 for s in rec["s2_slots"]
                   if s["status"] == A.STATUS_ELIGIBLE)
        n_p = sum(1 for p in rec["pairings"]
                  if p["status"] == A.STATUS_PAIRED)
        print(f"{key}: s2_eligible={n_s2} paired_lte7={n_p}", flush=True)

    if not args.freeze:
        n_total = len(cell_years)
        n_done = sum(1 for k in (f"{c}|{y}" for c, y in cell_years)
                     if k in progress["cells"])
        print(f"progress: {n_done}/{n_total} cell-years; "
              "rerun with --freeze to assemble frozen artifacts")
        return 0

    all_keys = [f"{c}|{y}" for c, y in cell_years]
    finished = [k for k in all_keys if k in progress["cells"]]
    if len(finished) != len(all_keys):
        raise SystemExit(
            f"cannot freeze: {len(finished)}/{len(all_keys)} cell-years done")
    input_checksums = {
        **{f"census_{k}": v for k, v in fingerprints.items()},
        "mgrs_footprints_v0_1_sha256": sha256(MGRS_GPKG)}
    s2_doc, g_doc = build_documents(
        progress, plan_doc=plan_doc, plan_json_sha256=plan_json_sha256,
        input_checksums=input_checksums, finished_keys=finished)

    def _s2_row(slot: dict[str, Any]) -> dict[str, Any]:
        return {k: slot.get(k) for k in S2_CSV_COLUMNS}

    s2_rows = []
    g_rows = []
    for r in finished:
        rec = progress["cells"][r]
        for s in rec["s2_slots"]:
            row = _s2_row(s)
            row["management_event"] = rec["management_event"]
            s2_rows.append(row)
        for p in rec["pairings"]:
            row = _g_csv_row(p)
            row["management_event"] = rec["management_event"]
            g_rows.append(row)
    freeze_document(s2_doc, OUT_S2_JSON, OUT_S2_CSV, s2_rows, S2_CSV_COLUMNS)
    freeze_document(g_doc, OUT_G_JSON, OUT_G_CSV, g_rows, G_CSV_COLUMNS)
    print(json.dumps({"s2": s2_doc["counts"],
                      "pairing": g_doc["counts"]}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
