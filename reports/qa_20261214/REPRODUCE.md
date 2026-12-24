# 原问答扩展的复核和使用

2026-12-14 北京时间。内部锁的时间为 UTC。与[第一项](../direct_20261214/REPRODUCE.md)共用基础运行库，与[第二项](../transfer_20261214/REPRODUCE.md)共用已验证的测量和重放程序。所有命令以仓库根目录为起点。这里的 `publish` 仅在本机生成研究记录，不向仓库、排行榜或其他服务发布。

## 复算已公开的匿名结果

使用 Python 3.11、NumPy 2.4.6 和本仓库的研究代码。从已经匿名化的分数与判决出发，可以重选开发入围方法、重新套用固定界限、核实各分母以及风险变化和区间。该层不重新运行神经网络，不需要上游原文和 E 盘。完整性检查还要核对前两项的文件锁。SHA-256 只能检测与记录不符的修改，不能证明原始数据或研究结论本身必然正确。

```powershell
python -X utf8 -m qa_study.release replay
python -X utf8 -m qa_study.dashboard
python -X utf8 -m qa_study.control replay
python -X utf8 -m qa_study.secondary verify
python -X utf8 -m qa_study.routes replay
python -X utf8 -m qa_study.fallback replay
python -X utf8 -m qa_study.bundle verify
python -X utf8 -m unittest discover -s tests -p "test_qa_*.py"
```

还可以独立使用带 SciPy 的另一个 Python 环境核验。从 CSV 重新统计逐题正误和风险事件，配对检验调用 `scipy.stats.binomtest`，分别以 Beta 分位数求新增的上界与挽回的下界，取差与原来的二项反演结果逐项对照。命令为 `python -X utf8 -m qa_study.independent_check direct transfer qa`。三项都用 SciPy 1.16.3 逐一核对，合计 19 份配对摘要，47 个单侧上界，最大绝对差小于 1.6 × 10⁻¹⁵。主程序不依赖该包。

总览是单文件离线页面。所有数据来自三个项目内部的匿名账本。只有包含真、假两类的组别报告准确率。每次只展示本组预先实际测过的方法，按改对、改错、新增和挽回等筛选可导出 CSV。材料变化的整对结果在较晚新闻报告单列。

## 用新问答试跑

只用于本机实验。模型权重、读出系数和运行版本登记保存在 E 盘。用 UTF-8 保存 `qa.json`。示例为虚构材料。

```json
[
  {
    "id": "trial-01",
    "text": "The museum received 75 visitors on Saturday.",
    "context": {"claim_date": "2025-04-07"},
    "evidence": [
      {"question": "When did the visitors arrive?", "answer": "The museum received 30 on Saturday and 45 on Sunday."}
    ]
  }
]
```

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
& $py -X utf8 -m qa_study.predict --input qa.json --output qa-result.json
```

输出路径须空闲。D 为 3B 原文判决，C 为混合训练的外部分类器。只有额外方案通过开发筛选时才输出 H。`c_score` 和 `h_score` 是用于判决的连续分数，不能作为概率。真实证据列表必须非空。删证据步骤用于内部参照，调用方无需另传空列表。系统没有引入联网检索。

## 本地原始测量的重放顺序

需要本批次已有的第一、二项原始文件、上游 AVeriTeC、历史排除清单、模型环境及旧开发测量。模型只见无标签输入，评分键另存。制作数据时需要作者标签来平衡两类，不能把目录隔离当作第三方盲测。重跑只能在原始记录一致时继续。创建全新实验需要隔离的归档和重新登记，不能复用旧的时间戳。除 4B 专用进程外使用原 Transformers 4 环境。

```powershell
$base = 'E:/MiniFact-LLM-runtime'
$py = "$base/.venv/Scripts/python.exe"
$env:HF_HOME = "$base/hf-home"
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_PROGRESS_BARS = '1'
function Invoke-MiniFactQaReader {
  param([string] $Module, [string] $Mode)
  $previous = $env:PYTHONPATH
  try {
    $env:PYTHONPATH = "$base/dependencies/direct-transformers5"
    & $py -X utf8 -m $Module $Mode
    if ($LASTEXITCODE -ne 0) { throw 'QA reader failed' }
  } finally { $env:PYTHONPATH = $previous }
}
& $py -X utf8 -m qa_study.data --write
& $py -X utf8 -m qa_study.develop register
Invoke-MiniFactQaReader -Module qa_study.develop -Mode blank
& $py -X utf8 -m qa_study.develop develop
& $py -X utf8 -m qa_study.develop verify
& $py -X utf8 -m qa_study.trial register
& $py -X utf8 -m qa_study.control write
& $py -X utf8 -m qa_study.trial D
& $py -X utf8 -m qa_study.trial NLI
Invoke-MiniFactQaReader -Module qa_study.trial -Mode 4B
& $py -X utf8 -m qa_study.trial commit
& $py -X utf8 -m qa_study.trial replay
& $py -X utf8 -m qa_study.review blind
& $py -X utf8 -m qa_study.local_files forms
```

重放从原始输入和已归档模型测量重建判决。`trial audit-D` 及 `trial audit-NLI` 分别重新检验记录、输入投影与模型设置。4B 步骤重建原提示和 token 序列，已存测量通过校验时不会重新生成。不得将重复读取缓存的次数当作新的实验次数。

## 核对和归档

本机归档相对路径为 `experiments/transfer_20261214/qa_20261214`。`review` 目录包含两个次序独立的本地阅读包和项目的一份阅读记录。先核对全部判决已锁，隐藏答案阅读无标签材料。`agent.tsv` 依次为匿名号、判断、所用证据位置、是否见直接判决、理由。只允许真、假、材料不足或歧义四种关系，见[核对规则](../../docs/DIRECT_REVIEW.md)。核对结论不更新模型或上游标签。双人核对可用两个包交回的 JSON 独立检查，命令为 `python -m qa_study.review check --files A.json B.json`。

```powershell
& $py -X utf8 -m qa_study.review freeze
& $py -X utf8 -m qa_study.score open
& $py -X utf8 -m qa_study.score replay
& $py -X utf8 -m qa_study.release publish
& $py -X utf8 -m qa_study.local_files dataset
& $py -X utf8 -m qa_study.dashboard
& $py -X utf8 -m qa_study.secondary write
& $py -X utf8 -m qa_study.delivery
```

正式结果固定后另做[回退探索](../../docs/QA_FALLBACK.md)。首次计算依次用 `python -m qa_study.fallback register`、`python -m qa_study.fallback calculate`、`python -m qa_study.routes write`。前两步只使用旧开发分数，最后一步只追溯正式判决的实际来源。已有记录直接执行上面的 replay。

交付压缩包位于本次归档的 `delivery` 目录。`packets.json` 只作模型输入，使用中性编号关联 `scoring/key.json`。在本机保留上游题目、核对理由、评分键、测量、模型向量和权重。在仓库保留筛选依据、匿名分数、判决、核对汇总及可重复的统计计算。

## 跨来源的本地数据包

[合并程序](../../qa_study/delivery.py)读取三份原始分发包，逐题校验内容摘要和键，一并保留各自的来源说明。合并包 `MiniFact_1819_news_300_pairs.zip` 解压后有两个标准输入文件。新闻使用 `news.json`，成对对照使用 `controls.json`，两者各自的参考数据在 `scoring` 目录下。发给模型前只取需要的输入文件，避免暴露答案和结果页。所有题已计分，今后可做回归。

使用压缩包中的[独立计数脚本](../../qa_study/portable_score.py)只需 Python 3.11 标准库。先用 `python score.py verify` 校验文件、编号、逐题摘要、分组和成对关系。已有模型输出后执行 `python score.py news --predictions news_predictions.json` 或 `python score.py controls --predictions pair_predictions.json`。每项需要 `id` 和 `verdict`，用 `--field C` 可改读 C 列。脚本不会合并不同来源的准确率，缺失和重复编号均报错。配对统计区间和复核仍用项目中的完整方法。

## 本地交付检查

- 合并包 SHA-256 为 `d133c1c35968c6f0fcf32ea47bb1ece7e5f8144fbba5d8b60c5db1dacc0bb9e2`。从解压副本用 `python -I -S score.py verify` 复核 1,819 条新闻和 600 个成对输入。对 D、C 分别核实七个新闻分组的全部点计数。对 D、C、S 核实两种对照的整对正确数。三份来源分发包独立保留。
- 离线总览在 Edge 宽度 1,360 和 390 像素各验证了 9 个样本组、19 种实际比较、5 个重点入口、翻页和 CSV 导出。额外反例 H 对 D 的严格漏报上界显示为 +0.0206 个百分点，避免按一位小数显示为零。两份核对页面分别遍历 60 题，未代替人工填写或提交。
- 两个新增本机判断入口各用 6 条旧开发材料复核。每条的三种判决与记录一致，两个连续分数与原测量的绝对差不超过 10⁻¹⁰。用 `python -X utf8 -m unittest discover -s tests -v` 执行全套检查时，指定了本地已有的分词器缓存，614 项通过、0 项跳过。`node --test tests/annotation_app.test.cjs` 另有 7 项通过。
