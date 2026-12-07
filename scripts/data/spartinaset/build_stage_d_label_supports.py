#!/usr/bin/env python3
"""SpartinaSet Stage D label-support builder -- thin wrapper over the
frozen pilot builder (scripts/data/national/build_pilot_label_supports_v1.py),
the same pattern as the pilot-83 wrapper
(scripts/data/spartinaset/build_pilot83_label_supports.py).

Changes ONLY the input cell list and output locations:
  - panel CSV: derived from STAGE_D_ACQUISITION_MANIFEST.json
    (all 183 frozen Stage D units -- dev_train 130 / dev_val 27 /
    stage_d_eval 26; the eval units need label supports for the eventual
    single-shot confirmation evaluation and are never used for model
    selection); centers joined from the frozen core registry;
    written to datasets/spartinaset/spartinaset_staged_cells.csv
  - outputs: work/spartinaset/stage_d/labels/ and datasets/spartinaset/
    spartinaset_staged_label_supports_v1.{csv,json}

All label semantics, source files, repair guards, and occupancy classes
are inherited unchanged from the frozen pilot adapter (PILOT_LABEL_ADAPTER_V1):
same source set, same resampling/intersection semantics, per-cell native UTM
grid identical to the Stage D EO export grid (covering_grid on densified
cell UTM bounds), CM-SSM 2020 at 10 m + 30 m dual windows, GEODATA-1990
reported as a 1990-era stratum (excluded from modern-source summaries
downstream), no verified negatives (GEODATA in-window background = WEAK,
CMSA gridcode-0 = UNKNOWN). The 24 sealed Reserve cells are not in the
manifest and are never touched. CM-SSM 2020 supports remain
EXTERNAL_REFERENCE_ONLY by policy; training usage is decided downstream,
never here.

Sharding: pass --cells and --out-csv/--out-json per shard (frozen builder
CLI); merge with merge_stage_d_label_shards.py.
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

STAGE_D_MANIFEST_JSON = (REPO_ROOT / "datasets/spartinaset"
                         / "STAGE_D_ACQUISITION_MANIFEST.json")
REGISTRY_CSV = (REPO_ROOT / "datasets/manifests"
                / "china_coastal_cells_v1_1_core_frozen.csv")
PANEL_CSV = REPO_ROOT / "datasets/spartinaset/spartinaset_staged_cells.csv"

if not PANEL_CSV.exists():
    manifest = json.loads(STAGE_D_MANIFEST_JSON.read_text("utf-8"))
    units = manifest["units"]
    staged_ids = [u["cell_id"] for u in units]
    if len(staged_ids) != 183 or len(set(staged_ids)) != 183:
        raise SystemExit(f"expected 183 unique Stage D frozen units, got "
                         f"{len(staged_ids)} ({len(set(staged_ids))} unique)")
    by_id = {u["cell_id"]: u for u in units}
    registry = pd.read_csv(REGISTRY_CSV)[
        ["cell_id", "center_lon", "center_lat"]]
    panel = registry[registry["cell_id"].isin(staged_ids)].copy()
    missing = sorted(set(staged_ids) - set(panel["cell_id"]))
    if missing:
        raise SystemExit(f"Stage D cells missing from frozen registry: "
                         f"{missing}")
    panel = panel.set_index("cell_id").loc[staged_ids].reset_index()
    # region_province / coastal_segment come from the frozen Stage D
    # manifest itself (A1 vocabulary); assert they are populated for all
    # 183 units.
    meta = pd.DataFrame([{
        "cell_id": cid,
        "region_province": by_id[cid]["region_province"],
        "coastal_segment": by_id[cid]["coastal_segment"],
    } for cid in staged_ids])
    merged = panel.merge(meta, on="cell_id", how="left", validate="1:1")
    if merged[["region_province", "coastal_segment"]].isna().any().any():
        raise SystemExit("Stage D manifest units missing province/segment")
    panel = merged.assign(
        region_province=merged["region_province"].astype(str),
        coastal_segment=merged["coastal_segment"].astype(str),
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
_builder.WORK_DIR = REPO_ROOT / "work/spartinaset/stage_d/labels"
_builder.OUT_CSV = (REPO_ROOT / "datasets/spartinaset"
                    / "spartinaset_staged_label_supports_v1.csv")
_builder.OUT_JSON = (REPO_ROOT / "datasets/spartinaset"
                     / "spartinaset_staged_label_supports_v1.json")

if __name__ == "__main__":
    _builder.main()
