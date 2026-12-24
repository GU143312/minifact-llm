"""Reconstruct rationale counts and sharp, per-count label sensitivity bounds.

Only anonymous, pre-existing decisions enter this file. A change in reference
affects all systems jointly, including the denominators. These are descriptive
envelopes, not uncertainty estimates or substitute evaluation results.
"""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json

from .crosscheck import OUT, BASE, GROUPS, X, Y, check, decision
from .followup import combine, load, serialize, split


BINARY=('balanced','risk')
SYSTEMS=(*BASE,X,Y)
MODES=('strict','wide')
METRICS=('correct','strict','missed','fp')
SCOPES=('S','R','risk','unknown')
CATEGORIES='KFBGEQ'
TOPICS='TNAVPO'
LAYERS=('fp','hold_s','strict','hold_r','control','other')


def contributions(r,truth):
    """Every column depends on the same hypothetical truth for a given row."""
    check(truth in ('S','R'),'Non-binary alternative')
    terms={}
    for k in SYSTEMS:
        y=decision(r,k)
        terms[k]=dict(zip(METRICS,map(int,(y==truth,truth=='R' and y=='S',
                       truth=='R' and y!='R',truth=='S' and y=='R')),strict=True))
    values={'negatives':int(truth=='R'),'positives':int(truth=='S')}
    for k in SYSTEMS:
        for col in METRICS:
            values[k+'/'+col]=terms[k][col]
            if k!=Y:
                values['relative/'+k+'/'+col]=terms[Y][col]-terms[k][col]
    return values


def limits(items,mode):
    """Extrema of sums of independent per-row choices, with no threshold search."""
    check(mode in MODES and items,'Sensitivity setup')
    ranges={}
    active=[]
    for r in items:
        check(r['part']=='balanced','Outside the main group')
        y=r['truth']
        z=r['end'][mode]
        check(z in ('-','S','R'),'Closing')
        a=contributions(r,y)
        if z not in ('-',y):
            b=contributions(r,z)
            active.append(r['id'])
        else:
            b=a
        for k,v in a.items():
            old,lo,hi=ranges.get(k,[0,0,0])
            ranges[k]=[old+v,lo+min(v,b[k]),hi+max(v,b[k])]
    return dict(ids=sorted(active),counts=ranges)


def dual(r):
    return r['truth']=='R' and decision(r,X)==decision(r,Y)=='S'


def rowtype(r):
    w=r['audit']
    if not w:
        return 'untouched'
    if w['layer']!='error':
        return w['layer']
    p=decision(r,Y)
    return ('fp' if p=='R' else 'hold_s') if r['truth']=='S' else (
        'strict' if p=='S' else 'hold_r')


def matches(r,k):
    return r['truth']!=r['end'][k] and r['end'][k]!='-'


def check_audit(v):
    check(set(v)=={'layer','target','category','topic','counts'} and
          v['target'] in set('SRUX') and v['category'] in set(CATEGORIES) and
          v['topic'] in set(TOPICS) and v['layer'] in ('error','control','other'),
          'Invalid audit codes')
    n=v['counts']
    check(len(n)==3 and all(type(t)==int and t>=0 for t in n),'Invalid counts')
    h,e,q=n
    c=v['category']
    t=v['target']
    check((t=='X' or e>0) and (t in 'SR' or c=='Q') and (c!='K' or h>0) and
          (c not in 'BF' or q+h>0),'Incomplete support')


def join(g,values,refs,extra):
    rows=combine(g,extra)
    h={v['id']:v for v in refs}
    index={r['id']:r for r in values}
    check(len(h)==len(refs)==len(index)==len(values)==720 and set(h)==set(index),'Population')
    pilots=Counter()
    out=[]
    for r in rows:
        j=r['id']
        a=index[j]
        check(set(a)=={'id','strict','wide','audit','literal'} and
              all(a[k] in ('-','S','R') for k in MODES) and a['strict'] in ('-',a['wide']),
              'Closing patterns')
        check(type(a['literal']) is bool and (a['literal'] or not (
             h[j]['literal'] or r['extra']['hits']['all'])),'W full-body presence')
        v=dict(r,end={k:a[k] for k in MODES},audit=a['audit'],H=h[j]['H']['answer'],
               in_J=h[j]['literal'],in_W=a['literal'])
        z=a['audit']
        bad=r['truth']!=decision(r,Y)
        if r['part']=='unknown':
            check(z is None,'Unknown cases should have automated endings only')
        elif z:
            check_audit(z)
            check(bad==(z['layer']=='error'),'Unexpected error allocation')
            if z['layer']=='control':
                pilots[split(r)]+=1
            if z['layer']=='other':
                check(matches(v,'wide'),'Unmotivated inclusion')
        else:
            check(not bad and not matches(v,'wide'),'Missing targeted reading')
        if dual(v):
            check(z and r['extra']['reader'] and r['extra']['reader']['layer']=='shared',
                  'Shared error did not get both re-reads')
        out.append(v)
    check(pilots=={'S':20,'R':10,'risk':10},'Unexpected control distribution')
    return out


def orders(rows,func):
    return dict(sorted(Counter(func(r) for r in rows).items()))


def categorize(rows):
    check(all(r['audit'] for r in rows),'Missing reading')
    def ok(r):
        return r['audit']['target']==r['truth'] and r['audit']['category']=='K'
    return dict(n=len(rows),ids=sorted(r['id'] for r in rows),
         intended=orders(rows,lambda r:r['audit']['target']),
         category=orders(rows,lambda r:r['audit']['category']),
         topic=orders(rows,lambda r:r['audit']['topic']),
         problem_topic=orders([r for r in rows if not ok(r)],lambda r:r['audit']['topic']),
         ok=sum(map(ok,rows)),opposite=sum(r['audit']['target'] in ('S','R') and
               r['audit']['target']!=r['truth'] for r in rows),
         basis=orders(rows,lambda r:r['H']+r['audit']['target']+r['audit']['category']),
         in_H=sum(r['H']==r['truth'] for r in rows),
         both=sum(ok(r) and r['H']==r['truth'] for r in rows))


def joint(rows):
    check(all(dual(r) for r in rows),'Not a shared false support')
    records=[]
    for r in rows:
        follow=r['extra']['reader']
        v=r['audit']
        records.append(dict(id=r['id'],part=r['part'],first=r['prev']['answer'],H=r['H'],
               J=follow['J']['answer'],W=follow['W']['answer'],in_J=r['in_J'],in_W=r['in_W'],
               target=v['target'],category=v['category'],topic=v['topic']))
    facts=[t for t in records if t['category']=='K' and t['target']=='R']
    return dict(**categorize(rows),items=records,
           counter={k:sum(r[k]=='R' for r in records) for k in ('first','H','J','W')},
           literal={k:sum(r[k] for r in records) for k in ('in_J','in_W')},
           nowhere=sum(all(t[k]!='R' for k in ('first','H','J','W')) for t in records),
           with_rebuttal=dict(n=len(facts),literal=sum(t['in_W'] for t in facts),
           H=sum(t['H']=='R' for t in facts),W=sum(t['W']=='R' for t in facts),
           seen_without_rebuttal=sum(t['W']!='R' and t['in_W'] for t in facts)))


def analyze(cases):
    targets=[v for v in cases if v['audit']]
    errors=[v for v in targets if v['audit']['layer']=='error']
    other=[v for v in targets if v['audit']['layer']=='control']
    main=[r for r in cases if r['part']=='balanced']
    result=dict(errors=categorize(errors),control=categorize(other),
                copies=orders(cases,lambda r:str(int(r['in_J']))+str(int(r['in_W']))),
                sample={},closing={},sensitivity={k:limits(main,k) for k in MODES},shared={})
    for part in SCOPES:
        pool=[r for r in cases if split(r)==part]
        result['closing'][part]={m:dict(n=len(pool),stated=orders(pool,lambda r:r['end'][m]),
             difference=sorted(r['id'] for r in pool if matches(r,m))) for m in MODES}
        if part=='unknown':
            continue
        sample={}
        for layer in LAYERS:
            sub=[r for r in pool if rowtype(r)==layer]
            if sub:
                sample[layer]=categorize(sub)
        result['sample'][part]=sample
        if part!='S':
            result['shared'][part]=joint([r for r in pool if dual(r)])
    result['shared']['total']=joint([r for r in cases if dual(r)])
    conflict=[r for r in cases if r['part'] in BINARY and matches(r,'wide')]
    result['conflicts']=[dict(id=r['id'],part=split(r),strict=r['end']['strict'],
              wide=r['end']['wide'],H=r['H'],J=r['prev']['answer'],X=decision(r,X),
              Y=decision(r,Y),layer=r['audit']['layer'],target=r['audit']['target'],
              category=r['audit']['category'],topic=r['audit']['topic']) for r in conflict]
    return result


def records():
    data=load('arguments')
    timeline=[datetime.fromisoformat(data['timeline'][q]) for q in ('followup','opened','finished')]
    check(all(t.tzinfo for t in timeline) and timeline[0]<timeline[1]<timeline[2],'Audit order')
    check(data['phase']=='posthoc' and data['bodies']==1440 and
          data['plan']==sha256((OUT/'RATIONALE_PLAN.md').read_bytes()).hexdigest() and
          data['parents']['followup']==sha256((OUT/'followup.json').read_bytes()).hexdigest(),
          'Audit protocol or parent')
    h=load('reference')
    extra=load('followup')
    panels={g:join(g,data['groups'][g],h[g]['items'],extra['groups'][g]) for g in GROUPS}
    z=[r['audit'] for panel in panels.values() for r in panel if r['audit']]
    check(len(z)==data['selected'] and
          [sum(t['counts'][k] for t in z) for k in range(3)]==data['citations'],'Citation totals')
    return panels,data


def main(create):
    from .argument_tables import document
    rows,data=records()
    out={g:analyze(v) for g,v in rows.items()}
    blob=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    md=document(out,data).encode('utf8')
    serialize(OUT/'argument_stats.json',blob,create)
    serialize(OUT/'ARGUMENTS.md',md,create)
    print('Reviewed',data['selected'],'explanations;',len(blob),'bytes of anonymous counts')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    main(p.parse_args().action=='create')
