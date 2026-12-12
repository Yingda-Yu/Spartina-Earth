# V8 独立确认队列设计 — 两个不同终点，均不得冒充新全国队列

**日期：** 2026-12-13

**状态：** `NO_ELIGIBLE_UNIVERSE`；A=`DESIGN_ONLY / NOT_FEASIBLE`，B=`DESIGN_ONLY / DATA_BOUND`。
**数据边界：** 本设计和审计只读取注册表、队列、配置、结果中的身份字段、WKT 几何及已发布指标。**未读取任何 protected / confirmation / reserve / proposed-cohort 标签栅格或数组，未打开影像，未运行推理，未执行 confirmation evaluation。** Reserve 仅使用 24 个 ID 和 V2 多边形。未修改任何 GOLD/evidence 文件或 MASTER。

## 0. 先行决定：拒绝把 3 单元残差提升为全国确认队列

明确**拒绝**将 v2 的

- `CNA10K-R00217-C00054`
- `CNA10K-R00220-C00058`
- `CNA10K-R00236-C00089`

作为充分的**全国独立确认队列**。它们最多是未来经过 Owner 批准后的**试点/流程验证材料**，不得改称 V8 新队列，不得据此作全国、四海域或模型优越性结论。理由同时包括：

1. 只有 **3 units / 3 clusters**，而功效分析显示全国绝对 IoU 的粗略 ±0.05 半宽也需约 **60 簇**，0.03 半宽约 **166 簇**；3 簇无法稳定估计全国均值、区域异质性或模型差异。
2. 三者全部在 **Guangdong / SOUTH_CHINA_SEA**，其他三个海域为零；最大成对质心距离仅约 395 km。
3. 三者全部属于未消耗的 **v1 提案**，因此不满足 V8 的“真正新提案/新空间簇”要求；若再排除整个 v1 合格宇宙（44 cells），V8 新数量为 **0**。
4. 它们没有可用于物种真值确认的 GOLD 标签。保留为 pilot 的可能性不等于批准采集、读标签、推理或消耗。

v1 的 `FAIL / BLOCKING_ACCEPTANCE_FAILURE` 原因和 v2 的 `INSUFFICIENT_ELIGIBLE_UNIVERSE` 均原样保留。v1/v2 成员、协议、验证 JSON 和拒绝原因没有被覆盖或“修复性”替换。

## 1. 元数据盘点与严格计数

可复现脚本：[build_phase9_v8_independence_and_power.py](file:///data/yingda/Spartina-Earth/scripts/benchmarks/spartinashift/build_phase9_v8_independence_and_power.py)。逐细胞台账：[V8_UNIVERSE_EXCLUSION_ACCOUNTING.csv](file:///data/yingda/Spartina-Earth/benchmarks/spartinashift/v1_benchmark/phase2/V8_UNIVERSE_EXCLUSION_ACCOUNTING.csv)（2,933 行；仅身份、地理分类和排除原因，无标签面积/像素值）。断言与逐来源 SHA-256：[V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json](file:///data/yingda/Spartina-Earth/benchmarks/spartinashift/v1_benchmark/phase2/V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json)。

### 1.1 原保护层

| 集合 | IDs | 处理 |
|---|---:|---|
| dev queue | 227 | 全部历史训练选择范围；2 km 传播种子 |
| consumed stage-D eval | 26 | `CONSUMED_CONFIRMATORY`；禁止再次选择/调参/第二次确认 |
| exploratory holdout + P2 val | 16 + 1 | 探索与阈值选择；2 km 传播种子 |
| sealed Reserve | 24 | **仅元数据 ID + 几何保护**；未读标签内容 |
| GOLD candidate pool / promoted queue | 30 / 15 | 候选与 annotation lineage 均保护；不是 GOLD 真值 |
| P1/P2/P3 legacy | 24 / 2 / 3 | 原保护并集 |
| A1 removed Reserve geography | 2 | 原保护并集 |
| **并集** | **351** | 其中 **268** 个在 2,933 侦察表内，83 个属于其他/更大 registry 命名空间 |

因此在 2,933 表内，`2933 − 268 = 2665` 个不触碰原保护并集；这与 v1 报告的 2,665 一致。另保留 v1 对其完整 3,319-cell V2 几何命名空间记录的口径，不将 351 误称为全部位于 2,933 表内。

### 1.2 新增/补齐的历史用途与 lineage

在 v2 的 legacy silver、V1/V0.2/v0.2.1、pilot19、phase2 表和其他 benchmark 扫描之上，V8 明确登记：

- **P7 pilot83 landed 83**、Stage D dev 157 + pilot dev 70；
- pilot83/staged/V1 label-support 与 cell registries，以及 Stage D acquisition identity registry；
- Phase V scaling/geo/foundation/multisource、Phase VI prototypes、Phase VII、Phase VIII scaling/LOPO/LOEO/N2S/S2N/few-shot/native/SAR/temporal 的 JSON 与结果表；
- 扫描 **608** 份 `config.json`，对其中 **553** 份可重建或直接列出选择的运行恢复 cohort。确定性 cluster/plain sampler 只使用 ID 与 `queue_cluster_id`；所有重建主队列选择均落在 227 dev IDs 内，fold/few-shot 子集不可能引入队列外新细胞；
- 已消耗 26 的 published result manifest；
- GOLD 30/15、label-source registry 与 prior rejection records。

历史并集在原保护并集之外仍为 **48 IDs**。各类别相互重叠，**不能相加**；每类的 total/outside-original-protected 数和来源路径均在审计 JSON。P6 是未来预训练排除池，**成员资格本身不是已预训练证据**；未找到实际消费 P6 的训练。任何未来自监督预训练仍须移除入选细胞及其完整 2 km 簇。

### 1.3 2 km 传递生态簇与最终宇宙

沿用 v2 主图：非原保护的正支持侦察细胞，加上 protected/historical 节点作为桥梁；EPSG:4326→3857，多边形距离 ≤2,000 m 连边，union-find 求传递分量。含使用/血缘种子的整个正支持分量排除；Reserve/GOLD/A1 另由 ID 和直接距离门保护。

| 步骤 | cells |
|---|---:|
| 全国 scouting registry | 2,933 |
| 不在原保护并集（在表内） | 2,665 |
| 其中 `any_reference_positive=True` | 196 |
| 被含种子的 2 km 传递分量排除 | 191 |
| 分量洁净 | 5 |
| 再被原保护多边形 ≤2 km 直接距离门排除 | 2 |
| **历史纯净度最大剩余** | **3 cells / 3 clusters** |
| 每簇最多 2 units 的最大可选数 | **3** |
| 再排除 v1/v2 提案 | **0** |
| 再排除整个 v1 eligible universe（44 cells）后的 V8 新宇宙 | **0** |

省级分解：Guangdong 13 个 positive-free 中 10 个被传递排除，剩 3 个；Fujian 37 个中 35 个传递排除、2 个直接距离排除；Zhejiang 94、Jiangsu 23、Shandong 19、Shanghai 7、Guangxi 3 全部传递排除。Hebei/Tianjin/Liaoning 等在现有正支持侦察元数据中也没有剩余合格点。审计中的 `zero_eligible_provinces` 是“有正支持记录但无合格剩余”的省级清单，**不是候选 IDs**。

另做更保守的敏感性：允许全部 2,933 个侦察细胞作为 2 km 图桥梁，而不是只允许正支持空闲细胞，则 **196/196** 都进入含种子分量，洁净数为 **0**。主结果 3 与敏感性 0 均不支持 V8 新队列；本设计没有降低 2 km、历史、新性或区域门槛来制造数量。

## 2. 两个独立终点，不能互换

### 设计 A：独立参考产品一致性队列（same CMSA-family contract）

** estimand：** 冻结模型在新空间簇上，与预先固定的 **CMSA-family reference product** 的 agreement（IoU/F1/precision/recall 等）。它测量“与参考图一致”，**不是物种准确率、生态真值或面积真实性**。若使用 GEODATA/CM-SSM 作为额外比较源，必须作为单独的 secondary agreement arm，不得把不同祖先产品混合成一个“真值”。

**当前状态：** 现有 registry 中 `V8_NEW=0`，所以 A 也 **NOT_FEASIBLE**，不是仅缺标签的问题。

未来若 Owner 批准新地理/acquisition，必须在选择前冻结：

1. **空间独立性：** 新单元与所有历史训练、dev eval、探索 holdout、consumed 26、Reserve、GOLD、legacy/label-lineage 细胞及任何新增使用类别满足 >2 km 多边形距离；若新地理形成传递链，排除整个含历史种子的分量。独立单位是生态簇，不是 tile、item 或日期。
2. **时间复用：** 同一 footprint、场景/时间序列或 label-support derivation 不得通过换年份、换产品、换 item 进入 confirmation。开发地点的其他日期默认仍是历史地点；只有 Owner 事先批准且有独立场景/标签祖先证明的时间外推设计，才可另立“时间迁移”终点，不能伪装成空间独立。
3. **标签祖先：** A 的参考产品、年份、版本、适配/掩膜规则必须与 CMSA-family contract 固定；检查该产品是否曾用于训练软标签、阈值、模型选择或旧标签支持。共享上游模型/标注/场景的产品不是独立 truth；A 不要求也不声称物种祖先独立。
4. **区域平衡：** 以四个 coastal segments 为强制分层，报告 province × support stratum；每区预先分配最低簇数。不得只按可用 EO 或高支持度挑便宜区域。全国总体估计使用预先固定的区域权重，同时报告未加权簇级结果。
5. **positive/background support：** 仅用侦察 metadata 分层，保留零/低正支持与显式背景；不得在结果后删除 zero-positive items。没有显式负标签语义的产品外区域仍是 UNKNOWN，不能当作 negative。主终点、支持层和缺失政策在选择前固定。
6. **freeze-before-selection：** 先冻结宇宙、所有排除来源及 SHA、抽样种子、区域配额、每簇上限、最小距离、EO 可用性检查的元数据规则，再解锁任何候选标签。成员文件、协议、分析代码、模型 checkpoint/阈值/预处理一次冻结。
7. **one-shot ledger：** 每簇从候选→入选→EO→标签派生→gate→执行→CONSUMED 全生命周期追加记录；只有 Owner 的一次性环境变量可开启；结果只写一次，重跑拒绝，原始日志、聚合时点、代码差异和 label-open audit 全保留。发生 attempt 2 这类指标已计算但未持久化的情况也必须披露，不能宣称“零结果暴露”。
8. **Owner gate：** 新预算/采购、Reserve 角色改变、任何新性/距离/血缘权衡、最终执行是彼此分开的书面决定；本文件不构成批准。

### 设计 B：独立物种确认的生态评估队列（GOLD-grade）

**estimand：** 对经实地/UAV/独立专家复核的物种存在/缺失、边界或覆盖度进行生态评估。它与 A **分开招募、分开注册、分开分析**，不能把 CMSA/GEODATA/CM-SSM agreement 改名为 species truth。

**当前状态：** `DESIGN_ONLY / DATA_BOUND`。现有 15 个 annotation packages 仍是 `CANDIDATE_NOT_GOLD`，仓库元数据中 `gold_verified=0`，reviewer/agreement/approval 未解决；而且它们与 GOLD candidate/history 层相关，不能用于补当前 V8 新宇宙。

除 A 的第 1、2、4、6、7、8 条外，B 还必须满足：

1. **GOLD-grade ancestry：** 新标签来自独立 field/UAV/专家活动，记录采集许可、日期、GPS/样方、影像证据、专家身份与利益冲突、双人独立标注、仲裁、一致性和版本哈希；不得复用训练参考图的阳性多边形作为“专家核验”。
2. **空间与时间独立性：** field sites、UAV footprints 和专家判读场景不得与开发标签/训练场景共享同一生态簇或原始采集；同一天相邻样方不能拆成 train/test。
3. **负样本和支持：** 预先定义 confirmed presence、verified absence、unknown/inaccessible；覆盖低/高入侵度、根除后/恢复背景和不同物候，避免只选容易的大斑块。背景样本需明确调查努力和检测不确定性。
4. **原生分辨率：** 若声称 10 m 对象/边界指标，必须有独立原生分辨率参照；30 m 参考或 nearest-lifted 弱标签不能验证 10 m 边界。
5. **执行：** 标签先写一次并隔离；在模型、阈值、区域权重、最小可检测对象和统计模型冻结后，由 Owner gate 开启。B 可在 A 之外作为独立科学研究，但不能借 A 的银标结果获得物种结论。

## 3. 需要什么新地理、采集或 Owner 权衡

**当前 2,933 registry 内没有通过 V8 元数据过滤的可列名候选区域/细胞。** 因此不能从该表“推荐几个新 ID”。所需选项按优先级为：

1. **首选：新地理与新采集。** 在现有 2,933-cell scouting universe 之外登记未调查海岸/河口，或至少证明属于未与任何历史种子通过 2 km 相连的新生态系统；随后获取新的 2020 窗口或预先指定年份的 S2/S1 与独立参考/GOLD 标签。区域配额优先补足 Yellow Sea/Jiangsu、Bohai-Yellow/Shandong-Hebei-Tianjin-Liaoning、Guangxi 与 South China Sea，并恢复 East China Sea 的足够簇数。这里的“优先区域”是**采集规划缺口**，不是已合格候选。
2. **Reserve 权衡：** 若 Owner 书面决定把 sealed Reserve 转为可用确认表面，必须先改变其治理状态，重新做成员/祖先/区域/功效审计并建立独立 one-shot ledger。V8 没有读取 Reserve 标签，也不假设其数量、质量、地理覆盖或功效足够。
3. **新性权衡：** Owner 可明确接受 v2 的 3 个未消耗 singleton 作为**试点**，或批准将某些未消耗旧提案用于有限目的；这必须记录为对“零 v1/v2 overlap”要求的例外，不能称为全新 V8 全国队列，也不能消除功效不足。
4. **距离/血缘权衡：** 只有在新的科学论证和书面 Owner 批准下才可调整 2 km 或 lineage 规则；不得为达到目标事后降低门槛。即使放宽，也必须重新评估空间相关性和泄漏偏差，不能把放宽后的数量称为严格独立。
5. **预算：** 新 EO 订单、标签生产和专家复核均需单独预算决定；本设计没有下单、采购或启动预训练。

## 4. 冻结与验收清单

未来只有在机器审计同时满足以下条件时，才允许状态从 `NOT_FEASIBLE` 改为 `PROPOSED_FROZEN_V8`：非空且足够的独立簇；每簇成员和区域配额确定；所有 prior-use/label-ancestry/P6 检查通过；来源 SHA 完整；A/B 终点未混用；功效目标与最小区域分配预先写明；Owner 批准 freeze 与后续 gate。当前 [V8_CONFIRMATION_COHORT_PROPOSED.json](file:///data/yingda/Spartina-Earth/benchmarks/spartinashift/v1_benchmark/phase2/V8_CONFIRMATION_COHORT_PROPOSED.json) 的 `proposed_membership=[]`、`proposed_clusters=[]`，`status=NOT_FEASIBLE`；没有发明任何 ID。
