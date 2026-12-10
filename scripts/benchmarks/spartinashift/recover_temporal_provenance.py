#!/usr/bin/env python3
"""Phase VIII P1 - recover acquisition dates for landed EO products LOCALLY.

The frozen export indices and TRAINING_QUEUE_V3 deliberately expose only
{product_id, cell_id, sensor, year, tertile, n_bytes, qa_gate_pass, manifest}.
The per-product GEE export manifests, however, retain catalog sensing times
(``system:time_start`` / ``scene_time_start_epoch_ms``), source product IDs,
planned event UTC and export task timestamps.

This script is strictly READ-ONLY for every existing registry/index/manifest.
It writes ONLY new files:

  benchmarks/.../phase2/TEMPORAL_PROVENANCE_EXTENSION_V1.csv
  benchmarks/.../phase2/TEMPORAL_PROVENANCE_RECOVERY_SUMMARY.json
The compact full CSV is normally <1 MiB. If a future extension exceeds the
hook limit, the script writes the full CSV under work/ and keeps a
scope-complete committed slice plus an explicit pointer in the summary.

No GEE/network access, no downloads, no raster reads, no label reads.
``stage_d_eval`` membership is metadata-only; its labels are never accessed.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""  # CPU metadata only; never initialize GPU

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
PHASE2 = V1B / "phase2"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

OUT_CSV = PHASE2 / "TEMPORAL_PROVENANCE_EXTENSION_V1.csv"
OUT_JSON = PHASE2 / "TEMPORAL_PROVENANCE_RECOVERY_SUMMARY.json"
WORK_FULL = (REPO / "work/spartinaset/derived/temporal_provenance"
             / "TEMPORAL_PROVENANCE_EXTENSION_V1.csv")
MAX_COMMIT_BYTES = 1_000_000

REGISTRIES = [
    "work/spartinaset/pilot/export/pilot83_export_index.json",
    "work/spartinaset/stage_d/export/stage_d_export_index.json",
    "work/issue21/export/v02_export_index.json",
    "work/issue21/export_repair/v021_export_index.json",
    "work/spartinaset/g2/export/g2_export_index.json",
    "work/spartinaset/intl_h/export/intl_h_export_index.json",
]
QUEUE = "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
HOLDOUT_FREEZE = "work/experiments_phase3/scaling_v2/holdout_freeze.json"
PHASE7_AUDIT = ("work/experiments_phase3/phase7_runs/audit_phase8/"
                "audit_static.json")
PILOT_LEDGER = "work/spartinaset/pilot/plan/PILOT83_S1_PAIRING_LEDGER.json"
STAGE_D_LEDGER = "work/spartinaset/stage_d/plan/STAGE_D_S1_PAIRING_LEDGER.json"

UTC = dt.timezone.utc
S2_RE = re.compile(r"_(\d{8}T\d{6})_")
S1_RE = re.compile(r"_(\d{8}T\d{6})_")
LANDSAT_RE = re.compile(r"_(\d{8})_\d{8}_")


def utcnow() -> str:
    return dt.datetime.now(UTC).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iso_utc(value: dt.datetime) -> str:
    return value.astimezone(UTC).isoformat()


def parse_iso(value):
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def epoch_to_dt(value) -> dt.datetime | None:
    try:
        ms = float(value)
    except (TypeError, ValueError):
        return None
    if ms <= 0:
        return None
    return dt.datetime.fromtimestamp(ms / 1000.0, UTC)


def scene_id_datetime(ids: list[str]) -> tuple[dt.datetime | None, str]:
    """Parse a datetime from a source scene/product ID.

    Returns (datetime, precision).  Full Sentinel IDs carry HHMMSS; Landsat
    IDs carry only the acquisition date.  This is deliberately labeled
    SCENE_ID_DERIVED, not catalog-observed ACTUAL.
    """
    for sid in ids:
        m = S2_RE.search(sid) or S1_RE.search(sid)
        if m:
            try:
                return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(
                    tzinfo=UTC), "second"
            except ValueError:
                pass
        m = LANDSAT_RE.search(sid)
        if m:
            try:
                return dt.datetime.strptime(m.group(1), "%Y%m%d").replace(
                    tzinfo=UTC), "day"
            except ValueError:
                pass
        # Short S2 system:index form: YYYYMMDDTHHMMSS_...
        m = re.match(r"^(\d{8}T\d{6})_", sid)
        if m:
            try:
                return dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(
                    tzinfo=UTC), "second"
            except ValueError:
                pass
    return None, ""


def extract_manifest_dates(m: dict):
    """Return sensing datetimes and provenance for one export manifest."""
    pc = m.get("processing_config") or {}
    epochs: list = []
    field = ""
    raw = pc.get("scene_time_start_epoch_ms")
    if isinstance(raw, list):
        epochs = [x for x in raw if x is not None]
        field = "processing_config.scene_time_start_epoch_ms[]"
    elif raw is not None:
        epochs = [raw]
        field = "processing_config.scene_time_start_epoch_ms"
    if not epochs:
        raw = (pc.get("properties") or {}).get("system:time_start")
        if raw is not None:
            epochs = [raw]
            field = "processing_config.properties.system:time_start"

    dts = [d for d in (epoch_to_dt(x) for x in epochs) if d is not None]
    source_ids: list[str] = []
    contrib = pc.get("contributing_source_product_ids")
    if isinstance(contrib, list):
        source_ids.extend(str(x) for x in contrib if x)
    elif contrib:
        source_ids.append(str(contrib))
    if pc.get("source_product_id"):
        source_ids.append(str(pc["source_product_id"]))
    for sid in m.get("source_scene_ids") or []:
        sid = str(sid)
        if sid not in source_ids:
            source_ids.append(sid)

    scene_dt, scene_precision = scene_id_datetime(source_ids)
    planned = parse_iso(m.get("acquisition_utc_planned"))

    export_times = []
    for task in m.get("export_tasks") or []:
        tr = task.get("terminal_result") or {}
        d = epoch_to_dt(tr.get("update_timestamp_ms"))
        if d is not None:
            export_times.append(d)

    if dts:
        # Same-datatake multi-tile mosaics differ by only seconds.  Use the
        # earliest catalog time as the representative product sensing time;
        # all source IDs and the distinct-time count remain in the row.
        sensing = min(dts)
        cls = "ACTUAL"
        precision = "timestamp_ms"
        basis = field
        if scene_dt is not None and scene_dt.date() != sensing.date():
            # Never silently create a hybrid date if the two disagree.
            cls = "ACTUAL_DATE_CONFLICT"
    elif scene_dt is not None:
        sensing = scene_dt
        cls = "SCENE_ID_DERIVED"
        precision = scene_precision
        basis = "source product/scene ID datetime"
    else:
        sensing = None
        cls = "UNKNOWN"
        precision = ""
        basis = ""

    return {
        "sensing": sensing,
        "all_sensing": dts,
        "class": cls,
        "precision": precision,
        "basis": basis,
        "source_ids": source_ids,
        "scene_dt": scene_dt,
        "planned": planned,
        "export_update": max(export_times) if export_times else None,
    }


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    frac = pos - lo
    return xs[lo] * (1 - frac) + xs[hi] * frac


TERTILE = {"E": "EARLY", "M": "MID", "L": "LATE"}


def tertile_of_pid(pid: str) -> str:
    return TERTILE.get(pid.rsplit("_", 1)[-1], "")


def sequence_stats(pairs: list[dict]) -> dict:
    """Within-cell spacing between the 1-3 seasonal pair observations.

    Observation time is the S2 catalog sensing timestamp (the S1 leg has its
    own, separately recorded timestamp and offset).  Only consecutive present
    tertile slots contribute an interval; missing slots are not fabricated.
    """
    by_cell = defaultdict(list)
    for p in pairs:
        if p["s2_dt"] is not None:
            by_cell[p["cell_id"]].append(p)
    nobs_hist = Counter(len(v) for v in by_cell.values())
    transitions = defaultdict(list)
    all_gaps, spans = [], []
    for cid, obs in by_cell.items():
        obs.sort(key=lambda p: p["s2_dt"])
        if len(obs) >= 2:
            spans.append((obs[-1]["s2_dt"] - obs[0]["s2_dt"]).total_seconds()
                         / 86400.0)
        for a, b in zip(obs, obs[1:]):
            gap = (b["s2_dt"] - a["s2_dt"]).total_seconds() / 86400.0
            all_gaps.append(gap)
            transitions[f"{a.get('tertile') or tertile_of_pid(a['s2'])}->"
                        f"{b.get('tertile') or tertile_of_pid(b['s2'])}"].append(gap)

    def dst(xs):
        if not xs:
            return {}
        return {"n": len(xs), "min": round(min(xs), 3),
                "median": round(percentile(xs, 0.5), 3),
                "p05": round(percentile(xs, 0.05), 3),
                "p95": round(percentile(xs, 0.95), 3),
                "max": round(max(xs), 3),
                "mean": round(statistics.fmean(xs), 3)}

    tertile_doy = defaultdict(list)
    for p in pairs:
        if p["s2_dt"] is not None:
            t = p.get("tertile") or tertile_of_pid(p["s2"])
            tertile_doy[t].append(p["s2_dt"].timetuple().tm_yday)
    return {
        "n_cells_with_dated_s2_observation": len(by_cell),
        "n_observations_per_cell_hist": {str(k): v for k, v in
                                         sorted(nobs_hist.items())},
        "consecutive_present_observation_gap_days": dst(all_gaps),
        "gap_days_by_tertile_transition": {k: dst(v) for k, v in
                                           sorted(transitions.items())},
        "within_cell_first_to_last_span_days_multi_obs_cells": dst(spans),
        "s2_actual_doy_by_tertile": {
            t: {"n": len(vs), "min": min(vs), "median": round(
                    percentile(vs, 0.5), 1), "max": max(vs)}
            for t, vs in sorted(tertile_doy.items())},
    }


def offset_stats(pairs: list[dict]) -> dict:
    """pairs: [{s2_dt, s1_dt}] with datetimes or None."""
    both = [p for p in pairs if p["s2_dt"] is not None and p["s1_dt"] is not None]
    elapsed = [(p["s1_dt"] - p["s2_dt"]).total_seconds() / 86400.0
               for p in both]
    absolute = [abs(x) for x in elapsed]
    cal_signed = [(p["s1_dt"].date() - p["s2_dt"].date()).days for p in both]
    cal_abs = [abs(x) for x in cal_signed]

    def dist(xs):
        if not xs:
            return {}
        return {
            "n": len(xs),
            "min": round(min(xs), 4),
            "p05": round(percentile(xs, 0.05), 4),
            "median": round(percentile(xs, 0.50), 4),
            "p95": round(percentile(xs, 0.95), 4),
            "max": round(max(xs), 4),
            "mean": round(statistics.fmean(xs), 4),
        }

    return {
        "n_pairs": len(pairs),
        "n_both_dates": len(both),
        "n_s2_only": sum(p["s2_dt"] is not None and p["s1_dt"] is None
                         for p in pairs),
        "n_s1_only": sum(p["s1_dt"] is not None and p["s2_dt"] is None
                         for p in pairs),
        "n_neither": sum(p["s2_dt"] is None and p["s1_dt"] is None
                         for p in pairs),
        "signed_elapsed_days_S1_minus_S2": dist(elapsed),
        "abs_elapsed_days": dist(absolute),
        "signed_calendar_day_offset_hist_S1_minus_S2": {
            str(k): v for k, v in sorted(Counter(cal_signed).items())},
        "abs_calendar_day_gap_hist": {
            str(k): v for k, v in sorted(Counter(cal_abs).items())},
    }


def main() -> int:
    generated = utcnow()
    registry_before = {r: sha256_file(REPO / r) for r in REGISTRIES}
    queue_sha_before = sha256_file(REPO / QUEUE)
    eval_frozen_path = REPO / ("work/experiments_phase3/b_scaling_v3/"
                               "eval_items_frozen_v1.json")
    eval_frozen_sha_before = (sha256_file(eval_frozen_path)
                              if eval_frozen_path.exists() else None)

    # Queue membership is metadata only; no label raster is opened.
    queue = json.load(open(REPO / QUEUE))
    q_document_checksum = queue.get("document_checksum")
    dev_units = queue["dev_queue"]
    eval_units = queue["stage_d_eval_excluded"]["units"]
    dev_products = {p["product_id"] for u in dev_units for p in u["products"]}
    eval_products = {p["product_id"] for u in eval_units for p in u["products"]}

    rows: dict[str, dict] = {}
    registry_stats = {}
    manifest_sha_cache: dict[str, str] = {}

    for rel in REGISTRIES:
        path = REPO / rel
        idx = json.load(open(path))
        prods = idx["products"]
        schema_keys = sorted({k for p in prods for k in p})
        reg_sha = registry_before[rel]
        rs = {"sha256": reg_sha, "n_entries": len(prods),
              "index_entry_keys": schema_keys,
              "n_manifests_found": 0, "by_sensor": {},
              "date_field_presence_in_manifests": Counter()}
        sensor_counts = defaultdict(Counter)

        for entry in prods:
            pid = entry["product_id"]
            mrel = entry.get("manifest")
            mpath = REPO / mrel if mrel else None
            if mpath is None or not mpath.exists():
                raise FileNotFoundError(f"missing manifest for {pid}: {mrel}")
            if mrel not in manifest_sha_cache:
                manifest_sha_cache[mrel] = sha256_file(mpath)
            m = json.load(open(mpath))
            if m.get("product_id") not in (None, pid):
                raise RuntimeError(f"manifest product mismatch: {pid} vs "
                                   f"{m.get('product_id')}")
            ext = extract_manifest_dates(m)
            rs["n_manifests_found"] += 1
            pc = m.get("processing_config") or {}
            rs["date_field_presence_in_manifests"][
                "acquisition_utc_planned"] += int(bool(m.get(
                    "acquisition_utc_planned")))
            rs["date_field_presence_in_manifests"]["day_of_year"] += int(
                m.get("day_of_year") is not None)
            rs["date_field_presence_in_manifests"]["source_scene_ids"] += int(
                bool(m.get("source_scene_ids")))
            rs["date_field_presence_in_manifests"][
                "scene_time_start_epoch_ms"] += int(
                    pc.get("scene_time_start_epoch_ms") is not None)
            rs["date_field_presence_in_manifests"][
                "properties.system:time_start"] += int(
                    bool((pc.get("properties") or {}).get("system:time_start")))

            sensor = entry["sensor"]
            sensor_counts[sensor][ext["class"]] += 1
            sensor_counts[sensor]["precision:" + ext["precision"]] += 1
            if ext["sensing"] is not None:
                sensor_counts[sensor]["dated"] += 1

            planned = ext["planned"]
            agreement = None
            if planned is not None and ext["all_sensing"]:
                # Nearest catalog time, relevant for multi-tile mosaics.
                delta = min(abs((planned - d).total_seconds())
                            for d in ext["all_sensing"])
                agreement = delta

            row = {
                "product_id": pid,
                "cell_id": entry["cell_id"],
                "sensor": sensor,
                "year": entry.get("year", ""),
                "tertile": entry.get("tertile", ""),
                "sensing_datetime_utc": (iso_utc(ext["sensing"])
                                         if ext["sensing"] else ""),
                "sensing_date": (ext["sensing"].date().isoformat()
                                 if ext["sensing"] else ""),
                "doy_actual": (ext["sensing"].timetuple().tm_yday
                               if ext["sensing"] else ""),
                "date_precision": ext["precision"],
                "confidence_class": ext["class"],
                "source_of_date": ext["basis"],
                "n_source_scenes": len(ext["all_sensing"]) or len(ext["source_ids"]),
                "planned_acquisition_utc": (iso_utc(planned) if planned else ""),
                "planned_vs_catalog_nearest_abs_sec": (
                    f"{agreement:.3f}" if agreement is not None else ""),
                "export_terminal_update_utc": (
                    iso_utc(ext["export_update"]) if ext["export_update"] else ""),
                # Internal full list (all contributing scenes); the compact
                # CSV carries the primary ID only, while source_path retains
                # the complete manifest with every contributing ID.
                "source_product_ids": "|".join(ext["source_ids"]),
                "source_product_id": (ext["source_ids"][0]
                                      if ext["source_ids"] else ""),
                "source_path": mrel,
                "source_registry": rel,
                "source_registry_sha256": reg_sha,
                "manifest_sha256": manifest_sha_cache[mrel],
                # Filled after V7 scope reconstruction.
                "scope_flags": "",
                "v7_train_seeds": "",
            }
            if pid in rows:
                # A product can occur in merged panel+repair only if IDs are
                # unique; do not silently overwrite duplicates.
                raise RuntimeError(f"duplicate product_id across registries: {pid}")
            rows[pid] = row

        rs["by_sensor"] = {s: dict(c) for s, c in sorted(sensor_counts.items())}
        rs["date_field_presence_in_manifests"] = dict(
            rs["date_field_presence_in_manifests"])
        registry_stats[rel] = rs

    # ---------------- V7 exact item pools (metadata + pair structure only)
    import run_phase5_b_scaling as B  # noqa: E402
    import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402
    import run_phase6_prototype_b_fusion as PBF  # noqa: E402

    queue_checked = B.load_queue()
    seeds = [42, 17, 2026, 7, 123]
    seed_pairs: dict[int, list[dict]] = {}
    seed_pair_rows: dict[int, list[dict]] = {}
    train_seed_membership: dict[str, set[int]] = defaultdict(set)
    all_dev_pairs = []

    for u in dev_units:
        for p in P4.fusion_pairs_for_unit(u):
            all_dev_pairs.append({"cell_id": u["cell_id"], **p})

    for seed in seeds:
        units = B.select_units(queue_checked, {"mode": "clu", "k": 100,
                                               "seed": seed})
        matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
        pairs = PBF.pair_rows(matched)
        seed_pair_rows[seed] = pairs
        enriched = []
        for p in pairs:
            s2 = rows.get(p["s2"])
            s1 = rows.get(p["s1"])
            if s2 is None or s1 is None:
                raise KeyError(f"V7 pair product absent from extension: {p}")
            train_seed_membership[p["s2"]].add(seed)
            train_seed_membership[p["s1"]].add(seed)
            enriched.append({
                "cell_id": p["cell_id"], "s2": p["s2"], "s1": p["s1"],
                "s2_dt": parse_iso(s2["sensing_datetime_utc"]),
                "s1_dt": parse_iso(s1["sensing_datetime_utc"]),
            })
        seed_pairs[seed] = enriched

    val_items, hold_items = B.load_eval_items()
    holdout_raw, holdout_skipped = P4.holdout_fusion_items()
    val_raw, val_dropped = P4.to_fusion_val_items(val_items)

    def enrich_eval(raw):
        out = []
        for p in raw:
            s2 = rows[p["s2_pid"]]
            s1 = rows[p["s1_pid"]]
            out.append({"cell_id": p["cell_id"], "s2": p["s2_pid"],
                        "s1": p["s1_pid"],
                        "s2_dt": parse_iso(s2["sensing_datetime_utc"]),
                        "s1_dt": parse_iso(s1["sensing_datetime_utc"])})
        return out

    holdout_pairs = enrich_eval(holdout_raw)
    val_pairs = enrich_eval(val_raw)

    for p in holdout_raw:
        for pid in (p["s2_pid"], p["s1_pid"]):
            rows[pid]["scope_flags"] += ";V7_HOLDOUT_FUSION"
    for p in val_raw:
        for pid in (p["s2_pid"], p["s1_pid"]):
            rows[pid]["scope_flags"] += ";V7_VAL_FUSION"
    for pid, seedset in train_seed_membership.items():
        rows[pid]["v7_train_seeds"] = "|".join(str(s) for s in sorted(seedset))
        rows[pid]["scope_flags"] += ";V7_TRAIN_UNION"

    for pid, row in rows.items():
        flags = []
        if row["source_registry"].endswith("pilot83_export_index.json"):
            flags.append("PILOT83_414")
        if pid in dev_products:
            flags.append("QUEUE_DEV_V3")
        if pid in eval_products:
            flags.append("STAGE_D_EVAL_26_METADATA_ONLY")
        if row["v7_train_seeds"]:
            flags.append("V7_TRAIN_UNION")
        if ";V7_HOLDOUT_FUSION" in row["scope_flags"]:
            flags.append("V7_HOLDOUT_FUSION")
        if ";V7_VAL_FUSION" in row["scope_flags"]:
            flags.append("V7_VAL_FUSION")
        row["scope_flags"] = ";".join(dict.fromkeys(flags))

    def enrich_dev(raw):
        out = []
        for p in raw:
            s2 = rows[p["s2"]]
            s1 = rows[p["s1"]]
            out.append({"cell_id": p["cell_id"], "s2": p["s2"], "s1": p["s1"],
                        "s2_dt": parse_iso(s2["sensing_datetime_utc"]),
                        "s1_dt": parse_iso(s1["sensing_datetime_utc"])})
        return out

    # all_dev_pairs uses keys s2/s1 already.
    all_dev_enriched = enrich_dev(all_dev_pairs)

    phase7 = json.load(open(REPO / PHASE7_AUDIT))
    phase7_pairing = phase7.get("pairing", {})
    seed_summary = {}
    for seed in seeds:
        st = offset_stats(seed_pairs[seed])
        audit = phase7_pairing.get(f"train_seed{seed}", {})
        st["n_units_selected"] = 100
        st["n_units_matched"] = sum(
            1 for u in B.select_units(queue_checked, {"mode": "clu", "k": 100,
                                                       "seed": seed})
            if P4.fusion_pairs_for_unit(u))
        pilot_only = [p for p in seed_pairs[seed]
                      if p["s2"].startswith("P83_")
                      and p["s1"].startswith("P83_")]
        pst = offset_stats(pilot_only)
        p_abs = pst.get("abs_elapsed_days", {})
        st["phase_vii_audit"] = {
            "n_pairs": audit.get("n_pairs"),
            "n_with_manifest_dates": audit.get("n_with_manifest_dates"),
            "abs_offset_days_min": audit.get("abs_offset_days_min"),
            "abs_offset_days_max": audit.get("abs_offset_days_max"),
        }
        st["pilot_only_recomputed"] = {
            "n_both_dates": pst["n_both_dates"],
            "abs_offset_days_min": p_abs.get("min"),
            "abs_offset_days_max": p_abs.get("max"),
        }
        st["phase_vii_reproduced"] = (
            audit.get("n_pairs") == st["n_pairs"]
            and audit.get("n_with_manifest_dates") == pst["n_both_dates"]
            and abs((audit.get("abs_offset_days_min") or 0)
                    - (p_abs.get("min") or 0)) < 0.011
            and abs((audit.get("abs_offset_days_max") or 0)
                    - (p_abs.get("max") or 0)) < 0.011)
        seed_summary[str(seed)] = st

    union_pairs = {}
    for seed in seeds:
        for p in seed_pairs[seed]:
            union_pairs[(p["cell_id"], p["s2"], p["s1"])] = p
    union_list = list(union_pairs.values())
    union_product_ids = set()
    for p in union_list:
        union_product_ids.update((p["s2"], p["s1"]))

    # Calendar-gap cross-check against the frozen acquisition ledgers.
    ledger_gap = {}
    for name, rel in (("pilot83", PILOT_LEDGER), ("stage_d", STAGE_D_LEDGER)):
        led = json.load(open(REPO / rel))
        ledger_gap[name] = {
            "path": rel,
            "sha256": sha256_file(REPO / rel),
            "counts": led.get("counts"),
        }

    scene_id_crosscheck = Counter()
    for r in rows.values():
        sdt, _ = scene_id_datetime(r["source_product_ids"].split("|"))
        cdt = parse_iso(r["sensing_datetime_utc"])
        if sdt is None or cdt is None:
            scene_id_crosscheck["not_available"] += 1
        elif sdt.date() == cdt.date():
            scene_id_crosscheck["same_utc_calendar_date"] += 1
        else:
            scene_id_crosscheck["different_utc_calendar_date"] += 1

    # ---------------- coverage tables
    def coverage(product_ids):
        rs = Counter()
        by_sensor = defaultdict(Counter)
        dates = defaultdict(list)
        for pid in product_ids:
            r = rows[pid]
            rs[r["confidence_class"]] += 1
            rs["precision:" + r["date_precision"]] += 1
            by_sensor[r["sensor"]][r["confidence_class"]] += 1
            if r["sensing_date"]:
                by_sensor[r["sensor"]]["dated"] += 1
                dates[r["sensor"]].append(r["sensing_date"])
        ranges = {s: {"min": min(ds), "max": max(ds), "n": len(ds)}
                  for s, ds in dates.items()}
        return {"n_products": len(product_ids), "all": dict(rs),
                "by_sensor": {s: dict(c) for s, c in sorted(by_sensor.items())},
                "date_ranges": ranges}

    pilot_ids = [pid for pid, r in rows.items()
                 if r["source_registry"].endswith("pilot83_export_index.json")]
    dev_ids = sorted(dev_products)
    eval_ids = sorted(eval_products)
    holdout_ids = sorted({pid for p in holdout_raw
                          for pid in (p["s2_pid"], p["s1_pid"])})
    val_ids = sorted({pid for p in val_raw for pid in (p["s2_pid"], p["s1_pid"])})

    def n_actual(ids):
        return sum(rows[pid]["confidence_class"] == "ACTUAL" for pid in ids)

    planned_agreement = Counter()
    for r in rows.values():
        if not r["planned_acquisition_utc"] or not r[
                "planned_vs_catalog_nearest_abs_sec"]:
            continue
        planned_dt = parse_iso(r["planned_acquisition_utc"])
        catalog_dt = parse_iso(r["sensing_datetime_utc"])
        if planned_dt and catalog_dt:
            planned_agreement["same_utc_calendar_date" if
                              planned_dt.date() == catalog_dt.date()
                              else "different_utc_calendar_date"] += 1
        d = float(r["planned_vs_catalog_nearest_abs_sec"])
        if d < 1:
            planned_agreement["lt_1s"] += 1
        elif d < 60:
            planned_agreement["1s_to_60s"] += 1
        elif d < 3600:
            planned_agreement["60s_to_1h"] += 1
        elif d < 86400:
            planned_agreement["1h_to_1d"] += 1
        else:
            planned_agreement["ge_1d"] += 1

    # Compact per-item schema: registry-level metadata (including exact
    # registry paths and manifest presence counts) lives in the summary JSON.
    # The optional export-task timestamp is intentionally NOT a column: it is
    # processing time, never sensing time; manifest paths retain that evidence.
    fieldnames = [
        "product_id", "cell_id", "sensor", "year", "tertile", "scope_flags",
        "v7_train_seeds", "sensing_datetime_utc", "sensing_date", "doy_actual",
        "date_precision", "confidence_class", "source_of_date",
        "n_source_scenes", "planned_acquisition_utc", "source_product_id",
        "source_path", "source_registry", "source_registry_sha256",
    ]
    all_rows = [rows[pid] for pid in sorted(rows)]

    def write_csv(path: Path, subset: list[dict]):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            w.writeheader()
            for r in subset:
                w.writerow(r)

    write_csv(OUT_CSV, all_rows)
    csv_size = OUT_CSV.stat().st_size
    committed_mode = "FULL_CSV"
    full_work_path = None
    full_csv_sha = sha256_file(OUT_CSV)
    if csv_size > MAX_COMMIT_BYTES:
        full_work_path = WORK_FULL
        write_csv(full_work_path, all_rows)
        # Keep the committed extension small but still item-keyed: all 414
        # pilot entries plus every V7 dev/eval/holdout/val-scoped row.
        committed = [r for r in all_rows
                     if r["scope_flags"] and (
                         "PILOT83_414" in r["scope_flags"]
                         or "QUEUE_DEV_V3" in r["scope_flags"]
                         or "V7_HOLDOUT_FUSION" in r["scope_flags"]
                         or "V7_VAL_FUSION" in r["scope_flags"])]
        write_csv(OUT_CSV, committed)
        committed_mode = "SCOPE_SLICE_ONLY_FULL_CSV_IN_WORK"

    registry_after = {r: sha256_file(REPO / r) for r in REGISTRIES}
    unchanged = registry_before == registry_after
    queue_unchanged = sha256_file(REPO / QUEUE) == queue_sha_before
    eval_frozen_unchanged = (
        eval_frozen_sha_before is None or eval_frozen_path.exists()
        and sha256_file(eval_frozen_path) == eval_frozen_sha_before)

    qa_checks = {
        "pilot83_414_all_ACTUAL": n_actual(pilot_ids) == 414,
        "queue_dev_1046_all_ACTUAL": n_actual(dev_ids) == 1046,
        "stage_d_eval_123_all_ACTUAL_metadata_only": n_actual(eval_ids) == 123,
        "v7_train_union_all_ACTUAL": n_actual(sorted(union_product_ids))
                                      == len(union_product_ids),
        "v7_holdout_72_all_ACTUAL": n_actual(holdout_ids) == 72,
        "v7_val_6_all_ACTUAL": n_actual(val_ids) == 6,
        "all_dev_520_pairs_have_both_dates":
            offset_stats(all_dev_enriched)["n_both_dates"] == 520,
        "holdout_36_pairs_have_both_dates":
            offset_stats(holdout_pairs)["n_both_dates"] == 36,
        "phase_vii_pilot_subset_counts_and_offsets_reproduced":
            all(v["phase_vii_reproduced"] for v in seed_summary.values()),
        "source_scene_IDs_agree_on_UTC_date_all_rows":
            scene_id_crosscheck.get("different_utc_calendar_date", 0) == 0,
        "planned_event_agrees_on_UTC_date_all_rows":
            planned_agreement.get("different_utc_calendar_date", 0) == 0,
        "registries_unchanged": unchanged,
        "queue_unchanged": queue_unchanged,
        "frozen_eval_items_unchanged": eval_frozen_unchanged,
    }

    summary = {
        "artifact": "TEMPORAL_PROVENANCE_RECOVERY_SUMMARY_V1",
        "generated_utc": generated,
        "runner": "scripts/benchmarks/spartinashift/recover_temporal_provenance.py",
        "network_access": "NONE",
        "raster_or_label_reads": "NONE (JSON metadata and queue structure only)",
        "registry_files_unchanged_during_recovery": unchanged,
        "queue_sha256_before": queue_sha_before,
        "frozen_eval_items_sha256_before": eval_frozen_sha_before,
        "qa_checks": qa_checks,
        "all_qa_checks_pass": all(qa_checks.values()),
        "queue": {
            "path": QUEUE,
            "sha256_file_bytes": sha256_file(REPO / QUEUE),
            "document_checksum": q_document_checksum,
            "n_dev_units": len(dev_units),
            "n_stage_d_eval_units_metadata_only": len(eval_units),
            "n_dev_product_rows": len(dev_products),
            "n_stage_d_eval_product_rows_metadata_only": len(eval_products),
            "product_entry_keys": sorted({k for u in dev_units
                                           for p in u["products"] for k in p}),
        },
        "registries": registry_stats,
        "coverage": {
            "all_landed_indices": coverage(sorted(rows)),
            "pilot83_414": coverage(pilot_ids),
            "queue_dev_1046": coverage(dev_ids),
            "stage_d_eval_123_metadata_only": coverage(eval_ids),
            "v7_train_unique_products_union": coverage(sorted(union_product_ids)),
            "v7_holdout_fusion_products": coverage(holdout_ids),
            "v7_val_fusion_products": coverage(val_ids),
        },
        "planned_vs_catalog_time_agreement": dict(planned_agreement),
        "scene_id_vs_catalog_date_agreement": dict(scene_id_crosscheck),
        "within_cell_sequences": {
            "all_dev": sequence_stats(all_dev_enriched),
            "train_union_across_5_seeds": sequence_stats(union_list),
            "holdout16_fusion": sequence_stats(holdout_pairs),
        },
        "v7_pairs": {
            "all_dev_same_tertile_pairs": offset_stats(all_dev_enriched),
            "train_per_seed": seed_summary,
            "train_union_across_5_seeds": offset_stats(union_list),
            "holdout16_fusion": {
                **offset_stats(holdout_pairs),
                "n_cells": len({p["cell_id"] for p in holdout_raw}),
                "cells_skipped_no_pair": holdout_skipped,
                "phase_vii_audit": phase7_pairing.get("holdout16_fusion"),
                "pilot_only_recomputed": {
                    "n_both_dates": offset_stats([
                        p for p in holdout_pairs
                        if p["s2"].startswith("P83_")
                        and p["s1"].startswith("P83_")])["n_both_dates"],
                },
            },
            "val_fusion": offset_stats(val_pairs),
        },
        "phase_vii_audit_reused": {
            "path": PHASE7_AUDIT,
            "sha256": sha256_file(REPO / PHASE7_AUDIT),
            "report": ("benchmarks/spartinashift/v1_benchmark/phase2/"
                       "PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md"),
            "report_section": "4. S1 pairing metadata",
            "limitation": ("Phase VII dated pilot-manifest pairs only; its "
                            "'pairs with manifest dates' counts are lower "
                            "bounds because SD_/V02 manifests were not queried."),
        },
        "acquisition_ledgers": ledger_gap,
        "csv": {
            "committed_path": str(OUT_CSV.relative_to(REPO)),
            "committed_mode": committed_mode,
            "committed_n_rows": sum(1 for _ in open(OUT_CSV)) - 1,
            "committed_bytes": OUT_CSV.stat().st_size,
            "committed_sha256": sha256_file(OUT_CSV),
            "full_path": (str(full_work_path.relative_to(REPO))
                          if full_work_path else str(OUT_CSV.relative_to(REPO))),
            "full_n_rows": len(all_rows),
            "full_sha256": full_csv_sha,
        },
        "date_semantics": {
            "ACTUAL": ("GEE catalog system:time_start retained in the export "
                       "manifest; sensing/acquisition time, not export time"),
            "SCENE_ID_DERIVED": ("parsed from source product/scene ID; used "
                                 "only if no catalog epoch exists"),
            "NOMINAL_YEAR": "index year/tertile only (not emitted when dated)",
            "EXPORT_TIME_ONLY": ("task creation/update timestamp; never used "
                                 "as sensing time and not emitted as a date"),
            "UNKNOWN": "no defensible sensing date found",
            "multi_scene_products": ("all contributing scenes share one UTC "
                                     "date; representative sensing time is "
                                     "the earliest catalog epoch; source IDs "
                                     "and n_source_scenes are retained"),
        },
    }

    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)

    print(json.dumps({
        "n_rows": len(all_rows),
        "csv": str(OUT_CSV),
        "mode": committed_mode,
        "committed_bytes": OUT_CSV.stat().st_size,
        "pilot414_dated": summary["coverage"]["pilot83_414"]["all"].get(
            "ACTUAL", 0),
        "queue_dev_dated": summary["coverage"]["queue_dev_1046"]["all"].get(
            "ACTUAL", 0),
        "v7_union_pairs": len(union_list),
        "holdout_pairs": len(holdout_pairs),
        "registry_unchanged": unchanged,
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
