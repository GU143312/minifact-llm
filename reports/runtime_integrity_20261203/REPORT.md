# 7B 数字复制异常：运行配置诊断与修复复验

日期：2026-12-03。

本轮没有改模型权重、微调或重新挑选新闻答案。完成32次配置对照、24次新样例确认、2次机制探针和2次可复用入口测试，共60次生成。旧交付与失败结果全部保留。

**新样例确认：7B原配置 1/8，7B MATH配置 8/8；3B原配置对照 8/8。** 已实现并实际加载验证可复用的修复入口。这里的分数是逐字复制正确数，不是真实新闻准确率。

## 已经确认的事实

前轮7B将2025抄成2225，本轮原配置逐token复现了这次失败。同一模型、输入、权重精度与设备分配下，只改变注意力实现即可改变复制结果。关闭缓存、关闭BF16矩阵累加的低精度选项都没有解决数字错误。

## 四组受控对照

C0是前轮已知失败；D1–D3为新构造的诊断样例。它们用于定位和选择配置，不充当最终确认集。以下分母每组均为4，完整输出、JSON格式和逐字复制分别统计。

| 模型/配置 | 完整输出 | JSON合格 | 逐字复制正确 | 秒 |
|---|---:|---:|---:|---:|
| 3b/baseline | 4/4 | 4/4 | 4/4 | 27.7 |
| 3b/no_cache | 4/4 | 4/4 | 4/4 | 24.7 |
| 3b/sdpa_math | 4/4 | 4/4 | 4/4 | 26.2 |
| 3b/full_reduction | 4/4 | 4/4 | 4/4 | 25.1 |
| 7b/baseline | 4/4 | 4/4 | 1/4 | 410.4 |
| 7b/no_cache | 4/4 | 1/4 | 1/4 | 338.5 |
| 7b/sdpa_math | 4/4 | 4/4 | 4/4 | 306.2 |
| 7b/full_reduction | 4/4 | 4/4 | 1/4 | 304.3 |

baseline为原eager路径；no_cache只关闭KV缓存；sdpa_math只切换至SDPA并强制MATH；full_reduction只关闭BF16 GEMM低精度累加。四组均保持BF16权重，seed42、greedy、cap96、TF32关闭。对照顺序按样例轮换。

## 新样例确认

8条输入在最终选择配置前已经冻结，包含新年份、时刻、小数、带零的整数、金额、重复年份、引号及纯文字。选择门槛为两模型的该配置均4/4；候选优先级提前固定，只有sdpa_math符合条件。3B为原配置对照，7B同时跑原配置与候选配置。本表用于确认运行修复，不是模型能力排名。

| 模型/配置 | 完整输出 | JSON合格 | 逐字复制正确 | 秒 |
|---|---:|---:|---:|---:|
| 3b/baseline | 8/8 | 8/8 | 8/8 | 78.8 |
| 7b/baseline | 8/8 | 8/8 | 1/8 | 606.5 |
| 7b/sdpa_math | 8/8 | 8/8 | 8/8 | 738.4 |

| 新样例 | 原文 | 7B原配置复制内容 | 7B MATH复制内容 |
|---|---|---|---|
| V1 | On 9 August 2028, Sela packed 304 cups. | On 9 August 2228, Sela packed 334 cups. | On 9 August 2028, Sela packed 304 cups. |
| V2 | The meter read 0.004 at 10:09. | The meter read  0.004  at 11:09. | The meter read 0.004 at 10:09. |
| V3 | Lot 7002 contains 20 blue pins and 105 red pins. | Lot 7202 contains 20 blue pins and 105 red pins. | Lot 7002 contains 20 blue pins and 105 red pins. |
| V4 | The total changed from 1,020 to 2,005 units. | The total changed from 1,021 to 2,005 units. | The total changed from 1,020 to 2,005 units. |
| V5 | Invoice AB-009 lists 30.50 EUR. | {"source": "Invoice AB-\u009 lists 33.50 EUR."} | Invoice AB-009 lists 30.50 EUR. |
| V6 | In 2000, 2008, and 2020, the team recorded no failures. | In 2200, 2208, and 2220, the team recorded no failures. | In 2000, 2008, and 2020, the team recorded no failures. |
| V7 | The note says: "Room 04 is closed." | The note says: "Room  o4 is closed." | The note says: "Room 04 is closed." |
| V8 | Zora placed the green folder beside the bronze box. | Zora placed the green folder beside the bronze box. | Zora placed the green folder beside the bronze box. |

## 原因能够说明到哪一层

补充探针保留原eager算法和BF16权重，只将注意力中的Q/K/V及mask转成FP32，计算后把输出转回BF16。两个已知数字错误均恢复正确；这不是独立验证样例，而是对机制的事后核对。

这些受控结果支持：本机当前软件栈的低精度eager注意力计算是数字异常的重要来源。不是重新训练，也不是让模型获得了新知识。尚未把误差进一步分解到QK乘法、概率舍入、PV乘法或某个底层内核，不能泛称所有eager/BF16或所有7B模型都有同一缺陷。

PyTorch 2.10文档说明，MATH注意力默认把FP16/BF16输入提升到FP32进行中间计算，以减轻数值误差，代价是额外内存和可能的耗时。本轮TF32关闭。参见[官方数值精度说明](https://docs.pytorch.org/docs/2.10/notes/numerical_accuracy.html#reduced-precision-reduction-for-fp16-and-bf16-in-scaled-dot-product-attention-sdpa)。

## 文件完整性与环境

本轮通过官方文件页面取得全部4个7B权重分片的SHA-256，重新计算本地哈希后逐一一致，补齐了前轮尚未完成的权重校验。其他缓存文件保持本地冻结哈希一致；没有声称它们全部经过官方字节级校验。模型配置字段已对照[官方配置页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/config.json)，3B/7B的四个tokenizer相关文件本地哈希相同。

| 权重文件 | SHA-256 | 官方来源 |
|---|---|---|
| model-00001-of-00004.safetensors | `a1333e6293854747c481288ea83b348226af178dd565c49b6f9495ba1966aba7` | [文件页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/model-00001-of-00004.safetensors) |
| model-00002-of-00004.safetensors | `f5d25a2772cb825164a2a2c0fb6d51a87e282abf21e4dd75bc5cfb3cd0ea6185` | [文件页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/model-00002-of-00004.safetensors) |
| model-00003-of-00004.safetensors | `8efdec4c1bc12317ae1a38dc42b595ce777738a64deea3fcb8a0a91381bcdfd5` | [文件页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/model-00003-of-00004.safetensors) |
| model-00004-of-00004.safetensors | `1a72d403cdf0c1ec3cb7f289f17b394a01e64394c2e9b3c0f94dbce3faf879bd` | [文件页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/model-00004-of-00004.safetensors) |

Windows、RTX4060 Laptop 8GB；torch2.10.0+cu128、transformers4.57.6、accelerate1.15.0。模型revision沿用前轮；GPU预算5GiB，CPU预算3B/7B分别4/8GiB。各模型内部的所有对照、确认和入口测试使用相同设备映射。7B仍有CPU/磁盘卸载，耗时不是等硬件模型效率基准。

## 已实现的修复入口

`runtime_sdpa_math.py`提供显式上下文入口：保持BF16权重，强制SDPA MATH，关闭math注意力的低精度中间计算；退出或异常时恢复相关后端与累加设置。不会偷偷使用其他SDPA后端。

实际加载3B和7B各做一次入口集成测试，均与已核验的对应MATH调用生成完全相同的token序列。用法见[运行入口说明](../../docs/RUNTIME_SDPA_MATH_USAGE.md)。推理必须放在with上下文内部。项目默认配置没有切换。

## 验证与边界

- 核对60次实际生成及44次输入一致性比较；原始token、log-probability、失败JSON均保留在E盘。token审计不是重新计算全部模型logits。
- 工程测试首次发现467项：466通过，1项因未提供本地tokenizer路径跳过。补齐路径后，对齐模块7项全部通过，覆盖该跳过项。新增诊断4项和最终运行状态恢复3项均通过。
- 原有冻结交付没有修改；本轮无训练、无提交/推送、无生产模型升级。
- 本轮检验的是原样复制与运行配置。没有测真实新闻准确率，也没有证明此前所有语义错误都来自这个问题。
- MATH/FP32注意力在长上下文下的显存、吞吐和稳定性尚未验收。

下一步应统一两边的MATH运行策略，使用无指代/总数歧义的新任务样例重新比较3B/7B，继续分别统计事实覆盖、条件保留、引文位置和证据关系。旧7B分数应注明原运行配置，不能再用于推断模型能力上限；复制恢复不等于事实核验准确率已经提高。

复核：`python scripts/runtime_integrity.py audit`、`python scripts/runtime_integrity_confirm.py audit`、`python scripts/report_runtime_integrity.py verify`。
