#!/usr/bin/env python3
"""PRE-REGISTERED fixed-holdout dataset scaling round (V2, post-pilot).

Implements the design frozen in phase2/DATASET_SCALING_ANALYSIS.md §4:
  - Universe: all landed positive-bearing units under the CMSA_2020 task
    = panel dev-train cells (P1, v1 benchmark) + pilot-83 cells with >=1
    binary-positive pixel on >=1 landed QA-passed S2 product. P2/P3/P4/P5
    cells never enter the universe (P2 reserved for early stopping,
    P3 quarantined, P4 sealed, P5 gold).
  - Holdout: seeded 20% sample of universe cells (FREEZE_SEED=2026),
    frozen to work/experiments_phase3/scaling_v2/holdout_freeze.json
    (sha256-anchored) BEFORE any training. Identical holdout for every k.
  - Training subset: k = 5/10/20/50/100/200 positive cells, ranked by
    positive-pixel count descending (ties by cell_id) — same ranking
    convention as the phase-3 learning curve. Unreachable k recorded as
    DATA_BOUND_NOT_RUN (never fabricated).
  - Recipe: Phase II best (U-Net / bce_w / balanced sampling), seeds
    42/17/2026; train-pool-only normalization and pos_weight; early
    stopping on the standing P2 positive validation cells; fixed 0.5
    threshold (same convention as the phase-3 curve, for comparability).
  - Report: pooled + per-cell IoU on the frozen holdout for every k.
  - Spatial isolation: universe cells are distinct 10 km grid cells
    (>=9.8 km center separation, registry v2 leakage audit), so the
    standing 250 m buffer rule is satisfied by construction.

No test-cell contact; no Reserve access. The panel loader is reused via
pilot_data.unified_load_sample (patched into phase3_scaling).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dataset as ds
import phase3_scaling as p3
import pilot_data as pd_
from dataset import (analysis_grid_for_cell, apply_normalization,
                     compute_band_statistics, load_sample)
from evaluate import per_cell_metrics
from tasks import build_roles, samples_for_task
from phase2_controlled_learning import (obs_positive_counts, pos_split)

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/scaling_v2"
EXP.mkdir(parents=True, exist_ok=True)
FREEZE = EXP / "holdout_freeze.json"
OUT = HERE / "phase2" / "DATASET_SCALING_V2_RESULTS.csv"

FREEZE_SEED = 2026
HOLDOUT_FRACTION = 0.2
KS = [5, 10, 20, 50, 100, 200]
SEEDS = [42, 17, 2026]
THR = 0.5
TASK = "ID_S2_CMSA2020"
SOURCE_KEY = "CMSA_2020"

# route every trainer's data loading through the unified dispatcher
p3.load_sample = pd_.unified_load_sample

REGION_BY_SEGMENT = {
    "BOHAI_YELLOW_SEA": "Bohai_Sea", "YELLOW_SEA": "Yellow_Sea",
    "EAST_CHINA_SEA": "East_China_Sea", "SOUTH_CHINA_SEA": "South_China_Sea",
}


def git_sha():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO)).decode().strip()
    except Exception:
        return "unknown"


def pilot_items_with_pos():
    """(items, n_pos_per_cell) for pilot cells, matching the phase-3
    convention: only positive-bearing PRODUCTS enter the item pool
    (n_pos = binary-positive pixels within eval&valid, byte-level check
    at freeze time); n_pos_per_cell accumulates over those products."""
    cand = []
    for pid, entry in sorted(pd_.pilot_index().items()):
        if entry["sensor"] != "sentinel2":
            continue
        cid = entry["cell_id"]
        seg = next(r["coastal_segment"] for r in
                   csv_pilot_cells() if r["cell_id"] == cid)
        cand.append({"cell_id": cid, "product_id": pid,
                     "source_key": SOURCE_KEY,
                     "region": REGION_BY_SEGMENT[seg]})
    items, prod_pos, n_pos = [], {}, {}
    for it in cand:
        s = pd_.load_pilot_sample(it["cell_id"], it["product_id"],
                                  it["source_key"], it["region"])
        n = int(((s.label == 1) & s.eval_mask).sum())
        prod_pos[(it["cell_id"], it["product_id"])] = n
        if n > 0:
            items.append(it)
            n_pos[it["cell_id"]] = n_pos.get(it["cell_id"], 0) + n
    return items, n_pos


_PCELLS = None


def csv_pilot_cells():
    global _PCELLS
    if _PCELLS is None:
        import csv
        with open(REPO / "datasets/spartinaset/spartinaset_pilot83_cells.csv") as f:
            _PCELLS = list(csv.DictReader(f))
    return _PCELLS


def build_universe():
    roles = build_roles()
    counts = obs_positive_counts(roles)
    items = samples_for_task(TASK, "train", roles)
    pos_items = pos_split(items, counts)
    per_cell = {}
    for c in counts:
        per_cell[c["cell_id"]] = per_cell.get(c["cell_id"], 0) + c["n_pos"]
    universe = [{"cell_id": c, "leg": "panel", "n_pos": per_cell[c]}
                for c in sorted(per_cell) if per_cell[c] > 0]
    universe_ids = {u["cell_id"] for u in universe}

    pilot_items, pilot_pos = pilot_items_with_pos()
    for cid, n in sorted(pilot_pos.items()):
        if n > 0 and cid not in universe_ids:
            universe.append({"cell_id": cid, "leg": "pilot", "n_pos": n})
        elif cid in universe_ids:
            raise RuntimeError(f"{cid}: panel and pilot leg collide")

    val_items = samples_for_task(TASK, "validation", roles)
    val_pos_items = []
    for it in val_items:
        s = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                        it["region"])
        if (s.label == 1).any():
            val_pos_items.append(it)
    return universe, pos_items, pilot_items, val_pos_items


def freeze_holdout(universe, val_cells):
    """Frozen once; refuses silent re-freeze (pre-registration)."""
    rng = np.random.default_rng(FREEZE_SEED)
    ids = sorted(u["cell_id"] for u in universe)
    perm = rng.permutation(len(ids))
    n_hold = max(1, int(round(HOLDOUT_FRACTION * len(ids))))
    holdout = sorted(ids[i] for i in perm[:n_hold])
    doc = {
        "design": "DATASET_SCALING_ANALYSIS.md §4 (pre-registered fixed-holdout)",
        "generated_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        "git_sha": git_sha(),
        "freeze_seed": FREEZE_SEED, "holdout_fraction": HOLDOUT_FRACTION,
        "ks": KS, "seeds": SEEDS, "threshold": THR,
        "task": TASK, "source_key": SOURCE_KEY,
        "recipe": "unet/bce_w/balanced; train-pool-only stats; "
                  "early stop on P2 positive val cells",
        "universe": sorted(universe, key=lambda u: u["cell_id"]),
        "holdout_cells": holdout,
        "val_cells": sorted({v["cell_id"] for v in val_cells}),
    }
    # checksum over the scientific content only (volatile fields excluded
    # so the freeze is verifiable across runs)
    blob = json.dumps({k: v for k, v in doc.items()
                       if k not in ("generated_utc", "git_sha")},
                      sort_keys=True).encode()
    doc["freeze_sha256"] = hashlib.sha256(blob).hexdigest()
    if FREEZE.exists():
        old = json.load(open(FREEZE))
        assert old["freeze_sha256"] == doc["freeze_sha256"], \
            "universe changed after freeze — refusing; existing freeze kept"
        return old
    json.dump(doc, open(FREEZE, "w"), indent=1)
    print("FROZEN holdout:", FREEZE, "n_holdout:", len(holdout),
          "sha:", doc["freeze_sha256"][:16])
    return doc


def eval_holdout(model, hold_samples, stats, pad_hw):
    from train import pad_to_size
    rows = []
    model.eval()
    with torch.no_grad():
        for s in hold_samples:
            x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
            label = s.label.astype(np.float32)
            label[s.label == 255] = -1.0
            h = ((max(x.shape[1], pad_hw[0]) + 31) // 32) * 32
            w = ((max(x.shape[2], pad_hw[1]) + 31) // 32) * 32
            xt, yt, vt = pad_to_size(
                torch.from_numpy(x.copy()),
                torch.from_numpy(label.copy()),
                torch.from_numpy(s.eval_mask.astype(np.float32)), h, w)
            logits = model(xt[None].to(DEVICE)).squeeze(1)
            prob = torch.sigmoid(logits.float()).cpu().numpy()[0][
                :s.label.shape[0], :s.label.shape[1]]
            mask = s.eval_mask & (s.label != 255)
            if mask.sum() and ((s.label == 1) & mask).any():
                m = per_cell_metrics(prob, s.label.astype(int), mask, THR)
                rows.append({"cell_id": s.cell_id,
                             **{k: m[k] for k in ("tp", "fp", "fn", "iou")}})
    return rows


DEVICE = p3.DEVICE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ks", default=",".join(map(str, KS)))
    ap.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    ap.add_argument("--max-epochs", type=int, default=40)
    a = ap.parse_args()

    universe, pos_items, pilot_items, val_pos_items = build_universe()
    doc = freeze_holdout(universe, val_pos_items)
    holdout = set(doc["holdout_cells"])
    all_items = pos_items + pilot_items

    n_pos_cell = {u["cell_id"]: u["n_pos"] for u in doc["universe"]}
    ranked = sorted((u["cell_id"] for u in doc["universe"]
                     if u["cell_id"] not in holdout),
                    key=lambda c: (-n_pos_cell[c], c))
    hold_items = [i for i in all_items if i["cell_id"] in holdout]
    print(f"universe={len(doc['universe'])} (panel="
          f"{sum(1 for u in doc['universe'] if u['leg']=='panel')}, pilot="
          f"{sum(1 for u in doc['universe'] if u['leg']=='pilot')}) "
          f"holdout={len(holdout)} train-eligible={len(ranked)}")

    rows = []
    for k in [int(x) for x in a.ks.split(",")]:
        if k > len(ranked):
            rows.append({"run_id": f"FHS_k{k}", "k_units": k,
                         "status": "DATA_BOUND_NOT_RUN",
                         "note": f"train-eligible positive cells = {len(ranked)}"})
            print(rows[-1], flush=True)
            continue
        tr_cells = ranked[:k]
        tr = [i for i in all_items if i["cell_id"] in tr_cells]
        # training-side stats (identical call to train_balanced)
        tr_samples = [pd_.unified_load_sample(i["cell_id"], i["product_id"],
                                              i["source_key"], i["region"])
                      for i in tr]
        stats = compute_band_statistics(tr_samples)
        hold_samples = [pd_.unified_load_sample(i["cell_id"], i["product_id"],
                                                i["source_key"], i["region"])
                        for i in hold_items]
        for seed in [int(x) for x in a.seeds.split(",")]:
            run_id = f"FHS_k{k}_s{seed}"
            resume = EXP / run_id / "summary.json"
            if resume.exists():
                s_old = json.load(open(resume))
                rows.append({"run_id": run_id, "k_units": k, "seed": seed,
                             "status": "OK",
                             "best_val_poscell_iou":
                                 s_old["best_val_poscell_iou"],
                             "holdout_iou_pooled":
                                 s_old["holdout_iou_pooled"],
                             "n_holdout_cells": len(holdout),
                             "freeze_sha256": doc["freeze_sha256"]})
                print("resumed", run_id, flush=True)
                continue
            t0 = time.time()
            model, best_state, best_val, history = p3.train_balanced(
                run_id, tr, seed, max_epochs=a.max_epochs,
                val_items=val_pos_items)
            pooled, per_cell_iou = None, {}
            if best_state is not None:
                model.load_state_dict(best_state)
                hold_rows = eval_holdout(model, hold_samples, stats,
                                         p3_pad(tr + val_pos_items))
                tp = sum(r["tp"] for r in hold_rows)
                fp = sum(r["fp"] for r in hold_rows)
                fn = sum(r["fn"] for r in hold_rows)
                pooled = tp / (tp + fp + fn) if (tp + fp + fn) else None
                per_cell_iou = {r["cell_id"]: r["iou"] for r in hold_rows}
            d = EXP / run_id
            d.mkdir(parents=True, exist_ok=True)
            if best_state is not None:
                torch.save({"state_dict": best_state}, d / "ckpt.pt")
            summary = {
                "run_id": run_id, "k_units": k, "seed": seed,
                "freeze_sha256": doc["freeze_sha256"],
                "freeze_file": str(FREEZE),
                "train_cells": tr_cells,
                "holdout_cells": sorted(holdout),
                "recipe": doc["recipe"], "threshold": THR,
                "git_sha": git_sha(),
                "dataset_checksum": dataset_checksum(tr),
                "split_checksum": p3.split_checksum(tr),
                "best_val_poscell_iou": best_val,
                "holdout_iou_pooled": pooled,
                "holdout_iou_per_cell": per_cell_iou,
                "history": history, "wall_sec": round(time.time() - t0, 1),
            }
            json.dump(summary, open(d / "summary.json", "w"), indent=1)
            rows.append({"run_id": run_id, "k_units": k, "seed": seed,
                         "status": "OK",
                         "best_val_poscell_iou": best_val,
                         "holdout_iou_pooled": pooled,
                         "n_holdout_cells": len(holdout),
                         "freeze_sha256": doc["freeze_sha256"]})
            print(rows[-1], flush=True)
    with open(OUT, "w", newline="") as f:
        import csv
        fieldnames = []
        for r in rows:
            for key in r:
                if key not in fieldnames:
                    fieldnames.append(key)
        w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)


def dataset_checksum(items):
    """Dispatcher-aware sha256 over sorted 'label_path:sha256' per item
    (same convention as phase2_controlled_learning.dataset_checksum)."""
    lines = []
    for it in sorted(items, key=lambda d: (d["cell_id"], d["product_id"])):
        p = (pd_.pilot_label_support_path(it["cell_id"], it["source_key"])
             if it["product_id"].startswith("P83_")
             else ds.label_support_path(it["cell_id"], it["source_key"]))
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        lines.append(f"{p.name}:{h.hexdigest()}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def p3_pad(items):
    """Common pad target across items (same rule as train_balanced)."""
    H = W = 0
    for it in items:
        g = (pd_.pilot_analysis_grid_for_cell(it["cell_id"])
             if it["product_id"].startswith("P83_")
             else analysis_grid_for_cell(it["cell_id"]))
        H, W = max(H, g["height"]), max(W, g["width"])
    return ((H + 31) // 32) * 32, ((W + 31) // 32) * 32


if __name__ == "__main__":
    main()
