"""Small, independently usable tables made from the anonymous results alone."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path


OUT=Path(__file__).resolve().parents[1]/'reports'/'repair_20261223'
COHORTS={'late':'较晚','early':'较早'}
X='aligned.X'
Y='joint.Y'
A='original.Y'
LABELS={
    'literal.D':'3B 词项','aligned.D':'3B 原材料','expanded.D':'3B 补查','joint.D':'3B 合读',
    'literal.X':'X 词项',X:'X 原材料','expanded.X':'X 补查',
    'joint.refit_A':'单用原材料重训','joint.refit_C':'单用补查重训',
    A:'Y 只读原材料','supplement.Y':'Y 只读补查',Y:'Y 完整版',
    'joint.no_links':'去掉局部条件','joint.no_tail':'去掉续写概率','joint.no_surface':'去掉外部特征',
    'joint.no_joint':'去掉合读读数','joint.no_nine':'去掉 9B','joint.add_nine':'加入 9B',
    'joint.joint_four':'单用合读 4B 重训','joint.joint_nine':'单用合读 9B 重训',
    'literal.direct':'4B 词项直读','literal.match':'4B 词项对条件',
    'aligned.direct':'4B 原材料直读','aligned.match':'4B 原材料对条件',
    'expanded.direct':'4B 补查直读','expanded.match':'4B 补查对条件',
    'joint.direct':'4B 合读核支持','joint.match':'4B 合读找反驳',
    'nine.direct':'9B 合读核支持','nine.match':'9B 合读找反驳'}
TITLES={'balanced':'均衡','retrieved':'补查','tokens':'词元','combined':'跨规模',
        'larger':'偏大模型','detail':'跨规模加词元'}
TAGS={'number':'数字','unit':'单位','year':'年份或时间','speech':'转述','negation':'否定','multi':'多项'}
SLICES={**{side+k:label+v for k,v in TAGS.items() for side,label in [('with_','有'),('no_','无')]},
    'same_two':'两套用到同一组网页','added_date':'补查加引日期片段','new_reference':'新增指定网页',
    'no_reference':'合读未命中指定网页','reference_reused':'指定网页进入本轮开发输入',
    'overlap':'摘录与开发输入重合','no_train_exposure':'未发现与开发输入重叠',
    'no_ruling':'合读未见判词提示','no_copy':'合读未见整句照录'}
ARMS=[('balanced','S','主组真例'),('balanced','R','主组反例'),('risk','R','额外反例')]


def read(name):
    return json.loads((OUT/(name+'.json')).read_text('utf8'))


def check(ok,message):
    if not ok:
        raise ValueError('Summary tables: '+message)


def grid(head,rows):
    def line(items):
        check(len(items)==len(head),'Column count')
        return '| '+' | '.join(map(str,items))+' |'
    return '\n'.join([line(head),line(['---']+['---:']*(len(head)-1)),*[line(v) for v in rows]])


def rate(n,d):
    return f'{n/d:.2%}' if d else '—'


def interval(xs):
    return f'{100*xs[0]:+.2f} 至 {100*xs[1]:+.2f}'


def development(development):
    winner=development['winner']
    rule=winner['rule']
    rows=[]
    for k,top in development['by_title'].items():
        r,c=top['rule'],top['counts']
        rows.append([TITLES[k]+(' **入选**' if winner['index']==top['index'] else ''),
            r['penalty'],f"{r['neutral']/100:.2f}",f"{r['center']/100:.2f}",f"{r['gap']/100:.2f}",
            *(c[g]['correct'] for g in ('cal','earlier','recent')),top['key'][0],top['key'][2]])
    check(winner==development['by_title'][rule['title']],'Bad development winner')
    table=grid(['读数组合','惩罚','不足界限','支持中心','单侧留空','开发 /280','旧早期 /400','旧近期 /400',
                '漏检最大缺口','综合最大缺口'],rows)
    return [f"""## 旧题上的选择

用 1,280 条旧拟合题和三个轮流留出的旧组比较 {development['n']:,} 种设置。只按两套 D 的四项漏检及绝对限制，有 {development['safe']} 种满足计数。再加入真判假、准确率及相对 X 的要求，有 {development['passed']} 种同时符合计数。这里的数字都来自旧题，不用于宣称通过。每一行是该组合在[原定次序](CHOICE.md)中最靠前的设置。末两列为各留出组最差一项超过要求的万分位数，0 表示该层无计数缺口。""",table,
        '最后用全部 3,240 条旧题重训入选配置。表中的支持分和不足分都不代表概率。'
        '[选择凭据](development.json) · [留出分数](held_out.json) · [新题分数](values.json)']


def method_table(report):
    scores=report['all']
    check(set(scores)<=LABELS.keys() and {X,Y,A}<=scores.keys(),'Unknown arm')
    totals=[]
    for key,title in LABELS.items():
        if key not in scores:
            continue
        s=scores[key]
        check((s['n'],s['s'],s['r'],s['extra'],s['u'])==(400,200,200,200,120),'Main size')
        totals.append(['**'+title+'**' if key in (X,Y) else title,
            s['correct'],rate(s['correct'],400),s['strict'],s['missed'],s['fp'],s['true_u'],
            s['extra_strict'],s['extra_missed'],s['unknown_kept']])
    return grid(['方法','答对','准确率','假判真','未检出','真判假','真例停判或无效','额外假判真','额外未检出','不足保留'],totals)


def paired_table(report):
    totals=[]
    for transition,cmp in report['paired'].items():
        left,right=transition.split()
        moves=report['movements'][transition]
        s,r=moves['balanced_S'],moves['balanced_R']
        fixed=s['gained']+r['gained']
        broken=s['lost']+r['lost']
        check(fixed-broken==cmp['delta'],'Net change disagreement')
        totals.append([LABELS[left]+' → '+LABELS[right],fixed,broken,f"{fixed-broken:+d}",
            interval(cmp['stratified']),interval(cmp['pairs'])])
    return grid(['比较顺序','纠正','原对改错','净增正确','按真假重抽','按整对重抽'],totals)


def slice_table(report):
    out=[]
    for k,arms in report['by'].items():
        name='领域 · '+k[7:] if k.startswith('domain_') else SLICES[k]
        a,b=arms[X],arms[Y]
        check(a['n']==b['n']==a['r']+a['s'] and a['extra']==b['extra'],'Sliced denominators')
        def shift(field):
            return f"{a[field]} → {b[field]}"
        out.append([name,b['s'],b['r'],rate(a['correct'],a['n']),rate(b['correct'],b['n']),
                    shift('fp'),shift('strict'),shift('missed'),b['extra'],shift('extra_missed')])
    return grid(['条件','真例','反例','X 准确率','Y 准确率','真判假','假判真','未检出','额外反例数','额外未检出'],out)


def models(news,selection):
    body=['# 固定候选与各项对照',
        '[主要结论](REPORT.md) · [核读对照](BASIS.md) · [交互版](comparison.html) · [逐项计数](news.json)',
        *development(selection),"""## 怎样读下面的表

- 每个时段用 400 题统计准确率。两种漏检以 200 个主组反例为分母，真判假及真例停判以 200 个主组真例为分母。额外两项各有 200 个反例，末列有 120 个原生不足。反例被判支持包含在未检出里。主组真例和反例的不足或无效都算错。
- 3B 为原生成基线。X 为原分类器。Y 只读一侧时，沿用完整的训练结果，把单侧材料放到两个位置，合读时去重。这样做可能造成输入分布变化。单侧重训按旧信号配比与 Y 的惩罚及界限在全量旧题上重训。
- 去掉局部条件去除单独的条件特征。去掉外部特征同时去掉相关性、推断、表面特征和局部条件。去掉合读读数只去除两种规模合读的首位置分数与向量，仍保留续写分等其余信号。每个去除对照均重新归一并拟合。4B、9B 的原始问法只比较三个候选词。只有 Y 参加正式验收。
- 同题变化里，纠正和原对改错各以同批 400 题计。两种 95% 增量区间用百分点表示，分别按真假分层及整对重抽 10,000 次。对照多，未做联合校正，不根据最大增量重选。
- 分组表按题面程序标记和材料检查结果划分，可能重叠。箭头是 X 到 Y 的条数变化。领域和有无条件分别统计，某些子组的真假比例不同。没发现重合只说明通过了列出的筛查。零分母用横线。"""]
    for name,title in COHORTS.items():
        data=news[name]
        body.extend([f'## {title}组',method_table(data),'### 同题变化',paired_table(data),
            '### 真例误判和漏检集中在哪里',slice_table(data)])
    return '\n\n'.join(body)+'\n'

def merge_readings(rows,main,reserve,excerpts):
    rest=main['additional']+reserve['additional']
    more={x['id']:x['read'] for x in rest}
    designated={x['id']:x for x in excerpts['items']}
    check(len(more)==len(rest)==520 and len(designated)==len(rows)==720,'Coverage')
    check(set(more)=={x['id'] for x in rows if not x['read']},'Unexpected repeat vote')
    check(set(designated)=={x['id'] for x in rows},'Excerpt join')
    joined=[]
    for item in rows:
        code=item['id']
        notes=item['read'] or more[code]
        h=designated[code]
        joined.append(dict(item,read=dict(notes,H=h['H']),literal=h['literal']))
    return joined


def verdict(r,arm):
    a,b=arm.split('.')
    return r['pred'][a][b]


def basis_side(r,arm):
    return r['read'][arm]['answer']


def level(r,arm):
    a=basis_side(r,arm)
    check(r['truth'] in 'SR' and a in 'SRU','Unexpected evidence direction')
    return 'same' if a==r['truth'] else 'undecided' if a=='U' else 'opposite'


def samples(rows):
    for part,key,title in ARMS:
        subset=[r for r in rows if r['part']==part and r['truth']==key]
        check(len(subset)==200,'Unbalanced diagnostic')
        yield subset,title,key


def attributable(rows):
    out=[]
    for items,title,y in samples(rows):
        for arm,side in [(X,'A'),(A,'A'),(Y,'J')]:
            correct=[v for v in items if verdict(v,arm)==y]
            c=Counter(level(r,side) for r in correct)
            other=[v for v in items if verdict(v,arm)!=y]
            w=Counter(level(r,side) for r in other)
            check(sum(c.values())+sum(w.values())==len(items),'Attribution total')
            out.append([title+' · '+LABELS[arm],len(correct),c['same'],c['undecided'],c['opposite'],
                       len(other),w['same'],w['undecided'],w['opposite']])
    return grid(['分组与方法','答对','同向','不足','反向','未答对','同向','不足','反向'],out)


def basis_change(rows):
    out=[]
    for items,title,y in samples(rows):
        cells=Counter()
        for r in items:
            source=basis_side(r,'A')==y
            final=basis_side(r,'J')==y
            for a in (X,A):
                original=verdict(r,a)==y
                current=verdict(r,Y)==y
                cells[(a,source,final,original,current)]+=1
        for s,t,label in [(0,1,'新增'),(1,0,'失去'),(1,1,'保留'),(0,0,'均无')]:
            def parts(arm):
                return [cells[arm,s,t,i,j] for i,j in ((1,1),(0,1),(1,0),(0,0))]
            x,a=parts(X),parts(A)
            check(sum(x)==sum(a) and sum(x[:2])==sum(a[:2]),'Change decomposition')
            out.append([title+' · '+label,sum(x),sum(x[:2]),*x,*a])
    return grid(['分组与同向依据','条数','Y 答对','X 也对','纠正 X','改错 X','均错',
                 '单侧也对','纠正单侧','改错单侧','均错'],out)


def failures(rows):
    out=[]
    for items,title,y in samples(rows):
        rules=([('真判假','R'),('停判或无效','UI')] if y=='S' else [('假判真','S'),('未检出','SUI')])
        for name,bad in rules:
            group=[r for r in items if verdict(r,Y) in bad]
            tags=Counter(r['read']['J']['tag'] for r in group)
            row=[sum(tags[x] for x in k) for k in ('S','R','TD','N','A','V','P','E','C')]
            check(sum(row)==len(group),'Missing reading code')
            out.append([title+' · '+name,len(group),*row])
    return grid(['Y 的错误','总数','支持','反驳','仅缺时间','数量或范围','事件或对象','状态或归因',
                 '其他事实','无关','冲突或歧义'],out)


def critical(rows):
    out=[]
    for items,title,y in samples(rows):
        bad='R' if y=='S' else 'SUI'
        group=[r for r in items if verdict(r,Y) in bad]
        original=[v for v in group if verdict(v,X) not in bad]
        for reason,part in [('全部',group),('相对 X 新增',original)]:
            changes=Counter()
            for r in part:
                has=basis_side(r,'J')==y
                specified=basis_side(r,'H')==y
                if has:
                    changes['readable']+=1
                elif not specified:
                    changes['neither']+=1
                elif r['literal']:
                    changes['literal']+=1
                elif r['hits']['J']['document']:
                    changes['other']+=1
                else:
                    changes['missing']+=1
            check(sum(changes.values())==len(part),'Unmapped error')
            out.append([title+' · '+reason,len(part),changes['readable'],changes['missing'],
                        changes['other'],changes['literal'],changes['neither']])
    return grid(['Y 的真判假或未检出','条数','合读已有依据','仅摘录且未命中页','仅摘录且命中页',
                '仅摘录但全文已在','两边都无'],out)


def extra_unknown(rows):
    part=[r for r in rows if r['part']=='unknown']
    check(len(part)==120,'Native U denominator')
    out=[]
    for method,side in [(X,'A'),(A,'A'),(Y,'J')]:
        for tag,label in [('S','材料支持'),('R','材料反驳'),('U','材料不足')]:
            cnt=Counter(verdict(r,method) for r in part if basis_side(r,side)==tag)
            out.append([LABELS[method]+' · '+label,sum(cnt.values()),cnt['S'],cnt['R'],cnt['U'],cnt['I']])
    return grid(['方法与核读意见','条数','系统支持','系统反驳','系统保留不足','无效'],out)


def basis(population):
    body=['# 补查材料和答对之间的关系',
        '[主要结论](REPORT.md) · [模型对照](MODELS.md) · [交互页](comparison.html) · [初抽核读](readings.json) · '
        '[全部主组](census.json) · [额外反例与原生不足](reserve.json) · [指定摘录](reference.json)',
        """## 阅读方法

- 每个时段按主组真例、主组反例、额外反例各 200 条分开算。对原方案 X 和只读原材料的 Y，先看原材料的核读意见。对完整的 Y，看两种材料合读的意见。主组停判或无效也算错。假判真已算在未检出里。
- 同向指核读意见与题库标签同向。反向表示核读时读出相反结论。不足表示没能从这份材料判定整句。核读是同一 Agent 多次读材料形成的诊断，不能假定等于现实真相。命中指定网页不等于看到了决定性的事实。
- 同向依据变化表分两种对照。先看旧 X 到新 Y，再看保持 Y 的判别方法、只加材料。每个对照的四列分别列出一直正确、改对、改错和始终未答对。前两列之和应当都等于 Y 答对数。核读和模型在同一题改变方向，仍不足以证明模型使用了那处引文。
- 错误原因按合读给出的单个主要缺口统计。支持或反驳表示材料可给出明确方向。仅缺时间仍归入不足，未代替无法确认的事件日期。
- 指定摘录是额外一次单独阅读，没有给判决器。看真判假或未检出时，先数合读已有同向依据的题，其余分成仅指定摘录有依据、两份都没有。仅指定摘录有依据再分三列。未命中与命中指定页两列都要求摘录全文没有原样出现。全文已在却读法不同，不能归因于漏检网页。新增指 X 原来没有此项错误。两边都无包含一方或双方给出反向意见的情形。
- 原生不足是题库给出的原标签。另一组材料可能支持或反驳，因此另列各自的三种核读意见和系统输出，不把这一组并入主组准确率。"""]
    for name,title in COHORTS.items():
        rows=population[name]
        body.extend([f'## {title}组','### 答对与未答对各有多少依据',attributable(rows),
                     '### 从原材料到合读，同向依据有何变化',basis_change(rows),
                     '### 错误对应的核读方向与主要缺口',failures(rows),
                     '### 如果能拿到题库指定的那一段',critical(rows),
                     '### 原生不足时系统怎样回答',extra_unknown(rows)])
    return '\n\n'.join(body)+'\n'


def render(create):
    outputs={'MODELS':models(read('news'),read('development'))}
    main,reserve,reference=map(read,['census','reserve','reference'])
    outputs['BASIS']=basis({g:merge_readings(read(g),main[g],reserve[g],reference[g]) for g in COHORTS})
    for name,body in outputs.items():
        target=OUT/(name+'.md')
        raw=body.encode('utf8')
        if create and not target.exists():
            with target.open('xb') as f:
                f.write(raw)
        check(target.read_bytes()==raw,'Changed tables in '+name)
        print(name,'OK',sum(line.startswith('|') for line in body.splitlines()),'lines with cells')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('op',choices=('create','verify'))
    render(cli.parse_args().op=='create')
