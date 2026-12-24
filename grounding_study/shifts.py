"""Post-hoc descriptive accounting. No model weights, thresholds or text needed."""
import argparse
from collections import Counter,defaultdict
from math import comb
from fractions import Fraction
from pathlib import Path
import json

BASE=Path(__file__).resolve().parents[1]/'reports'/'grounding_20261221'


def check(test,label):
    if not test:
        raise ValueError(label)


def distribution(n,s,yes):
    """Exact number of permutations with each possible number of correct labels."""
    check(0<=s<=n and 0<=yes<=n,'Invalid conditional totals')
    return {n-s-yes+2*k:comb(s,k)*comb(n-s,yes-k)
            for k in range(max(0,yes+s-n),min(yes,s)+1)}


def neutral(blocks):
    total=1
    h={0:1}
    varying=0
    for n,s,yes in blocks:
        t=distribution(n,s,yes)
        varying+=n if len(t)>1 else 0
        total*=comb(n,yes)
        new=Counter()
        for a,b in h.items():
            for k,f in t.items():
                new[a+k]+=b*f
        h=new
    check(sum(h.values())==total,'Inconsistent randomization denominator')
    def quantile(percent):
        count=0
        for correct in sorted(h):
            count+=h[correct]
            if 1000*count>=percent*total:
                return correct
        raise ValueError('Missing quantile')
    return dict(varying=varying,expected=Fraction(sum(k*a for k,a in h.items()),total),
                low=quantile(25),high=quantile(975))


def decomposition(cases):
    """case = (byline or site, source, old verdict, following verdict)."""
    groups=defaultdict(list)
    new=Counter()
    before=Counter()
    toggles=Counter()
    revoked=0
    lost=0
    for site,y,old,now in cases:
        check(y in ('S','R') and {old,now}<={'S','R','U','X'},'Unexpected vote')
        if old in ('U','X'):
            before[y]+=1
            if now in ('S','R'):
                groups[site].append((y,now))
                new[y+now]+=1
        elif now in ('U','X'):
            revoked+=1
            lost+=int(y==old)
        elif old!=now:
            toggles['gain' if y==now else 'loss']+=1
    blocks=[(len(b),sum(y=='S' for y,_ in b),sum(z=='S' for _,z in b)) for b in groups.values()]
    reference=neutral(blocks)
    issued=sum(new.values())
    same=new['SS']+new['RR']
    diff=sum(int(y==b)-int(y==a) for _,y,a,b in cases)
    check(diff==same+toggles['gain']-toggles['loss']-lost,'Unaccounted changes')
    return dict(issued=issued,same=same,before=sum(before.values()),table=new,
                revoked=revoked,lost=lost,flips=toggles,net=diff,ref=reference)


def ordering(rows):
    groups=defaultdict(dict)
    for r in rows:
        key=r['group']
        y=r['truth']
        check(y in ('S','R') and y not in groups[key] and type(r['rank']) is int and
              r['rank']>=0,'Invalid ordering key')
        groups[key][y]=r
    pairs=Counter()
    for g in groups.values():
        check(set(g)=={'S','R'} and g['S']['cluster']==g['R']['cluster'],'Broken matching')
        a,b=g['S'],g['R']
        side='higher' if a['rank']>b['rank'] else ('same' if a['rank']==b['rank'] else 'lower')
        hits=int(a['x']=='S')+int(b['x']=='R')
        pairs[side,hits]+=1
    all_pairs=Counter()
    for a in [t for t in rows if t['truth']=='S']:
        for b in [t for t in rows if t['truth']=='R']:
            value=int(a['rank']>b['rank'])*2+int(a['rank']==b['rank'])
            same=a['cluster']==b['cluster']
            all_pairs[same,'score']+=value
            all_pairs[same,'n']+=2
    check(sum(h*n for (_,h),n in pairs.items())==sum(t['x']==t['truth'] for t in rows),
          'Pair totals do not reconstruct matches')
    return pairs,all_pairs


def news(path):
    data=json.loads(path.read_text(encoding='utf8'))
    check(data['name']==path.stem and len(data['rows'])==600,'Unexpected news source')
    index=data['methods'].index
    rows=[dict(r,x=r['votes']['focus'][index('X')]) for r in data['rows'] if r['panel']=='balanced']
    check(len(rows)==400 and len({r['id'] for r in rows})==400,'Invalid news group')
    stats={}
    for m,v,title in [('D','lex','D 关键词'),('D','focus','D 综合'),('C','focus','C 综合')]:
        diff=decomposition([(r['cluster'],r['truth'],r['votes'][v][index(m)],r['x']) for r in rows])
        stats[title]=diff
    return stats,ordering(rows)


def section(title,p):
    stats,(pairs,b)=news(BASE/(p+'.json'))
    lines=['## '+title,'',
        '| 对照 → X 综合 | 旧未表态 | X 新表态 | 新表态中答对 | 原本答错转对 | 原本答对转错方向 | 原本对而现未表态 | 正确数净增 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for key,s in stats.items():
        f=s['flips']
        lines.append(f"| {key} | {s['before']} | {s['issued']} | {s['same']} | {f['gain']} | "
                     f"{f['loss']} | {s['lost']} | {s['net']:+d} |")
    lines+=['','仅看旧系统未表态、X 新表态的题。以下按来源拆开。最后两列为同来源内随机交换新方向的描述性参照。','',
        '| 对照 | 真→支持 | 真→反驳 | 假→反驳 | 假→支持 | 有交换空间的题数 | 随机答对均值（中间 95%） | 实际超出均值 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for key,s in stats.items():
        n=s['table']
        r=s['ref']
        lines.append(f"| {key} | {n['SS']} | {n['SR']} | {n['RR']} | {n['RS']} | {r['varying']} | "
                     f"{float(r['expected']):.1f}（{r['low']} 至 {r['high']}） | {float(s['same']-r['expected']):+.1f} |")
    lines+=['','同一匹配对中，一条来源真、一条来源假。以下只看 X 的方向分数和锁定后输出。','',
        '| 真例的分数 | 两条都对 | 只对一条 | 都没对 | 对数 |',
        '| --- | ---: | ---: | ---: | ---: |']
    for k,label in [('higher','更高'),('lower','更低'),('same','相同')]:
        a,c,d=[pairs[k,i] for i in (2,1,0)]
        lines.append(f'| {label} | {a} | {c} | {d} | {a+c+d} |')
    within=b[True,'score']/b[True,'n']
    score=(b[True,'score']+b[False,'score'])/(b[True,'n']+b[False,'n'])
    lines+=['',f"真例分数严格更高的有 {sum(pairs['higher',i] for i in range(3))}/200 对。"
        f"对全部 40,000 种真伪组合，按平局折半计分，排序 AUC 为 {score:.4f}。"
        f"仅限相同署名或站点内的 {b[True,'n']//2:,} 种组合时为 {within:.4f}。"
        f"这两项均按真伪组合等权，同一条新闻会反复出现。",'']
    return lines


def build():
    text=['# 准确率变化有多少来自更愿意下结论','',
        '[主报告](REPORT.md) · [新闻比较](NEWS.md) · [复算程序](../../grounding_study/shifts.py) · '
        '[正文逐题表](article.json) · [搜索逐题表](search.json)','',
        '看过正文结果后增加的描述性分析。此时短搜索组尚未计分。固定两组各 400 条主样本，'
        '固定已经选定的 X。没有追加调参、验收条件或推理输入。额外反例没有真例，不能用来比较真假排序。','',
        '**正确数净增**等于新表态中答对的条数，加上原本明确表态且方向翻转后改对的条数，'
        '再减去旧答案正确却被反向或不再表态的条数。未表态包含证据不足和无效。'
        '旧未表态的题上，新增错误表态不改变二分类正确数，仍可能增加假判真和真判假。'
        '比较 D 关键词时还包含选段变化，其他两行固定相同的综合两段。','',
        *section('核查正文','article'),*section('短搜索材料','search'),
        '## 两个解释限制','',
        '1. 假定新表态的题号已定，在每个署名或站点内保留新判支持和反驳的数量，只随机交换方向。'
        '按超几何分布精确计数后把各组相加，报告均值和 2.5% 至 97.5% 分位。'
        '只有真假都出现且判决也有两个方向的小组，才有交换空间。无交换空间的题保留在总数中。'
        '该区间只描述这种打乱方式，不能排除题材、写作风格和其他线索，也不能代替抽样区间或证明模型理解了材料。',
        '2. 排序 AUC 衡量随机取一真一假时真例排在前面的频率。即使两者次序正确，'
        '它们也可能落在同一侧，或有一条落在保留区。匹配对没有进入推理。'
        '部署时也不能假定每两条新闻恰有一条真，不可把对内排序率当成逐条准确率。','']
    return '\n'.join(text).encode('utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('save','verify'))
    mode=parser.parse_args().mode
    path=BASE/'SHIFTS.md'
    content=build()
    if mode=='save' and not path.exists():
        with path.open('xb') as handle:
            handle.write(content)
    check(path.read_bytes()==content,'Transition accounting differs')
    print('Transition accounting OK')
