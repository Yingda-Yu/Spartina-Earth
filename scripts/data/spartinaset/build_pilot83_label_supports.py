#!/usr/bin/env python3
"""SpartinaSet pilot-83 label-support builder — thin wrapper over the
frozen pilot builder (scripts/data/national/build_pilot_label_supports_v1.py).

Changes ONLY the input cell list and output locations:
  - panel CSV: derived from SPARTINASET_ACQUISITION_MANIFEST.json
    (pilot=true units; centers joined from the frozen core registry);
    written to datasets/spartinaset/spartinaset_pilot83_cells.csv
  - outputs: work/spartinaset/pilot/labels/ and datasets/spartinaset/
    spartinaset_pilot83_label_supports_v1.{csv,json}

All label semantics, source files, repair guards, and occupancy classes
are inherited unchanged from the frozen pilot adapter (PILOT_LABEL_ADAPTER_V1).
The 24 sealed Reserve cells are not in the manifest and are never touched.
CM-SSM 2020 supports remain EXTERNAL_REFERENCE_ONLY by policy; training
usage is decided downstream, never here.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "data" / "national"))

MANIFEST_JSON = (REPO_ROOT / "datasets/spartinaset"
                 / "SPARTINASET_ACQUISITION_MANIFEST.json")
REGISTRY_CSV = (REPO_ROOT / "datasets/manifests"
                / "china_coastal_cells_v1_1_core_frozen.csv")
PANEL_CSV = REPO_ROOT / "datasets/spartinaset/spartinaset_pilot83_cells.csv"

if not PANEL_CSV.exists():
    manifest = json.loads(MANIFEST_JSON.read_text("utf-8"))
    pilot_ids = [s["spatial_id"] for s in manifest["shortlist"]
                 if s.get("pilot")]
    registry = pd.read_csv(REGISTRY_CSV)[
        ["cell_id", "center_lon", "center_lat"]]
    panel = registry[registry["cell_id"].isin(pilot_ids)].copy()
    missing = sorted(set(pilot_ids) - set(panel["cell_id"]))
    if missing:
        raise SystemExit(f"pilot cells missing from frozen registry: "
                         f"{missing}")
    panel = panel.set_index("cell_id").loc[pilot_ids].reset_index()
    # Carry the province/coastal-segment metadata required by the V2 EO
    # manifest builder (joined from the frozen Stage A candidate registry;
    # ecological_region mapped to the v0.2 coastal-segment vocabulary).
    candidate = pd.read_csv(REPO_ROOT / "datasets/spartinaset"
                            / "SPARTINASET_CANDIDATE_REGISTRY.csv")
    seg_map = {"Bohai_Sea": "BOHAI_YELLOW_SEA", "Yellow_Sea": "YELLOW_SEA",
               "East_China_Sea": "EAST_CHINA_SEA",
               "South_China_Sea": "SOUTH_CHINA_SEA"}
    merged = panel.merge(
        candidate[["spatial_id", "province", "ecological_region"]],
        left_on="cell_id", right_on="spatial_id", how="left", validate="1:1")
    if merged["province"].isna().any():
        raise SystemExit(
            "pilot cells missing from candidate registry: "
            f"{sorted(merged.loc[merged['province'].isna(), 'cell_id'])}")
    panel = merged.assign(
        region_province=merged["province"].astype(str),
        coastal_segment=merged["ecological_region"].map(seg_map).astype(str),
    )[["cell_id", "center_lon", "center_lat", "region_province",
       "coastal_segment"]]
    PANEL_CSV.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(PANEL_CSV, index=False)
    print(f"wrote {PANEL_CSV} ({len(panel)} cells)")

_spec = importlib.util.spec_from_file_location(
    "pilot_builder",
    REPO_ROOT / "scripts/data/national/build_pilot_label_supports_v1.py")
_builder = importlib.util.module_from_spec(_spec)
sys.modules["pilot_builder"] = _builder  # required for dataclass resolution
_spec.loader.exec_module(_builder)

_builder.PANEL_CSV = PANEL_CSV
_builder.WORK_DIR = REPO_ROOT / "work/spartinaset/pilot/labels"
_builder.OUT_CSV = (REPO_ROOT / "datasets/spartinaset"
                    / "spartinaset_pilot83_label_supports_v1.csv")
_builder.OUT_JSON = (REPO_ROOT / "datasets/spartinaset"
                     / "spartinaset_pilot83_label_supports_v1.json")

if __name__ == "__main__":
    _builder.main()
