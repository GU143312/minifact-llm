"""Build the after-the-fact tables without accessing the source text."""
from .arguments import (CATEGORIES, TOPICS, METRICS, MODES, SYSTEMS, SCOPES, LAYERS, X, Y)
from .effects import grid, COHORTS


METHOD={'literal.D':'词项 D','aligned.D':'原材料 D',X:'原方案 X',Y:'本轮 Y'}
PARTS={'S':'主组真例','R':'主组反例','risk':'额外反例','unknown':'原生不足'}
TYPE={'fp':'真判假','hold_s':'真例停判','strict':'假判真','hold_r':'反例停判',
      'control':'答对对照','other':'另补冲突'}
MODE={'strict':'严格','wide':'宽'}
REASON={'K':'有依据','F':'直接冲突','B':'换了问题','G':'结论过强','E':'外加信息','Q':'难以定向'}
TOPIC=dict(zip(TOPICS,['时间','数字范围','对象','状态等','动作','其他'],strict=True))


def by_order(d,keys):
    return [d.get(t,0) for t in keys]


def explain(label,d):
    return [label,d['n'],*by_order(d['category'],CATEGORIES),d['opposite'],d['ok'],d['in_H'],d['both']]


def levels(p):
    for k in ('S','R','risk'):
        for layer in LAYERS:
            if layer in p['sample'][k]:
                yield PARTS[k]+' · '+TYPE[layer],p['sample'][k][layer]


def span(z):
    x,a,b=z
    return str(x) if a==b else f'{x}（{a} 至 {b}）'


def core(p,mode):
    sample=p['sensitivity'][mode]
    z=sample['counts']
    seq=[]
    for k in SYSTEMS:
        seq.append([METHOD[k],*[span(z[k+'/'+m]) for m in METRICS]])
    for k in SYSTEMS:
        if k!=Y:
            seq.append(['Y 减 '+METHOD[k],*[span(z['relative/'+k+'/'+m]) for m in METRICS]])
    return [f"**{MODE[mode]}口径**有 {len(sample['ids'])} 条主组二类冲突。"
            f"反例数为 {span(z['negatives'])}，真例数为 {span(z['positives'])}。",
            grid(['方法或差值','答对','假判真','未检出','真判假'],seq)]


def shared_names(phase,p):
    rows=[]
    for t in p['shared']['total']['items']:
        yes=lambda k:'有' if t[k] else '无'
        rows.append([phase+' '+str(t['id']),'主' if t['part']=='balanced' else '额外',
                 *[t[k] for k in ('first','H','J','W')],yes('in_J'),yes('in_W'),t['target'],
                 REASON[t['category']],TOPIC[t['topic']]])
    return rows


def document(result,meta):
    cats=[REASON[k] for k in CATEGORIES]
    head=['分组','条数',*cats,'反向','切题且有据','正文同向','两者兼有']
    totals=[]
    pairs=[]
    for g,t in COHORTS.items():
        p=result[g]
        for k,label in [('errors','全部错误'),('control','答对对照')]:
            totals.append(explain(t+' · '+label,p[k]))
        for k,label in [('R','主组反例'),('risk','额外反例')]:
            v=p['shared'][k]
            z=v['with_rebuttal']
            pairs.append([t+' · '+label,v['n'],*[v['counter'][b] for b in ('first','H','J','W')],
                          v['nowhere'],v['literal']['in_J'],v['literal']['in_W'],z['n'],z['seen_without_rebuttal']])
    n=meta['selected']
    mistakes=sum(p['errors']['n'] for p in result.values())
    logs=sum(meta['citations'])
    body=[
      '# 题库解释里的理由，能从指定正文推出吗',
      '[主要结果](REPORT.md) · [事后核对方案](RATIONALE_PLAN.md) · [原材料和补查](BASIS.md) · '
      '[追加复读](REVIEW_RESULTS.md) · [匿名编码](arguments.json) · [完整计数](argument_stats.json)',
      f'**事后诊断，保留所有正式标签与判决。** 在 1,440 题上核对了题库指定摘录与对应存档正文，'
      f'每条都是同一行的全部文字。另逐条对照 {n} 份解释，含主组及额外反例中 Y 的全部 {mistakes} 个错误、'
      f'80 个按题库答对的对照和另外 {n-mistakes-80} 个末句冲突。'
      f'共检查 {logs} 个引用位置。原生不足只匹配末句，没有纳入解释分类。',
      '同一 Agent 在见过主要结果并多次接触原句后作判断。页面隐藏了标签和模型判决，解释本身常会明示结论。'
      '本次只问解释在谈什么、决定性的理由能否从这些文字推出。没有去网上验证事实。'
      '存档可能不覆盖原网页全部信息。错误题被有意多抽，不能据此估计全库的错标率，也不能代替人工裁定。',
      '## 判断依据',
      '按原句核对事件、时期、统计单位、限定词和出处。支持需覆盖整句，反驳只需一个同口径的明确冲突。'
      '每条只选最影响判定的一个原因。前六项互斥，顺序和例外见[分类约定](RATIONALE_PLAN.md)。',
      '- 有依据表示解释的关键判断有正文支持。直接冲突表示前提或结论与文字、推理或算术矛盾。'
      '换了问题包括换了对象、口径，或要求原句未声称的更强条件。\n'
      '- 结论过强包括把未证实当作错误、把可能当作已经发生。外加信息表示依赖正文之外的关键事实。'
      '难以定向包括保留意见、含糊和推理不明。\n'
      '- 反向只数解释明确给出与二类标签相反的方向。切题且有据要求解释与标签同向并且正文有依据。'
      '正文同向是较早一次按指定正文 H 核读得到的意见。末四项独立计数，不能相加。',
      grid(head,totals),
      '## 两个系统都把反例判成真时',
      '先后四次核读分别为首次合读 J、题库指定正文 H、重新读 J、在 J 后再加最多两段的 W。'
      '前四列计各次明确读出反证的数量。四次均无反证可包含支持或不足。'
      '全文在场指 H 全部文字在某一段中逐字出现。末列同时要求解释给出有依据的反驳、W 包含 H 全文且复读 W 没读出反驳。'
      '这些分歧不能一律归因为漏搜网页。',
      grid(['反例','条数','首次 J','H','复读 J','复读 W','四次均无','J 含全文','W 含全文','解释反驳有据','其中已在 W 却未读出'],pairs),
      '## 如何读后面的表',
      'S 支持，R 反驳，U 证据不足，X 表示解释没有可辨方向，短横线表示末句未命中句式。'
      '方向栏中的 X 与方法栏的原方案 X 含义不同。停判指不足或无效。'
      '“另补冲突”只列尚未被错误组或答对对照覆盖的宽口径末句冲突，不会重复计入。',
      '末句匹配沿用[上一阶段两套固定句式](../record_20261222/ENDING_PLAN.md)。'
      '严格口径只认指定结尾，宽口径允许少一个连接词或另一种否定措辞。'
      '原生不足的差异数是出现明确方向的数量，不能等同二类冲突。',
      '敏感性表只看主组。对每一条二类冲突，允许在题库原标签与相反末句之间任选一个，所有方法共用同一版本。'
      '逐题算每个计数或差值的两种贡献，再分别加总各题最小值和最大值。'
      '表内先列原值，括号内为这一项所有组合的范围，无括号表示不变。不同列未必同时达到极值。'
      '分母会变，所以只给个数。没有重新验收或给出改标后的新成绩，这也不是置信区间。']
    for g,t in COHORTS.items():
        p=result[g]
        body.extend(['## '+t+'组','### 按错误类型与对照分开',
              grid(head,[explain(label,a) for label,a in levels(p)]),
              '下表仅看未能同时满足“解释与标签同向且有充分依据”的条目。'
              '时间含参照期，数字范围含单位和比较，对象含指代和地点，状态等含归属、程度、因果和否定。',
              grid(['分组','条数',*TOPIC.values()],[[label,a['n']-a['ok'],*by_order(a['problem_topic'],TOPICS)]
                       for label,a in levels(p)]),
              '### 解释结尾与标签',
              grid(['分组与句式','分母','末句支持','末句反驳','未命中','与标签不同'],[
                   [PARTS[k]+' · '+MODE[m],p['closing'][k][m]['n'],
                    *by_order(p['closing'][k][m]['stated'],'SR-'),
                    len(p['closing'][k][m]['difference'])] for k in SCOPES for m in MODES])])
        if p['conflicts']:
            body.append(grid(['题号','标签组','严格','宽','H','首次 J','X','Y','解释方向','主要判断','条件'],
              [[r['id'],PARTS[r['part']],*[r[k] for k in ('strict','wide','H','J','X','Y','target')],
                REASON[r['category']],TOPIC[r['topic']]] for r in p['conflicts']]))
        else:
            body.append('这组未检出二类结尾冲突。')
        body.append('### 极端读法的计数影响')
        for mode in MODES:
            body.extend(core(p,mode))
    body.extend(['## 共同假判真的匿名索引',
                '题号与[交互页](comparison.html)相同。按时段与题号定位。'
                '本机另有带引文的 reason_review.html，已经显示解释和判决，不能用作独立核读卷。',
                grid(['时段与题号','反例','首次 J','H','复读 J','复读 W','J 含全文','W 含全文','解释方向','主要判断','条件'],
                     [s for g,t in COHORTS.items() for s in shared_names(t,result[g])])])
    return '\n\n'.join(body)+'\n'
