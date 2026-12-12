# Phase IX — 中国互花米草独立生态证据检索与可得性报告

**日期：** 2026-12-13（Asia/Shanghai；部分会话记录为 2026-12-12 UTC）  
**范围：** 中国大陆海岸优先，浙、闽、粤、桂优先，其次苏、沪、鲁、辽及其他已记录种群；香港记录单列。未编辑国际证据文件或 `docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv`。  
**配套表：** [中国来源注册表](INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY_CHINA.csv)（24 个来源/谱系行）、[逐点证据](CHINA_SPECIES_EVIDENCE_POINTS.csv)（81 行）、[检索日志](CHINA_EVIDENCE_SEARCH_LOG.csv)（46 次检索/接口尝试）、[字节清单](CHINA_EVIDENCE_DOWNLOAD_MANIFEST.csv)。

## 1. 结论摘要

1. **GOLD 新增 = 0。** 没有任何新来源达到“日期明确、空间可判定、物种可复核、许可清楚、双标注/协议/裁决完整”的验证标签门槛。
2. **取得 81 条带坐标的原始记录行，但不能称为 81 个独立调查或 81 个 GOLD 点。** 其中 80 条为非序列样本记录；35 条来自 GBIF/iNaturalist（含福建子集），20 条来自两个种群遗传研究，21 条来自南方土壤采样研究，4 条来自湛江 UAV 主分布区，另 1 条是地点不明的 BOLD 序列记录。
3. **按原始来源族去重，逐点表只有 5 族：** GBIF/iNaturalist、Xia 2020、Shang 2019、Ye 等 2025、湛江 UAV 2023。Liu 等 2023 的 20 行 `SA_GD` 是 Xia/Shang 的文献汇编，不增加独立来源数；GBIF 与 iNaturalist 也是同一观察的不同发布层。
4. **没有取得可直接用于 30 m IoU 验证的独立完整测区。** 未获得 Chen 2021 的 375 个原始 GPS 点、漳江口 10 期分类 TIF、CCAV 原始样本表、雷州调查小班或湛江年度多边形。
5. **与既有 15 个候选格的直接空间连接仍缺失。** 排除无地点序列样本后，81 条坐标中没有一条位于这 15 个格中心的 20 km 粗筛范围内；这不是说所有点都不在格内，而是当前没有可证明的连接。县级/湾级文件不能替代实际小班或样地。
6. **独立性必须逐层判断。** 野外种群、土壤样品、标本和公民观察与 CMSA/GEODATA 栅格没有明显共同标签谱系；但“独立于 CMSA”不等于“未用于其他模型训练”，更不等于 GOLD。CCAV 等新产品自身使用原位样本做训练/验证，不能直接当作本项目的独立测试集。

## 2. 实际记录数（按省与来源族）

“坐标行”是下载/录入的记录数；“来源族”按原始调查/观察体系去重。GBIF 的 `countryCode` 与 `stateProvince` 原样保留：`country=TW` 响应中的 22 条 `stateProvince=Fujian` 记录纳入福建线索，**不作行政归属判断**，台湾本岛记录未纳入。

| 省/区/市 | 坐标行 | 原始来源族数 | 其中非公民观察的种群/土壤/UAV 族数 | 构成简述 |
|---|---:|---:|---:|---|
| 福建 | 35 | 4 | 3 | iNat/GBIF 22；Xia 1；Shang 2；Ye 10 |
| 浙江 | 14 | 4 | 3 | iNat/GBIF 6；Xia 1；Shang 1；Ye 6 |
| 广东 | 9 | 4 | 4 | Xia 1；Shang 2；Ye 2；湛江 UAV 4 |
| 广西 | 3 | 3 | 2 | iNat/GBIF 1；Xia 1；Ye 1 |
| 山东 | 5 | 3 | 2 | iNat/GBIF 3；Xia 1；Shang 1 |
| 上海 | 4 | 3 | 2 | iNat/GBIF 1；Shang 1；Ye 2 |
| 天津 | 3 | 3 | 2 | iNat/GBIF 1；Xia 1；Shang 1 |
| 江苏 | 3 | 2 | 2 | Xia 1；Shang 2 |
| 河北 | 2 | 2 | 1 | iNat/GBIF 1；Shang 1 |
| 辽宁 | 1 | 1 | 1 | Xia 1（葫芦岛；不是丹东） |
| 香港 | 1 | 1 | 1 | Xia 1 |
| 未知 | 1 | — | — | BOLD/GBIF 序列样本，30N/121E，无日期/地点，不可用 |
| **合计** | **81** | — | — | 南方浙闽粤桂 **61 行** |

另外，雷州 2025/2026 调查（14+12 个监测点、5+28 个临时样地）、广西公报、广东/广西遥感调查和河北/山东样地研究只提供汇总数或未定位点，**没有加入这张坐标表**。

## 3. 实际访问与下载的证据

### 3.1 已下载并校验字节

- **GBIF 中国查询：** taxonKey `9394776`（*Sporobolus alterniflorus*，*Spartina alterniflora* 的接受名），`country=CN&limit=300`，HTTP 200、22 条、`endOfRecords=true`；14 条有坐标，其中 13 条为人类观察、1 条为序列材料。[cite:1]
- **GBIF 台湾查询中的福建子集：** 同一 taxonKey、`country=TW`，返回 50 条；选取 22 条 `stateProvince=Fujian` 的人类观察。[cite:2]
- **iNaturalist 元数据：** 上述观察及台湾本岛共 52 个 ID 分三批查询，取得 52 份元数据；均为 research grade、community taxon `772903`、2–4 个鉴定。**未下载照片，也未由本项目专家重新鉴定。**[cite:3]
- **Xia 等 2020：** 下载 Frontiers PDF，表 2 的 9 个中国种群坐标逐项换算并录入；文章声明 CC BY。采样年未在所核“Study Sites and Sampling”段落给出。[cite:4]
- **Shang 等 2019 + Liu 等 2023 汇编：** 下载 Shang PDF；下载 Liu 等 Dryad 数据集的 Zenodo 官方镜像 `RawData.xlsx`（CC0）。`4.SA_GD` 的 20 行明确引用 Shang 2019（11 行）或 Xia 2020（9 行）。本次只把 Shang 的 11 行作为其坐标的汇编副本登记，原始补充表仍待核。[cite:5][cite:6]
- **Li 等 2024 表型数据：** 下载 `phenotypic_traits.csv` 和 README（Zenodo 10663033，CC0）。README 称 17 个种群、253 个个体、2018 年 8–9 月；实际 CSV 为 **261 行、17 个代码前缀**，差异已保留披露。CSV 没有经纬度，因此未计入坐标表。[cite:7]
- **Ye 等 2025：** 下载《湿地科学》PDF；表 1 有 21 个采样点（沪 2、浙 6、闽 10、粤 2、桂 1），方法为互花米草湿地与光滩配对土壤采样，每点各 3 个土样、配对距离 <500 m。采样日期未在已核方法中给出。[cite:8]
- **张苇、王静 2023：** 下载湛江红树林 UAV 论文 PDF；只录入“互花米草主要分布区”的第二组 4 个 GPS 列表，未误用相邻的无瓣海桑 GPS 列表。论文报告 2020/2021/2022 年互花米草面积 36.0/41.0/38.1 hm²，UAV 地面分辨率 8.21 cm；原始多边形未公开。[cite:9]
- **雷州政府简报：** 保存 2025-09-28 与 2026-08-10 两页 HTML。前者明确 2025-09-15/18 调查、14 个监测点、5 个样地、11 亩；后者记载 12 个点、18.7 亩、28 个样地。均无公开坐标。[cite:10][cite:11]
- **广西公报：** 下载 2023、2024 年 PDF。2023 年全区 1,277.77 ha，并明确分布现状引自《全国互花米草调查报告》；2024 年丹兜—英罗湾盐沼 191.07 ha。公报是汇总证据，不是点位或多边形。[cite:12][cite:13]
- **Chen 2021、CCAV 2026、DataCite 元数据：** 分别下载论文 PDF/元数据，用于核实方法与数据可用性；未把论文样本数当成已获得样本。[cite:15][cite:16]

所有保留字节的路径、大小、SHA-256 见 [下载清单](CHINA_EVIDENCE_DOWNLOAD_MANIFEST.csv)。大型 PDF 均位于被 Git 忽略的 `work/external/`，未加入提交。

### 3.2 仅实际访问摘要/元数据，未取得数据

- **漳江口 UAV 数据集：** DataCite/NESDC 元数据确认 10 张正射影像与 10 张互花米草 TIF、20 cm、WGS84/UTM50N、正射 1.7 GB、分类数据 10.7 MB；DataCite 许可为 **CC-BY-NC-SA-4.0**。公开页面与元数据已读，但匿名文件接口未给出有效清单，**未声称下载任何 TIF**。[cite:17]
- **Chen 2021：** 原文报告 2018 年 3–10 月手持 GPS 获得 **375 个野外点**，另有 339 个 SPOT6/Google Earth 判读点和 115 个文献点，整合抽稀后 676 个。坐标只见于图 1，未找到原始点表；没有对图进行数字化并冒充原始 GPS。[cite:15]
- **CCAV-10m：** 论文报告 2017–2018 野外调查、Trimble Juno 3D、DJI Phantom 4 RTK、10 m×10 m 样方及约 ±5 m 坐标；共 2,665 个地面真值点，其中互花米草 948 个，但混合文献与 Google Earth 判读点。DataCite 描述的是 2016–2023 年 10 m 年度栅格；原始样本表未定位/下载。[cite:16]
- **广东/广西盐沼遥感：** 只读到期刊摘要。摘要给出 2019 年底广东 327.96 ha、广西 1,312.02 ha 及“高分卫星+野外调查”方法；全文和点位未取得。[cite:14]
- **IOZ 标本：** 渲染页面读到福建宁德蕉城金蛇头村标本 `bjfuplant2443`、26.64245N/119.5771E、2018-04-26、采集/鉴定人李建宇、校对记录石娟；直接 HTTP 下载超时，因此未进入机器可读坐标表。[cite:20]
- **CVH 标本：** 物种列表可见 IGA、SG 等馆的多条互花米草记录，但详情页未返回有效字段，直接请求 HTTP 403；没有把列表行数当成已核验标本数。[cite:21]
- **九段沙 1997–2026 样本：** Figshare 页面说明样本标签来自已发表文献和遥感目视解译，而非野外确认；ZIP/API 下载返回 403，未取得坐标。即使日后获得，也必须先审计与 M4 管理单元及既有训练/评估产品的重叠，不能当作独立 GOLD。
- **全国防治/复发编码表：** Zenodo `00 Dataset and analysis result.xlsx` 已下载（36,571 字节），实际为 256 行“省+匿名站点 ID”的处理年份、次数、方式、复发等编码，**没有坐标或样点**，因此未加入逐点表。
- **中国滨海区湿地植物调查（2013–2017）：** 已通过 DataCite 解析到 `10.57760/sciencedb.iga.00342`，元数据记载地点、经纬度、海拔、土壤类型和植物种名，CC BY 4.0；但 ScienceDB 详情接口返回“无访问权限”（70001），匿名文件树为空，**未取得表格，也未声称其中有多少互花米草记录**。该集与 IGA 全国制图团队是否共享 validation plots 必须另查，不能直接当作独立真值。

### 3.3 明确失败的访问

Dryad `file_stream` 四个链接均返回同一份 6,985 字节 “Validating...” HTML，而非 CSV/XLSX；这些响应已改名为 `.invalid.html` 保留，未作为数据解析。Dryad 数据集 API 元数据成功（CC0），但整体下载端点返回 401；随后使用公开 Zenodo 镜像，未绕过验证或权限。CVH 详情 403、IOZ 一次超时、ScienceDB 猜测的版本/路径返回空或“未找到文件信息”，均记录在检索日志。

## 4. 分省检索与发现

| 区域 | 重点检索 | 实际结果与缺口 |
|---|---|---|
| **浙江** | 温州/乐清湾、洞头、台州/椒江、温岭、宁波/慈溪、杭州湾、舟山、嘉兴 | Ye 2025 六个土壤点；GBIF/iNat 六条；Xia/Shang 各种群点。省级调查、2023 温州 439 斑块/29,370 亩、2025 春季重点海湾调查和治理新闻只有汇总/地点，未公开小班。现有 N2-3/9/15/24/30 仍需原始空间数据。 |
| **福建** | 漳州/漳江口、泉州、莆田、宁德、福州、福清、福鼎、厦门；兴化湾/湄洲湾 | 漳江口 UAV 是最高价值待取资产；Ye 十点、22 条 GBIF 福建观察、Xia 莆田、Shang 两点和 IOZ 宁德标本线索。现有 N2-14 属广东，N2-23/29 需莆田/福清具体小班。 |
| **广东** | 湛江/雷州、珠海、台山、江门、阳江、潮州/饶平、汕头/澄海 | 湛江 UAV 四区、雷州 2025/2026 实地调查、Ye 两点、Xia 珠海、Shang 珠海/湛江。雷州调查与 N2-2/8/14/20 的粤东候选不相邻，不能跨区背书；粤东仍需饶平/澄海、汕头原始小班。 |
| **广西** | 北海、铁山港、廉州湾、丹兜—英罗湾、钦州茅尾海、山口红树林、北仑河口 | Ye 北海一点、Xia 北海一点、GBIF 铁山港一点；2023/2024 公报提供湾级面积和治理信息。北仑河口“未发现互花米草”的政协答复是缺席线索，但没有点/样线数据，不能据此为任意格生成负标签。茅尾海公报的主体是短叶茳芏/芦苇，不能当作互花米草 Presence。 |
| **江苏** | 盐城、响水、滨海、东台、连云港、灌河口、南通 | Xia 盐城与 Shang 盐城/连云港点；条子泥 2022 实验点和 2025 省级公报仅作线索。N2-10/16 需要 2023 治理前的实际斑块/日期，而非配额。 |
| **上海** | 崇明、东滩、奉贤、九段沙、长江口 | Ye 崇明/奉贤两点、Shang 崇明点、GBIF 奉贤点；九段沙 JDS-S 塔站坐标和东滩年度监测报告是后续线索。塔站代表观测下垫面，不是可直接勾画的验证多边形。 |
| **山东** | 黄河三角洲/东营、莱州湾、潍坊、烟台、日照、青岛 | 三条 GBIF/iNat、Xia 东营、Shang 东营；2023 省公报和治理报道未给原始样点。N2-25 的绣针河口/凤阳渔港仍需定位。 |
| **辽宁** | 丹东鸭绿江口、葫芦岛、辽河口、大连 | Xia 葫芦岛一点；全省 37 条河口排查和分布数据库只在新闻中被描述，未公开。N2-26 的 *S. anglica*/*alterniflora* 冲突未解决。 |
| **河北/天津** | 黄骅、丰南、曹妃甸、唐海、南排河口 | GBIF 唐山一点、Shang 唐海/天津、Xia 天津；2023 河北面积和 21 个沧州站位的论文线索待取表。 |
| **海南及其他** | 海口、儋州、三亚、西沙；台湾/香港 | 既有 GOLD 证据包的海南缺席结论未被本轮新点位推翻；没有获得可复核的海南新调查。香港仅 Xia 一点，不与大陆省份合并统计。 |

## 5. 独立性与历史使用审计

### 5.1 分层结论

| 来源族 | 与 CMSA/GEODATA/CM-SSM 的关系 | 不能忽略的污染/重复风险 |
|---|---|---|
| GBIF/iNaturalist | 观察记录，不是 EO 分类标签；未见共享栅格谱系 | GBIF/iNat 重复；公民鉴定和坐标精度不一；可能被其他全球产品/论文汇编使用；本项目未做照片复核 |
| Xia 2020 / Shang 2019 | 野外叶片采集和群体遗传研究，方法上独立于 national EO map | Liu 2023 `SA_GD` 是二次汇编；采样日期/原始不确定度缺失；不能排除点被后续生态位或产品训练使用 |
| Ye 2025 | 土壤配对采样，独立于 EO 制图 | 不是植被覆盖调查；采样日期缺失；<500 m 的成对样点不能扩张成 10 km 标签 |
| 湛江 UAV 2020–2022 | 地方保护区 UAV，传感器和处理链不同于全国 Landsat/S2 产品，**初步**独立 | 单研究、人工/阈值判读，未报告独立双人复核；作者/保护区数据是否进入其他全国产品尚未完全排除；无原始多边形 |
| 雷州 2025/2026 | 新的地方地面+UAV 调查，时间晚于本项目 2020 基准 | 可能与全国普查/保护地体系共享底图或人员；重复监测不是新的独立空间样本；坐标未公开 |
| 广西公报 | 地方监测，2024 现场信息具有新时间价值 | 2023 分布明确引用《全国互花米草调查报告》，其与 CMSA/GEODATA 的关系未知；面积不可当点位 |
| 漳江口 UAV | 初步属于独立地方 UAV 时间序列 | 尚未取得数据/方法全文核验；可能已被其他样本库或训练集使用 |
| CCAV-10m | 自有 Sentinel-1/2 + 实地采样，模型谱系看似不同于 CMSA | **生产者已用于训练/验证**，且混合文献和 Google Earth 点；必须做样本 ID、空间重叠和历史 split 审计，不能直接当独立测试 |
| GEODATA 2015、CMSA、CM-SSM | 既有参考/训练和评估宇宙的一部分 | **明确不计独立生态证据或 GOLD**；新文件名、新发布者不改变共享影像/样本/人工编辑的可能谱系 |

### 5.2 本仓库历史检索

对主要 DOI、GBIF/iNat ID 和来源名称做了仓库文本检索：未发现这些 GBIF ID 或论文 DOI 被本项目模型直接读取的证据。但 `dryad.c866t1gcg` 与 `dryad.9zw3r22mt` **此前已经出现在** [GLOBAL_SPECIES_DATA_ACQUISITION.json](../../../../docs/data/GLOBAL_SPECIES_DATA_ACQUISITION.json) 的 Dryad 线索列表中；这只是“曾被编目”，不能写成“从未接触”，也不能据此认定用于训练。仓库外的使用史、作者向其他产品提交样本的历史，以及与 consumed/reserve 栅格的空间重叠，仍需在获得坐标后用冻结的历史账本和隔离工具审计。

## 6. 优先获取计划（未提交任何请求）

机器可读的证据支持范围、所需字段和 EO 配套要求见 [EVIDENCE_DRIVEN_ACQUISITION_REQUESTS_CHINA.json](EVIDENCE_DRIVEN_ACQUISITION_REQUESTS_CHINA.json)。**没有提交购买、订单、GEE 任务、账号申请或作者联系。**

1. **P0 — 中国滨海区湿地植物调查（2013–2017）原始表。** DataCite 明确记载经纬度与物种字段；应由有权限的研究人员通过 ScienceDB 正常访问/申请流程取得，并首先过滤互花米草、核查采样方法、日期、CRS 和与 IGA 制图产品的样地重叠。当前详情接口无权限，不能绕过。
2. **P0 — Chen 2021 的 375 个 2018 野外 GPS 点。** 先区分野外、影像判读和文献三个子集；索取点 ID、日期、datum、误差和鉴定方法。获得后先查历史训练/评估重叠，再决定能否作为独立验证。
3. **P0 — 漳江口 2013–2022 UAV 分类 TIF。** 由具备机构身份的人员按 ScienceDB/NESDC 流程获取（如需用途声明），保存许可快照、精确日期、精度评估和原始分类方法；只先取约 10.7 MB 分类数据，1.7 GB 正射影像按需获取。
4. **P1 — Ye 2025 的采样日期与成对样地几何。** 21 个点可用于现场核查，但需取得日期、GPS 误差、互花米草斑块边界/照片；不要把土壤点直接扩成多边形。
5. **P1 — 雷州/湛江/饶平—澄海的调查小班和 UAV 多边形。** 雷州站、湛江保护区和论文作者是合理的正式联系渠道；优先粤东 N2-2/8/14/20 的实际小班，因为本轮新点均在粤西/其他省。
6. **P1 — 广西 2023/2024 监测站位和全国普查原始图斑。** 先查清《全国互花米草调查报告》与 CMSA/GEODATA 的作者、样本和影像谱系；未查清前只能作政府汇总线索。
7. **P2 — Xia/Shang 采集日期、Shang 补充表、凭证标本。** 这些适合 presence-only 或种群核查，不能在没有样方/覆盖边界时转成 IoU 标签。
8. **HOLD — CCAV、九段沙样本与 2026 管理产品。** 先完成训练/评估使用史、空间去重和来源列审计；2026 管理时间序列的参考像素也不能因 CC BY 或“新发布”就视为独立真值。

EO 原则：优先使用与实测日期匹配的既有 Sentinel-2/Landsat 公共档案，记录产品 ID、获取时间、云/潮位和原生分辨率；不购买新数据、不做全国导出。若只有 2020 影像而调查在 2024–2026，只能作历史变化背景，不能声称同期验证。

## 7. 给 orchestrator 的合并说明

- 中国专用注册表采用既有全球核心列（`id, source, portal, URL, region, country, species_taxon, native_or_invasive, evidence_grade, geometry_type, n_records_or_area, survey_years, confirmation_method, crs, resolution_or_precision, license, download_status, local_path, sha256, dedup_note, caveats`），并增加 `region_scope`、访问状态、原始来源、调查方法、日期/空间确定性、FIELD vs IMAGE、独立性、历史使用和父记录列。
- 21 行中 CE-CN-020/021 是为明确排除而保留的既有 EO 参考族，**不是新独立证据**；合并时应保留该语义。
- 未创建或修改 `INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv`，以避免与国际工作流冲突；本文件可整体作为 China append chunk。
- 所有 reviewer 字段为空；没有编造审稿人、批准、下载、物种 ID 或 SHA-256。

## Sources

1. [GBIF China occurrence API query](https://api.gbif.org/v1/occurrence/search?taxonKey=9394776&country=CN&limit=300)
2. [GBIF Taiwan occurrence API query used for Fujian-labelled subset](https://api.gbif.org/v1/occurrence/search?taxonKey=9394776&country=TW&limit=300)
3. [iNaturalist observations API](https://api.inaturalist.org/v1/observations/120854904)
4. [Xia et al. 2020, Frontiers in Genetics](https://doi.org/10.3389/fgene.2020.00284)
5. [Shang et al. 2019, Frontiers in Plant Science](https://doi.org/10.3389/fpls.2019.01467)
6. [Liu et al. 2023, Dryad genetic/soil dataset](https://doi.org/10.5061/dryad.9zw3r22mt)
7. [Li et al. 2024, phenotypic traits dataset](https://doi.org/10.5061/dryad.c866t1gcg)
8. [Ye et al. 2025, Wetland Science](https://doi.org/10.13248/j.cnki.wetlandsci.20240233)
9. [张苇、王静 2023，桉树科技](https://doi.org/10.13987/j.cnki.askj.2023.03.007)
10. [雷州森防简报 2025 年第 10 期](http://www.leizhou.gov.cn/zjlzlyj/gkmlpt/content/2/2100/mpost_2100113.html)
11. [雷州 2026 年秋季普查](http://www.leizhou.gov.cn/zjlzlyj/gkmlpt/content/2/2210/mpost_2210757.html)
12. [2023 广西海洋生态预警监测公报](http://hyj.gxzf.gov.cn/zwgk_66846/hygb_66897/hyzhgb/P020240607368081643055.pdf)
13. [2024 广西海洋生态预警监测公报](http://hyj.gxzf.gov.cn/zwgk_66846/hygb_66897/hyzhgb/P020260104392539318375.pdf)
14. [董迪等：广东和广西滨海盐沼遥感调查与分析（摘要）](http://haiyangkaifayuguanli.com/wap/ch/reader/view_abstract.aspx?file_no=20230508&flag=1)
15. [陈思明 2021：互花米草在中国沿海的潜在分布](https://doi.org/10.19741/j.issn.1673-4831.2021.0509)
16. [Li et al. 2026, CCAV-10m, ESSD](https://doi.org/10.5194/essd-18-2907-2026) and [ScienceDB product](https://doi.org/10.57760/sciencedb.31077)
17. [漳江口 UAV 数据集，ScienceDB](https://doi.org/10.57760/sciencedb.o00119.00069)
18. [GEODATA 2015 中国互花米草产品（既有参考族）](https://doi.org/10.12041/geodata.65372070926827.ver1.db)
19. [2023 年广东省外来入侵物种普查通报](https://lyj.gd.gov.cn/news/forestry/content/post_4331383.html)
20. [IOZ 标本 bjfuplant2443](http://museum.ioz.ac.cn/iad/View/Site/SpecimensDetail.aspx?SpecimenId=894&l=7)
21. [CVH/PlantPlus 米草属标本列表](https://www.plantplus.cn/cn/sp/Spartina?t=b)
