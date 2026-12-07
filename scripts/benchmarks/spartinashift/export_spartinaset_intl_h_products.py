#!/usr/bin/env python3
"""SpartinaSet International H (Phase V workstream H) -- product export.

Exports the products selected in the frozen plan
`work/spartinaset/intl_h/plan/H_INTERNATIONAL_ACQUISITION_PLAN.json`
(checksum verified before submission) through the Issue #19 V2
production contracts. Nothing is forked: the pilot19 driver module is
imported and redirected at module boundaries

* Drive folder      SpartinaSetIntlH (not SpartinaSetStageD/G2)
* work dir          work/spartinaset/intl_h/export
* task prefixes     spartinaset_intlh_* (never collide with pilot/Stage
                    D/G2 names)
* volume cap        Phase V cumulative 100 GB minus pilot83 + Stage D +
                    G2 landed bytes
* manifest tag      INTERNATIONAL_OOD_EVAL provenance block (Owner
                    authorization lineage: Phase V addendum 2026-12-07
                    after Stage D 813/813 QA_PASS + G2 20/20; H3 design
                    sha256 c05f3e70...; H5 species registry sha256
                    recorded in the plan)

Species semantics carried on every manifest (H3 HARD-3, H5): labels are
PRESENCE-ONLY S3 occurrence points -- never pixel or segmentation
labels; I1 remains DATA_BOUND; the batch supports I2 occurrence
detection and I3 environmental characterization only; model outputs
over these cells are evaluable for detection (point-in-polygon recall
style) but NEVER as segmentation truth; generic marsh is NEVER species
truth; S. anglica is a different species from the training target
S. alterniflora (H3 OQ-3: no soft positive).

Grid redirect (H3 grid_convention + OQ-7): per-region UTM 10 km cells
(``IH10K-Z{zone}{N|S}-R{row}-C{col}``, lattice anchored at projected
(0,0)); the 10 m export grid equals the cell exactly (1000x1000 px), so
the in-cell actual fraction equals the grid fraction -- the densified
China-Albers round-trip has no international analog.

Hard gates before any task is submitted:
  1. the plan verifies against its embedded document_checksum and the
     candidate-cells document against its own;
  2. scope counts match the plan (eligible S2 slots + PAIRED S1 slots);
  3. cumulative caps: new + pilot83 414 + Stage D 813 + G2 20 <= 2000
     products; bytes <= 100 GB cumulative; units 188 + 12 <= 300;
  4. Drive free-space preflight;
  5. SPARTINA_INTL_H_EXPORT=1 (explicit operator opt-in).

Rotation playbook (Drive): --purge-verified deletes ONLY Drive transfer
files named spartinaset_intlh_* inside SpartinaSetIntlH whose local
canonical copy re-verifies sha256+size (verify -> purge verified ->
reset -> resume), appending every deletion to
work/spartinaset/intl_h/qa/DRIVE_CLEANUP_LEDGER.jsonl. Other folders,
foreign names, unverified or in-flight files are never touched.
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
sys.path.insert(0, str(REPO_ROOT / "scripts/benchmarks/spartinashift"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402
from spartina.data.gee import driveio  # noqa: E402
from spartina.data.gee.auth import configured_project, initialize  # noqa: E402
from spartina.data.gee.grid import GridSpec, covering_grid  # noqa: E402

PLAN_DIR = REPO_ROOT / "work/spartinaset/intl_h/plan"
PLAN_JSON = PLAN_DIR / "H_INTERNATIONAL_ACQUISITION_PLAN.json"
CANDIDATES_JSON = PLAN_DIR / "intl_h_candidate_cells.json"

EXPORT_WORK = REPO_ROOT / "work/spartinaset/intl_h/export"
PRODUCT_DIR = EXPORT_WORK / "products"
MANIFEST_DIR = EXPORT_WORK / "manifests"
TASK_STORE = EXPORT_WORK / "tasks/task_store.json"
FAILURES_JSON = EXPORT_WORK / "failures.json"
PROGRESS_JSON = EXPORT_WORK / "export_progress_intl_h.json"
INDEX_JSON = EXPORT_WORK / "intl_h_export_index.json"
QA_DIR = REPO_ROOT / "work/spartinaset/intl_h/qa"
PURGE_LEDGER = QA_DIR / "DRIVE_CLEANUP_LEDGER.jsonl"
VERIFY_CACHE = QA_DIR / "intl_h_verify_cache.json"

GDRIVE_FOLDER = "SpartinaSetIntlH"
INTL_H_REVISION = "ihr1"
INTL_H_SELECTION = "SPARTINASET_INTL_H_S3_ANCHORED_PRESENCE_ONLY"
ISSUE_TAG = (
    "SpartinaSet International H acquisition (12 S3-anchored cells over "
    "US Atlantic/Gulf, UK/NW Europe, US Pacific, Australia x 2020-2024 "
    "autumn; presence-only semantics, I1 DATA_BOUND; Owner-authorized "
    "Phase V addendum 2026-12-07 after Stage D 813/813 + G2 20/20)")

PHASE_V_CUMULATIVE_CAP_BYTES = 100 * 1024**3
PHASE_V_CUMULATIVE_CAP_PRODUCTS = 2000
PHASE_V_CUMULATIVE_CAP_UNITS = 300
PILOT83_LANDED_BYTES = 5459596800
PILOT83_LANDED_PRODUCTS = 414

# Stage D + G2 landed actuals (verified in their export indexes /
# STAGE_D_FINAL_QA_REPORT.json QA_PASS 813/813; G2 index 20/20); read
# live with hard-coded assertion fallbacks.
_STAGE_D_INDEX = (REPO_ROOT / "work/spartinaset/stage_d/export"
                  / "stage_d_export_index.json")
_G2_INDEX = REPO_ROOT / "work/spartinaset/g2/export/g2_export_index.json"


def _landed(index_path: Path, expected_n: int, name: str) -> tuple[int, int]:
    doc = json.loads(index_path.read_text("utf-8"))
    n, b = int(doc["n_landed"]), int(doc["landed_bytes"])
    if n != expected_n:
        raise SystemExit(f"{name} export index unexpected n_landed={n}")
    return n, b


STAGE_D_LANDED_PRODUCTS, STAGE_D_LANDED_BYTES = _landed(
    _STAGE_D_INDEX, 813, "Stage D")
G2_LANDED_PRODUCTS, G2_LANDED_BYTES = _landed(_G2_INDEX, 20, "G2")

#: Plan units = cells. Existing units: pilot83 20-cell pilot + Stage D
#: 183 units + G2 5 cells = 188 (task-provided accounting).
EXISTING_UNITS = 188
PLAN_UNITS = 12

#: Byte estimate used only for preflight (per product, by sensor).
EST_BYTES_PER_PRODUCT = {"sentinel2": int(17.5 * 1024**2),
                         "sentinel1": int(8.5 * 1024**2)}

TERTILE_TAG = {"EARLY": "E", "MID": "M", "LATE": "L"}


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


def build_rows(plan_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert the frozen plan rows into the pilot19 V2 row schema."""
    cell_meta = {str(c["cell_id"]): c for c in plan_doc["cells"]}
    rows: list[dict[str, Any]] = []
    for pr in plan_doc["product_rows"]:
        cid = str(pr["cell_id"])
        cell = cell_meta[cid]
        sensor = str(pr["sensor"])
        pid = str(pr["product_id"])
        common = {
            "product_id": pid,
            "cell_id": cid,
            "region": cell["region"],
            "epsg": int(cell["epsg"]),
            "sensor": sensor,
            "year": int(pr["year"]),
            "priority": "INTL_H_S3_ANCHORED",
            "variant": (f"INTL_H_{pr['tertile']}_TERTILE"
                        + ("_PAIR" if sensor == "sentinel1" else "")),
            "v2_change": INTL_H_SELECTION,
            "event_id": str(pr["event_id"]),
            "event_utc": str(pr["event_utc"]),
            "doy": int(pr["doy"]),
            "season_tag": (f"INTL_H_{pr['tertile']}_TERTILE_AUTUMN"
                           + ("_PAIR" if sensor == "sentinel1" else "")),
            "v2_actual_observed_fraction": float(
                pr["actual_observed_fraction"]),
            "v2_evidence_source": str(pr["evidence_source"]),
            "cell_species_counts": cell["s3_species_counts"],
            "cell_native_or_invasive": cell["native_or_invasive"],
            "cell_evidence_grade": cell["evidence_grade"],
            "s3_points_in_cell": int(cell["s3_points"]),
        }
        if sensor == "sentinel2":
            rows.append({
                **common,
                "status": A.STATUS_ELIGIBLE,
                "tertile": pr["tertile"],
                "cloud_fraction": float(pr["cloud_fraction"]),
                "scene_ids": str(pr["scene_ids"]),
                "product_ids_source": str(pr.get("product_ids_source", "")),
                "mgrs_tiles": str(pr.get("mgrs_tiles", "")),
                "member_scene_count": int(pr["member_scene_count"]),
                "platform": str(pr.get("platform", "")),
            })
        else:
            rows.append({
                **common,
                "status": A.STATUS_PAIRED,
                "tertile": pr["tertile"],
                "scene_ids": str(pr["scene_ids"]),
                "pass": str(pr["pass"]),
                "relative_orbit": pr.get("relative_orbit"),
                "platform": str(pr.get("platform", "")),
                "member_scene_count": 1,
                "ih_pair_token": str(pr.get("pair_token", "")),
                "ih_pair_gap_days": int(pr["gap_days"]),
                "ih_s2_event_id": str(pr.get("s2_event_id", "")),
            })
    rows.sort(key=lambda r: str(r["product_id"]))
    return rows


def configure_driver(p19: Any, checksums: dict[str, str],
                     plan_doc: dict[str, Any]) -> None:
    """Redirect the pilot19 driver at its module boundaries."""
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
        PHASE_V_CUMULATIVE_CAP_BYTES - PILOT83_LANDED_BYTES
        - STAGE_D_LANDED_BYTES - G2_LANDED_BYTES)

    def intl_polled_download(prefix: str, deadline_s: float) -> tuple[str, bytes]:
        """Exact-name download (campaign-scoped integrity fix).

        Drive's ``name contains`` operator is token-fuzzy on these
        underscore-compound names: the ``..._sr_...`` prefix also matched
        the same product's ``..._valid_...`` file, and newest-modified
        ordering then landed mask bytes under the sr name (incident
        IH_Z55S-R00542-C00050_S2_2024_{L,M} + IH_Z55S-R00572-C00039_
        S2_2021_M, 2026-12-07). Drive files written by GEE carry the
        exact task description as name, so this override downloads by
        exact file name and refuses ambiguity. pilot19's name-search
        path is left untouched for other campaigns.
        """
        from googleapiclient.http import MediaIoBaseDownload  # noqa: PLC0415
        import io as _io  # noqa: PLC0415
        import time as _time  # noqa: PLC0415

        exact_name = f"{prefix}.tif"
        while True:
            try:
                service = driveio._service()
                res = service.files().list(
                    q=(f"name = '{exact_name}' and "
                       f"mimeType != 'application/vnd.google-apps.folder' "
                       f"and trashed = false"),
                    fields="files(id,name)", pageSize=10).execute()
                matches = [f for f in res.get("files", [])
                           if f["name"] == exact_name]
                if len(matches) > 1:
                    raise RuntimeError(
                        f"ambiguous Drive files named {exact_name!r} "
                        f"({len(matches)}); refusing to guess")
                if not matches:
                    raise driveio.DriveDownloadError(
                        f"no Drive file named {exact_name!r}; the export "
                        "task may not have completed")
                request = service.files().get_media(fileId=matches[0]["id"])
                buffer = _io.BytesIO()
                downloader = MediaIoBaseDownload(buffer, request)
                done = False
                while not done:
                    _progress, done = downloader.next_chunk()
                return exact_name, buffer.getvalue()
            except driveio.DriveDownloadError:
                if _time.monotonic() >= deadline_s:
                    raise
                _time.sleep(10)

    def intl_prefix_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or INTL_H_REVISION
        return (f"spartinaset_intlh_{row['product_id']}_{role}_"
                f"{p19.date_tag(row)}_{rev}")

    def intl_request_for(
        row: dict[str, Any], role: str, *, plan_version: str = "v2",
        revision: str | None = None,
    ) -> str:
        _ = plan_version
        rev = revision or INTL_H_REVISION
        return f"ih:{row['product_id']}:{role}:{rev}"

    def intl_event_selection_block(
        row: dict[str, Any], plan_checksum: str,
    ) -> dict[str, Any]:
        _ = plan_checksum  # checksums are embedded from the frozen plan
        return {
            "revision": INTL_H_SELECTION,
            "issue_tag": ISSUE_TAG,
            "plan_json": str(PLAN_JSON.relative_to(REPO_ROOT)),
            "plan_document_checksum": checksums["intl_h_plan"],
            "plan_csv_sha256": checksums["intl_h_plan_csv"],
            "candidate_cells_document_checksum":
                checksums["intl_h_candidates"],
            "h3_design": plan_doc["upstream"]["h3_design"],
            "h5_registry": plan_doc["upstream"]["h5_registry"],
            "h5_evidence": plan_doc["h5_evidence"],
            "owner_authorization": plan_doc["owner_authorization"],
            "namespace": (
                "INTERNATIONAL_OOD_EVAL; fully disjoint from the "
                "STAGE_D/spartinaset/spartinashift China namespace "
                "(H3 HARD-4); never merged into training input"),
            "species_semantics": (
                "PRESENCE-ONLY S3 occurrence points; never pixel or "
                "segmentation labels; I1 remains DATA_BOUND; batch "
                "provides I2 occurrence-detection and I3 environmental "
                "characterization support only; model outputs over these "
                "cells are evaluable for detection (point-in-polygon "
                "recall style) but NEVER as segmentation truth; generic "
                "marsh is NEVER species truth (H3 HARD-3); S. anglica is "
                "a different species from the training target "
                "S. alterniflora (H3 OQ-3: no soft positive)"),
            "region": row.get("region"),
            "cell_species_attribution": {
                "species_counts": row.get("cell_species_counts"),
                "native_or_invasive": row.get("cell_native_or_invasive"),
                "evidence_grade": row.get("cell_evidence_grade"),
                "s3_points_in_cell": row.get("s3_points_in_cell")},
            "eligibility_status": row.get("status"),
            "v2_change": row.get("v2_change"),
            "tertile": row.get("tertile"),
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "actual_observed_fraction_planned":
                row.get("v2_actual_observed_fraction"),
            "evidence_source": row.get("v2_evidence_source"),
            "label_independent": True,
            "threshold_relaxation_forbidden": True,
            "plan_checksums": checksums,
        }
        # (S1 pairing extras appended below by the wrapper)

    base_block = intl_event_selection_block

    def event_selection_block_with_pair(
        row: dict[str, Any], plan_checksum: str,
    ) -> dict[str, Any]:
        block = base_block(row, plan_checksum)
        if row["sensor"] == "sentinel1":
            block.update({
                "pair_s2_event_id": row.get("ih_s2_event_id"),
                "pair_gap_days": row.get("ih_pair_gap_days"),
                "pair_token": row.get("ih_pair_token"),
                "primary_gap_days_max": A.S1_PRIMARY_GAP_DAYS})
        return block

    def intl_product_grid(
        row: dict[str, Any], panel: pd.DataFrame,
    ) -> tuple[GridSpec, dict[str, Any], int]:
        """Locked per-region UTM export grid == the exact 10 km cell."""
        _ = panel  # geometry comes from the cell id, not a China panel
        sys.path.insert(0, str(REPO_ROOT / "scripts/benchmarks/spartinashift"))
        from build_spartinaset_intl_h_plan import (  # noqa: PLC0415
            cell_bounds_projected,
            parse_cell_id,
        )
        spec = parse_cell_id(str(row["cell_id"]))
        west, south, east, north = cell_bounds_projected(spec)
        # Sentinel streams only in this batch (S2 10 m native; S1 on the
        # same 10 m grid, mirroring the pilot19 Sentinel contract).
        grid = covering_grid((west, south, east, north), spec["epsg"], 10.0)
        region = {"type": "Rectangle", "crs": grid.crs,
                  "coordinates": [list(grid.bounds)]}
        return grid, region, int(spec["zone"])

    def intl_sr_in_w10_cell(
        sr_path: str, cell_id: str, utm_zone: int, pixel_m: float,
    ) -> dict[str, Any]:
        """In-cell fraction == grid fraction: the UTM-native cell IS the
        export grid exactly (H3 international adaptation), so no
        densified China-Albers round-trip exists for this batch."""
        stats = p19.s2_sr_actual_mask(sr_path)
        return {"cell_pixels": stats["grid_pixels"],
                "observed_in_cell_pixels": stats["observed_pixels"],
                "actual_observed_fraction_in_w10_cell":
                    stats["actual_observed_fraction"],
                "cell_equals_export_grid": True,
                "utm_zone": utm_zone, "pixel_m": pixel_m}

    def intl_mask_in_w10_cell(
        observed: Any, transform: Any, cell_id: str, utm_zone: int,
        pixel_m: float,
    ) -> dict[str, Any]:
        _ = transform, cell_id
        n_inside = int(observed.size)
        n_obs = int(observed.sum())
        return {"cell_pixels": n_inside,
                "observed_in_cell_pixels": n_obs,
                "actual_observed_fraction_in_w10_cell":
                    (n_obs / n_inside if n_inside else 0.0),
                "cell_equals_export_grid": True,
                "utm_zone": utm_zone, "pixel_m": pixel_m}

    p19.prefix_for = intl_prefix_for
    p19.request_for = intl_request_for
    p19.polled_download = intl_polled_download
    p19.event_selection_block = event_selection_block_with_pair
    p19.product_grid = intl_product_grid
    p19.sr_in_w10_cell_fraction = intl_sr_in_w10_cell
    p19.mask_in_w10_cell_fraction = intl_mask_in_w10_cell


def _make_scheduler_class(p19: Any) -> type[Any]:
    class IntlHScheduler(p19.ExportScheduler):  # type: ignore[misc]
        def __init__(
            self, ee: Any, store: Any, panel: pd.DataFrame,
            checksums: dict[str, str], *, concurrency: int,
            hard_stop_on_failure: bool,
        ) -> None:
            super().__init__(
                ee, store, panel,
                concurrency=concurrency,
                poll_interval_s=p19.POLL_INTERVAL_S,
                task_timeout_s=p19.TASK_TIMEOUT_S,
                hard_stop_on_failure=hard_stop_on_failure,
                plan_version="v2",
                plan_checksum=checksums["intl_h_plan"])
            self.ih_checksums = dict(checksums)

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
                "region": row.get("region"),
                "sensor": row["sensor"],
                "year": int(row["year"]),
                "state": summary["by_product"][str(row["product_id"])],
                "n_components": self._n_components(str(row["sensor"])),
                "n_export_tasks": len(p19.COMPONENTS[str(row["sensor"])]),
                "manifest": (
                    str(p19.MANIFEST_DIR / f"{row['product_id']}.json")
                    if str(row["product_id"]) in self.landed_pids else None)}
                for row in scope]
            cap_bytes = (PHASE_V_CUMULATIVE_CAP_BYTES
                         - PILOT83_LANDED_BYTES - STAGE_D_LANDED_BYTES
                         - G2_LANDED_BYTES)
            doc = {
                "product": "spartinaset_intlh_export_progress",
                "event_selection_revision": INTL_H_SELECTION,
                "plan_checksums": self.ih_checksums,
                "updated_utc": datetime.now(UTC).isoformat(),
                "gdrive_folder": GDRIVE_FOLDER,
                "revision": INTL_H_REVISION,
                "s1_validity_token_revision": p19.S1_VALID_V2_REVISION,
                "states": summary["states"],
                "total_landed_bytes": self.total_landed_bytes,
                "campaign_cap_bytes": cap_bytes,
                "phase_v_cumulative_bytes": (
                    PILOT83_LANDED_BYTES + STAGE_D_LANDED_BYTES
                    + G2_LANDED_BYTES + self.total_landed_bytes),
                "hard_stop": self.stop,
                "products": products,
                "failures": self.failures,
                "git": p19.git_context(REPO_ROOT),
                "environment": p19.runtime_environment()}
            p19.PROGRESS_JSON_V2.parent.mkdir(parents=True, exist_ok=True)
            p19.PROGRESS_JSON_V2.write_text(
                json.dumps(doc, indent=2, default=str), encoding="utf-8")

    IntlHScheduler.__name__ = "IntlHScheduler"
    return IntlHScheduler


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
            "region": row.get("region"),
            "sensor": row["sensor"],
            "year": int(row["year"]),
            "tertile": row.get("tertile"),
            "n_bytes": int(manifest["n_bytes"]),
            "manifest": str((MANIFEST_DIR / f"{pid}.json")
                            .relative_to(REPO_ROOT)),
            "qa_gate_pass": bool(
                manifest.get("qa", {})
                .get("actual_mask_v2", {}).get("gate", {}).get("pass"))})
    doc = {
        "product": "SPARTINASET_INTL_H_EXPORT_INDEX",
        "generated_utc": datetime.now(UTC).isoformat(),
        "plan_checksums": checksums,
        "gdrive_folder": GDRIVE_FOLDER,
        "revision": INTL_H_REVISION,
        "n_scope": len(scope),
        "n_landed": len(products),
        "n_failures_open": sum(
            1 for f in scheduler.failures if not f.get("superseded")),
        "landed_bytes": sum(int(p["n_bytes"]) for p in products),
        "units": len({str(p["cell_id"]) for p in products}),
        "phase_v_cumulative_products": (
            PILOT83_LANDED_PRODUCTS + STAGE_D_LANDED_PRODUCTS
            + G2_LANDED_PRODUCTS + len(products)),
        "phase_v_cumulative_units": EXISTING_UNITS + len(
            {str(p["cell_id"]) for p in products}),
        "phase_v_cumulative_bytes": (
            PILOT83_LANDED_BYTES + STAGE_D_LANDED_BYTES + G2_LANDED_BYTES
            + sum(int(p["n_bytes"]) for p in products)),
        "phase_v_cumulative_cap_bytes": PHASE_V_CUMULATIVE_CAP_BYTES,
        "products": products}
    INDEX_JSON.parent.mkdir(parents=True, exist_ok=True)
    INDEX_JSON.write_text(
        json.dumps(doc, indent=2, default=str), encoding="utf-8")


# ---------------------------------------------------------------------------
# Drive rotation playbook (own folder only)
# ---------------------------------------------------------------------------

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def drive_quota() -> tuple[int, int]:
    service = driveio._service()
    res = service.about().get(fields="storageQuota").execute()
    q = res.get("storageQuota", {})
    return int(q.get("usage", 0)), int(q.get("limit", 0))


def purge_verified() -> tuple[int, int, int]:
    """verify -> purge verified -> ledger; SpartinaSetIntlH + prefix
    spartinaset_intlh_ ONLY. Foreign names and unverified files are kept."""
    service = driveio._service()
    res = service.about().get(fields="storageQuota").execute()
    limit = int(res.get("storageQuota", {}).get("limit", 0))
    fres = service.files().list(
        q=("name = 'SpartinaSetIntlH' and mimeType = "
           "'application/vnd.google-apps.folder' and trashed = false"),
        fields="files(id,name)", pageSize=5).execute()
    folders = fres.get("files", [])
    if not folders:
        print("[rotate] no SpartinaSetIntlH folder: nothing to purge")
        return 0, 0, 0
    folder_id = folders[0]["id"]
    cache: dict[str, str] = {}
    if VERIFY_CACHE.exists():
        cache = json.loads(VERIFY_CACHE.read_text("utf-8"))
    landed: dict[str, dict[str, Any]] = {}
    for mf in sorted(MANIFEST_DIR.glob("*.json")):
        doc = json.loads(mf.read_text("utf-8"))
        pid = str(doc["product_id"])
        ok = True
        for f in doc.get("landed_files", []):
            name = f.get("drive_file_name")
            if not name:
                continue
            local = Path(str(f["local_uri"]))
            verdict = cache.get(pid)
            if verdict != "OK":
                verdict = "OK" if (
                    local.exists()
                    and local.stat().st_size == int(f["size_bytes"])
                    and _sha256(local) == str(f["sha256"])) else "FAIL"
                cache[pid] = verdict
                VERIFY_CACHE.parent.mkdir(parents=True, exist_ok=True)
                VERIFY_CACHE.write_text(
                    json.dumps(cache, indent=1, sort_keys=True), "utf-8")
            if verdict != "OK":
                ok = False
                break
            landed[name] = {"path": str(local), "size": int(f["size_bytes"]),
                            "sha256": str(f["sha256"])}
        if ok:
            continue
        for f in doc.get("landed_files", []):
            if f.get("drive_file_name") in landed:
                del landed[f["drive_file_name"]]
    deleted, freed, kept = 0, 0, 0
    page_token = None
    PURGE_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    while True:
        resp = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id,name,size)",
            pageSize=200, pageToken=page_token).execute()
        for f in resp.get("files", []):
            name = f.get("name", "")
            if not name.startswith("spartinaset_intlh_"):
                kept += 1
                continue  # foreign file: never touch
            match = landed.get(name)
            if match is None:
                kept += 1
                continue  # no verified local copy: never purge
            service.files().delete(fileId=f["id"]).execute()
            size = int(f.get("size", 0) or 0)
            freed += size
            deleted += 1
            with PURGE_LEDGER.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "deleted_utc": datetime.now(UTC).isoformat(),
                    "drive_file_id": f["id"],
                    "drive_name": name,
                    "local_path": match["path"],
                    "size_bytes": size,
                    "sha256": match["sha256"],
                    "folder": GDRIVE_FOLDER,
                }) + "\n")
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    usage, _ = drive_quota()
    print(f"[rotate] purged {deleted} files, freed {freed/1024**3:.2f} GB; "
          f"kept {kept} unverified/foreign; Drive free now "
          f"{(limit - usage)/1024**3:.2f} GB", flush=True)
    return deleted, freed, kept


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products", default="",
                        help="comma-separated product_id allowlist")
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--dry-run", action="store_true",
                        help="assemble and verify scope; submit nothing")
    parser.add_argument("--purge-verified", action="store_true",
                        help="Drive rotation: purge verified transfer "
                             "files in SpartinaSetIntlH only")
    args = parser.parse_args()

    plan_doc = _verify(PLAN_JSON)
    cand_doc = _verify(CANDIDATES_JSON)
    if (cand_doc["document_checksum"]
            != plan_doc["candidate_cells_document"]["document_checksum"]):
        raise SystemExit(
            "frozen plan references a different candidate-cells document "
            "than the one on disk; re-run selection + --freeze")
    plan_sha256 = hashlib.sha256(PLAN_JSON.read_bytes()).hexdigest()
    checksums = {
        "intl_h_plan": plan_doc["document_checksum"],
        "intl_h_plan_csv": plan_doc.get("plan_csv_sha256"),
        "intl_h_candidates": cand_doc["document_checksum"],
        "intl_h_plan_json_sha256": plan_sha256}

    if args.purge_verified:
        purge_verified()
        return 0

    rows = build_rows(plan_doc)
    wanted = {p.strip() for p in args.products.split(",") if p.strip()}
    if wanted:
        missing = wanted - {str(r["product_id"]) for r in rows}
        if missing:
            raise SystemExit(f"--products not eligible: {sorted(missing)}")
        rows = [r for r in rows if str(r["product_id"]) in wanted]
    if not rows:
        raise SystemExit("empty export scope; abort")

    scope_tasks = sum(
        {"sentinel2": 2, "sentinel1": 1}[str(r["sensor"])] for r in rows)
    by_sensor = {s: sum(1 for r in rows if r["sensor"] == s)
                 for s in ("sentinel2", "sentinel1")}
    n_cells = len({str(r["cell_id"]) for r in rows})
    est_bytes = sum(EST_BYTES_PER_PRODUCT[str(r["sensor"])] for r in rows)
    print(f"[intl_h] scope: {len(rows)} products / {scope_tasks} GEE tasks "
          f"across {n_cells} cells {by_sensor}; est {est_bytes/1024**3:.2f} GB",
          flush=True)

    # Phase V cumulative caps
    cum_products = (PILOT83_LANDED_PRODUCTS + STAGE_D_LANDED_PRODUCTS
                    + G2_LANDED_PRODUCTS + len(rows))
    if cum_products > PHASE_V_CUMULATIVE_CAP_PRODUCTS:
        raise SystemExit(
            f"cumulative product cap breach: {len(rows)} new + "
            f"{PILOT83_LANDED_PRODUCTS} pilot83 + "
            f"{STAGE_D_LANDED_PRODUCTS} stage_d + {G2_LANDED_PRODUCTS} g2 "
            f"> {PHASE_V_CUMULATIVE_CAP_PRODUCTS}")
    cum_bytes = (PILOT83_LANDED_BYTES + STAGE_D_LANDED_BYTES
                 + G2_LANDED_BYTES + est_bytes)
    if cum_bytes > PHASE_V_CUMULATIVE_CAP_BYTES:
        raise SystemExit(
            f"cumulative byte cap breach (estimated): "
            f"{cum_bytes/1024**3:.1f} GB > 100 GB")
    cum_units = EXISTING_UNITS + len(
        {str(r["cell_id"]) for r in rows})
    if cum_units > PHASE_V_CUMULATIVE_CAP_UNITS:
        raise SystemExit(
            f"cumulative unit cap breach: {cum_units} > "
            f"{PHASE_V_CUMULATIVE_CAP_UNITS}")
    print(f"[intl_h] caps OK: products {cum_products}/2000, units "
          f"{cum_units}/300, est cumulative bytes "
          f"{cum_bytes/1024**3:.2f}/100 GB", flush=True)

    if args.dry_run:
        print("[intl_h] dry-run: scope assembled; no tasks submitted")
        return 0
    if os.environ.get("SPARTINA_INTL_H_EXPORT") != "1":
        raise SystemExit(
            "real intl H export needs SPARTINA_INTL_H_EXPORT=1 "
            "(explicit operator opt-in)")
    if configured_project() is None:
        raise SystemExit("export SPARTINA_GEE_PROJECT=<project-id> first")

    # Drive free-space preflight (rotation via --purge-verified if short)
    try:
        usage, limit = drive_quota()
        free = limit - usage
        need = int(est_bytes * 1.3) + (1024**3)
        print(f"[intl_h] Drive free {free/1024**3:.2f} GB; need >= "
              f"{need/1024**3:.2f} GB (est + margin)", flush=True)
        if free < need:
            raise SystemExit(
                f"Drive free space {free/1024**3:.2f} GB < needed "
                f"{need/1024**3:.2f} GB; run --purge-verified (own folder "
                "only) or free space externally before submitting")
    except SystemExit:
        raise
    except Exception as exc:  # quota API hiccup: warn, scheduler retries
        print(f"[intl_h] Drive quota preflight unavailable: {exc}",
              flush=True)

    p19 = _load_driver()
    configure_driver(p19, checksums, plan_doc)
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

    # Panel: cell metadata for the manifest region/segment fields.
    cell_meta = {str(c["cell_id"]): c for c in plan_doc["cells"]}
    panel = pd.DataFrame([{
        "cell_id": str(c["cell_id"]),
        "center_lon": float(c["center_wgs84"][0]),
        "center_lat": float(c["center_wgs84"][1]),
        "region_province": str(c["region"]),
        "coastal_segment": "INTERNATIONAL_OOD_EVAL",
    } for c in plan_doc["cells"]]).set_index("cell_id")
    missing_meta = sorted(
        {str(r["cell_id"]) for r in rows} - set(panel.index))
    if missing_meta:
        raise SystemExit(f"plan cells missing panel metadata: {missing_meta}")

    store = p19.TaskStore(TASK_STORE)
    scheduler = scheduler_cls(
        ee, store, panel, checksums, concurrency=args.concurrency,
        hard_stop_on_failure=False)
    scheduler.run(rows)
    write_index(scheduler, rows, checksums)
    open_failures = [f for f in scheduler.failures
                     if not f.get("superseded")]
    print(f"[intl_h] landed={len(scheduler.landed_pids)} "
          f"open_failures={len(open_failures)} "
          f"bytes={scheduler.total_landed_bytes}", flush=True)
    if scheduler.stop:
        print("INTL_H_CAP_OR_FAILURE_HARD_STOP", flush=True)
        return 2
    if open_failures:
        print("EXPORT_FAILURES_PRESENT: systematic failure review required "
              "(quota failures: rerun with --purge-verified, then resume)",
              flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
