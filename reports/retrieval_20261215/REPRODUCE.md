# 怎样复算，以及哪些材料只能在本机核对

## 已有结果

直接打开[交互页](inspection.html)。页面为单个本地文件，除主动点击资料链接外不连接网络。中文核对问题是导读，模型没有读到中文解释。数字测试中的错误搭配是刻意构造的输入，请不要把对调后的一格当作真实报道。

在仓库根目录用 Python 3.11.9、NumPy 2.4.6 和项目已有依赖复算。`verify` 只用仓库内文件，无须本机的数据盘或 GPU。

```powershell
python -X utf8 -m retrieval_study.bundle verify
python -X utf8 -m unittest discover -s tests -p "test_retrieval_*.py" -v
```

另可选装 Node 和 Playwright，运行 `node tests/check_retrieval_reader.cjs`。默认使用 Playwright 的 Chromium。若只装了 Edge，可将 `EDGE_PATH` 设为其可执行文件路径。测试以禁用网络的浏览器检查图表数值、四个分母、数据筛选、题号直达、来源、数值组合和手机宽度。它不点击外部链接，不证明远程来源永远可以访问。

[清单](manifest.json)使用 UTF-8、LF、SHA-256。`bundle seal` 仅在本地首次写入本轮清单，不会创建远程发布。校验还会核对[上轮清单](../evidence_20261214/manifest.json)的摘要和原 700 条逐题结果。上轮全套表格可另用 `python -X utf8 -m evidence_study.bundle verify` 复算。[表格程序](../../retrieval_study/tables.py)从紧凑数据核对主报告、控制、配对与上限附页的 18 张结果表。[展示程序](../../retrieval_study/present.py)另逐字节核对补查附页和离线交互页。所有散列与时间都是本机记录，没有第三方时间戳或外部注册证明。

## 数字从哪里来

| 问题 | 输入 | 复算程序和输出 |
|---|---|---|
| 谁入选，作者语料中的材料还在吗 | [样本与筛选计数](cohort.json)、[逐题匿名代号](materials.json) | [覆盖](../../retrieval_study/coverage.py) → [coverage.json](coverage.json) |
| 候选变多会改变首句方向吗 | [前十条推断分](first_ten.json) | [前缀复算](../../retrieval_study/prefix.py) → [prefix.json](prefix.json) |
| 判决和风险能否复算 | [每包 D、C、分数、回退和超长记录](predictions.json) | [复原](../../retrieval_study/outcomes.py)、[统计](../../retrieval_study/metrics.py) → [主表和区间](metrics.json)、[选择上限](ranges.json) |
| 只调分界能否达到目标 | [已有分数](predictions.json)、[看过结果后的分析说明](../../docs/RETRIEVAL_SCORE_LIMITS.md) | [分界枚举](../../retrieval_study/score_limits.py) → [上限](score_limits.json)、[解释](LIMITS.md) |
| 同一推断器在选择和分类两处起什么作用 | [冻结权重的分组贡献](signal_terms.json) | [交换特征块](../../retrieval_study/signals.py) → [signals.json](signals.json) |
| 补查或遮掉数字会改判吗 | [首批](sources.json)、[其余](sources_remainder.json)、[补充判决](extensions.json) | [查证](../../retrieval_study/records.py) → [records.json](records.json)、[中文问题](questions.json) |
| 同一句加邻句或重复会改变输出吗 | 347 对原单句及[四种组合](extensions.json) | [交换次序](../../retrieval_study/crossed.py) → [crossed.json](crossed.json) |
| 单句投票与整句判据一致吗 | [逐题票数](materials.json)、[单句核读](pair_read.json) | [票数分层](references.json)、[单句复算](../../retrieval_study/pair_read.py) → [复读结果](pair_report.json) |
| 时间、口径、对象和数值能否配对 | [测试构造](key_pairs.json)、[判决](binding_cases.json) | [配对计分](../../retrieval_study/binding_score.py) → [binding.json](binding.json) |
| 输入和模型有无变化 | [运行与复测](execution.json)、[追加运行](extension_execution.json)、[构造题](binding_cases.json) | [运行记录](receipts.json)，含版本、摘要与 UTC 时序 |

`materials.json` 中的 `chosen` 每个字符代表一段实际给出的材料。数字新闻中 `o` 表示与原段相同，`.` 表示不同。气候主张中 `+` 表示对应原题且作者判为同向，`?` 表示对应原题但标为不足，`.` 表示未与原题配对。空串表示没有实际选到句子，由统一占位替代。`first` 顺序为支持、反驳、不足，来自单句推断器的未校准输出。`votes` 的两个数依次是同意作者标签的票数和有效票数。`ranks` 自 1 起算。`publisher` 和 `cluster` 是分组代号。原文、抓取内容、模型隐藏向量、核读理由、具体人员身份和复核原件不在这份交付中。代号可以在同一项目内联结，不保证无法从公开数据猜回个别题。

## 样本与检索过程

* **数字新闻 400 + 300。** 原样本来自 [QuanTemp 论文](https://arxiv.org/abs/2403.17169)及[发布代码](https://github.com/factiverse/QuanTemp/tree/20b766c19e1049d99e0e9e196c50c0db2bc477e9)。沿用[已测过的数字组](../../docs/EVIDENCE_NUMBERS_DATA.md)。[作者的语料下载目录](https://drive.google.com/drive/folders/1GYzSK0oU2MiaKbyBO3hE8kO4gdmxDjCv?usp=drive_link)中，英文库 426,740 条记录，unified 的 423,320 个键值全部在其中。以英文库为准。筛后留 387,247 段。原包 1,408 段中 1,381 段仍可精确匹配保留库。来源是作者汇集的检索材料，与从当日互联网独立取证有区别。
* **气候主张 392 + 160。** 取苏黎世大学发布的 [CLIMATE-FEVER r1](https://www.sustainablefinance.uzh.ch/en/research/climate-fever.html) [原文件](https://www.sustainablefinance.uzh.ch/dam/jcr:df02e448-baa1-4db8-921a-58507be4838e/climate-fever-dataset-r1.jsonl)，参见[论文](https://arxiv.org/abs/2012.00614)。原 1,535 条各有五句。排除最前 20 条展示样例、争议、相似或不合适的主张，留 567 支持、196 反驳、416 不足。按固定散列取 196、196 和 160。没有按模型错误、材料质量、是否命中同向句来选二分类分母。5,240 个不同的候选句最终保留 5,063 个，含未入选题的句子。原配对、标签和投票仅用于分析及明确标为对照的选句，不进入自动检索。
* **去重。** 全库只留 5–120 词、至多 750 字符的段落。剔除明显判词、链接类线索、特殊指令标志和与历史证据有十词连续重合的片段。气候组还排除既有数量组的主张及相关材料，采用[词集合近似规则](../../direct_study/overlap.py)。逐题过滤直抄、长片段复述或新实词过少的候选。这些规则不能保证事件、作者和模型预训练语料独立。
* **B、H、P。** BM25 的 k1 为 1.2，b 为 0.75。BGE 取 384 维单位向量，问题带检索前缀，精确内积。两路各取前 100，再逐题筛选，按 1/(60 + 排名) 相加，前 40 由 MiniLM 重排。P 只在 H 前 10 按两项局部分数较大者重排，不查看标签。三段包限 210 词和 1,260 字符，逐段加入，实词集合 Jaccard 达 0.65 就跳过。单句对照直接用入选的完整一句。M 先给原第一段，再补与旧段和已选段不近似的 H 段落。[检索代码](../../retrieval_study/search.py) · [推断重排](../../retrieval_study/rescore.py) · [组包](../../retrieval_study/packets.py)
* **诊断。** H1、P1 取各自首句。Q1 和 L1 只在上游分给该题且可用的原候选中按相关性和局部推断分选首句。R1、N1 从作者判定的同向和不足句各按固定散列选一条，E 为空材料提示。R1、N1 是有意使用答案信息的诊断，不能当作可部署方法。X 为带时间截点的外查摘记，Z 为仅遮去其中半角数字的版本。公开输出不能证明网页内容或单人核读判断本身无误。

## 模型与推理

[模型文件与检索权重校验值](../../retrieval_study/core.py)和[运行版本](receipts.json)为准。下列 revision 使用本机锁定记录。检索采用离线副本，核对文件摘要后加载，禁用远程代码。全部语言模型被冻结，既有外部岭回归头未重新拟合。没有按这些题移动分界。

| 组件 | revision | 实际输入 |
|---|---|---|
| [Qwen2.5-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) | `aa8e72537993ba99e69dfaafa59ed015b17504d1` | D 直接判决，BF16，数学 SDPA，贪心，最多 256 新 token，seed 42 |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` | 两种提示顺序，BF16，关闭思考，取首个标签位置的相对分与隐藏向量 |
| [DeBERTa-v3-large](https://huggingface.co/MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli) | `b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7` | 文本推断，先按段重排，另给 C 七项整包与逐段特征 |
| [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` | 语料和主张编码，FP32 |
| [MS MARCO MiniLM](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) | `233902d25c440f23af6f7d6e94d2946bac0bee0a` | 问题与片段配对重排，FP32 |

C 的读出分数小于或等于 −0.05 就判假，大于 0.20 就判真，中间沿用同包 D，包括弃答或无效。保守拦截只有在 P 首句反驳分至少为 0.8 且 P 三段的 D、C 都判假时才改判假。其余情况数字沿用 DO，气候沿用 DB。这个设计逐题不增加相对起始 D 的两种漏检，仍可能伤害真例。C 没有这种结构保证。

## 本机核验与运行顺序

本机先前的 `MINIFACT_HOME` 数据树中有原始文件、历史去重索引、模型和核读回执。新数据及权重在其 `datasets/retrieval_20261215` 下，输入、签名、核读、特征和逐次记录在 `experiments/retrieval_20261215` 下。大文件均保留在 E 盘。以下命令只在该完整快照上运行，先检索环境，后推理环境。`private` 从冻结向量、相关性分、推断日志和输入签名重建，不需要重新跑 GPU，也没有改写核读。

```powershell
python -X utf8 -m retrieval_study.bundle private
```

原始过程以[主设计](../../docs/RETRIEVAL_DESIGN.md)为准。下表记录生成步骤，不能在缺失原有快照时只靠几个命令重新产生同一份人工式核读。

| 时点 | 步骤 |
|---|---|
| 准备 | `prepare --create`。两组分别运行 `search`、`rescore --create`、`packets --create`，模块名后放 `quantity` 或 `climate`。每次只新建或核对文件，不覆盖签名。 |
| 核读及统计 | `blind` 核读 H 并封存。[首批](../../docs/RETRIEVAL_RECORDS.md)与[复读](../../docs/RETRIEVAL_CROSSCHECK.md)另登记。`audit --create` 汇总，`coverage --create` 统计。初轮 D 运行时补记[区间及分母](../../docs/RETRIEVAL_ANALYSIS.md)。 |
| 追加材料 | [剩余 23 条与遮盖](../../docs/RETRIEVAL_REMAINDER.md)、[句序和选择上限](../../docs/RETRIEVAL_MIX.md)、[特征交换](../../docs/RETRIEVAL_SIGNALS.md)、[数字配对](../../docs/RETRIEVAL_BINDING.md)均属补充机制检查。各自在相应输入或分析之前登记，部分在主推理进行时提出。所有登记时间见[UTC 摘要](receipts.json)。 |
| 单句复读 | [55 对一致票](../../docs/RETRIEVAL_PAIR_READ.md)在主组推理进行时追加，全部记录先于主组 4B 读数封存。`pair_read check` 对照输入和核读，`references audit` 从原文件实算逐句、整题和投票。N1 按有无明确票、是否过半的细分在看到原票数后增加，是描述性分析。 |
| 推理 | 两主组以 `judge quantity baseline`、`judge quantity NLI`、`forward quantity`、`judge quantity seal` 为例，气候组替换组名。`trace`、`remainder`、`mix` 直接接受 `baseline`、`NLI` 和 `seal`，其中 4B 同样使用 `forward 组名`。`binding` 不依赖检索库的运行环境，`binding newer` 在固定的 v5 环境执行。每组开头两个控制输入，末尾重复首个控制，检查输出一致性。 |
| 核对 | `replay inputs` 复算检索和材料，`outcomes` 复算主判决及首批，`supplement`、`signals --private`、`binding_score --private`、`receipts --private` 复算补充。`references verify` 和 `pair_read verify` 可单独复算表格中的投票分层和单句敏感性。`score_limits verify` 从现有分数复算阈值边界。公开表格与交互页可单独从已抽取的结果复算。 |

PyTorch 2.10.0+cu128，RTX 4060 Laptop，8 GB 显存。检索、D 和推断器使用 Transformers 4.57.6、tokenizers 0.22.2。4B 使用 Transformers 5.27.1、tokenizers 0.23.3，部分权重放在 CPU。首次直接在 v5 下调用 `judge quantity newer`，检索版本校验在第一次 4B 推理前拒绝了运行。排查确认仅版本字段不同。现在由[独立进程](../../retrieval_study/forward.py)在 v4 前后核对同一批输入，子进程在 v5 验证输入摘要和模型版本后运行，保留原检索记录和模型参数。4B 使用参考实现，速度受限。首次输入复算还曾因漏传只读参数停止，明确传入 `False` 后重跑，没有重做抽样。

首次保存选择上限后，程序比较内存中的元组和 JSON 数组时中止。定位到七处材料代号序列的类型差异。已改为在内存中也使用列表，直接复算原文件通过，未重写数字或放宽校验。原文件 SHA-256 为 `662f76c81ad8353e6a3a60350ed30326e6e4c14c38a150d279b75e27d1d13bd7`。

在第六阶段数字配对启动时，本机应用更新中断会话。恢复后检查了进程和逐项记录。前五阶段已封存，双句实验、补查、复读和投票表均能原样复算。配对阶段的输入与签名仍在，首个推理目录没有已完成的逐项记录，按既有签名从第一项重新运行。未重选样本或更换配置。

## 统计口径

以题为单位，全部弃答和无效仍在对应分母。主比较同时要求相对起始直判与同材料直判过线。百分比差用百分点，配对重采样 10,000 次，随机种子 42。按题分层并按来源重采样，报告 95% 区间。漏检另算新增和修正两个二项边际的保守差上界，独立性假设在来源相关时可能不成立。分组使用核查站点或原第一条证据所属文章的代号，气候另按任意共享原候选句形成的连通组检查。最大组有 207 题。结果应与去掉该组的分析一起理解。

主成绩出来后，追加了固定分类器换材料时的次要差值区间、D 选不足后 C 的条件分布、两道阈值的数学上限。这些观察没有改变入组、风险上限、比较对象或默认流程。不把多项描述性比较中的单一区间当成独立验证。阈值上限先执行 `score_limits register`，经构造输入验证后执行 `score_limits create`，验证时用 `score_limits verify`。复算不需要也不会输出任何选中的新阈值。

[计数与上界实现](../../direct_study/metrics.py) · [配对重采样](../../accuracy_study/statistics.py) · [本轮比较与验收](../../retrieval_study/metrics.py) · [回到结论](REPORT.md)
