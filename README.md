# MiniFact-LLM

**事实分解何时有益，何时有害？大语言模型事实核验中依赖关系的保留与利用研究**

*When Does Claim Decomposition Help or Hurt Fact Verification? Investigating the Preservation and Utilization of Inter-Claim Dependencies in Large Language Models*

MiniFact-LLM 研究大语言模型如何核验包含多项事实的复杂主张。拆开核验便于逐项查证。但当几项事实受同一个条件约束时，模型还能判断它们能否**同时成立**吗？

[研究设计](docs/RESEARCH_PLAN.md) · [当前进展](reports/STATUS.md) · [新闻核验实验](reports/NEWS_VERIFICATION_20261223.md) · [复算指南](docs/REPLAY.md)

## 为什么逐项判断正确，整句仍可能判错？

假设三个部门的预算各为 90 万元或 105 万元。待核验的说法是“三个部门的预算都达到了 105 万元”。除了各自的可选金额，我们只知道总额上限。

| 给定证据 | 单独问任一部门是否达标 | 问任意指定两部门是否都达标 | 问三个部门是否都达标 |
| --- | --- | --- | --- |
| 总额不超过 300 万元 | 证据不足 | 证据不足 | **反驳** |
| 总额不超过 315 万元 | 证据不足 | 证据不足 | **证据不足** |

两个部门各拿 105 万元，另一个拿 90 万元，合计恰好 300 万元。三个部门都达标则需要 315 万元。上限提高到 315 万元后，三个部门可以都达标，也可以都只拿 90 万元。

这个例子区分了**保留**和**利用**。如果汇总时只收到逐项和两两判断的标签，两种情况就无法区分。如果汇总时仍能看到原始证据，就要检验模型是否真的用到了总额限制。

## 研究问题

| 问题 | 关键比较 |
| --- | --- |
| **RQ1　何时有益，何时有害？** | 固定证据，比较整句直判和分解核验。区分可独立核验的事实与受共同条件约束的事实，检查关系在哪一步可能丢失。 |
| **RQ2　保留的关系是否影响判断？** | 交换约束适用的对象，再对模型内部的关系表征做干预。检验相关主张的判断是否按预期变化，无关主张的判断是否保持稳定。 |
| **RQ3　哪些主张需要联合核验？** | 在相同预算下比较逐项汇总、全部联合核验和按需补回共同约束，统计改对和新增错误。 |

## 已有实验说明了什么？

- **双角色流程有得有失。** 在 200 条新闻上，同一 3B 模型直判答对 144 条，先抽取再核验答对 118 条，改对 18 条、改错 44 条。终判仍能看到原文和证据。即使只添加空的分析结构，正确数也降至 135 条。[逐题分析与对照](reports/mechanism_20261213/REPORT.md)
- **给定分句后，模型更容易识别证据不足。** 在一组开发题中，4B 和 9B 模型分别核验两个分句再合并，均比直接判断整句答对更多。324 个变体来自事后挑选的 9 个事件，分句由实验提供，自动分解的效果仍待验证。[开发样本与结果](reports/STATUS.md)
- **证据和判断需要分开测。** 在另一项新闻实验中，同时补查材料并更换判断方法后，两批各 400 条的题分别多答对 19 条和 7 条，但把反例判真的次数也分别增加了 3 次和 2 次。[补证实验](reports/repair_20261223/REPORT.md)

“准确率超过 80% 且不增加漏检风险”仍用于[新闻系统验收](reports/repair_20261223/GOALS.md)。论文研究关注分解的效果如何随依赖关系变化。上述实验尚未直接验证这一点。

## 从哪里开始

| 想做什么 | 入口 |
| --- | --- |
| 理解研究设计和评估条件 | [研究计划](docs/RESEARCH_PLAN.md) · [新闻实验记录](reports/NEWS_VERIFICATION_20261223.md) |
| 阅读核验流程 | [主张与跨度](src/minifact/claims/) · [核验流程](src/minifact/pipeline/) · [运行与置信度](src/minifact/runtime/) · [评估](src/minifact/evaluation/) |
| 查看诊断和关系分析 | [流程诊断](src/minifact/diagnostics/) · [关系](src/minifact/relations/) · [语义](src/minifact/semantics/) |
| 核对实验和原始输入 | [分阶段研究](experiments/) · [数据](data/) · [配置](configs/) · [历史报告](reports/) |
| 复算历史版本 | [分阶段命令与环境](docs/REPLAY.md) · [附加依赖](requirements/) · [测试](tests/) · [受控比较 Notebook](notebooks/controlled_comparison.ipynb) |

## 复算历史结果

在仓库根目录使用 Python 3.11。下面的检查无需显卡或模型权重。

```bash
python -m pip install -r requirements/data.txt
python scripts/verify_research_archive.py
```

脚本核对[早期归档](reports/research_archive_20261212/README.md)，复算 200 条新闻的逐题变化并重建两份复核材料。输出中的 `paired_news.all.repaired` 应为 18，`paired_news.all.regressed` 应为 44。

历史协议依赖固定的源码路径和文件摘要。要运行旧脚本或复用旧版导入，先执行 `python scripts/replay.py prepare work/replay`，再进入 `work/replay`。该命令只复制通过校验的公开文件，拒绝覆盖现有目录。完整 CPU 环境和各阶段的复算命令见[复算指南](docs/REPLAY.md)。

[数据来源与筛选](data/next_eval_v2/README.md) · [AVeriTeC 派生数据许可](data/improvement/NOTICE.md) · [Qwen2.5-3B 模型卡](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) · [贡献与合入流程](docs/REPOSITORY_SETTINGS.md)
