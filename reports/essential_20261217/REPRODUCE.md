# 复算说明

[研究报告](REPORT.md) · [主方案](PROTOCOL.md) · [判决](decisions.json) · [指标表](scores.csv) · [运行摘要](receipts.json)

## 不需要显卡的结果复算

从仓库根目录运行。数值核对环境为 Python 3.11.9、NumPy 2.4.6。默认使用本机 Python，命令中的 `python` 可替换为环境内的解释器。下列命令无需引文原件、人工记录或模型权重。

```powershell
python -X utf8 -B -m essential_study.release verify
python -X utf8 -B -m unittest tests.test_essential_study
```

第一行检查 [文件清单](manifest.json)，对 [匿名逐题判决](decisions.json) 重算外部新闻、科学文摘和两类补充判决的统计，核对 [external.json](external.json) 与 CSV。只重算分数可用 `release replay`。第二行使用合成夹具，检查字符位置、输入隔离、丢失记录、引用编号、风险分母和两种核查对象。清单中的摘要按仓库内的文件字节计算，换行自动转换也会影响校验。种子重采样依赖版本与样本顺序。

公开复算涵盖 600 条新闻和 260 条科学声明的判决，不能从匿名结果还原原文、审核身份或推断过程。[development.json](development.json) 只给出历史与开发数据、同题遮盖、成对改写和相近背景试验的分组统计。CSV 中这些行从汇总重建，不包含供应商的逐题回答。核对私有记录须使用本地完整流程。`development.json` 的 `disagreement` 单列 29 条分歧可能影响的统计范围，计算与分母见[标注分析](ANNOTATIONS.md)。

还可以只用 Python 标准库独立检查。下列命令独立统计主组和反例的混淆计数、逐题风险变化、保守单侧上界、补查判决与科学文摘删除结果。它核对抽样区间在验收中的用法，区间本身由上面的主复算重建。

```powershell
python -I -S -B essential_study/crosscheck.py
```

## 如何读数据

`decisions.json` 的 `news` 和 `science` 各自按固定散列顺序编号。序号不对应私有核读页、原始 ID 或外部样本顺序。`group` 在各表内独立重编号。

| 字段 | 所指内容 |
| --- | --- |
| `truth` | 数据集裁决。S 支持、R 反驳、U 缺少判定依据。科学语料的 U 指该引用没有标明支持或反驳依据 |
| `main` | 主输入上的各方法判断。新闻用两段，科学组用单篇文摘全文。另有 X 代表没有有效判决 |
| `lead`、`lex`、`diverse`、`target` | 词项排序第一段、前两段、按新词覆盖补第二段、再让提取的事实参与补第二段。后三者保证相同段数 |
| `same` | 各两段输入是否相同。前两项各与 lex 比较，diverse_target 直接比较后两者 |
| `x` | 提出条数、逐字可定位条数、进入判定的条数、命题去重数、格式完整和重复等标志。文本完全一致才记为命题重复 |
| `q` | 主输入的逐项判定、可解析性、替代判读的回退和选项轮换。`orders` 单轮同分取靠前者，`maxima` 在主文摘及新闻记录单轮所有并列第一的标签。最终三轮平均的第一名如果并列则无效。格式合规不能说明引文有证明力 |
| `panel`、`site` | 新闻平衡组或追加反例，及上游网站代号。number 和 attributed 分别按是否有数字、是否包含少数转述动词作粗略分组 |
| `audit`、`obligation`、`augmented` | 80 条的 Agent 初读、补查复读、内容判断、每题一项抽取核查和补查条件下的判决。A 为歧义，短横代表未单独判内容 |
| `pool` | 同一 80 条使用原候选池剩余段落的 Agent 核读与判断。只纳入原始搜索材料 |
| `transfer`、`new_transfer` | 上轮三种冻结评分器迁移到原始及补充材料后的判决 |
| `targets`、`new_targets` | 38 条转述在原始及补充材料下，专问发言或专问内容的判决 |
| `minimum`、`cover`、`cited` | 科学组最少需要几句、给定材料或所引位置能否覆盖至少一套完整的参考依据。K 取有效的支持与反驳引用，N、I 是推断器排序的前两句 |
| `isolation` | [逐条重读](SINGLETON.md)的 V、W 判决。`robust` 与 `single_robust` 分别为原批次、逐条重读时，把两项过于接近的结果记为无效。只用于附加分析 |
| `reading` | [文摘补充核读](ABSTRACTS.md)的单人 Agent 判断、主因代号、指向句数、是否指到过一套完整依据。无参考句时覆盖不适用 |
| `gap`、`sham`、`only` | 科学组移除所有参考句、移除数量相同且长度接近的其他句子、只保留参考句。多套参考句取并集做干预 |

CSV 的 `panel` 区分样本，`condition` 指输入处理，`endpoint` 指参照。source 为数据集裁决，silver 为两人暂定同判，agent_after 为补查后的阅读，agent_pair 为改写时设计的对照，reference 为科学文摘支持或冲突，no_rationale 为未标支持或冲突的文摘。不同参照的比例不能相加求平均。没有该类分母的字段留空。

- `correct` 统计整个分母内完全吻合的条数。新闻平衡组的 U 和 X 都不会计作正确。只含反例的组不报告总体准确率。
- `false_as_true` 统计 R 判 S。`all_missed` 统计 R 判 S、U 或 X。前者包含在后者中，分母均为 R。`true_as_false` 是 S 判 R，分母为 S。
- `unknown` 是所有预测 U 的数量。`insufficient_correct` 是参考为 U 且判 U 的数量。弃答、漏检、明确反驳分开看。
- `minimum_changes` 是把每一处改动都当作纠错且不产生新错时，要达到点估计要求至少需改动的题数。两类漏检共用反例，取两项缺口的最大值，再加真例误报的缺口，最后与准确率所需改对数取大。未计入统计不确定性和独立人审要求。

## 样本与推断

历史去重索引覆盖 40,651 条规范化原文及 3,197,548 个证据词序列指纹。代码见 [history.py](../../essential_study/history.py) 和 [overlap.py](../../direct_study/overlap.py)。它只能排除特定形式的重复，不能排除同一事件改写或模型预训练接触。旧实验已经看过的材料均仅作回查。

- [MultiFC 二分类研究版](https://github.com/p-karisani/domain-adaptation-datasets-for-fact-checking/tree/155fcf5b48bc675711310af39b572c3fea84c609/MultiFC) 的 0 对应反驳，1 对应支持。候选站点 4,689 条，按句式、可用段落与历史重合筛完 1,443 条，去掉内部重合剩 1,409 条。按同站点和领域配出 200 对，另取未入主组的 200 条反例。先遮去站点和裁决，再交给读法相同的模型。没有用搜索段落文件中的 label 选材料。参见 [原始数据](https://aclanthology.org/D19-1475/) 和 [二分类研究](https://aclanthology.org/2024.naacl-long.124/)。
- [SciFact 数据格式](https://github.com/allenai/scifact/blob/master/doc/data.md) 提供文摘与支持或冲突的参考句。按 [science.py](../../essential_study/science.py) 选择只引一篇文摘、正文 4 至 22 句的声明，每篇至多出现一次。优先取开发部分的 171 条，再从训练部分补 89 条。没有使用官方测试答案，成绩不等同于 [原论文](https://aclanthology.org/2020.emnlp-main.609/) 的检索任务。
- 新闻的两类漏检、误报和准确率分别由 [scoring.py](../../essential_study/scoring.py) 汇总，使用 [原项目配对统计](../../accuracy_study/statistics.py) 与 [风险验收](../../direct_study/metrics.py)。以种子 42 重抽 10,000 次。新闻按同站同领域的一真一假配对抽样，另逐条分层抽样，并单列按站点重抽的敏感性。配对是为了平衡样本，未证明事件相互独立。风险差的保守上界用“新增风险比例”的单侧 97.5% 上界减去“消除风险比例”的单侧 97.5% 下界，采用二项精确界。两项漏检都还要检查分组区间上限。单项比例的 Wilson 区间仅供描述。
- 先在本机固定主方案和输入散列，再产生判决。初始预检补入聊天和普通文本两种结束标记，第一版未产生生成结果。看到开发集表现后才加宽解析及独立判读。另查公开资料、放回关键记录、补读原候选和旧方法迁移等时间点各自保留。没有第三方时间戳或全程盲封。参见 [定向补查](SUPPLEMENT.md)、[遮盖与改写](INTERVENTION.md)、[背景干扰](DISTRACTOR.md)、[独立判读](INDEPENDENT.md)、[迁移与换问法](TRANSFER.md)、[重点条件](COVERAGE.md)、[候选池](POOL.md)。

## 本机核验

本地研究使用 `MINIFACT_HOME` 下的 `experiments/essential_20261217` 存放材料、模型读数和按批校验记录。外部资料、本地模型、既有实验、`KEYFACT_SILVER` 指向的交付目录、`KEYFACT_REVIEW` 指向的已确认事实均需与原运行一致。本机的离线页面含原句、译文、证据和参考判断，不能分发作盲测。

按既有环境使用 PyTorch 2.10.0+cu128。D 使用 Qwen/Qwen2.5-3B-Instruct，revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`。C 的两个大模型读数、直接与逐项生成、选项轮换使用 Qwen/Qwen3.5-4B，revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`。两种 Qwen 均为 BF16。推断模型使用 MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli，revision `b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7`。3B 和推断模型使用 Transformers 4.57.6，4B 使用 5.27.1。4B 的提取、直接判定和逐项判定生成上限分别为 184、12、64 token，关闭思考与采样，保留无效输出。

以下命令使用 Transformers 4 环境复核原有输入、生成记录、控制题、选项轮换、补充判定和正式结果。重放只读记录与校验值。首次创建 HTML 的命令只在研究目录中落地。

```powershell
python -X utf8 -B -m essential_study.news verify
python -X utf8 -B -m essential_study.science
python -X utf8 -B -m essential_study.verification sources
python -X utf8 -B -m essential_study.verification primary
python -X utf8 -B -m essential_study.verification choices
python -X utf8 -B -m essential_study.independent verify
python -X utf8 -B -m essential_study.transfer verify
python -X utf8 -B -m essential_study.question verify
python -X utf8 -B -m essential_study.singleton verify
python -X utf8 -B -m essential_study.pool80 verify
python -X utf8 -B -m essential_study.abstract_audit verify
python -X utf8 -B -m essential_study.coverage verify
python -X utf8 -B -m essential_study.verification all_seals
python -X utf8 -B -m essential_study.release private
python -X utf8 -B -m essential_study.reader complete
```

模型推断与复算是两层。实际读数使用 [compare](../../essential_study/compare.py) 依次执行 prepare、baseline、NLI、newer、seal，用 [inference](../../essential_study/inference.py) 的 run 生成 extract、flat、guided，接着由 [ledger](../../essential_study/ledger.py) 复核同题判决。新材料沿用同一条原句的提取输出。替换为确认事实的 60 条只重做受提醒影响的判断。相同输入去重，共享已经生成的判决。详情见 [分组拼接](../../essential_study/gather.py)、[独立判读](../../essential_study/independent.py)、[选项轮换](../../essential_study/choice.py) 和 [跨来源重放](../../essential_study/transfer.py)。完整复现实验需要私有材料。不可从匿名表倒推出原始证据。

## 控制题与修订

首次独立推断的预检在第一个合成批次停止，未产生开发或正式样本的该项预测。合成正例的假设含集市场景，原控制输入只有门的颜色，缺少含地点的问题。原本期望的支持、反驳得到不足、反驳。补入原问题后，单条和批量都得到支持、反驳。正式题本来就把问题与回答合用，既有评分规则、数据、模型、精度和聚合函数均未改变。

两次登记文件和首次预检结果均保留。实验使用 `independent.v2.lock.json`，第一版的登记和控制批次由[修订核验](../../essential_study/nli_registration.py)约束。核验检查旧记录中只有预检，逐项核对设置，并比较推断和聚合函数的语法树。旧控制记录不计作正式读数。本地验证依赖保留的第一版脚本和预检文件。控制题前后读数一致只说明按预期重复，不能替代测试结果。4B 生成式控制题另在 `receipts.json` 中列出。

文摘附加核读、分歧标签敏感性、只审查引中反证却判支持的 7 例、补查后新增风险的分类、两种删句条件下的预测差区间都是事后解释。没有用这些信息重选主方法或修改阈值。

[材料与目标的条件推算](LIMITS.md)、[可选整句的检查](SELECTION.md)、[按条重读](SINGLETON.md)和 23 条补查的引用核对也是事后诊断。外部复算分别输出 `evidence_limit`、`selection` 和 `isolation`。本地完整复算还检查逐字位置与补查编号，重建 `development.json` 中的 `conditions`、`isolation` 和 [逐题核查器](../../essential_study/reader.py)所用数据。

## 旧新闻的同题回放

[回放范围](REGRESSION.md)在本轮新新闻主检验后登记。[snopes.json](snopes.json)按上轮[匿名判决表](../alignment_20261216/decisions/claims_test.json)的原始行顺序，只保存 P、K、G 的输出字母。主组每行有原始与换材料两项，反例补组只有原始输出。复算同时核验旧目录的文件清单和两份匿名表，使用先前的 [244 条补充核读](../alignment_20261216/decisions/basis.json)及初始 60 条。归档后运行 `release replay` 会重建 `development.json` 的 `snopes`。只需 Python 标准库的 `crosscheck.py` 另核对两组混淆计数、换材料后的变化及旧错题分组。其余分组参考[站点构成检查](SOURCE_MIX.md)和[逐项判定](DECISIONS.md)。

本机原始输入和模型日志的补充核验命令如下。原始输入由 `archive_inputs prepare` 准备，模型读数为 Transformers 5 环境的 `inference run snopes_history extract flat guided`。复算只需要执行下面的只读命令。

```powershell
python -X utf8 -B -m essential_study.archive_inputs verify
python -X utf8 -B -m essential_study.inference replay snopes_history extract flat guided
python -X utf8 -B -m essential_study.regression verify
```

[最终判决的约束](VOTES.md)增加 `hard_votes`。这项检查是在看到迁移结果后追加的，只讨论输入为各方法最终类别的确定性规则。按样本中每组相同判决分别计算最多能检出多少、至少要误报多少。两种递推和小样本穷举都覆盖有强制结论或成本为零的情况。

## 阅读表格的复核

运行 `python -I -S -B essential_study/audit_tables.py`，从仓库根目录用标准库核对分项表的唯一性、分母、百分数与漏检关系。它也把总报告等文档的主要结果行与对应 JSON 数据比较，检查 Markdown 表格形状和本地链接。更完整的逐题风险复算仍使用 `crosscheck.py` 和 `release verify`。

本机运行全库测试时通过环境变量 `MINIFACT_TEST_TOKENIZER` 指向上文 3B 对应版本的本地分词器，命令为 `python -X utf8 -B -m unittest discover -s tests`。未设置此路径时旧版分词器测试会自行跳过。前端原有测试用 `node --test tests/annotation_app.test.cjs`。本次的两个结果页面另外通过离线浏览器核对各读法、筛选和不同宽度下的布局。
