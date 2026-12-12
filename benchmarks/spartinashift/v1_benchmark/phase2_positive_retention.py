"""Phase II P0 H-DATA-03 + H-DATA-04 — positive-pixel retention and
training-batch distribution for the Track A task (ID_S2_CMSA2020, S2 2020,
CMSA_2020 labels), the task whose near-zero test IoU triggered Phase II.

Retention chain measured per (train cell x S2-2020 product):
  L0 label-support positives on the 30 m grid (fraction >= 0.90)
  L1 after binary_label (unchanged for positives by construction)
  L2 after EO valid mask (eval_mask & eo_valid)
  L3 after finite-feature filter (all S2 bands finite)
  L4 entering loss = L3 (deep: whole-cell tensors, no patch extraction;
     classical: all valid pixels; uniform --max-train-px subsampling
     preserves the ratio and is recorded from run summaries)

Also emits per-observation positive fraction stats (H-DATA-04) — for deep
training one observation IS one batch element (batch_size=2).

Outputs: phase2/POSITIVE_PIXEL_RETENTION.csv,
         phase2/TRAINING_BATCH_DISTRIBUTION.csv
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dataset import (LABEL_SOURCES, analysis_grid_for_cell,  # noqa: E402
                     binary_label, read_eo_on_grid, read_label_on_grid)
from tasks import build_roles, products_for_cell  # noqa: E402

TASK = "ID_S2_CMSA2020"
SRC = "CMSA_2020"


def main() -> int:
    roles = build_roles()
    train_cells = roles["cells"]["train"]
    ret_rows, obs_rows = [], []
    for cell in sorted(train_cells):
        grid = analysis_grid_for_cell(cell)
        lab = read_label_on_grid(cell, SRC, grid)
        frac, occ = lab["fraction"], lab["occ"]
        label, eval_mask = binary_label(frac, occ, LABEL_SOURCES[SRC]["family"])
        pos = label == 1
        l0 = int(pos.sum())
        l1 = int((pos & eval_mask).sum())
        pids = products_for_cell(cell, "s2", 2020)
        for pid in pids:
            eo = read_eo_on_grid(pid, grid)
            l2 = int((pos & eval_mask & eo["valid"]).sum())
            finite = np.isfinite(eo["bands"]).all(axis=0)
            l3 = int((pos & eval_mask & eo["valid"] & finite).sum())
            n_valid = int((eval_mask & eo["valid"] & finite).sum())
            ret_rows.append({
                "cell_id": cell, "product_id": pid,
                "L0_label_pos": l0, "L1_after_binary": l1,
                "L2_after_eo_valid": l2, "L3_after_finite": l3,
                "L4_into_loss": l3, "n_eval_px": n_valid,
                "pos_ratio": round(l3 / n_valid, 6) if n_valid else "",
                "keep_L0_to_L4": round(l3 / l0, 4) if l0 else "",
            })
            obs_rows.append({
                "cell_id": cell, "product_id": pid, "n_valid_px": n_valid,
                "n_pos_px": l3, "pos_frac": round(l3 / n_valid, 8) if n_valid else "",
                "empty_positive": int(l3 == 0),
            })
    with open(HERE / "POSITIVE_PIXEL_RETENTION.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ret_rows[0].keys()))
        w.writeheader(); w.writerows(ret_rows)
    with open(HERE / "TRAINING_BATCH_DISTRIBUTION.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(obs_rows[0].keys()))
        w.writeheader(); w.writerows(obs_rows)

    n = len(obs_rows)
    pf = [o["pos_frac"] for o in obs_rows if o["pos_frac"] != ""]
    summary = {
        "n_observations": n,
        "obs_with_zero_positives": sum(o["empty_positive"] for o in obs_rows),
        "pos_frac_mean": float(np.mean(pf)) if pf else None,
        "pos_frac_max": float(np.max(pf)) if pf else None,
        "label_pos_cells_L0_zero": sum(1 for r in ret_rows if r["L0_label_pos"] == 0),
        "total_L4_positives_into_loss": sum(r["L4_into_loss"] for r in ret_rows),
        "total_L0_positives": sum(r["L0_label_pos"] for r in ret_rows),
    }
    print(json.dumps(summary, indent=1))
    json.dump(summary, open(HERE / "POSITIVE_RETENTION_SUMMARY.json", "w"), indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
