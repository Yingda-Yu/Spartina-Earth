#!/usr/bin/env python3
"""Build ATLAS_PHASE_IX_PREDICTION_MANIFEST.json from actual Phase IX artifacts.

This does NOT run inference and does NOT invent map layers.  It records which
prediction/routing/evidence layers actually exist, their provenance and
checksums, and marks absent layers NOT_PRODUCED / DATA_BOUND.  Run after V8
routing and ecological evidence outputs are final.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
OUT = P2 / "ATLAS_PHASE_IX_PREDICTION_MANIFEST.json"


def sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def layer(name, path, kind, status=None, note=""):
    p = Path(path) if path else None
    exists = bool(p and p.exists() and p.stat().st_size > 0)
    return {"layer": name, "kind": kind,
            "status": status or ("PRESENT" if exists else "NOT_PRODUCED"),
            "path": str(p.relative_to(REPO)) if p and p.is_relative_to(REPO)
                    else (str(p) if p else None),
            "sha256": sha(p) if exists else None, "note": note}


def main():
    layers = [
        layer("scientific_limitations",
              P2 / "ATLAS_PHASE_IX_SCIENTIFIC_LIMITATIONS.md", "governance"),
        layer("ecological_evidence_registry",
              P2 / "INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv", "species_evidence",
              note="GOLD remains 0 unless registry rows pass acceptance"),
        layer("china_evidence_registry",
              P2 / "INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY_CHINA.csv",
              "species_evidence"),
        layer("international_evidence_registry",
              P2 / "INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY_INTERNATIONAL_PHASE_IX.csv",
              "species_evidence"),
        layer("gold_progress", P2 / "GOLD_PHASE_IX_PROGRESS.csv", "review_status"),
        layer("routing_results", P2 / "V8_ROUTING_RESULTS.csv", "model_routing",
              note="per-seed condition/policy/region coverage and confusion counts"),
        layer("partial_sar", P2 / "V8_PARTIAL_SAR_REPORT.md", "modality_qa"),
        layer("selective_prediction", P2 / "V8_SELECTIVE_PREDICTION_REPORT.md",
              "abstention"),
        layer("phenology", P2 / "SPARTINA_PHENOLOGY_ANALYSIS.md",
              "temporal_context"),
        layer("geo_mechanism", P2 / "SOUTH_CHINA_FAILURE_ANALYSIS.md",
              "uncertainty_context"),
        layer("phase8_atlas_manifest",
              P2 / "atlas_phase_viii/REGIONAL_PREDICTION_MANIFEST_VIII.json",
              "prediction_provenance",
              note="existing frozen predictions; no new inference implied"),
    ]
    routing_csv = P2 / "V8_ROUTING_RESULTS.csv"
    n_routing = 0
    if routing_csv.exists():
        n_routing = max(sum(1 for _ in open(routing_csv)) - 1, 0)
    doc = {
        "product": "ATLAS_PHASE_IX_PREDICTION_MANIFEST",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "repository": "Yingda-Yu/Spartina-Earth",
        "branch": "reboot/spartina-earth-m2-7-repair",
        "semantics": "This manifest catalogs artifacts, NOT verified species "
                     "area. Prediction layers are model outputs; evidence "
                     "layers retain their actual grade; abstained/unobserved "
                     "footprints must remain visible.",
        "gold_confirmed_species_sites": 0,
        "routing_result_rows": n_routing,
        "layers": layers,
        "protected_sets": {
            "consumed_26_confirmation": "NOT ACCESSED FOR PHASE IX INFERENCE",
            "sealed_reserve": "NOT ACCESSED",
            "proposed_cohorts": "LABELS UNREAD; NO INFERENCE"},
        "new_inference_for_atlas": "NONE BY THIS MANIFEST BUILDER",
        "budget": {"new_spatial_units": 0, "new_products": 0,
                   "new_bytes": 0,
                   "note": "Evidence downloads only; no new EO acquisition "
                           "submitted by this builder"}}
    OUT.write_text(json.dumps(doc, indent=1))
    print("wrote", OUT, "layers", len(layers), "routing rows", n_routing)


if __name__ == "__main__":
    main()
