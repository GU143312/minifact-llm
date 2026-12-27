"""Exact primary comparisons; also report changes without collapsing the two risks."""
from argparse import ArgumentParser
from collections import Counter
import math
from record_study import metrics as m
from . import threshold,ledger
from .shared import OUT,GROUPS,need,save,stamp,code

Y='joint.Y'
X='aligned.X'
JA='original.Y'
JC='supplement.Y'
D='aligned.D'
L='literal.D'
RISKS=threshold.RISK
HITS=('document','thirty','majority','all')


def compare(rows,a,b):
    before=m.metrics(rows,a)
    after=m.metrics(rows,b)
    delta=m.bootstrap(rows,a,b)
    moves=m.changes(rows,a,b)
    need(delta['delta']==moves['net']==after['correct']-before['correct'],'Paired counts')
    risks={k:m.compare_risk(rows,a,b,k) for k in (*RISKS,'fp')}
    checks=dict(gain=moves['net']>0,fewer_false_alarms=risks['fp']['change']<0,
                nonincrease=all(risks[k]['not_higher'] for k in RISKS))
    confidence=dict(pairs=delta['pairs'][0]>0,stratified=delta['stratified'][0]>0,
                    nonincrease=all(risks[k]['demonstrated'] for k in RISKS))
    return dict(before=before,after=after,changes=moves,delta=delta,risks=risks,checks=checks,
                confidence=confidence,passed_counts=all(checks.values()),
                passed=all(checks.values()) and all(confidence.values()))


def moves(rows,a,b):
    effect={}
    for part,y in (('balanced','S'),('balanced','R'),('risk','R'),('unknown','U')):
        items=m.subset(rows,part,y)
        tab=Counter(m.decision(r,a)+m.decision(r,b) for r in items)
        effect[part+'_'+y]=dict(n=len(items),moves=dict(sorted(tab.items())),**{
            k:v for k,v in m.changes(rows,a,b,part,y).items() if k!='n'})
    return effect


def changed(items,f,g):
    before={r['id'] for r in items if f(r)}
    after={r['id'] for r in items if g(r)}
    return dict(n=len(items),before=len(before),after=len(after),gained=len(after-before),
                lost=len(before-after),net=len(after)-len(before))


def movement(items):
    result={}
    for a,b in [('A','C'),('selected','C'),('A','J'),('L','J')]:
        diff={k:changed(items,lambda r:r['hits'][a][k],lambda r:r['hits'][b][k]) for k in HITS}
        gained=[r for r in items if not r['hits'][a]['document'] and r['hits'][b]['document']]
        diff['new_pages']={g:m.changes(gained,X,Y,g) for g in ('balanced','risk','unknown')}
        result[a+'_'+b]=diff
    return result


def retrieve(rows):
    rank={k:sum(r['rank'][k] for r in rows) for k in ('candidate','wide')}
    for n in (1,2,5,10):
        rank['top'+str(n)]=sum(0<r['rank']['learned']<=n for r in rows)
    hit={k:{f:sum(r['hits'][k][f] for r in rows) for f in HITS} for k in rows[0]['hits']}
    reuse={k:{f:sum(r['reuse'][k][f] for r in rows) for f in rows[0]['reuse'][k]} for k in 'ACJ'}
    flags={k:sum(r['flags'][k] for r in rows) for k in rows[0]['flags']}
    props={k:dict(mean_characters=round(sum(r['surface'][k]['length'] for r in rows)/len(rows),2),
                  **{field:sum(r['surface'][k][field] for r in rows)
                  for field in ('hint','copy','many_dates','converted')},
                  state=Counter(r['surface'][k]['state'] for r in rows)) for k in 'ACJ'}
    return dict(n=len(rows),rank=rank,hit=hit,overlap=reuse,flags=flags,properties=props,change=movement(rows))


def levels(rows):
    subs={}
    for k in ('number','unit','year','speech','negation','multi'):
        for b in (True,False):
            subs[('with_' if b else 'no_')+k]=[r for r in rows if r['tags'][k]==b]
    for d in sorted({r['domain'] for r in rows}):
        subs['domain_'+d]=[r for r in rows if r['domain']==d]
    for key in ('reference_reused','overlap','same_two','added_date'):
        subs[key]=[r for r in rows if r['flags'][key]]
    subs['no_train_exposure']=[r for r in rows if not r['flags']['reference_reused']
                 and not r['flags']['overlap'] and not any(r['reuse']['J'].values())]
    subs['no_ruling']=[r for r in rows if not r['surface']['J']['hint']]
    subs['new_reference']=[r for r in rows if not r['hits']['A']['document'] and r['hits']['C']['document']]
    subs['no_reference']=[r for r in rows if not r['hits']['J']['document']]
    subs['no_copy']=[r for r in rows if not r['surface']['J']['copy']]
    arms=(D,X,'expanded.X',JA,Y)
    return {s:{a:m.metrics(group,a) for a in arms} for s,group in subs.items()}


def continuation(items):
    n=sum(r['qa']['n'] for r in items)
    if not n:
        return dict(items=0)
    out=dict(items=len(items),tokens=n,critical=sum(r['qa']['critical'] for r in items))
    for key in ('empty','given','difference'):
        vals=[r['qa'][key] for r in items]
        out[key]=dict(by_statement=round(math.fsum(vals)/len(vals),6),
                      by_token=round(math.fsum(v*r['qa']['n'] for v,r in zip(vals,items,strict=True))/n,6))
    return out


def arms(rows):
    prior=None
    for row in rows:
        keys=[view+'.'+method for view,pred in row['pred'].items() if view!='evidence' for method in pred]
        need(prior is None or keys==prior,'Unequal predictions')
        prior=keys
    return prior


def report(rows):
    settings=arms(rows)
    base=m.acceptance(rows,Y)
    strong=compare(rows,X,Y)
    need(base['metrics']==strong['after'],'Mixed denominators')
    reference=m.acceptance(rows,X)
    for k in RISKS:
        need(base['excess'][k]==max(0,base['metrics'][k]-base['limits'][k]),'Risk mismatch')
    changes=[(D,X),(D,'expanded.D'),(D,'joint.D'),(X,Y),(X,'expanded.X'),
             (X,'joint.refit_A'),(X,JA),(JA,Y),(JC,Y),('joint.no_tail',Y),('joint.no_links',Y),
             ('joint.D',Y),('expanded.D','expanded.X'),('joint.refit_A',JA),('expanded.X',JC),
             ('joint.refit_C',JC),('joint.no_surface',Y),('joint.no_joint',Y),
             ('joint.match','joint.joint_four'),('joint.direct','joint.joint_four')]
    if 'nine.match' in settings:
        changes.append(('joint.match','nine.match'))
        if 'nine.direct' in settings:
            changes.append(('joint.direct','nine.direct'))
        changes.extend([('joint.joint_four','joint.joint_nine'),('nine.match','joint.joint_nine')])
        changes.append(('joint.no_nine',Y) if 'joint.no_nine' in settings else (Y,'joint.add_nine'))
    need(len(changes)==len(set(changes)),'Repeated comparison')
    joint_control={k:m.compare_risk(rows,'joint.D',Y,k) for k in (*RISKS,'fp')}
    return dict(primary=base,reference=reference,prior=strong,joint_control=joint_control,
                numerical=base['numeric_pass'] and strong['passed'],independent_review=False,
                eligible=False,all={k:m.metrics(rows,k) for k in settings},
                movements={a+' '+b:moves(rows,a,b) for a,b in changes},
                paired={a+' '+b:m.bootstrap(rows,a,b) for a,b in changes},
                retrieval={name:retrieve(subset) for name,subset in [('all',rows),
                    ('balanced',m.subset(rows)),('true',m.subset(rows,'balanced','S')),
                    ('false',m.subset(rows,'balanced','R')),('risk',m.subset(rows,'risk')),
                    ('unknown',m.subset(rows,'unknown'))]},
                by=levels(rows),logprob={label:continuation(items) for label,items in
                    [('all',rows),('main',m.subset(rows)),('S',m.subset(rows,'balanced','S')),
                     ('R',m.subset(rows,'balanced','R')),('extra',m.subset(rows,'risk')),
                     ('unknown',m.subset(rows,'unknown'))]})


def run(make):
    data,sig=ledger.tables()
    results={n:report(rows) for n,rows in data.items()}
    dst=save(OUT/'news.json',results,make)
    return stamp(ledger.HERE/'news.json',dict(code=code('outcome.py','threshold.py','ledger.py',
           'record_study/metrics.py','grounding_study/risk_profile.py'),
           parent=sig,output=dst),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
