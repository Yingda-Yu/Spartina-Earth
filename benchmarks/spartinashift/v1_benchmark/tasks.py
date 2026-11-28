"""Split construction and per-track task definitions (Benchmark V1).

Pre-registered, deterministic (seed 42), assigned WITHOUT reading any
model outcome or label statistics (cell metadata only):

- 29 development cells (53-cell panel minus 24 sealed Reserve cells —
  Reserve members are never assigned a role and never read);
- cells in holdout provinces (Zhejiang, Fujian, Jiangsu, Shandong —
  frozen in SPARTINASHIFT_V0_2_CELL_PANEL.json before any development)
  form the Cross-Region holdout (Track C test);
- remaining 11 cells: train 6 / validation 2 / test 3 (seeded shuffle,
  stratified to keep at least one positive-stratum cell in val/test).

Splits are cell-level: all dates of a cell share its role.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Final

import numpy as np

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[3]
PANEL_CSV: Final[Path] = REPO_ROOT / "benchmarks/spartinashift/v0_2/v02_cell_panel.csv"
RESERVE_JSON: Final[Path] = REPO_ROOT / "benchmarks/spartinashift/v0_2/V0_2_FRESH_TEST_RESERVE.json"

HOLDOUT_PROVINCES: Final[frozenset[str]] = frozenset(
    {"Zhejiang", "Fujian", "Jiangsu", "Shandong"})
SEED: Final[int] = 42
N_TEST: Final[int] = 3
N_VAL: Final[int] = 2

#: task registry: task_name -> (eo_sensor_family, eo_years, label_source_key)
#: label source per task frozen by LABEL_USAGE_POLICY_V1 license gate
#: (CM-SSM excluded from training: EXTERNAL_REFERENCE_ONLY).
TASKS: Final[dict[str, dict[str, Any]]] = {
    "ID_S2_CMSA2020": {"family": "s2", "eo_year": 2020, "label": "CMSA_2020"},
    "CY_S2_CMSA_2020to2021": {"family": "s2", "eo_year": 2021, "label": "CMSA_2021",
                              "train_task": "ID_S2_CMSA2020"},
    "ID_L8_GEODATA2020": {"family": "landsat", "eo_year": 2020, "label": "GEODATA_2020"},
    "CY_L8_GEODATA_2015to2020": {"family": "landsat", "eo_year": 2015,
                                 "label": "GEODATA_2015", "train_task": "ID_L8_GEODATA2020"},
    "XS_S2_GEODATA2020": {"family": "s2", "eo_year": 2020, "label": "GEODATA_2020",
                          "train_task": "ID_L8_GEODATA2020"},
    "S1_CMSA2020": {"family": "s1", "eo_year": 2020, "label": "CMSA_2020"},
    "SARFUSE_CMSA2020": {"family": "s2+s1", "eo_year": 2020, "label": "CMSA_2020"},
}


def build_roles() -> dict[str, Any]:
    reserve = json.load(open(RESERVE_JSON))
    reserve_ids = {m["cell_id"] for m in reserve["members"]}
    rows = list(csv.DictReader(open(PANEL_CSV)))
    dev = [r for r in rows if r["cell_id"] not in reserve_ids]
    assert len(dev) == 29, len(dev)

    holdout = sorted(r["cell_id"] for r in dev
                     if r["province"] in HOLDOUT_PROVINCES)
    core = [r for r in dev if r["province"] not in HOLDOUT_PROVINCES]
    assert len(core) == 11 and len(holdout) == 18, (len(core), len(holdout))

    # deterministic seeded assignment, positive-stratum aware (metadata
    # only: exclusive_stratum / agreement fields from the frozen panel CSV)
    core_sorted = sorted(core, key=lambda r: r["cell_id"])
    positives = [r for r in core_sorted
                 if r["any_positive"] == "True" and
                 (r["geo_both"] == "True" or r["cmsa_both"] == "True")]
    negatives = [r for r in core_sorted if r not in positives]
    rng = np.random.default_rng(SEED)
    pos_perm = [positives[i] for i in rng.permutation(len(positives))]
    neg_perm = [negatives[i] for i in rng.permutation(len(negatives))]

    # test: 1 positive-capable + 2 negatives; val: 1 positive + 1 negative
    test = [pos_perm[0]] + neg_perm[:2]
    val = [pos_perm[1]] + neg_perm[2:3]
    train = pos_perm[2:] + neg_perm[3:]
    assert len(train) == 6 and len(val) == 2 and len(test) == 3

    return {
        "split_id": "SPLIT_V1_SEED42_DEV29",
        "seed": SEED,
        "cells": {
            "train": sorted(r["cell_id"] for r in train),
            "validation": sorted(r["cell_id"] for r in val),
            "test": sorted(r["cell_id"] for r in test),
            "cross_region_holdout": holdout,
        },
        "cell_provinces": {r["cell_id"]: r["province"] for r in dev},
        "reserve_cells_sealed": sorted(reserve_ids),
        "holdout_provinces": sorted(HOLDOUT_PROVINCES),
        "assignment_rule": "seeded permutation of positive-capable vs "
                           "background core cells; holdout provinces excluded "
                           "from train/val/test; reserve untouched",
    }


def products_for_cell(cell_id: str, family: str, year: int,
                      obs_limit: int | None = None,
                      seed: int | None = None) -> list[str]:
    """Landed product ids for a cell/family/year (qa-pass only), ordered
    deterministically; obs_limit subsamples with an explicit seed (Track F)."""
    from dataset import export_index
    out = []
    for pid, e in export_index().items():
        if e["cell_id"] != cell_id or not e["qa_gate_pass"]:
            continue
        fam = {"landsat8": "landsat", "landsat7": "landsat",
               "sentinel2": "s2", "sentinel1": "s1"}[e["sensor"]]
        if fam != family or e["year"] != year:
            continue
        out.append(pid)
    out.sort()
    if obs_limit is not None and len(out) > obs_limit:
        rng = np.random.default_rng(seed if seed is not None else 2026)
        pick = rng.choice(len(out), size=obs_limit, replace=False)
        out = [out[i] for i in sorted(pick)]
    return out


def samples_for_task(task_name: str, role: str, roles: dict[str, Any],
                     obs_limit: int | None = None) -> list[dict[str, Any]]:
    """List of {cell_id, product_id, region} work items for a task/role."""
    t = TASKS[task_name]
    if role in ("train", "validation", "test"):
        cells = roles["cells"][role]
    elif role == "cross_region_holdout":
        cells = roles["cells"]["cross_region_holdout"]
    else:
        raise ValueError(role)
    items = []
    for cell_id in cells:
        region = roles["cell_provinces"][cell_id]
        pids = products_for_cell(cell_id, t["family"], t["eo_year"],
                                 obs_limit=obs_limit)
        for pid in pids:
            items.append({"cell_id": cell_id, "product_id": pid,
                          "region": region, "source_key": t["label"]})
    return items
