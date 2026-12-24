# 复算与执行说明

[研究协议](../../docs/ACCURACY_STAGE_PROTOCOL.md) · [逐调用简表](calls.csv) · [逐题比较](pairs.csv) · [指标](results.json) · [运行核对](runs.json) · [离线浏览](review.html)

以下命令都从 MiniFact 仓库根目录执行。固定本轮代码和数据版本，保留文件原字节。表格为带 UTF-8 BOM 的 CSV。页面可直接用浏览器打开，包含已曝光新闻的原句、固定问答和基准标签，不能用于盲标。

## 无 GPU 核对

```powershell
python -X utf8 -m accuracy_study.verify verify
python -X utf8 -m accuracy_study.report verify
python -X utf8 -m accuracy_study.bounds verify
python -X utf8 -m unittest discover -s tests -p "test_accuracy_st*.py" -v
python -X utf8 -m unittest discover -s tests -p test_accuracy_bounds.py -v
```

第一条仅依赖 Python 标准库，独立从逐题表核计准确率、三种风险、改对与改错、相对筛选、阈值与覆盖，以及文件摘要。第二条使用 NumPy，重建每条消息，核验原文与证据投影，重新拟合旧 80 条校准器、计算全部候选、配对区间、选择和功效。第三条复算[保守纠错上限](../../docs/ACCURACY_BOUNDS.md)。复算环境是 Python 3.11.9、NumPy 2.4.6。逐字节比较需要相同数值环境，跨平台浮点末位差异需另查。后两条运行规则、输入、功效、上限和审计相关测试。

- [registration.json](registration.json) 固定输入摘要、代码摘要、模型、提示、标签 token 和七个候选。保留旧 D 的同一判决提示。每种读法都单独生成，互相看不到输出。
- [calls.csv](calls.csv) 每行是一条新闻的一种读法。前三个分数是生成第一个 token 时完整词表的指定标签对数概率。generated_label_lp 仅对合法的实际输出标签计算，排除 EOS。Y 和 N 是两个子问题的回答。不把子问题分数解释成整条新闻最终判决的分数。空白分数代表不可用。
- [pairs.csv](pairs.csv) 使用同一条新闻配对。delta_accuracy 为候选是否正确减去 D 是否正确，三个风险变化字段同理，+1 表示新增，−1 表示挽回。fallback 为发生无效依赖时沿用直判。无效与主动弃答单列。
- [risk_coverage.csv](risk_coverage.csv) 保留每个不同阈值的覆盖率和保留错误率。严格漏报、未检出、误报是全类别分母上的分子。高阈值拒答也会影响未检出。PAIR 没有统一终判分数。组合分数与直接生成 logprob 分开解释。
- [capacity.json](capacity.json) 仅含汇总。未曝光数据不随项目导出。[power.json](power.json) 用于核算是否有足够的独立事件。
- [变化核对](change_review.json)和[全部失分核对](remaining_45.csv)标明早期 Agent 意见与本轮事后判断。[分歧表](decision_conflicts.csv)列出 D 判真、三个读法都判假且输出完整的题。两类诊断均不改动模型分数。
- [manifest.json](manifest.json) 为本次交付的文件摘要。公开复算可以核对账本内部一致性，不能单凭哈希证明模型运行、基准真值或人类一致性。原始 token 轨迹只在本机保留。

## 本机核对

```powershell
$py = "E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe"
& $py -X utf8 -m accuracy_study.run audit
& $py -X utf8 -m accuracy_study.recovery
& $py -X utf8 -m accuracy_study.capacity
& $py -X utf8 -m mechanism_study.bundle verify
& $py -X utf8 scripts/verify_research_archive.py
```

本机需要上阶段登记文件、模型快照、原数据和本次逐调用记录。audit 重新核验快照、配置、精度、设备映射、输入和输出 token、标签边界、分数、调用顺序、预测冻结与评分关联。它不重新执行 GPU 前向计算。capacity 复算可用性汇总，不生成新测试卷。

## 原始执行顺序和一次技术修正

原始执行命令如下。它们需要上述本机资源，首两步在新建目录运行，已有登记和已完成的阶段不得覆盖。对已存档结果使用上面的核对命令。

```powershell
& $py -X utf8 -m accuracy_study.run seal
& $py -X utf8 -m accuracy_study.run run
& $py -X utf8 -m accuracy_study.report export
& $py -X utf8 -m accuracy_study.bounds export
& $py -X utf8 -m accuracy_study.cases
& $py -X utf8 -m accuracy_study.dashboard
& $py -X utf8 -m accuracy_study.verify seal
```

在开发结果确定且历史回归仍在运行时，另一终端执行了 `python -X utf8 -m accuracy_study.bounds seal`。这份[补充登记](bounds_plan.json)只解释已选方法的结构限制，未改动选择和评分。两个 export 命令需要原机历史记录和登记凭据，无需在其他机器补写登记时间。

第一版校准预测和 token 复查均已完成，首次评分时的输入关联检查失败。原始记录比允许推理的背景多了 reporting_source 字段，80 条全部如此。该次没有拟合或开发成绩。修正后直接从完整记录按旧 evidence_input 函数重建输入，核对编号、原句、规定背景和全部固定 QA，再解封标签。替换登记只改变了输入关联检查、输出目录和相应测试。模型、样本、输入、提示、候选、阈值与排序均未改变。

第一版记录留在 E 盘的 accuracy_20261214 目录，正式比较记录在同级 accuracy_20261214_r1 目录。重跑 80 条时，560 个读法调用和 3 个复制检查的完整生成结果逐字相同，见[修正凭据](recovery.json)。43 个缺 EOS 的结果均始于判决词，仍按无效处理。分数校准特征来自登记的首位置原始分数。正式判断遇无效依赖时继续执行原定的失败或回退规则。首次失败与复跑不能合并成两份独立样本。

## 本机完成情况

正式登记后，80、56、200 条分别完成 563、395、1,403 次调用重放，每组包含 3 个复制检查，合计 2,352 次新闻调用和 9 个复制检查。共 208 次输出未正常结束，均保留在原始记录。调用重放核验输入输出和保存的分数，不代表对所有输出重新执行了前向推理。

指定本地 Qwen tokenizer 后，完整 Python 单元测试 530 项通过，0 项跳过。原标注页的 7 项 Node 测试通过。旧研究归档检查覆盖 154 个文件和两份复核包，前三周交付检查覆盖 56 个文件。工程测试不替代实验验收。
