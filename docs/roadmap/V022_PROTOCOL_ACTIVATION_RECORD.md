# V022_PROTOCOL_ACTIVATION_RECORD

Date: 2026-11-28. This record documents the formal activation of the
SpartinaShift v0.2.2 QA classification protocol by Owner decision, the
verification performed, and the resulting readiness gate outcome.

## 1. Owner decision

- **Decision**: v0.2.2 QA classification protocol is **EFFECTIVE** as of
  2026-11-28T00:00:00Z.
- **Authorization reference**: Owner command "SPARTINA EARTH — RESEARCH
  EXECUTION PHASE I", section "P0 — Activate v0.2.2 and close readiness
  gates" (2026-11-28).
- **Approval basis cited by Owner**: Phase 2C.1 independent QA
  verification; Phase 2C.2 QA_RADSAT frozen-grid per-pixel verification;
  151,285/151,285 pixel-consistent report; historical classification
  regression; honest-rejection denominator definition; unchanged VALID
  predicate; unchanged spatial isolation and Reserve.

## 2. Verification performed before activation (agent-executed, 2026-11-28)

| Check | Result |
|---|---|
| 7/7 checksummed artifacts match V022_PROTOCOL_CHECKSUM.json (qa_bit_audit, valid_consistency, protocol_final, regression_report, regression_test, regression_results, impact_analysis_2b) | PASS (sha256 verified byte-for-byte) |
| classify_v022.py re-run | exit 0; all 7 assertions pass; exactly 1 reclassification: V021_R00372-C00139_L8_2015_E → HONEST_REJECTION_ZERO_QA_VALID_SURFACE_PIXELS |
| VALID predicate unchanged | v0.2.2 modifies classification semantics only, no raster/predicate change |
| v0.2 / v0.2.1 historical records | preserved verbatim (V0_2_1_FINAL_READINESS_DECISION.json NOT_READY retained; original v0.2 artifacts untouched) |

## 3. Checksum update

- `V022_PROTOCOL_CHECKSUM.json`: protocol_status `PROPOSED_NOT_EFFECTIVE`
  → `EFFECTIVE`; owner_approval recorded with reference and effective
  time; `document_checksum` recomputed:
  `f056294f5a82e926f6d7e077d10a46315ab0120e2a2face056651f398c1e236e`
  (canonical JSON, checksum field excluded from its own hash).

## 4. Readiness gate re-run (real, not asserted)

Script: `benchmarks/spartinashift/v0_2_1_repair/reevaluate_readiness_v022.py`
(exit 0). Output: `benchmarks/spartinashift/v0_2_1_repair/V0_2_2_READINESS_DECISION.json`.

- Frozen Issue #21 verdict rule applied unchanged: readiness requires QA
  batch verdict in {QA_PASS, QA_PASS_WITH_HONEST_SOURCE_REJECTIONS} AND
  GEODATA gate thresholds met on the QA-clean accepted denominator.
- Batch verdict under v0.2.2: **QA_PASS_WITH_HONEST_SOURCE_REJECTIONS**
  (the single v0.2.1 failure is now a classified honest rejection,
  excluded from all denominators — not silently accepted).
- GEODATA gate (measured under v0.2.1, unchanged by v0.2.2): positives
  15 ≥ 12; regions 5 ≥ 3; background 12 ≥ 12 — all met; robustness holds
  even excluding cell R00372-C00139 entirely (14 / 5 / 12).

### Verdict

```
READY_FOR_SPARTINASHIFT_V0_2_2_PROTOCOL
```

Semantics: authorises benchmark dataset freeze (P0-3) and training-pipeline
smoke tests. Formal training runs additionally require the split freeze to
complete (per EXPERIMENT_EXECUTION_PLAN §3 S0→S1). This verdict makes **no
accuracy claim**; SILVER-agreement metrics are never independent accuracy
(see LABEL_USAGE_POLICY_V1.md).

## 5. Scope of v0.2.2 effect

- Exactly one product class reclassified: products whose QA_PIXEL surface
  mask is 0/px across the full raster (zero QA-valid surface pixels) are
  HONEST_REJECTION — excluded from every train/val/test denominator, never
  counted as observations.
- All other v0.2 predicates (VALID r2, S2 s2_scl_qa_v1_1, S1
  dualpol_valid_v2, SR finite-fraction classes) unchanged.
- No retrofitting of historical experiment results; the v0.2 verdict
  ledger is frozen history.
