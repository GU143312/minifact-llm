# 复算与数据边界

2026-12-14 至 15 日，UTC+8。运行记录存 UTC。命令在仓库根目录执行。用 [离线报告](inspection.html) 看结果，或用[复算页](inspection.html#tool)输入自选数字，均不需要 Python、显卡、账户或网络。

## 仓库能复算到哪一步

使用 Python 3.11 与 NumPy 2.4.6。匿名逐题判决、关系码和程序接手记录足以重算主分母、变化方向、分组表和区间，并重建虚构测试题、计算器示例与整份网页。总校验还会核对[上一阶段](../qa_20261214/REPRODUCE.md)的清单。文件采用 UTF-8、LF。文件摘要只用于发现内容变化，不能给出外部时间证明或独立的人类判断。

```powershell
python -X utf8 -m evidence_study.bundle verify
python -X utf8 -m unittest discover -s tests -p "test_evidence_*.py" -v
```

[本轮清单](manifest.json)列出纳入的脚本、页面、协议、测试与数据。`bundle publish` 仅在整理结束后于本地新建一次清单，没有网络发布操作。测试命令的通配符还会运行早期审计、交付与选题的三个同名前缀测试文件，这三个旧文件未纳入本轮清单。原始新闻、私有抽样对照表、模型特征、人工回执与实际核对原文不放入仓库。仅凭匿名文件不能重新断言每条核读解释准确，不能复原上游整个检索过程或重跑神经网络。

| 想复核什么 | 单项命令，均在 `python -X utf8 -m evidence_study.` 之后接表中内容 |
|---|---|
| 原 1,094 条、366 条抽查、131 条补查、分数组合、一致意见 | `diagnosis public`，`default_review public`，`channels public`，`unanimity public` |
| 400 条数字新闻与额外 300 条反例、全量真例与反例各自的风险分母 | `news public`，`rates public` |
| 受控三联、适用范围、参照关系 | `contrast_run public`，`scope_test public`，`reference_examples verify` |
| 作者年表、三类提示和长度限制 | `series_run public`，`factorial public`，`joint public` |
| 新增材料和独立看材料 | `supplement public`，`preserve_report public`，`paired_reading public`，`basis public` |
| 缺项提示、核查对象、原检索池 | `gap_test public`，`target_score public`，`pool_score public`，`opportunity public` |
| 逐段删换、核验点交叉表、仅换索引 | `pieces public`，`triage public`，`index_run public` |
| 参照期回归和成对修订 | `bound_run public`，`revision_run public`，`caution_run public`，`notation_replay public` |
| 运行记录、重建并逐字对比页面 | `run_record public`，`inspection verify` |

可选浏览器回归需要 Node 和可加载的 Playwright，默认用 Playwright 已安装的 Chromium。也可用环境变量 `MINIFACT_BROWSER` 指定 Edge 的可执行文件。运行 `node evidence_study/check_page.js`。脚本在离线浏览器中打开本地文件，遍历 1,360、390 和 320 像素三种宽度。检查所有导航、表格、同一句的三次换证据、计算器编辑与网络请求。Node 可用时，单元测试还会把 917 组输入送给 Python 和网页，逐一比较判断、错误原因和分数的精确值。另检查 330 组公历年参照和 96 组数字格式输入。

## 本地实验如何核验

大型文件保存在 `MINIFACT_HOME` 下。本次使用 E 盘的 MiniFact-LLM-runtime。模型沿用[直接阅读阶段的测量包](../direct_20261214/REPRODUCE.md)，需要对应的权重、外部分类器、原样本、本地模型清单和固定环境。新增原始数据存放在 `datasets/evidence_20261214`。输入、逐条测量与材料核读保存在 `experiments/evidence_20261214`。其中 `quantities` 记录各批签名，`audit`、`default_read`、`reading`、`targets`、`opportunity` 和 `pool` 保存材料核验，`quick` 和 `review` 放复核包。对签名目录只执行复核，不覆盖已有记录。

- [QuanTemp 作者数据](https://github.com/factiverse/QuanTemp/tree/20b766c19e1049d99e0e9e196c50c0db2bc477e9/data/raw_data)和[论文](https://arxiv.org/abs/2403.17169)。本地非商业研究按来源许可使用。[分组协议](../../docs/EVIDENCE_NUMBERS_DATA.md)列出排重、留出、题型配平及错位修正。新 700 条不包含之前的 200 条原测试。另 547 条储备未用于本次推理或选择。
- [TSVer v2](https://github.com/marekstrong/TSVer/tree/88bcb31fdc81be45971a447c4bd6cfeb19de1440)和[论文](https://aclanthology.org/2025.emnlp-main.1519/)。Marek Strong、Andreas Vlachos。对原数据的筛选、整理和表格改编沿用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。仅供评价。真实年表和作者改写题使用不同的材料选择条件。
- [VitaminC 固定版本](https://huggingface.co/datasets/tals/vitaminc/tree/be6febb761b0b2807687e61e0b5282e459df2fa0)和[论文](https://aclanthology.org/2021.naacl-main.52/)。Schuster、Fisch、Barzilay。百科文本按原页许可，其他适用材料见[上游许可](https://huggingface.co/datasets/tals/vitaminc/blob/be6febb761b0b2807687e61e0b5282e459df2fa0/LICENSE)。首批使用较晚新闻阶段保存的 test.jsonl。补充检查的 dev.jsonl 保存在新数据目录的 `vitaminc` 子目录，SHA-256 为 `544934677f5d133873e6d38f4557f8966f4efa5d3d70874ffe6913f2091b86b5`。补充检查在首批开分后登记，排除了此前 856 个页面与修订号。仅提供去原文配对诊断。

在有旧数据快照和本轮记录的机器上，可以执行以下顺序进行复核。首次取回固定版本的两个新源用 `sources download`，需要网络和 sources.py 指定的依赖，核验 SHA-256 后才写入。该命令不包含旧实验及其私有输入。

```powershell
python -X utf8 -m evidence_study.sources verify
python -X utf8 -m evidence_study.numeric_data verify
python -X utf8 -m evidence_study.audit verify
python -X utf8 -m evidence_study.audit review
python -X utf8 -m evidence_study.diagnosis replay
python -X utf8 -m evidence_study.news verify
python -X utf8 -m evidence_study.reading verify
python -X utf8 -m evidence_study.piece_data verify
python -X utf8 -m evidence_study.targets verify
python -X utf8 -m evidence_study.pool verify
python -X utf8 -m evidence_study.short_kit verify
python -X utf8 -m evidence_study.run_record verify
```

对上表中的 `default_review`、`contrast_run`、`series_run`、`factorial`、`joint`、`scope_test`、`supplement`、`preserve_report`、`paired_reading`、`basis`、`channels`、`unanimity`、`gap_test`、`target_score`、`opportunity`、`pool_score`、`pieces`、`bound_run`、`revision_run`、`caution_run`、`index_run` 和 `notation_replay`，把 `public` 换成 `verify` 可从本机保存的原始记录重新核实。模型测量按行封存后，复核时读取并校验已有数据，不再次调用模型。已开启答案的题目此后仅作回归。

## 运行顺序及统计单位

[运行摘要](runs.json)保留每个输入清单、三路测量、模型判决和开分的时间及摘要，另有开发选择与核读的先后检查。运行器只接收 `id`、`text`、`context` 和 `evidence`。对照位置、标签和人工评语分开保存。在每一批独立绑定输入后依次测 D、文本推断和两种 4B 顺序，重建 D 与 C，再生成实验判决。各批的分组、拟合与计分读取各自的参考文件，标签字段不传入模型。各批的开发/回归边界见相应协议。

| 批次 | 新测输入 | 分母为何不同 |
|---|---:|---|
| development | 1,058 | 796 拟合、262 选择 |
| news | 700 | 400 主组、300 额外反例 |
| contrast | 720 | 120 组三联题，每份材料有两种输入 |
| series | 294 | 280 条原主张和 14 个额外提示输入 |
| checks | 1,537 | 同题不同提示，相同输入去重 |
| supplement | 1,664 | 新增句子和遮挡，复用原输入 |
| pieces | 1,954 | 766 条已读新闻上的留空、错配、删段和保留 |
| transformed | 300 | 来自真实年表任务的作者改写题 |
| revisions | 1,112 | 556 条主张各有两份百科材料 |
| indices | 3,452 | 700 条旧题上的检索索引对照，重复输入复用 |
| caution | 1,342 | 另 671 对百科修订，验收抑制误拦的附加规则 |

合计 **14,133 个测量输入**。不代表新闻条数，也不能将同题视作多份独立观测。每路另有三条定点校验输入，不计入表格。时间字段累计的是已记录条目的推理时间，不含全部进程启动、校验、等待和中断时间。运行环境为 RTX 4060 Laptop 8 GB、Python 3.11.9、PyTorch 2.10.0+cu128、NumPy 2.4.6。没有更新语言模型参数。

- D 使用 Qwen/Qwen2.5-3B-Instruct 的 `aa8e72537993ba99e69dfaafa59ed015b17504d1`，BF16，SDPA MATH，贪心生成，种子 42，单束，上限 256 个新增词元。
- C 的两种阅读顺序使用 Qwen/Qwen3.5-4B 的 `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`，BF16，读取首词分数与隐藏向量。文本推断使用 MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli 的 `b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7`，FP32。超过 512 词元的推断对不作静默截断。D 与推断环境为 Transformers 4.57.6，4B 使用隔离的 5.27.1。
- C 复用固定的外部线性分类器，得分在回退范围时沿用 D。M、L、A、V 等只按[登记方案](../../docs/EVIDENCE_NEWS_DESIGN.md)在新开发数据上拟合外部参数。分类分数未经概率校准。

## 已知运行问题

1. [补充句的长度检查](SUPPLEMENT.md)首次汇总时两个参数传反。保留已签名的源文件和全部原预测，另用 `preserve_report` 调用相同计分函数。复核使用该入口。没有因报告错误重新选模型。
2. [删换材料](PIECES.md)的 4B 进程中断后，使用已有 1,487 条记录恢复，复测开头两条校验输入并逐条匹配。最终按 1,954 个输入完整复算。自动化结果和单个 Agent 的解释不等于双人核查。

## 复核包

先看[短包设计](../../docs/EVIDENCE_SHORT_REVIEW.md)了解研究限制。**参与人只拿自己的包**。如果要保持未接触答案的状态，请等交回后再阅读研究报告。分别解压后用浏览器打开 `index.html`，可分组保存。回执交回时运行下面的校验，短包和长包按各自题号清点，只在共同完成的题上统计，不自动裁决分歧。

```powershell
python -X utf8 -m evidence_study.short_kit check --files A.json B.json
python -X utf8 -m evidence_study.forms check --files long_A.json long_B.json
```

没有收回本轮两份材料前，报告不提供人类一致率。本轮没有给复核者预填，接触史仍以两人实际填写为准。
