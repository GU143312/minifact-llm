# D 的 33 条错误清单

继承标签保持不变。以下证据类别来自同一 Agent 的输入优先评审，不是人工金标准；原始完整 QA 见 [packet](packet.json)，每项维度和证据 ID 见 [review](review.json)。

## MFR-2157 / EA053

Wisconsin's prison population expanded and vacancy rates for correctional officers went from 2.9% to 15.2%" over the last eight years.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

囚犯人数确实上升，但给的是人员离职率而非职位空缺率；17.8/26.1 不能核对或反驳 2.9/15.2 的空缺指标。

## MFR-0675 / EA042

Russia exposes Covid-19 with Scientific Data as a Hoax, says its a Fake Pandemic

D：NOT_ENOUGH_INFO；继承标签：REFUTED；Agent：有歧义。

死因分类与统计透明度不等于证明疫情骗局；给出的官方结论和目标另有所指，但未明确完整核对是否说过原句，不能从不同结论自动推定所有说话事件的真假。

## MFR-0691 / EA029

Audio Clip hears Amy McGrath saying, “I am further left, I am more progressive than anybody in the state of Kentucky.”

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

竞选经理不确定语境，音频由对手发布；没有转录或真实性确认来核对完整引语与实际说话者。

## MFR-0572 / EA027

National polls have never predicted who will be president from the democratic party in the US presidential elections.

D：REFUTED；继承标签：SUPPORTED；Agent：证据不足。

只有民主党获胜名单，没有民调预测及准确性；名单还包含晚于主张日期的 2020 年结果。不能据获胜历史证明或反驳民调从未预测成功。

## MFR-0246 / EA054

Federal High Court has restrained Godwin Obaseki, the incumbent Edo state governor, from participating in the Peoples’ Democratic Party’s gubernatorial primaries in the state.

D：NOT_ENOUGH_INFO；继承标签：REFUTED；Agent：有歧义。

提起诉讼不等于法院批准；E2 要求不得排除已获党内资格者，却未说明 Obaseki 是否符合该条件。不能据该条件命令直接确认或否认对他的限制。

## MFR-2233 / EA113

Sadhvi Pragya said Manohar Parrikar died of cancer because he allowed the consumption of beef in Goa

D：NOT_ENOUGH_INFO；继承标签：REFUTED；Agent：证据不足。

给定 QA 核对的是禁牛肉引语，不是 Parrikar 因准许吃牛肉而死的引语；报道无证据也不等于已经证实原句的说话事件真假。

## MFR-2049 / EA084

Former Kenyan election commissioner Roselyn Akombe has died.

D：NOT_ENOUGH_INFO；继承标签：REFUTED；Agent：候选修复点。

QA 明确回答 Roselyn 本人在死亡传言之后发布内容，按其文字所述的本人行动，与此前已死冲突；不把单纯账号自动活动等同本人活动。

## MFR-2018 / EA062

Smallpox Treatment MR-VAC Is A Slow Poison For Children

D：SUPPORTED；继承标签：REFUTED；Agent：候选修复点。

MR-VAC 针对麻疹/风疹而非所称天花；E2 还明确排除所引死亡与疫苗的联系，不能把这扩展为对所有安全问题的全面证明。

## MFR-1005 / EA073

Extinction Rebellion issued a flyer that reads: “Corona is the cure, humans are the disease” .

D：NOT_ENOUGH_INFO；继承标签：REFUTED；Agent：有歧义。

UK 和 East Midlands 分支否认管理账号及代表性，对归属有实质相关性；原句指整个运动，未完全排除其他成员/分支发行，故不把两者直接等同。此例此前已见。

## MFR-0271 / EA005

US Home Health workers receive low pay, Limited benefits and 40% of them are on SNAP or Medicaid.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

两条 QA 只有福利资格门槛，没有家庭护理工作者的工资、福利或 40% 实际参加比例。

## MFR-2452 / EA098

West Virgina has fewer science, technology, engineering and math graduates than any neighbouring state.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

只有邻州名单，没有任何州 STEM 毕业生人数，无法判断最少。

## MFR-1819 / EA110

President Trump wanted the USA to buy Greenland from Denmark.

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

E2 明确确认购买兴趣，E1 也承认他提出想法；丹麦不出售不反驳 Trump 想买。

## MFR-0014 / EA002

President Muhammadu Buhari sign a new Police bill to allow officers arrest without a warrant

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：与原标签冲突。

所述法案的明确签署/生效日期为 2020-09-16，晚于主张日期 08-24；在该日期已经签署的说法与 E3 不符。有条件的无令逮捕权本身见 E4。

## MFR-1724 / EA089

Pretty Little Thing products may contain chemicals that can cause cancer, birth defects or other reproductive harm.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：候选修复点。

QA 给出可能含铅及高/长期暴露的生殖损害、可能致癌，支持 may/can 的可能性说法；不等于每件产品或一般接触必然造成伤害。

## MFR-2859 / EA082

Nearly 1.5 crore doses of Rotavirus vaccine launched in India in March 2016 have been administered to India's children.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：有歧义。

推出时间吻合；1.41 crore 儿童截至二月与近 1.5 crore 剂次五月陈述存在单位、近似和日期差，不能直接视为反证，也不足以完全核对数值。九邦并不反驳印度儿童这一非全覆盖表述。此例此前已见。

## MFR-0814 / EA096

New York is one of only 12 states in the USA where the average gallon of gas costs more than $2.00.

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

E2 明确纽约属于仅有 12 个超过 2 美元的州，E1 覆盖主张日期；E3 是另一个较晚日期且自身例子不一致，不拿它替代所问日期的证据。

## MFR-1139 / EA060

Trade agreements like NAFTA and permanent normal trade relations with China, which forced American workers to compete against people making pennies an hour, has resulted in the loss of 160,000 jobs in Michigan.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：有歧义。

两项损失截至 2010 与 2018，合计 156,000，可能与约 160,000 接近但未对齐截至 2020 的口径；也没有每小时几分钱工资及所述因果链的直接证据。

## MFR-0199 / EA068

3.8% of Wisconsin’s coronavirus funding has been spent.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：有歧义。

3.8% 是截至六月末已支付或划转部分，不含已发生/已承诺支出；原句在七月末笼统说 funding spent，期间和会计口径均不明确。

## MFR-1808 / EA022

PLATO SAID, ‘YOU CAN DISCOVER MORE ABOUT A PERSON IN AN HOUR OF PLAY THAN IN A YEAR OF CONVERSATION’?

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

E2 直接回答说出这句话的哲学家是 Plato；在给定 QA 条件下支持归属，未另做原始史料验证。

## MFR-2718 / EA008

More than 12.5 crore Soil Health Cards have been distributed in India.

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

在这份同一发放事项的 QA 中，17.53 crore 大于 12.5 crore，支持超过门槛，而不是数量冲突。

## MFR-0873 / EA112

Africans living in China are being forced to sleep outside in the cold as Chinese nationals blame them for the rising number of new coronavirus cases in the country.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

QA 支持驱逐及露宿，并报告歧视，但未交代寒冷天气或中国民众把新增病例归咎非洲人的具体说法；完整原因与限定未核对。

## MFR-2445 / EA099

United States G.D.P is above 3 percent for the first time in fourteen years but the press took odd months and said it was 2.9.

D：SUPPORTED；继承标签：REFUTED；Agent：候选修复点。

E1 说明 2.9% 是 2017 至 2018 年年度增长，直接反驳媒体取零散月份这一断言；不必先确定所有增长口径和十四年历史。此例此前已见。

## MFR-2399 / EA116

The House of Commons has little more than 635 employees.

D：SUPPORTED；继承标签：REFUTED；Agent：证据不足。

650 是议席数，不是议会雇员人数；知道确有雇员仍不能核对 little more than 635。

## MFR-1198 / EA069

Russian Academy of Sciences Takes Aim at Musk’s SpaceX Satellites

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：候选修复点。

机构明确批评卫星光污染影响天文照片，并准备向联合国提出；符合 takes aim 的批评含义，不解释成武器射击。

## MFR-1771 / EA081

Sinn Féin MPs do not receive parliamentary salaries.

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

E2 同时说明有津贴、但不以议员身份领取工资；津贴不是议会薪水，二者可以并存。

## MFR-1854 / EA092

Just like Omoyele Sowore, a Nigerian human rights activist, President Muhammadu Buhari called for a revolution in 2011.

D：REFUTED；继承标签：SUPPORTED；Agent：证据不足。

QA 明确支持 Buhari 于 2011 年呼吁革命，但未核对与 Sowore 相比的另一侧行动；完整比较尚缺证据。

## MFR-0450 / EA094

In June 2020, 46 US states had gyms/fitness centers open, while North Carolina was one of four states that did not.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：有歧义。

QA 确认 NC 关闭并列出另外三州，但未明确列举是否穷尽、以及其他州的开放程度；不能无条件把列举当作全部 46 州均开放的统计。

## MFR-2155 / EA026

Chris Jacobs is a "Never-Trumper", i.e. someone who does not support Donald Trump

D：SUPPORTED；继承标签：REFUTED；Agent：候选修复点。

他明确说投票给 Trump、支持其议程并希望协助推进；批评一项政策不等于从不支持，给定定义下有直接反证。

## MFR-1822 / EA111

The UK has lost its measles free status just three years after the virus was eliminated.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：候选修复点。

2016 年获得消除地位、2019 年被移除正好三年；eliminated 是技术状态，不要求此前绝无孤立病例。

## MFR-2886 / EA011

Trump delivers some headway toward health care price transparency

D：REFUTED；继承标签：SUPPORTED；Agent：有歧义。

E1 仅说明计划包含透明度，E2 是 2021 年起实施的要求；没有给出该政策何时取得进展，不能确定主张日期 2017 年的落实程度。

## MFR-1195 / EA056

Mike Pence moved decisively when confronted with a disturbing HIV outbreak in a rural Indiana county in 2014-15 when he was governor of the state.

D：SUPPORTED；继承标签：REFUTED；Agent：有歧义。

四个月后宣布紧急状态显示延迟，但 decisively 未定义为多快，且最初是卫生机构发现，不等于 Pence 同日获知；QA 不能无歧义核对该评价词。

## MFR-0231 / EA035

US healthcare workers still don't have enough PPE during the COVID-19 pandemic

D：REFUTED；继承标签：SUPPORTED；Agent：候选修复点。

同一疫情期间的护士调查显示 87% 重新使用一次性防护用品，且普遍采用再处理；在该短缺问题的 QA 语境下支持持续缺乏足够 PPE，并非声称每位人员均短缺。

## MFR-1058 / EA044

A recent survey found that Filipinos have rated President Rodrigo Duterte as the most loving, caring, solid and decisive among the five highest government officials in the Philippines.

D：NOT_ENOUGH_INFO；继承标签：SUPPORTED；Agent：证据不足。

政府满意度领先不等于在五名官员间的关爱、坚定、果断等四项排名最高；QA 缺少所述测量维度和比较对象。
