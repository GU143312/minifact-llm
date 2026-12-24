# 明确数量计算与简化抽取输出验证

日期：2026-12-04（UTC+8）。模型：Qwen2.5-3B-Instruct。

完成39次模型调用：24次抽取、12次数量关系判定、3次复制健康检查。另执行28条受限语法规则检查和2条已见回归。规则只在支持的完整句式中工作，未接入默认新闻管线、未微调、未运行7B。

**规则检查是符合性测试；抽取是6条合成新样例的同一Agent非盲核对。二者均不等于独立人工准确率、真实新闻准确率或端到端效果。** 各维度独立报告，不合成通过率。

## 1. 明确数量关系

| 受限规则维度 | 观察结果 |
|---|---:|
| supports 类符合冻结参考 | 6/6 |
| contradicts 类符合冻结参考 | 6/6 |
| unresolved 类符合冻结参考 | 6/6 |
| 受理范围 | 18/28 |
| 范围外正确拒绝 | 10/10 |
| 全部已输出区间逐字核对（含旧回归） | 206条，均一致 |

18条可处理题为6组参数的支持／反驳／缺少映射各一条；10条边界包括实体或时间不一致、额外文本、改写及未覆盖的零值/下界。范围外返回out_of_scope且无事实标签，不能记为证据不足。缺少映射但在支持范围内时，程序给出两个兼容总剂次，说明完整主张无法确定。

句式要求显式“没有其他接种者”是保守的解析限制，不表示缺少这句话在语义上必然不充分。程序没有解决开放文本中的范围识别。规则和28个符合性样例共享设计，18/18也不能证明自然语言泛化。

| 旧N7回归 | 规则输出 | 参考 |
|---|---|---|
| N7a | contradicts | contradicts |
| N7b | unresolved | unresolved |

以下模型对照仅运行前两组、共6题，支持／反驳／不足各2题；两种模型提示均读原文和证据，未读取规则结果。

| 同期模型判定 | 支持 | 反驳 | 证据不足 | 执行失败 |
|---|---:|---:|---:|---:|
| minimal | 1/2 | 2/2 | 0/2 | 0 |
| guided | 2/2 | 0/2 | 2/2 | 0 |

| 题目 | 参考 | minimal | guided | 程序 |
|---|---|---|---|---|
| M1_equal | supports | supports | supports | supports |
| M1_different | contradicts | contradicts | unresolved | contradicts |
| M1_unknown | unresolved | contradicts | unresolved | unresolved |
| M2_equal | supports | contradicts | supports | supports |
| M2_different | contradicts | contradicts | supports | contradicts |
| M2_unknown | unresolved | contradicts | unresolved | unresolved |

## 2. 简化输出与语义保留

old是上一轮scope_contract接口；bounded去掉kind、输入偏移量及重复原文，仅保留text/source_ids，最多4项，每项最多240字符。两者使用同一冻结模型revision、BF16、MATH注意力、greedy/seed42及384输出token预算，按样例轮换先后顺序。提示词、输入和schema同时变化，因此这是组合改动，无法单独归因于长度上限。

| 原句抽取维度 | old | bounded |
|---|---:|---:|
| 事件匹配（含部分匹配） | 9/9 | 9/9 |
| 独立拆分覆盖 | 7/9 | 7/9 |
| 完整忠实事实 | 6/9 | 2/9 |
| 限定条件保留 | 11/16 | 9/16 |
| 新增错误条目 | 1/9 | 4/8 |
| 字面引文唯一 | 9/9 | 8/8 |
| 引文语义支持 | 8/9 | 3/8 |

事件匹配不是提全率；完整忠实允许正确内容仍合并，独立拆分也不自动代表内容正确。限定条件只从生成text核对，quote里的信息不能代替text中丢失的限定。G3要求展开同一对象和先后，G5要求指明前一个说话事件；单写Later不计显式关系保留。

| 版本/来源 | 有效且完整包 | 空包 | 截断包 | 条目数 | 唯一引文 | 显式位置 |
|---|---:|---:|---:|---:|---:|---:|
| old/claim | 6/6 | 0 | 0 | 9 | 9 | 9 |
| old/evidence | 4/6 | 2 | 2 | 5 | 5 | 5 |
| bounded/claim | 6/6 | 0 | 0 | 8 | 8 | 8 |
| bounded/evidence | 6/6 | 0 | 0 | 10 | 10 | 10 |

全部解析成功条目的原文单位、包络区间及source[start_idx:end_idx]均重新核对。重复引文可由ID指定位置；选中位置存在不代表文字改写受该位置支持。无效和截断包留在包数分母，未抢救部分JSON。证据语义逐例定性审查，不编造证据事实准确率。

| 独立验收项 | old | bounded |
|---|---|---|
| 独立拆分≥90% | 未达到 | 未达到 |
| 限定条件≥95% | 未达到 | 未达到 |
| 零新增错误 | 未达到 | 未达到 |
| 原句引文语义支持100% | 未达到 | 未达到 |
| 12/12包完整且有效 | 未达到 | 达到 |
| 12/12包非空 | 未达到 | 达到 |
| 解析成功项位置全部正确 | 达到 | 达到 |

240字符上限已在所有成功解析的bounded条目复核；这是格式约束，不保证每个文本只含一个事实，也不保证避免重复。由于样本很小，门槛只是预设工程验收，不能解释为统计显著性。

## 3. 成本与log-probability

| 调用 | 次数 | 输入token | 输出token | 秒 | 原始平均logprob |
|---|---:|---:|---:|---:|---:|
| copy | 3 | 159 | 69 | 16.1 | -0.0000 |
| old_claim | 6 | 2388 | 369 | 97.1 | -0.7004 |
| bounded_claim | 6 | 1268 | 301 | 83.7 | -0.9892 |
| old_evidence | 6 | 2639 | 1086 | 369.4 | -0.3351 |
| bounded_evidence | 6 | 1438 | 332 | 91.3 | -0.3648 |
| minimal | 6 | 1248 | 23 | 4.9 | -0.0174 |
| guided | 6 | 1950 | 24 | 5.2 | -0.0909 |

表中logprob按非特殊生成token加权，含JSON标点；逐条平均值见CASE_REVIEW和summary.json。它不是事实正确概率，不直接用于比较不同输出长度的事实质量。秒数为本机生成及轨迹记录，不含加载与离线审计，也不是独立性能基准。

## 4. 核验记录与边界

- 30项针对性单元测试通过（8项新增，22项回归）；没有跳过。
- 首次冻结前检查因旧判定接口缺少context而失败，发生在任何模型推理前。补空context并添加真实39调用规格测试后，30项测试通过并重新冻结；失败过程未伪装为成功运行。初版29项测试日志保留。
- 39次调用的提示词、输出token、约束掩码、字节、解析和记录绑定已离线审计；未重新前向计算全部logits。
- 3/3复制检查通过，前后同题输出token一致；每次调用记录后端状态，固定revision/BF16/MATH/关闭TF32，设备映射与上轮一致。
- 没有选择性重跑，没有根据结果修改本轮冻结数据、模型提示或规则；所有语义意见为看过输出后的同一Agent核对，human_confirmed_accuracy=null。
- 原始输出、逐token轨迹、日志在E盘。没有修改之前冻结实现/结果、没有切换默认模型、没有提交或推送。

验证命令：

```text
python -m unittest tests.test_bounded_validation tests.test_scope_contract tests.test_math_task_comparison tests.test_runtime_sdpa_math tests.test_minimal_claims -v
python scripts/bounded_validation_run.py audit
python scripts/report_bounded_validation.py verify
python scripts/report_scope_contract.py verify
python scripts/report_math_task_comparison.py verify
git diff --check
```

完整原文、生成内容、逐例扣分理由和数量证明见[CASE_REVIEW.md](CASE_REVIEW.md)。结论与下一步见[结论](CONCLUSION.md)。
