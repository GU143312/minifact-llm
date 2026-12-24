# 旧组中五条方向相反的记录

2026-12-14。原核读只看模型实际收到的材料。这里在核读和评分之后，对旧组真判假中 3 条材料呈反驳、假判真中 2 条材料呈支持的新闻，逐一回查公开报道和本地数据版本。**下文含样例结论，参加双人复核的人请先交回，再阅读。** 没有给模型新增材料，也没有对参考标签重新投票。

## 三条真判假

1. **准确次数和大意不同。** 一则报道核对职位空缺超过失业人数的次数。说法是自 2000 年以来仅第二次，核查者列出连续四个月，明确指出少说了次数，仍然给出 True。本地 LIAR2 记录标签 5，与出版方一致。坚持按字面数次数有理由判不符，沿用出版方评分则会失分。[PolitiFact，2018 年 8 月 31 日](https://politifact.com/factchecks/2018/aug/31/west-virginia-republican-party/wva-gop-right-about-job-openings-unemployed-worker/)
2. **参照范围被省略。** 关于地方人均负债的排名，限定人口最多的十州是第二，按全部五十州是第三。核查者指出没有交代范围，仍给 True。原 LIAR 与本地扩展版均保留真标签。原句里的排他性取决于参照组，模型判假不一定是读错排名。[PolitiFact，2013 年 12 月 6 日](https://politifact.com/factchecks/2013/dec/06/debra-medina/texas-near-top-local-debt-capita/)
3. **宣布打算做、当时能做、后来是否做是三个问题。** 上游 AVeriTeC 记为支持。原输入问答讨论当时的权限和认定条件，原句却描述未来行为。原核读按当时条件记反驳。复看发现这一步隐含了条件不变的假设。若只判断严格逻辑关系，更稳妥的是记作材料不足。这里仅核对 2020 年报道和措辞，不判断事后的政策变化。[FactCheck.org 当时的报道](https://www.factcheck.org/2020/06/trump-cant-designate-antifa-or-any-movement-domestic-terrorist-organization/)

## 两条假判真

4. **传播图和原图不同。** 检索段陈述的是传播图里的时钟读数。原核查稿另有来源对照，说明传播图经过修改。在传播图里能看到某个数字，不能说明原场景当时就是那个数字。[BOOM 原图对照](https://www.boomlive.in/fact-check/viral-picture-prime-minister-narendra-modi-clock-railway-station-morphed-image-social-media-20513)
5. **媒体复述和事件真实不同。** 检索段能拼出教师年龄、课堂和遭遇，但原作者说明是根据现实经历写成的虚构故事，转载时缺掉这一说明。原核读把报道的细节相符当成了事实有据，要求独立证实时应降为不足。[Alt News 溯源](https://www.altnews.in/india-today-tribune-fall-for-fictional-story-of-teacher-bullied-online-share-it-as-news/)

## 对分数有什么影响

保留最初密封意见，真判假 101 条里支持 19、不足 71、歧义 8、反驳 3。若把第三条降为不足，则不足 72、反驳 2。假判真 60 条里支持 2、不足 31、歧义 3、反驳 24。若把末两条都按真实性要求降为不足，则支持 0、不足 33，另两项不变。未改判卷答案，原分类器的 899/1,094、真判假和漏检完全不变。

两篇政治核查稿说明严格数值与原作者结论有时无法同时满足。它们只占 101 条误报中的两条，无法解释大多数失分。反过来，原核读者也可能将转述当成确认，或给未来事件附加了条件。保留两种读法有助于双人复核时说明分歧。本页没有将这些事后意见回填，也没有认定原作者写错。

[旧组抽样与转移](DIAGNOSIS.md) · [新数字组的核查对象](TARGET.md)
