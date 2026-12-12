# GOLD ANNOTATION WORKFLOW (Phase III)

Date: 2026-11-30. Scope: the 30 Phase II GOLD candidates (20 habitat-prior + 10 background-prior) — none conflicted with dev/Reserve footprints (≥4.9 km rule, recomputed below). This workflow produces independent validation evidence; it NEVER touches training labels and is executed only by people/tools outside the dev-supervision loop.

## 1. Sites and evidence status

Evidence acquisition (public literature/bulletin search, no purchases, no external contact) runs as batch jobs; per-site packs land in `../GOLD_SITE_EVIDENCE_PACKS/<slot>.md` and the combined registry is `../GOLD_EVIDENCE_REGISTRY.csv` (columns documented in that file). Evidence classes: PEER_REVIEWED / GOV_BULLETIN / MEDIA / NONE_FOUND. Claim directions: PRESENCE / ABSENCE / AMBIGUOUS / UNRELATED.

## 2. Promotion gate (unchanged from pre-registered rules)

A candidate moves CANDIDATE_UNVERIFIED → ANNOTATION_QUEUE only when ALL hold:

1. at least one independent evidence item with class ≥ GOV_BULLETIN whose claim direction is PRESENCE (habitat sites) — background sites may instead require absence-supporting evidence;
2. the evidence source is geographically resolvable to within ~20 km of the cell center (a province-level mention alone is NOT sufficient);
3. the site is ≥4.9 km from every dev/Reserve/GOLD footprint (re-verified per promotion);
4. the evidence is loggable in GOLD_REVIEW_STATUS.csv with reviewer = model-role, checker = separate role, date, and source URL.

## 3. Annotation protocol (once imagery is acquired)

- Image: on-approval pilot imagery or existing public imagery (Sentinel-2 L2A via Copernicus, free); NO purchase, NO flight, NO external contact.
- Two-annotator rule: annotation role A produces polygon labels on-screen; role B independently reviews; disagreements adjudicated by a third pass with the evidence pack attached. Roles are logged, never merged.
- Classes: SPARTINA / MUDFLAT / SALT_MARSH_OTHER / WATER / AQUACULTURE / TERRESTRIAL_VEG / UNKNOWN, polygon-level with minimum-mapping-unit 16 px (≈144 m²) and a 1-px boundary buffer marked LOW_CONFIDENCE rather than excluded.
- The annotators see ONLY the imagery and the evidence pack (which contains no model predictions, no reference-product labels).
- Output: GOLD_ANNOTATIONS/<slot>.geojson + GOLD_REVIEW_STATUS.csv rows; sha256 recorded per annotation file.

## 4. Independence invariants (checked at every promotion)

- No model prediction file is readable by the annotation role (role separation enforced by not shipping predictions into the annotation workspace).
- No dev-split label file is readable by the annotation role.
- The sealed Reserve remains sealed: GOLD sites are disjoint from it by construction and its labels are never read for any purpose.

## 5. Review status scaffold

`../GOLD_REVIEW_STATUS.csv` tracks every site's current state (site → evidence → annotation → review → usable-for-validation) with timestamps; rows are appended, never rewritten (append-only audit trail).
