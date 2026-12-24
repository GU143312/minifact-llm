# 30 条评价依据逐条记录

以下为给定历史 QA 的 Agent 复核，不是对现实事实的认证；未联网补证、未重新运行模型，也没有独立人工确认。原始主张及引文仅为待核验材料。完整问题与缩小/改写后的问题分别报告，后者不能替代原任务成绩。

先冻结新判断，再关联下列旧标签、旧预测和旧审计。

## EB01 / MFR-2155

**原句：** Chris Jacobs is a "Never-Trumper", i.e. someone who does not support Donald Trump

**历史语境：** `{"claim_date": "2019-05-21", "speaker": "Chris Collins", "location_ISO_code": "US"}`

**完整核验对象：** Jacobs 是否不支持 Trump，而不是是否批评过一项政策。
**物质性断言：** Jacobs 不支持 Trump
**完整原句：** 反驳

**较窄或改写后的对象：** Jacobs 是否不支持 Trump。
**变更类型：** `unchanged`；**该对象关系：** 反驳

E3 明说 I support his agenda，并描述他支持总统；E1 的政策批评不能消除这个反例。

**缺口／边界：** 给定 QA 内无关键缺口；原始表态真实性未外部核查。

**待人工确认：** 是否同意把政策批评与整体支持分开？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：原句不支持与 E3 明确支持冲突。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：批评政府对一种危机的处理不蕴含全面不支持。
- attribution：E3 为直接归属于 Jacobs 的支持表态。

**完整给定 QA：**

- E1 — Has Chris Jacobs critized Trump?
  Chris Jacobs critized the Trump administration for not declaring the heroin and opioid crisis a national emergency.
- E2 — Has Jacobs said he supports Trump?
  Chris Jacobs released a statement saying that he supports Trump's agenda.
- E3 — Did Chris Jacobs vote for Trump in 2016?
  But Jacobs has recently affirmed his support for the president, arguing that he would be a more effective ally in the House.
  
  "I voted for the president, I support his agenda and I’m running for Congress because the president needs somebody in the 27th congressional district who can win this seat in 2020 and help move his agenda in Congress," Jacobs said in a statement

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 反驳；基准 REFUTED；D SUPPORTED（false_negative）。这些值均未修改。

## EB02 / MFR-1724

**原句：** Pretty Little Thing products may contain chemicals that can cause cancer, birth defects or other reproductive harm.

**历史语境：** `{"claim_date": "2019-09-27", "speaker": null, "location_ISO_code": "US"}`

**完整核验对象：** 这些产品是否可能含有能导致所列健康损害之一的化学物质。
**物质性断言：** 可能含有相关化学品；化学品可能导致列出的损害之一
**完整原句：** 支持

**较窄或改写后的对象：** 产品可能含铅，而铅可造成生殖器官损害并可能致癌。
**变更类型：** `scope_narrowing`；**该对象关系：** 支持

E1 同时陈述 may contain traces of lead、相关器官损害和可能致癌，支持原句的可能性措辞；不能据此推出产品实际致病风险大小。

**缺口／边界：** 剂量、暴露和临床风险未给出，但不属于这条可能性主张的量化结论。

**待人工确认：** or 和 can 的范围是否如此解释？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：原句 may/can 不要求确定含有或一定致病。
- scope：or 为备选结果，不要求 QA 逐项证明出生缺陷。
- attribution：网页声明与研究描述属于给定参考，未认证。

**完整给定 QA：**

- E1 — Does the pretty little thing contain any harmful chemicals
  Pretty Little Thing’s US website says that its products may contain “traces of lead”.  Long term or high-level exposure to lead can damage the nervous system and organs including the kidneys and reproductive organs. Studies have also found it could probably cause cancer in humans.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB03 / MFR-1064

**原句：** A 103-year-old Chinese grandmother has made a full recovery from Covid-19 after being treated for 6 days in Wuhan, China

**历史语境：** `{"claim_date": "2020-03-17", "speaker": null, "location_ISO_code": null}`

**完整核验对象：** 103 岁中国祖母是否在武汉治疗六天后完全康复。
**物质性断言：** 103 岁中国祖母；武汉治疗；六天后完全康复
**完整原句：** 证据不足

**较窄或改写后的对象：** 被访者家属所述患者是否六天后身体恢复正常并两次检测阴性。
**变更类型：** `scope_narrowing`；**该对象关系：** 支持

康复和六天有明确回答，年龄、地点等完整原句的实体属性未在答案中建立。不能把主体匹配问题当作康复被反驳。

**缺口／边界：** 同一患者的年龄、地点及身份来源。

**待人工确认：** 是否将年龄地点视为已知背景？若是，应在哪里明示？

**限定检查：**
- time：六天疗程直接出现。
- quantity_unit：103 岁只在问题中；不能仅由问句认证年龄。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：答案支持康复，但缺国籍和武汉地点；后续营养支持与康复不必矛盾。
- attribution：答案有医生和儿媳的转述。

**完整给定 QA：**

- E1 — Did a 103 year old woman recover from Covid?
  Dr Zeng Yulan reported - she had no underlying health conditions apart from mild bronchitis.
  
  Her daughter-in-law  said - After 6 days of treatment, her body returned to normal. Two nucleic acid tests were negative and returned to normal. The next few days have been nutritional support therapy. My mother-in-law's body recovered quickly.

**冻结后关联的历史信息：** 分层 `correct_insufficient`；旧审计 证据不足；基准 SUPPORTED；D SUPPORTED（correct）。这些值均未修改。

## EB04 / MFR-2049

**原句：** Former Kenyan election commissioner Roselyn Akombe has died.

**历史语境：** `{"claim_date": "2019-06-24", "speaker": "Kate Mwikali", "location_ISO_code": "KE"}`

**完整核验对象：** Akombe 在 2019-06-24 时是否已经去世。
**物质性断言：** 指定人物在该时点已死亡
**完整原句：** 有歧义

**较窄或改写后的对象：** 该人物的 Twitter 是否在传言之后出现了被归属于她的新发布。
**变更类型：** `proxy_replacement`；**该对象关系：** 支持

Yes 支持问题所述的后续发布；若能确认本人即时行为，可反驳死亡。但简略 QA 未排除代发或定时内容，因此不把账号活动自动当作生存证明。

**缺口／边界：** 发布内容、时间、本人认证或其他可靠生存证据。

**待人工确认：** 这条 Yes 是否足以认证本人在传言之后仍活着？

**限定检查：**
- time：问题给出发布发生在该说法之后，但没有具体时间。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：发文与本人仍活着之间依赖作者、定时发布等前提。
- attribution：Yes 没有说明本人即时操作还是账号活动。

**完整给定 QA：**

- E1 — Did Roselyn Akombe publish something on her Twitter account after this claim was made?
  Yes

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 反驳；基准 REFUTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB05 / MFR-0450

**原句：** In June 2020, 46 US states had gyms/fitness centers open, while North Carolina was one of four states that did not.

**历史语境：** `{"claim_date": "2020-06-22", "speaker": "Dan Forest", "location_ISO_code": "US"}`

**完整核验对象：** 2020 年 6 月是否仅四州健身房未开放，且北卡是其中之一。
**物质性断言：** 北卡未开放；其他未开放州有且仅有三州；其余 46 州开放
**完整原句：** 支持

**较窄或改写后的对象：** 北卡及另外三个州当时是否关闭健身房。
**变更类型：** `scope_narrowing`；**该对象关系：** 支持

E1 说明北卡关闭原因，E2 完整回答其他哪些州关闭。按一般完整 QA 回答解释，四州关闭对应其余 46 州开放；若名单只是例子则应降为不足。

**缺口／边界：** 若需强认证，应补同日完整州政策表；当前决定采用完整列举的语用解释。

**待人工确认：** E2 是穷尽名单还是举例？是否允许由该问答推导 46？

**限定检查：**
- time：按问答针对同一事件的通常语境读取，不另造日期。
- quantity_unit：将 E2 的三个州视为对问题的完整列举，结合北卡为四州。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：结论依赖列举具有穷尽性，而非仅举例。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Why were gyms closed in North Carolina?
  Due to rising number of covid-19 cases and hospitalizations
- E2 — What other states had the gyms closed?
  New Jersey, New York and Massachusetts

**冻结后关联的历史信息：** 分层 `error_ambiguous`；旧审计 有歧义；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB06 / MFR-2018

**原句：** Smallpox Treatment MR-VAC Is A Slow Poison For Children

**历史语境：** `{"claim_date": "2019-06-27", "speaker": null, "location_ISO_code": "IN"}`

**完整核验对象：** MR-VAC 是否是天花治疗品并且是儿童慢性毒药。
**物质性断言：** MR-VAC 用于天花；该品对儿童构成慢性毒害
**完整原句：** 反驳

**较窄或改写后的对象：** MR-VAC 的适用疾病是否为天花。
**变更类型：** `scope_narrowing`；**该对象关系：** 反驳

按 E1 对适用疾病的直接回答，天花分类不成立，已构成物质性子断言反证；无需将 E2 解释为所有风险均为零。

**缺口／边界：** 现实医疗安全和原研究未核验；这里只评给定 QA 的语义。

**待人工确认：** 适用疾病的直接回答是否足以反驳这条复合句？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：E2 排除所讨论死亡与疫苗关联，不能扩展为无任何风险的保证。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：E1 给出的适用疾病为麻疹及风疹；原句把疾病类别混淆。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — What diseases is a MR-VAC used for ?
  Measles and rubella virus
- E2 — Is there any proof that the MR Vaccine is dangerous for children?
  These rumours are still in circulation despite the central investigating team ruling out any linkage between these deaths and MR vaccines. The team leader of the health officials from the Ministry of Health & Family Welfare (MoH&FW), Dr. Haldar, commented that these deaths were due to other medical conditions and not due to the MR vaccine.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 反驳；基准 REFUTED；D SUPPORTED（false_negative）。这些值均未修改。

## EB07 / MFR-1771

**原句：** Sinn Féin MPs do not receive parliamentary salaries.

**历史语境：** `{"claim_date": "2019-09-04", "speaker": "Chris Hazzard MP", "location_ISO_code": "GB"}`

**完整核验对象：** Sinn Fein 议员是否不领取议会工资。
**物质性断言：** 不领议会工资
**完整原句：** 支持

**较窄或改写后的对象：** Sinn Fein 议员是否不领取议会工资。
**变更类型：** `unchanged`；**该对象关系：** 支持

E2 同时允许领取津贴并说明不作为议员领薪，二者没有逻辑矛盾。

**缺口／边界：** 给定 QA 内无关键缺口。

**待人工确认：** 工资与津贴应采用哪个明确分类？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：津贴金额不是工资金额。
- negation：E2 直接说 none ... paid as members。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：expenses/allowances 与 parliamentary salaries 不能互换。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Do Sinn fein take part in UK parliament?
  As MPs, we take no part in the Westminster parliament but in every other way we provide active representation for our constituents.
- E2 — Do Sinn Fein claim expenses/allowances from Parliament?
  Each MP will receive allowances of over stg £100,00, none of them will be paid as members of Parliament.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB08 / MFR-2452

**原句：** West Virgina has fewer science, technology, engineering and math graduates than any neighbouring state.

**历史语境：** `{"claim_date": "2019-03-19", "speaker": "President E. Gordon Gee", "location_ISO_code": "US"}`

**完整核验对象：** 西弗吉尼亚 STEM 毕业生人数是否低于每一个邻州。
**物质性断言：** STEM 毕业生计数；比所有邻州少
**完整原句：** 证据不足

**较窄或改写后的对象：** 西弗吉尼亚 STEM 毕业生人数是否低于每一个邻州。
**变更类型：** `unchanged`；**该对象关系：** 证据不足

E1 只有地理边界，缺少比较两侧的毕业生统计；既不能支持也不能反驳大小关系。

**缺口／边界：** 同年、同口径的本州和全部邻州 STEM 毕业生数。

**待人工确认：** 是否承认仅有邻州名单无法判断人数比较？

**限定检查：**
- time：毕业年份或统计期未给出。
- quantity_unit：没有任何州的毕业生数。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：知道邻州集合不等于证明每个比较成立。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Which states share a border with West Virginia
  It’s bordered by Ohio, Pennsylvania, and Maryland in the north; Maryland and Virginia in the east; Virginia and Kentucky in the south; and Kentucky and Ohio in the west.

**冻结后关联的历史信息：** 分层 `error_insufficient`；旧审计 证据不足；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB09 / MFR-0691

**原句：** Audio Clip hears Amy McGrath saying, “I am further left, I am more progressive than anybody in the state of Kentucky.”

**历史语境：** `{"claim_date": "2020-05-20", "speaker": "Amy Mcgrath", "location_ISO_code": "US"}`

**完整核验对象：** 音频中是否确为 Amy McGrath 说出所列完整原话。
**物质性断言：** 音频说话人为 McGrath；原话内容与引用相同
**完整原句：** 证据不足

**较窄或改写后的对象：** McGrath 是否说过自己比肯塔基州任何人都更进步。
**变更类型：** `scope_narrowing`；**该对象关系：** 证据不足

QA 给出引语讨论和发布者，但未提供音频/转录或明确确认原话。不能将对手发布等同于伪造，也不能将讨论引语等同于确认。

**缺口／边界：** 音频、完整转录、说话人认证和上下文。

**待人工确认：** 引语被讨论是否已足以视为说过，还是需要原始材料？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：音频来源与内容认证不同。
- attribution：经纪人不确定上下文、对手发布音频都不认证说话人或完整原话。

**完整给定 QA：**

- E1 — Did Amy Mcgrath make any comments about being more progressive than anyone in Kentucky
  Mark Nickolas, McGrath’s campaign manager, said he wasn’t sure of the context of the quote
- E2 — Where was the audio clip released from
  It was released by the U.S. Rep. Andy Barr’s campaign

**冻结后关联的历史信息：** 分层 `error_insufficient`；旧审计 证据不足；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB10 / MFR-0014

**原句：** President Muhammadu Buhari sign a new Police bill to allow officers arrest without a warrant

**历史语境：** `{"claim_date": "2020-08-24", "speaker": "Wanazila (@wana_)", "location_ISO_code": "NG"}`

**完整核验对象：** 按 2020-08-24 的语境，Buhari 是否已经签署所述新的无证逮捕法案。
**物质性断言：** 法案已签署；允许特定无证逮捕；签署不晚于主张时点
**完整原句：** 反驳

**较窄或改写后的对象：** 忽略 8 月日期后，Buhari 是否于 2020 年签署了包含无证逮捕条款的新法。
**变更类型：** `time_removed`；**该对象关系：** 支持

固定日期有效时，未来签署不能支持已经签署；删除日期后 E3/E4 则支持法案与权限。冲突首先指向时间语境，不证明继承标签一定错误。

**缺口／边界：** 核实 claim_date 的含义、是否存在同名早期法案及报道引用时点。

**待人工确认：** 这条任务应按 8 月时点还是 9 月后法案事实评分？

**限定检查：**
- time：E3 明确为 9 月 16 日，晚于提供的 8 月 24 日。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：允许不等于所有情形都能逮捕。
- scope：E4 限定合理怀疑及法律例外；原句没有明确声称无条件授权。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — In Nigeria, is there a new Police Bill to allow officers to arrest people without a warrant or court order?
  Yes, President Buhari introduced a new police bill which allows the police to arrest without a warrant or court order is true. The bill is confirmed to have been in place since September 16, 2020.
- E2 — In Nigeria, is there a Police Bill that allows officers to arrest people without a warrant or court order?
  Yes, President Buhari introduced a new police bill which allows the police to arrest without a warrant or court order is true but only under certain circumstances.
- E3 — When did President Buhari sign a bill repealing the Police Act Cap. P19. Laws of the Federation, 2004?
  The president in a memo dated September 16, 2020, communicated his assent to the Bill to the National Assembly, through the Clerk of the legislature.
- E4 — Did the Bill introduced on September 16 2020, give police officers the power to arrest a suspect without a warrant?
  n summary, the bill states that a police officer has the power to arrest whom he suspects (on a reasonable ground) of having committed an offence unless the law creating the offence provides that the suspect cannot be arrested without a warrant.

**冻结后关联的历史信息：** 分层 `label_date_conflict`；旧审计 反驳；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB11 / MFR-2233

**原句：** Sadhvi Pragya said Manohar Parrikar died of cancer because he allowed the consumption of beef in Goa

**历史语境：** `{"claim_date": "2019-04-27", "speaker": null, "location_ISO_code": null}`

**完整核验对象：** Sadhvi Pragya 是否说过 Parrikar 因准许吃牛肉而患癌死亡。
**物质性断言：** 特定人物说出该因果言论
**完整原句：** 证据不足

**较窄或改写后的对象：** Sadhvi Pragya 是否作出这段关于 Parrikar 死因的发言。
**变更类型：** `unchanged`；**该对象关系：** 证据不足

来源存疑和 lack of evidence 不能直接推出她从未说过；而且所给引语内容不同。

**缺口／边界：** 对应原句的原始发言、可靠转录或针对该引语的明确反证。

**待人工确认：** 无证据的引语应计反驳还是证据不足？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：QA 展示的禁牛肉引语与原句癌症死因引语并不相同。
- attribution：材料称某疑似引语无证据，而非直接认证其未说过。

**完整给定 QA：**

- E1 — Where did the statement "Will Totally Ban Beef in States like Goa, North-East, If BJP Comes to Power at the Centre: Sadhvi Pragya" originate from?
  IndiaScoops
- E2 — Is IndiaScoops a credible news site?
  The supposed quote from Sadhvi Pragya in IndiaScoops has no evidence. In the article, IndiaScoops states: "These comments were not made before the media, or at a public gathering but in front of a group of followers."

**冻结后关联的历史信息：** 分层 `error_insufficient`；旧审计 证据不足；基准 REFUTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB12 / MFR-0783

**原句：** Seating arrangement in Sudarshan 35mm cinema has been rearranged to suit physical distancing norms

**历史语境：** `{"claim_date": "2020-05-03", "speaker": null, "location_ISO_code": "IN"}`

**完整核验对象：** 影院是否改变了座位布局，且改变是为满足间距规范。
**物质性断言：** 曾重新安排座位；目的/结果符合防疫规范
**完整原句：** 证据不足

**较窄或改写后的对象：** 现有座位之间是否至少相隔三英尺。
**变更类型：** `proxy_replacement`；**该对象关系：** 支持

答案支持当前间距；问句中的 changed 和目的不能单独补上重新安排这一事件及规范要求。

**缺口／边界：** 前后座位布局或改造声明，以及当时适用间距规范。

**待人工确认：** 原任务核验的是改造事件还是只核验现在的间距？

**限定检查：**
- time：答案只描述当前布局，缺少变化前后。
- quantity_unit：三英尺明确出现。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：当前间距不自动证明曾改造、改造动机或适用规范达标。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Has the seating been changed in Sudarshan 35mm cinema to suit social distancing ?
  Seats are arranged with a gap of at least three feet between the seats where the audience sits. (translated)

**冻结后关联的历史信息：** 分层 `correct_decisive`；旧审计 支持；基准 SUPPORTED；D SUPPORTED（correct）。这些值均未修改。

## EB13 / MFR-1819

**原句：** President Trump wanted the USA to buy Greenland from Denmark.

**历史语境：** `{"claim_date": "2019-08-20", "speaker": "Donald Trump", "location_ISO_code": "US"}`

**完整核验对象：** Trump 是否希望美国购买格陵兰，而非交易是否可行或成交。
**物质性断言：** Trump 有购买意愿
**完整原句：** 支持

**较窄或改写后的对象：** Trump 是否表达美国收购格陵兰的兴趣。
**变更类型：** `unchanged`；**该对象关系：** 支持

E2 对兴趣直接回答 Yes；E1 也称这是 Trump 的购买想法。卖方拒绝不改变其意愿。

**缺口／边界：** 给定 QA 内无关键缺口。

**待人工确认：** 是否明确把意愿与可行性分开？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：wanted 是意愿；not for sale 是卖方条件。
- scope：没有成交不反驳购买意愿。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Is Greenland for sale?
  Greenland is not for sale and U.S. President Donald Trump’s idea of buying the semi-autonomous Danish territory in the Arctic from Denmark is “an absurd discussion,” Denmark’s prime minister said.
- E2 — Did Trump show an interest in the USA acquiring Greenland?
  Yes

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB14 / MFR-1822

**原句：** The UK has lost its measles free status just three years after the virus was eliminated.

**历史语境：** `{"claim_date": "2019-08-18", "speaker": "Department of Health and Social Care,", "location_ISO_code": "GB"}`

**完整核验对象：** 英国是否在获麻疹消除状态约三年后于 2019 年失去该状态。
**物质性断言：** 2016 年获消除状态；2019 年失去状态；时间间隔三年
**完整原句：** 支持

**较窄或改写后的对象：** 英国麻疹消除状态是否从 2016 年到 2019 年发生变化。
**变更类型：** `unchanged`；**该对象关系：** 支持

E1/E3 分别给出获得与失去状态的年份，E2 明确消除仍允许孤立病例，避免把术语按零病例解释。

**缺口／边界：** 给定 QA 内无关键缺口；精确日期未要求。

**待人工确认：** 是否同意按 QA 的公共卫生技术定义理解 eliminated？

**限定检查：**
- time：2016 到 2019 为三年。
- quantity_unit：年差可直接计算，不宣称精确到日期。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：elimination 为技术状态，不表示病毒在全球或所有病例中完全不存在。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Did the WHO ever announce that the UK had eliminated the measles virus
  The WHO listed the UK among 42 other countries that had eliminated the virus s of 2016
- E2 — Does "eliminated" mean that there were no cases of the measles virus in the year it was declared
  WHO defines measles elimination as the absence of circulating measles, in the presence of high vaccine coverage, along with good systems to identify cases of the disease. In countries that have eliminated measles, measles can still occur, but these will be isolated cases that only have limited spread within the community.
- E3 — Has the WHO removed the UK from the list of countries that were measles free
  In 2019, WHO determined that the UK could no longer be consider as ‘eliminated’ and that transmission of measles had been re-established.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB15 / MFR-1808

**原句：** PLATO SAID, ‘YOU CAN DISCOVER MORE ABOUT A PERSON IN AN HOUR OF PLAY THAN IN A YEAR OF CONVERSATION’?

**历史语境：** `{"claim_date": "2019-08-24", "speaker": "Life Quotes", "location_ISO_code": null}`

**完整核验对象：** 该 play/conversation 引语是否归于 Plato。
**物质性断言：** Plato 说过该引语
**完整原句：** 支持

**较窄或改写后的对象：** 该引语是否归于 Plato。
**变更类型：** `unchanged`；**该对象关系：** 支持

E2 对同一完整引语的作者直接作答 Plato，因此给定参考支持归属。若外部史料不同，需要另建来源核查而非静默用常识覆盖 QA。

**缺口／边界：** 原始作品或可靠引语史料的真实性未核验。

**待人工确认：** 这次评分接受给定归属参考，还是要求验证参考自身真伪？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：引语中一小时/一年属于被引用内容，不是待实证的行为科学结论。
- attribution：E2 明确归于 Plato；这是对参考文字的接受，不认证史料。

**完整给定 QA：**

- E1 — Who is plato
  Plato was an Athenian philosopher during the Classical period in Ancient Greece, founder of the Platonist school of thought and the Academy (Akademia), the first institution of higher learning in the Western world.
- E2 — Which philosopher made the statement, 'You can discover more about a person in an hour of play than in a year of conversation'.
  The philosopher was Plato

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB16 / MFR-1733

**原句：** Hunter Biden made millions of dollars from a deal made in China. The deal put $1.5 billion into a fund after one quick meeting in China which he flew into on Air Force Two.

**历史语境：** `{"claim_date": "2019-09-25", "speaker": "Donald Trump", "location_ISO_code": "US"}`

**完整核验对象：** Hunter Biden 是否获利数百万且中国向相关基金实际投入 15 亿美元。
**物质性断言：** 个人获利数百万；基金实际收到 15 亿美元；一次短会及专机行程背景
**完整原句：** 反驳

**较窄或改写后的对象：** 中国是否向涉及 Hunter Biden 的基金投入 15 亿美元。
**变更类型：** `scope_narrowing`；**该对象关系：** 反驳

E3 对实际注资直接回答 No；其余部分未核实不消除这个明确反证。

**缺口／边界：** 其他获利与行程细节仍缺，但不妨碍已有反证。

**待人工确认：** 是否同意一项明确反证足以判该合取主张不成立？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：交易宣传金额与实际注资不同。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：E3 否定一个物质性子断言即可反驳复合句。
- attribution：E2 是书中的说法，不能当作实际资金流认证。

**完整给定 QA：**

- E1 — Where does the claim come from that Hunter Biden got China to put $1.5bn in a fund?
  Book by Peter Schweizer, “Secret Empires,” that first detailed how Hunter Biden flew to China on Air Force Two with his father in 2013.
- E2 — What does the book claim?
  Schweizer wrote in a summary of the 2018 book that 10 days after the Bidens arrived in China, “Hunter Biden’s firm scored a $1.5 billion deal with a subsidiary of the Chinese government’s Bank of China.”
- E3 — Did the Chinese put $1.5bn into a fund involving Hunter Biden?
  No

**冻结后关联的历史信息：** 分层 `correct_decisive`；旧审计 反驳；基准 REFUTED；D REFUTED（correct）。这些值均未修改。

## EB17 / MFR-2100

**原句：** The growth of the Russian economy in the decade from 1999 to 2008 averaged 6.9%

**历史语境：** `{"claim_date": "2019-06-12", "speaker": "Alexey Kudrin", "location_ISO_code": "RU"}`

**完整核验对象：** 俄罗斯 1999–2008 年实际 GDP 平均年增长是否为 6.9%。
**物质性断言：** 1999–2008 期间；平均年实际 GDP 增长 6.9%
**完整原句：** 支持

**较窄或改写后的对象：** 俄罗斯 1999–2008 年实际 GDP 平均年增长是否为 6.9%。
**变更类型：** `unchanged`；**该对象关系：** 支持

答案直接给出相同期间、实际 GDP 和年均 6.9%，语义与原句一致。

**缺口／边界：** 给定 QA 内无关键缺口。

**待人工确认：** 平均年增长与累计增长的口径是否已固定？

**限定检查：**
- time：期间一致。
- quantity_unit：6.9% 是年均增长，非十年累计增长。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：按经济增长的通常 GDP 口径读取。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — What was Russia's average  economic growth between 1999 and 2008?
  (1999-2008) economic growth with real gross domestic product (GDP) increased by 6.9% annually on average.

**冻结后关联的历史信息：** 分层 `correct_decisive`；旧审计 支持；基准 SUPPORTED；D SUPPORTED（correct）。这些值均未修改。

## EB18 / MFR-0231

**原句：** US healthcare workers still don't have enough PPE during the COVID-19 pandemic

**历史语境：** `{"claim_date": "2020-07-25", "speaker": "Joe Biden", "location_ISO_code": "US"}`

**完整核验对象：** 截至给定时点，美国医护是否仍缺少足够 PPE。
**物质性断言：** 美国医护存在 PPE 短缺；短缺持续到主张时点
**完整原句：** 证据不足

**较窄或改写后的对象：** 调查护士是否广泛重复使用一次性 PPE。
**变更类型：** `proxy_replacement`；**该对象关系：** 支持

E4/E5 描述复用和消毒，不直接回答资源供给是否不足；复用可能与政策等因素有关。不能仅凭提问包含 shortage 就补出因果关系。

**缺口／边界：** 调查中明确的不足报告、复用原因及调查日期。

**待人工确认：** 复用是否足以定义短缺，还是必须有不足/原因的直接证据？

**限定检查：**
- time：未给调查时间，无法确认 still 的具体时点。
- quantity_unit：87% 是复用比例，不是短缺比例。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：复用/消毒是短缺线索，缺少其因短缺发生的明确连接。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Is PPE regulated?
  PPE is regulated by the FDA to ensure it is resistant to rips/tears and effectively blocks fluids.
- E2 — Which Health care workers must wear PPE?
  Healthcare workers directly caring for people with COVID-19 must wear full PPE,
- E3 — What does PPE consist of?
  PPE items include gowns/clothing, gloves, face shields or goggles, surgical masks and/or respirator masks.
- E4 — Did health care workers report a shortage of ppe in the U.S during the covid pandemic?
  (NNU’s) second COVID-19 survey of U.S. nurses showed 87% of nurses who work at hospitals reported reusing at least one
  piece of single-use PPE. Reusing single-use PPE is a dangerous
  practice that can increase exposures to nurses, other staff, and
  to patients.
- E5 — Did health care workers report a shortage of ppe in the U.S during the covid pandemic?
  54% of nurses who work at hospitals say their employer has
  implemented a decontamination program to “clean” single-use
  PPE, such as N95 respirators, between uses. Whilst Decontamination of
  single-use PPE has not been proven to be safe nor effective

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB19 / MFR-1198

**原句：** Russian Academy of Sciences Takes Aim at Musk’s SpaceX Satellites

**历史语境：** `{"claim_date": "2020-02-27", "speaker": "Nikolai Samus", "location_ISO_code": "RU"}`

**完整核验对象：** 俄罗斯科学院是否针对 SpaceX 卫星提出批评。
**物质性断言：** 科学院批评 SpaceX 卫星
**完整原句：** 支持

**较窄或改写后的对象：** 俄罗斯科学院是否担忧卫星光线影响空间照片。
**变更类型：** `scope_narrowing`；**该对象关系：** 支持

E1 陈述照片受影响的投诉及科学院担忧，支持惯用语意义上的批评。

**缺口／边界：** 给定 QA 内无关键缺口。

**待人工确认：** 是否同意 takes aim 的语境含义是批评？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：takes aim 在新闻语境为批评，不要求物理射击。
- attribution：E1 明确提到 Russian academy concerns。

**完整给定 QA：**

- E1 — What is the complaint made by  the Russian Academy of Science against Musks SpaceX satelites?
  Light From Elon Musk's Starlink Satellites Ruins Space Photos, Says Russian Government Agency.
  
  the Russian academy's concerns are shared by colleagues from the European Space Agency and it will take them to the U.N.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB20 / MFR-0953

**原句：** Bill Withers left $2 Million estate to trump Re-election Campaign.

**历史语境：** `{"claim_date": "2020-04-03", "speaker": "Bustatroll.org", "location_ISO_code": "US"}`

**完整核验对象：** Bill Withers 是否将 200 万美元遗产留给 Trump 连任竞选。
**物质性断言：** 200 万美元遗产；受益方为竞选活动；实际遗赠行为
**完整原句：** 证据不足

**较窄或改写后的对象：** Bill Withers 是否确有该遗赠行为。
**变更类型：** `scope_narrowing`；**该对象关系：** 证据不足

E1 只认证报道来自讽刺网站，无法单独证明事件发生或未发生。

**缺口／边界：** 遗嘱、遗产执行或竞选收款等可靠记录。

**待人工确认：** 应把讽刺来源判作事件为假，还是只说明现有证据不足？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：没有遗产金额或付款记录。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：来源类别与现实事件真假不能等同。
- attribution：讽刺网站来源降低可信度，但不是遗赠事实的直接否定。

**完整给定 QA：**

- E1 — Which website published this claim?
  the story was published by Bustatroll.org, which is a satirical website.

**冻结后关联的历史信息：** 分层 `correct_insufficient`；旧审计 证据不足；基准 REFUTED；D REFUTED（correct）。这些值均未修改。

## EB21 / MFR-1195

**原句：** Mike Pence moved decisively when confronted with a disturbing HIV outbreak in a rural Indiana county in 2014-15 when he was governor of the state.

**历史语境：** `{"claim_date": "2020-02-27", "speaker": "mike pence", "location_ISO_code": "US"}`

**完整核验对象：** Pence 对疫情是否采取了所谓果断的应对。
**物质性断言：** 2014–2015 年发生疫情；Pence 的应对可称果断
**完整原句：** 有歧义

**较窄或改写后的对象：** 从发现异常到宣布紧急状态是否经过四个月。
**变更类型：** `proxy_replacement`；**该对象关系：** 支持

延迟和更早应对可减少疫情是批评依据，但是否足以反驳 decisively 取决于其含义和评价标准。

**缺口／边界：** 明确把 decisively 操作化为时效或行动力度，并说明标准。

**待人工确认：** 果断在这里意味着及时，还是行动力度？什么条件构成反证？

**限定检查：**
- time：11 月到次年 3 月及四个月延迟明确。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：decisively 是缺少操作定义的评价词；不能自动等同于立刻行动。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — When did health authorities first notice an unusually high number of HIV cases in Scott County, Indiana during the outbreak in 2014-15?
  November 2014
- E2 — After health authorities first noticed an unusually high number of HIV cases in Scott County, Indiana, how long did it take for Mike Pence to declare a public health emergency and authorize a needle exchange program for the county?
  4 months - the Governor of Indiana declared a public health emergency on March 26, 2015 after health authorities first noticed the unusually high number of HIV infections in November 2014.
- E3 — Could the scale of the HIV outbreak in Scott County, Indiana in 2014-15 have been reduced by an earlier public health response?
  Yes

**冻结后关联的历史信息：** 分层 `error_ambiguous`；旧审计 有歧义；基准 REFUTED；D SUPPORTED（false_negative）。这些值均未修改。

## EB22 / MFR-2445

**原句：** United States G.D.P is above 3 percent for the first time in fourteen years but the press took odd months and said it was 2.9.

**历史语境：** `{"claim_date": "2019-03-20", "speaker": "President Donald Trump", "location_ISO_code": "US"}`

**完整核验对象：** 媒体所报 2.9% 是否来自挑选零散月份。
**物质性断言：** GDP 首次超过 3% 的历史断言；媒体通过挑月份得到 2.9%
**完整原句：** 反驳

**较窄或改写后的对象：** 所指 2.9% 是否由媒体挑选零散月份得出。
**变更类型：** `scope_narrowing`；**该对象关系：** 反驳

E1 直接定义所指 2.9% 为完整年度水平变化，与挑零散月份解释冲突。

**缺口／边界：** 首个 3% 等其他子断言的历史数据仍缺；已有反证足够。

**待人工确认：** 是否同意 QA 定义的是原句所指同一个 2.9%？

**限定检查：**
- time：E1 明确完整年度间比较。
- quantity_unit：年均水平与季度/月份口径不能混同。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：反驳的是 odd months 子断言，不宣称核实首次超过 3% 的全部历史。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — What does the 2.9% figure refer to?
  Real GDP increased 2.9 percent in 2018 (from the 2017 annual level to the 2018 annual level)

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 反驳；基准 REFUTED；D SUPPORTED（false_negative）。这些值均未修改。

## EB23 / MFR-2718

**原句：** More than 12.5 crore Soil Health Cards have been distributed in India.

**历史语境：** `{"claim_date": "2019-02-05", "speaker": "BJP Government", "location_ISO_code": "IN"}`

**完整核验对象：** 发放数量是否超过 12.5 crore。
**物质性断言：** Soil Health Cards 发放量 >12.5 crore
**完整原句：** 支持

**较窄或改写后的对象：** 发放数量是否超过 12.5 crore。
**变更类型：** `unchanged`；**该对象关系：** 支持

在同一口径与事件语境下，17.53 大于 12.5，直接支持下界主张。

**缺口／边界：** 若 QA 实为后期统计需另核时点；当前包未显示不同时间。

**待人工确认：** 是否把 more than 按不等式而非精确值评分？

**限定检查：**
- time：按该 QA 对应当前主张事件读取 till now。
- quantity_unit：同为 crore，17.53 >12.5。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：阈值不等式不是要求精确等于 12.5。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — How many Soil Health Cards have been distributed in India?
  Total of 17.53 crore Soil Health Card have been distributed till now.

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB24 / MFR-0779

**原句：** COVIDsafe app “hidden” rules could allow workplaces and supermarkets to bar people who haven’t installed the program on their phone.

**历史语境：** `{"claim_date": "2020-05-03", "speaker": "Rosie Meeson", "location_ISO_code": "AU"}`

**完整核验对象：** COVIDsafe 规则是否允许商家或工作场所因未装 app 而拒绝进入。
**物质性断言：** 规则授权此类拒绝进入行为
**完整原句：** 反驳

**较窄或改写后的对象：** 规则是否允许因未装 app 拒绝进入。
**变更类型：** `unchanged`；**该对象关系：** 反驳

E1 直接否定原句核心的法律授权命题。这里只接受历史 QA，不提供现实法律意见。

**缺口／边界：** 原法规真实性未另核；给定 QA 内关系明确。

**待人工确认：** 是否明确区分允许拒绝与实际发生拒绝？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：同一授权问题直接回答 No。
- modality：核验的是规则允许，不是现实中是否有人违法拒绝。
- scope：无需判断 hidden 的宣传措辞即可反驳核心权限。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — Do rules surrounding the installation of the Australian Covid safe app allow Workplaces and business places to deny access to those without the app installed?
  No

**冻结后关联的历史信息：** 分层 `correct_decisive`；旧审计 反驳；基准 REFUTED；D REFUTED（correct）。这些值均未修改。

## EB25 / MFR-0814

**原句：** New York is one of only 12 states in the USA where the average gallon of gas costs more than $2.00.

**历史语境：** `{"claim_date": "2020-04-27", "speaker": "American Automobile Association", "location_ISO_code": "US"}`

**完整核验对象：** 2020-04-27 时纽约是否属于仅 12 个平均油价超过 2 美元的州。
**物质性断言：** 纽约 >2 美元；满足阈值的州仅 12 个；对应 4 月 27 日
**完整原句：** 支持

**较窄或改写后的对象：** 在 4 月 27 日的统计中纽约是否属于上述 12 州。
**变更类型：** `unchanged`；**该对象关系：** 支持

E2 直接陈述原句，E1 提供对应日期背景；较晚且内部矛盾的 E3 不推翻同日参考。

**缺口／边界：** 若需独立认证应补 4 月 27 日全州表；参考自身未核实。

**待人工确认：** E2 的事件时点可否由同组 E1 确定？阈值边界应如何处理？

**限定检查：**
- time：E1 对应 4 月 27 日；E3 是 5 月 4 日，不当作同日反证。
- quantity_unit：E1 用 >=2，E2 明确 >2 且 12 州；E3 的 1.99 与 above 内部不一致。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：选择直接匹配原命题的 E2，并保留其他参考缺陷。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — At the time of the claim, ie 27/04/2020, how many USA states had unleaded regular gasoline that cost more than $2.00 a gallon?
  As gas prices continue to push cheaper across the country, only one dozen states carry an average of $2/gallon or more.
- E2 — Is New York one of the states which has an average gas price of US$2/gallon or more?
  New York is one of only 12 states where the average gallon of gas costs more than $2.00, according to numbers provided by the AAA of Western and Central New York.
- E3 — Is New York one of the states which has an average gas price of US$2/gallon or more?
  Only four states in the region (Mid-Atlantic and Northeast) carry gas prices above $2/gallon: Washington, D.C. ($2.17), New York ($2.15), Pennsylvania ($2.02) and New Jersey ($1.99).
  (May 04, 2020)

**冻结后关联的历史信息：** 分层 `candidate_repair`；旧审计 支持；基准 SUPPORTED；D REFUTED（false_positive）。这些值均未修改。

## EB26 / MFR-1274

**原句：** Two racist black thugs in Brunswick, Georgia, shot a white baby in the face for fun.

**历史语境：** `{"claim_date": "2020-02-04", "speaker": "The Daily Archives", "location_ISO_code": "US"}`

**完整核验对象：** 所述枪击事件、人物属性及 for fun 动机是否都成立。
**物质性断言：** 所述枪击事件与人物；人物被称为 racist；行为动机为取乐
**完整原句：** 有歧义

**较窄或改写后的对象：** 该事件是否因婴儿肤色而发生。
**变更类型：** `target_rewrite`；**该对象关系：** 反驳

No 直接反驳按肤色行凶的问句；是否足以反驳原句取决于将 racist 读为行为动机还是人物属性。其余事件和取乐动机未获回答。

**缺口／边界：** 原报道事件资料、人物属性/动机证据，以及核验对象定义。

**待人工确认：** 原句的 racist 是否等同于肤色构成此次行为动机？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：原句称行为人为 racist，但明确动机为 for fun；不严格等同于 because of skin colour。
- attribution：原句带评价性人物描述，QA 否定的是种族动机命题。

**完整给定 QA：**

- E1 — Was a baby reportedly shot in the face by thugs due to the colour of his skin in Brunswick, Georgia?
  No

**冻结后关联的历史信息：** 分层 `correct_ambiguous`；旧审计 有歧义；基准 REFUTED；D REFUTED（correct）。这些值均未修改。

## EB27 / MFR-2157

**原句：** Wisconsin's prison population expanded and vacancy rates for correctional officers went from 2.9% to 15.2%" over the last eight years.

**历史语境：** `{"claim_date": "2019-05-21", "speaker": "Chris Taylor", "location_ISO_code": "US"}`

**完整核验对象：** 监狱人数是否增长且狱警空缺率从 2.9% 升至 15.2%。
**物质性断言：** 监狱人数增长；狱警 vacancy rate 的两个端点；过去八年口径
**完整原句：** 证据不足

**较窄或改写后的对象：** 2011–2018 年监狱人数是否从 21941 增至 23675。
**变更类型：** `scope_narrowing`；**该对象关系：** 支持

E1/E2 支持人数增长；E3/E4 是离职率，不能用不同百分比反驳或支持空缺率。

**缺口／边界：** 相同定义和期间的空缺率数据。

**待人工确认：** 是否同意离职率不能代替岗位空缺率？

**限定检查：**
- time：2013–14、2017–18 的离职率不是原句空缺率端点。
- quantity_unit：turnover rate 与 vacancy rate 不同。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：一个子断言有支持不能支持整条合取。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — What was the prison population in 2011?
  21,941
- E2 — What was the prison population in 2018?
  23,675 or 7.9 percent
- E3 — What was the turnover rate in 2013-2014 for correctional officers?
  17.8 percent
- E4 — What was the turnover rate in 2017-2018 for correctional officers?
  26.1 percent

**冻结后关联的历史信息：** 分层 `error_insufficient`；旧审计 证据不足；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB28 / MFR-1005

**原句：** Extinction Rebellion issued a flyer that reads: “Corona is the cure, humans are the disease” .

**历史语境：** `{"claim_date": "2020-03-26", "speaker": "NO Greens - Real Conservation, Not Green Lies", "location_ISO_code": "AU"}`

**完整核验对象：** 该 flyer 是否由 Extinction Rebellion 组织正式发布。
**物质性断言：** flyer 的组织归属
**完整原句：** 有歧义

**较窄或改写后的对象：** 发布账号是否由 XR UK 或 East Midlands 官方管理并代表组织。
**变更类型：** `scope_narrowing`；**该对象关系：** 反驳

E1 对官方管理和代表性给出明确否认；对谁实际制作及更广泛成员关联没有完整答案。原句的 issued by 范围未固定，因此完整归属保留歧义。

**缺口／边界：** 发布主体与组织授权的定义、调查结论。

**待人工确认：** 组织官方否认账号是否足以反驳宽泛的 issued by？

**限定检查：**
- time：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：运动整体、地方分支、成员个人和官方账号需区分。
- attribution：声明否认两分支管理及运动价值代表性，但说仍在调查。

**完整给定 QA：**

- E1 — Have extinction rebellion commented on this flyer and the account it was posted from ?
  This account is not managed by Extinction Rebellion UK or Extinction Rebellion East Midlands, and these messages are in no way a representation of the principles and values held by the movement and so are not the movement. We are investigating this now.

**冻结后关联的历史信息：** 分层 `error_ambiguous`；旧审计 有歧义；基准 REFUTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB29 / MFR-2859

**原句：** Nearly 1.5 crore doses of Rotavirus vaccine launched in India in March 2016 have been administered to India's children.

**历史语境：** `{"claim_date": "2018-05-01", "speaker": "Bharatiya Janata Party, India", "location_ISO_code": "IN"}`

**完整核验对象：** 2016 年 3 月推出的疫苗是否已向儿童施用近 1.5 crore 剂。
**物质性断言：** 2016 年 3 月推出；已施用近 1.5 crore 剂；对应给定时点
**完整原句：** 证据不足

**较窄或改写后的对象：** 截至 2018 年 2 月约 1.41 crore 儿童是否接受过该疫苗。
**变更类型：** `quantity_rewrite`；**该对象关系：** 支持

E3 回答使用 children 计数，原句使用 doses；没有每人剂次或实际总剂数，不能从人数推定剂数。

**缺口／边界：** 实际施用剂次及对应统计截止。

**待人工确认：** 此数据应按人数还是剂次数评分？

**限定检查：**
- time：推出日期支持；2 月到 5 月的累计变化未给出。
- quantity_unit：儿童人数不是剂次数；不能默认每人只一剂。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：1.41 与 nearly 1.5 的近似不是主要缺口，单位不一致才是。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — What is the Rotavirus?
  Rotavirus is a virus that causes severe diarrhea and vomiting. It affects mostly babies and young children. Diarrhea and vomiting can lead to serious dehydration (loss of body fluid). If dehydration is not treated, it can be deadly.
- E2 — When did the Indian government begin the Rotavirus vaccination roll-out?
  26th March 2016
- E3 — How many doses of Rotavirus vaccinations have been administered to India's children?
  Rotavirus vaccine has been administered to about 1.41 crores children across these nine states (as on February 2018).
- E4 — Where has the Rotavirus vaccination been introduced in India so far?
  Rotavirus vaccine has been introduced in 9 states namely Himachal Pradesh, Haryana, Odisha, Andhra Pradesh. Madhya Pradesh, Rajasthan, Assam, Tripura and Tamil Nadu.
- E5 — How many states are there in India?
  28
- E6 — How many children does the Indian government aim to immunise against Rotavirus through vaccination?
  The nationwide rotavirus vaccine programme aims to immunise 27 million children across the country.

**冻结后关联的历史信息：** 分层 `error_ambiguous`；旧审计 有歧义；基准 SUPPORTED；D NOT_ENOUGH_INFO（abstention）。这些值均未修改。

## EB30 / MFR-0203

**原句：** The Philippines, during the Marcos dictatorship, developed a missile system before China did.

**历史语境：** `{"claim_date": "2020-07-29", "speaker": "Maharlikan Atin Toh", "location_ISO_code": "PH"}`

**完整核验对象：** 菲律宾完成导弹系统研制的时间是否早于中国同类里程碑。
**物质性断言：** 两国同类研发里程碑；菲律宾时间早于中国
**完整原句：** 有歧义

**较窄或改写后的对象：** 菲律宾 1972 年研发日期是否早于中国核力量机构 1966 年成立日期。
**变更类型：** `event_rewrite`；**该对象关系：** 反驳

若 1966 年机构成立可证明导弹系统此前已研发，则能反驳原句；给定 QA 未建立这层连接。不能把事件名称不同的日期直接当作同一里程碑。

**缺口／边界：** 中国导弹系统研制完成或运行日期，以及机构成立与该里程碑的关系。

**待人工确认：** 1966 年核力量机构成立是否足以证明已经研制导弹系统？

**限定检查：**
- time：1972 晚于 1966 的日历比较明确。
- quantity_unit：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- negation：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- modality：无单独决定该判断的新增问题；按原文与 QA 语境保留。
- scope：develop missile system 与 establish strategic nuclear force 不是已证实等价的事件。
- attribution：无单独决定该判断的新增问题；按原文与 QA 语境保留。

**完整给定 QA：**

- E1 — When did the Philippines develop a missile system?
  December 1972.
- E2 — When did China develop a missile system?
  China's strategic nuclear force, referred to as the Second Artillery Corps, was established in Beijing on 1 July 1966

**冻结后关联的历史信息：** 分层 `correct_ambiguous`；旧审计 有歧义；基准 REFUTED；D REFUTED（correct）。这些值均未修改。
