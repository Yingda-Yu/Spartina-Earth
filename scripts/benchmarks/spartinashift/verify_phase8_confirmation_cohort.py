#!/usr/bin/env python3
"""Phase VIII - V7 independent confirmation cohort verification (metadata only).

Verifies that the PROPOSED_FROZEN V7 confirmation cohort
(benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_PROPOSED.json)
is machine-checkably disjoint from EVERY protected set:

  1. 227-unit development queue      (work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json)
  2. 26-unit stage_d_eval cohort     (registry V3 / queue stage_d_eval_excluded; consumed
                                     or awaiting its one gated one-shot run - DEAD for any
                                     other use either way)
  3. 16-cell exploratory holdout     (work/experiments_phase3/scaling_v2/holdout_freeze.json)
     + 1 exploratory val cell
  4. 24-cell sealed P4 Reserve       (BENCHMARK_V1_RESERVE_CELLS.txt)
  5. P5 GOLD candidate pool (30)     (pool manifest; superset of the 15 promoted GOLD
                                     annotation-queue sites, which are asserted individually)
  6. P1/P2 legacy panel dev pools    (pool manifest)
  7. P3 previously-evaluated test    (pool manifest)
  8. 2 A1-removed tiles touching     (registry V3 unit_funnel)
     the Reserve footprint

Checks performed (all metadata-only; no raster is opened, no label is read):
  A. artifact integrity (sha256 pinned below) + input metadata checksums
  B. protected-set re-derivation from authoritative sources + size match
  C. ID-level disjointness cohort x each protected set
  D. >= 2,000 m geometric separation from every protected cell (EPSG:3857 polygon
     distance - the same conservative cross-batch coupling rule used to build
     TRAINING_QUEUE_V3 queue clusters)
  E. full re-derivation of the cohort from recorded metadata (universe -> positive
     filter -> <=2 km drop -> union-find clusters -> deterministic capped selection,
     seed 20261209) and byte-equality of membership, clusters, tertile cuts
  F. cohort structure: 16 clusters, <= 2 units per cluster
  G. P6 overlap report + pretraining-exclusion rule reminder

Usage: python scripts/benchmarks/spartinashift/verify_phase8_confirmation_cohort.py
Exit 0 = PASS, exit 1 = FAIL.
"""

import csv
import hashlib
import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict

import numpy as np
from pyproj import Transformer
from shapely import wkt
from shapely.ops import transform as shp_transform
from shapely.strtree import STRtree

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

ARTIFACT_REL = "benchmarks/spartinashift/v1_benchmark/phase2/V7_CONFIRMATION_COHORT_PROPOSED.json"
EXPECTED_ARTIFACT_SHA256 = "2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d"
SEED = 20261209
COUPLING_M = 2000.0  # same 2 km union-find ecological coupling as TRAINING_QUEUE_V3

P_V1 = "datasets/spartinaset/SPARTINASET_CANDIDATE_REGISTRY.csv"
P_V2 = "datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv"
P_POOLS = "datasets/spartinaset/SPARTINASET_POOL_MANIFEST_V2.json"
P_QUEUE = "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
P_HOLD = "work/experiments_phase3/scaling_v2/holdout_freeze.json"
P_REG3 = "datasets/spartinaset/SPARTINASET_REGISTRY_V3.json"
P_RESERVE = "benchmarks/spartinashift/v1_benchmark/BENCHMARK_V1_RESERVE_CELLS.txt"
P_N2 = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_NEW_CANDIDATE_REGISTRY.csv"
P_GOLDPROG = "benchmarks/spartinashift/v1_benchmark/phase2/GOLD_ANNOTATION_PROGRESS.csv"

SEG = {
    "South_China_Sea": "SOUTH_CHINA_SEA",
    "East_China_Sea": "EAST_CHINA_SEA",
    "Yellow_Sea": "YELLOW_SEA",
    "Bohai_Sea": "BOHAI_YELLOW_SEA",
}

FAILS = []


def check(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {name}" + (f" :: {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def sha256(rel):
    with open(os.path.join(REPO, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    print(f"repo = {REPO}")
    print("METADATA-ONLY VERIFICATION: this script opens no raster and reads no label of any cohort.")

    # ---------- A. artifact integrity ----------
    art_sha = sha256(ARTIFACT_REL)
    check("A1 artifact sha256 pinned", art_sha == EXPECTED_ARTIFACT_SHA256,
          f"expected {EXPECTED_ARTIFACT_SHA256[:16]}..., got {art_sha[:16]}...")
    art = json.load(open(os.path.join(REPO, ARTIFACT_REL)))
    check("A2 artifact status PROPOSED_FROZEN", art["status"].startswith("PROPOSED_FROZEN"), art["status"][:60])

    for rel, recorded in art["input_checksums_sha256"].items():
        got = sha256(rel)
        check(f"A3 input checksum {os.path.basename(rel)}", got == recorded,
              "" if got == recorded else f"drift: {recorded[:12]}.. -> {got[:12]}..")

    q = json.load(open(os.path.join(REPO, P_QUEUE)))
    reg3 = json.load(open(os.path.join(REPO, P_REG3)))
    hold = json.load(open(os.path.join(REPO, P_HOLD)))
    check("A4 queue document_checksum matches artifact record",
          art["internal_document_checksums"]["TRAINING_QUEUE_V3.json"] == q["document_checksum"])
    check("A5 registry document_checksum matches artifact record",
          art["internal_document_checksums"]["SPARTINASET_REGISTRY_V3.json"] == reg3["document_checksum"])
    check("A6 holdout freeze_sha256 matches artifact record",
          art["internal_document_checksums"]["holdout_freeze.json"] == hold["freeze_sha256"])

    # ---------- B. protected-set re-derivation ----------
    pools = json.load(open(os.path.join(REPO, P_POOLS)))["pools"]
    v1 = {r["spatial_id"]: r for r in csv.DictReader(open(os.path.join(REPO, P_V1)))}
    v2 = {r["spatial_id"]: r for r in csv.DictReader(open(os.path.join(REPO, P_V2)))}
    reserve = [l.strip() for l in open(os.path.join(REPO, P_RESERVE)) if l.strip()]
    n2 = {r["slot"]: r["cell_id"] for r in csv.DictReader(open(os.path.join(REPO, P_N2)))}
    gold_slots = sorted(r["site_id"] for r in csv.DictReader(open(os.path.join(REPO, P_GOLDPROG))))
    a1_removed = sorted(reg3["unit_funnel"]["stages"][1]["removed_cells"].keys())

    protected = {
        "dev_queue_227": [u["cell_id"] for u in q["dev_queue"]],
        "stage_d_eval_26": [u["cell_id"] for u in q["stage_d_eval_excluded"]["units"]],
        "holdout_16": list(hold["holdout_cells"]),
        "holdout_val_1": list(hold["val_cells"]),
        "p4_sealed_reserve_24": reserve,
        "p5_gold_candidates_30": list(pools["P5_GOLD_CANDIDATES"]),
        "p1_dev_training_24": list(pools["P1_DEV_TRAINING"]),
        "p2_dev_validation_2": list(pools["P2_DEV_VALIDATION"]),
        "p3_previously_evaluated_3": list(pools["P3_PREVIOUSLY_EVALUATED_TEST"]),
        "a1_removed_reserve_geography_2": a1_removed,
    }
    for k, v in protected.items():
        check(f"B1 protected set size {k}", len(v) == art["protected_sets"][k]["n"],
              f"n={len(v)}")

    gold15 = [n2[s] for s in gold_slots]
    check("B2 15 promoted GOLD slots", len(gold_slots) == 15, ",".join(sorted(gold_slots)))
    check("B3 promoted GOLD cells are P5 members", all(c in set(protected["p5_gold_candidates_30"]) for c in gold15))
    check("B4 artifact gold_promoted_15_cells consistent",
          sorted(art["gold_promoted_15_cells"]) == sorted(gold15))
    check("B5 stage_d_eval registry role n=26",
          sum(1 for u in reg3["units"] if u["dev_eval_role"] == "stage_d_eval") == 26)
    check("B6 registry roles closed set",
          set(u["dev_eval_role"] for u in reg3["units"]) == {"stage_d_eval", "dev_train", "dev_val"})

    prot_union = sorted(set(sum(protected.values(), [])))
    check("B7 protected union size", len(prot_union) == art["universe_ledger"]["protected_union_n"],
          f"n={len(prot_union)}")

    # ---------- C. ID-level disjointness ----------
    units = art["cohort"]["units"]
    unit_ids = [u["cell_id"] for u in units]
    check("C0 cohort size recorded", len(units) == art["cohort"]["n_units"] == len(unit_ids) == len(set(unit_ids)))
    for k, v in protected.items():
        inter = sorted(set(unit_ids) & set(v))
        check(f"C1 cohort x {k} disjoint", not inter, f"overlap={inter}" if inter else "")
    inter = sorted(set(unit_ids) & set(gold15))
    check("C2 cohort x 15 promoted GOLD cells disjoint", not inter, f"overlap={inter}" if inter else "")
    check("C3 cohort cells present in V1 scouting registry", all(c in v1 for c in unit_ids))
    check("C4 cohort cells have V2 geometry", all(c in v2 for c in unit_ids))

    # ---------- D. geometric separation ----------
    tr = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)

    def proj(g):
        return shp_transform(lambda x, y, z=None: tr.transform(x, y), g)

    prot_geoms = [proj(wkt.loads(v2[c]["geometry_wkt_epsg4326"])) for c in prot_union]
    tree = STRtree(prot_geoms)
    worst = math.inf
    geom_ok = True
    dist_match = True
    for u in units:
        g = proj(wkt.loads(v2[u["cell_id"]]["geometry_wkt_epsg4326"]))
        dmin_km = min(g.distance(pg) for pg in prot_geoms) / 1000.0
        worst = min(worst, dmin_km)
        if dmin_km <= COUPLING_M / 1000.0:
            geom_ok = False
        if abs(round(dmin_km, 3) - u["min_distance_to_protected_km"]) > 1e-6:
            dist_match = False
    check("D1 every cohort cell > 2 km from every protected cell", geom_ok,
          f"min separation {worst:.3f} km")
    check("D2 recorded per-unit distances match recomputation", dist_match)
    # D3: the 26-unit design's isolation floor for reference (registry rule >= 9.867 km
    # recomputation floor used by GOLD independence audit); report only.
    print(f"[info] min cohort-to-protected separation = {worst:.3f} km "
          f"(26-unit cohort design floor for reference: >= 9.867 km)")

    # ---------- E. full re-derivation from recorded metadata ----------
    free_pos = [r for r in v1.values()
                if r["spatial_id"] not in set(prot_union) and r["any_reference_positive"] == "True"]
    kept = []
    for r in free_pos:
        g = proj(wkt.loads(v2[r["spatial_id"]]["geometry_wkt_epsg4326"]))
        near = False
        for i in tree.query(g.buffer(COUPLING_M)):
            if g.distance(prot_geoms[i]) <= COUPLING_M:
                near = True
                break
        if not near:
            kept.append(r)
    check("E1 universe ledger reproduction",
          len(free_pos) == art["universe_ledger"]["free_positive_scouted_cells"]
          and (len(free_pos) - len(kept)) == art["universe_ledger"]["dropped_within_2km_of_protected"]
          and len(kept) == art["universe_ledger"]["kept_cells"],
          f"free_pos={len(free_pos)} dropped={len(free_pos)-len(kept)} kept={len(kept)}")

    ids = [r["spatial_id"] for r in kept]
    geoms = {i: proj(wkt.loads(v2[i]["geometry_wkt_epsg4326"])) for i in ids}
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    tree2 = STRtree([geoms[i] for i in ids])
    tids = list(ids)
    for i in ids:
        g = geoms[i]
        for k in tree2.query(g.buffer(COUPLING_M)):
            o = tids[k]
            if o != i and g.distance(geoms[o]) <= COUPLING_M:
                union(i, o)
    cl = defaultdict(list)
    for i in ids:
        cl[find(i)].append(i)
    clusters = []
    for root, mem in cl.items():
        mem = sorted(mem)
        clusters.append({
            "members": mem,
            "province": sorted(set(v1[m]["province"] for m in mem)),
            "segment": sorted(set(SEG[v1[m]["ecological_region"]] for m in mem)),
            "pos_max": max(max(fnum(v1[m]["cmssm2020_pos_km2"]) or 0,
                               fnum(v1[m]["geodata2015_pos_km2"]) or 0) for m in mem),
        })
    clusters.sort(key=lambda c: (c["segment"][0], c["province"][0], min(c["members"])))
    check("E2 eligible cluster count reproduction",
          len(clusters) == art["universe_ledger"]["eligible_clusters"] == art["cohort"]["n_clusters"],
          f"n_clusters={len(clusters)}")

    rng = np.random.default_rng(SEED)
    red_units = []
    red_clusters = []
    for c in clusters:
        mem = sorted(c["members"])
        chosen = mem if len(mem) <= 2 else [mem[i] for i in sorted(
            rng.choice(len(mem), size=2, replace=False).tolist())]
        cid = min(mem)
        red_clusters.append({"cluster_id": cid, "n_eligible_cells": len(mem),
                             "eligible_cells": mem, "chosen_cells": chosen,
                             "provinces": c["province"], "coastal_segments": c["segment"]})
        for m in chosen:
            r = v1[m]
            red_units.append({
                "cell_id": m, "cluster_id": cid, "cluster_size_eligible": len(mem),
                "province": r["province"], "coastal_segment": SEG[r["ecological_region"]],
                "center_lon": float(r["center_lon"]), "center_lat": float(r["center_lat"]),
                "pos_km2_cmssm2020": fnum(r["cmssm2020_pos_km2"]),
                "pos_km2_geodata2015": fnum(r["geodata2015_pos_km2"]),
            })
    for u in red_units:
        u["scouting_pos_km2_max"] = max(u["pos_km2_cmssm2020"], u["pos_km2_geodata2015"])
    cuts = statistics.quantiles([u["scouting_pos_km2_max"] for u in red_units], n=3)
    for u in red_units:
        u["pos_tertile"] = 1 if u["scouting_pos_km2_max"] <= cuts[0] else (
            2 if u["scouting_pos_km2_max"] <= cuts[1] else 3)

    art_units_cmp = [{k: u[k] for k in ("cell_id", "cluster_id", "cluster_size_eligible",
                                        "province", "coastal_segment", "center_lon", "center_lat",
                                        "pos_km2_cmssm2020", "pos_km2_geodata2015",
                                        "scouting_pos_km2_max", "pos_tertile")} for u in units]
    check("E3 re-derived membership byte-equal to artifact", red_units == art_units_cmp,
          "" if red_units == art_units_cmp else "membership drift")
    check("E4 re-derived clusters byte-equal to artifact", red_clusters == art["cohort"]["clusters"])
    art_cuts = art["cohort"]["tertile_cuts_scouting_pos_km2_max"]
    check("E5 tertile cuts reproduction",
          all(math.isclose(a, b, rel_tol=1e-12) for a, b in zip(cuts, art_cuts)) and len(cuts) == len(art_cuts),
          f"cuts={cuts}")

    # ---------- F. cohort structure ----------
    per_cluster = Counter(u["cluster_id"] for u in units)
    check("F1 <= 2 units per ecological-site cluster", max(per_cluster.values()) <= 2,
          str(dict(per_cluster)))
    check("F2 16 independent clusters", len(per_cluster) == 16)
    seg_dist = dict(Counter(u["coastal_segment"] for u in units))
    prov_dist = dict(Counter(u["province"] for u in units))
    tert_dist = dict(Counter(u["pos_tertile"] for u in units))
    check("F3 segment distribution matches artifact", seg_dist == art["cohort"]["segments"])
    check("F4 province distribution matches artifact", prov_dist == art["cohort"]["provinces"])
    art_tert = {int(k): v for k, v in art["cohort"]["tertile_distribution"].items()}
    check("F5 tertile distribution matches artifact", tert_dist == art_tert,
          f"recomputed={tert_dist} artifact={art_tert}" if tert_dist != art_tert else "")

    # ---------- G. P6 overlap + guards ----------
    p6 = set(pools["P6_UNLABELED_PRETRAIN_POOL"])
    n_p6 = sum(1 for c in unit_ids if c in p6)
    print(f"[info] cohort cells that are P6_UNLABELED_PRETRAIN_POOL members: {n_p6}/{len(unit_ids)}")
    print("[info] PROTOCOL RULE: these cells must be removed from any V7 self-supervised "
          "pretraining pool BEFORE pretraining begins (unlabeled-EO leakage guard).")
    check("G1 P6 overlap matches artifact note expectation (25/25)", n_p6 == 25)
    landed = [c for c in unit_ids if v1[c]["sensor_availability"] != "UNKNOWN_UNTIL_ACQUISITION_PLANNING"]
    check("G2 no cohort unit has recorded landed sensor availability (acquisition required)", not landed,
          ",".join(landed) if landed else "all 25 = UNKNOWN_UNTIL_ACQUISITION_PLANNING")

    print()
    if FAILS:
        print(f"VERIFY FAIL ({len(FAILS)} failing checks): {FAILS}")
        sys.exit(1)
    print("VERIFY PASS: V7 confirmation cohort (25 units / 16 clusters) is disjoint from ALL "
          "protected sets at ID level and > 2 km at geometry level; membership reproduces "
          "byte-equal from recorded metadata; labels never read; no inference performed.")


if __name__ == "__main__":
    main()
