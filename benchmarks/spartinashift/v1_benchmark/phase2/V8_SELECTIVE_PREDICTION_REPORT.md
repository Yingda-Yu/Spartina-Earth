# V8 SELECTIVE PREDICTION REPORT

Generated: 2026-12-12T22:24:23.037958+00:00 · seeds [42, 17, 2026, 7, 123].

## Operational coverage and abstention

`QA_GATE` abstains only for external optical QA failure; it does not use label confidence. `ABSTAIN_ALL` is the zero-coverage control. Operational IoU includes abstained positives as FN. Conditional served-only IoU is available in the CSV but must not be quoted as whole-region performance.

| seed | condition | policy | pixel coverage | item any/full | operational IoU | conditional IoU | abstained pos |
|---:|---|---|---:|---:|---:|---:|---:|
| 42 | FULL | QA_GATE | 1.000 | 1.00/1.00 | 0.1786 | 0.1786 | 0 |
| 42 | FULL | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | SAR_MISSING | QA_GATE | 1.000 | 1.00/1.00 | 0.0706 | 0.0706 | 0 |
| 42 | SAR_MISSING | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | SAR_PARTIAL_25 | QA_GATE | 1.000 | 1.00/1.00 | 0.0798 | 0.0798 | 0 |
| 42 | SAR_PARTIAL_25 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | SAR_PARTIAL_50 | QA_GATE | 1.000 | 1.00/1.00 | 0.0889 | 0.0889 | 0 |
| 42 | SAR_PARTIAL_50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | SAR_PARTIAL_75 | QA_GATE | 1.000 | 1.00/1.00 | 0.1383 | 0.1383 | 0 |
| 42 | SAR_PARTIAL_75 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | SAR_REG_SHIFT_2PX | QA_GATE | 1.000 | 1.00/1.00 | 0.0706 | 0.0706 | 0 |
| 42 | SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 42 | OPTICAL_BLOCK50 | QA_GATE | 0.500 | 1.00/0.00 | 0.1039 | 0.1934 | 25002 |
| 42 | OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | FULL | QA_GATE | 1.000 | 1.00/1.00 | 0.1601 | 0.1601 | 0 |
| 17 | FULL | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | SAR_MISSING | QA_GATE | 1.000 | 1.00/1.00 | 0.0884 | 0.0884 | 0 |
| 17 | SAR_MISSING | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | SAR_PARTIAL_25 | QA_GATE | 1.000 | 1.00/1.00 | 0.0764 | 0.0764 | 0 |
| 17 | SAR_PARTIAL_25 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | SAR_PARTIAL_50 | QA_GATE | 1.000 | 1.00/1.00 | 0.0893 | 0.0893 | 0 |
| 17 | SAR_PARTIAL_50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | SAR_PARTIAL_75 | QA_GATE | 1.000 | 1.00/1.00 | 0.1204 | 0.1204 | 0 |
| 17 | SAR_PARTIAL_75 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | SAR_REG_SHIFT_2PX | QA_GATE | 1.000 | 1.00/1.00 | 0.0884 | 0.0884 | 0 |
| 17 | SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 17 | OPTICAL_BLOCK50 | QA_GATE | 0.500 | 1.00/0.00 | 0.1088 | 0.1347 | 25002 |
| 17 | OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | FULL | QA_GATE | 1.000 | 1.00/1.00 | 0.1621 | 0.1621 | 0 |
| 2026 | FULL | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | SAR_MISSING | QA_GATE | 1.000 | 1.00/1.00 | 0.0299 | 0.0299 | 0 |
| 2026 | SAR_MISSING | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | SAR_PARTIAL_25 | QA_GATE | 1.000 | 1.00/1.00 | 0.0381 | 0.0381 | 0 |
| 2026 | SAR_PARTIAL_25 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | SAR_PARTIAL_50 | QA_GATE | 1.000 | 1.00/1.00 | 0.0529 | 0.0529 | 0 |
| 2026 | SAR_PARTIAL_50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | SAR_PARTIAL_75 | QA_GATE | 1.000 | 1.00/1.00 | 0.0810 | 0.0810 | 0 |
| 2026 | SAR_PARTIAL_75 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | SAR_REG_SHIFT_2PX | QA_GATE | 1.000 | 1.00/1.00 | 0.0299 | 0.0299 | 0 |
| 2026 | SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 2026 | OPTICAL_BLOCK50 | QA_GATE | 0.500 | 1.00/0.00 | 0.1233 | 0.1527 | 25002 |
| 2026 | OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | FULL | QA_GATE | 1.000 | 1.00/1.00 | 0.2006 | 0.2006 | 0 |
| 7 | FULL | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | SAR_MISSING | QA_GATE | 1.000 | 1.00/1.00 | 0.0480 | 0.0480 | 0 |
| 7 | SAR_MISSING | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | SAR_PARTIAL_25 | QA_GATE | 1.000 | 1.00/1.00 | 0.0514 | 0.0514 | 0 |
| 7 | SAR_PARTIAL_25 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | SAR_PARTIAL_50 | QA_GATE | 1.000 | 1.00/1.00 | 0.0620 | 0.0620 | 0 |
| 7 | SAR_PARTIAL_50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | SAR_PARTIAL_75 | QA_GATE | 1.000 | 1.00/1.00 | 0.1010 | 0.1010 | 0 |
| 7 | SAR_PARTIAL_75 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | SAR_REG_SHIFT_2PX | QA_GATE | 1.000 | 1.00/1.00 | 0.0480 | 0.0480 | 0 |
| 7 | SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 7 | OPTICAL_BLOCK50 | QA_GATE | 0.500 | 1.00/0.00 | 0.1269 | 0.2071 | 25002 |
| 7 | OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | FULL | QA_GATE | 1.000 | 1.00/1.00 | 0.2138 | 0.2138 | 0 |
| 123 | FULL | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | SAR_MISSING | QA_GATE | 1.000 | 1.00/1.00 | 0.0071 | 0.0071 | 0 |
| 123 | SAR_MISSING | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | SAR_PARTIAL_25 | QA_GATE | 1.000 | 1.00/1.00 | 0.0532 | 0.0532 | 0 |
| 123 | SAR_PARTIAL_25 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | SAR_PARTIAL_50 | QA_GATE | 1.000 | 1.00/1.00 | 0.0907 | 0.0907 | 0 |
| 123 | SAR_PARTIAL_50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | SAR_PARTIAL_75 | QA_GATE | 1.000 | 1.00/1.00 | 0.1532 | 0.1532 | 0 |
| 123 | SAR_PARTIAL_75 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | SAR_REG_SHIFT_2PX | QA_GATE | 1.000 | 1.00/1.00 | 0.0071 | 0.0071 | 0 |
| 123 | SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |
| 123 | OPTICAL_BLOCK50 | QA_GATE | 0.500 | 1.00/0.00 | 0.1669 | 0.2373 | 25002 |
| 123 | OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.000 | 0.00/0.00 | 0.0000 | NA | 51109 |

## Regional QA rows (ALL temporal strata)

| seed | condition | region | policy | n items | coverage | IoU | FN | abstained pos |
|---:|---|---|---|---:|---:|---:|---:|---:|
| 42 | FULL | Bohai_Sea | QA | 3 | 1.000 | 0.2158 | 2135 | 0 |
| 42 | FULL | East_China_Sea | QA | 6 | 1.000 | 0.3669 | 3253 | 0 |
| 42 | FULL | Jiangsu | QA | 6 | 1.000 | 0.0280 | 2738 | 0 |
| 42 | FULL | South_China_Sea | QA | 12 | 1.000 | 0.1131 | 1237 | 0 |
| 42 | FULL | Yellow_Sea | QA | 8 | 1.000 | 0.1730 | 31472 | 0 |
| 42 | FULL | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 42 | OPTICAL_BLOCK50 | Bohai_Sea | QA | 3 | 0.500 | 0.0960 | 2473 | 1313 |
| 42 | OPTICAL_BLOCK50 | East_China_Sea | QA | 6 | 0.500 | 0.2088 | 4162 | 2633 |
| 42 | OPTICAL_BLOCK50 | Jiangsu | QA | 6 | 0.500 | 0.0392 | 2698 | 1445 |
| 42 | OPTICAL_BLOCK50 | South_China_Sea | QA | 12 | 0.500 | 0.0564 | 1372 | 778 |
| 42 | OPTICAL_BLOCK50 | Yellow_Sea | QA | 8 | 0.500 | 0.1003 | 34353 | 18525 |
| 42 | OPTICAL_BLOCK50 | Zhejiang | QA | 1 | 0.502 | 0.0000 | 434 | 308 |
| 42 | SAR_MISSING | Bohai_Sea | QA | 3 | 1.000 | 0.0841 | 2423 | 0 |
| 42 | SAR_MISSING | East_China_Sea | QA | 6 | 1.000 | 0.1065 | 3713 | 0 |
| 42 | SAR_MISSING | Jiangsu | QA | 6 | 1.000 | 0.1306 | 2104 | 0 |
| 42 | SAR_MISSING | South_China_Sea | QA | 12 | 1.000 | 0.1850 | 854 | 0 |
| 42 | SAR_MISSING | Yellow_Sea | QA | 8 | 1.000 | 0.0426 | 36276 | 0 |
| 42 | SAR_MISSING | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 42 | SAR_PARTIAL_50 | Bohai_Sea | QA | 3 | 1.000 | 0.1618 | 2209 | 0 |
| 42 | SAR_PARTIAL_50 | East_China_Sea | QA | 6 | 1.000 | 0.1542 | 3711 | 0 |
| 42 | SAR_PARTIAL_50 | Jiangsu | QA | 6 | 1.000 | 0.0945 | 2426 | 0 |
| 42 | SAR_PARTIAL_50 | South_China_Sea | QA | 12 | 1.000 | 0.1508 | 1095 | 0 |
| 42 | SAR_PARTIAL_50 | Yellow_Sea | QA | 8 | 1.000 | 0.0639 | 35528 | 0 |
| 42 | SAR_PARTIAL_50 | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 17 | FULL | Bohai_Sea | QA | 3 | 1.000 | 0.2743 | 758 | 0 |
| 17 | FULL | East_China_Sea | QA | 6 | 1.000 | 0.1707 | 1558 | 0 |
| 17 | FULL | Jiangsu | QA | 6 | 1.000 | 0.0381 | 1767 | 0 |
| 17 | FULL | South_China_Sea | QA | 12 | 1.000 | 0.0343 | 531 | 0 |
| 17 | FULL | Yellow_Sea | QA | 8 | 1.000 | 0.2579 | 22212 | 0 |
| 17 | FULL | Zhejiang | QA | 1 | 1.000 | 0.0116 | 423 | 0 |
| 17 | OPTICAL_BLOCK50 | Bohai_Sea | QA | 3 | 0.500 | 0.1659 | 1828 | 1313 |
| 17 | OPTICAL_BLOCK50 | East_China_Sea | QA | 6 | 0.500 | 0.0907 | 3426 | 2633 |
| 17 | OPTICAL_BLOCK50 | Jiangsu | QA | 6 | 0.500 | 0.0285 | 2195 | 1445 |
| 17 | OPTICAL_BLOCK50 | South_China_Sea | QA | 12 | 0.500 | 0.0218 | 982 | 778 |
| 17 | OPTICAL_BLOCK50 | Yellow_Sea | QA | 8 | 0.500 | 0.1819 | 28148 | 18525 |
| 17 | OPTICAL_BLOCK50 | Zhejiang | QA | 1 | 0.502 | 0.0112 | 421 | 308 |
| 17 | SAR_MISSING | Bohai_Sea | QA | 3 | 1.000 | 0.0406 | 1862 | 0 |
| 17 | SAR_MISSING | East_China_Sea | QA | 6 | 1.000 | 0.1185 | 1342 | 0 |
| 17 | SAR_MISSING | Jiangsu | QA | 6 | 1.000 | 0.0325 | 1828 | 0 |
| 17 | SAR_MISSING | South_China_Sea | QA | 12 | 1.000 | 0.0265 | 537 | 0 |
| 17 | SAR_MISSING | Yellow_Sea | QA | 8 | 1.000 | 0.1406 | 27271 | 0 |
| 17 | SAR_MISSING | Zhejiang | QA | 1 | 1.000 | 0.0015 | 433 | 0 |
| 17 | SAR_PARTIAL_50 | Bohai_Sea | QA | 3 | 1.000 | 0.1053 | 1100 | 0 |
| 17 | SAR_PARTIAL_50 | East_China_Sea | QA | 6 | 1.000 | 0.0982 | 1581 | 0 |
| 17 | SAR_PARTIAL_50 | Jiangsu | QA | 6 | 1.000 | 0.0231 | 2027 | 0 |
| 17 | SAR_PARTIAL_50 | South_China_Sea | QA | 12 | 1.000 | 0.0249 | 515 | 0 |
| 17 | SAR_PARTIAL_50 | Yellow_Sea | QA | 8 | 1.000 | 0.1424 | 26423 | 0 |
| 17 | SAR_PARTIAL_50 | Zhejiang | QA | 1 | 1.000 | 0.0082 | 426 | 0 |
| 2026 | FULL | Bohai_Sea | QA | 3 | 1.000 | 0.1335 | 1852 | 0 |
| 2026 | FULL | East_China_Sea | QA | 6 | 1.000 | 0.1829 | 820 | 0 |
| 2026 | FULL | Jiangsu | QA | 6 | 1.000 | 0.0459 | 2033 | 0 |
| 2026 | FULL | South_China_Sea | QA | 12 | 1.000 | 0.0338 | 531 | 0 |
| 2026 | FULL | Yellow_Sea | QA | 8 | 1.000 | 0.2549 | 22704 | 0 |
| 2026 | FULL | Zhejiang | QA | 1 | 1.000 | 0.0069 | 422 | 0 |
| 2026 | OPTICAL_BLOCK50 | Bohai_Sea | QA | 3 | 0.500 | 0.1125 | 2099 | 1313 |
| 2026 | OPTICAL_BLOCK50 | East_China_Sea | QA | 6 | 0.500 | 0.0961 | 3175 | 2633 |
| 2026 | OPTICAL_BLOCK50 | Jiangsu | QA | 6 | 0.500 | 0.0358 | 2165 | 1445 |
| 2026 | OPTICAL_BLOCK50 | South_China_Sea | QA | 12 | 0.500 | 0.0210 | 987 | 778 |
| 2026 | OPTICAL_BLOCK50 | Yellow_Sea | QA | 8 | 0.500 | 0.2110 | 26271 | 18525 |
| 2026 | OPTICAL_BLOCK50 | Zhejiang | QA | 1 | 0.502 | 0.0095 | 417 | 308 |
| 2026 | SAR_MISSING | Bohai_Sea | QA | 3 | 1.000 | 0.0464 | 1749 | 0 |
| 2026 | SAR_MISSING | East_China_Sea | QA | 6 | 1.000 | 0.1030 | 262 | 0 |
| 2026 | SAR_MISSING | Jiangsu | QA | 6 | 1.000 | 0.0029 | 2547 | 0 |
| 2026 | SAR_MISSING | South_China_Sea | QA | 12 | 1.000 | 0.0324 | 752 | 0 |
| 2026 | SAR_MISSING | Yellow_Sea | QA | 8 | 1.000 | 0.0273 | 29248 | 0 |
| 2026 | SAR_MISSING | Zhejiang | QA | 1 | 1.000 | 0.0017 | 431 | 0 |
| 2026 | SAR_PARTIAL_50 | Bohai_Sea | QA | 3 | 1.000 | 0.0745 | 1683 | 0 |
| 2026 | SAR_PARTIAL_50 | East_China_Sea | QA | 6 | 1.000 | 0.1255 | 427 | 0 |
| 2026 | SAR_PARTIAL_50 | Jiangsu | QA | 6 | 1.000 | 0.0067 | 2420 | 0 |
| 2026 | SAR_PARTIAL_50 | South_China_Sea | QA | 12 | 1.000 | 0.0303 | 668 | 0 |
| 2026 | SAR_PARTIAL_50 | Yellow_Sea | QA | 8 | 1.000 | 0.0565 | 27123 | 0 |
| 2026 | SAR_PARTIAL_50 | Zhejiang | QA | 1 | 1.000 | 0.0033 | 428 | 0 |
| 7 | FULL | Bohai_Sea | QA | 3 | 1.000 | 0.2839 | 1939 | 0 |
| 7 | FULL | East_China_Sea | QA | 6 | 1.000 | 0.3592 | 2476 | 0 |
| 7 | FULL | Jiangsu | QA | 6 | 1.000 | 0.0201 | 2714 | 0 |
| 7 | FULL | South_China_Sea | QA | 12 | 1.000 | 0.0791 | 1169 | 0 |
| 7 | FULL | Yellow_Sea | QA | 8 | 1.000 | 0.2114 | 28419 | 0 |
| 7 | FULL | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 7 | OPTICAL_BLOCK50 | Bohai_Sea | QA | 3 | 0.500 | 0.1291 | 2380 | 1313 |
| 7 | OPTICAL_BLOCK50 | East_China_Sea | QA | 6 | 0.500 | 0.1985 | 3840 | 2633 |
| 7 | OPTICAL_BLOCK50 | Jiangsu | QA | 6 | 0.500 | 0.0306 | 2676 | 1445 |
| 7 | OPTICAL_BLOCK50 | South_China_Sea | QA | 12 | 0.500 | 0.0404 | 1327 | 778 |
| 7 | OPTICAL_BLOCK50 | Yellow_Sea | QA | 8 | 0.500 | 0.1373 | 32255 | 18525 |
| 7 | OPTICAL_BLOCK50 | Zhejiang | QA | 1 | 0.502 | 0.0000 | 434 | 308 |
| 7 | SAR_MISSING | Bohai_Sea | QA | 3 | 1.000 | 0.0096 | 2025 | 0 |
| 7 | SAR_MISSING | East_China_Sea | QA | 6 | 1.000 | 0.0617 | 827 | 0 |
| 7 | SAR_MISSING | Jiangsu | QA | 6 | 1.000 | 0.0006 | 2840 | 0 |
| 7 | SAR_MISSING | South_China_Sea | QA | 12 | 1.000 | 0.0086 | 1020 | 0 |
| 7 | SAR_MISSING | Yellow_Sea | QA | 8 | 1.000 | 0.1327 | 27567 | 0 |
| 7 | SAR_MISSING | Zhejiang | QA | 1 | 1.000 | 0.0182 | 389 | 0 |
| 7 | SAR_PARTIAL_50 | Bohai_Sea | QA | 3 | 1.000 | 0.0164 | 2105 | 0 |
| 7 | SAR_PARTIAL_50 | East_China_Sea | QA | 6 | 1.000 | 0.0870 | 1709 | 0 |
| 7 | SAR_PARTIAL_50 | Jiangsu | QA | 6 | 1.000 | 0.0021 | 2806 | 0 |
| 7 | SAR_PARTIAL_50 | South_China_Sea | QA | 12 | 1.000 | 0.0128 | 1122 | 0 |
| 7 | SAR_PARTIAL_50 | Yellow_Sea | QA | 8 | 1.000 | 0.1290 | 30221 | 0 |
| 7 | SAR_PARTIAL_50 | Zhejiang | QA | 1 | 1.000 | 0.0114 | 417 | 0 |
| 123 | FULL | Bohai_Sea | QA | 3 | 1.000 | 0.2271 | 1899 | 0 |
| 123 | FULL | East_China_Sea | QA | 6 | 1.000 | 0.2723 | 1286 | 0 |
| 123 | FULL | Jiangsu | QA | 6 | 1.000 | 0.0026 | 2850 | 0 |
| 123 | FULL | South_China_Sea | QA | 12 | 1.000 | 0.0268 | 1084 | 0 |
| 123 | FULL | Yellow_Sea | QA | 8 | 1.000 | 0.2981 | 24110 | 0 |
| 123 | FULL | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 123 | OPTICAL_BLOCK50 | Bohai_Sea | QA | 3 | 0.500 | 0.1400 | 2277 | 1313 |
| 123 | OPTICAL_BLOCK50 | East_China_Sea | QA | 6 | 0.500 | 0.1465 | 3214 | 2633 |
| 123 | OPTICAL_BLOCK50 | Jiangsu | QA | 6 | 0.500 | 0.0159 | 2720 | 1445 |
| 123 | OPTICAL_BLOCK50 | South_China_Sea | QA | 12 | 0.500 | 0.0171 | 1296 | 778 |
| 123 | OPTICAL_BLOCK50 | Yellow_Sea | QA | 8 | 0.500 | 0.2430 | 27109 | 18525 |
| 123 | OPTICAL_BLOCK50 | Zhejiang | QA | 1 | 0.502 | 0.0000 | 434 | 308 |
| 123 | SAR_MISSING | Bohai_Sea | QA | 3 | 1.000 | 0.0004 | 2739 | 0 |
| 123 | SAR_MISSING | East_China_Sea | QA | 6 | 1.000 | 0.0493 | 5033 | 0 |
| 123 | SAR_MISSING | Jiangsu | QA | 6 | 1.000 | 0.0000 | 2875 | 0 |
| 123 | SAR_MISSING | South_China_Sea | QA | 12 | 1.000 | 0.0384 | 1414 | 0 |
| 123 | SAR_MISSING | Yellow_Sea | QA | 8 | 1.000 | 0.0003 | 38244 | 0 |
| 123 | SAR_MISSING | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |
| 123 | SAR_PARTIAL_50 | Bohai_Sea | QA | 3 | 1.000 | 0.1521 | 2178 | 0 |
| 123 | SAR_PARTIAL_50 | East_China_Sea | QA | 6 | 1.000 | 0.1565 | 3268 | 0 |
| 123 | SAR_PARTIAL_50 | Jiangsu | QA | 6 | 1.000 | 0.0028 | 2853 | 0 |
| 123 | SAR_PARTIAL_50 | South_China_Sea | QA | 12 | 1.000 | 0.0228 | 1227 | 0 |
| 123 | SAR_PARTIAL_50 | Yellow_Sea | QA | 8 | 1.000 | 0.0990 | 33801 | 0 |
| 123 | SAR_PARTIAL_50 | Zhejiang | QA | 1 | 1.000 | 0.0000 | 434 | 0 |

## B3: native optical R3 versus V7A under SAR-free inputs

- s42: R3 0.103657 vs A 0.070646; paired Δ +0.033011; R3 thr 0.3, A thr 0.5.
- s17: R3 0.111129 vs A 0.088398; paired Δ +0.022731; R3 thr 0.3, A thr 0.35.
- s2026: R3 0.049762 vs A 0.029929; paired Δ +0.019833; R3 thr 0.3, A thr 0.4.
- s7: R3 0.133398 vs A 0.047979; paired Δ +0.085420; R3 thr 0.5, A thr 0.3.
- s123: R3 0.024244 vs A 0.007078; paired Δ +0.017166; R3 thr 0.3, A thr 0.3.

Completed paired seeds: 5; mean Δ +0.035632; improved 5/5. This is the 30 m-comparable, SILVER-reference contrast only; **no 10 m species-boundary claim**.

## Selective risk–coverage and calibration

`V8_SELECTIVE_RISK_COVERAGE.csv` retains top 100/75/50% items by a predeclared external QA score (optical/SAR coverage and registration failure), never by labels or IoU. It supplies both retained-only risk and operational risk with excluded-item positives added to FN, plus excluded-region item counts. Confidence-only retention is not revalidated here because Phase VIII showed non-monotone item risk.

ECE10 uses mean predicted probability versus observed positive rate and is background-dominated. `ece_positive` and `ece_negative` are class-conditional diagnostics; none certifies a calibrated probability on new geography. The research matrix computes B/A/T1 on every item. Latency columns are individual expert forward-pass times and QA_GATE is an expert-pass estimate (B+A when both occur), not end-to-end production routing latency. R3 rows reuse saved probabilities and contain no native-model inference latency.

## Routing verdict

The CSV and tables are the verdict evidence; no router was tuned on eval regions. QA_GATE reproduces B when SAR/optical QA passes, A where SAR is absent and optical remains usable, and ABSTAIN only where optical QA fails. A claim of improved operational reliability requires higher whole-denominator IoU at explicitly reported coverage than the relevant fixed expert, without hiding regional collapse or excluded positives. One seed is engineering evidence only; mixed/negative results must be stated as such rather than converted into a superiority claim.
