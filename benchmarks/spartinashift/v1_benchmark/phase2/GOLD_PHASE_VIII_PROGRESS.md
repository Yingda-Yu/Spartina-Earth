# GOLD PHASE VIII PROGRESS — human-review readiness, review workflow, recruitment plan

**Date:** 2026-12-09. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN, never merged).
**Mandate compliance:** NO automatic promotion, NO fabricated reviewers/dates/outcomes,
NO GPU/model inference, NO label-raster reads. All reviewer/agreement/adjudication
slots remain explicitly EMPTY. **GOLD-verified sites: 0.**

## 1. Queue state (carried forward from Phase VII — unchanged)

- **Candidate sites: 15** — exactly the append-only
  `GOLD_EVIDENCE_REGISTRY.csv` / `GOLD_REVIEW_STATUS.csv` `PROMOTE_TO_ANNOTATION_QUEUE`
  rows (14 PRESENCE + 1 AMBIGUOUS=N2-26): N2-2, N2-3, N2-8, N2-9, N2-10, N2-14,
  N2-15, N2-16, N2-20, N2-23, N2-24, N2-25, N2-26, N2-29, N2-30.
- **No review has occurred in Phase VIII.** No annotator, adjudicator, agreement
  statistic or review decision exists; none is manufactured here. N2-27 remains
  non-promoted (`KEEP_CANDIDATE_UNVERIFIED` per the append-only record).
- **`GOLD_ANNOTATION_PROGRESS.csv` is UNCHANGED** (sha256
  `6879823bb0486d6f30e19386df2451b6e472e4fd257eb7363523857951d9530d`, identical to
  the Phase VII commit `cb55756`): 3 × `PACKAGE_COMPLETE` (N2-9, N2-10, N2-24 —
  Phase VI packages audited/gap-filled to the 8-element checklist) and
  12 × `CANDIDATE_PENDING_EXPERT_REVIEW` (Phase VII stubs). Every row keeps
  `gold_verified = FALSE` and empty reviewer_1 / reviewer_2 / adjudicator /
  reviewer_agreement. The CSV would only change on a genuine status transition
  (ANNOTATION_QUEUE → ANNOTATED → REVIEWED → USABLE_FOR_VALIDATION); none happened.

## 2. Human-review readiness — what a qualified external reviewer receives vs what is MISSING

### 2.1 What each package ALREADY contains (receivable today, no imagery needed)

Every package in `GOLD_PHASE_VI_ANNOTATION_PACKAGES/` (15/15) ships the same
structural inventory (`GOLD_PKG_<slot>_<site>.json`):

| element | content | status |
|---|---|---|
| site geometry | slot, `cell_id`, WGS84 center, 10 km × 10 km CNA10K cell footprint, locality (EN + 中文) | PREPARED |
| isolation audit | distance to nearest panel/reserve footprint, ≥ 4.9 km rule verdict, program-recomputed minimum (9.867 km floor) | PREPARED |
| evidence pack | source URLs + years for the S. alterniflora-specific documentary chain (互花米草-specific; S5 generic-marsh rule attached), evidence_class GOV_BULLETIN / PEER_REVIEWED, claim direction | PREPARED |
| provenance chain | manifest → candidate registry → evidence rows → package | PREPARED |
| labeling instructions | class scheme SPARTINA / NON_SPARTINA / UNCERTAIN / NON_EVALUABLE, MMU 16 px (~144 m²) at 30 m, 1-px LOW_CONFIDENCE boundary buffer, per-cell isolation, workflow §3–4 reference | PREPARED (template; campaign pinning pending) |
| label raster spec | `GOLD_ANNOTATIONS/<slot>.geojson` polygon export → 30 m rasterized support at freeze; cell UTM zone noted for confirmation at export | PREPARED (export pending) |
| review fields | annotator A / annotator B / adjudicator / agreement slots | EMPTY_PENDING_EXPERT_ENGAGEMENT (deliberate) |
| open questions | per-site localization/containment/licence items (§2.2) | PREPARED as explicit open items |

### 2.2 What is MISSING in every package (written MISSING, never guessed)

| missing item | why it blocks review |
|---|---|
| **Imagery scene IDs + acquisition dates** — Sentinel-2 L1C/L2A 2020 autumn (DOY 260–320) NOT_LANDED for all 15 sites; Owner approval to land imagery is still pending (frozen machinery, no new authorization class) | element 1 (imagery reference) and element 3 (observation date) cannot be filled; on-image annotation cannot start |
| **On-image S. alterniflora species decision rule, pinned per campaign** — written MISSING in all 15 | reviewers cannot resolve SPARTINA vs NON_SPARTINA consistently; N2-26 additionally needs the S. anglica congener rule (confusion maps to UNCERTAIN, never SPARTINA) |
| **Observation date** — verified from landed scene metadata only | blocked by imagery landing |
| **Per-source licence verification** — China gov-bulletin PDFs = UNKNOWN (redistribution terms); peer-reviewed sources = TODO_VERIFY (journal licence) | unknown licence blocks promotion regardless of review outcome |
| **Evidence→site containment checks** — ≤ ~20 km resolvability and stands-intersect-the-cell checks are open questions on imagery | blocked by imagery landing |
| **Dual annotations + agreement + adjudication records** | require real reviewers (§4); agents must not fabricate them |

Per-site standing evidence caveats carried from the CSV (all imagery-dependent):
N2-2 mangrove-plan claim localization incl. Niutianyang; N2-3 2020 window vs
2024–2026 clearance events; N2-8 2024 funding post-dates frozen 2020 window;
N2-9 2025 study-area polygon containment; N2-10 quota localization to Chenjiagang
section; N2-14 county-wide 37,961 mu vs 5 work plots; N2-15 pre-rectification (2020)
vs closure (2025) window handling; N2-16 patches 10–20 km from cell coords;
N2-20 Raoping–Chenghai boundary county evidence; N2-23/24/25/26/29/30 BACKGROUND_
PRIOR_SITE confuser-space coverage mandatory (N2-29 nearshore-island land/tidal-flat
fraction; open water → NON_EVALUABLE never 0); N2-26 S. anglica vs S. alterniflora
species decision; N2-30 estuary-system-level evidence + north-bank locality
discrepancy.

### 2.3 Readiness verdict

**12 of 15 sites are documentation-complete but imagery-blocked; 3 (N2-9, N2-10,
N2-24) are additionally checklist-complete (8/8) but imagery-blocked.** No site is
reviewable before (a) imagery lands and (b) the on-image species rule is written and
pinned. This is the honest readiness state: no package can receive a review today.

## 3. Human-review workflow (concrete, to be executed by humans only)

### 3.1 Reviewer qualification criteria

A qualified reviewer for this queue must satisfy ALL of:

1. **Species expertise:** documented experience identifying *Spartina alterniflora*
   (互花米草) in Chinese coastal wetlands — evidenced by peer-reviewed publications on
   Spartina mapping/ecology/control, or ≥ 2 years of coastal-wetland vegetation
   survey work, or a coastal-wetland botany degree with salt-marsh field component.
2. **Remote-sensing competence:** has digitized vegetation polygons from 10–30 m
   imagery (Sentinel-2 / Landsat) in QGIS or equivalent, understands MMU and
   mixed-pixel limitations at 30 m.
3. **Independence:** not an author or operator of any label product used in this
   repository (CMSA/CMSSM/GEODATA-derived supports, pilot83, Stage D), no
   supervisory relationship with other reviewers; conflict-of-interest declaration
   signed before annotating.
4. **Language:** can read the Chinese government-bulletin evidence chain (the
   packages cite 中文 sources).

### 3.2 Roles and double-review + adjudication procedure

- **Annotator A** and **Annotator B** annotate independently and blindly (each sees
  imagery + evidence pack + instructions; neither sees the other's polygons until
  adjudication). Each exports `GOLD_ANNOTATIONS/<slot>_<A|B>.geojson`.
- **Adjudicator** (senior, criterion 1 + ≥ 5 y experience) receives A's and B's
  polygons, the disagreement map, and the evidence pack — never the annotators'
  identities within the file — and writes `GOLD_ANNOTATIONS/<slot>_ADJUDICATED.geojson`
  plus a per-disagreement decision record.
- Per site sequence: imagery QA (cloud/tide) → scene/date pinning → ≤ 20 km
  resolvability check → polygon annotation → self-QC → export. Open-water/tidal-flat
  areas inside the cell are marked NON_EVALUABLE (never 0); genus-uncertain
  (S. anglica space) marked UNCERTAIN; 1-px boundaries LOW_CONFIDENCE.
- All transitions are appended to `GOLD_REVIEW_STATUS.csv` with timestamps:
  ANNOTATION_QUEUE → ANNOTATED (A+B done) → REVIEWED (agreement computed) →
  USABLE_FOR_VALIDATION (adjudicated + licence verified) — or a rejection reason.

### 3.3 Agreement metric and per-site accept/reject rule (fixed now, extends the Phase VII pre-registration "polygon IoU per class + class confusion")

- Rasterize A and B polygons to the same 30 m cell grid / class scheme as the label
  support spec. Compute **per-class pixel IoU** between A and B and the class
  confusion matrix.
- **Per-site ACCEPT** requires ALL of:
  1. SPARTINA-class pixel IoU(A, B) ≥ **0.70**;
  2. SPARTINA vs NON_SPARTINA cross-confusion ≤ **5%** of the cell's evaluable pixels;
  3. adjudicator confirms the ≤ ~20 km evidence-resolvability and containment checks;
  4. licence for every cited source verified (no UNKNOWN remaining).
  → status USABLE_FOR_VALIDATION (site counts toward GOLD only then).
- **Per-site REJECT** (any criterion fails after adjudication): the adjudicator's
  resolution stands as the site label for archive purposes but the site is recorded
  `REVIEW_FAILED_<reason>` and does NOT count as GOLD; no re-annotation loop without
  a new protocol note. UNCERTAIN/NON_EVALUABLE zones never count as SPARTINA.
- Sites with zero SPARTINA polygons confirmed by both annotators + adjudicator record
  ABSENCE (a valid GOLD negative), used for background/confuser-space coverage of the
  BACKGROUND_PRIOR_SITE slots (N2-23/24/25/26/29/30).

### 3.4 Provenance / licence requirements (promotion gates, unchanged)

1. Imagery: Copernicus Sentinel-2 (free/open; scene IDs + sensing dates recorded in
   the package at landing).
2. Government bulletins: record publisher, URL, access date; resolve redistribution
   terms — UNKNOWN blocks promotion.
3. Peer-reviewed sources: record journal + licence (TODO_VERIFY until confirmed);
   polygon redrawing from figures requires licence permission or author-drawn
   confirmation.
4. Every label product carries the traceability chain per AGENTS.md §5/§8
   (source scene → preprocessing → label → package → reviewers → adjudication).

### 3.5 Time / effort estimate per site (ESTIMATE — planning figure, not measured)

Per annotator per site: imagery QA + scene selection ≈ 1 h; polygon digitization of a
10 km × 10 km cell at 30 m (MMU 16 px) ≈ 2–6 h depending on marsh patchiness; QC +
export ≈ 0.5 h → **3.5–7.5 h**. Adjudication ≈ 1–2 h. Coordination/imagery logistics
≈ 0.5 h. **Total ≈ 8.5–17 person-hours per site; 15 sites ≈ 130–260 person-hours**
plus one-time setup (imagery landing, campaign pinning, workshop to pin the on-image
species rule ≈ 1 day of all three reviewers). If imagery for all 15 sites lands in
one batch, elapsed calendar time with 3 engaged reviewers ≈ 4–8 working weeks.

## 4. Reviewer recruitment plan (honest — identities PENDING)

**No reviewer has accepted; no name, affiliation or approval is recorded, and none
will be invented.** Reviewer identity stays `PENDING` in every package and in
`GOLD_REVIEW_STATUS.csv` until a real person accepts in writing.

Recruitment channels (concrete, no commitments claimed):

1. Chinese coastal-ecology / wetland-science university groups with published
   *Spartina alterniflora* mapping or control studies (the evidence packs already
   cite such groups; author contact via journal correspondence is a standard channel).
2. Government-affiliated technical staff involved in provincial/municipal 互花米草
   除治 programs (e.g. the bulletins cited in the packages) — approached through
   official channels by the Owner, not by repo agents.
3. Remote-sensing laboratories with salt-marsh classification publications
   (Sentinel-2/Landsat Spartina mapping).
4. Professional societies (marine/wetland/ ecology societies) job-and-collaboration
   boards; an open-science call attached to the public benchmark release.

Evidence of qualification required before engagement (per §3.1): CV or publication
list demonstrating Spartina/coastal-wetland species expertise; a short digitization
sample on a non-queue test cell (never a protected cohort cell) judged against the
pinned species rule; signed independence + conflict-of-interest declaration;
agreement to the per-site workflow and licence policy of §3.

Compensation / formal agreements, and the final engagement decision, are Owner
decisions — agents do not contract reviewers. Once ≥ 3 qualified people accept
(2 annotators + 1 adjudicator, plus ≥ 1 spare to avoid a single-point failure),
their names/roles go into `GOLD_REVIEW_STATUS.csv` and the reviewer slots of the
15 packages in one append-only update.

## 5. Phase VIII change log

- Added: this readiness + workflow + recruitment document. Nothing else in the GOLD
  queue changed.
- `GOLD_ANNOTATION_PROGRESS.csv`: **unchanged** (checksum §1). Package statuses
  unchanged (3 PACKAGE_COMPLETE / 12 CANDIDATE_PENDING_EXPERT_REVIEW). GOLD = 0.
- Promotion gates unchanged (`GOLD_ANNOTATION_WORKFLOW.md` §2,
  `SPARTINA_GOLDSET_PROTOCOL.md` §1/§5): imagery landing approval, species rule,
  ≥ 3 named reviewers, dual annotation, agreement thresholds §3.3, licence
  verification, `goldset_isolation.py` re-run at freeze — all still open, all
  human-gated.
