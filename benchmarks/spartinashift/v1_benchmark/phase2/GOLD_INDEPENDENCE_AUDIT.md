# GOLD INDEPENDENCE AUDIT (Phase III, recomputed)

Date: 2026-11-30. Tool: `../phase3_gold_independence_audit.py`; machine evidence: `GOLD_INDEPENDENCE_AUDIT.json`; append-only tracking: `GOLD_REVIEW_STATUS.csv` (30 SITE_REGISTERED rows).

## Verdict: PASS

- All 30 GOLD candidates: **min 9.867 km** to any v0.2 panel cell center (rule: ≥4.9 km) — center-to-center distance underestimates footprint separation, so the margin is conservative.
- **min 20.298 km** to any sealed-Reserve cell center; zero candidates inside the Reserve membership list (cell-id check only; Reserve labels never read).
- Zero candidates inside any split membership (`BENCHMARK_V1_SPLIT_MANIFEST.json` cells).
- Selection provenance (Phase II): deterministic habitat/background-prior ranking from the frozen coastal pool with the label registry consulted only for prior covariates (Murray intertidal context), never for positive/negative supervision.

Combined with the Phase II isolation audit (all 30 original Tier-1 candidates conflicted → new deterministic cohort), the independent-validation cohort remains structurally disjoint from every development surface. Promotion gate and role-separated annotation workflow: `GOLD_ANNOTATION_WORKFLOW/GOLD_ANNOTATION_WORKFLOW.md`.
