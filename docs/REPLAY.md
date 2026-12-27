# 复算 MiniFact 的公开实验

[项目首页](../README.md) · [阶段报告](../reports/NEWS_VERIFICATION_20261223.md) · [完整历史目录](https://github.com/GU143312/minifact-llm/tree/1ffc2f3e11a626a0de00b9d36424fcbe880265bf)

在仓库根目录使用 Python 3.11。快速检查不需要显卡、模型权重或 Git 历史。完整公开复算会重算统计量、核对表格与清单，不能重建没有公开的模型推理、人工审核或原文。

## 从一个结果开始

```bash
python scripts/replay.py check
python -m pip install -r requirements/data.txt
python scripts/verify_research_archive.py
```

第一条逐一核对 2,130 个文件的 SHA-256。最后一条复核早期归档的 154 个文件，重建两份复核材料。在 200 条新闻中，双角色流程相对直判改对 18 条、改错 44 条。完整的四格计数见输出的 `paired_news.all`。

## 复算指定阶段

使用新的 Python 3.11 环境和 Node.js 24。以下安装命令与 CPU 测试工作流一致。

**逐字节复算请使用 Windows x64、Python 3.11.9 和 NumPy 2.4.6。** [原实验说明](../reports/accuracy_20261214/REPRODUCE.md)记录了数值环境。重新拟合校准器时，其他平台的浮点输出可能造成 `pairs.csv` 不同。严格复算保留原始比较规则。Windows 任务使用 Haswell 内核和单线程 OpenBLAS。Ubuntu 另用[同机对照](../tests/layout/compare_accuracy.py)在迁移前、后各重新拟合一次，逐字节比较四个输出文件，并单独核对原表的全部判决及改对、改错记录。

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.10.0
python -m pip install -r requirements/data.txt -r requirements/source-isolation.txt transformers==4.57.6 numpy==2.4.6
python scripts/replay.py verify --stage record --stage repair
```

省略 `--stage` 会按下表顺序执行全部公开检查。每次在空的临时目录中重建旧路径。命令失败会返回非零退出码。要保留目录或执行其他历史命令，请使用下节的 `prepare`。

| 阶段 | 核对内容 | 源码 | 记录 |
| --- | --- | --- | --- |
| `archive` | 200 条新闻配对计数、两份复核材料 | [归档检查](../experiments/archive/scripts/verify_research_archive.py) | [早期归档](../reports/research_archive_20261212/README.md) |
| `mechanism` | 双角色流程和对照 | [机制](../experiments/mechanism_study/) | [复算](../reports/mechanism_20261213/REPRODUCE.md) |
| `accuracy` | 开发选择、结果与边界 | [准确率](../experiments/accuracy_study/) | [复算](../reports/accuracy_20261214/REPRODUCE.md) |
| `direct` | 直接核验与原文复核 | [直判](../experiments/direct_study/) | [复算](../reports/direct_20261214/REPRODUCE.md) |
| `transfer` | 跨来源核验 | [迁移](../experiments/transfer_study/) | [复算](../reports/transfer_20261214/REPRODUCE.md) |
| `qa` | 问答材料和配对输入 | [问答](../experiments/qa_study/) | [复算](../reports/qa_20261214/REPRODUCE.md) |
| `evidence` | 材料选择和错误来源 | [证据](../experiments/evidence_study/) | [复算](../reports/evidence_20261214/REPRODUCE.md) |
| `retrieval` | 检索与判断对照 | [检索](../experiments/retrieval_study/) | [复算](../reports/retrieval_20261215/REPRODUCE.md) |
| `alignment` | 条件对齐和支持范围 | [对齐](../experiments/alignment_study/) | [复算](../reports/alignment_20261216/REPRODUCE.md) |
| `essential` | 新闻与科学主张的风险统计 | [必要证据](../experiments/essential_study/) | [复算](../reports/essential_20261217/REPRODUCE.md) |
| `grounding` | 依据、配对风险和报告数字 | [依据](../experiments/grounding_study/) | [复算](../reports/grounding_20261221/REPRODUCE.md) |
| `record` | 匿名记录和逐题计数 | [记录](../experiments/record_study/) | [复算](../reports/record_20261222/REPLAY.md) |
| `repair` | 补查、删句、数字干预和漏检风险 | [补证](../experiments/repair_study/) | [复算](../reports/repair_20261223/REPLAY.md) |

## 使用原命令与导入路径

旧实验将源文件、配置名和目录层级写入了执行协议。有的入口还会验证报告中相对链接的目标。直接在新目录运行这些文件会改变解析路径。先在**全新的目录**中恢复原布局。

```bash
python scripts/replay.py prepare work/replay
cd work/replay
python scripts/next_eval.py check --bundle data/next_eval_v2
python -I -X utf8 -B repair_study/crosscheck.py
python -X utf8 -B -m repair_study.verify
```

这里可以按原文运行旧版文档中的命令与 Python 导入。请将自己的输出保存到独立位置。工具拒绝覆盖已有目录，再次准备时请另选名称。公开清单不含本地运行文件。需要冻结记录时，应在隔离的复算目录中按原协议单独提供。不要将这些输入加入 Git。

历史报告的字节和链接原样保留。浏览网页时可在[固定版本的报告目录](https://github.com/GU143312/minifact-llm/tree/1ffc2f3e11a626a0de00b9d36424fcbe880265bf/reports)打开旧链接，或在复算目录中阅读。受控 FP16 比较的 [Notebook](../notebooks/controlled_comparison.ipynb) 仍然检出原实验提交 `8376eef`，运行它需要 GPU 和模型下载。

## 测试与维护

在当前仓库根目录运行以下命令。第一条覆盖目录迁移与错误处理，第二条在临时副本中执行原有的 Node.js 和 Python 测试。缺少本机分词器或历史冻结记录时，原测试会明确标明相关可选项。完整工作流见 [CI](../.github/workflows/tests.yml)。

```bash
python -m unittest discover -s tests/layout -v
python scripts/replay.py test
python scripts/replay.py verify
```

[目录映射](../configs/replay.json) 将原相对路径映射到目前的源码位置。[清单](../configs/replay.sha256) 来自公开提交 `1ffc2f3`，只包含该版本原件。构建程序[逐项核对并复制](../src/minifact/workspace.py)，未列入清单的文件不会进入复算目录。配置、脚本和研究代码只保存一份，更新过的入口及导航文件在 [archive](../experiments/archive/) 保留原版。

新增研究请使用新文件。需要演进已有实现时，先保留已发布字节，并调整对应的路径映射。不要为消除校验错误而重写历史摘要。
