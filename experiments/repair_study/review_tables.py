"""Small, deterministic Chinese tables. Aggregates only, no item-level materials."""
from .crosscheck import X, BASE, THREATS

COHORT={'late':'较晚','early':'较早'}
STRATA={'dispute':'全部分歧','shared':'双方同错','check':'混入对照'}
PART={'S':'主组真例','R':'主组反例','risk':'额外反例','unknown':'原生不足'}
KEYS={'reading':'同一 Agent 复读','four.direct':'4B 核条件','four.match':'4B 找反证',
      'nine.direct':'9B 核条件','nine.match':'9B 找反证'}
SIDE={'J':'原合读','W':'再补查'}


def row(*fields):
    return '| '+' | '.join(str(s) for s in fields)+' |'


def header(*cols):
    return [row(*cols),row('---',*(['---:']*(len(cols)-1)))]


def triple(d):
    return ' / '.join(str(d.get(t,0)) for t in 'SRU')


def detail(z):
    return [z['correct'],f"{z['correct']/4:.2f}%",z['strict'],z['missed'],z['fp'],
            z['extra_strict'],z['extra_missed'],z['unknown_kept']]


def ceiling(code,d):
    a=d['limits']
    free=a['all_items']
    total=free['attained']
    witness=free['witness']
    lines=['### 无误复核至少要改对多少','',
           *header('反例组','Y 漏检中双方判真','双方不足','只过假判真界','只过未检出界',
               '两项同时过','分歧全对后仍需')]
    for p,name in [('balanced','主组'),('risk','额外')]:
        after=a['shared_after_perfect'][p]
        cells=after['cells']
        need=free[p]['minimum']
        lines.append(row(name,cells['SS'],cells['UU'],need['strict'],need['missed'],
                        need['both'],after['additional']['both']))
    lines+=['',f"在 Y 的错误中任选，另须纠正 {free['fp_required']} 条真判假，合计至少 **{total} 条**。"
             f"若分歧已全部纠正，还须从双方同错中改对 **{a['after_required']} 条**。"
             '两种假设的起点不同，不能将这两个数相加。','']
    if witness:
        bounds=witness['checks'][X]
        interval=bounds['delta']
        lines+=[f"找到一组恰好 {total} 条的纠正组合，同时满足两套 D 和 X 的各项数值检验。"
                f"它相对 X 的增量下限为分层 {100*interval['stratified'][0]:.2f}、"
                f"整对 {100*interval['pairs'][0]:.2f} 个百分点。"
                f"四项漏检差值上界的最大值为 {max(bounds['risks'][k]['limit'] for k in THREATS)*100:+.3f} 个百分点。"
                '这仅证明所需数量可达，不能告诉系统选哪几题。','']
    lines+=header('可纠正的反例须具备反证','主组可纠正','主组两项可过','额外可纠正','额外两项可过')
    for k,label in [('prior','首次 J'),('J','重读 J'),('W','W'),('either','重读 J 或 W'),('all_reads','三次任一次')]:
        v=d['with_basis'][k]
        cells=[]
        for p in ('balanced','risk'):
            cells.extend([v[p]['eligible'],'是' if v[p]['minimum']['both'] is not None else '否'])
        lines.append(row(label,*cells))
    return lines+['','这里同样假设绝不改错，只问能否纠正足够多且位置合适的错误。'
        '某条反例新增或消失会怎样改变差值上界，取决于 X 在该题上给的方向。','']


def evidence(d):
    v=d['repeated']
    lines=['### 复读同样的 J，再和 W 比较','',
       f"在抽到的 {v['n']} 条里，首次与重读 J 的三类方向相同 {v['direction']} 条，"
       f"细分原因也相同 {v['category']} 条。比较 J 与 W 时统一使用重读的 J，保留首次意见。"
       '不同材料造成的变化可能混有同一读者的波动。','',
       *header('分层与题型','题数','J 同向','W 同向','新增','丢失','新增引新段','新增引新文字','重读 J 一致')]
    for k,label in STRATA.items():
        for t in ('S','R','risk'):
            v=d['layers'][k][t]
            if v['n']:
                lines.append(row(label+' · '+PART[t],*(v[u] for u in ('n','j','w','gained','lost','added','fresh','agreement'))))
    lines+=['','原生不足按方向计，三格依次为支持、反驳、仍不足。此处不以出现方向为错误。','',
            *header('分层','题数','J','W','重读 J 一致')]
    for k,label in STRATA.items():
        v=d['layers'][k]['unknown']
        if v['n']:
            lines.append(row(label,v['n'],triple(v['J']),triple(v['W']),v['agreement']))
    lines+=['','### 单看 Y 仍漏掉的反例与误判的真例','',
            *header('Y 的错误','题数','J 支 / 反 / 缺','W 支 / 反 / 缺','新增同向','其中引新文字','丢失同向')]
    for k,label in [('true_fp','真判假'),('true_stop','真例停判'),('R_S','主组假判真'),('R_U','主组反例停判'),
                    ('R_shared_S','其中双方判真 · 主组'),('risk_S','额外假判真'),('risk_U','额外反例停判'),
                    ('risk_shared_S','其中双方判真 · 额外')]:
        v=d['y_errors'][k]['all']
        if v['n']:
            lines.append(row(label,v['n'],triple(v['J']),triple(v['W']),v['gained'],v['fresh'],v['lost']))
    return lines+['','“其中双方判真”是各自假判真的子集。若 W 与题库相反，可能有资料冲突、'
        '时间或范围误解、标注问题或核读错误。保留原标签。','']


def compare(d):
    a=d['limits']
    lines=['### 如果只复核分歧','',
        f"两系统判决不同 {a['perfect']['n']}/720 条，主组、额外反例中同方向且都错的另有 {a['shared']} 条。"
        '以下均只改分歧，其他保留 Y。改对、改错只数主组相对 Y 的变化。最后一列是全部数值要求，含两套 D 与 X。','',
        *header('裁决来源','答对','准确率','假判真','未检出','真判假','额外假判真','额外未检出','不足保留','改对','改错','达标')]
    def score(label,s):
        y=s['changes']['balanced']
        return row(label,*detail(s['metrics']),y['corrected'],y['broken'],'是' if s['numeric'] else '否')
    lines.append(score('知道答案',a['perfect']))
    for k,label in KEYS.items():
        for side in 'JW':
            lines.append(score(side+' · '+label,d['replace'][side][k]))
    lines+=['','### 把两边都判真的一部分题也送审','',
       '在所有分歧之外，双方都判支持、而 9B 找反证的问法没有判支持时也送审。'
       '下表是理想情况下的上限。新增题按原标签分列。','',
       *header('触发来源','加送','主组真例','主组反例','额外反例','原生不足','总送审','理想主组正确','剩余主组假判真','剩余额外假判真','达标')]
    for k in 'JW':
        t=d['alerts'][k]
        z=t['ideal']
        m=z['metrics']
        lines.append(row(k,t['extra'],*(t['by'][v] for v in PART),z['n'],m['correct'],m['strict'],m['extra_strict'],
                         '是' if z['numeric'] else '否'))
    lines+=['','同题漏检差单侧上界相对 X，以百分点计。假判真已包含在未检出中。','',
       *header('理想复核','主组假判真','主组未检出','额外假判真','额外未检出','两套 D 均通过')]
    for k,z in [('只送分歧',a['perfect']),('再用 J 提醒',d['alerts']['J']['ideal']),('再用 W 提醒',d['alerts']['W']['ideal'])]:
        lines.append(row(k,*(f"{100*z['checks'][X]['risks'][r]['limit']:+.3f}" for r in THREATS),
                       '是' if all(z['checks'][b]['passed'] for b in BASE) else '否'))
    return lines+['']


def readers(d):
    count=d['added']
    hit=d['retrieval']
    lines=['### 给全部 720 条增加材料','',
          f"加两段 {count.get('2',0)} 条，加一段 {count.get('1',0)} 条，原样保留 {count.get('0',0)} 条。"
          '每格是指定页在 J 和 W 中的命中次数。检索原页行命中不说明来源独立或材料足够。','',
          *header('题型','指定页','重叠至少 30 字','重叠过半','单段完整覆盖')]
    for p,label in [('balanced','主组 /400'),('risk','额外 /200'),('unknown','原生不足 /120')]:
        lines.append(row(label,*(f"{hit[p][k]['J']} → {hit[p][k]['W']}" for k in ('document','thirty','majority','all'))))
    lines+=['','只比较两种规模的原始三选一判决。以下不是给 Y 的分类器换材料。','',
            *header('问法与材料','答对','准确率','假判真','未检出','真判假','额外假判真','额外未检出','不足保留')]
    for k,label in KEYS.items():
        if k in d['readers']:
            for s in 'JW':
                lines.append(row(label+' · '+s,*detail(d['readers'][k]['metrics'][s])))
    lines+=['','J 到 W 的双向变化。前三类依次为改对 / 改错，原生不足为转为不足 / 离开不足。','',
            *header('问法',*PART.values())]
    for k,t in d['readers'].items():
        lines.append(row(KEYS[k],*(f"{t['by'][v]['gained']} / {t['by'][v]['lost']}" for v in PART)))
    lines+=['','在全部分歧及双方同错中，只看 W 新增同向依据且有新文字引文的题。'
            '每格依次为 J 已判对、由错改对、由对改错、W 最终判对。样本极少。','',
            *header('问法','符合条件','J 对 / 改对 / 改错 / W 对')]
    for m in d['readers']:
        cases=[(y,d['layers'][s][k]) for s in ('dispute','shared') for k,y in [('R','R'),('S','S'),('risk','R')]]
        entries=[(ans,old,new,n) for ans,q in cases for (old,new),n in q['delta_on_fresh'][m].items()]
        before=sum(n for ans,o,w,n in entries if o==ans)
        gain=sum(n for ans,o,w,n in entries if o!=ans==w)
        loss=sum(n for ans,o,w,n in entries if o==ans!=w)
        after=sum(n for ans,o,w,n in entries if w==ans)
        lines.append(row(KEYS[m],sum(q['fresh'] for ans,q in cases),f'{before} / {gain} / {loss} / {after}'))
    return lines+['']

def document(result,raw):
    lines=['# 只把分歧交给复核，风险能降到要求吗','',
       '[报告](REPORT.md) · [事后检查方案](FOLLOWUP_PLAN.md) · [数值要求](GOALS.md) · '
       '[匿名增量记录](followup.json) · [全部复算](review_stats.json)','',
       '**这是已见正式结果后做的诊断。** X 为原方案，Y 为已冻结的候选。'
       '分歧指两套判决不同，包括一方停在不足的情形。只看题库统计时，主组 400 题，'
       '主组反例、主组真例及额外反例各 200 题，原生不足另计 120 题。没有替换任何原始结论。','',
       '1. 理想复核能事先知道正确答案。先算把所有分歧全部判对的上限。再从 Y 的错误里任选，'
       '要求反例只能从支持或不足改成反驳，真例只能改为支持。'
       '对反例按 X 的三个方向与 Y 的两种错误交叉成六格，枚举各格的纠正数量。'
       '每项风险分别计算相对 X 新增多少、消除多少，再求保守差值上界。'
       '由于 Y 已过两套 D 的漏检要求，单纯修正错误不会使它们变差。'
       '各组下界相加后再用一组具体分配验证所有条件，包括两种重抽。'
       '纯纠错下达到要求所需的最少条数与实际要检查多少条是两件事。',
       '2. J 保留原合读材料，W 在末尾加最多两份额外片段。432 条同一 Agent 在两遍各看一个版本，'
       f"引文共 {sum(raw['citations'].values())} 处。核读有意覆盖了所有分歧和主组、额外反例中双方同错的题。"
       '抽样混入的对照不加权推广。原意见、标签、分层和模型结果在两遍内未显示，但已知总体结果且读过相似文字。'
       '材料长度和重复也可能泄露版本。独立人工仍未完成。',
       '3. 同向是阅读方向与题库一致。新增和丢失按重读 J 与 W 逐题配对。'
       '新增引新段要求至少一处引文在追加的段里，新增引新文字还要求至少一处这样的引文在旧段中未逐字出现。'
       '不能因此断定引文是唯一必要信息，或认定模型使用了该引文。'
       '同一库中的不同网页也可能是转载。',
       '4. 两个模型各混入 24 条原始 J 的重复测量，提示、首位置读数、隐向量和候选词核对通过。'
       '改变材料也会改变序列长度与位置。所有模拟转交保持未选中题目的 Y 不变，'
       '模型按原始三选一读数复答，均不重训。即使数值达标也不能通过事后分析宣称可以部署。','']
    for g,label in COHORT.items():
        d=result[g]
        lines+=['## '+label+'组','']+ceiling(g,d)+evidence(d)+compare(d)+readers(d)
    return '\n'.join(lines).strip()+'\n'
