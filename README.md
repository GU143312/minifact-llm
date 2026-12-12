# MiniFact-LLM

**面向小型开源语言模型的细粒度事实核验系统与受控实证评估。**

MiniFact 研究一个具体问题：**在给定相同证据的条件下，将新闻主张分解为独立事实并加入核验反馈，何时能够改善判断，何时会因信息丢失或执行失败而降低可靠性？** 项目通过可追溯的原文引用、分项语义评估和受控对照，分析错误发生在哪一步，以及额外计算是否带来收益。

当前工作定位为研究型工程与实证评估。目标是获得有证据支持的效果边界和失败机制解释；尚未建立新算法的有效性，也不预设双角色流程优于直接判断。

[阶段回顾与实验索引](reports/research_archive_20261212/README.md) · [下一阶段六周计划](docs/MECHANISM_AND_VALIDATION_PLAN.md) · [正式评估协议](docs/NEXT_EVALUATION.md)

**当前结论（2026-12-12）**　在 200 条给定相同证据的新闻中，直接判断答对 144 条，双角色流程答对 118 条。双角色比直接判断多识别 15 条错误主张，同时少判对 41 条正确主张。保留直接判断作为比较基线。后续重点是分清哪些失分来自改写、证据不足或判定倾向。

## 要解决的问题与研究目标

一条新闻主张可能同时包含多个事实，以及否定、时间、数量、归因等限定。只给整条文本一个真假标签，难以判断错误来自事实遗漏、限定丢失、证据判断，还是输出格式失败。分解与反馈可能帮助核验，也可能引入新的错误。

这里的“独立主张”指可单独核验的一个命题；“原文引用”是承载它的文本片段。两者不能混同：一段逐字引用可能包含多个命题，也可能需要上下文补足主语或指代。字符位置正确，只能证明引用来自哪里，不能证明它完整、独立或符合现实。

| 研究问题 | 要区分的现象 | 需要的证据 |
|---|---|---|
| RQ1：主张分解能否保留核验所需的信息？ | 事实漏提、多个命题未拆开、主语或指代不清，以及否定、时间、数量等限定丢失 | 分别衡量事实召回、原子性、忠实性、限定保留和位置；结合逐例语义核对 |
| RQ2：核验反馈在什么条件下有效？ | 是否发现真实问题、是否触发修订，以及修订是否改善最终判断 | 相同模型和证据下比较直接判断、单轮流程与允许反馈修订的流程；记录触发、修订、误报、漏报和成本 |
| RQ3：模型分数能否帮助识别不可靠判断？ | 高生成概率是否对应更少错误，以及弃答是否改善风险与覆盖的取舍 | 分析判决 token 分数、正确/错误区分能力和选择性预测；阈值只在开发集选择 |

预期研究产出是可审计的数据与实验记录、对不同错误环节的解释，以及适用条件明确的方法比较。系统实现、字符到 token 对齐和运行审计为这些问题提供支持。

## 方法与评估设计

2026-11-29 的 A–F 新闻实验使用 `Qwen/Qwen2.5-3B-Instruct`，固定 revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`、FP16/eager、greedy 和 seed 42。抽取、反馈和判决的生成上限分别为 256、64 和 16 token。抽取与验证角色使用同一个模型的不同提示，并非两个独立训练的模型。2026-12-02 的关系定位与数值实现实验另用 BF16，记录单列，不与旧精度成绩混合。

实验设置如下：

- **数据：**200 条历史 AVeriTeC 新闻相关短主张，100 Supported / 100 Refuted；其中 60 条用于细粒度语义参考。另有 30 条虚构边界用例，覆盖重复引文、共享主语、指代、否定、时间及数量与因果范围，其成绩不合并进新闻准确率。
- **对照：**A 为冻结候选阈值，B 为仅原文直接判断，C 增加背景信息，D 增加固定参考 QA，E 为抽取、核验及单轮反馈检查，F 在有效反馈触发时最多运行两轮。D/E/F 获得相同参考证据，B—F 共用最终判决提示。
- **主比较：**预先指定 F−D，并报告配对置信区间。调用次数、token 和耗时另计；这些对照尚不能单独隔离每个组件或额外计算的因果贡献。
- **人工参考：**实际流程为 Agent 预填、两人分别逐条核对修改、Agent 统一分歧后双人确认。60 条参考含 81 个事实、154 项限定；这是辅助标注，不是从零独立盲标。参考答案确认与模型输出的逐条语义对齐是两个步骤。
- **可追溯性：**冻结代码、数据、提示和模型配置；保留原始输出、拒绝项、弃答及失败记录。原文位置使用零基、右端不含的 Python 字符区间，检查 `source[start_idx:end_idx] == claim`。

模型目前不进行联网检索或微调。给定 QA 条件衡量的是利用已有证据的能力；原文切片校验衡量的是引用一致性，两者都不能直接当作端到端现实事实查证能力。

完整定义、命令和冻结约束见 [评估协议](docs/NEXT_EVALUATION.md)，数据来源与筛选见 [200 条数据说明](data/next_eval_v2/README.md)，字符到 token 映射见 [对齐说明](docs/TOKEN_ALIGNMENT.md)。

## 指标与验收原则

**事实是否提全、限定是否保留、位置是否正确分别统计，不合成一个总通过率。**

| 层面 | 分别报告的指标 |
|---|---|
| 整条核验 | 准确率、严格漏报、含弃答未检出、误报、弃答与有效裁决覆盖 |
| 主张语义 | 事实召回、原子性、忠实性、已覆盖事实的限定保留，以及将漏提计入的端到端限定保留 |
| 引用与执行 | 接受引用的精确匹配、拒绝与歧义、解析失败、无可用主张、反馈触发与实际修订 |
| 分数与成本 | 判决分数的区分能力、覆盖与风险的关系、调用次数、token、耗时和显存 |

弃答和无效裁决保留在准确率分母中。已接受引用的精确匹配率必须连同拒绝和解析失败一起阅读。log-probability 反映特定提示下输出的模型分数，不是真假概率；生成判决分数、候选 teacher-forced 分数和早期抽取 JSON 的平均分数也不混用。

**研究交付完成与方法升级是两项验收。** 完成全部记录、语义对齐、同版本边界评估与审计，可以形成完整的研究交付，即使结果没有收益。升级默认方法仍须满足冻结协议中的准确率、风险、语义和位置门槛，不因负面结果降低标准。

## 已有证据：200 条正式新闻实验

以下为 **2026-11-29 已完成并审计的冻结实验**，不是后续修复版本的成绩。完整六组结果见 [正式新闻报告](reports/NEXT_EVALUATION_NEWS_RESULTS.md)。

| 方法 | 正确数 / 200 | 准确率 | 严格漏报 | 含弃答未检出 | 误报 |
|---|---:|---:|---:|---:|---:|
| D：固定 QA 直接判断 | 144 | 72.0% | 12% | 31% | 13% |
| E：抽取、核验及单轮反馈检查 | 118 | 59.0% | 2% | 16% | 25% |
| F：有效反馈时最多两轮 | 118 | 59.0% | 2% | 16% | 25% |

严格漏报和含弃答未检出的分母为 100 条 Refuted，误报的分母为 100 条 Supported。主比较 F−D 为 **−13 个百分点**，按类别分层的配对 bootstrap 95% 区间为 **[−19.5, −6.5]** 个百分点。

当前证据支持的结论是：**在这批样本、固定模型与证据条件下，当前双角色实现降低了整体准确率；错误检出增加，同时误报与弃答也增加。** 它不能证明所有主张分解或多角色方法无效。

执行记录还显示：

- E/F 每组有 44 条样本没有可用主张；每组接受的 210 条引用全部精确匹配原文。位置合格并未消除抽取失败。
- E/F 每组 200 次反馈全部为 `NO_ISSUE`，F 没有实际第二轮修订。因此本轮没有验证“有效修订后能否改善结果”。
- 60 条参考答案已确认，E/F 共 120 行模型预测的人工语义对齐仍待完成，原人工语义成绩保持缺失。2026-11-30 已另交付 Agent 评审，并完成同版本边界补跑与整合；新结果单独存档，没有修改这份历史冻结报告。

这些现象提示了格式失败和反馈失效等瓶颈，但还不能量化它们各自造成多少准确率损失。当前完整评估交付尚未验收，也未通过默认方法升级门槛。

## 这批实验改变了哪些判断

对 200 条逐题结果重新配对，双角色流程改对了 18 条，也把 44 条原本正确的判断改错。其中 35 条已经有至少一条通过程序检查的主张。整批新闻中也恰好有 44 条没有可用主张，这两组只重合 9 条。单看抽取失败数无法解释准确率差异。详见[逐题交叉统计与复算方法](reports/research_archive_20261212/README.md)。

| 诊断 | 观察结果 | 研究决定 |
|---|---|---|
| [评价依据核对](reports/grounded_validation_20261202/REFERENCE_STATUS.md) | 现实真伪标签与给定证据的充分性可能不同 | 分开报告整条新闻、证据关系与抽取语义 |
| [120 条复核验证](reports/layer_study_20261201/REPORT.md)与[关系卡修复](reports/relation_v2_20261201/REPORT.md) | 引用复核与直接判断同为 87/120。后续关系卡开发实验多对 4 条，但误报由 9 增至 22 条 | 未达到升级条件，另查实际触发与修订 |
| [数值计算与迁移](reports/grounded_validation_20261202/REPORT.md) | 合成新样例上，计算加回退 29/36，简短提示 24/36。规则在 200 条新闻中接管 0 条 | 限定计算范围，另报覆盖与拒绝 |
| [统一运行后的 3B、7B 比较](reports/math_task_comparison_20261203/REPORT.md) | 修复 7B 数字抄写故障后，语义指标未显示稳定优势 | 保留 3B 作为基线，未微调 |
| [抽取复验](reports/bounded_validation_20261204/CONCLUSION.md) | 6 条合成样例的原句与证据中，有效包从 10/12 增至 12/12，完整忠实事实从 6/9 降至 2/9 | [原文复核工具](docs/SOURCE_SPAN_REVIEW.md)保留完整原句和回答，改写仅供对照 |

历史新闻主实验使用 FP16。后续合成与运行诊断另有 BF16、SDPA MATH 配置。样本、精度和判据不同的结果只在各自实验内比较。[阶段索引](reports/research_archive_20261212/README.md)保留每轮的原始协议、报告与失败记录。

## 下一阶段

[六周研究计划](docs/MECHANISM_AND_VALIDATION_PLAN.md)覆盖历史差异诊断、人工参考与预测对齐、四种输入的配对实验、反馈与判决分数分析、独立新闻确认和完整研究交付。最终验证最多引入一个开发筛选合格的自动候选。若没有合格方案，记录停止原因与负结果，保留直接判断。

## 阅读与复现入口

| 用途 | 入口 |
|---|---|
| 全 120 条证据审计、33 条错误与下一轮协议 | [审计报告](reports/evidence_audit_20261201/REPORT.md)、[错误清单](reports/evidence_audit_20261201/ERRORS.md)、[下一轮协议](docs/RELATION_CHECK_NEXT_PROTOCOL.md) |
| 分层诊断、120 条验证、稳定收益与路线决定 | [本轮交付](reports/layer_study_20261201/REPORT.md)、[协议](docs/LAYER_STUDY_PROTOCOL.md)、[复现说明](docs/LAYER_STUDY_RUNBOOK.md) |
| 研究设计、指标和完整验收门槛 | [评估协议](docs/NEXT_EVALUATION.md) |
| 两轮开发调整、完整复核和停止结果 | [两轮交付](reports/pipeline_adjustments_20261130/REPORT.md)、[运行说明](docs/PIPELINE_ADJUSTMENTS_RUNBOOK.md) |
| 四条件证据复核诊断、引用质量与下一步 | [148 次诊断结果](reports/review_diagnostic_run_20261130/REPORT.md)、[执行说明](docs/REVIEW_DIAGNOSTIC_EXECUTION.md) |
| 固定模型流程修复、AI 语义结果和停止规则 | [2026-11-30 交付](reports/pipeline_repair_20261130/REPORT.md)、[复现说明](docs/PIPELINE_REPAIR_RUNBOOK.md) |
| 数据、来源、筛选和空白人工模板 | [正式数据说明](data/next_eval_v2/README.md) |
| 结果、失败现象、区间和公开范围 | [正式新闻报告](reports/NEXT_EVALUATION_NEWS_RESULTS.md) |
| 人工语义参考的填写工具 | [A/B 标注网页说明](docs/ANNOTATION_WEB.md) |
| 开发与边界诊断 | [32 条开发报告](reports/next_eval_dev_report_20261122/REPORT.md)、[30 条边界报告](reports/next_eval_boundary_v2_report_20261122/REPORT.md) |
| 实现和历史进度 | [评估实现记录](reports/NEXT_EVALUATION_IMPLEMENTATION.md)、[状态记录](reports/STATUS.md) |

只复算已公开的配对结果和归档摘要时，无需权重。

```bash
python -m pip install -r requirements-data.txt
python scripts/verify_research_archive.py
```

模型运行环境使用 Python 3.11+ 和 CUDA GPU；在独立环境中安装固定依赖。以下 Windows 示例将环境和大型模型缓存放在 E 盘，可按实际磁盘调整路径：

```powershell
python -m venv E:\MiniFact-LLM-runtime\.venv
E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe -m pip install -r requirements.txt
E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe -m pip install -r requirements-data.txt
E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe -m pip install -r requirements-analysis.txt
E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe -m pip install -r requirements-source-isolation.txt
$env:MINIFACT_MODEL_CACHE = 'E:\MiniFact-LLM-runtime\hf-cache'
```

正式评估的检查、冻结、运行、审计和汇总命令见评估协议。**公开人工文件有意保留为空白模板，不能直接用它们重建本次私人确认副本的正式 freeze。** 公共指标包含逐条标签账本，可复算分类指标；完整 token 轨迹和私人确认记录留在本地，公开材料不足以完整重放私人 freeze 的审计。

已有上述环境时，可不加载模型，从公开指标重新生成图表；输出目录须尚不存在：

```powershell
E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe scripts/next_eval.py report --metrics reports/next_eval_news_20261129.metrics.json --output outputs/news_report_rebuilt
```

## 前期准备与历史实验

本地 PyTorch 验证、模型部署及 Windows/Colab 一致性比较用于建立可复现的实验基础，属于前期准备。各阶段的数据、输入条件和指标口径不同，下表保留追溯入口；其准确率不能拼成一条连续提升曲线。

| 阶段 | 用途与记录 |
|---|---|
| 本地 / Colab 的 15 句合成回归 | 核对同代码、提示、revision、精度及生成设置下的行为；见 [受控比较报告](reports/CONTROLLED_COMPARISON.md)、[notebook](notebooks/controlled_comparison.ipynb)和[合成用例](data/README.md)。不据此推断真实新闻泛化 |
| 最初 60 条 Refuted 数据与抽取 | 建立标准化数据、原文引用及字符到 token 映射；见 [初始数据](data/phase1/README.md)和[进度记录](reports/PHASE1_PROGRESS.md)。全错误样本不能估计误报 |
| Phase 2 与 110 条比较 | 建立有界双角色流程，再加入 Supported 对照；见 [Phase 2](docs/PHASE2.md)及 [110 条结果](reports/PHASE3_WEEK6_RESULTS.md) |
| 32 条开发 / 80 条留出评估 | 比较抽取提示和开发集拟合阈值；见 [准确率改进报告](reports/ACCURACY_RESULTS.md)。提供参考 QA 的条件单独解释 |

前期环境比较仍可通过 `minifact.py`、`evaluate.py` 和 `compare.py` 复现；旧 Colab 配置差异保存在 `reports/legacy_configuration_audit.json`。这些记录不替代当前研究的正式评估。

## 范围与使用限制

仓库的 `main` 分支要求通过 PR 和 `unit-tests` 检查后合入，并禁止强制推送与删除。保护规则、CI 检查范围及贡献流程见 [仓库配置说明](docs/REPOSITORY_SETTINGS.md)。

当前样本来自历史公开基准，整条真假标签继承上游，没有重新核查当代事实。平衡类别、小规模样本和单一模型限制了结论的推广范围；去重不能排除模型预训练污染。人工辅助标注的共享偏差也需要保留在结果解释中。

仓库仅公开项目相关的代码、方法、数据说明和筛选后的实验记录。共享计划文档、私人标注与确认文件、个人安排、模型权重和缓存不公开。派生数据遵循 AVeriTeC 的 CC BY-NC 4.0 条件，见 [数据许可说明](data/improvement/NOTICE.md)；模型使用条件见 [Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)。
