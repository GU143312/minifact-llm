"""Descriptive C to X differences on frozen primary inputs. No fitting or candidate choice."""
import argparse
from collections import Counter
from .assessment import compare, REPS
from .core import OUT, read, require
from .export import write_blob


def difference(y,z,event):
    if event=='correct':
        return int(z==y)
    if event=='fp':
        return int(z=='R') if y=='S' else None
    require(event in ('strict','missed'),'Unknown diagnostic')
    return int(z=='S' if event=='strict' else z!='R') if y=='R' else None


def omit_one(rows,event):
    groups=Counter()
    shifts=Counter()
    for y,c,x,key in rows:
        old=difference(y,c,event)
        if old is not None:
            groups[key]+=1
            shifts[key]+=difference(y,x,event)-old
    n=sum(groups.values())
    delta=sum(shifts.values())
    require(len(groups)>1,'Cannot drop the only cluster')
    values=[(delta-shifts[k])/(n-groups[k]) for k in groups]
    return n,delta,[min(values),max(values)]


def percentage(q):
    return '0.00' if q==0 else f'{q*100:+.2f}'


def interval(pair):
    return ' 至 '.join(map(percentage,pair))


def describe(data,panel,expected):
    tags={'correct':'准确率','strict':'假判真','missed':'未检出','fp':'真判假'}
    rows=[r for r in data['rows'] if r['panel']==panel]
    group=[r['group'] for r in rows]
    cluster=[r['cluster'] for r in rows]
    goal=[r['truth'] for r in rows]
    def pred(m):
        return [r['votes']['focus'][data['methods'].index(m)] for r in rows]
    c=pred('C')
    x=pred('X')
    series=list(zip(goal,c,x,cluster,strict=True))
    paired=panel=='balanced'
    counts=Counter(cluster)
    require(len(set(group))==200 and len(goal)==(400 if paired else 200),'Unexpected panel')
    effect=compare(goal,c,x,group,cluster)
    keys=tags if paired else ('strict','missed')
    lines=[f"分组 {len(counts)} 个，最大组 {max(counts.values())}/{len(rows)} 条。",
           '',
           '| 指标 | 新增 / 消除 | 变化 | '+('配对' if paired else '逐条')+
           '区间 | 按来源分组区间 | 每次去掉一个来源组的范围 | 漏检变化上界 |',
           '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for k in keys:
        n,delta,range_=omit_one(series,k)
        d=effect[k]
        require(n==d['n'] and delta==d['diff'] and all(d[z]==expected[k][z]
                     for z in ('n','new','removed','diff')),'Different reference sample')
        col='accuracy' if k=='correct' else k
        hi=percentage(d['upper']) if k in ('strict','missed') else '—'
        cells=[tags[k],f"{d['new']} / {d['removed']}",percentage(delta/n),
               interval(effect['pair'][col]),interval(effect['cluster'][col]),interval(range_),hi]
        lines.append('| '+' | '.join(cells)+' |')
    return lines


def render():
    metrics=read(OUT/'metrics.json')
    text=['# 和旧组合 C 同题比较，变化有多稳',
          '','[主报告](REPORT.md) · [新闻验收](NEWS.md) · [计算程序](../../grounding_study/paired_reference.py)','',
          '看过新闻成绩后补做。只比较同样两段的 X 和 C，正式验收仍对照 D。'
          '没有再选参数或改变任何判决。以下变化均为 X 减 C，单位为百分点。'
          '准确率的“新增 / 消除”是改对和失去的正确答案数，三种风险对应新增和消除的错误数。','',
          f'主组按 200 对、额外组按 200 条反例重抽，另按正文署名或搜索站点整体重抽，各 {REPS:,} 次。'
          '报告差值分布的中间 95%。再逐一去掉一整个来源组，列出剩余样本从最小到最大的差值。'
          '这是检验个别来源影响的描述，不能替代抽样区间。','',
          '最后一列沿用[风险差保守上界](GUARD.md)的算法，这里改以 C 为参照。'
          '它对新增和消除分别作保守估计，可能在普通配对重抽区间完全低于零时仍为正。'
          '计数与不确定性分开解释。来源组不多、规模不一，结果不能代表未观察过的站点或日常真假比例。']
    for name,label in [('article','核查正文'),('search','短搜索材料')]:
        data=read(OUT/(name+'.json'))
        for panel,p in [('balanced','主组'),('risk','额外反例')]:
            text.extend(['','## '+label+' · '+p,''])
            baseline=metrics[name]['report'][panel]['changes_to_x']['C']
            text.extend(describe(data,panel,baseline))
    return ('\n'.join(text)+'\n').encode('utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('save','verify'))
    write_blob(OUT/'TRADEOFF.md',render(),cli.parse_args().verb=='save')
