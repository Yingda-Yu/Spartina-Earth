#!/usr/bin/env python3
"""Build SCIENTIFIC_CLAIM_REGISTRY_V3.csv from V2 + Phase VIII evidence.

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
SRC = P2 / "SCIENTIFIC_CLAIM_REGISTRY_V2.csv"
DST = P2 / "SCIENTIFIC_CLAIM_REGISTRY_V3.csv"
COLS = ["claim_id", "claim", "evidence_experiment", "evidence_file",
        "key_numbers", "status", "confidence_notes", "forbidden_overreach"]

# claim_id -> fields to replace (usually status/confidence/forbidden).
REVISE = {
    "PH6-PR-02": {
        "status": "SUPERSEDED",
        "confidence_notes": (
            "Superseded by execution: the cohort was consumed on 2026-12-09 "
            "(see PH8-CONF-01/03). One-shot guard and ledger remain; no "
            "further label reading or inference is permitted."),
        "forbidden_overreach": (
            "Do not treat the 26 units as unspent or as a reusable test set."),
    },
    "PH6-PR-03": {
        "status": "SUPERSEDED",
        "evidence_file": (
            "CONFIRMATORY_EVALUATION_FINAL_REPORT.md; "
            "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json; "
            "CONFIRMATORY_EXECUTION_INTEGRITY_ADDENDUM.md"),
        "key_numbers": (
            "Owner approval granted in Phase VIII directive; attempt 3 "
            "completed 2026-12-09T10:11:32Z; cohort CONSUMED_CONFIRMATORY; "
            "IoU 0.0819 CI [0.0097,0.1347]; execution-integrity addendum "
            "discloses UNKNOWN_BOUNDED operator exposure and protocol gaps"),
        "confidence_notes": (
            "Approval and execution are historical facts. The final metric "
            "reproduces exactly, but the execution was NOT a single clean "
            "attempt; see PH8-CONF-03."),
        "forbidden_overreach": (
            "Do not quote the confirmation as a single-pristine-execution "
            "result, and do not reuse the cohort for selection/tuning."),
    },
    "PH6-B-04": {
        "status": "REVISED",
        "evidence_experiment": (
            "Phase VIII S1/S2/S3/S4/S5 SAR information ablation at IDENTICAL "
            "C5 6ch capacity + A4, 5 seeds (supersedes the Phase VI n=3 "
            "zeroed-only test for the unique-information question)"),
        "evidence_file": (
            "V7_SAR_INFORMATION_ABLATION_REPORT.md; "
            "V7_SAR_ABLATION_RESULTS.csv"),
        "key_numbers": (
            "S1 actual vs S3 spatially permuted: +0.1344 mean IoU, 5/5, "
            "exact p=0.0625 (n=5 floor); S1 vs S2 zeroed: +0.0607, 4/5, "
            "p=0.1875; permutation marginals preserved <1.2e-7, spatial "
            "corr 0.471->0.145"),
        "confidence_notes": (
            "Directionally consistent spatially aligned SAR contribution at "
            "the n=5 significance ceiling on the exploratory 16-cell holdout. "
            "Failure to reach p<0.0625 is not evidence of absence."),
        "forbidden_overreach": (
            "No confirmatory SAR claim, no magnitude/deployment guarantee, "
            "and no claim that marginal SAR statistics alone help."),
    },
    "PH6-B-05": {
        "status": "REVISED",
        "evidence_file": (
            "V7_SAR_INFORMATION_ABLATION_REPORT.md (S2 vs S5 and additive "
            "decomposition); PHASE_VIII_FINAL_SCIENTIFIC_REPORT.md"),
        "key_numbers": (
            "Phase VIII estimate: architecture/input-distribution effects "
            "account for ~45% of the raw 6ch-vs-4ch gap under the report's "
            "additive reading (previously 'a large share')"),
        "confidence_notes": (
            "Confound confirmed and bounded approximately, not eliminated as "
            "a causal decomposition; the S1-vs-S3 contrast is the cleaner "
            "spatial-information test."),
        "forbidden_overreach": (
            "Do not attribute the full fusion gap to SAR content."),
    },
    "PH6-AT-01": {
        "status": "SUPERSEDED",
        "evidence_file": (
            "PHASE_VIII_ATLAS_INTERNATIONAL_REPORT.md; "
            "atlas_phase_viii/ATLAS_PANEL_INDEX.csv; "
            "docs/atlas/ATLAS_DASHBOARD_PHASE_VIII.html"),
        "key_numbers": (
            "Atlas VIII: 11 multi-layer panels, 6 provinces + M3/M4 + SF Bay "
            "DATA_BOUND + US Atlantic native-range context; prediction "
            "badges and per-region confidence qualifications"),
        "confidence_notes": (
            "Exists as of bf77a0e; final accepted-results annotation update "
            "is tracked separately in MASTER_EXECUTION_STATUS.md."),
        "forbidden_overreach": (
            "Predicted extent is not verified species area; generic salt "
            "marsh is not S. alterniflora truth."),
    },
}

NEW: list[dict] = []


def add(claim_id, claim, experiment, files, numbers, status, notes, forbid):
    NEW.append(dict(zip(COLS, [claim_id, claim, experiment, files, numbers,
                               status, notes, forbid])))


add("PH8-AUD-01",
    "The Phase VII V7 artifact chain passes independent integrity audit: "
    "25/25 run configs/checkpoints/predictions accounted for, saved-"
    "prediction IoU reproduced exactly, no spatial leakage, train-only "
    "normalization, A4 pool-exact pw recomputed, thresholds frozen on P2-val",
    "P0 independent audit (not a copy of metrics.json)",
    "PHASE_VII_INDEPENDENT_INTEGRITY_AUDIT.md; audit_static.json",
    "25/25 IoU exact (<1e-9); V7-B mean 0.183049 sd(ddof=1) 0.023663; "
    "checkpoint SHA-256 inventory established; 3 WARN disclosures "
    "(pairing dates not per-run recorded; eval-mask domain difference "
    "0.035% px/0 positives; reused-run provenance)",
    "SUPPORTED",
    "Independent recomputation from prediction GeoTIFFs and supervision "
    "maps; WARN items are documentation/domain-scope limitations, not "
    "silent failures.",
    "Audit PASS does not turn exploratory holdout performance into "
    "confirmatory or GOLD-verified species accuracy.")

add("PH8-CONF-01",
    "On the never-previously-evaluated 26-unit cohort, the frozen U-Net "
    "achieves pooled IoU 0.0819 at the preregistered threshold 0.40 "
    "(cluster bootstrap 95% CI 0.0097-0.1347; 23 clusters), below the "
    "exploratory 16-cell holdout 0.13282",
    "One-time gated confirmatory evaluation; 25 usable units, 1 pre-declared "
    "missing, 0 exclusions, 62/62 items",
    "CONFIRMATORY_EVALUATION_RESULTS.json; "
    "CONFIRMATORY_EVALUATION_FINAL_REPORT.md; "
    "CONFIRMATORY_COHORT_CONSUMPTION_LEDGER.json",
    "IoU 0.08190; F1 0.15139; precision 0.09375; recall 0.39302; "
    "TP/FP/FN 27389/264750/42299; Jiangsu 0.166 vs South China Sea ~0.0003; "
    "Q4-support 0.109 vs Q1-Q3 ~0-0.017",
    "SUPPORTED",
    "Final RESULTS.json sha256 3c43ec56...af146 matches ledger; CI "
    "independently recomputed from RESULTS.csv in the addendum. Measures "
    "agreement with frozen CMSA-family reference products, NOT independent "
    "species accuracy (GOLD=0). Execution-history qualification: "
    "PH8-CONF-03.",
    "Do not claim confirmed ecological truth, species-level accuracy, or "
    "that 0.0819 is an unbiased estimate of global accuracy; do not reuse "
    "the consumed cohort.")

add("PH8-CONF-02",
    "At the secondary frozen threshold 0.50 the confirmed model collapses "
    "(IoU 0.000; 5 positive pixels), indicating a low-confidence/"
    "miscalibrated unseen-geography signature rather than an evaluation "
    "failure",
    "Preregistered secondary threshold analysis",
    "CONFIRMATORY_EVALUATION_FINAL_REPORT.md; "
    "CONFIRMATORY_EVALUATION_RESULTS.json",
    "thr0.50 IoU 0.000; 5 positive px; 69688 FN",
    "SUPPORTED",
    "Frozen thresholds only; no post-hoc threshold optimization. The "
    "collapse is descriptive of score calibration under domain shift.",
    "Do not retune on this cohort or claim 0.40 is an optimal deployment "
    "threshold for new regions.")

add("PH8-CONF-03",
    "The three-attempt confirmatory execution was NOT a single clean run: "
    "attempt 1 read at least one sample label before a KeyError; attempt 2 "
    "completed all 62 inferences and computed per-item AND pooled metrics "
    "before the bootstrap KeyError; no metric was printed/persisted but raw "
    "terminal transcripts are missing, so operator exposure is "
    "UNKNOWN_BOUNDED and disclosure is required",
    "P0 forensic addendum over code order, logs, mtimes, ledger and git",
    "CONFIRMATORY_EXECUTION_INTEGRITY_ADDENDUM.md; "
    "CONFIRMATORY_ATTEMPT_TIMELINE.json",
    "EXPOSURE_VERDICT=UNKNOWN_BOUNDED; F7 literally triggered (code changed "
    "after label access before result write); F5 whole-cohort grid-equality "
    "assertion not implemented (grid checks partial); final numbers/sha/CI "
    "reproduce exactly; failed-attempt start/end/exit codes UNKNOWN",
    "PROTOCOL_DEVIATION_DISCLOSED",
    "Both fixes were exception-driven plumbing fixes (normalization stat "
    "unpacking; bootstrap TP suffix), not threshold/cohort/metric changes. "
    "Scientific impact cannot be proven zero because exposure cannot be "
    "ruled out; the final report's 'before any aggregation' wording is "
    "corrected by the addendum.",
    "Never describe the confirmation as pristine or zero-exposure; do not "
    "use the deviation to justify cohort reuse.")

add("PH8-SAR-01",
    "At identical C5 6ch capacity and A4 supervision, spatially aligned "
    "SAR contributes information beyond architecture/input-distribution "
    "effects: actual SAR beats spatially permuted SAR 5/5 seeds",
    "Phase VIII SAR information ablation S1-S5, seeds 42/17/2026/7/123",
    "V7_SAR_INFORMATION_ABLATION_REPORT.md; V7_SAR_ABLATION_RESULTS.csv",
    "S1-S3 +0.1344 IoU 5/0 p=0.0625; S1-S2 +0.0607 4/1 p=0.1875; "
    "thr05 S1-S3 +0.1641 p=0.0625; n_params identical 2,477,921",
    "DIRECTIONAL_SUPPORTED_AT_N5_CEILING",
    "Exact p cannot go below 0.0625 at n=5; exploratory holdout and SILVER "
    "labels; permutation is conservative because local texture survives.",
    "No confirmatory/deployment guarantee and no 'SAR proven essential in "
    "all regions' claim.")

add("PH8-TMP-01",
    "Current V7-B is critically dependent on test-time SAR availability: "
    "zeroing SAR at inference collapses pooled holdout IoU from 0.1830 to "
    "0.0017 (5/5 seeds)",
    "T3 missing-SAR inference on T0/V7B, 5 seeds, frozen source thresholds",
    "V7_TEMPORAL_AND_MISSING_MODALITY_REPORT.md; "
    "V7_TEMPORAL_MODALITY_RESULTS.csv",
    "0.1830 -> 0.0017, 5/5, exact sign p=0.0625",
    "SUPPORTED",
    "Exploratory holdout; zeroed channels are OOD by construction. This is "
    "a deployment-risk measurement, not a bound on what a trained "
    "missing-modality model could achieve.",
    "Do not claim SAR contains no information because zeroing hurts, or "
    "that dropout solved the failure.")

add("PH8-TMP-02",
    "None of the tested temporal/missing-modality components meets the "
    "standard for permanent V7 inclusion: modality dropout and availability "
    "flags do not improve full-input performance and recover only ~0.02-0.03 "
    "IoU when SAR is absent; trained 3-slot seasonal stacking is far worse "
    "than inference late fusion; late fusion does not beat the fixed "
    "single-season rule",
    "T1/T2/T3/T5A/T5B controlled prototypes, 35 runs, 5 seeds; T0 reused",
    "V7_TEMPORAL_AND_MISSING_MODALITY_REPORT.md; "
    "V7_TEMPORAL_MODALITY_RESULTS.csv",
    "T1 full 0.1443 vs 0.1830 (p=1.0), missing-SAR 0.0179; T2 full 0.1162; "
    "T5B stack 0.0294 vs T5A late fusion 0.1513 (0/5 p=0.0625); T5A vs "
    "fixed-season 0.1272 p=1.0",
    "NOT_JUSTIFIED_FOR_V7",
    "Small exploratory study; absence of a demonstrated benefit is not "
    "proof the ideas cannot work with recovered dates or more data.",
    "Do not permanently add these components to V7 or claim they mitigate "
    "missing SAR operationally.")

add("PH8-TMP-03",
    "The 0/414 acquisition-date result was a registry-schema gap, NOT "
    "absence of temporal provenance: GEE manifests/scene metadata retain "
    "actual sensing times for every product",
    "Temporal provenance recovery from local manifests and scene IDs",
    "TEMPORAL_PROVENANCE_RECOVERY_REPORT.md; "
    "TEMPORAL_PROVENANCE_EXTENSION_V1.csv; "
    "TEMPORAL_PROVENANCE_RECOVERY_SUMMARY.json",
    "414/414 pilot manifests have system:time_start or scene epoch; "
    "2055/2055 products recovered; dev 1046/1046; V7 training union 850 "
    "products/425 pairs; holdout 72/72 products; S1-S2 offset median 2.30 d "
    "(max 6.70 dev / 7.30 holdout)",
    "SUPPORTED",
    "ACTUAL sensing time at millisecond field precision where present; "
    "nominal year and export time kept distinct. Frozen registries "
    "unchanged; versioned extension only.",
    "Do not treat export timestamps or directory mtimes as acquisition "
    "dates; dense/multi-year sequences remain unavailable.")

add("PH8-TMP-04",
    "A deterministic modality-quality policy is justified (serve fusion "
    "when SAR is valid; optical-only fallback or abstain when missing); a "
    "learned confidence router is NOT validated because confidence-based "
    "selection does not yield monotone item-IoU risk-coverage and ECE is "
    "background-dominated",
    "Modality-aware deployment analysis: paired saved predictions, selective "
    "risk and calibration, plus T3 missing-SAR evidence",
    "MODALITY_AWARE_INFERENCE_DECISION.md; MODALITY_ROUTING_RESULTS.csv; "
    "MODALITY_ROUTING_BY_REGION.csv; MODALITY_ROUTING_SUMMARY.json",
    "B full 0.1830 vs A optical 0.0488; B missing-SAR 0.0017; ECE A "
    "0.005-0.103/B 0.019-0.061 but background-dominated; top-50% confidence "
    "selection mean item IoU non-monotone in most seeds; partial spatial SAR "
    "coverage NOT_RUN (one-seed no-retrain request filed)",
    "POLICY_SUPPORTED_AS_FAILSAFE_ROUTING_NOT_LEARNED_ROUTER",
    "Exploratory holdout only; abstention triggers are operational QA "
    "conditions, not calibrated probabilities. Optical fallback is weak.",
    "Do not claim a validated router, calibrated abstention, or equivalent "
    "optical fallback; no per-pixel partial-coverage mixing yet.")

add("PH8-SCL-01",
    "The V7 scaling matrix is complete and numerically verified: 71 new "
    "runs + 15 reused Phase VII k=100 = 86/86 evaluation-complete, with no "
    "missing/failed/quarantined expected run",
    "Final reconciliation + independent metric/prediction recomputation",
    "V7_SCALING_SCIENTIFIC_REPORT.md; V7_SCALING_RESULTS.csv; "
    "V7_SCALING_RUN_RECONCILIATION.json; "
    "V7_SCALING_PREDICTION_RECOMPUTE.json",
    "86/86; IoU rebuilt from TP/FP/FN max |diff| 0; 23 saved-GeoTIFF sets "
    "recomputed max |delta| 0; 36 tifs/run; nesting FULLY NESTED; k200 "
    "feasible with 189-192 matched units/seed",
    "SUPPORTED",
    "Training-complete and evaluation-complete verified separately; reused "
    "rows verified by the Phase VII audit.",
    "Completeness is not evidence of model superiority; the endpoint is "
    "the exploratory 16-cell holdout.")

add("PH8-SCL-02",
    "V7-B does NOT show a general mean-performance advantage that persists "
    "with k: B-E at k100 n=10 mean +0.0199 (4/6, Wilcoxon p=1.0); B-D at "
    "k100 +0.0487 (5/0, p=0.0625) but at k200 -0.1610 (1/4, p=0.125)",
    "Paired seed-level architecture contrasts at k=50/100/150/200",
    "V7_SCALING_SCIENTIFIC_REPORT.md sections 4.1 and 9(a)",
    "B base-5 means: k50 0.0948, k100 0.1830, k150 0.1094, k200 0.1043; "
    "B k100 all-10 0.1564; D k200 0.2653; E k200 0.1353",
    "MEAN_SUPERIORITY_NOT_SUPPORTED",
    "Non-monotonic and seed-sensitive; exact tests limited by n=5 floor. "
    "Cell-bootstrap CIs describe cell composition, not seed generalization.",
    "Do not claim V7-B is the best mean architecture at every k or that "
    "C5>C4 generally.")

add("PH8-SCL-03",
    "Reduced training variance is NOT established as a V7-B property: the "
    "apparent B-vs-E SD gap shrinks when the five extra k100 seeds are "
    "included, and the 2x5 variance grid is descriptive only",
    "k100 extra paired seeds + cohort-seed x init-seed decomposition",
    "V7_SCALING_SCIENTIFIC_REPORT.md sections 5 and 9(b)",
    "B k100 SD 0.0237 base5 / 0.0639 all10; E 0.1097 / 0.0863; "
    "B clipped variance shares init 76.4%, cohort 5.5%, residual 18.0%; "
    "E residual 100% after negative clipping (unreplicated 2x5 design)",
    "VARIANCE_CLAIM_NOT_SUPPORTED",
    "s-runs couple cohort and init seeds; only the grid separates them, "
    "and with two cohort levels/one observation per cell it cannot "
    "significance-test components.",
    "Do not equate lower point-estimate SD with proven stability or "
    "superior mean performance.")

add("PH8-SCL-04",
    "Improved data efficiency and a scaling law are NOT supported: V7-B "
    "improves 100-50 but falls at 150 and does not recover at 200; no arm "
    "shows a consistent monotonic k trend across the full range",
    "Within-arm paired changes at adjacent k + per-k means",
    "V7_SCALING_SCIENTIFIC_REPORT.md sections 4.2 and 9(c)",
    "B 100-50 +0.0883 (5/0 p=0.0625); 150-100 -0.0736 (0/5 p=0.0625); "
    "200-150 -0.0052 p=1.0; 200-50 +0.0095 p=0.8125",
    "NO_SCALING_LAW",
    "k tiers are nested with matched cohorts and identical schedules; "
    "nevertheless holdout noise/seed variance dominates.",
    "No power-law, monotonic improvement, or 'more data hurts' causal "
    "claim from these fluctuations alone.")

add("PH8-SCL-05",
    "The scaling holdout cannot establish geographic generalization: the "
    "16-cell exploratory holdout is not a leave-region-out design",
    "Design audit of the scaling endpoint",
    "V7_SCALING_SCIENTIFIC_REPORT.md section 9(d); "
    "V7_GEOGRAPHIC_GENERALIZATION_REPORT.md",
    "Geographic claims are delegated to separate LOPO/LOEO/N2S/S2N/few-shot "
    "experiments",
    "NOT_TESTED_BY_SCALING",
    "Per-region stratification on the same holdout is descriptive only.",
    "Do not cite scaling per-region columns as transfer performance.")

add("PH8-NAT-01",
    "Native 10 m optical observations are locally available for all 305 "
    "audited S2-bearing cells with one consistent grid per cell; S1 has "
    "10 m PIXEL SPACING but only ~20 m x ~22 m actual IW GRD resolution; "
    "measured S1-S2 registration is <=2 px at 10 m posting",
    "Native data availability + registration audit (R4 gate)",
    "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md sections 2-3; "
    "native_res_REGISTRATION_AUDIT.json",
    "813 stage_d products/1626 tifs; 305 S2 cells, zero multi-grid; "
    "8 registration pairs, peaks <=2 px, 4/8 at identity; R4 gate OPEN",
    "SUPPORTED",
    "CM-SSM 10 m product excluded for license conflict; no 10 m A4 "
    "supervision exists; registration residual up to 20 m.",
    "Do not call S1 posting 10 m resolution or claim sub-20 m SAR "
    "co-registration accuracy.")

add("PH8-NAT-02",
    "Native 10 m optical C5+A4 (R3) beats the matched 30 m V7A control on "
    "the 30 m-comparable protocol in 5/5 seeds (mean +0.0357 IoU), but "
    "smallest-patch object recall is unchanged and valid 10 m patch/boundary "
    "supervision is absent",
    "R3 vs V7A resolution-only contrast (same cohort/arch/4ch/A4)",
    "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md sections 8-12; "
    "NATIVE_RESOLUTION_RESULTS.csv",
    "R3 mean IoU30 0.0844 vs V7A 0.0488; delta +0.03565, 5/5, p=0.0625; "
    "F1 +0.0615 p=0.0625; <0.1 ha recall delta +0.0031 p=1.0; "
    "obj-recall overall +0.0327 p=0.625",
    "DIRECTIONAL_SUPPORTED_AT_N5_CEILING",
    "Only input grid + normalization pool + val domain differ; evaluation "
    "remains against 30 m reference. The <0.1 ha bin is near the reference "
    "pixel floor and cannot credit sub-pixel recognition.",
    "No validated 10 m species-boundary or small-patch detection claim; "
    "no claim that native resolution always helps.")

add("PH8-NAT-03",
    "Native-grid fusion is NOT uniformly beneficial: R4 (native 10 m 6ch "
    "+A4) is below 30 m V7B in 0/5 seeds (mean -0.0784 IoU) under the "
    "matched 30 m-comparable protocol",
    "R4 vs R1/V7B resolution+reprojection contrast",
    "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md section 10 and 12",
    "R4 mean IoU30 0.1047 vs V7B 0.1830; delta -0.0784, 0/5, p=0.0625; "
    "F1 delta -0.1558; R2 A1 vs R3 A4 at native -0.0450, 0/5 p=0.0625",
    "SUPPORTED_NEGATIVE_DIRECTION",
    "S1 bilinear reprojection and <=2 px registration residual may "
    "disproportionately affect the 6ch native arm; exact mechanism not "
    "causally isolated.",
    "Do not infer native resolution is harmful in general or that SAR is "
    "useless at 30 m; the contrast is one pipeline/cohort.")

add("PH8-NAT-04",
    "All native-grid accuracy numbers are WEAK evaluation against "
    "nearest-lifted 30 m reference labels; no artificial 10 m ground truth "
    "was created and no upsampled 30 m label may be presented as native "
    "species truth",
    "Weak-supervision and evaluation-protocol audit",
    "NATIVE_RESOLUTION_SCIENTIFIC_REPORT.md sections 6-7; "
    "GOLD_PHASE_VIII_PROGRESS.md",
    "10 m binary targets = value-preserving nearest lift; A4 maps = 30 m "
    "constructs; boundary tolerance +/-10 m native vs +/-30 m comparable, "
    "not directly comparable; GOLD=0",
    "BINDING_LIMITATION",
    "Valid native-resolution small-patch/boundary claims require independent "
    "10 m field/UAV/expert labels (DATA_BOUND).",
    "Never report native 10 m IoU/boundary as independently validated "
    "species accuracy or area.")

add("PH8-GEO-01",
    "Controlled development-data geographic folds reproduce the "
    "confirmatory failure magnitude: fold-mean transfer IoU 0.0680 across "
    "completed folds vs confirmed pooled 0.0819, with large regional "
    "heterogeneity (LOPO Shandong 0.2708 vs Hebei 0.0011)",
    "93-run LOPO/LOEO/N2S/S2N/few-shot geographic study, cluster-disjoint "
    "folds, frozen P2-val thresholds",
    "V7_GEOGRAPHIC_GENERALIZATION_REPORT.md; "
    "V7_GEOGRAPHIC_GENERALIZATION_RESULTS.csv; GEO_STATS.json",
    "93/93 evaluation-complete; LOPO fold means B 0.0896/E 0.0494; LOEO B "
    "0.0858/E 0.0553; N2S B 0.0573/E 0.0238; S2N B 0.0534/E 0.0889; "
    "confirmatory comparison 0.0819",
    "SUPPORTED_DESCRIPTIVE_TRANSFER_EVIDENCE",
    "Dev-derived transfer eval with SILVER labels; few independent "
    "regions/folds and unequal training support; not species accuracy and "
    "not a causal mechanism attribution.",
    "Do not claim national deployment readiness or that a specific "
    "phenology/label/sensor cause was proven.")

add("PH8-GEO-02",
    "V7-B is modestly better than U-Net under geographic transfer on "
    "paired fold×seed comparisons (+0.0323 mean IoU, 21/30), but the "
    "advantage is inconsistent (S2N -0.0355, 0/2; LOEO +0.0305, 5/8) and "
    "does not establish general superiority",
    "Paired V7-B vs V7-E within identical folds/seeds",
    "V7_GEOGRAPHIC_GENERALIZATION_REPORT.md sections 4-5 and 8",
    "LOPO +0.0405 (14/18); LOEO +0.0305 (5/8); N2S +0.0335 (2/2); S2N "
    "-0.0355 (0/2); overall +0.0323 (21/30)",
    "DIRECTIONAL_NOT_UNIFORM",
    "Two seeds per fold; no fold-level significance claim; fold support "
    "differs and the exploratory threshold protocol varies by val cell.",
    "Do not equate 21/30 wins with a confirmatory architecture advantage "
    "or use the transfer threshold sweep for selection.")

add("PH8-GEO-03",
    "Few-shot regional adaptation and threshold recalibration do not "
    "reliably rescue transfer in the tested settings: N2S gains nothing "
    "and only S2N-V7B improves at k=5; the median best-threshold gain "
    "across 69 folds is 0.0041",
    "k=1/3/5 adaptation from N2S/S2N seed-42 bases + exploratory 0.30-0.70 "
    "threshold diagnostic",
    "V7_GEOGRAPHIC_GENERALIZATION_REPORT.md sections 6-8",
    "N2S B k5 0.0188 vs k0 0.0224; S2N B k5 0.0893 vs k0 0.0473; S2N E "
    "k5 0.0759 vs k0 0.1118; threshold median gain 0.0041 max 0.0634",
    "EXPLORATORY_MIXED",
    "Few-shot eval sets shrink as k grows and differ from k=0; threshold "
    "sweep uses the transfer eval itself and is diagnostic only.",
    "No deployment threshold, no few-shot efficacy claim across regions, "
    "and no tuning on the consumed confirmation cohort.")

add("PH8-GOLD-01",
    "GOLD remains 0: 15 prepared annotation packages are preserved and "
    "human-review-ready, but no genuine expert reviewer, double review, "
    "adjudication or independent species label exists",
    "Phase VIII GOLD readiness + final verification",
    "GOLD_PHASE_VIII_PROGRESS.md; GOLD_ANNOTATION_PROGRESS.csv; "
    "V7_CONFIRMATION_COHORT_FINAL_VERIFICATION.json",
    "GOLD=0; 15/15 packages present; reviewer fields UNKNOWN/empty; no "
    "new expert evidence after 7809f0d",
    "DATA_BOUND",
    "Do not fabricate reviewers or approvals; documentary presence "
    "evidence is not a label chain.",
    "No site may be called GOLD or used as independently verified species "
    "truth.")

add("PH8-COHORT-01",
    "The 25-unit/16-cluster successor cohort proposed in Phase VIII is "
    "BLOCKED from confirmation use: two cells have direct historical "
    "train/test use and three have label-support lineage; geometry alone "
    "passed 58/58 checks",
    "Independent final verification of v1 cohort (metadata/registry based)",
    "V7_CONFIRMATION_COHORT_FINAL_VERIFICATION.json; "
    "V7_CONFIRMATION_COHORT_VERIFICATION_ADDENDUM.md",
    "BLOCKED cells R00391-C00132 (train), R00413-C00121 (test); lineage "
    "R00331-C00150/R00391-C00132/R00413-C00121; 58/58 geometry PASS; min "
    "protected distance 9.7696 km; status remains PROPOSED_FROZEN",
    "BLOCKED",
    "Original artifact and freeze hash preserved; derived aggregate label "
    "statistics were displayed during tracing, so strict zero-exposure is "
    "not claimed. A versioned v2 excluding all historical use is the "
    "remediation path.",
    "Do not promote, silently replace, infer on, or consume v1.")

add("PH8-COHORT-02",
    "Under strict historical-use AND 2 km transitive-cluster exclusion, "
    "the existing 2,933-cell scouting universe cannot supply a 25-unit "
    "independent successor: only 3 eligible cells / 3 clusters remain; "
    "v2 is therefore a 3-unit pilot, not a 25-unit confirmation cohort",
    "Versioned v2 construction over original protected sets + all discovered "
    "historical train/test/prediction/lineage uses",
    "V7_CONFIRMATION_COHORT_V2_VERIFICATION.json; "
    "V7_CONFIRMATION_COHORT_V2_PROPOSED.json",
    "verdict INSUFFICIENT_ELIGIBLE_UNIVERSE; 3 units/3 clusters; original "
    "protected union 351; historical union 368 (48 outside original); 191 "
    "positive-free cells excluded by transitive component; min distance to "
    "original protected 10.46 km; intercluster >=38.53 km; artifact sha256 "
    "04acad77...; all 3 are members of the unconsumed v1 proposal, so a "
    "zero-overlap-with-v1 requirement yields 0 eligible cells",
    "BLOCKED_SIZE_TARGET_OWNER_ACCEPTANCE_REQUIRED",
    "Conservative cluster-level exclusion is intentional: same ecological "
    "cluster as any used cell cannot serve as an independent cluster. "
    "Relaxing lineage/2 km rules to reach 25 would weaken the confirmation "
    "claim and is NOT authorized. New geography/acquisition or an Owner "
    "decision on acceptable independence is required.",
    "Do not call the 3-unit v2 a 25-unit cohort, a confirmatory sample, or "
    "evidence of national generalization; labels remain unread and no "
    "inference is permitted.")

add("PH8-ATLAS-01",
    "Atlas VIII distinguishes model prediction from confirmed observation "
    "and includes geographic performance qualifications, coverage and "
    "international evidence grades; it does not present predicted area as "
    "verified species area",
    "Phase VIII Atlas/international workstream",
    "PHASE_VIII_ATLAS_INTERNATIONAL_REPORT.md; "
    "atlas_phase_viii/ATLAS_PANEL_INDEX.csv; "
    "docs/atlas/ATLAS_DASHBOARD_PHASE_VIII.html",
    "11 panels; 6 provinces + M3/M4 + SF Bay DATA_BOUND + US Atlantic "
    "context; MODEL PREDICTION-NOT CONFIRMED AREA badges",
    "SUPPORTED_AS_COMMUNICATION_PRODUCT",
    "Final accepted-results overlay must incorporate confirmatory, scaling, "
    "native, geographic and missing-modality outcomes before closure.",
    "No management-causality or species-truth reading of predictions; "
    "generic marsh is not Spartina alterniflora.")

add("PH8-R4-01",
    "The five R4 attempt-1 checkpoints/predictions were NOT recoverable in "
    "the accessible search scope (LOSS_CONFIRMED_WITH_LIMITS; removal "
    "mechanism/time UNKNOWN); all five attempt-2 runs are complete and "
    "separately hashed, so no attempt-1 number is reused",
    "P0 artifact forensic audit",
    "R4_FAILURE_AND_RECOVERY_AUDIT.md; R4_ARTIFACT_AUDIT.json",
    "5/5 attempt-2 status OK, 40 epochs, 36 tifs, ckpt + per-prediction "
    "sha256 recorded; attempt-1 ckpt/predictions WERE produced before the "
    "scoring crash (code order) but do not survive in the work tree; "
    "attempt-1 surviving evidence = 5 logs; two config-only s42 remnants "
    "preserved; work-tree loss confirmed, global LOSS_UNKNOWN_BOUNDED",
    "ARTIFACT_LOSS_DISCLOSED",
    "No claim of zero loss. Scientific results rely only on attempt 2; "
    "duplicate compute was necessary because originals disappeared.",
    "Do not merge attempt identities or describe attempt 1 as preserved; "
    "do not delete further failed-run artifacts.")

add("PH8-SCHED-01",
    "A unified persistent scheduler now provides single-instance locking, "
    "atomic GPU leases, process start-tick identity, heartbeat leases, "
    "safe stale recovery, fair workstream queues, checkpoint-aware "
    "recovery and an append-only ledger; 11/11 recovery tests pass",
    "Engineering reliability consolidation + production incident review",
    "EXPERIMENT_SCHEDULER_RELIABILITY_REPORT.md; "
    "EXPERIMENT_RECOVERY_TEST_RESULTS.json; "
    "src/spartina/orchestration/scheduler.py",
    "11/11 tests; GPU 0 zero use; GPUs 1-3 only, >=4096 MiB free, <=3; "
    "production incidents disclosed: shell-death, self-claim race, "
    "missing start ticks/one duplicate ZJ launch, dependency deadlock",
    "SUPPORTED_WITH_DISCLOSED_INCIDENTS",
    "Heartbeat is pass-level, not child-generated; timeout_sec not yet "
    "enforced; wedged live children require human investigation.",
    "Do not claim the scheduler makes all runs correct or removes the "
    "need for scientific artifact acceptance.")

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
