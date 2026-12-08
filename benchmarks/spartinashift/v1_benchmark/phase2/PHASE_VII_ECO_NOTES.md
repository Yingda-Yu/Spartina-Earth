# PHASE_VII_ECO_NOTES — P2 continuation (evidence-based, CPU-only, no new inference)

Workstream: Phase VII P2 (ecological research continuation). Generated: 2026-12-09.
Branch: `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN — never merge).

**What this file is.** A continuation of accepted-with-limitations Phase V/VI
findings, re-extracted and documented from EXISTING artifacts. No new GPU inference,
no new GEE jobs, no Atlas regeneration, no contact with the 26-unit stage_d_eval
cohort or the sealed Reserve. The only new computations are metadata counts (§3
species-evidence CSV, §5 pointer's queue statistics in
`TEMPORAL_MODALITY_RESEARCH_PLAN.md`) — no label raster read anywhere.

**What this file is not.** No new claim. Every number below is quoted from a named
deliverable of Phase V/VI; the limitations sections carry those deliverables' caveats
forward verbatim in meaning.

---

## 1. Chongming (M3) / Jiuduansha (M4) management monitoring status

Sources: `atlas_phase_v/REGIONAL_PREDICTION_MANIFEST.json` (management_cases, quoted
verbatim through `PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv`), Phase VI Atlas dual-
checkpoint tables (`atlas_phase_vi/ATLAS_VI_UNCERTAINTY_REPORT.md` §3), Phase IV
G1-VERIFIED treatment registry. No new acquisition.

### 1.1 Verified management facts (G1-VERIFIED document figures — the ONLY confirmed facts)

- **M3 Chongming N-coast** — 沪绿容〔2024〕149号, approved 2024-04-11, 4,408 ha;
  actual treatment start **2024-12** (2024 annual target missed); 2025 self-eval
  reports the 4,408 ha complete (除治率 ≥95 %).
- **M4 Jiuduansha NNR** — 沪绿容〔2024〕117号, approved 2024-03-19, 7,161 ha
  (刈割+围淹 ~1,562 ha; herbicide ~5,599 ha); 2024 herbicide treatment 3,159.48 ha
  (44.12 % of target); 2025 self-eval 7,834 ha (> approved).

### 1.2 Predicted-extent series (management-relevant change signals — model outputs, treatment-confounded)

Phase V frozen U-Net at thr 0.30 (Stage-labelled verbatim; obs dates as recorded):

| Cell | Case | 2020 (pilot83) | 2024 (G2, MID) | 2025 (G2, MID) | Δ2020→2025 | valid_frac 20/24/25 |
|---|---|---|---|---|---|---|
| CNA10K-R00348-C00155 | M3 | 5.6754 km² | 1.0062 km² | 0.7173 km² | −4.9581 km² | 0.80 / 0.50 / 0.53 |
| CNA10K-R00348-C00156 | M3 | 8.4033 km² | 2.6433 km² | 0.7875 km² | −7.6158 km² | 0.87 / 0.58 / 0.22 |
| CNA10K-R00342-C00158 | M4 | 11.8116 km² | 13.5909 km² | 7.0614 km² | −4.7502 km² (rise 2024, then decline) | 0.97 / 0.69 / 0.94 |

Phase VI dual-checkpoint Atlas re-read at each checkpoint's own frozen threshold
(V5 U-Net k200 s7 @ 0.4; PC_C5 hybrid k100 s42 @ 0.7) — directionally consistent,
magnitudes checkpoint-dependent (C155: 2024 0.0/0.0, 2025 0.9/0.198; C156: 2024
0.0279/0.0, 2025 0.0045/0.1053; C158: 2024 0.2646/0.9396, 2025 1.5201/0.5175 km²).

**Reading (unchanged from Phase VI, restated for Phase VII use):**

- **Direction**: both sites' predicted extents decline across the verified treatment
  timeline. M3 declines monotonically; M4 rises at the 2024 MID-treatment observation
  then declines by 2025. This is directionally consistent with the treatment
  chronology, and nothing more.
- **Timing honesty**: M3's 2024-10-11 observation physically PREcedes the 2024-12
  treatment start, while the manifest's conservative stage label reads "(G2, MID)";
  the label is kept verbatim and the physical reading recorded (Atlas VI §3).
- **Coverage confound is material**: C156's 2025 observation has valid_frac 0.22 —
  78 % of the cell is NO_VALID_OBSERVATION, so its 2024→2025 extent change mixes real
  change with coverage change. C00156 is the weakest of the three series for any
  monitoring reading.
- **The 2024 rise at M4** is a MID-treatment observation during active herbicide work;
  disturbance/regrowth/phenology/tide confounds are unresolved. No treatment-effect
  attribution is possible from these numbers.

### 1.3 Species evidence vs generic marsh habitat (distinction kept explicit)

- **Species-targeted evidence chain**: the model target is S. alterniflora, trained on
  species-specific SILVER mapping products (CMSA 2017–2021 = 中国大陆互花米草 CMSA;
  GEODATA 互花米草 spatial-distribution datasets); the reference column at these cells
  (CMSA_2020 positive 30.8691 / 15.0111 / 5.9616 km²) is therefore species-targeted —
  but it is itself a remote-mapping product (SILVER), never field/GOLD verification,
  and 48.5 % positive-pixel contradiction between the 2020 SILVER sources is the
  established label-uncertainty ceiling.
- **Generic marsh habitat (NOT species evidence)**: (a) the underlying imagery change
  at these cells is habitat-level (any greenness/water change); the international OQ-3
  finding — the frozen checkpoint's response orders Spartina-clade marsh STRUCTURE
  rather than species identity — tempers every species-level reading of predicted
  extent, including in-domain; (b) no generic-marsh asset (Worthington/C-CAP class)
  was used at these China cells and none is species truth; (c) the government
  documents are species-specific (互花米草防治工程) but report treated/cleared area,
  never residual species maps.
- **Bottom line**: at these two sites, "management-relevant change signal" = a
  species-TARGETED model's predicted extent declining over a G1-VERIFIED treatment
  timeline, with habitat-level imagery and unresolved label-uncertainty. It is a
  monitoring *signal*, not a confirmed species-area measurement.

### 1.4 What remains unverifiable without independent reference

1. No 2024/2025 labels exist → **no accuracy/recall of the predicted decline** against
   actual residual S. alterniflora area can be computed (binding caveat carried since
   Phase V, verbatim discipline).
2. No GOLD/field verification at either site (GOLD = 0 repo-wide,
   `GOLD_PHASE_VI_ACQUISITION_REPORT.md`).
3. Phenology/tide confounds unresolved without multi-date composites per stage.
4. The 2020-vintage CMSA reference cannot validate a 2024/2025 state (same-vintage
   comparison only — Atlas VI §1 interpretation).
5. Post-2025 recurrence/return of S. alterniflora at treated M3/M4 areas: no
   observation product beyond the staged G2 2025 items; recurrence monitoring remains
   an open future workstream, not an executed capability.

---

## 2. SF Bay historical trajectory — status + Phase VII update requirements

Source: `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` Priority 3 + 4.2 and its CSVs
(`PHASE_VI_INTL_SFBAY_LANDSAT_SCENE_COUNTS.csv`, `..._TRAJECTORY_REGIONS.csv` 72 rows,
`..._TRAJECTORY_SUBAREAS.csv` 1,344 rows). Status unchanged; the Phase VI GEE pass
(project `project-795fc21c-e217-47f3-adb`, computations-only: per-year median
composites + reduceRegions via getInfo — no Drive export, no staging, no downloads)
is COMPLETE for the peak window and is not re-run here.

### 2.1 The existing result and its limits

- **Availability**: 748 growing-season (Apr–Oct) Landsat 5/7 scenes 2004–2009 over the
  SF Bay bbox, 573 with <20 % land cloud; QA_PIXEL bits masked, L7 SLC-off gaps masked
  by raw-DN == 0; 30 m native resolution throughout (never mixed with 10 m S2).
- **Trajectory**: reporting-region mean vegetation-proxy fraction (NDWI<0 & NDVI≥0.2)
  oscillates 0.463–0.493 across 2004–2009; Δ2009−2004 = +0.0176. **No treatment-era
  trajectory is resolvable at reporting-region scale** — the regions are ~180 km² each
  while the ISP program's entire 2025 net infested residue (72,869.1 m²) equals ≈81
  Landsat pixels program-wide.
- **Limits (carried verbatim in meaning)**: ISP polygons are administrative units
  whose positions say nothing about where infested m² sits inside them; per-treatment
  DATES are null in the acquired layers (MISSING, not invented); the trajectory is
  exploratory peak-era context, NEVER vegetation distribution and NEVER species
  monitoring; it contains NO model output (no Landsat transfer evaluation exists for
  the frozen S2 checkpoint); the ISP layer discrepancy (72,869.1 m² on the 12-region
  layer vs 73,122.3 m² / axf 7,174.8 m² on the 224-unit sub-area layer) is recorded as
  delivered, not resolved; SF Bay itself is DATA_BOUND_NO_10M_INFERENCE (no staged S2
  product covers the bbox).

### 2.2 What a Phase VII update would require (documented, NOT executed)

1. **Era extension to Landsat 8/9 (2013–2025)**: collections
   `LANDSAT/LC08/C02/T1_L2` + `LANDSAT/LC09/C02/T1_L2`, same QA/cloud/SR-scaling and
   per-year median-composite + reduceRegions design. The existing script
   (`scripts/benchmarks/spartinashift/run_phase6_intl_sfbay_gee.py`) **hardcodes**
   `YEARS = [2004..2009]` and the LT05/LE07 collections with 2004–2010 filter dates —
   it is NOT a ready script for the extension; a new/parameterised script plus live
   GEE auth verification would be required first. Per the P2 mandate ("no new GEE
   jobs unless a ready, already-authorized script exists"), **no update was run**.
2. **Sub-area-level analysis**: the 224-unit trajectory CSV already delivered per-unit
   per-year stats is the right resolution for any signal; a Phase VII analysis pass
   over that CSV (CPU-only, feasible) should precede any further GEE work.
3. **Post-2015 Sentinel-2 era**: requires a staged S2 product over the SF Bay bbox —
   currently absent, and M0 bulk-download rules mean this needs explicit Owner
   authorisation before any acquisition. Until then SF Bay stays DATA_BOUND for 10 m
   inference.
4. **Model-output precondition**: any model result on Landsat composites requires a
   Landsat-lineage transfer evaluation of a checkpoint first; none exists.
5. **Treatment-date anchor**: the ISP per-treatment dates are MISSING in the layers;
   a BACI-style design cannot be executed unless the program's treatment tables are
   obtained. The layer discrepancy (§2.1) should be resolved or formally closed.
6. **Recompute rule**: any updated trajectory must reuse the Phase VI masking/
   compositing semantics verbatim (bits 1/3/4, SLC-off raw-DN==0, ×0.0000275 − 0.2,
   Apr–Oct, CLOUD_COVER_LAND<20, 30 m) so the 2004–2009 and new eras are comparable.

---

## 3. Native/invaded representation — updated summary (presence-only international data)

Sources: re-count of `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` (metadata-level,
2026-12-09) building on `INTERNATIONAL_REPRESENTATION_ANALYSIS.md` (Phase V P6.3/P6.5)
and `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` Priority 2. Semantics unchanged:
occurrence points are presence evidence, never pixel labels; species concepts are
NEVER merged.

### 3.1 Counts (27,540 kept_primary records; 43 rows excluded_no_coordinates)

| Species concept | n | share | never merged because |
|---|---|---|---|
| S. anglica | 13,593 | 49.4 % | different species (OQ-3); UK origin / introduced EU-AU-NZ-USPAC |
| **S. alterniflora** (model target; invaded-China focus) | 5,855 | 21.3 % | the only target species |
| × townsendii (sterile F1 hybrid) | 3,679 | 13.4 % | hybrid clade, not the target |
| S. maritima | 3,080 | 11.2 % | different native European species |
| S. foliosa | 1,333 | 4.8 % | different native US-Pacific species (OQ-4) |

Geography of the target species (S. alterniflora): US Atlantic/Gulf native range
≈3,708 US+CA east-coast-side records (best-covered native range); US Pacific west
coast ≈284–299 records (incl. the 188 "introduced"-labelled US records, which are ALL
Alaska — Phase V verbatim; the CA/WA records are labelled "uncertain"); introduced
Europe/NZ ~FR 182, NZ 108, ES 88, GB 66 (incl. 41 GB introduced-label), DK 25;
**ASIA_NE = 35 records total (20 S. alterniflora in KR/JP, 15 S. anglica in JP) and
ZERO records in China**. establishmentMeans usable on only 1,280/27,540 records
(4.6 %): 714 native / 492 introduced / 74 uncertain — concentrated on S. maritima
(653) and S. anglica (328); S. alterniflora has only 276 labelled records (188
introduced-US/Alaska, 41 introduced-GB, 46 uncertain-US, 1 native-US) → GBIF nativity
labels remain unusable as a nativity reference for the target species (Phase V §5
unchanged).

### 3.2 Representation gaps (unchanged in kind, now counted)

1. **The decisive gap**: the model's target species × invaded region — S. alterniflora
   in CHINA — has **0 occurrence records** in the presence-only international set; all
   China evidence lives in the separate STAGE_D namespace as SILVER mapping products
   (H3 HARD-4 disjointness, respected).
2. **Imagery coverage**: only 10 cells / 4 regions have on-disk 10 m imagery
   (intl_h, QA_PASS); in-grid point counts (44+45 S. alterniflora native US Atlantic;
   288 S. foliosa + 3 S. anglica US Pacific; ~1,905 × townsendii / 1,172 S. anglica /
   160 S. maritima UK-NL; 54 S. anglica AU) mean the in-grid evidence is dominated by
   different-species UK/NL marshes. **No cell carries S. alterniflora on its invaded
   West-Coast range** (SF Bay = DATA_BOUND_NO_10M_INFERENCE) → the true
   alterniflora native-vs-invaded representation contrast remains **NOT_RUN**.
3. **Points ≠ mapped extent** unchanged (Calais cell: 1,901 points, Worthington
   fraction 0.0000).
4. Phase VI's controlled additions stand: within-cell species contrasts are
   structure-ordering, not species identification (maritima > anglica > townsendii,
   p < 1/10,000 pooled; anglica-vs-maritima collapses to p = 0.081 cell-controlled);
   the native-vs-invaded Δmedians (anglica AU−UK NDVI +0.197, EU−UK +0.122) are
   pixel-level environment shifts with hemisphere/platform/habitat confounds
   unresolved (n = 1–3 cells per side) — descriptive only.

---

## 4. Atlas Phase VII delta plan (no regeneration)

Phase VI just shipped the 9-region dual-checkpoint Atlas
(`atlas_phase_vi/` + `docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html`). Phase VII should be
a **delta**, not a rebuild:

- **Regions and refresh triggers**:
  - SHANGHAI (Yangtze estuary incl. the M3/M4 case cells): refresh ONLY when new
    staged observations land (e.g. a 2026 G2 campaign) — the management-case panel
    gains a stage column; no other region needs touching for this.
  - The other 5 China regions (JIANGSU, ZHEJIANG, FUJIAN, GUANGDONG, GUANGXI):
    refresh ONLY when (a) a new checkpoint is adopted as an Atlas column, or (b) new
    staged products land in their cells. Zhejiang keeps its Phase VI "NEW" provenance
    note (verified on-disk support before inclusion).
  - US_PACIFIC (2 San Diego zero-shot cells): refresh only with new intl_h products
    or new presence evidence; the OQ-4 foliosa/hybrid confounder note is permanent.
  - SF_BAY: remains the DATA_BOUND context panel; its only Phase VII refresh path is
    the documented trajectory extension (§2.2), which requires new authorization.
- **Checkpoints**: the frozen pair stays frozen — Phase V
  `B_unet_k200_clu_s7_20261207` (thr 0.4) + Phase VI `PC_C5_k100_s42` (thr 0.7), each
  with its own normalization cache and frozen threshold. A future V7-class checkpoint
  may enter ONLY as an additional column after it exists as a trained, frozen
  checkpoint with its own frozen threshold and normalization checksum — never by
  re-tuning, never by replacing the frozen columns (so the dual→triple disagreement
  panel stays comparable). The confirmatory-checkpoint HARD GUARD (never on
  stage_d_eval units) is inherited unchanged.
- **Binding publication rule (verbatim discipline, carried from Atlas VI
  `management_area_semantics`)**: **never publish unverified predicted area as
  confirmed Spartina area** — predicted km² are model outputs at frozen thresholds;
  confirmed management facts are only the G1-VERIFIED approved/reported document
  figures in `management_verified_timeline`. Every refreshed panel keeps: grey =
  NO_VALID_OBSERVATION (missing ≠ absence), the prediction-semantics caveat
  (CMSA_2020-trained model output, not species ground truth), the management-confound
  caveat, and per-stage `valid_frac` next to every extent number.
- **Delta mechanics**: new stages/cells append to `REGIONAL_PREDICTION_MANIFEST_VI.json`
  under a new manifest version; historical Phase VI numbers are never edited in place.

---

## 5. P2-b plan pointer

The future temporal / missing-modality research PREPARATION (irregular temporal
encoder design; modality-dropout design with rates matched to actual queue missingness
— S1 coverage of S2 product slots = 520/526 = 98.86 %, computed from
TRAINING_QUEUE_V3.json metadata only, no label rasters; missing-observation-aware
inference design) lives in the companion document:

> `benchmarks/spartinashift/v1_benchmark/phase2/TEMPORAL_MODALITY_RESEARCH_PLAN.md`

All three directions are explicitly **NOT-YET-VALIDATED** there; nothing in that plan
is implemented, trained, or claimed as a capability.

## Provenance

- §1: `PHASE_VI_INTL_MANAGEMENT_CHANGE_SUMMARY.csv`, `atlas_phase_vi/ATLAS_VI_
  UNCERTAINTY_REPORT.md`, Phase IV G1-VERIFIED registry (via Phase VI report §P4).
- §2: `PHASE_VI_INTERNATIONAL_SCIENTIFIC_REPORT.md` §P3/§P4.2 + its three SFBAY CSVs;
  script `scripts/benchmarks/spartinashift/run_phase6_intl_sfbay_gee.py` (checked for
  readiness: years/collections hardcoded → not ready for extension).
- §3: `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` re-count (CPU, metadata-only,
  2026-12-09); `INTERNATIONAL_REPRESENTATION_ANALYSIS.md`; `PHASE_VI_INTL_NATIVE_
  INVADDED_SHIFTS.csv`.
- §4: `atlas_phase_vi/` + `scripts/benchmarks/spartinashift/run_phase6_atlas.py`
  (REGION_PROVINCES_VI, guard, checkpoint tables).
- §5: `TEMPORAL_MODALITY_RESEARCH_PLAN.md` (this commit).
