#!/usr/bin/env python3
"""Phase V P5 — paired arm comparisons (A3 vs A1, A3 vs A2) over seeds.

Honest tiny-n statistics, pre-registered in the P5 mandate:
  - per-seed paired deltas of frozen-threshold pooled holdout IoU/F1
  - effect size: mean delta + seed-spread; bootstrap CI over seed pairs
    (with n=2 the bootstrap percentile interval degenerates to the two
    observed values — reported as-is, NOT dressed up)
  - exact two-sided Wilcoxon signed-rank where n allows (n=2 -> minimum
    possible p = 0.25; n=1 -> undefined, reported NOT_COMPUTABLE)
Outputs: work/experiments_phase3/p5_multisource/PAIRED_COMPARISONS.json
"""
from __future__ import annotations

import datetime as dt
import itertools
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
EXP = REPO / "work/experiments_phase3/p5_multisource"


def _metric(arm: str, seed: int):
    if arm in ("A1", "A2"):
        sub = (f"B_unet_k100_clu_s{seed}_20261207" if arm == "A1"
               else f"B_dualhead_k100_clu_s{seed}_20261207")
        p = REPO / "work/experiments_phase3/b_scaling_v3" / sub / "metrics.json"
    else:
        sub = (f"MS_A3obshead_k100_s{seed}_20261208" if arm == "A3"
               else f"MS_A4pwsoft_k100_s{seed}_20261208")
        p = EXP / sub / "metrics.json"
    if not p.exists():
        return None
    m = json.load(open(p))
    pooled = m["holdout"]["thr_frozen"]["pooled"]
    return {"iou": pooled["iou"], "f1": pooled.get("f1"),
            "mean_per_cell_iou": pooled.get("mean_per_cell_iou"),
            "thr": m["val_thr_frozen"], "run_id": m["run_id"]}


def exact_wilcoxon_two_sided(deltas) -> dict:
    """Exact signed-rank distribution (no normal approximation)."""
    d = [x for x in deltas if x != 0]
    n = len(d)
    if n == 0:
        return {"statistic": None, "p_two_sided": 1.0, "n_nonzero": 0,
                "note": "all deltas zero"}
    ranks = np.argsort(np.abs(d)) + 1
    w_plus = sum(r for r, x in zip(ranks, d) if x > 0)
    all_w = [sum(c) for k in range(n + 1)
             for c in itertools.combinations(ranks, k)]
    obs = max(w_plus, sum(ranks) - w_plus)
    p = sum(1 for w in all_w if max(w, sum(ranks) - w) >= obs) / len(all_w)
    return {"w_plus": float(w_plus), "p_two_sided_exact": float(p),
            "n_nonzero": n,
            "note": "exact enumeration over all 2^n sign assignments"}


def paired_compare(a: str, b: str, seeds: list[int]) -> dict:
    out = {"a": a, "b": b, "seeds": seeds, "pairs": []}
    for metric in ("iou", "f1"):
        ds_ = []
        for s in seeds:
            ma, mb = _metric(a, s), _metric(b, s)
            if ma is None or mb is None:
                continue
            ds_.append(ma[metric] - mb[metric])
            out["pairs"].append({"seed": s, "metric": metric,
                                 f"{a}": ma[metric], f"{b}": mb[metric],
                                 "delta": ma[metric] - mb[metric]})
        if not ds_:
            out[metric] = {"status": "NOT_RUN"}
            continue
        mean = float(np.mean(ds_))
        rng = np.random.default_rng(42)
        boots = [float(np.mean(rng.choice(ds_, size=len(ds_), replace=True)))
                 for _ in range(20000)]
        out[metric] = {
            "deltas": ds_, "mean_delta": mean,
            "bootstrap_ci95_percentile": [float(np.percentile(boots, 2.5)),
                                          float(np.percentile(boots, 97.5))],
            "bootstrap_note": "n_seeds=%d — percentile interval is "
                              "degenerate at this n; reported as-is"
                              % len(ds_),
            "wilcoxon_exact": (exact_wilcoxon_two_sided(ds_)
                               if len(ds_) >= 2 else "NOT_COMPUTABLE (n=1)"),
        }
    return out


def main() -> None:
    seeds = [42, 17]
    doc = {"stage": "phase5_P5_paired_comparisons",
           "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
           "comparisons": {
               "A3_vs_A1": paired_compare("A3", "A1", seeds),
               "A3_vs_A2": paired_compare("A3", "A2", seeds),
           },
           "descriptive": {}}
    for arm in ("A1", "A2", "A3", "A4"):
        rows = {m: _metric(arm, s) for s in seeds for m in ("iou",)}
        have = {s: _metric(arm, s) for s in seeds}
        have = {s: v for s, v in have.items() if v}
        if have:
            doc["descriptive"][arm] = {
                "runs": {str(s): v for s, v in sorted(have.items())},
                "mean_iou": float(np.mean([v["iou"] for v in have.values()])),
                "seed_spread_iou": (float(np.ptp([v["iou"] for v in have.values()]))
                                    if len(have) > 1 else None),
                "n_seeds": len(have)}
    json.dump(doc, open(EXP / "PAIRED_COMPARISONS.json", "w"), indent=1)
    print(json.dumps(doc["descriptive"], indent=1))
    for key, cmp in doc["comparisons"].items():
        print(key, json.dumps(cmp.get("iou", {}), indent=1))


if __name__ == "__main__":
    main()
