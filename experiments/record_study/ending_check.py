"""Check post-hoc review counts using only the anonymous release. No scorer imports."""
from collections import Counter
from datetime import datetime
from itertools import product
import json
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'reports'/'record_20261222'


def require(cond,reason):
    if not cond:
        raise ValueError(reason)


def read(name):
    return json.loads((OUT/(name+'.json')).read_text('utf8'))


def by_id(a):
    b={x['id']:x for x in a}
    require(len(b)==len(a),'Repeated ID')
    return b


def vary(rows,marks):
    """Check all joint reference-label assignments, not optimized labels per method."""
    q={i:r['truth'] for i,r in rows.items() if r['part']=='balanced'}
    require(q.keys()==marks.keys() and len(q)==400 and Counter(q.values())=={'S':200,'R':200},'Panel')
    choices=sorted(i for i in q if marks[i] not in ('-',q[i]))
    require(len(choices)<12,'Unexpected size of sensitivity analysis')
    methods={'X':('aligned','X'),'D':('aligned','D'),'L':('literal','D')}
    votes={m:{letter:{i for i in q if rows[i]['pred'][u][v]==letter} for letter in ['S','R']}
           for m,(u,v) in methods.items()}
    original={i for i in q if q[i]=='S'}
    options=[]
    for state in product((False,True),repeat=len(choices)):
        change={i for i,sw in zip(choices,state,strict=True) if sw}
        good=original^change
        bad=q.keys()-good
        answers={'den':{'S':len(good),'R':len(bad)}}
        for k,m in votes.items():
            answers[k]=dict(hit=len(good&m['S'])+len(bad&m['R']),missed=len(bad-m['R']),
                            pass_as_true=len(bad&m['S']),false_alarm=len(good&m['R']))
        options.append(answers)
    spans={'hits':[a['X']['hit'] for a in options]}
    for k in 'DL':
        spans['vs'+k]=[a['X']['false_alarm']-a[k]['false_alarm'] for a in options]
    return dict(flags=choices,original=options[0],substitute=options[-1],
                bounds={k:[min(v),max(v)] for k,v in spans.items()})


def selected(pooled,y):
    if not pooled or not pooled['missing']:
        return None
    c=pooled['context']
    if c['verdict'] not in (y,'U'):
        return 'opposite'
    if y=='R':
        if c['category']=='N':
            return 'number'
        if c['verdict']=='R' or pooled['pieces']['verdict']=='R':
            return 'counter'
    return None


def totals(records):
    def eq(a,b):
        return sum(a(v)==b(v) for v in records)
    def directions(what):
        same=eq(lambda v:v[0],lambda v:v[1][what])
        unclear=sum(r[what] in ('U','X') for y,r,s in records)
        return [same,len(records)-same-unclear,unclear]
    return dict(n=len(records),long=sum(r['long'] for y,r,s in records),
                excerpt_quotes=sum(r['excerpt_quotes'] for y,r,s in records),
                explanation_quotes=sum(r['explanation_quotes'] for y,r,s in records),
                overlap=sum(s not in (y,'-') for y,r,s in records),
                **dict(zip(('a_same','a_other','a_open','b_same','b_other','b_open'),
                            directions('verdict')+directions('direction'),strict=True)))


def confirm():
    stats=read('ending_stats')
    diary=read('ending')
    pool=read('pool')
    times=list(map(datetime.fromisoformat,stats['utc']))
    require(len(times)==4 and all(t.tzinfo for t in times) and times==sorted(set(times)),'Reading order')
    reviews=[]
    require(diary.keys()==stats['sensitivity'].keys()=={'recent','earlier'},'Held panels')
    for name,items in diary.items():
        ledger=by_id(items)
        news=by_id(read(name))
        combined=by_id(pool[name])
        require([r['id'] for r in items]==list(range(1,721)) and news.keys()==ledger.keys(),'Question IDs')
        for i,row in ledger.items():
            truth=row['truth']
            pred=news[i]
            require(row['part']==pred['part'] and truth==pred['truth'],'Label link')
            require(row['wide'] in ('S','R','-') and row['strict'] in (row['wide'],'-'),'Suffix nesting')
            role=selected(combined.get(i),truth)
            require(bool(role)==('review' in row),'Missing or unexpected review')
            if role:
                r=row['review']
                a=r['category']
                v=r['verdict']
                b=r['direction']
                require(role==r['role'] and row['part']=='balanced' and len(a)==1 and a in 'SREATDNVPC'
                        and v==(a if a in ('S','R') else 'U'),'Review classification')
                require(b in ('S','R','X','U') and len(r['issue'])==1 and r['issue'] in 'LQATNVPCK'
                        and (r['issue']=='L')==(b in ('S','R') and b!=truth)
                        and (r['issue']=='Q')==(b in ('X','U'))
                        and (r['issue']!='K' or v==truth),'Explanation category')
                require(type(r['long']) is bool and type(r['excerpt_quotes']) is int
                        and type(r['explanation_quotes']) is int and r['excerpt_quotes']>=int(a in 'SRTD')
                        and r['explanation_quotes']>=int(b!='X'),'Quote counts')
                if r['issue']=='L':
                    require(v==b==row['strict']==pred['pred']['aligned']['X'],'Check stated agreement')
                reviews.append((truth,r,row['strict']))
        for mode in ('strict','wide'):
            flags={i:r[mode] for i,r in ledger.items() if r['part']=='balanced'}
            require(vary(news,flags)==stats['sensitivity'][name][mode],'Wrong sensitivity')
            for part in ('balanced','risk','unknown'):
                samples=[(r['truth'],r[mode]) for r in items if r['part']==part]
                cnt=Counter(samples)
                expected={k:cnt[tuple(k)] for k in ('SR','RS','US','UR')}
                expected.update(n=len(samples),same=cnt['S','S']+cnt['R','R'],
                    found=sum(t!='-' for y,t in samples),absent=sum(t=='-' for y,t in samples))
                require(expected==stats['scan'][mode][name+'_'+part],'Suffix totals')
    groups={k:totals([z for z in reviews if z[1]['role']==k]) for k in ('number','counter','opposite')}
    require(stats['review']==dict(total=totals(reviews),roles=groups,
            issues=dict(Counter(r['issue'] for _,r,_ in reviews))),'Review summaries')
    for m,allgroups in stats['scan'].items():
        for k,r in allgroups.items():
            require(r['n']==r['found']+r['absent'] and r['found']==sum(r[j] for j in
                    ('same','SR','RS','US','UR')) and (k!='all' or r['n']==7643)
                    and r['found']<=stats['scan']['wide'][k]['found'],'Scan arithmetic')
    print('Explanation checks OK',len(reviews),'targeted reviews and all joint relabeling scenarios')


if __name__=='__main__':
    confirm()
