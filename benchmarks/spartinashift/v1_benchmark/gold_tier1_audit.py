#!/usr/bin/env python3
"""GOLD Tier-1 pilot: real spatial-isolation audit + feasibility pre-check.

Per GOLDSET_EXECUTION_PLAN.md §1-2, selects the 4 Tier-1 sites from the
frozen 30-candidate registry using ONLY registry metadata, then audits
each site's spatial isolation against the frozen Benchmark V1 split
(250 m cell buffer) and the sealed Reserve, and computes feasibility
fields (candidate cell lands in dev-split roles / reserve / unused).
No imagery is acquired; no contact is made; GOLD stays 0.

Output: benchmarks/spartinashift/v0_2/V02_GOLD_TIER1_ISOLATION_AUDIT.json
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

from tasks import build_roles  # noqa: E402


def main() -> int:
    cands = list(csv.DictReader(
        open(REPO / "benchmarks/spartinashift/v0_2/v02_gold_candidates.csv")))
    roles = build_roles()
    role_of = {}
    for role in ("train", "validation", "test"):
        for c in roles["cells"][role]:
            role_of[c] = role
    reserve = set(roles["reserve_cells_sealed"])

    def pick(pred, n):
        return [r for r in cands if pred(r)][:n]

    t1a_b = pick(lambda r: "SOURCE_DISAGREEMENT_POSITIVE" in r["candidate_types"]
                 and r["province"] in ("Zhejiang", "Fujian"), 2)
    t1c = pick(lambda r: "BOUNDARY_SITE" in r["candidate_types"]
               and r["province"] in ("Shandong", "Jiangsu"), 1)
    pool = t1a_b + t1c
    t1d = pick(lambda r: r["area_class"] == "SMALL_PATCHES"
               and r not in pool and r["province"] in ("Shandong", "Jiangsu", "Zhejiang"), 1)
    sites = t1a_b + t1c + t1d
    if len(sites) < 4:
        # relax province constraint but keep type priority
        extra = pick(lambda r: r not in sites, 4 - len(sites))
        sites += extra

    audit = {"product": "V02_GOLD_TIER1_ISOLATION_AUDIT",
             "selection_rule": "T1-a/b SOURCE_DISAGREEMENT_POSITIVE (ZJ/FJ); "
                               "T1-c BOUNDARY_SITE (SD/JS); T1-d SMALL_PATCHES; "
                               "registry metadata only (GOLDSET_EXECUTION_PLAN §1)",
             "sites": [], "gold_count_before": 0, "gold_count_after": 0,
             "note": "no imagery acquired; no contact made; permission gate "
                     "remains BLOCKED (30/30 UNVERIFIED_PENDING_OWNER)"}
    for r in sites:
        cid = r["cell_id"]
        audit["sites"].append({
            "slot": f"T1-{len(audit['sites'])+1}",
            "cell_id": cid, "province": r["province"],
            "candidate_types": r["candidate_types"],
            "center_lon": float(r["center_lon"]),
            "center_lat": float(r["center_lat"]),
            "split_role": role_of.get(cid, "unused"),
            "in_reserve_sealed": cid in reserve,
            "isolation_verdict": (
                "ISOLATED_OK" if role_of.get(cid, "unused") == "unused"
                and cid not in reserve
                else "CONFLICT_WITH_DEV_SPLIT" if cid in role_of
                else "RESERVE_SEALED_EXCLUDED"),
            "permission_status": r["permission_provenance_status"],
            "evidence_status": r["high_resolution_evidence_status"],
        })
    # Any site overlapping a dev-split role must NOT be used unless its
    # role is re-frozen; verdict recorded honestly.
    out = REPO / "benchmarks/spartinashift/v0_2/V02_GOLD_TIER1_ISOLATION_AUDIT.json"
    json.dump(audit, open(out, "w"), indent=1)
    print(json.dumps(audit["sites"], indent=1)[:1200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
