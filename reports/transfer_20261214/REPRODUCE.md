# 较晚新闻和证据对照的复核说明

本机以 2026-12-14 北京时间记录。JSON 的时间戳是 UTC。代码与[上一项](../direct_20261214/REPRODUCE.md)共用 Python 3.11.9、NumPy 2.4.6 和模型环境。完整复算依赖仓库根目录。评分不联网，旧标签与模型权重留在 E 盘。

## 直接检查研究结果

```powershell
python -X utf8 -m direct_study.bundle verify
python -X utf8 -m transfer_study.release replay
python -X utf8 -m transfer_study.dashboard
python -X utf8 -m transfer_study.bundle verify
python -X utf8 -m unittest discover -s tests -p "test_transfer*.py"
```

这些入口不需要 GPU。复算从[开发集匿名分数](development_scores.json)、独立组匿名判决、分类分数与分组编号开始，核实按开发集结果选出的唯一方案，检查阈值对应的终判，重算两种漏检、误报、配对区间、整体与子组、材料核对和耗时。无法从匿名表复原神经网络读到的每一个片段、证明上游每条结论都正确，或验证模型从未在预训练中接触公开事件。

## 在当前机器上试用

只用于实验对照。有意义的输入应给出一条可核查陈述和尽可能完整的英文证据。按下例将新材料保存成 UTF-8 编码的 `news.json`。例子是虚构的，不在测试集中。

```json
[
  {
    "id": "museum",
    "text": "The museum admitted 800 people on Sunday.",
    "context": {"claim_date": "2025-04-07"},
    "evidence": [
      {"question": "How many people entered on Sunday?", "answer": "The museum admitted 800 visitors over the whole weekend, including 350 on Sunday."}
    ]
  }
]
```

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
& $py -X utf8 -m transfer_study.predict --input news.json --output comparison.json
```

输出位置必须是新文件。输入也接受段落字符串列表，背景可选，只允许 speaker、claim_date 和 location_ISO_code。须删除真值、解释标签和其他额外字段。模型和特征缓存位于 E 盘，首次运行会依次装载所需模型。`baseline` 是 D，`previous` 是 C，`challenger` 是 S。两个分数都没有校准为概率。若输出有 `support_question` 和 `conflict_question`，后者的 SUPPORTED 是指对“有明确冲突吗”作肯定回答，方向与对原句的支持相反。应以各终判字段读取比较结果。没有改变原程序的默认入口。

## 从本机记录重放

先确认上一项的开发数据、选择、原始资料、模型、前向记录和错配对照齐全。不可通过删除旧文件或重新抽取评分样本来修复不一致。以下命令以现有工作目录为起点。完整重做须在另一个隔离运行目录先准备原有依赖与先前研究的锁。登记文件含时间及上一层摘要，重建时应核实这些依赖。程序有固定的本次选择和批次校验，命令用于本机同一批次的核查与断点续跑。

```powershell
$base = 'E:/MiniFact-LLM-runtime'
$py = "$base/.venv/Scripts/python.exe"
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_PROGRESS_BARS = '1'
$env:HF_HOME = "$base/hf-home"
function Invoke-TransferReader {
  param([string[]] $ReaderArgs)
  $prior = $env:PYTHONPATH
  try {
    $env:PYTHONPATH = "$base/dependencies/direct-transformers5"
    & $py -X utf8 -m $ReaderArgs[0] $ReaderArgs[1]
    if ($LASTEXITCODE -ne 0) { throw 'Transfer reader failed' }
  } finally { $env:PYTHONPATH = $prior }
}
& $py -X utf8 -m transfer_study.materials
Invoke-TransferReader -ReaderArgs @('transfer_study.readers','register')
Invoke-TransferReader -ReaderArgs @('transfer_study.readers','open')
& $py -X utf8 -m transfer_study.panels --write
& $py -X utf8 -m transfer_study.develop register
& $py -X utf8 -m transfer_study.develop compare
& $py -X utf8 -m transfer_study.develop verify
& $py -X utf8 -m transfer_study.ablation
```

`materials` 可用 `--download` 获取缺少的作者资料并核对 [SHA-256](../../transfer_study/sources.json)。只下载固定版本的文本文件。LIAR2 放在 `datasets/liar2_20261214`，VitaminC 放在 `datasets/vitaminc_20261214`。正式归档是 `experiments/transfer_20261214`。合成对照仅用于程序测试。正式材料对选自真实百科修订。实跑时无标签特征提取与制表同时进行，新增特征拟合前已封存新样本和选法。

```powershell
& $py -X utf8 -m transfer_study.trial register
& $py -X utf8 -m transfer_study.mismatch register
& $py -X utf8 -m transfer_study.trial D
& $py -X utf8 -m transfer_study.trial NLI
Invoke-TransferReader -ReaderArgs @('transfer_study.trial','newer')
& $py -X utf8 -m transfer_study.trial commit
& $py -X utf8 -m transfer_study.trial replay
& $py -X utf8 -m transfer_study.review blind
& $py -X utf8 -m transfer_study.local_files review
Invoke-TransferReader -ReaderArgs @('transfer_study.mismatch','run')
& $py -X utf8 -m transfer_study.mismatch score
```

`trial replay` 从测量存档重新组合全部终判，`trial audit-D` 和 `trial audit-NLI` 对原输入与记录重新核验。4B 入口会核对已有条目，控制题及提示的 token 均须一致。单次重放不会重新生成所有网络测量。错配对照仅使用旧开发材料。

## 阅读记录与发布

[核对规范](../../docs/DIRECT_REVIEW.md)要求只按眼前给出的材料判定。只在所有预测封存后生成页面。`review/agent.tsv` 是查看逐条标准答案与预测之前另写并锁定的记录，不能运行脚本自动补成一份人工确认。下列重放依赖该记录。A 和 B 的空白页面各有独立顺序，导回后可用 `python -m transfer_study.review check --files A.json B.json` 检查核心 60 条，加 `--extra` 检查 100 条。程序不会代替核对人达成一致。

```powershell
& $py -X utf8 -m transfer_study.review freeze
& $py -X utf8 -m transfer_study.score open
& $py -X utf8 -m transfer_study.score replay
& $py -X utf8 -m transfer_study.release publish
& $py -X utf8 -m transfer_study.limits
& $py -X utf8 -m transfer_study.diagnosis
& $py -X utf8 -m transfer_study.local_files dataset
& $py -X utf8 -m transfer_study.dashboard
```

`publish` 只在仓库生成不含原文和个人信息的匿名文件，不推送远端。导出的标准化研究包在 E 盘归档下的 `delivery` 目录。包内 `packets.json` 为输入，`scoring/key.json` 为评分键，次序不同，必须按 id 关联。
