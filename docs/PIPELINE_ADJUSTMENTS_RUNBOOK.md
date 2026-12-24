# 有上限的后续改进：运行说明

模型环境和原始结果位于 E 盘。运行前阅读
`PIPELINE_ADJUSTMENTS_PROTOCOL.md`；第 1、2 轮的 P1/P2 都必须连同轮次解释。
原 42 文件执行契约不修改。新框架按轮次绑定 50 个或更多源码/协议/测试文件；
增加第二轮文件不会改变第一轮契约。

## 开发实验

以下目录为复现示例，已有实验应完整保留。项目根目录执行：

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
$meta = 'work/adjustment_reproduction'
$out = 'E:/MiniFact-LLM-runtime/experiments/adjustment_reproduction'
New-Item -ItemType Directory -Path $meta
New-Item -ItemType Directory -Path $out
& $py -X utf8 -B -m unittest discover -s tests -v
& $py -X utf8 -B scripts/pipeline_adjustments.py check-data --bundle data/pipeline_repair_v1
& $py -X utf8 -B scripts/pipeline_adjustments.py freeze --stage dev --adjustment 1 --bundle data/pipeline_repair_v1 --output "$meta/round1.dev.freeze.json"
& $py -X utf8 -u -B scripts/pipeline_adjustments.py run --freeze "$meta/round1.dev.freeze.json" --output "$out/round1.dev.run.json"
& $py -X utf8 -B scripts/pipeline_adjustments.py audit --freeze "$meta/round1.dev.freeze.json" --run "$out/round1.dev.run.json" --cache-dir E:/MiniFact-LLM-runtime/hf-cache --output "$out/round1.dev.audit.json"
& $py -X utf8 -B scripts/pipeline_adjustments.py evaluate --freeze "$meta/round1.dev.freeze.json" --run "$out/round1.dev.run.json" --output "$out/round1.dev.metrics.json"
& $py -X utf8 -B scripts/pipeline_adjustments.py select --freeze "$meta/round1.dev.freeze.json" --run "$out/round1.dev.run.json" --output "$meta/round1.dev.selection.json"
```

仅在完整执行和审计后选型。原始文件可以位于 E 盘，选型记录保存绝对路径及 SHA256；
freeze 和 selection 小文件留在仓库 `work/` 中以兼容既有路径编码器。
`--resume` 只恢复相同冻结文件的未完成技术中断；完成的运行不能续跑。

Windows 上不要持续读取正在更新的原始 JSON 检查点：打开的读句柄可能与原子替换
竞争。进度应读取只追加的推理日志。此次第二轮曾遇到 `WinError 5`；恢复前保存了
旧检查点、完整 `.tmp` 文件、失败状态和日志，并审计确认 `.tmp` 只新增一个完整组别、
此前结果逐项不变，才提升为恢复检查点。已生成结果没有重算。仅有文件存在不足以
认定临时检查点有效，必须先完成前缀、来源和 token 审计。

第一轮已有合格候选则停止调整。第一轮无合格候选时，第二轮必须已有独立协议和
源码文件，并用 `--adjustment 2 --prior-selection "$meta/round1.dev.selection.json"`
创建新的开发 freeze。第二轮后仍无合格候选，则停止且不运行新 120 条。

## 入选之后

使用产生候选的轮次和对应 selection，创建 `--stage test` freeze 后，依次
运行、审计和统计；另以 `--stage semantic` 创建旧 60 条候选辅助回归。
不能把开发准确率当作新测试结果，也不能用测试或辅助语义结果重新调参或选型。

```powershell
# $round 为入选轮次；$selection 为该轮已审计的 selection 文件。
& $py -X utf8 -B scripts/pipeline_adjustments.py freeze --stage test --adjustment $round --bundle data/pipeline_repair_v1 --selection $selection --output "$meta/test.freeze.json"
& $py -X utf8 -B scripts/pipeline_adjustments.py freeze --stage semantic --adjustment $round --bundle data/pipeline_repair_v1 --selection $selection --output "$meta/semantic.freeze.json"
```

语义数据包由 `benchmark_eval.semantic.prepare_packet` 创建，参考文件使用本地既有
双方确认副本。按 `benchmark_eval/agent_rubric.md` 逐条评审，再调用 `summarize`。
该操作不创建新人工签名；公开材料不包含私人参考副本的评审身份。

## 解释结果

位置正确率仅针对接受的引文，须同时阅读回退、拒绝和未消费输出。字符覆盖检查
不能证明每条主张独立；完整复句可能包含多个事实。P1/P2 的中间核验调用数不同，
应报告计算成本，不能把它描述为等算力对照。所有语义结论标明 Agent 来源及争议。
