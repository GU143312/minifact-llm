# MiniFact：模型与判定形式的受控比较

这轮回答三个问题：把 A/B/C 改成直接语义标签是否有帮助；把 3B
换成 7B 是否有帮助；换标签的效果是否取决于所用模型。
具体结果见 [RESULTS.md](RESULTS.md)，中文解释见 [SUMMARY_ZH.md](SUMMARY_ZH.md)。

## 选用的模型

| 项目 | 原模型 | 新比较模型 |
|---|---|---|
| 名称 | Qwen/Qwen2.5-3B-Instruct | Qwen/Qwen2.5-7B-Instruct |
| 固定 revision | aa8e72537993ba99e69dfaafa59ed015b17504d1 | a09a35458c702b33eeacc393d103063234e8bc28 |
| 正式四格比较的精度 | BF16，未量化 | BF16，未量化 |
| 本机 GPU 预算 | 5 GiB | 5 GiB |
| 本机 CPU 内存预算 | 4 GiB | 8 GiB，另有 E 盘 offload |

选择同一 Qwen2.5 Instruct 系列，使比较更容易解释。
两者仍是不同训练得到的 checkpoint，也存在架构差异，不能把全部差异
因果归于参数数量。新模型的资料见[官方模型卡](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct)。
这轮没有微调模型，也没有自动替换正式流程的默认模型。

## 如何读这些结果

主测试是 36 条新编的最小对照样例：12 组，每组分别包含支持、反驳、
证据不足各一条。另有 9 条基础题，单独统计。每个主样例在两种模型、
两种标签形式、三种选项顺序下运行；合计 468 次实际生成。
不把三个顺序当成三个独立样本。默认顺序事前固定，不能事后挑最好顺序。

所有形式使用同一证据、判定规则和生成参数，仅替换选项标签。
不向模型提供参考答案、解释草稿或来源网址。要求实际生成并严格解析标签；
格式错误、额外解释和截断均计错，另列格式有效率。

分别查看各类正确数、换序一致性、所有顺序均正确数、基础题结果，
再看成对的“修复了多少、损坏了多少”。不能只看一个合成通过率。
分组 bootstrap 区间描述这批小样本的不确定性，不构成多重比较校正后的确认性检验。

参考答案由 Agent 编写并做逻辑、算术检查，没有经过独立人工验证。
这轮测的是给定证据后的局部关系判断，不是新闻真实性总体准确率，
也不测主张提取是否完整、限定条件是否保留或原文位置是否正确。

## 为什么单列精度调整

最初 FP16 的 7B 在中性启动检查中出现 NaN，还没有进入任何正式样例。
BF16 的同一检查通过，因此另建事前记录，让两边都完整重跑 BF16。
初次 3B FP16 结果已经看过，不能把这次调整声称为全新的盲测。
旧 FP16 尝试、失败、诊断以及精度敏感性比较保留在 `runtime_amendment/`；
旧 3B FP16 分数不混入四格主比较。具体规定见
[精度调整协议](../../docs/MODEL_FORMAT_BF16_AMENDMENT.md)。

## 文件与复核

- `registration.json`：输入、参考答案、提示词、模型与源码哈希、验收门槛及调整缘由。
- `metrics.json`、`predictions.json`：四格指标及所有顺序的实际回答。
- `inputs.json`、`expectations.json`：可读的输入和独立存储的参考答案。
- `3b_session.json`、`7b_session.json`：版本、精度、实际设备分配；实际生成参数还逐次写入 E 盘原始记录。
- `delivery_checks.json`、`VERIFICATION.md`、`artifact_manifest.json`：复核结果、命令及证据哈希。

完整运行目录：`E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202`。
原 FP16 尝试：`E:/MiniFact-LLM-runtime/experiments/model_format_20261202`。
模型下载、offload 和运行临时文件都存于 E 盘。
会话中的模型默认 generation config 与实际调用参数是两回事：正式调用显式使用
greedy、单 beam、最多 16 个新 token，逐次记录并复核，没有采用默认采样。
