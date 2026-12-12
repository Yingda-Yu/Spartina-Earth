# SF_BAY_MANAGEMENT_CASE_STUDY — P6.4 (I4)

Workstream: Phase V P6 (international evidence & OOD science). Generated: 2026-12-08.
Script: `scripts/benchmarks/spartinashift/run_phase6_intl_sfbay_case.py`; data scratch:
`work/external/international_species/p6/p6_4_sfbay_case_data.json`.

## 1. Evidence base (what landed, with provenance)

| Asset | Grade | Content verified here |
|---|---|---|
| ISP portal.spartina.org — Reporting Regions 2025 (12 polygons) | S4 | peakyear, netareadeclinesincepeak, net_m2_{axf,dxf,den,ang}_2025, netarea2025, treatmentarea2025 |
| ISP — Reporting Regions 2024 (12 polygons) | S4 | same attribute family for 2024 |
| ISP — Invasive Spartina Sub-Areas 2025 (224) + 2024 (223) | S4 | per-sub-area species-resolved net infested m² + infestation-level categories |
| ISP — Castro Cove Spartina 2024 (31 patches) | S2 | every patch carries sppfinal = "S. alterniflora/hybrid" |
| Registry rows S4 (5) + GLOBAL_SPECIES_DATA_ACQUISITION.json | — | sha256 of every ISP file; peak-years 2004–2009 statement |

Download manifest: `work/external/international_species/governance/isp_sfbay/_isp_download_manifest.json`
(public ArcGIS FeatureServer, no auth). Semantics guard (H5 caveats, carried forward):
**administrative treatment areas and program statistics are NEVER vegetation
distribution**; sub-area polygons are management units whose positions say nothing
about where the measured infested m² sits inside them.

## 2. Verified program attributes (2025 layer; 2024 identical where checked)

- **Peak years — verified, exactly the 2004–2009 window.** Reporting-region
  `peakyear` attribute counts: 2004 × 3, 2005 × 3, 2006 × 1, 2007 × 2, 2008 × 1,
  2009 × 2 (12 regions; identical in the 2024 layer). The registry's "peak years
  2004-2009" statement is corroborated by the program's own per-region attributes,
  not assumed.
- **Decline since peak**: per-region 92–100 % ("94%"–"100%"/">99%" strings, as
  delivered; program-derived, not imagery-derived).
- **2025 residue is hybrid-dominated**: species-resolved net infested m² totals —
  S. alterniflora × foliosa hybrid (axf) **852.8 m²**, S. densiflora × foliosa
  (dxf) 0.1 m², S. densiflora (den) 0, S. anglica (ang) 0; total net infested
  72,869 m² across 12 regions (sub-area layer total: 73,122 m² over 224 units,
  163 units non-zero). Category mix: 45 units "3+ Years no invasive Spartina",
  16 "No invasive Spartina", 93 "<10 m²", 59 "10–500 m²", 7 "500 m²–1 acre",
  4 "1+ acres".
- **2024 layer**: treatment-area attributes present (0.3–67.4 acres per region);
  the regions layer carries no numeric netm2_2024 aggregate (recorded as delivered,
  not fabricated).
- **Castro Cove S2**: 31 mapped patches, all `sppfinal="S. alterniflora/hybrid"`,
  total 2,302.5 m², patch sizes 0.8–553.5 m² (single-site coverage only).
- **Treatment timing**: `treatmentdates2025` attribute is null on all reporting
  regions; per-region treatment magnitudes exist (`treatmentarea2025`) but
  per-treatment DATES are not in the acquired layers — treatment-timing
  verification beyond the peak-year attributes is MISSING (not invented).

## 3. Landsat 5/7 peak-era availability (metadata-level ONLY — no pixels downloaded)

Query: USGS LandsatLook STAC `landsat-c2l2-sr`, SF Bay bbox [-122.65, 37.15] ×
[-121.60, 38.35], years 2004–2009 (server rejects 6-year ranges with large limits;
per-year paged queries, numberMatched summed). Budget caps respected: no GEE
export, no scene staging.

| Metric | Value |
|---|---|
| Scenes metadata-matched 2004–2009 (bbox) | **1,280** |
| By platform | LANDSAT_5: 599 · LANDSAT_7: 681 |
| Per year | 2004: 228 · 2005: 213 · 2006: 218 · 2007: 201 · 2008: 202 · 2009: 218 |
| WRS-2 path/row coverage | 44/034: 257 · 44/033: 257 · 43/034: 256 · 45/034: 254 · 45/033: 256 |
| Growing-season (Apr–Oct) scenes | **786** total; 124–135 per year |
| Growing-season with cloud_cover_land < 20 % | **418** |
| Growing-season with cloud_cover_land < 10 % | **338** |
| Median cloud_cover_land (growing season) | 15 % |

Feasibility verdict: **the peak period 2004–2009 is coverable by already-archived
Landsat 5/7 C2 L2 SR** — roughly 10–22 growing-season scenes per year over the SF
Bay bbox with <20 % land cloud, from three overlapping WRS-2 paths (44/34 primary;
44/33, 45/34, 45/33 adjacent). Two honest caveats, recorded not resolved:

1. **Landsat 7 SLC-off** (failure May 2003): every ETM+ scene after 2003 carries
   wedge gaps; usable-scene selection must apply the gap mask. Landsat 5 TM
   (599 scenes) is gap-free and is the preferred peak-era source.
2. Counts above are **metadata-level**; usable-scene verification (actual mask /
   valid fraction per scene over the marsh AOI) is TODO_EXPERIMENT and requires
   staging scenes — explicitly NOT done here (no downloads without need; no new
   GEE exports without authorization).

## 4. What an I4 pre-post design may and may not use (design note)

- MAY: pair peak-era (2004–2009) Landsat scenes with the 2024/2025 ISP attributes
  as a **program-level change case study** (region-level net-m² trajectory vs
  imagery-derived Spartina-proxy change), reported per reporting region.
- MAY: use Castro Cove S2 patches (species-attributed, hybrid) as a single-site
  S2 example — never as region-wide truth.
- MAY NOT: treat sub-area / treatment polygons as vegetation distribution; treat
  `net_m2_*` as pixel labels; claim species-level change (the ISP species codes
  are field-program attributions, not imagery classifications); claim
  pre-post imagery agreement without executed scenes (TODO_EXPERIMENT).
- The 2004–2009 era also predates Sentinel-2 (2015-), so any peak-era
  model-based analysis must run the Landsat-lineage model variant or accept a
  sensor-transfer caveat (the frozen S2 checkpoint used in P6.2 does not apply to
  Landsat input without its own transfer evaluation).

## 5. Status

I4 remains **EXECUTABLE_NOW (design) / DATA_BOUND (peak-era imagery staged = not
staged)** — identical to the H5 support-matrix verdict, now backed by verified
metadata-level availability numbers (§3). Nothing in this file was downloaded
beyond metadata; no GEE task was submitted.
