# GOLD SPATIAL CONFLICT AUDIT (Phase II P2-A)

Date: 2026-11-30. Tool: `../phase2_gold_conflict_audit.py` (rerunnable). Evidence: `GOLD_SPATIAL_CONFLICT_ROWS.csv`, `GOLD_NEW_CANDIDATE_REGISTRY.csv`, `GOLD_AUDIT_SUMMARY.json`. No Reserve label pixel was read; Reserve membership uses only the frozen cell-id JSON. Cell footprints approximated as 10 km tiles around frozen `china_coastal_cells_v1_1_core_frozen.csv` centers (CNA10K grid); buffer = `edge_proximity_rule_m` = 300 m from the frozen registry.

## 1. Why the 30 original candidates are all conflicted (30/30)

| Verdict | n | Detail |
|---|---|---|
| SPATIAL_OVERLAP (train) | 14 | candidate cell IS a Phase I train cell (EO bytes and, where present, label sources already used) |
| SPATIAL_OVERLAP (validation) | 2 | R00198-C00039 (Hainan), R00344-C00157 (Shanghai) |
| SPATIAL_OVERLAP (test) | 1 | Liaoning test cell |
| RESERVE_CONFLICT | 13 | candidate cell is one of the 24 sealed Reserve members — **cannot be pursued without Owner approval to unseal or re-designate** |

Root cause: the v0.2 candidate registry drew its pool from the *same* 53-cell panel that later became the dev split + Reserve. GOLD=0 was therefore structural, not an acquisition failure: **the panel leaves zero non-conflicted cells inside itself.**

Conflict-type decomposition per Owner's taxonomy:
- **Spatial overlap** — 17/30 (candidate center inside a dev cell footprint).
- **Buffer overlap** — 0/30 additional (all spatial overlaps are exact-cell; the remainder are Reserve members, for which buffer logic is moot).
- **Historical data-source overlap** — all 17 dev-overlap candidates have landed EO bytes used by Phase I; the label sources present per candidate are recorded per row in `GOLD_SPATIAL_CONFLICT_ROWS.csv` (`source_overlap` column). Even where a candidate's *label* sources are absent, its EO pixels participated in training, so any "independent" reference acquired there would still be spatially dependent.

## 2. New candidate selection algorithm (deterministic, no label peeking)

Pool: all 3,319 cells of the frozen `china_coastal_cells_v1_1_core_frozen.csv`. Exclusions, applied in order:

1. cell ∈ 53-cell panel (dev **and** Reserve footprints both block — Reserve is never read and never approached);
2. `production_eligible != True`;
3. `admin_class == WATER_NEAR_CHINA` (offshore water tiles are weak background controls — recorded as a limitation, not silently dropped);
4. center within 300 m of any panel footprint (buffer rule);
5. **no label product of any kind is consulted** (non-panel cells have none landed — the selection uses only frozen metadata: Murray intertidal presence/fraction within 30 km, admin class, coordinates).

Tiers: **A HABITAT_PRIOR_SITE** (Murray intertidal present within 30 km; 20 slots), **B BACKGROUND_PRIOR_SITE** (intertidal absent; 10 slots). Region spread: deterministic round-robin over 5° latitude bands (selected range 15.8–40.5°N, Beibu Gulf to Bohai). Minimum distance from any selected candidate to any panel footprint: 4,865 m (> 16× buffer).

Status of every new candidate: `NEW_CANDIDATE_PENDING_EVIDENCE`. **Nothing is promoted to GOLD automatically** — promotion requires independent field/UAV/expert evidence and permission under the Issue #11 protocol, exactly as the frozen promotion rule demands. High-resolution imagery or expert guessing never upgrades a candidate by itself.

## 3. Consequences for the benchmark

1. GOLD acquisition remains possible but must land *new* cells (new EO + new reference evidence) — this requires the standing export/census machinery, not Owner-visible new authorizations beyond what Phase II already permits for investigation; no purchase is involved.
2. The 13 Reserve-conflicted candidates stay untouched; if the Owner later wants Reserve-adjacent GOLD, that is a separate explicit approval.
3. If new-candidate evidence acquisition also stalls, the honest fallback is to treat reference-disagreement research (P2-B) as the label-quality track and record GOLD as BLOCKED — not to re-run GOLD=0 loops on the conflicted registry.
