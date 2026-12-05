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

## G1 verification record (2026-12-04, Phase IV)

Both project-approval-tier events were re-verified by fetching the primary
sources:

| entry | document | approval date | cleared area (verified) | status |
|---|---|---|---|---|
| M3 | 沪绿容〔2024〕149号 — 关于崇明北沿湿地互花米草综合防治工程实施方案的批复 (shanghai.gov.cn) | **2024-04-11** (printed 2024-04-15) | 4,408 ha total = 刈割+围淹 4,231.03 + 翻耕深埋 327.29 + 管袋覆盖遮荫 225.33 + 挖根清除 22.37 ha; investment 630.98M CNY; zone 崇启大桥→六滧港 north-Chongming tidal flat | **G1-VERIFIED** (areas exact-match registry) |
| M4 | 沪绿容〔2024〕117号 — 上海市九段沙湿地国家级自然保护区互花米草治理项目实施方案的批复 (lhsr.sh.gov.cn PDF) | **2024-03-19** (printed 2024-03-26) | 7,161 ha total = 刈割+围淹 ≈1,562 + 药剂(高效盖草能 ≈3,123 / 抗米净 ≈2,476); replanting 1,508 ha; investment 1,123.88M CNY; zones 江亚南沙/上沙/中下沙 | **G1-VERIFIED** (areas exact-match registry) |

Pre-treatment baseline coverage already landed (pilot83, year 2020, QA PASS):
Chongming north-coast cells R00348-C00155 (27.97 km²), R00348-C00156
(15.52 km²), R00348-C00157 (6.68 km²) — full S1+S2 2020 products on disk;
Jiuduansha-adjacent cells R00342-C00158 (7.93 km²) and R00341-C00158
(6.56 km²) also landed. Both events therefore have **archive-consistent
before/after potential**: 2020 baseline (landed) vs post-2024 (requires new
acquisition, not yet requested — Owner gate applies).

Treatment polygons remain unpublished (project-level geometry only);
zone-level attribution for M4 is feasible via the public NNR boundary.

**Semantic caveat (Phase V P0 correction): approved project area is NOT
the treated Spartina area.** The M3/M4 figures above are project-approval
areas from the批复 documents — they bound the project footprint, not the
Spartina-covered area actually treated at treatment time, nor the area
where Spartina was actually removed (project areas include native-vegetation
zones, tidal flats, and replanting areas such as M4's 1,508 ha). Approval
dates are likewise not treatment dates. Any before/after ecological
comparison (G2/G4) must derive treated footprint from observation evidence
or published implementation records, never from the approval totals.
