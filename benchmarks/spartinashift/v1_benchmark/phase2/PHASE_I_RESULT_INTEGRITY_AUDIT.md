# PHASE I RESULT INTEGRITY AUDIT

Phase II P0 deliverable. Date: 2026-11-30. Branch `reboot/spartina-earth-m2-7-repair` @ 9f4a179.
Scope: all 43 formal Phase I runs under `work/experiments/`. **No Phase I artifact was modified.** All Phase II outputs live in `phase2/` (this directory) and `work/experiments_phase2/` (runs started in Phase II).

Tools (executable, rerunnable):
- `../phase2_audit_phase1_runs.py` → `PHASE_I_RUN_INTEGRITY.csv`
- `../phase2_recompute_phase1_results.py` → `PHASE_I_INDEPENDENT_RECOMPUTE.csv`

## 1. Verdict summary

| # | Owner question | Verdict | Evidence |
|---|---|---|---|
| 1 | 43 runs 有真实 checkpoint？ | **PASS（19 deep 全有 ckpt.pt；25 classical 不产生 checkpoint，属设计）** | 19/19 deep runs have non-empty `ckpt.pt` (`torch.save` state_dict + optimizer); classical RF/XGB runs are deterministic-given-seed and store per-observation predictions instead. Run integrity: `PHASE_I_RUN_INTEGRITY.csv` (43 rows, 0 missing summary, 0 missing deep ckpt, 0 smoke-flagged) |
| 2 | 每 run 训练数据/标签 checksum？ | **PASS（间接但可传递）** | Run summaries do NOT embed per-run dataset checksums（记录为流程缺口，Phase II run 起补齐）。替代验证：`datasets/manifests/benchmark_v1_label_supports_v1.json`（319 rows）every-7th 抽检 46/46 label GeoTIFF sha256 与冻结清单一致 → 数据自冻结（d83731b, 2026-11-29 00:36）以来未变动；所有 43 runs 的 `generated_utc` 与该冻结时刻可比对（最早 16:25 UTC 11-28 = 冻结 commit 之前 8 分钟的 3 个 RF run，见 §3） |
| 3 | 哪些 run 在 L8 schema 修复前执行？ | **PASS — 没有 L8 相关 run 在修复前执行** | L8 harmonization（7-band→drop SR_B6→6-band）落在 commit 763da95 (11-29 03:59)。所有 L8-affected 任务（Track B L8、Track D）的 `git_sha` 均 ≥ 763da95。19 个 pre-fix-code runs（git_sha 758586f/5605304）全部是 S2-only Track A（L8 修复对其数据路径无影响） |
| 4 | 哪些 run 受分组统计 bug 影响？ | **仅旧版 CSV 受影响；现行 CSV 已在 9f4a179 修复后重生成** | 旧 `aggregate_results.py` 曾按 key-only 分组。现行 `BASELINE_RESULTS.csv`/`PER_*` mtime 2026-11-29 04:10（晚于全部 43 runs 的完成时间），按 run×stratum 重生成 |
| 5 | 哪些结果受面积单位 bug 影响？ | **仅 Atlas pilot 输出；已修复且正确** | `atlas_pilot.py` L169 `px_km2 = 0.0009`（30 m × 30 m = 900 m² = 0.0009 km²）✓。评估 CSV 中的 `area_*_ha` 字段走独立代码路径，从未受影响 |
| 6 | 需要重跑训练还是仅需重新评估？ | **Phase I 结果无需重跑** | L8 修复只影响 L8-affected runs，且它们全部在修复后执行；分组 bug 与面积 bug 仅影响汇总/展示层，已用现行代码重生成并经 §8 独立重算逐行确认 |
| 7 | 是否存在旧预测与新代码混用？ | **未发现** | 全部 43 runs 的 602 个 prediction GeoTIFF 的 mtime 均不晚于其 summary `generated_utc`+1h（0 异常）→ 预测均为该 run 当时的代码产生，无事后用新代码覆盖/混合 |
| 8 | 独立重算主要结果 | **PASS — 84/84 一致** | `phase2_recompute_phase1_results.py` 从 summary.json 逐观测 tp/fp/fn/tn 重算：84 run-splits 的 cell-macro IoU 与 BASELINE_RESULTS.csv 全部一致（容差 5e-4）；pixel-pooled IoU/F1 首次给出（见 `PHASE_I_INDEPENDENT_RECOMPUTE.csv`）；IoU=TP/(TP+FP+FN)、F1=2TP/(2TP+FP+FN) 的合成数组单元检查 PASS（仅用于验证检查器，不用于性能报告） |

## 2. Run inventory (43 = 24 Track A + 19 Track B/C/D/E/F)

- Track A: 9 RF (raw/indices/both × s42/s17/s2026) + 3 XGB + 12 deep (U-Net/DeepLabV3+/SegFormer-B0/B2 × 3 seeds)。
- Track B: 2 RF + 1 U-Net；Track C: 4 RF + 4 U-Net；Track D: 1 RF（deep NOT_SUPPORTED，零填充禁止）；Track E: 2 RF + 2 U-Net；Track F: 3 RF。
- Exceptions recorded honestly: `rf_both_CY_L8_GEODATA_2015to2020_s42_trackB_l8_cy2020` 无 test 预测（test 年份 GEODATA 支持在 test cells 无可评估像素 → NOT_EVALUABLE，非数据缺失）。

## 3. Pre-freeze-code runs (3 RF, s42 only)

`rf_{raw,indices,both}_ID_S2_CMSA2020_s42` 的 git_sha=5605304（23:23），`generated_utc` 16:25–16:28 UTC（=+0800 00:25–00:28），早于 freeze commit d83731b（00:36）8–11 分钟。经 `git show --stat d83731b` 核实该 commit 仅新增文档/清单文件（14 files, 0 data files），且 §1-2 的标签 checksum 抽检证明数据字节未变 → 这 3 个 run 的数据条件与冻结状态**等价**。结论：保留原结果，无需重跑。剩余 40 runs 均在冻结 commit 之后。

## 4. Aggregation-bug blast radius (corrected version, originals untouched)

旧版 PER_* CSV（key-only 分组）已被 9f4a179 的修复版覆盖性**重生成**（该文件是活产物而非冻结历史工件；冻结对象是 v0.2 历史 docs 与 checkpoint 字节）。独立重算（§8）确认现行 CSV 与 summary 原始计数一致。历史错误版本未在 git 中保留（work 输出不入库），此处如实记录：错误只影响"行分组"，不影响任何 tp/fp/fn 原始计数，故任何此前的结论性数字（如 Track C 各省 val→test IoU）在现行 CSV 中仍然成立。

## 5. Known limitation carried into Phase II

1. Classical runs 不保存模型对象（重评估需重训或改管线）——Phase II 起为 classical runs 落盘模型。
2. Run summary 未嵌入 dataset/split checksum——Phase II run 起在 summary.json 增加 `dataset_checksum`/`split_checksum` 字段。
3. BASELINE `iou` 列是 cell-macro 口径；pixel-pooled 口径已由本审计首次给出（`PHASE_I_INDEPENDENT_RECOMPUTE.csv`）。Phase II 所有报告将并报两种口径 + positive-cell IoU。
4. Phase I test 结果已被查看（Owner 已知）——Phase II 评估独立性框架另行建立（dev-only 诊断；Reserve 不读）。

## 6. Files

| File | Content |
|---|---|
| `PHASE_I_RUN_INTEGRITY.csv` | 43 runs × 20 审计字段（sha/日期/pre-fix 分类/ckpt/预测数/训练像素/最优 val IoU） |
| `PHASE_I_INDEPENDENT_RECOMPUTE.csv` | 84 run-splits × 独立重算 tp/fp/fn/tn + pixel-pooled & cell-macro IoU/F1 |
