#!/usr/bin/env python3
"""Merge the 6 SpartinaSet pilot-83 label-support shards into the final
frozen artifact `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.{csv,json}`.

The per-shard builder (build_pilot_label_supports_v1.py via the thin
pilot-83 wrapper) has no cross-shard merge path, so this script:

  1. reads work/spartinaset/pilot/labels/shard{0..5}.{csv,json};
  2. verifies shard invariants: identical metadata blocks (product,
     adapter_version, policy, sources, bounds_rule, cell_assignment_rule,
     repair_tolerance), disjoint cell sets, union == the 83-cell pilot
     panel, identical column schema;
  3. concatenates rows into the final CSV;
  4. rebuilds the final JSON manifest (merged vector_repair, merged rows,
     recomputed checksums: panel_csv_sha256 over the committed panel and
     supports_csv_sha256 over the merged CSV).

Run only after all 6 shards have exited. Read-only on shard artifacts.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
WORK_DIR = REPO_ROOT / "work/spartinaset/pilot/labels"
PANEL_CSV = REPO_ROOT / "datasets/spartinaset/spartinaset_pilot83_cells.csv"
OUT_CSV = (REPO_ROOT / "datasets/spartinaset"
           / "spartinaset_pilot83_label_supports_v1.csv")
OUT_JSON = (REPO_ROOT / "datasets/spartinaset"
            / "spartinaset_pilot83_label_supports_v1.json")

META_KEYS = ("product", "adapter_version", "policy", "sources",
             "bounds_rule", "cell_assignment_rule",
             "repair_tolerance_max_area_change", "panel_manifest")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    shard_csvs = [WORK_DIR / f"shard{i}.csv" for i in range(6)]
    shard_jsons = [WORK_DIR / f"shard{i}.json" for i in range(6)]
    missing = [str(p) for p in shard_csvs + shard_jsons if not p.exists()]
    if missing:
        raise SystemExit(f"shard artifacts missing (all 6 must be done): "
                         f"{missing}")

    manifests = [json.loads(p.read_text("utf-8")) for p in shard_jsons]
    base = manifests[0]
    for i, m in enumerate(manifests[1:], start=1):
        for key in META_KEYS:
            if m.get(key) != base.get(key):
                raise SystemExit(f"shard{i} metadata mismatch on {key}")

    frames = [pd.read_csv(p) for p in shard_csvs]
    columns = list(frames[0].columns)
    for i, df in enumerate(frames[1:], start=1):
        if list(df.columns) != columns:
            raise SystemExit(f"shard{i} CSV column schema mismatch")

    merged = pd.concat(frames, ignore_index=True)
    dup = merged.duplicated(subset=["cell_id", "family", "year",
                                   "support_m"], keep=False)
    if dup.any():
        raise SystemExit(f"{int(dup.sum())} duplicate (cell, source, "
                         f"support) rows across shards")

    panel = pd.read_csv(PANEL_CSV)
    covered = set(merged["cell_id"].astype(str))
    expected = set(panel["cell_id"].astype(str))
    if covered != expected:
        raise SystemExit(f"cell coverage mismatch: missing="
                         f"{sorted(expected - covered)[:5]} extra="
                         f"{sorted(covered - expected)[:5]}")

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(OUT_CSV, index=False)

    vector_repair: dict[str, object] = {}
    for m in manifests:
        for key, val in m.get("vector_repair", {}).items():
            if key in vector_repair and vector_repair[key] != val:
                raise SystemExit(f"vector_repair disagreement on {key}")
            vector_repair[key] = val

    manifest = {
        # Shard manifests inherit builder defaults
        # (product=national_pilot19_label_supports_v1, issue=19,
        # event_plan=national_pilot_event_plan_v1.json) because the thin
        # pilot-83 wrapper only redirects panel/work/output paths. The
        # merged artifact carries pilot-83 provenance instead; label
        # building is EO-independent, so the national pilot event plan is
        # not part of its provenance chain.
        "product": "spartinaset_pilot83_label_supports_v1",
        "pilot_selection": ("SPARTINASET_PILOT83_ACQUISITION -- 83 pilot "
                            "cells from SPARTINASET_ACQUISITION_MANIFEST.json"
                            " (stage_c_pilot); shard manifests record the"
                            " builder-default national_pilot19 references"
                            " and are superseded here"),
        "adapter_version": base["adapter_version"],
        "generated_utc": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit(),
        "panel_manifest": PANEL_CSV.name,
        "policy": base["policy"],
        "sources": base["sources"],
        "vector_repair": vector_repair,
        "bounds_rule": base["bounds_rule"],
        "cell_assignment_rule": base["cell_assignment_rule"],
        "repair_tolerance_max_area_change":
            base["repair_tolerance_max_area_change"],
        "n_rows": len(merged),
        "n_cells": int(merged.cell_id.nunique()),
        "shards": {
            f"shard{i}": {"cells": m["n_cells"], "rows": m["n_rows"],
                          "json_sha256": _sha256(shard_jsons[i])}
            for i, m in enumerate(manifests)},
        "rows": merged.to_dict(orient="records"),
        "checksums": {
            "panel_csv_sha256": _sha256(PANEL_CSV),
            "supports_csv_sha256": _sha256(OUT_CSV),
        },
    }
    OUT_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False,
                                   default=str), encoding="utf-8")
    grouped = merged.groupby(
        ["family", "year", "support_m"]).positive_area_km2.sum().round(3)
    print(json.dumps({
        "rows": len(merged),
        "cells": int(merged.cell_id.nunique()),
        "positive_area_km2_by_source": {
            f"{family}_{year}_{support_m}m": area
            for (family, year, support_m), area in grouped.items()},
        "unknown_pixels": int(merged.n_unknown.sum()),
        "out_csv_sha256": manifest["checksums"]["supports_csv_sha256"]},
        indent=2, default=str))


def _git_commit() -> str:
    import subprocess
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, check=True).stdout.strip()
    except Exception:
        return "UNKNOWN"


if __name__ == "__main__":
    sys.exit(main())
