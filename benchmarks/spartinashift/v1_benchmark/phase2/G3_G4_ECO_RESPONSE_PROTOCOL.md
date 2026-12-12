# G3/G4 ECOLOGICAL-RESPONSE & TREATMENT-EFFECT ANALYSIS PROTOCOL — Phase V (written 2026-12-06)

Status: **WRITTEN_PROTOCOL — PRE-REGISTERED, NOT EXECUTED.** No model runs, no
new acquisition, no GEE tasks are submitted or triggered by this document. It
designs (G3) the ecological-change measurement protocol and (G4) the
treatment-effect analysis limits for the two G1-VERIFIED events, runnable only
at the decision gates of §5.

Companion inputs (read, not modified): `MANAGEMENT_INTERNATIONAL_REGISTRY.md`
incl. G1 verification (2026-12-04) and G1 deep-dive addendum (2026-12-06) —
M3/M4 evidence and figure-type discipline (APPROVED / REPORTED-PROGRESS /
REPORTED-FINAL / COVERAGE); `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json`
(5 pilot cells × 2024/2025 autumn batch, `PREPARED_NOT_SUBMITTED`); pilot83
2020 baselines (QA PASS) for the same 5 cells (M3: `CNA10K-R00348-C00155/56/57`;
M4: `CNA10K-R00341-C00158`, `CNA10K-R00342-C00158`); `STAGE_D_UNIT_RECONCILIATION.md`
(honest-accounting states; gate rejections are honest outcomes);
`datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`.

Phase I admission rule (unchanged): VERIFIED_EVENT requires a real treatment
footprint (polygon or authoritative point + method + date); M3/M4 remain
**candidates**; treatment polygons are unpublished; none are fabricated here.

---

## 1. Timeline semantics per event

### 1.1 M3 — Chongming north coast (沪绿容〔2024〕149号)

Verified implementation timeline (all REPORTED, per G1 deep-dive addendum):
approval 2024-04-11 → 作业设计批复 2024-08-28 → contractor award 2024-10-16 →
**actual treatment start 2024-12中旬** (2024 area target missed) → ~80% done
2025-09-02 → 2025 self-eval: 150 km cofferdam, ~6-month inundation, 4,408 ha
治理完成 → "基本完工" 2026-01; cofferdam removal pending mid-2026.

| G2 product year | semantics for M3 |
|---|---|
| 2020 autumn (landed) | **BASELINE** — 4 years pre-approval, pre-treatment. |
| 2024 autumn (doy 260–320) | **immediate PRE-treatment** — after approval/award, before physical treatment (2024-12). Caveat: preparatory works (施工便道, early围堰 mobilization) may have begun; LATE-tertile (doy 300–320) datatakes may carry early engineering signatures — the PRE label is "pre-除治", not "pre-disturbance". |
| 2025 autumn | **MID-or-POST (transition)** — ~80% done at 2025-09, year-end completion target, inundation active; during/late-treatment, not a settled post state (that requires ≥2026 observation, not planned). |

### 1.2 M4 — Jiuduansha NNR (沪绿容〔2024〕117号)

Verified implementation timeline: approval 2024-03-19 → 作业设计批复 2024-06-20
("**具体以实际扩散面积为准**" clause) → contractor 2024-08-02 → 2024
REPORTED-PROGRESS: herbicide治理 **3,159.48 ha = 44.12%** of治理总面积 →
2025 REPORTED-FINAL: **7,834 ha** treated (≥ approved 7,161 ha, consistent
with the actual-spread clause); 施药作业完成. The whole NNR (江亚南沙/上沙/
中下沙) is the project zone.

| G2 product year | semantics for M4 |
|---|---|
| 2020 autumn (landed) | **BASELINE** — pre-approval, pre-treatment. |
| 2024 autumn | **MID-treatment** — ~44% herbicide applied during 2024 (within-year dates not day-verified); autumn datatakes may capture die-back on the treated fraction mixed with background dynamics on the untreated fraction. **Never read as a pre-treatment state.** |
| 2025 autumn | **POST (reported-sense)** — herbicide campaign complete per self-eval; replanting (1,508 ha approved) and recovery ongoing → late-treatment/early-recovery, not equilibrium. |

### 1.3 Supported vs NOT-supported comparisons

Legend: interval comparisons are **descriptive change statements about the ecological site
contained in a 10 km cell** — never effect estimates (§4).

**M3 (treatment onset 2024-12 sits inside the 2024→2025 interval):**

| comparison | semantics | status |
|---|---|---|
| 2020 → 2024 | pre vs pre | SUPPORTED as pre-treatment interval drift (natural dynamics + non-treatment change); NOT a treatment response |
| 2024 → 2025 | immediate-pre → mid-or-post | SUPPORTED — the only interval that brackets treatment onset; primary treatment-adjacent change signal (descriptive) |
| 2020 → 2025 | pre → mid-or-post | SUPPORTED as full-span change; attribution mixed, descriptive only |
| any cell metric vs 95%清除率 / 4,408 ha | — | NOT SUPPORTED as verification — REPORTED figures; cell aggregates cannot confirm/refute them |

**M4 (treatment already ~44% applied before the 2024 autumn window):**

| comparison | semantics | status |
|---|---|---|
| 2020 → 2024 | pre vs MID-treatment | **during-treatment comparison — NOT a clean before/after**; must never be framed as treatment response |
| 2024 → 2025 | mid → post | SUPPORTED as mid-to-post interval change; treatment progresses inside the interval (44% → complete) |
| 2020 → 2025 | pre → post | SUPPORTED as full-span change incl. full treatment; descriptive only |
| clean pre-treatment state (e.g. 2023) | — | NOT AVAILABLE — no pre-2024 product is planned in G2; a clean M4 before/after is not obtainable from the planned batch |

Not supported for either event: causal attribution of any change to treatment;
treated-area estimation from cell metrics; eradication/recurrence claims beyond
published evidence (§4).

---

## 2. Measurement design (on planned G2 products, when landed)

### 2.0 Unit and rule inheritance

Units = cell × year × tertile S2 events (+ S1 primary pair per event), exactly
the G2 plan rules copied verbatim from the pilot83 v0.2 rule set: doy 260–320,
≤3 S2 datatakes/cell-year, one event per tertile (EARLY 260–279 / MID 280–299
/ LATE 300–320), same-datatake ordered-union composite (no cross-date), scene
cloud ≤0.3, actual-observed-mask gate ≥0.95, SCL QA `s2_scl_qa_v1_1`; S1 IW
VV+VH, primary pair ≤7 d, `s1_dualpol_valid_v2` ≥0.95, ASC/DESC + relative
orbit preserved, pass fusion FORBIDDEN, sensitivity tier predeclared only.
Thresholds never widened; gate rejections are honest outcomes (STAGE D convention).

### 2.1 S2 surface-reflectance change metrics (per cell, per supported interval)

- Per-event index layers on the same-datatake composites: NDVI, NDWI, a
  marsh/mudflat contrast index (red-edge or NDMI variant), plus unmodified per-band sr composites.
- Same-tertile paired deltas Δ(2020→2024), Δ(2024→2025), Δ(2020→2025) per
  cell: in-cell distributions (median/IQR of pixel deltas, positive-fraction
  proxies above a pre-declared index threshold); thresholds declared before
  execution, never tuned post hoc.
- Every metric reported with cell id, year pair, tertile pair, and actual-mask
  fraction. Missing tertiles reported MISSING, never borrowed.

### 2.2 S1 VV/VH change metrics

- Primary paired geometry only: per-event VV/VH mean backscatter and
  marsh-vs-mudflat backscatter contrast; same-tertile paired deltas for the
  supported intervals. Pairing gap (days) recorded per delta; the 14 d sensitivity
  tier reported separately, never merged into the primary view.

### 2.3 Label-source change corroboration

- Available now: **CMSA 2020 vs 2021** (10 m, NESDC, CC BY-NC 4.0,
  scientific-analysis use allowed under the registry gate) on the 5 pilot
  cells — both years pre-treatment for both events, so the 2020→2021 delta is
  a source-consistent natural-dynamics reference. Every corroboration is
  **source-named** (CMSA 2020-vs-2021 Jaccard 0.714; cross-source agreement
  < 1/3 of positive area — LABEL_DISAGREEMENT_REPORT).
- Additional pre-treatment anchors: GEODATA-SPARTINA-2015/2020 (30 m, SILVER
  local supports) and CM-SSM 2020 (0.9 m, **EXTERNAL_REFERENCE_ONLY**, research
  comparison only, never supervision).
- **MISSING (recorded, not guessed): no licensed label source extends to
  2022–2025** — the treatment period has NO label corroboration today; gated
  at D2 (§5).

### 2.4 Area-at-risk semantics (mandatory interpretation rule)

- **A 10 km cell ≠ treatment footprint.** M3's approved实施范围 (4,975.72 ha)
  covers only part of the three M3 cells; M4's treated zones sit inside the
  411.04 km² NNR (~66% Spartina coverage pre-treatment, COVERAGE figure) —
  cell areas are 6.56–27.97 km² of mixed marsh/flat/native vegetation.
- Treated polygons are **unpublished** (落地上图 internal, no public route):
  cell-level results are **area-at-risk (AAR) descriptions of the ecological
  site**, not treated-area or treatment-effect estimates. Positive-fraction
  changes must NOT be converted into treated hectares, removal rates, or eradication percentages.

---

## 3. Comparison-geography (control) strategy

### 3.1 What can serve as comparison geography

With treated polygons unpublished, the available comparison geographies are
(in decreasing preference):

1. **Within-cell untreated strata** — native salt-marsh and tidal-flat
   fractions inside the same 10 km cell (2020 label sources + intertidal
   context), same hydrodynamic setting; descriptive internal reference only,
   never a treated/untreated pair.
2. **Adjacent-cell comparison geography from the Stage D ecological-site
   clusters.** Vocabulary: `site_cluster_id` in
   `STAGE_D_ACQUISITION_MANIFEST.{json,csv}` = 2,000 m `dwithin` union-find
   coupling (`CLUSTER_COUPLE_M`, `scripts/data/spartinaset/build_stage_d_freeze.py`),
   cluster id = min member cell_id; dev/eval is cluster-disjoint. The 5 G2
   cells are pilot83-holdout rows, **not** Stage D rows, so the same 2,000 m
   coupling rule is re-applied across the union of pilot83 + Stage D geometry
   to nominate candidates (e.g. M4-adjacent Stage D cells
   `CNA10K-R00341-C00159` / `CNA10K-R00342-C00159`, cluster
   `CNA10K-R00339-C00156`, grid-adjacent to the P7 pilot83 block). Every
   nominated cell must pass: (i) **untreated verification** against published
   project-area descriptions — M3: 崇启大桥→六滧港 实施范围 4,975.72 ha (沪崇绿容
   〔2024〕81号); cells west along row R00348 are inside/near the described
   zone, presumed treated-geography until verified otherwise; the Jiangsu-side
   band additionally carries the companion 85 ha project M3-E
   (2024-11~2026-09), so Jiangsu-side adjacency is not automatically untreated;
   M4: whole-NNR treatment → any cell intersecting the NNR is treated-geography;
   (ii) 2020 EO landed or Stage-D-planned; (iii) same `coastal_segment`; no
   cell is presumed untreated without check (i).
3. **Tidal-flat controls** — Spartina-label-zero/low intertidal cells of the
   same segment with landed 2020 products (intertidal context v0 is context,
   never a Spartina label); reference mudflat/hydrodynamic background
   dynamics only, never mixed into Spartina-removal contrasts.

### 3.2 Per-event availability (honest)

- **M3**: candidate comparison geography may exist east of the described zone
  or beyond the M3-E band, subject to checks (i)–(iii); within-cluster
  untreated marsh is not guaranteed to exist.
- **M4**: the entire NNR is the project zone → **no untreated within-site
  comparison geography exists**; contrast is limited to within-cell untreated
  strata (option 1) and distant reference cells (option 3), flagged
  weak-contrast in any output.

### 3.3 Confounder honesty (mandatory)

Control selection was **not randomized** — treatment placement followed
infestation intensity and project boundaries. Any treated-vs-comparison
contrast is confounded with initial infestation intensity, elevation/sediment/
hydrodynamic gradients, and province-level administration. All comparisons are
**descriptive change contrasts between named geographies**; no matching, DiD, or
other causal framing is permitted at cell-level aggregation.
---

## 4. Prohibitions (restated, binding)

1. **No causal efficacy claims from cell-level aggregates** — "treatment
   effect", "effectiveness", "causal" are banned for all cell-level outputs (§3.3).
2. **No fabricating treated-area polygons** — never from approval totals
   (APPROVED ≠ treated Spartina area, Phase V P0 correction); no digitization
   of registry/论证报告 raster figures without a documented protocol + Owner
   approval; any footprint derived from observation evidence or published
   implementation records is a candidate, never a VERIFIED_EVENT.
3. **No inferring eradication success beyond published evidence** — ≥95%
   除治率, ≤5% 复发率, 4,408 / 7,834 ha are REPORTED figures; cell-level EO
   outputs cannot confirm or refute them and must not be written as doing so.
4. **Figure-type separation stays intact** — APPROVED / REPORTED-PROGRESS /
   REPORTED-FINAL / COVERAGE kept distinct in every table; the 7,834 > 7,161
   (M4 "actual-spread" clause) note stays visible wherever M4 areas are quoted.
5. **No GEE submission from this protocol** — the G2 batch remains
   `PREPARED_NOT_SUBMITTED` (Stage D export completion + Owner approval gate);
   pilot83/G2 acquisition rules inherited verbatim, no threshold relaxation.
6. **License discipline** — CMSA: CC BY-NC 4.0 (scientific analysis only);
   CM-SSM 2020: EXTERNAL_REFERENCE_ONLY (license conflict unresolved);
   GEODATA portal products: portal-terms per registry; no training use beyond
   the registry gates.
7. **Honest accounting** — MISSING/NOT-RUN/UNKNOWN per AGENTS.md §8;
   estimates labeled estimates; landed actuals only from QA acceptance.

---

## 5. What becomes runnable when (decision gates)

| gate | precondition | becomes runnable |
|---|---|---|
| **D1 — G2 products land** | G2 batch submitted (Stage D export complete + Owner approval) and products pass pilot83-convention QA (≥0.95 actual-mask gate etc.) | §2.1/§2.2 change metrics and the §1.3 supported interval comparisons for 2020/2024/2025. (2020-side metrics are computable from landed pilot83 baselines now; pre-registered here, deliberately not executed.) |
| **D2 — licensed label source extends to 2024/2025** | e.g. CMSA 2024/2025 annual release under NESDC terms, or another licensed source, entered into `LABEL_SOURCE_REGISTRY.csv` with license + passport | §2.3 treatment-period label corroboration (source-named). Until then, treatment-period corroboration stays MISSING. |
| **D3 — published monitoring/footprint records appear** | M3/M4 跟踪监测 or 生态监测年报 (M4's annual report exists, unpublished), or 落地上图 layer gets a public route; or zone-level records | footprint-conditioned reporting: cell metrics can then be conditioned on published treated/zone geography (M4 zone-level attribution via the public NNR boundary was already recorded as feasible — NNR zoning is still not a treated footprint). |
| **D4 — observation-derived footprint route** | D1 + a separately approved model run (QI/Ke 2025 遥感学报 S2+L8 time-series treatment-type method, OA 98.8%, removal-date MAE 3.91 d; its evidence baseline predates M3/M4 start) | observation-derived treated-footprint evidence, recorded as candidate under the Phase I admission rule. No model runs are authorized by this protocol. |
| **D5 — post-treatment settled state** | future acquisition request ≥2026 (M3 cofferdam removal pending mid-2026; recovery/replanting ongoing) | settled post-treatment state and recurrence monitoring. Not requested in Phase V; recorded as follow-up only. |

Nothing in this protocol creates data, labels, polygons, or results; all future
results inherit the honest-accounting states of `STAGE_D_UNIT_RECONCILIATION.md` (MISSING recorded, never guessed).
---

## 6. Provenance

- Sources (verified 2026-12-06): `MANAGEMENT_INTERNATIONAL_REGISTRY.md`
  (sha256 `7e055f25…`, incl. G1 deep-dive addendum);
  `datasets/spartinaset/G2_MANAGEMENT_OBSERVATION_PLAN.json` (sha256 `635f6a79…`);
  `STAGE_D_UNIT_RECONCILIATION.md` (sha256 `79a74efe…`);
  `datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.{json,csv}` (`site_cluster_id`,
  `CLUSTER_COUPLE_M = 2000 m`); `datasets/spartinaset/LABEL_SOURCE_REGISTRY.csv`;
  LABEL_DISAGREEMENT_REPORT.md.
- Git context: branch `reboot/spartina-earth-m2-7-repair`, commit `22af1692…`;
  no files under `work/spartinaset/stage_d/` touched (export campaign running).
