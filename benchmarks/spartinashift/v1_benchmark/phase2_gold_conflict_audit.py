#!/usr/bin/env python3
"""Phase II P2-A: GOLD spatial-conflict audit + new-candidate registry.

Inputs (all frozen, read-only):
  datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv  (3,319-cell pool)
  benchmarks/spartinashift/v0_2/v02_cell_panel.csv             (53-cell panel)
  benchmarks/spartinashift/v0_2/V0_2_FRESH_TEST_RESERVE.json   (24 sealed)
  benchmarks/spartinashift/v0_2/V0_2_GOLD_CANDIDATE_REGISTRY.json (30 old)
  v1_benchmark/tasks.py build_roles()                          (dev split)

Reserve cells: ONLY file-header metadata (none) is used — membership is
by cell_id from the frozen JSON; no Reserve label pixel is ever read.
Cell footprints are approximated as 10 km x 10 km boxes around the
frozen grid-cell centers (CNA10K grid kind).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tasks import build_roles  # noqa: E402

REPO = HERE.parents[2]
PHASE2 = HERE / "phase2"
POOL = REPO / "datasets/manifests/china_coastal_cells_v1_1_core_frozen.csv"
PANEL = REPO / "benchmarks/spartinashift/v0_2/v02_cell_panel.csv"
RESERVE = REPO / "benchmarks/spartinashift/v0_2/V0_2_FRESH_TEST_RESERVE.json"
OLDREG = REPO / "benchmarks/spartinashift/v0_2/V0_2_GOLD_CANDIDATE_REGISTRY.json"

CELL_M = 10_000  # CNA10K grid tile edge


def haversine(lon1, lat1, lon2, lat2):
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def box_dist(px, py, cx, cy):
    """Distance from point to axis-aligned box centered (px,py) with half
    edge 5 km (approx: degrees scaled by cos(lat) for lon)."""
    hx = CELL_M / 2 / (111_320 * math.cos(math.radians(py)))
    hy = CELL_M / 2 / 110_574
    dx = max(abs(cx - px) * 111_320 * math.cos(math.radians(py)) - CELL_M / 2, 0)
    dy = max(abs(cy - py) * 110_574 - CELL_M / 2, 0)
    # recompute properly: distance from point to box boundary
    ddx = max(abs(cx - px) - hx, 0) * 111_320 * math.cos(math.radians(py))
    ddy = max(abs(cy - py) - hy, 0) * 110_574
    _ = dx, dy
    return math.hypot(ddx, ddy)


def main() -> int:
    pool = {r["cell_id"]: r for r in csv.DictReader(open(POOL))}
    panel = {r["cell_id"]: r for r in csv.DictReader(open(PANEL))}
    reserve_ids = {m["cell_id"] for m in json.load(open(RESERVE))["members"]}
    oldreg = json.load(open(OLDREG))
    buffer_m = oldreg.get("edge_proximity_rule_m", 3000)
    roles = build_roles()
    role_of = {c: "train" for c in roles["cells"]["train"]}
    role_of.update({c: "validation" for c in roles["cells"]["validation"]})
    role_of.update({c: "test" for c in roles["cells"]["test"]})
    dev_ids = set(role_of)

    # sanity: panel cells present in pool
    missing = [c for c in panel if c not in pool]
    print(f"pool={len(pool)} panel={len(panel)} reserve={len(reserve_ids)} "
          f"panel-not-in-pool={missing}")

    centers = {cid: (float(r["center_lon"]), float(r["center_lat"]))
               for cid, r in pool.items()}

    # ---- 1. classify the 30 old candidates ----
    old_rows = []
    for c in oldreg["candidates"]:
        cid = c["cell_id"]
        lon, lat = c["center_lon"], c["center_lat"]
        if cid in reserve_ids:
            verdict, detail = "RESERVE_CONFLICT", \
                "candidate cell is a sealed Reserve member (cannot touch)"
        elif cid in dev_ids:
            verdict, detail = f"SPATIAL_OVERLAP ({role_of[cid]})", \
                "candidate cell IS a development-split cell"
        else:
            # nearest panel footprint (dev or reserve)
            best, bd = None, 1e18
            for pid in panel:
                px, py = centers[pid]
                d = box_dist(px, py, lon, lat)
                if d < bd:
                    best, bd = pid, d
            if bd <= buffer_m:
                tag = "RESERVE" if best in reserve_ids else \
                    (role_of.get(best) or "panel")
                verdict, detail = "BUFFER_OVERLAP", \
                    f"{bd:.0f} m from panel cell {best} ({tag}) <= buffer {buffer_m} m"
            else:
                verdict, detail = "NO_CONFLICT", \
                    f"{bd:.0f} m from nearest panel cell {best}"
        old_rows.append({
            "slot": "", "cell_id": cid, "province": c["province"],
            "center_lon": lon, "center_lat": lat,
            "candidate_types": "|".join(c["candidate_types"]),
            "conflict_verdict": verdict, "conflict_detail": detail,
            "in_old_registry": True, "status": "CONFLICTED"})

    # historical/source overlap: candidate cells that are dev cells with
    # label products or EO bytes already used in Phase I
    src_rows = []
    for r in old_rows:
        cid = r["cell_id"]
        p = panel.get(cid)
        used_labels = []
        if p:
            for k in ("geo15", "geo20", "cmsa20", "cmsa21", "cmssm20"):
                if p.get(k) == "True":
                    used_labels.append(k)
            if cid in dev_ids:
                r["source_overlap"] = \
                    f"EO bytes landed+used; label sources present: {used_labels or 'none'}"
            elif cid in reserve_ids:
                r["source_overlap"] = "RESERVE (existence only; values never read)"
            else:
                r["source_overlap"] = "panel cell, EO landed, not in dev split"
        else:
            r["source_overlap"] = "n/a (not in 53-cell panel)"
        src_rows.append(r)

    n_conflict = sum(1 for r in old_rows if r["conflict_verdict"] != "NO_CONFLICT")
    print(f"old candidates: {len(old_rows)}, conflicted: {n_conflict}")

    # ---- 2. new candidate selection ----
    # exclusion set = all 53 panel footprints (dev AND Reserve) + buffer
    excluded_cells = set(panel)  # both dev and Reserve footprints block
    cands = []
    for cid, r in pool.items():
        if cid in excluded_cells:
            continue
        if r["production_eligible"] != "True":
            continue
        if r.get("admin_class") == "WATER_NEAR_CHINA":
            continue  # weak background value, recorded limitation
        if r.get("island_class") not in ("", "NONE"):
            pass  # islands allowed (Spartina occurs on islands)
        lon, lat = float(r["center_lon"]), float(r["center_lat"])
        bd = min(box_dist(*centers[p], lon, lat) for p in panel)
        if bd <= buffer_m:
            continue
        intertidal = r.get("murray_intertidal_present_30km") == "1"
        frac = float(r["murray_intertidal_coarse_fraction_30km"] or 0)
        cands.append({"cell_id": cid, "center_lon": lon, "center_lat": lat,
                      "admin_class": r["admin_class"],
                      "murray_intertidal_30km": intertidal,
                      "murray_intertidal_fraction_30km": frac,
                      "dist_to_nearest_panel_footprint_m": round(bd)})

    # deterministic tiers + region spread (lat bands x coast side)
    tier_a = sorted([c for c in cands if c["murray_intertidal_30km"]],
                    key=lambda c: (-c["murray_intertidal_fraction_30km"],
                                   c["center_lat"], c["center_lon"]))
    tier_b = sorted([c for c in cands if not c["murray_intertidal_30km"]],
                    key=lambda c: (c["center_lat"], c["center_lon"]))
    # region spread: 5-degree lat bands, round-robin
    def band(c):
        return int(c["center_lat"] // 5)
    selected, used = [], {}
    for tier, quota in ((tier_a, 20), (tier_b, 10)):
        buckets = {}
        for c in tier:
            buckets.setdefault(band(c), []).append(c)
        order = sorted(buckets)
        i = 0
        while len([s for s in selected if s.get("_tier") == ("A" if tier is tier_a else "B")]) < quota and any(buckets[b] for b in order):
            b = order[i % len(order)]
            if buckets[b]:
                c = buckets[b].pop(0)
                c["_tier"] = "A" if tier is tier_a else "B"
                selected.append(c)
            i += 1
            if i > 10000:
                break
    for i, c in enumerate(selected, 1):
        c["slot"] = f"N2-{i}"
        c["status"] = "NEW_CANDIDATE_PENDING_EVIDENCE"
        c["candidate_type"] = "HABITAT_PRIOR_SITE" if c["_tier"] == "A" \
            else "BACKGROUND_PRIOR_SITE"
    n_a = sum(1 for c in selected if c["candidate_type"] == "HABITAT_PRIOR_SITE")
    print(f"new candidates: {len(selected)} (A={n_a}, B={len(selected)-n_a})")

    for c in selected:
        c.pop("_tier")

    # ---- 3. write outputs ----
    fields = ["slot", "cell_id", "province", "center_lon", "center_lat",
              "candidate_types", "conflict_verdict", "conflict_detail",
              "source_overlap", "in_old_registry", "status"]
    out_old = PHASE2 / "GOLD_SPATIAL_CONFLICT_ROWS.csv"
    with open(out_old, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(old_rows)
    nf = ["slot", "cell_id", "candidate_type", "center_lon", "center_lat",
          "admin_class", "murray_intertidal_30km",
          "murray_intertidal_fraction_30km",
          "dist_to_nearest_panel_footprint_m", "status"]
    out_new = PHASE2 / "GOLD_NEW_CANDIDATE_REGISTRY.csv"
    with open(out_new, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=nf)
        w.writeheader()
        w.writerows(selected)
    json.dump({"buffer_m": buffer_m,
               "old_conflicts": {v: sum(1 for r in old_rows
                                        if r["conflict_verdict"] == v)
                                 for v in sorted({r["conflict_verdict"]
                                                  for r in old_rows})},
               "n_new_candidates": len(selected),
               "new_candidate_lat_range": [min(c["center_lat"] for c in selected),
                                           max(c["center_lat"] for c in selected)],
               "min_dist_to_panel_footprint_m":
                   min(c["dist_to_nearest_panel_footprint_m"] for c in selected)},
              open(PHASE2 / "GOLD_AUDIT_SUMMARY.json", "w"), indent=1)
    print(f"wrote {out_old} and {out_new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
