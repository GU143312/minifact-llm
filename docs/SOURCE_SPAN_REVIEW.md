# 对照原文复核抽取结果

从项目根目录运行以下命令，可为 12 月 4 日已见的 6 条格式样例生成审阅包。仅需项目 Python 环境和本地文件。

```powershell
python scripts/review_source_spans.py --cases data/bounded_validation_20261204.json --output work/source-review.json
```

每条样例的 `judgment_input` 保留原始主张、问题和完整回答。主张和回答各自从 S1 编号，位置是 Python 字符串的左闭右开区间。回答里的“他”“当时”等词需要结合问题和上下文阅读。

要同时查看已归档的改写，可选 `--arm bounded` 或 `--arm old`。每次指定新的输出路径。

```powershell
python scripts/review_source_spans.py --cases data/bounded_validation_20261204.json --audit E:/MiniFact-LLM-runtime/experiments/bounded_validation_20261204/audit.json --arm bounded --output work/bounded-source-review.json
```

`auxiliary_rewrites` 中的每条改写都附有引用的原文片段。先读完整原文，再对照改写核对人名、否定、说话者、时间和例外条件。遇到无法消解的指代或范围，保留 `pending_review`，由审阅者处理。输出记录输入文件的 SHA-256，省略参考标签与研究者评分。

两侧分别记录抽取状态。`available` 表示有改写可复核，`no_facts` 表示合法输出为空，`missing_output` 表示审计中没有该项。生成中断和格式无效分别标为 `incomplete_output` 和 `invalid_output`。这几种状态都保留完整原文。样例仅用于回归检查，新的准确率评估需要另行冻结未见样例。
