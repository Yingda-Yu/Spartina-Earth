# PILOT-83 FINAL INTEGRITY REPORT — Phase IV P0

Audit date: 2026-12-04. Auditor: independent re-verification pass (fresh reads, no reuse of prior claims).
Baseline commit audited: `df10ddc53e751e5acdf8df8e21e6cdf45f6a66af`, branch `reboot/spartina-earth-m2-7-repair`, PR #22 **OPEN / MERGEABLE** (not merged, per mandate).
Machine-verifiable companion: `PHASE_IV_VERIFIED_BASELINE.json` (same directory).

Verdict: **PASS — pilot83 baseline is internally consistent and frozen-artifact-clean.** Two clerical corrections and one working-tree repair are documented below; no data-integrity violation found.

## 1. What was verified (all checks PASS)

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Export completeness | **414/414 products landed**, `n_failures_open=0`, all `qa_gate_pass=true` | `work/spartinaset/pilot/export/pilot83_export_index.json` (sha256 `6299a806…288e73`) |
| 2 | Landed volume | **5,459,596,800 bytes (5.46 GB)** on disk, byte-identical to index; cap 100 GB (5.1% used) | disk walk of `export/products/` |
| 3 | GEE task ledger | **621 tasks, all terminal `state=COMPLETED`**; 18 tasks carry historical `errors` entries — exactly the Drive-quota incident records documented 2026-12-03; no dangling open failures | `export/tasks/task_store.json` |
| 4 | File inventory | **828 manifest-referenced files, 0 missing, 0 size mismatch, 100% `grid_verified=true`** (414 products × 2 files: 207 sr + 207 vvvh + 207 valid + 207 dualpol_valid_v2) | per-product manifests under `export/manifests/` |
| 5 | sha256 spot check | **24/24 PASS** (12 products sampled, seed 20261204, all landed files re-hashed against manifest sha256) | audit script output |
| 6 | Registry V2 | 3,319 rows; sha256 `74e1294d3e532c7452fc4accfcbc77e2d938ee83a7599df9259ef2752b0225cc` (matches freeze claim); **83 pilot rows `PASS_GRID_ALIGNED` / SILVER**, dev-eligible, 12 coastal provinces | `datasets/spartinaset/SPARTINASET_REGISTRY_V2.csv` |
| 7 | Registry v1 frozen | 4 v1 files untouched, sha256 heads `f49de5a6` / `b7b5d0a2` / `40f99f6a` / `bc40972e` — match the frozen-record claims byte-for-byte | `datasets/spartinaset/` |
| 8 | Label supports freeze | 913 rows = 83 cells × 11 source-rows (10 sources; CM-SSM 2020 contributes 2 windows); CSV sha256 `0fefc0bb49a29d57…b8290b` matches checksum claim; licensing = `SEE_LABEL_SOURCE_REGISTRY` (no unrestricted-redistribute sources) | `datasets/spartinaset/spartinaset_pilot83_label_supports_v1.csv` |
| 9 | Fixed holdout freeze | 16 cells, seed 2026, `freeze_sha256 0a064242f1562381906566414ce0c725c3ce6a740bdf95038f8904765eb4773d`, composition 13 pilot + 3 panel | `work/experiments_phase3/scaling_v2/holdout_freeze.json` (git `fd0f677`) |
| 10 | Scaling V2 results | 14 rows = 12 OK + 2 `DATA_BOUND_NOT_RUN`; pooled holdout IoU means k=5/10/20/50 = **0.053 / 0.123 / 0.085 / 0.117** — matches published table | `phase2/DATASET_SCALING_V2_RESULTS.csv` |
| 11 | V2 baseline matrix | **12/12 run manifests complete** with holdout IoU; variant means re-derived from manifests: bce_w 0.120, tversky 0.155 (best single run tversky s17 = 0.2765), dualhead 0.167, dual+tversky 0.143 — all match `V2_BASELINE_RESULTS.csv` | `work/experiments_phase3/v2_baseline/*/summary.json` |
| 12 | Reserve integrity | 24 Reserve cells: **zero overlap** with the 83 pilot cells; zero Reserve rows dev-eligible in Registry V2 | `BENCHMARK_V1_RESERVE_CELLS.txt` × registry |

## 2. The 83 ↔ 82 reconciliation (exact account)

Scaling-universe eligibility = landed Sentinel-2 AND CMSA-2020 positive-bearing (cell-level semantics: `positive_area_km2 > 0` in the source support window overlapping the cell).

```
83 pilot cells
 ├─ 3 cells with NO landed products  → excluded (GEE scope was 80 units)
 │    CNA10K-R00292-C00147, CNA10K-R00363-C00145, CNA10K-R00406-C00127
 ├─ 7 cells landed but ZERO CMSA-2020 positivity (all columns = 0) → excluded
 │    R00339-C00157, R00348-C00157, R00417-C00109, R00425-C00108,
 │    R00426-C00112, R00426-C00113, R00428-C00107
 └─ 73 positive-bearing cells with landed S2  → pilot leg of universe
     9 panel P1 cells                          → panel leg of universe
     = 82-cell scaling universe (frozen, 208 items, 709,100 positive px)
```

Independent re-derivation note: a strict `positive_area_km2_in_cell > 0` recount yields 71 pilot cells. The 2-cell difference (`R00338-C00154`: window-level 0.139 km² / 116 pure-positive px; `R00427-C00109`: 0.0195 km² / 10 px) is real, tiny positivity captured by the harness's cell-level rule — inclusion is defensible and the universe is frozen+checksummed, so the harness rule stands and the semantic difference is recorded here rather than silently absorbed.

## 3. Corrections recorded by this audit

1. **"821 files" in prior status docs is a miscount — actual is 828.** 414 products × 2 landed files each (207 S2 sr+valid, 207 S1 vvvh+dualpol). All 828 present and hash-verified. No data impact; future documents must say 828.
2. **Working-tree repair**: `phase2/CLASS_IMBALANCE_ANALYSIS.md` had its committed V2-baseline section (42 lines) deleted in the working tree by an unidentified non-audit action; restored from HEAD `df10ddc` before this audit's commit. Committed history was never affected.

## 4. Honest caveats carried forward (per mandate)

- High CKA ≠ representation sufficiency (Phase III caveat stands).
- 3 seeds ≠ statistical equivalence; seed spread (up to 4.6×) remains the dominant error term in every matrix run.
- Cross-cohort gains are observational, not causal scaling effects; k≥100 remains DATA_BOUND_NOT_RUN.
- The fixed 16-cell holdout has been used for model selection across Phase III/IV runs — all holdout numbers are **exploratory development evidence**, not confirmatory generalization estimates.
- All 414 QA gates are v0.2 driver QA (observation fraction + grid + sha256); no independent label-based product validation has been run on landed bytes beyond the physical audit.

## 5. Audit tooling

Read-only audit executed via `/tmp/p0_audit.py` (outside workspace); no pilot data, registry, label, or Reserve file was modified by the audit. The full machine-readable result is `PHASE_IV_VERIFIED_BASELINE.json`.
