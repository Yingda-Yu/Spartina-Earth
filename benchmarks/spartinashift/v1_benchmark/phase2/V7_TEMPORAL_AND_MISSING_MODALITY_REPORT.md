# V7 Temporal & Missing-Modality Controlled Prototypes (Phase VIII P2)

Generated: 2026-12-10T10:49:16.091366+00:00  |  Runner: scripts/benchmarks/spartinashift/run_phase8_temporal_modality.py  |  Results: V7_TEMPORAL_MODALITY_RESULTS.csv  |  Run root: work/experiments_phase3/phase8_runs/ (run ids TMP_TM*)

Confirmatory ledger gate: status=CONSUMED_CONFIRMATORY, n_protected_units=26 (26 stage_d_eval units NEVER read; sealed Reserve NEVER read; PROPOSED_FROZEN successor cohort untouched).

## 1. Question and design

Phase VIII directive (P2): where valid supervision exists, implement small controlled prototypes for **stochastic modality dropout; explicit modality availability masks; missing-modality inference; irregular observation intervals; multi-observation seasonal representation** — then decide, with evidence, whether any component is justified for permanent V7 inclusion. ALL arms run over the SAME matched k=100 clu cohorts (identical per-seed selections as Phase VII), the SAME C5 LightHybridNet + A4 pool-exact pw-recalibrated soft supervision, the SAME schedules (AdamW lr=1e-3 wd=1e-4, max 40 epochs, patience 8, val sweep 0.30-0.70, batch-of-2 balanced sampling) and the SAME frozen 16-cell exploratory holdout with the P2-val frozen-threshold protocol, so contrasts are attributable to the arm delta alone. Seeds {42, 17, 2026, 7, 123} — identical to V7-B for exact seed pairing.

| arm | intervention | trains? | eval domain | seeds |
|---|---|---|---|---|
| T0 (REUSED V7B) | none — baseline control | no (REUSED, verified) | 36 fusion pairs / 16 cells | 5 |
| T1 | stochastic SAR modality dropout p=0.3 in training (per-sample Bernoulli zeroing post-norm); full-6ch inference | yes | 36 fusion pairs | 5 |
| T2 | explicit availability mask: 7ch C5 (6ch + SAR-presence flag plane); missing-SAR p=0.3 in training | yes | with-SAR (in-run) + without-SAR (TM3_T2) | 5 |
| T3@T0/T1/T2 | missing-modality INFERENCE ONLY (SAR zeroed post-norm; T2 also flag=0); source ckpt + source-frozen threshold, no retraining | no | 36 fusion pairs | 5 each |
| T4 | irregular observation intervals | — | — | DATA_BOUND (see §6) |
| T5A | multi-observation seasonal representation, inference-level: mean of a cell's 1-3 seasonal pair probability rasters (T0 ckpt) | no (CPU-only) | per-cell union availability domain | 5 |
| T5B | multi-observation seasonal representation, trained: per-unit 3-slot x 6ch stack + 3 slot-availability flags = 21ch C5 + A4 | yes | per-cell union availability domain | 5 |

T1/T2 inject their stochastic delta via a thin wrapper module around the C5 net built by PC.build_model (per-forward Bernoulli draw, fresh per sample per epoch; eval mode untouched) — P7.v7_deep_train is reused unchanged, so optimizer/schedule/loss are bit-identical to T0. T3 never retrains: it reloads the source checkpoint and re-runs the holdout eval with SAR zeroed post-normalization (0 = band mean, the established PBF s1zeroed convention), reusing the SOURCE run's val-frozen threshold (no refitting). T5A never retrains: it reads the T0 run's exported per-pair probability rasters, averages them per cell over available seasonal slots, and scores on the union availability domain — the SAME pixel domain T5B is scored on, so T5B-vs-T5A isolates trained-early-fusion vs inference-late-fusion.

## 2. Results (pooled holdout IoU/F1/P/R @frozen threshold)

| arm | n | mean IoU | sd | per-seed IoU @thr_frozen |
|---|---|---|---|---|
| T0 | 5 | 0.1830 | 0.0237 | s42=0.1786, s17=0.1601, s2026=0.1621, s7=0.2006, s123=0.2138 |
| TM1 | 5 | 0.1443 | 0.1164 | s42=0.0468, s17=0.1754, s2026=0.0438, s7=0.3269, s123=0.1286 |
| TM2 | 5 | 0.1162 | 0.0674 | s42=0.2234, s17=0.0952, s2026=0.1310, s7=0.0870, s123=0.0444 |
| TM3_T0 | 5 | 0.0017 | 0.0024 | s42=0.0000, s17=0.0014, s2026=0.0059, s7=0.0000, s123=0.0015 |
| TM3_T1 | 5 | 0.0179 | 0.0177 | s42=0.0283, s17=0.0011, s2026=0.0100, s7=0.0437, s123=0.0063 |
| TM3_T2 | 5 | 0.0294 | 0.0312 | s42=0.0035, s17=0.0412, s2026=0.0765, s7=0.0000, s123=0.0260 |
| TM5A | 5 | 0.1513 | 0.0985 | s42=0.0692, s17=0.1150, s2026=0.2020, s7=0.0713, s123=0.2988 |
| T5A_LATE | 5 | 0.1272 | 0.0219 | s42=0.1394, s17=0.0920, s2026=0.1340, s7=0.1485, s123=0.1220 |
| TM5B | 5 | 0.0294 | 0.0324 | s42=0.0007, s17=0.0561, s2026=0.0716, s7=0.0152, s123=0.0032 |

Endpoint note: T0/T1/T2/T3* are pooled over the 36 per-pair holdout items; T5A/T5A_LATE/T5B are pooled over the 16 per-cell stacked items on the union availability domain — the two endpoint families are reported separately and never mixed into one sign test. T5A_LATE is the fixed single-season control (LATE, else MID, else EARLY) scored on the SAME union domain as T5A, isolating the marginal value of seasonal aggregation.

### 2.1 Full-metric means (from V7_TEMPORAL_MODALITY_RESULTS.csv)

| arm | IoU | F1 | precision | recall | PPF @thr | PPF @0.5 | Brier | ECE10 |
|---|---|---|---|---|---|---|---|---|
| T0 | 0.1830 | 0.3089 | 0.3738 | 0.3516 | 0.0166 | 0.0102 | 0.0150 | 0.0324 |
| TM1 | 0.1443 | 0.2385 | 0.3164 | 0.2746 | 0.0314 | 0.0129 | 0.0265 | 0.0650 |
| TM2 | 0.1162 | 0.2032 | 0.3740 | 0.2421 | 0.0174 | 0.0027 | 0.0175 | 0.0462 |
| TM3_T0 | 0.0017 | 0.0058 | 0.0075 | 0.0209 | 0.1002 | 0.0404 | 0.0484 | 0.1050 |
| TM3_T1 | 0.0179 | 0.0346 | 0.2702 | 0.0820 | 0.0707 | 0.0113 | 0.0494 | 0.1286 |
| TM3_T2 | 0.0294 | 0.0697 | 0.0449 | 0.3267 | 0.1049 | 0.0193 | 0.0467 | 0.1305 |
| TM5A | 0.1513 | 0.2530 | 0.4542 | 0.2938 | 0.0157 | 0.0046 | n/a | n/a |
| TM5B | 0.0294 | 0.0555 | 0.1470 | 0.0879 | 0.0229 | 0.0055 | 0.0240 | 0.0478 |

### 2.2 Paired seed-level deltas vs T0 (sign test + exact two-sided Wilcoxon, IoU @thr_frozen)

Attainable minimum exact p at n=5: **0.0625** (sign test and Wilcoxon alike).

| contrast | mean A | mean B | mean delta | improved/worse | sign p | wilcoxon p | n |
|---|---|---|---|---|---|---|---|
| T1 vs T0 [stochastic SAR modality dropout p=0.3 in training; full-6ch inference] @thr_frozen | 0.1830 | 0.1443 | +0.0388 | 3/2 | 1.0 | 0.625 | 5 |
| T2full vs T0 [availability-flag 7ch training; with-SAR inference] @thr_frozen | 0.1830 | 0.1162 | +0.0668 | 4/1 | 0.375 | 0.1875 | 5 |
| T3@T0 vs T0 [missing-SAR inference on the full-input baseline — test-time robustness] @thr_frozen | 0.1830 | 0.0017 | +0.1813 | 5/0 | 0.0625 | 0.0625 | 5 |
| T3@T1 vs T3@T0 [does modality-dropout training improve missing-SAR inference?] @thr_frozen | 0.0179 | 0.0017 | +0.0161 | 4/1 | 0.375 | 0.125 | 5 |
| T3@T2 vs T3@T0 [does availability-flag training improve missing-SAR inference?] @thr_frozen | 0.0294 | 0.0017 | +0.0277 | 4/0 | 0.125 | 0.125 | 5 |
| T2full vs T3@T2 [with vs without SAR, flag-trained model] @thr_frozen | 0.1162 | 0.0294 | +0.0868 | 5/0 | 0.0625 | 0.0625 | 5 |
| T5B vs T5A [trained slot-stack vs inference late fusion — cell-level union-domain endpoint] @thr_frozen | 0.0294 | 0.1513 | -0.1219 | 0/5 | 0.0625 | 0.0625 | 5 |
| T5A vs T5A_LATE [seasonal late fusion vs fixed single-season (LATE-precedence) rule — same union-domain endpoint] @thr_frozen | 0.1513 | 0.1272 | +0.0241 | 3/2 | 1.0 | 1.0 | 5 |

## 3. Interpretation guide (pre-registered decision rule)

A component is **justified** for permanent V7 inclusion only if it (a) improves its primary paired endpoint vs T0 in most seeds with exact p at/near the n=5 attainable floor AND (b) has a mechanism that matters for the deployment question (missing inputs at test time / multi-season observations), not merely a noisy exploratory win. Otherwise **not-yet-justified** (kept as a documented prototype, not added to V7).

- **T1 modality dropout**: +0.0388 IoU (3/2 seeds; sign p=1.0, wilcoxon p=0.625).
- **T2 availability flag**: +0.0668 IoU (4/1 seeds; sign p=0.375, wilcoxon p=0.1875).
- **T3 missing-SAR on baseline**: +0.1813 IoU (5/0 seeds; sign p=0.0625, wilcoxon p=0.0625).
- **dropout training -> missing-SAR robustness**: +0.0161 IoU (4/1 seeds; sign p=0.375, wilcoxon p=0.125).
- **flag training -> missing-SAR robustness**: +0.0277 IoU (4/0 seeds; sign p=0.125, wilcoxon p=0.125).
- **T2 with vs without SAR**: +0.0868 IoU (5/0 seeds; sign p=0.0625, wilcoxon p=0.0625).
- **T5B trained stacking vs T5A late fusion**: -0.1219 IoU (0/5 seeds; sign p=0.0625, wilcoxon p=0.0625).

## 4. T5 endpoint detail (cell-level union availability domain)

The holdout has 36 same-tertile fusion pairs over 16 cells; the per-cell pair-count histogram is {1 pair: 3 cells, 2 pairs: 6 cells, 3 pairs: 7 cells} — 13/16 cells carry 2-3 seasonal composites. T5A/T5A_LATE/T5B score ONE prediction per cell on the union of its pairs' eval masks (pixel evaluable iff the cell label domain is on AND >=1 seasonal observation is valid) — a strictly harder, cell-level endpoint that matches how a seasonal product would be consumed. T0's own per-pair pooled numbers are NOT directly comparable to this endpoint and are never mixed into it.

## 5. Honest limitations

- DATA_BOUND — T4 (irregular observation intervals): the training queue's products carry ONLY {product_id, sensor, year, tertile, qa_gate_pass, n_bytes}; 0/414 pilot-index entries carry any date/doy/month field; every training item is a SINGLE same-tertile 2020 S2+S1 composite. There is no observation sequence with intervals to jitter, and inventing synthetic timestamps would violate the no-fabrication rule. True irregular-interval training requires a multi-date data layer that does not exist in this benchmark. The closest implementable analog — dropped seasonal-observation availability — is exercised by T5B's slot-availability flags (in the dev queue 41/227 units carry 1 pair and 37/227 carry 2, so stacked cohorts contain many <3-slot units).
- DATA_BOUND (partial) — T5 is an inference-level + slot-stack prototype: the data layer HAS multiple seasonal composites per unit (135/227 dev units carry 3 pairs, 37 carry 2), so T5B could be built honestly; but a true temporal encoder (observation-order / interval-aware) remains future work because acquisition dates do not exist in this layer (see T4). T5B's slots are unordered seasonal composites identified only by availability flags.
- n=5 seeds per arm: the smallest attainable exact two-sided p is 0.0625; NOT_DISTINGUISHABLE verdicts are expected and reported as such. All endpoints are the exploratory 16-cell holdout with SILVER CMSA_2020 labels; thresholds frozen on the 3 P2 val fusion pairs (one val cell).
- T5A/T5B change the eval unit (pair -> cell-stack); their numbers are comparable to each other (identical union pixel domain, same seeds) but NOT to the per-pair endpoint of T0/T1/T2/T3.
- T1/T2's stochastic draws are CPU-RNG-seeded (torch.manual_seed at train start) but run-to-run numeric trajectories still vary with GPU nondeterminism (inherited from every prior phase); all comparisons are seed-paired within identical recipes.
- GPU_BOUND: runs were scheduled under the shared cross-agent GPU policy (allowed GPUs 1/2/3 only, GPU 0 prohibited, memory.free >= 4096 MiB, one run per GPU, <= 3 concurrent across ALL agents); any run not completed within the scheduler's bounded wait remains NOT_RUN in the CSV and is resumable.
- stage_d_eval (26 units; CONSUMED_CONFIRMATORY) and the sealed Reserve cells are never read (asserted disjoint); the PROPOSED_FROZEN successor cohort is not touched.

## 6. Reuse map (imported, NOT forked)

| component | source |
|---|---|
| C5+A4 training recipe (v7_deep_train), fusion loader install, patch geometry, calibration, safety asserts | run_phase7_v7_prototype |
| matched-pair cohort (pair_rows), exact Wilcoxon + paired blocks | run_phase6_prototype_b_fusion |
| C5 model (build_model), small-patch/boundary machinery | run_phase6_prototype_c |
| fusion data layer (load_fusion_any, holdout_fusion_items, to_fusion_val_items) | run_phase5_p4_spartinashift_v2 |
| A4 soft supervision (via P7.v7_deep_train) | run_phase5_p5_multisource |
| selection/queue/loaders/_prep_single/holdout_eval/checksums/per_cell_metrics | run_phase5_b_scaling + evaluate/dataset |

New in this phase: orchestration only — arm matrix, T1/T2 wrapper modules (per-forward Bernoulli modality dropout / availability-flag conditioning), per-cell 3-slot seasonal stack builder with availability flags, missing-modality inference evaluator (source ckpt + source-frozen thr), seasonal late-fusion evaluator, confirmatory-ledger gate, shared cross-agent GPU coordination, CSV/MD writers, paired sign+Wilcoxon stats.

## 7. Verdict

Per the pre-registered decision rule (§3), component-by-component conclusion for PERMANENT V7 inclusion (evidence refers to primary pooled-IoU endpoints, n=5 seed-paired):

| component | evidence | verdict |
|---|---|---|
| T1 stochastic modality dropout | full-input inference WORSE than T0 (+0.0388 IoU, 3/2 seeds, sign p=1.0); missing-SAR robustness gain tiny (+0.0161 IoU, 4/1 seeds, sign p=0.375, still ~10x below the T0 baseline) | **not-yet-justified** |
| T2 explicit availability mask (7ch flag) | with-SAR inference WORSE than T0 (+0.0668 IoU, 4/1 seeds, sign p=0.375); missing-SAR robustness gain small (+0.0277 IoU, 4/0 seeds, sign p=0.125) and without-SAR stays far below with-SAR (+0.0868 IoU, 5/0 seeds, sign p=0.0625) | **not-yet-justified** |
| T3 missing-modality inference | NOT a component to add — a documented RISK finding: the full-input T0 baseline collapses without SAR at test time (+0.1813 IoU, 5/0 seeds, sign p=0.0625; 0.1830 -> 0.0017 IoU); neither prototype mitigation recovers more than ~0.03 IoU | **risk recorded; no component added** |
| T4 irregular observation intervals | not implementable in this data layer (no acquisition dates; single-composite train items — §5 DATA_BOUND) | **DATA_BOUND** |
| T5 multi-observation seasonal representation | trained slot-stack severely underperforms inference-level late fusion (-0.1219 IoU, 0/5 seeds, sign p=0.0625); late fusion does NOT beat the fixed single-season rule (+0.0241 IoU, 3/2 seeds, sign p=1.0) | **not-yet-justified** (T5A kept as an inference-level option; trained temporal encoder is future work) |

BOTTOM LINE: no P2 component is justified for permanent V7 inclusion on the current evidence. The load-bearing result is the T3 risk finding: V7-B is catastrophically fragile to missing SAR at test time, and neither lightweight mitigation (modality dropout, availability flag) comes close to recovering full-input performance — SAR availability must be treated as a hard deployment dependency (or addressed with a stronger cross-modal fallback in a future phase). All prototype run dirs, metrics, CSV and this report are retained for the Phase VIII review.
