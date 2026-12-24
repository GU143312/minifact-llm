# MiniFact 本轮复核说明

[主要结果](REPORT.md) · [离线页](comparison.html) · [执行凭据](receipts.json) · 文件清单 `manifest.json`

## 只复算发布的数字

在仓库根目录运行。匿名版采用 Python 3.11.9、NumPy 2.4.6。保留上一阶段的代码和清单文件。这里不需要显卡、原始新闻、答案草稿或模型权重。

```powershell
python -I -X utf8 -B repair_study/crosscheck.py
python -X utf8 -B -m repair_study.verify
python -X utf8 -B -m repair_study.verify --private --list
```

- 第一条用[独立实现](../../repair_study/crosscheck.py)和[上轮的独立计数与二项分布程序](../../record_study/crosscheck.py)。输入只有匿名记录。重排旧开发候选、检查阈值对新分数的映射、复算两批同题差值、准确率重抽、漏检界、误差分层、数字试验及删句。另有[核读复算](../../repair_study/census_check.py)，检查抽查、补读、同题重读和指定摘录的分母及判断变化。对[只改判定界限的假设](BOUNDARY_PLAN.md)，用[从支持一侧出发的独立实现](../../repair_study/boundary_check.py)检查先枚举反驳区间得到的 24 组界限。保持原记录行序、匿名配对编号与数值精度。
- 第二条还会检查清单、协议、主报告数据、链接和离线页中的匿名记录，并从匿名数据重做[方法表](MODELS.md)、[核读表](BASIS.md)、[数字干预](NUMBERS.md)、[画线和删句](SIGNALS.md)、[风险与界限](CHECKS.md)。还会复核事后的[共享来源和单侧线索](DEPENDENCE.md)、[追加复读](REVIEW_RESULTS.md)与[解释核对](ARGUMENTS.md)，按字节比对输出。其中，主报告的 64 个主结果单元格和 24 个事后核对单元格分别对照汇总与逐题记录。第三条只列出本机各项检查，不运行。完整性检查能确认本次保存的文件一致，不等于时间经过第三方认证。请使用字节一致的文件，避免在不同操作系统间自动替换换行。
- 公开复算不能从匿名字段重新训练模型、审定原标签或复验原文引文。人类复审必须先在不知道答案时进行。接触有答案的检查页后不能再称未见结果。

## 在有原始实验目录的机器上

使用原项目的 Python 环境。环境变量 `MINIFACT_HOME` 指向数据盘上的运行目录。需要 `experiments/record_20261222` 及其所依赖的只读来源、`experiments/repair_20261223`、已缓存的模型文件和[本轮依赖版本](../../repair_study/packages.py)。运行过程使用 UTF-8。检查不在原件上修复或重写已有判决。

```powershell
python -X utf8 -B -m repair_study.verify --private
python -X utf8 -B -m unittest discover -s tests -p test_repair_study.py
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B -m record_study.verify
```

完整测试集使用 `MINIFACT_TEST_TOKENIZER` 指向本机固定版本的 Qwen2.5-3B-Instruct 分词器。可选用 `--private --stage sources` 等命令拆开验证。各部分仍依赖已有的上游文件。读取既有推理记录不需要重新生成语言模型输出。统计拟合和排序会重做。

| 阶段 | 复核内容 |
| --- | --- |
| public | 本轮文件摘要、链接、代表性表格、开发选择和主结果独立复算 |
| sources | 样本隔离、检索和排序、材料、原始月报、表格锚点、模型版本、预检和阅读封存 |
| core | 3B、4B、检索与推断记录，单侧输入、合读输入、续写概率、各特征矩阵和旧对照 |
| scale | 9B 分块加载凭据、对照题、全部成对输入和特征 |
| decisions | 旧题选择、重训、两批及数字判决、删句与数字交换的固定系数重放 |
| analysis | 补读、引文与原文坐标、指定摘录、主检验计数、误差诊断、网页、运行清单和原文泄露扫描 |
| supplement | 追加找回的页面、两次乱序复读、4B 与 9B 新测量、两组各 12 条控制与匿名映射 |
| rationale | 在所有主检验和补查都封存后，复核解释分组、存档全文、逐字引证和本机对照页 |
| dependence | 核对共用来源的分组，并用原拟合的 520 对重新拟合所有单边线索对照 |

## 测量是怎样产生的

[抽样](SAMPLE.md)与[原对照](BASE.md)先保存。原有的三条模型线不做语言权重微调。原 3B 使用固定生成设置，另两种模型在答案首位置读取三个指定候选词的自然对数概率和隐向量。使用 Hugging Face 本地文件、BF16、数学 SDPA、固定种子 42，关闭思考输出。模型摘要见[本轮记录](receipts.json)和[固定版本](../../direct_study/models.json)。Transformers 4.57.6 用于原对照，Qwen3.5 的测量在另一个进程使用 5.27.1。显存不足以一次放入整个 9B，先按[预检规则](CAPACITY.md)核对分层运行。改用[受限主存读取](../../repair_study/paged.py)后重新核对正序、逆序和单独推理，不将跨机器逐位相同作为结论。

下面是原始计算依赖关系。重做实验应使用独立的工作目录，不能把新结果写入已封存的同名记录。命令前缀为 `python -X utf8 -B -m repair_study.`，例如 `python -X utf8 -B -m repair_study.sample verify`。创建操作与只读操作不同，不能用编辑结果文件的方式恢复运行。

1. `sample` 固定排除与抽取。`base` 复用上轮索引、窗口及模型测量。`pool`、`matrix`、`rank` 在旧拟合区训练找回指定网页的排序器。`material`、`single`、`merge` 产生补查、原单侧与合读输入。盲输入只含题面与实际可见段落。
2. `official`、`tables`、`numeric`、`binding` 获取并固定表格、正文与[单因素干预](NUMERIC_PLAN.md)。`swap` 独立构造[数值总集不变的模拟表](SWAP_PLAN.md)。不要将模拟值当作公布数据。原始网页保留本机，按[官方链接](official.json)与[内容摘要](official_hashes.json)对应。
3. `base` 计算各输入的 3B 和 4B 对照、相关性和推断信号。`merge` 的 prompt 步骤负责两种合读问法。`continuation` 给定原句逐词元计算。[先给前缀，再预测该词元](../../repair_study/continuation.py)，包含第一个词元，不含结束词。`preflight`、`paged`、`large` 逐步核验两种规模，再计算合读和单侧输入。`features` 校验两种模型分词后的完整提示摘要与长度，保留独立的 4B 与 9B 特征。长任务按批次写入，已完成批次和最终锁均需完整匹配。中断后从对应任务重进，不能把未完成面板当作完整结果。
4. 另一条独立工作线先执行 `blind` 的 ask、one、two、all。随后 `withdraw` 选择删句并核读，`complete` 与 `reserve` 追加未读材料。所有人工式阅读均由同一 Agent 逐条完成。不向判决器提供这些意见。独立同学的空白卷由 `review` 生成，填写与回收见[说明](REVIEW.md)。核读包含不可从数字复原的语义判断，程序只能校验原样记录及坐标。
5. `views` 重现旧对照。`train` 在原 3,240 题上选择与拟合一次。`predict` 依次保存较晚组、较早组及数字试验并联合封存。`reference` 仅在封存后呈现指定摘录，先记完意见才输出任何逐题对照。`response` 和 `switchback` 各自对额外诊断固定判决。从未用新分数重挑候选。
6. `ledger` 对接原答案，`outcome` 生成[主检验](news.json)。`support`、`census`、`reserve_stats`、`reference_stats`、`focus` 和 `gaps` 分别复核[初抽](readings.json)、[全部主组](census.json)、[额外反例与原生不足](reserve.json)、[指定摘录](reference.json)、[画线位置](focus.json)及[理想纠错](gaps.json)。`numbers`、`response`、`switchback` 对各自的干预单列结果。`exports` 供独立复算，`boundary` 使用其匿名分数检查[统一调界限有无解](boundary.json)，`dashboard` 生成离线页。最后 `receipts` 和 `integrity` 检查依赖和发布范围。

## 如何复算事后检查

正式成绩和每一项事后检查都有自己的判定范围。请保留它们的先后顺序。下面的模块用同样的前缀执行，已有记录上只使用 verify 或默认只读入口。不要在原始目录重新发起生成。

- `further` 冻结加查材料 W。`further_read` 分两次读遮盖身份的 J 和 W。另由 `further_model` 重新运行两种规模，使用主检验同样的 Qwen3.5 环境。复查时读取既有模型记录及控制题，不需要重新加载模型。`further_results` 要求两种模型及两轮读数均已锁定，才输出[匿名判决](followup.json)。`followup` 和 `review_limits` 复算新增、丢失、同判错误以及最少纠正数。两项预算的计算分别为原判决和所有分歧都能判对之后，不能相加。
- `reasons` 只在追加结果封存后才能打开解释回查。使用指定正文、原句、解释，此后单独封存回查意见。`argument_data` 发布[匿名分类](arguments.json)，复查原文、正文出现与引文坐标。`arguments` 用同一套假设标签重算两类末句冲突的计数范围。`reason_page` 另存只在本机查看的回查页面。
- `dependence_input` 只读取原始输入和拟合区标签，在查看正式结果后另做[固定的敏感性检查](DEPENDENCE_PLAN.md)。`dependence` 从[匿名分组](dependence.json)重算限制在同一配对、共享网页的区间和逐步排除的结果。图的边和原文只在本机复核，匿名文件保留组号。来源字段中 passages 对应的是两份输入文件的摘要。
- `manifest.json` 固定本次代码、测试及匿名报告的字节和 SHA-256。公开的主检验[凭据](receipts.json)只含原计划和主任务。补查与解释的摘要、开始和结束时间分别见各自的匿名文件。数据盘中另有运行期凭据、模型输入摘要及逐步锁定的意见。

## 两页主结果简报

数据盘的实验目录下，`output/pdf` 中有一份只含主检验与数字干预的简报。其生成程序只读取匿名统计。使用 Windows 微软雅黑和 Segoe UI 字体、ReportLab 4.4.9 及 pypdf 6.10.0，在单独的文档环境执行。可复查已生成文件，或把 verify 改为 create 并提供一个空目标路径。跨系统或字体版本改变时，同样的版面可能产生不同的文件摘要。这是可选展示，未加入模型环境的依赖。

```powershell
python -X utf8 -B -m repair_study.brief verify "$env:MINIFACT_HOME/experiments/repair_20261223/output/pdf/MiniFact_关键证据与漏检风险.pdf"
```

本机导出为 A4 两页，已逐页渲染检查，SHA-256 为 `da9598f2470f6c026968f108cde51f5fc9427c3e5c55613d34f13dbfead3cd68`。

## 网页测试和披露边界

使用 Node.js、Playwright 和本机 Chromium 内核浏览器，按需要设置 `NODE_PATH` 与 `MINIFACT_CHROME`。表单测试会在数据盘临时目录启动 Node，请在启动 Python 的同一终端设置这两个变量，确保临时脚本也能找到 Playwright 及浏览器。报告页直接打开，不使用服务器。下面的自动检查在离线模式打开匿名版与本机版，测试手机、平板及桌面宽度、选择和点击、切换时段与逐题对照。另用合成答案检查表单，不将合成答案作为人类结果。

```powershell
node --check repair_study/study.js
node repair_study/check_pages.cjs reports/repair_20261223/comparison.html "$env:MINIFACT_HOME/experiments/repair_20261223/inspection.html"
node --check repair_study/reason.js
node repair_study/check_reasons.cjs "$env:MINIFACT_HOME/experiments/repair_20261223/reason_review.html"
python -X utf8 -B -m repair_study.check_forms
```

项目目录仅含代码、测试、公开来源索引、匿名数据和报告。实验目录中 `inspection.html` 含真实主张、材料摘录及核读理由，`reason_review.html` 还包含作者解释和针对性复读。**这两页不要外发**。可用于独立核读的只有 `human` 下的两个空白压缩包。查阅研究页时，以同一时段和匿名题号在各页之间对应。年份、题型、领域等分组信息仍在匿名数据中，不能承诺无法通过原库重新识别。摘要、逐字扫描、离线测试与字段白名单只能检查相应范围。
