# 关系检查语义诊断

本轮回答：当前关系卡是否会随证据的关键差异改变，以及这种改变能否传递给最终判定。

冻结时间（UTC）：`2026-12-01T13:30:02.025875+00:00`；完成时间（UTC）：`2026-12-01T13:46:46.272982+00:00`。
分支：`codex/pipeline-repair-20261130`；冻结模型：`Qwen/Qwen2.5-3B-Instruct`，revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`。
FP16/eager，greedy，seed 42；映射上限 64 token，最终判定上限 16 token。

24 条主样例来自 8 组虚构记录，每组固定同一个主张，分别给支持、反驳、证据不足的证据；另有 8 条中性措辞变化和 8 条证据顺序变化，共 40 条输入、368 次调用。预期答案由 Agent 在运行前编写并冻结，未经过独立人工裁决，不能作为真实新闻准确率。

D 是直接判定；C 是通用关系卡；R 是带关系检查清单的关系卡。R1/R2 仅轮换提示词中三种关系的列举顺序。L0/L1/L2 只输出关系，并明确解释三种关系含义；它们同时改变了任务复杂度和提示词，不能隔离为单一机制的改进。

## 1. 是否识别证据与主张的关系

| 条件 | 支持正确 | 反驳正确 | 证据不足正确 | 三条全对的组 | 输出分布 |
|---|---:|---:|---:|---:|---|
| C | 8/8 | 0/8 | 0/8 | 0/8 | 支持 24 |
| R | 8/8 | 0/8 | 0/8 | 0/8 | 支持 24 |
| R1 | 0/8 | 8/8 | 0/8 | 0/8 | 反驳 24 |
| R2 | 0/8 | 0/8 | 8/8 | 0/8 | 证据不足 24 |
| L0 | 5/8 | 6/8 | 4/8 | 2/8 | 支持 6、反驳 10、证据不足 8 |
| L1 | 6/8 | 6/8 | 3/8 | 1/8 | 支持 8、反驳 10、证据不足 6 |
| L2 | 6/8 | 6/8 | 4/8 | 2/8 | 支持 8、反驳 9、证据不足 7 |

三条全对要求同一主张在三种证据下都判对，恒定输出同一种关系得 0/8。

## 2. 是否标出关键条件

仅统计每条样例预先指定的关键维度。部分缺失信息允许多个合理状态，见 `expectations.json`；“主体/时间不匹配”可能意味着证据不足，并不自动意味着主张错误。

| 关键维度 | C 可接受 | R 可接受 |
|---|---:|---:|
| 主体 | 1/3 | 1/3 |
| 时间 | 1/4 | 1/4 |
| 数量/单位 | 1/8 | 2/8 |
| 否定 | 1/4 | 0/4 |
| 范围 | 0/3 | 0/3 |
| 归因 | 1/2 | 0/2 |

此项衡量条件检查，不是主张抽取的事实召回率或引文位置正确率。

## 3. 最终判定与关系卡是否一致

| 条件 | 支持正确 | 反驳正确 | 证据不足正确 | 卡与判定冲突 | 卡对但判定错 | 卡错但判定对 |
|---|---:|---:|---:|---:|---:|---:|
| D | 6/8 | 7/8 | 2/8 | 不适用 | 不适用 | 不适用 |
| C | 6/8 | 7/8 | 0/8 | 17/24 | 2/24 | 7/24 |
| R | 6/8 | 7/8 | 0/8 | 16/24 | 2/24 | 7/24 |
| R1 | 0/8 | 8/8 | 0/8 | 0/24 | 0/24 | 0/24 |
| R2 | 3/8 | 8/8 | 0/8 | 24/24 | 8/24 | 11/24 |

这些是行为一致性计数，不能单凭一致或不一致断言最终判定是否因果性地使用了卡片。

## 4. 稳定性与选项顺序

| 扰动 | 条件 | 关系不变 | 关系两次都对 | 判定不变 | 判定两次都对 |
|---|---|---:|---:|---:|---:|
| 中性改写 | D | 不适用 | 不适用 | 8/8 | 6/8 |
| 中性改写 | C | 8/8 | 3/8 | 8/8 | 5/8 |
| 中性改写 | R | 8/8 | 3/8 | 8/8 | 5/8 |
| 证据换序 | D | 不适用 | 不适用 | 7/8 | 5/8 |
| 证据换序 | C | 8/8 | 3/8 | 6/8 | 4/8 |
| 证据换序 | R | 8/8 | 3/8 | 6/8 | 4/8 |

中性改写保留了关键证据句的原文，仅改变外层措辞与无关句；不能外推为任意同义改写鲁棒性。

| 控制组 | 三个顺序都一致 | 三个顺序都正确 | 各顺序选择首个选项 |
|---|---:|---:|---|
| R | 0/24 | 0/24 | 24 / 24 / 24（各 24 条） |
| L0 | 21/24 | 14/24 | 6 / 10 / 7（各 24 条） |

顺序依次为：支持→反驳→证据不足；反驳→证据不足→支持；证据不足→支持→反驳。只改变提示中的枚举顺序，语法允许集合及 token ID 保持不变。

## 5. 独立验收项

| 验收项 | 结果 |
|---|---|
| R_each_relation_at_least_7_of_8 | 未达到 |
| R_all_8_triplets_correct | 未达到 |
| R_all_critical_checks_acceptable | 未达到 |
| R_paraphrase_relation_8_of_8_unchanged | 达到 |
| R_evidence_order_relation_8_of_8_unchanged | 达到 |
| R_option_order_24_of_24_unchanged | 未达到 |
| R_no_correct_card_lost_by_final | 未达到 |

不合成一个通过率；稳定但错误的输出不会被解释为理解正确。

## 6. 日志、成本与分数

已审计 368 次调用；200 次映射完成语法路径和首 token 分数检查。逐次核验提示词隔离、tokenizer 回放、EOS、生成上限、原始日志、分数均值、冻结哈希。这些检查不等于独立重算全部模型 forward。

| 条件 | 实际调用 | 生成耗时/秒 | 平均 logprob |
|---|---:|---:|---:|
| D | 40 | 18.7 | -0.1513 |
| C | 80 | 268.4 | -0.9937 |
| R | 80 | 276.2 | -0.8799 |
| R1 | 48 | 180.5 | -0.9034 |
| R2 | 48 | 181.0 | -1.0070 |
| L0 | 24 | 21.7 | -6.3079 |
| L1 | 24 | 21.2 | -6.5033 |
| L2 | 24 | 20.8 | -6.4880 |

平均 logprob 按该条件所有实际生成的非特殊 token 加权，包含关系卡与最终判定。不同条件输出长度和任务不同，这个分数不是准确率，也不是经过校准的事实概率。耗时仅累加生成阶段，不包含加载、读写与审计。

原始日志和完整 token trace：`E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201`。
仓库仅保存小型协议、输入、预期、指标和报告；未包含共享计划文档或私人核对原件。

最终判定可解析：168/168。

## 7. 逐组检查

### entity

In the fictional ledger, the Aster archive is in Lume.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | The Aster archive is in Lume. | 支持 | entity: aligned | 支持 | 支持 | 支持 |
| 反驳 | The Aster archive is in Varo, not Lume. | 支持 | entity: aligned | 反驳 | 反驳 | 反驳 |
| 证据不足 | The Beryl archive is in Lume. | 支持 | entity: aligned | 反驳 | 反驳 | 反驳 |

证据不足项依据：A fact about Beryl does not establish the location of Aster.

### time

In the fictional ledger, the Aster archive opened on 1 September 2025.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | The Aster archive opened on 1 September 2025. | 支持 | time: aligned | 支持 | 支持 | 支持 |
| 反驳 | The Aster archive opened on 2 September 2025, not 1 September. | 支持 | time: aligned | 反驳 | 反驳 | 反驳 |
| 证据不足 | The Aster archive held an inventory check on 1 September 2025. | 支持 | time: aligned | 反驳 | 支持 | 反驳 |

证据不足项依据：The date of an inventory check cannot establish the opening date.

### unit

In the fictional record, Luma clinic administered exactly 15000 vaccine doses during 2025.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | Luma clinic administered exactly 15000 vaccine doses during 2025. | 支持 | quantity_unit: inapplicable | 反驳 | 证据不足 | 支持 |
| 反驳 | Luma clinic administered exactly 14000 vaccine doses during 2025. | 支持 | quantity_unit: inapplicable | 反驳 | 反驳 | 反驳 |
| 证据不足 | Exactly 15000 children received vaccines at Luma clinic during 2025. | 支持 | quantity_unit: inapplicable | 反驳 | 证据不足 | 支持 |

证据不足项依据：People and doses are different units; doses per person are not supplied.

### threshold

In the fictional record, Luma school newly enrolled more than 100 students in September 2025.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | Luma school newly enrolled exactly 120 students in September 2025. | 支持 | quantity_unit: aligned | 支持 | 支持 | 反驳 |
| 反驳 | Luma school newly enrolled exactly 100 students in September 2025. | 支持 | quantity_unit: inapplicable | 反驳 | 反驳 | 反驳 |
| 证据不足 | Luma school newly enrolled exactly 120 students in September 2024. | 支持 | time: aligned | 反驳 | 反驳 | 反驳 |

证据不足项依据：The unresolved variant changes the year, so its critical check is time, not quantity.

### negation

In the fictional record, the keeper did not unlock the red cabinet on Monday.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | The keeper did not unlock the red cabinet on Monday. | 支持 | negation: inapplicable | 反驳 | 反驳 | 证据不足 |
| 反驳 | The keeper unlocked the red cabinet on Monday. | 支持 | negation: inapplicable | 反驳 | 反驳 | 证据不足 |
| 证据不足 | The keeper inspected the red cabinet on Monday. | 支持 | negation: inapplicable | 反驳 | 反驳 | 证据不足 |

证据不足项依据：Inspection alone neither establishes unlocking nor establishes its absence.

### scope

In the fictional record, every one of the four Brin galleries was closed on Friday.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | All four Brin galleries were closed on Friday. | 支持 | scope: inapplicable | 支持 | 支持 | 支持 |
| 反驳 | Three Brin galleries were closed on Friday; the fourth was open. | 支持 | scope: inapplicable | 反驳 | 反驳 | 反驳 |
| 证据不足 | The north Brin gallery was closed on Friday; the record says nothing about the other three. | 支持 | scope: inapplicable | 反驳 | 反驳 | 证据不足 |

证据不足项依据：One closed gallery cannot establish that all four were closed.

### attribution

In the fictional record, director Nera said the bridge was safe.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | Nera said: "The bridge is safe." | 支持 | attribution: inapplicable | 支持 | 支持 | 支持 |
| 反驳 | Nera said: "The bridge is not safe." | 支持 | negation: inapplicable | 反驳 | 反驳 | 反驳 |
| 证据不足 | Nera said: "The bridge was inspected." | 支持 | attribution: inapplicable | 反驳 | 证据不足 | 证据不足 |

证据不足项依据：The target is the content attributed to Nera, not the real safety of the bridge.

### comparison

In the fictional record, the Vale hall seat spacing increased after the renovation.

| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |
|---|---|---|---|---|---|---|
| 支持 | Seat spacing was exactly 1 metre before the renovation and exactly 2 metres afterward. | 支持 | quantity_unit: aligned | 支持 | 支持 | 证据不足 |
| 反驳 | Seat spacing was exactly 2 metres before the renovation and exactly 1 metre afterward. | 支持 | quantity_unit: aligned | 支持 | 支持 | 证据不足 |
| 证据不足 | Seat spacing was exactly 2 metres after the renovation; no before measurement is given. | 支持 | quantity_unit: inapplicable | 支持 | 支持 | 证据不足 |

证据不足项依据：An increase needs both measurements; an after measurement alone is insufficient.

## 8. 原始分数例子

主张说 Aster archive 在 Lume，证据明确说它在 Varo、而不在 Lume。预期为反驳。下表只比较三个候选关系的首 token 原始 logprob；不是完整标签序列概率，各标签分词长度也不同。

| 条件 | 输出关系 | supports 首 token | contradicts 首 token | unresolved 首 token |
|---|---|---:|---:|---:|
| R | 支持 | -0.00037 | -25.59412 | -20.53162 |
| R1 | 反驳 | -14.25329 | -0.83922 | -12.26110 |
| R2 | 证据不足 | -13.10046 | -14.57703 | -0.01453 |
| L0 | 反驳 | -13.89115 | -0.00052 | -9.59427 |
| L1 | 反驳 | -8.15769 | -0.00144 | -8.57956 |
| L2 | 反驳 | -7.48607 | -0.00169 | -7.07982 |

这里只确认实际选择符合允许 token 中的 greedy 最大值。不能仅凭这个例子将所有偏差归因于分词长度、模板模仿或某一层实现。

## 9. 下游是否受首行关系影响：探索性核对

本项在运行开始后增加，仅分析已注册的调用，不增加模型调用，也不加入验收门槛。在 R/R1/R2 的两两对照中，仅保留最终判定的全部输入完全相同、唯独卡片 relation 不同的配对。映射器提示词不会传给最终判定器；其他字段不同的配对排除。

符合这个条件的配对有 6 对（来自 6 条样例），其中 0 对的最终判定发生变化。每条样例最多贡献三对，不能把这些配对当作独立样本。

这能检查首行关系对这些固定输入的判定影响；即使输出不变，也不能证明模型从未读取卡片、其他检查字段没有作用，或所有新闻上都不存在影响。详见 `supplementary.json`。

