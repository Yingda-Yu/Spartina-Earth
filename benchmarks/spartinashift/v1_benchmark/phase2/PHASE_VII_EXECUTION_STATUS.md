# PHASE VII EXECUTION STATUS

**Date:** 2026-12-09 · Branch `reboot/spartina-earth-m2-7-repair` · PR #22 OPEN (never merged)
**State:** ALL Phase VII work complete EXCEPT the one-time confirmatory evaluation — PAUSED AT THE OWNER GATE.

## Workstream status

| workstream | status | evidence |
|---|---|---|
| P0-a Confirmatory re-verification | **DONE, GATED** | dry-run PASS 2026-12-09: registry checksum equal (`e351270e…`), disjointness true (26 ∉ 24 Reserve / 16 holdout / 227 dev), selection rule re-applied → unique `B_unet_k200_clu_s7_20261207`, checkpoint SHA `50c18825…86fda` VERIFIED, thr 0.40 + secondary 0.50, pad [416,416], preprocessing reproduced (481/0 skipped, B2 0.0717, B8 0.1555), label audit 1,825 opens / 0 violations; `CNA10K-R00227-C00072` = MISSING_NO_2020_EO per frozen policy. One-time command prepared; `SPARTINA_CONFIRMATORY_APPROVED` NOT set |
| P0-b SpartinaFM V7 prototype | **DONE** | commit `feadba4`: `run_phase7_v7_prototype.py` (import-reuse orchestration) + `SPARTINAFM_V7_IMPLEMENTATION.md`; runs under `work/experiments_phase3/phase7_runs/`; no prior-phase artifact touched |
| P1-a Joint V7 ablation | **DONE** | 25/25 runs (V7-A..E × 5 seeds), 0 failed; identical matched S1/S2 cohort (98/100 matched, 2 excluded/seed); results in `V7_ABLATION_RESULTS.csv` + `V7_PAIRED_STATS.json` |
| P1-b GOLD annotation | **DONE** | commit `cb55756`: 15/15 packages, 8/8 checklist elements; 3 × PACKAGE_COMPLETE, 12 × CANDIDATE_PENDING_EXPERT_REVIEW; **GOLD = 0**, zero promotion, reviewer/adjudicator/agreement fields explicitly EMPTY; N2-26/27 append-only-record discrepancy documented |
| P1-c Model comparison | **DONE** | `V7_ABLATION_RESULTS.csv` 45 rows = 25 V7 + 20 REUSED baselines (B_unet / B_segformer / PC_C4 / PC_C5, verified not retrained); same dev cohorts; confirmation cohort & Reserve untouched |
| P2 Ecological continuation | **DONE** | commit `2329bbf`: `PHASE_VII_ECO_NOTES.md` — Chongming/Jiuduansha M3 monotonic decline + M4 treatment response (C156 2025 valid_frac 0.22 confound flagged), SF Bay 748-scene trajectory + L8/9 update requirements, native/invaded recount (27,540 records; alterniflora China = 0), Atlas VII delta plan; species-vs-generic-marsh distinction explicit throughout |
| P2-b Temporal/missing-modality | **DONE (preparation only)** | `TEMPORAL_MODALITY_RESEARCH_PLAN.md`: date-FiLM irregular encoder, modality dropout (rates matched to measured S1 slot coverage 520/526 = 98.86%), missing-observation-aware inference — all NOT-YET-VALIDATED, no capability claimed |

## Key Phase VII scientific results

- **V7-B (C5 + 6ch + A4, the full combination): pooled holdout IoU 0.183 ± 0.024** — best mean and lowest variance of all arms; the first configuration in the project above 0.15 mean on the exploratory holdout.
- Every V7 ingredient is directionally supported 5/5 seeds: six-channel package Δ+0.134 (vs V7-A), A4 soft supervision Δ+0.126 (vs A1), C5 vs C4 Δ+0.049; C5 vs U-Net NOT_DISTINGUISHABLE on mean (Δ+0.020, 2/3 seeds) — C5's contribution is variance reduction.
- Minimum attainable exact p at n=5 is 0.0625; no claim of p<0.05 is made anywhere.
- The six-channel gain is reported as the **package** effect; the Phase VI architecture-confound caveat (SAR-specific unique information NOT demonstrated) is preserved.
- Confirmed at scale: A4 supervision is a stabilizing ingredient, not merely competitive — its removal (V7-C) collapses mean IoU to 0.057 with wild seed variance.

## Discipline compliance

GPU 0 prohibited (all 25 training runs on physical GPU 1; <4096 MiB admission check before every launch; foreign jobs on GPUs 2/3 untouched); ≤3 GPUs; no foundation-model pretraining; no Reserve access; no QA relaxation; no historical artifact overwrite; no purchases; no PR merge; no paper submission; 26-unit labels never read (audit-hook verified).

## Commits (in order)

- `2329bbf` — P2/P2-b eco continuation + temporal/modality plan
- `cb55756` — P1-b GOLD queue packages 15/15 (GOLD=0)
- `feadba4` — P0-b/P1-a/P1-c V7 prototype + 25-run ablation + model comparison
- (pending) — PHASE_VII_PREPARATION_REPORT.md + this file

## Owner decision requested (the only remaining action)

One-time confirmatory evaluation of `B_unet_k200_clu_s7_20261207` on the
26-unit `stage_d_eval` cohort. Command (must be run exactly once, with the
approval flag set explicitly by the Owner or on the Owner's explicit
instruction):

```bash
SPARTINA_CONFIRMATORY_APPROVED=1 PYTHONPATH=src \
  /data/yingda/software/miniconda3/envs/spartina-earth/bin/python3.11 \
  scripts/benchmarks/spartinashift/run_phase6_confirmatory_eval.py --execute
```

Failure semantics are pre-registered: checksum mismatch ⇒ FAILED (F3) honest
rejection, no seed substitution; the run is one-shot; the secondary 0.50
threshold is reported alongside 0.40; results land in
`work/experiments_phase3/phase6_confirmatory_eval/`.
