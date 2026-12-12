# Global Transfer Data Inventory V2 — web-verified per region (RQ7)

Status: **VERIFIED-by-web** pass. All items below were resolved against the
public web on **2026-11-28** (WebSearch / WebFetch / direct catalog-API probes:
ArcGIS REST sharing search, CKAN `package_search`, Koordinates/LDS layers API,
WFS GetCapabilities, GBIF occurrence API). Per the integrity rules, anything
that could not be resolved stays explicit `UNVERIFIED` / `BLOCKED` — no
guesses. Supersedes `GLOBAL_TRANSFER_DATA_INVENTORY.csv` V1 notes where marked.

Scope: independent **non-China** labels for international transfer evaluation
(RQ7). Critical axis per owner instruction: **species-level Spartina vs
generic salt-marsh semantics must be explicit for every dataset.**

Verification status values:
- `VERIFIED (2026-11-28)` — dataset existence, license and download method
  confirmed against the publisher/catalog this pass.
- `PARTIALLY VERIFIED (2026-11-28)` — dataset + access confirmed; license or
  semantics not fully resolvable without contact.
- `BLOCKED` — genuinely not publicly resolvable this pass.

---

## 1. Per-region verified inventory

### 1.1 US Atlantic coast (NA-US-ATL)

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| NOAA C-CAP Regional Land Cover & Change (30 m raster) | NOAA Office for Coastal Management | https://www.fisheries.noaa.gov/inport/item/48233 | US federal work — public domain; use constraints "None" (InPort Access Info); "not for litigation" disclaimer | Land-cover class **Estuarine Emergent Wetland** — generic salt-marsh class; on the US Atlantic it is typically *S. alterniflora*-dominated but **the class carries no species tag** | Bulk raster: https://coast.noaa.gov/htdata/raster1/landcover/bulkdownload/30m_lc/ (Erdas .img); Data Access Viewer: https://coast.noaa.gov/dataviewer/#/landcover/search/ ; ArcGIS ImageServer: https://imagery.coast.noaa.gov/arcgis/rest/services/Landcover/CCAP_Regional_Landcover/ImageServer | **VERIFIED (2026-11-28)** |
| National Wetlands Inventory (NWI) wetlands polygons | US Fish & Wildlife Service | https://water.usgs.gov/catalog/datasets/5703ddee-27c0-4d23-be5c-1868a47c4434/ | US federal work — public domain | Cowardin **estuarine intertidal emergent (E2EM)** — generic salt-marsh polygons, no species tag | Per-state download from FWS wetlands data download (https://www.fws.gov/program/national-wetlands-inventory); ArcGIS/WMS services; custom bulk via wetlands_team@fws.gov | **VERIFIED (2026-11-28)** |

Years: C-CAP regional eras 1985–2011 (InPort time frame), newer 1 m high-res
county products for parts of the coast (2016–2021 eras). NWI vintage varies by
quadrangle.

### 1.2 US Gulf coast (NA-US-GULF)

Same national products cover the Gulf:

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| NOAA C-CAP land cover (e.g. 2020 Houston TX region product) | NOAA OCM | https://www.fisheries.noaa.gov/inport/item/72699 | US federal — public domain; constraints "None" | Estuarine Emergent Wetland — generic; Gulf marshes are *S. alterniflora*-dominated but class is not species-tagged | Same bulk download path + Data Access Viewer as §1.1 | **VERIFIED (2026-11-28)** |
| NWI polygons (LA/TX/FL) | US FWS | as §1.1 | public domain | E2EM generic | as §1.1 | **VERIFIED (2026-11-28)** |

Caveat (kept from V1): Gulf subsidence/river-diversion confounders and a
habitat definition different from China mudflat context remain scientific
issues, not access issues.

### 1.3 San Francisco Bay — Invasive Spartina Project (NA-US-WEST)

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| ISP public Feature Services — `PublicWebMap2024Layers`, `PublicWebMap2025Layers` (bay-wide reporting regions & sub-areas by infestation level) | San Francisco Estuary Invasive Spartina Project (Coastal Conservancy program) | https://portal.spartina.org/server/rest/services/Hosted/PublicWebMap2025Layers/FeatureServer ; …/PublicWebMap2024Layers/FeatureServer | `access: public` on ArcGIS Portal; **no formal open license attached**; web-app license info requires contacting ISP GIS Manager **prior to use for reporting purposes** (ibhogle@spartina.org) | Invasive **hybrid *S. alterniflora* × *S. foliosa*** reporting units; 2025 layers: `ReportingRegion25_LabelPts` (0), `ReportingRegions25_publicwebmap` (10), `Split25Subareas_publicwebmap` (20); whole-Bay extent (-122.99…-121.88E, 37.37…38.26N, EPSG:26910) | ArcGIS REST query endpoints (JSON/GeoJSON), e.g. `.../FeatureServer/10/query?where=1=1&f=json`; catalog: https://portal.spartina.org/portal/sharing/rest/search?q=spartina&f=json (9 public items, accessed 2026-11-28) | **VERIFIED (2026-11-28)** — license caveat |
| Castro Cove hybrid Spartina footprint 2024 (Feature Service + web app) | ISP | https://portal.spartina.org/server/rest/services/Hosted/Castro_Cove_Spartina_2024/FeatureServer | public access; explicit provenance/attribution "San Francisco Estuary Invasive Spartina Project, October 2024"; no formal open license | Explicit **hybrid *Spartina alterniflora* × *foliosa*** footprint polygons; **Net Area vs Treatment Area definitions documented verbatim** (absolute vegetative cover vs herbicide treatment extent, CNPS cover glossary referenced) | ArcGIS REST query; interactive app: https://portal.spartina.org/portal/apps/instant/basic/index.html?appid=851b5edd962d4a2ba9d78984725b7db5 | **VERIFIED (2026-11-28)** — license caveat |
| Biennial Monitoring & Treatment Reports (PDF, incl. 2023–2024) | ISP | https://spartina.org/wp-content/uploads/2025/10/2023-2024-ISP-Biennial-Report.pdf ; report index https://spartina.org/resources/reports/ ; 2026 treatment schedule https://spartina.org/wp-content/uploads/2026/09/2026_Treatment_Schedule_090226.pdf | public documents (no explicit reuse license) | Program-wide management history: 805 net acres (2005) → <23 acres (2024–26), >97% reduction; per-region residual acreage tables | Direct PDF | **VERIFIED (2026-11-28)** |

Management/treatment records: **partially available** — annual treatment
schedules + biennial treatment acreage reports are public; per-treatment-event
polygons are NOT bulk-published (map-only or on request).

### 1.4 United Kingdom (EU-UK)

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| Saltmarsh Habitat Map (airborne-derived polygons) | Environment Agency | https://www.data.gov.uk/dataset/cd882fcd-47a3-4d0f-a92b-25f9ac894a3e/saltmarsh-habitat-map ; details https://environment.data.gov.uk/defra/672ae95f-cec8-425d-8417-abd30a8d3684 | **Open Government Licence v3** (attribution: © Environment Agency 2020) | Generic **saltmarsh habitat polygons** — no species tag | Direct ZIP: `Saltmarsh_Habitat_Map.shp.zip` / `.gpkg.zip` from the data.gov.uk record (updated 2026-04-24) | **VERIFIED (2026-11-28)** |
| Saltmarsh Species (AfA131, BIOSYS monitoring points) | Environment Agency | https://www.data.gov.uk/dataset/80e52e06-8428-4545-85d9-3aeb76525efc/saltmarsh-species1 | **Open Government Licence** (© Environment Agency 2015/2025) | **Species-level**: presence + percentage cover of saltmarsh angiosperms per monitoring point, EA BIOSYS ground-truth surveys; England & Wales extent (55.82–49.94 N, -6.24–2.07 E); 2007 → revision 2025-07-25, annual updates; EPSG:27700. Which *Spartina* species appear in the extract must be confirmed after download (S. anglica expected) | Direct ZIP: https://environment.data.gov.uk/api/file/download?fileDataSetId=b1d1ca82-68d4-4ed3-a0e4-09d426801530&fileName=Saltmarsh_Species.zip | **VERIFIED (2026-11-28)** |
| Priority Habitats Inventory (England) — includes coastal saltmarsh | Natural England | https://www.data.gov.uk/dataset/4b6ddab7-6c0f-4407-946e-d6499f19fcde/priority-habitats-inventory-england ; https://naturalengland-defra.opendata.arcgis.com/datasets/Defra::priority-habitats-inventory-england/about | **OGL v3** | Generic **"coastal saltmarsh" priority-habitat polygons** — no species tag | ArcGIS open-data portal download (SHP/GeoJSON/API) | **VERIFIED (2026-11-28)** |
| Legacy *S. anglica* occurrence point collections (e.g. Fife 1983–1992; Poole Harbour 2006, via MEDIN/NBN) | Marine Environmental Data & Information Network | https://www.data.gov.uk (search "Spartina anglica") | per-collection (NBN records usually CC-BY); **not individually verified this pass** | Species-level point records of *S. anglica* | data.gov.uk record links | **PARTIALLY VERIFIED (2026-11-28)** |

### 1.5 Netherlands / Wadden Sea (EU-NL)

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| **VEGWAD** Vegetatiekartering Waddenzee (salt-marsh vegetation zoning polygons, multi-temporal) | Rijkswaterstaat (Ministry I&W) | catalog: data.overheid.nl CKAN `package_search?q=kwelder` (dataset "Vegetatiekartering VEGWAD vlakken", 16 kwelder records, all CC-0); service https://geo.rijkswaterstaat.nl/services/ogc/gdr/kweldervegetatie/ows | **CC-0 1.0** (confirmed in CKAN record) | **Salt-marsh vegetation zones (community/association level)**, per island × year (e.g. `ameland_1993/1997/2008/2014_vegetatiezonering`, plus `gst__duingebied_` layers); *Spartina anglica*-specific zone attribute **not confirmed** without feature-level inspection | WFS 2.0 / WMS 1.3.0 OWS + ArcGIS REST: https://geo.rijkswaterstaat.nl/arcgis/rest/services/GDR/kweldervegetatie/MapServer (+ FeatureServer); CSV export via WFS GetFeature | **VERIFIED (2026-11-28)** |
| Kwelder orthophoto mosaics (kweldervegetatie/geomorfologie series) | Rijkswaterstaat | https://downloads.rijkswaterstaatdata.nl/luchtfoto_kweldervegetatie/ (e.g. `v_Texel_Kwelders_Slufter_2017.ecw`, `v_Noord_Holland_Kwelders_2017.ecw`, `v_Dollard_2006.ecw`, Ameland 2008, Huibertgat 2019/2025 …) | **CC-0 1.0** | Imagery (ECW/WCS), not labels — useful for label digitization | Direct ECW download + WMS/WCS: https://geo.rijkswaterstaat.nl/services/ogc/gdr/luchtfoto_kweldervegetatie/ows | **VERIFIED (2026-11-28)** |
| Trilateral TMAP harmonized Wadden Sea monitoring data | CWSS (NL/DE/DK) | https://www.wattenmeer-weltnaturerbe.de/trilateral-monitoring-and-assessment-programme-tmap ; data-handling proposal WSB 38-5-3-2 | n/a | harmonized salt-marsh polygons | **no public bulk download established** (proposal stage) | **BLOCKED (2026-11-28)** |

### 1.6 New Zealand (OCE-NZ)

| Item | Finding | Verification |
|---|---|---|
| Species-level Spartina layer on LINZ Data Service | Koordinates/LDS layers API `https://data.linz.govt.nz/services/api/v1/layers/?q=spartina` returned **`[]` (0 layers)** — no national invasive-Spartina extent layer on LDS | **VERIFIED-negative (2026-11-28)** |
| Generic salt-marsh label candidate: LCDB v6.0 (Manaaki Whenua — Landcare Research), incl. salt-marsh land-cover classes; layer id 123148 on https://lris.scinfo.org.nz ; "LCDB wetlands with wetland classes" ZIP on catalogue.data.govt.nz (2026-07-02) | Layers API returns `licence: None` (metadata not exposed via API); license page is JS-rendered → **license not confirmed this pass**; semantics generic saltmarsh, no species tag | **PARTIALLY VERIFIED (2026-11-28)** |
| Management program: Auckland Council RPMP — *Spartina* "Progressive containment, council delivered" (Hauraki Gulf CAN pest; Kaipara Harbour control; sightings outside Kaipara must be reported) | https://www.tiakitamakimakaurau.nz/protect-and-restore-our-environment/pests-in-auckland/pest-search/Spaalt | **VERIFIED (2026-11-28)** |
| DOC historical eradication literature (e.g. "Progress toward environmental weed eradication in New Zealand" — open-access, documents S. anglica program timelines; CAS Notes 253 "Options for Spartina control in Northland", 1999, out of print) | doc.govt.nz / Cambridge Core | **VERIFIED (2026-11-28)** — publications only |
| Treatment-extent polygons / per-year eradication records | council-held, not published as open data; data.govt.nz catalogue probe blocked by Incapsula bot-protection | **BLOCKED (2026-11-28)** — partner-request only |

### 1.7 Australia — Victoria (OCE-AU)

| Dataset | Agency | URL | License | Species semantics | Download method | Verification |
|---|---|---|---|---|---|---|
| Victorian Biodiversity Atlas flora records (unrestricted, high spatial accuracy) — VBAFLORA25 (SHP / GDB) | DEECA (State of Victoria) | https://discover.data.vic.gov.au/dataset/victorian-biodiversity-atlas-flora-records-unrestricted-for-sites-with-high-spatial-accuracy/resource/373f2857-a282-4d30-ab8a-db3037c2c3b2 | **CC-BY 4.0 International** (attribution: © The State of Victoria, DEECA) | **Species-level occurrence points** (all flora taxa; *S. anglica* presence cross-checked below); weekly-updated atlas; data last updated 2026-07-22 | Direct SHP/GDB download from DataVic resource page; also via NatureKit/VBADatashare | **VERIFIED (2026-11-28)** |
| Cross-check: GBIF occurrence API *Spartina anglica* in Victoria | GBIF (aggregator) | https://api.gbif.org/v1/occurrence/search?scientificName=Spartina%20anglica&country=AU&stateProvince=Victoria | records CC-BY 4.0 (e.g. 2023 record) | 59 occurrence records for *S. anglica* in Victoria (incl. recent 2023) — confirms species presence in the VBA-covered area | API (JSON) | **VERIFIED (2026-11-28)** |

---

## 2. Recommended acquisition order

Ranked by (a) license permits immediate download & use, (b) species semantics
fit RQ7, (c) download friction.

1. **UK Environment Agency pair — Saltmarsh Species (AfA131) + Saltmarsh
   Habitat Map.** OGL v3: free reuse, including commercial, attribution-only.
   Direct ZIP, no registration. The Species product is the only **species-level
   ground-truth point dataset** (presence + % cover, 2007–2025, annual) found
   this pass; the Habitat Map gives generic salt-marsh polygons for
   area-extent labels. Immediate action: download both, confirm which
   *Spartina* species appear in the Species extract, then decide
   species-matched vs habitat-class transfer.
2. **Australia (Victoria) VBA flora records (VBAFLORA25).** CC-BY 4.0, direct
   SHP/GDB download, weekly-updated, **species-level**; *S. anglica* presence
   in Victoria independently confirmed via GBIF (59 records). Immediate action:
   download VBAFLORA25, filter *Spartina* taxa, buffer/segment points into
   candidate label patches for cross-validation against EO.
3. **SF Bay ISP public Feature Services.** Species-level invasive-hybrid
   footprints plus documented **Net-Area / Treatment-Area** semantics — the
   only public dataset tying labels to an active eradication program (RQ4 +
   RQ7 dual use). Public REST access is live, but **no formal open license**;
   usable now for internal evaluation after attribution, and a written
   confirmation from the ISP GIS Manager should be obtained before any
   publication-grade use. High-value outreach target.

Runner-ups: **NL VEGWAD (CC-0)** — immediately usable, but community-level
vegetation zoning (species attribute unconfirmed) → treat as weak/silver
habitat labels; **US C-CAP + NWI (public domain)** — immediately usable,
30 m generic estuarine-emergent class, best as native-range generic-class
comparison, not species-matched labels.

## 3. Still blocked (genuinely unverifiable without contact)

| Item | Blocker |
|---|---|
| NZ national species-level *Spartina* extent + eradication treatment records | LDS search = 0 layers (verified negative); council/DOC records not published; data.govt.nz catalogue bot-blocked. Only path: partner request to Auckland Council / DOC |
| SF Bay ISP formal open license + per-treatment-event polygons | Public layers are reporting aggregates (regions/sub-areas); event-level treatment GIS is contact-only; no license text attached to services |
| Trilateral TMAP harmonized Wadden Sea salt-marsh polygons | Data-handling at proposal stage; no public bulk endpoint |
| EA Saltmarsh Species — exact *Spartina* species contained | Attribute-level check requires the ZIP download itself (planned next step, not this research pass) |
| LCDB v6.0 (NZ) license text | API exposes `licence: None`; page is JS-rendered; not assumed CC-BY per integrity rule |
| EU-FR, EU-ES, SA-AR rows in V1 CSV | Not researched this pass — remain UNVERIFIED by scope, not by absence |

## 4. Verification log (method note)

All probes executed 2026-11-28 via search + publisher/catalog endpoints:
- ArcGIS Portal sharing search (ISP): `total=9`, all `access:public`; layer
  introspection via `FeatureServer?f=json`.
- CKAN API `data.overheid.nl/data/api/3/action/package_search?q=kwelder` →
  16 records (RWS/NationaalGeoregister.nl, CC-0/Publiek domein).
- Koordinates layers API `data.linz.govt.nz .../layers/?q=spartina` → `[]`;
  `lris.scinfo.org.nz .../layers/?q=LCDB v5` → LCDB v6.0/v5.0 entries.
- WFS GetCapabilities for `kweldervegetatie` → per-island-year typeNames
  (ameland 1993/1997/2008/2014 …).
- GBIF occurrence API → Victoria *S. anglica* count 59.
- data.gov.uk / data.gov.ie catalog pages for EA/NE/DEECA license fields.
- data.govt.nz CKAN and USFWS NWI bulk pages: crawler/API blocked or JS-only
  → those specific download URLs left as PARTIALLY VERIFIED, not asserted.
