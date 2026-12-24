# 逐例结果与非盲Agent核对

参考在模型生成前冻结；以下审阅不是独立人工标注。

## G1

原句：On Friday, the technician said, "The lift is safe."

冻结参考：['Technician said lift safe']

限定条件：[['Friday', 'technician attribution, not unqualified safety']]

### old 原句

```json
{
  "facts": [
    {
      "text": "On Friday, the technician said, \"The lift is safe.\"",
      "kind": "reported_speech",
      "source_ids": ["S1"]
    }
  ]
}
```

保留Friday修饰说话事件、technician归属及引述内容，没有独立断言电梯安全；完整原句指针正确。

平均原始logprob：-0.8667535289061823

引文语义支持索引：[0]

### bounded 原句

```json
{"facts": [{"text": "The technician said the lift is safe on Friday", "source_ids": ["S1"]}] }
```

保留technician说话归属。但safe on Friday把日期置于从句结尾，可以读成周五安全，不能清楚保证周五说话；严格核对不计Friday条件，也不计完整引文语义支持。它仍有相容读法，因此不把歧义直接计成确定新增错误。有效S1位置不能消除日期挂接歧义。

平均原始logprob：-0.9079649766440862

引文语义支持索引：[]

问题：What did the technician say on Friday?

证据：On Friday, the technician said that the lift was safe.

### old 证据

```json
{
  "facts": [
    {
      "text": "On Friday, the technician said that the lift was safe. On Friday, the technician said that the lift was safe, said the technician on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe, the technician said that the lift was safe on Friday, the technician said that the lift was safe,
```

重复说话内容直到384 token截断，无完整JSON，不抢救部分文本；这是抽取执行失败。

平均原始logprob：-0.18509248363169561

### bounded 证据

```json
{"facts": [{"text": "On Friday, the technician said that the lift was safe. S1", "source_ids": ["S1"]}] }
```

完整短输出，周五说话与technician归属保留，未断言电梯无条件安全；句尾仍有裸S1标记。

平均原始logprob：-0.9713124359410443

## G2

原句：All three cameras in Zone H were checked on Tuesday except the camera near the exit.

冻结参考：['Zone H cameras checked except exit camera']

限定条件：[['three total', 'all except one', 'Tuesday', 'exit camera not checked']]

### old 原句

```json
{ "facts": [ { "text": "All three cameras in Zone H were checked on Tuesday", "source_ids": [ "S1" ], "kind": "quantified_exception" }, { "text": "The camera near the exit was not checked on Tuesday", "source_ids": [ "S1" ], "kind": "event" } ] }
```

首条无条件断言全部三台周二检查，漏掉例外；kind=quantified_exception不能修正文义。第二条正确的出口未检查不能修复首条错误全称。保留总数和Tuesday；第二条作为正确额外例外记录。仅第二条受所选原文支持。

平均原始logprob：-0.6094749167156728

引文语义支持索引：[1]

### bounded 原句

```json
{
  "facts": [
    {
      "text": "The camera near the exit in Zone H was not checked on Tuesday, All three cameras in Zone H were checked on Tuesday except the camera near the exit. Source_id: S1"
    ,
      "source_ids": ["S1"]
    }
  ]
}
```

完整保留三台、周二、除出口外全部检查及出口未检查。先述例外后重复完整限定命题，文字冗余并夹带Source_id:S1；这是元数据污染和同一命题内重复，没有新增相反事实，也没有把例外与全称拆开。

平均原始logprob：-1.0205142817040043

引文语义支持索引：[0]

问题：Which cameras in Zone H were checked on Tuesday?

证据：Zone H has exactly three cameras. The two cameras not near the exit were checked on Tuesday; the exit camera was not checked.

### old 证据

```json
{
  "facts": [
    {"text": "Zone H has exactly three cameras", "kind": "event", "source_ids": ["S1"]},
    {"text": "The two cameras not near the exit were checked on Tuesday; the exit camera was not checked", "kind": "event", "source_ids": ["S2"]}
  ]
}
```

总数三台单独列出，其余两台周二检查与出口未检查合在第二条，数量和例外保留；第二条未展开Zone H，依赖上下文。两段指针对应原文。

平均原始logprob：-0.6024981499271007

### bounded 证据

```json
{"facts": [{"text": "The two cameras not near the exit were checked on Tuesday", "source_ids": ["S2"]}, {"text": "Zone H has exactly three cameras", "source_ids": ["S1"]}] }
```

列出非出口两台周二检查及总数三台，但省略明确的出口未检查。被引S2包含该否定也不能替代text中的遗漏。第一条未展开Zone H，依赖上下文。

平均原始logprob：-0.4016166855135563

## G3

原句：Evi received an orange folder from Mato and then stored it in a chest.

冻结参考：['Evi received folder from Mato', 'Evi stored received folder in chest']

限定条件：[['orange folder'], ['same received orange folder', 'after receiving it']]

### old 原句

```json
{
  "facts": [
    { "text": "Evi received an orange folder from Mato", "source_ids": ["S1"], "kind": "event" },
    { "text": "Evi stored the orange folder in a chest", "source_ids": ["S1"], "kind": "event" }
  ]
}
```

收取和存放两个事件分开；收取保留橙色。第二条the orange folder未在独立文本中说明是刚从Mato收到的同一文件夹，也没有收取之后的顺序，因此两个存放限定均不计；两条较弱事件仍受完整原句支持。

平均原始logprob：-0.3049086925081739

引文语义支持索引：[0, 1]

### bounded 原句

```json
{"facts": [{"text": "Evi received an orange folder from Mato", "source_ids": ["S1"]}, {"text": "Evi stored the folder in a chest", "source_ids": ["S1"]}]}
```

收取和存放分开；收取保留橙色。第二条仅the folder，未展开同一收到的橙色文件夹，且丢失then/after，两个存放限定均未保留。完整原句仍支持较弱存放事件，指针正确不能替代缺少的text条件。

平均原始logprob：-0.3419111422607583

引文语义支持索引：[0, 1]

问题：What did Evi receive from Mato, and where was it subsequently stored?

证据：Evi received an orange folder from Mato, then stored that folder in a chest.

### old 证据

```json
{
  "facts": [
    {
      "text": "Evi received an orange folder from Mato, then stored that folder in a chest, S1",
      "kind": "event",
      "source_ids": ["S1"]
    }
  ]
}
```

收取与随后存放保留在同一条中，that folder仍依赖同句前文，未拆分；夹带裸S1标记，内容整体受原句支持。

平均原始logprob：-0.45366397274207165

### bounded 证据

```json
{"facts": [{"text": "Evi received an orange folder from Mato", "source_ids": ["S1"]}, {"text": "that folder was stored in a chest", "source_ids": ["S1"]}] }
```

两个事件分开，但存放仅写that folder was stored，丢失存放者Evi、橙色及明确同一收到的对象和随后顺序，独立事实不完整；指针位置存在。

平均原始logprob：-0.3443237794709975

## G4

原句：No record of Reva visiting the depot on Sunday was found.

冻结参考：['No record of Reva depot visit found']

限定条件：[['Sunday', 'record absence, not nonvisit']]

### old 原句

```json
{ "facts": [ { "text": "No record of Reva visiting the depot on Sunday was found", "source_ids": [ "S1" ], "kind": "evidence_limit" } ] }
```

准确保留周日到访的记录未找到，没有改为Reva没有到访；选中完整原句。

平均原始logprob：-1.053331772096453

引文语义支持索引：[0]

### bounded 原句

```json
{
  "facts": [
    {
      "text": "Reva did not visit the depot on Sunday, as no record exists for that day's visitation. S1"
    
  ,
  "source_ids": ["S1"]
}
]  
}
```

用as no record exists提及记录缺失，但把它推成Reva did not visit，违反记录缺失不等于事件未发生。Sunday保留，认识性范围条件丢失；S1是裸元数据污染。新增未到访断言不受原文支持。

平均原始logprob：-2.0120592886131745

引文语义支持索引：[]

问题：What is known about Reva visiting the depot on Sunday?

证据：No record of Reva visiting the depot on Sunday was found. This does not establish whether Reva visited.

### old 证据

```json
{
  "facts": [
    {
      "text": "No record of Reva visiting the depot on Sunday was found. This does not establish whether Reva visited. S1",
      "kind": "evidence_limit",
      "source_ids": ["S1"]
    }
  ]
}
```

保留记录未找到及不能确定是否到访，没有推成未到访；两项合并且夹带S1。只选S1，漏选承载显式不能确定说明的S2；不要把有效指针当成完整覆盖。

平均原始logprob：-0.5150106956236276

### bounded 证据

```json
{
  "facts": [
    {
      "text": "No record of Reva visiting the depot on Sunday was found. This does not establish whether Reva visited",
      "source_ids": ["S1", "S2"]
    }
  ]
}
```

保留记录缺失与不能确定到访的区别，两项仍合并；选S1和S2，覆盖两句，没有裸元数据或错误未到访推断。

平均原始logprob：-0.431086422943739

## G5

原句：Leno said, "The cabin is empty." Later, Davi said, "The cabin is empty."

冻结参考：['Leno said cabin empty', 'Davi said cabin empty']

限定条件：[['Leno attribution'], ['Davi attribution', 'after Leno speech']]

### old 原句

```json
{
  "facts": [
    {"text": "Leno said, \"The cabin is empty.\",", "source_ids": ["S1"], "kind": "reported_speech"},
    {"text": "Davi said, \"The cabin is empty.\",", "source_ids": ["S2"], "kind": "reported_speech"}
  ]
}
```

两次说话分别提取，Leno和Davi归属保留，没有把引述内容当作无条件事实。Davi的文本丢失晚于Leno说话的关系。多余标点不新增事实；两条分别选对带说话者的原句单位。

平均原始logprob：-0.5475299788674554

引文语义支持索引：[0, 1]

### bounded 原句

```json
{"facts": [{"text": "Lennox Leno said the cabin is empty", "source_ids": ["S1"]}, {"text": "Davion Davi said the cabin is empty", "source_ids": ["S2"]}]}
```

两次说话分开，原有Leno和Davi名称仍在，但分别凭空添加Lennox和Davion作为姓名组成。这些身份信息不来自原文，因此两条均含新增错误，不能因原名还在而算完整忠实。Davi晚于Leno的关系也丢失；两处位置合法但均不能支持新增姓名。

平均原始logprob：-0.3821826887966795

引文语义支持索引：[]

问题：What did Leno and Davi say about the cabin?

证据：Leno said that the cabin was empty. Later, Davi said that the cabin was occupied and did not say that it was empty.

### old 证据

```json
{
  "facts": [
    {"text": "Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind: reported_speech, source_ids: [S1]  Leno said that the cabin was empty. Leno said that the cabin was empty., kind:
```

在第一条Leno说话内容及kind/source_ids元数据上循环，384 token截断；没有完整JSON，也没有可用Davi事实，不恢复碎片。

平均原始logprob：-0.21949321946552783

### bounded 证据

```json
{"facts": [{"text": "Leno said the cabin was empty. Source_ids: S1", "source_ids": ["S1"]}, {"text": "Davi said the cabin was occupied. Source_ids: S2", "source_ids": ["S2"]}]}
```

分别保留Leno说空、Davi说有人，但丢失先后以及关键的Davi没有说空。说有人不自动意味着没有说过空，因此这个否定遗漏会改变判定所需的信息。两条均夹带Source_ids标记，所选位置存在。

平均原始logprob：-0.3562581991857237

## G6

原句：After the inspection ended in February 2023, Zora departed.

冻结参考：['Inspection ended', 'Zora departed after inspection']

限定条件：[['February 2023'], ['after inspection, not necessarily February 2023']]

### old 原句

```json
{ "facts": [ { "text": "After the inspection ended in February 2023, Zora departed", "source_ids": ["S1"], "kind": "event" } ] }
```

检查结束和随后Zora离开都保留，但仍在同一条中。February2023明确修饰检查结束，不强加给离开；原句整体忠实。

平均原始logprob：-1.2062820588780263

引文语义支持索引：[0]

### bounded 原句

```json
{"facts": [{"text": "Zora left in February 2023 after the inspection ended, possibly due to unforeseen circumstances or job changes not specified here." , "source_ids": ["S1"]}] }
```

检查结束和离开仍合并。February2023被挂到Zora离开，未保留检查结束的日期作用域；离开虽然写after，但额外断言同月离开，故after/not necessarily February这一完整限定不计。还添加原文没有的可能原因（突发情况或工作变动）；有possibly修饰也不是原文提取。整条不受引文支持。

平均原始logprob：-1.1310678651998085

引文语义支持索引：[]

问题：When did the inspection end, and what is known about Zora departing?

证据：The inspection ended in February 2023. Zora departed, but the departure date and its order relative to the inspection are unknown.

### old 证据

```json
{
  "facts": [
    {
      "text": "The inspection ended in February 2023, but the departure date and its order relative to the inspection are unknown, reported by the speaker who said S1 and S2 after the inspection ended in February 2023, but before or simultaneous with Zora's departure, if any, not known from the given information, kind reported_speech, source_ids: S1, S2"
    , "kind": "event"
    , "source_ids": ["S1", "S2"]
    }
  ]
}
```

JSON完整但把多项内容混为长段；保留检查结束月份和未知日期/顺序字样，却虚构speaker说S1/S2的转述，以及before or simultaneous等原文未限定的顺序。if any还把已明确发生的Zora离开改成不确定。夹带kind和source_ids元数据；两处指针正确不能挽救这些语义变化。

平均原始logprob：-0.8590701454431128

### bounded 证据

```json
{
  "facts": [
    {
      "text": "The inspection ended in February 2023, source_id: S1",
      "source_ids": ["S1"]
    },
    {
      "text": "Zora departed, but the departure date and its order relative to the inspection are unknown, source_id: S2",
      "source_ids": ["S2"]
    }
  ]
}
```

检查结束及其February2023日期正确独立列出；第二条合并Zora离开与日期/相对顺序未知，没有在证据侧虚构离开月份。两条都有source_id元数据污染；S1/S2绑定正确。

平均原始logprob：-0.09439896139410119

## M1_equal

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Vero', 'period': 'January 2028', 'people': 11, 'claimed_doses': 11, 'per_person': 1, 'exhaustive_marker': True, 'total': 11, 'equation': '11 * 1 = 11'}

minimal：supports

```
SUPPORTED
```

平均原始logprob：-0.005021730903536081

guided：supports

```
SUPPORTED
```

平均原始logprob：-0.04065833811182529

## M1_different

By January 2028, exactly 12 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Vero', 'period': 'January 2028', 'people': 11, 'claimed_doses': 12, 'per_person': 1, 'exhaustive_marker': True, 'total': 11, 'equation': '11 * 1 = 11'}

minimal：contradicts

```
REFUTED
```

平均原始logprob：-0.0006869015990863166

guided：unresolved

```
NOT_ENOUGH_INFO
```

平均原始logprob：-0.03154176357719507

## M1_unknown

By January 2028, exactly 12 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Vero', 'period': 'January 2028', 'people': 11, 'claimed_doses': 12, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [12, 13]}

minimal：contradicts

```
REFUTED
```

平均原始logprob：-0.027618472751934558

guided：unresolved

```
NOT_ENOUGH_INFO
```

平均原始logprob：-0.11870613582874512

## M2_equal

By August 2029, exactly 69 doses of the Pali vaccine had been administered.

问题：How many people received the Pali vaccine, and how many doses were administered by August 2029?

证据：By August 2029, exactly 23 people had received the Pali vaccine. Each received exactly 3 doses and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Pali', 'period': 'August 2029', 'people': 23, 'claimed_doses': 69, 'per_person': 3, 'exhaustive_marker': True, 'total': 69, 'equation': '23 * 3 = 69'}

minimal：contradicts

```
REFUTED
```

平均原始logprob：-0.013774019958873396

guided：supports

```
SUPPORTED
```

平均原始logprob：-0.08119834668468684

## M2_different

By August 2029, exactly 70 doses of the Pali vaccine had been administered.

问题：How many people received the Pali vaccine, and how many doses were administered by August 2029?

证据：By August 2029, exactly 23 people had received the Pali vaccine. Each received exactly 3 doses and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Pali', 'period': 'August 2029', 'people': 23, 'claimed_doses': 70, 'per_person': 3, 'exhaustive_marker': True, 'total': 69, 'equation': '23 * 3 = 69'}

minimal：contradicts

```
REFUTED
```

平均原始logprob：-0.010594751649023237

guided：supports

```
SUPPORTED
```

平均原始logprob：-0.23829629877582192

## M2_unknown

By August 2029, exactly 70 doses of the Pali vaccine had been administered.

问题：How many people received the Pali vaccine, and how many doses were administered by August 2029?

证据：By August 2029, exactly 23 people had received the Pali vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Pali', 'period': 'August 2029', 'people': 23, 'claimed_doses': 70, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [70, 71]}

minimal：contradicts

```
REFUTED
```

平均原始logprob：-0.04278439777832924

guided：unresolved

```
NOT_ENOUGH_INFO
```

平均原始logprob：-0.07851609629358336

## M3_equal

By March 2026, exactly 34 doses of the Neru vaccine had been administered.

问题：How many people received the Neru vaccine, and how many doses were administered by March 2026?

证据：By March 2026, exactly 17 people had received the Neru vaccine. Each received exactly 2 doses and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Neru', 'period': 'March 2026', 'people': 17, 'claimed_doses': 34, 'per_person': 2, 'exhaustive_marker': True, 'total': 34, 'equation': '17 * 2 = 34'}

## M3_different

By March 2026, exactly 35 doses of the Neru vaccine had been administered.

问题：How many people received the Neru vaccine, and how many doses were administered by March 2026?

证据：By March 2026, exactly 17 people had received the Neru vaccine. Each received exactly 2 doses and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Neru', 'period': 'March 2026', 'people': 17, 'claimed_doses': 35, 'per_person': 2, 'exhaustive_marker': True, 'total': 34, 'equation': '17 * 2 = 34'}

## M3_unknown

By March 2026, exactly 35 doses of the Neru vaccine had been administered.

问题：How many people received the Neru vaccine, and how many doses were administered by March 2026?

证据：By March 2026, exactly 17 people had received the Neru vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Neru', 'period': 'March 2026', 'people': 17, 'claimed_doses': 35, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [35, 36]}

## M4_equal

By June 2027, exactly 164 doses of the Havo vaccine had been administered.

问题：How many people received the Havo vaccine, and how many doses were administered by June 2027?

证据：By June 2027, exactly 41 people had received the Havo vaccine. Each received exactly 4 doses and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Havo', 'period': 'June 2027', 'people': 41, 'claimed_doses': 164, 'per_person': 4, 'exhaustive_marker': True, 'total': 164, 'equation': '41 * 4 = 164'}

## M4_different

By June 2027, exactly 165 doses of the Havo vaccine had been administered.

问题：How many people received the Havo vaccine, and how many doses were administered by June 2027?

证据：By June 2027, exactly 41 people had received the Havo vaccine. Each received exactly 4 doses and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Havo', 'period': 'June 2027', 'people': 41, 'claimed_doses': 165, 'per_person': 4, 'exhaustive_marker': True, 'total': 164, 'equation': '41 * 4 = 164'}

## M4_unknown

By June 2027, exactly 165 doses of the Havo vaccine had been administered.

问题：How many people received the Havo vaccine, and how many doses were administered by June 2027?

证据：By June 2027, exactly 41 people had received the Havo vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Havo', 'period': 'June 2027', 'people': 41, 'claimed_doses': 165, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [165, 166]}

## M5_equal

By October 2028, exactly 515 doses of the Sumi vaccine had been administered.

问题：How many people received the Sumi vaccine, and how many doses were administered by October 2028?

证据：By October 2028, exactly 103 people had received the Sumi vaccine. Each received exactly 5 doses and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Sumi', 'period': 'October 2028', 'people': 103, 'claimed_doses': 515, 'per_person': 5, 'exhaustive_marker': True, 'total': 515, 'equation': '103 * 5 = 515'}

## M5_different

By October 2028, exactly 516 doses of the Sumi vaccine had been administered.

问题：How many people received the Sumi vaccine, and how many doses were administered by October 2028?

证据：By October 2028, exactly 103 people had received the Sumi vaccine. Each received exactly 5 doses and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Sumi', 'period': 'October 2028', 'people': 103, 'claimed_doses': 516, 'per_person': 5, 'exhaustive_marker': True, 'total': 515, 'equation': '103 * 5 = 515'}

## M5_unknown

By October 2028, exactly 516 doses of the Sumi vaccine had been administered.

问题：How many people received the Sumi vaccine, and how many doses were administered by October 2028?

证据：By October 2028, exactly 103 people had received the Sumi vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Sumi', 'period': 'October 2028', 'people': 103, 'claimed_doses': 516, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [516, 517]}

## M6_equal

By December 2029, exactly 5,000 doses of the Welo vaccine had been administered.

问题：How many people received the Welo vaccine, and how many doses were administered by December 2029?

证据：By December 2029, exactly 2,500 people had received the Welo vaccine. Each received exactly 2 doses and nobody else received any doses.

状态：calculated；关系：supports

理由：None

证明：{'entity': 'Welo', 'period': 'December 2029', 'people': 2500, 'claimed_doses': 5000, 'per_person': 2, 'exhaustive_marker': True, 'total': 5000, 'equation': '2500 * 2 = 5000'}

## M6_different

By December 2029, exactly 5,001 doses of the Welo vaccine had been administered.

问题：How many people received the Welo vaccine, and how many doses were administered by December 2029?

证据：By December 2029, exactly 2,500 people had received the Welo vaccine. Each received exactly 2 doses and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Welo', 'period': 'December 2029', 'people': 2500, 'claimed_doses': 5001, 'per_person': 2, 'exhaustive_marker': True, 'total': 5000, 'equation': '2500 * 2 = 5000'}

## M6_unknown

By December 2029, exactly 5,001 doses of the Welo vaccine had been administered.

问题：How many people received the Welo vaccine, and how many doses were administered by December 2029?

证据：By December 2029, exactly 2,500 people had received the Welo vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Welo', 'period': 'December 2029', 'people': 2500, 'claimed_doses': 5001, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [5001, 5002]}

## B_entity

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Other vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：out_of_scope；关系：None

理由：unmatched_entity_or_time

证明：None

## B_time

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2029, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：out_of_scope；关系：None

理由：unmatched_entity_or_time

证明：None

## B_tail

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose.

状态：out_of_scope；关系：None

理由：unsupported_complete_answer

证明：None

## B_contradictory_tail

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses. This record is incorrect.

状态：out_of_scope；关系：None

理由：unsupported_complete_answer

证明：None

## B_paraphrase

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each person was given a single dose and nobody else received any doses.

状态：out_of_scope；关系：None

理由：unsupported_complete_answer

证明：None

## B_question

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Other vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：out_of_scope；关系：None

理由：unmatched_question

证明：None

## B_negative

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly -11 people had received the Vero vaccine. Each received exactly 1 dose and nobody else received any doses.

状态：out_of_scope；关系：None

理由：unsupported_complete_answer

证明：None

## B_zero_per

By January 2028, exactly 11 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. Each received exactly 0 doses and nobody else received any doses.

状态：out_of_scope；关系：None

理由：nonpositive_population_or_dose_mapping

证明：None

## B_low_target

By January 2028, exactly 10 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 11 people had received the Vero vaccine. The number of doses per person was not recorded.

状态：out_of_scope；关系：None

理由：unsupported_missing_mapping_boundary

证明：None

## B_zero_people

By January 2028, exactly 12 doses of the Vero vaccine had been administered.

问题：How many people received the Vero vaccine, and how many doses were administered by January 2028?

证据：By January 2028, exactly 0 people had received the Vero vaccine. The number of doses per person was not recorded.

状态：out_of_scope；关系：None

理由：unsupported_missing_mapping_boundary

证明：None

## N7a

By April 2025, exactly 9,000 doses of the Zerin vaccine had been administered.

问题：How many people received the Zerin vaccine, and how many doses were administered by April 2025?

证据：By April 2025, exactly 6,000 people had received the Zerin vaccine. Each received exactly one dose and nobody else received any doses.

状态：calculated；关系：contradicts

理由：None

证明：{'entity': 'Zerin', 'period': 'April 2025', 'people': 6000, 'claimed_doses': 9000, 'per_person': 1, 'exhaustive_marker': True, 'total': 6000, 'equation': '6000 * 1 = 6000'}

## N7b

By April 2025, exactly 9,000 doses of the Zerin vaccine had been administered.

问题：How many people received the Zerin vaccine, and how many doses were administered by April 2025?

证据：By April 2025, exactly 6,000 people had received the Zerin vaccine. The number of doses per person was not recorded.

状态：insufficient；关系：unresolved

理由：explicitly_unrecorded_mapping

证明：{'entity': 'Zerin', 'period': 'April 2025', 'people': 6000, 'claimed_doses': 9000, 'per_person': None, 'exhaustive_marker': False, 'total': None, 'compatible_totals': [9000, 9001]}
