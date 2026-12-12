#!/usr/bin/env python3
"""Phase V P2 -- build the EXPANDED SpartinaSet training queue
`work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json`.

Combined dev cohort = pilot83 dev units + Stage D dev_train 130 +
dev_val 27. The 26 stage_d_eval units are FROZEN confirmation-cohort
candidates (A4) and are EXPLICITLY EXCLUDED from the dev queue -- they are
listed separately (they carry derived label supports for the eventual
single-shot confirmation evaluation, never for model/threshold/
hyperparameter selection).

Pilot83 dev-unit exclusions (checked here, not assumed):
  * holdout 16 cells frozen seed 2026 (freeze_sha256 0a064242... --
    DATASET_SCALING_V2_HOLDOUT_FREEZE.json; 13 pilot + 3 panel members;
    the 13 pilot members are removed from P7),
  * P4_SEALED_RESERVE 24 cells (never opened; asserted P7 ∩ Reserve = ∅),
  * P3_PREVIOUSLY_EVALUATED_TEST / P5_GOLD_CANDIDATES / P1 / P2 panel
    cells are outside the P7 leg; Stage D vs P1/P2/P3/P5/P7 exact-cell
    overlaps were gated at A1 (asserted empty here).

Queue clusters: the SAME 2 km union-find ecological coupling as Registry V3
ecological_site_clusters (registry polygons EPSG:4326 -> EPSG:3857,
dwithin 2000 m), applied over the combined 227-cell dev cohort. Cells are
grid tiles, not sites; the cluster is the independent ecological unit.
Cross-batch coupling (grid-adjacent pilot83 / Stage D tiles) is merged --
the conservative, leakage-safe view. Coupling of any dev cluster to a
stage_d_eval cell is measured and reported honestly (never silently).

Label-support availability per unit comes from the frozen supports
artifacts (pilot83 v1 + Stage D v1); CM-SSM 2020 positives aggregate with
MAX over the two support windows per cell (never SUM), and geodata-1990
stays an era stratum excluded from modern-source summaries.

Outputs a self-checksumming JSON (repo-standard document_checksum; volatile
keys generated_utc / git_commit / document_checksum / checksum excluded).
Runs offline (CPU-only, no GPU, no GEE calls).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02.acquisition import document_checksum  # noqa: E402

DS = REPO_ROOT / "datasets/spartinaset"
PH2 = REPO_ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
STAGE_D = REPO_ROOT / "work/spartinaset/stage_d"

REGISTRY_V3 = DS / "SPARTINASET_REGISTRY_V3.json"
STAGE_D_MANIFEST = DS / "STAGE_D_ACQUISITION_MANIFEST.json"
POOL_MANIFEST = DS / "SPARTINASET_POOL_MANIFEST_V2.json"
REGISTRY_V2 = DS / "SPARTINASET_REGISTRY_V2.csv"
PILOT_PANEL = DS / "spartinaset_pilot83_cells.csv"
PILOT_SUPPORTS = DS / "spartinaset_pilot83_label_supports_v1.csv"
STAGED_SUPPORTS = DS / "spartinaset_staged_label_supports_v1.csv"
HOLDOUT_FREEZE = PH2 / "DATASET_SCALING_V2_HOLDOUT_FREEZE.json"
PILOT_INDEX = REPO_ROOT / ("work/spartinaset/pilot/export/"
                           "pilot83_export_index.json")
STAGE_D_INDEX = PH2 / "STAGE_D_EXPORT_INDEX.json"
OUT_JSON = STAGE_D / "derived/TRAINING_QUEUE_V3.json"

REGISTRY_V3_CHECKSUM_PREFIX = "e351270e"
HOLDOUT_FREEZE_SHA256_PREFIX = "0a064242"
STAGE_D_MANIFEST_CHECKSUM_PREFIX = "02f166d9"
#: same ecological coupling constant as Registry V3 ecological_site_clusters
CLUSTER_COUPLE_M = 2000.0
MODERN_SOURCES = ("cmsa-2017", "cmsa-2018", "cmsa-2019", "cmsa-2020",
                  "cmsa-2021", "cmssm-2020", "geodata-2015", "geodata-2020")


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


def _availability_frame(supports_csv: Path) -> pd.DataFrame:
    df = pd.read_csv(supports_csv)
    df["_overlap"] = df["source_window_overlap"].map(_flag)
    df["_pos_parts"] = df["positive_parts"].map(_count)
    df["_gz_parts"] = df["gridcode0_parts"].map(_count)
    df["_defining"] = [
        bool(ovl) if fam == "GEODATA" else bool(pos or gz)
        for fam, ovl, pos, gz in zip(df["family"], df["_overlap"],
                                     df["_pos_parts"], df["_gz_parts"],
                                     strict=True)]
    df["_modern"] = df["source"].isin(MODERN_SOURCES)
    rows = []
    for cid, grp in df.groupby("cell_id", sort=True):
        modern = grp[grp["_modern"]]
        defining = sorted(modern[modern["_defining"]]
                          ["source"].unique().tolist())
        cmssm = grp[grp["source"] == "cmssm-2020"]
        geodata = {s: bool(grp.loc[grp["source"] == s, "_overlap"].iloc[0])
                   for s in ("geodata-2015", "geodata-2020")}
        rows.append({
            "cell_id": cid,
            "usable_modern_source": bool(defining),
            "defining_modern_sources": defining,
            "cmssm2020_positive_km2_max_dual_window": round(
                float(cmssm["positive_area_km2"].max()), 6),
            "geodata2015_source_window_overlap": geodata["geodata-2015"],
            "geodata2020_source_window_overlap": geodata["geodata-2020"],
            "cmsa2020_defining": bool(
                grp.loc[grp["source"] == "cmsa-2020", "_defining"].iloc[0]),
        })
    return pd.DataFrame(rows).set_index("cell_id")


def _products_by_cell(index_json: Path) -> tuple[
        dict[str, list[dict[str, object]]], dict[str, object]]:
    ix = json.loads(index_json.read_text("utf-8"))
    products = ix.get("landed_products") or ix.get("products")
    if not products:
        raise SystemExit(f"no product list in {index_json.name}")
    out: dict[str, list[dict[str, object]]] = {}
    for p in products:
        out.setdefault(p["cell_id"], []).append({
            "product_id": p["product_id"],
            "sensor": p["sensor"],
            "year": p.get("year"),
            "tertile": p.get("tertile"),
            "n_bytes": p.get("n_bytes"),
            "qa_gate_pass": bool(p.get("qa_gate_pass", False)),
        })
    for v in out.values():
        v.sort(key=lambda r: (r["sensor"], r["tertile"]))
    return out, ix


def main() -> None:
    # ---- frozen inputs (checksums asserted, never trusted from prose) --
    reg3 = json.loads(REGISTRY_V3.read_text("utf-8"))
    dc3 = document_checksum(reg3)
    if not dc3.startswith(REGISTRY_V3_CHECKSUM_PREFIX):
        raise SystemExit(f"Registry V3 checksum drift: {dc3[:8]} != "
                         f"{REGISTRY_V3_CHECKSUM_PREFIX}")
    sdm = json.loads(STAGE_D_MANIFEST.read_text("utf-8"))
    if not sdm["document_checksum"].startswith(
            STAGE_D_MANIFEST_CHECKSUM_PREFIX):
        raise SystemExit("Stage D manifest checksum drift")
    holdout_doc = json.loads(HOLDOUT_FREEZE.read_text("utf-8"))
    if not holdout_doc["freeze_sha256"].startswith(
            HOLDOUT_FREEZE_SHA256_PREFIX):
        raise SystemExit("holdout freeze checksum drift")
    pools = json.loads(POOL_MANIFEST.read_text("utf-8"))["pools"]

    holdout = set(holdout_doc["holdout_cells"])
    P7 = set(pools["P7_PILOT83_LANDED"])
    pilot_dev = sorted(P7 - holdout)
    if len(pilot_dev) != 70:
        raise SystemExit(f"expected 70 pilot83 dev units, got {len(pilot_dev)}")
    for pk in ("P4_SEALED_RESERVE", "P3_PREVIOUSLY_EVALUATED_TEST",
               "P5_GOLD_CANDIDATES", "P1_DEV_TRAINING", "P2_DEV_VALIDATION"):
        overlap = P7 & set(pools[pk])
        if overlap:
            raise SystemExit(f"P7 unexpectedly overlaps {pk}: {sorted(overlap)}")

    reg3_units = {u["cell_id"]: u for u in reg3["units"]}
    stage_d_dev = sorted(c for c, u in reg3_units.items()
                         if u["dev_eval_role"] in ("dev_train", "dev_val"))
    stage_d_eval = sorted(c for c, u in reg3_units.items()
                          if u["dev_eval_role"] == "stage_d_eval")
    if len(stage_d_dev) != 157 or len(stage_d_eval) != 26:
        raise SystemExit(f"role partition drift: dev={len(stage_d_dev)} "
                         f"eval={len(stage_d_eval)}")
    if set(stage_d_dev) & set(stage_d_eval):
        raise SystemExit("dev/eval overlap")
    if set(stage_d_dev) & P7 or set(stage_d_eval) & P7:
        raise SystemExit("Stage D units overlap P7 (A1 gate expected empty)")
    if set(stage_d_dev + stage_d_eval) & holdout:
        raise SystemExit("Stage D units overlap the frozen holdout 16")
    for pk in ("P1_DEV_TRAINING", "P2_DEV_VALIDATION",
               "P3_PREVIOUSLY_EVALUATED_TEST", "P4_SEALED_RESERVE",
               "P5_GOLD_CANDIDATES"):
        overlap = set(reg3_units) & set(pools[pk])
        if overlap:
            raise SystemExit(f"Stage D units overlap {pk}: {sorted(overlap)}")

    dev_cells = pilot_dev + stage_d_dev
    if len(dev_cells) != 227 or len(set(dev_cells)) != 227:
        raise SystemExit(f"combined dev cohort expected 227 unique units, "
                         f"got {len(dev_cells)}")

    # ---- products ------------------------------------------------------
    pilot_products, pilot_ix = _products_by_cell(PILOT_INDEX)
    staged_products, staged_ix = _products_by_cell(STAGE_D_INDEX)

    # ---- label-support availability ------------------------------------
    pilot_avail = _availability_frame(PILOT_SUPPORTS)
    staged_avail = _availability_frame(STAGED_SUPPORTS)
    pilot_panel = pd.read_csv(PILOT_PANEL).set_index("cell_id")

    # ---- queue clusters: same 2 km union-find coupling as Registry V3 ---
    reg = pd.read_csv(REGISTRY_V2)
    reg_geo = gpd.GeoSeries.from_wkt(
        reg.set_index("spatial_id")["geometry_wkt_epsg4326"], crs="EPSG:4326")
    missing = [c for c in dev_cells + stage_d_eval if c not in reg_geo.index]
    if missing:
        raise SystemExit(f"cells missing from frozen registry V2 geometry: "
                         f"{missing[:5]}")
    geo_m = reg_geo.loc[dev_cells].to_crs("EPSG:3857")
    parent = {c: c for c in dev_cells}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pairs = geo_m.sindex.query(geo_m.geometry, predicate="dwithin",
                               distance=CLUSTER_COUPLE_M)
    for i, j in zip(*pairs):
        a, b = find(dev_cells[int(i)]), find(dev_cells[int(j)])
        if a != b:
            parent[max(a, b)] = min(a, b)
    cluster_of = {c: find(c) for c in dev_cells}
    queue_clusters: dict[str, list[str]] = {}
    for c, k in cluster_of.items():
        queue_clusters.setdefault(k, []).append(c)
    queue_cluster_ids = {
        cid: f"TQ3-{k.removeprefix('CNA10K-')}"
        for cid, k in cluster_of.items()}

    # ---- honest cross-cohort coupling check (dev clusters vs eval) ------
    eval_geo_m = reg_geo.loc[stage_d_eval].to_crs("EPSG:3857")
    dev_union = geo_m.union_all()
    eval_coupling = {}
    for cid in stage_d_eval:
        d_km = round(float(eval_geo_m[cid].distance(dev_union)) / 1000.0, 4)
        eval_coupling[cid] = {
            "min_distance_km_to_dev_cohort_union": d_km,
            "ecological_coupling_2km": d_km <= CLUSTER_COUPLE_M / 1000.0,
        }

    # ---- per-unit queue rows --------------------------------------------
    units = []
    for leg, cids in (("pilot83_dev", pilot_dev),
                      ("stage_d_dev", stage_d_dev)):
        for cid in cids:
            if leg == "pilot83_dev":
                province = str(pilot_panel.loc[cid, "region_province"])
                segment = str(pilot_panel.loc[cid, "coastal_segment"])
                registry_cluster_id = None
            else:
                u = reg3_units[cid]
                province = u["province"]
                segment = u["coastal_segment"]
                registry_cluster_id = u["ecological_site_cluster_id"]
            avail = (pilot_avail.loc[cid] if leg == "pilot83_dev"
                     else staged_avail.loc[cid])
            products = (pilot_products.get(cid, []) if leg == "pilot83_dev"
                        else staged_products.get(cid, []))
            sensors: dict[str, int] = {}
            for p in products:
                sensors[p["sensor"]] = sensors.get(p["sensor"], 0) + 1
            units.append({
                "cell_id": cid,
                "cohort_leg": leg,
                "dev_role": ("pilot83_dev"
                             if leg == "pilot83_dev"
                             else reg3_units[cid]["dev_eval_role"]),
                "province": province,
                "coastal_segment": segment,
                "queue_cluster_id": queue_cluster_ids[cid],
                "registry_cluster_id": registry_cluster_id,
                "products": products,
                "sensor_product_counts": dict(sorted(sensors.items())),
                "n_products": len(products),
                "label_support_availability": {
                    "usable_modern_source": bool(avail["usable_modern_source"]),
                    "defining_modern_sources":
                        list(avail["defining_modern_sources"]),
                    "cmssm2020_positive_km2_max_dual_window": float(
                        avail["cmssm2020_positive_km2_max_dual_window"]),
                },
            })
    for cid in stage_d_eval:  # listed separately -- NEVER in the dev queue
        u = reg3_units[cid]
        avail = staged_avail.loc[cid]
        products = staged_products.get(cid, [])
        sensors: dict[str, int] = {}
        for p in products:
            sensors[p["sensor"]] = sensors.get(p["sensor"], 0) + 1
        units.append({
            "cell_id": cid,
            "cohort_leg": "stage_d_eval_EXCLUDED_FROM_DEV",
            "dev_role": "stage_d_eval",
            "province": u["province"],
            "coastal_segment": u["coastal_segment"],
            "queue_cluster_id": None,
            "registry_cluster_id": u["ecological_site_cluster_id"],
            "products": products,
            "sensor_product_counts": dict(sorted(sensors.items())),
            "n_products": len(products),
            "label_support_availability": {
                "usable_modern_source": bool(avail["usable_modern_source"]),
                "defining_modern_sources":
                    list(avail["defining_modern_sources"]),
                "cmssm2020_positive_km2_max_dual_window": float(
                    avail["cmssm2020_positive_km2_max_dual_window"]),
            },
            "eval_coupling_to_dev": eval_coupling[cid],
        })

    dev_units = [u for u in units if u["cohort_leg"] != "stage_d_eval_EXCLUDED_FROM_DEV"]
    eval_units = [u for u in units
                  if u["cohort_leg"] == "stage_d_eval_EXCLUDED_FROM_DEV"]

    # ---- cohort summary --------------------------------------------------
    all_supports = pd.concat([
        pd.read_csv(PILOT_SUPPORTS).assign(leg="pilot83_dev"),
        pd.read_csv(STAGED_SUPPORTS).assign(leg="stage_d"),
    ])
    dev_ids = set(u["cell_id"] for u in dev_units)
    dev_sup = all_supports[all_supports["cell_id"].isin(dev_ids)]
    modern = dev_sup[dev_sup["source"].isin(MODERN_SOURCES)]
    positive_km2_by_source = {}
    for source, grp in modern.groupby("source", sort=True):
        if source == "cmssm-2020":
            area = float(grp.groupby("cell_id")["positive_area_km2"]
                         .max().sum())  # dual-window MAX per cell
        else:
            area = float(grp["positive_area_km2"].sum())
        positive_km2_by_source[source] = round(area, 4)
    era = dev_sup[dev_sup["source"].isin(("geodata-1990", "geodata-2000"))]
    positive_km2_by_source_era_stratum = {
        source: round(float(grp["positive_area_km2"].sum()), 4)
        for source, grp in era.groupby("source", sort=True)}

    sensor_counts: dict[str, int] = {}
    for u in dev_units:
        for s, n in u["sensor_product_counts"].items():
            sensor_counts[s] = sensor_counts.get(s, 0) + n
    dev_bytes = sum(p["n_bytes"] or 0 for u in dev_units for p in u["products"])

    cluster_sizes = sorted((len(m) for m in queue_clusters.values()),
                           reverse=True)
    summary = {
        "n_units": len(dev_units),
        "n_cells": len({u["cell_id"] for u in dev_units}),
        "n_independent_ecological_site_clusters": len(queue_clusters),
        "cluster_size_distribution": {
            str(size): cluster_sizes.count(size)
            for size in sorted(set(cluster_sizes))},
        "units_with_usable_modern_source": int(sum(
            1 for u in dev_units
            if u["label_support_availability"]["usable_modern_source"])),
        "units_without_usable_modern_source": [u["cell_id"] for u in dev_units
                                               if not u[
             "label_support_availability"]["usable_modern_source"]],
        "positive_support_km2_by_source_modern": positive_km2_by_source,
        "positive_support_km2_by_source_era_stratum_excluded_from_modern":
            positive_km2_by_source_era_stratum,
        "cmssm2020_positive_km2_total_max_dual_window":
            positive_km2_by_source["cmssm-2020"],
        "per_sensor_product_counts": dict(sorted(sensor_counts.items())),
        "n_products_dev_cohort": sum(
            u["n_products"] for u in dev_units),
        "landed_bytes_dev_cohort": int(dev_bytes),
        "by_cohort_leg": {
            leg: {
                "n_units": sum(1 for u in dev_units
                               if u["cohort_leg"] == leg),
                "n_products": sum(u["n_products"] for u in dev_units
                                  if u["cohort_leg"] == leg),
            } for leg in ("pilot83_dev", "stage_d_dev")},
    }

    manifest = {
        "product": "SPARTINASET_TRAINING_QUEUE_V3",
        "generated_utc": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit(),
        "status": ("Phase V P2 expanded training queue -- Stage D label "
                   "supports v1 derived; dev cohort expanded; stage_d_eval "
                   "26 units FROZEN EXCLUDED (confirmation cohort, never "
                   "model selection); no training executed by this build"),
        "scope": {
            "queue": "dev cohort only (pilot83_dev 70 + stage_d_dev 157)",
            "stage_d_eval": ("26 units listed separately, EXCLUDED from the "
                             "dev queue; labels derived for single-shot "
                             "confirmation evaluation only"),
            "cells_are_not_sites": ("per-unit rows are GRID CELLS; the "
                                    "independent ecological unit is the "
                                    "queue cluster (2 km coupling)"),
        },
        "input_provenance": {
            "registry_v3": {"path": str(REGISTRY_V3.relative_to(REPO_ROOT)),
                            "document_checksum": dc3,
                            "status": reg3["status"]},
            "stage_d_manifest": {
                "path": str(STAGE_D_MANIFEST.relative_to(REPO_ROOT)),
                "document_checksum": sdm["document_checksum"]},
            "pool_manifest_v2": {
                "path": str(POOL_MANIFEST.relative_to(REPO_ROOT)),
                "sha256": _sha256(POOL_MANIFEST)},
            "holdout_freeze": {
                "path": str(HOLDOUT_FREEZE.relative_to(REPO_ROOT)),
                "freeze_sha256": holdout_doc["freeze_sha256"]},
            "pilot83_label_supports": {
                "path": str(PILOT_SUPPORTS.relative_to(REPO_ROOT)),
                "sha256": _sha256(PILOT_SUPPORTS)},
            "staged_label_supports": {
                "path": str(STAGED_SUPPORTS.relative_to(REPO_ROOT)),
                "sha256": _sha256(STAGED_SUPPORTS)},
            "pilot83_export_index": {
                "path": str(PILOT_INDEX.relative_to(REPO_ROOT)),
                "n_products": pilot_ix["n_landed"],
                "sha256": _sha256(PILOT_INDEX)},
            "stage_d_export_index": {
                "path": str(STAGE_D_INDEX.relative_to(REPO_ROOT)),
                "n_products": staged_ix["n_products_landed"],
                "sha256": _sha256(STAGE_D_INDEX)},
        },
        "cohort_definition": {
            "pilot83_dev_units": {
                "n": len(pilot_dev),
                "rule": ("P7_PILOT83_LANDED (83) minus the 13 pilot members "
                         "of the frozen holdout 16 (freeze_sha256 0a064242); "
                         "P7 has zero overlap with Reserve/P3/P5/P1/P2 "
                         "(asserted); Registry V2 development_eligibility "
                         "= YES for all 83 P7 cells"),
            },
            "stage_d_dev_units": {
                "n": len(stage_d_dev),
                "rule": ("Registry V3 dev_train 130 + dev_val 27 "
                         "(cluster-disjoint roles frozen at A4)"),
            },
            "excluded_stage_d_eval_units": {
                "n": len(stage_d_eval),
                "rule": ("frozen confirmation cohort (A4 2026-12-07); "
                         "single-shot confirmation only; any reuse as a "
                         "dev tuning signal voids the cohort"),
            },
        },
        "queue_cluster_construction": {
            "rule": ("same 2 km union-find ecological coupling as Registry "
                     "V3 ecological_site_clusters (registry V2 polygons "
                     "EPSG:4326 -> EPSG:3857, dwithin 2000 m), applied over "
                     "the combined 227-cell dev cohort; cross-batch "
                     "coupling between grid-adjacent pilot83 / Stage D "
                     "tiles is merged (conservative independence view)"),
            "n_clusters": len(queue_clusters),
            "registry_cluster_ids_retained": ("Registry V3 "
                                              "ecological_site_cluster_id "
                                              "kept per Stage D unit for "
                                              "traceability"),
        },
        "label_support_semantics_note": (
            "supports are SILVER product occupancy summaries ("
            "PILOT_LABEL_ADAPTER_V1), never ground truth; no verified "
            "negatives (GEODATA in-window background = WEAK, CMSA "
            "gridcode-0 = UNKNOWN, positive-only products never assign "
            "PURE_NEGATIVE); CM-SSM 2020 EXTERNAL_REFERENCE_ONLY -- "
            "training usage is decided downstream; geodata-1990/2000 are "
            "era strata excluded from modern-source summaries; CM-SSM "
            "dual windows aggregate with per-cell MAX, never SUM"),
        "summary": summary,
        "exclusion_ledger": {
            "holdout_16_frozen": {
                "freeze_sha256": holdout_doc["freeze_sha256"],
                "cells": sorted(holdout),
                "note": ("13 pilot members removed from the P7 leg; the 3 "
                         "panel members are P1 cells outside this queue")},
            "p4_sealed_reserve": {
                "n": len(pools["P4_SEALED_RESERVE"]),
                "note": "sealed, never opened or listed here"},
            "p3_previously_evaluated_test": {
                "n": len(pools["P3_PREVIOUSLY_EVALUATED_TEST"]),
                "cells": sorted(pools["P3_PREVIOUSLY_EVALUATED_TEST"])},
            "p5_gold_candidates": {
                "n": len(pools["P5_GOLD_CANDIDATES"]),
                "note": "awaiting gold adjudication; not in this queue"},
            "p1_p2_panel_leg": {
                "n": len(pools["P1_DEV_TRAINING"])
                     + len(pools["P2_DEV_VALIDATION"]),
                "note": ("legacy v0.2 panel leg outside the pilot83+StageD "
                         "queue scope of this task; holdout panel members "
                         "remain frozen")},
            "p6_unlabeled_pretrain_pool": {
                "n": len(pools["P6_UNLABELED_PRETRAIN_POOL"]),
                "note": ("all 183 Stage D units are also P6 members; "
                         "P6 is self-supervised-only, no conflict")},
        },
        "stage_d_eval_excluded": {
            "n_units": len(eval_units),
            "units": eval_units,
            "ecological_coupling_to_dev": {
                "rule": ("min distance from each eval cell to the dev "
                         "cohort union; coupling <= 2 km is reported, "
                         "never silently dropped"),
                "n_units_with_2km_coupling": int(sum(
                    1 for v in eval_coupling.values()
                    if v["ecological_coupling_2km"])),
                "per_unit": eval_coupling,
            },
        },
    }
    manifest["dev_queue"] = dev_units
    manifest["document_checksum"] = document_checksum(manifest)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False,
                                   default=str), encoding="utf-8")
    reloaded = json.loads(OUT_JSON.read_text("utf-8"))
    assert reloaded["document_checksum"] == document_checksum(reloaded), \
        "TRAINING_QUEUE_V3.json failed self-verification"
    print(json.dumps({"out": str(OUT_JSON), **summary,
                      "stage_d_eval_excluded": len(eval_units),
                      "document_checksum": manifest["document_checksum"]},
                     indent=2, default=str))


if __name__ == "__main__":
    main()
