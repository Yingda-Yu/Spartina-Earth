# AnySat D2 READINESS AUDIT (FM01)

Date: 2026-12-06. Companion of `D1_prithvi_audit.json`. Full evidence: `docs/data/D2_anysat_audit.json` + `work/experiments_phase3/D2_anysat_audit/d2_anysat_sanity_probe.json`. Harness: `phase2_fm_anysat.py`. Status: **checkpoint VERIFIED · input contract mechanically satisfied with one GAP (S2 4/10 bands) and one GAP (single-date) · Phase III negative result STANDS — verdict TECHNICALLY_COMPATIBLE_DATA_BOUND.**

## What was verified

- **Official source.** torch.hub `gastruc/AnySat`, entrypoint `anysat` (MIT, © 2023 Damien ROBERT). Weights `AnySat.pth` 503,756,453 B, sha256 `ce124652…3dcac93d4f` — identical to the value recorded at the FM01 corrective rerun (2026-11-30). No vendored copy inside the repo; weights live only in the torch hub cache, code in the hub clone (main-branch archive, no `.git`, so the download-time commit is UNRECORDED; clone `hubconf.py` is byte-identical to upstream main `5f6f475…`, checked today — no entrypoint drift). `flash_attn=False` fallback unchanged.
- **Checkpoint provenance.** Strict reload (`strict=True`) over the official `state_dict`: **0 missing / 0 unexpected keys**, 418 tensors, **125,905,447 params**, embed dim **768**.
- **Input contract.** `patch_size=30` maps one token to one 30 m analysis pixel (30 m grid nearest-upsampled ×3 to the nominal 10 m grid so the extent invariant holds); S1 VV/VH is FULL; S2 is **DEGRADED — 4/10 bands (B2,B3,B4,B8), 6 zero-filled after normalization**; single-date T=1 with nominal DOY 274 (temporal LTAE under-exercised); user-side z-score normalization per README (no canonical stats ship through the hub path).
- **GPU sanity (GPU 4, RTX 3090, torch 2.5.1+cu118).** One frozen-feature pass on pilot83 product `V02_R00344-C00157_S2_2020_E` (Shanghai, 383×394 @30 m): output **[768, 383, 394] fp16, all finite**, valid-px std 0.194 / |mean| 0.155 (no collapse); load 3.7 s, extraction **7.5 s**, peak **770.7 MiB**. No retraining; FM01 suite not rerun; Reserve untouched.

## Negative result preserved

Pretrained AnySat ≈ random init ≈ base rate on pilot83 frozen transfer: probe pooled IoU 0.0444 (S1) / 0.0361 (S2-degraded) in the corrective rerun (CSV, git `1fb7ff9a`), 0.0136 / 0.0260 in `FM01_anysat_pretrained/summary.json` (git `10aa84a6`); seg head ≤ 0.006; val positive-cell AP 0.025–0.044. Records: `work/experiments_phase2/FM01_anysat*/summary.json`, phase2 `FOUNDATION_MODEL_RESULTS.csv` / `FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv`, `PHASE_II_INTEGRITY_CLOSURE.md` item 5.

Re-evaluation is deferred until the Stage D data expansion lands; the binding constraint is training support and label quality, not the model recipe.
