# 36 条旧错题的材料核对和数字遮盖

**35 条找到截点前的相关材料，6 条足以按完整原句给出方向，其中 5 条与原标签同向。** 另 23 条仍缺具体依据，7 条存在影响判断的歧义。补充假设后 22 条可给出方向，其中 19 条与原标签一致。这些结果不能当作原标签正确率。所有判断由同一 Agent 在已知旧标签和错误的情况下完成。

## 1　可判与不可判

| 组别 | 条数 | 可换包 | 支持 | 反驳 | 不足 | 歧义 | 条件读法可判 | 其中同向 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 数值 | 13 | 12 | 1 | 0 | 10 | 2 | 10 | 10 |
| 单位或口径 | 7 | 7 | 0 | 1 | 4 | 2 | 5 | 3 |
| 时间 | 16 | 16 | 2 | 2 | 9 | 3 | 7 | 6 |
| 三类合计 | 36 | 35 | 3 | 3 | 23 | 7 | 22 | 19 |
| 另查错放 | 3 | 3 | 0 | 1 | 2 | 0 | 1 | 1 |

首批含 13 条旧清单及 3 条另查错放，第二批补齐其余 23 条。两批合计有 61 个来源条目，58 个符合日期要求。重复引用同一资料不增加独立证据。日期按[首批规则](../../docs/RETRIEVAL_RECORDS.md)与[补查规则](../../docs/RETRIEVAL_REMAINDER.md)。P 为核查稿网址日期，M 为上游元信息日期，截点当天不计。仅有年月取月末，仅有年份取年末。历史文档按原记录日期，网站可能后来存档。日期可核不等于已知当事人发言日或确实使用过该记录。

按字面读法与原标签冲突的是 [590146](#r590146)。该题的乘法等号与近似金额需要单独裁决。条件读法另涉及 [52b4b4](#r52b4b4) 和 [a338e6](#ra338e6)，两条都依赖选定的时间窗或版本。这些题只标记分歧，不改参考答案。

## 2　替换材料和遮掉数字

O 沿用原材料，X 用截点前可用的英文事实简述替换，Z 在 X 中只遮掉半角数字串。同时遮住年份和日期，英文数字词和原主张不变。没有合时摘记的 5ea544 两次都沿用 O。前三列数值为符合上游二元标签的条数，分母为该组全部题。改判计任意输出变化，包括弃答，只按确实替换的题统计。

| 组别和判决器 | O | X | Z | O→X 改判 | X→Z 改判 | X 在未决题中命中旧标签 | X 符合完整核读方向 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 36 条 · D | 2 | 15 | 6 | 23/35 | 15/35 | 13 | 3 |
| 36 条 · C | 0 | 24 | 19 | 28/35 | 11/35 | 18 | 5 |
| 另 3 条 · D | 0 | 0 | 0 | 1/3 | 0/3 | 0 | 0 |
| 另 3 条 · C | 0 | 1 | 0 | 1/3 | 1/3 | 1 | 0 |

最后一列以完整核读可判方向为准，分母分别为 6 和 1。前一列的分母为 30 和 2。C 的原题全部选自错误，改对数没有扣除其他题可能新增的错误。摘记经过人工式整理，长度与表达也改变了。数字遮盖的变化能显示判决对这些字符敏感，无法直接证明进行了正确运算。完全不变也可能由主张数字仍可见或其他文字已够判断引起。

| 36 条 | 转向旧标签 | 离开旧标签 | 真例判假 | 假例判真 | 判不足 | 无效 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D O→X | 14 | 1 | 7 | 2 | 12 | 0 |
| D X→Z | 0 | 9 | 2 | 1 | 27 | 0 |
| C O→X | 24 | 0 | 8 | 1 | 3 | 0 |
| C X→Z | 2 | 7 | 7 | 4 | 6 | 0 |

这一组有 27 条真例和 9 条假例。表中后四列为变换后的全组计数。完整转移方向、分批和仅替换题的统计见[数据表](records.json)。

## 3　逐条依据

中文问题是便于理解的简述。模型接收原始主张和英文材料，未见中文问题和这些判断。D 是 3B 直判，C 是冻结组合。每行按 O / X / Z 排列。S 支持，R 反驳，I 证据不足，A 歧义，短横线为无效。条件读法仅供解释。每条后面的链接对应核读用的原始材料。标为未给模型的条目仅供核对。

### 数值

<a id="r07fb18"></a>

#### 07fb18　民调与预算谈判

核对问题　能否把某项民调概括为六成美国人反对撤销对 Planned Parenthood 的资助？

截点 2015-10-14（P）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / S / I　C R / S / I

全国抽样符合预算协议中保留资助的问法，但不是对所有人无条件设问。仅在把原句理解成这项成年人民调的近似描述时，60% 可以复核。 [查看英文摘记](inspection.html#r07fb18)

- [Pew Research Center，9 月全国电话调查](https://www.pewresearch.org/politics/2015/09/28/majority-says-any-budget-deal-must-include-planned-parenthood-funding/)（2015-09-28）

<a id="r1946d1"></a>

#### 1946d1　民调政策问法

核对问题　超过九成美国人是否赞成原句所指的枪支管控措施？

截点 2019-09-13（P）。原标签 反驳，完整核读 **证据不足**，条件读法 反驳。D S / R / I　C S / R / R

抽样对象是自报已登记的选民，原话也未明确是哪项政策。按这次调查的禁令或强制回购任一问法，比例均未超过九成。93% 对应另一道题。 [查看英文摘记](inspection.html#r1946d1)

- [昆尼皮亚克大学全国调查，第 2 页](https://poll.qu.edu/images/polling/us/us08292019_uxqk93.pdf#page=2)（2019-08-29）

<a id="r20621c"></a>

#### 20621c　每支出一美元要借多少

核对问题　每支出一美元就要借入四十美分吗？

截点 2011-01-27（P）。原标签 支持，完整核读 **歧义**，条件读法 支持。D I / S / S　C R / S / S

财政期间和借款定义不清。赤字作借款代理时，2010 财年实绩约 37.44 美分，2011 财年预测约 39.91 美分。只有后者在四舍五入到整美分时符合，不能据此当作同期实际融资。 [查看英文摘记](inspection.html#r20621c)

- [美国国会预算办公室，2011 年 1 月展望，表 1-1](https://www.cbo.gov/sites/default/files/cbofiles/ftpdocs/120xx/doc12039/01-26_fy2011outlook.pdf#page=20) · [日期依据](https://www.cbo.gov/publication/21999)（2011-01-26）

<a id="r303020"></a>

#### 303020　政策前后犯罪趋势

核对问题　澳大利亚相关法律实施后，凶杀、袭击及抢劫是否均大幅增加？

截点 2020-01-13（P）。原标签 反驳，完整核读 **证据不足**，条件读法 反驳。D I / S / I　C I / R / R

研究以人口为分母。以该研究的时段和比率衡量，凶杀一项的趋势与原说法相反。原话没有限定时段、人数或比率，另两类犯罪也未由该研究核实。 [查看英文摘记](inspection.html#r303020)

- [Chapman 等，Injury Prevention，表 3](https://injuryprevention.bmj.com/content/injuryprev/12/6/365.full.pdf#page=3)（2006）

<a id="r3061bd"></a>

#### 3061bd　十年预算与人均额

核对问题　削减联邦雇员待遇是否使十年预算节约 1,030 亿美元，人均超过 5 万？

截点 2012-12-17（P）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / R / I　C R / S / S

联盟估计的三项合计至少 1,030 亿美元，并报告人均超过 5 万。若当作转述这份估算，可以对应。原文用的是不同十年预算窗口，还缺少同一期间的人数分母及逐项核算，无法独立复算。 [查看英文摘记](inspection.html#r3061bd)

- [Federal-Postal Coalition 致国会信函，首页](https://apwu.org/sites/apwu/files/resource-files/12-139-fpcletter-121120.pdf#page=1)（2012-11-19）

<a id="r5b5fe1"></a>

#### 5b5fe1　凤凰城集会的到场口径

核对问题　凤凰城集会实际到场人数是否低于 1.5 万？

截点 2015-07-15（P）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / S / S　C R / R / S

若指该场开场前的场内人数，低于 1.5 万。现场人数、到过现场的人数与报名人数不同，没有全时段去重到场统计。 [查看英文摘记](inspection.html#r5b5fe1)

- [FOX 10 Phoenix，场馆负责人介绍计数](https://www.fox10phoenix.com/news/numbers-game-trump-claims-20000-in-crowd-city-says-4200)（2015-07-13）

<a id="r5ea544"></a>

#### 5ea544　特定图片及倍率

核对问题　所指网图能否确认为放大 2,600 倍的病毒图像？

截点 2020-03-12（M）。原标签 反驳，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C S / S / S

没有原图可比对。图库中有一张示意图，但仅知年份，既不能确认是同一张，也不能确认在截点前发布。不替换原包。 [查看英文摘记](inspection.html#r5ea544)

- [美国 CDC 图库，编号 23312，仅年可核](https://wwwn.cdc.gov/phil/Details.aspx?pid=23312)（2020，未给模型）

<a id="r62adea"></a>

#### 62adea　下曼哈顿与三城增量

核对问题　下曼哈顿人口十年内是否接近翻倍，且增量高于三个城市之和？

截点 2011-09-11（P）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C I / S / S

三市市界在 2000 至 2010 年合增 21,221 人。按当地组织 2001 至 2011 年估计，下曼哈顿限定区域增逾 2.8 万。两组时间错开一年，且“近翻倍”与“超过两倍”缺少同边界同期间的起点数。 [查看英文摘记](inspection.html#r62adea)

- [Downtown Alliance，下曼哈顿十年回顾](https://downtownny.com/press-releases/a-decade-after-9-11-attacks-lower-manhattan-is-stronger-than-ever/)（2011-08-11）
- [美国人口普查局，十年人口变化，表 5](https://www.census.gov/content/dam/Census/library/publications/2011/dec/c2010br-01.pdf#page=11)（2011-03）
- [Atlanta Regional Commission，区域快报，印刷日期见首页](https://saportareport.com/wp-content/uploads/2014/08/RS_April_2011_Census.pdf#page=2)（2011-04）

<a id="r631a8e"></a>

#### 631a8e　捐款、机构命名和判决

核对问题　能否交叉核实 Kaepernick 的 2.5 万美元捐赠、受赠组织名称来源及命名对象的定罪记录？

截点 2018-09-12（M）。原标签 支持，完整核读 **支持**，条件读法 支持。D R / S / S　C R / S / S

访谈报道连接捐赠人、受赠机构和命名对象，四项用途加总正好为 2.5 万美元。另有司法部门当时的历史记录核实判决，判断只限原句所说的捐赠和定罪事实。 [查看英文摘记](inspection.html#r631a8e)

- [Chicago Defender，对创办人的访谈](https://chicagodefender.com/who-are-assatas-daughters-a-qanda-with-founder-page-may/)（2017-12-14）
- [美国司法部，2013 年 5 月 2 日记录，第 38 页](https://www.fbi.gov/file-repository/reports-and-publications/stats-services-publications-fbi-story-fbi-story-2013-4#page=38)（2013-05-02）

<a id="r6e865e"></a>

#### 6e865e　收件箱还是嵌套入口

核对问题　Messenger 是否有两个不易发现的过滤收件箱？

截点 2022-10-07（M）。原标签 支持，完整核读 **歧义**，条件读法 支持。D I / S / S　C I / S / S

2016 年的报道有两个可查看的层级。若把消息请求及其过滤列表算作两个入口，可以对应。没有证据证明一直有两个并列的过滤收件箱。 [查看英文摘记](inspection.html#r6e865e)

- [The Guardian，当时的 Messenger 界面](https://www.theguardian.com/technology/2016/apr/08/facebook-hidden-inbox-filtered-messages)（2016-04-08）

<a id="r7b6d6b"></a>

#### 7b6d6b　北方邦医学院的新建数和存量

核对问题　北方邦的医学院数量是否达到原来的四倍，接种量也全国第一？

截点 2021-07-28（M）。原标签 反驳，完整核读 **证据不足**，条件读法 反驳。D I / I / I　C S / I / I

全部院校存量从 38 增至 57，只是 1.5 倍。这是两次公开统计，不能精确替代上任当天与原发言日，也没解决是否仅指公立院校及接种排名。 [查看英文摘记](inspection.html#r7b6d6b)

- [印度卫生部门，分邦院校统计](https://www.pib.gov.in/newsite/erelcontent.aspx?lang=2&reg=48&relid=147506)（2016-07-22）
- [印度人民院，第 2000 号问题附表第 32 行](https://eparlib.sansad.in/bitstream/123456789/991696/1/AU2000.pdf#page=3)（2021-02-12）

<a id="rdd948f"></a>

#### dd948f　南非每人每月贫困线

核对问题　南非有三千万人每月靠不足 1,000 兰特生活吗？

截点 2022-10-06（M）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / S / I　C R / S / S

若理解为 2015 年每人每月不足 1,000 兰特的至少三千万人，低于 992 的人数已够。原句没有年份，贫困统计不能给出更宽阈值下恰好三千万人的精确计数。 [查看英文摘记](inspection.html#rdd948f)

- [南非统计局，2015 年贫困趋势，表 2.1](https://www.statssa.gov.za/publications/Report-03-10-06/Report-03-10-062015.pdf#page=26)（2017）

<a id="rf687b9"></a>

#### f687b9　缩短一周会期的节支

核对问题　佐治亚州议会每缩短一周日程，能省约 10 万美元吗？

截点 2014-03-04（P）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D R / I / I　C R / I / S

按两院 236 人和旧标准全员一天约 40,828 美元。少一个日历周未必减少相同天数的会议或津贴，更不能把全员静态乘积当成实际节省。还缺会期日程、报销和其他成本。 [查看英文摘记](inspection.html#rf687b9)

- [Atlanta Journal-Constitution，州议会报销记录](https://www.ajc.com/news/local-govt--politics/per-diems-costly-expense-for-general-assembly/8A08htn2608PzURFL0A5eK/)（2010-04-14）
- [蒙大拿州议会 2014 年 1 月会议存档，2012 年各州津贴表](https://archive.legmt.gov/content/Committees/Administration/Legislative%20Council/2013-14/Meetings/January-2014/2012%20Leg%20Compensation.pdf#page=1)（2014-01）

### 单位或口径

<a id="r05e59f"></a>

#### 05e59f　得州新生儿占比

核对问题　美国每十个新生儿中，有一个出生在得州吗？

截点 2017-10-12（P）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / S / S　C I / S / S

原句没有指定年份。按 2016 年出生地预报表，405,568 ÷ 3,952,582 = 10.26%，约为一成。两数均取同一张表的登记条目，不把全美按母亲居住地统计的数字当分母，也不拿未成年人口占比代替。 [查看英文摘记](inspection.html#r05e59f)

- [美国 NCHS 2016 年出生预报，表 I 第 17 页](https://www.cdc.gov/nchs/data/vsrr/report002.pdf#page=17)（2017-06）

<a id="r52b4b4"></a>

#### 52b4b4　联邦债务的两个分母

核对问题　国债达 15 万亿美元时，比例是否为 99.7%，人均是否为 47,900 美元？

截点 2011-11-21（P）。原标签 支持，完整核读 **歧义**，条件读法 反驳。D R / S / I　C R / R / R

原句把债务占 GDP 的比例又写成占债务的比例。若用 2011 年三季度 GDP 初值和当年 7 月人口投影，15 万亿对应 98.69% 和人均约 48,123 美元，均不等于原值。两分母与越过门槛的日期不一定一致。 [查看英文摘记](inspection.html#r52b4b4)

- [美国经济分析局，三季度 GDP 初值](https://www.bea.gov/sites/default/files/2019-11/gdp3q11_adv.pdf)（2011-10-27）
- [美国人口普查局，独立日人口预测](https://www.census.gov/newsroom/releases/pdf/cb11-ff13_july4th.pdf#page=1)（2011-05-12）

<a id="r580178"></a>

#### 580178　贫困人数、工资和生产率

核对问题　生产率增长 18%、工资持平、贫困人口较 2000 年增加 500 万能否同时核实？

截点 2007-12-15（P）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C I / S / S

2000 至 2006 年增加 487.9 万人，粗略量级与五百万接近。没有工资口径、生产率序列及原话统一的区间，无法核全。 [查看英文摘记](inspection.html#r580178)

- [美国人口普查局，2006 年收入与贫困，历史序列](https://www2.census.gov/library/publications/2007/demo/p60-233/p60-233.pdf)（2007-08）

<a id="r590146"></a>

#### 590146　小时工资、计薪周和年薪

核对问题　时薪 8.72 英镑、每周 36 小时，能否推出月薪 1,256、年薪 15,070？

截点 2023-05-25（M）。原标签 支持，完整核读 **反驳**，条件读法 反驳。D R / R / R　C R / S / R

按原文等号，1,256 乘以 12 是 15,072，非 15,070。按每周 36 小时、全年计薪 52 周是 16,323.84 英镑。若每月仅算四周，全年 48 周为 15,068.16，可以解释近似来源，但原句未声明舍入或计薪周。 [查看英文摘记](inspection.html#r590146)

- [英国低薪委员会，2020 年工资调整](https://www.gov.uk/government/publications/the-national-minimum-wage-in-2020)（2020-04-01）

<a id="r76e870"></a>

#### 76e870　登记、申请与寄出选票

核对问题　州政府是否允许向所有登记选民寄出 750 万张选票？

截点 2022-05-23（P）。原标签 反驳，完整核读 **证据不足**，条件读法 反驳。D I / R / I　C S / R / S

按 2020 年乔治亚州全州寄送项目来读，寄给 690 万活跃登记者的是申请表，另有大选寄出的选票数。两者都不支持把两项合写成 750 万张选票。原句没有明示年份或哪场选举，不能排除另有所指。 [查看英文摘记](inspection.html#r76e870)

- [乔治亚州州务卿，寄送项目进度](https://sos.ga.gov/news/first-quarter-million-absentee-ballots-cast)（2020-05-14）
- [美国选举协助委员会，2020 EAVS 概览表 2](https://www.eac.gov/sites/default/files/document_library/files/2020_EAVS_Report_Final_508c.pdf?inline=1#page=43)（2021-08）

<a id="rc0f53e"></a>

#### c0f53e　州政策数量和参与人

核对问题　能否同时核实两位当事人共同促成五项限制措施及所指服务、处罚后果？

截点 2021-11-02（P）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C I / R / I

找到一项签署报道，还缺共同参与、五项清单和逐项实施后果。不能由找到一项推断总数只有一项。 [查看英文摘记](inspection.html#rc0f53e)

- [美联社，经 KSL 刊出](https://www.ksl.com/article/35579953)（2015-07-20）

<a id="rc47f71"></a>

#### c47f71　Rivers 州的失业排名

核对问题　“失业排名第一”具体指失业人数最多，还是失业率最高，Rivers 州的排名是否吻合？

截点 2023-05-25（M）。原标签 支持，完整核读 **歧义**，条件读法 支持。D I / I / I　C R / R / R

对照两期 36 州加首都区的行。2020 年第二季度失业人数第一、失业率第三，到第四季度分别为第二和第十一。只有明确指第二季度且按人数排名才支持。不能用后来一季反驳未注明季度的断言。 [查看英文摘记](inspection.html#rc47f71)

- [尼日利亚 NBS 二季度就业表，Total Unemployed 和 NEW Nigeria 两列](https://www.nigerianstat.gov.ng/download/1135#page=85)（2020-08）
- [尼日利亚 NBS 四季度报告，按州分类的劳动力统计表](https://www.nigerianstat.gov.ng/pdfuploads/Q4_2020_Unemployment_Report.pdf)（2021-03）

### 时间

<a id="r019d43"></a>

#### 019d43　收入纪录与经济成因

核对问题　2017 年中产收入是否创下纪录，能否归因于经济走强？

截点 2018-11-15（P）。原标签 支持，完整核读 **歧义**，条件读法 证据不足。D I / S / S　C R / S / S

按公布的全体家庭中位数可以核到纪录，调查改版后跨年高低取决于是否校准。“中产”未定义，即使采用公布序列，也缺少经济增长造成这一变化的证据。 [查看英文摘记](inspection.html#r019d43)

- [美国人口普查局，收入问卷改版说明](https://www.census.gov/library/stories/2018/09/highest-median-household-income-on-record.html)（2018-09-12）

<a id="r07dc8c"></a>

#### 07dc8c　第二次事故与指定照片

核对问题　能否确认所指 Reddit 照片确实展示俄亥俄另一起铁路事故，还能核到发布日期？

截点 2023-03-07（M）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / R / I　C R / R / R

能确认另一起事故及同期报道的照片，未取得原帖图片、原帖发布日期与可比对的文件，不能确认所指图片。 [查看英文摘记](inspection.html#r07dc8c)

- [WHIO 现场图集，Springfield News-Sun 经美联社](https://www.whio.com/news/photos-ground-images/NX2AR2NHXFGCFNTP6KB7W63QNI/)（2023-03-04）

<a id="r11aca1"></a>

#### 11aca1　当时公布的规模预测

核对问题　当时的公开计划是否预计相关舰队规模将低于 48 的目标？

截点 2013-04-26（P）。原标签 支持，完整核读 **支持**，条件读法 支持。D I / I / I　C I / S / S

同期报告给出目标及预测低于目标的时期。只核当年的预测内容，不据此推定后来已经发生。 [查看英文摘记](inspection.html#r11aca1)

- [美国国会预算办公室，2013 财年计划历史预测](https://www.cbo.gov/publication/43468)（2012-07-25）

<a id="r2cd078"></a>

#### 2cd078　大法官席位空缺

核对问题　此前三十年内，美国最高法院席位空缺最长为 237 天吗？

截点 2016-02-18（P）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / S / I　C R / S / R

退休至继任者宣誓之间为 237 天。单个例子不能证明整整三十年从未更长。下列日期用的是纸质卷的出版年，后出的统计不作早期输入。 [查看英文摘记](inspection.html#r2cd078)

- [美国判例汇编第 483 卷，卷首](https://www.govinfo.gov/content/pkg/USREPORTS-483/pdf/USREPORTS-483-FrontMatter-5.pdf#page=1) · [日期依据](https://www.govinfo.gov/app/details/USREPORTS-483/context)（1990）
- [美国判例汇编第 484 卷，卷首脚注](https://www.govinfo.gov/content/pkg/USREPORTS-484/pdf/USREPORTS-484-FrontMatter-4.pdf#page=2) · [日期依据](https://www.govinfo.gov/app/details/USREPORTS-484/context)（1990）
- [Pew，后来汇总的空缺时长](https://www.pewresearch.org/short-reads/2016/02/26/long-supreme-court-vacancies-used-to-be-more-common/)（2016-02-26，未给模型）

<a id="r438ba4"></a>

#### 438ba4　两届选举申诉案件

核对问题　按同一口径，两届选举申诉件数从 303 降至 124 吗？

截点 2023-06-30（M）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D R / R / I　C R / S / S

旧届有 303 件记录。新届五类席位合计 123。若另算合并后的一宗总统案可得 124，但简报另有含党派名册的 219，材料没证明两年出自相同合并规则。不能把 91 件审结量作为收案数。 [查看英文摘记](inspection.html#r438ba4)

- [肯尼亚独立选举和边界委员会，2018 年 9 月会议资料](https://iebc.or.ke/uploads/resources/41B6cARGMl.pdf#page=7)（2018-09）
- [The Star 当日报道司法选举委员会的进展](https://www.the-star.co.ke/news/2023-01-26-cj-koome-91-poll-petitions-have-been-finalised)（2023-01-26）
- [肯尼亚司法机构，1 月 30 日的进度简报，年份按同期报道对应](https://judiciary.go.ke/cj-koome-receives-report-on-status-of-election-petitions-arising-from-the-2022-general-election/) · [日期依据](https://www.the-star.co.ke/news/2023-01-26-cj-koome-91-poll-petitions-have-been-finalised)（2023-01-30）

<a id="r4c6f4a"></a>

#### 4c6f4a　报道中的间隔和亲属关系

核对问题　能否同时核实校内事件所说的亲属身份和 91 分钟的间隔？

截点 2022-10-07（M）。原标签 支持，完整核读 **证据不足**，条件读法 证据不足。D I / R / I　C R / R / I

报道记录了一段时长，原话用的起点和亲属关系没有得到核实，不能直接相减或据此判反。 [查看英文摘记](inspection.html#r4c6f4a)

- [Texas Tribune，事件信息公开情况](https://www.texastribune.org/2022/07/15/uvalde-shooting-details-officials/)（2022-07-15）

<a id="r759cba"></a>

#### 759cba　国内动用军队的历史先例

核对问题　当时所谈的行动如果发生，会是美国自 1807 年来首次在国内动用军队吗？

截点 2020-06-02（P）。原标签 反驳，完整核读 **反驳**，条件读法 反驳。D I / R / I　C I / R / I

1957 年同类国内事件已足以推翻“自 1807 年首次”的表述，不必推断后来会否采取行动。 [查看英文摘记](inspection.html#r759cba)

- [美国国家档案馆，第 10730 号行政令](https://www.archives.gov/milestone-documents/executive-order-10730)（1957-09-23）

<a id="r795123"></a>

#### 795123　实际退养与保留意愿

核对问题　美国在 2021 年春天是否经历了疫情期间领养宠物的退养高峰？

截点 2022-10-07（M）。原标签 反驳，完整核读 **证据不足**，条件读法 证据不足。D I / S / S　C S / R / S

上半年总收容和疫情期间领养后再退回的数量不同。受访者仍养着宠物也不直接给出春季相对往年的变化。缺按领养日期和退回月份交叉统计的数据，不能据此排除该子群出现高峰。本报告的公开时间上界依 2021 年 11 月 18 日所载引用。 [查看英文摘记](inspection.html#r795123)

- [ASPCA 全美调查](https://www.aspca.org/about-us/press-releases/new-aspca-survey-shows-overwhelming-majority-dogs-and-cats-acquired-during)（2021-05-26）
- [Shelter Animals Count，2021 年上半年比较报告，日期取公开转述上界](https://shelteranimalscount-cms-production.s3.us-east-2.amazonaws.com/Shelter_Animals_Count_COVID_Impact_Report_Jan_Jun2020v2_6d189edffa.pdf#page=2) · [日期依据](https://www.shelteranimalscount.org/cbs8-no-there-is-not-a-nationwide-spike-in-animals-surrendered-to-shelters-in-2021/)（2021-11-18）

<a id="r7c49e1"></a>

#### 7c49e1　全印度同年案件数

核对问题　印度全国报告的强奸案件数，2013 年为 1,638 件、2018 年为 3,051 件吗？

截点 2019-12-05（M）。原标签 反驳，完整核读 **反驳**，条件读法 反驳。D I / I / I　C S / R / S

国家犯罪记录局的 2013 年全国值与原句的 1,638 不同，已可否定第一项。没有以其他年份替代 2018 年，也无须等到两项都有值才能判断整句不成立。 [查看英文摘记](inspection.html#r7c49e1)

- [印度内政部向议会提供的全国犯罪记录局数据](https://www.pib.gov.in/newsite/PrintRelease.aspx?lang=2&reg=48&relid=124336)（2015-08-05）

<a id="r859089"></a>

#### 859089　刺激法案和俄亥俄就业

核对问题　从刺激法案通过起，俄亥俄州是否净减逾 10 万个岗位？

截点 2010-10-11（P）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / I / I　C I / S / S

若按法案签署月与 2010 年 8 月首次发布的季调非农岗位数比较，减少 169,200。两期初值来自不同发布版本。原话没说终点和岗位系列，不能再推为因果。 [查看英文摘记](inspection.html#r859089)

- [美国公法 111-5，首页](https://www.govinfo.gov/content/pkg/PLAW-111publ5/pdf/PLAW-111publ5.pdf)（2009-02-17）
- [美国劳工统计局，2009 年 2 月，表 5](https://www.bls.gov/news.release/archives/laus_03272009.pdf)（2009-03-27）
- [美国劳工统计局，2010 年 8 月，表 5](https://www.bls.gov/news.release/archives/laus_09212010.pdf#page=12)（2010-09-21）

<a id="ra338e6"></a>

#### a338e6　人口和经济增速排名

核对问题　北卡罗来纳州的人口增长是否位居前列，经济增速同时排全国第一？

截点 2016-04-29（P）。原标签 支持，完整核读 **证据不足**，条件读法 反驳。D S / R / I　C R / R / R

若取人口年度绝对增量与实际 GDP 环比增速，人口第六，指定季度的经济增速第一属于另一个州。原话没给排名区间或指标，不能断言其他期间也相反。 [查看英文摘记](inspection.html#ra338e6)

- [美国人口普查局，州人口估计](https://www.census.gov/newsroom/archives/2015-pr/cb15-215.html)（2015-12-22）
- [美国经济分析局，2015 年三季度州 GDP](https://www.bea.gov/news/2016/gross-domestic-product-state-3rd-quarter-2015)（2016-03-02）

<a id="rae0bfe"></a>

#### ae0bfe　平台测试向下投票

核对问题　Twitter 是否在 2021 年 7 月下旬公布了向下投票的测试？

截点 2021-07-22（M）。原标签 支持，完整核读 **支持**，条件读法 支持。D I / R / R　C I / S / S

平台账号同期公告确认有测试。范围是部分 iOS 用户、针对回复的试验，不能推广到所有用户和所有推文。 [查看英文摘记](inspection.html#rae0bfe)

- [MacRumors 所嵌当日 Twitter Support 公告](https://www.macrumors.com/2021/07/21/twitter-dislike-button-ios-beta/)（2021-07-21）

<a id="rc208b4"></a>

#### c208b4　按四人折算联邦收支

核对问题　联邦支出按四人折合每年 46,000 美元，降到 30,000 就能收支平衡吗？

截点 2011-09-28（P）。原标签 支持，完整核读 **歧义**，条件读法 证据不足。D R / I / I　C R / I / I

2011 财年 8 月版预测按 7 月人口折算，四人支出约 46,160 美元，收入约 29,695，若取整到千与原话相近。用 2010 财年实绩和当年普查人口则约 44,775 和 28,023。无财年和舍入声明，按给定精度不能把近似吻合算成严格支持。 [查看英文摘记](inspection.html#rc208b4)

- [美国国会预算办公室，8 月更新，摘要表 1](https://www.cbo.gov/sites/default/files/cbofiles/attachments/08-24-BudgetEconUpdate.pdf)（2011-08）
- [美国人口普查局，2010 年普查公告](https://www.census.gov/newsroom/releases/archives/2010_census/cb10-cn93.html)（2010-12-21）
- [美国人口普查局，独立日人口预测](https://www.census.gov/newsroom/releases/pdf/cb11-ff13_july4th.pdf#page=1)（2011-05-12）

<a id="rc83c72"></a>

#### c83c72　新生儿分摊债务

核对问题　按所指当日，新生儿分摊的国债是每人 3 万美元吗？

截点 2010-09-23（P）。原标签 支持，完整核读 **歧义**，条件读法 证据不足。D S / S / I　C R / R / R

用当年初人口预测作分母，财年末公众持有债务约每人 29,283 美元，总债务约 43,897 美元。原话未指明“今天”的日期、债务口径或实际承担方式，不能据两个异步预测确认 3 万。 [查看英文摘记](inspection.html#rc83c72)

- [美国国会预算办公室，8 月更新，债务表](https://www.cbo.gov/sites/default/files/cbofiles/ftpdocs/117xx/doc11705/08-18-update.pdf#page=72)（2010-08）
- [美国商务部档案，元旦人口预测](https://az.commerce.gov/blog/2009.1.html)（2009-12-29）

<a id="rd53092"></a>

#### d53092　免费燃气接入的完成量和目标

核对问题　项目免费接入是否已覆盖 3,800 万名贫困女性，并将目标调高到 8,000 万？

截点 2023-03-16（M）。原标签 支持，完整核读 **证据不足**，条件读法 支持。D I / S / I　C R / S / S

两份公告可以对上 2018 年的目标和完成量。项目定义是为合资格家庭的女性免押金接入，用连接户数理解原句有支持。免费供气、持续费用全免或精确的独立受助人总数都不能从表述中推出。 [查看英文摘记](inspection.html#rd53092)

- [印度政府新闻局，PMUY 内阁决定](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1519602&lang=2&reg=48)（2018-02-07）
- [印度政府新闻局，实施进展](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1534016&lang=2&reg=48)（2018-05-31）

<a id="rd88298"></a>

#### d88298　捐款和承诺谁先发生

核对问题　Chick-fil-A 是否在承诺停止后，又向原话所指的机构捐了 180 万美元？

截点 2023-04-28（P）。原标签 反驳，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C S / R / R

可追溯到的一笔近似金额在声明之前已经见报。旧款不能证明承诺后又给了一笔，也无法单凭旧款及一份声明排除后续付款。缺后续各期完整受赠明细与原帖所指账期。 [查看英文摘记](inspection.html#rd88298)

- [CBS 对当时已公开税表的报道](https://www.cbsnews.com/news/chick-fil-a-barred-from-texas-airport-due-to-what-critics-call-anti-lgbtq-behavior/)（2019-03-22）
- [《华盛顿邮报》引述公司代表](https://www.washingtonpost.com/news/voraciously/wp/2019/11/18/chick-fil-a-drops-donations-that-angered-lgbt-groups-and-conservatives-cry-betrayal/)（2019-11-18）

### 另查错放

<a id="r329d78"></a>

#### 329d78　影院附加税的正式设立人

核对问题　1972 年每张电影票征收的 25 分防洪税是否由原句指定的第一夫人创设？

截点 2023-08-14（M）。原标签 反驳，完整核读 **反驳**，条件读法 反驳。D I / S / S　C S / S / S

按正式设立征费的法律行为理解，第 18 号总统令有明确发布人。其姓名、职务与原句归属不同。法令本身不回答谁在幕后倡议。 [查看英文摘记](inspection.html#r329d78)

- [菲律宾第 18 号总统令，公布人和资金条款](https://lawphil.net/statutes/presdecs/pd1972/pd_18_1972.html)（1972-10-07）

<a id="r34bef9"></a>

#### 34bef9　澳洲海滩漂流物

核对问题　澳洲海滩漂流物是否来自刚发射的月船三号任务？

截点 2023-07-19（M）。原标签 反驳，完整核读 **证据不足**，条件读法 证据不足。D I / I / I　C S / R / S

截点前机构只说明来源待查。7 月 31 日才报道较可能来自印度的极轨卫星运载火箭，措辞仍有保留。这条事后线索不用于时限内判断。 [查看英文摘记](inspection.html#r34bef9)

- [澳大利亚 ABC 引述当日航天局说明](https://www.abc.net.au/news/2023-07-17/police-investigate-green-head-beach-mystery-item/102610686)（2023-07-17）
- [澳大利亚 ABC 引述后续初步归属](https://www.abc.net.au/news/2023-07-31/australian-space-agency-identifies-space-junk-green-head/102669472)（2023-07-31，未给模型）

<a id="r6ff662"></a>

#### 6ff662　工业排放份额和反事实

核对问题　如果人人回收、停用塑料吸管并改开电动车，100 家企业仍会占全球排放的七成吗？

截点 2022-07-22（P）。原标签 反驳，完整核读 **证据不足**，条件读法 证据不足。D S / S / S　C S / S / S

报告衡量历史工业相关排放。全部温室气体、消费者行为改变后的反事实排放是另外两个量。历史相关性既不能支持也不能直接反驳给定假设下的份额。 [查看英文摘记](inspection.html#r6ff662)

- [CDP 与 Climate Accountability Institute 的 Carbon Majors 研究](https://www.cdp.net/en/press-releases/new-report-shows-just-100-companies-are-source-of-over-70-of-emissions)（2017-07-10）

[返回主报告](REPORT.md) · [交互查阅英文摘记](inspection.html#records) · [首批摘记](sources.json) · [追加摘记](sources_remainder.json)
