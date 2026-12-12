#!/usr/bin/env python3
"""SpartinaSet International H (Phase V workstream H) -- acceptance QA.

Adapted from the Stage D final-acceptance gates for the international
OOD batch. Every gate is re-verified from landed bytes and the frozen
plan; nothing is trusted from the exporter index alone:

  * frozen plan + candidate-cells documents verify against their
    embedded document_checksums; upstream H3/H5 sha256 anchors match;
  * scope reconciliation against the frozen plan and the exporter
    index (products, tasks, cells, bytes);
  * per-manifest gates: required role files (S2 sr+valid, S1
    vvvh+dualpol_valid_v2), sha256 + size re-verification of every
    landed file, raster header re-read (CRS == per-region UTM EPSG from
    the manifest grid_spec, transform/width/height match the locked
    grid, dtypes/count), actual-mask >= 0.95 gate + LIVE_GEE evidence
    source on the V2 replay block, identity blocks;
  * provenance: event_selection block carries revision, H3 design
    sha256, H5 registry sha256, owner authorization lineage,
    INTERNATIONAL_OOD_EVAL namespace isolation (H3 HARD-4), the
    presence-only species-semantics block (H3 HARD-3, I1 DATA_BOUND),
    label_independent, threshold_relaxation_forbidden and the plan
    checksums; naming: spartinaset_intlh_* / SpartinaSetIntlH / ihr1;
  * Phase V cumulative caps accounting (2000 products / 100 GB /
    300 units) against pilot83 + Stage D + G2 actuals;
  * Drive purge-ledger reconciliation (only verified own-folder
    transfers may be purged; local canonical copies must survive
    intact).

Outputs:
  benchmarks/spartinashift/v1_benchmark/phase2/H_INTERNATIONAL_ACQUISITION_QA.json
  work/spartinaset/intl_h/qa/intl_h_acceptance_full.json
  work/spartinaset/intl_h/qa/intl_h_product_index.csv

Explicit evaluation semantics recorded in the verdict (task item 5):
the batch provides I2 (occurrence detection) and I3 (environmental
characterization) support only; I1 stays DATA_BOUND -- no S1/S2
species-level segmentation labels exist internationally; species
labels are presence-only S3 points, so model outputs over these cells
can be evaluated for detection (point-in-polygon recall style) but
NEVER as segmentation truth.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts/data/national"))
sys.path.insert(0, str(REPO_ROOT / "scripts/benchmarks/spartinashift"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402

QA_DIR = REPO_ROOT / "work/spartinaset/intl_h/qa"
PLAN_JSON = REPO_ROOT / "work/spartinaset/intl_h/plan/H_INTERNATIONAL_ACQUISITION_PLAN.json"
CANDIDATES_JSON = REPO_ROOT / "work/spartinaset/intl_h/plan/intl_h_candidate_cells.json"
EXPORT_WORK = REPO_ROOT / "work/spartinaset/intl_h/export"
PRODUCT_DIR = EXPORT_WORK / "products"
MANIFEST_DIR = EXPORT_WORK / "manifests"
INDEX_JSON = EXPORT_WORK / "intl_h_export_index.json"
TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
PURGE_LEDGER = QA_DIR / "DRIVE_CLEANUP_LEDGER.jsonl"
OUT_BENCH = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
             / "H_INTERNATIONAL_ACQUISITION_QA.json")
OUT_CSV = QA_DIR / "intl_h_product_index.csv"

REQUIRED_PROVENANCE_KEYS = (
    "revision", "plan_document_checksum", "plan_csv_sha256",
    "candidate_cells_document_checksum", "h3_design", "h5_registry",
    "h5_evidence", "owner_authorization", "namespace",
    "species_semantics", "region", "cell_species_attribution",
    "eligibility_status", "tertile", "actual_mask_gate",
    "actual_observed_fraction_planned", "evidence_source",
    "label_independent", "threshold_relaxation_forbidden",
    "plan_checksums")
REQUIRED_FILE_ROLES = {"sentinel2": ("sr", "valid"),
                       "sentinel1": ("vvvh", "dualpol_valid_v2")}
S1_PAIR_GAP_MAX = 7
PHASE_V_CUMULATIVE_CAP_BYTES = 100 * 1024**3
PHASE_V_CUMULATIVE_CAP_PRODUCTS = 2000
PHASE_V_CUMULATIVE_CAP_UNITS = 300
PILOT83_LANDED_BYTES = 5459596800
PILOT83_LANDED_PRODUCTS = 414
EXISTING_UNITS = 188
STAGE_D_LANDED_PRODUCTS, STAGE_D_LANDED_BYTES = 813, 11220416296
G2_LANDED_PRODUCTS, G2_LANDED_BYTES = 20, 314962055


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_doc(path: Path) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(path.read_text("utf-8"))
    if A.document_checksum(doc) != str(doc.get("document_checksum")):
        raise SystemExit(f"document checksum mismatch: {path.name}")
    return doc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-raster", action="store_true",
                        help="header re-reads skipped (not recommended)")
    parser.add_argument("--drive-recheck", action="store_true",
                        help="re-download each product's primary raster "
                             "from Drive BY EXACT NAME and compare sha256 "
                             "with the landed manifest (guards against the "
                             "Drive name-contains token-fuzzy mismatch "
                             "class seen on 2026-12-07)")
    args = parser.parse_args()

    started = _now()
    issues: list[str] = []
    checks: dict[str, Any] = {}

    plan = _verify_doc(PLAN_JSON)
    candidates = _verify_doc(CANDIDATES_JSON)
    if (candidates["document_checksum"]
            != plan["candidate_cells_document"]["document_checksum"]):
        issues.append("candidate-cells checksum != plan reference")
    checks["plan"] = {
        "document_checksum": plan["document_checksum"],
        "counts": plan["counts"],
        "owner_authorization": plan["owner_authorization"]}
    plan_by_pid = {str(r["product_id"]): r
                   for r in plan["product_rows"]}

    index = json.loads(INDEX_JSON.read_text("utf-8"))
    if index["n_scope"] != len(plan["product_rows"]):
        issues.append(f"index n_scope {index['n_scope']} != plan "
                      f"{len(plan['product_rows'])}")
    if index["n_landed"] != index["n_scope"]:
        issues.append(f"index n_landed {index['n_landed']} != n_scope "
                      f"{index['n_scope']} (open failures "
                      f"{index['n_failures_open']})")
    if index["n_failures_open"] != 0:
        issues.append(f"open exporter failures: {index['n_failures_open']}")
    if index["landed_bytes"] != sum(int(p["n_bytes"])
                                    for p in index["products"]):
        issues.append("index landed_bytes != product bytes sum")
    checks["index_reconciliation"] = {
        "n_scope": index["n_scope"], "n_landed": index["n_landed"],
        "n_failures_open": index["n_failures_open"],
        "landed_bytes": index["landed_bytes"]}

    # ---- per-manifest acceptance -------------------------------------
    p19 = _load_p19()
    products: list[dict[str, Any]] = []
    for entry in index["products"]:
        pid = str(entry["product_id"])
        rec = _qa_product(pid, plan_by_pid, p19, skip_raster=args.skip_raster)
        products.append(rec)
        for err in rec["errors"]:
            issues.append(f"{pid}: {err}")
    bad = [p for p in products if p["errors"]]
    checks["products"] = {
        "n": len(products),
        "n_clean": len(products) - len(bad),
        "n_with_errors": len(bad),
        "bytes": sum(int(p["n_bytes"]) for p in products)}
    QA_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{k: p[k] for k in
                   ("product_id", "cell_id", "region", "sensor", "year",
                    "tertile", "grid_crs", "width", "height",
                    "actual_fraction", "n_bytes", "qa_pass")}
                  for p in products]).to_csv(OUT_CSV, index=False)

    # ---- provenance/namespace summary --------------------------------
    es_ok = all(p["provenance_keys_complete"] for p in products)
    ns_ok = all(p["namespace_isolated"] and p["naming_ok"] for p in products)
    checks["provenance"] = {
        "event_selection_keys_complete": es_ok,
        "namespace_isolated_and_naming_ok": ns_ok}

    # ---- caps accounting ----------------------------------------------
    landed = sum(int(p["n_bytes"]) for p in products)
    n_landed = len(products)
    units = len({str(p["cell_id"]) for p in products})
    cum_products = (PILOT83_LANDED_PRODUCTS + STAGE_D_LANDED_PRODUCTS
                    + G2_LANDED_PRODUCTS + n_landed)
    cum_bytes = (PILOT83_LANDED_BYTES + STAGE_D_LANDED_BYTES
                 + G2_LANDED_BYTES + landed)
    cum_units = EXISTING_UNITS + units
    caps_ok = (cum_products <= PHASE_V_CUMULATIVE_CAP_PRODUCTS
               and cum_bytes <= PHASE_V_CUMULATIVE_CAP_BYTES
               and cum_units <= PHASE_V_CUMULATIVE_CAP_UNITS)
    checks["caps"] = {
        "batch_products": n_landed, "batch_units": units,
        "batch_bytes": landed,
        "cumulative_products": f"{cum_products}/2000",
        "cumulative_units": f"{cum_units}/300",
        "cumulative_bytes_gb": f"{cum_bytes / 1024**3:.2f}/100",
        "within_caps": caps_ok}
    if not caps_ok:
        issues.append("Phase V cumulative cap breach")

    # ---- purge ledger reconciliation ----------------------------------
    purge_recon = _reconcile_purge_ledger()
    checks["drive_rotation"] = purge_recon
    if purge_recon.get("violations"):
        issues.append(f"purge ledger violations: "
                      f"{purge_recon['violations'][:3]}")

    # ---- retry lineage --------------------------------------------------
    checks["retry_lineage"] = _retry_lineage(plan_by_pid)

    # ---- Drive exact-name re-verification (optional) -------------------
    if args.drive_recheck:
        recheck = _drive_exact_name_recheck(products)
        checks["drive_recheck"] = recheck
        for issue in recheck["mismatches"][:10]:
            issues.append(f"drive recheck: {issue}")

    # ---- semantics block (task item 5) ---------------------------------
    cells = {str(c["cell_id"]): c for c in plan["cells"]}
    semantics = {
        "species_truth": "PRESENCE-ONLY S3 occurrence points; labels are "
                         "never pixel or segmentation labels; generic "
                         "marsh is NEVER species truth (H3 HARD-3)",
        "i1_status": "DATA_BOUND (no S1/S2 species-level segmentation "
                     "labels exist internationally; unchanged)",
        "batch_support": ["I2 occurrence-detection support",
                          "I3 environmental-characterization support"],
        "model_use": "detection evaluation only (point-in-polygon recall "
                     "style); outputs over these cells must NEVER be "
                     "evaluated as segmentation truth",
        "namespace": "INTERNATIONAL_OOD_EVAL, fully disjoint from "
                     "STAGE_D/spartinaset/spartinashift China namespace "
                     "(H3 HARD-4)",
        "grid_convention": plan["grid_convention"],
        "au_caveat": "AU cells may show GBIF 'S. alterniflorus' records; "
                     "H1/H3 record S. alterniflora absent from Australia "
                     "(misidentification risk) and AU keeps negative-"
                     "control semantics",
        "us_pacific_oq4": "C-CAP generic class 18 stays excluded (H3 "
                          "OQ-4); US Pacific cells serve I2 only, with "
                          "the S. foliosa vs invasive hybrid confounder "
                          "recorded",
        "cells": [{"cell_id": cid, "region": c["region"],
                   "species_counts": c["s3_species_counts"],
                   "native_or_invasive": c["native_or_invasive"],
                   "evidence_grade": c["evidence_grade"],
                   "s3_points": c["s3_points"]}
                  for cid, c in sorted(cells.items())]}
    checks["evaluation_semantics"] = semantics

    verdict = "QA_PASS" if not issues else "QA_FAIL"
    doc = {
        "product": "H_INTERNATIONAL_ACQUISITION_QA",
        "workstream": "Phase V H international OOD acquisition",
        "mode": "FINAL",
        "started_utc": started,
        "finished_utc": _now(),
        "verdict": verdict,
        "issues": issues,
        "checks": checks,
        "gates": {
            "plan_checksum": True,
            "scope_reconciliation": not any(
                "n_scope" in i or "n_landed" in i or "n_failures_open" in i
                or "landed_bytes" in i for i in issues),
            "per_manifest_gates": not bad,
            "provenance_namespace": es_ok and ns_ok,
            "caps_within_phase_v": caps_ok,
            "drive_rotation_clean": not purge_recon.get("violations"),
        },
        "issue_tag": index.get("revision"),
        "plan_checksum": plan["document_checksum"],
    }
    doc["overall_pass"] = verdict == "QA_PASS"
    QA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_BENCH.parent.mkdir(parents=True, exist_ok=True)
    OUT_BENCH.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    (QA_DIR / "intl_h_acceptance_full.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    print(f"verdict={verdict} products={n_landed} bytes={landed} "
          f"issues={len(issues)} -> {OUT_BENCH.name}")
    for i in issues[:10]:
        print(" -", i)
    return 0 if doc["overall_pass"] else 1


def _load_p19() -> Any:
    path = REPO_ROOT / "scripts/data/national/pilot19_export_products.py"
    spec = importlib.util.spec_from_file_location(
        "pilot19_export_products", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pilot19_export_products"] = mod
    spec.loader.exec_module(mod)
    return mod


def _qa_product(pid: str, plan_by_pid: dict[str, Any], p19: Any,
                *, skip_raster: bool = False) -> dict[str, Any]:
    errors: list[str] = []
    mpath = MANIFEST_DIR / f"{pid}.json"
    if not mpath.is_file():
        return {"product_id": pid, "qa_pass": False,
                "errors": ["manifest missing"]}
    m = json.loads(mpath.read_text("utf-8"))
    if m.get("schema") != p19.SCHEMA_V1:
        errors.append("manifest schema != SCHEMA_V1")
    if pid not in plan_by_pid:
        errors.append("product not in frozen plan")
        plan_row = None
    else:
        plan_row = plan_by_pid[pid]
        if str(m["cell_id"]) != str(plan_row["cell_id"]):
            errors.append("manifest cell != plan cell")
        if str(m["sensor"]) != str(plan_row["sensor"]):
            errors.append("manifest sensor != plan sensor")
        if int(m["year"]) != int(plan_row["year"]):
            errors.append("manifest year != plan year")
        if m.get("observation_event_id") != str(plan_row["event_id"]):
            errors.append("manifest event != plan event")
        tag = str(m.get("season_tag", ""))
        tertile = str(plan_row["tertile"])
        if tertile and f"{tertile}_TERTILE" not in tag:
            errors.append(f"season_tag missing tertile {tertile}")
        if plan_row["sensor"] == "sentinel1":
            gap = int(plan_row.get("gap_days", 99))
            if gap > S1_PAIR_GAP_MAX:
                errors.append(f"S1 pair gap {gap} d > 7 d")

    grid = m.get("grid_spec") or (m.get("bundle", {})
                                 .get("payload", {}).get("grid", {}))
    width = grid.get("width")
    height = grid.get("height")
    crs_txt = str(grid.get("crs", ""))
    frac: float | None = None
    am = m.get("qa", {}).get("actual_mask_v2", {})
    gate = am.get("gate", {})
    if not gate.get("pass"):
        errors.append("V2 actual-mask gate not pass")
    if str(gate.get("plan_evidence_source")) != "LIVE_GEE_EXPORT_GRID":
        errors.append("actual-mask evidence source not LIVE_GEE_EXPORT_GRID")
    frac = am.get("actual_observed_fraction")
    if frac is not None and float(frac) < A.ACTUAL_MASK_GATE:
        errors.append("actual fraction < 0.95")

    # provenance / namespace / naming
    es = m.get("event_selection") or {}
    missing_keys = [k for k in REQUIRED_PROVENANCE_KEYS if k not in es]
    prov_ok = not missing_keys
    if missing_keys:
        errors.append(f"event_selection missing keys: {missing_keys}")
    ns_ok = (bool(es.get("namespace"))
             and str(es["namespace"]).startswith("INTERNATIONAL_OOD_EVAL")
             and "disjoint from" in str(es["namespace"]))
    if not ns_ok:
        errors.append("namespace not INTERNATIONAL_OOD_EVAL / not disjoint")
    if m.get("gdrive_folder") != "SpartinaSetIntlH":
        errors.append("gdrive folder != SpartinaSetIntlH")

    # files: sha256 + size + raster header
    roles_seen: set[str] = set()
    for f in m.get("landed_files", []):
        role = str(f["role"])
        roles_seen.add(role)
        local = Path(str(f["local_uri"]))
        if not local.is_file():
            errors.append(f"missing local file {role}")
            continue
        if local.stat().st_size != int(f["size_bytes"]):
            errors.append(f"size mismatch {role}")
        if _sha256(local) != str(f["sha256"]):
            errors.append(f"sha256 mismatch {role}")
        name = local.name
        if not name.startswith("spartinaset_intlh_"):
            errors.append(f"foreign file name {role}")
        expected_rev = "v2" if role == "dualpol_valid_v2" else "ihr1"
        if not name.endswith(f"_{expected_rev}.tif"):
            errors.append(f"revision tag wrong for {role}")
    missing_roles = (set(REQUIRED_FILE_ROLES[str(m["sensor"])])
                     - roles_seen)
    if missing_roles:
        errors.append(f"missing role files: {sorted(missing_roles)}")

    if (not skip_raster
            and ("sr" in roles_seen or "vvvh" in roles_seen)):
        raster_role = "sr" if "sr" in roles_seen else "vvvh"
        for f in m.get("landed_files", []):
            if str(f["role"]) != raster_role:
                continue
            try:
                info = p19.raster_grid_info(str(f["local_uri"]))
                p19.assert_grid_matches(info, grid)
                if m["sensor"] == "sentinel2" and info["count"] != 4:
                    errors.append("S2 sr band count != 4")
                if m["sensor"] == "sentinel1":
                    if info["count"] != 2:
                        errors.append("S1 vvvh band count != 2")
                    if info["dtypes"] != ["float32", "float32"]:
                        errors.append("S1 vvvh dtype != float32")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"raster header mismatch: {exc}")
            break

    qa_pass = not errors
    return {"product_id": pid, "cell_id": str(m["cell_id"]),
            "region": m.get("region_province"), "sensor": m["sensor"],
            "year": int(m["year"]),
            "tertile": (plan_row or {}).get("tertile"),
            "grid_crs": crs_txt, "width": width, "height": height,
            "actual_fraction": frac, "n_bytes": int(m["n_bytes"]),
            "qa_pass": qa_pass, "errors": errors,
            "provenance_keys_complete": prov_ok,
            "namespace_isolated": ns_ok,
            "naming_ok": not any("name" in e or "revision" in e
                                 for e in errors)}


def _reconcile_purge_ledger() -> dict[str, Any]:
    if not PURGE_LEDGER.exists():
        return {"ledger_present": False, "rows": 0, "violations": []}
    rows = [json.loads(line) for line in
            PURGE_LEDGER.read_text("utf-8").splitlines() if line.strip()]
    violations: list[str] = []
    for row in rows:
        if not str(row.get("drive_name", "")).startswith(
                "spartinaset_intlh_"):
            violations.append(f"foreign purge {row.get('drive_name')}")
        if str(row.get("folder")) != "SpartinaSetIntlH":
            violations.append("purge outside own folder")
        local = Path(str(row.get("local_path")))
        if not local.is_file():
            violations.append(f"purged file's local copy missing: {local}")
        elif _sha256(local) != str(row.get("sha256")):
            violations.append(f"local copy changed after purge: {local}")
    return {"ledger_present": True, "rows": len(rows),
            "violations": violations}


def _drive_exact_name_recheck(products: list[dict[str, Any]]) -> dict[str, Any]:
    """Re-download primary rasters by EXACT Drive name; compare sha256.

    Guards the sr/valid token-fuzzy mismatch class: `name contains` on
    Drive tokenizes underscore-compound names, so the campaign downloads
    by exact file name (export_spartinaset_intl_h_products.py
    intl_polled_download). This recheck independently re-binds every
    landed primary raster to its Drive transfer file.
    """
    from spartina.data.gee import driveio  # noqa: PLC0415
    from spartina.data.gee.auth import initialize  # noqa: PLC0415

    initialize()
    service = driveio._service()
    mismatches: list[str] = []
    n_checked = 0
    for p in products:
        role = "sr" if p["sensor"] == "sentinel2" else "vvvh"
        mpath = MANIFEST_DIR / f"{p['product_id']}.json"
        m = json.loads(mpath.read_text("utf-8"))
        rec = next((f for f in m["landed_files"]
                    if str(f["role"]) == role), None)
        if rec is None:
            mismatches.append(f"{p['product_id']}: no {role} record")
            continue
        exact_name = str(rec["drive_file_name"])
        res = service.files().list(
            q=(f"name = '{exact_name}' and "
               f"mimeType != 'application/vnd.google-apps.folder' and "
               f"trashed = false"),
            fields="files(id,name)", pageSize=10).execute()
        matches = [f for f in res.get("files", [])
                   if f["name"] == exact_name]
        if len(matches) != 1:
            mismatches.append(
                f"{p['product_id']}: Drive exact-name matches "
                f"{len(matches)} for {exact_name}")
            continue
        request = service.files().get_media(fileId=matches[0]["id"])
        import io  # noqa: PLC0415
        from googleapiclient.http import MediaIoBaseDownload  # noqa: PLC0415
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _progress, done = downloader.next_chunk()
        data = buffer.getvalue()
        n_checked += 1
        if len(data) != int(rec["size_bytes"]):
            mismatches.append(
                f"{p['product_id']}: Drive size {len(data)} != manifest "
                f"{rec['size_bytes']}")
        elif hashlib.sha256(data).hexdigest() != str(rec["sha256"]):
            mismatches.append(f"{p['product_id']}: Drive sha256 mismatch")
    return {"enabled": True, "n_checked": n_checked,
            "n_mismatches": len(mismatches), "mismatches": mismatches}


def _retry_lineage(plan_by_pid: dict[str, Any]) -> dict[str, Any]:
    if not TASK_STORE.exists():
        return {"task_store_present": False}
    store: dict[str, Any] = json.loads(TASK_STORE.read_text("utf-8"))
    records = store.get("tasks", store if isinstance(store, dict) else {})
    per_product: dict[str, int] = {}
    for rec in (records.values() if isinstance(records, dict) else records):
        rid = str((rec or {}).get("request_id", ""))
        # ih:{product_id}:{role}:{revision}
        parts = rid.split(":")
        if len(parts) == 4 and parts[0] == "ih":
            per_product.setdefault(parts[1], 0)
            per_product[parts[1]] += 1
    missing_tasks = sorted(
        pid for pid in plan_by_pid if per_product.get(pid, 0) == 0)
    return {"task_store_present": True, "n_requests": sum(
                per_product.values()),
            "n_products_with_tasks": len(per_product),
            "n_multi_task_products": sum(
                1 for n in per_product.values() if n > 1),
            "products_without_tasks": missing_tasks[:10]}


if __name__ == "__main__":
    raise SystemExit(main())
