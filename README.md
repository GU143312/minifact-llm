# MiniFact-LLM

**在不增加事实错误漏检风险的前提下，让小型语言模型的新闻事实核查准确率超过 80%。**

MiniFact 研究在给定相同证据的条件下，如何让模型既能检出错误新闻，也能正确识别真实主张。以 3B 模型直接阅读原句、背景和完整参考材料为基线。未能作答的新闻计入准确率分母，分别跟踪把错误判真、包含弃答的未检出和把真实判假三种风险。

历史基线在 200 条新闻中答对 144 条（72%）。在相同规模下，严格超过 80% 至少需要答对 161 条。每次比较都要重跑同批新闻、相同配置下的直判。历史分数用于说明目标距离，开发结果与独立验证分开报告。

[前三轮评估](reports/qa_20261214/REPORT.md) · [早期样本总览](reports/qa_20261214/review.html) · [原文核查](reports/direct_20261214/REPORT.md) · [较晚新闻与证据对照](reports/transfer_20261214/REPORT.md) · [前三轮复算](reports/qa_20261214/REPRODUCE.md) · [双角色下降原因](reports/mechanism_20261213/REPORT.md) · [阶段回顾](reports/research_archive_20261212/README.md) · [原评估协议](docs/NEXT_EVALUATION.md)

## 补齐关键证据后的准确率与漏检（2026-12-23）

两批新闻各取 200 条真例和 200 条反例。补充证据后的候选方案 Y 在较晚组答对 346/400（86.50%），在较早组答对 332/400（83.00%）。相对同批原方案 X，两组分别多答对 19 条和 7 条，但明确把反例判真的数量分别从 12 条增至 15 条、从 16 条增至 18 条。准确率超过了 80%，漏检风险仍未通过验收，Y 继续作为研究候选。[完整结果](reports/repair_20261223/REPORT.md) · [同题风险](reports/repair_20261223/CHECKS.md) · [公开材料复算](reports/repair_20261223/REPLAY.md)

此前各轮的结果和方法可沿时间顺序查阅。[12 月 17 日](reports/essential_20261217/REPORT.md) · [12 月 21 日](reports/grounding_20261221/REPORT.md) · [12 月 22 日](reports/record_20261222/REPORT.md)

## 能核实多少，又判对多少（2026-12-16 至 17 日）

[阶段报告](reports/alignment_20261216/REPORT.md) · [离线交互页](reports/alignment_20261216/inspection.html) · [分项数据](reports/alignment_20261216/scores.csv) · [复算](reports/alignment_20261216/REPRODUCE.md)

**通用核查尚未达标。** 在新加入的 304 条新闻主张上，预先指定的查证版只答对 115 条（37.83%）。原 3B 直判答对 122 条（40.13%）。同一网站的通用题上重新拟合后，加入引文读数的评分版答对 234 条（76.97%），仍把 31/152 条反例判真、39/152 条真例判假。历史基线的 72% 来自其他材料。保留 3B 作默认对照。评分版仍属于比较方法。

- **有多少真例被误报？** 评分版的 39 条真判假中，31 条所给材料不足，6 条已有支持，另 2 条是歧义或引文方向相反。核读由一个 Agent 完成，244 条在看到汇总后补读。[逐项核读](reports/alignment_20261216/BASIS.md) · [替换材料](reports/alignment_20261216/CONTEXT.md) · [24 次补查](reports/alignment_20261216/RECOVERY.md)
- **改进来自哪里？** 评分版比原组合多答对 47 条，其中 44 条来自用相同信号重新拟合和设定门槛。另在短句对照中，原组合 C 在补齐关键依据时答对 87/96 条，撤去依据后只在 9 条上保留不足。[短句对照](reports/alignment_20261216/FOCUS.md) · [判决变化](reports/alignment_20261216/READOUT.md) · [外部改写验证](reports/alignment_20261216/EXTERNAL.md)
- **继续调权重能过关吗？** 把当前两个原始分数作任意线性加权并按已知答案选门槛，在本组最多答对 243 条，至少需要 244 条。只组合六列最终判断，也不能同时满足真判假和未检出两项约束。结论只限于本组和上述输入。[计算与复核](reports/alignment_20261216/VOTES.md)
- **给定正确统计表能改善多少？** 在 144 个新地区，分开核对范围、对象和单位后，答对 262/288 句。缩小统计范围时只有 22/144 句保留不足。先固定修订方案再取 84 地，熟悉句式答对 168/168，等义改写答对 136/168，仍有 16/84 条错句未检出。纯规则和加上模型的结果逐条相同。真实失业月报的省略写法另作处理，固定程序后在五份较早月报的原句与对照中从 92/110 提至 106/110。统计题使用项目构造的反例，单独计分。[三问](reports/alignment_20261216/SLOTS.md) · [范围与年份](reports/alignment_20261216/COVERAGE.md) · [月报](reports/alignment_20261216/ELLIPSIS.md) · [单句查表](reports/alignment_20261216/PROOF.md)

## 新检索能否减少真例误报（2026-12-15）

[本轮报告](reports/retrieval_20261215/REPORT.md) · [离线交互页](reports/retrieval_20261215/inspection.html) · [判决与证据对照](reports/retrieval_20261215/CONTROLS.md) · [数字配对](reports/retrieval_20261215/BINDING.md) · [阈值和选包上限](reports/retrieval_20261215/LIMITS.md) · [复算](reports/retrieval_20261215/REPRODUCE.md)

**预定方案未通过验收，保留原 3B 直判作默认对照。** 本轮固定模型和分类器，比较词法检索、混合检索后按相关性排序（H）和从前十条中优先选支持或反驳分高的材料（P）。下表固定同一组合分类器 C，只换材料。P 在本节代表材料选择，不同于上轮的保守拦截策略。

| 样本 | 答对 H → P | 假判真 | 含弃答未检出 | 真判假 |
|---|---:|---:|---:|---:|
| 数字新闻 400 条，历史回归 | 261 → 245（61.25%） | 29 → 18 | 42 → 29 | 82 → 113 |
| 气候主张 392 条，新增单领域 | 281 → 278（70.92%） | 27 → 18 | 42 → 29 | 55 → 68 |

两组都多检出 13 条假例，但少识别了 29 条和 16 条真例。数字组原材料直判仅将 12 条假例判真，主方案仍多放过 6 条。另测 300 条假例，假判真从直判的 21 条增至 31 条。另有 160 条原五句均标为不足的气候主张，C 在 P 上仅有 8 条保留不足。未把这两组并入准确率。

**需要优先解决材料不足时如何判断。** 数字组 P 的 113 条误报中，单个 Agent 按整句标准核读为依据不足的有 109 条。[36 条旧错题补查](reports/retrieval_20261215/RECORDS.md)中有 24 条改到原标签，但 18 条仍缺依据或有歧义。固定本轮任何一种自动材料，只调现有分数的两个阈值，数字组最多答对 287/400，气候组最多 300/392。下一步将同时核对证据覆盖、明确冲突和条件缺失。未用外包试标作为真值或训练数据。

## 真新闻误判与数字核验（2026-12-14 至 15 日）

[本轮结论](reports/evidence_20261214/REPORT.md) · [离线互动报告](reports/evidence_20261214/inspection.html) · [36 条补查问题](reports/evidence_20261214/NEXT_CHECKS.md) · [数量、单位与年份工具](reports/evidence_20261214/EXAMPLES.md) · [复现方法](reports/evidence_20261214/REPRODUCE.md)

**核查时先区分材料不够与存在反证。** 旧四组 547 条真例中，默认直判 D 将 111 条判假、143 条弃答，混合分类器 C 将 101 条判假、21 条弃答。[两边都误报的有 46 条](reports/evidence_20261214/DEFAULT.md)。对 101 条误报，单个 Agent 依据模型当时所见的材料核读，71 条依据不足、19 条已有支持、8 条存在歧义、3 条材料方向与参考标签相反。19 条有据误报中有 15 条原本只有一段，难以用多段材料拼接失败解释。D 误报的 111 条里有 39 条材料已支持原句，另有 1 条未评。两份空白复核材料已备好，尚未收到本轮人类判断。

新留出的 400 条数字新闻真假各半。3B 直判 D 答对 119 条，C 答对 258 条（64.50%），假判真从 12 条增到 30 条。[按材料充分程度比较](reports/evidence_20261214/RATES.md)，C 在材料不足的真例中误报 74/172，在材料支持的真例中误报 1/22。预选的保守方法 P 答对 128 条，没有新增漏检，但只多识别了 9 条反例。补充作者核查稿片段后 C 主组答对 284 条，在额外 300 条反例中却多放过 5 条。维持原判断流程，语言模型未微调。

**数字修正能解决多少？** 把首要核验点为数值、计量、时间的题全部假设为正确，其他题不动，C 上限为 294/400（73.50%）。严格超过 80% 还需在其他题上净多答对 27 条，并进一步控制漏检和误报。[按核验点分解](reports/evidence_20261214/TRIAGE.md) · [参照期与端点](reports/evidence_20261214/REFERENCE.md) · [成对百科修订](reports/evidence_20261214/REVISIONS.md) · [第二批复验](reports/evidence_20261214/CAUTION.md) · [小数符号与截断](reports/evidence_20261214/NOTATION.md)

## 前一阶段的跨来源结果（2026-12-14）

新增 1,819 条新闻和 300 对证据变化对照。下表的四个组真假各半，始终比较原 3B 直判 D 和同一个分类器 C。C 用冻结的 Qwen3.5-4B 从两种顺序阅读原材料，结合 DeBERTa 文本推断，用 1,100 条旧样本训练外部线性分类器。分数不确定时沿用 D。语言模型权重未更新。

| 新样本组 | 条数 | D → C 准确率 | 假判真 | 含弃答未检出 | 真判假 |
|---|---:|---:|---:|---:|---:|
| [AVeriTeC 二轮质检问答](reports/qa_20261214/DATA.md) | 134 | 59.0% → **82.1%** | 12 → 2 | 19 → 2 | 22 → 16 |
| [LIAR-PLUS 核查稿](reports/direct_20261214/REPORT.md) | 380 | 61.6% → **83.7%** | 24 → 22 | 66 → 24 | 37 → 32 |
| [LIAR2 较晚新闻](reports/transfer_20261214/REPORT.md) | 380 | 72.4% → **90.3%** | 23 → 14 | 55 → 20 | 24 → 15 |
| [QuanTemp 数字与时间](reports/direct_20261214/DATA.md) | 200 | 28.5% → **64.0%** | 7 → 22 | 55 → 27 | 28 → 38 |

另外 725 条反例单独检验漏检。历史 200 条的同期直判为 73.0%，C 为 90.5%，仅用于回归。表中每种风险都用对应真例数或反例数作分母。弃答全部失分，假判真已经包含在未检出中。

**两种方法在各自的样本组达到预设的准确率和漏检数值要求。** 新问答上 C 净多答对 31 条，但仍有 22 条真新闻失分。问答专用 H 的准确率为 85.8%，在全部 212 条问答反例中比 C 多放过 2 条，未通过额外反例的风险检查。较晚新闻上 C 的严格漏报风险仍不能排除上升。增加两问并调整判决的 S 答对 337/380（88.7%），假判真 23 → 9，含弃答未检出 55 → 21。S 对比 C 的 13 次改判全是改为弃答。

**暂时保留 3B 直判作为默认。** 更换来源后，数字时间组假判真增加。把支持材料换为证据不足时，D / C / S 在 100 对里只有 20 / 7 / 12 对两边都答对。核对采用单个 Agent 盲读，独立双人复核仍待完成。证据是否充分、作者怎样裁决、模型是否猜中须分开解释。

## 要解决的问题与研究目标

一条新闻主张可能同时包含多个事实，以及否定、时间、数量、归因等限定。只给整条文本一个真假标签，难以判断错误来自事实遗漏、限定丢失、证据判断，还是输出格式失败。分解与反馈可能帮助核验，也可能引入新的错误。

这里的“独立主张”指可单独核验的一个命题；“原文引用”是承载它的文本片段。两者不能混同：一段逐字引用可能包含多个命题，也可能需要上下文补足主语或指代。字符位置正确，只能证明引用来自哪里，不能证明它完整、独立或符合现实。

| 研究问题 | 要区分的现象 | 需要的证据 |
|---|---|---|
| RQ1　怎样提高整条准确率并守住漏检风险？ | 改对和改错发生在哪些新闻，是否因更多猜答而新增漏报或误报 | 同样本配对差、严格漏报、含弃答未检出、误报、覆盖和区间 |
| RQ2　模型能否更有效地利用现有证据？ | 问答的关系、证据能否覆盖主张、支持和反驳是否冲突 | 保留相同证据，比较直接阅读、示例和双向提问，单列证据不足 |
| RQ3　模型分数或多次判断能否弥补弱点？ | 多种读法可能共同犯错，额外计算可能只提高覆盖 | 比较分数校准、投票与保守纠错，分析风险随覆盖的变化和运行成本 |
| RQ4　推理过程中何时丢失信息或改变判定倾向？ | 分解遗漏限定、加入初判和状态导致改判、反馈没有触发或无效 | 在相同证据下做机制对照，分开量化事实召回、原子性、忠实性、限定、位置和实际修订 |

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

## 当前阶段与后续条件

[前三周诊断](reports/mechanism_20261213/REPORT.md)定位了双角色流程的主要损失。第 4 周按[准确率研究协议](docs/ACCURACY_STAGE_PROTOCOL.md)探索保守纠错，旧题从 146 条提升到 155 条，误报从 14 条增至 15 条。随后转向[整句判定和新样本比较](docs/DIRECT_EVALUATION.md)，再以[不同年份和成对证据](docs/TRANSFER_SAMPLE.md)检查能否可靠利用支持与反驳线索。先锁定候选再进行独立测试，不按测试成绩重选。

[真例误报与数字核查](reports/evidence_20261214/REPORT.md)、[检索对照](reports/retrieval_20261215/REPORT.md)及[证据核读](reports/alignment_20261216/REPORT.md)已完成。已查看得分的题目继续作回归检查。后续优先在新事件中核实能否取得足以裁定整句的材料，区分原始记录、传闻转述和材料缺失。数字题还要验证系统能否从未整理的资料中找到正确统计表、版本和人群。

正式升级要求准确率严格超过 80%，比同期直判至少高 5 个百分点，配对 95% 区间下界大于 0。三项风险各自不升，同时严格漏报率不超过 10%，含弃答未检出率不超过 15%，误报率不超过 25%。仍需足量独立事件与人工语义核对。若无法排除漏检风险上升，保留直判。

## 阅读与复现入口

| 用途 | 入口 |
|---|---|
| 真例误报与材料充分性 | [逐项诊断](reports/evidence_20261214/DIAGNOSIS.md)、[原检索与核查稿](reports/evidence_20261214/TARGET.md)、[补证空间](reports/evidence_20261214/OPPORTUNITY.md)、[保持材料不变](reports/evidence_20261214/INDEX.md) |
| 数值、计量与参照期 | [留出数字新闻](reports/evidence_20261214/NEWS.md)、[真实年表](reports/evidence_20261214/SERIES.md)、[成对修订](reports/evidence_20261214/REVISIONS.md)、[复算协议](reports/evidence_20261214/REPRODUCE.md) |
| 改变证据后能否改变判决 | [较晚新闻与材料对](reports/transfer_20261214/DATA.md)、[方法筛选](docs/TRANSFER_SELECTION.md)、[单独计分](docs/TRANSFER_EVALUATION.md) |
| 原文核查与外部分类器 | [研究结果](reports/direct_20261214/REPORT.md)、[比较方法](reports/direct_20261214/DEVELOPMENT.md)、[760 条新题](reports/direct_20261214/DATA.md)、[本机运行](reports/direct_20261214/REPRODUCE.md) |
| 保守纠错与样本预算 | [准确率研究](reports/accuracy_20261214/REPORT.md)、[独立样本预算](reports/accuracy_20261214/DATA_BUDGET.md)、[复算说明](reports/accuracy_20261214/REPRODUCE.md) |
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

样本来自历史公开基准，新闻真假标签继承上游。现有片段可能无法充分说明上游为何如此裁决。筛选、配平、材料文风、预训练记忆和模型家族都会限制结论的推广。人工辅助标注与仅由 Agent 进行的材料核对分别记录，后者不计作双人确认。

仓库仅公开项目相关的代码、方法、数据说明和筛选后的实验记录。共享计划文档、私人标注与确认文件、个人安排、模型权重和缓存不公开。派生数据遵循 AVeriTeC 的 CC BY-NC 4.0 条件，见 [数据许可说明](data/improvement/NOTICE.md)；模型使用条件见 [Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)。
