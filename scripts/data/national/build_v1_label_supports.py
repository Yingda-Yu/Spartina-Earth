#!/usr/bin/env python3
"""Benchmark V1 label-support builder — thin wrapper over the frozen
pilot builder (scripts/data/national/build_pilot_label_supports_v1.py).

Changes ONLY the input cell list and output locations:
  - panel CSV: datasets/manifests/benchmark_v1_dev_cells.csv (29
    development cells of the v0.2 53-cell panel; the 24 sealed Reserve
    cells are EXCLUDED and their labels are never built or read);
  - outputs: work/issue21/labels_v1/ and datasets/manifests/
    benchmark_v1_label_supports_v1.{csv,json}.

All label semantics, source files, repair guards, and occupancy classes
are inherited unchanged from the frozen pilot adapter (PILOT_LABEL_ADAPTER_V1).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "data" / "national"))

_spec = importlib.util.spec_from_file_location(
    "pilot_builder",
    REPO_ROOT / "scripts/data/national/build_pilot_label_supports_v1.py")
_builder = importlib.util.module_from_spec(_spec)
sys.modules["pilot_builder"] = _builder  # required for dataclass resolution
_spec.loader.exec_module(_builder)

_builder.PANEL_CSV = REPO_ROOT / "datasets/manifests/benchmark_v1_dev_cells.csv"
_builder.WORK_DIR = REPO_ROOT / "work/issue21/labels_v1"
_builder.OUT_CSV = REPO_ROOT / "datasets/manifests/benchmark_v1_label_supports_v1.csv"
_builder.OUT_JSON = REPO_ROOT / "datasets/manifests/benchmark_v1_label_supports_v1.json"

if __name__ == "__main__":
    _builder.main()
