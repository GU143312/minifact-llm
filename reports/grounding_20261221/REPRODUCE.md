# 复算及数据边界

[主报告](REPORT.md) · [实验登记](EXPERIMENT.md) · [逐条评分表](scores.csv) · [运行记录](receipts.json) · [文件校验清单](manifest.json)

## 先用现成记录复算

从 MiniFact 仓库根目录运行。[独立核验程序](../../grounding_study/crosscheck.py)和[报告表格检查](../../grounding_study/report_tables.py)只用 Python 标准库。其余命令使用已有工程和 NumPy，评分时不加载语言模型、不下载数据。核对环境为 Python 3.11.9、NumPy 2.4.6。

```powershell
python -I -S -B grounding_study/crosscheck.py
python -X utf8 -B -m grounding_study.replay verify
python -X utf8 -B -m grounding_study.backing verify
python -X utf8 -B -m grounding_study.risk_profile verify
python -X utf8 -B -m grounding_study.release verify
python -X utf8 -B -m unittest tests.test_grounding_study
python -I -S -B grounding_study/report_tables.py
python -X utf8 -B -m grounding_study.paired_reference verify
```

- 第一行独立重数混淆、同题改判、风险差上界、阈值切分、四格、数字、转述和 32 条补证。复算有限总体下界和三段贡献。对人工记录只能核对匿名汇总的内部算术。此程序检查区间是否正确用于判定，不重新生成随机抽样。
- 第二行用[匿名判决复算](../../grounding_study/replay.py)生成的内存结果逐字节比对 [metrics.json](metrics.json) 和 CSV，重建配对重抽区间。随机数种子 42，重复 10,000 次，样本次序和 NumPy 版本都可能影响重抽结果。完整公开复算与私有核验的范围不同。人工分歧明细、问答增删逐题变化、人员意见以及上游英文原文都不在匿名文件里。
- 第三、四行分别从匿名文件重建[新增吻合的依据](BACKING.md)和[风险上界](GUARD.md)。
- 第五行检查目录中受约束的文件、字节散列、登记先后、离线页面内容和项目内部链接。代码与报告使用 UTF-8 及 LF 换行，CSV 为带 BOM 的 UTF-8。文件清单本身不散列自己。此过程不请求网页，外部链接今后仍可能失效。
- 第六行只运行本阶段的合成夹具。覆盖重复引文、跨组错配、方向、计量、漏检分母、证据删除、分歧范围、匿名导出、阈值穷举与抽样边界。主实验的原始数据、人工记录和模型权重均不放入测试夹具。
- 第七行直接读取 Markdown 中选定的结果表，核对每个数据单元格中的数字、计数分母和正负号。它可发现一部分手工抄录问题，不验证全部叙述或复读本身是否正确。
- 第八行从两组匿名新闻重新计算[以 C 为参照的变化区间](TRADEOFF.md)，逐个去掉一个来源组，核对数字与主表中的改判一致。这一项为事后补充。

## 数据如何读

| 文件 | 里面有什么 |
| --- | --- |
| [上界解释](GUARD.md) | 用同一套保守上界解释一个风险项目至少还要改对几条。单项计算，不调整系统 |
| [selection.json](selection.json) | 五项开发约束、40 种组合的混淆计数和排序。只用于[选择](SELECTION.md) |
| [article.json](article.json) 与 [search.json](search.json) | 两组新闻各 600 条，含匿名组号与来源簇号、各条件判决、选段是否变化、分数秩与保留规则。秩从低到高，保留并列，不公开隐状态 |
| [matched.json](matched.json) | 256 个历史原句的 11 种版本、遮去原句后的读数、错配关系 |
| [cross_dev.json](cross_dev.json) 与 [cross_test.json](cross_test.json) | 原始修订的 108 组开发四格与 200 组检验四格。每组两行，每行两格 |
| [numeric.json](numeric.json) 与 [speech.json](speech.json) | 同一场景下的计量、错误参照、转述和原始记录的相反判断 |
| [ordering.json](ordering.json) | 364 个方向对照的组内分数次序，含同一场景的不同变体。每条内两行两列，依行展开，0 代表最低得分，并列时名次相同。[分组解释](ORDERING.md) |
| [limits.json](limits.json) | 四格计分后补充的解释性上限。按 ordering.json 里的条件筛选并保持行序，在该条件的全部组内统一排名。独立脚本逐个分界重算最高全对组数。没有保留最佳阈值或私有连续分数。详见[方向判断](DIRECTION.md)。 |
| [readings.json](readings.json) | 同题抽样 48 道和两批各 100 道的匿名阅读，另含后两组全池复读及等段数对照 |
| [atomic.json](atomic.json) | 60 句直判、126 个可用自动命题和 81 个经确认命题的逐项判断。编号仅区分完全相同的输入。[拆分约定](ATOMIC.md) |
| [formats.json](formats.json) | [单位表示的补充实验](FORMATS.md)。24 个新场景的逐格方向和配对变化。与主表分开，见[分解](FORMAT_RESULTS.md) |
| [ledger.json](ledger.json) | [P22 首年金额](LEDGER.md)的 5 个条件和 12 个虚构场景。四格比较按同一地区分组。每条判断串顺序同文件中的方法列表 |
| [supplement.json](supplement.json) | 80 条重新核读、其中 32 个缺口、26 对探针、三个部分的全部子集，以及旧开发区和原始等级的汇总 |
| [feedback.json](feedback.json) 与 [answer_removal.json](answer_removal.json) | 旧 120 条补正前后的分组统计、同判范围、移除一份问答时的影响。只有汇总 |
| [comparison.html](comparison.html) | 可离线打开的匿名页。两组的序号只在本轮结果中通用，和人工回执、32 条调查号各自独立 |

判决串长度由文件内的 `methods`、`base` 或 `review` 列表决定。通常沿用 D、C、A、N、X 顺序。前四位为冻结对照，第五位 X 为本轮唯一候选。S 为支持、R 为反驳、U 为材料不足，判决值里的 X 代表无有效答案。阅读者可另选 A 表示语义歧义。材料变动后，原来源标签只用于比较对原判决的吻合，不擅自设置删减后的新事实标签。

- `scores.csv` 的每行由研究、分组、材料、方法、参照五项区分。source 指新闻来源裁决，prior_only 只衡量与历史裁决吻合，revision 与 constructed 分别为真实修订与可控情境，agreement 是开发同判，decision 是 Agent 读为可明确判断的题，retention 是 Agent 认为证据不足的题。仅有反例时不填总体准确率。atomic 另列两种清单的汇合，其中 read 是 Agent 对照原材料的读法，歧义在按整句二分类比较时并入不足。ledger 的四种虚构记录与 P22 分开，反馈后分组列在 feedback。
- 末尾两字母列先给参照再给模型判断。假判真为 RS，未检出为 RS + RU + RX，真判假为 SR。真例回答不足不计入真判假，但也没有答对。改判时新增或消除风险用同一题前后配对。见[计分](../../grounding_study/assessment.py)。
- 完整判决还保留 raw（改用合读特征）、no_edit（去掉历史修订）、no_news（去掉新拟合项）、no_gate（不再强制保留）、no_band（灰区宽度为零）、equal（无拦截且分界为零）及单一信号。article 在方法栏里特指新拟合的原始特征读法，在样本栏中指配套核查稿。passage 和 statement 分别只用缺原句或缺材料的特征拟合。
- 逐条匿名数据保留推断后果，不提供反查身份的映射。匿名报告也无法复原供应商交付、证明双人是否完全独立或排除训练语料暴露。涉及敏感材料及阅读笔记的本地页单独保存。

## 语料与模型

[配套核查稿](NEWS_DESIGN.md)按作者提供的 [PUBHEALTH](https://aclanthology.org/2020.emnlp-main.623/) 下载文件读入，候选规则后有 1,300 条。项目拟合 192 条，选择 144 条，自留测试 600 条，剩余未参与本轮三个分区。测试平衡组中 94 条来自上游 test、306 条来自上游 train，额外反例为 51 与 149。配平基于规范化署名。短材料使用 [MultiFC 的二分类研究版本](https://github.com/p-karisani/domain-adaptation-datasets-for-fact-checking/tree/155fcf5b48bc675711310af39b572c3fea84c609/MultiFC)，并以 [原版数据](LINEAGE.md)追溯标签。排重见[历史索引](../../grounding_study/history.py)及[新闻分批](../../grounding_study/divide.py)。不同来源的绝对成绩不作随机对照解释。

[历史同题材料](EVIDENCE_DESIGN.md)和[百科修订](CROSS_DESIGN.md)分别保持其原声明及作者标注。人工材料来自用户已收的两批版本，反馈只作为补充分析。未公开共享文档、内部编号对应关系或待裁决原文。两次阅读和定向补查均为 Agent 记录，不能用作第三方评价。

| 读法 | 模型与修订 | 读数 |
| --- | --- | --- |
| D | Qwen/Qwen2.5-3B-Instruct，`aa8e72537993ba99e69dfaafa59ed015b17504d1` | BF16，SDPA 数学实现，不采样 |
| Q4 与 R4 | Qwen/Qwen3.5-4B，`851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` | BF16，两种提示的首个答案位置分数及末位表示，不开启思考，不做长文本生成 |
| NLI | MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli，`b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7` | FP32，分别读单段和整包。超过长度限制按保留规则处理 |

PyTorch 2.10.0+cu128。3B 与推断模型用 Transformers 4.57.6，4B 用 5.27.1。版本、原始评分器、脚本及输入文件的散列随阶段记录。没有微调基座。C 与 X 都包含额外计算，不把它们与单次直判说成相同成本。程序在同条件下重复首末控制样本，按原始顺序复现已写入的各条输入、输出和评分。受限临时目录曾使首次启动停住，当时没有得到正式输出。恢复目录访问后重跑。日志计时包含各模型循环内部的有效样本执行时间，未把材料制作、启动、人工或 Agent 阅读和等待全部算入。

## 在保留原件的本机重放

下述部分依赖旧轮模型、归档开发数据、上游文件和本轮原始测量日志。设置 `MINIFACT_HOME` 到本机运行根目录，`KEYFACT_SILVER` 指向初次验收的内部开发目录，`MINIFACT_REVISED` 指向补正后 120 条文件。运行目录内的 `experiments/grounding_20261221` 存放大文件。原脚本采用固定的实验目录名，校验时遇到已封存但不一致的内容会停止。不要删除原始记录来绕开校验。

这些是本地追加步骤，按阶段列出要点。各子命令先运行 `python -X utf8 -B -m grounding_study.模块名` 再跟参数。以下 PowerShell 辅助函数可简化重放，遇到错误立即停止。生成新测量时，4B 专用依赖只在对应的 newer 子进程中生效。

```powershell
function Invoke-MiniFactGroundingCheck {
    param([string]$Module, [string[]]$Arguments)
    python -X utf8 -B -m "grounding_study.$Module" @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Failed $Module" }
}
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONIOENCODING = 'utf-8'
Invoke-MiniFactGroundingCheck matched @('verify')
Invoke-MiniFactGroundingCheck position @('verify')
Invoke-MiniFactGroundingCheck quartets @('verify')
Invoke-MiniFactGroundingCheck transfer @('verify')
Invoke-MiniFactGroundingCheck corpus @('verify')
Invoke-MiniFactGroundingCheck divide @('verify')
Invoke-MiniFactGroundingCheck controlled @('verify')
Invoke-MiniFactGroundingCheck complements @('verify')
Invoke-MiniFactGroundingCheck selection @('check')
Invoke-MiniFactGroundingCheck rank @('verify','fit','cal','article','search')
Invoke-MiniFactGroundingCheck views @('verify','fit','cal','article','search')
```

最初建集使用对应的 freeze 动作。先锁定历史排重、样本、控制题和 `selection plan`。对 fit、cal 先做 `rank score` 和 `views freeze`。对每个推断子集按 prepare、baseline、NLI、newer、seal、verify 顺序调用 measure。开发区及 cross_dev 和其缺失侧对照完成后，再单线程执行 `selection freeze`，唯一候选写入后才给 article 和 search 选段、生成预测。两批新新闻先用 `apply seal` 锁定，再由 `news_eval seal` 读取来源裁决。其余真实四格和生成对照同样先锁预测，再计分。缺失侧对照只测量原句或材料遮去后的行为。各阶段的时间顺序在 [receipts.json](receipts.json) 中保留。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
Invoke-MiniFactGroundingCheck selection @('verify')
$env:OPENBLAS_NUM_THREADS = '6'
$env:OMP_NUM_THREADS = '6'
$panels = @('matched','position','cross_dev','cross_test','numeric','speech',
    'legacy','repair','units','guided','answer_removal','atomic','ledger','formats')
foreach ($name in $panels) {
    Invoke-MiniFactGroundingCheck measure @($name,'verify')
    Invoke-MiniFactGroundingCheck measure @(("${name}_controls"),'verify')
}
foreach ($name in @('fit','cal','article','search')) {
    Invoke-MiniFactGroundingCheck measure @($name,'verify')
}
Invoke-MiniFactGroundingCheck layerwise @('check')
$log = Get-Content -LiteralPath 'reports/grounding_20261221/receipts.json' -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($name in $log.layer_schedule.used) {
    Invoke-MiniFactGroundingCheck layerwise @('verify',$name)
}
Invoke-MiniFactGroundingCheck apply @('verify','article','search','cross_test','numeric','speech')
Invoke-MiniFactGroundingCheck news_eval @('verify','article','search')
Invoke-MiniFactGroundingCheck relation_eval @('verify','cross_dev','cross_test','numeric','speech')
Invoke-MiniFactGroundingCheck ceilings @('verify','article','search')
Invoke-MiniFactGroundingCheck ordering @('check')
Invoke-MiniFactGroundingCheck ordering @('verify')
Invoke-MiniFactGroundingCheck direction_limits @('verify')
```

各类复读都需留有已经完成的读者记录。阅读前冻结题号、材料与顺序，阅读后先校验原句或原段切片，锁定后再与预测关联。不能用模型输出补齐读者意见。32 题补证还依赖逐题资料摘要。重放这些测量不会重新联系标注者、抓取网页或生成新的“人工”标签。

```powershell
Invoke-MiniFactGroundingCheck audit80 @('verify')
Invoke-MiniFactGroundingCheck intervention @('verify','matched')
Invoke-MiniFactGroundingCheck intervention @('verify','position')
Invoke-MiniFactGroundingCheck masked @('check')
Invoke-MiniFactGroundingCheck masked @('verify')
foreach ($name in @('legacy','feedback','lineage','repair','attribution')) {
    Invoke-MiniFactGroundingCheck $name @('check')
    Invoke-MiniFactGroundingCheck $name @('verify')
}
Invoke-MiniFactGroundingCheck answer_removal @('check')
Invoke-MiniFactGroundingCheck answer_removal @('replay')
Invoke-MiniFactGroundingCheck answer_removal @('verify')
Invoke-MiniFactGroundingCheck atom_input @('check')
Invoke-MiniFactGroundingCheck atom_input @('verify')
Invoke-MiniFactGroundingCheck atom_eval @('replay')
Invoke-MiniFactGroundingCheck atom_eval @('verify')
Invoke-MiniFactGroundingCheck ledger @('check')
Invoke-MiniFactGroundingCheck ledger_receipt @('replay')
Invoke-MiniFactGroundingCheck ledger @('verify')
Invoke-MiniFactGroundingCheck formats @('check')
Invoke-MiniFactGroundingCheck formats @('replay')
Invoke-MiniFactGroundingCheck formats @('verify')
Invoke-MiniFactGroundingCheck readthrough @('verify','M')
Invoke-MiniFactGroundingCheck readthrough @('verify','J')
Invoke-MiniFactGroundingCheck witness @('replay')
Invoke-MiniFactGroundingCheck review_pair @('verify')
Invoke-MiniFactGroundingCheck backing @('check')
Invoke-MiniFactGroundingCheck guided @('replay')
Invoke-MiniFactGroundingCheck guided @('verify')
Invoke-MiniFactGroundingCheck budget @('verify')
Invoke-MiniFactGroundingCheck export @('verify')
Invoke-MiniFactGroundingCheck replay @('local')
Invoke-MiniFactGroundingCheck risk_profile @('verify')
Invoke-MiniFactGroundingCheck shifts @('verify')
Invoke-MiniFactGroundingCheck distance @('verify')
Invoke-MiniFactGroundingCheck receipts @('verify')
Invoke-MiniFactGroundingCheck viewer @('verify')
```

[依据变化分解](BACKING.md)直接从匿名复读表复算。[20 题盲读包](REVIEW.md)的校验只核对空白题本和本地配对表，不需要收取或公开回执。

`export verify` 比对各组匿名逐题记录，`replay local` 对照带原始关联的本地评分，`receipts verify` 对照运行时间和日志散列。后两项不替代字节级清单。在本地页检查材料时，第一遍复读按匿名混排，第二遍候选池复读与初读者相同。本机页可见阅读笔记和原文，仅供项目成员本地使用。

## 核对逐层执行的适用范围

[执行说明](EXECUTION.md)记载有条件使用的显存调度。适用名单为 `receipts.json` 的 `layer_schedule.used`，其余组沿用原执行顺序。名单内只对 newer 这一步采用逐层执行。测量前先完成 `layerwise plan` 及原机数值比对 `layerwise pilot`，再在单个组的 NLI 记录完成后执行 `layerwise run 组名`。比对和正式推断使用同一个 4B 环境，程序拒绝替换已有的串行测量。只核对文件则用上面清单中的 `layerwise verify`。原始的 `measure 组名 verify` 仍然复算完整的组合读数。

分组日志保留一次推断中的全部输入，每组运行时间分摊到该组各输入。运行总表不包含额外串行比对和准入测试所用的时间，后两者见 `layer_schedule`。输入数量按每个实验分组内不同的原文与材料组合计数。同一份输入若跨组重测，分别保留，不把输入数当成独立事件数。


## 额外的设备传输核对

[传输说明](TRANSFER.md)只适用于明确登记的阶段。先用主环境执行 `transport plan`。两个进程分别在各自依赖环境下做 `transport pilot baseline` 和 `transport pilot newer`，读取 `transport admitted 信号名` 的结果。只有通过时才允许在尚未开始的对应步骤改用 `transport run 信号名 组名`。所有输入仍执行前述 prepare、seal 和 verify。newer 使用时仍需满足逐层核验，原始串行核对都在传输选项恢复后进行。额外的开发区比较和复查时间未并入推理用时。对应的汇总位于 `receipts.json` 的 `parameter_transfers`。有分组记录的 4B 复查用时和这里对应的 4B 复查用时指同一次计算。

```powershell
Invoke-MiniFactGroundingCheck transport @('check')
foreach ($trial in $log.parameter_transfers.trials.PSObject.Properties.Name) {
    Invoke-MiniFactGroundingCheck transport @('admitted',$trial)
    foreach ($name in $log.parameter_transfers.used.$trial.PSObject.Properties.Name) {
        Invoke-MiniFactGroundingCheck transport @('verify',$trial,$name)
    }
}
```


## 本机推理线程

搜索组的 NLI 开始后，另做了一次不含模型的本机计时检查。同样的整数循环，后台自动调度约 1.16 秒，只选性能核约 0.57 秒。只为当前线程请求活跃计算调度时约 0.17 至 0.20 秒，取消请求后恢复。这个检查不能用来推算 GPU 加速倍数，也不能单独证明此前变慢的原因。

后续设备传输试验和推理进程可用[本机启动器](../../grounding_study/worker.py)。例如将 `python -B -m grounding_study.measure 组名 NLI` 改为 `python -B -m grounding_study.worker measure 组名 NLI`。transport 和 layerwise 同理。核验文件不需要启动器。

该选项在新进程开始时检查交流供电、节电状态和当前线程设置。仅在使用交流电、未开节电且线程由系统自动调度时临时申请优先处理计算。退出时恢复。没有绑定具体处理器，没有更改 Windows 电源计划、进程优先级或任何其他程序。已经运行过的组不因此重跑。不同阶段的墙钟时间不能用来比较模型本身的效率。


## 数量写法的后续对照

新增的 formats 与 formats_controls 在正文、搜索和第一批数字题已计分之后登记。先执行 `formats freeze` 及 `formats check`，再对这两个输入组运行标准 measure 的六步。没有加入旧的逐层或传输名单。依次执行 `formats predict`、`formats replay`、`formats seal`、`formats verify`。这项结果在独立的 formats.json 中，不计入 scores.csv 的预定指标或新闻验收。核查主表和扩充组共 32 个模型输入组、96 个信号阶段。

## 额外核对两人分歧对 C 和 X 的影响

[开发回放](REGRESSION.md)中 C 相对 X 的条件范围是计分后的补充分析。`feedback.json` 原表统一以 D 为对照，不能相减得到准确的 C 与 X 逐题差距。在已配置上述私有复核记录、已完成 legacy 与 feedback 核验的本机，从仓库根目录运行以下 Python。最后一行统计两人不同时每题能够贡献的差值种类，不打印答题内容。

```python
from collections import Counter
from grounding_study.feedback import checks, verified, ambiguity_band, labels, RUN
rows, _ = checks(False)
v = verified(RUN / 'comparisons/legacy.json')['decisions']
answers = {r['before']: v[r['cases']['main']] for r in labels('legacy') if r['section'] == 'dev'}
for r in rows:
    r['votes'].update(answers[r['key']])
print(ambiguity_band(rows, 'C', 'X'))
for y in 'SRU':
    print(y, Counter(r['votes']['C'] + r['votes']['X'] for r in rows
                     if r['post'][0] == r['post'][1] == y))
print(Counter(tuple(sorted({int(r['votes']['C'] == y) - int(r['votes']['X'] == y)
                            for y in r['post']})) for r in rows if r['post'][0] != r['post'][1]))
```

匿名导出仍使用禁止原始证据字段的检查。排序统计中的英文键 `evidence` 同名，首次导出被拦下。现仅允许完整八项计数、非负整数且满足组数约束的排序表通过。这一导出修复未改变登记的排序程序、输入、推理和判决。

## 金额对照的首次回读异常

`ledger predict` 首次写出 217 个判断和登记文件后，核对同一份登记时停止。输入登记在 Python 中是两个散列组成的元组，写成 JSON 后按数组读取，严格相等检查无法通过。保留了原预测、原登记、时间和[当时的程序](../../grounding_study/ledger.py)。[兼容核验程序](../../grounding_study/ledger_receipt.py)先检查两个输入散列、类型、数量和先后，只有这对散列按 JSON 数组提交给同一个登记检查。其他字段仍逐项比较。

已有记录只用 `ledger_receipt replay`。从空目录重现实验时，这一步用 `ledger_receipt predict` 首次创建登记。后续 `ledger seal`、`ledger verify` 均沿用原程序。两次重算 217 个输入的所有判决都与首次文件相同。只有第一次完整回读成功后才统计结果。此修正没有重跑模型或修改封存数据。
