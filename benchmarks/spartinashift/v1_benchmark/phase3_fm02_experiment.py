#!/usr/bin/env python3
"""Phase III P1 FM02-C: controlled Prithvi-EO-2.0-300M experiments.

Task ID_L8_GEODATA2020 (Landsat-8 2020 imagery, GEODATA-2020 labels) on the
matched dev splits; tuning on development validation only; no test contact;
Reserve untouched. Protocol mirrors FM01 (frozen features -> linear probe
+ small seg head) so results are directly comparable to the AnySat cohort
and the scratch U-Net baseline.

Outputs:
  work/experiments_phase3/FM02_prithvi/<run>/summary.json
  phase2/PRITHVI_EXPERIMENT_RESULTS.csv
"""
from __future__ import annotations

import csv
import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dataset import analysis_grid_for_cell, load_sample
from tasks import build_roles, samples_for_task
from phase3_fm02_prithvi import build_input, PRODUCTS, PRITHVI
from phase2_label_disagreement import binary_mask
from phase2_controlled_learning import dataset_checksum, split_checksum

REPO = HERE.parents[2]
EXP = REPO / "work/experiments_phase3/FM02_prithvi"
EXP.mkdir(parents=True, exist_ok=True)
OUT = HERE / "phase2" / "PRITHVI_EXPERIMENT_RESULTS.csv"
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"
TASK = "ID_L8_GEODATA2015"  # both dev-val cells have L8 2015 products (2020 has none)


def git_sha():
    import subprocess
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(HERE)
        ).decode().strip()
    except Exception:
        return "unknown"


def load_model():
    pc = json.load(open(PRITHVI / "config.json"))["pretrained_cfg"]
    sys.path.insert(0, str(PRITHVI))
    from prithvi_mae import PrithviMAE
    model = PrithviMAE(img_size=pc["img_size"],
                       patch_size=tuple(pc["patch_size"]),
                       num_frames=pc["num_frames"], in_chans=pc["in_chans"],
                       embed_dim=pc["embed_dim"], depth=pc["depth"],
                       num_heads=pc["num_heads"],
                       decoder_embed_dim=pc["decoder_embed_dim"],
                       decoder_depth=pc["decoder_depth"],
                       decoder_num_heads=pc["decoder_num_heads"],
                       mlp_ratio=pc["mlp_ratio"],
                       coords_encoding=pc.get("coords_encoding") or [],
                       coords_scale_learn=pc.get("coords_scale_learn", False))
    sd = torch.load(PRITHVI / "Prithvi_EO_V2_300M.pt", map_location="cpu",
                    weights_only=True)
    if isinstance(sd, dict) and "model_state" in sd:
        sd = sd["model_state"]
    sd = {(k[7:] if k.startswith("module.") else k): v for k, v in sd.items()}
    model.load_state_dict(sd, strict=True)
    model.eval().to(DEVICE)
    return model, pc


def extract_features(model, items, cache):
    """Frozen token maps per obs, upsampled to the analysis grid."""
    pc = json.load(open(PRITHVI / "config.json"))["pretrained_cfg"]
    mean = torch.tensor(pc["mean"]).view(1, 6, 1, 1, 1)
    std = torch.tensor(pc["std"]).view(1, 6, 1, 1, 1)
    from tasks import TASKS
    eo_year = TASKS[TASK]["eo_year"]
    feats = {}
    t0 = time.time()
    for it in items:
        key = (it["cell_id"], it["product_id"])
        if key in cache:
            feats[key] = cache[key]
            continue
        cell_short = it["cell_id"].replace("CNA10K-", "")
        hits = sorted(glob.glob(str(PRODUCTS /
                      f"spartina_v02_V02_{cell_short}_L8_{eo_year}"
                      f"_*_sr_*.tif")))
        if not hits:
            continue
        x, prov = build_input(Path(hits[0]).stem)
        dev = next(model.parameters()).device
        xt = ((torch.from_numpy(x) - mean) / std).to(dev)
        h_p, w_p = x.shape[-2] // 16, x.shape[-1] // 16
        with torch.no_grad():
            latent, _, _ = model.encoder(xt, mask_ratio=0.0)
        tok = latent[:, 1:, :].reshape(1, h_p, w_p, -1).permute(0, 3, 1, 2)
        g = analysis_grid_for_cell(it["cell_id"])
        tok = F.interpolate(tok, size=(g["height"], g["width"]),
                            mode="bilinear", align_corners=False)[0]
        feats[key] = tok.half().cpu()
        print(f"  feat {key[0]}/{key[1]} tok{tuple(tok.shape)} "
              f"{time.time()-t0:.0f}s", flush=True)
    return feats


def probe(feats, train_items, val_items, lab_of, seed=42):
    """Linear probe on balanced sampled pixels + val metrics vs GEODATA_2020."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score
    torch.manual_seed(seed); np.random.seed(seed)
    rng = np.random.default_rng(seed)
    X, Y = [], []
    for it in train_items:
        key = (it["cell_id"], it["product_id"])
        if key not in feats:
            continue
        f = feats[key].float().numpy()
        m, v = lab_of(it["cell_id"])
        pos = (m == 1) & v
        neg = (m == 0) & v
        for mask, n in ((pos, 4000), (neg, 4000)):
            idx = np.flatnonzero(mask.ravel())
            if not len(idx):
                continue
            take = rng.choice(idx, min(n, len(idx)), replace=False)
            X.append(f.reshape(f.shape[0], -1)[:, take].T)
            Y.append(np.ones(len(take)) if mask is pos else np.zeros(len(take)))
    if not X:
        return None
    X = np.concatenate(X); Y = np.concatenate(Y)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced",
                             random_state=seed)
    clf.fit(X, Y)
    from evaluate import per_cell_metrics
    rows, probs_all, ys_all = [], [], []
    for it in val_items:
        key = (it["cell_id"], it["product_id"])
        if key not in feats:
            continue
        f = feats[key].float().numpy()
        m, v = lab_of(it["cell_id"])
        prob = clf.predict_proba(f.reshape(f.shape[0], -1).T)[:, 1] \
            .reshape(m.shape)
        mask = v & (m != 255)
        if mask.sum() and ((m == 1) & mask).any():
            rows.append(per_cell_metrics(prob, m.astype(int), mask, 0.5))
            probs_all.append(prob[mask]); ys_all.append(m[mask].astype(int))
    iou = float(np.mean([r["iou"] for r in rows])) if rows else None
    ap = average_precision_score(np.concatenate(ys_all),
                                 np.concatenate(probs_all)) if ys_all else None
    return {"val_poscell_iou_0.5": iou, "val_pr_auc": ap,
            "n_pos_val_obs": len(rows)}


class SegHead(torch.nn.Module):
    def __init__(self, dim=1024):
        super().__init__()
        self.net = torch.nn.Sequential(
            torch.nn.Conv2d(dim, 256, 3, padding=1), torch.nn.ReLU(),
            torch.nn.Conv2d(256, 64, 3, padding=1), torch.nn.ReLU(),
            torch.nn.Conv2d(64, 1, 1))

    def forward(self, x):
        return self.net(x).squeeze(1)


def seg_experiment(model_pc, feats, train_items, val_items, lab_of,
                   seed=42, max_epochs=40):
    torch.manual_seed(seed); np.random.seed(seed)
    head = SegHead(1024).to(DEVICE)
    counts = {(it["cell_id"], it["product_id"]): lab_of(it["cell_id"])
              for it in train_items + val_items}
    is_pos = []
    for it in train_items:
        key = (it["cell_id"], it["product_id"])
        m, v = counts[key]
        is_pos.append(bool(((m == 1) & v).any()))
    pos_i = [i for i, p in enumerate(is_pos) if p]
    neg_i = [i for i, p in enumerate(is_pos) if not p]
    n_pos_px = sum(int(((counts[(it['cell_id'], it['product_id'])][0] == 1)
                        & counts[(it['cell_id'], it['product_id'])][1]).sum())
                   for it in train_items)
    n_neg_px = sum(int(((counts[(it['cell_id'], it['product_id'])][0] == 0)
                        & counts[(it['cell_id'], it['product_id'])][1]).sum())
                   for it in train_items)
    pos_weight = float(min(500.0, max(1.0, n_neg_px / max(n_pos_px, 1)))) \
        if n_pos_px else 1.0
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=1e-4)
    from evaluate import per_cell_metrics
    best_val, best_state, pat, history = -1.0, None, 8, []
    k = min(len(pos_i), len(neg_i))
    t0 = time.time()
    for ep in range(max_epochs):
        head.train()
        order = (pos_i[:k] * max(1, len(neg_i) // max(1, len(pos_i))) + neg_i) \
            if pos_i and neg_i else list(range(len(train_items)))
        np.random.shuffle(order)
        losses = []
        for bi in range(0, len(order) - 1, 2):
            b = order[bi:bi + 2]
            opt.zero_grad(set_to_none=True)
            ep_loss = 0.0
            for i in b:
                it = train_items[i]
                key = (it["cell_id"], it["product_id"])
                if key not in feats:
                    continue
                f = feats[key].float().unsqueeze(0).to(DEVICE)
                m, v = counts[key]
                logits = head(f).squeeze(0)
                yt = torch.from_numpy(np.where(m == 1, 1.0, 0.0)
                                      .astype(np.float32)).to(DEVICE)
                vt = torch.from_numpy(v.astype(np.float32)).to(DEVICE)
                pw = torch.tensor([pos_weight], device=DEVICE)
                l = F.binary_cross_entropy_with_logits(
                    logits, yt, weight=(vt * (1 + (pw - 1) * yt)).clamp(0, 600))
                l.backward()
                ep_loss += float(l.detach())
            torch.nn.utils.clip_grad_norm_(head.parameters(), 5.0)
            opt.step()
            losses.append(ep_loss / max(len(b), 1))
        if ep % 5 != 0 and ep != max_epochs - 1:
            history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                            "sec": round(time.time() - t0, 1)})
            continue
        head.eval()
        rows = []
        with torch.no_grad():
            for it in val_items:
                key = (it["cell_id"], it["product_id"])
                if key not in feats:
                    continue
                f = feats[key].float().unsqueeze(0).to(DEVICE)
                m, v = counts[key]
                prob = torch.sigmoid(head(f))[0, 0].cpu().numpy()
                mask = v & (m != 255)
                if mask.sum() and ((m == 1) & mask).any():
                    rows.append(per_cell_metrics(prob, m.astype(int), mask, 0.5))
        ev = float(np.mean([r["iou"] for r in rows])) if rows else None
        history.append({"epoch": ep, "train_loss": float(np.mean(losses)),
                        "val_poscell_iou": ev, "sec": round(time.time() - t0, 1)})
        if ev is not None and ev > best_val:
            best_val, pat = ev, 8
            best_state = {kk: vv.detach().cpu().clone()
                          for kk, vv in head.state_dict().items()}
        else:
            pat -= 1
            if pat <= 0:
                break
    # final val metrics + threshold sweep at best state
    if best_state is not None:
        head.load_state_dict(best_state)
    head.eval()
    per_thr = {}
    with torch.no_grad():
        probs = []
        for it in val_items:
            key = (it["cell_id"], it["product_id"])
            if key not in feats:
                continue
            f = feats[key].float().unsqueeze(0).to(DEVICE)
            m, v = counts[key]
            probs.append((torch.sigmoid(head(f))[0, 0].cpu().numpy(), m, v))
        for t in np.arange(0.3, 0.71, 0.05):
            rows = []
            for prob, m, v in probs:
                mask = v & (m != 255)
                if mask.sum() and ((m == 1) & mask).any():
                    rows.append(per_cell_metrics(prob, m.astype(int), mask,
                                                 float(t)))
            if rows:
                per_thr[round(float(t), 2)] = float(
                    np.mean([r["iou"] for r in rows]))
    best_thr = max(per_thr, key=per_thr.get) if per_thr else 0.5
    return {"seg_head": {"best_val_poscell_iou": best_val,
                         "val_selected_threshold": best_thr,
                         "val_poscell_iou_selected": per_thr.get(best_thr),
                         "epochs_run": len(history),
                         "n_pos_train_px": n_pos_px,
                         "pos_weight": pos_weight,
                         "history": history}}


def main():
    roles = build_roles()
    items_tr = samples_for_task(TASK, "train", roles)
    items_va = samples_for_task(TASK, "validation", roles)
    print(f"{TASK}: {len(items_tr)} train obs, {len(items_va)} val obs")

    def lab_of(cell):
        from tasks import TASKS
        return binary_mask(cell, TASKS[TASK]["label"])

    model, pc = load_model()
    import hashlib
    import copy as _copy
    ckpt_sha = hashlib.sha256((PRITHVI / "Prithvi_EO_V2_300M.pt")
                              .read_bytes()).hexdigest()
    # T=1 input triggers the pos-embed recompute path, which produces a CPU
    # tensor in the official code — run the encoder on a CPU copy for
    # feature extraction (2.1 s/tile measured); seg head stays on GPU.
    enc_cpu = _copy.deepcopy(model).cpu()
    cache = {}
    feats = extract_features(enc_cpu, items_tr + items_va, cache)
    got = len(feats)
    res = {"run_id": f"FM02C_prithvi_{TASK}", "task": TASK,
           "model": "Prithvi-EO-2.0-300M frozen encoder (official ckpt)",
           "checkpoint_sha256": ckpt_sha,
           "git_sha": git_sha(), "seed": 42,
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "n_obs_with_features": got,
           "dataset_checksum": dataset_checksum(items_tr),
           "split_checksum": split_checksum(items_tr),
           "threshold_selected_on": "development validation only"}
    pr = probe(feats, items_tr, items_va, lab_of)
    res["linear_probe"] = pr
    sg = seg_experiment(pc, feats, items_tr, items_va, lab_of)
    res.update(sg)
    d = EXP / f"FM02C_{TASK}"
    d.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(d / "summary.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "history"},
                     indent=1)[:1200])

    rows = [{"run_id": res["run_id"], "task": TASK, "git_sha": res["git_sha"],
             "n_obs_with_features": got,
             "probe_val_poscell_iou": pr and pr["val_poscell_iou_0.5"],
             "probe_val_pr_auc": pr and pr["val_pr_auc"],
             "seg_val_poscell_iou": sg["seg_head"]["best_val_poscell_iou"],
             "seg_val_thr": sg["seg_head"]["val_selected_threshold"],
             "seg_val_iou_selected": sg["seg_head"]["val_poscell_iou_selected"]}]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
