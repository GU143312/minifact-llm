# 复核与运行说明

## 复算匿名结果

在含有本阶段文件的 MiniFact 仓库根目录运行。只核对[匿名输出](comparison.html)及相关数字时，先使用 Python 3.11.9 和 NumPy 2.4.6。第一条命令不载入项目推理模块，无需网页、GPU 或 E 盘目录。

```powershell
python -I -X utf8 -B record_study/crosscheck.py
python -X utf8 -B -m record_study.verify
python -X utf8 -B -m unittest discover -s tests -p test_record_study.py
node --check record_study/screen.js
node --check record_study/review.js
```

- [校验入口](../../record_study/verify.py)默认执行 8 项，先核对文件、链接和总报告三张表中 76 个结果单元格，再用独立实现重算，均不需要原文。可以用 `--private --list` 查看本机复核次序。有完整实验目录及相同环境时使用 `python -X utf8 -B -m record_study.verify --private` 从模型文件到网页重做一致性检查，共 141 项，包含前述 8 项。它不再生成模型预测，不下载文件，也不评价核读意见正确与否。
- [独立复算](../../record_study/crosscheck.py)从零重建开发选择、两组主结果的全部混淆计数、同题重抽、风险上界、抽查的证据方向和数字改写的预期。置信区间按行序和随机数发生器复现。保留原始行序、配对编号和数值精度。代码不以提前给出的合计数代替逐条计算。
- [整句复算](../../record_study/scope_check.py)独立使用题目编号的集合交集复算两组全部交叉表，并核对首轮抽查、主检验及本次材料意见的对应。可单独运行 `python -X utf8 -B -m record_study.scope_check`。
- [补查复算](../../record_study/lift_check.py)从原两段、实际触发和扩大结果重组按需策略，核对新增、丢失、改判、复读、时间假设、遮盖与知晓答案后任选材料的统计。可单独运行 `python -X utf8 -B -m record_study.lift_check`。
- [合读复算](../../record_study/pool_check.py)从三次单份意见找回缺口，核对混入的对照、合读及补长保留和丢失的题、数字标记、时间假设及逐题任选的乐观计数。可单独运行 `python -X utf8 -B -m record_study.pool_check`。原文是否覆盖全部引文坐标只能在本机另查。
- [暂停判假](../../record_study/pause.py)只读匿名输出，复算将部分反驳改为不足后的风险。首次导出用 `pause create`。用 `python -X utf8 -B -m record_study.pause verify` 核对表格，另用 [pause_check](../../record_study/pause_check.py) 按题号直接重组判决，复算两批及其共用的 256 种选择。遵循[事后方案](PAUSE_PLAN.md)。
- [解释末句检查](../../record_study/ending_check.py)按匿名题号复算定向样本及结尾的分组计数，在两批主组分别穷举 32 和 8 种共同读法，核对逐题极值相加的结果。单独执行 `python -X utf8 -B -m record_study.ending_check`。全库、拟合和开发仅能查计数恒等式，原始匹配须在本机复算。
- [测试](../../tests/test_record_study.py)使用合成夹具。涉及项目依赖，沿用仓库测试环境。整个仓库运行 `python -X utf8 -B -m unittest discover -s tests` 时，MINIFACT_TEST_TOKENIZER 指向下表中 Qwen2.5-3B-Instruct 的本机分词器快照目录。无法靠本组单元测试确认原始来源裁决正确，或者核读者没有误解某句话。
- [匿名版](comparison.html)和本机逐题版共用 HTML 生成器、判决与交互逻辑。本机版另含有来源的文本和逐题理由，不放在项目报告目录。实际浏览器检查使用已安装的 Playwright 和 Chrome，两个路径参数依次传给 [screen.test.cjs](../../record_study/screen.test.cjs)。可用 MINIFACT_CHROME 指定浏览器可执行文件。

## 复读本机数据

计算和中间文件使用 MINIFACT_HOME 下的 experiments/record_20261222。完整重跑还需要保留上一阶段的受控环境、旧读数器所用的 Qwen 权重、相关登记及脚本。两套 Transformers 环境不能混装。环境变量用于本地进程，不必修改系统配置。

| 组件 | 本次设定 |
| --- | --- |
| 运行环境 | Python 3.11.9，PyTorch 2.10.0+cu128，NumPy 2.4.6，CUDA，RTX 4060 Laptop 8 GB |
| 基线 D | Qwen/Qwen2.5-3B-Instruct，aa8e72537993ba99e69dfaafa59ed015b17504d1，BF16，SDPA 数学实现，贪心，最多 256 个新词元 |
| 第二阅读器 | Qwen/Qwen3.5-4B，851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a，BF16，每个提示单独取首位置读数 |
| 主环境 | Transformers 4.57.6，tokenizers 0.22.2，accelerate 1.15.0，safetensors 0.8.0 |
| 仅 reader 的 newer 操作 | Transformers 5.27.1，tokenizers 0.23.3，accelerate 1.15.0，huggingface_hub 2.7.0 |
| 相关性与推断 | [权重清单](../../record_study/models.json)，分别用 FP16 和 FP32，不执行下载仓库中的自定义代码 |
| 检索 | 实验目录 packages 下安装 DuckDB 1.4.4 和 pyahocorasick 2.2.0。原始正文及引文坐标按 Python Unicode 字符计。 |

本地材料先行。只在缺少公开来源时使用主动下载命令。模型环境默认设置 HF_HUB_OFFLINE=1。以下简写均接在 `python -X utf8 -B -m record_study.` 后面，例如 `cohort verify` 表示 `python -X utf8 -B -m record_study.cohort verify`。下列为各阶段先后依赖。历史数据丢失时，重新下载到的官网版本可能已变更。不要把不同版本的材料认作本次的完整复现。

1. `models` 复核已经存在的文件。`models --download` 主动取得缺少的公开语料与两个编码器，`--mirror` 选择公共镜像。按 [固定版本](SAMPLING.md)和摘要核验。`archive restore` 按[官网文件清单](official_files.json)获取缺失文件，新版本摘要不符即停止。初次登记用 `archive create`。网站会限流，不能保证历史 CSV 永远可下载。
2. `cohort create`、`postings build`、`search create`、`passages create`。每项均有 verify 操作。前者固定抽样清单，后面三项不依赖样本标签。另有 `ons_set freeze`、`ons_set create`、`ons_extend freeze`、`ons_extend create`。早期迁移检验在数字主检验后追加，见[扩展登记](ONS_TRANSFER.md)。在本地只读核验使用 `archive verify`、`ons_set verify`、`ons_extend verify`。
3. 开发先做 fit、cal 两组。每个组名 n 运行 `inputs n create`。对 empty_n 做下文 4B 和特征两项。再依次做 `pairs n bge run`、`select n create`、`pairs n xnli run`、`reader n newer` 及 `signals n create`。empty_n 表示在组名之前加 empty_。已运行的读数只用 `reader n verify` 和 `signals n verify`，不能将创建设定的命令用于清除或覆盖旧结果。
4. `heads statement create`、`heads materials create` 对应空材料及两段材料下的监督分类器。`transfer train` 训练多语言模型副本，`transfer reload` 重新读入增量参数。只对未参与训练的组运行 `local_baseline n run` 和 `joint n run`。前者为原版 3B，后者保留相同词元序列在训练前与训练后的分类分数。单个操作以 verify 复核相应产物，transfer verify 还会复查数据来源及训练步数。
5. `decision choose create` 锁定开发选择，`decision cal create` 复算开发结果。其后才能单独运行 recent 与 earlier，沿用第 3 步的每组流程、原 3B 和联合推断器，再运行 `decision n create`，两边都完成后运行 `decision both create`。对接标签的函数必须先核验两次保存记录。开发学习量诊断运行 `profile curves create` 和 `development create`。在主方案已固定、两批无标签选段均已生成时，另做 `shortcut create` 和 `stopping freeze` 以固定两项补充诊断。见[单边输入](SHORTCUTS.md)和[不足分上限](STOPPING.md)。
6. 每个时间组的扩大检索使用 `focus n create`、`focus n score`、`focus n pick`，分别按 verify 和 check 复核窗口及模型评分。无标签窗口可以先准备。`supplement n create` 只在两批判决保存后取得作者原文，生成 contrast_n。contrast_n、ons、atoms 和 ablation 都使用新的输入组名 p。运行 `signals p bge`、`signals p xnli` 计算两段各自的分类分，以 check_bge、check_xnli 核验。然后依次用 p 执行联合推断器、3B、4B、特征和 decision 的操作，均不再训练。
7. 复读需有本次 Agent 的原始核读内容。用 `audit prompts create` 列题。可运行 `review_kit create` 生成[两份空白卷](REVIEW.md)。先写待查对象和必要事实，使用 `fact_list create` 把清单和输入内容对齐并登记，用 `fact_list guide` 登记[具体核读标准](READING_GUIDE.md)。等两批扩展结果准备完毕，运行 `audit pages create` 打乱并展示材料。逐题记录每项判断、原文引处和理由，`audit lock create` 后才能 `audit cut create` 遮除关键句，最后独立于模型输出重读余下材料并 `audit done create`。复算可依次对 prompts、pages、lock、cut、done 用 verify。没有原始判断时不可用模型预测回填。匿名材料无法证明对每一句正文的理解都正确。
8. 题面已经生成后，可以独立执行 `extract run` 与 `extract verify`。提取只读原句。待复读清单已有记录，用 `atoms inputs create` 组题。在第 7 步撤句复读保存后，再对齐提议与事实并保存 `atoms notes create`。原始核读、引文、理由和逐条语义对齐文件只在本机。提取确认和出处核读的顺序见[关键事实](CLAIMS.md)。
9. 在已知首次抽查和主结果汇总之后，用 `whole plan create` 生成[追加的全量核读](WHOLE_DESIGN.md)盲读队列。逐题意见及引处写满后用 `whole lock create` 封存，运行 `scope create` 对接预测与来源。每项将 create 改成 verify 可以复查原有文件。原始逐字引处不能从匿名输出重建。没有原始笔记时，只校验导出的逐题方向与汇总。
10. 在全量原两段意见固定后，用 `recheck plan create` 按[补查登记](RECHECK_PLAN.md)打乱改变后的材料及同材料重读对照。原文判向、简短理由和逐字引处逐条记录。用 `recheck lock create` 封存，不能据此改变任何原先的意见。两步均有 verify。待两批诊断预测及匿名主结果导出后，用 `lift create` 对接并核查。
11. 看到逐份补查的统计后，用 `pool plan create` 按[合读登记](POOL_PLAN.md)生成两批缺口题及对照，记录混读意见，用 `pool lock create` 封存，再用 `pool_stats create` 对照全文字符和前序的只读结果。可分别改成 verify。先前的 `receipts` 只记到逐份补查。本次的上游导出、方案、封存时间另见 [pool_stats.json](pool_stats.json)。
12. [题库检查](EXPLANATION.md)为后续诊断。在 [69 题的约定](EXPLANATION_PLAN.md)下，按 `explain plan create`、`explain excerpt create`、`explain reason create` 依次固定题序、摘录单读意见和解释意见。需要本机留存的两轮原始记录。按[末句约定](ENDING_PLAN.md)执行 `ending create`，同时导出匿名计数和仅在本机实验目录保存的 label_review.html。这四项可逐项改为 verify 检查。不能将上游解释用于任何检索或推理。对照页的断网检查用 `node record_study/ending.test.cjs 路径`，路径指向本地生成的页面。
13. 本机汇总使用 `census verify`、`profile bounds verify`、`flat verify`、`evidence verify`、`stopping verify`、`probe verify`、`ons_metrics verify`、`atoms export verify`、`lift verify`、`receipts verify`、`tables verify`、第 11 步三项 verify、第 12 步四项 verify、`book verify`。从全新实验首次导出时将 verify 替换为 create。其后 `integrity scan` 检查匿名字段和本地链接，`integrity private` 扫描是否意外包含原句、较长材料和整段解释。这是完全匹配检测，不能保证发现所有片段。`integrity create` 仅在本地报告全部写完后生成 `manifest.json`，包含代码、测试、报告与页内数据。文本记录以 UTF-8 和 LF 保存，CSV 带 UTF-8 签名。检验以已有输出、原始资料和代码未改为前提。内容散列是本地一致性记录，不能替代外部预注册、人工复核或跨设备复现。

图形页只在浏览器内处理已经封装的数据，禁用网络请求和外部脚本。匿名版不包括新闻正文、网址、作者给出的真假解释、来源行号、提示词内容、私人核读理由或机器路径。题号只在单个时间组内有效。保留了分层分析需要的年份、领域及类别字段，因此不能承诺对掌握原始数据的人不可重新识别。

## 首次启动 3B 时的临时目录问题

开发区的原运行器已写输入登记，尚未读到第一条判决就停在初始化。旧环境会把 TMP、TEMP 以及 Python 临时目录指向较早实验的固定位置。单独检查导入路径，观察到加载依赖时会在该目录创建临时子目录，位置不在本轮可写区。Windows 上的临时目录实现还可能把权限错误重试为重名。本次没有取得卡住进程的栈，无法确定每一次重试的内部原因。

仅中断了本轮尚未形成任何判决的加载进程。新增[本机入口](../../record_study/local_baseline.py)，在该进程内将旧模块的临时目录根定位至当前实验目录。权重读取仍走原缓存，输入、模型、提示、精度、原始运行器和校验均不变。旧目录和原模块未改动。保留原输入登记，后续每组另记临时目录入口摘要。
