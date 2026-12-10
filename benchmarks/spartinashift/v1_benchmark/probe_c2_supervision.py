#!/usr/bin/env python3
"""Sanity probe for phase5_c2_supervision (no training): verify universe/
freeze/checksum identity vs the V2 matrix and inspect supervision maps."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import phase5_c2_supervision as c2
import phase3_fixed_holdout_scaling as fhs
from phase2_controlled_learning import split_checksum

REPO = c2.REPO

universe, pos_items, pilot_items, val_pos_items = c2.build_universe_cached()
doc = fhs.freeze_holdout(universe, val_pos_items)
holdout = set(doc["holdout_cells"])
tr_items = [i for i in pos_items + pilot_items if i["cell_id"] not in holdout]
tr_cells = sorted({i["cell_id"] for i in tr_items})

v2 = json.load(open(c2.V2_ANCHOR))
d_ck = fhs.dataset_checksum(tr_items)
s_ck = split_checksum(tr_items)
print("freeze match:", doc["freeze_sha256"] == v2["freeze_sha256"])
print("dataset_checksum match:", d_ck == v2["dataset_checksum"], d_ck[:16])
print("split_checksum match:", s_ck == v2["split_checksum"], s_ck[:16])
print("n_train_cells:", len(tr_cells), "n_train_items:", len(tr_items))
print("n_val_pos_items:", len(val_pos_items))

# all 10 support files present for every training cell?
missing = []
for cid in tr_cells:
    for _name, fname, _fam in c2.SUPPORT_FILES:
        pilot = cid in c2.fhs_pilot_ids()
        sdir = (c2.pd_.PILOT_LABELS_DIR / cid.removeprefix("CNA10K-")
                if pilot else c2.ds.LABELS_DIR / cid.removeprefix("CNA10K-"))
        if not (sdir / fname).exists():
            missing.append((cid, fname))
print("missing supports:", missing if missing else "NONE")

# supervision maps on one pilot + one panel training cell
panel_tr = [c for c in tr_cells if c not in c2.fhs_pilot_ids()]
pilot_tr = [c for c in tr_cells if c in c2.fhs_pilot_ids()]
print("panel train cells:", panel_tr)
probe_cells = [pilot_tr[0], panel_tr[0]]
for cid in probe_cells:
    sm = c2.supervision_maps(cid)
    ca, va = c2.cell_masks(cid, "CMSA_2020")
    dom = va & (ca != 255)
    a = sm["agree_a"][dom]
    print(f"-- {cid} (head a / CMSA_2020 target) domain={int(dom.sum())}px")
    print("   agree hist 0..10:", np.bincount(a, minlength=11).tolist())
    print("   pct agree<5:", round(float((a < 5).mean()), 4),
          " mean weight:", round(float((a / 10).mean()), 4))
    sv = sm["soft_valid"]
    t = sm["soft"][sv]
    print(f"   soft domain={int(sv.sum())}px mean={t.mean():.4f} "
          f"pct>=0.5={float((t >= 0.5).mean()):.4f} "
          f"max={t.max():.4f}")
    # target-vs-map alignment: the CMSA target must equal the CMSA_2020
    # source's own binary mask contribution (agree_a >= 1 wherever target
    # positive and the source itself is valid)
    self_ok = bool(((sm["agree_a"] >= 1) | ~va)[dom & (ca == 1)].all())
    print("   self-source contributes (agree>=1 on positives):", self_ok)
print("PROBE OK")
