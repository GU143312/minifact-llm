"""How many predictions at least have to change? No case or score is selected for inference."""
import argparse
from collections import Counter
from itertools import product
from .core import OUT,require
from .crosscheck import fetch,risk_sets,vote
from .risk_profile import upper
from .export import write_blob


def joint(n,before,current,cap):
    """Count possible remaining harms jointly across the two comparators."""
    require(len(before)==2 and max([len(current),*map(len,before)])<=n and cap>=0,
            'Missing reference')
    size=Counter(tuple(int(i in old) for old in before) for i in current)
    maximum=-1
    for remaining in product(*(range(k+1) for k in size.values())):
        k=sum(remaining)
        if k<=maximum or k>min(cap,*map(len,before)):
            continue
        ok=True
        for j,base in enumerate(before):
            common=sum(a*slot[j] for slot,a in zip(size,remaining,strict=True))
            if upper(k-common,len(base)-common,n)>0:
                ok=False
                break
        if ok:
            maximum=k
    return len(current)-maximum if maximum>=0 else None


def totals(rows,panel):
    y=[r['truth'] for r in rows]
    require(y.count('R')==200 and y.count('S')==(200 if panel=='balanced' else 0)
            and set(y)<={'S','R'},'Wrong test denominator')
    now=risk_sets(y,vote(rows,'focus','X'))
    old=[risk_sets(y,vote(rows,k,'D')) for k in ('lex','focus')]
    # This shortcut is valid only when both missed-risk bounds already hold.
    for d in old:
        require(upper(len(now['missed']-d['missed']),len(d['missed']-now['missed']),200)<=0,
                'Use a joint missed + strict solver instead')
    strict=joint(200,[v['strict'] for v in old],now['strict'],20)
    require(strict is not None,'Strict upper bound is unattainable')
    def excess(k,cap):
        return max(0,len(now[k])-min(cap,*(len(v[k]) for v in old)))
    false_alarm=excess('fp',50)
    missed=excess('missed',30)
    need=0
    if panel=='balanced':
        need=max(0,max(321,*(len(v['correct'])+20 for v in old))-len(now['correct']))
    simple=max(need,max(excess('strict',20),missed)+false_alarm)
    counted=max(need,max(strict,missed)+false_alarm)
    return dict(correct=need,fp=false_alarm,missed=missed,strict=strict,
                simple=simple,with_bounds=counted)


def report():
    lines=['# 假设每次都能修对，最少还差多少','',
        '[主报告](REPORT.md) · [新闻对照](NEWS.md) · [预定门槛](EXPERIMENT.md) · '
        '[单项风险上界](GUARD.md) · [计算](../../grounding_study/distance.py)','',
        '两批计分后做的分解。固定 X 当前输出，假设每次只把一个错误修成与数据集一致，并且不引入任何新错。'
        '同一题的修正同时计入相对于两种 D 的比较。这里只给最少修正量，不产生逐题修正名单。','',
        '| 样本 | 正确数缺口 | 真判假超额 | 未检出超额 | 假判真含上界所需 | 只计点估计至少改 | 再计漏检上界至少改 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name,title in [('article','正文'),('search','搜索')]:
        raw=fetch(name)['rows']
        for panel,label in [('balanced','主组'),('risk','额外')]:
            d=totals([r for r in raw if r['panel']==panel],panel)
            cols=[str(v) for v in d.values()]
            if panel=='risk':
                cols[:2]=['—','—']
            lines.append('| '+title+label+' | '+' | '.join(cols)+' |')
    lines+=['','## 为什么不能把各列相加','',
        '真判假与假判真涉及不同的题，前者只出现在真例里。假判真包含在未检出里，修好时可以同时抵扣两项。'
        '因此先取两类漏检所需修正数的较大值，再加上真判假超额，最后与正确数缺口取较大值。额外反例单独计算。',
        '',
        '假判真风险还受哪些题在两个 D 中已经错过影响。把 X 当前假判真按两个 D 是否同样假判真分成至多四组。'
        '枚举每组还留下多少，按完全相同的保留组合计算相对于两个 D 的上界，只有两边均满足才算可行。'
        '未检出风险的比较上界在这里已全部通过。把反例改回反驳只会减少新增或增加消除，不能使这些上界变差。',
        '',
        '两种 D 的准确率差值区间下限在两份主组中原本均为正。保持相同重抽样本，'
        '只纠正 X 对任何一次重抽都不会使差值下降。这个下限没有考虑独立人工复核，也未要求这些修正能由一个可部署的模型实现。'
        '若改对了不同的题或又改错了其他题，就可能需要更多修正。它和[允许任意改阈值的分数界限](CEILINGS.md)回答不同问题。','']
    return '\n'.join(lines).encode('utf8')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['save','verify'])
    write_blob(OUT/'DISTANCE.md',report(),ap.parse_args().mode=='save')
    print('Simultaneous accounting OK')
