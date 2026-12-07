# INTERNATIONAL_REPRESENTATION_ANALYSIS — P6.3 (+ P6.5 descriptive section)

Workstream: Phase V P6 (international evidence & OOD science).
Generated: 2026-12-08. Scripts: `scripts/benchmarks/spartinashift/run_phase6_intl_representation.py`
(analysis + figures), `run_phase6_intl_presence_eval.py` (model responses reused here),
`run_phase6_intl_dedup.py` (point evidence). Data scratch:
`work/external/international_species/p6/p6_3_representation_data.json`.

Namespace: **INTERNATIONAL_OOD_EVAL** — fully disjoint from the STAGE_D/spartinaset/spartinashift
China namespace (H3 HARD-4). All imagery consumed is the frozen 51-product
`work/spartinaset/intl_h/` export (10 cells × S2 2021/2024 tertiles; QA
`H_INTERNATIONAL_ACQUISITION_QA.json`, verdict QA_PASS).

## 1. Semantics (read first)

- **Environment characterization ≠ species identification.** Everything in this
  file characterizes *imagery and generic-marsh context* over cells that happen to
  contain species occurrence points. Occurrence points are evidence of presence,
  never pixel labels (H3 HARD-3); the marsh-plausible stratum below is a
  presence-stratified environment sample, NOT a species mask.
- **Generic-marsh assets are background only.** Worthington 2020 tidal-marsh tiles
  and DEA Coastal Ecosystems saltmarsh class carry **no species attribute** and are
  never species truth (H label verification: 0 species-level sources; H5 registry
  grades them S5).
- **Model responses quoted here are presence-only responses** of the frozen
  China-trained checkpoint `B_unet_k200_clu_s42_20261207` (thresholds frozen:
  val_thr_frozen = 0.30, plus the 0.5 report threshold; no OOD re-tuning,
  H3 HARD-1/2). No IoU / specificity / accuracy / FPR appears anywhere.
- Species-gap caveats (H3 species_ledger, carried verbatim per HARD-3):
  - US_ATLANTIC_GULF: YES-WITH-CAVEAT (Spartina-positive-lean) — S. alterniflora
    native and dominant on US Atlantic/Gulf low marsh, but the evaluated quantity
    is never species-level IoU.
  - UK_NW_EUROPE: NO (generic saltmarsh; species-definition gap) — the Spartina
    present is S. anglica / × townsendii / maritima (different species; H3 OQ-3:
    no Spartina-clade soft positive).
  - US_PACIFIC: confounder recorded — native S. foliosa + invasive S. alterniflora
    × foliosa hybrid (OQ-4).
  - AUSTRALIA: negative-control semantics for the S. alterniflora model target —
    BUT the two AU cells were anchored on introduced S. anglica records, so a
    nonzero model response there is confounded by real Spartina-clade marsh; the
    H1/H3 note that GBIF "S. alterniflorus" AU records are misidentification-prone
    and S. alterniflora is considered absent from Australia also applies.

## 2. Cells and strata

10 km cells (30 m analysis grid, origin snapped to 30 m multiples inside each
cell's UTM zone; 333 × 333 px covering 9,990 m of the exact 10,000 m cell —
the 10 m residual is never upsampled, H3 HARD-5). Marsh-plausible stratum =
all 30 m pixels within 5 px (150 m) of a deduplicated occurrence point
(`GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv`).

| Cell | Region | Dedup points (species) | Worthington 2020 marsh fraction of cell | DEA class-4 saltmarsh fraction |
|---|---|---|---|---|
| IH10K-Z17N-R00362-C00060 | US Atlantic/Gulf (SC/GA, 32.76 N) | 44 S. alterniflora | 0.1265 | n/a |
| IH10K-Z18N-R00419-C00046 | US Atlantic/Gulf (VA, 37.90 N) | 45 S. alterniflora | 0.1914 | n/a |
| IH10K-Z11N-R00360-C00048 | US Pacific (San Diego S) | 127 S. foliosa | 0.0305 | n/a |
| IH10K-Z11N-R00362-C00047 | US Pacific (San Diego N / Tijuana est.) | 161 S. foliosa + 3 S. anglica | 0.0026 | n/a |
| IH10K-Z31N-R00566-C00048 | UK/NW Europe (Calais–Dunkerque FR) | 1,577 × townsendii + 323 anglica + 1 maritima | **0.0000** | n/a |
| IH10K-Z31N-R00569-C00052 | UK/NW Europe (Zeeland NL) | 1,000 × townsendii + 310 anglica + 3 maritima | 0.0028 | n/a |
| IH10K-Z31N-R00576-C00038 | UK/NW Europe (Essex UK) | 197 anglica + 156 maritima | 0.0211 | n/a |
| IH10K-Z31N-R00588-C00062 | UK/NW Europe (SW-NL delta) | 347 anglica | 0.0095 | n/a |
| IH10K-Z55S-R00542-C00050 | Australia (E Tasmania) | 40 anglica | 0.0397 | 0.0255 |
| IH10K-Z55S-R00572-C00039 | Australia (Gippsland VIC) | 14 anglica + 6 × townsendii | 0.0104 | 0.0061 |

Attributions: Worthington fraction computed from `work/external/international/worthington_2020/tidal_marsh_v2_6.zip`
read in place (8-bit binary 0/1 tiles, nodata=0 doubles as non-marsh; handled explicitly —
an earlier naive read that honored the embedded nodata tag biased the fraction to ~1.0,
fixed and documented in the script). *Tidal marsh extent (c) Worthington et al. 2024,
Global tidal marshes 2020 v2_6, Zenodo DOI 10.5281/zenodo.8420753, CC-BY 4.0.*
DEA: *Derived from Digital Earth Australia Coastal Ecosystems v1.0 (c) Commonwealth of
Australia (Geoscience Australia) 2021, CC-BY 4.0, DOI 10.26186/150770.*

**Honest finding (points ≠ mapped extent):** cell Z31N-R00566 (Calais–Dunkerque)
carries 1,901 occurrence points but a Worthington marsh fraction of exactly 0.0000 —
the global 2020 product maps no marsh in this 10 km window while the point evidence
(from GBIF per-country dumps) is dense. Occurrence evidence and mapped-extent
products disagree at cell scale; neither may be promoted over the other, and
neither is species-level truth.

## 3. Cross-region spectral/feature distributions (S2 2021/2024, 30 m)

Per-region aggregates over the marsh-plausible stratum (all products pooled,
≤20k subsample per product; medians q50; full distributions in the data JSON):

| Region (species context) | NDVI q50 (q10–q90) | NDWI(green–NIR) q50 (q10–q90) | B4 red mean | B8 NIR mean |
|---|---|---|---|---|
| US Atlantic/Gulf (native S. alterniflora) | 0.206 (−0.20 … 0.55) | −0.197 (−0.71 … 0.25) | 0.068 | 0.120 |
| US Pacific (native S. foliosa + hybrid) | 0.257 (−0.02 … 0.55) | −0.336 (−0.75 … 0.09) | 0.084 | 0.170 |
| UK/NW Europe (introduced S. anglica / × townsendii / maritima) | 0.404 (−0.19 … 0.78) | −0.412 (−0.82 … 0.09) | 0.073 | 0.182 |
| Australia (introduced S. anglica) | 0.563 (−0.33 … 0.86) | −0.577 (−0.88 … 0.02) | 0.044 | 0.188 |

Reading (descriptive only):
- The strata are dominated by non-marsh land cover (the 150 m point buffer includes
  upland, tidal flats and water), which is why medians differ strongly between
  regions: the Australian and UK strata are greener (higher NDVI medians 0.56/0.40)
  than the two US strata (0.21/0.26). This is an environment-sampling artifact as
  much as a vegetation difference — the four regions' cells were anchored on
  different platforms (dense GBIF herbarium clusters in the UK vs community
  observations in the US), so the stratum land-cover composition differs by
  construction.
- Within-stratum spread is large everywhere (NDVI q10–q90 spans ~0.7–1.0), i.e.
  these cells are coastal mosaics, not pure marsh scenes — consistent with the
  presence-only design: no pixel-level species stratification exists.
- Native-range vs invaded-range S. anglica (UK origin-region cells vs AU introduced
  cells, descriptive only — see §5): the AU stratum is spectrally "greener and
  drier" (NDVI q50 0.563, NDWI q50 −0.577) than the UK stratum (0.404 / −0.412);
  both include tidal-flat negatives. With n = 2 cells per region and no
  habitat-identical pairing, this is NOT a population-difference result.

Per-cell detail (medians over the marsh stratum, median-tertile product):
US cells' NDVI q50 0.20–0.28 vs UK 0.31–0.55 vs AU 0.59–0.66; NDWI q50 −0.24 … −0.41
(US) vs −0.41 … −0.55 (UK) vs −0.61 … −0.66 (AU). Figures:
`INTL_REPRESENTATION_FIG1_SPECTRAL.png` (NDVI/NDWI histograms per region),
`INTL_REPRESENTATION_FIG2_MARSH_BACKGROUND.png` (per-cell Worthington fraction vs
frozen-model mean probability in the stratum).

## 4. Frozen-model response in the same strata (presence-only link to P6.2)

Mean P(Spartina-positive) of `B_unet_k200_clu_s42_20261207` inside the marsh
stratum (median-tertile product): UK Essex cell Z31N-R00576 **0.155** and Tasmania
cell Z55S-R00542 **0.043** are the strongest responses; all other cells 0.002–0.021.
Cell-wide fractions ≥ frozen thr 0.30 reach 8.3 % of valid pixels at most
(Z31N-R00576 M tertile). Because the checkpoint's own China holdout IoU is weak
(0.079 pooled at the frozen threshold; PHASE5_B_SCALING_RESULTS.csv), these are
**presence-only response diagnostics of a weak-transfer checkpoint, not
benchmark-grade OOD numbers**. The ordering (generic-marsh structure response
highest on dense UK anglica / Essex marsh, near-zero on US Pacific foliosa cells)
is a class-conflation diagnostic, not a species-detection claim (OQ-3).

## 5. P6.5 — native vs invaded representation (DESCRIPTIVE ONLY; exploratory)

Where species identity is matchable — S. anglica in its origin region (UK; the
allopolyploid arose in England c. 1870, naturalized-cosmopolitan) vs introduced
ranges (AU VIC/TAS, NL/BE/DE/DK/FR, NZ, US Pacific largely eradicated) — the
comparison above (§3) is the entire permitted result: environment strata differ,
but the confounds are not controllable at n = 2 cells per side:

1. **Habitat confound**: UK and AU marshes differ in climate, tidal regime and
   community composition; no habitat-identical cell pairing exists.
2. **Platform confound**: UK points are largely GBIF herbarium/observation dumps
   (BE/NL capped at 3,000), AU points are ALA/GBIF; observation effort differs.
3. **Time confound**: occurrence years span 1796–2026 (dedup table); imagery is
   2021/2024 only.
4. **Within-US nativity is NOT cleanly separable from GBIF establishmentMeans**:
   the only per-record nativity signal is sparse (1,280 GBIF records carry
   establishmentMeans at all: 714 native / 492 introduced / 74 uncertain per the
   H5 report). The 188 "introduced" US S. alterniflora records with a means label
   are ALL Alaska; the CA/WA (US Pacific) records are labelled "uncertain" — so
   GBIF means cannot separate the native US Atlantic/Gulf range from the US Pacific
   introduction. The registry's coarser per-country nativity table
   (`NATIVITY` in h5_deliverables.py) remains the only nativity reference and is
   bibliographic-consensus level, TODO_CITATION before manuscript use.

Verdict: **I5 stays DESCRIPTIVE ONLY** — the native-vs-invaded representation
comparison is reported as environment characterization (§3), never as a
population/genetic or invasion-dynamics claim. Year ranges of the deduplicated
evidence (S. maritima 1796–, S. alterniflora 1822–, × townsendii 1847–,
S. foliosa 1889–, S. anglica 1924–2026) are recorded as evidence vintage only.

**I1 remains DATA_BOUND** (unchanged): 0 S1 species-level segmentation labels exist
internationally; the single S2 asset (ISP Castro Cove, 31 hybrid patches, single
site) cannot support species-level segmentation transfer evaluation.

## 6. What this file does NOT claim

- No species distribution, abundance, cover or extent claim anywhere.
- No "the model detects/misses S. alterniflora" claim — only response fractions
  under frozen thresholds, with the checkpoint-weakness caveat.
- No IoU / F1 / precision / recall / specificity / accuracy / FPR for any
  international cell (presence-only; no reliable negatives exist).
- No native-vs-invaded population claim (I5 descriptive only).
- Generic-marsh fractions (Worthington/DEA) are background context, never labels.
