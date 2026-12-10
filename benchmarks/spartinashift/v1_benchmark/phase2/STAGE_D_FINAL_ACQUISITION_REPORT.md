# Stage D FINAL acquisition report (A3 FINAL mode)

- generated: 2026-12-07T06:42:00.365207+00:00
- verdict: **QA_PASS**
- basis checksums: S2 plan `9c970c8aca44fea7feaa044d51f9816c2c7540964d7351c8916c063c29d1d6a8`; S1 ledger `95bcafcda98d80cf1282d95d50a2e2db1e193295598ea48e1bdf4d8ce841c466`; manifest `02f166d9763833671a15194d8fa21cace856f5f92bba818c7221810134e092c0`

## Scope reconciliation

- eligible scope: 813 products ({'sentinel1': 403, 'sentinel2': 410})
- landed: 813; unlanded: 0
- open export failures: 0
- cells in scope: 172; cells with all products landed: 172
- landed bytes: 10.45 GB
- Phase V cumulative: 1227 products, 15.53 GB

## Gates

- actual-mask 0.95 gate: 0 products below gate (min landed fraction 0.9675328637112415)
- embedded QA blocks (actual-mask/physical/server-identity) failures: 0
- component role failures: 0
- sha256/size failures: 0 (1626/1626 files OK)
- provenance failures: 0
- independent raster re-read (CRS/transform/grid): 1626/1626 OK, 0 failures

## Retry lineage (no product double-count)

- task records: 1223; states: {"COMPLETED": 1223}
- distinct products in store: 813
- products with multiple tasks (per-role/multi-scene, NOT duplicates): 410
- accepted products counted from landed manifests, one per product; task retries never inflate product counts.

## Drive cleanup reconciliation

- purged Drive transfer files: 177 (1.948 GB), counted as products: 0

## Honest rejections

- 11 manifest cells with zero eligible S2 slots (actual-mask 0.95 gate honestly rejects) are recorded in the Stage D manifest and STAGE_D_UNIT_RECONCILIATION.md; source rejections are classified in the task store errors history.
