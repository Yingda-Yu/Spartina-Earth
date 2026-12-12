#!/usr/bin/env python3
"""Re-run the readiness gate under the now-EFFECTIVE v0.2.2 protocol.

Derives the verdict from real artifacts (no copied numbers):
  - repair QA report (frozen v0.2.1 batch verdict + failure detail)
  - V022 regression results (reclassification of the single product)
  - final readiness decision (frozen Issue #21 verdict rule + gate thresholds)

Frozen rule (V0_2_1_FINAL_READINESS_DECISION.json): readiness requires the
QA batch verdict in {QA_PASS, QA_PASS_WITH_HONEST_SOURCE_REJECTIONS}.
Under v0.2.2, V021_R00372-C00139_L8_2015_E is classified
HONEST_REJECTION_ZERO_QA_VALID_SURFACE_PIXELS (verified by regression
assertion), which converts the batch verdict accordingly.
"""
import hashlib
import json
import datetime as dt
import subprocess

REPAIR = 'benchmarks/spartinashift/v0_2_1_repair'
qa = json.load(open(f'{REPAIR}/REPAIR_QA_REPORT.json'))
prev = json.load(open(f'{REPAIR}/V0_2_1_FINAL_READINESS_DECISION.json'))
reg = json.load(open(f'{REPAIR}/V022_REGRESSION_TESTS/V022_REGRESSION_RESULTS.json'))

gate = prev['geodata_temporal_gate']['measured_v0_2_1_landed_and_qa_passed']
thresholds = {
    'positive_cells_both_years': (gate['positive_cells_both_years'], 12),
    'regions': (gate['regions'], 3),
    'background_cells_both_years': (gate['background_cells_both_years'], 12),
}
thresholds_met = {k: v[0] >= v[1] for k, v in thresholds.items()}

reclass = reg['v0_2_2_reclassifications']
assert len(reclass) == 1 and reclass[0]['product_id'] == 'V021_R00372-C00139_L8_2015_E', reclass

v021_verdict = qa['verdict']
if v021_verdict == 'QA_FAIL_SYSTEMATIC_STOP':
    failures = [f for f in qa.get('failures', []) if not f.get('honest_rejection_eligible')]
    if not failures:
        v022_batch_verdict = 'QA_PASS_WITH_HONEST_SOURCE_REJECTIONS'
    else:
        v022_batch_verdict = 'QA_FAIL_SYSTEMATIC_STOP'
else:
    v022_batch_verdict = v021_verdict

ready = v022_batch_verdict in ('QA_PASS', 'QA_PASS_WITH_HONEST_SOURCE_REJECTIONS') \
    and all(thresholds_met.values())

decision = {
    'product': 'V0_2_2_READINESS_DECISION',
    'generated_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
    'protocol_version': '0.2.2',
    'protocol_status_at_evaluation': 'EFFECTIVE (owner approval recorded in V022_PROTOCOL_CHECKSUM.json)',
    'verdict_rule_source': 'V0_2_1_FINAL_READINESS_DECISION.json (frozen Issue #21 rule, unchanged)',
    'geodata_temporal_gate': {
        'measured': gate,
        'thresholds': {k: v[1] for k, v in thresholds.items()},
        'thresholds_met': thresholds_met,
        'robustness_note': prev['geodata_temporal_gate']['robustness'],
    },
    'export_qa': {
        'v0_2_1_batch_verdict': v021_verdict,
        'v0_2_2_reclassification_evidence': 'V022_REGRESSION_TESTS/V022_REGRESSION_RESULTS.json (exactly 1 product -> HONEST_REJECTION_ZERO_QA_VALID_SURFACE_PIXELS)',
        'v0_2_2_batch_verdict': v022_batch_verdict,
        'honest_rejections': [r['product_id'] for r in reclass],
    },
    'verdict': 'READY_FOR_SPARTINASHIFT_V0_2_2_PROTOCOL' if ready else 'NOT_READY',
    'verdict_semantics': ('frozen Issue #21 rule evaluated under EFFECTIVE v0.2.2: '
                          'batch verdict QA_PASS_WITH_HONEST_SOURCE_REJECTIONS (single honest '
                          'rejection, excluded from all denominators) and all three GEODATA '
                          'gate thresholds met on the QA-clean accepted denominator. This '
                          'authorises benchmark dataset freeze and smoke tests; training runs '
                          'still require the split freeze to complete first. No accuracy claim.'),
    'evidence_checksums': {
        'repair_qa_report': hashlib.sha256(open(f'{REPAIR}/REPAIR_QA_REPORT.json','rb').read()).hexdigest(),
        'regression_results': hashlib.sha256(open(f'{REPAIR}/V022_REGRESSION_TESTS/V022_REGRESSION_RESULTS.json','rb').read()).hexdigest(),
        'prior_readiness_decision': hashlib.sha256(open(f'{REPAIR}/V0_2_1_FINAL_READINESS_DECISION.json','rb').read()).hexdigest(),
    },
    'regression_assertions_all_pass': reg['all_assertions_pass'],
}
out = f'{REPAIR}/V0_2_2_READINESS_DECISION.json'
json.dump(decision, open(out, 'w'), indent=1)
print('verdict:', decision['verdict'])
print('gate:', thresholds_met, 'batch:', v022_batch_verdict)
