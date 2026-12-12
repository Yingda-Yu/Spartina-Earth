# Phase IX P0 A3 — international species-specific ecological evidence update

检索执行：2026-12-12 UTC（任务日期 2026-12-13） · 分支 `reboot/spartina-earth-m2-7-repair` · 基线 HEAD `517009b48eb3f5ab1a02c28bc5c100b716de152c`。

范围仅为国际区域；未修改 China-specific 输出、`GOLD_PHASE_IX_PROGRESS.csv`、旧全球注册表、旧去重表或 GOLD 注册表。未采集新 EO、未购买数据、未接触 protected cohort、未运行模型推断。

## 1. 结论摘要

本轮形成 **19 条新的来源/候选记录**：**S1=0、S2=4、S3=1、S4=4、S5=1、S6=9**。其中 8 个主数据/报告文件或数据包实际下载并检查；其余 11 条仅取得元数据、目录、网页全文或搜索摘要，主数据未下载，不能计作已获得的物种记录。

最重要的新增可核查证据是：

- **US Gulf / Texas**：USGS 2024 年 *S. alterniflora* 样方 CSV，170 个样方中 **40 个**在物种 1–5 列出现该种，带 NAD83 UTM 15 坐标、盖度和高程，CC0。属于 S2 点样方，不是分割多边形。[cite:1]
- **UK / Strangford Lough**：DAERA/DASSH 数据包实际含 **3,652 条 *S. anglica* occurrence**，全部为 `Present`，并链接事件坐标；另有 7,306 个 event 行，不能误报为 7,306 个物种 occurrence。[cite:2]
- **Korea / Japan**：取得田野样线、无人机植被图、DNA 复核和面积报告的全文；原始 GIS/掩膜未取得，因此是受限 S2 文献证据。[cite:3][cite:4]
- **Australia / Tasmania**：取得 Derwent Estuary 1995–2016 年调查与控制综述；无原始 GIS，属受限 S2。[cite:5]
- **SF Bay**：取得 ISP 2023–2024 双年报告全文，补充调查方法和管理时间线；它与既有 ISP S4 产品同源，**不是独立验证，也不是新 S1/S2 多边形**。[cite:6]

**没有发现可辩护的新 S1 候选。** 样方、occurrence、PDF 地图、管理单元、UAV 正射和 ExG 植被分类都没有达到“本项目控制下、物种级、可直接分割的标签”要求。

## 2. 等级与分类口径

沿用 Phase V/H5 和 Phase VI 的定义，并记录本轮映射理由：

| 等级 | 本轮采用的含义 |
|---|---|
| S1 | 本项目控制下的物种级分割标签；本轮仍为 0。 |
| S2 | 专家/田野物种证据，包括实际样方、样线、调查图或有明确空间单元的物种调查；可能受许可、精度、原始 GIS 缺失限制。 |
| S3 | 物种 occurrence/presence 点；不得扩展为覆盖多边形、已验证 absence 或像素标签。 |
| S4 | 管理、处理、项目统计和时间线；处理面积不等于现存物种分布。 |
| S5 | 通用 marsh/生境/底质背景，永作物种真值。 |
| S6 | 仅元数据、属级、未解决分类、未取得数据体或其他未核实候选。 |

分类分别保留 *S. alterniflora*、*S. foliosa*、*S. anglica*、*S. maritima*、*S. × townsendii*、*S. alterniflora × foliosa*、*S. densiflora × foliosa* 和 *S. densiflora*。旧 GBIF accepted name（如 *Sporobolus alterniflorus*）只作为同义名背景，新表保留来源原始名称。本轮没有新增经核实的 *S. maritima* 或 *S. × townsendii* 来源行，也没有把旧 GBIF 记录改写成这些类群的新证据。

韩国存在未解决冲突：2022 年 GEO DATA 论文将 Ganghwa 材料标为 *S. anglica*；2023 年 Aquatic Invasions 论文称 Ganghwa/Jindo 经 total genomic DNA 研究改为 *S. alterniflora*，但所引 Hong 未发表数据和序列未取得。[cite:3][cite:19] 两行均保留，不合并、不替任何一方裁决。新西兰 Whangapoua 报告只鉴定到 *Spartina* spp.，不得自动写成 *S. anglica*。

## 3. 分区域搜索与更新日志

### 3.1 US Atlantic native populations 与 US Gulf

检索了 Data.gov、USGS、NPS IRMA、NOAA NCEI、GCE-LTER/EDI、ORNL DAAC，以及 native-range vegetation plot 线索。

- **Texas / Murphree（获得数据，S2）**：DOI `10.5066/P1JGWARP`。USGS 元数据确认 0.25 m² 样方、逐物种盖度、RTN/GNSS 高程、NAD83 UTM 15 坐标和 CC0。实际 CSV 170 行；Oystergrass 类 40 行，其中 37 行 *S. alterniflora* 为 Species 1、3 行为 Species 2。[cite:1] 无逐行日期，只知道采集于 2024 年 4 月末至 5 月初；不得编造具体日期或水平误差。
- **Georgia / GCE（S6）**：`PLT-GCET-0802a` 元数据和 EML 已取得，schema 含 `Cover_spa`、GPS 和 0.5 × 0.5 m 样方。页面宣称 59 sites、7,194 records，但 CSV/TXT 均 302 跳转 `datalogin.asp`，PASTA 也返回 403；因此没有检查任何数据行，也未把宣称记录数计入新 occurrence。[cite:11]
- **Chesapeake / Swan Island（S6）**：NCEI 元数据说明 80 个固定样点、2018 与 2020–2023 调查及物种相对丰度；OAS/FTP 下载遇到 403/超时。data.gov 的 CC0 字段与 `accessLevel=non-public`、`otherRestrictions` 并存，再分发权限必须先澄清。[cite:13]
- **New York / Jamaica Bay（S6）**：目录确认 25 个 2014 年植被/高程 GIS ZIP 和 20 m 网格；NPS IRMA 连接超时，未检查物种字段。20 m 是采样网格间距，不是坐标精度。[cite:14]
- **Louisiana / Delta-X（S6）**：指南确认 2021 年春/秋、0.25 m² 样方、坐标和 `dominant_species` 字段；未获得真实文件 URL，猜测的 public paths 返回 404。该 404 不代表 authoritative package 中没有文件。[cite:15]

### 3.2 SF Bay historical invasion、native *S. foliosa* 与管理

- 下载并检查 ISP **2023–2024 Monitoring and Treatment Report**（2025-07，124 页）。报告确认精细 inventory 已从网格扩展到 points/lines/polygons，并区分 net area 与 treatment area；这些仍是项目调查/管理口径，不能自动转为分割标签。[cite:6]
- 该报告 URL 已在 2026-11-28 进入 `docs/atlas/GLOBAL_TRANSFER_DATA_INVENTORY.csv` 与 V2 叙述，故本轮贡献是全文下载和方法核对，不是“发现独立新来源”。它与 GE-144–149 的 ISP 产品同源。
- **Fall 2025 update** 经网页读取：记录 North Marsh、Novato、Hamilton、Pacheco 和 Pond R4 等新动态；Pond R4 至少一块 *S. alterniflora* 经遗传验证，另 18 块在发文时仍待结果。[cite:7] 不得把待定斑块提前定为纯种或杂交种。
- **China Camp（S6）**：USGS `10.5066/F7HM56MX` 是本地 *S. foliosa* 1 m 样方盖度数据的高价值候选；目录许可为 public domain，但 CSV 请求超时/502，未取得行数据。[cite:12] 标题写 2013–2014，实际植被调查为 2015-01-23、2016-06-06，叶测量延续至 2017；两个时间字段均保留。

### 3.3 Willapa Bay 与 Washington

- **Willapa Benthic Cover 1995（S5）**：实际下载 ZIP/GPKG，739 biotic、284 geoform、1,121 substrate 面。属性仅见海草、Emergent Wetland、Marsh Platform、底质等；三个图层全部文本中 `Spartina`/`alterniflora` 命中为 **0**。因此它不是 1995 年 *S. alterniflora* 分布证据，更不能用于当前物种验证。[cite:10]
- **WSDA 2010 报告（S4）**：网页全文确认 Willapa 2010 年少于 18 solid acres、2009 年约 85 solid acres，以及 2011 年少于 7 acres 的**预测**。[cite:8] 这些数字不是纯 *S. alterniflora* 分布，也不是像素标签；预测未写成观测。PDF 二进制因直连超时未保存。
- **WSDA 当前页面（S4）**：仅搜索摘要显示全州 2025 年 6.4 solid acres；全文连接超时，未据此推断 Willapa 或“根除”。[cite:9]
- 仍未取得 WSDA 的站点级 survey/treatment GIS。旧 H5 关于开放数据Feed无 Spartina 数据集的结论未被本轮推翻。

### 3.4 Europe

- **Strangford Lough / DAERA（S3）**：DASSH ZIP 已下载并逐表检查。`survey.csv` 许可为 OGL，data.gov.uk 指向 OGL v3；3,652 条均为 *S. anglica*、`Present`，鉴定人为 DAERA Marine Division 的 Dave Allen，`TaxonDeterminationConfidence=Certain`，但 `TaxonDeterminationQC=Unknown`，`samplingProtocol=Unknown`。[cite:2]
- 事件日期统一为 `2019-11-01`，可能是批量/模糊日期；没有 `coordinateUncertaintyInMeters`，8 位小数仅为存储精度。全部记录 `TaxonDetermination_RestrictedRecord=0`，但再分发仍须保留 OGL 署名及来源链。
- 未重新执行 GBIF occurrence/download，未声称新的 GBIF DOI。NBN、ScienceBase 等旧阻塞没有通过本轮新增访问解除。

### 3.5 Australia / New Zealand

- **Tasmania / Derwent（S2）**：报告含 1995–2016 年分区调查、处理面积、热点和 2017–2020 轮查计划。计划调查区不是实际物种分布；处理面积也不是总存活面积。[cite:5]
- **Tasmania CFEV（S6）**：文档明确描述 2003 年小点（3 或 5 m²）和连续草甸 polygon，以及后来的“盐沼邻近有无”派生评估；未找到并下载原始空间层。相关 CFEV Wetlands 的 CC BY 3.0 AU 不能自动套用至独立 Spartina 源层。[cite:18]
- **Whangapoua（S6）**：报告确认地面验证后在 PDA 航拍图上勾绘植被 polygon，并提及伴随 digitised aerial maps；但物种仅为 *Spartina* spp.，GIS 未取得，照片 GPS 附录不是物种 occurrence。[cite:17]
- **Otago（S6）**：服务目录列出 Spartina point/line/polygon 层（45–47），但主机后续连接无路由/超时，字段、记录数、日期和许可均未知。[cite:16]

### 3.6 Korea / Japan

- **Korea 2015 调查（S2）**：论文给出 12 条 15 m 宽样线、无人机植被图及 Buno/Dongmak/Namdong-ri 的面积；2015 年面积分别为 2,245、8,738、6,263 m²。[cite:3] 原始 GIS 未取得，论文图不能直接当作机器可读真值。
- **Korea 2022 UAV（S6）**：文章和附录确认 2022-05-28 飞行、0.92 cm 原始 GSD、上传产品 25 cm、WGS84/UTM52N 和 CC BY-NC；ExG/Jenks 只分离植被与泥滩，且地上部被刈割、部分斑块覆盖黑塑料，2,628.3 m² 被作者明确认为低估。[cite:19] 没有下载到物种掩膜，因此不是 S1。
- **Japan / Ohno River（S2）**：2019 年 5 月目视调查并做 DNA 复核，设 56 个无人机点，2021 年继续全河调查；报告给出 2014–2021 面积序列。[cite:4] 其中部分早期数字转引未发表环境省报告，本轮只核实“报告如此转引”，未独立核实原始政府值。原始 colony GIS 和序列未取得，报告无明确开放再分发许可。

## 4. 去重、独立性与既往使用

可选摘要：`INDEPENDENT_ECOLOGICAL_EVIDENCE_DEDUP_SUMMARY_PHASE_IX.csv`。

- 旧 `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` 仅作只读比较：27,540 个 kept-primary 记录。
- Murphree 170 个样方由 EPSG:26915 转为 WGS84 并按 5 位小数坐标比较，**0 个精确坐标碰撞**；该 CSV 无逐行日期，因此未做日期过滤。
- DASSH 3,652 个 occurrence 按 5 位小数坐标 + 日期比较，**0 个碰撞**（*anglica* 子集和任意物种集合均为 0）。因日期可能为批量值、坐标精度未知，这只是首轮筛查；DASSH/Marine Recorder 仍可能与 GBIF/NBN 同源，合并前必须核对 event/occurrence ID。
- ISP 两行明确标为 **same program / not independent**。WSDA 也与 Phase III 的 Willapa 管理叙述同族。
- 除 ISP 双年刊外，主要新 DOI/物品 ID 未在旧注册表、Phase VI/VIII 国际报告、管理注册表和 transfer inventory 的文本检索中命中；这不等于穷尽所有历史使用。

旧文件校验值在写入前后保持一致：

| 文件 | SHA-256 |
|---|---|
| `docs/data/GLOBAL_SPECIES_EVIDENCE_REGISTRY.csv` | `7d7178943a3b1a8c10b410aa4296107ca8390064eb75a93fc49b1720071596f1` |
| `GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv` | `ce6b9ecc43411267131d9214f9739f3528bade8184ba48d2a533eaaed5a75929` |
| `GOLD_EVIDENCE_REGISTRY.csv` | `c4ca78041c41e76f610bee26e5acd4fcc897709c8325e765026dce7e5dc76951` |

## 5. 实际下载与校验

原始字节位于被 `.gitignore` 忽略的 `work/external/international_species/phase_ix_a3/`，不随本次 Git 提交；CSV 记录路径和实测 SHA-256，供同一工作区复核。主要文件：

| ID | 文件 | SHA-256 |
|---|---|---|
| 001 | `usgs_murphree/VegetationCover_ElevationData.csv` | `26adf300f0e891e5dc17ce50a5b4370f2c61d25ebc8e22ddf8a410bb5889b038` |
| 002 | `marpamm_dassh.zip` | `8bdc87bf091dfc7f568f5166a247c231fb38f3956556a3f4fec7dd323f3de57c` |
| 003 | `korea_2023_ai18_104556.pdf` | `5a65896951c5ac0a0d708f293e99b5af06ca6169dcd410ca6874d8301a78149f` |
| 004 | `japan/kumamoto_ohno_spartina_report.pdf` | `00b06c4971916f5ce7267bca02f0aa0888039220178e003d8818a8b435a00a04` |
| 005 | `tasmania_derwent_ricegrass_2017.pdf` | `93dc1c9568045dd0029bc87f2cf3e4fba6d293bc05ecf8fa996aa9ff0884c26a` |
| 006 | `isp_2023_2024_biennial.pdf` | `8e98a0b059e795717492baeccc1a2b35750a6285747ad4fdb41f45ab50d4d40f` |
| 010 | `noaa_willapa_1995/willapa_bay_1995.zip` | `f31312bcb0ae8c2d6d835b7f7ba7ea26c7c2d675fb91ee3d2631b858b1d81dd0` |
| 017 | `waikato_whangapoua_2013.pdf` | `ed9892939173026c3fd6d617a71934a83f4679f2b8df2b2fd10f90cb9eb6f329` |

Willapa 解包 GPKG 的 SHA-256 为 `ec537290e0395b5120472ae7b68377e40c54819e596e8051d161a6fb58961b8d`。PDF 转出的 `.txt` 另记 `derived_text_*`，不冒充原始元数据。GCE 下载失败产生的 HTML 已改名为 `.login.html`，不会被误认为 CSV 数据表。

## 6. 阻塞与下一步优先级

1. **GCE / Swan Island / Jamaica Bay / China Camp**：取得真实 CSV/ZIP 后才可从 S6 升级；优先 China Camp（本地 *S. foliosa*）和 GCE（native *alterniflora* 样方）。
2. **Willapa**：需要 WSDA 站点级 survey/treatment GIS 或公共记录回复；NOAA 1995 benthic layer 不能替代。
3. **Otago / Tasmania / Waikato**：定位原始 Spartina 点、线、面及许可，区分观察、混合群落和处理足迹。
4. **Korea**：先解决 Ganghwa 分类冲突，再获取原始样线图/UAV 分类；否则不得作为任一物种的验证真值。
5. **Japan**：请求原始 colony GIS、DNA 证据及未发表环境省报告；许可未明确前只内部研究使用。
6. 所有 occurrence 仍只是 presence；没有 verified absence、没有 points-to-polygons、没有 international segmentation metric、没有 treatment causality。

## Sources

- [cite:1] USGS, J.D. Murphree vegetation cover and elevation, Texas 2024: https://doi.org/10.5066/P1JGWARP
- [cite:2] DAERA/DASSH, MarPAMM Spartina records: https://doi.org/10.17031/69773f2086a28
- [cite:3] Kim et al. 2023, Korean west-coast *S. alterniflora* distribution: https://doi.org/10.3391/ai.2023.18.3.104556
- [cite:4] Matsuda/River Foundation, Kumamoto Ohno River report: https://www.kasen.or.jp/wp-content/uploads/2024/03/d359e6bd2013c5636fc9d32f2ddaa393.pdf
- [cite:5] Derwent Estuary Program, rice-grass survey/control review 2017: https://www.derwentestuary.org.au/assets/Derwent_Estuary_Rice_Grass_Report_2017.pdf
- [cite:6] ISP 2023–2024 Monitoring and Treatment Report: https://spartina.org/wp-content/uploads/2025/10/2023-2024-ISP-Biennial-Report.pdf
- [cite:7] ISP Fall 2025 Update: https://spartina.org/2026/02/fall-2025-update/
- [cite:8] WSDA 2010 Spartina Eradication Progress Report: https://cms.agr.wa.gov/WSDAKentico/Imported/328-SpartinaReport2010.pdf
- [cite:9] WSDA Spartina program page: https://agr.wa.gov/departments/insects-pests-and-weeds/weeds/spartina
- [cite:10] NOAA, Willapa Bay Benthic Cover 1995: https://marinecadastre.gov/downloads/data/benthic/willapa_bay_1995.zip
- [cite:11] GCE-LTER, PLT-GCET-0802a: https://doi.org/10.6073/pasta/86f24783eb89fd8c44892eb87da9d401
- [cite:12] USGS, China Camp vegetation characteristics: https://doi.org/10.5066/F7HM56MX
- [cite:13] NOAA NCEI accession 0304076, Swan Island: https://doi.org/10.25921/bcsk-vv09
- [cite:14] NPS IRMA 2259536, Jamaica Bay 2014: https://irma.nps.gov/DataStore/Reference/Profile/2259536
- [cite:15] ORNL DAAC, Delta-X vegetation structure: https://doi.org/10.3334/ORNLDAAC/1997
- [cite:16] Otago Regional Council, Spartina feature-service group: https://gisdata.orc.govt.nz/arcgis/rest/services/accela/OtagoMappingPPlantDEV/MapServer/45
- [cite:17] Waikato Regional Council, Whangapoua vegetation survey: https://www.waikatoregion.govt.nz/assets/WRC/TR201338.pdf
- [cite:18] Tasmanian CFEV, *Spartina anglica* attribute documentation: https://wrt.tas.gov.au/cfev/docs/ref/Spartina+anglica+rice+grass.xhtml
- [cite:19] Kim et al. 2022, Ganghwado UAV/LiDAR dataset: https://doi.org/10.22761/DJ2022.4.2.001
