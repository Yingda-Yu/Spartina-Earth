# STAGE D UNIT & PRODUCT RECONCILIATION (Phase V A2/A3, 2026-12-06)

Frozen batch: `datasets/spartinaset/STAGE_D_ACQUISITION_MANIFEST.json`
(checksum `02f166d9…`, 183 units). Frozen selection:
`STAGE_D_S2_ACQUISITION_PLAN.json` (`9c970c8a…`) + `STAGE_D_S1_PAIRING_LEDGER.json`
(`95bcafcda…`). Export scope: 813 products / 1,223 GEE tasks / 172 units.

## 1. 183 frozen units → 172 submitted units: the 11 unsubmitted cells

The A1 freeze guarantees *acquisition eligibility* (positive support,
isolation, geometry); the A2 selection then applies the v0.2
**actual-observed-mask gate (≥ 0.95 in-W10-cell)** per candidate datatake
over the 2020 autumn tertiles (doy 260–320). 11 cells produced **zero
eligible S2 slots** in all three tertiles — they were submitted with zero
products. Per-cell reasons from the frozen plan (per tertile: status, and
number of candidates actually evaluated live on the locked export grid):

| cell | province | EARLY | MID | LATE | cause |
|---|---|---|---|---|---|
| CNA10K-R00341-C00159 | Shanghai | NO_ELIGIBLE (2 cands) | NO_ELIGIBLE (5) | NO_ELIGIBLE (5) | persistent cloud/edge < 0.95 |
| CNA10K-R00318-C00159 | Zhejiang | NO_ELIGIBLE (1) | NO_ELIGIBLE (2) | NO_ELIGIBLE (3) | persistent cloud/edge |
| CNA10K-R00318-C00160 | Zhejiang | NO_ELIGIBLE (1) | NO_ELIGIBLE (2) | NO_ELIGIBLE (3) | persistent cloud/edge |
| CNA10K-R00318-C00158 | Zhejiang | NO_ELIGIBLE (1) | NO_ELIGIBLE (2) | NO_ELIGIBLE (3) | persistent cloud/edge |
| CNA10K-R00290-C00147 | Fujian | NO_ELIGIBLE (2) | NO_ELIGIBLE (2) | NO_ELIGIBLE (6) | persistent cloud/edge |
| CNA10K-R00407-C00127 | Jiangsu | NO_ELIGIBLE (5) | NO_ELIGIBLE (5) | NO_ELIGIBLE (7) | persistent cloud/edge |
| CNA10K-R00264-C00135 | Fujian | NO_SCENE (0) | NO_SCENE (0) | NO_SCENE (0) | zero census scenes, autumn 2020 |
| CNA10K-R00326-C00161 | Zhejiang | NO_SCENE (0) | NO_ELIGIBLE (1) | NO_ELIGIBLE (3) | no early scenes + cloud |
| CNA10K-R00306-C00155 | Zhejiang | NO_ELIGIBLE (3) | NO_ELIGIBLE (1) | NO_ELIGIBLE (3) | persistent cloud/edge |
| CNA10K-R00320-C00162 | Zhejiang | NO_SCENE (0) | NO_ELIGIBLE (1) | NO_ELIGIBLE (3) | no early scenes + cloud |
| CNA10K-R00227-C00072 | Shandong | NO_ELIGIBLE (1) | NO_ELIGIBLE (2) | NO_ELIGIBLE (7) | persistent cloud/edge |

Every rejection is an **honest gate outcome**, not an export failure:
candidates were evaluated live and measured < 0.95 in-cell actual observed
coverage (mostly S2 MGRS tile edge / cloud cover on these cells), or no
scene existed in the census for a tertile. Thresholds were never widened.
The 11 cells keep their manifest rows and dev/eval roles; their label
supports can still be built from public label sources (Registry V3) even
without 2020 EO products — they are flagged `no_2020_eo_landed` at A4.

## 2. 947 planned (central estimate) → 813 submitted: the arithmetic

The 947 figure was the A1 **planning central estimate** = 183 units ×
pilot83 landed empirical rate 5.17 products/cell (414/80), explicitly
labeled an estimate in the manifest budget block. The submitted 813 is the
post-selection actual:

```
S2: 183 cells × 3 tertiles        = 549 slots
    − 97 NO_ELIGIBLE_EVENT_ACTUAL_MASK  (live gate rejections)
    − 42 NO_SCENE                       (no autumn-2020 scene)
    = 410 eligible S2 slots
S1: 410 eligible events
    − 4 sensitivity-tier only (no ≤7 d primary pair)
    − 3 modality slot unavailable
    = 403 paired S1 products
Total = 410 + 403 = 813 products (1,223 GEE tasks:
        410×2 S2 + 403×1 S1)
```

The realized rate is 813/172 = 4.73 products/cell vs pilot83's 5.17 —
the gap is exactly the selection-time gate rejections above (concentrated
in cloudy eastern cells), not a campaign shortfall. Estimated volume
813 × 13.19 MB ≈ 10.7 GB is an estimate; **actual landed bytes are
reported by the acceptance QA at FINAL**.

## 3. Status accounting convention (Owner-required fields)

Per-campaign product states (export progress JSON, task store, QA):

- **submitted products** — rows handed to the GEE scheduler (all 813; the
  scheduler submits per-component tasks, 1,223 total);
- **landed products** — manifest written with landed_files
  (`state == LANDED`);
- **QA accepted products** — LANDED and passing A3 dimensions
  (qa_gate_pass in the acceptance run);
- **rejected products** — plan-eligible slots whose landed bytes failed
  the gate at landing (evidence rasters retained on disk; independently
  re-verified at A3) — currently 0;
- **pending products** — SELECTED (queued) + SUBMITTED + RUNNING;
- **failed products** — EXPORT_FAILED or open failures — currently 0;
- **landed GB** — actual bytes from landed manifests (cumulative with
  pilot83's 5.46 GB under the 100 GB cap).

Progress percentages are quoted against the 813-product submitted scope.
