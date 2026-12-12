# 下一轮改进：范围保留与双向证据检查

日期：2026-12-03。模型：Qwen2.5-3B-Instruct，沿用已验证的MATH运行配置。

完成169次调用：166次任务和3次复制检查。新集为9条不同原句、每句2种证据，共18条关系题；支持/反驳/不足各6条。另8条旧F样例只作已见回归。未微调，未切换默认模型，未运行7B。

**这是同一Agent设计并非盲审阅的合成诊断，不能作为独立人工准确率或真实新闻准确率。** 引文由选择的原文区间生成；位置合法不代表选对内容或改写忠实。直接关系调用读取原文与证据，不读取抽取结果，因此不是端到端比较。

## 本轮决定

本轮实现和对照已经完成，但没有达到预设的任务验收门槛。候选抽取和双向JSON判定都不替换现有默认；两个简洁判定变体也没有在支持、反驳、证据不足三类上同时过关。保留代码和全部失败结果，不能把工程审计通过写成语义效果通过。

候选引文唯一定位由10/12变为12/12，但完整忠实内容由9/13变为8/13，新增错误由0条变为2条；引文语义支持仍为10/12。定位是程序构造的保证，不能替代对文本的语义核对。

新集的关键得失：guided改对N6a的五月结束、六月辞职关系，却把N7a明确一人一剂且没有其他接种者的充分反证改成不足。guided_units另外改对N7b的人数/剂次缺口和N9b的记录缺失，却把N4b关闭年份未知改成支持。两种增加说明的版本都没有解决N8b“说过另一句话不等于没说过原话”的不足判断。

dual在18条新关系题中有11条执行失败。除重复和截断外，完整输出也有把部分支持当作整句支持的错误（N4b/N5b）。因此不能把失败全部归因于长度上限，或从长理由中挑一个正确标签补救。

抽取侧仍有未拆开的事件、遗漏先后关系、错误的无例外全称断言、虚构的报告者，以及把S1等元数据塞入正文的现象。N9a证据抽取甚至只返回S1；它的JSON数组非空，但并没有提取出断言。这些问题在逐例材料中保留。


## 新样例

| 抽取版本 | 事件覆盖 | 拆分覆盖 | 完整忠实 | 条件保留 | 新增错误 | 字面引文唯一 | 引文语义支持 |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 13/13 | 11/13 | 9/13 | 17/23 | 0/12 | 10/12 | 10/12 |
| candidate | 13/13 | 9/13 | 8/13 | 18/23 | 2/12 | 12/12 | 10/12 |

| 关系版本 | 支持 | 反驳 | 证据不足 | 成对都正确 | 执行失败 |
|---|---:|---:|---:|---:|---:|
| baseline | 5/6 | 5/6 | 3/6 | 4/9 | 0 |
| guided | 6/6 | 4/6 | 3/6 | 5/9 | 0 |
| guided_units | 6/6 | 4/6 | 4/6 | 5/9 | 0 |
| dual | 4/6 | 1/6 | 0/6 | 1/9 | 11 |

## 已见回归

| 抽取版本 | 事件覆盖 | 拆分覆盖 | 完整忠实 | 条件保留 | 新增错误 | 字面引文唯一 | 引文语义支持 |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 12/13 | 8/13 | 10/13 | 16/22 | 2/12 | 11/12 | 9/12 |
| candidate | 13/13 | 7/13 | 9/13 | 19/22 | 2/11 | 11/11 | 9/11 |

| 关系版本 | 支持 | 反驳 | 证据不足 | 成对都正确 | 执行失败 |
|---|---:|---:|---:|---:|---:|
| baseline | 3/3 | 3/3 | 1/2 | 不适用 | 0 |
| guided | 3/3 | 3/3 | 1/2 | 不适用 | 0 |
| guided_units | 3/3 | 3/3 | 2/2 | 不适用 | 0 |
| dual | 2/3 | 0/3 | 0/2 | 不适用 | 4 |

事件匹配包含部分匹配，例如N2只提出负向例外而漏掉其余泵的测试情况；13/13匹配不能解读为事实全部提全。拆分覆盖沿用父轮口径，不等于独立且正确的主张准确率；完整忠实允许内容正确但尚未拆开的条目。新集显式要求展开同指对象与前序事件，旧F按原有评分保留，两集合分数不能直接比较。漏提、截断、无效输出均留在分母；9组共享原句仅计算一次抽取。

baseline是旧接口；guided只改判断说明并保留旧输入；guided_units再加入原文区间表示；dual与guided_units输入相同，生成两侧检查和证据ID后由程序判定。dual的输出预算更长，成本也单列，不能称为等计算量比较。候选抽取同时修改指令和引用接口，不能把语义变化单独归因于其中一个。

## 新样例逐题关系结果

| 样例 | 参考 | baseline | guided | guided_units | dual |
|---|---|---|---|---|---|
| N1a | supports | supports | supports | supports | supports |
| N1b | contradicts | contradicts | contradicts | contradicts | contradicts |
| N2a | supports | supports | supports | supports | execution_failure |
| N2b | contradicts | unresolved | unresolved | supports | execution_failure |
| N3a | supports | supports | supports | supports | supports |
| N3b | contradicts | contradicts | contradicts | contradicts | execution_failure |
| N4a | supports | supports | supports | supports | supports |
| N4b | unresolved | unresolved | unresolved | supports | supports |
| N5a | supports | supports | supports | supports | supports |
| N5b | unresolved | unresolved | unresolved | unresolved | supports |
| N6a | supports | contradicts | supports | supports | execution_failure |
| N6b | unresolved | unresolved | unresolved | unresolved | execution_failure |
| N7a | contradicts | contradicts | unresolved | unresolved | execution_failure |
| N7b | unresolved | contradicts | contradicts | unresolved | execution_failure |
| N8a | contradicts | contradicts | contradicts | contradicts | execution_failure |
| N8b | unresolved | contradicts | contradicts | contradicts | execution_failure |
| N9a | contradicts | contradicts | contradicts | contradicts | execution_failure |
| N9b | unresolved | contradicts | contradicts | unresolved | execution_failure |

| 相比baseline | 改对的题 | 改错的题（包括执行失败） |
|---|---|---|
| guided | N6a | N7a |
| guided_units | N6a, N7b, N9b | N4b, N7a |
| dual | 无 | N2a, N3b, N4b, N5b, N6b, N7a, N8a, N9a |

## 引文、格式与验收

| 集合/版本/来源 | 条目 | unique | ambiguous | missing | 显式区间 | 无效包 | 空包 | 截断包 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fresh/baseline/claim | 12 | 10 | 0 | 2 | 0 | 0 | 0 | 0 |
| fresh/baseline/evidence | 31 | 27 | 0 | 4 | 0 | 0 | 0 | 0 |
| fresh/candidate/claim | 12 | 12 | 0 | 0 | 12 | 0 | 0 | 0 |
| fresh/candidate/evidence | 24 | 24 | 0 | 0 | 24 | 2 | 2 | 2 |
| regression/baseline/claim | 12 | 11 | 0 | 1 | 0 | 0 | 0 | 0 |
| regression/baseline/evidence | 16 | 14 | 0 | 2 | 0 | 0 | 0 | 0 |
| regression/candidate/claim | 11 | 11 | 0 | 0 | 11 | 0 | 0 | 0 |
| regression/candidate/evidence | 13 | 13 | 0 | 0 | 13 | 1 | 1 | 1 |

字面unique/ambiguous沿用旧的完整候选枚举；显式区间是模型选ID后程序绑定的位置。即使重复文本有多个字面位置，ID也只指定其所选原始位置；选择是否正确仍须语义核对。多单位引用的包络可能包含额外上下文，不是最短证据跨度。

| 新集抽取验收 | baseline | candidate |
|---|---|---|
| 拆分覆盖≥90% | 未达到 | 未达到 |
| 条件≥95% | 未达到 | 未达到 |
| 零新增错误 | 达到 | 未达到 |
| 原句格式完整且数组非空 | 达到 | 达到 |
| 原句引文存在 | 未达到 | 达到 |
| 引文语义支持100% | 未达到 | 未达到 |
| 证据格式完整且数组非空 | 达到 | 未达到 |
| 证据引文存在 | 未达到 | 达到 |

| 新集关系验收 | 支持≥90% | 反驳≥90% | 不足≥90% | 零执行失败 |
|---|---|---|---|---|
| baseline | 未达到 | 未达到 | 未达到 | 达到 |
| guided | 达到 | 未达到 | 未达到 | 达到 |
| guided_units | 达到 | 未达到 | 未达到 | 达到 |
| dual | 未达到 | 未达到 | 未达到 | 未达到 |

各维度独立验收，不合并通过率。每类只有6条，90%门槛实质要求6/6；这些是工程门槛，不是统计显著性结论。全部语义核对由同一Agent非盲完成，未经独立人工确认。

## 生成成本

| 集合/调用 | 次数 | 输入token | 输出token | 秒 |
|---|---:|---:|---:|---:|
| health/copy | 3 | 159 | 69 | 16.4 |
| regression/candidate_claim | 8 | 3229 | 527 | 165.3 |
| regression/candidate_evidence | 8 | 3678 | 1022 | 394.3 |
| regression/guided | 8 | 2479 | 30 | 12.9 |
| regression/guided_units | 8 | 3022 | 31 | 12.4 |
| regression/dual | 8 | 3518 | 1522 | 775.8 |
| fresh/baseline_claim | 9 | 1739 | 477 | 172.2 |
| fresh/candidate_claim | 9 | 3582 | 559 | 154.8 |
| fresh/baseline_evidence | 18 | 3864 | 1255 | 447.0 |
| fresh/candidate_evidence | 18 | 7894 | 2224 | 831.2 |
| fresh/baseline | 18 | 3296 | 71 | 22.4 |
| fresh/guided | 18 | 5402 | 71 | 20.2 |
| fresh/guided_units | 18 | 6372 | 69 | 17.5 |
| fresh/dual | 18 | 7488 | 3673 | 1356.8 |

生成时间含记录处理，不含模型加载和离线审计；不同提示词/输出预算不作等计算量排名。平均原始logprob保存在逐例材料和summary.json，包含JSON token，不是事实正确概率。原始日志和token轨迹保存在E盘。

## 后续实现边界

1. 保留可独立使用的原文区间解析/绑定函数；候选提示词及kind字段本轮未验证成功。先减少元数据重复呈现、给自由文本设长度界限，验证输出稳定性；这类格式修复不能自动计为语义准确率提升。
2. 把N7暴露的可计算条件交给受检的计算步骤：只有实体、时间、人数、每人剂次及穷尽性都明确时，才据此计算总剂次并比较。现有grounded_validation/arithmetic.py可作为复用起点，但其接入本轮输入的适配尚未实现，不能声称已解决该题型。缺少对应条件与明确对应条件必须一起复验。
3. 对转述、例外、同指和时间关系，先验证每项保留约束；无法可靠拆分的输出应明确标记待复核，不能以多生成条目替代忠实性。模型无法完成与证据本身不足也必须区分。
4. 本轮N/F已经成为已见回归，下一次变更使用另外冻结的新对照，并补独立语义复核后再回到真实新闻。上述后续步骤尚未实施；本轮结论不构成升级默认模型或微调的验证依据。

## 核验与限制

- 22项针对性测试通过；169次调用的实际提示词token、约束schema/掩码、输出token、记录绑定与解析结果已审计。没有重新前向计算全部logits。
- 3/3复制健康检查通过，前后同题token一致。BF16、固定revision、MATH注意力、TF32关闭、greedy、seed42；每次记录后端状态，设备映射沿用上一轮3B。
- 旧报告和结果保留；8条回归的baseline来自上一轮健康MATH记录，只有新集是本轮同期运行的全部版本对照。
- 新集证据与关系版本按冻结顺序轮换；原句因成对去重，实际均先baseline后candidate，并未随机化。每次调用都是独立输入，没有沿用上一题对话。
- 证据抽取做逐条定性核对及位置/格式计数，没有伪造统一证据语义正确率。判定见证ID仍需语义审查，合法JSON不能证明逻辑成立。
- 未进行独立人工盲审、真实新闻复验、长上下文验收；未提交或推送。

原文、所有生成内容、扣分理由、双向见证理由见[逐条核对](CASE_REVIEW.md)。复核：`python scripts/scope_contract_run.py audit`；`python scripts/report_scope_contract.py verify`。
