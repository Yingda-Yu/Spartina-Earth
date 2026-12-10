#!/usr/bin/env python3
"""SpartinaSet International H (Phase V workstream H) -- acquisition plan.

International OOD acquisition selected from the frozen H3 design
(`docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json`, sha256 c05f3e70...)
and the H5 species evidence (GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv, S3 =
146 rows / 29,207 occurrence points). Everything runs label-free:

* Grid (H3 grid_convention + OQ-7 resolution, per-region UTM): 10 km
  cells on a per-region UTM lattice anchored at projected (0,0) -- cell
  edges are multiples of 10 km, deterministic reversible IDs
  ``IH10K-Z{zone:02d}{N|S}-R{row:05d}-C{col:05d}``. Sentinel export
  grids are the covering_grid 10 m lattice over the exact cell bounds,
  i.e. the export grid equals the cell exactly (1000x1000 px). The H3
  30 m eval grid (origin snapped to 30 m multiples) is an eval-time
  normalization; 10 m references/products aggregate DOWN to it (H3
  HARD-5, no upsampling), never the reverse.
* Candidate cells (S3-anchored, predeclared): S3 occurrence POINTS
  (GBIF + iNaturalist research-grade + ALA) are binned to the 10 km
  UTM cells; per region the highest-density cells are selected
  greedily (rank: point count desc, cell_id asc) with an 8-neighbour
  exclusion so selected cells never touch. Region caps: US_ATLANTIC_GULF
  4, UK_NW_EUROPE 4, US_PACIFIC 2, AUSTRALIA 2 (12 cells). NEW_ZEALAND
  is deferred (H3 out-of-scope; H5 EXECUTABLE_NOW recorded honestly).
  Species semantics are PRESENCE-ONLY: points are never expanded into
  pixel/segmentation labels; per-cell species attribution, nativity and
  evidence grade are recorded as evidence pointers (H3 HARD-3).
* Availability gates (pilot83/Stage D conventions verbatim, nothing
  widened): per cell, acquisition years are scanned 2024 -> 2020; the
  first year with >= 1 eligible S2 slot is the cell's acquisition year.
  S2: autumn DOY 260-320, same-datatake events, cloud <= 0.30, one slot
  max per predeclared tertile (E/M/L), actual observed fraction of the
  required 10 m SR bands (B2/B3/B4/B8) >= 0.95 on the locked export
  grid measured LIVE on GEE (census before submission -- nothing
  estimated). S1: IW VV+VH, ASC/DESC preserved, primary pair <= 7 d,
  dualpol valid >= 0.95 with the literal > -70 dB cross-check
  (STOP_OWNER_REVIEW on disagreement); the 14 d sensitivity tier is
  ledgered but never exported.

Outputs (resumable; freeze is a separate step):
  work/spartinaset/intl_h/plan/intl_h_candidate_cells.json
  work/spartinaset/intl_h/plan/intl_h_selection_progress.json
  work/spartinaset/intl_h/plan/H_INTERNATIONAL_ACQUISITION_PLAN.{json,csv}

Runs live selection only with SPARTINA_INTL_H_SELECT=1 and
SPARTINA_GEE_PROJECT set (reduceRegion coverage evidence only).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts/data/national"))

from pyproj import CRS, Transformer  # noqa: E402

from spartina.benchmark.v02 import acquisition as A  # noqa: E402
from spartina.data.gee.auth import configured_project, initialize  # noqa: E402
from spartina.data.gee.collections import collection_for  # noqa: E402
from spartina.data.gee.grid import GridSpec, covering_grid  # noqa: E402
from spartina.data.national.census_join import s2_event_group_id  # noqa: E402
from spartina.data.national.pilot_events import (  # noqa: E402
    AUTUMN_DOY_END,
    AUTUMN_DOY_START,
    OPTICAL_CLOUD_MAX,
)

WORK = REPO_ROOT / "work/spartinaset/intl_h"
PLAN_DIR = WORK / "plan"
CANDIDATES_JSON = PLAN_DIR / "intl_h_candidate_cells.json"
PROGRESS_JSON = PLAN_DIR / "intl_h_selection_progress.json"
CACHE_JSON = PLAN_DIR / "intl_h_coverage_cache.json"
OUT_PLAN_JSON = PLAN_DIR / "H_INTERNATIONAL_ACQUISITION_PLAN.json"
OUT_PLAN_CSV = PLAN_DIR / "intl_h_acquisition_plan.csv"

H3_DESIGN = REPO_ROOT / "docs/data/H3_INTERNATIONAL_OOD_EVAL_DESIGN.json"
H5_REGISTRY = REPO_ROOT / "docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv"
H5_MATRIX = REPO_ROOT / "docs/data/INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv"
H5_ACQ = REPO_ROOT / "docs/data/GLOBAL_SPECIES_DATA_ACQUISITION.json"
H5_SPECIES_VERIFY = REPO_ROOT / (
    "docs/data/H_INTERNATIONAL_SPECIES_LABEL_VERIFICATION.json")

CELL_M = 10_000
YEARS_DESC = (2024, 2023, 2022, 2021, 2020)

#: Owner authorization recorded verbatim from the Phase V task addendum.
OWNER_AUTHORIZATION = (
    "Phase V workstream H addendum 2026-12-07: international OOD "
    "acquisition submission authorized after Stage D (813/813 QA_PASS) "
    "and G2 (20/20) campaign completion; no GEE sessions running; batch "
    "capped to the frozen H plan (S3-anchored international cells, "
    "presence-only semantics, I1 DATA_BOUND)")

#: Predeclared per-region candidate-cell caps (task: ~3-5 regions x 2-4
#: cells = 10-20 cells; regions ordered by H5 I2 support density).
REGION_CAPS = {
    "US_ATLANTIC_GULF": 4,
    "UK_NW_EUROPE": 4,
    "US_PACIFIC": 2,
    "AUSTRALIA": 2,
}

REGION_NATIVITY_DEFAULT = {
    "US_ATLANTIC_GULF": "native",
    "UK_NW_EUROPE": "introduced",
    "US_PACIFIC": "mixed (S. foliosa native; S. alterniflora x foliosa "
                  "hybrid invasive)",
    "AUSTRALIA": "introduced",
    "NEW_ZEALAND": "introduced",
}

#: Accepted-name -> species-truth vocabulary used for per-cell
#: attribution. S. anglica is a DIFFERENT species from the training
#: target S. alterniflora (H3 OQ-3 standing decision: no soft positive).
TAXON_MAP = {
    "Sporobolus alterniflorus": "Spartina alterniflora",
    "Spartina alterniflora": "Spartina alterniflora",
    "Sporobolus anglicus": "Spartina anglica",
    "Spartina anglica": "Spartina anglica",
    "Sporobolus maritimus": "Spartina maritima",
    "Spartina maritima": "Spartina maritima",
    "Sporobolus foliosus": "Spartina foliosa",
    "Spartina foliosa": "Spartina foliosa",
    "Spartina townsendii": "Spartina x townsendii (sterile hybrid)",
    "Spartina x townsendii": "Spartina x townsendii (sterile hybrid)",
    "Sporobolus townsendii": "Spartina x townsendii (sterile hybrid)",
    "Sporobolus x townsendii": "Spartina x townsendii (sterile hybrid)",
}

#: H3 grid_convention international_adaptation (OQ-7 resolution): the
#: per-region UTM zone sets. Points outside their region's zones are
#: honestly excluded (e.g. USFWS Alaska survey records landing in
#: non-H3 zones) -- recorded, never silently dropped.
REGION_ZONES = {
    "US_ATLANTIC_GULF": {14, 15, 16, 17, 18, 19},
    "UK_NW_EUROPE": {29, 30, 31, 32, 33},
    "US_PACIFIC": {8, 9, 10, 11},
    "AUSTRALIA": {50, 51, 52, 53, 54, 55, 56},
}

US_PACIFIC_STATES = {"California", "Oregon", "Washington"}

REGION_COUNTRY_MAP = {
    "GB": "UK_NW_EUROPE", "IE": "UK_NW_EUROPE", "NL": "UK_NW_EUROPE",
    "BE": "UK_NW_EUROPE", "DE": "UK_NW_EUROPE", "DK": "UK_NW_EUROPE",
    "FR": "UK_NW_EUROPE", "NO": "UK_NW_EUROPE", "SE": "UK_NW_EUROPE",
    "AU": "AUSTRALIA", "NZ": "NEW_ZEALAND",
}


def _now() -> str:
    return datetime.now(UTC).isoformat()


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


def _load_module(name: str, rel_path: str) -> Any:
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Cell lattice (per-region UTM, anchored at projected (0,0))
# ---------------------------------------------------------------------------

def cell_epsg(zone: int, south: bool) -> int:
    return (32700 if south else 32600) + zone


def make_cell_id(zone: int, south: bool, row: int, col: int) -> str:
    hemi = "S" if south else "N"
    return f"IH10K-Z{zone:02d}{hemi}-R{row:05d}-C{col:05d}"


def parse_cell_id(cell_id: str) -> dict[str, Any]:
    head, zone_part, r, c = cell_id.split("-")
    if not (head.startswith("IH10K") and zone_part.startswith("Z")):
        raise ValueError(f"not an IH cell id: {cell_id!r}")
    zone = int(zone_part[1:3])
    south = zone_part[3] == "S"
    row, col = int(r[1:]), int(c[1:])
    if make_cell_id(zone, south, row, col) != cell_id:
        raise ValueError(f"non-canonical cell id: {cell_id!r}")
    return {"zone": zone, "south": south, "row": row, "col": col,
            "epsg": cell_epsg(zone, south)}


def cell_bounds_projected(spec: dict[str, Any]) -> tuple[float, ...]:
    e0, n0 = spec["col"] * CELL_M, spec["row"] * CELL_M
    return (e0, n0, e0 + CELL_M, n0 + CELL_M)


def cell_bounds_wgs84(spec: dict[str, Any]) -> list[float]:
    crs = CRS.from_epsg(spec["epsg"])
    inv = Transformer.from_crs(crs, 4326, always_xy=True)
    e0, n0, e1, n1 = cell_bounds_projected(spec)
    lon0, lat0 = inv.transform(e0, n0)
    lon1, lat1 = inv.transform(e1, n1)
    cx, cy = (e0 + e1) / 2.0, (n0 + n1) / 2.0
    clon, clat = inv.transform(cx, cy)
    return [min(lon0, lon1), min(lat0, lat1),
            max(lon0, lon1), max(lat0, lat1), float(clon), float(clat)]


def cell_grid(cell_id: str, sensor: str = "sentinel2") -> GridSpec:
    """Locked 10 m export grid == the exact 10 km UTM cell."""
    spec = parse_cell_id(cell_id)
    pixel = 10.0
    west, south_, east, north = cell_bounds_projected(spec)
    return covering_grid((west, south_, east, north), spec["epsg"], pixel)


def cell_region_rect(cell_id: str) -> dict[str, Any]:
    grid = cell_grid(cell_id)
    return {"type": "Rectangle", "crs": grid.crs,
            "coordinates": [list(grid.bounds)]}


# ---------------------------------------------------------------------------
# S3 evidence parsing (presence-only points; H5 registry is the index)
# ---------------------------------------------------------------------------

def _records_of(doc: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("records", "results", "occurrences", "observations"):
        val = doc.get(key)
        if isinstance(val, list):
            return val
    return []


def _point_of(rec: dict[str, Any]) -> tuple[float, float] | None:
    lat = rec.get("decimalLatitude", rec.get("latitude"))
    lon = rec.get("decimalLongitude", rec.get("longitude"))
    if lat is None or lon is None:
        gj = rec.get("geojson") or {}
        coords = gj.get("coordinates") if isinstance(gj, dict) else None
        if isinstance(coords, (list, tuple)) and len(coords) == 2:
            lon, lat = coords[0], coords[1]
    if lat is None or lon is None:
        loc = rec.get("location")
        if isinstance(loc, str) and "," in loc:
            a, b = loc.split(",", 1)
            try:
                lat, lon = float(a), float(b)
            except ValueError:
                return None
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return lon, lat


def _species_label(scientific: Any) -> str | None:
    if not isinstance(scientific, str) or not scientific:
        return None
    name = scientific.replace("×", "x")
    parts = name.split()
    if len(parts) < 2:
        return None
    if parts[1] == "x" and len(parts) >= 3:
        candidate = f"{parts[0]} x {parts[2]}"
    else:
        candidate = f"{parts[0]} {parts[1]}"
    return TAXON_MAP.get(candidate)


def _region_of(country: str, rec: dict[str, Any]) -> tuple[str | None, str]:
    """Return (region, us_split_basis); region None = outside target regions."""
    if country == "US":
        state = rec.get("stateProvince")
        if state in US_PACIFIC_STATES:
            return "US_PACIFIC", "stateProvince"
        if state in ("Alaska", "Hawaii"):
            # Neither the H3 Atlantic/Gulf region nor the H5 Pacific
            # region: honestly out of scope (zone filter would also drop
            # them; recorded here for the ledger).
            return None, f"stateProvince={state}"
        if isinstance(state, str) and state:
            return "US_ATLANTIC_GULF", "stateProvince"
        lon = rec.get("decimalLongitude", rec.get("longitude"))
        if isinstance(lon, (int, float)) and lon < -114.0:
            return "US_PACIFIC", "longitude_rule"
        return "US_ATLANTIC_GULF", "longitude_rule"
    region = REGION_COUNTRY_MAP.get(country)
    if region is None:
        return None, "country_outside_target_regions"
    return region, "country"


def load_s3_points() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse every OK, S3, POINT-geometry registry row from local bytes."""
    import csv

    registry_ids_by_file: dict[str, str] = {}
    rows: list[dict[str, str]] = []
    with H5_REGISTRY.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows.append(row)
            for lp in row.get("local_path", "").split(";"):
                lp = lp.strip()
                if lp:
                    registry_ids_by_file[lp] = row["id"]
    points: list[dict[str, Any]] = []
    stats: Counter[str] = Counter()
    parse_notes: dict[str, Any] = {}
    for row in rows:
        if row.get("evidence_grade") != "S3":
            continue
        if "POINT" not in row.get("geometry_type", ""):
            continue
        if row.get("download_status") != "OK":
            continue
        source_portal = row["source"].split()[0].lower()
        for lp in row.get("local_path", "").split(";"):
            lp = lp.strip()
            if not lp:
                continue
            path = REPO_ROOT / lp
            if not path.is_file():
                stats["missing_file"] += 1
                continue
            opener = gzip.open if path.suffix == ".gz" else open
            with opener(path, "rt", encoding="utf-8") as fh:
                doc = json.load(fh)
            recs = _records_of(doc)
            stats[f"rows:{source_portal}"] += 1
            for rec in recs:
                pt = _point_of(rec)
                if pt is None:
                    stats["no_coordinates"] += 1
                    continue
                if source_portal.startswith("inaturalist"):
                    if rec.get("quality_grade") != "research":
                        stats["inat_non_research"] += 1
                        continue
                species = _species_label(
                    rec.get("species") or rec.get("scientificName")
                    or rec.get("taxon") or doc.get("taxon"))
                if species is None:
                    stats["species_unmapped"] += 1
                    continue
                country = (rec.get("countryCode") or rec.get("country")
                           or doc.get("country") or "")
                country = {"United Kingdom": "GB", "United States": "US",
                           "New Zealand": "NZ"}.get(country, country)
                region, basis = _region_of(country, rec)
                if region is None:
                    stats["region_unmapped"] += 1
                    continue
                points.append({
                    "lon": pt[0], "lat": pt[1], "species": species,
                    "region": region, "us_split_basis": basis,
                    "source": source_portal,
                    "establishmentMeans": rec.get("establishmentMeans"),
                    "year": rec.get("year"),
                    "source_id": (str(rec.get("gbifID"))
                                  or str(rec.get("id"))
                                  or str(rec.get("uuid"))),
                    "registry_id": registry_ids_by_file.get(lp, "UNKNOWN"),
                    "registry_path": lp,
                })
                stats["points_loaded"] += 1
    parse_notes["registry_rows_total"] = len(rows)
    parse_notes["registry_rows_s3_point_ok"] = sum(
        1 for r in rows if r.get("evidence_grade") == "S3"
        and "POINT" in r.get("geometry_type", "")
        and r.get("download_status") == "OK")
    parse_notes["counter"] = dict(stats)
    return points, parse_notes


def bin_points_to_cells(points: list[dict[str, Any]]) -> dict[str, dict]:
    """Bin S3 points onto per-region UTM 10 km cells."""
    cell_points: dict[str, list[dict[str, Any]]] = {}
    xf_cache: dict[int, Transformer] = {}
    zone_stats: Counter[str] = Counter()
    for p in points:
        zone = int((p["lon"] + 180.0) // 6.0) + 1
        south = p["lat"] < 0
        allowed = REGION_ZONES.get(p["region"])
        if allowed is not None and zone not in allowed:
            zone_stats[f'{p["region"]}:zone_{zone:02d}_excluded'] += 1
            continue
        epsg = cell_epsg(zone, south)
        xf = xf_cache.get(epsg)
        if xf is None:
            xf = Transformer.from_crs(4326, CRS.from_epsg(epsg),
                                      always_xy=True)
            xf_cache[epsg] = xf
        e, n = xf.transform(p["lon"], p["lat"])
        cell_id = make_cell_id(zone, south, int(n // CELL_M), int(e // CELL_M))
        p = {**p, "cell_id": cell_id, "epsg": epsg}
        cell_points.setdefault(cell_id, []).append(p)
    return cell_points, dict(zone_stats)


def build_candidates() -> dict[str, Any]:
    """Offline, deterministic candidate selection from S3 density."""
    points, parse_notes = load_s3_points()
    cell_points, zone_filter = bin_points_to_cells(points)
    parse_notes["region_zone_filter"] = zone_filter
    per_region: dict[str, list[dict[str, Any]]] = {}
    rejects: list[dict[str, Any]] = []
    for region, cap in REGION_CAPS.items():
        region_cells = []
        for cell_id, pts in cell_points.items():
            if pts[0]["region"] != region:
                continue
            region_cells.append((cell_id, pts))
        region_cells.sort(key=lambda t: (-len(t[1]), t[0]))
        selected: list[dict[str, Any]] = []
        taken_spec: set[tuple[int, int, int, bool]] = set()
        for cell_id, pts in region_cells:
            if len(selected) >= cap:
                if cell_id not in {c["cell_id"] for c in selected}:
                    rejects.append({
                        "cell_id": cell_id, "region": region,
                        "reason": "REGION_CAP_REACHED",
                        "s3_points": len(pts)})
                break
            spec = parse_cell_id(cell_id)
            near = any(
                abs(spec["row"] - t_row) <= 1
                and abs(spec["col"] - t_col) <= 1
                and spec["zone"] == t_zone and spec["south"] == t_south
                for t_zone, t_south, t_row, t_col in taken_spec)
            if near:
                rejects.append({
                    "cell_id": cell_id, "region": region,
                    "reason": "EIGHT_NEIGHBOUR_EXCLUSION",
                    "s3_points": len(pts)})
                continue
            taken_spec.add((spec["zone"], spec["south"],
                            spec["row"], spec["col"]))
            selected.append(_candidate_record(cell_id, region, pts))
        per_region[region] = selected
    doc = {
        "product": "SPARTINASET_INTL_H_CANDIDATE_CELLS",
        "workstream": "Phase V H international OOD acquisition",
        "generated_utc": _now(),
        "git_commit": git_commit(),
        "upstream": {
            "h3_design": {"path": str(H3_DESIGN.relative_to(REPO_ROOT)),
                          "sha256": sha256(H3_DESIGN)},
            "h5_registry": {"path": str(H5_REGISTRY.relative_to(REPO_ROOT)),
                            "sha256": sha256(H5_REGISTRY)},
            "h5_support_matrix": {
                "path": str(H5_MATRIX.relative_to(REPO_ROOT)),
                "sha256": sha256(H5_MATRIX)},
            "h5_species_label_verification": {
                "path": str(H5_SPECIES_VERIFY.relative_to(REPO_ROOT)),
                "sha256": sha256(H5_SPECIES_VERIFY)}},
        "s3_parse": parse_notes,
        "selection_rules": {
            "grid": "per-region UTM 10 km cells, lattice anchored at "
                    "projected (0,0); ID IH10K-Z{zone}{N|S}-R{row}-C{col}",
            "binning": "every S3 point (GBIF + iNat research-grade + ALA) "
                       "binned by its UTM 10 km cell; zone from lon, "
                       "hemisphere from lat sign",
            "rank": "per region: S3 point count desc, cell_id asc",
            "exclusion": "8-neighbour exclusion (no two selected cells "
                         "touch, same zone lattice)",
            "region_caps": REGION_CAPS,
            "us_split": "stateProvince in {CA, OR, WA} -> US_PACIFIC; "
                        "other US points -> US_ATLANTIC_GULF; points "
                        "without stateProvince use the -114 deg rule",
            "inat_filter": "quality_grade == research (per H5 I2 caveat)",
            "nz_deferral": "NEW_ZEALAND deferred: H5 marks I2 "
                           "EXECUTABLE_NOW but H3 assigns no NZ region "
                           "(out of eval scope); recorded, not silently "
                           "dropped",
        },
        "cells": [c for region_cells in per_region.values()
                  for c in region_cells],
        "per_region_counts": {k: len(v) for k, v in per_region.items()},
        "rejects": rejects,
        "status": "CANDIDATES_FROZEN_FOR_GATE_EVALUATION",
    }
    doc["document_checksum"] = A.document_checksum(doc)
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    CANDIDATES_JSON.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    print(f"candidates: {len(doc['cells'])} cells "
          f"({doc['per_region_counts']}); rejects {len(rejects)}; "
          f"checksum {doc['document_checksum'][:12]}")
    return doc


def _candidate_record(cell_id: str, region: str,
                      pts: list[dict[str, Any]]) -> dict[str, Any]:
    spec = parse_cell_id(cell_id)
    species_counts = Counter(p["species"] for p in pts)
    source_counts = Counter(p["source"] for p in pts)
    em_counts = Counter(
        str(p["establishmentMeans"]) for p in pts
        if p.get("establishmentMeans"))
    years = sorted({int(p["year"]) for p in pts
                    if isinstance(p.get("year"), (int, float))})
    rec = {
        "cell_id": cell_id,
        "region": region,
        "utm_zone": spec["zone"],
        "hemisphere": "S" if spec["south"] else "N",
        "epsg": spec["epsg"],
        "bounds_wgs84": cell_bounds_wgs84(spec)[:4],
        "center_wgs84": cell_bounds_wgs84(spec)[4:],
        "s3_points": len(pts),
        "s3_species_counts": dict(species_counts),
        "s3_source_counts": dict(source_counts),
        "s3_establishment_means": dict(em_counts),
        "s3_observation_years_min_max": [years[0], years[-1]] if years else None,
        "native_or_invasive": REGION_NATIVITY_DEFAULT[region],
        "evidence_grade": "S3",
        "evidence_registry_ids": sorted(
            {p["registry_id"] for p in pts}),
        "evidence_paths_sha256": sorted(
            {f'{p["registry_path"]}:{sha256(REPO_ROOT / p["registry_path"])}'
             for p in pts}),
        "species_truth_semantics": "PRESENCE_ONLY_OCCURRENCE_POINTS; never "
                                   "pixel or segmentation labels; generic "
                                   "marsh is never species truth (H3 "
                                   "HARD-3); I1 stays DATA_BOUND",
    }
    if (region == "AUSTRALIA"
            and species_counts.get("Spartina alterniflora")):
        rec["species_attribution_caveat"] = (
            "GBIF taxon 9394776 (S. alterniflorus) records occur here, but "
            "H1/H3 record S. alterniflora ABSENT from Australia; these AU "
            "records are likely misidentifications of naturalized "
            "S. anglica / x townsendii and are recorded as evidence, "
            "never converted into a species-level claim; AU cells keep "
            "the H3 negative-control semantics")
    return rec


def verify_candidates() -> dict[str, Any]:
    doc = json.loads(CANDIDATES_JSON.read_text("utf-8"))
    if A.document_checksum(doc) != doc["document_checksum"]:
        raise SystemExit("candidate doc checksum mismatch")
    if sha256(H3_DESIGN) != doc["upstream"]["h3_design"]["sha256"]:
        raise SystemExit("H3 design sha256 mismatch")
    if sha256(H5_REGISTRY) != doc["upstream"]["h5_registry"]["sha256"]:
        raise SystemExit("H5 registry sha256 mismatch")
    return doc


# ---------------------------------------------------------------------------
# Live gate evaluation (GEE; pilot83/Stage D conventions verbatim)
# ---------------------------------------------------------------------------

def _doy_window(year: int) -> tuple[str, str]:
    start = (datetime(year, 1, 1) + timedelta(days=AUTUMN_DOY_START - 1))
    end = (datetime(year, 1, 1) + timedelta(days=AUTUMN_DOY_END))
    return (start.strftime("%Y-%m-%dT00:00:00Z"),
            end.strftime("%Y-%m-%dT00:00:00Z"))


def discover_s2_candidates(ee: Any, cell_id: str, year: int) -> list[dict]:
    rect = ee.Geometry.Rectangle(
        cell_region_rect(cell_id)["coordinates"][0],
        cell_region_rect(cell_id)["crs"], False)
    start, end = _doy_window(year)
    col = (ee.ImageCollection(collection_for("sentinel2"))
           .filterBounds(rect).filterDate(start, end))
    idx = list(col.aggregate_array("system:index").getInfo())
    if not idx:
        return []
    dtk = list(col.aggregate_array("DATATAKE_IDENTIFIER").getInfo())
    tiles = list(col.aggregate_array("MGRS_TILE").getInfo())
    cloud = list(col.aggregate_array("CLOUDY_PIXEL_PERCENTAGE").getInfo())
    craft = list(col.aggregate_array("SPACECRAFT_NAME").getInfo())
    pids = list(col.aggregate_array("PRODUCT_ID").getInfo())
    tstart = list(col.aggregate_array("system:time_start").getInfo())
    groups: dict[tuple[str, str], list[int]] = {}
    for i, index in enumerate(idx):
        date = str(index)[:8]
        day = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
        groups.setdefault((str(dtk[i]), day), []).append(i)
    candidates: list[dict[str, Any]] = []
    for (datatake, day), members in sorted(groups.items()):
        cloud_max = max(float(cloud[i]) for i in members) / 100.0
        if cloud_max > OPTICAL_CLOUD_MAX:
            continue
        ts = max(int(tstart[i]) for i in members) / 1000.0
        utc = datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        doy = (datetime.fromisoformat(day) - datetime(year, 1, 1)).days + 1
        candidates.append({
            "event_id": s2_event_group_id(datatake, day),
            "utc": utc,
            "doy": int(doy),
            "cloud_fraction": cloud_max,
            "scene_ids": "|".join(sorted(str(idx[i]) for i in members)),
            "product_ids": "|".join(sorted(str(pids[i]) for i in members)),
            "mgrs_tiles": "|".join(sorted({str(tiles[i]) for i in members})),
            "member_scene_count": len(members),
            "platform": "|".join(sorted({str(craft[i]) for i in members})),
        })
    return candidates


def discover_s1_candidates(ee: Any, cell_id: str, year: int) -> dict[str, list]:
    rect = ee.Geometry.Rectangle(
        cell_region_rect(cell_id)["coordinates"][0],
        cell_region_rect(cell_id)["crs"], False)
    start, end = _doy_window(year)
    col = (ee.ImageCollection(collection_for("sentinel1"))
           .filterBounds(rect).filterDate(start, end)
           .filter(ee.Filter.eq("instrumentMode", "IW"))
           .filter(ee.Filter.listContains(
               "transmitterReceiverPolarisation", "VV"))
           .filter(ee.Filter.listContains(
               "transmitterReceiverPolarisation", "VH")))
    idx = list(col.aggregate_array("system:index").getInfo())
    pools: dict[str, list] = {"ASC": [], "DESC": []}
    if not idx:
        return pools
    pass_dirs = list(col.aggregate_array("orbitProperties_pass").getInfo())
    orbits = list(col.aggregate_array("relativeOrbitNumber_start").getInfo())
    craft = list(col.aggregate_array("platform_number").getInfo())
    tstart = list(col.aggregate_array("system:time_start").getInfo())
    gee_pass = {"ASCENDING": "ASC", "DESCENDING": "DESC"}
    for i, index in enumerate(idx):
        pass_dir = gee_pass.get(str(pass_dirs[i]))
        if pass_dir is None:
            continue
        ts = int(tstart[i]) / 1000.0
        utc = datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        date = utc[:10]
        doy = (datetime.fromisoformat(date)
               - datetime(year, 1, 1)).days + 1
        pools[pass_dir].append(A.S1Candidate(
            event_id=str(index), scene_id=str(index), utc=utc,
            doy=int(doy), pass_direction=pass_dir,
            relative_orbit=(int(orbits[i]) if orbits[i] is not None else None),
            platform=str(craft[i]) if craft[i] is not None else ""))
    for pass_dir in pools:
        pools[pass_dir].sort(key=lambda c: (c.doy, c.scene_id))
    return pools


def process_cell(ee: Any, cell: dict[str, Any], cache: Any, v2: Any) -> dict:
    """Gate evaluation for one candidate cell (Stage D rules verbatim)."""
    cell_id = str(cell["cell_id"])
    grid = cell_grid(cell_id)
    region_rect = cell_region_rect(cell_id)

    def eval_s2(cand: dict[str, Any]) -> dict[str, Any]:
        scenes = str(cand["scene_ids"]).split("|")
        date = str(cand["utc"])[:10]
        key = f"IH_S2|{cell_id}|" + "|".join(scenes)
        hit: dict[str, Any] | None = cache.get(key)
        if hit is None:
            hit = v2.live_s2_fraction(ee, scenes, date, grid, region_rect)
            hit["evidence_source"] = "LIVE_GEE_EXPORT_GRID"
            cache.put(key, hit)
        return hit

    def eval_s1(cand: dict[str, Any]) -> dict[str, Any]:
        scene = str(cand["scene_id"])
        date = str(cand["utc"])[:10]
        key = f"IH_S1|{cell_id}|{scene}"
        hit: dict[str, Any] | None = cache.get(key)
        if hit is None:
            hit = v2.live_s1_fraction(ee, scene, date, grid, region_rect)
            hit["evidence_source"] = "LIVE_GEE_EXPORT_GRID"
            cache.put(key, hit)
        frac = float(hit["fraction"])
        floor_frac = float(hit["s1_floor_check_fraction"])
        if (frac >= A.ACTUAL_MASK_GATE) != (floor_frac >= A.ACTUAL_MASK_GATE):
            raise RuntimeError(
                f"STOP_OWNER_REVIEW: S1 dualpol mask ({frac:.4f}) and "
                f"literal > -70 dB check ({floor_frac:.4f}) disagree on "
                f"the {A.ACTUAL_MASK_GATE:.2f} gate for {cell_id} {scene}")
        return hit

    year_ledger: list[dict[str, Any]] = []
    chosen_year: int | None = None
    chosen_slots: list[dict[str, Any]] = []
    for year in YEARS_DESC:
        candidates = discover_s2_candidates(ee, cell_id, year)
        slots = A.select_tertile_slots(
            cell_id, year, "sentinel2", candidates, A.s2_slot_rank, eval_s2)
        by_event = {str(c["event_id"]): c for c in candidates}
        for slot in slots:
            if slot["status"] == A.STATUS_ELIGIBLE:
                c0 = by_event[slot["event_id"]]
                slot.update({
                    "scene_ids": str(c0["scene_ids"]),
                    "product_ids_source": str(c0["product_ids"]),
                    "mgrs_tiles": str(c0["mgrs_tiles"]),
                    "member_scene_count": int(c0["member_scene_count"]),
                    "platform": str(c0["platform"])})
        n_elig = sum(1 for s in slots if s["status"] == A.STATUS_ELIGIBLE)
        year_ledger.append({
            "year": year,
            "n_candidates": len(candidates),
            "n_eligible_slots": n_elig,
            "slot_statuses": [s["status"] for s in slots]})
        if n_elig >= 1:
            chosen_year, chosen_slots = year, slots
            break
    pairings: list[dict[str, Any]] = []
    if chosen_year is not None:
        pools = discover_s1_candidates(ee, cell_id, chosen_year)
        for slot in chosen_slots:
            if slot["status"] == A.STATUS_ELIGIBLE:
                pairings.append(A.pair_s2_event(slot, pools, eval_s1))
    return {"cell_id": cell_id, "region": cell["region"],
            "acquisition_year": chosen_year,
            "year_ledger": year_ledger,
            "s2_slots": chosen_slots,
            "pairings": pairings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset-progress", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()

    candidates = build_candidates()
    cells = candidates["cells"]

    if args.freeze:
        _freeze(candidates)
        return 0

    if os.environ.get("SPARTINA_INTL_H_SELECT") != "1":
        raise SystemExit(
            "live gate selection needs SPARTINA_INTL_H_SELECT=1 "
            "(explicit operator opt-in; reduceRegion coverage only)")
    if configured_project() is None:
        raise SystemExit("export SPARTINA_GEE_PROJECT=<project-id> first")
    initialize()
    import ee  # imported after auth gate

    v2 = _load_module("issue19_v2_plan",
                      "scripts/data/national/build_pilot_event_plan_v2.py")
    cache = v2.CoverageCache(CACHE_JSON)
    if CACHE_JSON.exists() and "product" in cache.doc:
        cache.doc["product"] = "spartinaset_intl_h_coverage_cache"

    PROGRESS_JSON.parent.mkdir(parents=True, exist_ok=True)
    if PROGRESS_JSON.exists() and not args.reset_progress:
        progress = json.loads(PROGRESS_JSON.read_text("utf-8"))
    else:
        progress = {"product": "SPARTINASET_INTL_H_SELECTION_PROGRESS",
                    "cells": {}}

    for cell in cells:
        cid = str(cell["cell_id"])
        if cid in progress["cells"]:
            print(f"{cid}: cached", flush=True)
            continue
        rec = process_cell(ee, cell, cache, v2)
        progress["cells"][cid] = rec
        PROGRESS_JSON.write_text(
            json.dumps(progress, indent=2, default=str), "utf-8")
        n_s2 = sum(1 for s in rec["s2_slots"]
                   if s["status"] == A.STATUS_ELIGIBLE)
        n_p = sum(1 for p in rec["pairings"] if p["status"] == A.STATUS_PAIRED)
        print(f"{cid} ({rec['region']}, year {rec['acquisition_year']}): "
              f"s2_eligible={n_s2} paired_lte7={n_p}", flush=True)

    n_done = sum(1 for c in cells if str(c["cell_id"]) in progress["cells"])
    print(f"progress: {n_done}/{len(cells)} cells; rerun with --freeze "
          "to assemble the frozen plan")
    return 0


TERTILE_TAG = {"EARLY": "E", "MID": "M", "LATE": "L"}


def _plan_rows(candidates: dict[str, Any],
               progress: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cell in candidates["cells"]:
        cid = str(cell["cell_id"])
        rec = progress["cells"].get(cid)
        if rec is None:
            continue
        short = cid.removeprefix("IH10K-")
        for slot in rec["s2_slots"]:
            if slot["status"] != A.STATUS_ELIGIBLE:
                continue
            pid = f"IH_{short}_S2_{int(slot['year'])}_{TERTILE_TAG[slot['tertile']]}"
            rows.append({
                "product_id": pid, "cell_id": cid,
                "region": cell["region"], "epsg": cell["epsg"],
                "sensor": "sentinel2", "year": int(slot["year"]),
                "tertile": slot["tertile"], "status": slot["status"],
                "event_id": slot["event_id"], "event_utc": slot["event_utc"],
                "doy": int(slot["doy"]),
                "cloud_fraction": float(slot["cloud_fraction"]),
                "actual_observed_fraction":
                    float(slot["actual_observed_fraction"]),
                "evidence_source": slot["evidence_source"],
                "scene_ids": slot["scene_ids"],
                "product_ids_source": slot.get("product_ids_source", ""),
                "mgrs_tiles": slot.get("mgrs_tiles", ""),
                "member_scene_count": int(slot["member_scene_count"]),
                "platform": slot.get("platform", "")})
        for pairing in rec["pairings"]:
            if pairing["status"] != A.STATUS_PAIRED:
                continue
            pid = f"IH_{short}_S1_{int(pairing['year'])}_{TERTILE_TAG[pairing['tertile']]}"
            rows.append({
                "product_id": pid, "cell_id": cid,
                "region": cell["region"], "epsg": cell["epsg"],
                "sensor": "sentinel1", "year": int(pairing["year"]),
                "tertile": pairing["tertile"], "status": pairing["status"],
                "event_id": pairing["s1_event_id"],
                "event_utc": pairing["s1_event_utc"],
                "doy": int(pairing["s1_doy"]),
                "gap_days": int(pairing["gap_days"]),
                "pass": pairing["pass"],
                "relative_orbit": pairing["relative_orbit"],
                "actual_observed_fraction":
                    float(pairing["actual_observed_fraction"]),
                "evidence_source": pairing["evidence_source"],
                "scene_ids": pairing["s1_scene_id"],
                "pair_token": pairing["pair_token"],
                "s2_event_id": pairing["s2_event_id"]})
    rows.sort(key=lambda r: str(r["product_id"]))
    return rows


def _freeze(candidates: dict[str, Any]) -> None:
    progress = json.loads(PROGRESS_JSON.read_text("utf-8"))
    cells_done = [str(c["cell_id"]) for c in candidates["cells"]
                  if str(c["cell_id"]) in progress["cells"]]
    cells_missing = [str(c["cell_id"]) for c in candidates["cells"]
                     if str(c["cell_id"]) not in progress["cells"]]
    if cells_missing:
        raise SystemExit(
            f"cannot freeze: {len(cells_missing)} cells without gate "
            f"evidence: {cells_missing[:6]}")
    rows = _plan_rows(candidates, progress)

    doc = {
        "product": "H_INTERNATIONAL_ACQUISITION_PLAN",
        "workstream": "Phase V H international OOD acquisition "
                      "(S3-anchored cells, presence-only semantics, I1 "
                      "DATA_BOUND)",
        "generated_utc": _now(),
        "git_commit": git_commit(),
        "owner_authorization": OWNER_AUTHORIZATION,
        "namespace": {
            "value": "INTERNATIONAL_OOD_EVAL",
            "isolation": "fully disjoint from the STAGE_D/spartinaset/"
                         "spartinashift China namespace (H3 HARD-4); no "
                         "unit, cell or product may merge into STAGE_D "
                         "manifests, dev/eval splits or training input"},
        "upstream": candidates["upstream"],
        "candidate_cells_document": {
            "path": str(CANDIDATES_JSON.relative_to(REPO_ROOT)),
            "sha256": sha256(CANDIDATES_JSON),
            "document_checksum": candidates["document_checksum"]},
        "h5_evidence": {
            "registry": str(H5_REGISTRY.relative_to(REPO_ROOT)),
            "support_matrix": str(H5_MATRIX.relative_to(REPO_ROOT)),
            "s3_rows": 146,
            "s3_points": 29207,
            "support_matrix_verdict": "I2 EXECUTABLE_NOW in US_ATLANTIC_GULF, "
                                      "UK_NW_EUROPE, US_PACIFIC, AUSTRALIA, "
                                      "NEW_ZEALAND; I1 DATA_BOUND everywhere"},
        "grid_convention": {
            "cells": "per-region UTM 10 km cells (H3 grid_convention "
                     "international_adaptation; OQ-7 resolved per cell by "
                     "the cell's own UTM zone), lattice anchored at "
                     "projected (0,0); edges multiples of 10 km",
            "id_grammar": "IH10K-Z{zone:02d}{N|S}-R{row:05d}-C{col:05d}",
            "export_grid": "covering_grid 10 m lattice over the exact cell "
                           "bounds -> export grid equals the cell exactly "
                           "(1000x1000 px) for S2 and S1",
            "h3_30m_eval_grid": "eval-time normalization only (origin "
                                "snapped to 30 m multiples); 10 m "
                                "products aggregate DOWN to it; no "
                                "upsampling (H3 HARD-5)"},
        "rules": {
            "years_scan_desc": list(YEARS_DESC),
            "year_rule": "cell acquisition year = first year (2024 -> 2020) "
                         "with >= 1 eligible S2 slot; all scanned years "
                         "ledgered honestly",
            "phenology_window_doy": [AUTUMN_DOY_START, AUTUMN_DOY_END],
            "tertiles": [{"name": n, "doy_min": lo, "doy_max": hi,
                          "preferred_center_doy": c}
                         for n, lo, hi, c in A.TERTILES],
            "max_datatakes_per_cell_year": A.MAX_DATATAKES_PER_CELL_YEAR,
            "one_event_per_tertile": True,
            "no_cross_tertile_borrowing": True,
            "composite": "same-datatake ordered union; no cross-date",
            "scene_cloud_max": A.OPTICAL_CLOUD_MAX,
            "required_bands_for_observed_mask": ["B2", "B3", "B4", "B8"],
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "s1_primary_gap_days_max": A.S1_PRIMARY_GAP_DAYS,
            "s1_sensitivity_gap_days": A.S1_SENSITIVITY_GAP_DAYS,
            "s1_sensitivity_usage": "ledgered only; never exported",
            "s1_mode": "IW", "s1_polarization": "VV+VH",
            "s1_validity_token": "s1_dualpol_valid_v2",
            "pass_fusion": "FORBIDDEN",
            "evidence": "LIVE_GEE_EXPORT_GRID reduceRegion census on the "
                        "exact export crsTransform before any submission; "
                        "nothing estimated",
            "label_independent": True,
            "threshold_relaxation_forbidden": True,
            "au_window_caveat": "DOY 260-320 is the project's frozen "
                                "autumn observation convention; for "
                                "southern-hemisphere cells it is local "
                                "spring; kept verbatim per task rules",
        },
        "species_truth_semantics": {
            "headline": "labels are PRESENCE-ONLY S3 occurrence points; no "
                        "segmentation labels exist internationally",
            "i1": "DATA_BOUND (no S1/S2 species-level segmentation labels "
                  "exist internationally)",
            "i2_i3_support": "this batch provides occurrence-detection "
                             "(I2) and environmental-characterization "
                             "(I3) support only",
            "model_use": "model outputs over these cells can be evaluated "
                         "for detection (point-in-polygon recall style) "
                         "but NEVER as segmentation truth",
            "hard3": "generic marsh is NEVER species truth; S. anglica is "
                     "a different species from the training target "
                     "S. alterniflora (H3 OQ-3: no soft positive)",
            "us_pacific_oq4": "US Pacific cells serve I2 occurrence "
                              "detection only (ISP species attribution; "
                              "S. foliosa vs invasive hybrid is a hard "
                              "confounder); C-CAP generic class 18 stays "
                              "excluded per H3 OQ-4",
        },
        "counts": {
            "cells": len(cells_done),
            "cells_with_eligible_year": sum(
                1 for cid in cells_done
                if progress["cells"][cid]["acquisition_year"] is not None),
            "cells_all_years_rejected": sum(
                1 for cid in cells_done
                if progress["cells"][cid]["acquisition_year"] is None),
            "s2_products": sum(1 for r in rows if r["sensor"] == "sentinel2"),
            "s1_products": sum(1 for r in rows if r["sensor"] == "sentinel1"),
            "products_total": len(rows),
            "est_tasks": sum({"sentinel2": 2, "sentinel1": 1}
                             [r["sensor"]] for r in rows),
        },
        "cells": [_plan_cell(cell, progress)
                  for cell in candidates["cells"]],
        "product_rows": rows,
    }
    doc["document_checksum"] = A.document_checksum(doc)
    import pandas as pd

    pd.DataFrame(rows).to_csv(OUT_PLAN_CSV, index=False)
    doc["plan_csv_sha256"] = sha256(OUT_PLAN_CSV)
    doc["document_checksum"] = A.document_checksum(doc)
    OUT_PLAN_JSON.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    print(f"froze {OUT_PLAN_JSON.name} (checksum "
          f"{doc['document_checksum'][:12]}): {doc['counts']}")


def _rebuild_slot_extras(
    progress: dict[str, Any], candidates: dict[str, Any],
) -> dict[tuple[str, str], dict[str, Any]]:
    """scene_ids / member count / platform for every picked S2 event.

    select_tertile_slots ledger keeps evaluated metadata minus the scene
    lists; the exporter needs them, so they are rebuilt from the same
    discovery inputs recorded per cell-year in the progress doc
    (n_candidates) + cache. To stay exact, the discovery is replayed
    offline against the cache (no new GEE calls when warm).
    """
    raise SystemExit("placeholder")


def _plan_cell(cell: dict[str, Any],
               progress: dict[str, Any]) -> dict[str, Any]:
    rec = progress["cells"][str(cell["cell_id"])]
    return {**cell, "gate_ledger": rec}


if __name__ == "__main__":
    raise SystemExit(main())
