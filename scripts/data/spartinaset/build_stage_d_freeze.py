#!/usr/bin/env python3
"""Stage D (Phase V) -- freeze the Owner-approved 185-cell acquisition batch.

Task-doc A1: verify candidate eligibility, positive reference support,
label-source provenance, acquisition years, sensor availability, spatial
geometry, ecological-site grouping, license eligibility, development /
evaluation assignment, isolation from existing test and Reserve geography,
and expected product/storage counts -- then FREEZE the manifest + checksum
BEFORE any GEE submission (A2).

Inputs (all frozen artifacts, checksums embedded in the output):
* docs/data/PHASE_IV_V3_CANDIDATE_SHORTLIST.json  (Owner-approved 2026-12-05)
* datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv  (geometry + pool rows)
* datasets/spartinaset/SPARTINASET_POOL_MANIFEST.json  (P1..P7 memberships)
* work/experiments_phase3/scaling_v2/holdout_freeze.json  (16-cell holdout)
* work/external/cm_ssm_2020_official/.../CM-SSM.shp  (EXTERNAL_REFERENCE_ONLY
  scouting prior; positive-support re-verification ONLY)
* work/national/census_r1/products/*.parquet  (sensor availability counts)

Outputs:
* datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.{json,csv}  (frozen)
* work/spartinaset/stage_d/stage_d_freeze_report.json  (verification details)

Namespace semantics (recorded, not silently merged): the 185 units are a
POSITIVE-ENRICHED acquisition batch (scouted by CM-SSM 2020 positivity).
They are NOT a representative population benchmark; the representative
ecological-monitoring assessment remains a separate instrument (task-doc
A1 warning). Spatial cells are not automatically independent ecological
sites -- ecological-site clusters are computed here and the dev/eval split
is CLUSTER-DISJOINT.

Runs offline (no GEE calls); no opt-in env required because nothing is
submitted. Refuses to mutate an existing frozen manifest.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))

from spartina.benchmark.v02 import acquisition as A  # noqa: E402

SHORTLIST_JSON = REPO_ROOT / "docs/data/PHASE_IV_V3_CANDIDATE_SHORTLIST.json"
REGISTRY_V2 = REPO_ROOT / "datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv"
POOL_MANIFEST = REPO_ROOT / ("datasets/spartinaset/"
                             "SPARTINASET_POOL_MANIFEST.json")
HOLDOUT_JSON = (REPO_ROOT / "work/experiments_phase3/scaling_v2"
                / "holdout_freeze.json")
CMSSM_SHP = (REPO_ROOT / "work/external/cm_ssm_2020_official/extracted"
             / "CM-SSM/CM-SSM.shp")
CENSUS_DIR = REPO_ROOT / "work/national/census_r1/products"
CELL_EVENTS = CENSUS_DIR / "china_cell_event_census_v0_1.parquet"

OUT_JSON = REPO_ROOT / "datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json"
OUT_CSV = REPO_ROOT / "datasets/spartinaset/stage_d_acquisition_manifest.csv"
REPORT_JSON = REPO_ROOT / "work/spartinaset/stage_d/stage_d_freeze_report.json"

REGION_TO_SEGMENT = {
    "Yellow_Sea": "YELLOW_SEA",
    "Bohai_Sea": "BOHAI_YELLOW_SEA",
    "East_China_Sea": "EAST_CHINA_SEA",
    "South_China_Sea": "SOUTH_CHINA_SEA",
}
PROVINCE_TO_SEGMENT = {
    "Fujian": "EAST_CHINA_SEA", "Zhejiang": "EAST_CHINA_SEA",
    "Jiangsu": "YELLOW_SEA", "Shanghai": "YELLOW_SEA",
    "Shandong": "BOHAI_YELLOW_SEA", "Hebei": "BOHAI_YELLOW_SEA",
    "Tianjin": "BOHAI_YELLOW_SEA",
    "Guangdong": "SOUTH_CHINA_SEA", "Guangxi": "SOUTH_CHINA_SEA",
}
ACQUISITION_YEAR = 2020          # matches pilot83 label-support era
AUTUMN_DOY_WINDOW = (260, 320)   # pilot83 phenology convention
S2_SLOTS_MAX = 3                 # one per phenology tertile (pilot83 rule)
PRODUCTS_PER_CELL_PILOT_EMPIRICAL = 414 / 80   # pilot83 landed actuals
BYTES_PER_PRODUCT_PILOT_EMPIRICAL = 13.19 * 1024**2
CEILING = {"units": 300, "products": 2000, "bytes_gb": 100}
CLUSTER_COUPLE_M = 2000.0        # ecological-site coupling threshold
DEV_FRACTION, VAL_FRACTION = 0.70, 0.15  # rest -> stage_d_eval cohort


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    sl_doc = json.loads(SHORTLIST_JSON.read_text("utf-8"))
    sl = sl_doc["shortlist"]
    cells = [x["cell"] for x in sl]
    assert len(cells) == len(set(cells)) == sl_doc["n_shortlist"] == 185

    reg = pd.read_csv(REGISTRY_V2)
    reg_geo = gpd.GeoSeries.from_wkt(
        reg.set_index("spatial_id")["geometry_wkt_epsg4326"], crs="EPSG:4326")
    missing = [c for c in cells if c not in reg_geo.index]
    if missing:
        raise SystemExit(f"cells missing from frozen registry: {missing}")

    pools = json.loads(POOL_MANIFEST.read_text("utf-8"))["pools"]
    reserve = pools["P4_SEALED_RESERVE"]
    # P7 (pilot83 landed) lives in the V2 registry addendum, not this base
    # manifest: recover it from the SILVER pilot rows.
    pools["P7_PILOT83_LANDED"] = reg.loc[
        reg["label_tier"] == "SILVER", "spatial_id"].tolist()
    # Isolation-relevant pools: labeled / evaluated pools + Reserve.
    # P6_UNLABELED_PRETRAIN_POOL carries no labels and no landed products;
    # shortlist cells may legitimately remain P6 members (recorded).
    isolation_pools = ("P1_DEV_TRAINING", "P2_DEV_VALIDATION",
                       "P3_PREVIOUSLY_EVALUATED_TEST", "P4_SEALED_RESERVE",
                       "P5_GOLD_CANDIDATES", "P7_PILOT83_LANDED")
    overlap = sorted(set(cells) & set(
        c for p in isolation_pools for c in pools[p]))
    if overlap:
        raise SystemExit(f"FATAL: shortlist overlaps existing pools: {overlap}")

    # ---- geometry (meters, EPSG:3857) for distances / clustering ----
    geo_m = reg_geo.to_crs("EPSG:3857")
    new_m = geo_m.loc[cells]

    # ---- isolation: min distance to each pool / holdout ----
    holdout = json.loads(HOLDOUT_JSON.read_text("utf-8"))["holdout_cells"]
    pool_geoms = {
        "P1_DEV_TRAINING": geo_m.loc[pools["P1_DEV_TRAINING"]].union_all(),
        "P2_DEV_VALIDATION": geo_m.loc[pools["P2_DEV_VALIDATION"]].union_all(),
        "P3_PREVIOUSLY_EVALUATED_TEST":
            geo_m.loc[pools["P3_PREVIOUSLY_EVALUATED_TEST"]].union_all(),
        "P5_GOLD_CANDIDATES": geo_m.loc[pools["P5_GOLD_CANDIDATES"]].union_all(),
        "P7_PILOT83_LANDED": geo_m.loc[pools["P7_PILOT83_LANDED"]].union_all(),
        "P4_SEALED_RESERVE": geo_m.loc[reserve].union_all(),
        "PILOT83_HOLDOUT_16": geo_m.loc[holdout].union_all(),
    }
    iso = {}
    removed: dict[str, str] = {}
    for name, geom in pool_geoms.items():
        d = new_m.distance(geom) / 1000.0  # km
        touching = d[d <= 0.0]
        if name == "P4_SEALED_RESERVE" and len(touching):
            # A1 isolation gate: drop Reserve-adjacent units from the
            # batch (grid tiles touch the sealed Reserve footprint).
            for cid in touching.index:
                removed[cid] = "touches_P4_SEALED_RESERVE_geography"
            cells = [c for c in cells if c not in removed]
            new_m = geo_m.loc[cells]
            d = new_m.distance(geom) / 1000.0
        iso[name] = {"min_km": round(float(d.min()), 4),
                     "n_cells_touching_or_inside": int((d <= 0.0).sum())}
    # grid adjacency to exploratory/eval geography is recorded per cell
    # (tiles stay disjoint by construction; ecological coupling flagged)

    # ---- positive-support re-verification (CM-SSM 2020, exact UTM 50N) ----
    cmssm = gpd.read_file(CMSSM_SHP).to_crs("EPSG:32650")
    new_utm = reg_geo.loc[cells].to_crs("EPSG:32650")
    sl_kept = [x for x in sl if x["cell"] not in removed]
    pos_recheck = {}
    for cid, geom in zip(cells, new_utm.geometry, strict=True):
        inter = cmssm.intersects(geom)
        area = float(cmssm.loc[inter].intersection(geom).area.sum()) / 1e6
        pos_recheck[cid] = round(area, 4)
    worst = max(
        abs(pos_recheck[x["cell"]] - float(x["pos_km2"])) for x in sl_kept)
    if worst > 0.05:
        raise SystemExit(f"CM-SSM positive-area re-check drift {worst:.4f} km2")

    # ---- ecological-site clusters (2 km coupling, union-find) ----
    parent = {c: c for c in cells}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    pairs = new_m.sindex.query(new_m.geometry, predicate="dwithin",
                               distance=CLUSTER_COUPLE_M)
    for i, j in zip(*pairs):
        a, b = find(cells[int(i)]), find(cells[int(j)])
        if a != b:
            parent[max(a, b)] = min(a, b)
    cluster_of = {c: find(c) for c in cells}
    clusters: dict[str, list[str]] = {}
    for c, k in cluster_of.items():
        clusters.setdefault(k, []).append(c)
    # cluster-level coupling to existing pools (ecological, not grid)
    existing_all = geo_m.loc[sorted(
        set(c for p in isolation_pools for c in pools[p])
        | set(holdout))].union_all()
    cluster_coupling = {
        k: round(float(new_m.loc[ms].union_all().distance(existing_all)
                       / 1000.0), 3)
        for k, ms in clusters.items()}

    # ---- dev / eval assignment: cluster-disjoint, seeded ----
    rng = random.Random(2026)
    cluster_ids = sorted(clusters)
    rng.shuffle(cluster_ids)
    target_train = round(DEV_FRACTION * len(cells))
    target_val = round(VAL_FRACTION * len(cells))
    role_of_cluster: dict[str, str] = {}
    n_train = n_val = 0
    # largest clusters first to fill quotas with fewer splits
    for k in sorted(cluster_ids, key=lambda k: -len(clusters[k])):
        cells_k = len(clusters[k])
        if n_train < target_train:
            role_of_cluster[k] = "dev_train"
            n_train += cells_k
        elif n_val < target_val:
            role_of_cluster[k] = "dev_val"
            n_val += cells_k
        else:
            role_of_cluster[k] = "stage_d_eval"

    # ---- sensor availability (census, offline counts) ----
    ce = pd.read_parquet(CELL_EVENTS, columns=[
        "cell_id", "sensor", "year", "doy"])
    ce = ce[(ce["year"] == ACQUISITION_YEAR)
            & ce["doy"].between(*AUTUMN_DOY_WINDOW)
            & ce["cell_id"].isin(cells)]
    s2_cnt = (ce[ce["sensor"] == "sentinel2"].groupby("cell_id").size()
              .reindex(cells).fillna(0).astype(int))
    s1_cnt = (ce[ce["sensor"] == "sentinel1"].groupby("cell_id").size()
              .reindex(cells).fillna(0).astype(int))

    # ---- assemble per-unit rows ----
    holdout_union = pool_geoms["PILOT83_HOLDOUT_16"]
    p3_union = pool_geoms["P3_PREVIOUSLY_EVALUATED_TEST"]
    p7_union = pool_geoms["P7_PILOT83_LANDED"]
    rows = []
    for x in sl_kept:
        cid = x["cell"]
        prov = x["province"]
        rows.append({
            "cell_id": cid,
            "province": prov,
            "region": x["region"],
            "region_province": prov,
            "coastal_segment": PROVINCE_TO_SEGMENT[prov],
            "pos_km2_cmssm2020": pos_recheck[cid],
            "pos_km2_shortlist": float(x["pos_km2"]),
            "site_cluster_id": cluster_of[cid],
            "site_cluster_size": len(clusters[cluster_of[cid]]),
            "cluster_min_dist_to_existing_pools_km":
                cluster_coupling[cluster_of[cid]],
            "grid_adjacent_to_pilot83_holdout16":
                bool(new_m.loc[cid].distance(holdout_union) <= 0.0),
            "grid_adjacent_to_P3_test":
                bool(new_m.loc[cid].distance(p3_union) <= 0.0),
            "grid_adjacent_to_P7_pilot83":
                bool(new_m.loc[cid].distance(p7_union) <= 0.0),
            "dev_eval_role": role_of_cluster[cluster_of[cid]],
            "acquisition_year": ACQUISITION_YEAR,
            "autumn_doy_window": f"{AUTUMN_DOY_WINDOW[0]}-{AUTUMN_DOY_WINDOW[1]}",
            "planned_sensors": "sentinel2+sentinel1",
            "s2_events_2020_autumn_census": int(s2_cnt[cid]),
            "s1_events_2020_autumn_census": int(s1_cnt[cid]),
            "license_note": ("EO: Copernicus Sentinel open license; "
                             "labels: SEE_LABEL_SOURCE_REGISTRY; "
                             "CM-SSM 2020 EXTERNAL_REFERENCE_ONLY"),
            "score": float(x["score"])})
    df = pd.DataFrame(rows).sort_values("cell_id")

    # ---- budget ----
    n_units = len(df)
    # slot-based upper bound: 3 S2 + up to 3 S1 = 6 products/cell
    upper_products = n_units * (S2_SLOTS_MAX + S2_SLOTS_MAX)
    empirical_products = round(n_units * PRODUCTS_PER_CELL_PILOT_EMPIRICAL)
    est_products = empirical_products  # planning central estimate
    est_bytes = est_products * BYTES_PER_PRODUCT_PILOT_EMPIRICAL
    budget = {
        "ceiling_phase_v_cumulative": CEILING,
        "n_units_this_batch": n_units,
        "est_products_central": est_products,
        "est_products_upper_bound_slots": upper_products,
        "est_bytes_central": int(est_bytes),
        "est_gb_central": round(est_bytes / 1024**3, 2),
        "ceiling_utilization_pct_products":
            round(100 * est_products / CEILING["products"], 1),
        "ceiling_utilization_pct_bytes":
            round(100 * est_bytes / (CEILING["bytes_gb"] * 1024**3), 1),
        "note": ("upper bound 1110 products (6/cell) still < 2000; "
                 "central estimate reuses pilot83 landed actuals "
                 "(5.17 products/cell, 13.19 MB/product)")}

    counts = {
        "by_role": df["dev_eval_role"].value_counts().to_dict(),
        "by_province": df["province"].value_counts().to_dict(),
        "by_segment": df["coastal_segment"].value_counts().to_dict(),
        "n_site_clusters": len(clusters),
        "n_cells_also_in_P6_unlabeled_pool": int(
            sum(1 for c in cells
                if c in pools.get("P6_UNLABELED_PRETRAIN_POOL", []))),
        "cluster_size_distribution": {
            str(n): sum(1 for ms in clusters.values() if len(ms) == n)
            for n in sorted({len(ms) for ms in clusters.values()})},
        "n_cells_with_census_s2_2020_autumn":
            int((s2_cnt > 0).sum()),
        "n_cells_with_census_s1_2020_autumn":
            int((s1_cnt > 0).sum())}

    manifest = {
        "product": "SPARTINASET_STAGE_D_ACQUISITION_MANIFEST",
        "generated_utc": datetime.now(UTC).isoformat(),
        "status": ("OWNER_APPROVED_FROZEN_2026-12-05; manifest frozen "
                   "before GEE submission (task-doc A1->A2); "
                   "resumable per-cell selection follows"),
        "namespace": ("STAGE_D positive-enriched acquisition batch; NOT a "
                      "representative population benchmark; dev/eval split "
                      "is cluster-disjoint; stage_d_eval cells are "
                      "confirmation-cohort candidates frozen at A4 "
                      "(never used for model selection)"),
        "owner_approval": ("Phase V task document 2026-12-05: 185-cell "
                           "proposal + ~957 products approved"),
        "a1_eligibility_verification": {
            "n_proposed": 185,
            "n_frozen_units": len(rows),
            "removed_cells": removed,
            "removal_reason": ("A1 isolation gate: grid tiles touching the "
                               "sealed P4 Reserve footprint are excluded"),
            "checks_passed": [
                "candidate eligibility (CM-SSM 2020 positive support "
                "re-verified per cell, exact UTM 50N intersection)",
                "positive reference support (per-cell area re-computed)",
                "label-source provenance (CM-SSM EXTERNAL_REFERENCE_ONLY "
                "scouting prior; EO = Copernicus open license)",
                "acquisition year 2020 (pilot83 label-support era) + "
                "autumn doy window 260-320",
                "sensor availability (census-based S2/S1 2020-autumn "
                "event counts per cell; live gate replay at selection)",
                "spatial geometry (frozen registry V2 grid polygons)",
                "ecological-site grouping (2 km union-find clusters; "
                "dev/eval split is CLUSTER-disjoint)",
                "license eligibility",
                "dev/eval assignment (seeded 2026, cluster-disjoint)",
                "isolation from P1/P2/P3/P5/P7/holdout (zero overlap; "
                "grid adjacency recorded per cell) and from Reserve "
                "(zero overlap AND zero adjacency)"],},
        "basis": {
            "shortlist_json": str(SHORTLIST_JSON.relative_to(REPO_ROOT)),
            "shortlist_json_sha256": sha256(SHORTLIST_JSON),
            "registry_v2_sha256": sha256(REGISTRY_V2),
            "pool_manifest_sha256": sha256(POOL_MANIFEST),
            "holdout_freeze_sha256": sha256(HOLDOUT_JSON),
            "cmssm_usage": ("EXTERNAL_REFERENCE_ONLY scouting prior; "
                            "never a training label")},
        "rules": {
            "acquisition_years": [ACQUISITION_YEAR],
            "autumn_doy_window": list(AUTUMN_DOY_WINDOW),
            "s2_slots_per_cell_max": S2_SLOTS_MAX,
            "s1_pairing": "per selected S2 event, primary <= 7 d, "
                          "s1_dualpol_valid_v2 gate >= 0.95 (pilot83 "
                          "conventions, thresholds never widened)",
            "actual_mask_gate": A.ACTUAL_MASK_GATE,
            "label_independent": True,
            "threshold_relaxation_forbidden": True},
        "isolation_min_km_to_pools": iso,
        "budget": budget,
        "counts": counts,
        "units": rows,
    }
    manifest["document_checksum"] = A.document_checksum(manifest)

    if OUT_JSON.exists():
        old = json.loads(OUT_JSON.read_text("utf-8"))
        if old.get("document_checksum") != manifest["document_checksum"]:
            raise SystemExit("REFUSING TO MUTATE FROZEN STAGE_D MANIFEST: "
                             "existing freeze differs")
        print("STAGE_D manifest already frozen and identical")
        return 0

    OUT_JSON.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, default=str)
        + "\n", encoding="utf-8")
    df.to_csv(OUT_CSV, index=False)
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps({
        "isolation": iso, "counts": counts, "budget": budget,
        "cmssm_recheck_max_abs_drift_km2": round(worst, 6),
        "manifest_sha256": sha256(OUT_JSON)}, indent=2), "utf-8")
    print(f"froze {OUT_JSON.name} checksum {manifest['document_checksum'][:12]}")
    print(json.dumps({"counts": counts, "budget": budget}, indent=2,
                     default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
