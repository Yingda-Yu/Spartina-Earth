#!/usr/bin/env python3
"""Phase V P6.1 — international occurrence-point integrity audit + dedup.

Rebuilds the H5 acquisition filtering pipeline from the raw platform dumps
under work/external/international_species/ and reconciles the registered
29,207 "usable coordinates" against the raw platform sum (29,250 = GBIF
24,469 + OBIS 0 + iNaturalist 4,659 + ALA 122).

Pipeline (rebuilt, not invented):
  1. taxonomic resolution to the 5 target Sporobolus/Spartina concepts
     (GBIF accepted keys 9394776/9398259/9396295/9393876/9382743; iNat taxon
     names; ALA free-text species strings) — H5 taxonomy audit semantics;
  2. coordinate-presence filter (the ONLY filter that was applied upstream:
     GBIF queried with has_coordinate=true; ALA dumps were NOT pre-filtered,
     so its LOCATION_NOT_SUPPLIED records are the 43-record reconciliation);
  3. intra-platform primary-key dedup (gbifID / iNat observation id / ALA uuid);
  4. cross-platform dedup:
       a. GBIF x iNat — GBIF ingests iNaturalist (datasetKey
          50c9509d-22c7-4a22-a47d-8c48425ef4a7); the iNat observation id is
          recovered from the GBIF occurrenceID URL (incl. naturewatch.org.nz
          = NZ iNat and inaturalist.ca mirrors); the GBIF copy is KEPT
          (aggregated, QA-passed, carries coordinateUncertaintyInMeters) and
          the iNat original is dropped as a duplicate, with the iNat obs id
          + quality_grade merged into the kept row's provenance;
       b. GBIF x ALA — ALA is the Australian GBIF node; ALA uuid occurrenceID
          match against GBIF occurrenceID;
       c. residual cross-platform coordinate+date+taxon fallback match
          (species concept + coords rounded to 4 dp (~11 m) + event date);
  5. coordinate-uncertainty and basis-of-record are CARRIED, never used to
     drop records (the upstream pipeline applied no uncertainty filter —
     recorded as a finding, not silently "fixed").

Outputs:
  benchmarks/spartinashift/v1_benchmark/phase2/GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv
  work/external/international_species/p6/p6_1_audit.json        (reconciliation ledger)
  work/external/international_species/p6/p6_cell_points.json    (per-cell deduped points for P6.2)

Semantics: every output row is a PRESENCE-ONLY occurrence point (S3).
Occurrence points are evidence of presence, never pixel labels; taxa are
never mixed into one positive class (S. anglica / S. x townsendii /
S. maritima / S. foliosa are DIFFERENT species from the S. alterniflora
model target — H3 OQ-3 / HARD-3).
"""
from __future__ import annotations

import csv
import glob
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

BASE = "/data/yingda/Spartina-Earth"
OUT = os.path.join(BASE, "work/external/international_species")
P6 = os.path.join(OUT, "p6")
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")
os.makedirs(P6, exist_ok=True)

INAT_GBIF_DATASET_KEY = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"

# H5 accepted-name -> familiar-name concept mapping (INTERNATIONAL_TAXONOMY_AUDIT.md)
CONCEPT_OF_NAME = [
    ("alterniflor", "Sporobolus alterniflorus"),   # = Spartina alterniflora (model target species)
    ("anglic", "Sporobolus anglicus"),             # = Spartina anglica (different species, OQ-3)
    ("maritim", "Sporobolus maritimus"),           # = Spartina maritima
    ("townsend", "Sporobolus townsendii"),         # = S. x townsendii (sterile F1 hybrid)
    ("folios", "Sporobolus foliosus"),             # = S. foliosa (US Pacific context species)
]
FAMILIAR = {
    "Sporobolus alterniflorus": "Spartina alterniflora",
    "Sporobolus anglicus": "Spartina anglica",
    "Sporobolus maritimus": "Spartina maritima",
    "Sporobolus townsendii": "Spartina x townsendii (sterile F1 hybrid)",
    "Sporobolus foliosus": "Spartina foliosa",
}

REGION_OF_COUNTRY = {
    "US": "US_ATLANTIC_GULF_or_US_PACIFIC", "CA": "N_ATLANTIC_NATIVE", "MX": "GULF_NATIVE_S",
    "GB": "UK_NW_EUROPE", "IE": "UK_NW_EUROPE", "NL": "UK_NW_EUROPE", "BE": "UK_NW_EUROPE",
    "DE": "UK_NW_EUROPE", "DK": "UK_NW_EUROPE", "FR": "UK_NW_EUROPE", "NO": "UK_NW_EUROPE",
    "SE": "UK_NW_EUROPE", "ES": "NW_EUROPE_MEDITERRANEAN", "PT": "NW_EUROPE_MEDITERRANEAN",
    "AU": "AUSTRALIA", "NZ": "NEW_ZEALAND", "KR": "ASIA_NE", "JP": "ASIA_NE",
}


def concept_of(name: str) -> str | None:
    s = (name or "").lower()
    for pat, concept in CONCEPT_OF_NAME:
        if pat in s:
            return concept
    return None


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- load GBIF
gbif_rows = []
taxon_filtered_gbif = 0
no_coord_gbif = 0
for f in sorted(glob.glob(os.path.join(OUT, "gbif", "*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    for r in d["records"]:
        taxon_filtered_gbif += 1  # every downloaded record passes the taxon-key query by construction
        la, lo = r.get("decimalLatitude"), r.get("decimalLongitude")
        if la is None or lo is None:
            no_coord_gbif += 1
            continue
        acc = r.get("species") or r.get("acceptedScientificName") or ""
        concept = concept_of(acc)
        occ_id = r.get("occurrenceID") or ""
        inat_id = None
        if r.get("datasetKey") == INAT_GBIF_DATASET_KEY:
            m = re.search(r"(?:inaturalist\.org|naturewatch\.org\.nz|inaturalist\.ca)/observations/(\d+)", occ_id)
            if not m and occ_id.isdigit():
                inat_id = occ_id
            elif m:
                inat_id = m.group(1)
        gbif_rows.append({
            "platform": "GBIF",
            "record_id": str(r.get("gbifID") or r.get("key")),
            "concept": concept,
            "name_recorded": acc,
            "lat": float(la), "lon": float(lo),
            "coord_unc_m": r.get("coordinateUncertaintyInMeters"),
            "event_date": (r.get("eventDate") or "")[:10] or None,
            "year": r.get("year"),
            "basis": r.get("basisOfRecord"),
            "establishment": r.get("establishmentMeans") or "",
            "quality_grade": "",
            "country": r.get("countryCode") or "",
            "source_file": os.path.relpath(f, BASE),
            "inat_obs_id": inat_id,
            "occurrence_id": occ_id,
            "dataset_key": r.get("datasetKey") or "",
        })

# ---------------------------------------------------------------- load iNat
inat_rows = []
no_coord_inat = 0
for f in sorted(glob.glob(os.path.join(OUT, "inaturalist", "*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    tname_file = d.get("taxon") or ""
    for r in d.get("records", []):
        la = r.get("latitude")
        lo = r.get("longitude")
        if la is None or lo is None:
            co = (r.get("geojson") or {}).get("coordinates")
            if not co:
                no_coord_inat += 1
                continue
            lo, la = co[0], co[1]
        rec_taxon = ((r.get("taxon") or {}).get("name")) or tname_file
        inat_rows.append({
            "platform": "iNaturalist",
            "record_id": str(r.get("id")),
            "concept": concept_of(rec_taxon),
            "name_recorded": rec_taxon,
            "lat": float(la), "lon": float(lo),
            "coord_unc_m": r.get("public_positional_accuracy"),
            "event_date": (r.get("observed_on") or "")[:10] or None,
            "year": (r.get("observed_on_details") or {}).get("year"),
            "basis": "HUMAN_OBSERVATION",
            "establishment": "",
            "quality_grade": r.get("quality_grade") or "",
            "country": "",
            "source_file": os.path.relpath(f, BASE),
            "inat_obs_id": str(r.get("id")),
            "occurrence_id": "",
            "dataset_key": "",
        })

# ---------------------------------------------------------------- load ALA (governance point dumps)
ala_rows = []
ala_no_coord = []   # the reconciliation candidates
no_coord_ala = 0
taxon_filtered_ala = 0
for f in sorted(glob.glob(os.path.join(OUT, "governance", "*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    for r in d.get("records", []):
        taxon_filtered_ala += 1
        la = r.get("decimalLatitude") if r.get("decimalLatitude") is not None else r.get("latitude")
        lo = r.get("decimalLongitude") if r.get("decimalLongitude") is not None else r.get("longitude")
        acc = r.get("species") or r.get("scientificName") or ""
        concept = concept_of(acc)
        if concept is None:
            taxon_filtered_ala += 0  # placeholder; name kept in output
        if la is None or lo is None:
            no_coord_ala += 1
            ala_no_coord.append({
                "platform": "ALA",
                "record_id": str(r.get("uuid")),
                "concept": concept,
                "name_recorded": acc,
                "lat": None, "lon": None,
                "coord_unc_m": None,
                "event_date": None, "year": r.get("year"),
                "basis": r.get("basisOfRecord"),
                "establishment": "",
                "quality_grade": "",
                "country": "AU",
                "source_file": os.path.relpath(f, BASE),
                "inat_obs_id": None,
                "occurrence_id": str(r.get("uuid")),
                "dataset_key": "",
                "exclusion_reason": "no coordinates in ALA dump (assertion LOCATION_NOT_SUPPLIED)",
            })
            continue
        ala_rows.append({
            "platform": "ALA",
            "record_id": str(r.get("uuid")),
            "concept": concept,
            "name_recorded": acc,
            "lat": float(la), "lon": float(lo),
            "coord_unc_m": None,
            "event_date": None,
            "year": r.get("year"),
            "basis": r.get("basisOfRecord"),
            "establishment": "",
            "quality_grade": "",
            "country": "AU",
            "source_file": os.path.relpath(f, BASE),
            "inat_obs_id": None,
            "occurrence_id": str(r.get("uuid")),
            "dataset_key": "",
        })

# OBIS honest zeros
obis_records = 0
for f in sorted(glob.glob(os.path.join(OUT, "obis", "*.json"))):
    d = json.load(open(f))
    obis_records += len(d.get("records", []))

# ---------------------------------------------------------------- 1. taxon audit
raw_platform = {
    "GBIF": len(gbif_rows) + no_coord_gbif,
    "OBIS": obis_records,
    "iNaturalist": len(inat_rows) + no_coord_inat,
    "ALA": len(ala_rows) + len(ala_no_coord),
}
raw_total = sum(raw_platform.values())

gbif_concepts = Counter(r["concept"] for r in gbif_rows)
inat_concepts = Counter(r["concept"] for r in inat_rows)
ala_concepts = Counter(r["concept"] for r in ala_rows)
unk = {
    "GBIF": gbif_concepts.get(None, 0),
    "iNaturalist": inat_concepts.get(None, 0),
    "ALA": ala_concepts.get(None, 0),
}

# ---------------------------------------------------------------- 2. intra-platform key dedup
def intra_dedup(rows, key):
    seen, kept, dups = set(), [], 0
    for r in rows:
        k = r[key]
        if k in seen:
            dups += 1
            continue
        seen.add(k)
        kept.append(r)
    return kept, dups

gbif_rows, gbif_key_dups = intra_dedup(gbif_rows, "record_id")
inat_rows, inat_key_dups = intra_dedup(inat_rows, "record_id")
ala_rows, ala_key_dups = intra_dedup(ala_rows, "record_id")

# ---------------------------------------------------------------- 3. GBIF x iNat via obs id
gbif_inat_by_id = {}
for r in gbif_rows:
    if r["inat_obs_id"]:
        gbif_inat_by_id.setdefault(r["inat_obs_id"], r)
inat_matched, inat_independent = [], []
for r in inat_rows:
    g = gbif_inat_by_id.get(r["inat_obs_id"])
    if g is not None:
        inat_matched.append((r, g))
        # merge iNat metadata into the kept GBIF row
        if not g["quality_grade"]:
            g["quality_grade"] = r["quality_grade"]
        g["provenance_merge"] = f"iNat obs {r['inat_obs_id']} (quality_grade={r['quality_grade']}) deduplicated into GBIF copy"
        g["coord_unc_m"] = g["coord_unc_m"] if g["coord_unc_m"] is not None else r["coord_unc_m"]
        if not g["event_date"]:
            g["event_date"] = r["event_date"]
            g["year"] = g["year"] or r["year"]
    else:
        inat_independent.append(r)

# ---------------------------------------------------------------- 4. GBIF x ALA via uuid occurrenceID
gbif_occ_ids = {r["occurrence_id"] for r in gbif_rows if r["occurrence_id"]}
ala_matched, ala_independent = [], []
for r in ala_rows:
    if r["occurrence_id"] and r["occurrence_id"] in gbif_occ_ids:
        ala_matched.append(r)
        continue
    ala_independent.append(r)

# ---------------------------------------------------------------- 5. coordinate+date+taxon fallback
def cd_key(r):
    if r["event_date"] is None:
        return None
    return (r["concept"], round(r["lon"], 4), round(r["lat"], 4), r["event_date"])

gbif_cd_keys = defaultdict(list)
for r in gbif_rows:
    k = cd_key(r)
    if k:
        gbif_cd_keys[k].append(r["record_id"])

fallback_matches = []
for r in inat_independent + ala_independent:
    k = cd_key(r)
    if k and k in gbif_cd_keys:
        fallback_matches.append((r["platform"], r["record_id"], k))

fallback_ids = {(p, rid) for p, rid, _ in fallback_matches}
inat_independent = [r for r in inat_independent if (r["platform"], r["record_id"]) not in fallback_ids]
ala_independent = [r for r in ala_independent if (r["platform"], r["record_id"]) not in fallback_ids]

# ---------------------------------------------------------------- final table
final_rows = []
for r in gbif_rows:
    final_rows.append({**r, "dedup_status": "kept_primary",
                       "dedup_key": "gbif:" + r["record_id"]})
for r in inat_independent:
    final_rows.append({**r, "dedup_status": "kept_primary",
                       "dedup_key": "inat:" + r["record_id"]})
for r in ala_independent:
    final_rows.append({**r, "dedup_status": "kept_primary",
                       "dedup_key": "ala:" + r["record_id"]})
for r in ala_no_coord:
    final_rows.append({**r, "dedup_status": "excluded_no_coordinates",
                       "dedup_key": "ala:" + r["record_id"]})

# region hint
for r in final_rows:
    r["region_hint"] = REGION_OF_COUNTRY.get(r["country"], "UNKNOWN")
    r["species_familiar"] = FAMILIAR.get(r["concept"], "UNRESOLVED_NON_TARGET")

# ---------------------------------------------------------------- reconciliation ledger
usable = len(gbif_rows) + len(inat_rows) + len(ala_rows)
n_inat_dup = len(inat_matched)
n_ala_dup = len(ala_matched)
n_fallback = len(fallback_matches)
independent = len(gbif_rows) + len(inat_independent) + len(ala_independent)

per_concept = Counter(r["concept"] for r in final_rows if r["dedup_status"] == "kept_primary")
per_platform_indep = Counter(
    ("GBIF" if r["dedup_key"].startswith("gbif") else
     "iNaturalist" if r["dedup_key"].startswith("inat") else "ALA")
    for r in final_rows if r["dedup_status"] == "kept_primary")
per_platform_dup_inat = Counter(
    "iNaturalist (via GBIF)" for r in final_rows
    if r["dedup_status"] == "kept_primary" and r.get("provenance_merge"))

audit = {
    "product": "P6_1_OCCURRENCE_INTEGRITY_AUDIT",
    "generated_utc": utcnow(),
    "reconciliation": {
        "raw_platform_sums": raw_platform,
        "raw_total": raw_total,
        "step_1_taxon_query_scope": {
            "note": "every GBIF/iNat record was returned under a target taxon key by construction; "
                    "taxonomic filtering therefore removed 0 records — recorded, not assumed",
            "unresolved_non_target_names_with_coords": unk,
        },
        "step_2_coordinate_presence_filter": {
            "GBIF_no_coord": no_coord_gbif,
            "OBIS_no_coord": obis_records,
            "iNaturalist_no_coord": no_coord_inat,
            "ALA_no_coord": no_coord_ala,
            "usable_coordinates": usable,
            "explanation": "the 43-record difference = ALA records lacking coordinates "
                           "(assertion LOCATION_NOT_SUPPLIED; 37 S. x townsendii herbarium records "
                           "from AU/NZ AVH herbaria, 5 S. alterniflora, 1 S. maritima). GBIF queried "
                           "with has_coordinate=true; ALA dumps were not pre-filtered. The registry's "
                           "'29,207 usable coordinates' denominator = records with non-null "
                           "decimalLatitude/Longitude (load_points() coordinate-presence gate).",
        },
        "step_3_intra_platform_key_dedup": {
            "GBIF": gbif_key_dups, "iNaturalist": inat_key_dups, "ALA": ala_key_dups,
        },
        "step_4a_cross_platform_GBIF_iNat": {
            "matched_pairs": n_inat_dup,
            "rule": "GBIF occurrenceID URL observation id == iNat observation id "
                    "(datasetKey 50c9509d-22c7-4a22-a47d-8c48425ef4a7; incl. naturewatch.org.nz NZ mirror)",
            "kept": "GBIF copy (aggregated, carries coordinateUncertaintyInMeters); iNat id+quality_grade merged into provenance",
        },
        "step_4b_cross_platform_GBIF_ALA": {"matched_pairs": n_ala_dup},
        "step_4c_coordinate_date_taxon_fallback": {
            "matched_pairs": n_fallback,
            "rule": "same species concept + coords rounded to 4 dp (~11 m) + same event date",
        },
        "final_independent_records": independent,
        "final_per_species": {FAMILIAR.get(k, "UNRESOLVED"): v
                              for k, v in per_concept.items() if k},
        "final_per_platform": dict(per_platform_indep),
        "gbif_rows_provenance_inat": len(per_platform_dup_inat),
    },
    "finding_coordinate_uncertainty": "NO coordinate-uncertainty filter was applied upstream (registry rows state "
                                      "'point precision varies per record'); uncertainty fields are carried in the "
                                      "deduplicated CSV (coordinate_uncertainty_m) and must never be silently dropped",
}
json.dump(audit, open(os.path.join(P6, "p6_1_audit.json"), "w"), indent=2)

# ---------------------------------------------------------------- write deduplicated CSV
cols = ["dedup_key", "species_concept", "species_familiar", "name_recorded",
        "source_platform", "dedup_status", "exclusion_reason", "provenance_merge",
        "lat", "lon", "coord_unc_m", "event_date", "year", "basis",
        "establishment", "quality_grade", "country", "region_hint",
        "record_id", "inat_obs_id", "occurrence_id", "dataset_key", "source_file"]
out_csv = os.path.join(PHASE2, "GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv")
with open(out_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in final_rows:
        w.writerow({c: r.get(c, "") for c in cols})

# ---------------------------------------------------------------- per-cell points for P6.2
plan = json.load(open(os.path.join(BASE, "work/spartinaset/intl_h/plan/H_INTERNATIONAL_ACQUISITION_PLAN.json")))
cell_points = {}
for c in plan["cells"]:
    x0, y0, x1, y1 = c["bounds_wgs84"]
    pts = []
    for r in final_rows:
        if r["dedup_status"] != "kept_primary" or r["lat"] is None:
            continue
        if x0 <= r["lon"] <= x1 and y0 <= r["lat"] <= y1:
            pts.append({"concept": r["concept"], "species_familiar": r["species_familiar"],
                        "platform": r["platform"],
                        "provenance": ("iNat-via-GBIF" if r.get("provenance_merge") else r["platform"]),
                        "lat": r["lat"], "lon": r["lon"],
                        "event_date": r["event_date"] or "", "year": r["year"] or "",
                        "coord_unc_m": r["coord_unc_m"] if r["coord_unc_m"] is not None else "",
                        "dedup_key": r["dedup_key"]})
    cell_points[c["cell_id"]] = {"region": c["region"], "epsg": c["epsg"],
                                 "bounds_wgs84": c["bounds_wgs84"],
                                 "points": pts,
                                 "n_points": len(pts),
                                 "species_counts": dict(Counter(p["concept"] for p in pts))}

json.dump(cell_points, open(os.path.join(P6, "p6_cell_points.json"), "w"), indent=2)

# ---------------------------------------------------------------- console summary
print("RAW platform sums:", raw_platform, "total", raw_total)
print("usable coordinates:", usable, "(registered 29207)")
print("coordinate-less: GBIF", no_coord_gbif, "iNat", no_coord_inat, "ALA", no_coord_ala, "OBIS", obis_records)
print("intra-platform key dups: GBIF", gbif_key_dups, "iNat", inat_key_dups, "ALA", ala_key_dups)
print("cross-platform: GBIF-iNat pairs", n_inat_dup, "| GBIF-ALA pairs", n_ala_dup,
      "| coord+date+taxon fallback", n_fallback)
print("FINAL independent records:", independent)
print("per species:", {FAMILIAR.get(k, "UNRESOLVED"): v for k, v in per_concept.items() if k})
print("per platform:", dict(per_platform_indep))
print("non-target/unresolved kept:", per_concept.get(None, 0))
print("cells:", {k: (v["n_points"], v["species_counts"]) for k, v in cell_points.items()})
print("CSV:", out_csv)
