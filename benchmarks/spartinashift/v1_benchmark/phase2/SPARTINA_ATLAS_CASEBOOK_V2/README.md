# SPARTINA ATLAS CASEBOOK V2 — Phase IX

This casebook indexes real Atlas products by region and evidence class. It
does not create new predicted-area estimates and does not promote any
candidate site to GOLD. **Confirmed species-evidence layer: EMPTY (GOLD=0).**

## How to read a case

Each entry distinguishes:

1. **Observation/coverage** — actual S2/S1 date and valid-data mask; no-data
   is not absence.
2. **Reference product** — SILVER/external RS-derived map with source and
   vintage; not independent species truth.
3. **Model prediction** — frozen checkpoint + threshold; not confirmed area.
4. **Uncertainty/routing** — disagreement, geographic qualification, SAR
   validity, expert selected or `ABSTAIN`.
5. **Ecological evidence** — documentary presence, field/soil/specimen or
   expert review grade; only a completed GOLD chain would enter the confirmed
   layer (none currently).
6. **Management evidence** — verified event dates/documents; before/after
   prediction differences are uncontrolled associations.

## Regional index

| region/case | map artifact | evidence status | Phase IX qualification |
|---|---|---|---|
| Jiangsu | `../atlas_phase_viii/ATLAS_VIII_REGION_JIANGSU.png` | CMSA/CMSSM/geodata mix; no GOLD | strongest confirmatory subregion but not independent validation; LOPO IoU 0.097 |
| Shanghai / Chongming M3 | `../atlas_phase_viii/ATLAS_VIII_REGION_SHANGHAI.png`, `ATLAS_VIII_CASE_R00348-C00155_M3.png`, `..._C00156_M3.png` | management documents only; no GOLD | uncontrolled before/after; 2024 observation can precede treatment; no causality |
| Zhejiang | `../atlas_phase_viii/ATLAS_VIII_REGION_ZHEJIANG.png` | CMSA-heavy metadata; new presence points not linked to cells | LOPO IoU 0.082 despite large eval support; label/observation confounding unresolved |
| Fujian | `../atlas_phase_viii/ATLAS_VIII_REGION_FUJIAN.png` | 35 China coordinate rows (4 source families); no cell link | best southern LOPO fold 0.171; not causal evidence |
| Guangdong | `../atlas_phase_viii/ATLAS_VIII_REGION_GUANGDONG.png` | 9 coordinate rows / 4 families incl. Zhanjiang UAV paper metadata | LOPO 0.026; no independent polygons acquired; priority evidence site |
| Guangxi | `../atlas_phase_viii/ATLAS_VIII_REGION_GUANGXI.png` | 3 coordinate rows; gov bulletins metadata | LOPO 0.067; small eval support; no GOLD |
| Shandong | `../atlas_phase_viii/ATLAS_VIII_REGION_SHANDONG.png` | 5 coordinate rows; no GOLD | best LOPO 0.271 / strong NDVI separability; positive-control region only |
| M4 Jiuduansha | `../atlas_phase_viii/ATLAS_VIII_CASE_R00342-C00158_M4.png` | management timeline | herbicide area is program record, not model accuracy; no causal inference |
| SF Bay | `../atlas_phase_viii/ATLAS_VIII_SFBAY_DATA_BOUND_PATCH_PLAN.png` (if present) + international update | historical Landsat vegetation proxy; ISP program polygons | DATA_BOUND for 10 m inference; no species map/treatment effect |
| Native US Atlantic | `../atlas_phase_viii/ATLAS_VIII_NATIVE_US_ATLANTIC_PRESENCE.png` | presence-only records; taxa separated | points ≠ extent/absence; no prediction layer implied |
| Willapa / US Gulf / Europe / Oceania / Korea-Japan | see `INTERNATIONAL_SPECIES_EVIDENCE_UPDATE.md` | 19 Phase IX rows, S1=0 | metadata/occurrence/management only; no new map inference |

## Routing and abstention overlays

No per-pixel routing GeoTIFF was produced in Phase IX; the V8 experiment
produces item/region-level policy results, not a new map classification.
Do not symbolize `QA_GATE` as if a spatial routing map existed. When a future
map uses routing, it must carry the selected expert, SAR valid fraction,
coverage and abstained footprint. Current quantitative policy evidence:
`V8_PARTIAL_SAR_REPORT.md` and `V8_SELECTIVE_PREDICTION_REPORT.md`.

## Dashboard

`docs/atlas/ATLAS_DASHBOARD_PHASE_IX.html` is self-contained and includes
compressed versions of the existing panels plus Phase IX evidence/routing
summaries. It is an audit/communication product, not a web GIS service.

## Source manifest

`ATLAS_PHASE_IX_PREDICTION_MANIFEST.json` records PRESENT vs NOT_PRODUCED
layers with SHA-256 where available. Absence of a layer means no artifact was
produced, not zero ecological value.
