# MANAGEMENT & INTERNATIONAL EVIDENCE REGISTRY — Notes

Phase III deliverable 19. Data: `MANAGEMENT_INTERNATIONAL_REGISTRY.csv`
(13 entries: 9 management + 4 international). All entries from real
public sources retrieved 2026-11-30; nothing invented; precision and
license recorded per entry. Companion: GOLD evidence packs
(`GOLD_SITE_EVIDENCE_PACKS/`, 30 China-coast sites) and the Phase I
governance ledger (`docs/governance/MANAGEMENT_EVENTS_LEDGER_V1.csv`,
still 0 VERIFIED_EVENT rows with polygon geometry).

## 1. Management evidence — key structural finding

The record separates cleanly into THREE precision tiers, and the
registry enforces the separation:

1. **Policy tier (M1, M2)** — the national 专项行动计划 (2022–2025) and
   the 2025 completion report (146万亩 ≈ 97,333 ha cleared nationally).
   High authority, zero geometry. These anchor interpretation but are
   NOT spatial events.
2. **Project-approval tier (M3, M4)** — Shanghai Chongming N-coast
   (4,408 ha total; 刈割+围淹 4,231.03 ha) and Jiuduansha NNR (7,161 ha
   across zone-specific methods). Concrete areas + localities +
   methods; polygons not published, but reserve/project footprints are
   independently obtainable. **These are the strongest China-side
   VERIFIED_SPATIAL_EVENT candidates** — before/after S2/L8 coverage
   exists for both.
3. **Aggregate work-report tier (M5, M6)** — Jiangsu city-level
   cumulative figures (9,805 亩; 10万余亩) with method detail but no
   geometry.

International side: Willapa Bay (M7/M8 — peer-reviewed + WSDA annual
acre series, ~3,600 solid ha peak infestation, mandated eradication
since 1994) and San Francisco Bay ISP (M9 — annual 40,000–70,000-acre
mapped surveys with dated treatment; the best-documented program with
georeferenced monitoring).

**Admission rule (unchanged from Phase I):** an event enters the
ledger as VERIFIED_EVENT only with a real treatment footprint
(polygon or authoritative point + method + date). M3 and M4 are the
first candidates that can plausibly clear that bar via footprint
reconstruction from NNR/ecological-redline boundaries; they are
recorded as candidates, not verified — no artificial treatment
boundaries are created.

## 2. International evidence — key findings

- **GBIF** is the only bulk-downloadable international label source
  (occurrence download DOI 10.15468/dl.azcqgm, CC BY-NC 4.0 sample;
  species taxon page confirms introduced status per GRIIS for China,
  Brazil, Australia). **Point occurrences = WEAK-tier labels** under
  `DATA_LICENSE.md`; usable for presence screening and weak-positive
  mining, NOT for segmentation supervision, and NC terms constrain
  training use.
- **Spartina anglica in Europe** (UK/NL): documented invader with
  active control programs (Cromarty Firth SSSI); NBN Atlas is the
  identified follow-up download target (license TODO_VERIFY — no
  assumed license, per data policy).
- Herbarium records (CC0, Europeana/Naturalis) are pre-EO-era point
  documentation — provenance value only.
- BC working group documents an early-detection/manual-removal regime
  — scientifically complementary (small-population dynamics) to the
  large-infestation regimes of China/USA.

**Cross-region transfer claim discipline (per mandate):** no
international transfer performance is claimed anywhere; these
registries establish *label availability and EO compatibility*, which
is the precondition for any future matched evaluation after support
expansion.

## 3. Follow-ups (recorded, not started)

- TODO_VERIFY: NBN Atlas S. anglica download license; ISP GIS layer
  download path; M3/M4 footprint reconstruction from published NNR /
  ecological-redline boundaries.
- None of these blocks any current deliverable.
