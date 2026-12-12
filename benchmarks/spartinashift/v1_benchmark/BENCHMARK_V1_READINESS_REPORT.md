# BENCHMARK_V1_READINESS_REPORT

Date: 2026-11-28. Per-track readiness under EFFECTIVE v0.2.2 +
LABEL_USAGE_POLICY_V1 on the frozen BENCHMARK_V1 dataset
(SPLIT_V1_SEED42_DEV29_REV1). Track readiness is judged independently —
no track's READY implies another's. Evidence: BENCHMARK_V1_FREEZE_SUMMARY.json,
BENCHMARK_V1_SUPPORT_MATRIX.csv, BENCHMARK_V1_LABEL_COVERAGE.csv
(all computed from real reads on 2026-11-28).

## Track readiness

| Track | Task basis | Data support | Verdict | Conditions |
|---|---|---|---|---|
| A — In-domain | ID_S2_CMSA2020 (also ID_L8_GEODATA2020) | 24 train cells (8 CMSA-positive), val 2, test 3; 144+136 S2 obs | **READY** | spatial audit exit 0; val-only selection; test touched once |
| B — Cross-Year | CY_S2 2020→2021 (CMSA); CY_L8 GEODATA 2015→2020 | both years present per cell (S2 280 obs; L8 2015 106 valid incl. repair, 2020 57) | **READY** | label-source difference (CMSA vs CMSA; GEODATA vs GEODATA) is the tested shift, documented per run |
| C — Cross-Region | leave-one-region-out: ZJ(4), FJ(6), JS(4), SD(4) dev cells | ≥2 cells per province except ZJ=4/SD=4/JS=4/FJ=6 — all ≥3 reportable cells | **READY** | per-province retrain required (region_task_cells); per-region CIs wide (n=4-6 cells) — reported honestly |
| D — Cross-Sensor | XS_S2_GEODATA2020 vs train L8_2020→GEODATA_2020 | L8 2020: 57 valid obs; S2 2020: 144; same year, same label source | **READY** | native-resolution honesty: L8 30 m vs S2 10 m→30 m analysis grid; per-native-resolution tables kept separate |
| E — Optical+SAR | S1_CMSA2020, SARFUSE_CMSA2020 | 106 paired S1+S2 cell-years; S1 144 obs 2020 | **READY** | SAR-only expected weak (2 bands); paired cells only; natural vs controlled dropout separated (Track G) |
| F — Sparse-Temporal | obs_limit subsampling on S2 cell-years | cells have 3-6 obs per year → n∈{1,2,3} supportable; n≥4 NOT universally supported | **PARTIAL: READY for n=1,2,3** | n=4/6/12 NOT_RUN (insufficient obs per cell-year); no observation replication permitted |
| G — Missing-Modality | controlled dropout on paired cells + natural missingness masks | 106 paired cell-years | **READY** | dropout applied at test observations only; natural missingness (cloud/gaps) derived from real VALID masks |
| H — Management-Shift | treatment records | 0 verified records | **BLOCKED** | DATA MISSING (H8 ledger); never scored synthetically |

## Global gates

- Protocol: v0.2.2 EFFECTIVE (owner-approved 2026-11-28).
- Readiness (protocol level): READY_FOR_SPARTINASHIFT_V0_2_2_PROTOCOL
  (V0_2_2_READINESS_DECISION.json).
- Labels: SILVER-SUPERVISED only; GOLD = 0 → all results Class 1/2.
- Reserve: 24 cells sealed (373 valid products untouched).
- Smoke gate: PASS 5/5 model classes × 8 checks (SMOKE_TEST_REPORT.json).
- Known honest limitation (recorded up front): cross-cell pixel-level
  transfer at ~0.3% positive rate is hard (single-cell RF transfer
  IoU ≈ 0.01; see dataset card §5). This is the phenomenon under study
  (Failure class 1/7/10), not a data defect; the benchmark executes
  regardless and reports measured degradation with CIs.

## Execution decision

Tracks A/B/C/D/E/G: execute conventional baselines E01-E06 × seeds
{42,17,2026} under equal budgets. Track F: n=1,2,3 only. Track H: BLOCKED.
Foundation models (E07-E09) proceed after adapter validation on landed
bytes (FOUNDATION_MODEL_COMPATIBILITY_MATRIX.csv).
