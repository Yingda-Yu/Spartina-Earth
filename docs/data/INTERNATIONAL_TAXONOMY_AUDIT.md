# INTERNATIONAL_TAXONOMY_AUDIT (Phase V / H5)

Workstream: species-specific global Spartina evidence acquisition.
Purpose: pin the exact taxon concepts and portal keys used by H5 so that every acquired
occurrence record traces to an unambiguous species concept, and synonym names
(`Spartina L.` vs accepted `Sporobolus P.Beauv.`) are handled correctly.
Generated: 2026-12-06 (UTC). Resolution method: live GBIF backbone API
(`/v1/species/match?name=...&strict=false` + `/v1/species/{key}`), responses stored verbatim in
`work/external/international_species/h5_acquisition_raw.json` (section `taxonomy`).

## 1. Backbone structure (GBIF)

The GBIF taxonomy backbone (incorporating the Peterson et al. transfers) places all
`Spartina` species in the genus **Sporobolus** P.Beauv.; the genus name `Spartina` Schreb.
is treated as a synonym there. Consequence for occurrence search: queries by the
familiar `Spartina ...` names are synonym matches that resolve to `acceptedUsageKey`
values; all H5 queries used those accepted keys so synonym-named and accepted-named
records are captured together.

| # | Familiar name (as used in task) | GBIF accepted name | GBIF accepted usage key | Match behaviour verified |
|---|---|---|---|---|
| 1 | *Spartina alterniflora* Loisel. | *Sporobolus alterniflorus* (Loisel.) P.M.Peterson & Saarela | **9394776** | `Spartina alterniflora Loisel.` → SYNONYM (usageKey 5290035, acceptedUsageKey 9394776); `Sporobolus alterniflorus` → ACCEPTED 9394776 |
| 2 | *Spartina anglica* C.E.Hubb. | *Sporobolus anglicus* (C.E.Hubb.) P.M.Peterson & Saarela | **9398259** | `Spartina anglica C.E.Hubb.` → synonym match resolving to 9398259 |
| 3 | *Spartina maritima* (Curtis) Fernald | *Sporobolus maritimus* (Curtis) P.M.Peterson & Saarela | **9396295** | `Spartina maritima (Curtis) Fernald` → synonym match resolving to 9396295 |
| 4 | *Spartina × townsendii* H.Groves & J.Groves (sterile F1 hybrid) | *Sporobolus × townsendii* (H.Groves & J.Groves) P.M.Peterson & Saarela | **9393876** | `Spartina x townsendii` and `Spartina townsendii` → SYNONYM (usageKey 5290034, acceptedUsageKey 9393876) |
| 5 | *Spartina foliosa* Trin. (US Pacific native; context species only) | *Sporobolus foliosus* (Trin.) P.M.Peterson & Saarela | **9382743** | `Spartina foliosa Trin.` → SYNONYM (usageKey 5290033, acceptedUsageKey 9382743) |

Hybrid note: *Spartina anglica* C.E.Hubb. is the fertile allopolyploid derived from the
sterile F1 hybrid *S. × townsendii* (*S. maritima* × *S. alterniflora*); both are tracked
as separate taxon concepts (keys 9398259 and 9393876) and acquired separately
(12,736 and 3,614 GBIF records respectively). On the US Pacific coast the invasive
taxon is the hybrid *S. alterniflora* × *foliosa* — a different hybrid pair, covered by the
San Francisco Bay ISP data (attribute `sppfinal = "S. alterniflora/hybrid"`), NOT by the
*× townsendii* concept.

## 2. Species / synonym audit table

| Species (accepted here) | Key synonyms / name variants encountered | Hybrid status | Native range | Introduced / naturalized ranges relevant to H5 targets | Bibliographic pinning |
|---|---|---|---|---|---|
| *Sporobolus alterniflorus* (= *Spartina alterniflora*, smooth cordgrass) | *Spartina alterniflora* Loisel.; *S. alterniflora* var. *glabra* (fide GBIF backbone) | not a hybrid | Atlantic & Gulf coasts of North America (Newfoundland/Quebec → Texas → Mexico/Caribbean) | Europe (rare, early 19th c. introductions, largely displaced by *S. anglica*); US Pacific (San Francisco Bay 1970s; Willapa Bay; Puget Sound — largely eradicated); China (1979 introduction — in-distribution training domain); Australia/NZ (small, largely eradicated); Korea/Japan (introduced, localized) | GBIF API responses in raw log (in-file); range statements = textbook consensus, **TODO_CITATION** before manuscript use (consistent with H verification policy) |
| *Sporobolus anglicus* (= *Spartina anglica*, common cordgrass) | *Spartina anglica* C.E.Hubb.; arises from *S. × townsendii* chromosome doubling | fertile allopolyploid (genome: *S. maritima* × *S. alterniflora*) | none (man-made allopolyploid; origin: southern England, c. 1870) | British Isles (naturalized-dominant), NW European coasts NL/BE/DE/DK/FR, Iberian coasts; introduced: US Pacific (largely eradicated), Australia (VIC/TAS), New Zealand, Korea/Japan (localized) | GBIF API responses in raw log (in-file); origin/dating = textbook consensus, **TODO_CITATION** |
| *Sporobolus maritimus* (= *Spartina maritima*, small cordgrass) | *Spartina maritima* (Curtis) Fernald; *S. stricta* var. *maritima* | not a hybrid | Atlantic/Mediterranean coasts of western Europe + NW Africa (GB/NL/BE/DE/DK/FR/ES/PT) | Introduced: recorded outside native range in some national inventories (AU records exist in ALA; US records sparse) | GBIF API responses in raw log (in-file); **TODO_CITATION** for range details |
| *Sporobolus × townsendii* (= *Spartina × townsendii*) | *Spartina × townsendii* H.Groves & J.Groves; *S. townsendii* | sterile F1 hybrid (*S. maritima* × *S. alterniflora*); first recorded Southampton Water, England, 1870s | none (hybrid; origin region England) | British Isles and NW Europe (where the parent species co-occur); scattered introductions elsewhere | GBIF API responses in raw log (in-file); **TODO_CITATION** |
| *Sporobolus foliosus* (= *Spartina foliosa*, Pacific cordgrass) — context species | *Spartina foliosa* Trin. | not a hybrid (parent of the SF Bay invasive hybrid) | US Pacific coast estuaries (California → Baja) | n/a (native in its range; the *S. alterniflora* × *foliosa* hybrid is the invasive problem) | GBIF API responses in raw log (in-file); **TODO_CITATION** |

Citation policy (repo rule 8 / H verification precedent): all taxon-key claims above are
in-file evidence (verbatim GBIF API responses with retrieval timestamps are stored in
`work/external/international_species/h5_acquisition_raw.json`). Biogeographic range
statements are flagged `TODO_CITATION` and must be pinned to primary literature (e.g.,
morphological/taxonomic treatments and invasion-biology reviews) before appearing in
any manuscript.

## 3. How each portal's taxon keys were resolved

| Portal | Resolution method | Keys / names used |
|---|---|---|
| GBIF (`api.gbif.org/v1/occurrence/search`) | `/v1/species/match` per name; occurrences queried by **accepted usage key** (synonym names automatically aggregated) | 9394776 (*alterniflorus*), 9398259 (*anglicus*), 9396295 (*maritimus*), 9393876 (*× townsendii*), 9382743 (*foliosus*) — per-country filters (18 countries) |
| OBIS (`api.obis.org/v3/occurrence`) | `scientificname=` free-text queries for both accepted (`Sporobolus ...`) and synonym (`Spartina ...`) name forms | 11 name-form queries; all returned **0 records** (OBIS marine taxonomic scope does not carry Spartina occurrence data) |
| iNaturalist (`api.inaturalist.org/v1/observations`) | `/v1/taxa?q=...` name search → taxon id; observations by `taxon_id` + resolved `place_id` | iNat uses the *Sporobolus* names; taxon ids recorded per query in raw log (`inaturalist.taxa`) |
| ALA (`api.ala.org.au/occurrences/occurrences/search`) | free-text `q=Spartina <species>` (quoted exact `taxon_name:` returned 0); lsid route blocked by 503s | per-species dumps for *anglica* (331, dump FAILED 503), *alterniflora* (26), *maritima* (2), *townsendii* (94) |
| SF Bay ISP (`portal.spartina.org`) | ArcGIS REST `sharing/rest/search?q=spartina`; species association carried in **attribute fields** (`sppfinal`, `net_m2_axf`, `net_m2_dxf`, `net_m2_den`, `net_m2_ang`) rather than taxon keys | ISP field codes: axf = *S. alterniflora* × *foliosa* hybrid; dxf = *S. densiflora* × *foliosa* hybrid; den = *S. densiflora*; ang = *S. anglica* |
| NBN Atlas UK (`api.nbnatlas.org`) | UNREACHABLE (HTTP 403 to this client) — no keys resolved; UK coverage obtained via GBIF instead | — |
| Zenodo / Dryad / EDI / ScienceBase | title-level search only; Zenodo UNREACHABLE (504/403), EDI FAILED_AUTH (403/406), ScienceBase UNREACHABLE (Cloudflare 403), Dryad OK (36 dataset hits) | no taxon keys used |

## 4. Deduplication policy across acquisitions

- GBIF ingests iNaturalist and ALA occurrence data; therefore GBIF, iNat and ALA
  acquisitions overlap by design. Per-record dedup keys: `gbifID` (GBIF export),
  iNat observation `id`, ALA `occurrenceID`/`uuid`. The registry carries this note per row.
- No overlap with the H2 generic-marsh rasters/polygons (different evidence class, S5 vs S3/S2/S4).
- The H2 assets are referenced in the registry ONLY as S5 environmental-background rows
  with their H2 sha256 values (unchanged bytes).
