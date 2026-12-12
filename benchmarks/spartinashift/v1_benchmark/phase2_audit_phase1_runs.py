"""Phase II P0 — Phase I run integrity audit.

Iterates every work/experiments/<run_id>/ directory, verifies summary.json,
checkpoint artifacts, prediction GeoTIFFs, provenance fields (git_sha,
config_sha256, generated_utc), and classifies each run against the L8
band-schema fix commit (763da95) and the dataset freeze commit (d83731b).

Outputs (Phase II namespace, nothing in Phase I is overwritten):
  - benchmarks/spartinashift/v1_benchmark/phase2/PHASE_I_RUN_INTEGRITY.csv
  - stdout JSON summary (totals + flag counts)
"""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
EXP_DIR = REPO / "work/experiments"
OUT_DIR = Path(__file__).resolve().parent / "phase2"

# git_sha -> (commit_date, subject); filled from git log
L8_FIX_SHA = "763da95"
FREEZE_SHA = "d83731b"

# tasks whose EO input can include landsat (affected by the L8 7->6 fix)
L8_TASKS = {"ID_L8_GEODATA2020", "ID_L8_GEODATA2015",
            "CY_L8_GEODATA_2015to2020", "XS_S2_GEODATA2020"}

DEEP_MODELS = {"unet", "deeplabv3plus", "segformer_b0", "segformer_b2"}


def git_commits() -> dict[str, dict]:
    out = subprocess.check_output(
        ["git", "-C", str(REPO), "log", "--format=%H %aI %s", "--all"],
        text=True)
    d = {}
    for line in out.splitlines():
        sha, date, subj = line.split(" ", 2)
        d[sha] = {"date": date, "subject": subj}
        d[sha[:7]] = d[sha]
    return d


def main() -> None:
    commits = git_commits()
    rows = []
    flags = {"missing_summary": [], "missing_ckpt": [], "no_predictions": [],
             "l8_task_prefix_fix": [], "pre_freeze": [], "no_config_sha": [],
             "smoke_flag": []}
    for run_dir in sorted(EXP_DIR.iterdir()):
        if not run_dir.is_dir():
            continue
        s_path = run_dir / "summary.json"
        if not s_path.exists():
            flags["missing_summary"].append(run_dir.name)
            continue
        s = json.load(open(s_path))
        run_id = s.get("run_id", run_dir.name)
        model_raw = s.get("model", "")
        model = (model_raw.get("type") if isinstance(model_raw, dict)
                 else str(model_raw))
        deep = any(m in run_id for m in ("unet", "deeplab", "segformer"))
        sha = s.get("git_sha", "")
        commit = commits.get(sha, {})
        sha_date = commit.get("date", "UNKNOWN")
        pre_l8fix = sha and L8_FIX_SHA not in sha and \
            commit.get("date", "9") < "2026-11-29T03:59"
        pre_freeze = sha and FREEZE_SHA not in sha and \
            commit.get("date", "9") < "2026-11-29T00:36"
        task = s.get("task", "")
        l8_affected = task in L8_TASKS or "trackD" in run_id or \
            ("trackB" in run_id and "l8" in run_id)
        ckpt = run_dir / "ckpt.pt"
        has_ckpt = ckpt.exists() and ckpt.stat().st_size > 0
        preds = list((run_dir / "predictions").glob("*.tif")) \
            if (run_dir / "predictions").exists() else []
        n_val = len(s.get("validation", []) or [])
        n_test = len(s.get("test", []) or [])
        n_hold = len(s.get("cross_region_holdout", []) or [])
        n_train_px = s.get("n_train_pixels")
        best_val = s.get("best_val_iou")

        row = {
            "run_id": run_id, "task": task, "seed": s.get("seed"),
            "model": model, "smoke": s.get("smoke"),
            "git_sha": sha[:12] if sha else "",
            "commit_date": sha_date, "commit_subject": commit.get("subject", "")[:60],
            "pre_l8fix_code": pre_l8fix, "l8_affected_task": l8_affected,
            "pre_freeze_code": pre_freeze,
            "config_sha256": s.get("config_sha256", "")[:16],
            "has_ckpt": has_ckpt,
            "ckpt_mb": round(ckpt.stat().st_size / 1e6, 1) if has_ckpt else "",
            "n_pred_tif": len(preds),
            "n_val_rows": n_val, "n_test_rows": n_test, "n_holdout_rows": n_hold,
            "n_train_pixels": n_train_px, "best_val_iou": best_val,
            "generated_utc": s.get("generated_utc", ""),
        }
        rows.append(row)

        if has_ckpt is False and deep:
            flags["missing_ckpt"].append(run_id)
        if len(preds) == 0:
            flags["no_predictions"].append(run_id)
        if l8_affected and pre_l8fix:
            flags["l8_task_prefix_fix"].append(run_id)
        if pre_freeze:
            flags["pre_freeze"].append(run_id)
        if deep and not s.get("config_sha256"):
            flags["no_config_sha"].append(run_id)
        if s.get("smoke"):
            flags["smoke_flag"].append(run_id)

    OUT_DIR.mkdir(exist_ok=True)
    csv_path = OUT_DIR / "PHASE_I_RUN_INTEGRITY.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(json.dumps({
        "n_runs": len(rows),
        "deep_runs": sum(1 for r in rows if r["model"] in DEEP_MODELS
                         or "unet" in r["run_id"] or "segformer" in r["run_id"]
                         or "deeplab" in r["run_id"]),
        "with_ckpt": sum(1 for r in rows if r["has_ckpt"]),
        "with_predictions": sum(1 for r in rows if r["n_pred_tif"] > 0),
        "flags": {k: v for k, v in flags.items()},
        "csv": str(csv_path),
    }, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
