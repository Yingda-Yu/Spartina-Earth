#!/usr/bin/env python3
"""Merge the Stage D label-support shards into the frozen artifact
`datasets/spartinaset/spartinaset_staged_label_supports_v1.{csv,json}`.

Same pattern as merge_pilot83_label_shards.py:

  1. reads work/spartinaset/stage_d/labels/shard*.{csv,json};
  2. verifies shard invariants: identical metadata blocks (product,
     adapter_version, policy, sources, bounds_rule, cell_assignment_rule,
     repair_tolerance), disjoint cell sets, union == the 183-cell Stage D
     panel, identical column schema;
  3. concatenates rows into the final CSV;
  4. rebuilds the final JSON manifest (merged vector_repair, merged rows,
     recomputed checksums: panel_csv_sha256 over the committed panel and
     supports_csv_sha256 over the merged CSV) and adds the Stage D summary
     blocks: role partition, per-source support summary in the Registry V3
     `valid_positive_support` row shape, honest derivation coverage
     (units with / without a usable modern source), CM-SSM dual-window MAX
     rule, geodata-1990 era-stratum exclusion;
  5. self-checksums via the repo-standard document_checksum
     (volatile keys generated_utc / git_commit / document_checksum /
     checksum excluded).

The shard manifests inherit builder defaults
(product=national_pilot19_label_supports_v1, issue=19,
event_plan=national_pilot_event_plan_v1.json) because the thin Stage D
wrapper only redirects panel/work/output paths; the merged artifact carries
Stage D provenance instead; label building is EO-independent, so the
national pilot event plan is not part of its provenance chain.

geodata-1990 (1990-era snapshot) rows are derived and retained verbatim
but are flagged ERA_STRATUM and excluded from every modern-source summary
(same stratum rule as LABEL_DISAGREEMENT_DECOMPOSITION_V1.json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02.acquisition import document_checksum  # noqa: E402

WORK_DIR = REPO_ROOT / "work/spartinaset/stage_d/labels"
PANEL_CSV = REPO_ROOT / "datasets/spartinaset/spartinaset_staged_cells.csv"
STAGE_D_MANIFEST = (REPO_ROOT / "datasets/spartinaset"
                    / "STAGE_D_ACQUISITION_MANIFEST.json")
OUT_CSV = (REPO_ROOT / "datasets/spartinaset"
           / "spartinaset_staged_label_supports_v1.csv")
OUT_JSON = (REPO_ROOT / "datasets/spartinaset"
            / "spartinaset_staged_label_supports_v1.json")

META_KEYS = ("product", "adapter_version", "policy", "sources",
             "bounds_rule", "cell_assignment_rule",
             "repair_tolerance_max_area_change", "panel_manifest")

MODERN_SOURCES = ("cmsa-2017", "cmsa-2018", "cmsa-2019", "cmsa-2020",
                  "cmsa-2021", "cmssm-2020", "geodata-2015", "geodata-2020")
ERA_SOURCES = ("geodata-1990", "geodata-2000")

USABLE_MODERN_SOURCE_RULE = (
    "a modern source (year >= 2015: cmsa-2017..2021, cmssm-2020, "
    "geodata-2015, geodata-2020) is DEFINING for a unit when its support "
    "row provides in-domain information beyond UNKNOWN: BINARY_RASTER "
    "sources (GEODATA) when source_window_overlap is true (in-window "
    "pixels carry WEAK-negative/positive semantics); POSITIVE_POLYGONS "
    "sources (CMSA, CM-SSM) when positive_parts > 0 or gridcode0_parts "
    "> 0 (mapped features intersect the cell). A unit has a usable "
    "modern source when at least one modern source is DEFINING. Units "
    "without one keep manifest scouting positives only; no values are "
    "fabricated")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, check=True).stdout.strip()
    except Exception:
        return "UNKNOWN"


def _flag(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return str(value).strip().lower() == "true"


def _count(value: object) -> int:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0
    if isinstance(value, str):
        value = value.strip()
        if value == "" or value.lower() == "none":
            return 0
        return int(float(value))
    return int(value)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", default=str(WORK_DIR))
    args = parser.parse_args()
    work_dir = Path(args.work_dir)

    shard_csvs = sorted(work_dir.glob("shard*.csv"))
    shard_jsons = sorted(work_dir.glob("shard*.json"))
    if not shard_csvs or len(shard_csvs) != len(shard_jsons):
        raise SystemExit(f"shard artifacts missing/mismatched: "
                         f"csv={len(shard_csvs)} json={len(shard_jsons)}")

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
    rows_per_cell = merged.groupby("cell_id").size().unique()
    if len(rows_per_cell) != 1 or rows_per_cell[0] != 11:
        raise SystemExit(f"expected 11 support rows per cell "
                         f"(10 sources, CM-SSM dual windows), got "
                         f"{rows_per_cell.tolist()}")

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(OUT_CSV, index=False)

    vector_repair: dict[str, object] = {}
    for m in manifests:
        for key, val in m.get("vector_repair", {}).items():
            if key in vector_repair and vector_repair[key] != val:
                raise SystemExit(f"vector_repair disagreement on {key}")
            vector_repair[key] = val

    # ---- Stage D summary blocks ------------------------------------
    sdm = json.loads(STAGE_D_MANIFEST.read_text("utf-8"))
    unit_meta = {u["cell_id"]: u for u in sdm["units"]}
    if set(unit_meta) != covered:
        raise SystemExit("panel cells disagree with Stage D manifest units")

    merged["_overlap"] = merged["source_window_overlap"].map(_flag)
    merged["_pos_parts"] = merged["positive_parts"].map(_count)
    merged["_gz_parts"] = merged["gridcode0_parts"].map(_count)
    merged["_defining"] = [
        bool(ovl) if fam == "GEODATA" else bool(pos or gz)
        for fam, ovl, pos, gz in zip(merged["family"], merged["_overlap"],
                                     merged["_pos_parts"], merged["_gz_parts"],
                                     strict=True)]
    merged["_modern"] = merged["source"].isin(MODERN_SOURCES)

    unit_availability = []
    units_without_modern: list[str] = []
    for cid, grp in merged.groupby("cell_id", sort=True):
        modern = grp[grp["_modern"]]
        defining = modern[modern["_defining"]]
        usable = sorted(defining["source"].unique().tolist())
        if not usable:
            units_without_modern.append(cid)
        cmssm = grp[grp["source"] == "cmssm-2020"]
        u = unit_meta[cid]
        unit_availability.append({
            "cell_id": cid,
            "dev_eval_role": u["dev_eval_role"],
            "ecological_site_cluster_id": u["site_cluster_id"],
            "usable_modern_source": bool(usable),
            "defining_modern_sources": usable,
            "cmssm2020_positive_km2_max_dual_window":
                round(float(cmssm["positive_area_km2"].max()), 6),
            "cmssm2020_positive_km2_in_cell_max_dual_window":
                round(float(cmssm["positive_area_km2_in_cell"].max()), 6),
            "geodata2015_source_window_overlap": bool(
                grp.loc[grp["source"] == "geodata-2015", "_overlap"].iloc[0]),
            "geodata2020_source_window_overlap": bool(
                grp.loc[grp["source"] == "geodata-2020", "_overlap"].iloc[0]),
            "cmsa2020_defining": bool(
                grp.loc[grp["source"] == "cmsa-2020", "_defining"].iloc[0]),
        })

    roles = dict(sorted(pd.Series(
        [u["dev_eval_role"] for u in unit_availability]
    ).value_counts().items()))

    def _per_source_rows(sub: pd.DataFrame) -> list[dict[str, object]]:
        out = []
        for (source, support_m), grp in sub.groupby(
                ["source", "support_m"], sort=True):
            px_area = float(support_m) ** 2
            out.append({
                "source": source,
                "support_m": int(support_m),
                "n_units": int(grp["cell_id"].nunique()),
                "positive_area_km2":
                    round(float(grp["positive_area_km2"].sum()), 4),
                "n_pure_positive_px": int(grp["n_pure_positive"].sum()),
                "n_mixed_px": int(grp["n_mixed"].sum()),
                "n_pure_negative_px": int(grp["n_pure_negative"].sum()),
                "n_unknown_px": int(grp["n_unknown"].sum()),
                "unknown_area_km2": round(
                    float(grp["n_unknown"].sum() * px_area / 1e6), 4),
                "pixel_area_m2": px_area,
            })
        return out

    stage_d_per_source = _per_source_rows(merged[merged["_modern"]])
    for row in stage_d_per_source:
        row["semantics"] = ("Stage D SILVER product occupancy supports "
                            "(PILOT_LABEL_ADAPTER_V1); WEAK/background and "
                            "UNKNOWN semantics per Registry V3 "
                            "label_support_semantics")
    era_per_source = _per_source_rows(merged[merged["source"].isin(
        ERA_SOURCES)])
    for row in era_per_source:
        row["semantics"] = ("ERA_STRATUM (pre-2015 snapshot; excluded from "
                            "every modern-source summary; GEODATA in-window "
                            "background is a WEAK negative only)")

    role_headline = {}
    for role in ("dev_train", "dev_val", "stage_d_eval"):
        cids = {v["cell_id"] for v in unit_availability
                if v["dev_eval_role"] == role}
        sub = merged[merged["cell_id"].isin(cids) & merged["_modern"]]
        role_headline[role] = {
            "n_units": len(cids),
            "cmssm2020_positive_km2_max_dual_window": round(
                float(sub[sub["source"] == "cmssm-2020"]
                      .groupby("cell_id")["positive_area_km2"].max().sum()),
                4),
            "cmsa2020_positive_km2": round(
                float(sub[sub["source"] == "cmsa-2020"]
                      ["positive_area_km2"].sum()), 4),
            "geodata2015_positive_km2": round(
                float(sub[sub["source"] == "geodata-2015"]
                      ["positive_area_km2"].sum()), 4),
            "geodata2020_positive_km2": round(
                float(sub[sub["source"] == "geodata-2020"]
                      ["positive_area_km2"].sum()), 4),
        }

    manifest = {
        "product": "spartinaset_staged_label_supports_v1",
        "stage_d_selection": (
            "STAGE_D_ACQUISITION_MANIFEST.json (02f166d9...) 183 frozen "
            "units -- dev_train 130 / dev_val 27 / stage_d_eval 26; all "
            "three roles derived (stage_d_eval = frozen confirmation-cohort "
            "candidates needing labels for single-shot confirmation "
            "evaluation, never used for model/threshold/hyperparameter "
            "selection); shard manifests record the builder-default "
            "national_pilot19 references and are superseded here; label "
            "building is EO-independent, so the national pilot event plan "
            "is not part of its provenance chain"),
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
        "usable_modern_source_rule": USABLE_MODERN_SOURCE_RULE,
        "cmssm_dual_window_rule": (
            "CM-SSM 2020 ships two support-window rows per cell (10 m, "
            "30 m, same polygons); per-cell CM-SSM positives aggregate "
            "with MAX over the two windows -- never SUM -- consistent "
            "with LABEL_DISAGREEMENT_DECOMPOSITION_V1.json semantics"),
        "era_stratum_rule": (
            "geodata-1990 (and geodata-2000) rows are retained verbatim "
            "but flagged ERA_STRATUM and excluded from modern-source "
            "summaries (pre-2015 era-outlier strata)"),
        "n_rows": len(merged),
        "n_cells": int(merged.cell_id.nunique()),
        "stage_d_summary": {
            "roles": roles,
            "units_with_usable_modern_source": int(
                len(unit_availability) - len(units_without_modern)),
            "units_without_usable_modern_source": units_without_modern,
            "cmssm2020_positive_km2_total_max_dual_window": round(
                float(merged[merged["source"] == "cmssm-2020"]
                      .groupby("cell_id")["positive_area_km2"].max().sum()),
                4),
            "by_role_headline_km2": role_headline,
            "no_fabrication_note": (
                "every support row is computed from the audited local "
                "source archives read-only; units without a usable modern "
                "source are listed, never backfilled"),
        },
        "stage_d_per_source": stage_d_per_source,
        "era_stratum_per_source": era_per_source,
        "unit_label_availability": unit_availability,
        "shards": {
            p.stem: {"cells": m["n_cells"], "rows": m["n_rows"],
                     "json_sha256": _sha256(p)}
            for p, m in zip(shard_jsons, manifests, strict=True)},
        "rows": merged.drop(columns=["_overlap", "_pos_parts", "_gz_parts",
                                     "_defining", "_modern"]).to_dict(
            orient="records"),
        "checksums": {
            "panel_csv_sha256": _sha256(PANEL_CSV),
            "supports_csv_sha256": _sha256(OUT_CSV),
        },
    }
    manifest["document_checksum"] = document_checksum(manifest)
    OUT_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False,
                                   default=str), encoding="utf-8")
    reloaded = json.loads(OUT_JSON.read_text("utf-8"))
    assert reloaded["document_checksum"] == document_checksum(reloaded), \
        "staged supports JSON failed self-verification"

    grouped = merged.groupby(
        ["family", "year", "support_m"]).positive_area_km2.sum().round(3)
    print(json.dumps({
        "rows": len(merged),
        "cells": int(merged.cell_id.nunique()),
        "roles": roles,
        "units_with_usable_modern_source": int(
            len(unit_availability) - len(units_without_modern)),
        "units_without_usable_modern_source": units_without_modern,
        "positive_area_km2_by_source": {
            f"{family}_{year}_{support_m}m": area
            for (family, year, support_m), area in grouped.items()},
        "unknown_pixels": int(merged.n_unknown.sum()),
        "out_csv_sha256": manifest["checksums"]["supports_csv_sha256"],
        "document_checksum": manifest["document_checksum"]},
        indent=2, default=str))


if __name__ == "__main__":
    sys.exit(main())
