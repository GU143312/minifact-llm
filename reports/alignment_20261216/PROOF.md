# 本地试用，给一句英文声明看它用的是哪一行

在仓库根目录运行。这个工具只读已核过摘要值的 [Eurostat 地区人口表](https://ec.europa.eu/eurostat/databrowser/view/demo_r_gind3/default/table?lang=en) 和 [27 份失业月报](bulletins.json)。核对的是句子与指定统计表是否相符。它不做网上搜索，不调用生成模型，不读取实验标签，也不修改任何实验结果。每次都重新核对源文件的 SHA-256。日期不在目录内时不猜另一版。

## 人数、单位和参照年

```powershell
python -X utf8 -m alignment_study.check_claim "Paris reported 1.13 live births per 100 people in 2022."
python -X utf8 -m alignment_study.check_claim "In 2022, Paris recorded 2,025 fewer live births than in 2021."
```

这两句为项目写的例子。表里的地区代码是 FR101。第一句把每千人 11.3 换成每百人 1.13。第二句把 2022 年的 23,785 减去 2021 年的 25,810，得 −2,025，与减少 2,025 一致。把 `fewer` 换成 `more` 即与表内记录相反。加上 `among first-time mothers` 就超出整个人群的统计范围，应保留不足。

支持 2019 至 2023 年的活产、死亡及其粗率，只对照快照中的有效记录。地区使用表内英文名称。报告中的小数按发布值精确核对。数据来源、更新日期及单位见[数据说明](DATA.md)。

## 先选择哪天发布的数

```powershell
python -X utf8 -m alignment_study.check_claim --editions
python -X utf8 -m alignment_study.check_claim --published 2026-12-02 "In October 2026, the EU unemployment rate was 6.2%, stable compared with the previous month."
python -X utf8 -m alignment_study.check_claim --published 2026-12-02 "Compared with September 2026, unemployment increased by 6 thousand in the EU and by 46 thousand in the euro area." --json
```

发布日期与统计月分开。主张以指定月报为背景，省略的当期月份取自该期表头，统一采用季节调整口径。只允许当月、上月和上年同月，覆盖欧盟和欧元区两个地区的总体与青年人数、总体与青年失业率、男性和女性失业率。

第二条命令检查 10 月的率以及与上月的比较。最后一条是**故意改错的自拟例句**。对照 [2026 年 12 月 2 日发布的表](https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/3-02122026-ap)，欧盟按千人计为 13,870 − 13,864 = 6，欧元区为 11,632 − 11,585 = 47。前半句正确，后半句的 46 错了。整句按表内反驳处理，同时列出两部分如何计算。

## 试用两个地区共用一个数的写法

下面使用[2024 年 3 月的发布表](https://ec.europa.eu/eurostat/en/web/products-euro-indicators/w/3-01032024-bp)自拟一句等值表达。按百万计的 0.004 对应 4 千。两地相减分别检查，不传 `--expanded` 时仍使用原先的句法和 27 期目录。传入后可以读取更早的 7 期以及处理[有限的省略表达](ELLIPSIS.md)。只对月报有效，仍需给出具体发布日期。

```powershell
python -X utf8 -m alignment_study.check_claim --expanded --editions
python -X utf8 -m alignment_study.check_claim --expanded --published 2024-03-01 "Compared to December 2023, youth unemployment decreased by 0.004 million in the EU as well as in the euro area."
```

把 `million` 换成 `thousand`，表中两项都与句子冲突。已核对过这两种写法。试验版只在原句法不能完整解析时尝试新增规则。旧版和试验版都不会自动换发布日期。

## 如何复查每一项

- 加 `--json` 可得到 `checks`。`expected` 为原句转到目标单位后的数值，`actual` 是用表内一至两个值算出的结果。方向检查用 −1、0、1 对应下降、持平、上升。`ok` 的空值表示缺项。
- `records` 给出原始单元格。地区表是 JSON-stat 的扁平下标，从 0 开始。月报表号、行号、列号从 1 开始，指 HTML 原始表格节点，计入标题行。网页中合并的表头可能与视觉行号不同。
- `positions` 的两端为从 0 开始、左闭右开的 Python 字符位置，`text[start_idx:end_idx]` 逐字等于 `quote`。人口表保留完整主张，月报回指每项涉及的若干片段。它们未必是最短错误区间。
- 超出句式、条件不明确和缺记录都返回 `NOT_ENOUGH_INFO`，看 `reason` 区分。源文件不可用或校验失败也保留不足，另以退出码 1 标记。仅在全部条件都有支持时判支持，出现明确矛盾即可判反驳。

## 可复验的范围

程序沿用固定的字段核对器与月报程序 B，额外检查输入里的冲突时间、过长数字和零变动的方向措辞。这些检查只用于交互入口，不回改之前的基准。缺少适用版次不会按最新数字替代。人类自由写作的复杂否定、附加条件、含混地点和近似数仍可能落在覆盖范围之外，语法匹配本身也可能有误。

```powershell
python -X utf8 -m unittest tests.test_alignment_check_claim
python -X utf8 -m alignment_study.proof_replay
```

前者用独立构造的小表做接口检查。后者需要本机[封存材料](REPRODUCE.md)，逐项复核 576 个地区问题、600 个材料齐全的月报问题、200 个指定发布日期问题的判决与原表指针。地区 288 支持与 288 反驳，月报 306 支持、256 反驳和 38 句未解析，指定日期 100 支持与 100 反驳。它验证命令入口与原实验相容，不产生新的独立样本。

[实现](../../alignment_study/check_claim.py) · [数字实验](NUMBERS.md) · [月报实验](BULLETIN.md) · [回到结果](REPORT.md)
