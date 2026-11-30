# MiniFact 流程修复：复现说明

项目根目录运行以下命令。模型、缓存、原始运行结果保存在 E 盘。现有结果不覆盖；
每次真正的新运行使用新目录，并保留失败记录。所有测试样本的输出完成后才统计选型结果。

## 环境与数据检查

```powershell
$py = 'E:\MiniFact-LLM-runtime\.venv\Scripts\python.exe'
& $py -X utf8 -B -m unittest discover -s tests -v
& $py -X utf8 -B scripts/benchmark_eval.py check-data --bundle data/pipeline_repair_v1
```

新开发集共 56 条（原 32 条、新增 24 条），新测试集共 120 条，各自类别平衡。
`agent_screening.json` 保存 191 条候选的 Agent 判断，其中 17 条被排除；其余候选
按固定哈希顺序选择。Agent 查阅了候选、日期和检索到的近邻；不保证排尽所有语义事件重叠。
没有新的人为真值修订。数据归属与 CC-BY-NC-4.0 声明保存在数据文件中。

从原始固定来源重建时，使用 `benchmark_eval.data.prepare(source, screening_path, output)`；
`source` 指向固定 SHA256 的 AVeriTeC train JSON，`screening_path` 指向已记录的
`data/pipeline_repair_v1/agent_screening.json`，`output` 必须是尚不存在的新目录。
重建结果与已交付的六个 JSON 文件应逐字节一致。筛查过程由 Agent 完成，重建只是
重放记录的筛查决定，不是再次独立验证这些决定。

## 运行开发比较

以下目录名只是示例；不要用它覆盖已有实验。

```powershell
$out = 'E:\MiniFact-LLM-runtime\experiments\repair_reproduction'
New-Item -ItemType Directory -Path $out
$meta = 'work/repair_reproduction'
New-Item -ItemType Directory -Path $meta
& $py -X utf8 -B scripts/benchmark_eval.py freeze --stage dev --bundle data/pipeline_repair_v1 --output "$meta/dev.freeze.json"
& $py -X utf8 -u -B scripts/benchmark_eval.py run --freeze "$meta/dev.freeze.json" --output "$out/dev.run.json"
& $py -X utf8 -B scripts/benchmark_eval.py audit --freeze "$meta/dev.freeze.json" --run "$out/dev.run.json" --cache-dir E:/MiniFact-LLM-runtime/hf-cache --output "$out/dev.audit.json"
& $py -X utf8 -B scripts/benchmark_eval.py evaluate --freeze "$meta/dev.freeze.json" --run "$out/dev.run.json" --output "$out/dev.metrics.json"
& $py -X utf8 -B scripts/select_pipeline_repair.py --freeze "$meta/dev.freeze.json" --run "$out/dev.run.json" --output "$meta/selection.json"
```

`run --resume` 仅用于原有未完成检查点，要求冻结文件、源码、运行环境和已有结果完整一致。
它不会覆盖完成的运行，也不会自动忽略失败样本。恢复技术中断不能用于挑选更有利的结果。

冻结的 v1 `select` 子命令继承了旧程序的仓库内路径限制，无法直接引用 E 盘原始运行。
因此使用上面的独立收尾入口。它重新审计并复算同一结果，只修复产物引用，不改变选型规则。
小型 freeze/selection 文件留在 `work/`；模型、原始运行和日志留在 E 盘。原失败日志保留。

## 选择之后

`selected_arm=null` 表示没有合格候选，应停止并保留新测试集。非空时先冻结 test，
再使用同一 CLI 的 run、audit、evaluate 流程，选型记录通过 `--selection` 传入。
每个新测试样本只比较 D、F 和已选候选；测试结果不能用于改提示词或换候选。

```powershell
& $py -X utf8 -B scripts/benchmark_eval.py freeze --stage test --bundle data/pipeline_repair_v1 --selection "$meta/selection.json" --output "$meta/test.freeze.json"
```

同样的 `--stage semantic` 只运行已选候选在旧 60 条参考子集上的辅助回归；该子集已经曝光，
不能称为新语义保留测试。语义输出需要按规则逐条评审，不应把 JSON 解析成功等同于语义正确。

## 如何理解指标

- **准确率**：判断正确的样本 / 全部样本。弃答和无效输出计为不正确。
- **严格漏报**：错误样本被判断为真的比例。
- **含弃答未检出**：错误样本没有被识别为错误的比例，包含弃答和无效输出。
- **误报**：真实样本被判断为假的比例。
- **位置正确率**：接受的引文是否与原文切片一致；必须同时看空抽取和拒绝数量。
- **事实提全、独立性、忠实性、限定保留**：分开由 Agent 评审。争议范围不是统计置信区间。

原子主张是一条可以单独判断的完整断言，需要必要的主语、关系与宾语/补语。
例如“买了六瓶药”“在某地”“花了某金额”不能简单拆成三个都自足的事实：后两个可能
只是第一个交易的限定条件。复制出来的片段即使位置完全正确，也可能不构成完整主张。

Agent 评审规则在 `benchmark_eval/agent_rubric.md`。已交付 packet、review、metrics 三份
文件分别保存输入、逐条判断和计数，可用 `benchmark_eval.semantic.summarize(packet, review)`
重新计算。此操作重放既有 AI 判断；没有新增人工验证，也没有凭空生成双人签名。

## 冻结与公开边界

原冻结源码不能编辑。新研究的 42 文件执行契约同样不能在运行中修改；修复实质性缺陷时
应停止、保留失败版本并创建新版本，不能让旧结果冒充新代码产物。原始运行文件、token
轨迹及日志留在 E 盘。公开内容只含项目代码、筛查/评审记录、紧凑指标与复现材料；
不包含私人的评审身份文件或共享计划文档。
