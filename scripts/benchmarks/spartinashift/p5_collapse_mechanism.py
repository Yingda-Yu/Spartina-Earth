#!/usr/bin/env python3
"""Phase V P5 — soft-supervision collapse mechanism, numeric verification.

Verifies the C3 calibration-mismatch account of the C2_soft collapse using
ONLY the recorded pool statistics (no training, no GPU):

  C2_soft loss (phase5_c2_supervision.c2_bce_soft):
      per-pixel  L(p; t) = w(t) * BCE(t, p),  w(t) = t*pw + (1-t),  pw = 31.267
  Pooled convex minimiser (calibration point):
      p* = E[w t] / (E[w t] + E[w (1-t)])
         = [pw E[t^2] + E[t] - E[t^2]] /
           [pw E[t^2] + E[t] - E[t^2] + pw (E[t] - E[t^2]) + (1-t)^2 mean]
  Recalibrated pw for a target fixed point p*_tgt solves the same equation
  in pw (used for the A4 arm; C3 pre-registered p*_tgt = 0.5 -> pw ~ 104).
"""
import json

C2 = json.load(open("work/experiments_phase3/c2_supervision/C2_soft_s42/summary.json"))
ps = C2["supervision"]["pool_stats"]
E_t = ps["mean_soft_target"]                    # 0.029184 over 21,058,795 px
ratio = 0.65                                    # C3 recorded E[t^2]/E[t] ~= 0.65
pw_c2 = C2["pos_weight"]                        # 31.267 (binary n_neg/n_pos)
n_train_px = ps["n_soft_px"]
n_pos_px = C2["n_train_pos_px"]
n_neg_px = C2["n_train_neg_px"]
pi_train = n_pos_px / n_train_px                # binary positive prior

E_t2 = ratio * E_t
A = lambda pw: pw * E_t2 + E_t - E_t2           # E[w t]
Bm = lambda pw: pw * (E_t - E_t2) + 1 - 2 * E_t + E_t2   # E[w (1-t)]

p_star = A(pw_c2) / (A(pw_c2) + Bm(pw_c2))
pw_p05 = (1 - 3 * E_t + 2 * E_t2) / (2 * E_t2 - E_t)     # solve p* = 0.5
# fixed-point check
p_check = A(pw_p05) / (A(pw_p05) + Bm(pw_p05))

# C3 rescore evidence: IoU peak thresholds (extended grid) from summary json
C3 = json.load(open("benchmarks/spartinashift/v1_benchmark/phase2/C3_SOFT_RESCORE_SUMMARY.json"))
runs = {}
for r in C3["runs"]:
    res = r["results"]["cmsa2020_binary"]
    rows = res["curve"]
    best = res["best"]
    runs[r["run_id"]] = {"best_thr": best["best_threshold"],
                         "best_iou": best["best_iou_pooled"],
                         "best_ppf": best["best_ppf_pooled"],
                         "frozen_thr_iou": [x["iou_pooled"] for x in rows
                                            if x["threshold"] == 0.3][0]}

out = {
    "stage": "phase5_P5_collapse_mechanism_verification",
    "inputs": {"C2_soft_s42_summary": "work/experiments_phase3/c2_supervision/C2_soft_s42/summary.json",
               "C3_SOFT_RESCORE_SUMMARY": "benchmarks/spartinashift/v1_benchmark/phase2/C3_SOFT_RESCORE_SUMMARY.json"},
    "recorded_pool_stats": {"E_t": E_t, "E_t2_over_E_t": ratio, "E_t2": E_t2,
                            "pw_c2": pw_c2, "n_soft_px": n_train_px,
                            "binary_pos_prior_train": pi_train,
                            "pct_soft_ge_0.5": ps["pct_soft_ge_0.5"]},
    "verification": {
        "fixed_point_p_star_pw31.267": p_star,
        "matches_C3_p_star_approx_0.32": abs(p_star - 0.32) < 0.02,
        "pw_for_p_star_0.5": pw_p05,
        "fixed_point_at_pw_rec": p_check,
        "pw_rec_vs_C3_estimate_104": {"pw_rec": pw_p05, "c3_estimate": 104,
                                      "note": "pw=104 corresponds to E[t^2]/E[t]=0.6567 "
                                              "on the C3 pool; formula identical, "
                                              "pool-exact E[t^2] was never recorded"},
        "interpretation": {
            "frozen_grid": [0.30, 0.70],
            "p_star_inside_frozen_grid": 0.30 <= p_star <= 0.70,
            "mechanism": "the pooled weighted-BCE optimum drives predicted "
                         "probability mass to p* ~= 0.32, the TOP of the "
                         "useful operating range: thresholds >= 0.30-0.35 "
                         "sit AT/ABOVE the calibration point, so the frozen "
                         "grid cannot separate positives; the model behaves "
                         "like a near-constant p ~= p* map (holdout pos "
                         "prior ~1.25% << p*), yielding huge FP and IoU "
                         "<= 0.012 at every frozen threshold",
            "why_recalibration_is_the_minimal_fix": "moving pw so p* enters "
                         "the interior of the frozen grid (p* = 0.5) restores "
                         "threshold separability WITHOUT touching the soft "
                         "target definition, loss family, or schedule — the "
                         "single-difference retrain C3 authorised",
        },
    },
    "C3_rescore_best_thr_per_seed": runs,
}
json.dump(out, open("work/experiments_phase3/p5_multisource/COLLAPSE_MECHANISM_VERIFICATION.json", "w"), indent=1)
print(json.dumps(out["verification"], indent=1)[:1400])
print("C3 best-thr per seed:", {k: (v["best_thr"], round(v["best_iou"], 4)) for k, v in runs.items()})
