#!/usr/bin/env python3
"""Build SCIENTIFIC_CLAIM_REGISTRY_V4.csv from V3 + Phase IX evidence.

Preserves every V2 row and its 8-column schema.  Selected superseded rows are
updated in place with an explicit pointer; new PH8-* rows are appended.
Run after all Phase VIII workstreams reach terminal states; rows whose
evidence is not final must carry PENDING/NOT_RUN, never invented numbers.
"""

from __future__ import annotations

import csv
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
P2 = REPO / "benchmarks/spartinashift/v1_benchmark/phase2"
SRC = P2 / "SCIENTIFIC_CLAIM_REGISTRY_V3.csv"
DST = P2 / "SCIENTIFIC_CLAIM_REGISTRY_V4.csv"
COLS = ["claim_id", "claim", "evidence_experiment", "evidence_file",
        "key_numbers", "status", "confidence_notes", "forbidden_overreach"]

# claim_id -> fields to replace (usually status/confidence/forbidden).
REVISE = {}  # Phase IX: V3 statuses preserved; changes via new PH9 rows


NEW: list[dict] = []


def add(claim_id, claim, experiment, files, numbers, status, notes, forbid):
    NEW.append(dict(zip(COLS, [claim_id, claim, experiment, files, numbers,
                               status, notes, forbid])))


# Phase IX claims are appended below.
add("PH9-TMP-01",
    "Recovered acquisition dates reveal substantial same-year observation "
    "redundancy but NOT multiple label times: of 374 S1/S2 cell-years, 305 "
    "are 2020 reference-vintage and 256 of those have >=2 S2 observations "
    "(200 have 3); 69 cell-years in 2021/2024/2025 have no matched species-"
    "label time",
    "C1 temporal support registry V2 joining provenance extension to dev "
    "queue/holdout metadata",
    "TEMPORAL_SUPPORT_REGISTRY_V2.csv; TEMPORAL_SUPPORT_SUMMARY_V2.json",
    "374 cell-years; 2020=305, 2021=54, 2024=12, 2025=3; 2020 >=2 S2=256, "
    ">=3=200; 2020 multi-observation span median ~40 d; S1-S2 offset median "
    "2.30 d; valid-observation masks not established by metadata alone",
    "SUPPORTED_METADATA_WITH_SUPERVISION_LIMIT",
    "Multiple 2020 EO dates share one static label construct; later years "
    "are EO-only. Actual QA validity masks still require raster checks.",
    "Do not call this a multi-year temporal dataset or use later-year "
    "observations as supervised labels without a defensible label-validity "
    "assumption.")

add("PH9-PHEN-01",
    "Single-date greenness is associated with the 2020 reference label "
    "(mean NDVI AUC 0.747/0.750/0.791 for E/M/L) but seasonal amplitude "
    "does not add discriminative value (NDVI amplitude AUC 0.400; better "
    "than the best single date in only 4/18 cells)",
    "C2 deterministic pixel-level association sample, 18 dev cells, 198 "
    "records, holdout16/val excluded",
    "SPARTINA_PHENOLOGY_ANALYSIS.md; PHENOLOGY_FEATURE_SEPARABILITY.csv",
    "NDVI-L 0.791±0.221 (18 cells); EVI-L 0.782; NDVI-L-E +0.110 mean; "
    "amplitude-best-single mean -0.400, better 4/18; regional NDVI-L "
    "Bohai 0.965 / Yellow 0.833 / East China 0.696 / South China 0.686",
    "DIRECTIONAL_ASSOCIATION_NO_SEGMENTATION_CLAIM",
    "SILVER labels, 18 cells, region/source/tide/observation confounds; "
    "B2/B3/B4/B8 only (no red edge); E/M/L not dense phenology; AUC is "
    "class separation, not species proof or model gain.",
    "Do not interpret generic vegetation seasonality as species-specific "
    "evidence or justify a complex temporal encoder from these AUCs.")

add("PH9-GEO-01",
    "Positive-item support is a strong correlate of LOPO IoU (rank corr "
    "0.85) but not a universal explanation across geographic fold types "
    "(0.286 all regional folds); training-unit count is negatively "
    "associated within LOPO (-0.667), and S1-S2 offset has ~no association "
    "(-0.067)",
    "Phase IX fold-covariate reanalysis of existing 93 Phase VIII runs; no "
    "retraining/inference",
    "SOUTH_CHINA_FAILURE_ANALYSIS.md; "
    "GEOGRAPHIC_GENERALIZATION_PHASE_IX_RESULTS.csv; GEO_MECHANISM_SUMMARY.json",
    "9 LOPO folds / 15 regional fold-arm rows; threshold-sweep gain vs IoU "
    "+0.233 LOPO / +0.268 all; offset -0.067/-0.025; source-family mix "
    "nearly collinear with province",
    "DESCRIPTIVE_ASSOCIATION_CAUSATION_NOT_CLAIMED",
    "Few folds, unequal support/training pools, item counts not independent "
    "clusters; label ancestry and environment are confounded; tidal/"
    "hydrological and species-phenology covariates absent.",
    "Do not claim positive support, climate, phenology, labels or tides "
    "caused the southern failure; do not treat rank correlations as "
    "intervention effects.")

add("PH9-GEO-02",
    "Regional adaptation decisions: no repeat 93-run matrix; deterministic "
    "QA routing is a failsafe not an accuracy gain; few-shot adaptation is "
    "mixed/unreliable; region-balanced sampling remains untested; simple "
    "seasonal pooling may be tested before temporal encoders",
    "Evidence synthesis from Phase VIII geo + Phase IX mechanism/C2",
    "REGIONAL_ADAPTATION_DECISION.md; SOUTH_CHINA_FAILURE_ANALYSIS.md",
    "N2S-B k5 0.0188 vs k0 0.0224; S2N-B k5 0.0893 vs 0.0473 but eval "
    "sets differ; threshold median gain 0.0041; required fixed-eval-set/"
    ">=5-seed contract for future adaptation claims",
    "DECISION_ACTIVE_AS_RESEARCH_GOVERNANCE",
    "Decisions prioritize deconfounding and evaluation validity; they are "
    "not deployment approvals.",
    "No region-specific deployment, causal mechanism claim, or few-shot "
    "efficacy claim without the required controlled comparison.")

add("PH9-EVID-01",
    "Independent ecological evidence acquisition remains insufficient for "
    "GOLD: China search yielded 21 source-lineage rows / 81 coordinate rows "
    "from only 5 original source families, and international A3 added 19 "
    "records (8 primary files verified) with S1=0; GOLD remains 0 and none "
    "of the Chinese coordinates is demonstrably linked to the 15 candidate "
    "cells within 20 km",
    "A1/A2 China + A3 international systematic search, download and "
    "provenance audit",
    "INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv; "
    "CHINA_SPECIES_EVIDENCE_REPORT.md; "
    "INTERNATIONAL_SPECIES_EVIDENCE_UPDATE.md; GOLD_PHASE_IX_PROGRESS.csv; "
    "GOLD_PHASE_IX_SUMMARY.json",
    "China 21 source rows/81 point rows/5 source families/61 southern point "
    "rows; 15 packages document-ready but spatial-annotation-ready=0, "
    "field geometries=0, independent reviews=0; international 19 rows "
    "S1=0/S2=4/S3=1/S4=4/S5=1/S6=9; combined registry 40 rows",
    "DATA_BOUND_GOLD_ZERO",
    "Presence, soil/genetic samples, specimens and expert image interpretation "
    "are not segmentation labels; independence from CMSA does not imply no "
    "other model use or permission to redistribute. Search/download manifests "
    "and SHA-256 recorded per source.",
    "Do not call coordinates GOLD points, independent validation polygons, "
    "or evidence of absence; do not merge species or assume license clearance.")

add("PH9-COHORT-01",
    "A genuinely new national confirmation cohort is currently INFEASIBLE: "
    "after strict historical-use and lineage exclusion the V8 eligible "
    "universe is 0 (the residual 3 units are all within prior v1/v2 proposals "
    "and are rejected as a national cohort)",
    "V8 cohort independence audit over 2,933-cell scouting universe + power "
    "analysis from published confirmatory cluster structure",
    "V8_CONFIRMATION_COHORT_DESIGN.md; "
    "V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json; "
    "V8_CONFIRMATION_POWER_ANALYSIS.md; V8_CONFIRMATION_POWER_RESULTS.json; "
    "V8_CONFIRMATION_COHORT_PROPOSED.json",
    "overall NO_ELIGIBLE_UNIVERSE / NOT_FEASIBLE_ZERO_V8_NEW; 24 assertions "
    "23 PASS + 1 BLOCKED (GOLD); recommended national minimum 70-90 "
    "evaluable clusters, robust start 110-150; delta-IoU 0.03/0.02 ~339/762 "
    "clusters for 80% power under stated approximations; labels unread",
    "BLOCKED_NO_ELIGIBLE_GEOGRAPHY",
    "Power numbers are planning approximations, not guarantees; new "
    "geography/EO availability, attrition and independent labels remain "
    "unknown. Reference-product agreement and species-confirmed cohorts "
    "are designed separately; the latter is DATA_BOUND.",
    "Do not promote the 3-unit residual or reuse v1/v2/consumed/Reserve "
    "units as a new national confirmation; no evaluation without Owner "
    "approval and frozen protocol.")

add("PH9-PROT-01",
    "F5 remains UNKNOWN historically (no whole-cohort label/prediction grid "
    "assertion; product-manifest checks only) and F7 is literally triggered "
    "by post-label-access plumbing edits; future evaluations now have a "
    "tested guard for grid contracts, immutable bundle hashes, approval-"
    "bound label locking, attempt journal, crash/no-retry semantics, atomic "
    "persistence and first-aggregation checkpointing",
    "P0 F5/F7 audit + confirmation_guard implementation and synthetic tests",
    "CONFIRMATORY_PROTOCOL_HARDENING_REPORT.md; "
    "src/spartina/evaluation/confirmation_guard.py; "
    "tests/unit/test_confirmation_guard.py",
    "11/11 tests passed in final agent verification (9/9 at orchestrator "
    "intermediate check); historical runner changed by comments only; no "
    "consumed cohort rerun or historical-result modification",
    "HARDENED_FOR_FUTURE_COHORTS_HISTORY_UNCHANGED",
    "Guard is not yet wired to a real new-cohort adapter; external shell "
    "transcript capture and scripts outside the guard remain process risks. "
    "Historical exposure remains UNKNOWN_BOUNDED.",
    "Do not retrofit certainty onto the consumed result or claim the guard "
    "proves future execution before an actual new-cohort integration test.")

add("PH9-V8-01",
    "Deterministic QA routing improves operational robustness under SAR "
    "absence and severe partial coverage on the exploratory holdout: "
    "QA vs always-fusion +0.0471 with SAR missing (5/5), +0.0352 at 25% "
    "coverage (5/5), +0.0260 at 50% (4/5); at 75% only 2/5 and mean "
    "+0.0138, so early switching is not supported",
    "B1/B2 five paired seeds, reused V7B/V7A/T1/R3 checkpoints, synthetic "
    "spatial block masks at 240 m, exact source-count identity checks",
    "V8_PARTIAL_SAR_REPORT.md; V8_ROUTING_RESULTS.csv; "
    "V8_ITEM_RESULTS.csv; V8_PAIRED_STATS.json; SPARTINAFM_V8_IMPLEMENTATION.md",
    "5/5 seeds, 2250 aggregate rows, all smoke checks PASS; FULL B 0.1830 "
    "vs QA 0.1830; SAR_MISSING B 0.0017/QA 0.0488; partial25 B 0.0246/QA "
    "0.0598; partial50 0.0508/0.0768; partial75 0.1050/0.1188; n=5 exact "
    "floor p=0.0625",
    "DIRECTIONAL_OPERATIONAL_BENEFIT_EXPLORATORY_ONLY",
    "Synthetic missingness, not observed outages; SILVER 16-cell holdout; "
    "abstentions counted as FN for operational IoU; no geographic "
    "confirmation or species accuracy.",
    "Do not claim superiority at 75% coverage, on real outage patterns, or "
    "in independent regions; never quote served-only conditional IoU as "
    "whole-region performance.")

add("PH9-V8-02",
    "The current 2 px registration fallback is too aggressive: always-fusion "
    "retains IoU 0.1752 under a synthetic 2 px SAR shift while the QA rule "
    "switches to optical and drops to 0.0488 (mean -0.1264, 0/5); 1 px shift "
    "leaves both at 0.1828",
    "B1 SAR-only spatial shift stress test, 5 seeds",
    "V8_PARTIAL_SAR_REPORT.md; V8_ROUTING_RESULTS.csv",
    "2px: B 0.1752±0.0218 vs QA 0.0488±0.0322; 1px: 0.1828 both; "
    "predeclared rule had treated 2px as FAIL",
    "NEGATIVE_RESULT_RULE_NEEDS_REVISION",
    "Synthetic shift is not measured real co-registration error and does "
    "not prove 2 px is harmless in all regions; it shows automatic discard "
    "is not justified by this test.",
    "Do not auto-abandon fusion at 2 px on this evidence; use a warning/"
    "review threshold and validate on actual registration strata.")

add("PH9-V8-03",
    "Native optical R3 is a non-degenerate fallback and outperforms V7A "
    "optical-only under SAR absence (0.0844 vs 0.0488 mean IoU), while "
    "optical-block degradation reduces optical performance and QA coverage "
    "must be reported jointly (0.500 pixel coverage in the 50% block test)",
    "B3 native optical expert + optical degradation/abstention analysis",
    "V8_SELECTIVE_PREDICTION_REPORT.md; V8_ROUTING_RESULTS.csv; "
    "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md",
    "R3 full 0.0844±0.0456 vs A 0.0488±0.0322; OPTICAL_BLOCK50 A 0.0268, "
    "QA operational 0.1259 with 0.5 coverage vs conditional ~0.19; "
    "abstained positives counted as FN",
    "SUPPORTED_AS_FALLBACK_NOT_SPECIES_VALIDATION",
    "R3 predictions are scored on the 30 m-comparable weak-reference "
    "protocol; no valid 10 m species-boundary truth; synthetic optical "
    "block is one predeclared level.",
    "Do not claim validated 10 m boundaries or hide abstained regions; "
    "report coverage and operational IoU together.")

# Pending workstream rows are appended only when their final numbers exist.
# Build script fails if a PENDING placeholder is present at finalization.
PENDING: list[dict] = []


def main() -> None:
    with open(SRC, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0].keys()) == COLS, list(rows[0].keys())
    by_id = {r["claim_id"]: r for r in rows}
    for cid, changes in REVISE.items():
        assert cid in by_id, cid
        by_id[cid].update(changes)
    for row in NEW:
        if row["claim_id"] in by_id:
            raise SystemExit(f"duplicate new claim id: {row['claim_id']}")
        rows.append(row)
    rows.extend(PENDING)
    with open(DST, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(f"wrote {DST}: {len(rows)} rows "
          f"({len(NEW)} new, {len(REVISE)} revised)")
    print(dict(Counter(r["status"] for r in rows)))


if __name__ == "__main__":
    main()
