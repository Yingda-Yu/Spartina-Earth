# SPARTINASHIFT V2 EXPANDED BENCHMARK — READINESS REPORT

Phase III deliverable 16 (expanded benchmark readiness). Date:
2026-11-30. Honest status: what is READY, what is DATA_BOUND, what is
BLOCKED, with the exact instrument and gate for each blocked item.

## 1. Verdict

**READY_FOR_V2_DESIGN — NOT READY_FOR_V2_EXECUTION.** Every V2
engineering and method component is ready and validated on V1 data;
execution at the V2-declared scale (expanded positive support) is
bound on the Owner-approved pilot acquisition (manifest
PREPARED_NOT_SUBMITTED). Nothing in V2 requires new science to start;
it requires new data.

## 2. READY components (validated on V1 frozen data)

| Component | Status | Evidence |
|---|---|---|
| Data layer (frozen-bytes, 30 m analysis grid, label semantics) | READY | V1 freeze + Phase II audit + all Phase III harnesses run on it |
| Leakage-safe pooling | READY | 6-pool registry with cross-pool disjointness (`datasets/spartinaset/SPARTINASET_REGISTRY.csv`, `LEAKAGE_AUDIT.json`) |
| Multi-source supervision recipe | READY (validated) | L03 dual-head best everywhere; L05 confidence-weighting best external-reference transfer (`LABEL_LEARNING_RESULTS.csv`) |
| Loss recipe | READY (validated) | Tversky FN0.7/FP0.3 beats pw=500 on val AND holdout (`CLASS_IMBALANCE_RESULTS.csv`) |
| Scaling protocol | READY (pre-registered) | Fixed-holdout cohort design pre-registered in `DATASET_SCALING_ANALYSIS.md` §4 |
| Model selection rule | READY (measured requirement) | Select on spatially disjoint positive-cell holdouts, never in-pool val (val 0.123 vs holdout 0.008 at k=4) |
| GOLD annotation queue | READY | 15 PROMOTE sites with evidence packs + append-only workflow (`GOLD_ANNOTATION_WORKFLOW/`) |
| CM-SSM external-reference probe | READY | eval-only transfer probe role validated (L04/L05) |
| Pilot acquisition manifest (83 units, 498 products, ≈5.3 GB) | PREPARED_NOT_SUBMITTED | `datasets/spartinaset/SPARTINASET_ACQUISITION_MANIFEST.json`; within 100-unit/500-product/100-GB budget |

## 3. DATA_BOUND components (blocked pending pilot)

| Component | Bound | Gate |
|---|---|---|
| Scaling curve k = 10/20/50/100/200 | dev pool has 9 positive-bearing cells | Owner approval of pilot export → Stage A shortlist supplies cells |
| Cross-province V2 strata | current pool covers limited provinces | same |
| Label-disagreement robustness at scale (RQ-D full) | single-source probes unstable below ~30 positive cells | same |
| SpartinaFM re-evaluation gate | ≥30 independent positive cells required for identifiability (`SPARTINAFM_GAP_ANALYSIS_V3.md` §5) | same |

## 4. NOT_RUN / BLOCKED recorded (no fabrication)

- Landed pilot data + checksums: **BLOCKED** — Owner has not issued the
  export approval; manifest and storage budget are prepared and within
  declared limits.
- RQ-A cross-sensor alignment full matrix, RQ-B temporal stability:
  partially executable on V1 (co-located L8/S2 pairs exist); full
  version DATA_BOUND (see `REPRESENTATION_EXPERIMENTS_PHASE3.md`).
- Management-event ledger: 0 VERIFIED spatial events to date; policy
  bulletins recorded separately from treatment events
  (`docs/governance/MANAGEMENT_EVENTS_LEDGER_V1.csv` +
  `MANAGEMENT_INTERNATIONAL_REGISTRY.*`, Phase III).

## 5. V2 execution sequence (once pilot approval lands)

1. Submit the 83-unit export (resumable; ≤500 products, ≤100 GB).
2. Land + checksum products; extend the 6-pool registry to the new
   units (buffer-rule leakage audit reruns automatically).
3. Re-run scaling with the pre-registered fixed-holdout design
   (k = 5/10/20/50 on the expanded pool).
4. Re-train the V2 baseline matrix with the Tversky + dual-head
   recipes; freeze thresholds on disjoint positive-cell holdouts.
5. Re-open the SpartinaFM gap decision (V3 §5 gates).

PR #22 remains OPEN (not merged) throughout; Reserve remains sealed.
