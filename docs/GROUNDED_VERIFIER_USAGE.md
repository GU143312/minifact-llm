# 本轮可运行版本

这是一个可选实验入口，保留原流程。它核验“完整主张与给定证据的关系”，
不负责联网取证或判断证据源是否可信。受控计算只支持四类完整记录：
包装数量、按时段限定的计数、百分比变化、完整条件表。其余交给冻结的
Qwen2.5-3B-Instruct BF16 最简提示词。没有本项目微调。

从仓库目录运行（本机模型、缓存、输出放 E 盘）：

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/verify_grounded.py `
  --input 'E:/MiniFact-LLM-runtime/my_packets.json' `
  --output 'E:/MiniFact-LLM-runtime/my_results.json'
```

输入为 JSON 数组，每项有 `text` 和 `evidence`；每份证据有 `question`、
`answer`。可选 `id`、`context`（claim_date、speaker、location_ISO_code）。
不要把标签或人工理由混入原文。输出保留计算结构、原文位置、回退模型轨迹；
已有输出不会被覆盖。模型仅从 E 盘已固定 revision 的缓存加载。

加 `--rules-only` 可以仅检查计算规则，不加载模型。超出规则范围时输出
`needs_review_out_of_scope`，关系为 null；这与 `unresolved`（给定记录明确
缺少必要信息）不同。基数为零的百分比也留待复核。

引用逐字匹配不等于理解一定正确。完整记录匹配使规则非常保守：增加一句
限定、第二份 QA 或未支持的表达，都可能退出计算。规则适配模板的成功率
不能代表真实新闻准确率。当前没有通用的矛盾证据检测器，不能直接用于
无人复核的事实裁决。完整实验和验收以 `reports/grounded_validation_20261202/`
中的报告为准；主张抽取的人工语义对齐仍是单独工作。
