# V7 confirmation cohort v2 — protocol addendum (2026-12-10)

## v1 is BLOCKED and preserved

`V7_CONFIRMATION_COHORT_PROPOSED.json` and
`V7_INDEPENDENT_CONFIRMATION_COHORT_PROTOCOL.md` were not edited. Their
SHA-256 values remain
`2c2e22b8af331c4447e82d5f86ab69cb6a7a9e93059ea0886a5d56000fc38c5d` and
`7fd02537e322e4105be72f916bf9b7b65032b578670f64f3c52d81d277682e35`.
The v1 final verdict remains **FAIL / BLOCKING_ACCEPTANCE_FAILURE**:
`CNA10K-R00391-C00132` had legacy training use,
`CNA10K-R00413-C00121` legacy test use, and
`CNA10K-R00331-C00150`, `CNA10K-R00391-C00132`,
`CNA10K-R00413-C00121` have label-support lineage.
`CNA10K-R00331-C00149` is the separately resolved V1 generic fallback role.
v1 was not promoted or consumed.

## v2 construction and exclusions

Generator:
`scripts/benchmarks/spartinashift/build_phase8_confirmation_cohort_v2.py`.
New RNG seed **20261210**, separating the v2 selection stream from v1's
20261209. The universe remains the 2,933-cell scouting registry with V2
polygon geometry, 2 km EPSG:3857 coupling and at most two selected units per
recomputed ecological-site cluster. Tertile variables are recorded scouting
metadata only.

The original protected union contains 351 IDs: dev 227, consumed stage-D eval
26, holdout 16 + val 1, Reserve 24 (IDs only), GOLD 30/promoted 15, legacy
P1/P2/P3 and A1-removed cells. v2 additionally scans legacy silver splits and
all result JSONs, V1/V2/v0.2/v0.2.1 roles and lineage, pilot19 label-support
identity rows, all Phase III–VIII run/result/progress JSONs, phase2 result
tables and the remaining benchmark result/prediction/QA manifests. The
artifact records every contributing source path and SHA-256, and distinguishes
`DIRECT_USE` from `LINEAGE_ONLY`; both are excluded.

The historical union is 368 IDs, of which **48** are outside the original
protected union. Category counts below are non-base IDs and overlap across
categories, so they must not be summed:

| category | IDs outside original protected |
|---|---:|
| legacy silver split/protocol/results (each) | 14 |
| other benchmark results | 14 |
| other benchmark lineage | 34 |
| phase2 result/cohort tables | 9 |
| pilot19 label-support lineage | 16 |
| v0.2 panel/support lineage | 38 |
| v0.2.1 repair lineage | 10 |
| V1 EO-readability lineage | 9 |
| V1 observation-registry lineage | 9 |
| v1 blocked model use / label lineage / resolved fallback | 2 / 3 / 1 |
| Phase III–VIII JSON and consumed-result additions | 0 |

Over the 196 positive, non-base scouted cells, transitive 2 km component
propagation excludes **191** cells; **2** additional component-clean cells
fail the original >2 km protected-polygon distance gate, leaving **3 eligible
cells / 3 clusters**. Reserve/GOLD/A1 receive ID and distance protection but
are not treated as model-use propagation seeds. Used dev/eval/holdout cells
and all historical DIRECT_USE/LINEAGE IDs are propagation seeds over the
positive-free graph, with protected cells retained as possible graph bridges.

## Result: INSUFFICIENT_ELIGIBLE_UNIVERSE

The maximum defensible output under the cap is **3 units / 3 clusters**, not
25/15; no exclusion or distance was relaxed. All three are Guangdong
singleton clusters:

- `CNA10K-R00217-C00054`
- `CNA10K-R00220-C00058`
- `CNA10K-R00236-C00089`

Actual minimum selected-to-original-protected polygon distance is
**10.457631 km** (`R00220-C00058` vs `R00218-C00057`); minimum to recorded
historical non-base cells is **33.085497 km**; minimum intercluster polygon
distance is **38.528230 km**. The v1-style 9.7 km floor was not assumed.
Composition is Guangdong 3 / SOUTH_CHINA_SEA 3, with maximum pairwise
centroid great-circle distance 395.179 km. Metadata-only tertile cuts are
0.0213 / 0.0303 km², distribution Q1/Q2/Q3 = 1/1/1.

All three were also in the **unconsumed v1 proposal**. Thus v2 removes the
blocked/used clusters but does not provide cells outside the v1 proposal
itself. If “previously unused spatial clusters” is interpreted as requiring
zero overlap with the v1 PROPOSAL, the strictly-new eligible population is
**0**, and Owner must decide whether these unconsumed, non-blocked singleton
clusters are acceptable.

## Status and limits

Artifact status is **`PROPOSED_FROZEN_V2`**, not approved, not
`FROZEN_CONFIRMATORY`, not consumable. Owner acceptance is still required
before acquisition, label derivation, model selection or any gated use.
EO acquisition readiness remains unverified. P6 membership requires future
pretraining-pool removal; it is not evidence of pretraining use.

No cohort label raster/array, Reserve label or consumed-26 label was opened;
no inference or GPU work was performed. CSV parsing for historical lineage
was restricted to identity columns. Negative historical-use findings remain
bounded by repository artifacts and static inspection; unlogged manual access
or external copies cannot be excluded.

Machine-readable details:
`V7_CONFIRMATION_COHORT_V2_PROPOSED.json` and
`V7_CONFIRMATION_COHORT_V2_VERIFICATION.json` (25 high-level assertions:
22 PASS, 2 target FAIL, 1 BLOCKED for v1-proposal overlap; separate
independent geometry/checksum/tertile recheck passed).
