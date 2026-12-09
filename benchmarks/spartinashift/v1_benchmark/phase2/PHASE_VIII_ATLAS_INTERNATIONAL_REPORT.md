# PHASE VIII ATLAS + INTERNATIONAL REPORT — cartographic honesty update

Generated: 2026-12-09 · branch `reboot/spartina-earth-m2-7-repair` ·
CPU-only · generator `scripts/benchmarks/spartinashift/run_phase8_atlas.py`
+ `scripts/atlas/build_atlas_dashboard_phase_viii.py`.

## 1. What changed vs the Phase VI atlas (delta, not a rebuild)

The Phase VI Atlas (`atlas_phase_vi/` +
`docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html`, 9 regions, dual-checkpoint
uncertainty) is **extended, never redone**. The Phase VIII change is
cartographic honesty, driven by the Phase VIII confirmatory result
(fc218a4: pooled IoU @thr 0.40 = **0.0819**, CI95 [0.0097, 0.1347], vs
exploratory 0.13282; per-province Jiangsu 0.166 / Shandong 0.019 /
Zhejiang 0.013 / Fujian 0.040 / Guangdong 0.0003 / Guangxi 0.000;
SOUTH_CHINA_SEA segment 0.0003 — Jiangsu is the ONLY province at
exploratory level):

1. **Geographic confidence qualification on every panel.** Each region
   panel states what the confirmatory result supports for its own geography:
   Jiangsu = "SUPPORTED AT EXPLORATORY LEVEL (province IoU 0.166)"; Shanghai
   = "NOT DIRECTLY CONFIRMED (no confirmatory units; segment evidence
   YELLOW_SEA 0.166 / EAST_CHINA_SEA 0.021)"; Zhejiang/Fujian/Guangdong/
   Guangxi = "NOT SUPPORTED (IoU 0.013/0.040/0.0003/0.000)". Predicted-area
   confidence is therefore geographically qualified, as the confirmatory
   result requires.
2. **The badge `MODEL PREDICTION — NOT CONFIRMED AREA`** is stamped on every
   prediction layer, and the figure footer repeats it with the standing
   caveats (CMSA_2020-trained model output at frozen thresholds; GOLD = 0
   repo-wide; grey = NO_VALID_OBSERVATION, missing ≠ absence; generic
   salt-marsh habitat is never rendered as confirmed S. alterniflora).
3. **Explicit layer ledger on every panel** distinguishing: satellite
   observation coverage / reference product (SILVER, RS-derived, 2020
   vintage) / model prediction (V5 frozen thr 0.40 fill + PC_C5 thr 0.70
   outline) / model uncertainty (dual-checkpoint disagreement |P(V5) −
   P(PC_C5)|, a proxy — not calibrated confidence) / confirmed management
   evidence (G1-VERIFIED document figures, gold box, case panels only).
4. **Professional cartography**: local Natural Earth 50 m basemap (ocean,
   land, admin-1 province boundaries, coastline — no downloads), scale bar,
   north arrow, graticule, legends, observation-date stamps, dedicated
   valid-observation-coverage panel, uncertainty panel, title/caption
   blocks, layer-ledger caption panel.
5. **NEW region: native US Atlantic populations** (see §3).
6. **SF Bay panel fixed + extended** (see §2).
7. **Management-case panels carry the Phase VII M3/M4 trajectories** with
   the explicit annotation (see §4).

## 2. SF Bay — DATA_BOUND status carried; L8/9 extension = patch plan (NOT executed)

Status unchanged from Phase VII: **DATA_BOUND_NO_10M_INFERENCE** — no
on-disk 10 m S2 product covers the SF Bay bbox; no model inference exists;
nothing fabricated. Per the P2 mandate, **no new GEE job was run**: the
existing script `scripts/benchmarks/spartinashift/run_phase6_intl_sfbay_gee.py`
hardcodes `YEARS = [2004..2009]` and the LT05/LE07 collections with
2004–2010 filter dates — it is NOT a ready extension script.

**Exact L8/9 extension diff requirements (patch plan, documented only):**

1. Collections → `LANDSAT/LC08/C02/T1_L2` + `LANDSAT/LC09/C02/T1_L2`;
   parameterise `YEARS` (2013–2025) instead of the hardcoded 2004–2009 list.
2. Reuse Phase VI semantics VERBATIM so eras stay comparable: QA_PIXEL bits
   1/3/4 masked; SR scaling ×0.0000275 − 0.2; Apr–Oct growing season;
   CLOUD_COVER_LAND < 20; per-year median composites + reduceRegions
   (computations-only, getInfo); 30 m native resolution throughout (never
   mixed with 10 m S2). L8/9 has no SLC-off, but keep the raw-DN == 0 gap
   guard for safety.
3. Prerequisites: live GEE auth verification + explicit Owner authorisation
   (M0 bulk-download rule); per-treatment DATES are MISSING in the ISP
   layers → a BACI design stays blocked until the program's treatment
   tables are obtained; the ISP layer discrepancy (72,869.1 m² on the
   12-region layer vs 73,122.3 m² / axf 7,174.8 m² on the 224-unit layer)
   is recorded as delivered, not resolved.
4. Model-output precondition: any model result on Landsat composites
   requires a Landsat-lineage transfer evaluation of a frozen checkpoint
   first — none exists; none may be claimed from this panel.

**Rendering fix inherited-and-fixed from Phase VI**: the Phase VI SF Bay
renderer matched the first property containing "peak" — which selected
`netareadeclinesincepeak` (a percent-decline field) instead of `peakyear`,
so Phase VI's context panel coloured NO reporting regions. Phase VIII
prefers `peakyear` explicitly; the 12 ISP reporting regions are now
coloured by program-reported peak year (program bookkeeping, NOT species
truth), with the Landsat 5/7 2004–2009 trajectory (region-mean
vegetation-proxy fraction, Δ2009−2004 = +0.0176, oscillating 0.463–0.493 —
no treatment-era signal at region scale) as the chart inset.

## 3. Native US Atlantic — NEW region panel (presence-only occurrence context)

Source: metadata-level re-count of
`GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (the same GBIF-style deduplicated
records used by the Phase V P6.3/P6.5 and Phase VI international work —
the international scripts read `work/external/international_species/`
{gbif,inat,obis,edi,dryad,zenodo}; the atlas panel consumes the deduplicated
CSV, never the raw pulls). Species-specific **S. alterniflora only** (the
model target); species concepts never merged.

- **n = 3,708** native US Atlantic/Gulf records = 2,943 US records east of
  −100° (`region_hint = US_ATLANTIC_GULF_or_US_PACIFIC`) + 765 Canadian
  east-coast records (`N_ATLANTIC_NATIVE` east of −100°); of 5,855
  kept-primary target records globally.
- Obs dates 1822–2026 (era bins: 1822–1959: 425, 1960–1999: 406,
  2000–2009: 103, 2010–2019: 544, 2020–2026: 2,202 — strong sampling-effort
  bias toward the 2020s). Basis: HUMAN_OBSERVATION 2,592,
  PRESERVED_SPECIMEN 1,057, LIVING_SPECIMEN 53, MATERIAL_SAMPLE 5,
  OCCURRENCE 1.
- establishmentMeans usable on only 2/3,708 of these records — GBIF nativity
  labels remain unusable as a nativity reference (Phase V §5 unchanged).
- Panel semantics: PRESENCE-ONLY occurrence evidence — never pixel or
  segmentation labels; **points ≠ mapped extent**; no on-disk 10 m imagery
  for these coasts → **no model prediction, no reference product, no
  uncertainty layer exists on this panel and none is implied**.
- Representation context (carried from Phase VII §3): the target-species ×
  invaded-region cell (S. alterniflora in CHINA) still has **0 records** in
  this set; all China evidence lives in the separate STAGE_D SILVER
  namespace (H3 HARD-4 disjointness respected).

## 4. Chongming (M3) / Jiuduansha (M4) — Phase VII trajectories carried into Phase VIII panels

The three case panels re-render the Phase VI dual-checkpoint series through
deterministic CPU re-inference on the same frozen checkpoints (identical to
the `atlas_phase_vi` manifest rows at each checkpoint's own frozen threshold
— V5 U-Net k200 s7 @ 0.40 / PC_C5 hybrid k100 s42 @ 0.70):

| cell / event | stage (obs) | pred V5 km² @0.40 | pred PC_C5 km² @0.70 | valid % |
|---|---|---|---|---|
| C00155 (M3) | 2020-10-12 | 1.3131 | 0.4428 | 80.5 |
| | 2024-10-11 (G2, MID) | 0.0000 | 0.0000 | 50.2 |
| | 2025-10-09 (G2, MID) | 0.9000 | 0.1980 | 53.1 |
| C00156 (M3) | 2020-10-12 | 7.2477 | 0.9540 | 87.0 |
| | 2024-10-11 | 0.0279 | 0.0000 | 58.0 |
| | 2025-10-09 | 0.0045 | 0.1053 | 21.5 |
| C00158 (M4) | 2020-10-17 | 11.5578 | 0.5643 | 96.6 |
| | 2024-10-11 | 0.2646 | 0.9396 | 68.8 |
| | 2025-10-24 | 1.5201 | 0.5175 | 94.3 |

(2024/2025 rows match Phase VII §1.2's dual-checkpoint figures verbatim;
2020 baselines are the same grid at the V5 0.40 threshold.)

Every case panel carries:

- **"UNCONTROLLED BEFORE–AFTER — no management causality is inferable from
  these numbers"** — treatment/phenology/tide/coverage confounds unresolved;
  M3's 2024-10-11 observation physically PREcedes the 2024-12 treatment
  start; M4's 2024 observation is MID-treatment; C00156's 2025 observation
  has valid_frac 0.22 (the weakest series).
- **Confirmed management evidence box** (the ONLY confirmed facts,
  G1-VERIFIED): M3 = 沪绿容〔2024〕149号, approved 2024-04-11, 4,408 ha
  (treatment start 2024-12; 2025 self-eval ≥95 %); M4 = 沪绿容〔2024〕117号,
  approved 2024-03-19, 7,161 ha (2024 herbicide 3,159.48 ha = 44.12 %;
  2025 self-eval 7,834 ha). Document names render in CJK on the panels.
- The trajectory table is labelled "model outputs at frozen thresholds —
  NOT confirmed area"; reference is the 2020-vintage CMSA_2020, which
  cannot validate a 2024/2025 state; no 2024/2025 labels exist → no
  accuracy of the predicted decline can be computed (binding Phase V
  caveat carried).

## 5. Data provenance

| input | path |
|---|---|
| region/case inference machinery | `run_phase6_atlas.py` + `run_phase5_p7_atlas.py` + `run_phase5_b_scaling.py` (reused, not forked) |
| frozen checkpoints | `work/experiments_phase3/b_scaling_v3/B_unet_k200_clu_s7_20261207` (thr 0.40) + `work/experiments_phase3/p6_prototype_c/PC_C5_k100_s42` (thr 0.70); normalization caches re-verified by dataset checksum |
| confirmatory numbers | `phase2/CONFIRMATORY_EVALUATION_RESULTS.json` + `CONFIRMATORY_EVALUATION_FINAL_REPORT.md` + `CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json` (gate: CONSUMED_CONFIRMATORY asserted at startup; 26 stage_d_eval units guarded — no label read, no inference) |
| basemap / boundaries | `work/atlas/naturalearth/` (NE 50 m ocean/coastline/countries/provinces) + `work/external/naturalearth_10m_admin0/` — all local, no downloads |
| SF Bay evidence | `PHASE_VI_INTL_SFBAY_LANDSAT_TRAJECTORY_REGIONS.csv`, `..._SCENE_COUNTS.csv`, ISP `PublicWebMap2025Layers_layer10` geojson |
| native US Atlantic | `phase2/GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (metadata-only re-count) |
| management timeline | `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json` via Phase VI machinery |

## 6. Outputs

- `atlas_phase_viii/`: ATLAS_VIII_REGION_{JIANGSU,SHANGHAI,ZHEJIANG,FUJIAN,
  GUANGDONG,GUANGXI}.png · ATLAS_VIII_CASE_{R00348-C00155_M3,
  R00348-C00156_M3,R00342-C00158_M4}.png · ATLAS_VIII_SFBAY_DATA_BOUND_
  PATCH_PLAN.png · ATLAS_VIII_NATIVE_US_ATLANTIC_PRESENCE.png (11 PNGs,
  each < 1 MiB) · ATLAS_PANEL_INDEX.csv · REGIONAL_PREDICTION_MANIFEST_
  VIII.json.
- `docs/atlas/ATLAS_DASHBOARD_PHASE_VIII.html` (self-contained, base64-
  embedded; links to the Phase VI dashboard for the unchanged US_PACIFIC
  San Diego zero-shot panels).
- US_PACIFIC San Diego cells are NOT re-rendered (owner list excludes
  them); the Phase VI panels remain authoritative for that region.

## 7. Honesty annotations (complete list, all on panels)

1. `MODEL PREDICTION — NOT CONFIRMED AREA` (every prediction layer).
2. Geographic confidence qualification per region (§1.1).
3. Layer ledger separating observation coverage / reference product /
   model prediction / model uncertainty / confirmed management evidence.
4. NO_VALID_OBSERVATION grey ≠ absence (all map panels).
5. Reference products labelled SILVER, RS-derived, 2020 vintage, NOT ground
   truth; never rendered as confirmed S. alterniflora.
6. Management panels: uncontrolled before-after; no causality; confirmed
   facts = G1-VERIFIED documents only; per-stage valid_frac next to every
   extent number.
7. SF Bay: DATA_BOUND_NO_10M_INFERENCE; ISP peak years = program
   bookkeeping, NOT species truth; trajectory = vegetation-proxy context,
   not model output; L8/9 patch plan NOT executed.
8. Native US Atlantic: presence-only, points ≠ extent, sampling-effort
   bias, no prediction layer implied.
