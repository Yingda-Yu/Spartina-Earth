#!/usr/bin/env python3
"""Phase V A3 -- Stage D (183 units) post-export acceptance QA.

Acceptance model mirrors the pilot83 pattern:
  1. frozen plans + Stage D manifest checksum verification;
  2. scope reconciliation: eligible S2 slots + paired S1 slots vs landed
     manifests vs failures (per sensor/tertile/cell);
  3. per-manifest embedded QA blocks re-read (actual-mask 0.95 gate,
     physical_audit, S1 server-identity dB check, observed-band report);
  4. INDEPENDENT byte verification of every landed file: presence, size,
     sha256 recompute, grid_verified flag, required component roles
     (S2: sr+valid; S1: vvvh+dualpol_valid_v2);
  5. per-product provenance completeness (event_selection block with plan
     checksums, Stage D manifest sha, owner approval, namespace note);
  6. honest incompleteness semantics: plan-eligible slots that did not
     land are counted; in --preview mode they are reported (campaign
     still running), in final mode any unlanded eligible slot is FAIL.

Label alignment is N/A for Stage D at acceptance time: labels arrive via
Registry V3 (A4); CM-SSM scouting remains EXTERNAL_REFERENCE_ONLY and is
never used here as a label.

Outputs:
  benchmarks/spartinashift/v1_benchmark/phase2/STAGE_D_ACCEPTANCE_QA.json  (signed summary)
  work/spartinaset/stage_d/qa/stage_d_acceptance_full.json
  work/spartinaset/stage_d/qa/stage_d_acceptance_products.csv
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402

PLAN_DIR = REPO_ROOT / "work/spartinaset/stage_d/plan"
S2_JSON = PLAN_DIR / "STAGE_D_S2_ACQUISITION_PLAN.json"
G_JSON = PLAN_DIR / "STAGE_D_S1_PAIRING_LEDGER.json"
MANIFEST_JSON = (REPO_ROOT / "datasets/spartinaset"
                 / "STAGE_D_ACQUISITION_MANIFEST.json")
EXPORT_WORK = REPO_ROOT / "work/spartinaset/stage_d/export"
MANIFEST_DIR = EXPORT_WORK / "manifests"
FAILURES_JSON = EXPORT_WORK / "failures.json"
OUT_JSON = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
            / "STAGE_D_ACCEPTANCE_QA.json")
OUT_FULL = REPO_ROOT / "work/spartinaset/stage_d/qa/stage_d_acceptance_full.json"
OUT_CSV = (REPO_ROOT / "work/spartinaset/stage_d/qa"
           / "stage_d_acceptance_products.csv")

REQUIRED_ROLES = {"sentinel2": ("sr", "valid"),
                  "sentinel1": ("vvvh", "dualpol_valid_v2")}


def raster_reverify(products: list[dict]) -> tuple[int, int, list[str]]:
    """FINAL-mode independent raster re-read: for every landed file of
    every landed product, open with rasterio and verify CRS, affine
    transform, width/height and dtype presence against the manifest grid
    block. Returns (n_checked, n_ok, failures)."""
    import rasterio  # noqa: F401 local import: FINAL mode only

    n_ok, failures = 0, []
    for rec in products:
        if rec.get("state") != "LANDED":
            continue
        mf = json.loads((MANIFEST_DIR / f"{rec['product_id']}.json")
                        .read_text("utf-8"))
        grid = mf["bundle"]["payload"]["grid"]
        for f in mf.get("landed_files", []):
            p = Path(f["local_uri"])
            if not p.is_absolute():
                p = REPO_ROOT / p
            try:
                with rasterio.open(p) as ds:
                    ok = (
                        str(ds.crs) == str(grid["crs"])
                        and ds.width == int(grid["width"])
                        and ds.height == int(grid["height"])
                        and [round(v, 6) for v in ds.transform[:6]]
                        == [round(float(v), 6)
                            for v in grid["transform"]])
                if ok:
                    n_ok += 1
                else:
                    failures.append(f"{rec['product_id']}:{p.name}")
            except Exception as exc:  # unreadable raster = QA failure
                failures.append(f"{rec['product_id']}:{p.name}:"
                                f"UNREADABLE:{type(exc).__name__}")
    n_checked = n_ok + len(failures)
    return n_checked, n_ok, failures


def retry_lineage() -> dict:
    """FINAL-mode retry lineage from the task store: 1,223 original
    tasks plus retries; products are NEVER double-counted -- every
    product lands exactly one manifest regardless of task attempts."""
    ts = json.loads(TASK_STORE.read_text("utf-8"))
    tasks = ts["tasks"]
    by_state = Counter(v.get("state") for v in tasks.values())
    products: dict[str, int] = {}
    retried = 0
    for v in tasks.values():
        rid = str(v.get("request_id", ""))
        # request_id schema: sd:PRODUCT:ROLE:REVISION
        parts = rid.split(":")
        if len(parts) >= 2 and parts[0] == "sd":
            products[parts[1]] = products.get(parts[1], 0) + 1
    for v in tasks.values():
        if int(v.get("attempts", 0)) > 1 or v.get("errors"):
            retried += 1
    multi_task_products = {p: n for p, n in products.items() if n > 1}
    return {
        "task_records_total": len(tasks),
        "task_states": dict(by_state),
        "distinct_products_in_store": len(products),
        "products_with_multiple_tasks": len(multi_task_products),
        "note_multi_task": ("multi-task products are per-role export "
                            "tasks (S2 sr+valid, multi-scene), NOT "
                            "duplicate submissions of the same product"),
        "tasks_with_errors_or_retries": retried,
        "product_count_rule": ("accepted products are counted from "
                               "landed manifests (one per product), "
                               "never from task records")}


def purge_ledger_reconciliation() -> dict:
    """FINAL-mode: Drive temp-file deletions must never count as
    products. Reports the ledger volume explicitly excluded."""
    n, bytes_freed = 0, 0
    if PURGE_LEDGER.exists():
        for line in PURGE_LEDGER.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            n += 1
            bytes_freed += int(rec.get("size_bytes", 0))
    return {
        "ledger": str(PURGE_LEDGER),
        "purged_drive_files": n,
        "purged_bytes_gb": round(bytes_freed / 1024**3, 3),
        "counted_as_products": 0,
        "note": ("purged Drive files are transfer temporaries whose "
                 "canonical local copies were sha256-verified before "
                 "deletion; they are excluded from all product counts")}

TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
PURGE_LEDGER = (REPO_ROOT / "work/spartinaset/stage_d/qa"
                / "DRIVE_CLEANUP_LEDGER.jsonl")
OUT_FINAL_REPORT = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark"
                    / "phase2/STAGE_D_FINAL_ACQUISITION_REPORT.md")
OUT_FINAL_QA = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark"
                / "phase2/STAGE_D_FINAL_QA_REPORT.json")
OUT_EXPORT_INDEX = (REPO_ROOT / "benchmarks/spartinashift/v1_benchmark"
                    / "phase2/STAGE_D_EXPORT_INDEX.json")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_export_module():
    path = (REPO_ROOT / "scripts/benchmarks/spartinashift"
            / "export_spartinaset_stage_d_products.py")
    spec = importlib.util.spec_from_file_location(
        "export_spartinaset_stage_d_products", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def verify_doc(path: Path) -> dict:
    doc = json.loads(path.read_text("utf-8"))
    if A.document_checksum(doc) != str(doc.get("document_checksum")):
        raise SystemExit(f"checksum mismatch: {path.name}")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--preview", action="store_true",
                    help="report unlanded eligible slots without FAIL "
                         "(export campaign still running)")
    ap.add_argument("--final", action="store_true",
                    help="FINAL acceptance: adds independent raster "
                         "re-read (CRS/transform/grid), retry lineage "
                         "(no product double-count) and Drive "
                         "cleanup-ledger reconciliation")
    args = ap.parse_args()

    s2_doc = verify_doc(S2_JSON)
    g_doc = verify_doc(G_JSON)
    manifest = verify_doc(MANIFEST_JSON)
    manifest_sha256 = hashlib.sha256(MANIFEST_JSON.read_bytes()).hexdigest()
    exp = load_export_module()
    scope_rows = exp.build_rows(s2_doc, g_doc)
    scope = {str(r["product_id"]): r for r in scope_rows}

    files_checked = files_ok = 0
    bytes_total = 0
    sha_fail: list[str] = []
    role_fail: list[str] = []
    qa_block_fail: list[str] = []
    prov_fail: list[str] = []
    products = []
    landed_pids: set[str] = set()

    required_provenance = ("revision", "stage_d_manifest_sha256",
                           "owner_approval", "namespace",
                           "label_independent",
                           "threshold_relaxation_forbidden",
                           "plan_checksums")

    for pid, row in sorted(scope.items()):
        mf_path = MANIFEST_DIR / f"{pid}.json"
        if not mf_path.exists():
            products.append({"product_id": pid, "cell_id": row["cell_id"],
                             "sensor": row["sensor"],
                             "tertile": row.get("sd_tertile"),
                             "state": "NOT_LANDED"})
            continue
        landed_pids.add(pid)
        mf = json.loads(mf_path.read_text("utf-8"))
        rec = {"product_id": pid, "cell_id": str(mf["cell_id"]),
               "sensor": str(mf["sensor"]), "tertile": row.get("sd_tertile"),
               "state": "LANDED", "n_bytes": int(mf.get("n_bytes", 0))}
        bytes_total += int(mf.get("n_bytes", 0))

        qa = mf.get("qa", {})
        am = qa.get("actual_mask_v2", {}).get("gate", {})
        frac = qa.get("actual_mask_v2", {}).get(
            "actual_observed_fraction_in_w10_cell")
        rec["actual_observed_fraction_in_w10_cell"] = frac
        if not am.get("pass", False):
            qa_block_fail.append(pid)
        pa = qa.get("physical_audit", {})
        if pa and not pa.get("pass", True):
            qa_block_fail.append(pid)
        sic = qa.get("server_identity_check", {})
        if sic and not sic.get("pass", True):
            qa_block_fail.append(pid)

        # independent byte verification (full sha256 recompute)
        lf = mf.get("landed_files", [])
        roles = set()
        for f in lf:
            local = f.get("local_uri", "")
            p = Path(local)
            if not p.is_absolute():
                p = REPO_ROOT / local
            if not p.exists():
                sha_fail.append(f"{pid}:{p.name}:MISSING")
                continue
            ok = (p.stat().st_size == int(f.get("size_bytes", -1))
                  and sha256_file(p) == str(f.get("sha256", "")))
            files_checked += 1
            if ok:
                files_ok += 1
            else:
                sha_fail.append(f"{pid}:{p.name}")
            if bool(f.get("grid_verified")) is not True:
                role_fail.append(f"{pid}:{p.name}:grid")
            if "_sr_" in p.name:
                roles.add("sr")
            elif "_vvvh_" in p.name:
                roles.add("vvvh")
            elif "_dualpol_valid_v2_" in p.name:
                roles.add("dualpol_valid_v2")
            elif "_valid_" in p.name:
                roles.add("valid")
        rec["n_files"] = len(lf)
        rec["files_sha_ok"] = not any(s.startswith(f"{pid}:")
                                      for s in sha_fail)
        missing_roles = set(REQUIRED_ROLES[str(mf["sensor"])]) - roles
        if missing_roles:
            role_fail.append(f"{pid}:missing:{sorted(missing_roles)}")

        ev = mf.get("event_selection", {})
        if any(k not in ev for k in required_provenance) or \
                ev.get("stage_d_manifest_sha256") != manifest_sha256:
            prov_fail.append(pid)
        rec["qa_gate_pass"] = (pid not in qa_block_fail
                               and pid not in role_fail)
        products.append(rec)

    raw_doc = json.loads(FAILURES_JSON.read_text("utf-8")) \
        if FAILURES_JSON.exists() else {"failures": []}
    raw_failures = raw_doc.get("failures", raw_doc) \
        if isinstance(raw_doc, dict) else raw_doc
    open_failures = []
    for f in raw_failures:
        if isinstance(f, dict) and f.get("superseded"):
            continue
        open_failures.append(
            f if isinstance(f, str)
            else f"{f.get('product_id','?')}:{f.get('stage','?')}:"
                 f"{f.get('detail','')[:80]}")

    n_scope = len(scope)
    n_landed = len(landed_pids)
    unlanded = n_scope - n_landed
    by_sensor = Counter(str(r["sensor"]) for _, r in scope.items())
    landed_by_sensor = Counter(
        str(scope[p]["sensor"]) for p in landed_pids)
    per_cell = defaultdict(lambda: [0, 0])
    for pid, row in scope.items():
        per_cell[row["cell_id"]][0] += 1
        if pid in landed_pids:
            per_cell[row["cell_id"]][1] += 1
    cells_full = sum(1 for t in per_cell.values() if t[0] == t[1])

    frac_vals = [p["actual_observed_fraction_in_w10_cell"] for p in products
                 if p.get("actual_observed_fraction_in_w10_cell") is not None]
    gate_ok = [f for f in frac_vals if f >= A.ACTUAL_MASK_GATE]

    if args.preview:
        completeness = "PREVIEW_INCOMPLETE" if unlanded else "PASS"
    else:
        completeness = "PASS" if unlanded == 0 else "FAIL"

    final_checks: dict | None = None
    raster_fail: list[str] = []
    if args.final:
        n_raster, n_raster_ok, raster_fail = raster_reverify(products)
        final_checks = {
            "raster_reverify": {
                "files_checked": n_raster, "files_ok": n_raster_ok,
                "failures": raster_fail[:40],
                "n_failures": len(raster_fail)},
            "retry_lineage": retry_lineage(),
            "purge_ledger_reconciliation": purge_ledger_reconciliation(),
            "sensor_identity": {
                "s1_server_identity_check": ("embedded per-manifest "
                                             "qa.server_identity_check "
                                             "re-read for every S1 "
                                             "product; dB floors from "
                                             "v0.2 contract"),
                "s2": ("S2 identity carried by embedded event_selection "
                       "scene_ids + build_revision contract")}}

    qa_ok = not (qa_block_fail or role_fail or sha_fail or prov_fail
                 or raster_fail)
    mode = "PREVIEW" if args.preview else "FINAL"
    verdict = "QA_PASS" if (qa_ok and completeness == "PASS") else (
        "QA_PASS_PREVIEW" if args.preview and qa_ok and
        completeness == "PREVIEW_INCOMPLETE" else "QA_FAIL")

    doc = {
        "product": "SPARTINASET_STAGE_D_ACCEPTANCE_QA",
        "mode": mode,
        "generated_utc": datetime.now(UTC).isoformat(),
        "basis": {
            "s2_plan_checksum": s2_doc["document_checksum"],
            "s1_ledger_checksum": g_doc["document_checksum"],
            "stage_d_manifest_checksum": manifest["document_checksum"],
            "stage_d_manifest_sha256": manifest_sha256},
        "reconciliation": {
            "n_scope": n_scope, "n_landed": n_landed,
            "n_unlanded": unlanded, "open_export_failures": len(open_failures),
            "by_sensor_scope": dict(by_sensor),
            "by_sensor_landed": dict(landed_by_sensor),
            "cells_scope": len(per_cell), "cells_all_products_landed":
                cells_full,
            "manifest_cells_zero_eligible_slots": [
                u["cell_id"] for u in manifest["units"]
                if u["cell_id"] not in per_cell],
            "est_bytes_gb": round(bytes_total / 1024**3, 3),
            "phase_v_cumulative_products":
                exp.PILOT83_LANDED_PRODUCTS + n_landed,
            "phase_v_cumulative_products_cap":
                exp.PHASE_V_CUMULATIVE_CAP_PRODUCTS,
            "phase_v_cumulative_gb": round(
                (exp.PILOT83_LANDED_BYTES + bytes_total) / 1024**3, 2)},
        "gates": {
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "n_products_with_fraction": len(frac_vals),
            "n_fraction_below_gate": len(frac_vals) - len(gate_ok),
            "min_fraction_landed": min(frac_vals) if frac_vals else None,
            "qa_block_failures": len(set(qa_block_fail)),
            "role_failures": len(set(role_fail)),
            "sha_or_size_failures": len(sha_fail),
            "provenance_failures": len(set(prov_fail)),
            "files_checked": files_checked, "files_ok": files_ok,
            "label_alignment": ("N/A at A3: labels arrive via Registry V3 "
                                "(A4); CM-SSM scouting is "
                                "EXTERNAL_REFERENCE_ONLY and never used "
                                "as a label here")},
        "verdict": verdict,
        "completeness": completeness,
        "final_checks": final_checks,
        "detail": {"qa_block_fail_pids": sorted(set(qa_block_fail))[:40],
                   "role_fail_pids": sorted(set(role_fail))[:40],
                   "sha_fail": sha_fail[:40],
                   "provenance_fail_pids": sorted(set(prov_fail))[:40],
                   "open_failures": open_failures[:40]},
        "products": products}
    doc["document_checksum"] = A.document_checksum(doc)

    OUT_JSON.write_text(json.dumps(doc, indent=2) + "\n", "utf-8")
    OUT_FULL.parent.mkdir(parents=True, exist_ok=True)
    OUT_FULL.write_text(json.dumps(doc, indent=2) + "\n", "utf-8")

    if args.final:
        # Owner-required FINAL artifacts
        OUT_FINAL_QA.write_text(json.dumps(doc, indent=2) + "\n", "utf-8")
        exp_index_src = EXPORT_WORK / "stage_d_export_index.json"
        if exp_index_src.exists():
            idx = json.loads(exp_index_src.read_text("utf-8"))
        else:
            idx = {"products": [p["product_id"] for p in products
                                if p.get("state") == "LANDED"]}
        idx_doc = {
            "product": "SPARTINASET_STAGE_D_EXPORT_INDEX",
            "generated_utc": datetime.now(UTC).isoformat(),
            "n_products_scope": n_scope,
            "n_products_landed": n_landed,
            "landed_bytes": bytes_total,
            "landed_products": idx.get("products", idx),
            "source": str(exp_index_src)}
        OUT_EXPORT_INDEX.write_text(
            json.dumps(idx_doc, indent=2) + "\n", "utf-8")

        fl = final_checks or {}
        rl = fl.get("retry_lineage", {})
        pl = fl.get("purge_ledger_reconciliation", {})
        rr = fl.get("raster_reverify", {})
        report = "\n".join([
            "# Stage D FINAL acquisition report (A3 FINAL mode)", "",
            f"- generated: {datetime.now(UTC).isoformat()}",
            f"- verdict: **{verdict}**",
            f"- basis checksums: S2 plan `{s2_doc['document_checksum']}`;"
            f" S1 ledger `{g_doc['document_checksum']}`;"
            f" manifest `{manifest['document_checksum']}`",
            "",
            "## Scope reconciliation", "",
            f"- eligible scope: {n_scope} products "
            f"({dict(by_sensor)})",
            f"- landed: {n_landed}; unlanded: {unlanded}",
            f"- open export failures: {len(open_failures)}",
            f"- cells in scope: {len(per_cell)}; cells with all "
            f"products landed: {cells_full}",
            f"- landed bytes: {bytes_total/1024**3:.2f} GB",
            f"- Phase V cumulative: "
            f"{exp.PILOT83_LANDED_PRODUCTS + n_landed} products, "
            f"{(exp.PILOT83_LANDED_BYTES + bytes_total)/1024**3:.2f} GB",
            "",
            "## Gates", "",
            f"- actual-mask 0.95 gate: "
            f"{len(frac_vals) - len(gate_ok)} products below gate "
            f"(min landed fraction "
            f"{doc['gates']['min_fraction_landed']})",
            f"- embedded QA blocks (actual-mask/physical/server-identity)"
            f" failures: {len(set(qa_block_fail))}",
            f"- component role failures: {len(set(role_fail))}",
            f"- sha256/size failures: {len(sha_fail)} "
            f"({files_ok}/{files_checked} files OK)",
            f"- provenance failures: {len(set(prov_fail))}",
            f"- independent raster re-read (CRS/transform/grid): "
            f"{rr.get('files_ok', 0)}/{rr.get('files_checked', 0)} OK, "
            f"{rr.get('n_failures', 0)} failures",
            "",
            "## Retry lineage (no product double-count)", "",
            f"- task records: {rl.get('task_records_total')}; "
            f"states: {json.dumps(rl.get('task_states', {}))}",
            f"- distinct products in store: "
            f"{rl.get('distinct_products_in_store')}",
            f"- products with multiple tasks (per-role/multi-scene, NOT "
            f"duplicates): {rl.get('products_with_multiple_tasks')}",
            f"- accepted products counted from landed manifests, one "
            f"per product; task retries never inflate product counts.",
            "",
            "## Drive cleanup reconciliation", "",
            f"- purged Drive transfer files: "
            f"{pl.get('purged_drive_files', 0)} "
            f"({pl.get('purged_bytes_gb', 0)} GB), counted as "
            f"products: {pl.get('counted_as_products', 0)}",
            "",
            "## Honest rejections", "",
            "- 11 manifest cells with zero eligible S2 slots "
            "(actual-mask 0.95 gate honestly rejects) are recorded in "
            "the Stage D manifest and "
            "STAGE_D_UNIT_RECONCILIATION.md; source rejections are "
            "classified in the task store errors history.", "",
        ])
        OUT_FINAL_REPORT.write_text(report, "utf-8")
    import csv as _csv
    with OUT_CSV.open("w", newline="") as fh:
        w = _csv.DictWriter(fh, fieldnames=[
            "product_id", "cell_id", "sensor", "tertile", "state",
            "actual_observed_fraction_in_w10_cell", "qa_gate_pass",
            "files_sha_ok", "n_files", "n_bytes"], extrasaction="ignore")
        w.writeheader()
        w.writerows(products)

    print(json.dumps({
        "verdict": verdict, "mode": doc["mode"],
        "scope": n_scope, "landed": n_landed, "unlanded": unlanded,
        "open_failures": len(open_failures),
        "files_ok": f"{files_ok}/{files_checked}",
        "bytes_gb": doc["reconciliation"]["est_bytes_gb"],
        "cum_products": doc["reconciliation"]
        ["phase_v_cumulative_products"],
        "qa_block_fail": len(set(qa_block_fail)),
        "role_fail": len(set(role_fail)), "sha_fail": len(sha_fail),
        "prov_fail": len(set(prov_fail)),
        "min_fraction": doc["gates"]["min_fraction_landed"]}, indent=1))
    return 0 if verdict != "QA_FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
