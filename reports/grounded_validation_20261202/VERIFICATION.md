# 交付检查记录

2026-12-02（UTC+8），分支 `codex/pipeline-repair-20261130`；本轮未 commit、push、merge。
仓库为 `GU143312/minifact-llm`。

以下命令从 MiniFact 仓库执行；`python` 指
`E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe`。实验根目录为
`E:/MiniFact-LLM-runtime/experiments`。源码、精度、revision、输入、预期和
提示在各阶段注册后保持不变。没有在验收输出出现后修改实现。

| 检查 | 执行命令/范围 | 观察结果 |
|---|---|---|
| 全部单元测试 | `python -m unittest discover -s tests -v` | 435 项，0 失败；1 项未提供 tokenizer 路径而跳过 |
| 补跑 tokenizer | 设置 `MINIFACT_TEST_TOKENIZER=E:/MiniFact-LLM-runtime/hf-cache/models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1`，运行 `python -m unittest tests.test_token_alignment.AlignmentTests.test_real_qwen_fast_chat_template -v` | 1 项通过 |
| 两模型定位审计 | `python scripts/grounded_localization.py audit --directory E:/MiniFact-LLM-runtime/experiments/grounded_localization_20261202` | 360 次轨迹重放，180 对相同跨模型提示；90 条历史 raw 桥接全部 token 相同、logprob 差 0 |
| NLI 中性运行检查 | `python scripts/preflight_grounded_nli.py` | 两个模型 FP32 分类头有限数值，官方标签编号核对成功 |
| NLI 审计 | `python scripts/grounded_nli_dev.py audit --directory E:/MiniFact-LLM-runtime/experiments/grounded_nli_dev_20261202` | 135 条记录重建分词、核对 logits 到关系映射；失败准确率保留 |
| 受控数值开发 | `python scripts/grounded_arithmetic_dev.py run --directory E:/MiniFact-LLM-runtime/experiments/grounded_arithmetic_dev_20261202` | 45 条路由重放；12 条自动结构与单独参考一致；不冒称新增模型调用 |
| 新样例审计 | `python scripts/grounded_acceptance.py audit --directory E:/MiniFact-LLM-runtime/experiments/grounded_acceptance_20261202 --stage fresh` | 417 条实际生成重放；29/36；保留所有未过门槛和边界失败 |
| 新闻审计 | 上一命令改 `--stage news` | 200 条实际生成重放；规则覆盖 0/200；关系准确率 null |
| CLI 实机检查 | `python scripts/check_grounded_cli_model.py` | 一条规则计算不调用模型，两条回退的配置/输入/输出与对应实验一致，logprob 差 0 |
| 紧凑报告生成 | `python scripts/report_grounded_validation.py` | 生成中文说明、逐例指标、案例和哈希清单；无模型权重或私人标注复制 |
| 独立计数与哈希 | `python scripts/verify_grounded_delivery.py` | 结果见同目录 `delivery_check.json`；直接从原始结果独立重计三类、锚点、改正/改坏、新闻路由 |
| 工作区格式 | `git diff --check` | 通过；本轮工程文件新增为未跟踪文件，未自动 stage/commit |

冻结和实际运行命令分别为上述实验脚本的 `freeze` / `run`；模型选择为
定位的 `--model 3b`、`--model 7b`，NLI 的 `--model base`、`--model large`。
验收生成条件及分组见 [冻结协议](../../docs/GROUNDED_ACCEPTANCE_PROTOCOL.md)。

审计复核的是保存的轨迹、分词重建、有限数值、解析、来源和统计；未重新前向
计算每个历史 logit。它不能证明独立人工语义正确性。新合成题与 typed 参考都由
Agent 编写；开发和测试的概念/部分语法重叠，独立种子只保证数值生成不随结果挑选。
保留前期评分路径数值容差未通过的边界，不因这轮 token 复现而宣布解决。

仍未验证/未完成：正式新闻三类关系的人类统一裁决；原始 60 条参考与模型输出
的完整人工语义对齐；自然新闻上的规则覆盖提升；通用矛盾证据检测；本项目微调。
原人工文件、共享计划文档、完整轨迹、模型权重都没有加入本次公共材料。
