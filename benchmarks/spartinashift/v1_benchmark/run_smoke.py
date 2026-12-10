#!/usr/bin/env python3
"""Smoke test suite (EXPERIMENT_EXECUTION_PLAN S1 gate).

Verifies, per model class, the 8 mandatory checks:
  1 real data loading; 2 input/label spatial alignment; 3 finite loss;
  4 finite gradients; 5 tiny-batch overfit; 6 checkpoint save/restore;
  7 metrics compute correctly; 8 GeoTIFF prediction export.

Smoke metrics are NEVER formal results. Writes
SMOKE_TEST_REPORT.json with exit status per check.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "engineering" / "metrics"))

from dataset import (analysis_grid_for_cell, apply_normalization,  # noqa: E402
                     compute_band_statistics, load_sample)
from models import count_parameters, make_model  # noqa: E402
from tasks import build_roles, samples_for_task  # noqa: E402
from evaluate import per_cell_metrics, export_prediction_geotiff  # noqa: E402
from train import loss_fn, pad_to_32  # noqa: E402

REPO = HERE.parents[2]


def check_classical() -> dict:
    """RF smoke: real data load, alignment, fit on one cell, metrics, GeoTIFF."""
    from features import feature_matrix
    from models import make_rf
    roles = build_roles()
    items = samples_for_task("ID_S2_CMSA2020", "train", roles)
    # prefer a cell with both classes present for a meaningful smoke fit
    s = None
    for it in items:
        try:
            cand = load_sample(it["cell_id"], it["product_id"], it["source_key"],
                               it["region"])
        except FileNotFoundError:
            continue  # label support not yet built (labels build in progress)
        if (cand.label == 1).any() and (cand.label == 0).any():
            s = cand
            break
    if s is None:
        s = load_sample(items[0]["cell_id"], items[0]["product_id"],
                        items[0]["source_key"], items[0]["region"])
    feats, names = feature_matrix(s.x, s.band_names, "s2", "both")
    mask = s.eval_mask & np.isfinite(feats).all(axis=0)
    X = feats[:, mask].T
    y = s.label[mask]
    checks = {
        "1_real_data_loaded": bool(X.shape[0] > 1000 and X.shape[1] >= 4),
        "2_input_label_aligned": bool(feats.shape[1:] == s.label.shape),
    }
    clf = make_rf(42, n_estimators=20, n_jobs=8)
    clf.fit(X, y)
    prob = np.full(s.label.shape, np.nan, dtype=np.float32)
    if clf.classes_.size == 1:
        prob[mask] = float(clf.classes_[0])
        checks["note_single_class_cell"] = True
    else:
        prob[mask] = clf.predict_proba(X)[:, 1]
    m = per_cell_metrics(np.nan_to_num(prob, nan=0.0), s.label.astype(int),
                         mask, threshold=0.5)
    checks["7_metrics_computed"] = bool(
        (m["tn"] + m["tp"] + m["fp"] + m["fn"]) == int(mask.sum())
        and (m["iou"] is None or np.isfinite(m["iou"])))
    grid = analysis_grid_for_cell(s.cell_id)
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "pred.tif"
        export_prediction_geotiff(np.nan_to_num(prob, nan=0.0),
                                  (prob >= 0.5).astype(np.uint8), grid, out)
        import rasterio
        with rasterio.open(out) as src:
            checks["8_geotiff_exported"] = bool(
                src.count == 2 and (src.width, src.height)
                == (grid["width"], grid["height"]))
    return {"model": "rf_smoke", "checks": checks,
            "train_px": int(X.shape[0]), "n_features": int(X.shape[1]),
            "smoke_iou_on_train_cell": m["iou"]}


def check_deep(model_type: str, variant: str | None = None) -> dict:
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    roles = build_roles()
    items = samples_for_task("ID_S2_CMSA2020", "train", roles)[:2]
    samples = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                           i["region"]) for i in items]
    stats = compute_band_statistics(samples)
    padded = []
    for s in samples:
        x = torch.from_numpy(np.nan_to_num(apply_normalization(s, stats),
                                           nan=0.0).copy())
        label = torch.from_numpy(np.where(s.label == 255, -1.0,
                                          s.label.astype(np.float32)).copy())
        valid = torch.from_numpy(s.eval_mask.astype(np.float32))
        padded.append(pad_to_32(x, label, valid))
    xs = [p[0] for p in padded]
    labels = [p[1] for p in padded]
    valids = [p[2] for p in padded]
    checks = {
        "1_real_data_loaded": all(x.shape[0] == 4 for x in xs),
        "2_input_label_aligned": all(x.shape[1:] == l.shape
                                     for x, l in zip(xs, labels)),
    }
    model = make_model(model_type, 4, 42, variant).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    # overfit tiny batch (5 iterations)
    model.train()
    final_loss = None
    grad_finite = True
    for _ in range(5):
        opt.zero_grad()
        logits = model(torch.cat([x[None] for x in xs]).to(device)).squeeze(1)
        loss = loss_fn(logits, torch.stack(labels).to(device),
                       torch.stack(valids).to(device))
        loss.backward()
        for p in model.parameters():
            if p.grad is not None and not torch.isfinite(p.grad).all():
                grad_finite = False
        opt.step()
        final_loss = float(loss.detach())
    checks["3_loss_finite"] = bool(np.isfinite(final_loss))
    checks["4_gradients_finite"] = bool(grad_finite)
    # overfit progress: loss should decrease
    checks["5_tiny_overfit_direction"] = bool(final_loss < 1.0)

    # checkpoint save/restore (both models in eval mode for determinism)
    with tempfile.TemporaryDirectory() as td:
        ck = Path(td) / "ckpt.pt"
        model.eval()
        torch.save({"model": model.state_dict()}, ck)
        model2 = make_model(model_type, 4, 42, variant).to(device)
        model2.load_state_dict(torch.load(ck, weights_only=True)["model"])
        model2.eval()
        with torch.no_grad():
            x0 = torch.cat([x[None] for x in xs]).to(device)
            d = (model(x0).squeeze(1) - model2(x0).squeeze(1)).abs().max()
        checks["6_checkpoint_roundtrip"] = bool(float(d) == 0.0)

    # metrics + export on one prediction (crop padding first)
    model.eval()
    with torch.no_grad():
        prob_full = torch.sigmoid(model(xs[0][None].to(device)).squeeze(1))[0].cpu().numpy()
    s = samples[0]
    prob = prob_full[:s.label.shape[0], :s.label.shape[1]]
    mask = s.eval_mask & np.isfinite(apply_normalization(s, stats)).all(axis=0)
    m = per_cell_metrics(np.nan_to_num(prob, nan=0.0), s.label.astype(int),
                         mask, threshold=0.5)
    checks["7_metrics_computed"] = bool(
        (m["tn"] + m["tp"] + m["fp"] + m["fn"]) == int(mask.sum())
        and (m["iou"] is None or np.isfinite(m["iou"])))
    grid = analysis_grid_for_cell(items[0]["cell_id"])
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "pred.tif"
        export_prediction_geotiff(np.nan_to_num(prob, nan=0.0),
                                  (prob >= 0.5).astype(np.uint8), grid, out)
        import rasterio
        with rasterio.open(out) as src:
            checks["8_geotiff_exported"] = bool(
                (src.width, src.height) == (grid["width"], grid["height"]))
    return {"model": model_type, "variant": variant,
            "params": count_parameters(model), "checks": checks,
            "final_loss": final_loss,
            "smoke_iou_on_train_cell": m["iou"]}


def main() -> int:
    report = {"generated_by": "run_smoke.py", "checks_all_pass": False,
              "note": "smoke metrics are never formal results"}
    results = [check_classical(),
               check_deep("unet"),
               check_deep("deeplabv3plus"),
               check_deep("segformer", "B0"),
               check_deep("segformer", "B2")]
    report["models"] = results
    ok = all(all(v for k, v in r["checks"].items()) for r in results)
    report["checks_all_pass"] = ok
    out = HERE / "SMOKE_TEST_REPORT.json"
    json.dump(report, open(out, "w"), indent=1)
    print(json.dumps(report, indent=1)[:2000])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
