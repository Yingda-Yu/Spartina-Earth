#!/usr/bin/env python3
"""SpartinaSet G2 (Phase V management observation) -- product export.

Exports the products selected in the frozen G2 artifacts
`work/spartinaset/g2/plan/G2_S2_ACQUISITION_PLAN.json` and
`G2_S1_PAIRING_LEDGER.json` (checksums verified before submission)
through the Issue #19 V2 production contracts. Nothing is forked: the
pilot19 driver module is imported and redirected at module boundaries

* Drive folder      SpartinaSetG2 (not SpartinaSetStageD)
* work dir          work/spartinaset/g2/export
* task prefixes     spartinaset_g2_* (never collide with pilot/Stage D names)
* volume cap        Phase V cumulative 100 GB minus pilot83 + Stage D
                    landed bytes
* manifest tag      SpartinaSet G2 management observation provenance block
                    (Owner-authorized Phase V addendum 2026-12-06/07:
                    G2 submission authorized after Stage D completion;
                    plan checksum 36fcb13e...)

Hard gates before any task is submitted:
  1. both G2 plans verify against their embedded checksums and the G2
     management-observation plan verifies against its own
     document_checksum;
  2. scope counts match the plans (S2 eligible slots + S1 paired slots);
  3. cumulative caps: new products + pilot83 414 + Stage D 813 <= 2000;
     new bytes + pilot83 5.46 GB + Stage D landed bytes <= 100 GB;
  4. SPARTINA_G2_EXPORT=1 (explicit operator opt-in).

Resumable: the task store adopts ENQUEUED/RUNNING/COMPLETED tasks from a
previous run; landed products are discovered from manifests. Quota-aware:
pending-task allowance checked before submission (3000), same as pilot83.
If quota exhaustion occurs, apply the rotation playbook (verify landed ->
purge verified -> reset exhausted -> resume) exactly as the Stage D
supervisor does (stage_d_rotation_supervisor.py semantics).
"""

from __future__ import annotations

import argparse
import hashlib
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

PLAN_DIR = REPO_ROOT / "work/spartinaset/g2/plan"
S2_JSON = PLAN_DIR / "G2_S2_ACQUISITION_PLAN.json"
G_JSON = PLAN_DIR / "G2_S1_PAIRING_LEDGER.json"
PLAN_JSON = (REPO_ROOT / "datasets/spartinaset"
             / "G2_MANAGEMENT_OBSERVATION_PLAN.json")

EXPORT_WORK = REPO_ROOT / "work/spartinaset/g2/export"
PRODUCT_DIR = EXPORT_WORK / "products"
MANIFEST_DIR = EXPORT_WORK / "manifests"
TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
FAILURES_JSON = EXPORT_WORK / "failures.json"
PROGRESS_JSON = EXPORT_WORK / "export_progress_g2.json"
INDEX_JSON = EXPORT_WORK / "g2_export_index.json"

GDRIVE_FOLDER = "SpartinaSetG2"
G2_REVISION = "g2r1"
G2_SELECTION = "SPARTINASET_G2_MANAGEMENT_OBSERVATION"
ISSUE_TAG = ("SpartinaSet G2 management observation (5 pilot cells x "
             "2024/2025 autumn; Owner-authorized Phase V addendum "
             "2026-12-06/07 after Stage D completion; plan checksum "
             "36fcb13e...)")

PHASE_V_CUMULATIVE_CAP_BYTES = 100 * 1024**3
PHASE_V_CUMULATIVE_CAP_PRODUCTS = 2000
PILOT83_LANDED_BYTES = 5459596800  # pilot83_export_index.json landed_bytes
PILOT83_LANDED_PRODUCTS = 414

# Stage D landed actuals (verified in STAGE_D_FINAL_QA_REPORT.json,
# verdict QA_PASS 813/813); read live from the export index with a
# hard-coded assertion fallback.
_STAGE_D_INDEX = (REPO_ROOT / "work/spartinaset/stage_d/export"
                  / "stage_d_export_index.json")


def _stage_d_landed() -> tuple[int, int]:
    doc = json.loads(_STAGE_D_INDEX.read_text("utf-8"))
    n, b = int(doc["n_landed"]), int(doc["landed_bytes"])
    if n != 813:
        raise SystemExit(f"Stage D export index unexpected n_landed={n}")
    return n, b


STAGE_D_LANDED_PRODUCTS, STAGE_D_LANDED_BYTES = _stage_d_landed()

#: G2 interpretation caveats recorded verbatim from the Owner task
#: document (G1 deep-dive; windows are NOT altered by these semantics).
G2_INTERPRETATION_CAVEATS = {
    "M3": ("Chongming N-coast treatment STARTED 2024-12: 2024-autumn "
           "observations = immediate PRE-treatment state"),
    "M4": ("Jiuduansha herbicide active through 2024: 2024-autumn "
           "observations = MID-treatment state"),
    "BOTH_2025": "2025-autumn = post-treatment for both events",
}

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
    """Convert G2 plan slots into pilot19 V2 row schema."""
    rows: list[dict[str, Any]] = []
    for slot in s2_doc["slots"]:
        if slot["status"] != A.STATUS_ELIGIBLE:
            continue
        short = slot["cell_id"].removeprefix("CNA10K-")
        tag = _TERTILE_TAG[slot["tertile"]]
        pid = f"G2_{short}_S2_{int(slot['year'])}_{tag}"
        rows.append({
            "product_id": pid,
            "cell_id": slot["cell_id"],
            "sensor": "sentinel2",
            "year": int(slot["year"]),
            "priority": "G2_MANAGEMENT",
            "variant": f"G2_{slot['tertile']}_TERTILE",
            "status": A.STATUS_ELIGIBLE,
            "v2_change": G2_SELECTION,
            "event_id": slot["event_id"],
            "event_utc": slot["event_utc"],
            "doy": int(slot["doy"]),
            "season_tag": f"G2_{slot['tertile']}_TERTILE_AUTUMN",
            "cloud_fraction": float(slot["cloud_fraction"]),
            "scene_ids": slot["scene_ids"],
            "member_scene_count": int(slot["member_scene_count"]),
            "platform": slot.get("platform"),
            "v2_actual_observed_fraction": float(
                slot["actual_observed_fraction"]),
            "v2_evidence_source": slot["evidence_source"],
            "g2_tertile": slot["tertile"],
            "management_event": slot.get("management_event")})
    for rec in g_doc["pairings"]:
        if rec["status"] != A.STATUS_PAIRED:
            continue
        short = rec["cell_id"].removeprefix("CNA10K-")
        tag = _TERTILE_TAG[rec["tertile"]]
        pid = f"G2_{short}_S1_{int(rec['year'])}_{tag}"
        rows.append({
            "product_id": pid,
            "cell_id": rec["cell_id"],
            "sensor": "sentinel1",
            "year": int(rec["year"]),
            "priority": "G2_MANAGEMENT",
            "variant": f"G2_{rec['tertile']}_TERTILE_PAIR",
            "status": A.STATUS_PAIRED,
            "v2_change": G2_SELECTION,
            "event_id": rec["s1_event_id"],
            "event_utc": rec["s1_event_utc"],
            "doy": int(rec["s1_doy"]),
            "season_tag": f"G2_{rec['tertile']}_TERTILE_AUTUMN_PAIR",
            "scene_ids": rec["s1_scene_id"],
            "pass": rec["pass"],
            "relative_orbit": rec["relative_orbit"],
            "platform": rec.get("platform"),
            "member_scene_count": 1,
            "v2_actual_observed_fraction": float(
                rec["actual_observed_fraction"]),
            "v2_evidence_source": rec["evidence_source"],
            "g2_tertile": rec["tertile"],
            "management_event": rec.get("management_event"),
            "g2_s2_event_id": rec["s2_event_id"],
            "g2_s2_event_utc": rec["s2_event_utc"],
            "g2_pair_gap_days": int(rec["gap_days"]),
            "g2_pair_token": rec["pair_token"]})
    rows.sort(key=lambda r: str(r["product_id"]))
    return rows


def configure_driver(p19: Any, checksums: dict[str, str]) -> None:
    p19.GDRIVE_FOLDER = GDRIVE_FOLDER
    p19.ISSUE_TAG = ISSUE_TAG
    p19.WORK_DIR = EXPORT_WORK
    p19.PRODUCT_DIR = PRODUCT_DIR
    p19.MANIFEST_DIR = MANIFEST_DIR
    p19.TASK_STORE = TASK_STORE
    p19.FAILURES_JSON = FAILURES_JSON
    p19.PROGRESS_JSON_V2 = PROGRESS_JSON
    p19.PROGRESS_JSON = PROGRESS_JSON
    p19.VOLUME_CAP_BYTES = (
        PHASE_V_CUMULATIVE_CAP_BYTES
        - PILOT83_LANDED_BYTES - STAGE_D_LANDED_BYTES)

    def g2_prefix_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or G2_REVISION
        return (f"spartinaset_g2_{row['product_id']}_{role}_"
                f"{p19.date_tag(row)}_{rev}")

    def g2_request_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or G2_REVISION
        return f"g2:{row['product_id']}:{role}:{rev}"

    def g2_event_selection_block(
        row: dict[str, Any], plan_checksum: str,
    ) -> dict[str, Any]:
        _ = plan_checksum  # checksums are embedded from the frozen plans
        event = row.get("management_event")
        caveat = G2_INTERPRETATION_CAVEATS.get(event)
        block = {
            "revision": G2_SELECTION,
            "issue_tag": ISSUE_TAG,
            "g2_plan": "datasets/spartinaset/"
                       "G2_MANAGEMENT_OBSERVATION_PLAN.json",
            "g2_plan_json_sha256": checksums["g2_plan_json_sha256"],
            "g2_plan_document_checksum":
                checksums["g2_plan_document_checksum"],
            "owner_authorization":
                "Phase V addendum 2026-12-06/07: G2 submission authorized "
                "after Stage D export campaign completion (813/813 "
                "landed, QA_PASS)",
            "namespace": ("G2 management before/after observation batch "
                          "against pilot83 2020 baselines; interpretation "
                          "caveats: M3 2024-autumn = immediate "
                          "PRE-treatment (treatment started 2024-12); "
                          "M4 2024-autumn = MID-treatment (herbicide "
                          "active); 2025-autumn = post-treatment for "
                          "both"),
            "management_event": event,
            "interpretation_caveat": caveat,
            "eligibility_status": row.get("status"),
            "v2_change": row.get("v2_change"),
            "tertile": row.get("g2_tertile"),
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
                "pair_s2_event_id": row.get("g2_s2_event_id"),
                "pair_s2_event_utc": row.get("g2_s2_event_utc"),
                "pair_gap_days": row.get("g2_pair_gap_days"),
                "pair_token": row.get("g2_pair_token"),
                "primary_gap_days_max": A.S1_PRIMARY_GAP_DAYS})
        return block

    p19.prefix_for = g2_prefix_for
    p19.request_for = g2_request_for
    p19.event_selection_block = g2_event_selection_block


def _make_scheduler_class(p19: Any) -> type[Any]:
    class G2Scheduler(p19.ExportScheduler):  # type: ignore[misc]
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
                plan_checksum=checksums["g2_s2_plan"])
            self.g2_checksums = dict(checksums)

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
                "management_event": row.get("management_event"),
                "state": summary["by_product"][str(row["product_id"])],
                "n_components": self._n_components(str(row["sensor"])),
                "n_export_tasks": len(p19.COMPONENTS[str(row["sensor"])]),
                "manifest": (
                    str(p19.MANIFEST_DIR / f"{row['product_id']}.json")
                    if str(row["product_id"]) in self.landed_pids else None)}
                for row in scope]
            cap_bytes = (PHASE_V_CUMULATIVE_CAP_BYTES
                         - PILOT83_LANDED_BYTES - STAGE_D_LANDED_BYTES)
            doc = {
                "product": "spartinaset_g2_export_progress",
                "event_selection_revision": G2_SELECTION,
                "plan_checksums": self.g2_checksums,
                "updated_utc": datetime.now(UTC).isoformat(),
                "gdrive_folder": p19.GDRIVE_FOLDER,
                "revision": G2_REVISION,
                "s1_validity_token_revision": p19.S1_VALID_V2_REVISION,
                "states": summary["states"],
                "total_landed_bytes": self.total_landed_bytes,
                "campaign_cap_bytes": cap_bytes,
                "phase_v_cumulative_bytes": (PILOT83_LANDED_BYTES
                                             + STAGE_D_LANDED_BYTES
                                             + self.total_landed_bytes),
                "hard_stop": self.stop,
                "products": products,
                "failures": self.failures,
                "git": p19.git_context(REPO_ROOT),
                "environment": p19.runtime_environment()}
            p19.PROGRESS_JSON_V2.parent.mkdir(parents=True, exist_ok=True)
            p19.PROGRESS_JSON_V2.write_text(
                json.dumps(doc, indent=2, default=str), encoding="utf-8")

    G2Scheduler.__name__ = "G2Scheduler"
    return G2Scheduler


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
            "management_event": row.get("management_event"),
            "tertile": row.get("g2_tertile"),
            "n_bytes": int(manifest["n_bytes"]),
            "manifest": str((MANIFEST_DIR / f"{pid}.json")
                            .relative_to(REPO_ROOT)),
            "qa_gate_pass": bool(
                manifest.get("qa", {})
                .get("actual_mask_v2", {}).get("gate", {}).get("pass"))})
    doc = {
        "product": "SPARTINASET_G2_EXPORT_INDEX",
        "generated_utc": datetime.now(UTC).isoformat(),
        "plan_checksums": checksums,
        "gdrive_folder": GDRIVE_FOLDER,
        "n_scope": len(scope),
        "n_landed": len(products),
        "n_failures_open": sum(
            1 for f in scheduler.failures if not f.get("superseded")),
        "landed_bytes": sum(int(p["n_bytes"]) for p in products),
        "phase_v_cumulative_products": (PILOT83_LANDED_PRODUCTS
                                        + STAGE_D_LANDED_PRODUCTS
                                        + len(products)),
        "phase_v_cumulative_bytes": (PILOT83_LANDED_BYTES
                                     + STAGE_D_LANDED_BYTES
                                     + sum(int(p["n_bytes"])
                                           for p in products)),
        "phase_v_cumulative_cap_bytes": PHASE_V_CUMULATIVE_CAP_BYTES,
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
    plan_doc = _verify(PLAN_JSON)
    plan_sha256 = hashlib.sha256(PLAN_JSON.read_bytes()).hexdigest()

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
        "g2_plan_json_sha256": plan_sha256,
        "g2_plan_document_checksum": plan_doc["document_checksum"],
        "g2_s2_plan": s2_doc["document_checksum"],
        "g2_s2_plan_csv": s2_doc.get("plan_csv_sha256"),
        "g2_s1_pairing_ledger": g_doc["document_checksum"],
        "g2_s1_pairing_csv": g_doc.get("plan_csv_sha256")}

    scope_tasks = sum(
        {"sentinel2": 2, "sentinel1": 1}[str(r["sensor"])] for r in rows)
    by_sensor = {s: sum(1 for r in rows if r["sensor"] == s)
                 for s in ("sentinel2", "sentinel1")}
    n_cells = len({str(r["cell_id"]) for r in rows})
    n_cell_years = len({(str(r["cell_id"]), int(r["year"])) for r in rows})
    print(f"[g2] scope: {len(rows)} products / {scope_tasks} GEE tasks "
          f"across {n_cells} cells / {n_cell_years} cell-years {by_sensor}",
          flush=True)
    # Phase V cumulative caps (pilot83 414 products / 5.46 GB + Stage D
    # 813 products / STAGE_D_LANDED_BYTES)
    cum_products = (PILOT83_LANDED_PRODUCTS + STAGE_D_LANDED_PRODUCTS
                    + len(rows))
    if cum_products > PHASE_V_CUMULATIVE_CAP_PRODUCTS:
        raise SystemExit(
            f"cumulative product cap breach: {len(rows)} new + "
            f"{PILOT83_LANDED_PRODUCTS} pilot83 + "
            f"{STAGE_D_LANDED_PRODUCTS} stage_d > "
            f"{PHASE_V_CUMULATIVE_CAP_PRODUCTS}")
    est_bytes = len(rows) * 13.19 * 1024**2
    cum_bytes = (PILOT83_LANDED_BYTES + STAGE_D_LANDED_BYTES + est_bytes)
    if cum_bytes > PHASE_V_CUMULATIVE_CAP_BYTES:
        raise SystemExit(
            f"cumulative byte cap breach (estimated): "
            f"{cum_bytes/1024**3:.1f} GB > 100 GB")
    if args.dry_run:
        print("[g2] dry-run: scope assembled; no tasks submitted")
        return 0
    if os.environ.get("SPARTINA_G2_EXPORT") != "1":
        raise SystemExit(
            "real G2 export needs SPARTINA_G2_EXPORT=1 "
            "(explicit operator opt-in)")
    if configured_project() is None:
        raise SystemExit("export SPARTINA_GEE_PROJECT=<project-id> first")

    p19 = _load_driver()
    configure_driver(p19, checksums)
    scheduler_cls = _make_scheduler_class(p19)

    initialize()
    import ee

    ops = ee.data.listOperations()
    pending = sum(1 for o in ops if o.get("metadata", {}).get("state")
                  in ("PENDING", "RUNNING"))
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
    # region_province / coastal_segment come from the frozen pilot83 cells
    # panel (all 5 G2 cells are pilot83 cells with QA-PASS 2020 baselines).
    pilot_panel = pd.read_csv(
        REPO_ROOT / "datasets/spartinaset"
        / "spartinaset_pilot83_cells.csv")
    missing_pilot = sorted(set(cell_ids) - set(pilot_panel["cell_id"]))
    if missing_pilot:
        raise SystemExit(
            f"G2 cells missing from frozen pilot83 panel: {missing_pilot}")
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
    print(f"[g2] landed={len(scheduler.landed_pids)} "
          f"open_failures={len(open_failures)} "
          f"bytes={scheduler.total_landed_bytes}", flush=True)
    if scheduler.stop:
        print("G2_CAP_OR_FAILURE_HARD_STOP", flush=True)
        return 2
    if open_failures:
        print("EXPORT_FAILURES_PRESENT: systematic failure review required",
              flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
