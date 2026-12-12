# GOLD Phase IX — 中国独立证据与人工复核进度

**日期：** 2026-12-13  
**机器摘要：** [GOLD_PHASE_IX_SUMMARY.json](GOLD_PHASE_IX_SUMMARY.json)

## 实际计数

| 项目 | 数量 |
|---|---:|
| 既有候选包实物审计 | **15/15 JSON + 15/15 evidence Markdown** |
| 旧状态 `PACKAGE_COMPLETE` | 3（N2-9、N2-10、N2-24；仅模板/清单状态） |
| 旧状态 `CANDIDATE_PENDING_EXPERT_REVIEW` | 12 |
| 今天可做来源/定位预审 | **15/15** |
| 可开始空间标注并进入双评/裁决 | **0/15** |
| 包内实际实测样点/样方几何 | **0/15** |
| 包内实际物种照片或凭证 | **0/15** |
| 包内场景 ID/观测日期/标注输出/A-B 协议/裁决 | **0/15** |
| 真实独立复核人、agreement、adjudication | **0；agreement 不可计算，不是 0** |
| **GOLD verified sites** | **0** |

中国证据部分：来源/谱系注册 **24 行**（其中 2 行是明确排除的既有 EO 参考族，另含仅元数据/不可用线索）；逐点记录 **81 行**，其中 80 行非 MATERIAL_SAMPLE；原始来源族 **5 个**（汇编不重复计数）；浙闽粤桂坐标行 **61**；检索/接口日志 **46** 条；实际保留字节清单以生成的 CSV 为准。

## 交付物

- [15 包逐站就绪 CSV](GOLD_PHASE_IX_PROGRESS.csv)
- [人工复核交接索引](GOLD_PHASE_IX_HUMAN_REVIEW_HANDOFF.md)
- [中国证据报告](CHINA_SPECIES_EVIDENCE_REPORT.md)
- [中国来源注册表](INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY_CHINA.csv)
- [逐点证据表](CHINA_SPECIES_EVIDENCE_POINTS.csv)
- [检索日志](CHINA_EVIDENCE_SEARCH_LOG.csv)
- [下载字节清单](CHINA_EVIDENCE_DOWNLOAD_MANIFEST.csv)
- [证据驱动采集请求（仅准备，未提交）](EVIDENCE_DRIVEN_ACQUISITION_REQUESTS_CHINA.json)

## 完整性校验

本地校验程序检查了：CSV 列数与唯一 ID、JSON 可解析、注册路径与 SHA-256、81 个坐标范围、15 个包哈希、reviewer/GOLD 空值、20 km 粗筛结果、Markdown 本地链接、字节清单，以及以下冻结输入哈希。结果 **PASS，0 errors**。

| 冻结文件 | SHA-256（完整） |
|---|---|
| `GOLD_ANNOTATION_PROGRESS.csv` | `6879823bb0486d6f30e19386df2451b6e472e4fd257eb7363523857951d9530d` |
| `GOLD_NEW_CANDIDATE_REGISTRY.csv` | `a96a2ac704f8531286a7125fa6eb665d06be1971be1f390a464f4d3643cfcf2e` |
| `GOLD_EVIDENCE_REGISTRY.csv` | `c4ca78041c41e76f610bee26e5acd4fcc897709c8325e765026dce7e5dc76951` |
| `GOLD_REVIEW_STATUS.csv` | `e70f9d9e4a5c109f3cad2e55f4ea9df54a3542479bbac8620da9ce0e78b2b0ed` |

未修改 `MASTER_EXECUTION_STATUS.md`、国际证据文件或 `docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv`；未读取 consumed/reserve/proposed-cohort 标签栅格；未提交购买、GEE 任务、账号申请或外部联系。
