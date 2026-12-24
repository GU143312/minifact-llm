# 复算与本机运行

本轮使用北京时间 2026-12-14。记录文件中的时间为 UTC。公开复算只需要匿名表，不需取得新闻原文、人员资料或 GPU。完整重做依赖本机数据缓存、历史曝光账本和权重。**不要用同一组已评分的新闻再次选方法。**

## 只核对公开结果

在仓库根目录使用 Python 3.11 和 NumPy。原始数值环境为 Python 3.11.9、NumPy 2.4.6。

```powershell
python -X utf8 -m direct_study.replay
python -X utf8 -m direct_study.transitions
python -X utf8 -m direct_study.dashboard
python -X utf8 -m direct_study.audit_review
python -X utf8 -m direct_study.bundle verify
python -X utf8 -m unittest discover -s tests -p "test_direct*.py"
```

第一条重算开发入选顺序、判决变化、分类分母、配对区间、风险上界、各子组准确率和耗时汇总。第二条核对分数、实际终判和各类改判来源。第三条重新生成离线页内容并逐字节核对。这些命令无法证明上游标签正确、模型没有见过公开题目，或人工审核已经通过。相同环境下才进行浮点与文件的严格比较。

## 本机直接试用

这是可选实验接口，不会改变 MiniFact 原有流程。使用本机已导出的分类器系数，模型全程离线，输入文件不要带答案。下面用一个虚构的图书馆例子演示格式。

```json
[
  {
    "id": "sample-01",
    "text": "The new library opened in May.",
    "context": {"claim_date": "2023-06-01"},
    "evidence": [{"question": "When did the library open?", "answer": "It opened on May 17, 2023."}]
  }
]
```

保存为 UTF-8 的 `news.json`，给输出指定新文件名。证据也可以是纯字符串的列表，程序会添加与本轮相同的通用问题。上下文可选，只接受 speaker、claim_date、location_ISO_code。

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
& $py -X utf8 -m direct_study.predict --input news.json --output news-result.json
```

每项返回 3B 原判、实验判定、未校准线性分值、是否沿用原判和超长递延的文本推断对数。不能把分值当成真实概率。输入与中间结果按摘要缓存在 E 盘，本机使用同样的数据时会核验并复用。首次使用会串行装载三个本地模型，建议批量比较。已完成的输出不会被覆盖。

## 环境与数据位置

- 本机根目录为 `E:/MiniFact-LLM-runtime`。运行结果在 `experiments/direct_20261214`，原始公开数据在 `datasets/external_20261214`，较大的中间结果、权重和依赖不加入仓库。旧环境使用 torch 2.10.0+cu128、transformers 4.57.6、accelerate 1.15.0 和 tokenizers 0.22.2。Qwen2.5 系列沿用旧检查点。NLI 用 MoritzLaurer 的 DeBERTa-v3-large-mnli-fever-anli-ling-wanli，FP32。
- Qwen3.5-4B 使用独立依赖目录 `dependencies/direct-transformers5`，transformers 5.27.1、tokenizers 0.23.3。读取[官方模型](https://huggingface.co/Qwen/Qwen3.5-4B)的纯文本部分，BF16、SDPA MATH，关闭思考模式及可选在线内核。离线初测时缺少 FLA 内核，随后使用本地 PyTorch 实现。另一次初测发现纯文本配置没有旧版的提交号属性，改由固定快照路径和文件摘要核实。旧版生成库不兼容新版 Transformers，因此拆分执行环境。上述调整均发生在正式读出前。没有下载或执行 9B 的权重。
- [原始 LIAR 压缩包](https://www.cs.ucsb.edu/~william/data/liar_dataset.zip) 位于 `datasets/liar/liar_dataset.zip`。程序核对 SHA-256，依据[作者文件锁](../../direct_study/sources.json)取得两版扩展材料和 QuanTemp。第 2 版只做对齐检查。AVeriTeC 和旧池依赖[上轮库存审计](../accuracy_20261214/DATA_BUDGET.md)。全量核查稿、原始发表地址、历史信用和党派字段都不提供给模型。
- [模型清单](../../direct_study/models.json)记录候选快照，实际执行以 [runs.json](runs.json) 为准。[cohort.json](cohort.json) 记录分层和输入摘要。[selection.json](selection.json) 记录最终方案与系数摘要。本地 `delivery/linear_head.json` 存放系数。文件锁和日志可核验本机执行顺序。记录由本项目内部保管。

## 在原环境核查或重新构建

已有的本机归档不要清空。以下命令示意完整依赖顺序。原始快照和旧实验须先就位。对已有阶段，运行器会校验并重放保留的记录，缺少时才执行未完成的步骤。完整新建时应在隔离的工作副本中保留历史依赖。按小时运行的任务不要并行争用同一块显卡。

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_PROGRESS_BARS = '1'
$env:HF_HOME = 'E:/MiniFact-LLM-runtime/hf-home'
function Invoke-NewReader {
  param([string[]] $ReaderArgs)
  $prior = $env:PYTHONPATH
  try {
    $env:PYTHONPATH = 'E:/MiniFact-LLM-runtime/dependencies/direct-transformers5'
    & $py -X utf8 -m direct_study.reader @ReaderArgs
    if ($LASTEXITCODE -ne 0) { throw 'Reader failed' }
  } finally { $env:PYTHONPATH = $prior }
}
& $py -X utf8 -m direct_study.fetch
& $py -X utf8 -m direct_study.prepare --write
& $py -X utf8 -m direct_study.baseline open
& $py -X utf8 -m direct_study.develop register base
& $py -X utf8 -m direct_study.entailment open
Invoke-NewReader -ReaderArgs @('open','Q4','R4')
& $py -X utf8 -m direct_study.reader open Q7
& $py -X utf8 -m direct_study.develop compare base
& $py -X utf8 -m direct_study.develop freeze base
& $py -X utf8 -m direct_study.diagnostics
& $py -X utf8 -m direct_study.predict --export-head
```

本轮满足入选条件后才有以下步骤。在已有记录上也可将三种推理入口的 `final` 换成 `audit`，只重建输入并核对存档。

```powershell
& $py -X utf8 -m direct_study.baseline final
& $py -X utf8 -m direct_study.entailment final
Invoke-NewReader -ReaderArgs @('final','Q4','R4')
& $py -X utf8 -m direct_study.finalize commit
& $py -X utf8 -m direct_study.review
```

先封存预测，再由一名 Agent 在不知道逐条答案和预测的情况下按[核对规则](../../docs/DIRECT_REVIEW.md)阅读材料并单独留档。此步骤涉及独立判断，不能通过再跑程序生成同一份核对记录。本机重放可使用已封存的 `review/agent.tsv`。错配检查独立于筛选，只处理开发题。以下为串行重建顺序。实跑时错配在 05:13 登记，05:48 封存正式预测后启动错配运算，05:53 封存 Agent 核对并进行正式评分，06:03 完成错配评分。以上为北京时间。

```powershell
& $py -X utf8 -m direct_study.adequacy freeze
& $py -X utf8 -m direct_study.swap register
& $py -X utf8 -m direct_study.swap D
& $py -X utf8 -m direct_study.swap NLI
$prior = $env:PYTHONPATH
try {
  $env:PYTHONPATH = 'E:/MiniFact-LLM-runtime/dependencies/direct-transformers5'
  & $py -X utf8 -m direct_study.swap newer
} finally { $env:PYTHONPATH = $prior }
& $py -X utf8 -m direct_study.swap score
& $py -X utf8 -m direct_study.finalize score
& $py -X utf8 -m direct_study.adequacy summary
& $py -X utf8 -m direct_study.publish
& $py -X utf8 -m direct_study.audit_review --export
& $py -X utf8 -m direct_study.delivery
```

单独复算正式得分使用 `python -X utf8 -m direct_study.finalize replay`。它会从已审计的模型信号重算终判，核对两批预测锁再接入金标。这里的重放不声称重新运行每一次神经网络前向计算。

实机另取两种开发来源各三条，覆盖低分、高分和回退区。用独立命令行入口重新计算，六条的 D 与 C 判决均与主程序一致，两条回退，分数按绝对误差 1e−10 检查。离线结果页在 Edge 的 1,360 和 390 像素宽度下通过切组、筛选与本地加载检查。A、B 两包均逐页载入了 60 条核心题和 40 条补充题，没有填写任何人工结果。
