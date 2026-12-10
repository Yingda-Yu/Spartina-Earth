# H5 — Species-Specific Global Spartina Evidence Acquisition — Research Report

Workstream: Phase V / H5 (continues H1 survey → H2 downloads → H label verification).
Generated: 2026-12-06 (UTC). Acquisition script: `work/external/international_species/h5_acquire.py`
(raw log: `work/external/international_species/h5_acquisition_raw.json`; rebuild script
`h5_rebuild_log.py` restores log sections from artifacts — see §7 provenance note).
Deliverables: `GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv` (179 rows), `GLOBAL_SPECIES_DATA_ACQUISITION.json`,
`INTERNATIONAL_TAXONOMY_AUDIT.md`, `INTERNATIONAL_EVIDENCE_MAP.png`, `INTERNATIONAL_BENCHMARK_SUPPORT_MATRIX.csv` (this file is the narrative).

## 1. Scope and design

Owner directive executed: the four H2 generic-marsh assets remain environmental-background
(S5); NO further generic land-cover downloads; a systematic SPECIES-LEVEL search across
occurrence aggregators (GBIF, OBIS, iNaturalist), repository APIs (Zenodo, Dryad, EDI/PASTA,
USGS ScienceBase), and governance portals (SF Bay Invasive Spartina Project, WA state agencies,
NBN Atlas UK, ALA Australia) was run for *S. alterniflora* (= *Sporobolus alterniflorus*),
*S. anglica*, *S. maritima*, the hybrid *S. × townsendii*, and context species *S. foliosa*.
Target geographies: US Atlantic/Gulf (native), US Gulf, US Pacific (historic invasion/eradication),
SF Bay ISP, Willapa Bay WA, UK/NW Europe, Australia/NZ, Korea/Japan.
Hard rules honoured: occurrence points never expanded into pixel labels; treatment footprints
never treated as coverage; DEA Australia kept as environmental-background control only;
generic marsh never species truth.

## 2. Per-portal results (honest statuses)

| Portal | Queries executed | Result | Status |
|---|---|---|---|
| GBIF occurrence/search | 90 taxon×country combos (5 accepted keys × 18 countries) | **24,469 records downloaded** of 43,288 server-side (3 caps: GB anglica 6000/14629, NL anglica 3000/12687, BE hybrid 3000/3503) | OK (100% of combos; 0 failures) |
| OBIS v3 | 11 name-form queries (accepted + synonym names) | 0 records — all queries returned honest zeros (OBIS marine scope does not carry Spartina) | OK (zero-record evidence recorded) |
| iNaturalist v1 | 5 taxa × 18 resolved country places | **4,659 observations** (1,921 research-grade) across 42 non-empty combos (US alterniflora 1000 capped, US foliosa 940, CA alterniflora 921, GB anglica 668, DE 245, FR 181 …) | OK |
| ALA Australia | 4 species (free-text q; lsid route blocked) | dumps acquired: *alterniflora* 26, *townsendii* 94, *maritima* 2; *anglica* **331 known, dump FAILED — HTTP 503 persisted over 12+ retries** | 3 OK dumps + 1 honest UNREACHABLE |
| SF Bay ISP (portal.spartina.org) | ArcGIS sharing/rest search (9 public items) → 3 feature services | **514 features downloaded**: 224 sub-areas by 2025 infestation level, 223 by 2024, 12+12 reporting regions, 12 label points, 31 Castro Cove mapped hybrid patches (attribute `sppfinal="S. alterniflora/hybrid"`) | OK — the single most valuable S2/S4 find of this workstream |
| Zenodo | 7 targeted search terms × 3 attempt rounds | 0 hits — API degraded this window (HTTP 504 Gateway Timeout 66–90 s on most attempts, intermittent 403); Zenodo was reachable on 2026-12-05 for H2 | UNREACHABLE (honest; retry later) |
| Dryad | 3 search terms | 36 dataset hits recorded (titles+DOIs) — candidate S6 leads; no species-level spatial file downloaded yet | OK (metadata only) |
| EDI / PASTA-LTER | 1 search query | HTTP 403/406 — public access not authorized for `searchDataPackages`; EML retrieval not reached | FAILED_AUTH (honest) |
| USGS ScienceBase | 1 search query | Cloudflare JS challenge, HTTP 403 (same as H2) | UNREACHABLE (honest) |
| NBN Atlas UK | 1 count-probe | HTTP 403 to this client/IP | UNREACHABLE (honest) |
| data.ca.gov CKAN | 1 search | 0 packages matching "spartina" | OK (NO_MATCH) |
| data.wa.gov (Socrata) | 1 search | HTTP 403 | UNREACHABLE (honest) |
| WA DNR + WDFW ArcGIS Hub DCAT feeds | 2 feeds (3764 + 439 datasets) | **0 Spartina datasets** in either feed | OK (NO_MATCH — Willapa Bay spatial data not openly published there) |

## 3. Grading distribution (registry, 179 rows)

| Grade | Rows | Meaning in this registry |
|---|---|---|
| S1 | **0** | No species-level spatial segmentation labels found anywhere (verifies H verification's 0-species finding; I1 stays DATA_BOUND) |
| S2 | 1 | ISP Castro Cove species-attributed mapped polygons (31 patches; hybrid *S. alterniflora* × *foliosa*; single site) |
| S3 | 146 | Species occurrence point sets (GBIF 90 per-country dumps, OBIS 11 honest zeros, iNat 42 places, ALA 3) — 29,207 usable coordinates total |
| S4 | 5 | ISP management extents: 2024 + 2025 infestation sub-areas (224+223 polygons with species-resolved net-m² attributes) + 2 reporting-region layers |
| S5 | 5 | Environmental background only: the 4 H2 generic-marsh assets (re-registered with H2 sha256, bytes unchanged) + 1 related guide asset |
| S6 | 22 | Unverified candidate leads (Dryad dataset titles, ISP-adjacent program areas, count-only ALA anglica) — drawn as OPEN markers on the map |

## 4. Acquisitions with checksums

152 files, 15,062,469 bytes total, every file sha256-recorded in
`GLOBAL_SPECIES_DATA_ACQUISITION.json` (`files[]`) and per-row in the registry CSV.
Breakdown: GBIF 90 gzipped JSON dumps (5.72 MB), iNaturalist 42 gzipped JSON dumps (~6 MB),
OBIS 11 JSON files (honest-zero documents), ISP 6 GeoJSON (2.36 MB), ALA 3 gzipped dumps.
Example anchor checksums (full list in the JSON):
- `gbif/Sporobolus_alterniflorus__Loisel__P_M_Peterson___Saarela_US.json.gz` — US *S. alterniflora* 3,227 records
- `governance/isp_sfbay/PublicWebMap2025Layers_layer20_Split25Subareas_publicwebmap.geojson` — 224 sub-areas
- `governance/isp_sfbay/Castro_Cove_Spartina_2024_layer0_castrocove_allspartina241021.geojson` — 31 hybrid patches
Dedup: GBIF/iNat/ALA overlap is by design (GBIF ingests both) — per-record keys documented in the registry and taxonomy audit; zero overlap with H2 rasters.

## 5. Taxonomy audit summary

All five target taxa resolved on the GBIF backbone to *Sporobolus* accepted names with
stable usage keys (9394776, 9398259, 9396295, 9393876, 9382743) — see
`INTERNATIONAL_TAXONOMY_AUDIT.md` for the full synonym/hybrid/native-range table and the
per-portal key-resolution method. establishmentMeans observed on 1,280 GBIF records
(native 714 / introduced 492 / uncertain 74) corroborates the nativity table.
basisOfRecord mix: HUMAN_OBSERVATION 21,355, PRESERVED_SPECIMEN 2,487, MATERIAL_SAMPLE 345,
LIVING_SPECIMEN 169, OBSERVATION 42, OCCURRENCE 70, MATERIAL_CITATION 1.

## 6. Evidence map

`INTERNATIONAL_EVIDENCE_MAP.png` (global + US + Europe + Australia/NZ/NW-Pacific panels,
Natural Earth 10 m admin-0 coastline, public domain): green = S3 points (sampled ≤4,000/panel),
orange fill = S4 ISP sub-areas, blue = S2 Castro Cove polygons, magenta open circles = S6
UNVERIFIED leads (Willapa Bay, Puget Sound, ScienceBase lead), scale bars at 40°N, full
source attribution in the legend/footer. S5 background intentionally not drawn.

## 7. Provenance note (honest)

During the session, a concurrent Zenodo-stage re-run clobbered the raw log twice
(fixed by adding resume semantics). The log was rebuilt from the downloaded artifacts
themselves (each file stores its own query, server count and retrieval timestamp —
`h5_rebuild_log.py`) plus the ISP/ALA manifests; Dryad/EDI/ScienceBase/taxonomy stages were
re-run live. No downloaded byte was affected. Downloaded-file sha256 values were computed
from the bytes on disk after the rebuild, so all checksums are current and verifiable.

## 8. Benchmark support matrix summary

| Track | Status | Basis |
|---|---|---|
| I1 species-level segmentation transfer | **DATA_BOUND** | 0 S1; single-site S2 only (owner rule holds) |
| I2 species occurrence detection | **EXECUTABLE_NOW** in US Atlantic/Gulf, UK/NW Europe, US Pacific, Australia, NZ (DATA_BOUND for KR/JP — sparse) | 29,207 species points + ISP polygons |
| I3 cross-region marsh environmental characterization | **EXECUTABLE_NOW** | H2 S5 assets + S3 species strata |
| I4 invasion management pre-post RS change | **EXECUTABLE_NOW (design) / DATA_BOUND (peak-era imagery)** for SF Bay; DATA_BOUND for Willapa/Puget Sound | ISP 2024/2025 sub-areas + decline-since-peak/peak-year (2004–2009) attributes |
| I5 native vs invasive population characterization | **EXECUTABLE_NOW** | establishmentMeans + nativity table + ISP species-resolved areas |

## 9. Conclusions and recommended next acquisitions

1. The "0 species-level sources" finding of the H verification is now **partially overturned**:
   species-level evidence exists, but it is POINT-based (S3, 29k points) plus one site-level S2
   polygon set and program-level S4 extents — it is NOT segmentation-grade (S1 = 0). China-trained
   mapping models can be OOD-evaluated on species-presence detection and management-change tracks,
   not on species-level segmentation transfer.
2. The ISP portal discovery (portal.spartina.org, public feature services, species-resolved
   attributes, peak-year statistics) is the highest-value acquisition; it directly supports I4
   once peak-era (2004–2009) Landsat imagery is staged.
3. Recommended next acquisitions, in priority order:
   a. **Zenodo retry** (API was 504/403 this window; H2 proved reachability) — the 7-term search and any open species-level files;
   b. **ALA anglica dump** (331 records known; API 503s cleared intermittently — GBIF's 222 AU anglica records provide interim coverage);
   c. **USGS ScienceBase manual browser download** (Cloudflare blocks scripted clients) for Spartina items incl. the SAB conceptual marsh units carried over from H2;
   d. **EDI LTER** (registration-bearing route) for plot-level *S. alterniflora* biomass/growth series (Plum Island, VCR) as native-range population characterization;
   e. **NBN Atlas UK** from a non-blocked IP (UK national precision data for *S. anglica/maritima*);
   f. Willapa Bay / Puget Sound spatial records via WA DNR public-records route (open-data feeds carry zero Spartina datasets — confirmed by keyword census);
   g. Dryad dataset files for the 36 recorded hits, filtering to species-level spatial items.
4. All S6 leads remain UNVERIFIED until their species content is inspected; the registry and
   map mark them accordingly.
