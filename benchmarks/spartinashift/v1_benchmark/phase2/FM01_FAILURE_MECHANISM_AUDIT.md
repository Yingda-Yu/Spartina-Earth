# FM01 AnySat failure-mechanism audit + bounded corrective experiment (Phase III)

Date: 2026-11-30. Trigger: PHASE_II_INTEGRITY_CLOSURE item 5 — the Phase II FM01 runs executed with a RANDOM-initialized encoder (torch.hub entrypoint default `pretrained=False`; harness omitted the flag). The mandated bounded corrective rerun is complete. Historical run dirs untouched; all rerun artifacts live in `FM01_anysat_pretrained_*` (+ `FM01_anysat_pretrained` aggregate).

## 1. Setup parity

Identical harness, identical task/varianent mapping (s1_asc → S1_CMSA2020; s2_degraded → ID_S2_CMSA2020), identical dev-only tuning, identical seeds/config; only difference = `pretrained=True` (official checkpoint AnySat.pth, 503,756,453 B, sha256 `ce1246527a28bade624048c448a1fa473ca85791b998f562ce2bcc3dcac93d4f`, 125,905,447 params).

## 2. Results (dev-validation positive observations, threshold 0.5)

| Metric | s1_asc random → pretrained | s2_degraded random → pretrained |
|---|---|---|
| Probe pos-obs IoUs | 0.040 / 0.029 / 0.021 → **0.049 / 0.052 / 0.032** | 0.054 / 0.000 / 0.020 → **0.042 / 0.000 / 0.017** |
| Probe best-obs recall | 0.772 → **0.693** | 0.883 → **0.717** |
| Seg-head pos-obs IoUs | 0.0 / 0.0 / 0.0 → **0.0026 / 0.0027 / 0.0026** | 0.0 / 0.0 / 0.0 → **0.0080 / 0.0038 / 0.0059** |

(Full per-obs rows incl. AP/Brier/ECE: `work/experiments_phase2/FM01_anysat_pretrained_{s1_asc,s2_degraded}/summary.json`; CSV updated in `FOUNDATION_MODEL_RESULTS.csv`.)

## 3. Findings (failure mechanism)

1. **The Phase II FM01 conclusions survive the correction — with amended numbers.** Official pretraining does NOT materially improve frozen-feature separability: probe IoUs stay in the same 0.01–0.05 band (slightly up for s1_asc, slightly down for s2_degraded) and probe best-obs recall actually drops (0.77→0.69, 0.88→0.72 — random features fire more liberally). Every FM01-derived statement in `SPARTINAFM_GAP_ANALYSIS_V2.md` therefore stands qualitatively, but must cite the pretrained numbers; the "recall 83%" figure was a random-encoder artifact and is retired (pretrained: 69–72%).
2. **Pretraining helps only the decoder path**: the segmentation head produces small-but-nonzero IoU (0.003–0.008) where random features collapsed to exactly 0.0 — i.e. frozen pretrained tokens carry *some* spatial signal a linear decoder can use, while random tokens carry none for the head. The signal remains far below the scratch U-Net baseline (dev-val positive-cell IoU 0.19) and far below any practical threshold.
3. **Mechanism**: the probe's class-balanced logistic regression on 768-d tokens cannot separate Spartina from confounders (mudflat/water/aquaculture edges) under either initialization — consistent with Phase II R06 (per-pixel separability AP 0.065 vs 3.1% base rate). Pretraining does not fix a label-support and confounder problem; it is not a tuning failure.
4. **Corrective-experiment boundary**: per mandate, the rerun is bounded — same data, same protocol, one flag. No architecture search, no fine-tuning was attempted.

## 4. Status updates propagated

- `FOUNDATION_MODEL_RESULTS.csv`: init column of the two Phase II rows corrected to `RANDOM_INIT (pretrained flag omitted — PHASE_II_INTEGRITY_CLOSURE item 5)`; two pretrained rows appended.
- `SPARTINAFM_GAP_ANALYSIS_V3.md` (Phase III) will cite the pretrained values as the FM evidence line.
