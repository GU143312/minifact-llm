"""Counterfactual bounds. Never read these oracle results in inference or model selection."""
from argparse import ArgumentParser
from record_study import metrics as m
from . import ledger,census,reserve_stats
from .outcome import X,Y,D,L,RISKS
from .shared import OUT,need,sha,keyed,code,save,stamp

PROTOCOL=OUT/'GAP_PLAN.md'
FILES=('gaps.py','ledger.py','census.py','reserve_stats.py','outcome.py',
       'record_study/metrics.py','grounding_study/risk_profile.py')
BASELINES=(D,L,X)
START='oracle.start'
END='oracle.end'
GROUPING=('unrestricted','readable','gained','relaxed','evidence_A','evidence_J','assume_J')
KEYS=('correct','fp',*RISKS)


def join(rows,main,extra):
    supplements=keyed(main['additional']+extra['additional'])
    need(len(rows)==720 and len(supplements)==520 and supplements.keys()==
         {q['id'] for q in rows if not q['read']},'Wrong coverage')
    return [dict(r,read=r['read'] or supplements[r['id']]['read']) for r in rows]


def endpoints(row,scope):
    pred=m.decision(row,Y)
    if row['part']=='unknown':
        return pred,pred
    y=row['truth']
    align=row['read']['J']['answer']==y
    initial=row['read']['A']['answer']==y
    relaxed=row['read']['J']['assumed']==y
    if scope in ('evidence_A','evidence_J','assume_J'):
        reachable={'evidence_A':initial,'evidence_J':align,'assume_J':relaxed}[scope]
        return (y if reachable else 'U'),y
    fix={'unrestricted':True,'readable':align,'gained':align and not initial,'relaxed':relaxed}[scope]
    return pred,y if fix else pred


def panel(items,scope):
    def transform(row):
        a,b=endpoints(row,scope)
        need(a==b or b==row['truth']!=a,'Not a correction')
        return dict(row,pred=dict(row['pred'],oracle=dict(start=a,end=b)))
    return [transform(r) for r in items]


def target(refs):
    include=X in refs
    need(set(refs)==set(BASELINES[:2+include]),'Invalid comparators')
    out={k:min(limit,*(v[k] for v in refs.values())) for k,limit in m.CAPS.items()}
    if include:
        out['fp']=min(out['fp'],refs[X]['fp']-1)
    out['correct']=max(321,refs[D]['correct']+20,refs[L]['correct']+20,
                       refs[X]['correct']+1 if include else 0)
    return out


def need_change(stats,goal):
    return {k:max(0,(goal[k]-stats[k]) if k=='correct' else (stats[k]-goal[k]))
            for k in KEYS}


def minima(g):
    main_false=max(g['strict'],g['missed'])
    return dict(main=max(g['correct'],g['fp']+main_false),main_false=main_false,
                extra_false=max(g['extra_strict'],g['extra_missed']))


def bounds(current,best,refs,tests):
    goals=target(refs)
    gap=need_change(current,goals)
    left=need_change(best,goals)
    counts_ok=not any(left.values())
    bounded=dict(gap)
    issues=[]
    for label in refs:
        test=tests[label]
        if min(test['gain']['stratified'][0],test['gain']['pairs'][0])<=0:
            issues.append([label,'accuracy'])
        for key in RISKS:
            cost=test['original'][key]['minimum']
            if bounded[key] is not None:
                bounded[key]=max(bounded[key],cost) if cost is not None else None
            if not test['end'][key]['demonstrated']:
                issues.append([label,key])
    floor=minima(bounded) if all(v is not None for v in bounded.values()) else None
    return dict(required=goals,short=gap,minimum_counts=minima(gap) if counts_ok else None,
                remaining=left,counts_possible=counts_ok,
                lower_by_risk=bounded,lower_with_risk=floor,interval_failures=issues,
                numeric_possible=counts_ok and not issues)


def text_free(metrics):
    return {k:metrics[k] for k in KEYS}


def analyse(items,refs,scope):
    rows=panel(items,scope)
    current,best=[text_free(m.metrics(rows,k)) for k in (START,END)]
    tests={}
    for k in BASELINES:
        left={f:m.compare_risk(rows,k,START,f) for f in RISKS}
        right={f:m.compare_risk(rows,k,END,f) for f in RISKS}
        need(all(right[f]['limit']<=left[f]['limit'] for f in RISKS),'Nonmonotone confidence')
        gain=m.bootstrap(rows,k,END)
        tests[k]=dict(original=left,end=right,gain=gain)
    return dict(current=current,best=best,tests=tests,
           base=bounds(current,best,{k:refs[k] for k in (D,L)},tests),
           both=bounds(current,best,refs,tests))


def study(rows,main,extra):
    items=join(rows,main,extra)
    refs={k:text_free(m.metrics(rows,k)) for k in BASELINES}
    out={s:analyse(items,refs,s) for s in GROUPING}
    need(all(out[s]['current']==text_free(m.metrics(rows,Y)) for s in GROUPING[:4]),
         'Changed starting decisions')
    need(all(out[s]['best']['correct']==400 for s in ('unrestricted',*GROUPING[4:])),
         'Not perfect on the unrestricted endpoint')
    return out


def run(make):
    panels,source=ledger.tables()
    main,ref=census.tables()
    other,sig=reserve_stats.tables()
    results={k:study(rows,main[k],other[k]) for k,rows in panels.items()}
    output=save(OUT/'gaps.json',results,make)
    return stamp(ledger.HERE/'gaps.json',dict(code=code(*FILES),sources=[source,ref,sig],
                 protocol=sha(PROTOCOL),output=output),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
