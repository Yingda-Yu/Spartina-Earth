# GOLD ACQUISITION FEASIBILITY (Phase II P2-A)

Date: 2026-11-30. Companion to `GOLD_SPATIAL_CONFLICT_AUDIT.md`. Question: can the 30 new candidates (`GOLD_NEW_CANDIDATE_REGISTRY.csv`) realistically be promoted to GOLD under Phase II constraints (no purchase, no Reserve contact, no automatic promotion)?

## 1. EO acquisition (feasible, standard pipeline)

- All 30 candidates are cells of the same frozen CNA10K coastal grid whose landing machinery already exists (`work/issue21` exporter + QA gate). Landing S2/S1/Landsat for 30 cells is the same operation performed for the 53-cell panel; no new authorization class is required.
- Constraint check: no national bulk export is needed or proposed — 30 cells ≈ 6% of one panel-size job.
- Seasonal windows identical to the frozen protocol (autumn DOY 260–320, desired 2–3 obs per cell-year).

## 2. Independent reference evidence (the actual bottleneck)

Per the frozen promotion rule, GOLD requires independent evidence — not GEODATA/CMSA/CM-SSM. Public, no-purchase avenues, ranked by feasibility:

| Avenue | Feasibility | What it can provide | Risk |
|---|---|---|---|
| National wetland / coastal survey publications (government bulletins, provincial marine reports) | HIGH (public) | presence/absence at site level, dates, sometimes areas | site precision often coarse; license = government open data, verify per document |
| Peer-reviewed field studies in the candidate lat bands | HIGH (public) | expert-verified Spartina presence, GPS points, dates | point evidence, not polygons; need per-paper license check |
| University / reserve monitoring programs (e.g. coastal NNRs) | MEDIUM | high-quality field data | requires contact/permission — Owner approval per engagement |
| UAV / aerial campaigns | LOW within Phase II | polygon-grade GOLD | cost, permits; out of scope without explicit approval |
| Crowdsourced imagery interpretation | NOT ELIGIBLE | — | explicitly barred from promotion to GOLD |

Honest expectation: within Phase II, literature-and-bulletin evidence can realistically support **site-level GOLD-lite** (presence/absence with date and expert source) for a subset of the 30; polygon-grade GOLD needs UAV/field campaigns that are out of authorized scope.

## 3. Recommended path

1. Rank tier-A candidates by evidence likelihood (province literature density around Yancheng–Sheyang, Yellow River Delta, Fujian/Zhejiang bays).
2. For each, run the document search (license + date + species identification evidence recorded per candidate in the registry's future columns).
3. Land EO bytes only for candidates with at least one independent evidence lead (avoid 30-cell landing with zero reference prospects).
4. Anything promoted is recorded with evidence provenance and license; anything lacking evidence stays `NEW_CANDIDATE_PENDING_EVIDENCE`.

If step 2 yields zero viable leads across all 30, GOLD is declared **BLOCKED (evidence-poor)** for this phase — recorded honestly, no fabricated promotions.
