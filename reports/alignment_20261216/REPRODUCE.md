# 复算、重放与从头测量

在仓库根目录运行。须先具备项目的旧版脚本、公开依赖和可用的 Python 环境。下面默认使用 E 盘运行目录，下载原始数据、模型、检查点和逐条材料都应留在本机。一般只需第 1 组命令。

## 1　复算匿名统计

```powershell
python -X utf8 -m unittest tests.test_alignment_records tests.test_alignment_news tests.test_alignment_roles tests.test_alignment_audit tests.test_alignment_focus tests.test_alignment_support tests.test_alignment_context tests.test_alignment_bulletin tests.test_alignment_vintage tests.test_alignment_citations tests.test_alignment_check_claim tests.test_alignment_basis tests.test_alignment_summary tests.test_alignment_slots tests.test_alignment_readout tests.test_alignment_headroom tests.test_alignment_decision_bounds tests.test_alignment_score_bounds tests.test_alignment_ellipsis tests.test_alignment_earlier tests.test_alignment_coverage tests.test_alignment_coverage_analysis tests.test_alignment_pair_review
python -X utf8 -m alignment_study.release verify
```

需要 NumPy。后者检查清单、公开输入列、样本数、所有分类与配对区间、风险口径，以及离线结果页能否由逐题结果逐字生成。它不会下载数据、训练模型、读取原始新闻或调用 GPU。网页可直接离线打开。浏览器测试需要本机安装 Node、Playwright 和 Edge，非默认位置用 `MINIFACT_BROWSER` 指定浏览器可执行文件。

## 2　原运行目录的本地重放

```powershell
$env:MINIFACT_HOME = 'E:/MiniFact-LLM-runtime'
$py = "$env:MINIFACT_HOME/.venv/Scripts/python.exe"
$env:HF_HOME = "$env:MINIFACT_HOME/hf-home"
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '6'
$env:OPENBLAS_NUM_THREADS = '6'
$env:RAYON_NUM_THREADS = '8'
& $py -X utf8 -m alignment_study.release private
& $py -X utf8 -m alignment_study.viewer
& $py -X utf8 -m alignment_study.proof_replay
node tests/check_alignment_reader.cjs
node tests/check_alignment_cases.cjs
node tests/check_alignment_review.cjs
```

`private` 可拆成 `inputs`、`outputs` 和 `verify`。前者从作者数据和旧排除索引重建每一个样本，逐词元核验输入、字符位置和原始数值。中间一步重新核验训练检查点、读数绑定，重选开发门槛，重新拟合通用域读出器并还原全部打分。重放检查保存的读数和程序推导，不表示做了第二次独立 GPU 训练。`viewer` 核对 E 盘本地逐题页。`proof_replay` 另从本机快照复验[单句查表命令](PROOF.md)。原文、原始题号、外包材料、共享文档和运行路径不在匿名结果中。

在本机逐题页切到“新闻原句 · 主比较”。按范围选“有支持仍被评分判假”可逐一看 6 条，“有反证仍被评分判真”有 3 条。另有缺材料、缺范围或关系、含数字标记等筛选，后两项可能重叠。高亮片段来自查证版。整包阅读说明另列，不代表评分版给出过相同的解释。

“限定与年份 · 84 地”可以切换同一地区的八种条件，橙色标记新加的范围短语。三问、修订版与纯规则均按同样的材料独立判定。查看分歧可用“与纯规则不同”。

另有[本地双人复核](../../docs/ALIGNMENT_PAIR_REVIEW.md)。独立核读请使用实验目录下 `review/blind/A/index.html` 或 `review/blind/B/index.html`，不要先看逐题答案页。两组各 20 题，按 5 题一批保存。浏览器测试只在演示数据上模拟作答。

## 3　受控重建

需要上一轮[检索研究](../retrieval_20261215/REPRODUCE.md)的输入、旧 D/C 及模型快照、历史数据去重索引、原始两套 Transformers 环境。不能仅靠匿名成品还原这些外部输入。新测量请使用单独的干净实验目录，保留旧运行。原有结果不得覆盖。作者数据下载仅在明确指定 `--download` 时进行，数据版本或内容摘要变化将停止。Eurostat 接口可能已经修订，需匹配登记的原始版本。

启动在上一节的环境设置之后执行。`--create` 首次封存，去掉该选项为校验。运行中断后，逐条记录可依照原协议恢复，训练按完整轮次的检查点恢复。以下模块只在本地作数据处理。互斥地运行 GPU 任务。

本次月报组的 4B 读数在已有 1,128/1,153 份记录后中断。12 月 17 日按原配置恢复，先重新测量开头两条控制，按程序比对原始读数完全一致，再补齐余下记录。1,153 包含 1,150 份实验输入和 3 份控制。复算使用每个位置的唯一记录，中断间隔和为恢复额外重测的控制不计入推理耗时。

```powershell
& $py -X utf8 -m alignment_study.sources --download
foreach ($name in 'news','claims','records','wording','legacy') {
    & $py -X utf8 -m "alignment_study.$name" --create
    if ($LASTEXITCODE -ne 0) { throw $name }
}
& $py -X utf8 -m alignment_study.lookup --create
& $py -X utf8 -m alignment_study.crosscheck --create
& $py -X utf8 -m alignment_study.readback prepare
foreach ($name in 'news_fit','news_dev','news_test','news_reserve','claims_fit','claims_dev','claims_test','records_test','legacy_check') {
    & $py -X utf8 -m alignment_study.segments $name --create
    if ($LASTEXITCODE -ne 0) { throw $name }
}
```

### 原模型与引文

原 D 和推断器使用环境默认的 Transformers 4。4B 的 `newer`、`roles ... passage`、`interpret`、`slot_run forecast` 和 `coverage_run forecast` 使用单独的 Transformers 5。下面的函数作用域结束时恢复原有的环境变量。原始运行中对照可分批预计算，正式新闻的查证读数只在通用域选择冻结后采集。

```powershell
function Invoke-MiniFactReader5 {
    $old = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = "$env:MINIFACT_HOME/dependencies/direct-transformers5"
        & $py -X utf8 -m @args
        if ($LASTEXITCODE -ne 0) { throw '4B reader failed' }
    } finally {
        $env:PYTHONPATH = $old
    }
}
function Measure-MiniFactComparison([string]$sample) {
    & $py -X utf8 -m alignment_study.compare $sample prepare
    if ($LASTEXITCODE -ne 0) { throw $sample }
    & $py -X utf8 -m alignment_study.compare $sample baseline
    if ($LASTEXITCODE -ne 0) { throw $sample }
    if ($sample -eq 'news_dev') { return }
    & $py -X utf8 -m alignment_study.compare $sample NLI
    if ($LASTEXITCODE -ne 0) { throw $sample }
    Invoke-MiniFactReader5 alignment_study.compare $sample newer
    & $py -X utf8 -m alignment_study.compare $sample seal
    if ($LASTEXITCODE -ne 0) { throw $sample }
}
foreach ($name in 'news_dev','news_test','news_reserve','records_test','wording_test','claims_fit','claims_dev') {
    Measure-MiniFactComparison $name
}
foreach ($name in 'claims_fit','claims_dev') {
    & $py -X utf8 -m alignment_study.roles $name fragment --create
    if ($LASTEXITCODE -ne 0) { throw $name }
    Invoke-MiniFactReader5 alignment_study.roles $name passage --create
}
& $py -X utf8 -m alignment_study.verifier develop --create
if ($LASTEXITCODE -ne 0) { throw 'unsealed general model' }
Measure-MiniFactComparison claims_test
& $py -X utf8 -m alignment_study.roles claims_test fragment --create
Invoke-MiniFactReader5 alignment_study.roles claims_test passage --create
Invoke-MiniFactReader5 alignment_study.interpret --create
```

### 摘要训练、锁定和复验

```powershell
& $py -X utf8 -m alignment_study.trainer joint smoke
foreach ($branch in 'joint','plain') {
    & $py -X utf8 -m alignment_study.trainer $branch train
    if ($LASTEXITCODE -ne 0) { throw $branch }
}
& $py -X utf8 -m alignment_study.observe news_dev frozen joint1 joint2 joint3 joint4 plain1 plain2 plain3 plain4
& $py -X utf8 -m alignment_study.select --create
if ($LASTEXITCODE -ne 0) { throw 'local selection failed' }
$folder = "$env:MINIFACT_HOME/experiments/alignment_20261216"
$choice = Get-Content -Raw -Encoding utf8 -LiteralPath "$folder/localizer/choice.json" | ConvertFrom-Json
foreach ($name in 'news_test','news_reserve') {
    & $py -X utf8 -m alignment_study.observe $name $choice.run
    if ($LASTEXITCODE -ne 0) { throw $name }
}
foreach ($name in 'claims_test','records_test','legacy_check') {
    & $py -X utf8 -m alignment_study.observe $name $choice.main
    if ($LASTEXITCODE -ne 0) { throw $name }
}
```

### 同文对照

[材料对照](../../docs/ALIGNMENT_FOCUS.md)使用原有摘要组，不新增独立报道。先在摘要核对器完成选择以后运行 `python -X utf8 -m alignment_study.focus register --create`。使用 `alignment_study.focus.inspect` 查看备选句、标注冲突与原文。用 `save` 按顺序记录类型、共享句式、两种取值、关键原句编号、不充分的同文原句编号和说明，或只记排除原因及说明。须保留原来的本地主观记录方能重放。本轮单个 Agent 核过 69 组，保留 48 组。原文依行号回取，所有短句与段落均不含判决或编号。

```powershell
& $py -X utf8 -m alignment_study.focus seal --create
& $py -X utf8 -m alignment_study.segments focus_test --create
Measure-MiniFactComparison focus_test
& $py -X utf8 -m alignment_study.observe focus_test frozen $choice.main
```

### 核读与关联

[60 条核读](../../docs/ALIGNMENT_ROLES.md)需要阅读者判断。用 `alignment_study.readback.inspect(first, last)` 只展示匿名原句与引文。用 `save_batch(first, rows)` 写入关系 S / R / I / A、原因、从 1 起的引文号列表、说明。记录实际来源。本轮是同一 Agent 的单次核读。重新采集的主观笔记不能假定与本轮一致，也不改变作者标签。先锁读数和笔记，再运行下列命令。

```powershell
& $py -X utf8 -m alignment_study.readback seal
& $py -X utf8 -m alignment_study.rescue select --create
```

### 换引文与单侧输入

原句预测封存之前，完成[有共同词的换引文与空材料对照](../../docs/ALIGNMENT_CONTEXT.md)。实际运行中，这一步与原句读数计算并行，在 `verifier apply` 和任何新闻原句判决关联之前完成。可先运行补证的资料登记和 `rescue seal`，在原句预测封存后再进行补证模型推断。

```powershell
& $py -X utf8 -m alignment_study.context make --create
```

按 `alignment_study.context.inspect(first, last)` 阅读原 60 句重新分配到的引文，按所见材料用 `record(first, items)` 依次写入 S / R / I / A 和缺口理由。此处只记录同一 Agent 的第二次观察。三种单侧或结构对照只取通用域的训练标签，写入匿名预测后，才揭开原读数。

```powershell
& $py -X utf8 -m alignment_study.context seal --create
& $py -X utf8 -m alignment_study.context_check register --create
if ($LASTEXITCODE -ne 0) { throw 'Incomplete context controls' }
& $py -X utf8 -m alignment_study.verifier apply --create
if ($LASTEXITCODE -ne 0) { throw 'Unsealed original predictions' }
Measure-MiniFactComparison context_test
& $py -X utf8 -m alignment_study.context_check fragment --create
Invoke-MiniFactReader5 alignment_study.context_check passage --create
& $py -X utf8 -m alignment_study.context_check predict --create
```

### 定向补证和统计

[补证](../../docs/ALIGNMENT_RECOVERY.md)必须在核读之后进行。用 `alignment_study.rescue.inspect` 查看固定的匿名条目。按原有记录或独立核验的结果，用 `save` 记录状态、是否见到其他结论、材料方向、理由和来源。未补到的也要逐条登记。复查使用封存摘记，重新搜索不保证得到相同资料。下列命令接续补证。

```powershell
& $py -X utf8 -m alignment_study.rescue seal --create
Measure-MiniFactComparison rescue_test
& $py -X utf8 -m alignment_study.roles rescue_test fragment --create
Invoke-MiniFactReader5 alignment_study.roles rescue_test passage --create
& $py -X utf8 -m alignment_study.verifier recover --create
foreach ($name in 'news_test','news_reserve','claims_test','records_test','wording_test','legacy_check') {
    & $py -X utf8 -m alignment_study.outcomes $name --create
    if ($LASTEXITCODE -ne 0) { throw $name }
}
& $py -X utf8 -m alignment_study.reading --create
& $py -X utf8 -m alignment_study.focus_analysis --create
& $py -X utf8 -m alignment_study.diagnose --create
& $py -X utf8 -m alignment_study.rescue_analysis --create
& $py -X utf8 -m alignment_study.context_analysis --create
```

### 主试验揭晓后的引文检查

在 `outcomes claims_test` 和 `diagnose` 之后，按[引文诊断](../../docs/ALIGNMENT_CITATIONS.md)运行 `python -X utf8 -m alignment_study.citations prepare --create`，混排原先未核读的 144 条引文和 36 个干扰项。用 `citations.inspect` 分批只看声明和引用片段，`record` 写入字面关系、证据情况和说明。逐项原始记录只保存在本地。此步骤复核的是已给出的判决，未用于调参。

```powershell
& $py -X utf8 -m alignment_study.citations seal --create
& $py -X utf8 -m alignment_study.citations publish --create
```

### 补读剩余 244 条主张的完整材料

在查证版单段核对后进行[整包复查](../../docs/ALIGNMENT_BASIS.md)。先用 `python -X utf8 -m alignment_study.basis prepare --create` 锁定次序和原材料。用 `basis.inspect(first, last)` 阅读，`basis.record(first, notes)` 按顺序记下关系代码、涉及段号和理由。代码 S 支持，R 反驳，A 歧义，P 缺条件，Q 转述或归属未核，B 断言，M 缺图像等媒介，X 缺相关事实。末五类均保留不足。每条记录的代码和引文号连写，再空一格写理由。这是同一 Agent 的事后判断，单独重放依赖当时封存的本地笔记。

```powershell
& $py -X utf8 -m alignment_study.basis seal --create
& $py -X utf8 -m alignment_study.basis publish --create
& $py -X utf8 -m alignment_study.headroom --create
```

### 外部改写与证据支持度

在上一段生成原有结果之后、汇总运行记录之前运行。见[追加协议](../../docs/ALIGNMENT_SUPPORT.md)。数据快照为 [SummEdits](https://huggingface.co/datasets/Salesforce/summedits/tree/ce0c479aaf59259abb6b67e42248b2f49004b7d5)，新闻与业绩电话会共 1,487 份。模型为 [MiniCheck FT5](https://huggingface.co/lytang/MiniCheck-Flan-T5-Large/tree/96eafd01cee2d16cf81aaa2fb226b14f422a37b3)。数据按 `alignment_study.edits.DIGEST` 校验，模型按 `alignment_study.support.DIGESTS` 的 8 个文件校验。只使用固定版本、离线 Transformers 以及只读权重加载，不运行模型仓库里的脚本。

在前述环境中，若本地还没有以上两个快照，以下是可选下载步骤，约 3.2 GB。目标路径沿用 E 盘配置，有同名文件就校验并复用。不要把模型或基准原文加入仓库。

```powershell
$store = Join-Path $env:MINIFACT_HOME 'datasets/alignment_20261216/summedits'
$revision = '96eafd01cee2d16cf81aaa2fb226b14f422a37b3'
$modelPath = Join-Path $env:MINIFACT_HOME "hf-cache/models--lytang--MiniCheck-Flan-T5-Large/snapshots/$revision"
function Get-MiniFactPinnedFile([string]$uri, [string]$file, [string]$expected) {
    if (-not (Test-Path -LiteralPath $file)) {
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $file))
        $temporary = "$file.part"
        Invoke-WebRequest -Uri $uri -OutFile $temporary -Resume -ErrorAction Stop
        if ((Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash -ne $expected) { throw 'Digest mismatch' }
        Move-Item -LiteralPath $temporary -Destination $file -ErrorAction Stop
    }
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) { throw 'Snapshot drift' }
}
$target = Join-Path $store 'summedits.json'
Get-MiniFactPinnedFile 'https://huggingface.co/datasets/Salesforce/summedits/resolve/ce0c479aaf59259abb6b67e42248b2f49004b7d5/summedits.json' $target '21e34593330020d02b7d92f4651fdcc550f7d79a2f899392f106fd816c215a89'
$files = & $py -X utf8 -c "import json,alignment_study.support as s; print(json.dumps(s.DIGESTS))" | ConvertFrom-Json
foreach ($field in $files.psobject.Properties) {
    Get-MiniFactPinnedFile "https://huggingface.co/lytang/MiniCheck-Flan-T5-Large/resolve/$revision/$($field.Name)" (Join-Path $modelPath $field.Name) $field.Value
}
```

只在完成原补证和全部分段后锁定新测量。`prepare` 先生成五组分词、分窗与删词位置清单的散列。`register` 冻结模型、程序和统计协议。完整度与范围分别由 MiniCheck 和原局部核对器提供读数。解码不接触种子、错误类型与标签。主比较仍使用原 D 与 C。四种已见材料的追加比较在 `metrics/support.json`。

```powershell
& $py -X utf8 -m alignment_study.edits --create
& $py -X utf8 -m alignment_study.segments edits_test --create
& $py -X utf8 -m alignment_study.compare edits_test prepare
& $py -X utf8 -m alignment_study.support prepare
& $py -X utf8 -m alignment_study.support_analysis register --create
if ($LASTEXITCODE -ne 0) { throw 'Missing protocol' }
& $py -X utf8 -m alignment_study.observe edits_test plain4 joint3
& $py -X utf8 -m alignment_study.compare edits_test baseline
& $py -X utf8 -m alignment_study.compare edits_test NLI
Invoke-MiniFactReader5 alignment_study.compare edits_test newer
& $py -X utf8 -m alignment_study.compare edits_test seal
& $py -X utf8 -m alignment_study.support measure
& $py -X utf8 -m alignment_study.support_analysis collect --create
if ($LASTEXITCODE -ne 0) { throw 'Incomplete external comparison' }
```

### 独立发布的月报

这一组按[独立登记](../../docs/ALIGNMENT_BULLETIN.md)执行。保留同一版的 HTML 文件便于核验。若从头建立另一份独立运行，先用 PowerShell 7 运行 `./scripts/get_alignment_bulletins.ps1`，非默认目录用 `-Store` 指向本机运行目录下的 `datasets/alignment_20261216/bulletins`。这只获取 27 份发布页并检查上期链接顺序，不执行页面脚本。页面壳、脚本标识和语言设置可能随时间变化，即使数据没变，重新下载也不保证得到原始文件摘要。只有原快照适用逐字重放。开发页为 2025 年 6 月与 2026 年 12 月发布的两期，先锁规则再读其余 25 期。先前抓取止于可追溯的第 27 期。

```powershell
& $py -X utf8 -m alignment_study.bulletin_plan --create
& $py -X utf8 -m alignment_study.bulletin --create
& $py -X utf8 -m alignment_study.bulletin_analysis predict --create
if ($LASTEXITCODE -ne 0) { throw 'Release audit failed' }
Measure-MiniFactComparison bulletin_test
& $py -X utf8 -m alignment_study.bulletin_analysis publish --create
```

`bulletin_analysis predict` 包括用第二种 HTML 读取方式回取原表 972 格和逐条改动检查。盲区、期号及检查摘要见[月报验证](BULLETIN.md)。

[相邻版次诊断](../../docs/ALIGNMENT_VINTAGE.md)只使用同一批网页。先做显式版次判决，再运行原有两种模型，最后重建配对统计。

```powershell
& $py -X utf8 -m alignment_study.vintage --create
& $py -X utf8 -m alignment_study.vintage_reader --create
Measure-MiniFactComparison vintage_test
& $py -X utf8 -m alignment_study.vintage_analysis --create
```

### 月报省略句的追加修复

对公开结果做校验只需 `release verify`。以下命令仅用于新的复现实验，需要先完成原月报步骤。先在七个 HTML 来源中保留两个开发月，再固定扩展程序，最后验证其余五个统计月。原始页面留在 E 盘。更早的 PDF 不包含在这次检查里。

```powershell
& ./scripts/get_alignment_prior.ps1 -Store "$env:MINIFACT_HOME/datasets/alignment_20261216/earlier"
& $py -X utf8 -m alignment_study.earlier_plan --create
& $py -X utf8 -m alignment_study.ellipsis_analysis --create
```

`ellipsis_analysis` 去掉 `--create` 后会在本机逐条重放原版与试验版，校验已读出的全部计算、原文位置和表格位置。程序登记时间随重建改变，判决复算以原始材料摘要相同为前提。[样本和范围限制](ELLIPSIS.md)

### 把操作拆成三个问题

[追加协议](../../docs/ALIGNMENT_SLOTS.md)在改写组开分之后固定。先封存提示，再编写与生成新增地区的句子。以下命令能复现数据和预测，复跑的时间记录不代表最初的盲测顺序。

```powershell
& $py -X utf8 -m alignment_study.slot_run design --create
& $py -X utf8 -m alignment_study.slots --create
Measure-MiniFactComparison slots_test
Invoke-MiniFactReader5 alignment_study.slot_run forecast --create
& $py -X utf8 -m alignment_study.slot_analysis --create
```

一次读取 1,296 个不同的声明，各自三问、每问正反两次，432 个新声明另作一次 13 选一，计 8,208 次。五条控制和对第一条的重复单列。旧题的原始 13 选一沿用已记录的读数。统计中先检查旧题的逐条判决与原分数是否相同。新地区、原题回归、完整、缺记录与限定组分开。

### 复验限定与年份

[复验方案](../../docs/ALIGNMENT_COVERAGE.md)在三问成绩出来后确定。按顺序封存读法、生成另一批地区的测试材料、重跑 D 和 C，再用原样的三问计算每题读数。每个地区有六条不同声明和八份输入，缺行条件复用原句读数。旧题全部使用封存的读数。每组都要保留原三问和纯规则结果。

```powershell
& $py -X utf8 -m alignment_study.coverage_run freeze --create
& $py -X utf8 -m alignment_study.coverage_sample --create
Measure-MiniFactComparison coverage_test
Invoke-MiniFactReader5 alignment_study.coverage_run forecast --create
& $py -X utf8 -m alignment_study.coverage_analysis --create
& $py -X utf8 -m alignment_study.coverage_trace
```

原地重算公开数字用 `release verify`。从原始本地读数重算时，保留封存文件，在 `coverage_run forecast` 和 `coverage_analysis` 两行去掉 `--create`。`coverage_trace` 是计分后的只读核查，逐条比较纯规则和修订版是否有分歧，并列出导致弃答的未覆盖用词，不向词表添加内容。两次试验的三问控制要一致，旧组原始判决、操作和字段核对也必须一致。[复验结果](COVERAGE.md)

### 复核全文和分段的影响

[交叉回放](READOUT.md)使用已封存的 4B 分数和隐藏向量、完整包推断、分段推断、3B 回退判决。需要短句、新闻原句和重配条件的三批原始读数。以下命令在 CPU 上交换同题特征，确认两个端点的所有分数与判决一致。复算公开统计只需要匿名编号、缺失标记、16 个方向和已有逐题判断。

```powershell
& $py -X utf8 -m alignment_study.readout --create
```

### 汇总

```powershell
& $py -X utf8 -m alignment_study.decision_bounds --create
& $py -X utf8 -m alignment_study.score_bounds --create
& $py -X utf8 -m alignment_study.pair_review build
& $py -X utf8 -m alignment_study.receipts --create
& $py -X utf8 -m alignment_study.summary --create
& $py -X utf8 -m alignment_study.dashboard --create
& $py -X utf8 -m alignment_study.viewer --create
```

这些步骤重建测量与分数。研究文字和实际核读需要单独复核。不同硬件、驱动或库版本不保证位级一致。可复算部分见 [结果报告](REPORT.md) 和 [清单](manifest.json)。

## 4　本次交付检查

- 上述 23 个本阶段 Python 测试模块合计 179 项通过。预加载 NumPy 的测试工具后，禁止访问实验目录、数据目录、网络以及启动子进程，再运行上述测试，结果相同。
- 本机完整仓库按 `python -X utf8 -m unittest discover -s tests -v` 检查，1,023 项通过。使用本地分词器，关闭 GPU 并限制 CPU 线程。范围包含早先的实验模块，不能把软件测试数量计为研究样本数。
- 结果页按四种宽度切换 15 组，共 320 次方法比较。逐题页覆盖 17 组，共 738 次检查。两份空白核对页共检查 80 个题面，另在虚构输入上执行 4 次保存、导入和交回测试。均使用离线浏览器，未观察到外部请求和脚本异常。
- 匿名汇总以 `scores.csv` 的 109 行为索引。原文逐题页在运行目录的 `review/index.html`，直接提供完整题面、判决和核读信息。不要作为盲核页分发。
