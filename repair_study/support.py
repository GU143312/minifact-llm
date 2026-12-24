"""Distinguish reference agreement from the direction readable in supplied passages."""
from argparse import ArgumentParser
from collections import Counter
from record_study import metrics as m
from . import ledger,outcome
from .shared import OUT,GROUPS,save,code,stamp,need

A,C,J='ACJ'
MAP={A:(outcome.D,outcome.X,'joint.refit_A',outcome.JA),
     C:('expanded.D','expanded.X','joint.refit_C',outcome.JC),
     J:('joint.D',outcome.Y,'joint.match')}
FIELDS=(('balanced','S','true'),('balanced','R','false'),('risk','R','extra'),('unknown','U','unknown'))


def cross(rows,first,second):
    return dict(sorted(Counter(first(r)+second(r) for r in rows).items()))


def by_category(rows,side):
    return dict(sorted(Counter(r['read'][side]['tag'] for r in rows).items()))


def support(r,side):
    return r['read'][side]['answer']


def why(rows,method,side):
    def pred(r):
        return m.decision(r,method)
    correct=[r for r in rows if pred(r)==r['truth']]
    alarm=[r for r in rows if pred(r)=='R']
    accepted=[r for r in rows if pred(r)=='S']
    undisputed=[r for r in rows if support(r,side)!='U']
    missing=[r for r in rows if support(r,side)=='U']
    return dict(n=len(rows),correct=len(correct),clear=len(undisputed),
            with_evidence=sum(support(r,side)==r['truth']!='U' for r in correct),
            without_evidence=sum(support(r,side)=='U' for r in correct),
            contrary=sum(r['truth']!='U' and support(r,side) not in ('U',r['truth']) for r in correct),
            given_refutation=sum(support(r,side)=='R' for r in rows),
            refuted_with_basis=sum(support(r,side)=='R' for r in alarm),
            refuted_without_basis=sum(support(r,side)!='R' for r in alarm),
            all_supports=len(accepted),supports_with_basis=sum(support(r,side)=='S' for r in accepted),
            no_answer=len(missing),paused=sum(pred(r)=='U' for r in missing),
            unknown_alarm=sum(pred(r)=='R' for r in missing),
            table=cross(rows,lambda r:support(r,side),pred),alarm_reason=by_category(alarm,side),
            support_reason=by_category(accepted,side))


def differential(items,left,right,source,dest):
    def correct(r,k):
        return m.decision(r,k)==r['truth']
    def signal(r,side):
        return support(r,side)==r['truth']!='U'
    result={}
    for a,b,label in [(False,True,'gained'),(True,False,'lost'),(True,True,'kept'),(False,False,'none')]:
        group=[r for r in items if signal(r,left)==a and signal(r,right)==b]
        changed=cross(group,lambda r:m.decision(r,source),lambda r:m.decision(r,dest))
        result[label]=dict(n=len(group),before=sum(correct(r,source) for r in group),
            after=sum(correct(r,dest) for r in group),
            fixed=sum(not correct(r,source) and correct(r,dest) for r in group),
            broken=sum(correct(r,source) and not correct(r,dest) for r in group),
            movements=changed,prior=by_category(group,left),current=by_category(group,right))
    need(sum(v['n'] for v in result.values())==len(items),'Material transitions')
    return result


def comparisons(rows):
    return dict(n=len(rows),reading={s:by_category(rows,s) for s in 'ACJ'},
        directions={a+b:cross(rows,lambda r:support(r,a),lambda r:support(r,b))
                    for a,b in [(A,C),(A,J),(C,J)]},
        relaxed={s:Counter(r['read'][s]['assumed'] for r in rows) for s in 'ACJ'},
        by_method={k:why(rows,k,s) for s in 'ACJ' for k in MAP[s]},
        page={t:dict(n=len(part),
                     from_a=cross(part,lambda r:support(r,A),lambda r:support(r,J)))
              for t,part in [(n,[r for r in rows if (not r['hits']['A']['document']
                              and r['hits']['C']['document'])==b]) for n,b in [('new',True),('rest',False)]]},
        changes={
          'X_to_Y':differential(rows,A,J,outcome.X,outcome.Y),
          'Y_plus_C':differential(rows,A,J,outcome.JA,outcome.Y),
          'Y_plus_A':differential(rows,C,J,outcome.JC,outcome.Y),
          'switch_X':differential(rows,A,C,outcome.X,'expanded.X'),
          'switch_D':differential(rows,A,C,outcome.D,'expanded.D')})


def audit(rows):
    part=[r for r in rows if r['read'] is not None]
    need(len(part)==200,'Incomplete review')
    grouped={}
    for g,y,n in FIELDS:
        subset=m.subset(part,g,y)
        need(len(subset)==(80 if g=='balanced' else 20),'Sampling imbalance')
        grouped[n]=comparisons(subset)
    repeated=[r for r in part if 'repeat' in r['read']]
    need(len(repeated)==20,'Repeat count')
    def same(r):
        return r['read']['repeat']['side']
    def table(key):
        return cross(repeated,lambda r:r['read'][same(r)][key],lambda r:r['read']['repeat'][key])
    integrity=dict(n=len(repeated),direction=table('answer'),tag=table('tag'),
                   repeated_same=sum(support(r,same(r))==support(r,'repeat') for r in repeated))
    nobs={k:sum(k in r['read'] for r in part) for k in ('Q','A','C','J','repeat')}
    citations={k:sum(r['read'][k]['anchors' if k=='Q' else 'quotes'] for r in part
                  if k in r['read']) for k in nobs}
    hidden={k:sum(r['read'][k]['masked'] for r in part if k in r['read']) for k in nobs}
    identical=[r for r in part if r['flags']['identical_c']]
    orig=m.subset(part)
    shifts={side:m.changes(orig,'evidence.A','evidence.'+side) for side in 'CJ'}
    selected={s:dict(readable=m.metrics(part,'evidence.'+s),
             agreements={a:why(orig,a,s) for a in MAP[s]}) for s in 'ACJ'}
    return dict(samples=nobs,headings_masked=hidden,references=citations,by=grouped,
            repeat=integrity,main=selected,transitions=shifts,
            repeated_scope=dict(n=len(identical),same=sum(support(r,J)==support(r,C) for r in identical)),
            first_a=sum(r['read']['A']['round']=='one' for r in part),
            stand_alone_contrast=cross(part,lambda r:support(r,A),lambda r:support(r,C)))


def run(make):
    data,sig=ledger.tables()
    tables={n:audit(data[n]) for n in GROUPS}
    out=save(OUT/'readings.json',tables,make)
    return stamp(ledger.HERE/'readings.json',dict(code=code('support.py','outcome.py','ledger.py',
            'record_study/metrics.py'),parent=sig,output=out),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
