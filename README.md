# MiniFact-LLM

**事实分解何时有益，何时有害？大语言模型事实核验中依赖关系的保留与利用研究**

*When Does Claim Decomposition Help or Hurt Fact Verification? Investigating the Preservation and Utilization of Inter-Claim Dependencies in Large Language Models*

[两轮预实验简报](reports/DECOMPOSITION_PILOT.md) · [研究计划](docs/RESEARCH_PLAN.md) · [项目进展](reports/STATUS.md) · [复算指南](docs/REPLAY.md)

把一句话拆开，模型可以逐项查证。但如果几项事实受同一条规则约束，模型还能判断出**哪些条件彼此冲突**吗？

## 研究进展

截至 2026 年 12 月 27 日，我们完成了检索与判断的交叉对照（E1、E2），并在固定证据下做了两轮事实分解预实验（E3）。

**拆分后重读完整证据，未见稳定收益。** 在两套中文合成题上，相比整句直判，Qwen3.5-4B 的准确率在第一轮下降 4.01 个百分点，在第二轮上升 0.69 个百分点。两轮题目和提示不同，数值只用于各轮内部比较。

**总分提高，仍可能漏掉关键矛盾。** 第二轮中，汇总时只提供原句和分项证据摘要，答对数从直判的 190 增至 248（共 576 题）。但在必须合看三项才能反驳的 32 道题里，这种方法只识别出 1 道。[查看比较条件、区间与局限](reports/DECOMPOSITION_PILOT.md)

## 为什么要保留事实之间的关系？

假设三个部门的预算各为 90 万元或 105 万元。待核验的说法是“三个部门的预算都达到了 105 万元”。除了各自的可选金额，我们只知道总额上限。

| 给定证据 | 单独问任一部门是否达标 | 问任意指定两部门是否都达标 | 问三个部门是否都达标 |
| --- | --- | --- | --- |
| 总额不超过 300 万元 | 证据不足 | 证据不足 | **反驳** |
| 总额不超过 315 万元 | 证据不足 | 证据不足 | **证据不足** |

两个部门各拿 105 万元，另一个拿 90 万元，合计恰好 300 万元。三个部门都达标则需要 315 万元。上限提高到 315 万元后，三个部门可以都达标，也可以都只拿 90 万元。

两行的单项和两两判断完全相同，整句答案却不同。如果汇总时只看到这些标签，就无法区分这两种情况。若汇总时还能读到总额上限，我们就可以进一步检查模型有没有用对这条信息。

## 研究问题

| 研究问题 | 如何检验 |
| --- | --- |
| **RQ1　哪些依赖关系会改变分解的效果？** | 在同一道题上比较直判和分解，再看独立事实、一般依赖和高阶共享约束三组的变化有何不同。 |
| **RQ2　模型保留并使用了哪些关系信息？** | 改变约束适用的对象，观察相关主张能否正确改判、无关主张能否保持稳定。再比较分解前后的内部表征。 |
| **RQ3　怎样选择核验方式和分解粒度？** | 在相近计算预算下，比较整句核验、逐项核验和按依赖关系分组核验。 |

## 从新闻核验到事实分解

早期的 [200 条新闻对照](reports/mechanism_20261213/REPORT.md)中，先抽取再核验相对直判改对 18 条、改错 44 条。在另一组[给定分句的开发题](reports/STATUS.md)上，分开核验反而答对了更多题。两组实验的证据、题目和流程不同。E3 因此固定同一道题的证据，考察改变核验方式会怎样影响答案。

[新闻系统的验收条件](reports/repair_20261223/GOALS.md)仍然独立适用。合成题上的探索性结果不能直接用来决定是否替换新闻核验流程。

## 从哪里开始

| 想做什么 | 入口 |
| --- | --- |
| 理解研究设计和评估条件 | [研究计划](docs/RESEARCH_PLAN.md) · [新闻实验记录](reports/NEWS_VERIFICATION_20261223.md) |
| 阅读核验流程 | [主张与跨度](src/minifact/claims/) · [核验流程](src/minifact/pipeline/) · [运行与置信度](src/minifact/runtime/) · [评估](src/minifact/evaluation/) |
| 查看诊断和关系分析 | [流程诊断](src/minifact/diagnostics/) · [关系](src/minifact/relations/) · [语义](src/minifact/semantics/) |
| 查看已归档的实验材料 | [分阶段研究](experiments/) · [数据](data/) · [配置](configs/) · [历史报告](reports/) |
| 复算历史版本 | [分阶段命令与环境](docs/REPLAY.md) · [附加依赖](requirements/) · [测试](tests/) · [受控比较 Notebook](notebooks/controlled_comparison.ipynb) |

## 复算历史新闻结果

在仓库根目录使用 Python 3.11。下面的检查无需显卡或模型权重。

```bash
python -m pip install -r requirements/data.txt
python scripts/verify_research_archive.py
```

这条命令不包含 E3 预实验。脚本核对[早期归档](reports/research_archive_20261212/README.md)，复算 200 条新闻的逐题变化并重建两份复核材料。输出中的 `paired_news.all.repaired` 应为 18，`paired_news.all.regressed` 应为 44。

历史协议依赖固定的源码路径和文件摘要。要运行旧脚本或复用旧版导入，先执行 `python scripts/replay.py prepare work/replay`，再进入 `work/replay`。该命令只复制通过校验的公开文件，拒绝覆盖现有目录。完整 CPU 环境和各阶段的复算命令见[复算指南](docs/REPLAY.md)。

[数据来源与筛选](data/next_eval_v2/README.md) · [AVeriTeC 派生数据许可](data/improvement/NOTICE.md) · [Qwen2.5-3B 模型卡](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) · [贡献与合入流程](docs/REPOSITORY_SETTINGS.md)
