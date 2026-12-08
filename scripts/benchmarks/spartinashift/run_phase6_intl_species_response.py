#!/usr/bin/env python3
"""Phase VI (P2 international research) — Priority 1: species-specific response depth.

Extends Phase V P6.2 (INTERNATIONAL_PRESENCE_ONLY_RESULTS.csv) WITHOUT re-running
GPU inference: the frozen checkpoint B_unet_k200_clu_s42_20261207 probability maps
saved in work/external/international_species/p6/p6_prob_maps.npz (10 cells x 26 S2
products, 30 m grids) and the per-point per-product probabilities in
p6_point_probs.json are reused directly on CPU.

New quantities (all presence-only / presence-background semantics; NO IoU, NO
specificity, NO FPR, NO accuracy — H3 HARD-3):
  1. per species x cell response distribution at point locations (percentiles),
     per product and pooled (mean over products per point);
  2. detection-vs-tolerance curves at {0,1,2,5} px x {0.30 frozen, 0.5} per
     species x cell (mean over products; per-product detail = Phase V CSV);
  3. presence-background separation per species x cell x product: response at
     points vs matched within-cell background sample (all valid pixels of the
     same cell/product EXCLUDING any pixel within 5 px (150 m) of ANY
     deduplicated occurrence point of ANY species in that cell; deterministic
     20k subsample, seed 42) — Mann-Whitney AUC (P(point > background)) with a
     1000-resample bootstrap CI over points. LABELED presence-background
     everywhere; background is environment context, never a negative label for
     segmentation metrics;
  4. permutation tests on per-point response ranks:
     (a) S. anglica vs S. alterniflora (cross-region — CONFOUNDED by region, reported as such);
     (b) within-UK contrasts (anglica / maritima / x townsendii; region-controlled);
     (c) US Pacific foliosa-vs-anglica (n=3 anglica — exploratory only, no formal test);
     (d) AU anglica vs x townsendii (n=6 — exploratory only);
     (e) anglica native-UK vs anglica invaded-AU (exploratory).
     Statistic: difference in mean rank (and mean response); 10,000 label
     permutations, seed 42, two-sided p.

Outputs (benchmarks/spartinashift/v1_benchmark/phase2/):
  PHASE_VI_INTL_SPECIES_RESPONSE_PROFILES.csv
  PHASE_VI_INTL_DET_TOL_CURVES.csv
  PHASE_VI_INTL_PRESENCE_BACKGROUND_AUC.csv
  PHASE_VI_INTL_PERMUTATION_TESTS.csv
Scratch: work/external/international_species/p6/p6vi_species_response.json
"""
from __future__ import annotations

import json
import os
from collections import defaultdict

import numpy as np

BASE = "/data/yingda/Spartina-Earth"
P6 = os.path.join(BASE, "work/external/international_species/p6")
PHASE2 = os.path.join(BASE, "benchmarks/spartinashift/v1_benchmark/phase2")

POINT_PROBS = json.load(open(os.path.join(P6, "p6_point_probs.json")))
CELL_POINTS = json.load(open(os.path.join(P6, "p6_cell_points.json")))
PROB = np.load(os.path.join(P6, "p6_prob_maps.npz"))

THR_FROZEN = float(POINT_PROBS["thr_frozen"])          # 0.30
TOLERANCES = [0, 1, 2, 5]                              # 30 m px
THRESHOLDS = [THR_FROZEN, 0.5]
SEED = 42
N_PERM = 10_000
N_BOOT = 1_000
BG_CAP = 20_000

SEMANTICS = {
    "US_ATLANTIC_GULF": "NATIVE_TARGET_SPECIES_S3_PRESENCE (points are never pixel truth)",
    "UK_NW_EUROPE": "DIFFERENT_SPECIES_NO_SOFT_POSITIVE (H3 OQ-3: no Spartina-clade soft positive)",
    "US_PACIFIC": "CONFOUNDER_RECORDED (native S. foliosa + invasive hybrid; OQ-4)",
    "AUSTRALIA": "NEGATIVE_CONTROL + ALTERNIFLORUS_MISID_CAVEAT (H1/H3; anglica is a different species)",
}
CELL_REGION = {c: cp["region"] for c, cp in CELL_POINTS.items()}
CELL_PRODUCTS = {c: [p["product_id"] for p in POINT_PROBS["cell_meta"][c]["products"]]
                 for c in POINT_PROBS["cell_meta"]}


def max_in_window(prob: np.ndarray, row: int, col: int, r: int) -> float:
    if r == 0:
        return float(prob[row, col])
    r0, r1 = max(0, row - r), min(prob.shape[0], row + r + 1)
    c0, c1 = max(0, col - r), min(prob.shape[1], col + r + 1)
    with np.errstate(all="ignore"):
        return float(np.nanmax(prob[r0:r1, c0:c1]))


def point_pixels(cell_id: str) -> list[dict]:
    """Project each in-grid point to (row, col) on the stored 30 m grid and attach the
    saved per-product at-point probabilities from p6_point_probs.json (matched by lat/lon)."""
    from pyproj import Transformer
    from rasterio.transform import Affine
    g = POINT_PROBS["cell_meta"][cell_id]["grid"]
    t = Affine(*g["transform"])
    tr = Transformer.from_crs("EPSG:4326", g["crs"], always_xy=True)
    H, W = g["height"], g["width"]
    saved = POINT_PROBS["point_probs"][cell_id]["points"]  # in-grid points, SAME ORDER as CELL_POINTS
    out = []
    k = 0
    for p in CELL_POINTS[cell_id]["points"]:
        x, y = tr.transform(p["lon"], p["lat"])
        col = int((x - t.c) / t.a)
        row = int((y - t.f) / t.e)
        if 0 <= row < H and 0 <= col < W:
            q = saved[k]
            k += 1
            assert q["concept"] == p["concept"], (cell_id, k, q["concept"], p["concept"])
            out.append({**p, "row": row, "col": col,
                        "per_product": {kk: float(v) for kk, v in q["per_product"].items()}})
    return out


def dilate(mask: np.ndarray, r: int = 5) -> np.ndarray:
    out = mask.copy()
    for dr in range(-r, r + 1):
        for dc in range(-r, r + 1):
            out |= np.roll(np.roll(mask, dr, axis=0), dc, axis=1)
    return out


def _avg_ranks(v: np.ndarray) -> np.ndarray:
    """Vectorized average ranks (1..n) with ties."""
    uniq, inv, counts = np.unique(v, return_inverse=True, return_counts=True)
    csum = np.concatenate([[0], np.cumsum(counts)])
    avg_uniq = (csum[:-1] + csum[1:] + 1) / 2.0
    return avg_uniq[inv]


def auc_mw(responses_pos: np.ndarray, responses_bg: np.ndarray) -> float:
    """Mann-Whitney AUC = P(random point response > random background response)."""
    allv = np.concatenate([responses_pos, responses_bg])
    n1 = len(responses_pos)
    avg = _avg_ranks(allv)
    return float((avg[:n1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * len(responses_bg)))


def perm_test(a: np.ndarray, b: np.ndarray, n_perm: int = N_PERM, seed: int = SEED) -> dict:
    """Two-sided permutation test on difference in mean rank (and mean response)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    obs_mean = float(a.mean() - b.mean())
    allv = np.concatenate([a, b])
    n1 = len(a)
    rk = _avg_ranks(allv)
    obs_rank = float(rk[:n1].mean() - rk[n1:].mean())
    rng = np.random.default_rng(seed)
    count_rank = count_mean = 0
    for _ in range(n_perm):
        p = rng.permutation(len(allv))
        count_rank += abs(rk[p[:n1]].mean() - rk[p[n1:]].mean()) >= abs(obs_rank)
        count_mean += abs(allv[p[:n1]].mean() - allv[p[n1:]].mean()) >= abs(obs_mean)
    return {"mean_a": round(float(a.mean()), 5), "median_a": round(float(np.median(a)), 5),
            "mean_b": round(float(b.mean()), 5), "median_b": round(float(np.median(b)), 5),
            "diff_mean_a_minus_b": round(obs_mean, 5),
            "diff_meanrank_a_minus_b": round(obs_rank, 4),
            "p_perm_rank_two_sided": round(count_rank / n_perm, 4),
            "p_perm_mean_two_sided": round(count_mean / n_perm, 4),
            "n_perm": n_perm}


def main() -> None:
    # ------------------------------------------------ point -> product responses
    # per cell: species -> list of (point_idx, per_product_probs dict, row, col)
    cells_pts = {c: point_pixels(c) for c in CELL_PRODUCTS}
    for c in CELL_PRODUCTS:
        n_grid = POINT_PROBS["point_probs"][c]["n_points_in_grid"]
        assert len(cells_pts[c]) == n_grid, (c, len(cells_pts[c]), n_grid)

    # ---- 1. response profiles per species x cell x product + pooled
    profiles = []   # per species x cell (pooled over products)
    profiles_prod = []  # per species x cell x product
    for cell_id in sorted(CELL_PRODUCTS):
        by_species = defaultdict(list)
        for p in cells_pts[cell_id]:
            by_species[p["concept"]].append(p)
        region = CELL_REGION[cell_id]
        for concept, plist in sorted(by_species.items()):
            with np.errstate(all="ignore"):
                pooled = np.nanmean(np.array([[p["per_product"][pid] for pid in CELL_PRODUCTS[cell_id]]
                                              for p in plist], dtype=float), axis=1)
            finite = pooled[np.isfinite(pooled)]
            rec = {"cell_id": cell_id, "region": region, "species_concept": concept,
                   "species_familiar": plist[0]["species_familiar"],
                   "semantics": SEMANTICS[region], "n_points": len(plist),
                   "n_points_finite_response": int(finite.size),
                   "mean": round(float(finite.mean()), 5) if finite.size else None,
                   "median": round(float(np.median(finite)), 5) if finite.size else None}
            for q in (10, 25, 75, 90, 99):
                rec[f"p{q}"] = round(float(np.percentile(finite, q)), 5) if finite.size else None
            rec["max"] = round(float(finite.max()), 5) if finite.size else None
            profiles.append(rec)
            for pid in CELL_PRODUCTS[cell_id]:
                with np.errstate(all="ignore"):
                    v = np.array([p["per_product"][pid] for p in plist], dtype=float)
                vf = v[np.isfinite(v)]
                prec = {"cell_id": cell_id, "region": region, "species_concept": concept,
                        "product_id": pid, "n_points": len(plist),
                        "n_points_finite_response": int(vf.size),
                        "mean": round(float(vf.mean()), 5) if vf.size else None,
                        "median": round(float(np.median(vf)), 5) if vf.size else None}
                for q in (10, 90, 99):
                    prec[f"p{q}"] = round(float(np.percentile(vf, q)), 5) if vf.size else None
                profiles_prod.append(prec)

    # ---- 2. detection-vs-tolerance curves per species x cell (mean over products)
    det_rows = []
    for cell_id in sorted(CELL_PRODUCTS):
        by_species = defaultdict(list)
        for p in cells_pts[cell_id]:
            by_species[p["concept"]].append(p)
        region = CELL_REGION[cell_id]
        for concept, plist in sorted(by_species.items()):
            for thr in THRESHOLDS:
                tname = "thr_frozen" if thr == THR_FROZEN else "thr05"
                row = {"cell_id": cell_id, "region": region, "species_concept": concept,
                       "n_points": len(plist), "threshold": thr, "thr_name": tname}
                for r in TOLERANCES:
                    fr = []
                    for pid in CELL_PRODUCTS[cell_id]:
                        pm = PROB[pid]
                        det = [max_in_window(pm, p["row"], p["col"], r) >= thr for p in plist]
                        fr.append(float(np.mean(det)))
                    row[f"det_frac_mean_over_products_r{r}px"] = round(float(np.mean(fr)), 4)
                det_rows.append(row)

    # ---- 3. presence-background AUC per species x cell x product (+ pooled)
    auc_rows = []
    for cell_id in sorted(CELL_PRODUCTS):
        pts = cells_pts[cell_id]
        by_species = defaultdict(list)
        for p in pts:
            by_species[p["concept"]].append(p)
        region = CELL_REGION[cell_id]
        # background excludes the 150 m buffer of ANY species' points in this cell
        anypt = np.zeros(PROB[CELL_PRODUCTS[cell_id][0]].shape, dtype=bool)
        for p in pts:
            anypt[p["row"], p["col"]] = True
        excl = dilate(anypt, 5)
        for pid in CELL_PRODUCTS[cell_id]:
            pm = PROB[pid]
            bg_pool = pm[np.isfinite(pm) & ~excl]
            rng = np.random.default_rng(SEED)
            if bg_pool.size > BG_CAP:
                bg_pool = rng.choice(bg_pool, size=BG_CAP, replace=False)
            for concept, plist in sorted(by_species.items()):
                pos = np.array([pm[p["row"], p["col"]] for p in plist], dtype=float)
                pos = pos[np.isfinite(pos)]
                if pos.size < 3 or bg_pool.size < 100:
                    continue
                auc = auc_mw(pos, bg_pool)
                boots = []
                b_rng = np.random.default_rng(SEED + 1)
                for _ in range(N_BOOT):
                    idx = b_rng.integers(0, pos.size, pos.size)
                    boots.append(auc_mw(pos[idx], bg_pool))
                auc_rows.append({
                    "cell_id": cell_id, "region": region, "species_concept": concept,
                    "product_id": pid, "semantics": SEMANTICS[region],
                    "metric": "presence-background AUC (P(point response > background response); "
                              "background = valid cell pixels >150 m from ANY occurrence point; "
                              "LABELED presence-background, NOT a segmentation negative set)",
                    "n_points": int(pos.size), "n_background": int(bg_pool.size),
                    "auc": round(auc, 4),
                    "auc_boot_ci95_lo": round(float(np.percentile(boots, 2.5)), 4),
                    "auc_boot_ci95_hi": round(float(np.percentile(boots, 97.5)), 4),
                    "mean_prob_points": round(float(pos.mean()), 5),
                    "mean_prob_background": round(float(bg_pool.mean()), 5),
                    "median_prob_points": round(float(np.median(pos)), 5),
                    "median_prob_background": round(float(np.median(bg_pool)), 5)})
        # pooled over products per species (background pooled the same way)
        for concept, plist in sorted(by_species.items()):
            pos = np.array([np.mean([p["per_product"][pid] for pid in CELL_PRODUCTS[cell_id]])
                            for p in plist], dtype=float)
            bg_all = []
            for pid in CELL_PRODUCTS[cell_id]:
                pm = PROB[pid]
                bg_all.extend(pm[np.isfinite(pm) & ~excl].tolist())
            bg_all = np.array(bg_all)
            rng = np.random.default_rng(SEED)
            if bg_all.size > BG_CAP:
                bg_all = rng.choice(bg_all, size=BG_CAP, replace=False)
            pos = pos[np.isfinite(pos)]
            if pos.size < 3 or bg_all.size < 100:
                continue
            auc = auc_mw(pos, bg_all)
            boots = []
            b_rng = np.random.default_rng(SEED + 1)
            for _ in range(N_BOOT):
                idx = b_rng.integers(0, pos.size, pos.size)
                boots.append(auc_mw(pos[idx], bg_all))
            auc_rows.append({
                "cell_id": cell_id, "region": region, "species_concept": concept,
                "product_id": "POOLED_OVER_PRODUCTS",
                "semantics": SEMANTICS[region],
                "metric": "presence-background AUC pooled over products (same background rule)",
                "n_points": int(pos.size), "n_background": int(bg_all.size),
                "auc": round(auc, 4),
                "auc_boot_ci95_lo": round(float(np.percentile(boots, 2.5)), 4),
                "auc_boot_ci95_hi": round(float(np.percentile(boots, 97.5)), 4),
                "mean_prob_points": round(float(pos.mean()), 5),
                "mean_prob_background": round(float(bg_all.mean()), 5),
                "median_prob_points": round(float(np.median(pos)), 5),
                "median_prob_background": round(float(np.median(bg_all)), 5)})

    # ---- 4. permutation tests on per-point response ranks
    # response = pooled mean prob over products per point (in-grid points with a
    # finite response on >=1 product; NaN = point lies on invalid pixels)
    resp = {}  # (cell, concept) -> array
    for cell_id in sorted(CELL_PRODUCTS):
        for p in cells_pts[cell_id]:
            with np.errstate(all="ignore"):
                v = np.nanmean([p["per_product"][pid] for pid in CELL_PRODUCTS[cell_id]])
            if np.isfinite(v):
                resp.setdefault((cell_id, p["concept"]), []).append(v)
    resp = {k: np.array(v) for k, v in resp.items()}

    def gather(cells: list[str], concept: str) -> np.ndarray:
        return np.concatenate([resp[(c, concept)] for c in cells if (c, concept) in resp])

    UK = ["IH10K-Z31N-R00566-C00048", "IH10K-Z31N-R00569-C00052",
          "IH10K-Z31N-R00576-C00038", "IH10K-Z31N-R00588-C00062"]
    US_ATL = ["IH10K-Z17N-R00362-C00060", "IH10K-Z18N-R00419-C00046"]
    US_PAC = ["IH10K-Z11N-R00360-C00048", "IH10K-Z11N-R00362-C00047"]
    AU = ["IH10K-Z55S-R00542-C00050", "IH10K-Z55S-R00572-C00039"]
    ANG, ALT, MAR, TWN, FOL = ("Sporobolus anglicus", "Sporobolus alterniflorus",
                               "Sporobolus maritimus", "Sporobolus townsendii",
                               "Sporobolus foliosus")
    tests = [
        ("anglica_vs_alterniflora_CROSS_REGION_CONFOUNDED",
         "S. anglica (UK+AU cells) vs S. alterniflora (US Atlantic cells); region/cell "
         "confound NOT controlled — descriptive contrast, never a species-difference claim",
         gather(UK + AU, ANG), gather(US_ATL, ALT)),
        ("anglica_vs_maritima_WITHIN_UK_region_controlled",
         "within-UK cells only; both different species from the model target (OQ-3)",
         gather(UK, ANG), gather(UK, MAR)),
        ("anglica_vs_townsendii_WITHIN_UK_region_controlled",
         "within-UK cells only", gather(UK, ANG), gather(UK, TWN)),
        ("maritima_vs_townsendii_WITHIN_UK_region_controlled",
         "within-UK cells only", gather(UK, MAR), gather(UK, TWN)),
        ("anglica_vs_maritima_Essex_cell_controlled",
         "single-cell Z31N-R00576 (anglica 192 / maritima 156 in-grid)",
         resp.get(("IH10K-Z31N-R00576-C00038", ANG), np.array([])),
         resp.get(("IH10K-Z31N-R00576-C00038", MAR), np.array([]))),
        ("anglica_vs_townsendii_Calais_cell_controlled",
         "single-cell Z31N-R00566 (anglica 323 / townsendii 1577 in-grid)",
         resp.get(("IH10K-Z31N-R00566-C00048", ANG), np.array([])),
         resp.get(("IH10K-Z31N-R00566-C00048", TWN), np.array([]))),
        ("anglica_nativeUK_vs_anglica_invadedAU_exploratory",
         "same species across native (UK) vs introduced (AU) cells; n=2 AU cells; "
         "descriptive only (I5 discipline)",
         gather(UK, ANG), gather(AU, ANG)),
        ("foliosa_vs_anglica_US_Pacific_n3_exploratory",
         "US Pacific cell Z11N-R00362: foliosa 161 vs anglica 3 in-grid points — "
         "n=3 makes a formal test meaningless; reported for completeness",
         resp.get(("IH10K-Z11N-R00362-C00047", FOL), np.array([])),
         resp.get(("IH10K-Z11N-R00362-C00047", ANG), np.array([]))),
        ("anglica_vs_townsendii_AU_exploratory_n6",
         "AU cell Z55S-R00572: anglica 14 vs townsendii 6 in-grid — exploratory",
         resp.get(("IH10K-Z55S-R00572-C00039", ANG), np.array([])),
         resp.get(("IH10K-Z55S-R00572-C00039", TWN), np.array([]))),
    ]
    perm_rows = []
    for name, note, a, b in tests:
        if a.size < 3 or b.size < 3:
            perm_rows.append({"test": name, "note": note, "n_a": int(a.size),
                              "n_b": int(b.size), "status": "NOT_RUN (n<3)"})
            continue
        r = perm_test(a, b)
        perm_rows.append({"test": name, "note": note, "n_a": int(a.size), "n_b": int(b.size),
                          "status": "RUN (presence-only response ranks)", **r})

    # ---- write outputs
    import csv
    def dump(rows, fname):
        if not rows:
            return
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(os.path.join(PHASE2, fname), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    dump(profiles, "PHASE_VI_INTL_SPECIES_RESPONSE_PROFILES.csv")
    dump(profiles_prod, "PHASE_VI_INTL_SPECIES_RESPONSE_PROFILES_PER_PRODUCT.csv")
    dump(det_rows, "PHASE_VI_INTL_DET_TOL_CURVES.csv")
    dump(auc_rows, "PHASE_VI_INTL_PRESENCE_BACKGROUND_AUC.csv")
    dump(perm_rows, "PHASE_VI_INTL_PERMUTATION_TESTS.csv")

    json.dump({"generated_note": "CPU-only reuse of Phase V saved probability maps "
               "(p6_prob_maps.npz, checkpoint B_unet_k200_clu_s42_20261207); no new inference",
               "presence_background_definition": "valid pixels >150 m (5 px) from ANY dedup "
               "occurrence point of ANY species in the same cell/product; LABELED "
               "presence-background; never used for IoU/FPR/specificity claims",
               "seed": SEED, "n_perm": N_PERM, "n_boot": N_BOOT, "bg_cap": BG_CAP,
               "profiles": profiles, "perm_tests": perm_rows},
              open(os.path.join(P6, "p6vi_species_response.json"), "w"), indent=1)

    # console headlines
    print("== response profiles (pooled nan-mean over products, per species x cell) ==")
    for r in profiles:
        fmt = lambda x: f"{x:.4f}" if x is not None else "  --"
        print(f"  {r['cell_id'][-16:]} {r['species_familiar'][:26]:26s} n={r['n_points']:5d} "
              f"(finite {r['n_points_finite_response']:5d}) "
              f"mean={fmt(r['mean'])} med={fmt(r['median'])} p90={fmt(r['p90'])}")
    print("== permutation tests ==")
    for r in perm_rows:
        if "p_perm_rank_two_sided" in r:
            print(f"  {r['test']}: n=({r['n_a']},{r['n_b']}) dMean={r['diff_mean_a_minus_b']:+.4f} "
                  f"dMeanRank={r['diff_meanrank_a_minus_b']:+.3f} "
                  f"p_rank={r['p_perm_rank_two_sided']}")
        else:
            print(f"  {r['test']}: {r['status']} (n={r['n_a']},{r['n_b']})")
    print("== presence-background AUC (pooled rows) ==")
    for r in auc_rows:
        if r["product_id"] == "POOLED_OVER_PRODUCTS":
            print(f"  {r['cell_id'][-16:]} {r['species_concept'][:26]:26s} "
                  f"AUC={r['auc']:.3f} CI[{r['auc_boot_ci95_lo']:.3f},{r['auc_boot_ci95_hi']:.3f}]")


if __name__ == "__main__":
    main()
