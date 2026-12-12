#!/usr/bin/env python3
"""SpartinaSet Stage C pilot (83 units) -- product export (Phase H analog).

Exports the Owner-approved pilot products selected in
`work/spartinaset/pilot/plan/PILOT83_S2_ACQUISITION_PLAN.json` and
`PILOT83_S1_PAIRING_LEDGER.json` through the Issue #19 V2 production
contracts (same image builders, grids, bundle validation, actual-mask
gate replay, task store, Drive landing). Nothing is forked: the pilot19
driver module is imported and redirected at module boundaries

* Drive folder      SpartinaSetPilot83 (not SpartinaEarthV02Issue21)
* work dir          work/spartinaset/pilot/export
* task prefixes     spartinaset_pilot_* (never collide with v02 names)
* volume cap        the pilot manifest 100 GB storage cap
* manifest tag      SpartinaSet Stage C pilot provenance block

Hard gates before any task is submitted:
  1. the two pilot plans verify against their embedded checksums;
  2. scope counts match the plans (S2 eligible slots + S1 paired slots);
  3. SPARTINA_PILOT83_EXPORT=1 (explicit operator opt-in).

Resumable: the task store adopts ENQUEUED/RUNNING/COMPLETED tasks from a
previous run; landed products are discovered from manifests.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts/data/national"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402
from spartina.data.gee.auth import configured_project, initialize  # noqa: E402

PLAN_DIR = REPO_ROOT / "work/spartinaset/pilot/plan"
S2_JSON = PLAN_DIR / "PILOT83_S2_ACQUISITION_PLAN.json"
G_JSON = PLAN_DIR / "PILOT83_S1_PAIRING_LEDGER.json"
MANIFEST_JSON = (REPO_ROOT / "datasets/spartinaset"
                 / "SPARTINASET_ACQUISITION_MANIFEST.json")

EXPORT_WORK = REPO_ROOT / "work/spartinaset/pilot/export"
PRODUCT_DIR = EXPORT_WORK / "products"
MANIFEST_DIR = EXPORT_WORK / "manifests"
TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
FAILURES_JSON = EXPORT_WORK / "failures.json"
PROGRESS_JSON = EXPORT_WORK / "export_progress_pilot83.json"
INDEX_JSON = EXPORT_WORK / "pilot83_export_index.json"

GDRIVE_FOLDER = "SpartinaSetPilot83"
PILOT_REVISION = "p83r1"
PILOT_SELECTION = "SPARTINASET_PILOT83_ACQUISITION"
ISSUE_TAG = "SpartinaSet Stage C pilot (83 units; Owner-approved 2026-12-02)"
PILOT_STORAGE_CAP_BYTES = 100 * 1024**3  # manifest storage_cap_gb = 100

_TERTILE_TAG = {"EARLY": "E", "MID": "M", "LATE": "L"}


def _load_driver() -> Any:
    path = REPO_ROOT / "scripts/data/national/pilot19_export_products.py"
    spec = importlib.util.spec_from_file_location("pilot19_export_products",
                                                  path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pilot19_export_products"] = mod
    spec.loader.exec_module(mod)
    return mod


def _verify(doc_path: Path) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(doc_path.read_text("utf-8"))
    expected = str(doc.get("document_checksum"))
    if A.document_checksum(doc) != expected:
        raise SystemExit(f"frozen artifact checksum mismatch: {doc_path.name}")
    return doc


def build_rows(s2_doc: dict[str, Any],
               g_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert pilot plan slots into pilot19 V2 row schema."""
    rows: list[dict[str, Any]] = []
    for slot in s2_doc["slots"]:
        if slot["status"] != A.STATUS_ELIGIBLE:
            continue
        short = slot["cell_id"].removeprefix("CNA10K-")
        tag = _TERTILE_TAG[slot["tertile"]]
        pid = f"P83_{short}_S2_{int(slot['year'])}_{tag}"
        rows.append({
            "product_id": pid,
            "cell_id": slot["cell_id"],
            "sensor": "sentinel2",
            "year": int(slot["year"]),
            "priority": "PILOT83",
            "variant": f"P83_{slot['tertile']}_TERTILE",
            "status": A.STATUS_ELIGIBLE,
            "v2_change": PILOT_SELECTION,
            "event_id": slot["event_id"],
            "event_utc": slot["event_utc"],
            "doy": int(slot["doy"]),
            "season_tag": f"P83_{slot['tertile']}_TERTILE_AUTUMN",
            "cloud_fraction": float(slot["cloud_fraction"]),
            "scene_ids": slot["scene_ids"],
            "member_scene_count": int(slot["member_scene_count"]),
            "platform": slot.get("platform"),
            "v2_actual_observed_fraction": float(
                slot["actual_observed_fraction"]),
            "v2_evidence_source": slot["evidence_source"],
            "p83_tertile": slot["tertile"]})
    for rec in g_doc["pairings"]:
        if rec["status"] != A.STATUS_PAIRED:
            continue
        short = rec["cell_id"].removeprefix("CNA10K-")
        tag = _TERTILE_TAG[rec["tertile"]]
        pid = f"P83_{short}_S1_{int(rec['year'])}_{tag}"
        rows.append({
            "product_id": pid,
            "cell_id": rec["cell_id"],
            "sensor": "sentinel1",
            "year": int(rec["year"]),
            "priority": "PILOT83",
            "variant": f"P83_{rec['tertile']}_TERTILE_PAIR",
            "status": A.STATUS_PAIRED,
            "v2_change": PILOT_SELECTION,
            "event_id": rec["s1_event_id"],
            "event_utc": rec["s1_event_utc"],
            "doy": int(rec["s1_doy"]),
            "season_tag": f"P83_{rec['tertile']}_TERTILE_AUTUMN_PAIR",
            "scene_ids": rec["s1_scene_id"],
            "pass": rec["pass"],
            "relative_orbit": rec["relative_orbit"],
            "platform": rec.get("platform"),
            "member_scene_count": 1,
            "v2_actual_observed_fraction": float(
                rec["actual_observed_fraction"]),
            "v2_evidence_source": rec["evidence_source"],
            "p83_tertile": rec["tertile"],
            "p83_s2_event_id": rec["s2_event_id"],
            "p83_s2_event_utc": rec["s2_event_utc"],
            "p83_pair_gap_days": int(rec["gap_days"]),
            "p83_pair_token": rec["pair_token"]})
    rows.sort(key=lambda r: str(r["product_id"]))
    return rows


def configure_driver(p19: Any, checksums: dict[str, str],
                     manifest_sha256: str) -> None:
    p19.GDRIVE_FOLDER = GDRIVE_FOLDER
    p19.ISSUE_TAG = ISSUE_TAG
    p19.WORK_DIR = EXPORT_WORK
    p19.PRODUCT_DIR = PRODUCT_DIR
    p19.MANIFEST_DIR = MANIFEST_DIR
    p19.TASK_STORE = TASK_STORE
    p19.FAILURES_JSON = FAILURES_JSON
    p19.PROGRESS_JSON_V2 = PROGRESS_JSON
    p19.PROGRESS_JSON = PROGRESS_JSON
    p19.VOLUME_CAP_BYTES = PILOT_STORAGE_CAP_BYTES

    def pilot_prefix_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or PILOT_REVISION
        return (f"spartinaset_pilot_{row['product_id']}_{role}_"
                f"{p19.date_tag(row)}_{rev}")

    def pilot_request_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or PILOT_REVISION
        return f"p83:{row['product_id']}:{role}:{rev}"

    def pilot_event_selection_block(
        row: dict[str, Any], plan_checksum: str,
    ) -> dict[str, Any]:
        _ = plan_checksum  # checksums are embedded from the frozen plans
        block = {
            "revision": PILOT_SELECTION,
            "pilot_manifest": "datasets/spartinaset/"
                              "SPARTINASET_ACQUISITION_MANIFEST.json",
            "pilot_manifest_sha256": manifest_sha256,
            "owner_approval": "2026-12-02 pilot export approval",
            "eligibility_status": row.get("status"),
            "v2_change": row.get("v2_change"),
            "tertile": row.get("p83_tertile"),
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "actual_observed_fraction_planned":
                row.get("v2_actual_observed_fraction"),
            "evidence_source": row.get("v2_evidence_source"),
            "label_independent": True,
            "threshold_relaxation_forbidden": True,
            "plan_checksums": checksums,
        }
        if row["sensor"] == "sentinel1":
            block.update({
                "pair_s2_event_id": row.get("p83_s2_event_id"),
                "pair_s2_event_utc": row.get("p83_s2_event_utc"),
                "pair_gap_days": row.get("p83_pair_gap_days"),
                "pair_token": row.get("p83_pair_token"),
                "primary_gap_days_max": A.S1_PRIMARY_GAP_DAYS})
        return block

    p19.prefix_for = pilot_prefix_for
    p19.request_for = pilot_request_for
    p19.event_selection_block = pilot_event_selection_block


def _make_scheduler_class(p19: Any) -> type[Any]:
    class Pilot83Scheduler(p19.ExportScheduler):  # type: ignore[misc]
        def __init__(
            self, ee: Any, store: Any, panel: pd.DataFrame,
            checksums: dict[str, str], *, concurrency: int,
            hard_stop_on_failure: bool,
        ) -> None:
            super().__init__(
                ee, store, panel, concurrency=concurrency,
                poll_interval_s=p19.POLL_INTERVAL_S,
                task_timeout_s=p19.TASK_TIMEOUT_S,
                hard_stop_on_failure=hard_stop_on_failure,
                plan_version="v2",
                plan_checksum=checksums["s2_plan"])
            self.pilot_checksums = dict(checksums)

        def write_progress(self, scope: list[dict[str, Any]]) -> None:
            failed_pids = {f["product_id"] for f in self.failures
                           if not f.get("superseded")}
            active_map = {pid: self._active_state(job)
                          for pid, job in self.active.items()}
            summary = p19.summarize_states(
                [str(r["product_id"]) for r in scope],
                self.landed_pids, failed_pids, active_map)
            products = [{
                "product_id": str(row["product_id"]),
                "cell_id": row["cell_id"],
                "sensor": row["sensor"],
                "year": int(row["year"]),
                "state": summary["by_product"][str(row["product_id"])],
                "n_components": self._n_components(str(row["sensor"])),
                "n_export_tasks": len(p19.COMPONENTS[str(row["sensor"])]),
                "manifest": (
                    str(p19.MANIFEST_DIR
                        / f"{row['product_id']}.json")
                    if str(row["product_id"]) in self.landed_pids else None)}
                for row in scope]
            doc = {
                "product": "spartinaset_pilot83_export_progress",
                "event_selection_revision": PILOT_SELECTION,
                "plan_checksums": self.pilot_checksums,
                "updated_utc": datetime.now(UTC).isoformat(),
                "gdrive_folder": p19.GDRIVE_FOLDER,
                "revision": PILOT_REVISION,
                "s1_validity_token_revision": p19.S1_VALID_V2_REVISION,
                "states": summary["states"],
                "total_landed_bytes": self.total_landed_bytes,
                "hard_cap_bytes": PILOT_STORAGE_CAP_BYTES,
                "hard_stop": self.stop,
                "products": products,
                "failures": self.failures,
                "git": p19.git_context(REPO_ROOT),
                "environment": p19.runtime_environment()}
            p19.PROGRESS_JSON_V2.parent.mkdir(parents=True, exist_ok=True)
            p19.PROGRESS_JSON_V2.write_text(
                json.dumps(doc, indent=2, default=str), encoding="utf-8")

    Pilot83Scheduler.__name__ = "Pilot83Scheduler"
    return Pilot83Scheduler


def write_index(scheduler: Any, scope: list[dict[str, Any]],
                checksums: dict[str, str]) -> None:
    products: list[dict[str, Any]] = []
    for row in scope:
        pid = str(row["product_id"])
        if pid not in scheduler.landed_pids:
            continue
        manifest = json.loads(
            (MANIFEST_DIR / f"{pid}.json").read_text("utf-8"))
        products.append({
            "product_id": pid,
            "cell_id": row["cell_id"],
            "sensor": row["sensor"],
            "year": int(row["year"]),
            "tertile": row.get("p83_tertile"),
            "n_bytes": int(manifest["n_bytes"]),
            "manifest": str((MANIFEST_DIR / f"{pid}.json")
                            .relative_to(REPO_ROOT)),
            "qa_gate_pass": bool(
                manifest.get("qa", {})
                .get("actual_mask_v2", {}).get("gate", {}).get("pass"))})
    doc = {
        "product": "SPARTINASET_PILOT83_EXPORT_INDEX",
        "generated_utc": datetime.now(UTC).isoformat(),
        "plan_checksums": checksums,
        "gdrive_folder": GDRIVE_FOLDER,
        "n_scope": len(scope),
        "n_landed": len(products),
        "n_failures_open": sum(
            1 for f in scheduler.failures if not f.get("superseded")),
        "landed_bytes": sum(int(p["n_bytes"]) for p in products),
        "hard_cap_bytes": PILOT_STORAGE_CAP_BYTES,
        "products": products}
    INDEX_JSON.write_text(
        json.dumps(doc, indent=2, default=str), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products", default="",
                        help="comma-separated product_id allowlist")
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--dry-run", action="store_true",
                        help="assemble and verify scope; submit nothing")
    args = parser.parse_args()

    s2_doc = _verify(S2_JSON)
    g_doc = _verify(G_JSON)
    manifest_sha256 = __import__("hashlib").sha256(
        MANIFEST_JSON.read_bytes()).hexdigest()

    rows = build_rows(s2_doc, g_doc)
    wanted = {p.strip() for p in args.products.split(",") if p.strip()}
    if wanted:
        missing = wanted - {str(r["product_id"]) for r in rows}
        if missing:
            raise SystemExit(f"--products not eligible: {sorted(missing)}")
        rows = [r for r in rows if str(r["product_id"]) in wanted]
    if not rows:
        raise SystemExit("empty export scope; abort")

    checksums = {
        "s2_plan": s2_doc["document_checksum"],
        "s2_plan_csv": s2_doc.get("plan_csv_sha256"),
        "s1_pairing_ledger": g_doc["document_checksum"],
        "s1_pairing_csv": g_doc.get("plan_csv_sha256"),
        "pilot_manifest_json_sha256": manifest_sha256}

    scope_tasks = sum(
        {"sentinel2": 2, "sentinel1": 1}[str(r["sensor"])] for r in rows)
    by_sensor = {s: sum(1 for r in rows if r["sensor"] == s)
                 for s in ("sentinel2", "sentinel1")}
    n_units = len({str(r["cell_id"]) for r in rows})
    print(f"[p83] scope: {len(rows)} products / {scope_tasks} GEE tasks "
          f"across {n_units} units {by_sensor}", flush=True)
    if len(rows) > 500:
        raise SystemExit("pilot cap breach: > 500 products")
    if args.dry_run:
        print("[p83] dry-run: scope assembled; no tasks submitted")
        return 0
    if os.environ.get("SPARTINA_PILOT83_EXPORT") != "1":
        raise SystemExit(
            "real pilot export needs SPARTINA_PILOT83_EXPORT=1 (explicit "
            "operator opt-in)")
    if configured_project() is None:
        raise SystemExit("export SPARTINA_GEE_PROJECT=<project-id> first")

    p19 = _load_driver()
    configure_driver(p19, checksums, manifest_sha256)
    scheduler_cls = _make_scheduler_class(p19)

    initialize()
    import ee

    pending = _pending_tasks_estimate()
    if scope_tasks + pending > 3000:
        raise SystemExit(
            f"GEE pending-task allowance check failed: {scope_tasks} new + "
            f"{pending} active > 3000")

    PRODUCT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    TASK_STORE.parent.mkdir(parents=True, exist_ok=True)

    registry = pd.read_csv(
        REPO_ROOT / "datasets/manifests"
        / "china_coastal_cells_v1_1_core_frozen.csv")[
        ["cell_id", "center_lon", "center_lat"]]
    cell_ids = sorted({str(r["cell_id"]) for r in rows})
    registry_sub = registry[registry["cell_id"].isin(cell_ids)]
    # The V2 manifest builder reads region_province / coastal_segment from
    # the panel; pilot provenance lives in the pilot cells panel (joined
    # from the frozen Stage A candidate registry: province; ecological
    # region mapped to the v0.2 coastal-segment vocabulary).
    pilot_panel = pd.read_csv(
        REPO_ROOT / "datasets/spartinaset" / "spartinaset_pilot83_cells.csv")
    panel = registry_sub.merge(
        pilot_panel[["cell_id", "region_province", "coastal_segment"]],
        on="cell_id", how="left", validate="1:1")
    missing_meta = panel[panel["region_province"].isna()]
    if len(missing_meta):
        raise SystemExit(
            f"pilot panel missing region_province/coastal_segment for "
            f"{len(missing_meta)} cell(s): "
            f"{sorted(missing_meta['cell_id'])[:5]}")
    panel = panel.set_index("cell_id").copy()

    store = p19.TaskStore(TASK_STORE)
    scheduler = scheduler_cls(
        ee, store, panel, checksums, concurrency=args.concurrency,
        hard_stop_on_failure=False)
    scheduler.run(rows)
    write_index(scheduler, rows, checksums)
    open_failures = [f for f in scheduler.failures
                     if not f.get("superseded")]
    print(f"[p83] landed={len(scheduler.landed_pids)} "
          f"open_failures={len(open_failures)} "
          f"bytes={scheduler.total_landed_bytes}", flush=True)
    if scheduler.stop:
        print("PILOT83_CAP_OR_FAILURE_HARD_STOP", flush=True)
        return 2
    if open_failures:
        print("EXPORT_FAILURES_PRESENT: systematic failure review required",
              flush=True)
        return 2
    return 0


def _pending_tasks_estimate() -> int:
    import ee  # noqa: F401  (caller has initialized)
    ops = ee.data.listOperations()
    active = sum(
        1 for o in ops
        if o.get("metadata", {}).get("state") in ("PENDING", "RUNNING"))
    return active


if __name__ == "__main__":
    raise SystemExit(main())
