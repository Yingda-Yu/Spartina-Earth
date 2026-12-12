# V8 SELECTIVE PREDICTION REPORT

Generated: 2026-12-12T22:29:59.500122+00:00 · seeds [42, 17, 2026, 7, 123].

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

## B3: native optical R3 versus V7A (optical-only availability)

This primary B3 contrast uses `OPTICAL_VALID`, exactly matching the accepted R3/A evaluation domain. On the smaller common full-SAR denominator the paired delta is essentially identical and is also in the long CSV. R3 here means saved native-10 m probabilities reprojected to 30 m; it does not test a 10 m boundary.

- s42: R3 0.103657 vs A 0.070646; paired Δ +0.033011.
- s17: R3 0.111129 vs A 0.088398; paired Δ +0.022731.
- s2026: R3 0.049762 vs A 0.029831; paired Δ +0.019930.
- s7: R3 0.133398 vs A 0.047979; paired Δ +0.085420.
- s123: R3 0.024244 vs A 0.007078; paired Δ +0.017166.

Completed paired seeds: 5; mean A 0.048786, R3 0.084438, mean Δ +0.035652; improved 5/5; exact sign p=0.0625, Wilcoxon p=0.0625. Directional native-input benefit only at the n=5 floor; **no 10 m species-boundary or small-patch claim**.

## Item-level selective retention: operational risk includes excluded positives

| condition | policy | target item coverage | n seeds | retained IoU (mean) | operational IoU (mean) | excluded pos (sum across seeds) |
|---|---|---:|---:|---:|---:|---:|
| OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.5 | 5 | 0.0000 | 0.0000 | 165290 |
| OPTICAL_BLOCK50 | ABSTAIN_ALL | 0.75 | 5 | 0.0000 | 0.0000 | 30255 |
| OPTICAL_BLOCK50 | ABSTAIN_ALL | 1.0 | 5 | 0.0000 | 0.0000 | 0 |
| OPTICAL_BLOCK50 | DROPOUT_ALWAYS | 0.5 | 5 | 0.1209 | 0.0707 | 165290 |
| OPTICAL_BLOCK50 | DROPOUT_ALWAYS | 0.75 | 5 | 0.1608 | 0.1501 | 30255 |
| OPTICAL_BLOCK50 | DROPOUT_ALWAYS | 1.0 | 5 | 0.1551 | 0.1551 | 0 |
| OPTICAL_BLOCK50 | FUSION_ALWAYS | 0.5 | 5 | 0.0774 | 0.0551 | 165290 |
| OPTICAL_BLOCK50 | FUSION_ALWAYS | 0.75 | 5 | 0.1445 | 0.1378 | 30255 |
| OPTICAL_BLOCK50 | FUSION_ALWAYS | 1.0 | 5 | 0.1340 | 0.1340 | 0 |
| OPTICAL_BLOCK50 | OPTICAL_ALWAYS | 0.5 | 5 | 0.0213 | 0.0186 | 165290 |
| OPTICAL_BLOCK50 | OPTICAL_ALWAYS | 0.75 | 5 | 0.0309 | 0.0303 | 30255 |
| OPTICAL_BLOCK50 | OPTICAL_ALWAYS | 1.0 | 5 | 0.0268 | 0.0268 | 0 |
| OPTICAL_BLOCK50 | QA_GATE | 0.5 | 5 | 0.0687 | 0.0371 | 165290 |
| OPTICAL_BLOCK50 | QA_GATE | 0.75 | 5 | 0.1246 | 0.1148 | 30255 |
| OPTICAL_BLOCK50 | QA_GATE | 1.0 | 5 | 0.1259 | 0.1259 | 0 |
| SAR_PARTIAL_50 | ABSTAIN_ALL | 0.5 | 5 | 0.0000 | 0.0000 | 67965 |
| SAR_PARTIAL_50 | ABSTAIN_ALL | 0.75 | 5 | 0.0000 | 0.0000 | 42080 |
| SAR_PARTIAL_50 | ABSTAIN_ALL | 1.0 | 5 | 0.0000 | 0.0000 | 0 |
| SAR_PARTIAL_50 | DROPOUT_ALWAYS | 0.5 | 5 | 0.0590 | 0.0466 | 67965 |
| SAR_PARTIAL_50 | DROPOUT_ALWAYS | 0.75 | 5 | 0.0640 | 0.0563 | 42080 |
| SAR_PARTIAL_50 | DROPOUT_ALWAYS | 1.0 | 5 | 0.0710 | 0.0710 | 0 |
| SAR_PARTIAL_50 | FUSION_ALWAYS | 0.5 | 5 | 0.0417 | 0.0348 | 67965 |
| SAR_PARTIAL_50 | FUSION_ALWAYS | 0.75 | 5 | 0.0451 | 0.0408 | 42080 |
| SAR_PARTIAL_50 | FUSION_ALWAYS | 1.0 | 5 | 0.0508 | 0.0508 | 0 |
| SAR_PARTIAL_50 | OPTICAL_ALWAYS | 0.5 | 5 | 0.0395 | 0.0346 | 67965 |
| SAR_PARTIAL_50 | OPTICAL_ALWAYS | 0.75 | 5 | 0.0439 | 0.0409 | 42080 |
| SAR_PARTIAL_50 | OPTICAL_ALWAYS | 1.0 | 5 | 0.0488 | 0.0488 | 0 |
| SAR_PARTIAL_50 | QA_GATE | 0.5 | 5 | 0.0597 | 0.0510 | 67965 |
| SAR_PARTIAL_50 | QA_GATE | 0.75 | 5 | 0.0671 | 0.0617 | 42080 |
| SAR_PARTIAL_50 | QA_GATE | 1.0 | 5 | 0.0768 | 0.0768 | 0 |
| SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.5 | 5 | 0.0000 | 0.0000 | 35325 |
| SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 0.75 | 5 | 0.0000 | 0.0000 | 3850 |
| SAR_REG_SHIFT_2PX | ABSTAIN_ALL | 1.0 | 5 | 0.0000 | 0.0000 | 0 |
| SAR_REG_SHIFT_2PX | DROPOUT_ALWAYS | 0.5 | 5 | 0.1389 | 0.1242 | 35325 |
| SAR_REG_SHIFT_2PX | DROPOUT_ALWAYS | 0.75 | 5 | 0.1417 | 0.1402 | 3850 |
| SAR_REG_SHIFT_2PX | DROPOUT_ALWAYS | 1.0 | 5 | 0.1356 | 0.1356 | 0 |
| SAR_REG_SHIFT_2PX | FUSION_ALWAYS | 0.5 | 5 | 0.1904 | 0.1724 | 35325 |
| SAR_REG_SHIFT_2PX | FUSION_ALWAYS | 0.75 | 5 | 0.1883 | 0.1866 | 3850 |
| SAR_REG_SHIFT_2PX | FUSION_ALWAYS | 1.0 | 5 | 0.1752 | 0.1752 | 0 |
| SAR_REG_SHIFT_2PX | OPTICAL_ALWAYS | 0.5 | 5 | 0.0444 | 0.0419 | 35325 |
| SAR_REG_SHIFT_2PX | OPTICAL_ALWAYS | 0.75 | 5 | 0.0512 | 0.0509 | 3850 |
| SAR_REG_SHIFT_2PX | OPTICAL_ALWAYS | 1.0 | 5 | 0.0488 | 0.0488 | 0 |
| SAR_REG_SHIFT_2PX | QA_GATE | 0.5 | 5 | 0.0444 | 0.0419 | 35325 |
| SAR_REG_SHIFT_2PX | QA_GATE | 0.75 | 5 | 0.0512 | 0.0509 | 3850 |
| SAR_REG_SHIFT_2PX | QA_GATE | 1.0 | 5 | 0.0488 | 0.0488 | 0 |

## Calibration and expert-pass cost (cross-seed mean)

| condition | policy | ECE10 | ECE positive | ECE negative | Brier | ms/item |
|---|---|---:|---:|---:|---:|---:|
| FULL | DROPOUT_ALWAYS | 0.0659 | 0.6973 | 0.0758 | 0.0268 | 7.6234 |
| FULL | FUSION_ALWAYS | 0.0336 | 0.6574 | 0.0425 | 0.0153 | 12.0994 |
| FULL | OPTICAL_ALWAYS | 0.0583 | 0.7931 | 0.0674 | 0.0284 | 7.1220 |
| FULL | QA_GATE | NA | NA | NA | NA | 12.0994 |
| OPTICAL_BLOCK50 | DROPOUT_ALWAYS | 0.0875 | 0.6107 | 0.0966 | 0.0350 | 7.6302 |
| OPTICAL_BLOCK50 | FUSION_ALWAYS | 0.0754 | 0.5450 | 0.0835 | 0.0330 | 7.9828 |
| OPTICAL_BLOCK50 | OPTICAL_ALWAYS | 0.1976 | 0.6779 | 0.2090 | 0.0915 | 7.1906 |
| OPTICAL_BLOCK50 | QA_GATE | NA | NA | NA | NA | 7.9828 |
| SAR_MISSING | DROPOUT_ALWAYS | 0.1303 | 0.7825 | 0.1422 | 0.0506 | 7.6302 |
| SAR_MISSING | FUSION_ALWAYS | 0.1073 | 0.9183 | 0.1204 | 0.0501 | 7.9248 |
| SAR_MISSING | OPTICAL_ALWAYS | 0.0583 | 0.7931 | 0.0674 | 0.0284 | 7.1482 |
| SAR_MISSING | QA_GATE | NA | NA | NA | NA | 7.1482 |
| SAR_PARTIAL_50 | DROPOUT_ALWAYS | 0.0902 | 0.7426 | 0.1010 | 0.0348 | 7.5892 |
| SAR_PARTIAL_50 | FUSION_ALWAYS | 0.0666 | 0.7923 | 0.0777 | 0.0298 | 7.7058 |
| SAR_PARTIAL_50 | OPTICAL_ALWAYS | 0.0583 | 0.7931 | 0.0674 | 0.0284 | 7.1350 |
| SAR_PARTIAL_50 | QA_GATE | NA | NA | NA | NA | 14.8410 |

## Selective risk–coverage and calibration

`V8_SELECTIVE_RISK_COVERAGE.csv` retains top 100/75/50% items by a predeclared external QA score (optical/SAR coverage and registration failure), never by labels or IoU. It supplies both retained-only risk and operational risk with excluded-item positives added to FN, plus excluded-region item counts. Confidence-only retention is not revalidated here because Phase VIII showed non-monotone item risk.

ECE10 uses mean predicted probability versus observed positive rate and is background-dominated. `ece_positive` and `ece_negative` are class-conditional diagnostics; none certifies a calibrated probability on new geography. The research matrix computes B/A/T1 on every item. Latency columns are individual expert forward-pass times and QA_GATE is an expert-pass estimate (B+A when both occur), not end-to-end production routing latency. R3 rows reuse saved probabilities and contain no native-model inference latency.

## Routing verdict

**CONDITIONAL_FAILSAFE, NOT GENERAL RELIABILITY VALIDATION.** Pixel-level QA fallback helps under SAR absence and low partial-SAR coverage: QA−B is +0.0471 under complete absence (5/5), +0.0352 at 25% (5/5), +0.0260 at 50% (4/5), but only +0.0138 at 75% with 2/5 wins. Under the synthetic 2 px registration failure, automatically discarding B for A hurts by −0.1264 IoU (0/5): the gate should flag/review registration rather than assume optical is safer. Under optical-block50, abstention leaves 0.500 pixel coverage and QA 0.1259 versus B 0.1340 (−0.0080, 3/5), so abstention is not a demonstrated performance improvement. Item-level top-QA retention also fails the operational test when excluded positives are charged as FN: at 50% retention under SAR_PARTIAL_50, mean operational IoU is 0.0510 versus 0.0768 at full item coverage; for optical-block50 it is 0.0371 versus 0.1259. No confidence/router threshold was tuned, and no claim of improved selective risk or independent geographic robustness is made. The defensible use is a fail-safe optical fallback for missing SAR with explicit coverage flags, not automatic registration rejection or silent regional exclusion.
