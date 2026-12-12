#!/usr/bin/env python3
"""Phase IX C3 data layer: matched within-2020 multi-observation stacking.

Given a cell and its E/M/L S2+S1 product ids, load each observation on the
REFERENCE 30 m analysis grid and align by shape/transform.  The Phase VIII
products for a cell share a grid (audited), but this module still asserts
shape equality and records any mismatch instead of silently resampling.

Two feature layouts are supported:
  T1_SUMMARY: per-band mean, max, min across available observations plus
              one observation-count channel (6 bands * 3 + 1 = 19 channels
              for the 6-band fusion input; 13 for 4-band optical)
  T2_POOL:    raw per-observation channels stacked in fixed E/M/L order with
              an availability mask per slot (6*3 + 3 = 21 channels)

Labels/validity come from the FIRST observation (all share the same CMSA
reference grid); later observations must have identical label shape.
This module does NOT invent observations: missing tertiles stay masked.
"""

from __future__ import annotations

import numpy as np

BANDS = ("B2", "B3", "B4", "B8", "VV", "VH")


class TemporalGridMismatch(RuntimeError):
    pass


def stack_observations(samples: list, mode: str = "T1_SUMMARY"):
    """samples: list of Phase-VII-style Sample objects in E/M/L order.

    Returns dict with x (C,H,W), label, eval_mask, n_obs, slot_mask.
    Normalization is intentionally NOT applied here: callers must use the
    same train-pool statistics convention as the source runner, fit on the
    training observations only.  For summary mode, per-observation
    normalized arrays should be passed instead of raw DN; this function
    operates on whatever x arrays it receives.
    """
    if not samples:
        raise ValueError("no observations")
    ref = samples[0]
    shape = ref.x.shape[1:]
    for s in samples[1:]:
        if s.x.shape[1:] != shape:
            raise TemporalGridMismatch(
                f"{s.product_id}: {s.x.shape[1:]} != {shape}")
        if s.label.shape != ref.label.shape:
            raise TemporalGridMismatch("label grid mismatch across obs")
    arrs = [np.asarray(s.x, dtype=np.float32) for s in samples]
    slot_mask = np.ones((len(arrs),), dtype=np.float32)
    if mode == "T2_POOL":
        c = arrs[0].shape[0]
        # fixed 3 slots; zero-fill missing (masked by slot flags)
        while len(arrs) < 3:
            arrs.append(np.zeros_like(arrs[0]))
            slot_mask = np.concatenate([slot_mask, [0.0]])
        x = np.concatenate(arrs[:3], axis=0)
        flags = np.broadcast_to(
            slot_mask[:3, None, None], (3, shape[0], shape[1])).copy()
        x = np.concatenate([x, flags], axis=0)
    elif mode == "T1_SUMMARY":
        stack = np.stack(arrs, axis=0)  # T,C,H,W
        mean = np.nanmean(stack, axis=0)
        mx = np.nanmax(stack, axis=0)
        mn = np.nanmin(stack, axis=0)
        count = np.isfinite(stack).sum(axis=0)[:1] / max(len(arrs), 1)
        x = np.concatenate([mean, mx, mn, count], axis=0)
    else:
        raise ValueError(mode)
    return {"x": x, "label": ref.label, "eval_mask": ref.eval_mask,
            "n_obs": len(samples), "slot_mask": slot_mask,
            "product_ids": [s.product_id for s in samples]}
