#!/usr/bin/env python3
"""Phase IX C1: temporal support registry V2.

Joins the recovered observation-time extension to the dev queue / holdout
freeze and records what is actually known about temporal supervision.

CRITICAL DISTINCTION: multiple same-year EO observations are NOT multiple
label times.  The training reference is the 2020-vintage multi-source
CMSA/A4 construct; 2021/2024/2025 observations have no matched species-label
time in this pipeline.  This script reads METADATA ONLY (no rasters/labels).

Outputs:
  TEMPORAL_SUPPORT_REGISTRY_V2.csv  one row per cell-year with EO support,
                                   date spans, offsets and label-validity class
  TEMPORAL_SUPPORT_SUMMARY_V2.json aggregate counts + feasibility verdict
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
PROV = P2 / "TEMPORAL_PROVENANCE_EXTENSION_V1.csv"
QUEUE = REPO / "work/spartinaset/stage_d/derived/TRAINING_QUEUE_V3.json"
HOLDOUT = REPO / "work/experiments_phase3/scaling_v2/holdout_freeze.json"
OUT_CSV = P2 / "TEMPORAL_SUPPORT_REGISTRY_V2.csv"
OUT_JSON = REPO / "work/experiments_phase3/phase9/TEMPORAL_SUPPORT_SUMMARY_V2.json"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    prov = list(csv.DictReader(open(PROV)))
    queue = json.load(open(QUEUE))["dev_queue"]
    qmeta = {u["cell_id"]: u for u in queue}
    freeze = json.load(open(HOLDOUT))
    holdout = set(freeze["holdout_cells"])
    val = set(freeze.get("val_cells") or [])

    groups = defaultdict(list)
    for r in prov:
        if r["sensor"] in ("sentinel1", "sentinel2"):
            groups[(r["cell_id"], r["year"])].append(r)

    rows = []
    for (cell, year), items in sorted(groups.items()):
        s2 = [r for r in items if r["sensor"] == "sentinel2"]
        s1 = [r for r in items if r["sensor"] == "sentinel1"]
        dates = sorted(dt.date.fromisoformat(r["sensing_date"]) for r in s2)
        s1dates = sorted(dt.date.fromisoformat(r["sensing_date"]) for r in s1)
        # matched tertile offsets
        by_t = defaultdict(dict)
        for r in items:
            by_t[r["tertile"]][r["sensor"]] = r
        offsets = []
        for t, d in by_t.items():
            if "sentinel1" in d and "sentinel2" in d:
                a = dt.datetime.fromisoformat(d["sentinel1"]["sensing_datetime_utc"])
                b = dt.datetime.fromisoformat(d["sentinel2"]["sensing_datetime_utc"])
                offsets.append(abs((a - b).total_seconds()) / 86400.0)
        q = qmeta.get(cell)
        if cell in holdout:
            role = "EXPLORATORY_HOLDOUT16"
        elif cell in val:
            role = "P2_VAL"
        elif q:
            role = q.get("dev_role", "DEV_QUEUE")
        else:
            role = "OUTSIDE_DEV_QUEUE"
        # label-time validity: only 2020 has the reference construct used by
        # Phase VII/VIII. 2021 modern source exists in the multi-source
        # support list but is NOT a separate training label time here.
        if year == "2020":
            label_class = "REFERENCE_2020_VINTAGE"
            multi_obs_supervision = (
                "SAME_LABEL_TIME_MULTI_OBSERVATION" if len(s2) >= 2
                else "SAME_LABEL_TIME_SINGLE_OBSERVATION")
        else:
            label_class = "NO_MATCHED_SPECIES_LABEL_TIME"
            multi_obs_supervision = "EO_ONLY_NO_SUPERVISION"
        rows.append({
            "cell_id": cell, "year": year, "dev_role": role,
            "province": (q or {}).get("province", ""),
            "coastal_segment": (q or {}).get("coastal_segment", ""),
            "n_s2": len(s2), "n_s1": len(s1),
            "s2_dates": ";".join(d.isoformat() for d in dates),
            "s2_span_days": (dates[-1] - dates[0]).days if len(dates) > 1 else 0,
            "s1_dates": ";".join(d.isoformat() for d in s1dates),
            "s1s2_pair_offsets_days": ";".join(f"{x:.2f}" for x in offsets),
            "s1s2_offset_median_days": round(statistics.median(offsets), 3) if offsets else "",
            "s1s2_offset_max_days": round(max(offsets), 3) if offsets else "",
            "tertiles": ";".join(sorted({r["tertile"] for r in s2})),
            "label_time_class": label_class,
            "multi_observation_supervision": multi_obs_supervision,
            "valid_observation_mask_verified": "NOT_FROM_METADATA",
            "reference_label_date": "2020_VINTAGE_MULTI_SOURCE_CONSTRUCT"
                                     if year == "2020" else "UNKNOWN/NO_MATCH",
            "management_event_date_linkage": "NOT_LINKED",
            "notes": ("Multiple EO dates share ONE 2020 label construct; not "
                      "temporal label series" if year == "2020" and len(s2) > 1
                      else "No independent label time; EO features only"
                      if year != "2020" else "")})

    cols = list(rows[0])
    with open(OUT_CSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(rows)

    def dist(key):
        return dict(Counter(r[key] for r in rows))

    s2_2020 = [r for r in rows if r["year"] == "2020"]
    summary = {
        "product": "TEMPORAL_SUPPORT_SUMMARY_V2",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "inputs": {str(PROV.relative_to(REPO)): sha256(PROV),
                    str(QUEUE.relative_to(REPO)): sha256(QUEUE),
                    str(HOLDOUT.relative_to(REPO)): sha256(HOLDOUT)},
        "n_cell_years": len(rows),
        "years": dist("year"),
        "roles": dist("dev_role"),
        "label_time_classes": dist("label_time_class"),
        "multi_observation_supervision": dist("multi_observation_supervision"),
        "n_2020_cell_years_with_2plus_s2": sum(r["n_s2"] >= 2 for r in s2_2020),
        "n_2020_cell_years_with_3_s2": sum(r["n_s2"] >= 3 for r in s2_2020),
        "s2_span_days_median_2020_multi": statistics.median(
            r["s2_span_days"] for r in s2_2020 if r["n_s2"] >= 2),
        "interpretation": {
            "METADATA_FEASIBLE": "Same-year 1-3 optical/S1 observations and "
                                 "recovered dates exist for many cells.",
            "VALID_TEMPORAL_SUPERVISION": "Only the single 2020 reference-label "
                                          "vintage is available; multiple 2020 "
                                          "EO dates are repeat observations of "
                                          "the SAME label construct, not multi-"
                                          "year labels.",
            "EO_ONLY_YEARS": "2021/2024/2025 have no matched species-label "
                             "time in this pipeline; they may support "
                             "phenological feature research only where a "
                             "defensible label-validity assumption is stated.",
            "IRREGULAR_TEMPORAL_ENCODING": "Feasible over within-2020 observation "
                                           "dates with the shared reference "
                                           "target; cross-year supervision is "
                                           "DATA_BOUND.",
            "VALID_OBSERVATION_MASKS": "Not established by this metadata audit; "
                                       "must be checked from actual QA/validity "
                                       "rasters before training."},
        "protected_sets": "Metadata only; no label rasters opened, no inference."}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: summary[k] for k in
                      ("n_cell_years", "years", "label_time_classes",
                       "n_2020_cell_years_with_2plus_s2",
                       "n_2020_cell_years_with_3_s2")}, indent=1))
    print("wrote", OUT_CSV, OUT_JSON)


if __name__ == "__main__":
    main()
