"""Replay the extra review study from the anonymous files only. No selection or refit."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from .crosscheck import OUT, GROUPS, X, Y, check, ledger, decision
from .review_limits import dispute, limits, possible, perfect, replay

SIZES={'late':(88,42,83),'early':(77,59,83)}
STRATA=('dispute','shared','check')
SETS=('S','R','risk','unknown')
METHODS=('four.direct','four.match','nine.direct','nine.match')
ALERT='nine.match'


def load(name):
    return json.loads((OUT/(name+'.json')).read_text('utf8'))


def original(g,rows):
    observed={r['id']:r['read']['J'] for r in rows if r['read']}
    for p in ['census','reserve']:
        for v in load(p)[g]['additional']:
            check(v['id'] not in observed,'Repeat included in primary J')
            observed[v['id']]=v['read']['J']
    check(set(observed)=={r['id'] for r in rows},'Prior J is incomplete')
    return observed


def split(r):
    return r['truth'] if r['part']=='balanced' else r['part']


def choice(row,side,which):
    model,prompt=which.split('.')
    if side=='J':
        return decision(row,('joint' if model=='four' else 'nine')+'.'+prompt)
    check(side=='W','Wrong side')
    return row['extra']['choices'][model][prompt]


def layer(r):
    if dispute(r):
        return 'dispute'
    if r['part']!='unknown' and decision(r,Y)!=r['truth']:
        return 'shared'
    return 'check'


def cited(r,side):
    t=r['extra']['reader'][side]
    return t['answer']


def modal(r,side):
    return r['extra']['reader'][side]['tag']


def directions(rows,func):
    return dict(sorted(Counter(func(r) for r in rows).items()))


def validate_read(v,n):
    check(v['first'] in ('J','W') and set(v)=={'layer','first','J','W'},'Missing arm')
    for side in 'JW':
        t=v[side]
        check(set(t)=={'tag','answer','cites','added','fresh'} and t['tag'] in set('SRTDEANVPC'),
              'Unexpected evidence code')
        check(t['answer']==(t['tag'] if t['tag'] in 'SR' else 'U'),'Review direction')
        check(all(type(t[k]) is int for k in ('cites','added','fresh')) and
              0<=t['fresh']<=t['added']<=t['cites'] and (not t['added'] or (n>0 and side=='W')) and
              (t['tag'] not in 'SRTD' or t['cites']>0),'Quote count or assignment')


def combine(g,observations):
    data=load(g)
    prev=original(g,data)
    items={t['id']:t for t in observations}
    check(len(observations)==len(items)==720 and set(items)==set(range(1,721)),'W population')
    rows=[]
    count=Counter()
    for v in data:
        i=v['id']
        e=items[i]
        r=dict(v,extra=e,prev=prev[i])
        check(set(e)=={'id','n','length','hits','reader','choices'} and
              e['n'] in (0,1,2) and (e['length']>=e['n'] if e['n'] else e['length']==0),
              'Unexpected counts')
        before=r['hits']['J']
        check(set(e['hits'])==set(before) and all(type(e['hits'][k]) is bool and
            (not val or e['hits'][k]) for k,val in before.items()),'Lost original hit')
        check(set(e['choices'])=={'four','nine'} and all(set(t)=={'direct','match'}
              for t in e['choices'].values()),'Missing W responses')
        for key in METHODS:
            w=choice(r,'W',key)
            check(w in ('S','R','U') and (e['n'] or (choice(r,'J',key)==w and e['hits']==before)),
                  'Changed result with identical packet')
        t=e['reader']
        if not t:
            check(layer(r)=='check','Missed a required comparison')
        else:
            validate_read(t,e['n'])
            check(layer(r)==t['layer'],'Incorrect stratum')
            count[t['layer'],t['first']]+=1
        rows.append(r)
    for name,n in zip(STRATA,SIZES[g],strict=True):
        check(count[name,'J']==(n+int(g=='late'))//2 and count[name,'W']==(n+int(g=='early'))//2,
              'Counterbalance')
    return rows


def report_flags(records):
    times={k:datetime.fromisoformat(v) for k,v in records['timeline'].items()}
    sequence=['main','inputs','one_open','one_closed','two_open','two_closed']
    check(records['phase']=='posthoc' and all(times[i]<times[j] for i,j in zip(sequence,sequence[1:]))
          and all(t.tzinfo for t in times.values()),'Diagnostic sequence')
    check(records['plan']==sha256((OUT/'FOLLOWUP_PLAN.md').read_bytes()).hexdigest(),'Plan')
    for size in ('four','nine'):
        m=records['measurements'][size]
        check(times['inputs']<times[size+'_open']<times[size+'_closed'] and m['checked']==24 and
              m['n']==1464 and len(m['measure'])==len(m['proof'])==64,'Reproduction controls')
    check(set(records['groups'])==set(GROUPS),'Panels')
    counts=Counter()
    for group in records['groups'].values():
        for item in group:
            t=item['reader']
            if t:
                for arm in 'JW':
                    counts['one' if t['first']==arm else 'two']+=t[arm]['cites']
    check(dict(counts)==records['citations'],'Quote totals')


def basis(items):
    n=len(items)
    a=lambda r:cited(r,'J')
    b=lambda r:cited(r,'W')
    prev=lambda r:r['prev']['answer']
    metrics=dict(n=n,agreement=sum(prev(r)==a(r) for r in items),
        same_tag=sum(r['prev']['tag']==modal(r,'J') for r in items),
        stable=directions(items,lambda r:prev(r)+a(r)),changes=directions(items,lambda r:a(r)+b(r)),
        J=directions(items,a),W=directions(items,b),
        tags={k:directions(items,lambda r:modal(r,k)) for k in 'JW'})
    if not items or items[0]['truth']=='U':
        return metrics
    check(all(r['truth']==items[0]['truth'] for r in items),'Mixed strata')
    gained=[r for r in items if a(r)!=r['truth']==b(r)]
    lost=[r for r in items if a(r)==r['truth']!=b(r)]
    new=[r for r in gained if r['extra']['reader']['W']['added']]
    fresh=[r for r in new if r['extra']['reader']['W']['fresh']]
    metrics.update(j=sum(a(r)==r['truth'] for r in items),w=sum(b(r)==r['truth'] for r in items),
        gained=len(gained),lost=len(lost),added=len(new),fresh=len(fresh),
        regained=sum(prev(r)==r['truth'] for r in gained),
        order={s:dict(n=sum(r['extra']['reader']['first']==s for r in items),
                gained=sum(r['extra']['reader']['first']==s for r in gained),
                lost=sum(r['extra']['reader']['first']==s for r in lost)) for s in 'JW'},
        delta_on_fresh={key:directions(fresh,lambda r:choice(r,'J',key)+choice(r,'W',key)) for key in METHODS})
    check(metrics['j']+len(gained)-len(lost)==metrics['w'],'Lost track of paired judgments')
    return metrics


def condition(rows):
    """All Y errors on directional items were re-read. Avoid extrapolating controls."""
    items=[r for r in rows if r['part']!='unknown' and decision(r,Y)!=r['truth']]
    check(all(r['extra']['reader'] for r in items),'Unreviewed mistake')
    groups={'true_fp':lambda r:split(r)=='S' and decision(r,Y)=='R',
            'true_stop':lambda r:split(r)=='S' and decision(r,Y)=='U'}
    for part in ('R','risk'):
        for code in 'SU':
            groups[part+'_'+code]=lambda r,p=part,c=code:split(r)==p and decision(r,Y)==c
        groups[part+'_shared_S']=lambda r,p=part:split(r)==p and decision(r,Y)==decision(r,X)=='S'
    def group(seq):
        return dict(all=basis(seq),shared=basis([r for r in seq if not dispute(r)]),
                  opposed=basis([r for r in seq if decision(r,X)==r['truth']]))
    return {k:group([r for r in items if test(r)]) for k,test in groups.items()}


def eligibility(rows):
    tests=dict(prior=lambda r:r['prev']['answer']==r['truth'],
        J=lambda r:cited(r,'J')==r['truth'],W=lambda r:cited(r,'W')==r['truth'],
        either=lambda r:r['truth'] in (cited(r,'J'),cited(r,'W')),
        all_reads=lambda r:r['truth'] in (r['prev']['answer'],cited(r,'J'),cited(r,'W')))
    wrong=[r for r in rows if r['truth']!='U' and decision(r,Y)!=r['truth']]
    return {k:possible(rows,{r['id'] for r in wrong if test(r)}) for k,test in tests.items()}


def broader(r,side):
    # No reference, label, stratum or review required to trigger the extra alert.
    return decision(r,X)==decision(r,Y)=='S' and choice(r,side,ALERT)!='S'


def alerts(rows,side):
    new=[r for r in rows if broader(r,side)]
    transfer={r['id'] for r in rows if dispute(r) or broader(r,side)}
    n=Counter(split(r) for r in new)
    check(not any(dispute(r) for r in new),'Duplicate alert')
    return dict(extra=len(new),by={s:n[s] for s in SETS},
                ideal=replay(rows,perfect(rows,transfer)))


def routes(rows):
    review=[r for r in rows if dispute(r)]
    result={}
    for side in 'JW':
        result[side]={key:replay(rows,{r['id']:choice(r,side,key) for r in review}) for key in METHODS}
        result[side]['reading']=replay(rows,{r['id']:cited(r,side) for r in review})
    return result


def models(rows,key):
    q=[dict(r,pred={**r['pred'],'extra':{s:choice(r,s,key) for s in 'JW'}}) for r in rows]
    counts={side:ledger(q,'extra.'+side)[0] for side in 'JW'}
    out={}
    for name in SETS:
        pool=[r for r in rows if split(r)==name]
        a=lambda r:choice(r,'J',key)
        b=lambda r:choice(r,'W',key)
        out[name]=dict(n=len(pool),transitions=directions(pool,lambda r:a(r)+b(r)),
            gained=sum(a(r)!=r['truth']==b(r) for r in pool),
            lost=sum(a(r)==r['truth']!=b(r) for r in pool))
    return dict(metrics=counts,by=out)


def review_analysis(rows):
    reviewed=[r for r in rows if r['extra']['reader']]
    detailed={}
    for s in STRATA:
        pool=[r for r in reviewed if layer(r)==s]
        detailed[s]={t:basis([r for r in pool if split(r)==t]) for t in SETS}
    repeat=dict(n=len(reviewed),direction=sum(r['prev']['answer']==cited(r,'J') for r in reviewed),
        category=sum(r['prev']['tag']==modal(r,'J') for r in reviewed),
        changes=directions(reviewed,lambda r:r['prev']['answer']+cited(r,'J')))
    return dict(repeated=repeat,layers=detailed,y_errors=condition(rows),limits=limits(rows),
                with_basis=eligibility(rows),replace=routes(rows),alerts={s:alerts(rows,s) for s in 'JW'})


def run(g,items):
    rows=combine(g,items)
    section=review_analysis(rows)
    added=directions(rows,lambda r:str(r['extra']['n']))
    seen={}
    for part in ('balanced','risk','unknown'):
        pool=[r for r in rows if r['part']==part]
        seen[part]={k:dict(J=sum(r['hits']['J'][k] for r in pool),
                           W=sum(r['extra']['hits'][k] for r in pool)) for k in rows[0]['hits']['J']}
    return dict(**section,added=added,retrieval=seen,readers={k:models(rows,k) for k in METHODS})


def serialize(path,blob,create=False):
    if create and not path.exists():
        with path.open('xb') as f:
            f.write(blob)
    check(path.read_bytes()==blob,'Changed '+path.name)


def main(create):
    from .review_tables import document
    raw=load('followup')
    report_flags(raw)
    result={g:run(g,raw['groups'][g]) for g in GROUPS}
    data=(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    doc=document(result,raw).encode()
    serialize(OUT/'review_stats.json',data,create)
    serialize(OUT/'REVIEW_RESULTS.md',doc,create)
    print('Post-hoc check: 1440 paired inputs, 432 repeat reviews, 2 periods, 4 native readers,',
          len(data),'bytes of counts')


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('mode',choices=('create','verify'))
    main(parser.parse_args().mode=='create')
