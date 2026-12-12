# ATLAS PHASE IX — SCIENTIFIC LIMITATIONS

This document governs interpretation of every Atlas IX panel, dashboard
layer and casebook entry. It must travel with the products.

## 1. Layer semantics (never merged visually or statistically)

1. **Satellite imagery / observation date:** actual product/date from the
   recovered provenance extension; a cloud-free composite or a single
   observation is labelled with its real sensing date, not a nominal year.
2. **Valid observation coverage:** where a valid S2/S1 observation exists.
   `NO_VALID_OBSERVATION` is **not absence**, not disappearance and not zero
   *Spartina*.
3. **Species-confirmed evidence:** only GOLD-grade field/UAV/expert-verified
   records with reviewer/adjudication chain. **GOLD=0 at this release**, so
   this layer is empty; documentary presence and expert image interpretation
   are shown separately at their actual evidence grade.
4. **Reference-product distribution:** CMSA/CMSSM/geodata-family SILVER or
   external-reference products. These are RS-derived reference maps with
   regional methodology differences; they are not independent species truth
   and must retain source/vintage labels.
5. **Model probability / segmentation:** frozen checkpoints, threshold and
   run id. Every such layer carries `MODEL PREDICTION — NOT CONFIRMED AREA`.
6. **Uncertainty:** disagreement, bootstrap CI or support flags as actually
   computed; absence of an uncertainty layer means NOT_COMPUTED, not zero.
7. **Modality availability / expert routing / abstention:** QA decisions
   from the Phase IX router where executed. `ABSTAIN` means no ecological
   estimate is issued for that footprint; it must remain visible and must
   not be silently dropped from regional totals.
8. **Management-event evidence:** verified document/date records only.
   Before/after predictions are uncontrolled associations, not treatment
   effects.

## 2. Quantitative limitations carried from Phase VIII–IX

- Confirmatory frozen U-Net: IoU **0.0819** CI [0.0097,0.1347] on the consumed
  26-unit cohort; execution exposure **UNKNOWN_BOUNDED**; no reuse permitted.
- V7-B exploratory mean **0.1830** on five original seeds; not confirmed and
  not a general mean/scaling advantage.
- Geographic transfer fold mean **~0.068**; regional rankings have n=2 seeds
  per fold and few independent ecological clusters.
- Missing SAR collapses V7-B to **0.0017**; any map produced without valid
  SAR must show the selected optical fallback or abstention explicitly.
- Native 10 m layers are **weak evaluation** against nearest-lifted 30 m
  labels; boundary tolerances are ±10 m at native posting vs ±30 m on the
  reference grid and are not interchangeable.
- Predicted area is not verified species area. Pixel counts at 30 m are
  nominal 0.09 ha and do not account for subpixel fractional occupancy
  unless a documented fractional product is used.
- International presence-only points (GBIF etc.) indicate occurrence
  records, not extent or absence; generic salt-marsh masks are environmental
  background, never *S. alterniflora* confirmation.
- SF Bay remains DATA_BOUND for local 10 m model inference; its Landsat
  trajectory is a vegetation-proxy context, not a species map or treatment
  effect.

## 3. Cartographic requirements

Every map panel must include: real coastline/admin boundaries with source,
coordinate grid/CRS, scale bar, north arrow, legend distinguishing the
eight layer classes above, observation date(s), data-coverage mask, source
attribution and an uncertainty/confidence qualification. Insets are used
for small coastal cells; cell footprints are labelled as analysis units,
not ecological patch boundaries.

## 4. Prohibited readings

- No "confirmed national distribution" from model predictions or SILVER
  reference products.
- No mangrove/generic-marsh/species mixing; *S. alterniflora*, *S. foliosa*,
  *S. anglica*, *S. maritima* and hybrids remain separate taxa.
- No eradication-success or causal management claims from uncontrolled
  before/after map differences.
- No interpreting missing observations, cloud cover or abstention as
  ecological loss.
- No aggregation that hides abstained or low-coverage regions: report
  denominator, valid coverage and abstention rate with every area estimate.
