#!/usr/bin/env python3
"""Phase III P0 L01-L06: label-learning experiments under source disagreement.

Matched to the Phase II best configuration (U-Net / bce_w / balanced
sampling / seed 42 / 40 epochs, dev train + dev validation only, no test
access). Every run reports supervision-coverage accounting (px entering
the loss, disagreement-masked fraction) alongside per-source validation
IoU (CMSA_2020, GEODATA_2020, CM-SSM_2020 eval-only).

Variants:
  L01_cmsa       supervise CMSA_2020 only (matched rerun of P1A baseline)
  L01_geodata    supervise GEODATA_2020 only
  L02_consensus  agree-pos=1 / agree-neg=0 / disagreement masked out of loss
  L03_dualhead   shared encoder, one head per source, per-source BCE losses
  L04_union_masked union positives kept, disagreement px masked
  L05_confidence union positives, agreement px weight 1.0 / disagreement 0.5
  L06_soft       soft targets = mean of source fractions (both defined)

Usage:
  python phase3_label_learning.py --stage run    (GPU; one variant)
  python phase3_label_learning.py --stage collect
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import (analysis_grid_for_cell, apply_normalization,
                     compute_band_statistics, load_sample)
from models import make_model
from tasks import build_roles, samples_for_task
from phase2_label_disagreement import binary_mask
from phase2_ablations import loss_value

def git_sha():
    import subprocess
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(HERE)).decode().strip()
    except Exception:
        return "unknown"

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/L_series"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "LABEL_LEARNING_RESULTS.csv"

DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
SOURCES = ["CMSA_2020", "GEODATA_2020"]
EVAL_SOURCES = ["CMSA_2020", "GEODATA_2020", "CM-SSM_2020"]
VARIANTS = ["L01_cmsa", "L01_geodata", "L02_consensus", "L03_dualhead",
            "L04_union_masked", "L05_confidence", "L06_soft"]


def labels_for(cell):
    out = {}
    for s in set(SOURCES + EVAL_SOURCES):
        m, v = binary_mask(cell, s)
        out[s] = (m, v)
    return out


class DualHead(torch.nn.Module):
    """Shared smp.UNet encoder-decoder with two segmentation heads."""

    def __init__(self, in_ch, seed):
        super().__init__()
        import segmentation_models_pytorch as smp
        torch.manual_seed(seed)
        base = smp.Unet(encoder_name="resnet18", encoder_weights=None,
                        in_channels=in_ch, classes=1)
        self.encoder = base.encoder
        self.decoder = base.decoder
        self.head_a = copy.deepcopy(base.segmentation_head)
        self.head_b = copy.deepcopy(base.segmentation_head)

    def forward(self, x, head="a"):
        f = self.decoder(*self.encoder(x))
        return (self.head_a(f) if head == "a" else self.head_b(f)).squeeze(1)


def build_supervision(variant, lab, valid_a, valid_b):
    """Returns label, loss_weight, valid for one observation."""
    a = lab["CMSA_2020"][0]
    b = lab["GEODATA_2020"][0]
    va, vb = valid_a, valid_b
    both = va & vb
    if variant == "L01_cmsa":
        return a, None, va
    if variant == "L01_geodata":
        return b, None, vb
    if variant == "L02_consensus":
        y = np.where(a == b, a, 0.0)
        return y, None, both
    if variant == "L03_dualhead":
        return a, None, np.maximum(va, vb)  # handled per-head in the loop
    if variant == "L04_union_masked":
        y = ((a == 1) & va) | ((b == 1) & vb)
        return y.astype(np.float32), None, both
    if variant == "L05_confidence":
        y = (((a == 1) & va) | ((b == 1) & vb)).astype(np.float32)
        w = np.where(both & (a == b), 1.0, np.where(both, 0.5, 1.0))
        return y, w.astype(np.float32), np.maximum(va, vb)
    if variant == "L06_soft":
        y = np.where(both, 0.5 * (a + b), 0.0)
        return y.astype(np.float32), None, both
    raise ValueError(variant)


def run_variant(variant, seed=42, max_epochs=40, eval_every=5):
    roles = build_roles()
    items = samples_for_task("ID_S2_CMSA2020", "train", roles)
    val_items = samples_for_task("ID_S2_CMSA2020", "validation", roles)
    samples = [load_sample(i["cell_id"], i["product_id"], i["source_key"],
                           i["region"]) for i in items]
    stats = compute_band_statistics(samples)
    H = W = 0
    for it in items + val_items:
        g = analysis_grid_for_cell(it["cell_id"])
        H, W = max(H, g["height"]), max(W, g["width"])
    pad_hw = ((H + 31) // 32) * 32, ((W + 31) // 32) * 32

    def norm_arrays(s):
        x = np.nan_to_num(apply_normalization(s, stats), nan=0.0)
        lab = labels_for(s.cell_id)
        return x, lab, s.eval_mask, s

    PRE = [norm_arrays(s) for s in samples]
    VAL = [norm_arrays(load_sample(it["cell_id"], it["product_id"],
                                   it["source_key"], it["region"]))
           for it in val_items]
    from train import pad_to_size

    def pad(x, y, v, w=None):
        xt = torch.from_numpy(x.copy())
        yt = torch.from_numpy(y.astype(np.float32).copy())
        vt = torch.from_numpy(v.astype(np.float32))
        if w is not None:
            wt = torch.from_numpy(w.astype(np.float32).copy())
            _, wt2, _ = pad_to_size(torch.zeros_like(xt), wt,
                                    torch.zeros_like(vt), *pad_hw)
            return (*pad_to_size(xt, yt, vt, *pad_hw), wt2)
        return (*pad_to_size(xt, yt, vt, *pad_hw), None)

    # supervision tensors + coverage accounting
    sup = []
    for i, (x, lab, vm, s) in enumerate(PRE):
        va = lab["CMSA_2020"][1]
        vb = lab["GEODATA_2020"][1]
        y, w, v = build_supervision(variant, lab, va, vb)
        sup.append((x, y, w, v, lab, vm, s))
    n_dom = sum(int(s[3].sum()) for s in sup)
    n_pos = sum(int(((s[1] == 1) & s[3]).sum()) for s in sup)
    n_neg = sum(int(((s[1] == 0) & s[3]).sum()) for s in sup)
    pos_weight = float(min(500.0, max(1.0, n_neg / max(n_pos, 1)))) if n_pos else 1.0

    torch.manual_seed(seed); np.random.seed(seed)
    if variant == "L03_dualhead":
        model = DualHead(samples[0].x.shape[0], seed).to(DEVICE)
    else:
        model = make_model("unet", samples[0].x.shape[0], seed).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    # positive-obs index for balanced sampling (either source positive)
    is_pos = [bool(((s[1] == 1) & s[3]).any()) for s in sup]
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    k = min(len(pos_i), len(neg_i))
    history, best_val, best_state, pat = [], -1.0, None, 8
    t0 = time.time()
    for ep in range(max_epochs):
        model.train()
        order = pos_i[:k] * (max(1, len(neg_i) // max(1, len(pos_i)))) + neg_i
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            opt.zero_grad(set_to_none=True)
            ep_loss = 0.0
            for i in b:
                x, y, w, v, lab, vm, s = sup[i]
                xt, yt, vt, _wpad = pad(x, y, v)
                x_in = xt[None].to(DEVICE)
                if variant == "L03_dualhead":
                    la = labels_for(s.cell_id)
                    yca, va2, = la["CMSA_2020"]
                    yg, vg = la["GEODATA_2020"]
                    _, ya, vca, _w1 = pad(x, yca, va2)
                    _, ygb, vgb, _w2 = pad(x, yg, vg)
                    logits_a = model(x_in, "a").squeeze(1).squeeze(0)
                    logits_b = model(x_in, "b").squeeze(1).squeeze(0)
                    l = (loss_value("bce_w", logits_a, ya.to(DEVICE),
                                    vca.to(DEVICE), pos_weight)
                         + loss_value("bce_w", logits_b, ygb.to(DEVICE),
                                      vgb.to(DEVICE), pos_weight)) / 2
                else:
                    logits = model(x_in).squeeze(1).squeeze(0)
                    xt2, yt2, vt2, wt2 = pad(x, y, v, w)
                    yt2 = yt2.to(DEVICE); vt2 = vt2.to(DEVICE)
                    if wt2 is not None:
                        yt2 = yt2 * wt2.to(DEVICE)
                    l = loss_value("bce_w", logits, yt2, vt2, pos_weight)
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / len(b))
        if ep % eval_every != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep,
                            "train_loss_mean": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        ev = eval_val(model, VAL, pad, variant)
        history.append({"epoch": ep, "train_loss_mean": float(np.mean(losses)),
                        "poscell_iou_cmsa": ev["best_cmsa"],
                        "poscell_iou_geodata": ev["best_geodata"],
                        "sec": round(time.time() - t0, 1)})
        score = ev["best_cmsa"] if ev["best_cmsa"] is not None \
            else (ev["best_geodata"] or -1)
        if score > best_val:
            best_val, pat = score, 8
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in model.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    ev = eval_val(model, VAL, pad, variant, sweep=True)
    summary = {
        "run_id": variant, "stage": "phase3_label_learning",
        "variant": variant, "seed": seed, "model": "unet(resnet18)",
        "loss": "bce_w", "sampling": "balanced", "max_epochs": max_epochs,
        "epochs_run": len(history), "git_sha": git_sha(),
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "coverage": {
            "n_train_obs": len(sup),
            "supervision_domain_px": n_dom,
            "supervision_positive_px": n_pos,
            "supervision_negative_px": n_neg,
            "pos_weight": pos_weight,
        },
        "best_val_poscell_iou_cmsa": ev["best_cmsa"],
        "best_val_poscell_iou_geodata": ev["best_geodata"],
        "val_selected": ev["val_selected"],
        "per_source_val_metrics": ev["per_source"],
        "history": history,
    }
    d = EXP / variant
    d.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": best_state or model.state_dict()},
               d / "ckpt.pt")
    json.dump(summary, open(d / "summary.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "history"},
                     indent=1)[:1500])
    return summary


def eval_val(model, VAL, pad, variant, sweep=False):
    """Positive-cell IoU vs each eval source on dev-val obs at 0.5 and
    (optionally) at thresholds swept on the CMSA primary metric only."""
    from evaluate import per_cell_metrics
    outs = {}
    model.eval()
    with torch.no_grad():
        for src in EVAL_SOURCES:
            rows05 = []
            probs = []
            for (x, lab, vm, s) in VAL:
                m, v = lab[src]
                y = v & (m != 255)
                xt, yt, vt, _wp = pad(x, y.astype(np.float32), vm)
                if variant == "L03_dualhead":
                    head = "a" if src == "CMSA_2020" else "b"
                    logits = model(xt[None].to(DEVICE), head).squeeze(1)
                else:
                    logits = model(xt[None].to(DEVICE)).squeeze(1)
                prob = torch.sigmoid(logits.float()).cpu().numpy()[0]
                Hh, Ww = y.shape
                prob = prob[:Hh, :Ww]
                probs.append((prob, y, m, v))
                if y.sum() and ((y == 1) & v).any():
                    rows05.append(per_cell_metrics(
                        prob, m.astype(int), y & v, 0.5))
            ious05 = [r["iou"] for r in rows05 if r["iou"] is not None]
            outs[src] = {
                "poscell_iou_0.5": float(np.mean(ious05)) if ious05 else None,
                "n_pos_obs": len(rows05),
            }
            if sweep:
                best = (0.5, outs[src]["poscell_iou_0.5"] or -1)
                for t in np.arange(0.3, 0.71, 0.05):
                    rr = []
                    for prob, y, m, v in probs:
                        if y.sum() and ((y == 1) & v).any():
                            rr.append(per_cell_metrics(prob, m.astype(int),
                                                       y & v, float(t)))
                    if rr:
                        vals = [r["iou"] for r in rr if r["iou"] is not None]
                        iou = float(np.mean(vals)) if vals else -1.0
                        if iou > best[1]:
                            best = (float(t), iou)
                outs[src]["val_selected_threshold"] = best[0]
                outs[src]["poscell_iou_val_selected"] = best[1]
    return {"per_source": outs,
            "best_cmsa": outs["CMSA_2020"]["poscell_iou_0.5"],
            "best_geodata": outs["GEODATA_2020"]["poscell_iou_0.5"],
            "val_selected": {s: {"threshold": outs[s]["val_selected_threshold"],
                                 "iou": outs[s]["poscell_iou_val_selected"]}
                             for s in EVAL_SOURCES} if sweep else None}


def collect():
    rows = []
    for v in VARIANTS:
        p = EXP / v / "summary.json"
        if not p.exists():
            continue
        s = json.load(open(p))
        rows.append({
            "run_id": v, "git_sha": s["git_sha"], "seed": s["seed"],
            "epochs_run": s["epochs_run"],
            "supervision_domain_px": s["coverage"]["supervision_domain_px"],
            "supervision_positive_px": s["coverage"]["supervision_positive_px"],
            "pos_weight": s["coverage"]["pos_weight"],
            "val_iou_cmsa_0.5": s["per_source_val_metrics"]["CMSA_2020"]["poscell_iou_0.5"],
            "val_iou_geodata_0.5": s["per_source_val_metrics"]["GEODATA_2020"]["poscell_iou_0.5"],
            "val_iou_cmssm_0.5": s["per_source_val_metrics"]["CM-SSM_2020"]["poscell_iou_0.5"],
            "val_thr_cmsa": s["per_source_val_metrics"]["CMSA_2020"]["val_selected_threshold"],
            "val_iou_cmsa_selected": s["per_source_val_metrics"]["CMSA_2020"]["poscell_iou_val_selected"],
            "n_pos_obs_cmsa": s["per_source_val_metrics"]["CMSA_2020"]["n_pos_obs"],
        })
    with open(OUT, "w", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
    print("wrote", OUT, len(rows), "rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="run", choices=["run", "collect"])
    ap.add_argument("--variants", default=",".join(VARIANTS))
    a = ap.parse_args()
    if a.stage == "run":
        for v in a.variants.split(","):
            if (EXP / v / "summary.json").exists():
                print("skip (summary exists):", v)
                continue
            run_variant(v)
    else:
        collect()


if __name__ == "__main__":
    main()
