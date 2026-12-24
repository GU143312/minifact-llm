"""Anonymous, retrospective matched-material comparisons."""
from .scope import table, WHEN, NAME
from .lift import VIEWS, COHORT
from .core import need

TITLE={'aligned':'原两段','add':'按需补查','expanded':'全部扩大','given':'指定摘录'}
GROUP={'main':'主组','all':'全组',**NAME}


def report(stats,meta):
    parts=['# 补查找回了多少证据，模型改对了几题',
        '先看[主检验](REPORT.md)和[原两段](SCOPE.md)。本页遵循[补充登记](RECHECK_PLAN.md)，'
        '检索方式、触发条件和模型均已固定。知道原检验汇总成绩后，另将主组两个版本、'
        '额外反例及来源不足中实际替换的版本、同材料复读混排。'
        f'同一 Agent 对 {meta["n"]:,} 份材料记录了 {meta["anchors"]:,} 个逐字引处。'
        '读时隐藏来源裁决、旧意见、方法、时间组及模型输出。个案可能被认出，不能视为独立人工标注。',
        '## 按需补查没有稳定改善',
        '两个时间组各 400 条主组题，真例、反例各 200。每题固定 X，只改变给它的材料。'
        '“同向依据”要求按本次读法可以明确作出和题库相同的判断。“其中答对”还要求 X 也给这个答案。'
        '“未检出”含假判真。指定摘录用作者提供的位置，不能当作自动查找成绩。']
    rows=[]
    effort=[]
    risk=[]
    releases=[]
    for n,z in stats.items():
        groups=z['groups']
        for v in VIEWS:
            m=groups['main'][v]
            x=m['X']
            rows.append([WHEN[n],TITLE[v],x['answer'],x['same'],x['backed'],x['FP'],x['FA'],x['FN'],
                         f"{x['stop']}/{x['missing']}"])
            for y in ('R','risk'):
                if v not in groups[y]:
                    continue
                g=groups[y][v]['X']
                risk.append([WHEN[n],GROUP[y],TITLE[v],g['same'],g['backed'],
                             g['false_missed_despite'],g['false_found_without'],
                             g['false_without']-g['false_found_without'],g['FA'],g['FN']])
        for k in COHORT:
            h=groups[k]['add']
            o=groups[k]['aligned']['X']
            x=h['X']
            effort.append([WHEN[n],GROUP[k],x['n'],h['trigger'],h['swaps'],h['changed'],
                          f"{o['stop']}/{o['missing']}",f"{x['stop']}/{x['missing']}"])
        for k in ('S','R','risk'):
            for v,cells in groups[k]['strict'].items():
                if v not in VIEWS:
                    continue
                hit=cells['01']
                miss=cells['10']
                old=groups[k]['aligned']['X']
                new=groups[k][v]['X']
                need(new['same']-old['same']==hit['n']-miss['n'],'Evidence accounting')
                need(sum(c['01']-c['10'] for c in cells.values())==new['answer']-old['answer'],
                     'Verdict accounting')
                releases.append([WHEN[n],GROUP[k],TITLE[v],hit['n'],miss['n'],hit['n']-miss['n'],
                         hit['11'],hit['01'],hit['10'],hit['00']])
    parts.extend([table(['记录年','材料','答对','同向依据','其中答对','真判假','假判真','未检出',
                         '停下 / 材料不足'],rows),
        '按需补查使近期主组多答对 9 条，早期少答对 3 条。早期假判真增至 22 条，超过 20 条。'
        '全部扩大也存在相同的问题。把指定摘录直接交给模型，两批都答对得更少。'
        '材料限长、网页发布日期不在摘录、原句与来源的口径差异都会影响这一对照。'
        '更换后真判假仍多于用原两段的 D。详见[原始选择标准](GOALS.md)。',
        '## 拿到新证据之前，X 是否已经答对',
        '“新增”和“丢失”逐题对照原两段，以能否得出来源同方向的明确结论计数。'
        '最后四列只看新增的题，四列之和等于新增。原先有同向依据、替换后没有才计丢失。'
        '两边都没有同向依据时，可能是材料不足，也可能是材料给出相反方向。',
        table(['记录年','来源','换成','新增','丢失','净增','两次对','错转对','对转错','两次错'],releases),
        '按需补查新拿到反证的主组题中，近期 7/9、早期 9/11 在补查前后都已判反驳，'
        '分别只有 2 条和 1 条从未检出变成检出。早期还有 1 条反向变化。'
        '即便都换用扩大检索，拿到新反证且改对也仅 2/19 和 1/14。'
        '有依据的判断可以增加而系统准确率不提高。两次都对也不能证明系统没有使用材料。',
        '### 反例的四种结果',
        '有反证检出、有反证漏、无反证检出、无反证漏各不重叠。每行四项合计 200。'
        '“反证”指本次最多两段文字足以反驳完整原句。来源反例也可能在所给两段中受到支持。',
        table(['记录年','范围','材料','有反证','有反证检出','有反证漏','无反证检出','无反证漏',
               '假判真','未检出'],risk),
        '## 搜索范围与触发条件各自限制多少题'])
    bounds=[]
    choices=[]
    for n,z in stats.items():
        g=z['groups']
        c=g['R']['strict']['expanded']
        gain=c['01']
        lost=c['10']
        never=c['00']
        bounds.append([WHEN[n],gain['n']+never['n'],gain['trigger'],gain['n']-gain['trigger'],
                       never['trigger'],never['n']-never['trigger'],lost['trigger'],lost['n']-lost['trigger']])
        for k in ('main','S','R'):
            for a,name in (('auto','两份'),('three','三份')):
                t=g[k]['strict'][a]
                relaxed=g[k]['time'][a]
                choices.append([WHEN[n],GROUP[k],name,t['n'],t['same'],t['matched'],t['opposite'],
                    t['both'],t['uncontested'],t['none'],relaxed['same']])
    parts.extend(['只看各 200 条主组反例。原来无反证的题分成中间四列。'
        '判定“可补”只问同题扩大查找后读到反证没有，未触发的题也先离线算过。'
        '最后两列只看原本有反证、全部替换会失去反证的题。保留旧材料有时也有益。',
        table(['记录年','原无反证','触发可补','未触发可补','触发补不到','未触发补不到','触发丢失','未触发避开丢失'],bounds),
        '## 如果事先知道答案，挑最有用的一份',
        '两份指原两段和扩大后的两段。三份再加作者指定的摘录。每份单独判断。'
        '“同向”问是否至少有一份材料足以得出来源方向。“同份答对”还要求 X 在对应材料上作对。'
        '“有反向”可与同向重叠。“无争议答对”从同份答对中去掉出现过反向的题。'
        '“全不足”指每一份都不够。末列单独假设仅缺的时间都吻合。表中数量均为题数。',
        table(['记录年','范围','可选','题数','同向','同份答对','有反向','双向都有','无争议答对','全不足','放宽时间同向'],choices),
        '即使知道答案并能挑选，自动取得的两份里也只有 142 和 110 条反例存在反证，'
        '加上指定摘录变为 151 和 122 条。在这样的材料和读法下，如果每次判反驳都需要反证，'
        '即使三份任选也至少有 49 和 78 条未检出，距离上限 30 条还差 19 和 48 条。'
        '单独放宽时间也达不到 170。这个约束不适用于合并不同片段重新推理、检索更完整的记录或更改读法。'
        '即使三份里出现了同向依据，自动选中它、处理冲突和正确解读仍是另外三件事。',
        '## 补查成本和缺证据时能否停下',
        '“触发”按预先登记的条件决定。替换指输入内容确实改变，改判含不足与其他方向互换。'
        '本次离线算全组扩大检索，所以触发数是执行该策略所需的调用题数，不是本机实测节约时间。'
        '行之间有包含关系，主组分成真、反两行，全组另含额外反例和来源不足。最后两列分母按各自材料计算。',
        table(['记录年','范围','题数','触发','替换','改判','原停下 / 不足','补查停下 / 不足'],effort)])
    sensitive=[]
    for n,z in stats.items():
        g=z['groups']
        du=z['repeat']['verdict']
        agreed=sum(m for k,m in du.items() if k[0]==k[1])
        u=g['unknown']
        parts.append(f"{WHEN[n]} 年的 120 条来源不足，X 从保留 {u['aligned']['X']['answer']} 条变为"
                     f" {u['add']['X']['answer']} 条。另有原两段重读 {agreed}/72 条方向相同。"
                     '前行后列都按支持、反驳、不足排列。')
        parts.append(table(['首次 / 本次','支持','反驳','不足'],
                          [[a,*[du.get(k+j,0) for j in 'SRU']] for k,a in zip('SRU',['支持','反驳','不足'])]))
        for v in VIEWS:
            h=g['main'][v]
            t=h['time']
            m=h['unmasked']
            f=h['fresh']
            sensitive.append([WHEN[n],TITLE[v],t['same'],t['backed'],f"{m['backed']}/{m['n']}",
                              f"{f['backed']}/{f['n']}",h['D']['answer'],h['D']['backed']])
    parts.extend(['## 同题再读和口径变化',
        '重读的 144 条另从首次逐项核查未抽到的题里选，比较与原先整句读法的一致性。'
        '“不遮挡”和“未初抽”各按本栏分母给出满足严格依据且 X 答对的数量。'
        '未初抽只排除首轮逐项核查的题，不代表本次首次见到原句。D 也读取对应材料，按严格口径计。',
        table(['记录年','主组材料','放宽后同向','放宽且答对','不遮挡','未初抽','D 答对','D 同向且答对'],sensitive),
        '同一阅读者改判的次数与个别净增的量级接近。这里是固定样本的描述，不能由此给小幅变化作确定归因。'
        '复读时原有意见始终保留。只允许时间吻合的假设可能偏乐观，指定摘录尤其敏感。',
        '[补充登记](RECHECK_PLAN.md) · [匿名意见](lift.json) · [按组明细](lift_stats.json) · '
        '[计算程序](../../record_study/lift.py) · [独立复算](../../record_study/lift_check.py) · [返回总报告](REPORT.md)'])
    return ('\n\n'.join(parts)+'\n').encode('utf8')
