# SPARTINASET PILOT EXPORT REPORT (Stage C — PREPARED, NOT SUBMITTED)

Date: 2026-11-30. Status: **PREPARED_NOT_SUBMITTED_AWAITING_OWNER_APPROVAL**. Manifest: `SPARTINASET_ACQUISITION_MANIFEST.json` (shortlist + pilot subset with per-unit isolation/support fields). No GEE export task has been created or submitted; per the Phase III mandate, actual new exports require the Owner's explicit approval instruction limited to this pilot.

## 1. Pilot scope (all caps enforced)

| Limit | Mandate cap | Pilot plan |
|---|---|---|
| Spatial units | ≤100 | **83** |
| Observation products | ≤500 | **498** (83 × 6) |
| Estimated landed storage | ≤100 GB | **≈5.3 GB** (measured v0.2 average 10.8 MB/observation product: 7.6 GB / 722 products) |
| Nationwide bulk export | prohibited | not proposed anywhere in the plan |

Product plan per unit: S2 2020 autumn tertiaries E/L/M (harmonized 6-band schema) + S1 2020 autumn tertiaries E/L/M (VV/VH), each with sr + qapixel + valid GeoTIFFs — identical to the v0.2 freeze export path, so label adapter (`PILOT_LABEL_ADAPTER_V1`) and QA machinery apply unchanged.

## 2. Pre-export checks (mandated)

- **Task count**: 498 export tasks — within GEE's default pending-task allowance (3,000); re-verify at submission time. Batched ~20 parallel tasks → est. 1.5–3.0 h export wall + QA pass.
- **Storage**: ≈5.3 GB + labels/QA overhead (<7 GB total); 92.7 GB headroom under the 100 GB cap.
- **GEE quotas**: task count + concurrent-export limits recorded above; no egress cost (free/open Copernicus data, export to project bucket).
- **Data licensing**: S2/S1 = Copernicus free/open (existing practice); no new license exposure.
- **Spatial isolation**: every pilot unit is ≥9.8 km from any dev-train cell center and outside panel/Reserve/GOLD footprints by construction of the candidate universe (`km_to_nearest_train` recorded per unit).
- **Positive support**: pilot prioritizes strata A (positive-rich, reference-positive ≥ both-source agreement) then B (fragmented positives) then C (hard-negative coastal with Murray intertidal context); per-unit `geodata2015_pos_km2` / `cmssm2020_pos_km2` recorded.

## 3. What happens on approval (execution checklist)

1. Re-verify GEE quota + idle GPUs (no GPU needed for export; QA uses CPU).
2. Submit 498 tasks in resumable batches (existing `work/issue21/export/tasks` machinery, new manifest id); checkpoint progress after each batch.
3. QA each landed product (v0.2 QA gates unchanged: grid alignment, QA_RADSAT/SEN2 agreement, nodata fraction); honest rejections recorded, never silently dropped.
4. Land labels via `PILOT_LABEL_ADAPTER_V1` per unit; update `SPARTINASET_REGISTRY.csv` fields (label_tier → SILVER, qa_status, positive stats) in a NEW registry issue (registry v1 immutable).
5. Stop immediately at any cap breach (units >100, products >500, storage >100 GB).

## 4. If approval is not given

Pilot remains prepared; Stage D expansion manifest stays frozen; all existing-data workstreams (label science L01–L06, Prithvi, scaling experiments on the 29 dev cells + landed panel) continue unaffected.
