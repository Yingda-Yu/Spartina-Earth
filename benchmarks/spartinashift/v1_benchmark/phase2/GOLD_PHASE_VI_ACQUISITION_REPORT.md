# GOLD PHASE VI ACQUISITION REPORT — independent-reference program status + plan

**Date:** 2026-12-08. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN).
**Mandate compliance:** NO automatic promotion, NO purchases, NO flights, NO
external contact, NO Reserve contact, NO fabricated reviewers/dates/evidence.
GOLD count remains **0**. All unknowns are written `UNKNOWN`/`MISSING`.

Governing documents (read before this report):
`docs/data/SPARTINA_GOLDSET_PROTOCOL.md` (admission rules §1–§8),
`benchmarks/spartinashift/v1_benchmark/phase2/GOLD_ANNOTATION_WORKFLOW/GOLD_ANNOTATION_WORKFLOW.md`
(promotion gate + two-annotator rule), `DATA_LICENSE.md` (per-asset license
policy), `benchmarks/…/phase2/GOLD_INDEPENDENCE_AUDIT.md` (≥4.9 km isolation;
recomputed min 9.867 km).

---

## 1. Current GOLD pipeline status (what exists, what tier, why none is GOLD)

### 1.1 China candidate pipeline (30 slots, N2-1 … N2-30)

| stage | count | evidence |
|---|---|---|
| SITE_REGISTERED | 30 | `GOLD_NEW_CANDIDATE_REGISTRY.csv` (all `NEW_CANDIDATE_PENDING_EVIDENCE` status field) |
| INDEPENDENT_GEOMETRY_CONFIRMED | 30 | min 9.867 km to any dev/Reserve panel footprint (rule ≥4.9 km) |
| EVIDENCE_SEARCHED → EVIDENCE_FINAL | 30 | `GOLD_EVIDENCE_REGISTRY.csv` (public literature/bulletin search 2026-11-30, no purchases) |
| promoted to ANNOTATION_QUEUE (claim PRESENCE ≥ GOV_BULLETIN, or AMBIGUOUS with localizable source) | **15** | 14 `PRESENCE/PROMOTE_TO_ANNOTATION_QUEUE` + 1 `AMBIGUOUS/PROMOTE_TO_ANNOTATION_QUEUE` |
| kept ambiguous | 8 | `AMBIGUOUS/KEEP_CANDIDATE_UNVERIFIED` |
| dropped (no support) | 7 | 5 ABSENCE + 1 NO_EVIDENCE_FOUND + 1 UNRELATED |
| **GOLD-promoted** | **0** | no annotations, no reviewers, no adjudication |

Evidence classes of the 30: GOV_BULLETIN 17, PEER_REVIEWED 12, NONE_FOUND 1;
claim directions: PRESENCE 14, AMBIGUOUS 10, ABSENCE 5, UNRELATED 1.
Every row carries `strongest_source_url`, `strongest_source_year`,
`search_date = 2026-11-30`; per-slot evidence packs in
`GOLD_SITE_EVIDENCE_PACKS/N2-<n>.md`; append-only tracking in
`GOLD_REVIEW_STATUS.csv` (30 sites × 3 stages, rows appended, never rewritten).

**Why none is GOLD:** the promotion gate
(`GOLD_ANNOTATION_WORKFLOW.md` §2 + `SPARTINA_GOLDSET_PROTOCOL.md` §1)
requires field/UAV/expert-verified annotation produced *by us* on dated
evidence with named reviewers and adjudication. What exists today is
*documentary presence evidence only* — a necessary precondition, not a label
chain. Missing everywhere: on-grid EO imagery landed for the candidate cell,
polygon/point annotation by two independent qualified interpreters, reviewer
identities, inter-annotator agreement, adjudication record, per-source license
confirmation, and (for China government sources) redistribution-rights
verification.

### 1.2 Global species-evidence registry (S-tier semantics)

`docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv`: **179 rows — S1=0, S2=1,
S3=146, S4=5, S5=5, S6=22** (S1 = species-level segmentation-grade label under
our control; none exists internationally).

| tier | rows | meaning | why not GOLD |
|---|---|---|---|
| S2 | 1 | GE-144 SF Bay ISP Castro Cove 2024: 31 digitized Spartina patches with per-polygon `sppfinal` (invasive hybrid), field-survey program | hybrid S. alterniflora × foliosa (not pure S. alterniflora); single site; portal license statement MISSING (US-gov/FWS-cooperative program data — verify before redistribution); no independent reviewer under our protocol |
| S3 | 146 | GBIF (17 countries), OBIS, iNaturalist, ALA occurrence **points**; per-record CC licenses; 141 downloaded w/ sha256 under `work/external/international_species/` | occurrence points ≠ date-verified polygons; positional uncertainty (GBIF coord_unc_m per record); many CC-BY-NC (non-redistributable derivations); no expert adjudication |
| S4 | 5 | GE-145…149 SF Bay ISP program statistics / management sub-areas 2024–2025 | management-reporting polygons, NOT patch footprints; license UNKNOWN |
| S5 | 5 | GE-153…157 H2 generic-marsh masks | **never species-level** — Owner prohibition: generic saltmarsh must never be treated as Spartina ground truth |
| S6 | 22 | Dryad metadata-only hits | files not acquired; license per record UNKNOWN |

### 1.3 Verified international source inventory (no purchases)

`docs/atlas/GLOBAL_TRANSFER_DATA_INVENTORY_V2.md` (verification dates
2026-11-28): UK Natural England Priority Habitats Inventory — coastal
saltmarsh (**OGL v3**, generic habitat, no species tag); UK legacy S. anglica
point collections via MEDIN/NBN (per-collection, PARTIALLY VERIFIED);
NL Rijkswaterstaat VEGWAD vegetation zoning (**CC-0 1.0**, community-level,
species attribute unconfirmed without feature inspection) + NL kwelder
orthophoto mosaics (**CC-0**, imagery usable as digitization base); AU Victoria
VBAFLORA25 flora records (**CC-BY 4.0**, species-level points, S. anglica
presence cross-confirmed via 59 GBIF records); US SF Bay ISP FeatureServices
(license UNKNOWN → `internal-only` until verified); TMAP trilateral BLOCKED;
NZ BLOCKED.

---

## 2. Acquisition plan — 20–30 genuinely independent reference sites (no purchases)

### 2.1 Per-site requirements (all mandatory before the word GOLD applies)

| requirement | standard | current state |
|---|---|---|
| species identification evidence | documentary PRESENCE evidence ≥ GOV_BULLETIN/PEER_REVIEWED resolvable ≤ ~20 km of cell center; for annotation, on-image species decision rule | present for 15 slots; annotation-grade identification MISSING |
| observation (image) date | verified acquisition date of the imagery being labeled; site without a verifiable date cannot enter | S2 dates derivable once imagery is landed; currently MISSING |
| spatial accuracy | label geometry on the 30 m analysis grid; MMU 16 px (≈144 m²); 1-px boundary buffer marked LOW_CONFIDENCE | n/a until annotation |
| independent source | NOT GEODATA/CMSA/CM-SSM/SAI/model output (forbidden upgrades, max SILVER) | satisfied by design for the 30 slots |
| reviewer identity | annotator A, annotator B (independent), adjudicator C; roles logged separately in `GOLD_REVIEW_STATUS.csv`; identity = real person + qualification, never fabricated | MISSING (no human reviewers engaged) |
| annotation provenance | `GOLD_ANNOTATIONS/<slot>.geojson` + sha256 + protocol version + dated evidence pack | MISSING |
| license | per-source confirmation in the package license block; unknown → `internal-only`, never redistributed | partially recorded; verification REQUIRED per source |

### 2.2 Priority route (a) — convert existing promoted candidates to annotation packages

15 slots are already at ANNOTATION_QUEUE with documentary evidence. Ranked
by evidence strength and geographic spread (what each still needs = imagery +
two annotations + reviewers + license check):

| slot | cell | locality | class / year | strongest source | missing for GOLD |
|---|---|---|---|---|---|
| N2-9 | CNA10K-R00308-C00152 | Yueqing Bay/Oujiang estuary, Wenzhou ZJ | PEER_REVIEWED 2025 | hyxyj.sio.org.cn 10.3969/j.issn.1001-909X.2025.03.011 | imagery, 2 annotators, reviewer ids, paper license check |
| N2-24 | CNA10K-R00330-C00152 | Hangzhou Bay S shore, Cixi/Yuyao NB | PEER_REVIEWED 2023 | hjkx.ac.cn 20230531 | same + study-area bbox ↔ cell containment re-check |
| N2-30 | CNA10K-R00334-C00147 | Haining, Qiantang N bank JX | PEER_REVIEWED | flux study | same |
| N2-2 | CNA10K-R00250-C00120 | Shantou Bay N shore GD | GOV_BULLETIN 2024 | shantou.gov.cn pdf | same + gov-doc redistribution terms |
| N2-8 | CNA10K-R00252-C00122 | Chenghai, Shantou GD | GOV_BULLETIN 2024 | district control project | same |
| N2-14 | CNA10K-R00253-C00124 | Zhelin/Dacheng Bay, Raoping FJ | GOV_BULLETIN 2025 | provincial monitoring | same |
| N2-20 | CNA10K-R00253-C00121 | Qidong–Zhangxi, Raoping FJ | GOV_BULLETIN 2025 | same family | same |
| N2-3 | CNA10K-R00305-C00157 | Dongtou islands, Wenzhou ZJ | GOV_BULLETIN 2024–2026 | lyj.zj.gov.cn | same |
| N2-15 | CNA10K-R00309-C00158 | Jiaojiang estuary, Taizhou ZJ | GOV_BULLETIN 2025 | district rectification | same |
| N2-10 | CNA10K-R00375-C00132 | Xiangshui coast, Yancheng JS | GOV_BULLETIN 2023 | yancheng.gov.cn action plan | same |
| N2-16 | CNA10K-R00377-C00135 | Guanhe estuary/Guanyun, Lianyungang JS | GOV_BULLETIN | county plan (≈2,200 mu) | same |
| N2-23 | CNA10K-R00275-C00148 | Meizhou Bay N shore, Putian FJ | GOV_BULLETIN 2026–2028 | municipal plan | same |
| N2-29 | CNA10K-R00275-C00147 | Xinghua Bay mouth, Putian FJ | GOV_BULLETIN | municipal plan | same |
| N2-25 | CNA10K-R00383-C00125 | Lanshan, Rizhao SD | GOV_BULLETIN | district records | same |
| N2-27 | CNA10K-R00200-C00042 | Xinying Bay, Danzhou HN | GOV_BULLETIN/AMBIGUOUS→PROMOTE | Hainan main invasion area | same |

Three of these (N2-9, N2-10, N2-24) have been materialized as concrete
CANDIDATE_NOT_GOLD packages — see §3 and
`GOLD_PHASE_VI_ANNOTATION_PACKAGES/`.

### 2.3 Priority route (b) — public expert-verified sources compatible with the license policy

1. **AU VBAFLORA25** (CC-BY 4.0, DEECA): species-level S. anglica points,
   weekly-updated; download → filter Spartina taxa → buffer into candidate
   patches → expert adjudication on Sentinel-2/planet-base imagery. Route to
   GOLD-eligible: two independent annotators using dated imagery + points as
   the species-evidence prior. Yield estimate: 4–8 sites (Victoria).
2. **NL VEGWAD + kwelder orthophotos** (both CC-0): community-level zones
   over 2017/2006/2008 ECW mosaics; species attribute requires feature-level
   inspection (recorded UNKNOWN until inspected). Route: habitat anchor +
   expert S. anglica identification on dated orthophotos; yield 3–6 sites
   (Wadden Sea islands).
3. **UK EA/Natural England PHI saltmarsh** (OGL v3): generic coastal
   saltmarsh polygons = site SELECTION prior only (never a species label);
   pair with NBN S. anglica point collections (per-collection CC-BY,
   PARTIALLY VERIFIED — verify per collection before use). Yield 3–6 sites.
4. **GBIF/iNat CC0/CC-BY research-grade observations** (S3, 141 files with
   sha256 already on disk): use as site-finding priors; observation dates +
   photos are evidence, not polygon labels; only CC0/CC-BY rows may feed
   redistributable packages; CC-BY-NC rows stay internal-only. Yield
   context for the above.
5. **SF Bay ISP Castro Cove (GE-144, S2)**: license UNKNOWN →
   `internal-only`; usable as a worked international package example ONLY
   after permission verification; hybrid-species caveat stays attached.

Target composition for 20–30 sites: ≥10 from route (a) China candidates
(annotation on landed S2 imagery), 4–8 AU, 3–6 NL, 3–6 UK, plus optional
US-ISP internal-only sites excluded from redistributable releases. Every
site enters only through §2.1 requirements and the §4 adjudication rule.

### 2.4 What remains BLOCKED / NOT authorized

- UAV/field campaigns and purchases: out of authorized scope (Owner approval
  required per SPARTINA_GOLDSET_PROTOCOL §8).
- Crowdsourced interpretation: NOT ELIGIBLE for promotion (workflow rule).
- University/reserve monitoring data requiring contact: MEDIUM feasibility,
  requires Owner approval per engagement; no contact has occurred
  (recorded as UNKNOWN until it does).

---

## 3. Annotation-package format + 3 concrete CANDIDATE_NOT_GOLD packages

Package template (JSON): `site_id`, `status: CANDIDATE_NOT_GOLD`,
`site` (slot/cell/lon/lat/locality), `eo_products` spec (sensor, year, window,
grid), `label_raster_spec`, `evidence` (documentary chain with URLs/years),
`provenance_chain`, `reviewer_fields` (annotator_a/b, adjudicator — all
UNKNOWN now), `license_block`, `open_questions`, `independence` (isolation
record). Concrete examples prepared from existing data only:

1. `GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-9_YueqingBay.json`
2. `GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-10_Xiangshui.json`
3. `GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-24_CixiHangzhouBay.json`

Each is explicitly `CANDIDATE_NOT_GOLD`: no labels, no reviewers, no dates
beyond the documentary record; promotion happens ONLY through §4.

---

## 4. Human adjudication section (no automatic promotion)

**What the expert reviewer receives** (and nothing else): the site package
(§3) — locality + cell geometry, the documentary evidence pack with URLs and
dates, the on-grid EO imagery (Sentinel-2 L1C/L2A or CC-0 orthophotos) for the
verified date window, the written decision rule + protocol version, and the
blank annotation schema (SPARTINA / NON_SPARTINA / UNCERTAIN /
NON_EVALUABLE). The reviewer must NOT receive: model predictions, GEODATA/
CMSA/CM-SSM labels, dev-split labels, Reserve data, or any performance
number for the site (independence invariants, `GOLD_ANNOTATION_WORKFLOW` §4).

**What the reviewer must check, in order:**

1. evidence → site linkage: does the cited source actually resolve to within
   ~20 km of the cell center (province-level mentions are NOT sufficient)?
2. date verifiability: imagery acquisition date documented; no undated
   evidence enters GoldSet;
3. species identification: decision-rule-conform identification of
   S. alterniflora on the dated image (morphology/spectral context/season),
   with hybrid-caveat handling where relevant;
4. geometry: polygon classes per ontology, MMU 16 px, LOW_CONFIDENCE buffer
   marking, UNCERTAIN/NON_EVALUABLE kept first-class (never silently 0);
5. license: source-specific block completed; UNKNOWN blocks promotion;
6. independence: site ≥4.9 km from every dev/Reserve/GOLD footprint
   (re-verified at promotion); reviewer never saw dev labels or predictions.

**Two-annotator + adjudication rule** (`SPARTINA_GOLDSET_PROTOCOL.md` §5):
annotator A labels on-screen; annotator B independently labels the same dated
evidence without seeing A's output; agreement (polygon IoU / point confusion
by class) is computed and REPORTED as a dataset statistic — it is not a
threshold for hiding disagreement; residual disagreements go to a third-expert
adjudication (dated, named adjudicator); the adjudicated labels are the
GoldSet version.

**No-automatic-promotion rule:** no script, score, or model may move a site
to GOLD. Promotion is a human decision recorded as an appended
`GOLD_REVIEW_STATUS.csv` row (stage → ANNOTATION_QUEUE → ANNOTATED →
REVIEWED → USABLE_FOR_VALIDATION) with reviewer_role, checker_role,
decision, timestamp and source URL. The registry status field stays
`NEW_CANDIDATE_PENDING_EVIDENCE` until such rows exist. As of this report:
**0 rows exist; GOLD = 0; nothing has been promoted.**

## 5. Missing-for-promotion checklist (program-level)

- [ ] Owner approval to land S2 imagery for the 15 promoted candidate cells (same frozen landing machinery, ~30 cells ≈ 6% of a panel job — no new authorization class)
- [ ] engage ≥3 qualified human reviewers (annotators ×2 + adjudicator); identities logged, never fabricated
- [ ] written species decision rule + protocol version pinned per campaign
- [ ] per-source license verification rows (esp. all China gov-bulletin PDFs; ISP portal) — UNKNOWN until verified
- [ ] dual annotations + agreement statistic + adjudication records
- [ ] `goldset_isolation.py` re-run at freeze with GOLD envelopes
- [ ] append GOLD_REVIEW_STATUS rows (append-only) at each stage transition
