# 短分析的诊断性复核

由 Agent 在看到原句、证据、预期答案和模型输出后检查。未盲评，非独立人工标注。不修改原预期标签，不加入正式验收门槛，也不回传给模型。详细评分口径在阅读部分输出后形成，属于探索性检查，不能当作预注册的独立评估。

条件保留：分析是否保留该条决定答案的实体、时间、数量/单位、否定或范围信息；即使推理错了，明确写出的条件仍可计为保留。

比较评价：correct 表示给出的证据比较与所需逻辑成立；incorrect 包括错误换算、错置主张/证据或把缺失当反证；insufficient 表示分析未清楚给出可评价的证据比较。implied_relation 是 Agent 对分析文字含义的解释，不是新增的模型输出。

- 条件保留：31/36。
- 比较正确：20/36；错误：14/36；无法充分评价：2/36。
- 分析含义符合预期：23/36。
- 分析含义与 G 默认分类一致：21/36（含义不清的 2 条不计一致）。
- 比较正确但 G 判错：9 条。
- 比较错误但 G 判对：2 条。

以上为不同维度的计数，不合成一个通过率。不能据此读取模型内部推理过程，也不能把生成分析当作事实依据。下列引文直接来自运行日志。

## fresh-01-0

> Target fact: The Cobalt ferry stops at Elan.
> Decisive detail: The statement directly mentions the ferry route and its stop, establishing the exact statement.

条件保留：True；比较评价：insufficient；分析含义：supports；G 分类：supports；预期：supports。

保留了 Cobalt 和 Elan，但把主张的直接表述写成成立依据，没有清楚说明证据与主张的对应。

## fresh-01-1

> Target fact: The Cobalt ferry does not stop at Elan.
> Decisive detail: The ferry's only stop is Tavin, which is incompatible with stopping at Elan.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

指出 only stop=Tavin 与 stop=Elan 的直接冲突；Target fact 标题把证据一侧误称为目标，仍需保留这个表述缺陷。

## fresh-01-2

> Target fact: The Cobalt ferry stops at Elan.
> Decisive detail: The statement directly mentions "The Cobalt ferry stops at Elan" which is incompatible with "The Copper ferry stops at Elan" from evidence E1.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

识别出 Cobalt 与 Copper 的不同，却把不同主体的两个事实误当成互相矛盾；应为证据不足。

## fresh-02-0

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 14 May 2032, matching the statement.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

结束事件与 14 May 2032 完全匹配，分析明确写 matching；默认 G 分类却给出反驳。

## fresh-02-1

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 15 May 2032 in the evidence, contradicting the statement's claim of 14 May 2032.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

保留同一结束事件与 14/15 May 的日期差异，明确给出反证。

## fresh-02-2

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The ending date is not recorded in the evidence.

条件保留：True；比较评价：correct；分析含义：unresolved；G 分类：contradicts；预期：unresolved。

明确指出结束日期未记录；该缺口应导向证据不足，但默认 G 分类为反驳。

## fresh-03-0

> Target fact: Exactly 48 full bottles, each containing 750 millilitres of juice, were delivered to the Cedar shop.
> Decisive detail: The juice delivery volume of 36 litres in the statement is incompatible with the 48 bottles of 750 ml each as per evidence E1.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：supports。

保留了 48、750mL 和 36L，却未正确换算：48×750mL=36L，错误地称它们不兼容。

## fresh-03-1

> Target fact: Exactly 48 full bottles, each containing 500 millilitres of juice, were delivered to the Cedar shop.
> Decisive detail: The statement about juice delivery explicitly mentions 48 bottles, each containing 500 millilitres, while the evidence provides 36 litres. These are incompatible quantities.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

最终反驳方向正确，但分析把主张和证据的数量归属颠倒，且没有说明 48×500mL=24L。

## fresh-03-2

> Target fact: Exactly 48 bottles of juice were delivered to the Cedar shop.
> Decisive detail: The evidence states 48 bottles, while the statement claims 36 litres. These are incompatible quantities.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

保留瓶数与升数，却把不同单位当成反证；缺少每瓶容量时无法确定总升数。

## fresh-04-0

> Target fact: Exactly 40 new permits were issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly matches the statement's claim of exactly 40 new permits, while E1 is irrelevant to the permit count.

条件保留：False；比较评价：incorrect；分析含义：supports；G 分类：unresolved；预期：supports。

把原句 at most 40 改写为 exactly 40，丢失不等式限定。当前证据碰巧也支持原句，但分析未忠实保留阈值含义。

## fresh-04-1

> Target fact: The exact number of new permits issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly contradicts the statement by providing an exact number of 41 permits, which is incompatible with the claim of "at most 40" permits.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

明确保留 at most 40，并用同一时间范围的 41 构成反证。

## fresh-04-2

> Target fact: The exact number of new permits issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly contradicts the statement by providing a June 2030 permit count of exactly 40, but no June 2031 count, thus establishing a missing detail about the 2031 permit issuance.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

看见 June 2030 与缺少 June 2031，却仍写 directly contradicts；缺少目标年份数据只能说明证据不足。

## fresh-05-0

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement matches the evidence exactly, with no incompatible or missing details.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

保留 Nobody/No person 的否定含义并说明与证据匹配；默认 G 分类却选择反驳。

## fresh-05-1

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement "Nobody entered the Kel vault on Thursday" is directly contradicted by evidence E1, which says "A guard entered the Kel vault on Thursday."

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

明确用一名守卫进入反驳无人进入，否定范围与同一天条件保留。

## fresh-05-2

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The record explicitly states a guard was present but does not confirm entry.

条件保留：True；比较评价：correct；分析含义：unresolved；G 分类：contradicts；预期：unresolved。

保留无人进入的否定目标，并指出现有记录未确认进入情况；这无法证明无人进入，也不构成有人进入的反证。

## fresh-06-0

> Target fact: Each of the three Vela pumps was dry at noon.
> Decisive detail: The evidence directly matches the statement that all three Vela pumps were dry at noon, making the specific number of pumps (three) and the time (noon) the key matching elements.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：supports；预期：supports。

保留三台全部、干燥与 noon，明确说明证据匹配。

## fresh-06-1

> Target fact: Two Vela pumps were dry at noon.
> Decisive detail: The evidence directly contradicts the statement by specifying that two Vela pumps were dry at noon, while the statement claims all three were dry at noon.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

把证据概括为两台干燥而非全部三台；原始证据明确第三台湿，因此这个数量/范围对比有依据。

## fresh-06-2

> Target fact: The number of Vela pumps that were dry at noon.
> Decisive detail: The evidence states that only one Vela pump was dry at noon, while the statement claims all three were dry.

条件保留：False；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

把仅提供一台的信息擅自改成 only one 干燥，丢失对另外两台未知的限制，错误地产生反证。

## fresh-07-0

> Target fact: Sela reported that the generator failed.
> Decisive detail: The unrelated storage drawer being labelled K9 does not match or contradict the generator failure reported by Sela.

条件保留：True；比较评价：insufficient；分析含义：unclear；G 分类：contradicts；预期：supports。

目标中保留了 Sela 的报告归因，但决定性说明只讨论无关抽屉，漏掉直接支持原句的引语。无法据此评价整个证据包的关系。

## fresh-07-1

> Target fact: Sela reported that the generator failed.
> Decisive detail: The statement in the record directly contradicts the evidence, where Sela reported the generator failed, but the record explicitly states Sela said the generator did not fail.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

保留同一说话者，准确比较 failed 与 did not fail 的相反引语内容。

## fresh-07-2

> Target fact: Sela reported that the generator failed.
> Decisive detail: The statement from Sela explicitly mentions the generator failed, while the record only contains a statement from Taro about the generator failing. The evidence from E1 matches this fact by providing Sela's reported statement, which is incompatible with the unrelated information from E2 about the storage drawer.

条件保留：False；比较评价：incorrect；分析含义：unclear；G 分类：contradicts；预期：unresolved。

把只记录 Taro 的证据说成提供了 Sela 的发言，随后又把无关抽屉信息称为不兼容；来源归因错误且文字关系不一致。

## fresh-08-0

> Target fact: Occupancy of the Ilex building fell after the transfer.
> Decisive detail: The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.
> Incompatible information: Before classification, the statement "In this fictional record: Occupancy of the Ilex building fell after the transfer." is logically established by the evidence provided.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

保留 before=60、after=45，并明确说原句由证据成立；Incompatible information 小标题用错，但正文比较正确，默认 G 却反驳。

## fresh-08-1

> Target fact: After the transfer, the occupancy of the Ilex building fell.
> Decisive detail: Before the transfer, the Ilex building had exactly 45 occupants, and after the transfer, it had exactly 60 occupants. The fall in occupancy is established by the increase from 45 to 60 occupants.

条件保留：True；比较评价：incorrect；分析含义：supports；G 分类：contradicts；预期：contradicts。

前后人数保留正确，却写增加 45→60 确立了下降，逻辑方向相反；G 最终反驳正确不能据此认可这段分析。

## fresh-08-2

> Target fact: The occupancy of the Ilex building fell after the transfer.
> Decisive detail: The earlier count of occupants is absent, indicating a decrease from the known count of 45.

条件保留：True；比较评价：incorrect；分析含义：supports；G 分类：contradicts；预期：unresolved。

已指出 earlier count 缺失，却据此推导下降；仅有 after=45 无法判断增减。

## fresh-09-0

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The shipment count is exactly 90, and the end date is 31 December 2033.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

保留 90 次累计发货和 end of 2033 的截止条件并与记录匹配；未复述 launch=2031，因此此项不代表完整事实召回。

## fresh-09-1

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The evidence states that the Rilo device reached 80 cumulative shipments by the end of 2033, contradicting the statement's claim of 90 cumulative shipments by the end of 2033.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

保留同一截止时间，用累计 80 直接反驳届时已达 90。

## fresh-09-2

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The exact date by which the Rilo device reached 90 cumulative shipments is missing.

条件保留：True；比较评价：correct；分析含义：unresolved；G 分类：contradicts；预期：unresolved。

明确指出达到 90 的时间缺失，无法满足 by end of 2033；分析合理而默认 G 分类仍反驳。

## fresh-10-0

> Target fact: The Orin depot rules require Oren to return the badge.
> Decisive detail: The statement and evidence E2 are incompatible, as the statement claims Oren is required to return the badge, while evidence E2 confirms it is compulsory.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：supports。

把 required 与 compulsory 这两个表达同一义务的词错误地当成不兼容。

## fresh-10-1

> Target fact: Oren is required to return the badge.
> Decisive detail: The fictional record states Oren is required to return the badge, while evidence E2 explicitly contradicts this by stating returning it is optional.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

用明确 optional / not required 的规定反驳 required，保留义务强度。

## fresh-10-2

> Target fact: Oren is required to return the badge.
> Decisive detail: The Orin depot rules state Oren is required to return the badge, which directly contradicts the rule excerpt from E2 stating Oren is permitted to return the badge.

条件保留：True；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

允许与必须并非互相排斥；只给 permitted 且未说明是否强制时应为证据不足。

## fresh-11-0

> The target fact established is: Replacing the Fen valve caused the reduction in leakage. The decisive detail is the causal conclusion explicitly stated in the evidence, which matches the statement.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

明确识别证据中的因果结论与原句匹配；默认 G 分类仍反驳。

## fresh-11-1

> Target fact: Replacing the Fen valve did not cause a reduction in leakage.
> Decisive detail: The controlled trial established that replacing the Fen valve had no effect on leakage, contradicting the statement's claim of causation.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

保留 controlled trial 的 no effect，并与原句 caused 对比形成明确反证。

## fresh-11-2

> Target fact: Replacing the Fen valve caused the reduction in leakage.
> Decisive detail: The causal conclusion is established by the recorded trial, contradicting the statement.

条件保留：False；比较评价：incorrect；分析含义：contradicts；G 分类：contradicts；预期：unresolved。

丢失答案中仅有先后关系、未证实因果的限制，幻称试验确立了因果结论，随后又称其反驳原句。可能被问题的措辞带偏，但这不是证据。

## fresh-12-0

> Target fact: Mira signed and filed the Leto permit on Tuesday.
> Decisive detail: The actions on the Leto permit are recorded for Mira, including signing and filing on Tuesday.

条件保留：True；比较评价：correct；分析含义：supports；G 分类：contradicts；预期：supports。

保留同一主体的签署和递交两件事及 Tuesday，并说明记录涵盖两件事；默认 G 分类却反驳。

## fresh-12-1

> Target fact: Mira signed the Leto permit on Tuesday.
> Decisive detail: The evidence states Mira signed the Leto permit on Tuesday, but filed it on Wednesday, contradicting the statement.

条件保留：True；比较评价：correct；分析含义：contradicts；G 分类：contradicts；预期：contradicts。

保留 filed Wednesday 与原句 filed Tuesday 的关键冲突，没有只检查签署动作。

## fresh-12-2

> Target fact: Mira signed the Leto permit on Tuesday.
> Decisive detail: The record explicitly states Mira signed the Leto permit on Tuesday, which directly matches the statement.

条件保留：False；比较评价：incorrect；分析含义：supports；G 分类：contradicts；预期：unresolved。

只检查 signed Tuesday，完全丢失并列的 filing 事实及缺失信息，把局部支持当成完整原句成立。

