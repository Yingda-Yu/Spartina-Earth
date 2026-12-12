#!/usr/bin/env python3
"""Phase V P2 -- Registry V3 Stage D label-support companion.

SPARTINASET_REGISTRY_V3.json is A4_FROZEN (document_checksum e351270e...).
Its per-unit `label_raster_supports` field records "NOT_YET_DERIVED at A4"
and its builder (build_spartinaset_registry_v3.py) does not read any Stage
D supports file, so regeneration with supports is NOT designed for it.
Per the frozen-checksum policy this companion file -- never the frozen
registry -- carries the post-derivation status:

  * frozen Registry V3 is referenced byte-frozen (checksum asserted),
  * the derived Stage D supports artifacts are registered with checksums,
  * every Stage D unit's label_raster_supports status is updated to
    DERIVED with per-unit availability (usable modern source, defining
    sources, CM-SSM dual-window MAX positives, era-stratum flags),
  * no values are fabricated for units without a usable modern source.

Self-checksumming via the repo-standard document_checksum (volatile keys
generated_utc / git_commit / document_checksum / checksum excluded).
Runs offline (CPU-only).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02.acquisition import document_checksum  # noqa: E402

DS = REPO_ROOT / "datasets/spartinaset"
REGISTRY_V3 = DS / "SPARTINASET_REGISTRY_V3.json"
STAGED_SUPPORTS_JSON = DS / "spartinaset_staged_label_supports_v1.json"
STAGED_SUPPORTS_CSV = DS / "spartinaset_staged_label_supports_v1.csv"
STAGED_PANEL_CSV = DS / "spartinaset_staged_cells.csv"
OUT_JSON = DS / "SPARTINASET_REGISTRY_V3_LABEL_SUPPORT_COMPANION.json"

REGISTRY_V3_CHECKSUM_PREFIX = "e351270e"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, check=True).stdout.strip()
    except Exception:
        return "UNKNOWN"


def main() -> None:
    reg3 = json.loads(REGISTRY_V3.read_text("utf-8"))
    dc3 = document_checksum(reg3)
    if not dc3.startswith(REGISTRY_V3_CHECKSUM_PREFIX):
        raise SystemExit(f"Registry V3 checksum drift: {dc3[:8]}")
    sup = json.loads(STAGED_SUPPORTS_JSON.read_text("utf-8"))
    if sup.get("product") != "spartinaset_staged_label_supports_v1":
        raise SystemExit("unexpected staged supports product id")
    sdm_cs = sup["checksums"]["supports_csv_sha256"]
    if sdm_cs != _sha256(STAGED_SUPPORTS_CSV):
        raise SystemExit("staged supports CSV checksum drift")

    not_yet = {u["cell_id"]: u["label_raster_supports"]
               for u in reg3["units"]}
    bad = {c: v for c, v in not_yet.items()
           if not str(v).startswith("NOT_YET_DERIVED")}
    if bad:
        raise SystemExit(f"registry units without NOT_YET_DERIVED marker: "
                         f"{list(bad)[:3]}")

    per_unit = []
    for row in sup["unit_label_availability"]:
        per_unit.append({
            "cell_id": row["cell_id"],
            "dev_eval_role": row["dev_eval_role"],
            "label_raster_supports": (
                "DERIVED post-A4 (spartinaset_staged_label_supports_v1; "
                "frozen Registry V3 byte-frozen with NOT_YET_DERIVED "
                "marker; this companion carries the update)"),
            "usable_modern_source": row["usable_modern_source"],
            "defining_modern_sources": row["defining_modern_sources"],
            "cmssm2020_positive_km2_max_dual_window":
                row["cmssm2020_positive_km2_max_dual_window"],
            "geodata2015_source_window_overlap":
                row["geodata2015_source_window_overlap"],
            "geodata2020_source_window_overlap":
                row["geodata2020_source_window_overlap"],
            "cmsa2020_defining": row["cmsa2020_defining"],
        })

    manifest = {
        "product": "SPARTINASET_REGISTRY_V3_LABEL_SUPPORT_COMPANION",
        "generated_utc": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit(),
        "status": ("Registry V3 remains A4_FROZEN and byte-frozen; this "
                   "companion is the designated place for the Stage D "
                   "label-support status update (regeneration of the "
                   "frozen registry is not designed for supports inputs)"),
        "frozen_registry_reference": {
            "path": str(REGISTRY_V3.relative_to(REPO_ROOT)),
            "document_checksum": dc3,
            "frozen_marker": reg3["status"],
            "per_unit_field_before": "NOT_YET_DERIVED at A4 -- Stage D "
                                     "per-unit multi-source label supports "
                                     "are a later task; semantics per "
                                     "label_support_semantics",
        },
        "label_supports_derivation": {
            "supports_csv": {
                "path": str(STAGED_SUPPORTS_CSV.relative_to(REPO_ROOT)),
                "sha256": sdm_cs},
            "supports_json": {
                "path": str(STAGED_SUPPORTS_JSON.relative_to(REPO_ROOT)),
                "document_checksum":
                    sup["document_checksum"]},
            "panel_csv": {
                "path": str(STAGED_PANEL_CSV.relative_to(REPO_ROOT)),
                "sha256": _sha256(STAGED_PANEL_CSV)},
            "builder_scripts": [
                "scripts/data/spartinaset/build_stage_d_label_supports.py",
                "scripts/data/spartinaset/merge_stage_d_label_shards.py"],
            "adapter_version": sup["adapter_version"],
            "grid_alignment": ("cell-local covering_grid on densified cell "
                               "UTM bounds -- identical to the Stage D EO "
                               "export grid"),
            "n_rows": sup["n_rows"],
            "n_cells": sup["n_cells"],
            "roles": sup["stage_d_summary"]["roles"],
            "units_with_usable_modern_source":
                sup["stage_d_summary"]["units_with_usable_modern_source"],
            "units_without_usable_modern_source":
                sup["stage_d_summary"]["units_without_usable_modern_source"],
            "usable_modern_source_rule": sup["usable_modern_source_rule"],
            "cmssm_dual_window_rule": sup["cmssm_dual_window_rule"],
            "era_stratum_rule": sup["era_stratum_rule"],
            "cmssm2020_positive_km2_total_max_dual_window":
                sup["stage_d_summary"][
                    "cmssm2020_positive_km2_total_max_dual_window"],
        },
        "per_unit_label_raster_supports": per_unit,
    }
    manifest["document_checksum"] = document_checksum(manifest)
    OUT_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False,
                                   default=str), encoding="utf-8")
    reloaded = json.loads(OUT_JSON.read_text("utf-8"))
    assert reloaded["document_checksum"] == document_checksum(reloaded), \
        "companion JSON failed self-verification"
    print(json.dumps({
        "out": str(OUT_JSON),
        "registry_v3_document_checksum": dc3,
        "n_units_updated": len(per_unit),
        "document_checksum": manifest["document_checksum"]}, indent=2))


if __name__ == "__main__":
    main()
