# 证据复核诊断：执行说明

执行 [已登记方案](REVIEW_DIAGNOSTIC_PLAN.md)，每条固定按 A/B/C/D 顺序，共 37×4 次调用。编号仅用于本诊断；表中的条件 D 不等于旧的直接判断基线 D。

新实现为 `review_diagnostic.py`，独立于旧 53 文件契约。冻结覆盖旧契约、新模块、CLI、测试和方案。原方案文本保持不变，完成状态与结果在新报告记录。冻结输入从已审计的 R2/P2 结果和同一开发输入重建，严格校验 37 条清单、7 条分歧与 19 条排除；金标签只在统计阶段使用。

四组都启用原生成器的 `output_logits` 记录，并保留逐 token 分数和算术审计。它增加观测记录，不改变 greedy 参数、64 token 上限或提示内容；A 组的旧 7 条同时核对消息、参数、输入 token、输出 token 与原始文本，以检查新增观测是否影响复现。任一不一致即保存结果并停止排查，不选择性重算。

JSON 组继续使用旧解析器：合法全 null 为弃答，与候选相反的二元标签为格式/契约无效。单标签组可分别记录批准、否决和 UNKNOWN；比较时须说明这一输出表达能力差异。引用精确只表示来源正确，不能替代证据关系或限定保留。

每次调用独立保存为不可覆盖的小文件；只对关闭句柄后的文件重命名作有限重试，不重试模型生成。中断后须显式 `--resume`，检查完整前缀及其提示/token/分数后继续。残留 `.pending` 表明写盘未完成，先审计和恢复，不能自动覆盖。进度读取追加日志，不轮询写入中的 JSON。

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
$out = 'E:/MiniFact-LLM-runtime/experiments/review_diagnostic_20261130'
& $py -X utf8 -B -m unittest tests.test_review_diagnostic -v
& $py -X utf8 -B scripts/review_diagnostic.py freeze --previous-run E:/MiniFact-LLM-runtime/experiments/pipeline_adjustments_20261130/round2.dev.run.json --previous-freeze work/pipeline_adjustments_20261130/round2.dev.freeze.json --output "$out/execution.freeze.json"
& $py -X utf8 -u -B scripts/review_diagnostic.py run --freeze "$out/execution.freeze.json" --output "$out/run.json"
& $py -X utf8 -B scripts/review_diagnostic.py audit --freeze "$out/execution.freeze.json" --run "$out/run.json" --output "$out/audit.json"
& $py -X utf8 -B scripts/review_diagnostic.py summarize --freeze "$out/execution.freeze.json" --run "$out/run.json" --output "$out/metrics.json"
```

已有输出不得覆盖。以上命令只运行开发诊断，不包含 test 阶段或候选选型。语义评审仍由 Agent 独立列项记录；不能用诊断信号升级默认方法或自动打开 120 条测试集。
