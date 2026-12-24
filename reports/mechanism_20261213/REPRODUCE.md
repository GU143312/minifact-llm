# 前三周复算与材料说明

工作目录为 MiniFact 仓库根目录。所有报告针对 2026-12-13 启动的这一轮。分析页与审阅页分开，前者包含答案，不能用于独立盲评。

## 只用已导出的账本

```powershell
python -X utf8 mechanism_study/verify.py
python -X utf8 -m mechanism_study.bundle verify
python -X utf8 scripts/verify_research_archive.py
python -X utf8 -m unittest discover -s tests -p test_mechanism_study.py -v
```

第一条命令不需要模型或真实审阅者文件。它独立重算旧 200 条的正误、四组全分母与共同执行集、证据混淆矩阵、触发与回退、原精度条件分母、标签敏感性和恢复题量，核对调用摘要及相同输入的 token 结果。它不能用哈希还原模型输出，也不能证明语义裁定正确。第二条还核对本轮文件完整性。第三条校验此前发布的 154 个文件和 2 个复核包。第四条测试本轮的核心约束。

## 有本机原始记录时

运行时与私有材料保存在 E 盘，见代码中的 DEFAULT、CACHE、REFERENCE 和 previous_a。下列 PowerShell 命令沿用原虚拟环境，仅重读旧证据和当前轨迹。不会重新生成模型答案。

```powershell
$py = "E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe"
& $py -X utf8 -m mechanism_study.history
& $py -X utf8 -m mechanism_study.run audit bf16
& $py -X utf8 -m mechanism_study.run audit fp16
& $py -X utf8 -m mechanism_study.dev_feedback
& $py -X utf8 -m mechanism_study.score
& $py -X utf8 -m mechanism_study.interventions
& $py -X utf8 -m mechanism_study.uncertainty
& $py -X utf8 -m mechanism_study.status_probe audit
& $py -X utf8 -m mechanism_study.status_score
& $py -X utf8 -m mechanism_study.case_notes
& $py -X utf8 -m mechanism_study.explorer
```

两个 audit 命令重算模型目录哈希、确认运行配置与设备放置，逐条重放实际调用分支，重新套用聊天模板、解码 token 并核对输出和终止状态。它们只加载分词器。旧模型配置取自原冻结新闻文件。新模型配置取自原 BF16 MATH 核验登记，将任务总上限恢复到 256，并逐角色应用 256、64、16 的限制。完整参数和文件绑定在 [registration.json](registration.json)。

本次首次运行依次执行了以下命令。原登记和已完成结果有写保护。不得在已完成目录上覆盖轨迹。中断时相同配置可复用逐条写入的日志，已完成任务直接 audit。

```powershell
& $py -X utf8 -m mechanism_study.run seal
& $py -X utf8 -u -m mechanism_study.run run bf16
& $py -X utf8 -u -m mechanism_study.run run fp16
```

主实验之后单独登记的文字敏感性检查，先执行 `python -m mechanism_study.status_probe seal` 验证输入，再执行 `python -m mechanism_study.status_probe run`。它与主实验分开保存。见[补充诊断范围](../../docs/MECHANISM_STATUS_DIAGNOSTIC.md)、[登记](status_registration.json)、[156 条结果](status_156.csv)与[调用清单](status_calls.csv)。

原始权重、逐 token 数据、签名与回收件未放进结果目录。任何新执行的耗时和设备状态都需单独记录。若原始输入、历史代码或执行环境发生变化，保留旧文件并报告差异，不改变旧成绩。

## 主要账本怎么读

| 文件 | 一行表示什么 |
|---|---|
| [pairs_200.csv](pairs_200.csv) | 原始 D、E、F 与基准标签、抽样编号、成本和历史输入摘要 |
| [history_reviewed.csv](history_reviewed.csv) | 对应的抽取缺陷、初判组合与证据初审，未看过的题显式标记 |
| [alignment_map.csv](alignment_map.csv) | 120 行模型预测与 60 个独立展示单元之间的映射 |
| [alignment_disputes.csv](alignment_disputes.csv) | 先前有不确定项的原始预测如何形成 Agent 草稿 |
| [extraction_302.csv](extraction_302.csv) | 200 个原精度抽取与 102 个新精度首轮抽取。相同原文与同一命题序列复用同一条审查 |
| [four_way_102.csv](four_way_102.csv) | 每题四种表示、三种反馈路径、错误与回退、核对稿恢复标志 |
| [feedback_102.csv](feedback_102.csv) | 每题触发、实际改写与反馈成本 |
| [dev_feedback_56.csv](dev_feedback_56.csv) | 另一套历史开发流程的触发、有效命题变化和逐题效果 |
| [interventions_200.csv](interventions_200.csv) | 同题移除字段、标签置空、等长干预和逐题恢复 |
| [case_notes_62.csv](case_notes_62.csv) | 所有 44 条失分和 18 条改对的中文说明、两种精度的观察与证据初审 |
| [BF16 调用](bf16_calls.csv) 与 [FP16 调用](fp16_calls.csv) | 每次物理调用的输入输出哈希、角色、token 数、耗时、显存，含首尾健康检查 |

FP16 表中 direct 为原文直判，shell 是空分析结构，extract 是原抽取包加空初判列表，checks 是空抽取包加原初判，full 是二者齐全，masked 保留序号并置空两个标签值，length 为与完整输入等 token 数的占位追加。force 系列固定规范标签为空，只改变原始标签。无初判时没有 force 或 masked 的调用，对应单元格留空。恢复列的取值表示某种干预能否把这一题从退步改回正确。不同列有重叠，不能相加。

BF16 表中 auto_failure 与 plus_fallback 分别记录未执行和显式回退。disabled 是完全禁用反馈，one 允许审查但不重写，enabled 最多重写一次。checked 只看核对稿。核对稿没有模型标签或证据。抽取质量中 material 表示有可定位的实质改变，fragmented 表示各项不独立但合看仍可恢复信息，preserved 表示未识别实质损失，empty 表示无接受项。是否独立与原文是否丢失内容分开。

## 审阅资料的边界

A 的八条初审和两次澄清按原始回执校验，A 页仅列新任务。B 页可以独立判读这八条。每人的判断与先前接触声明单独保存在本地。若后续只收到 B 的优先记录，使用下列第一条命令即可对照 A 的已有答复。完整双人记录使用第二条命令。两者只生成待仲裁表，不直接记为双人通过。

```powershell
& $py -X utf8 -m mechanism_study.review priority-b $B记录
& $py -X utf8 -m mechanism_study.review compare $A记录 $B记录
```

本地 review build 生成网页与资料包。最终的人类结论另需两人确认同一份仲裁文件，其摘要按 next_eval.common.object_sha 计算。没有回收两人声明、分歧处理或完整语义覆盖时，正式指标为空。任何新的确认另存，不覆盖本报告的时点状态。
