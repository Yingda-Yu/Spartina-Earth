#!/usr/bin/env python3
"""Assemble FOUNDATION_MODEL_RESULTS.csv and FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv
from work/experiments_phase2/FM*/summary.json. No estimated numbers."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from phase2_controlled_learning import P2_DIR, git_sha  # noqa: E402

PHASE2 = HERE / "phase2"


def main():
    rows = []
    for d in sorted(P2_DIR.glob("FM01_anysat_*/summary.json")):
        s = json.load(open(d))
        variant = s["variant"]
        lp, sh = s["linear_probe"], s["seg_head"]
        rows.append({
            "run_id": f"FM01_anysat_{variant}",
            "git_sha": s.get("git_sha", git_sha()),
            "model": "AnySat base (torch.hub gastruc/AnySat)",
            "license": "MIT",
            "init": "EO pretrained (frozen encoder)",
            "variant": variant,
            "task": s.get("task", ""),
            "trainable_params_probe": "768->1 logistic (~769)",
            "trainable_params_seghead": "768*64*9+64+64*9+1 (~448k)",
            "probe_val_poscell_pooled_iou": lp["pooled"]["pooled_iou"],
            "probe_val_AP": lp.get("val_positive_cell_AP_mean"),
            "seghead_val_poscell_pooled_iou": sh["pooled"]["pooled_iou"],
            "seghead_epochs": sh["epochs"],
            "feature_dim": s.get("feature_dim"),
            "wall_sec": s.get("wall_sec"),
            "input_compatibility": (
                "S1 VV/VH full (30m upsampled x3 to 10m grid)"
                if variant == "s1_asc" else
                "S2 DEGRADED: 4 of 10 bands landed (B2,B3,B4,B8), missing 6 "
                "zero-filled; 30m native"),
            "notes": "tuning on development data only; val positive cells only"})
    out = PHASE2 / "FOUNDATION_MODEL_RESULTS.csv"
    if rows:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {out} ({len(rows)} rows)")
    # compatibility matrix
    comp = [
        {"model": "AnySat (base)", "official_source": "github.com/gastruc/AnySat (torch.hub)",
         "license": "MIT", "checkpoint": "auto-downloaded release weights",
         "pretraining_data": "heterogeneous EO (S1/S2/L7/L8/S3/PlanetScope/WORLDVIEW temporal patches)",
         "geo_overlap_possible": "yes (global pretraining incl. coastal regions)",
         "trainable_params": "probe ~769 / seghead ~448k (encoder frozen)",
         "s1_compatibility": "FULL (VV,VH via s1-asc; 30m upsampled x3)",
         "s2_compatibility": "DEGRADED (4/10 bands landed; missing 6 zero-filled)",
         "landsat6band_compatibility": "FULL via l7 modality (B1,B2,B3,B4,B5,B7 at 30m)",
         "resolution_handling": "scale-adaptive (patch_size_meters=30)",
         "temporal_metadata": "DOY dates tensor (single-date used)",
         "status": "EXECUTED (FM01); flash_attn=False documented fallback",
         "gpu_mem_MiB": "~5933 observed with concurrent job",
         "notes": ""},
        {"model": "Prithvi-EO-2.0 (300M)", "official_source": "huggingface.co/ibm-nasa-geospatial (NASA-IBM)",
         "license": "Apache-2.0 (code/weights per official release)",
         "checkpoint": "HLS-native weights",
         "pretraining_data": "HLS S30/L30 global 30m",
         "geo_overlap_possible": "yes (global)",
         "trainable_params": "encoder 300M frozen + probe",
         "s1_compatibility": "NONE (optical-only model; SAR requires separate pipeline)",
         "s2_compatibility": "PARTIAL (HLS S30 6-band schema needs B,G,R,NIR,SWIR22,SWIR16; our S2 has 4/6)",
         "landsat6band_compatibility": "FULL (L30 schema = our 6-band harmonized Landsat)",
         "resolution_handling": "native 30m tiles (224x224)",
         "temporal_metadata": "supported (single + multi-date)",
         "status": "COMPATIBLE via Landsat path (execution pending)",
         "gpu_mem_MiB": "est. ~2-3 GB fp32 frozen (measured at execution)",
         "notes": "best-fit FM for our Landsat schema"},
        {"model": "SatMAE (fMoW-Sentinel)", "official_source": "github.com/sustainlab-group/SatMAE",
         "license": "MIT (code repo)",
         "checkpoint": "fMoW-Sentinel ViT-Large (10-band S2)",
         "pretraining_data": "fMoW-Sentinel (global, RGBN+/10-band groups)",
         "geo_overlap_possible": "yes (global)",
         "trainable_params": "encoder ~304M frozen + probe",
         "s1_compatibility": "NONE (optical-only)",
         "s2_compatibility": "DEGRADED (needs 10-band S2 groups; ours 4)",
         "landsat6band_compatibility": "NONE (fMoW-RGB checkpoint is RGB-only; spectral mismatch)",
         "resolution_handling": "224x224 groups",
         "temporal_metadata": "temporal encoder available",
         "status": "RECORDED (degraded-only path; execution optional)",
         "gpu_mem_MiB": "est. ~3-4 GB frozen (measured at execution)",
         "notes": "lowest fit among the three"},
    ]
    out2 = PHASE2 / "FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv"
    with open(out2, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(comp[0]))
        w.writeheader()
        w.writerows(comp)
    print(f"wrote {out2} ({len(comp)} rows)")


if __name__ == "__main__":
    main()
