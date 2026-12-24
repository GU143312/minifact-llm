# 来源裁决和原句是否在回答同一问题

在 80 条重新混排的逐题读数锁定后，才查看这一批的历史判读和来源。旧题已知。为解释材料不足与错判的关系，增加一次数据来源检查。新检验的统计口径、门槛与结论保持原样。下述分组在查看新短搜索组的预测或逐项原版标签前确定，不用于决策。

## 可追溯范围

- [MultiFC 原论文](https://aclanthology.org/D19-1475/)和[作者下载页](https://www.copenlu.com/publication/2019_emnlp_augenstein/)。使用其 [MultiFC_Codalab.zip](https://www.copenlu.com/publication/2019_emnlp_augenstein/MultiFC_Codalab.zip) 中 public_data.zip 的 train.tsv 和 dev.tsv。压缩包 SHA-256 为 `92aa1563ae21c14b9bb377b468976f774ae3287c94321f752fd785b28134cb4f`。仅读带标签的公开分区。原网页收录的标题、日期、摘要也可能被截断。
- 本项目沿用 [Karisani 与 Ji 的二分类研究版](https://aclanthology.org/2024.naacl-long.124/)和[格式说明](https://github.com/p-karisani/domain-adaptation-datasets-for-fact-checking/tree/155fcf5b48bc675711310af39b572c3fea84c609/MultiFC)。按原编号逐条连接，除去首尾空白后核对完整主张。任何缺失、重号或文字差异均停止，不以模糊检索替代。只核对来源，模型不读取站点、作者、标题、原始等级或裁决理由。
- 上轮 600 条均连接成功。原为 unproven、unproven! 或 investigation pending! 的主组 15 条、额外反例 17 条均被二分类版列为反例。两边合计恰为 32 条，**与从 80 条中找到的 32 个待核缺口是两份名单**，交集仅 1 条。

## 分开计分

先保持全部原二分类标签，再仅作敏感性分析。预先按原文标记把未证实和待查归为一组，另列明确真或假用词、带程度的评价、红绿评级和其余类型。明确类只接受列出的表达，例如 false、correct、fiction! 以及相同语义的站点前缀词。完整列表见[实现](../../grounding_study/lineage.py)。类别名本身不保证具体主张与网页所核问题相同。

平衡组分别看保留全部、排除待查、只保留明确用词，并在后两种情况下另算两个成员都符合条件的完整原配对。额外反例不配对。只比较子组内同题方法，保留各自分母。只给“尚未证实”这一来源记录不能推出命题已经被证伪，但也不能由此断言给定证据一定不足。单独筛选样本会改变网站和主题构成。结果不代替原验收或更改任何标签。
