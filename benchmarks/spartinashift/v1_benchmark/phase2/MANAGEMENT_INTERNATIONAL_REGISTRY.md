# MANAGEMENT & INTERNATIONAL EVIDENCE REGISTRY — Notes

Phase III deliverable 19. Data: `MANAGEMENT_INTERNATIONAL_REGISTRY.csv`
(13 entries: 9 management + 4 international). All entries from real
public sources retrieved 2026-11-30; nothing invented; precision and
license recorded per entry. Companion: GOLD evidence packs
(`GOLD_SITE_EVIDENCE_PACKS/`, 30 China-coast sites) and the Phase I
governance ledger (`docs/governance/MANAGEMENT_EVENTS_LEDGER_V1.csv`,
still 0 VERIFIED_EVENT rows with polygon geometry).

## 1. Management evidence — key structural finding

The record separates cleanly into THREE precision tiers, and the
registry enforces the separation:

1. **Policy tier (M1, M2)** — the national 专项行动计划 (2022–2025) and
   the 2025 completion report (146万亩 ≈ 97,333 ha cleared nationally).
   High authority, zero geometry. These anchor interpretation but are
   NOT spatial events.
2. **Project-approval tier (M3, M4)** — Shanghai Chongming N-coast
   (4,408 ha total; 刈割+围淹 4,231.03 ha) and Jiuduansha NNR (7,161 ha
   across zone-specific methods). Concrete areas + localities +
   methods; polygons not published, but reserve/project footprints are
   independently obtainable. **These are the strongest China-side
   VERIFIED_SPATIAL_EVENT candidates** — before/after S2/L8 coverage
   exists for both.
3. **Aggregate work-report tier (M5, M6)** — Jiangsu city-level
   cumulative figures (9,805 亩; 10万余亩) with method detail but no
   geometry.

International side: Willapa Bay (M7/M8 — peer-reviewed + WSDA annual
acre series, ~3,600 solid ha peak infestation, mandated eradication
since 1994) and San Francisco Bay ISP (M9 — annual 40,000–70,000-acre
mapped surveys with dated treatment; the best-documented program with
georeferenced monitoring).

**Admission rule (unchanged from Phase I):** an event enters the
ledger as VERIFIED_EVENT only with a real treatment footprint
(polygon or authoritative point + method + date). M3 and M4 are the
first candidates that can plausibly clear that bar via footprint
reconstruction from NNR/ecological-redline boundaries; they are
recorded as candidates, not verified — no artificial treatment
boundaries are created.

## 2. International evidence — key findings

- **GBIF** is the only bulk-downloadable international label source
  (occurrence download DOI 10.15468/dl.azcqgm, CC BY-NC 4.0 sample;
  species taxon page confirms introduced status per GRIIS for China,
  Brazil, Australia). **Point occurrences = WEAK-tier labels** under
  `DATA_LICENSE.md`; usable for presence screening and weak-positive
  mining, NOT for segmentation supervision, and NC terms constrain
  training use.
- **Spartina anglica in Europe** (UK/NL): documented invader with
  active control programs (Cromarty Firth SSSI); NBN Atlas is the
  identified follow-up download target (license TODO_VERIFY — no
  assumed license, per data policy).
- Herbarium records (CC0, Europeana/Naturalis) are pre-EO-era point
  documentation — provenance value only.
- BC working group documents an early-detection/manual-removal regime
  — scientifically complementary (small-population dynamics) to the
  large-infestation regimes of China/USA.

**Cross-region transfer claim discipline (per mandate):** no
international transfer performance is claimed anywhere; these
registries establish *label availability and EO compatibility*, which
is the precondition for any future matched evaluation after support
expansion.

## 3. Follow-ups (recorded, not started)

- TODO_VERIFY: NBN Atlas S. anglica download license; ISP GIS layer
  download path; M3/M4 footprint reconstruction from published NNR /
  ecological-redline boundaries.
- None of these blocks any current deliverable.

## G1 verification record (2026-12-04, Phase IV)

Both project-approval-tier events were re-verified by fetching the primary
sources:

| entry | document | approval date | cleared area (verified) | status |
|---|---|---|---|---|
| M3 | 沪绿容〔2024〕149号 — 关于崇明北沿湿地互花米草综合防治工程实施方案的批复 (shanghai.gov.cn) | **2024-04-11** (printed 2024-04-15) | 4,408 ha total = 刈割+围淹 4,231.03 + 翻耕深埋 327.29 + 管袋覆盖遮荫 225.33 + 挖根清除 22.37 ha; investment 630.98M CNY; zone 崇启大桥→六滧港 north-Chongming tidal flat | **G1-VERIFIED** (areas exact-match registry) |
| M4 | 沪绿容〔2024〕117号 — 上海市九段沙湿地国家级自然保护区互花米草治理项目实施方案的批复 (lhsr.sh.gov.cn PDF) | **2024-03-19** (printed 2024-03-26) | 7,161 ha total = 刈割+围淹 ≈1,562 + 药剂(高效盖草能 ≈3,123 / 抗米净 ≈2,476); replanting 1,508 ha; investment 1,123.88M CNY; zones 江亚南沙/上沙/中下沙 | **G1-VERIFIED** (areas exact-match registry) |

Pre-treatment baseline coverage already landed (pilot83, year 2020, QA PASS):
Chongming north-coast cells R00348-C00155 (27.97 km²), R00348-C00156
(15.52 km²), R00348-C00157 (6.68 km²) — full S1+S2 2020 products on disk;
Jiuduansha-adjacent cells R00342-C00158 (7.93 km²) and R00341-C00158
(6.56 km²) also landed. Both events therefore have **archive-consistent
before/after potential**: 2020 baseline (landed) vs post-2024 (requires new
acquisition, not yet requested — Owner gate applies).

Treatment polygons remain unpublished (project-level geometry only);
zone-level attribution for M4 is feasible via the public NNR boundary.

**Semantic caveat (Phase V P0 correction): approved project area is NOT
the treated Spartina area.** The M3/M4 figures above are project-approval
areas from the批复 documents — they bound the project footprint, not the
Spartina-covered area actually treated at treatment time, nor the area
where Spartina was actually removed (project areas include native-vegetation
zones, tidal flats, and replanting areas such as M4's 1,508 ha). Approval
dates are likewise not treatment dates. Any before/after ecological
comparison (G2/G4) must derive treated footprint from observation evidence
or published implementation records, never from the approval totals.

## G1 deep-dive addendum (2026-12-06, Phase V)

Deep excavation of the two project-approval-tier events from primary/public
sources. Companion: `G1_DEEP_DIVE_SOURCES.json` (all consulted URLs with
HTTP status). Every claim below carries [source URL, accessed 2026-12-06].
Figure-type discipline per mandate: **APPROVED** (批复 figures) /
**REPORTED-PROGRESS / REPORTED-FINAL** (implementation/completion figures
from government self-evaluation or news) / **COVERAGE** (Spartina-covered
area), kept explicitly separate. No polygons were fabricated.

### M3 — Chongming north coast 崇明北沿湿地互花米草综合防治工程 (沪绿容〔2024〕149号)

**M3-A. Approval & project structure (extends Phase IV verification)**

- Full PDF (批复 + attached 评估报告, 沪投咨评函〔2024〕203号, printed
  2024-04-03; 批复 footer 印发 2024-04-11) fetched. Project area lies in
  长江刀鲚水产种质资源保护区; 建设单位 崇明区林业站; approved investment
  63,098.02万元 (工程费 54,595.34 / 其他 5,498.01 / 预备费 3,004.67万).
  [https://lhsr.sh.gov.cn/cmsres/99/9917877760a34aa2910cf6fda7c0eff7/2e37dcf62e2c87ef7d7c517a857ab9e2.pdf, accessed 2026-12-06]
- Post-evaluation modified targets: 2024年度全面启动建设; **2025年底前全面
  完成除治约4,408公顷, 清除率>95%**. The original draft's consolidation
  works (本土盐沼植被恢复约1,350 ha, 滩面微地形塑造约88.88 ha, 潮沟营造约
  155 ha, 围堰153.31 km) were REMOVED from this project per the evaluation
  (deferred to later wetland-restoration projects) — so M3 as approved is
  eradication-only; replanting 1,350 ha is NOT in the approved budget.
  [same PDF, accessed 2026-12-06]
- Approved schedule (modified plan): 施工总工期 18 months, 施工期
  **2024-07 至 2025-12**, 跟踪评估期同期 (the pre-evaluation draft had
  除治期 2024-03~2025-06, 30 months). Technical detail: 围堰 5级,
  顶高程4.90–5.25 m, 充泥管袋结构 (+塑钢板桩分隔堰); 秸秆填埋坑开挖4 m /
  填埋2 m / 覆土2 m; 翻耕深埋翻根深度0.5 m; 施工便道36,497 m; 围堰填筑
  采用内部取土外加脱水剂方案. [same PDF, accessed 2026-12-06]
- District-level 作业设计批复 沪崇绿容〔2024〕81号 (成文2024-08-28):
  区域总面积约5,309 ha, 实施范围总面积4,975.72 ha, 除治总面积约4,408 ha;
  项目总投资估算63,095.72万元 (工程费54,278.89万). 依据 沪府办〔2023〕16号
  与 沪绿容〔2024〕93号.
  [https://shcm.gov.cn/govxxgk/qlhsrj/2024-09-11/6104535f-2e37-496d-aa0c-4fcec9e08de1.html, accessed 2026-12-06]

**M3-B. Contractors / machinery (REPORTED, procurement records)**

- 一标 (标段C01): 中标人 上海园林绿化建设有限公司 + 上海水务建设工程
  有限公司, 中标价 11,078.3207万元, 中标日期 2024-10-16; 招标人 上海市
  崇明区林业站; 招标代理 上海卓引建设工程咨询有限公司.
  [https://www.shexgrp.com/jyzx/001001/001001001/001001001003/20241016/8054324.html, accessed 2026-12-06]
- 二标 (标段C02): 中标人 上海市水利工程集团有限公司 + 上海市园林工程
  有限公司, 中标价 20,406.5837万元, 中标日期 2024-10-16.
  [https://www.shexgrp.com/jyzx/001001/001001001/001001001003/20241016/8054300.html, accessed 2026-12-06]
- 财务监理服务 中标(成交)结果公告 2024-05-21 (中国政府采购网, snippet
  verified, not fully fetched).
  [http://www.ccgp.gov.cn/cggg/dfgg/zbgg/202405/t20240521_22156186.htm, accessed 2026-12-06]

**M3-C. Treatment dates & area progress (APPROVED vs REPORTED)**

- APPROVED除治面积 4,408 ha = 刈割+围淹 4,231.03 / 刈割+翻耕深埋 327.29 /
  刈割+管袋覆盖遮荫 225.33 / 刈割+挖根清除 22.37 (near-shore high flats /
  cofferdam-projection / tidal-creek patches).
  [https://lhsr.sh.gov.cn/cmsres/99/9917877760a34aa2910cf6fda7c0eff7/2e37dcf62e2c87ef7d7c517a857ab9e2.pdf, accessed 2026-12-06]
- **Actual treatment start: 2024年12月中旬** (审批含用岛/用海/防洪/红线
  专题论证耗时, 2024年度面积目标未完成). [2024年度整体绩效自评报告,
  https://www.shanghai.gov.cn/cmsres/fb/fbc719c493424312b73bf243165ceca4/51d74e50f59062af504e2fc4e8447363.pdf, accessed 2026-12-06]
- Progress 2025-09-02: 工程已完成围堰区域内互花米草除治总量的 **80%**,
  "至今年底逐步拆除围堰，完成除治任务"; states 开工于2024年12月.
  [https://www.shcm.gov.cn/xwzx/002001/20250902/71de760b-dcb4-46cb-b6c4-7d92c740f1a5.html, accessed 2026-12-06]
- **REPORTED-FINAL (2025年度整体绩效自评报告, published 2026-08-18):**
  2025年构筑围堰堰体150公里, 互花米草淹水时长达6个月, 完成崇明北沿区域
  **4,408公顷**互花米草治理; 两项目合计灭除12,242 ha; 除治率≥95%;
  绩效自评100分. [https://lhsr.sh.gov.cn/cmsres/5a/5a567e5b134a46ad81b2b41617fbefaa/21cc3f074c6614dbd914ed23b95b0eca.pdf (entry page https://lhsr.sh.gov.cn/bmjs/20260818/e9a97e9837b5409aaac3c02cb65ad24a.html), accessed 2026-12-06]
- Completion status (REPORTED): 崇明区2026年政府工作报告 (2026-01-13):
  "北沿湿地互花米草综合防治工程基本完工".
  [https://www.shcm.gov.cn/govxxgk/qzfbgs/2026-03-12/07d4ada8-a271-4180-83b2-4e56df969e25.html, accessed 2026-12-06]
- 2024 self-eval quality metrics (over treated area available in 2024):
  除治率≥95%, 复发率≤5%, **互花米草图斑落地上图比例100%** ("已完成的
  除治面积已全部落地上图"). [2024年度自评报告 PDF, accessed 2026-12-06]

**M3-D. Monitoring / effectiveness**

- Approved monitoring design: 监测范围 = whole 5,309 ha area; 施工前/
  施工期/施工后 监测 互花米草整治情况、盐沼植被、水文地形、水体环境、
  底质环境、鸟类、海洋生物; 管护 = 动态监测预警+日常巡护+零星复发清除.
  [149号附件评估报告 PDF, accessed 2026-12-06]
- 崇明区人大报告办理情况 (沪崇府发〔2026〕31号, 成文2026-05-25): "下一步，
  将拆除临时围堰恢复滩面，通过卫星遥感、现场采样等全维度监测体系，动态
  防控互花米草复发" — cofferdam removal still pending as of mid-2026.
  [https://www.shcm.gov.cn/govxxgk/qzfbgs/2026-06-29/93a690ea-a82a-41fe-8469-bf0d492b6675.html, accessed 2026-12-06]
- Municipal "15th Five-Year" notice (2026-12-01): 崇明北沿/九段沙/南汇东滩
  列为重点监测区; "卫星遥感-无人机-地面巡护"天空地一体化监测体系.
  [https://lhsr.sh.gov.cn/lhgl/20261201/f002c5ba-5c9f-4e62-883a-e98ddaf3ed58.html, accessed 2026-12-06]
- 崇明区气候适应型城市建设试点实施方案 (沪崇府发〔2025〕2号): 除治后
  通过微地形调整、生境营造修复滩涂, 清除率95%以上目标.
  [https://www.shcm.gov.cn/govxxgk/qzfbgs/2025-02-24/705b5ab2-645e-4288-97c1-740538f1b421.html, accessed 2026-12-06]

**M3-E. Distinct companion project (NOT part of M3's 4,408 ha)**

- 崇明岛北沿沙洲互花米草除治项目（一期）— the Jiangsu-side of the
  province boundary (崇启大桥至北四滧港), **85 ha** = 1区 刈割+挖根清除
  深埋 78.3 ha + 2区 围堰保护带 抗米净 (25%咪唑烟酸水剂) 药剂治理 6.7 ha;
  周期 2024-11~2026-09; 经费 997.70万元 (中央财政林业草原改革发展资金
  907万). 沪崇绿容〔2024〕76号 (成文2024-08-16).
  [https://www.shcm.gov.cn/govxxgk/qlhsrj/2024-08-27/5fd0c014-106b-4d60-a931-c2f15052f6ed.html, accessed 2026-12-06]

**M3-F. Geodata**

- Treatment polygons NOT published. Government internal 除治落地上图 is
  complete (100%) but has no public download route. 实施方案（送审稿）PDF
  [https://www.shcm.gov.cn/shcm/549ccb16-151c-4755-b364-5922efef6db9/0e2454fd-4354-4201-a35f-33d81fd82081/…送审稿.pdf,
  accessed 2026-12-06] is a 174-page scanned PDF with no text layer
  (pymupdf extraction = 0 chars); usable only via OCR (not attempted).
  Footprint reconstruction remains feasible from 生态红线/滩涂 boundaries
  as recorded in Phase IV (unchanged).

### M4 — Jiuduansha NNR 九段沙互花米草治理项目 (沪绿容〔2024〕117号)

**M4-A. Approval (extends Phase IV verification)**

- 117号 (成文2024-03-26, 公文库印发/发布 2024-04-02): zones 江亚南沙/
  上沙/中下沙; content = 刈割+围淹、**植保无人机及人工辅助药剂法治理**、
  本地植被种植、临时工程建设、全过程跟踪监测; 清除面积合计 7,161 ha
  (围淹约1,562 下沙高滩-潮上带 / 高效盖草能约3,123 / 抗米净约2,476);
  replant 本土植物1,508 ha (中下沙集中连片区); 投资 112,387.71万元
  (工程费96,863.85万); 建设单位 浦东新区生态环境局基建项目和资产管理
  事务中心, 竣工验收后维护管理移交 上海市九段沙湿地自然保护区管理事务
  中心. [https://www.shanghai.gov.cn/gwk/search/content/549f4be5-3c47-46af-b3b0-40aa8b750496, accessed 2026-12-06; PDF https://lhsr.sh.gov.cn/cmsres/76/76bcb06bdc524b66b9f79b72ad267843/3e06d81950bafd056b8f201b23076fbb.pdf, accessed 2026-12-06]
- Approval-target timeline (PDF): 2024年底前清除九段沙互花米草约
  71.61 km², 基本完成除治; 2025年底前巩固, 清除率力争95%.
  [lhsr PDF, accessed 2026-12-06]
- 作业设计批复 浦绿容〔2024〕134号 (2024-06-20): note the semantic
  qualifier "**互花米草清除面积合计7161公顷(具体以实际扩散面积为准)**" —
  the approved figure is provisional against actual spread; 资金 = 部分
  中央财政林业草原改革发展资金 + 剩余 市级50%补贴/新区50%财力; 附件
  作业设计评审会意见(专家名单附后).
  [https://www.pudong.gov.cn/zwgk/14482.gkml_ywl_lhlygl/2024/187/328548.html, accessed 2026-12-06]

**M4-B. Contractor / implementation (REPORTED, procurement records)**

- 施工招标 (报建编号2405PD0038, 标段C01): 中标人 **上海园林绿化建设
  有限公司**, 中标价 **93,888.3347万元**, 中标日期 2024-08-02; 招标人
  浦东新区生态环境局基建项目和资产管理事务中心; 招标代理 上海宣宏项目
  管理咨询有限公司. [https://www.shexgrp.com/jyzx/001001/001001001/001001001003/20240802/7986587.html, accessed 2026-12-06; 招标公告 2024-04-20 http://www.ccgp.gov.cn/cggg/dfgg/gkzb/202404/t20240420_21875578.htm, snippet, accessed 2026-12-06]

**M4-C. Zonal breakdown & implementation detail (海域使用论证报告书, 公示稿 PDF, 2024-04, 117 pp; full text extracted)**

URL [https://www.pudong.gov.cn/zwgk/zwgk_zfxxgkml_atc_hyjy/2024/99/325617/17f86279c4f94aebbf469c703922892b.pdf, accessed 2026-12-06]:

- Pre-treatment coverage (COVERAGE-type figures): 中下沙互花米草分布
  比例已高达 **~66%**; 九段沙占上海市互花米草总面积的将近一半.
- 三片四区 layout, 表2.2-1 (分片/分区面积 km² — 互花米草面积 km²):
  江亚南沙片区 2.28 — 2.28; 上沙片区 row values truncated in text
  extraction (by arithmetic difference ≈1.51 km², INFERENCE not verbatim);
  中下沙片区 A区 17.4 — 15.62; B区 34.8 — 31.31; C区 30.14 — 16.20;
  D区 10.62 — 4.69. Total 治理面积约71.61 km² = 围淹15.62 (A区, 中下沙
  高程4.3 m以上高滩-潮上带, 取水取沙可行区) + 高效盖草能 31.23 (中下沙
  4.3 m以下潮间带及江亚南沙、上沙零星区) + 抗米净 24.76.
- 围淹工程 (A区): 工程范围17.4 km²; 临时围堰总长约58.4 km; 分区内临时
  隔堤约5.6 km, 围淹单元面积≤1 km²; 各围区抽水泵经潮沟引排水.
- Chemical application machinery: **植保无人机施药** for 江亚南沙/上沙
  (船舶靠岸后无人机施药); 无人机作业平台47个, 设备停放平台15个, 临时
  基地4处; 化学区临时主路22.5 km + 支路26.2 km; 进出场路线 三甲港码头→
  上沙码头转运基地; 物理治理区 N1库区码头→下沙1#登陆点.
- 临时登陆点 4处 (用海3处: 下沙1号/下沙2号/中沙; 登陆平台+引桥+护底+
  回旋水域, 平台顶高程6.0 m), 灯浮标4座 (北斗遥测航标); 用海面积
  10.7258 ha, 用海期限2年 (论证等级一级); 登陆点工程计划施工时间
  2024年5-6月 (实际中标 2024-08-02).
- Replanting: 本地植被种植合计 **15 km²** (批复口径1,508 ha), 结合临时
  施工道路、潮沟等连通廊道辅助种植, 其后自然演替.
- **Pre-treatment baseline survey (existence + route):** 自然资源部东海
  生态中心于2023年11~12月开展项目区及周边海域生态本底调查 (水文泥沙及
  水下地形、海洋生态环境、盐沼底质环境; 站位图8.1-1~3); 完工后监测计划
  (洪枯季流速流向、完工1年后水下地形等); 论证所引技术资料含《九段沙
  湿地自然保护区生态监测报告》.

**M4-D. Treatment progress & final figures (APPROVED vs REPORTED)**

- 2024 (REPORTED-PROGRESS): 九段沙完成 **44%** 除治面积; 治理施药面积
  **3,159 ha**; 项目全程跟踪监测 (跟踪监测完成率100%).
  [2024年度自评报告 PDF, accessed 2026-12-06]
- 浦东年鉴·生态环境 (2024年度, 发布2026-04-17): "九段沙湿地完成年度
  互花米草药剂治理任务，治理互花米草 **3,159.48公顷，占治理总面积的
  44.12%**" (key sentence verified via search-engine snippet of the
  official page; direct curl returns 412 anti-bot, WebFetch partial).
  [https://www.pudong.gov.cn/008006039020/20260417/825111.html, accessed 2026-12-06]
- **REPORTED-FINAL (2025年度自评报告, 2026-08-18): 九段沙治理互花米草
  7,834 ha** (临时登陆点4个、临时基地3个、临时道路68.6 km, 完成施药
  作业); 两项目合计灭除 12,242 ha (目标11,569); 除治率≥95%; 自评100分.
  **Note: 7,834 > approved 7,161 — consistent with the "以实际扩散面积
  为准" clause; APPROVED and REPORTED-TREATED must stay distinct.**
  [https://lhsr.sh.gov.cn/cmsres/5a/5a567e5b134a46ad81b2b41617fbefaa/21cc3f074c6614dbd914ed23b95b0eca.pdf, accessed 2026-12-06]
- Completion & rectification (REPORTED): 市绿化市容局"互花米草治理推进
  滞后"问题事项整改完成情况公示 (2025-12-05): 九段沙已相应完成治理整改
  任务并建立动态监测机制; "截至目前，全市互花米草均已完成治理任务".
  [https://lhsr.sh.gov.cn/gggs/20251205/94cbc572268d443c91666d38c3dbdc5f.html, accessed 2026-12-06]
- Fiscal channel (both events): 沪绿容〔2024〕93号 补贴 — 九段沙 50%
  (上限10亿), 崇明北沿 90% (上限7亿); 2024年拨付4.9亿 (各2.45亿),
  2025年1.0亿 (各0.5亿). [2024/2025年度自评报告 PDFs, accessed 2026-12-06]

**M4-E. Monitoring / effectiveness**

- 浦东年鉴 2024: 对九段沙地形地貌、水土环境质量、盐沼蓝碳、高等植物、
  大型底栖动物、水生生物eDNA、鸟类开展调查监测并**汇编生态监测年报**
  (年报全文未公开检索到).
  [https://www.pudong.gov.cn/008006039020/20260417/825111.html, accessed 2026-12-06]
- Post-treatment peer-reviewed EO method with numbers: QI Weichun, KE
  Yinghai et al., 基于时序Sentinel-2和Landsat 8的互花米草治理方式识别
  与动态监测, 遥感学报 (National Remote Sensing Bulletin) 29(11):
  3187–3201, 2025, DOI 10.11834/jrs.20254481 (published 2025-11-07):
  unremoved/physical/chemical classification OA 98.8%, Kappa 0.979;
  physical-removal date MAE 3.91 d (accuracy 93.67%); study area 浙沪;
  2022 Shanghai Spartina area 1.52万 ha; **2023 Shanghai removal rate
  4.2%** (i.e., the time-series evidence baseline predates M3/M4
  treatment start — the method is directly applicable to post-2024
  monitoring of both events).
  [https://www.ygxb.ac.cn/en/article/doi/10.11834/jrs.20254481, accessed 2026-12-06]
- Historical Chongming removal quantification (context, pre-2024):
  Zhang et al. 2020 RSE — Chongming island Spartina 1995–2018 expansion
  and removal from Landsat time series (per search snippet: area grew
  from ~4 ha in 1995 to ~2,067 ha, end year truncated in snippet). Direct PDF fetch failed (timeout, status 000) —
  recorded as UNREACHABLE, fact kept at snippet/citation level.
  [https://www.ceom.ou.edu/media/docs/upload/Zhang_Xi_2020_RSE_Spartina_ChongmingIsland.pdf, accessed 2026-12-06]

**M4-F. Geodata & boundary sources (existence + access route; no polygons fabricated)**

- NNR zoning (authoritative): 生态环境部2009年通知 — 核心区21,590 ha,
  缓冲区8,210 ha, 实验区12,220 ha; 范围 E121°46′12″–122°15′03″,
  N31°03′02″–… [https://www.mee.gov.cn/gkml/zj/jh/200910/t20091022_173569.htm, accessed 2026-12-06]
- 论证报告 §2.1.1 boundary definition: 北以长江口深水航道南导堤中线,
  南以长江口南槽航道北线 (3个灯浮坐标), 东以-6 m线, 西(江亚南沙)以
  -5 m线; 东西长46.3 km, 南北宽约25.9 km, 总面积约411.04 km²; 含
  上沙、中沙、下沙、江亚南沙四个沙洲. [论证报告 PDF, accessed 2026-12-06]
- 上海市生态保护红线: 九段沙滨岸带生物多样性维护红线 (长江河口及海域
  面积2.14 km²条目等). [https://www.shanghai.gov.cn/newshanghai/xxgkfj/file3242.pdf, accessed 2026-12-06]
- Zone-layout maps exist as figures inside the 海域论证 PDF (图2.1-2
  除治方案平面布置图、图2.2-1、图2.2-2) — raster images, no vector
  coordinates published; digitization would require extracting those
  figures (not done here). 上沙基地无居民海岛论证报告 (公示稿) contains
  boundary buoy coordinates (not fully fetched).
  [https://swj.sh.gov.cn/cmsres/97/977592954cf94efc95146371f548a9d3/d198fc52894705e941912b8b4774bc96.pdf, accessed 2026-12-06]

### Figure-type separation table (mandate item 5)

| figure | M3 崇明北沿 | M4 九段沙 | type |
|---|---|---|---|
| 批复清除/除治面积 | 4,408 ha | 7,161 ha ("以实际扩散面积为准") | APPROVED |
| 实施/区域范围 | 4,975.72 / 5,309 ha | NNR total 411.04 km²; 治理区=滩涂 | APPROVED-FOOTPRINT |
| 2024 报告完成 | 目标未完成 (2024-12中旬才开工) | 3,159.48 ha (=44.12%) | REPORTED-PROGRESS |
| 2025 报告完成 | 4,408 ha (围堰150 km, 淹水6个月) | 7,834 ha (>批复7,161) | REPORTED-FINAL |
| 复种/本土植被恢复 | 1,350 ha 方案已移出本项目 (未实施于M3) | 1,508 ha (批复) / 15 km² (论证) | APPROVED-REPLANT |
| 除治率 / 复发率 | ≥95% / ≤5% | ≥95% | REPORTED-METRIC |
| 互花米草本底覆盖 | 未公开分图斑 | 中下沙~66% | COVERAGE |

### UNREACHABLE / NOT-PUBLISHED (honest negatives)

- M3/M4 treatment-footprint vector polygons (落地上图 layer): NOT
  PUBLISHED — internal government system only, no public download route.
- M3 实施方案（送审稿）174-page PDF: scanned image-only (no text layer).
- ceom.ou.edu Zhang et al. 2020 RSE PDF: fetch timeout (000).
- 浦东年鉴页: curl 412 (anti-bot); content verified via WebFetch partial +
  search snippet.
- M4 环评公示文本: not located via search (海域使用论证报告书 + 有限人为
  活动论证 found instead; 2024自评确认环评已办理).
- 九段沙 2024《生态监测年报》: existence confirmed (浦东年鉴), full text
  not publicly indexed.
