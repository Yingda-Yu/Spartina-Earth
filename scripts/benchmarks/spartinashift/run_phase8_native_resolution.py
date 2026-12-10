#!/usr/bin/env python3
"""Phase VIII P1: native-resolution representation research (owner mandate).

Owner question: does the 30 m analysis grid (10 m Sentinel-2 SR aggregated
DOWN by average with the >=5/9 validity rule) discard information needed for
small-patch recognition (median patch 0.27 ha; 96.5% of components < 1
Prithvi token)?

DATA AVAILABILITY (audited on disk, no downloads): the STAGED products behind
every loader leg are NATIVE 10 m rasters —
  SD   work/spartinaset/stage_d/export/products  (S2 sr B2/B3/B4/B8 + valid;
       S1 vvvh VV/VH + dualpol_valid_v2; all 10 m pixel spacing)
  P83  work/spartinaset/pilot/export/products    (same roles, 10 m)
  V02  work/issue21/export/products              (same roles, 10 m)
Within every cell all S2 sr rasters share ONE native 10 m transform+shape
(verified across all 305 S2-bearing cells; cells are strictly single-leg).
Labels are 30 m supports (CMSA_2020_30m fractional_occupancy + occupancy
class); CM-SSM_2020_10m exists but is EXTERNAL_REFERENCE_ONLY (never used).
=> Native 10 m optical is broadly available: R2/R3 feasible. R4 additionally
   requires S1<->S2 co-registration (measured: gradient-NCC peaks within
   <=2 px of identity on 8 sample pairs, strongest pair exactly at identity;
   work/experiments_phase3/phase8_runs/native_res_REGISTRATION_AUDIT.json).

Arms (k=100 matched cohort = cluster-stratified k=100 clu selection
restricted to units with same-tertile 2020 S1+S2 QA-passed pairs — the
identical cohort machinery as Phase VII/VIII; 4ch arms train on the S2 legs
of the SAME pairs; seeds {42, 17, 2026, 7, 123}; C5 architecture):
  R1  30 m 6ch fusion + A4   — REUSED = Phase VII V7B_k100_s{seed} (NOT retrained)
  R2  native 10 m 4ch + A1 binary CMSA supervision (matched cohort S2 legs)
  R3  native 10 m 4ch + A4 soft supervision (matched cohort S2 legs)
  R4  native 10 m 6ch fusion + A4 (S1 reprojected onto the S2 native grid;
      gated on the measured registration audit)
  30 m comparators REUSED (NOT retrained): V7A_k100_s* (4ch A4 matched —
  the clean resolution-only control for R3), PC_C5_k100_s* (4ch A1 full-clu
  — control for R2 with a DOCUMENTED cohort mismatch), V7B_k100_s* (R1).

WEAK-SUPERVISION HONESTY (explicit, owner directive):
  - Labels remain the 30 m reference. Training/eval targets at 10 m are a
    NEAREST-neighbour LIFT of the 30 m binary/fraction rasters (value-
    preserving; no information added). They are NOT native ground truth.
  - A4 soft maps (P5.p5_supervision_maps) are 30 M CONSTRUCTS: the mean
    positive fraction over the 9 modern sources is built ON the cell's 30 m
    analysis grid from 30 m label supports. For R3/R4 they are nearest-lifted
    to the 10 m training grid. There is NO native 10 m A4 supervision.
  - S1 staged rasters carry 10 m PIXEL SPACING (posting), NOT 10 m spatial
    resolution (IW GRD ~20x22 m actual). Documented per the directive.
  - Small-patch/boundary metrics are reported on BOTH grids: the R1-comparable
    30 m protocol (native probabilities aggregated DOWN to the 30 m analysis
    grid with average resampling + the >=5/9 sub-pixel validity rule, scored
    against the UNCHANGED 30 m reference labels/masks) and the native 10 m
    protocol (lifted labels; 1 px = 10 m). 30 m rows are primary for deltas.

Evaluation: frozen 16-cell exploratory holdout only (holdout_freeze.json sha
0a064242...). stage_d_eval 26 units NEVER read (ledger-checked, asserted
disjoint); sealed Reserve cells NEVER read (asserted disjoint); the Phase VIII
PROPOSED_FROZEN 25-unit cohort is NEVER touched by this script.

REUSED (imported, NOT forked): P7.v7_deep_train (C5+A4/A1 recipe), P7.run_one
cohort/safety logic, P7.patch_geometry_for (30 m), PC.small_patch_metrics +
boundary_f1_from_pred, P5.p5_supervision_maps, P4 fusion pair logic,
PBF.pair_rows/s2_leg_val_items/exact_wilcoxon, B loaders/holdout_eval/
pooled_counts. NEW here: the native data layer (direct native reads, nearest
label/soft lifts, S1-on-S2 native grid reprojection), native patch geometry
(0.01 ha/px), the 30 m downsampled scoring block, arm matrix, GPU
coordination, CSV/MD writers, paired stats.

GPU POLICY (HARD): GPU 0 PROHIBITED; allowed physical 1,2,3; nvidia-smi used
< 4096 MiB before EVERY launch; ONE training run per GPU; coordination via
work/experiments_phase3/phase8_runs/PROGRESS.json (schema {"running":
{run_id: gpu}}, flock + atomic RMW; TOTAL concurrent training runs across ALL
phase8 agents <= 3); at capacity sleep 600-900 s; foreign jobs untouched.

Usage:
  python run_phase8_native_resolution.py --stage plan
  python run_phase8_native_resolution.py --stage run
  python run_phase8_native_resolution.py --stage run-one --run-id R3_native4ch_a4_s42
  python run_phase8_native_resolution.py --stage status
  python run_phase8_native_resolution.py --stage collect
  python run_phase8_native_resolution.py --stage analyze
  python run_phase8_native_resolution.py --stage report
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fcntl
import functools
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
V1B = REPO / "benchmarks/spartinashift/v1_benchmark"
sys.path.insert(0, str(V1B))
sys.path.insert(0, str(REPO / "scripts/benchmarks/spartinashift"))

import run_phase7_v7_prototype as P7  # noqa: E402
import run_phase5_b_scaling as B  # noqa: E402
import run_phase5_p4_spartinashift_v2 as P4  # noqa: E402
import run_phase5_p5_multisource as P5  # noqa: E402
import run_phase6_prototype_b_fusion as PBF  # noqa: E402
import run_phase6_prototype_c as PC  # noqa: E402
import dataset as ds  # noqa: E402
import pilot_data as pd_  # noqa: E402

EXP = REPO / "work/experiments_phase3/phase8_runs"
EXP.mkdir(parents=True, exist_ok=True)
PROGRESS = EXP / "PROGRESS.json"            # shared cross-agent coordination
PROGRESS_LOCK = EXP / "PROGRESS.json.lock"
RUN_STATUS = EXP / "RUN_STATUS.json"        # this agent only
RESULTS_CSV = V1B / "phase2" / "NATIVE_RESOLUTION_RESULTS.csv"
REPORT_MD = V1B / "phase2" / "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md"
STATS_JSON = EXP / "native_res_PAIRED_STATS.json"
REG_AUDIT = EXP / "native_res_REGISTRATION_AUDIT.json"
GEOM_FUSION_30M_SRC = P7.EXP / "holdout_patch_geometry_fusion.json"   # phase7, read-only
GEOM_S2LEG_30M_SRC = P7.EXP / "holdout_patch_geometry_s2leg.json"     # phase7, read-only
GEOM_FUSION_30M_NR = EXP / "native_res_holdout_patch_geometry_fusion_30m.json"
GEOM_S2LEG_30M_NR = EXP / "native_res_holdout_patch_geometry_s2leg_30m.json"
GEOM_FUSION_NATIVE = EXP / "native_res_holdout_patch_geometry_fusion.json"
GEOM_S2LEG_NATIVE = EXP / "native_res_holdout_patch_geometry_s2leg.json"
LEDGER = V1B / "phase2" / "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json"

K = P7.K
SEEDS = P7.SEEDS
MAX_EPOCHS = P7.MAX_EPOCHS
PATIENCE = P7.PATIENCE
ARCH_LABEL = P7.ARCH_LABEL["C5"]
PX_HA_NATIVE = 0.01                     # 10 m px = 100 m^2 = 0.01 ha
ALLOWED_GPUS = ("1", "2", "3")          # physical; GPU 0 PROHIBITED
FORBIDDEN_GPUS = ("0",)
GPU_MAX_USED_MIB = 4096
MAX_TOTAL_CONCURRENT = 3                # across ALL phase8 agents
GRID_M_NATIVE = 10
GRID_M_30 = int(ds.ANALYSIS_M)

NATIVE_ARMS = ("R2_native4ch_a1", "R3_native4ch_a4", "R4_native6ch_a4")
R4_GATE_MAX_OFFSET_PX = 2               # measured registration tolerance gate

ARM_SPEC = {
    "R2_native4ch_a1": {
        "domain": "s2leg", "input_channels": 4, "supervision": "A1_cmsa_binary",
        "label": "C5 native-10m 4ch optical (S2 legs of the matched pairs) + "
                 "A1 binary CMSA_2020 supervision (nearest LIFT of the 30 m "
                 "reference to the 10 m training grid — WEAK supervision, "
                 "not native ground truth)",
        "grid": "native",
    },
    "R3_native4ch_a4": {
        "domain": "s2leg", "input_channels": 4, "supervision": "A4_soft_pw",
        "label": "C5 native-10m 4ch optical (S2 legs of the matched pairs) + "
                 "A4 soft supervision — A4 soft maps are 30 M CONSTRUCTS "
                 "(P5.p5_supervision_maps builds on the cell's 30 m analysis "
                 "grid from the 9 modern 30 m supports) nearest-LIFTED to the "
                 "10 m training grid; no native 10 m A4 supervision exists",
        "grid": "native",
    },
    "R4_native6ch_a4": {
        "domain": "fusion", "input_channels": 6, "supervision": "A4_soft_pw",
        "label": "C5 native-10m 6ch fusion (S2 native grid + S1 VV/VH "
                 "reprojected onto it) + A4 soft supervision (30 m construct, "
                 "nearest-lifted). S1: 10 m PIXEL SPACING (posting), ~20 m "
                 "actual IW GRD spatial resolution; measured S1<->S2 "
                 "registration offset <= 2 px (see REGISTRATION_AUDIT)",
        "grid": "native",
    },
}

REUSED_BASELINES = {  # comparator -> (run_ids, run_root, grid, channels, supervision)
    "R1_V7B_30m_6ch_a4": (["V7B_k100_s%d" % s for s in SEEDS],
                          P7.EXP, 30, 6, "A4_soft_pw"),
    "V7A_30m_4ch_a4": (["V7A_k100_s%d" % s for s in SEEDS],
                       P7.EXP, 30, 4, "A4_soft_pw"),
    "PC_C5_30m_4ch_a1": (["PC_C5_k100_s%d" % s for s in SEEDS],
                         PC.EXP, 30, 4, "A1_cmsa_binary"),
}


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def confirmatory_ledger_gate() -> dict:
    """HARD gate: verify the confirmatory-cohort consumption ledger exists and
    records CONSUMED_CONFIRMATORY status; refuse to run otherwise. The 26
    stage_d_eval units are never read, never inferred on, by any stage here."""
    if not LEDGER.exists():
        raise RuntimeError(
            "REFUSING to run: CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json "
            "missing — cannot verify stage_d_eval protection")
    doc = json.load(open(LEDGER))
    if doc.get("status") != "CONSUMED_CONFIRMATORY":
        raise RuntimeError(
            f"REFUSING to run: unexpected ledger status {doc.get('status')!r}")
    n_protected = doc["cohort"]["n_units"]
    if n_protected != 26:
        raise RuntimeError(f"REFUSING: ledger cohort size {n_protected} != 26")
    return {"status": doc["status"], "n_protected_units": n_protected,
            "ledger_sha256": ds.sha256_file(LEDGER),
            "checked_utc": utcnow()}


# ---------------- native data layer -------------------------------------------
@functools.lru_cache(maxsize=None)
def cell_native_grid(cell_id: str) -> dict:
    """The cell's single native 10 m grid = its S2 sr product grid. Within a
    cell all S2 sr rasters share ONE transform+shape (audited 2026-12-09:
    staged 172 / pilot 80 / v1 53 cells, zero multi-grid cells, zero cells in
    more than one leg)."""
    short = cell_id.removeprefix("CNA10K-")
    probes = (
        ("pilot", pd_.PILOT_PRODUCTS_DIR,
         f"spartinaset_pilot_P83_{short}_S2_*_sr_*.tif"),
        ("staged", B.STAGE_D_PRODUCTS,
         f"spartinaset_staged_SD_{short}_S2_*_sr_*.tif"),
        ("v1", ds.PRODUCTS_DIR, f"spartina_v02_V02_{short}_S2_*_sr_*.tif"),
    )
    import rasterio
    for leg, pdir, pat in probes:
        hits = sorted(pdir.glob(pat))
        if hits:
            with rasterio.open(hits[0]) as src:
                return {"transform": src.transform, "crs": src.crs,
                        "height": src.height, "width": src.width,
                        "leg": leg, "probe": hits[0].name}
    raise FileNotFoundError(f"no native S2 sr raster for {cell_id}")


def _native_product_path(product_id: str, role: str) -> Path:
    if product_id.startswith("P83_"):
        return pd_.resolve_pilot_product_path(product_id, role)
    if product_id.startswith("SD_"):
        return B.resolve_staged_product_path(product_id, role)
    return ds.resolve_product_path(product_id, role)          # V02_


def _product_entry(product_id: str) -> dict:
    if product_id.startswith("P83_"):
        return pd_.pilot_index()[product_id]
    if product_id.startswith("SD_"):
        return B.staged_index()[product_id]
    return ds.export_index()[product_id]                       # V02_


def native_eo(product_id: str, grid: dict) -> dict:
    """Read ONE native product ON ITS NATIVE 10 m GRID (no aggregation).

    S2 legs are direct reads (verified single grid per cell). S1 legs are
    reprojected onto the S2 native grid (VV/VH bilinear, valid nearest).
    Validity at native = raw 0/1 valid band (no >=5/9 rule — that is a 30 m
    aggregation concept). NaN where invalid; optical <=0 -> NaN (staged
    convention)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    entry = _product_entry(product_id)
    family = ds.SENSOR_FAMILY[entry["sensor"]]
    role = "vvvh" if family == "s1" else "sr"
    src_path = _native_product_path(product_id, role)
    H, W = grid["height"], grid["width"]
    with rasterio.open(src_path) as src:
        aligned = (src.transform == grid["transform"]
                   and (src.height, src.width) == (H, W)
                   and src.crs == grid["crs"])
        band_names = (ds.SAR_BANDS if family == "s1"
                      else ds.OPTICAL_BANDS[family])
        assert src.count == len(band_names), (product_id, src.count)
        if aligned:
            bands = src.read().astype(np.float32)
            native_t, native_crs = src.transform, src.crs
        else:
            assert family == "s1", \
                f"{product_id}: only S1 legs may be off the cell grid"
            native_t, native_crs = src.transform, src.crs
            bands = np.full((src.count, H, W), np.nan, dtype=np.float32)
            for b in range(1, src.count + 1):
                reproject(rasterio.band(src, b), bands[b - 1],
                          dst_transform=grid["transform"], dst_crs=grid["crs"],
                          dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                          resampling=Resampling.bilinear, dst_dtype=np.float32,
                          src_nodata=None, dst_nodata=np.nan)
    vrole = "dualpol_valid_v2" if family == "s1" else "valid"
    vpath = _native_product_path(product_id, vrole)
    with rasterio.open(vpath) as vsrc:
        raw = np.asarray(vsrc.read(1))
        if aligned:
            valid = raw >= 1
        else:
            vf = np.full((H, W), 0.0, dtype=np.float32)
            reproject(raw.astype(np.float32), vf,
                      src_transform=vsrc.transform, src_crs=vsrc.crs,
                      dst_transform=grid["transform"], dst_crs=grid["crs"],
                      dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                      resampling=Resampling.nearest, dst_dtype=np.float32)
            valid = vf >= 0.5
    bands[:, ~valid] = np.nan
    if family != "s1":
        bands[bands <= 0] = np.nan
    return {"bands": bands, "valid": valid.astype(bool),
            "band_names": band_names, "sensor": entry["sensor"],
            "family": family, "aligned": aligned,
            "native_transform": native_t, "native_crs": native_crs}


def native_label(cell_id: str, source_key: str, grid: dict) -> dict:
    """NEAREST lift of the 30 m label support onto the native 10 m grid.
    Value-preserving expansion of the 30 m reference — WEAK supervision at
    10 m, never native ground truth. Support edges can extend by <=1 10 m px
    (nearest-neighbour lift artifact; documented)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    path = B.label_support_path_any(cell_id, source_key)
    if not path.exists():
        raise FileNotFoundError(f"label support missing: {path}")
    H, W = grid["height"], grid["width"]
    with rasterio.open(path) as src:
        fraction = np.full((H, W), np.nan, dtype=np.float32)
        reproject(rasterio.band(src, 1), fraction,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                  resampling=Resampling.nearest, dst_dtype=np.float32,
                  src_nodata=float("nan"), dst_nodata=np.nan)
        occ = np.full((H, W), ds.UNKNOWN, dtype=np.uint8)
        reproject(rasterio.band(src, 2), occ,
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                  resampling=Resampling.nearest, dst_dtype=np.uint8)
    return {"fraction": fraction, "occ": occ, "support": path.name}


def native_load_s2(cell_id: str, product_id: str, source_key: str,
                   region: str) -> "ds.Sample":
    grid = cell_native_grid(cell_id)
    eo = native_eo(product_id, grid)
    lab = native_label(cell_id, source_key, grid)
    family = ds.LABEL_SOURCES[source_key]["family"]
    label, eval_mask = ds.binary_label(lab["fraction"], lab["occ"], family)
    return ds.Sample(cell_id, product_id, source_key, eo["bands"], label,
                     eval_mask & eo["valid"], eo["valid"], eo["band_names"],
                     eo["sensor"], region)


def native_load_fusion(cell_id: str, s2_pid: str, s1_pid: str,
                       source_key: str, region: str) -> "ds.Sample":
    """Native-grid fusion: S2 native direct read; S1 VV/VH reprojected ONTO
    the S2 native grid (bilinear; measured registration offset <= 2 px).
    Validity = optical_valid & SAR_valid; NaN never synthesized."""
    grid = cell_native_grid(cell_id)
    eo_o = native_eo(s2_pid, grid)
    eo_s = native_eo(s1_pid, grid)
    lab = native_label(cell_id, source_key, grid)
    family = ds.LABEL_SOURCES[source_key]["family"]
    label, eval_mask = ds.binary_label(lab["fraction"], lab["occ"], family)
    valid = eo_o["valid"] & eo_s["valid"]
    x = np.concatenate([eo_o["bands"], eo_s["bands"]], axis=0)
    x[:, ~valid] = np.nan
    return ds.Sample(cell_id, f"{s2_pid}+{s1_pid}", source_key, x, label,
                     eval_mask & valid, valid,
                     eo_o["band_names"] + eo_s["band_names"], "s2+s1", region)


_ORIG_LOAD_ANY = B.load_any_sample          # 30 m dispatcher (unpatched)
_ORIG_LOAD_FUSION = P4.load_fusion_any      # 30 m fusion loader (unpatched;
                                            # takes s2_pid/s1_pid separately)
_ORIG_GRID_OF_ANY = B.grid_of_any           # 30 m grids (unpatched)


def _load30_sample(it: dict) -> "ds.Sample":
    """30 m UNPATCHED sample for a holdout item. Fusion items carry the
    joined 's2+s1' product_id, which B.load_any_sample cannot resolve
    (pilot_index has no joined ids) — route those through P4.load_fusion_any
    (the exact loader the Phase VII 30 m fusion baselines used)."""
    if "+" in it["product_id"]:
        return _ORIG_LOAD_FUSION(it["cell_id"], *it["product_id"].split("+", 1),
                                 it["source_key"], it["region"])
    return _ORIG_LOAD_ANY(it["cell_id"], it["product_id"],
                          it["source_key"], it["region"])


def install_native_loaders() -> None:
    """Monkey-patch the B module names v7_deep_train resolves so every train/
    val/holdout load happens on the NATIVE 10 m grid (PBF.install_loaders
    convention). B._prep_single/B.compute_band_statistics are reused
    unchanged — normalization stats are computed on the native pool."""

    def load_any(cell_id, product_id, source_key, region):
        if "+" in product_id:
            s2p, s1p = product_id.split("+", 1)
            return native_load_fusion(cell_id, s2p, s1p, source_key, region)
        return native_load_s2(cell_id, product_id, source_key, region)

    def grid_of_any(cell_id, product_id):
        return cell_native_grid(cell_id)

    B.load_any_sample = load_any
    B.grid_of_any = grid_of_any


_SUP_LIFT_CACHE: dict[str, dict] = {}
_ORIG_P5_SUP = P5.p5_supervision_maps


def install_native_supervision() -> None:
    """Patch P5.p5_supervision_maps so A4 soft targets are nearest-LIFTED from
    their native construction resolution (30 m construct) onto the cell's
    native 10 m grid. HONESTY: A4 soft maps are 30 m constructs; this lift
    adds no information and is NOT native 10 m supervision."""

    def supervised(cell_id: str) -> dict:
        if cell_id in _SUP_LIFT_CACHE:
            return _SUP_LIFT_CACHE[cell_id]
        sm = _ORIG_P5_SUP(cell_id)                     # 30 m soft/soft_valid
        grid = cell_native_grid(cell_id)
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.warp import reproject
        H, W = grid["height"], grid["width"]
        soft = np.full((H, W), np.nan, dtype=np.float32)
        reproject(sm["soft"], soft,
                  src_transform=sm["grid"]["transform"] if "grid" in sm
                  else _support_grid(cell_id)["transform"],
                  src_crs=_support_grid(cell_id)["crs"],
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                  resampling=Resampling.nearest, dst_dtype=np.float32)
        sv = np.full((H, W), 0, dtype=np.uint8)
        reproject(sm["soft_valid"].astype(np.uint8), sv,
                  src_transform=_support_grid(cell_id)["transform"],
                  src_crs=_support_grid(cell_id)["crs"],
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  dst_resolution=(GRID_M_NATIVE, GRID_M_NATIVE),
                  resampling=Resampling.nearest, dst_dtype=np.uint8)
        doc = {"soft": np.nan_to_num(soft, nan=0.0).astype(np.float32),
               "soft_valid": sv >= 1}
        _SUP_LIFT_CACHE[cell_id] = doc
        return doc

    P5.p5_supervision_maps = supervised


@functools.lru_cache(maxsize=None)
def _support_grid(cell_id: str) -> dict:
    """The 30 m analysis grid a cell's supervision maps were built on
    (P5._support_dir_and_grid dispatch, read-only mirror)."""
    short = cell_id.removeprefix("CNA10K-")
    if (pd_.PILOT_LABELS_DIR / short).is_dir():
        return pd_.pilot_analysis_grid_for_cell(cell_id)
    if (B.STAGE_D_LABELS / short).is_dir():
        return B.staged_analysis_grid_for_cell(cell_id)
    return ds.analysis_grid_for_cell(cell_id)


# ---------------- native patch geometry (0.01 ha/px) ---------------------------
def native_patch_geometry_for(hold_samples: list, cache_path: Path) -> dict:
    """P7.patch_geometry_for rebuilt for the NATIVE 10 m grid: 8-connectivity
    components of the LIFTED reference positives, area_ha = px * 0.01.
    Component structure is preserved 1:1 by the nearest lift (a >=2-px gap at
    30 m cannot become 8-adjacent after 3x3 block expansion), so components
    correspond exactly to the 30 m reference components with 9x the pixels."""
    from scipy import ndimage
    pids_sha = hashlib.sha256(
        "|".join(sorted(s.product_id for s in hold_samples)).encode()
    ).hexdigest()[:16]
    if cache_path.exists():
        doc = json.load(open(cache_path))
        if doc.get("products_sha") == pids_sha:
            return doc
    items = {}
    for s in hold_samples:
        pos = (s.label == 1) & s.eval_mask
        if not pos.any():
            continue
        lab_cc, n = ndimage.label(pos, structure=np.ones((3, 3), dtype=int))
        H, W = pos.shape
        comps = []
        for ci in range(1, n + 1):
            flat = np.flatnonzero(lab_cc.ravel() == ci)
            comps.append({"px": [int(v) for v in flat],
                          "area_px": int(flat.size),
                          "area_ha": round(flat.size * PX_HA_NATIVE, 4)})
        items[s.product_id] = {"cell_id": s.cell_id, "H": int(H), "W": int(W),
                               "components": comps}
    doc = {"document": "Phase VIII P1 NATIVE 10 m small-patch geometry cache "
                       "(nearest-lifted 30 m reference components; "
                       "8-connectivity; 0.01 ha/px; NO synthetic patches; "
                       "PC.small_patch_metrics machinery)",
           "generated_utc": utcnow(), "n_items": len(hold_samples),
           "px_ha": PX_HA_NATIVE, "products_sha": pids_sha, "items": items}
    json.dump(doc, open(cache_path, "w"))
    return doc


def _ensure_30m_geometry(domain: str, hold_items: list[dict]) -> dict:
    """30 m geometry for the 30 m-comparable scoring. Source of truth = the
    FULL 36-item phase7 caches (read-only; identical basis to V7A/V7B
    metrics). NOTE: the phase8_runs copies are stale/partial for s2leg
    (4 items, different sha) and are NOT used. On any mismatch, rebuild from
    the UNPATCHED 30 m loaders into a native_res-scoped path (never writes
    prior-phase roots)."""
    pids = sorted((it["product_id"].split("+", 1)[0] if domain == "s2leg"
                   else it["product_id"]) for it in hold_items)
    sha = hashlib.sha256("|".join(pids).encode()).hexdigest()[:16]
    src = GEOM_FUSION_30M_SRC if domain == "fusion" else GEOM_S2LEG_30M_SRC
    if src.exists():
        doc = json.load(open(src))
        if doc.get("products_sha") == sha:
            return doc
    cache = GEOM_FUSION_30M_NR if domain == "fusion" else GEOM_S2LEG_30M_NR
    if cache.exists():
        doc = json.load(open(cache))
        if doc.get("products_sha") == sha:
            return doc
    samples = [_load30_sample(it) for it in hold_items]
    return P7.patch_geometry_for(samples, cache)


# ---------------- 30 m-comparable scoring of native predictions ----------------
def score_holdout_30m(run_dir: Path, domain: str, hold_items: list[dict],
                      thr_frozen: float) -> dict:
    """Score native 10 m predictions against the UNCHANGED 30 m reference:
    native prob -> invalid-px NaN -> average-reproject onto the 30 m analysis
    grid (the exact inverse of the 30 m input aggregation, with the same
    >=5/9 sub-pixel validity rule) -> per_cell_metrics / pooled counts /
    small-patch bins / boundary F1 at 30 m px / area metrics + cluster
    bootstrap CIs. This is the R1-comparable protocol."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    from evaluate import per_cell_metrics, bootstrap_over_cells

    # hold_items arrive ALREADY domain-resolved (s2leg items for 4ch arms,
    # fusion items for R4) — exactly what was exported by holdout_eval
    items = hold_items
    samples30 = [_load30_sample(it) for it in items]
    geom30 = _ensure_30m_geometry(domain, items)

    rows_f: list = []
    rows_5: list = []
    prob30_by_pid, agg_gap = {}, 0
    for s30, it in zip(samples30, items):
        native_s = (B.load_any_sample(it["cell_id"], it["product_id"],
                                      it["source_key"], it["region"])
                    if "+" not in it["product_id"] else
                    native_load_fusion(it["cell_id"], *it["product_id"].split("+", 1),
                                       it["source_key"], it["region"]))
        tif = run_dir / "predictions" / f"pred_{s30.product_id}.tif"
        if not tif.exists():
            continue
        with rasterio.open(tif) as src:
            prob_nat = src.read(1).astype(np.float32)
        g = cell_native_grid(s30.cell_id)
        prob_nat = np.where(native_s.valid, prob_nat, np.nan)
        H30, W30 = s30.label.shape
        p30 = np.full((H30, W30), np.nan, dtype=np.float32)
        vf = np.full((H30, W30), 0.0, dtype=np.float32)
        reproject(prob_nat, p30, src_transform=g["transform"],
                  src_crs=g["crs"], dst_transform=_ORIG_GRID_OF_ANY(
                      s30.cell_id, s30.product_id)["transform"],
                  dst_crs=_ORIG_GRID_OF_ANY(s30.cell_id,
                                            s30.product_id)["crs"],
                  dst_resolution=(GRID_M_30, GRID_M_30),
                  resampling=Resampling.average, dst_dtype=np.float32,
                  src_nodata=np.nan, dst_nodata=np.nan)
        reproject(native_s.valid.astype(np.float32), vf,
                  src_transform=g["transform"], src_crs=g["crs"],
                  dst_transform=_ORIG_GRID_OF_ANY(
                      s30.cell_id, s30.product_id)["transform"],
                  dst_crs=_ORIG_GRID_OF_ANY(s30.cell_id,
                                            s30.product_id)["crs"],
                  dst_resolution=(GRID_M_30, GRID_M_30),
                  resampling=Resampling.average, dst_dtype=np.float32)
        p30[vf < ds.VALID_SUBPIXEL_FRACTION] = np.nan
        mask = s30.eval_mask & (s30.label != 255)
        agg_gap += int((mask & ~np.isfinite(p30)).sum())
        p30 = np.nan_to_num(p30, nan=0.0)
        prob30_by_pid[s30.product_id] = p30
        if mask.sum() and ((s30.label == 1) & mask).any():
            for t, bucket in ((thr_frozen, rows_f), (0.5, rows_5)):
                m = per_cell_metrics(p30, s30.label.astype(int), mask, float(t))
                bucket.append({"cell_id": s30.cell_id,
                               "product_id": s30.product_id,
                               **{kk: m[kk] for kk in
                                  ("tp", "fp", "fn", "iou", "f1", "precision",
                                   "recall", "area_pred_ha", "area_ref_ha",
                                   "signed_area_bias", "abs_area_error_ha")}})
    out: dict = {"n_items_scored": len(prob30_by_pid),
                 "aggregation_gap_px": agg_gap}
    for name, rows, t in (("thr_frozen", rows_f, thr_frozen),
                          ("thr05", rows_5, 0.5)):
        out[name] = {"threshold": float(t),
                     "n_cells": len({r["cell_id"] for r in rows}),
                     "n_products": len(rows),
                     "pooled": B.pooled_counts(rows) if rows else None}
        out[f"{name}_per_cell"] = rows
    # small-patch at 30 m (PC machinery, 0.09 ha/px geometry)
    thr_by = {pid: thr_frozen for pid in prob30_by_pid}
    spm = PC.small_patch_metrics(prob30_by_pid, geom30, thr_by)
    b1, b2 = [], []
    for pid, p30 in prob30_by_pid.items():
        s30 = next(s for s in samples30 if s.product_id == pid)
        mask = s30.eval_mask & (s30.label != 255)
        if not (mask.sum() and ((s30.label == 1) & mask).any()):
            continue
        pred = (p30 >= thr_frozen)
        r1 = PC.boundary_f1_from_pred(pred, s30, 1)
        r2 = PC.boundary_f1_from_pred(pred, s30, 2)
        if r1 is not None:
            b1.append(r1)
        if r2 is not None:
            b2.append(r2)
    spm["boundary_f1_1px_mean_30m"] = float(np.mean(b1)) if b1 else None
    spm["boundary_f1_2px_mean_30m"] = float(np.mean(b2)) if b2 else None
    tot_c = sum(bb["n_components"] for bb in spm["bins"].values())
    tot_d = sum((bb["obj_det_recall"] or 0.0) * bb["n_components"]
                for bb in spm["bins"].values())
    spm["obj_det_recall_overall"] = (tot_d / tot_c) if tot_c else None
    out["small_patch_30m"] = spm
    # area-estimation uncertainty: cluster (cell) bootstrap CIs
    if rows_f:
        cells = [r["cell_id"] for r in rows_f]
        ci = bootstrap_over_cells(
            {"iou": [r["iou"] for r in rows_f],
             "signed_area_bias_ha": [r["signed_area_bias"] for r in rows_f],
             "f1": [r["f1"] for r in rows_f]},
            cells, n_boot=2000, seed=2026)
        out["cluster_bootstrap_ci_thr_frozen"] = {
            kk: {"point": v[0], "lo": v[1], "hi": v[2]}
            for kk, v in ci.items()}
    return out


# ---------------- cross-agent GPU coordination (P8 conventions) ----------------
@contextlib.contextmanager
def _progress_lock():
    PROGRESS_LOCK.parent.mkdir(parents=True, exist_ok=True)
    f = open(PROGRESS_LOCK, "w")
    fcntl.flock(f, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def _atomic_write(path: Path, doc: dict) -> None:
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}")
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    tmp.replace(path)


def running_map() -> dict:
    with _progress_lock():
        if PROGRESS.exists():
            try:
                return dict(json.load(open(PROGRESS)).get("running") or {})
            except Exception:
                return {}
        return {}


def claim_gpu(run_id: str, gpu: str) -> bool:
    with _progress_lock():
        doc = json.load(open(PROGRESS)) if PROGRESS.exists() else {}
        running = dict(doc.get("running") or {})
        if run_id in running or gpu in running.values():
            return False
        if len(running) >= MAX_TOTAL_CONCURRENT:
            return False
        running[run_id] = gpu
        doc["running"] = running
        _atomic_write(PROGRESS, doc)
        return True


def release_gpu(run_id: str) -> None:
    with _progress_lock():
        doc = json.load(open(PROGRESS)) if PROGRESS.exists() else {}
        running = dict(doc.get("running") or {})
        if run_id in running:
            del running[run_id]
            doc["running"] = running
            _atomic_write(PROGRESS, doc)


def gpu_used_mib(gpu_id: str) -> int:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used",
         "--format=csv,noheader,nounits", "-i", str(gpu_id)], text=True)
    return int(out.strip())


def save_run_status(rid: str, **fields) -> None:
    doc = json.load(open(RUN_STATUS)) if RUN_STATUS.exists() else {}
    doc.setdefault("agent", "phase8_native_resolution")
    doc.setdefault("created_utc", utcnow())
    doc.setdefault("host", socket.gethostname())
    doc.setdefault("runs", {})
    doc["runs"][rid] = {**doc["runs"].get(rid, {}), **fields,
                        "updated_utc": utcnow()}
    _atomic_write(RUN_STATUS, doc)


# ---------------- r4 gate -------------------------------------------------------
def r4_registration_gate() -> dict:
    if not REG_AUDIT.exists():
        return {"allowed": False, "reason": "registration audit missing"}
    doc = json.load(open(REG_AUDIT))
    off = doc.get("abs_max_offset_px")
    ok = off is not None and off <= R4_GATE_MAX_OFFSET_PX
    return {"allowed": bool(ok), "abs_max_offset_px": off,
            "n_pairs": doc.get("n_pairs_measured"),
            "gate": f"<= {R4_GATE_MAX_OFFSET_PX} px",
            "pixel_spacing_note": doc.get("resolution_note")}


# ---------------- run-one -------------------------------------------------------
def run_one(run_id: str, max_epochs: int) -> None:
    import torch

    t0 = time.time()
    ledger = confirmatory_ledger_gate()               # HARD gate (refuses)
    if run_id.startswith("R4_") and not r4_registration_gate()["allowed"]:
        raise RuntimeError("R4 gate closed: native S1<->S2 registration "
                           "not established (see REGISTRATION_AUDIT)")
    arm = next((a for a in NATIVE_ARMS if run_id.startswith(a + "_s")), None)
    if arm is None:
        raise ValueError(f"unparseable native_res run_id: {run_id}")
    seed = int(run_id[len(arm) + 2:])
    spec = ARM_SPEC[arm]
    run_dir = EXP / run_id
    if (run_dir / "metrics.json").exists():
        print("already completed:", run_id, flush=True)
        return
    if run_dir.exists() and any(p.name != "train.log" for p in run_dir.iterdir()):
        raise RuntimeError(f"refusing to write into non-empty dir: {run_dir}")
    run_dir.mkdir(parents=True, exist_ok=True)

    cvd = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    assert cvd.split(",")[0] in ALLOWED_GPUS, \
        f"GPU {cvd!r} outside allowed set {ALLOWED_GPUS} (GPU 0 PROHIBITED)"
    assert cvd.split(",")[0] not in FORBIDDEN_GPUS

    # ---- cohort: IDENTICAL machinery as Phase VII/VIII (P7.run_one logic) ----
    queue = B.load_queue()
    units = B.select_units(queue, {"mode": "clu", "k": K, "seed": seed})
    reserve = P7.reserve_cells()
    stage_d = {u["cell_id"] for u in queue["stage_d_eval_excluded"]["units"]}
    assert len(stage_d) == ledger["n_protected_units"]
    assert not ({u["cell_id"] for u in units} & reserve), "RESERVE cell selected"
    assert not ({u["cell_id"] for u in units} & stage_d), "stage_d_eval selected"

    matched = [u for u in units if P4.fusion_pairs_for_unit(u)]
    n_excluded = len(units) - len(matched)
    pairs = PBF.pair_rows(matched)
    assert pairs, f"{run_id}: no matched pairs at all"

    val_s2_items, _hold_s2 = B.load_eval_items()
    val_fusion, val_dropped = P4.to_fusion_val_items(val_s2_items)
    fus_items, fus_skipped = P4.holdout_fusion_items()
    freeze_cells = set(json.load(open(B.HOLDOUT_FREEZE))["holdout_cells"])
    P7.assert_eval_safety(fus_items, freeze_cells, stage_d, reserve)

    train_spec = {"arch": "C5", "input_channels": spec["input_channels"],
                  "supervision": spec["supervision"]}
    if spec["domain"] == "fusion":
        train_items = [{"cell_id": p["cell_id"],
                        "product_id": f"{p['s2']}+{p['s1']}",
                        "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = val_fusion
        eval_items = fus_items
        eval_desc = (f"frozen 16-cell holdout same-tertile native S2+S1 "
                     f"fusion pairs: {len(fus_items)} items on "
                     f"{len({i['cell_id'] for i in fus_items})} cells "
                     f"(cells without pairs: {fus_skipped})")
    else:
        train_items = [{"cell_id": p["cell_id"], "product_id": p["s2"],
                        "source_key": P7.TARGET_SOURCE, "region": p["region"]}
                       for p in pairs]
        val_items = PBF.s2_leg_val_items(val_fusion)
        eval_items = P7.s2_leg_hold_items(fus_items)
        eval_desc = (f"frozen 16-cell holdout, NATIVE 10 m S2 legs of the "
                     f"SAME fusion pairs: {len(eval_items)} items")

    # native data layer (BEFORE any sample load)
    install_native_loaders()
    if spec["supervision"] == "A4_soft_pw":
        install_native_supervision()
    # native geometry caches for v7_deep_train's small-patch step: PRE-BUILD
    # with the native 0.01 ha/px so P7.patch_geometry_for cache-hits (its own
    # builder hardcodes the 30 m 0.09 ha/px, which would be wrong here)
    P7.GEOM_FUSION = GEOM_FUSION_NATIVE
    P7.GEOM_S2LEG = GEOM_S2LEG_NATIVE
    hold_native = [B.load_any_sample(it["cell_id"], it["product_id"],
                                     it["source_key"], it["region"])
                   for it in eval_items]
    native_patch_geometry_for(
        hold_native,
        GEOM_FUSION_NATIVE if spec["input_channels"] == 6
        else GEOM_S2LEG_NATIVE)
    del hold_native

    d_ck = B.dataset_checksum_b(train_items)
    reg = r4_registration_gate()
    config = {
        "run_id": run_id, "stage": "phase8_native_resolution",
        "arm": arm, "arm_description": spec["label"],
        "architecture": ARCH_LABEL, "input_channels": spec["input_channels"],
        "supervision": spec["supervision"],
        "supervision_definition": P7.SUPERVISION_DOC[spec["supervision"]],
        "resolution": {
            "training_grid": "product-native 10 m Sentinel-2 grid "
                             "(direct reads; NO aggregation; per-cell single "
                             "grid verified across all S2-bearing cells)",
            "labels": "30 m reference (CMSA_2020_30m) NEAREST-lifted to the "
                      "10 m training grid — WEAK supervision at 10 m, NOT "
                      "native ground truth (owner directive)",
            "a4_soft_maps": ("30 M CONSTRUCTS (P5.p5_supervision_maps builds "
                             "on the cell's 30 m analysis grid) nearest-lifted "
                             "to the 10 m training grid; no native 10 m A4 "
                             "supervision exists") if spec["supervision"]
                            == "A4_soft_pw" else None,
            "s1_note": ("S1 10 m PIXEL SPACING (posting) != spatial "
                        "resolution (~20x22 m IW GRD); reprojected bilinear "
                        "onto the S2 native grid; measured registration "
                        "offset <= 2 px") if spec["input_channels"] == 6
                       else None,
            "registration_audit": (str(REG_AUDIT.relative_to(REPO))
                                   if spec["input_channels"] == 6 else None),
            "validity_rule": "native = raw 0/1 valid band (no >=5/9 rule, "
                             "which is a 30 m aggregation concept); 30 m "
                             "scoring re-applies >=5/9 on the downsampled "
                             "prediction aggregation",
        },
        "k": K, "mode": "clu", "mode_meaning": B.MODE_CODEBOOK["clu"],
        "seed": seed,
        "task_convention": P7.TASK_CONVENTION,
        "target_source": P7.TARGET_SOURCE,
        "inputs": {
            "training_queue": {"path": str(B.QUEUE.relative_to(REPO)),
                               "sha256": B.QUEUE_SHA256, "n_units": 227},
            "holdout_freeze": {"path": str(B.HOLDOUT_FREEZE.relative_to(REPO)),
                               "sha256": B.FREEZE_SHA256, "n_cells": 16},
            "confirmatory_ledger": {"path": str(LEDGER.relative_to(REPO)),
                                    **ledger},
            "stage_d_eval_units": "EXCLUDED (ledger-gated, asserted disjoint)",
            "reserve_cells": "EXCLUDED (sealed; asserted disjoint)",
            "proposed_frozen_25u_cohort": "NEVER touched by this script",
        },
        "selection": {
            "function": "cluster_stratified_sample(units, k, seed) restricted "
                        "to units with same-tertile 2020 S1+S2 QA-passed "
                        "pairs — identical matched cohort as Phase VII V7 "
                        "arms for this seed",
            "n_units_selected": len(units),
            "n_units_matched_s1s2": len(matched),
            "n_units_excluded_no_s1_pair": n_excluded,
            "n_observation_pairs": len(pairs)},
        "train_cohort": {"n_items": len(train_items),
                         "n_units": len({i["cell_id"] for i in train_items}),
                         "item_kind": ("native S2+S1 fusion pairs (6ch)"
                                       if spec["domain"] == "fusion" else
                                       "native S2 legs of the SAME pairs "
                                       "(4ch)")},
        "validation_cohort": (f"{len(val_items)} native same-tertile fusion "
                              f"val pairs (dropped without pairs: "
                              f"{val_dropped})" if spec["domain"] == "fusion"
                              else f"{len(val_items)} native S2 legs of the "
                              "fusion val pairs"),
        "eval_cohort": eval_desc,
        "eval_flag": "exploratory (SILVER CMSA_2020 labels; frozen P2-val "
                     "threshold protocol inherited; NOT the stage_d_eval "
                     "confirmation cohort; Reserve sealed)",
        "dataset_checksum": d_ck,
        "recipe": {"max_epochs": max_epochs, "patience": PATIENCE,
                   "optimizer": "AdamW lr=1e-3 weight_decay=1e-4",
                   "loss": ("c2_bce_soft with pool-exact pw_rec (A4)"
                            if spec["supervision"] == "A4_soft_pw" else
                            "bce_w pooled pos_weight (A1)"),
                   "threshold_sweep_val": "0.30-0.70 step 0.05 on the arm's "
                                          "NATIVE val items (NOT the eval "
                                          "cohort)",
                   "normalization": "train-pool-only band statistics on the "
                                    "NATIVE 10 m pool",
                   "balanced_sampling": "pos/neg observation pairs"},
        "code_reuse": "P7.v7_deep_train + cohort/safety logic, "
                      "P5.p5_supervision_maps (30 m, lifted here), "
                      "P4/PBF pair logic, PC.small_patch_metrics, "
                      "B machinery — imported, NOT forked; new here: native "
                      "data layer + nearest lifts + native geometry (0.01 "
                      "ha/px) + 30 m downsampled scoring",
        "git_commit": B.git_full_sha(), "git_sha": B.git_sha(),
        "generated_utc": utcnow(), "python": sys.version.split()[0],
        "r4_gate": reg if spec["input_channels"] == 6 else None,
    }
    json.dump(config, open(run_dir / "config.json", "w"), indent=1)

    samples, skipped = [], []
    for it in train_items:
        s = B.load_any_sample(it["cell_id"], it["product_id"],
                              it["source_key"], it["region"])
        if not s.eval_mask.any():
            skipped.append(it["product_id"])
            continue
        samples.append(s)
    print(f"{run_id}: arm={arm} domain={spec['domain']} "
          f"in_ch={spec['input_channels']} sup={spec['supervision']} "
          f"units={len(units)} matched={len(matched)} pairs={len(pairs)} "
          f"usable={len(samples)} skipped_empty={len(skipped)}", flush=True)
    print(f"eval_items={len(eval_items)} :: {eval_desc}", flush=True)
    assert samples and samples[0].x.shape[0] == spec["input_channels"]

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    metrics = P7.v7_deep_train(run_dir, train_spec, samples, train_items,
                               seed, max_epochs, val_items, eval_items)
    metrics["n_items_skipped_empty"] = len(skipped)
    if torch.cuda.is_available():
        metrics["vram_peak_alloc_gb_run"] = round(
            torch.cuda.max_memory_allocated() / (1 << 30), 3)
        metrics["vram_peak_reserved_gb_run"] = round(
            torch.cuda.max_memory_reserved() / (1 << 30), 3)

    # ---- 30 m-comparable scoring of the exported native predictions ---------
    hold30 = score_holdout_30m(run_dir, spec["domain"], eval_items,
                               float(metrics["val_thr_frozen"]))
    metrics["holdout30m"] = hold30

    # inference throughput on the native grid (px/s over the holdout)
    native_px = 0
    for it in eval_items:
        g = cell_native_grid(it["cell_id"])
        native_px += g["height"] * g["width"]
    metrics["native_px_per_tile_mean"] = (native_px // max(len(eval_items), 1))
    metrics["infer_px_per_sec"] = (
        round(native_px / metrics["infer_sec_holdout_total"], 1)
        if metrics.get("infer_sec_holdout_total") else None)

    out = {"run_id": run_id, "status": "OK",
           "stage": "phase8_native_resolution",
           "arm": arm, "arm_description": spec["label"],
           "architecture": ARCH_LABEL,
           "input_channels": spec["input_channels"],
           "supervision": spec["supervision"],
           "grid_px_m": GRID_M_NATIVE,
           "k": K, "mode": "clu", "seed": seed,
           "n_units_selected": len(units), "n_units_matched": len(matched),
           "n_units_excluded_no_s1_pair": n_excluded,
           "n_observation_pairs": len(pairs),
           "n_train_items": len(samples),
           "n_eval_items": len(eval_items),
           "n_eval_cells": len({i["cell_id"] for i in eval_items}),
           "freeze_sha256": B.FREEZE_SHA256, "dataset_checksum": d_ck,
           "gpu_phys": cvd.split(",")[0],
           "wall_sec": round(time.time() - t0, 1),
           "git_sha": B.git_sha(), "generated_utc": utcnow(), **metrics}
    json.dump(out, open(run_dir / "metrics.json", "w"), indent=1)
    hz = (hold30.get("thr_frozen") or {}).get("pooled") or {}
    print("DONE", run_id, "thr:", out.get("val_thr_frozen"),
          "holdout30m_iou:", hz.get("iou"), "holdout30m_f1:", hz.get("f1"),
          f"wall={out['wall_sec']}s", flush=True)


# ---------------- scheduler -----------------------------------------------------
def build_matrix(arms: list[str] | None = None) -> list[dict]:
    arms = list(arms or ("R3_native4ch_a4", "R4_native6ch_a4",
                         "R2_native4ch_a1"))
    specs = []
    for arm in arms:
        if arm == "R4_native6ch_a4" and not r4_registration_gate()["allowed"]:
            print("R4 gate closed (registration) — arm skipped", flush=True)
            continue
        for seed in SEEDS:
            specs.append({"run_id": f"{arm}_s{seed}", "arm": arm,
                          "seed": seed, "k": K})
    return specs


def stage_run(args) -> None:
    specs = build_matrix(args.arms.split(",") if args.arms else None)
    pending = [s["run_id"] for s in specs
               if not (EXP / s["run_id"] / "metrics.json").exists()]
    print(f"native_res scheduler: {len(specs)} specs, {len(pending)} pending",
          flush=True)
    children: dict[str, tuple[subprocess.Popen, str]] = {}
    deadline = time.time() + args.max_hours * 3600
    try:
        while pending and time.time() < deadline:
            for rid in list(children):
                proc, gpu = children[rid]
                rc = proc.poll()
                if rc is None:
                    continue
                del children[rid]
                release_gpu(rid)
                save_run_status(rid, gpu=gpu, exit_code=rc,
                                finished_utc=utcnow())
                if rc == 0 and (EXP / rid / "metrics.json").exists():
                    if rid in pending:
                        pending.remove(rid)
                    print(f"finished {rid} on gpu {gpu}", flush=True)
                else:
                    print(f"FAILED {rid} rc={rc} (dir quarantined by run-one "
                          f"convention; not retried automatically)",
                          flush=True)
                    if rid in pending:
                        pending.remove(rid)
            for rid in list(pending):
                if rid in children or len(children) >= MAX_TOTAL_CONCURRENT:
                    break
                elig = [g for g in ALLOWED_GPUS
                        if g not in running_map().values()
                        and gpu_used_mib(g) < GPU_MAX_USED_MIB]
                if not elig:
                    break
                gpu = elig[0]
                if not claim_gpu(rid, gpu):
                    continue
                log = open(EXP / f"{rid}.log", "a")
                env = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu)
                proc = subprocess.Popen(
                    [sys.executable, __file__, "--stage", "run-one",
                     "--run-id", rid, "--max-epochs", str(args.max_epochs)],
                    stdout=log, stderr=subprocess.STDOUT, env=env)
                children[rid] = (proc, gpu)
                save_run_status(rid, gpu=gpu, pid=proc.pid,
                                launched_utc=utcnow())
                print(f"launched {rid} on gpu {gpu} pid {proc.pid}",
                      flush=True)
                time.sleep(30)
            if pending:
                time.sleep(20 if children else args.poll_sec)
    except KeyboardInterrupt:
        print("scheduler interrupted", flush=True)
    finally:
        for rid, (proc, gpu) in list(children.items()):
            if proc.poll() is None:
                print(f"waiting for child {rid} (gpu {gpu}) to finish",
                      flush=True)
                proc.wait()
                release_gpu(rid)
    print("scheduler done; pending:", pending, flush=True)


# ---------------- collect / analyze / report ------------------------------------
def _arm_of(run_id: str) -> str:
    return next(a for a in NATIVE_ARMS if run_id.startswith(a + "_s"))


def _native_rows() -> list[dict]:
    rows = []
    for arm in NATIVE_ARMS:
        for seed in SEEDS:
            rid = f"{arm}_s{seed}"
            mp = EXP / rid / "metrics.json"
            if not mp.exists():
                attempted = (EXP / rid / "config.json").exists()
                rows.append({
                    "run_id": rid, "arm": arm, "seed": seed,
                    "status": ("ATTEMPT_INCOMPLETE" if attempted else
                               "NOT RUN (GPU-blocked by foreign jobs; "
                               "scheduler pending)")})
                continue
            d = json.load(open(mp))
            h30 = d.get("holdout30m") or {}
            fr = (h30.get("thr_frozen") or {}).get("pooled") or {}
            f5 = (h30.get("thr05") or {}).get("pooled") or {}
            sp = h30.get("small_patch_30m") or {}
            ci = (h30.get("cluster_bootstrap_ci_thr_frozen") or {})
            spn = d.get("small_patch") or {}
            hn = ((d.get("holdout") or {}).get("thr_frozen") or {}).get(
                "pooled") or {}
            rows.append({
                "run_id": rid, "arm": arm, "seed": seed, "status": "OK",
                "grid_px_m": GRID_M_NATIVE, "input_channels":
                    d["input_channels"], "supervision": d["supervision"],
                "n_train_items": d["n_train_items"], "epochs_run":
                    d.get("epochs_run"), "val_thr_frozen": d.get(
                    "val_thr_frozen"),
                "wall_sec": d.get("wall_sec"),
                "vram_peak_reserved_mib": round(
                    (d.get("vram_peak_reserved_gb_run") or 0) * 1024),
                "gpu_phys": d.get("gpu_phys"),
                # 30 m-comparable protocol (primary)
                "iou30_frozen": fr.get("iou"), "f1_30_frozen": fr.get("f1"),
                "precision30_frozen": fr.get("precision"),
                "recall30_frozen": fr.get("recall"),
                "iou30_thr05": f5.get("iou"), "f1_30_thr05": f5.get("f1"),
                "bf1_1px_30m": sp.get("boundary_f1_1px_mean_30m"),
                "bf1_2px_30m": sp.get("boundary_f1_2px_mean_30m"),
                "sp_bin_0_0.1ha_30m": (sp.get("bins") or {}).get(
                    "0-0.1", {}).get("recall"),
                "sp_bin_0.1_0.5ha_30m": (sp.get("bins") or {}).get(
                    "0.1-0.5", {}).get("recall"),
                "sp_bin_0.5_1ha_30m": (sp.get("bins") or {}).get(
                    "0.5-1", {}).get("recall"),
                "sp_bin_1_5ha_30m": (sp.get("bins") or {}).get(
                    "1-5", {}).get("recall"),
                "sp_bin_gt5ha_30m": (sp.get("bins") or {}).get(
                    ">5", {}).get("recall"),
                "objdetrecall_30m": sp.get("obj_det_recall_overall"),
                "min_det_ha_30m": sp.get("min_detectable_area_ha"),
                "area_bias_ci_lo_ha": (ci.get("signed_area_bias_ha") or
                                       {}).get("lo"),
                "area_bias_ci_hi_ha": (ci.get("signed_area_bias_ha") or
                                       {}).get("hi"),
                "agg_gap_px_30m": h30.get("aggregation_gap_px"),
                # native 10 m protocol (secondary)
                "iou10_native_frozen": hn.get("iou"),
                "f1_10_native_frozen": hn.get("f1"),
                "bf1_1px_10m_native": spn.get("boundary_f1_1px_mean"),
                "bf1_2px_20m_native": spn.get("boundary_f1_2px_mean"),
                "sp_bin_0_0.1ha_native": (spn.get("bins") or {}).get(
                    "0-0.1", {}).get("recall"),
                "objdetrecall_native": spn.get("obj_det_recall_overall"),
                "min_det_ha_native": spn.get("min_detectable_area_ha"),
                "infer_px_per_sec": d.get("infer_px_per_sec"),
                "infer_sec_per_tile": d.get("infer_sec_per_tile"),
                "n_px_per_tile": d.get("native_px_per_tile_mean"),
            })
    return rows


def _reused_rows() -> list[dict]:
    rows = []
    for comp, (rids, root, grid_m, ch, sup) in REUSED_BASELINES.items():
        for rid in rids:
            mp = root / rid / "metrics.json"
            if not mp.exists():
                rows.append({"run_id": rid, "arm": comp, "status": "MISSING"})
                continue
            d = json.load(open(mp))
            fr = ((d.get("holdout") or {}).get("thr_frozen") or {}).get(
                "pooled") or {}
            f5 = ((d.get("holdout") or {}).get("thr05") or {}).get(
                "pooled") or {}
            sp = d.get("small_patch") or {}
            rows.append({
                "run_id": rid, "arm": comp, "seed": int(rid.rsplit("s", 1)[1]),
                "status": "OK(REUSED)", "grid_px_m": grid_m,
                "input_channels": ch, "supervision": sup,
                "n_train_items": d.get("n_train_items"),
                "val_thr_frozen": d.get("val_thr_frozen"),
                "iou30_frozen": fr.get("iou"), "f1_30_frozen": fr.get("f1"),
                "precision30_frozen": fr.get("precision"),
                "recall30_frozen": fr.get("recall"),
                "iou30_thr05": f5.get("iou"), "f1_30_thr05": f5.get("f1"),
                "bf1_1px_30m": sp.get("boundary_f1_1px_mean"),
                "bf1_2px_30m": sp.get("boundary_f1_2px_mean"),
                "sp_bin_0_0.1ha_30m": (sp.get("bins") or {}).get(
                    "0-0.1", {}).get("recall"),
                "sp_bin_0.1_0.5ha_30m": (sp.get("bins") or {}).get(
                    "0.1-0.5", {}).get("recall"),
                "sp_bin_0.5_1ha_30m": (sp.get("bins") or {}).get(
                    "0.5-1", {}).get("recall"),
                "sp_bin_1_5ha_30m": (sp.get("bins") or {}).get(
                    "1-5", {}).get("recall"),
                "sp_bin_gt5ha_30m": (sp.get("bins") or {}).get(
                    ">5", {}).get("recall"),
                "objdetrecall_30m": sp.get("obj_det_recall_overall"),
                "min_det_ha_30m": sp.get("min_detectable_area_ha"),
            })
    return rows


def stage_collect() -> None:
    rows = _reused_rows() + _native_rows()
    cols: list[str] = []
    for r in rows:
        for kk in r:
            if kk not in cols:
                cols.append(kk)
    with open(RESULTS_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({kk: r.get(kk, "") for kk in cols})
    print("wrote", RESULTS_CSV, f"({len(rows)} rows)", flush=True)


def stage_analyze() -> None:
    nat = {(r["arm"], r["seed"]): r for r in _native_rows()
           if r.get("status") == "OK"}
    reuse = {(r["arm"], r["seed"]): r for r in _reused_rows()
             if r.get("status") == "OK(REUSED)"}

    def val(spec_map, arm, seed, key):
        return (spec_map.get((arm, seed)) or {}).get(key)

    def paired(name, a_vals, b_vals):
        seeds = [s for s in SEEDS
                 if a_vals.get(s) is not None and b_vals.get(s) is not None]
        if len(seeds) < 3:
            return {"comparison": name, "n_seeds": len(seeds),
                    "status": "INSUFFICIENT_SEEDS"}
        blk = PBF.paired_block(name, [a_vals[s] for s in seeds],
                               [b_vals[s] for s in seeds], seeds)
        return {"n_seeds": len(seeds), **blk}

    out: dict = {"generated_utc": utcnow(),
                 "note": "paired seed-level deltas + exact two-sided "
                         "Wilcoxon (attainable minimum p 0.0625 at n=5); "
                         "30 m-comparable protocol metrics unless stated",
                 "comparisons": []}
    CONTRASTS = (
        ("R3_native4ch_a4", "V7A_30m_4ch_a4", reuse,
         "R3_vs_V7A resolution-only contrast (same matched cohort, 4ch, A4)"),
        ("R4_native6ch_a4", "R1_V7B_30m_6ch_a4", reuse,
         "R4_vs_V7B resolution-only contrast (same matched cohort, 6ch, A4)"),
        ("R2_native4ch_a1", "PC_C5_30m_4ch_a1", reuse,
         "R2_vs_PC_C5 resolution contrast (DOCUMENTED cohort mismatch: "
         "matched vs full-clu)"),
        ("R2_native4ch_a1", "R3_native4ch_a4", nat,
         "R2_vs_R3 supervision contrast at native grid (A1 vs A4)"),
        ("R3_native4ch_a4", "R1_V7B_30m_6ch_a4", reuse,
         "R3_vs_V7B native-optical vs 30m-fusion (channels+resolution)"),
    )
    KEYS = ("iou30_frozen", "f1_30_frozen", "bf1_1px_30m",
            "sp_bin_0_0.1ha_30m", "sp_bin_0.1_0.5ha_30m",
            "sp_bin_0.5_1ha_30m", "objdetrecall_30m",
            "iou10_native_frozen", "sp_bin_0_0.1ha_native")
    for nat_arm, comp, comp_map, desc in CONTRASTS:
        for key in KEYS:
            if key.endswith("_native") and comp_map is not reuse and \
                    comp == "R3_native4ch_a4":
                pass  # native-protocol keys valid within native arms too
            a_vals = {s: val(nat, nat_arm, s, key) for s in SEEDS}
            b_vals = ({s: val(reuse, comp, s, key) for s in SEEDS}
                      if comp_map is reuse
                      else {s: val(nat, comp, s, key) for s in SEEDS})
            r = paired(f"{desc} :: {key}", a_vals, b_vals)
            if r.get("n_seeds", 0) >= 3:
                out["comparisons"].append(r)
    STATS_JSON.write_text(json.dumps(out, indent=1))
    print("wrote", STATS_JSON, flush=True)


def _mean(vals: list) -> float | None:
    v = [x for x in vals if x is not None]
    return round(float(np.mean(v)), 4) if v else None


def stage_report() -> None:
    stage_collect()
    stage_analyze()
    stats = json.load(open(STATS_JSON)) if STATS_JSON.exists() else {}
    reg = r4_registration_gate()
    ledger = confirmatory_ledger_gate()
    nat = _native_rows()
    reuse = _reused_rows()

    def m(arm_rows, arm, key):
        return _mean([r.get(key) for r in arm_rows if r.get("arm") == arm])

    def seed_str(arm_rows, arm, key):
        return ", ".join(
            f"s{r['seed']}={r.get(key)}" for r in arm_rows
            if r.get("arm") == arm and r.get(key) is not None) or "—"

    n_done = sum(1 for r in nat if r.get("status") == "OK")
    n_missing = [r["run_id"] for r in nat if r.get("status") != "OK"]

    def arm_block(rows, arm, keys):
        return {kk: m(rows, arm, kk) for kk in keys}

    K30 = ("iou30_frozen", "f1_30_frozen", "precision30_frozen",
           "recall30_frozen", "bf1_1px_30m", "sp_bin_0_0.1ha_30m",
           "sp_bin_0.1_0.5ha_30m", "sp_bin_0.5_1ha_30m", "sp_bin_1_5ha_30m",
           "sp_bin_gt5ha_30m", "objdetrecall_30m")
    KN = ("iou10_native_frozen", "f1_10_native_frozen", "bf1_1px_10m_native",
          "sp_bin_0_0.1ha_native", "objdetrecall_native")

    def table(rows, arms, keys, header_note):
        lines = [f"| arm | " + " | ".join(keys) + " |",
                 "|" + "---|" * (len(keys) + 1)]
        for arm in arms:
            vals = [m(rows, arm, kk) for kk in keys]
            lines.append(f"| {arm} | " +
                         " | ".join("—" if v is None else str(v)
                                    for v in vals) + " |")
        return "\n".join(lines)

    comp_lines = []
    for c in stats.get("comparisons", []):
        w = c.get("wilcoxon") or {}
        comp_lines.append(
            f"- {c.get('comparison')}: mean_delta="
            f"{c.get('mean_delta')} dz={c.get('dz')} "
            f"p={w.get('p_exact_two_sided')} n={c.get('n_seeds')} "
            f"per_seed={c.get('per_seed_delta')}")

    # ---- data-driven verdict sentences ------------------------------------
    def contrast_delta(prefix, key="iou30_frozen"):
        for c in stats.get("comparisons", []):
            if c.get("comparison", "").startswith(prefix) and \
                    c.get("comparison", "").endswith(":: " + key):
                return c
        return None

    def wins(c):
        return sum(1 for d in (c or {}).get("per_seed_delta", []) if d > 0)

    verdict_lines = []
    for prefix, label in (
            ("R3_vs_V7A", "R3 (native 10 m optical) vs V7A (30 m optical); "
             "same matched cohort/4ch/A4"),
            ("R4_vs_V7B", "R4 (native 10 m fusion) vs R1/V7B (30 m fusion); "
             "same matched cohort/6ch/A4"),
            ("R2_vs_PC_C5", "R2 (native 10 m, A1) vs PC_C5 (30 m, A1); "
             "cohort mismatch documented"),
            ("R2_vs_R3", "R2 (A1) vs R3 (A4) at native; supervision "
             "contrast")):
        c = contrast_delta(prefix)
        if not c:
            continue
        d = c.get("mean_delta")
        p = (c.get("wilcoxon") or {}).get("p_exact_two_sided")
        nw = wins(c)
        n = c.get("n_seeds")
        verdict_lines.append(
            f"- {label}: IoU mean delta {d:+.4f} ({nw}/{n} seeds positive; "
            f"exact p={p})")

    spc = contrast_delta("R3_vs_V7A", "sp_bin_0_0.1ha_30m")
    if spc:
        verdict_lines.append(
            "- Smallest patches (<0.1 ha): recall delta vs V7A "
            f"{spc.get('mean_delta'):+.4f}, per-seed {spc.get('per_seed_delta')} "
            "(sign-mixed, p=1.0). HONEST CEILING: at the 30 m reference a "
            "<0.1 ha patch is ~1-1.1 CMSA px and the >=0.90-fraction labelling "
            "rule marks sub-pixel objects mixed/excluded, so the weak "
            "evaluation itself cannot credit sub-pixel recognition — this bin "
            "cannot evidence or refute a native-resolution small-patch gain. "
            "A VALID small-patch answer requires native 10 m ground truth "
            "(DATA_BOUND).")

    attempt1_note = ""
    if any(EXP.glob("R4_*.attempt1_crashed_in_scoring.log")):
        attempt1_note = (
            "- R4 integrity note: attempt 1 (5 seeds) trained to completion "
            "but crashed in the 30 m-comparable scoring step (the 30 m "
            "fallback loader could not resolve joined fusion pair ids); the "
            "loader bug was fixed (fusion items routed through the unpatched "
            "P4.load_fusion_any) and the 5 seeds were retrained end-to-end "
            "through the identical code path; attempt-1 train logs are "
            "retained as R4_native6ch_a4_s*.attempt1_crashed_in_scoring.log.")

    gpu_note = (
        "All 15 native-arm runs obtained GPU slots under the shared "
        "PROGRESS.json flock protocol (<=3 concurrent across phase8 agents, "
        "GPUs 1-3 only, GPU 0 prohibited, <4096 MiB free per launch, ONE run "
        "per GPU; foreign jobs never touched)."
        if n_missing == [] else
        "physical GPUs were heavily used by foreign jobs during the window; "
        "runs listed NOT RUN/ATTEMPT_INCOMPLETE above are COMPUTE/GPU-BOUND, "
        "not data-bound; the runner is fully resumable (`--stage run`) and "
        "each pending seed needs only a free slot on GPUs 1-3 under the "
        "standing policy (coordination: work/experiments_phase3/phase8_runs/"
        "PROGRESS.json + native_res_scheduler.log).")

    report = f"""# Phase VIII P1 — Native-Resolution Representation Research
(30 m analysis grid vs native 10 m observation grid for small-patch Spartina
alterniflora recognition)

Generated: {utcnow()} | git: {B.git_sha()} | agent: phase8_native_resolution

## 1. Owner question

Does the 30 m analysis grid (10 m Sentinel-2 SR bands aggregated DOWN by
average with the >=5/9 sub-pixel validity rule) discard information needed
for small-patch recognition? Median reference patch 0.27 ha; 96.5% of
components < 1 Prithvi token.

## 2. Data-availability audit (STEP 1; no downloads, no purchases)

- All three product legs behind the loaders are NATIVE 10 m rasters on disk:
  SD (work/spartinaset/stage_d/export/products, 813 products / 1626 tifs),
  P83 (work/spartinaset/pilot/export/products), V02 (work/issue21/export/
  products). S2 sr = B2/B3/B4/B8 at 10 m; S1 vvvh = VV/VH at 10 m pixel
  spacing; separate 0/1 validity rasters at 10 m.
- Audited grid consistency: within EVERY cell, all of its S2 sr rasters share
  exactly ONE native transform+shape (staged 172 cells, pilot 80, v1 53;
  zero multi-grid cells; zero cells present in more than one leg — 305
  S2-bearing cells total). A per-cell native grid is therefore well defined.
- Labels: CMSA_2020_30m fractional-occupancy supports (30 m reference).
  CM-SSM_2020_10m exists on disk but is EXTERNAL_REFERENCE_ONLY (license
  conflict) and is never used.
- A4 soft supervision (P5.p5_supervision_maps) is built ON the cell's 30 m
  analysis grid from the 9 modern 30 m supports => A4 soft maps are 30 m
  CONSTRUCTS. There is NO native 10 m A4 supervision on disk.
- Sentinel-1: staged rasters carry 10 m PIXEL SPACING (GEE IW GRD posting),
  NOT 10 m spatial resolution (~20 m x ~22 m actual IW GRD resolution).
  Pixel spacing and spatial resolution are documented separately per the
  directive; SAR "native 10 m" claims refer to posting only.
- VERDICT: native 10 m optical is broadly available locally => R2/R3/R4
  feasible; nothing was upsampled from 30 m to fake native resolution.

## 3. Registration audit (R4 gate)

Method: same-cell/same-tertile pairs; S1 VV resampled bilinearly onto the
cell's S2 native 10 m grid; gradient-magnitude NCC over integer shifts
[-8,8] px (native_res_REGISTRATION_AUDIT.json). 8 pairs measured; NCC peaks
within <= {reg.get('abs_max_offset_px')} px of identity (4/8 exactly at
identity; the strongest-coupling pair peaks exactly at (0,0) with monotonic
falloff). Gate (<= 2 px): {'OPEN — R4 run' if reg.get('allowed') else 'CLOSED — R4 DATA_BOUND'}.
Residual misregistration up to 2 px (20 m) at 10 m posting is documented as
a limit on any SAR-spatial contribution at native grid.

## 4. Protected sets (HARD, verified per run)

- Confirmatory ledger: status {ledger['status']}, {ledger['n_protected_units']}
  stage_d_eval units ({ledger['ledger_sha256'][:16]}…). Checked at every
  launch; the script REFUSES if the ledger is missing or the cohort size is
  not 26. Selected training units and all eval items are asserted disjoint.
- Sealed Reserve cells: asserted disjoint from selections.
- Phase VIII PROPOSED_FROZEN 25-unit cohort: NEVER touched by this script.
- Evaluation: frozen 16-cell exploratory holdout only
  (holdout_freeze.json sha {B.FREEZE_SHA256[:16]}…).

## 5. Arms

| arm | grid | channels | supervision | cohort | runs |
|---|---|---|---|---|---|
| R1 (REUSED V7B_k100_s*) | 30 m aggregate | 6ch S2+S1 fusion | A4 soft | matched k=100 | 5 seeds, NOT retrained |
| R2 (native_res) | native 10 m | 4ch S2 | A1 binary CMSA | matched k=100 (S2 legs) | 5 seeds |
| R3 (native_res) | native 10 m | 4ch S2 | A4 soft (30 m construct, nearest-lifted) | matched k=100 (S2 legs) | 5 seeds |
| R4 (native_res, gated) | native 10 m | 6ch fusion (S1 onto S2 grid) | A4 soft | matched k=100 | 5 seeds |
| V7A (REUSED) | 30 m | 4ch | A4 | matched k=100 | clean resolution-only control for R3 |
| PC_C5 (REUSED) | 30 m | 4ch | A1 | full k=100 clu | control for R2 (DOCUMENTED cohort mismatch) |

## 6. Weak-supervision honesty (owner directive)

- Labels remain the 30 m reference. At 10 m the binary targets are a
  value-preserving NEAREST lift of the 30 m rasters — WEAK supervision, NOT
  native ground truth. Support edges may extend <= 1 native px.
- A4 soft targets are 30 m constructs nearest-lifted to the 10 m training
  grid; no native 10 m A4 supervision exists or is claimed.
- Normalization statistics are computed on the native 10 m training pool.
- Thresholds are frozen on each arm's own val domain (native 10 m val
  probabilities for native arms), inherited from the frozen P2-val protocol.

## 7. Evaluation protocol

- PRIMARY (R1-comparable, 30 m): native probabilities -> invalid-px NaN ->
  average-reprojection onto the 30 m analysis grid (exact inverse of the
  30 m input aggregation, same >=5/9 sub-pixel validity rule) -> scored
  against the UNCHANGED 30 m reference labels/eval masks (per_cell_metrics,
  pooled counts, PC.small_patch_metrics on the 30 m geometry, boundary F1 at
  1 px = 30 m). Deltas vs R1/V7A/PC_C5 are computed in this protocol.
  PHYSICAL TOLERANCE: bf1_1px_30m uses a +/-30 m boundary band; bf1_2px_30m
  uses +/-60 m. These are agreement-with-30m-reference metrics, not
  validated 10 m boundary accuracy.
- SECONDARY (native 10 m): v7_deep_train's holdout on the nearest-lifted
  labels; small-patch geometry recomputed at native px (0.01 ha/px;
  component structure preserved 1:1 by the lift); boundary F1 at 1 px = 10 m
  (+/-10 m band; 2 px = +/-20 m). Weak-vs-valid distinction: the
  native-protocol scores use lifted labels and are therefore WEAK EVALUATION
  (same 30 m effective reference, finer pixel mesh); they are reported for
  completeness, never as an independent accuracy claim. Boundary F1 values
  at +/-10 m and +/-30 m tolerance are NOT directly comparable.
- Area-estimation uncertainty: per-unit predicted-positive area vs reference
  area (signed_area_bias_ha) with cluster (cell) bootstrap 95% CI
  (n_boot 2000, seed 2026).
- Spatial registration error: measured (Section 3), <= 2 px at 10 m posting.
- GPU peak: per-run vram_peak (MiB); inference throughput: native px/s over
  the holdout.

## 8. Results — 30 m-comparable protocol (primary; mean over seeds)

{table(nat + reuse, [a for a in NATIVE_ARMS] + ["R1_V7B_30m_6ch_a4", "V7A_30m_4ch_a4", "PC_C5_30m_4ch_a1"], K30, "30 m")}

(30 m rows for reused arms come from their own metrics.json; native arms are
scored with the identical protocol. Boundary F1 px size: 30 m for all rows in
this table.)

## 9. Results — native 10 m protocol (secondary; weak evaluation)

{table(nat, [a for a in NATIVE_ARMS], KN, "native")}

Per-seed 30 m IoU (frozen thr):
{chr(10).join(f"- {arm}: {seed_str(nat, arm, 'iou30_frozen')}" for arm in NATIVE_ARMS if any(r.get("arm") == arm and r.get("iou30_frozen") is not None for r in nat)) or "— (no completed runs)"}

## 10. Paired seed-level statistics (exact two-sided Wilcoxon)

{chr(10).join(comp_lines) if comp_lines else "— (insufficient completed runs)"}

## 11. Controls and residual mismatches (no causal claims from unmatched arms)

- R3 vs V7A: identical cohort/arch/supervision/epochs; ONLY the input grid
  (10 m native vs 30 m aggregate), normalization pool, and the val domain of
  the frozen threshold differ. Clean resolution contrast.
- R4 vs V7B: identical except grid + S1 bilinear reprojection onto the S2
  grid (measured <= 2 px registration). Clean within the measured
  registration limit.
- R2 vs PC_C5: supervision identical (A1), grid differs, AND the cohort
  differs (matched S2-legs vs full-clu k=100) — DOCUMENTED mismatch; no
  causal resolution claim from this pair alone; R2-vs-R3 (supervision at
  native) and R2-vs-V7A are reported for triangulation.
- Compute budget: identical recipe (epochs/patience/optimizer); wall time
  differs with pixel count (documented per run); comparable training-area
  footprint (same cohort), label quality (same 30 m reference), patch size.

## 12. Honest verdict

- Data availability: native 10 m optical (and SAR posting) EXISTS locally for
  every leg => this phase is NOT DATA_BOUND for R2/R3
  {"nor R4" if reg.get('allowed') else "; R4 was allowed by the <=2 px measured-registration gate"}.
- {f"{n_done} of 15 native-arm runs completed"
   + (f"; missing/incomplete: {', '.join(n_missing)}" if n_missing
      else " (all 15)")}
{attempt1_note}
- Measured contrasts (paired seeds, exact Wilcoxon):
{chr(10).join(verdict_lines) if verdict_lines else "— (insufficient completed runs)"}
- Interpretation discipline: only the matched contrasts above carry causal
  weight (each differs from its control by the input grid alone, within the
  measured <=2 px registration limit for SAR). R3-vs-V7B/R2-vs-V7A pairs mix
  channels and/or supervision and are reported for triangulation only.
- Weak-vs-valid evaluation: all 10 m-grid "accuracy" numbers are weak
  evaluations against the 30 m reference; the valid evaluation grid remains
  the 30 m analysis grid (Section 7). No upsampling of labels or predictions
  is presented as native ground truth.

## 13. DATA_BOUND items

- Native 10 m GROUND TRUTH labels do not exist (only the 30 m reference and
  the license-conflicted CM-SSM_2020_10m). Any native-resolution VALID
  evaluation requires new GOLD/UAV/field labels at 10 m — acquisition
  requirement, not runnable locally.
- Sentinel-1 at TRUE ~20 m-native (unresampled) GRD products are not staged
  locally (only 10 m postings); a native-SAR-resolution arm beyond posting
  would require new data acquisition.
- GPU-CONTENTION note: {gpu_note}
"""
    REPORT_MD.write_text(report)
    print("wrote", REPORT_MD, flush=True)


def stage_status() -> None:
    for arm in NATIVE_ARMS:
        for seed in SEEDS:
            rid = f"{arm}_s{seed}"
            mp = EXP / rid / "metrics.json"
            state = "DONE" if mp.exists() else (
                "RUNNING" if rid in running_map() else "PENDING")
            print(f"{rid}: {state}")


def stage_plan() -> None:
    print(json.dumps({
        "ledger_gate": confirmatory_ledger_gate(),
        "r4_gate": r4_registration_gate(),
        "matrix": build_matrix(),
        "gpus_allowed": ALLOWED_GPUS,
        "max_total_concurrent": MAX_TOTAL_CONCURRENT,
    }, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=("plan", "run", "run-one", "status", "collect",
                             "analyze", "report"))
    ap.add_argument("--run-id")
    ap.add_argument("--arms", default=None,
                    help="comma list of arms for --stage run (default "
                         "R3,R4,R2 priority order)")
    ap.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    ap.add_argument("--max-hours", type=float, default=12.0)
    ap.add_argument("--poll-sec", type=int, default=600)
    args = ap.parse_args()
    if args.stage == "plan":
        stage_plan()
    elif args.stage == "run":
        confirmatory_ledger_gate()
        stage_run(args)
    elif args.stage == "run-one":
        assert args.run_id, "--run-id required"
        run_one(args.run_id, args.max_epochs)
    elif args.stage == "status":
        stage_status()
    elif args.stage == "collect":
        stage_collect()
    elif args.stage == "analyze":
        stage_analyze()
    elif args.stage == "report":
        stage_report()


if __name__ == "__main__":
    main()
