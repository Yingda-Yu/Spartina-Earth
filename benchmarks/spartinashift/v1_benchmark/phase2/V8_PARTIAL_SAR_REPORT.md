# V8 PARTIAL-SAR REPORT

Generated: 2026-12-12T22:29:59.499310+00:00
Seeds complete: **5/5** [42, 17, 2026, 7, 123]; missing: [].

## Smoke gate

- s42: PASS=True items=36 cells=16 mask_checks=108 count_checks=1512 full_B_identity=True
- s17: PASS=True items=36 cells=16 mask_checks=108 count_checks=1512 full_B_identity=True
- s2026: PASS=True items=36 cells=16 mask_checks=108 count_checks=1512 full_B_identity=True
- s7: PASS=True items=36 cells=16 mask_checks=108 count_checks=1512 full_B_identity=True
- s123: PASS=True items=36 cells=16 mask_checks=108 count_checks=1512 full_B_identity=True

## Cross-seed pooled-IoU summary

Values are mean ± sample SD over completed seeds; per-seed values and exact paired tests are in `work/experiments_phase3/phase9_runs/V8_PAIRED_STATS.json`.

| condition | n | B | A | T1 | QA | QA coverage | R3 | QA−B mean Δ (wins/n) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FULL | 5 | 0.1830±0.0237 | 0.0488±0.0322 | 0.1443±0.1164 | 0.1830±0.0237 | 1.000 | 0.0844±0.0456 | +0.0000 (0/5) |
| SAR_MISSING | 5 | 0.0017±0.0024 | 0.0488±0.0322 | 0.0179±0.0177 | 0.0488±0.0322 | 1.000 | 0.0844±0.0456 | +0.0471 (5/5) |
| SAR_PARTIAL_25 | 5 | 0.0246±0.0126 | 0.0488±0.0322 | 0.0429±0.0392 | 0.0598±0.0177 | 1.000 | — | +0.0352 (5/5) |
| SAR_PARTIAL_50 | 5 | 0.0508±0.0228 | 0.0488±0.0322 | 0.0710±0.0656 | 0.0768±0.0179 | 1.000 | — | +0.0260 (4/5) |
| SAR_PARTIAL_75 | 5 | 0.1050±0.0318 | 0.0488±0.0322 | 0.1077±0.0940 | 0.1188±0.0288 | 1.000 | — | +0.0138 (2/5) |
| SAR_REG_SHIFT_1PX | 5 | 0.1828±0.0236 | 0.0488±0.0322 | 0.1420±0.1122 | 0.1828±0.0236 | 1.000 | — | +0.0000 (0/5) |
| SAR_REG_SHIFT_2PX | 5 | 0.1752±0.0218 | 0.0488±0.0322 | 0.1356±0.1080 | 0.0488±0.0322 | 1.000 | — | -0.1264 (0/5) |
| OPTICAL_BLOCK50 | 5 | 0.1340±0.0473 | 0.0268±0.0246 | 0.1551±0.1233 | 0.1259±0.0248 | 0.500 | — | -0.0080 (3/5) |

All partial-coverage rows below are **SYNTHETIC_PARTIAL_SAR_COVERAGE** (240 m deterministic spatial blocks), not observed outages. Optical input and the frozen label denominator are unchanged. Operational IoU counts abstentions as errors; coverage is served reference pixels.

| seed | condition | B fusion IoU | A optical IoU | T1 dropout IoU | QA IoU | QA coverage | R3 IoU |
|---:|---|---:|---:|---:|---:|---:|---:|
| 42 | FULL | 0.1786 | 0.0706 | 0.0468 | 0.1786 | 1.000 | 0.1037 |
| 42 | SAR_MISSING | 0.0000 | 0.0706 | 0.0283 | 0.0706 | 1.000 | 0.1037 |
| 42 | SAR_PARTIAL_25 | 0.0258 | 0.0706 | 0.0231 | 0.0798 | 1.000 | — |
| 42 | SAR_PARTIAL_50 | 0.0465 | 0.0706 | 0.0257 | 0.0889 | 1.000 | — |
| 42 | SAR_PARTIAL_75 | 0.1078 | 0.0706 | 0.0337 | 0.1383 | 1.000 | — |
| 42 | SAR_REG_SHIFT_1PX | 0.1759 | 0.0706 | 0.0486 | 0.1759 | 1.000 | — |
| 42 | SAR_REG_SHIFT_2PX | 0.1667 | 0.0706 | 0.0463 | 0.0706 | 1.000 | — |
| 42 | OPTICAL_BLOCK50 | 0.1967 | 0.0135 | 0.0563 | 0.1039 | 0.500 | — |
| 17 | FULL | 0.1601 | 0.0884 | 0.1754 | 0.1601 | 1.000 | 0.1111 |
| 17 | SAR_MISSING | 0.0014 | 0.0884 | 0.0011 | 0.0884 | 1.000 | 0.1111 |
| 17 | SAR_PARTIAL_25 | 0.0386 | 0.0884 | 0.0508 | 0.0764 | 1.000 | — |
| 17 | SAR_PARTIAL_50 | 0.0711 | 0.0884 | 0.0981 | 0.0893 | 1.000 | — |
| 17 | SAR_PARTIAL_75 | 0.1228 | 0.0884 | 0.1452 | 0.1204 | 1.000 | — |
| 17 | SAR_REG_SHIFT_1PX | 0.1616 | 0.0884 | 0.1752 | 0.1616 | 1.000 | — |
| 17 | SAR_REG_SHIFT_2PX | 0.1589 | 0.0884 | 0.1664 | 0.0884 | 1.000 | — |
| 17 | OPTICAL_BLOCK50 | 0.1015 | 0.0697 | 0.1780 | 0.1088 | 0.500 | — |
| 2026 | FULL | 0.1621 | 0.0299 | 0.0438 | 0.1621 | 1.000 | 0.0498 |
| 2026 | SAR_MISSING | 0.0059 | 0.0299 | 0.0100 | 0.0299 | 1.000 | 0.0498 |
| 2026 | SAR_PARTIAL_25 | 0.0207 | 0.0299 | 0.0200 | 0.0381 | 1.000 | — |
| 2026 | SAR_PARTIAL_50 | 0.0479 | 0.0299 | 0.0309 | 0.0529 | 1.000 | — |
| 2026 | SAR_PARTIAL_75 | 0.0908 | 0.0299 | 0.0410 | 0.0810 | 1.000 | — |
| 2026 | SAR_REG_SHIFT_1PX | 0.1613 | 0.0299 | 0.0437 | 0.1613 | 1.000 | — |
| 2026 | SAR_REG_SHIFT_2PX | 0.1536 | 0.0299 | 0.0430 | 0.0299 | 1.000 | — |
| 2026 | OPTICAL_BLOCK50 | 0.0827 | 0.0201 | 0.0358 | 0.1233 | 0.500 | — |
| 7 | FULL | 0.2006 | 0.0480 | 0.3269 | 0.2006 | 1.000 | 0.1334 |
| 7 | SAR_MISSING | 0.0000 | 0.0480 | 0.0437 | 0.0480 | 1.000 | 0.1334 |
| 7 | SAR_PARTIAL_25 | 0.0323 | 0.0480 | 0.1080 | 0.0514 | 1.000 | — |
| 7 | SAR_PARTIAL_50 | 0.0721 | 0.0480 | 0.1747 | 0.0620 | 1.000 | — |
| 7 | SAR_PARTIAL_75 | 0.1437 | 0.0480 | 0.2560 | 0.1010 | 1.000 | — |
| 7 | SAR_REG_SHIFT_1PX | 0.2031 | 0.0480 | 0.3168 | 0.2031 | 1.000 | — |
| 7 | SAR_REG_SHIFT_2PX | 0.1985 | 0.0480 | 0.3053 | 0.0480 | 1.000 | — |
| 7 | OPTICAL_BLOCK50 | 0.1680 | 0.0220 | 0.3455 | 0.1269 | 0.500 | — |
| 123 | FULL | 0.2138 | 0.0071 | 0.1286 | 0.2138 | 1.000 | 0.0242 |
| 123 | SAR_MISSING | 0.0015 | 0.0071 | 0.0063 | 0.0071 | 1.000 | 0.0242 |
| 123 | SAR_PARTIAL_25 | 0.0055 | 0.0071 | 0.0124 | 0.0532 | 1.000 | — |
| 123 | SAR_PARTIAL_50 | 0.0163 | 0.0071 | 0.0256 | 0.0907 | 1.000 | — |
| 123 | SAR_PARTIAL_75 | 0.0601 | 0.0071 | 0.0627 | 0.1532 | 1.000 | — |
| 123 | SAR_REG_SHIFT_1PX | 0.2120 | 0.0071 | 0.1257 | 0.2120 | 1.000 | — |
| 123 | SAR_REG_SHIFT_2PX | 0.1985 | 0.0071 | 0.1171 | 0.0071 | 1.000 | — |
| 123 | OPTICAL_BLOCK50 | 0.1210 | 0.0087 | 0.1600 | 0.1669 | 0.500 | — |

## Actual recovered temporal-offset strata (descriptive only)

No temporal offset was synthesized. Counts are products with both S1/S2 actual sensing timestamps; values average seed-level pooled IoU. Strata are observational and confounded, not a randomized temporal intervention.

| condition | stratum | n seed rows | B mean IoU | QA mean IoU |
|---|---|---:|---:|---:|
| FULL | LE2D | 5 | 0.2198 | 0.2198 |
| FULL | 3_4D | 5 | 0.1512 | 0.1512 |
| FULL | GE5D | 5 | 0.1220 | 0.1220 |
| SAR_MISSING | LE2D | 5 | 0.0015 | 0.0576 |
| SAR_MISSING | 3_4D | 5 | 0.0030 | 0.0533 |
| SAR_MISSING | GE5D | 5 | 0.0003 | 0.0316 |

## Reading rule

All five planned seeds are present, but n=5 still reaches only the exact two-sided sign/Wilcoxon floor p=0.0625; no superiority claim is licensed. Even with five seeds, these are paired exploratory observations and do not establish independent geographic confirmation. Full/missing numbers are consistency checks against V7/T1; partial and shift numbers are new synthetic stress evidence. See `V8_ROUTING_RESULTS.csv` for TP/FP/FN, served-only metrics, calibration, latency, every region and actual temporal strata.
