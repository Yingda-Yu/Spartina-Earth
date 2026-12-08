# GOLD PHASE VII PROGRESS — annotation-queue package completeness (P1-b)

**Date:** 2026-12-09. Branch `reboot/spartina-earth-m2-7-repair` (PR #22 OPEN, never merged).
**Companion CSV:** `GOLD_ANNOTATION_PROGRESS.csv` (one row per queue site).
**Mandate compliance:** NO automatic promotion, NO fabricated reviewers/dates/outcomes,
NO GPU/model inference. All reviewer/agreement/adjudication slots are explicitly EMPTY.

## 1. Queue state

- **GOLD-verified sites: 0.** No candidate has ever passed actual expert review; nothing is promoted.
- **Candidate sites: 15** — exactly the slots recorded `PROMOTE_TO_ANNOTATION_QUEUE` in the
  append-only `GOLD_EVIDENCE_REGISTRY.csv` / `GOLD_REVIEW_STATUS.csv` (14 PRESENCE +
  1 AMBIGUOUS=N2-26): N2-2, N2-3, N2-8, N2-9, N2-10, N2-14, N2-15, N2-16, N2-20,
  N2-23, N2-24, N2-25, N2-26, N2-29, N2-30.
- **Discrepancy note:** the Phase VI report §2.2 narrative table listed N2-27 (Xinying Bay,
  Danzhou) in the queue, but the append-only registries record N2-26 (Yalu estuary) as the
  AMBIGUOUS promotion and N2-27 as `KEEP_CANDIDATE_UNVERIFIED`. The append-only record
  governs; N2-27 remains a non-promoted candidate with no package.
- **Package status:** 15/15 packages now exist in `GOLD_PHASE_VI_ANNOTATION_PACKAGES/`
  (3 materialized at Phase VI + audited/gap-filled in Phase VII; 12 stubs created in
  Phase VII from candidate-source metadata only). All 15 carry `status: CANDIDATE_NOT_GOLD`.

## 2. Package completeness matrix (8-element checklist, PHASE_VII_8_ELEMENT_V1)

Legend: PREPARED = programmatically prepared from repo-internal records; MISSING = awaits
imagery/human work (written UNKNOWN/MISSING, never guessed); EMPTY = slot deliberately
blank pending real expert engagement.

| element | 3 Phase VI pkgs (N2-9/10/24) | 12 Phase VII stubs |
|---|---|---|
| 1 imagery reference (source, dates, IDs) | PREPARED (planned S2; scene IDs + acquisition dates MISSING — NOT_LANDED) | same |
| 2 species evidence (S. alterniflora-specific) | PREPARED documentary chain (互花米草-specific; S5 generic-marsh rule attached); on-image decision rule MISSING | same |
| 3 observation date | MISSING (verified from landed scene metadata) | same |
| 4 spatial geometry + accuracy | PREPARED (cell_id + WGS84 center; 30 m grid, MMU 16 px, LOW_CONFIDENCE buffer, per-cell isolation) | same |
| 5 labeling instructions | PREPARED template (workflow §3–4; campaign pinning pending) | same |
| 6 double-review fields (annotator A + B) | EMPTY_PENDING_EXPERT_ENGAGEMENT | same |
| 7 adjudication fields (third expert) | EMPTY_PENDING_EXPERT_ENGAGEMENT | same |
| 8 reviewer-agreement computation fields | EMPTY (metric pre-registered: polygon IoU per class + class confusion) | same |

CSV status column: N2-9, N2-10, N2-24 = `PACKAGE_COMPLETE` (Phase VI package audited and
gap-filled to 8/8); the other 12 = `CANDIDATE_PENDING_EXPERT_REVIEW` (stubs). All 15 rows:
`gold_verified = FALSE`, reviewer_1/reviewer_2/adjudicator/reviewer_agreement empty.

## 3. What remains for human expert review (nothing automatable)

1. Owner approval to land Sentinel-2 imagery for the 15 candidate cells (frozen machinery,
   no new authorization class); only then do elements 1 and 3 become fillable.
2. Written S. alterniflora on-image species decision rule, pinned per campaign (MISSING in
   every package; N2-26 additionally needs a congener rule separating S. anglica).
3. Engage ≥3 qualified human reviewers (annotator A, annotator B, adjudicator) and log
   identities in `GOLD_REVIEW_STATUS.csv` — identities are never fabricated by agents.
4. Dual independent annotations + agreement statistic + adjudication record per site.
5. Per-source license verification (all China gov-bulletin PDFs = UNKNOWN; peer-reviewed
   sources = TODO_VERIFY); unknown license blocks promotion.
6. Evidence→site linkage re-check (≤ ~20 km resolvability) and containment-on-imagery
   checks recorded as open questions in every package.
7. `goldset_isolation.py` re-run at freeze with GOLD envelopes; append-only status rows at
   each stage transition (ANNOTATION_QUEUE → ANNOTATED → REVIEWED → USABLE_FOR_VALIDATION).

**GOLD count: 0.** This phase prepared evidence packages only; promotion remains a human
decision under `GOLD_ANNOTATION_WORKFLOW.md` §2 and `SPARTINA_GOLDSET_PROTOCOL.md` §1/§5.
