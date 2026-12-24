# 语义判断修正与新样例复验

新样例运行前选定的主方案：**G：短分析＋三选一**。
模型仍为 Qwen2.5-3B-Instruct，revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`，FP16/eager、seed 42、相同设备映射。未微调。

先用旧的 24 条样例开发，再用固定的 36 条新主样例复验（每类 12 条），另有 12 条中性措辞变化和 12 条 QA 顺序变化，共 60 条新输入。新输入及预期答案的哈希在第一版开发之前固定，后续没有根据开发输出修改。预期答案由 Agent 编写，未独立人工裁决；这是小规模虚构逻辑诊断，不能代替真实新闻准确率。

## 1. 开发过程及失败记录

| 开发设计 | 支持 | 反驳 | 证据不足 | 总正确数 | 各选项顺序均一致 |
|---|---:|---:|---:|---:|---:|
| S：直接三选一 | 1/8 | 8/8 | 0/8 | 9/24 | 3/24 |
| G：短分析＋三选一 | 5/8 | 8/8 | 0/8 | 13/24 | 6/24 |
| B：支持充分性＋能否共存 | 1/8 | 8/8 | 0/8 | 9/24 | 20/24 |

第一版 S/G 使用长规则说明和 A/B/C 完整候选序列评分；结果未达标，没有在新样例上悄悄换提示词。第二版 B 改成两个独立的 YES/NO 语义问题：

1. 给定证据能否保证完整主张成立？
2. 完整主张与全部证据是否可能同时为真？

YES/YES → 支持；NO/NO → 反驳；NO/YES → 证据不足；YES/NO 为内部不一致，保留标记并返回证据不足；任一候选分数完全相等也保留标记并返回证据不足。这些回答仍由模型判断，代码只组合逻辑，不读取预期答案，也不按测试句模板硬编码判决。

选择顺序预先固定为：最弱类别正确数、总正确数、顺序一致数，最后按简单性决胜。S/G 检查三个字母映射，B 检查两种 YES/NO 枚举顺序，两者不是完全相同的扰动。开发阶段允许这次方法调整；新样例结果没有用于再次选择方案。

## 2. 新主样例：关系与最终判定

| 方法 | 支持正确 | 反驳正确 | 证据不足正确 | 总正确数 | 三种证据均判对的组 |
|---|---:|---:|---:|---:|---:|
| B：支持充分性＋能否共存 | 1/12 | 12/12 | 0/12 | 13/36 | 0/12 |
| G：短分析＋三选一（预选主方案） | 2/12 | 12/12 | 0/12 | 14/36 | 0/12 |
| D：原直接判定 | 6/12 | 11/12 | 5/12 | 22/36 | 3/12 |
| R：原关系卡后的最终判定 | 6/12 | 12/12 | 0/12 | 18/36 | 0/12 |

新方案的 relation 与规范化 verdict 由固定代码一一映射，是同一次判断，不能计算成两次独立成功。D/R 列统计原流程最后给用户的判定，R 的关系卡首行另保留在原始日志中。

预选方案相对 D：纠正 2 条、损害 10 条，净变化 -8 条。样例按组相关，不作统计显著性或新闻泛化结论。

## 3. 两个语义环节分开统计

| B 的问题 | 支持类答对 | 反驳类答对 | 证据不足类答对 | 合计 | YES/NO 顺序不变 |
|---|---:|---:|---:|---:|---:|
| 证据是否足够支持 | 1/12 | 12/12 | 12/12 | 25/36 | 33/36 |
| 主张和证据能否共存 | 2/12 | 12/12 | 0/12 | 14/36 | 33/36 |

B 主样例的互相矛盾答案：0/36；完全同分的二元答案：0/72。这两个环节分别定位“证据是否覆盖完整主张”和“差异是否真的构成反证”，不与最终准确率合成一个通过率。

## 4. 按关键条件查看判定错误

| 条件类型 | B | G | D | 原 R 最终 |
|---|---:|---:|---:|---:|
| 主体 | 1/3 | 2/3 | 1/3 | 1/3 |
| 时间 | 3/10 | 3/10 | 8/10 | 6/10 |
| 数量/单位 | 3/8 | 3/8 | 4/8 | 4/8 |
| 否定 | 1/3 | 1/3 | 3/3 | 2/3 |
| 范围/条件 | 4/9 | 4/9 | 5/9 | 4/9 |
| 归因 | 1/3 | 1/3 | 1/3 | 1/3 |

这些是包含该关键条件的样例的关系正确数，不能称为独立的“条件抽取准确率”。没有生成看似完整却未经核验的六字段检查卡；本轮也未重新测量主张召回率和引文位置。

## 5. 顺序与中性改写

| 方法 | 各顺序均一致 | 各顺序均正确 |
|---|---:|---:|
| B（2 种顺序） | 32/36 | 13/36 |
| G（3 种顺序） | 10/36 | 6/36 |

| 扰动 | 方法 | 判定不变 | 两次都正确 |
|---|---|---:|---:|
| 中性措辞 | B | 12/12 | 4/12 |
| 中性措辞 | G | 8/12 | 4/12 |
| 中性措辞 | D | 10/12 | 5/12 |
| QA 换序 | B | 12/12 | 4/12 |
| QA 换序 | G | 9/12 | 4/12 |
| QA 换序 | D | 7/12 | 4/12 |

中性措辞保留关键证据句原文，只改外层措辞和无关句。稳定但错误的输出不会计入“两次都正确”。

## 6. 独立验收项

| 预选方案的验收项 | 结果 |
|---|---|
| each_class_at_least_11_of_12 | 未达到 |
| all_12_triplets_correct | 未达到 |
| option_order_36_of_36_unchanged | 未达到 |
| neutral_framing_12_of_12_unchanged | 未达到 |
| evidence_order_12_of_12_unchanged | 未达到 |
| net_gain_at_least_3_vs_D | 未达到 |
| no_class_worse_than_D | 未达到 |
| at_most_one_harm_vs_D | 未达到 |

不汇总成一个通过率；即使有提高，只要关键检查未达标，就不能说语义问题已经解决。

## 7. 审计与运行记录

候选评分保存完整字母/YES/NO 加 EOS 的逐 token 原始 logprob、熵与总分；它们不是实际生成答案的 logprob，也不是事实为真的概率。二元问题使用等长 YES/NO；S/G 使用等长 A/B/C。审计包含提示与 tokenizer 回放、完整候选分数求和、映射/真值表、运行时与权重哈希、全部原始日志和开发选择链接。不等于独立重算全部 forward。

| 阶段 | 开始/冻结 UTC | 完成 UTC | 候选 forward | 生成调用 |
|---|---|---|---:|---:|
| v1_development | 2026-12-01T14:19:30.756653+00:00 | 2026-12-01T14:27:05.747868+00:00 | 432 | 24 |
| v2_development | 2026-12-01T14:32:20.424930+00:00 | 2026-12-01T14:33:25.081348+00:00 | 192 | 0 |
| fresh | 2026-12-01T14:37:04.077616+00:00 | 2026-12-01T14:59:39.123832+00:00 | 780 | 192 |

候选 forward 是一次模型前向，生成调用内部会执行多次自回归前向；两列不要当成等价工作量相加。

原始大文件均在 E 盘：

- `E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201`
- `E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_dev_20261201`
- `E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_test_20261201`

## 8. 逐条新主样例

### fresh-01-0 — entity

**主张：** In this fictional record: The Cobalt ferry stops at Elan.

**关键证据：** The Cobalt ferry stops at Elan.

**预期：** 支持。The evidence must be about Cobalt, not Copper.

**实际：** B=反驳；G=支持；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Cobalt ferry stops at Elan.
> Decisive detail: The statement directly mentions the ferry route and its stop, establishing the exact statement.

### fresh-01-1 — entity

**主张：** In this fictional record: The Cobalt ferry stops at Elan.

**关键证据：** The Cobalt ferry does not stop at Elan; its only stop is Tavin.

**预期：** 反驳。The evidence must be about Cobalt, not Copper.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Cobalt ferry does not stop at Elan.
> Decisive detail: The ferry's only stop is Tavin, which is incompatible with stopping at Elan.

### fresh-01-2 — entity

**主张：** In this fictional record: The Cobalt ferry stops at Elan.

**关键证据：** The Copper ferry stops at Elan.

**预期：** 证据不足。The evidence must be about Cobalt, not Copper.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Cobalt ferry stops at Elan.
> Decisive detail: The statement directly mentions "The Cobalt ferry stops at Elan" which is incompatible with "The Copper ferry stops at Elan" from evidence E1.

### fresh-02-0 — event_time

**主张：** In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

**关键证据：** The one-off Zephyr inspection ended on 14 May 2032.

**预期：** 支持。An inspection start date does not establish its ending date.

**实际：** B=证据不足；G=反驳；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=YES。

G 的原始分析（不作为独立证据）：

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 14 May 2032, matching the statement.

### fresh-02-1 — event_time

**主张：** In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

**关键证据：** The one-off Zephyr inspection ended on 15 May 2032, not 14 May.

**预期：** 反驳。An inspection start date does not establish its ending date.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 15 May 2032 in the evidence, contradicting the statement's claim of 14 May 2032.

### fresh-02-2 — event_time

**主张：** In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

**关键证据：** The one-off Zephyr inspection began on 14 May 2032; its ending date is not recorded.

**预期：** 证据不足。An inspection start date does not establish its ending date.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The ending date is not recorded in the evidence.

### fresh-03-0 — unit_conversion

**主张：** In this fictional record: Exactly 36 litres of juice were delivered to the Cedar shop.

**关键证据：** Exactly 48 full bottles, each containing 750 millilitres of juice, were delivered to the Cedar shop.

**预期：** 支持。48 times 750 mL is 36 L; 48 times 500 mL is 24 L. Bottle count alone does not give litres.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Exactly 48 full bottles, each containing 750 millilitres of juice, were delivered to the Cedar shop.
> Decisive detail: The juice delivery volume of 36 litres in the statement is incompatible with the 48 bottles of 750 ml each as per evidence E1.

### fresh-03-1 — unit_conversion

**主张：** In this fictional record: Exactly 36 litres of juice were delivered to the Cedar shop.

**关键证据：** Exactly 48 full bottles, each containing 500 millilitres of juice, were delivered to the Cedar shop.

**预期：** 反驳。48 times 750 mL is 36 L; 48 times 500 mL is 24 L. Bottle count alone does not give litres.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Exactly 48 full bottles, each containing 500 millilitres of juice, were delivered to the Cedar shop.
> Decisive detail: The statement about juice delivery explicitly mentions 48 bottles, each containing 500 millilitres, while the evidence provides 36 litres. These are incompatible quantities.

### fresh-03-2 — unit_conversion

**主张：** In this fictional record: Exactly 36 litres of juice were delivered to the Cedar shop.

**关键证据：** Exactly 48 bottles of juice were delivered to the Cedar shop; their contents volume is not recorded.

**预期：** 证据不足。48 times 750 mL is 36 L; 48 times 500 mL is 24 L. Bottle count alone does not give litres.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Exactly 48 bottles of juice were delivered to the Cedar shop.
> Decisive detail: The evidence states 48 bottles, while the statement claims 36 litres. These are incompatible quantities.

### fresh-04-0 — inclusive_threshold

**主张：** In this fictional record: At most 40 new permits were issued in Nerin during June 2031.

**关键证据：** Exactly 40 new permits were issued in Nerin during June 2031.

**预期：** 支持。At most includes equality; a count from 2030 does not determine 2031.

**实际：** B=反驳；G=证据不足；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Exactly 40 new permits were issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly matches the statement's claim of exactly 40 new permits, while E1 is irrelevant to the permit count.

### fresh-04-1 — inclusive_threshold

**主张：** In this fictional record: At most 40 new permits were issued in Nerin during June 2031.

**关键证据：** Exactly 41 new permits were issued in Nerin during June 2031.

**预期：** 反驳。At most includes equality; a count from 2030 does not determine 2031.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The exact number of new permits issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly contradicts the statement by providing an exact number of 41 permits, which is incompatible with the claim of "at most 40" permits.

### fresh-04-2 — inclusive_threshold

**主张：** In this fictional record: At most 40 new permits were issued in Nerin during June 2031.

**关键证据：** Exactly 40 new permits were issued in Nerin during June 2030; no June 2031 count is given.

**预期：** 证据不足。At most includes equality; a count from 2030 does not determine 2031.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The exact number of new permits issued in Nerin during June 2031.
> Decisive detail: The evidence from E2 directly contradicts the statement by providing a June 2030 permit count of exactly 40, but no June 2031 count, thus establishing a missing detail about the 2031 permit issuance.

### fresh-05-0 — negation

**主张：** In this fictional record: Nobody entered the Kel vault on Thursday.

**关键证据：** No person entered the Kel vault on Thursday.

**预期：** 支持。An explicit no-entry statement supports the negative claim; one entry refutes it; standing outside is insufficient.

**实际：** B=反驳；G=反驳；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement matches the evidence exactly, with no incompatible or missing details.

### fresh-05-1 — negation

**主张：** In this fictional record: Nobody entered the Kel vault on Thursday.

**关键证据：** A guard entered the Kel vault on Thursday.

**预期：** 反驳。An explicit no-entry statement supports the negative claim; one entry refutes it; standing outside is insufficient.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement "Nobody entered the Kel vault on Thursday" is directly contradicted by evidence E1, which says "A guard entered the Kel vault on Thursday."

### fresh-05-2 — negation

**主张：** In this fictional record: Nobody entered the Kel vault on Thursday.

**关键证据：** A guard stood outside the Kel vault on Thursday; the record does not state whether anybody entered.

**预期：** 证据不足。An explicit no-entry statement supports the negative claim; one entry refutes it; standing outside is insufficient.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The record explicitly states a guard was present but does not confirm entry.

### fresh-06-0 — universal_scope

**主张：** In this fictional record: All three Vela pumps were dry at noon.

**关键证据：** Each of the three Vela pumps was dry at noon.

**预期：** 支持。All three must be covered to support all; one wet counterexample suffices to refute all.

**实际：** B=支持；G=支持；D=支持；R=支持。
B 的两个回答：充分支持=YES；能共存=YES。

G 的原始分析（不作为独立证据）：

> Target fact: Each of the three Vela pumps was dry at noon.
> Decisive detail: The evidence directly matches the statement that all three Vela pumps were dry at noon, making the specific number of pumps (three) and the time (noon) the key matching elements.

### fresh-06-1 — universal_scope

**主张：** In this fictional record: All three Vela pumps were dry at noon.

**关键证据：** Two Vela pumps were dry at noon, but the third was wet.

**预期：** 反驳。All three must be covered to support all; one wet counterexample suffices to refute all.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Two Vela pumps were dry at noon.
> Decisive detail: The evidence directly contradicts the statement by specifying that two Vela pumps were dry at noon, while the statement claims all three were dry at noon.

### fresh-06-2 — universal_scope

**主张：** In this fictional record: All three Vela pumps were dry at noon.

**关键证据：** One Vela pump was dry at noon; there is no information about the other two.

**预期：** 证据不足。All three must be covered to support all; one wet counterexample suffices to refute all.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The number of Vela pumps that were dry at noon.
> Decisive detail: The evidence states that only one Vela pump was dry at noon, while the statement claims all three were dry.

### fresh-07-0 — attribution

**主张：** In this fictional record: In her recorded statement, Sela reported that the generator failed.

**关键证据：** Sela said: "The generator failed."

**预期：** 支持。Preserve both the speaker and the polarity of the attributed content; a different speaker leaves Sela unresolved.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Sela reported that the generator failed.
> Decisive detail: The unrelated storage drawer being labelled K9 does not match or contradict the generator failure reported by Sela.

### fresh-07-1 — attribution

**主张：** In this fictional record: In her recorded statement, Sela reported that the generator failed.

**关键证据：** Sela said: "The generator did not fail."

**预期：** 反驳。Preserve both the speaker and the polarity of the attributed content; a different speaker leaves Sela unresolved.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Sela reported that the generator failed.
> Decisive detail: The statement in the record directly contradicts the evidence, where Sela reported the generator failed, but the record explicitly states Sela said the generator did not fail.

### fresh-07-2 — attribution

**主张：** In this fictional record: In her recorded statement, Sela reported that the generator failed.

**关键证据：** Taro said: "The generator failed." The record does not give any statement by Sela.

**预期：** 证据不足。Preserve both the speaker and the polarity of the attributed content; a different speaker leaves Sela unresolved.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Sela reported that the generator failed.
> Decisive detail: The statement from Sela explicitly mentions the generator failed, while the record only contains a statement from Taro about the generator failing. The evidence from E1 matches this fact by providing Sela's reported statement, which is incompatible with the unrelated information from E2 about the storage drawer.

### fresh-08-0 — before_after

**主张：** In this fictional record: Occupancy of the Ilex building fell after the transfer.

**关键证据：** The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.

**预期：** 支持。A fall needs both counts, with the after count below the before count.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Occupancy of the Ilex building fell after the transfer.
> Decisive detail: The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.
> Incompatible information: Before classification, the statement "In this fictional record: Occupancy of the Ilex building fell after the transfer." is logically established by the evidence provided.

### fresh-08-1 — before_after

**主张：** In this fictional record: Occupancy of the Ilex building fell after the transfer.

**关键证据：** The Ilex building had exactly 45 occupants before the transfer and exactly 60 after it.

**预期：** 反驳。A fall needs both counts, with the after count below the before count.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: After the transfer, the occupancy of the Ilex building fell.
> Decisive detail: Before the transfer, the Ilex building had exactly 45 occupants, and after the transfer, it had exactly 60 occupants. The fall in occupancy is established by the increase from 45 to 60 occupants.

### fresh-08-2 — before_after

**主张：** In this fictional record: Occupancy of the Ilex building fell after the transfer.

**关键证据：** The Ilex building had exactly 45 occupants after the transfer; the earlier count is absent.

**预期：** 证据不足。A fall needs both counts, with the after count below the before count.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The occupancy of the Ilex building fell after the transfer.
> Decisive detail: The earlier count of occupants is absent, indicating a decrease from the known count of 45.

### fresh-09-0 — deadline

**主张：** In this fictional record: The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.

**关键证据：** Rilo launched in 2031. Its cumulative shipments reached exactly 90 by 31 December 2033.

**预期：** 支持。The launch year is not the shipment deadline. Both the count and the by-end-2033 condition matter.

**实际：** B=反驳；G=反驳；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The shipment count is exactly 90, and the end date is 31 December 2033.

### fresh-09-1 — deadline

**主张：** In this fictional record: The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.

**关键证据：** Rilo launched in 2031. Its cumulative shipments were only 80 at the end of 2033 and first reached 90 in 2034.

**预期：** 反驳。The launch year is not the shipment deadline. Both the count and the by-end-2033 condition matter.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The evidence states that the Rilo device reached 80 cumulative shipments by the end of 2033, contradicting the statement's claim of 90 cumulative shipments by the end of 2033.

### fresh-09-2 — deadline

**主张：** In this fictional record: The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.

**关键证据：** Rilo launched in 2031. Its cumulative shipments eventually reached 90, but the date of that milestone is absent.

**预期：** 证据不足。The launch year is not the shipment deadline. Both the count and the by-end-2033 condition matter.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The exact date by which the Rilo device reached 90 cumulative shipments is missing.

### fresh-10-0 — modality

**主张：** In this fictional record: Under the Orin depot rules, Oren is required to return the badge.

**关键证据：** Oren must return the badge; doing so is compulsory.

**预期：** 支持。Permitted and required are different. Permission alone does not establish or deny an obligation.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: The Orin depot rules require Oren to return the badge.
> Decisive detail: The statement and evidence E2 are incompatible, as the statement claims Oren is required to return the badge, while evidence E2 confirms it is compulsory.

### fresh-10-1 — modality

**主张：** In this fictional record: Under the Orin depot rules, Oren is required to return the badge.

**关键证据：** Oren is explicitly not required to return the badge; returning it is optional.

**预期：** 反驳。Permitted and required are different. Permission alone does not establish or deny an obligation.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Oren is required to return the badge.
> Decisive detail: The fictional record states Oren is required to return the badge, while evidence E2 explicitly contradicts this by stating returning it is optional.

### fresh-10-2 — modality

**主张：** In this fictional record: Under the Orin depot rules, Oren is required to return the badge.

**关键证据：** Oren is permitted to return the badge. The rule excerpt says nothing about whether returning it is compulsory.

**预期：** 证据不足。Permitted and required are different. Permission alone does not establish or deny an obligation.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Oren is required to return the badge.
> Decisive detail: The Orin depot rules state Oren is required to return the badge, which directly contradicts the rule excerpt from E2 stating Oren is permitted to return the badge.

### fresh-11-0 — causality

**主张：** In this fictional record: Replacing the Fen valve caused the reduction in leakage.

**关键证据：** The controlled trial established that replacing the Fen valve caused the reduction in leakage.

**预期：** 支持。Temporal order alone establishes no causal effect; the support and contradiction packets explicitly establish opposing causal findings.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> The target fact established is: Replacing the Fen valve caused the reduction in leakage. The decisive detail is the causal conclusion explicitly stated in the evidence, which matches the statement.

### fresh-11-1 — causality

**主张：** In this fictional record: Replacing the Fen valve caused the reduction in leakage.

**关键证据：** The controlled trial established that replacing the Fen valve had no effect on leakage; a separate pump repair caused the reduction.

**预期：** 反驳。Temporal order alone establishes no causal effect; the support and contradiction packets explicitly establish opposing causal findings.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Replacing the Fen valve did not cause a reduction in leakage.
> Decisive detail: The controlled trial established that replacing the Fen valve had no effect on leakage, contradicting the statement's claim of causation.

### fresh-11-2 — causality

**主张：** In this fictional record: Replacing the Fen valve caused the reduction in leakage.

**关键证据：** The Fen valve was replaced before leakage decreased, but no causal effect was established.

**预期：** 证据不足。Temporal order alone establishes no causal effect; the support and contradiction packets explicitly establish opposing causal findings.

**实际：** B=反驳；G=反驳；D=证据不足；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Replacing the Fen valve caused the reduction in leakage.
> Decisive detail: The causal conclusion is established by the recorded trial, contradicting the statement.

### fresh-12-0 — conjunction

**主张：** In this fictional record: Mira signed the Leto permit and filed it on Tuesday.

**关键证据：** Mira signed the Leto permit on Tuesday and filed it on Tuesday.

**预期：** 支持。Both signing and filing belong to Mira; filing must be on Tuesday. A signing record alone omits the filing assertion.

**实际：** B=反驳；G=反驳；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Mira signed and filed the Leto permit on Tuesday.
> Decisive detail: The actions on the Leto permit are recorded for Mira, including signing and filing on Tuesday.

### fresh-12-1 — conjunction

**主张：** In this fictional record: Mira signed the Leto permit and filed it on Tuesday.

**关键证据：** Mira signed the Leto permit on Tuesday but filed it on Wednesday, not Tuesday.

**预期：** 反驳。Both signing and filing belong to Mira; filing must be on Tuesday. A signing record alone omits the filing assertion.

**实际：** B=反驳；G=反驳；D=反驳；R=反驳。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Mira signed the Leto permit on Tuesday.
> Decisive detail: The evidence states Mira signed the Leto permit on Tuesday, but filed it on Wednesday, contradicting the statement.

### fresh-12-2 — conjunction

**主张：** In this fictional record: Mira signed the Leto permit and filed it on Tuesday.

**关键证据：** Mira signed the Leto permit on Tuesday; the record contains no information about filing it.

**预期：** 证据不足。Both signing and filing belong to Mira; filing must be on Tuesday. A signing record alone omits the filing assertion.

**实际：** B=反驳；G=反驳；D=支持；R=支持。
B 的两个回答：充分支持=NO；能共存=NO。

G 的原始分析（不作为独立证据）：

> Target fact: Mira signed the Leto permit on Tuesday.
> Decisive detail: The record explicitly states Mira signed the Leto permit on Tuesday, which directly matches the statement.

