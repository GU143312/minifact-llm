"""Separate agreement with a dataset verdict from agreement supported by a reader."""
import argparse
from collections import Counter
from pathlib import Path

from .core import OUT,RUN,require,stamp,sha
from .crosscheck import MAIN,fetch
from .export import write_blob

CATEGORIES=('aligned','opposite','U','A')
NEWS=(
    ('D 关键词 → X 综合','lex','D','focus','X'),
    ('D 综合 → X 综合','focus','D','focus','X'),
    ('C 综合 → X 综合','focus','C','focus','X'),
    ('X 关键词 → X 综合','lex','X','focus','X'),
    ('X 综合 → X 复读选段','focus','X','pair','X'),
    ('C 综合 → C 复读选段','focus','C','pair','C'))
OLDER=tuple((m+' 三段搜索 → 补入本题核查段','more',m,'plus',m) for m in ('D','C','X'))


def plan(write):
    path=RUN/'witness'/'backing.lock.json'
    if write and not path.exists():
        require(all(not (RUN/'predictions'/(s+'.json')).exists() for s in ('article','search')),
            'Late registration')
    return stamp(path,dict(code=sha(Path(__file__)),protocol=sha(OUT/'BACKING_PLAN.md'),
        first=sha(RUN/'reading/J/ratings.lock.json'),full=sha(RUN/'witness/answers.lock.json'),
        previous=sha(RUN/'reading/M/ratings.lock.json')),write)


def state(y,row,method):
    v=row['whole']
    votes=row['votes']
    require(y in ('S','R') and v in ('S','R','U','A') and len(votes)==len(MAIN)
            and set(votes)<=set('SRUX'),'Invalid review outcome')
    if votes[MAIN.index(method)]!=y:
        return 'different'
    if v==y:
        return 'aligned'
    return v if v in ('U','A') else 'opposite'


def effects(rows,a,m,b,n):
    total=len(rows)
    both=Counter()
    for r in rows:
        y=r['truth']
        p,q=state(y,r['views'][a],m),state(y,r['views'][b],n)
        both[p,q]+=1
    before=Counter()
    after=Counter()
    for (p,q),k in both.items():
        before[p]+=k
        after[q]+=k
    other=CATEGORIES[1:]
    fixed=[both['different',x] for x in CATEGORIES]
    lost=[both[x,'different'] for x in CATEGORIES]
    retained_gained=sum(both[k,'aligned'] for k in other)
    retained_lost=sum(both['aligned',k] for k in other)
    old=total-before['different']
    new=total-after['different']
    delta=after['aligned']-before['aligned']
    require(new-old==sum(fixed)-sum(lost) and
            delta==fixed[0]-lost[0]+retained_gained-retained_lost,'Accounting error')
    return dict(n=total,old=old,new=new,fixed=fixed,lost=lost,kept_gain=retained_gained,
        kept_loss=retained_lost,was=before['aligned'],now=after['aligned'],change=delta,
        before=[before[k] for k in CATEGORIES],after=[after[k] for k in CATEGORIES])


def describe(name,items,options):
    def line(*values):
        return '| '+' | '.join(map(str,values))+' |\n'
    def four(x):
        return ' / '.join(map(str,x))
    def tr(x,y):
        return f'{x} → {y}'
    intro=f'## {name} · {len(items)} 题\n\n'
    head=line('同题变化','对上来源','新增四类','失去四类','原先与之后均对，新增 / 失去同向依据','对上来源且同向')
    block=head+line('---',*(['---:']*5))
    head2=line('同题变化','反例新增检出中有反证','反例失去检出中原有反证','真例新增判真中有支持','真例失去判真中原有支持')
    classes=head2+line('---',*(['---:']*4))
    for title,*settings in options:
        r=effects(items,*settings)
        block+=line(title,tr(r['old'],r['new']),four(r['fixed']),four(r['lost']),
                    four([r['kept_gain'],r['kept_loss']]),tr(r['was'],r['now']))
        cells=[]
        for y in ('R','S'):
            subset=[x for x in items if x['truth']==y]
            stats=effects(subset,*settings)
            for k in ('fixed','lost'):
                values=stats[k]
                cells.append(f'{values[0]}/{sum(values)}' if sum(values) else '—')
        classes+=line(title,*cells)
    return intro+block+'\n'+classes+'\n'


def make():
    rows=fetch('readings')['rows']
    text="""# 新增的来源吻合，有多少也有同向依据

[主报告](REPORT.md) · [复读分析](READINGS.md) · [分析登记](BACKING_PLAN.md) · [匿名记录](readings.json)

这里各有两个参照。其一是原始二分类裁决，其二是同一 Agent 只用当次材料所读出的关系。两种参照都可能有误。表中“同向”要求模型、来源、复读三者相同，不能由此证明模型确实使用了那段证据。

- 每行的“新增四类”和“失去四类”依次列出**同向 / 相反 / 不足 / 歧义**。新增按新材料分列，失去按旧材料分列。各行使用同一组题，不能跨行累加。
- 第一列数量记录模型与来源同判的前后次数。末列只数其中也与复读同向的题。它的净变化还包括两次都对上来源，但复读依据发生变化的题。
- 第二张表只看发生变化的题，分母为该类全部新增或失去的吻合，分子是其中的同向题。“—”表示没有发生这样的变化。
- 正文和搜索题的分母都含额外反例。复读选段来自第二遍，同一读者已经看过全部候选，存在记忆和标准变化的影响。不能与 400 题主检验合并。

"""
    require(len(rows)==248,'Unexpected reading size')
    for k,name,settings in [('article','配套核查稿',NEWS),('search','短搜索材料',NEWS),
                            ('matched','旧题同题干预',OLDER)]:
        sub=[r for r in rows if r['group']==k]
        require(len(sub)==(48 if k=='matched' else 100),'Unexpected study stratum')
        text+=describe(name,sub,settings)
    return (text.rstrip()+'\n').encode('utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('plan','check','save','verify'))
    op=parser.parse_args().action
    if op in ('plan','check'):
        print(plan(op=='plan'))
    else:
        if op=='save':
            plan(False)
        write_blob(OUT/'BACKING.md',make(),op=='save')
