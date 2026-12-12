# GOLD Phase IX — 15 个候选包人工复核交接索引

**生成日期：** 2026-12-13（Asia/Shanghai）  
**范围：** 仅既有 N2 队列中 `PROMOTE_TO_ANNOTATION_QUEUE` 的 15 个候选；不读取任何 consumed/reserve/proposed-cohort 标签。  
**结论：** **GOLD = 0；可立即进行空间标注/验收的包 = 0/15；可交给研究者做来源与定位预审的包 = 15/15。**  
**冻结边界：** 本索引和 `GOLD_PHASE_IX_PROGRESS.csv` 是 Phase IX 新增实物审计；未改写 `GOLD_ANNOTATION_PROGRESS.csv`、`GOLD_EVIDENCE_REGISTRY.csv`、`GOLD_REVIEW_STATUS.csv`、`GOLD_NEW_CANDIDATE_REGISTRY.csv` 或任何既有 JSON/证据包。

## 1. 实物审计口径

审计直接读取了 `GOLD_PHASE_VI_ANNOTATION_PACKAGES/` 的 15 个 JSON 和 `GOLD_SITE_EVIDENCE_PACKS/` 对应 15 个 Markdown；目录中没有所谓 `GOLD_PHASE_VII_ANNOTATION_PACKAGES/`，Phase VII 产物是进度表和对同一批 Phase VI JSON 的模板补写。逐文件 SHA-256、路径和逐站缺失项见 [GOLD_PHASE_IX_PROGRESS.csv](GOLD_PHASE_IX_PROGRESS.csv)。

以下区分不可混用：

| 字段 | 本次实际含义 |
|---|---|
| `georeferenced_field_survey` | 包内是否有实测样点/样方/轨迹及其坐标。15 个均为 **NONE**；候选格中心不是实测点。 |
| `species_confirmed_photo` | 包内是否有经鉴定的物种照片、凭证标本或可复核影像。15 个均为 **NONE**；政府公报和论文中的物种名称不是照片/凭证。 |
| `EXPERT_IMAGE_INTERPRETATION` | 专家/判读者根据 UAV、卫星或照片判断物种。**不是 FIELD_CONFIRMED_ID**；无独立双人判读时尤其不能写成已确认。 |
| `FIELD_CONFIRMED_ID` | 野外采集、凭证标本或明确的现场物种鉴定。15 个包均未提供可复核记录。 |
| `survey_date` | 实际观测/采集日期。15 个均缺；文件发布年、治理年份和研究期不能替代。 |
| `geometry` | 实际拥有的几何。15 个只有 `cell_id`、WGS84 中心点和计划中的 10 km 格；没有实测斑块、样方或标签多边形，也没有逐格权威边界文件。 |
| `independent reviewer / agreement / adjudication` | 15 个均为空/无输出；没有可计算的 A/B 多边形，故 agreement 不是 0，而是 **NOT_COMPUTABLE**。 |
| `PACKAGE_COMPLETE` | 仅 N2-9、N2-10、N2-24 的旧 CSV 状态；本次确认其 8 项清单是字段/模板补齐，**不代表证据实物、影像或复核完成**。 |

所有包还缺：真实 Sentinel-2 场景 ID 和获取日期、已固定的同物种类判定规则、来源到候选格的实际包含关系、逐来源许可核验。旧文档中的“≤20 km 可分辨性”是待核门槛，不是已经完成的空间证明。

## 2. 一站一清单

下表路径均相对于 `benchmarks/spartinashift/v1_benchmark/phase2/`。“共同缺失”适用于每一站；表中只列额外的首要定位/物种问题。完整机器可读指令在 CSV 的 `exact_reviewer_instructions` 列。

| slot / cell | 可直接打开的材料 | 额外必须核查的问题 |
|---|---|---|
| **N2-2** Shantou / CNA10K-R00250-C00120 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-2_ShandouBay.json) · [evidence MD](GOLD_SITE_EVIDENCE_PACKS/N2-2.md) | 红树林规划中的互花米草记录（含牛田洋）能否落到汕头湾北岸/新津溪—外砂河口的实际斑块；2024 文件不能证明 2020 状态。 |
| **N2-3** Dongtou / CNA10K-R00305-C00157 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-3_Dongtou.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-3.md) | 洞头 2,123 亩除治和 2024–2026 项目的具体位置；2024–2026 清理/无复发叙述与计划 2020 观测窗口的时序冲突。 |
| **N2-8** Chenghai / CNA10K-R00252-C00122 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-8_Chenghai.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-8.md) | 2024 澄海防治项目的小班/施工范围；项目立项/资金时间晚于 2020，不可反推当年覆盖。 |
| **N2-9** Yueqing Bay / CNA10K-R00308-C00152 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-9_YueqingBay.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-9.md) | “439 斑块/29,370 亩/15 乡镇”和 >3,300 ha 是湾域/历史统计；需取得 2023 调查斑块或研究区边界，证明与本格相交。期刊许可待核。 |
| **N2-10** Xiangshui / CNA10K-R00375-C00132 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-10_Xiangshui.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-10.md) | 响水 1,892 亩配额和陈家港/灌东盐场等记录的具体位置；配额不等于实际互花米草覆盖，更不证明本格内有斑块。 |
| **N2-14** Zhelin Bay / CNA10K-R00253-C00124 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-14_ZhelinBay.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-14.md) | 全县 37,961 亩监测范围与 5 个施工小区（共 50 亩）分开索取；需定位到柘林湾—大埕湾及本格。 |
| **N2-15** Jiaojiang / CNA10K-R00309-C00158 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-15_Jiaojiang.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-15.md) | 2025 椒江整改销号、除治和替代试验的小班位置；2025 清理后状态与 2020 影像窗口不能混写。 |
| **N2-16** Guanhe / CNA10K-R00377-C00135 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-16_Guanhe.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-16.md) | 埒子口 1,500 亩、团港 600 亩及燕尾港河道斑块的坐标；旧备注称距中心约 10–20 km，必须实测包含/距离。 |
| **N2-20** Qidong–Zhangxi / CNA10K-R00253-C00121 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-20_QidongZhangxi.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-20.md) | 饶平—澄海县界两侧项目证据不能自动落到本格；需确认具体岸段、潮滩和县域边界。 |
| **N2-23** Meizhou Bay / CNA10K-R00275-C00148 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-23_MeizhouBay.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-23.md) | 莆田 556 亩是全市/除治口径；需区分湄洲湾北岸、兴化湾、平海湾和木兰溪口。作为背景候选，必须保留非互花米草植被/光滩/水面，不能为凑正样本标 SPARTINA。 |
| **N2-24** Cixi / CNA10K-R00330-C00152 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-24_CixiHangzhouBay.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-24.md) | 研究区 bbox `30.02–30.24N,121.02–121.42E` 包含格中心，只证明研究区包含关系，不证明样本/斑块在本格；需样地或分类图。期刊许可待核。 |
| **N2-25** Lanshan / CNA10K-R00383-C00125 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-25_Lanshan.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-25.md) | 绣针河口、凤阳渔港、多岛海与格中心的距离/方位需实测；旧备注已指出斑块可能在中心东南约 15 km。 |
| **N2-26** Yalu / CNA10K-R00448-C00144 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-26_YaluEstuary.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-26.md) | **最高物种风险：** 2022 文献称东港只有大米草 *S. anglica*、无互花米草；后来鸭绿—大洋河汇合处 10 m×10 m 样地又称发现互花米草。需凭证、鉴定人、日期和坐标；无法区分时标 `UNCERTAIN`，绝不标 SPARTINA。GBIF 正确分类查询另得 5 条 *S. anglica*，仅作鉴别线索。 |
| **N2-29** Xinghua Bay / CNA10K-R00275-C00147 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-29_XinghuaBay.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-29.md) | 莆田/福清两岸证据需落到兴化湾口—南日岛实际潮滩；水面和无植被潮滩应分别 `NON_EVALUABLE`/非 Spartina，不能把开放水域当 0。 |
| **N2-30** Haining / CNA10K-R00334-C00147 | [JSON](GOLD_PHASE_VI_ANNOTATION_PACKAGES/GOLD_PKG_N2-30_Haining.json) · [MD](GOLD_SITE_EVIDENCE_PACKS/N2-30.md) | 钱塘江口研究、平湖 420 亩/16 斑块和海盐记录均为邻域/河口系统证据；海宁本地文本未明确点名。需证明具体岸段在本格，并处理北岸 Haining 与旧“S 标签”不一致。 |

## 3. 交给合格研究者的精确操作流程

### 3.1 角色与独立性（不得由代理代填）

1. **物种复核人：** 具有中国滨海 *Spartina alterniflora* 野外/凭证鉴定经验；N2-26 还必须能区分 *S. alterniflora* 与 *S. anglica*。
2. **判读人 A、B：** 各自能在 QGIS/等效软件中处理 10–30 m 影像、多边形、MMU、CRS 和混合像元；A/B 独立，不得查看对方结果。
3. **裁决人：** 资深专家，只在 A/B 完成后处理分歧；不得由本任务代理、模型输出或既有 CMSA/CM-SSM/GEODATA 标签代替。
4. 每位参与者先登记真实姓名、机构、资格证据、利益冲突和独立声明；未接受前全部保持空白。不得把文献作者自动写成本项目 reviewer。

### 3.2 预审（现在即可开始，无需模型或受保护标签）

- 打开本站 JSON、MD 和原始 URL；记录实际访问日期、HTTP/文件状态、来源发布机构、标题和原文页码。
- 区分：区域统计 / 工程面积 / 治理面积 / 实际互花米草覆盖 / 实测点 / UAV 判读 / 现场鉴定。不得互相替换。
- 把来源中的点、样方、小班或边界导入独立 QGIS 工程；记录 CRS、原始坐标、不确定性和转换方法。若只有地名或 bbox，明确写 `NOT_RESOLVED_TO_CELL`，不要手工画一个“代表点”冒充实测。
- 核查来源与候选格是否相交；距离和包含关系必须由几何计算。旧“约 20 km”只是筛选阈值，不能把 20 km 外的斑块变成本格证据。
- 核查许可：政府网页的公开可读不等于允许再分发；论文图表数字化、UAV 原片和多边形均需逐项确认。未知则 `LICENSE_BLOCKED`。

### 3.3 影像与标注（预审通过且 Owner 批准影像落地后）

- 记录实际 Sentinel-2 产品 ID、获取时间、轨道、云/潮位/有效掩膜和处理版本；计划中的“2020 秋季 DOY 260–320”不是场景元数据。
- 先固定并签署 campaign species rule：互花米草与大米草/芦苇/海三棱藨草/红树林/养殖塘/光滩/水面的可判读边界；无法可靠判定时使用 `UNCERTAIN` 或 `NON_EVALUABLE`。
- A、B 分别在独立副本中输出 `<slot>_A.geojson`、`<slot>_B.geojson`；保留 `SPARTINA / NON_SPARTINA / UNCERTAIN / NON_EVALUABLE`、MMU 16 个 30 m 像素（约 144 m²）和 1 px 低可信边界规则。不得查看模型预测、既有参考产品或其他 cohort 标签。
- 对每个来源记录“观测日期与影像日期是否一致”。历史治理文件只能作为变化背景；不得将 2024–2026 的清理状态写成 2020 覆盖。

### 3.4 一致性、裁决和晋升

- 用同一 30 m 网格、类别定义和有效区域计算 A/B 的 SPARTINA 类 IoU、逐类混淆矩阵及不确定性面积；同时保存输入文件 SHA-256、软件版本和命令。
- 旧工作流的建议接收阈值：SPARTINA IoU ≥0.70、SPARTINA→NON_SPARTINA 交叉混淆 ≤5%、来源包含关系和许可均通过。阈值是预定质量门，不是已经取得的结果；未达门槛不得宣称 GOLD。
- 裁决人接收 A/B 原始多边形、差异图和来源，记录每个主要分歧的决定、理由、日期和签名，输出 `<slot>_ADJUDICATED.geojson`。
- 只有在来源、日期、几何、双标注、一致性、裁决、许可和空间隔离全部通过后，才由 Owner/指定审计者追加 `USABLE_FOR_VALIDATION`。**本轮不向 `GOLD_REVIEW_STATUS.csv` 追加任何虚假的人类活动。**

## 4. 与 Phase IX 中国新证据的关系

本轮实际下载/核验的 81 条带坐标记录**没有**直接补齐上述 15 包：按 WGS84 经纬度球面距离粗筛，只有一条无日期、无地点的 BOLD 序列样本（GBIF 5863564000，30N/121E）进入 N2-24 中心 20 km 范围，但它不具备生态样点所需信息，不能使用；其余均不在任何这 15 个中心的 20 km 内。详见 [CHINA_SPECIES_EVIDENCE_POINTS.csv](CHINA_SPECIES_EVIDENCE_POINTS.csv) 和 [CHINA_SPECIES_EVIDENCE_REPORT.md](CHINA_SPECIES_EVIDENCE_REPORT.md)。

因此优先顺序应是：先向既有来源作者/管理单位索取真实小班和样点（见 [采集请求](EVIDENCE_DRIVEN_ACQUISITION_REQUESTS_CHINA.json)），而不是用新的远距离分布点为旧包背书。
