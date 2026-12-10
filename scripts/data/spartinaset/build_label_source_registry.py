#!/usr/bin/env python3
"""Build LABEL_SOURCE_REGISTRY.csv from the audited M0/M1 source registry.

Maps china_spartina_label_products_v0.csv (29 columns of audited metadata)
onto the Phase III mandate fields. Adds the frozen binary semantics fields
from the project's label adapter (dataset card §4 / PILOT_LABEL_ADAPTER_V1).
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

REPO = Path("/data/yingda/Spartina-Earth")
SRC = REPO / "datasets/manifests/china_spartina_label_products_v0.csv"
OUT = REPO / "datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv"

SEMANTICS = {
    "GEODATA": {
        "positive": "raster value 1 = Spartina (S. alterniflora) patch pixel; "
                    "frozen binary: fraction>=0.90 on adapter support",
        "negative": "occ_class 3 = pure negative (adapter); occ 0 = unknown",
        "nodata": "raster nodata 255 -> UNKNOWN (never background)",
    },
    "CMSA": {
        "positive": "annual Spartina map pixel (10 m, DeepLabv3+ from S2); "
                    "frozen binary: fraction>=0.90",
        "negative": "finite & fraction<=0 = SOURCE_BACKGROUND_WEAK",
        "nodata": "not-finite + gridcode0 (UNKNOWN_GRIDCODE_ZERO_TODO_VERIFY)",
    },
    "CM-SSM": {
        "positive": "polygon = mapped Spartina object (0.9 m RGB + S2 features)",
        "negative": "no polygon is NOT negative evidence (policy: "
                    "negative requires explicit background semantics; "
                    "CM-SSM polygons positive-only)",
        "nodata": "vector product: outside polygons = UNKNOWN unless "
                  "combined with a background-defining source",
    },
}

PRODUCT_FAMILY = {"GEODATA-SPARTINA-1990": "GEODATA",
                  "GEODATA-SPARTINA-2000": "GEODATA",
                  "GEODATA-SPARTINA-2015": "GEODATA",
                  "GEODATA-SPARTINA-2020-30M": "GEODATA",
                  "NESDC-CMSA-2017": "CMSA", "NESDC-CMSA-2018": "CMSA",
                  "NESDC-CMSA-2019": "CMSA", "NESDC-CMSA-2020": "CMSA",
                  "NESDC-CMSA-2021": "CMSA",
                  "ZENODO-CM-SSM-2020": "CM-SSM"}


def main():
    rows_out = []
    for r in csv.DictReader(open(SRC)):
        fam = PRODUCT_FAMILY[r["product_id"]]
        sem = SEMANTICS[fam]
        rows_out.append({
            "product_id": r["product_id"],
            "family": fam,
            "original_publication": (
                "Mao et al. 2019 Sensors 19:2308 (GEODATA 2015)"
                if fam == "GEODATA" else
                "Li, Tian, Li et al. Int. J. Remote Sens. 45:3172-3199, 2024 "
                "(CMSA)" if fam == "CMSA" else
                "Xu, Tian, Zhou et al., ESSD 17:6601-2025 (CM-SSM)"),
            "doi": r["doi"],
            "official_download_location": r["evidence_url"] or r["publisher"],
            "license": r["license"],
            "license_gate": r["derived_model_release_status"],
            "spatial_resolution": r["resolution"],
            "mapping_methodology": r["classification_method"],
            "species_definition": "Spartina alterniflora (互花米草) only; "
                                  "salt-marsh extent products are "
                                  "Spartina-dominant by construction",
            "reference_year": r["year"],
            "temporal_semantics": r["temporal_semantics"],
            "positive_label_semantics": sem["positive"],
            "negative_label_semantics": sem["negative"],
            "nodata_semantics": sem["nodata"],
            "known_limitations": (r["notes"] or "")[:400],
            "validation_methodology": (
                f"reported {r['reported_accuracy']}; not independently "
                "re-derived by this project"),
            "usage_class": (
                "SILVER-SUPERVISED (GEODATA/CMSA landed supports)"
                if fam in ("GEODATA", "CMSA") and "PRESENT" in (r["local_copy_status"] or "")
                else "EXTERNAL_REFERENCE_ONLY" if fam == "CM-SSM"
                else "NOT_ACQUIRED"),
            "local_copy_status": r["local_copy_status"],
            "provenance_status": r["provenance_status"],
            "access_status": r["access_status"],
            "sha256": r["sha256"],
            "scientific_analysis_allowed": r["scientific_analysis_allowed"],
            "internal_training_allowed": r["internal_training_allowed"],
            "validation_allowed": r["validation_allowed"],
            "row_checksum": hashlib.sha256(
                json.dumps({k: r[k] for k in r}, sort_keys=True,
                           ensure_ascii=False).encode()).hexdigest(),
        })
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)
    print("wrote", OUT, len(rows_out), "source rows")


if __name__ == "__main__":
    main()
