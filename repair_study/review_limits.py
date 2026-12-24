"""Limits of a perfect review. Counts only, never a new prediction service.

All threshold checks are those in GOALS. The lower bound proof uses monotonicity
when a correction replaces an error with the benchmark answer. This hypothetical
operation presupposes knowing the answer and introduces no regressions.
"""
from functools import lru_cache
from itertools import product
from .crosscheck import BASE,KEYS,THREATS,X,Y,decision,check,prior,ledger

TRIAL='scenario.label'
CELLS=tuple(product('SRU','SU'))  # X, then Y, on reference-negative cases missed by Y
PARTS=('balanced','risk')


def dispute(r):
    return decision(r,X)!=decision(r,Y)


def perfect(rows,selected):
    return {r['id']:r['truth'] for r in rows if r['id'] in selected}


def replay(rows,substitutions):
    """Keep the decision of Y on all non-routed items. Separate the two D's and X."""
    check(set(substitutions)<={r['id'] for r in rows},'Unmatched substitutions')
    cases=[dict(r,pred={**r['pred'],'scenario':{'label':substitutions.get(r['id'],decision(r,Y))}})
           for r in rows]
    after,hazards=ledger(cases,TRIAL)
    check((after['s'],after['r'],after['extra'],after['u'])==(200,200,200,120),'Unexpected population')
    absolute=after['correct']>=321 and all(after[k]<=n for k,n in zip(KEYS,prior.CAP,strict=True))
    checks={}
    for ref in (*BASE,X):
        before,old=ledger(cases,ref)
        tests=prior.bootstrap(cases,ref,TRIAL)
        check(tests['delta']==after['correct']-before['correct'],'Mismatched pairing')
        comparisons={}
        for k,a,b in zip(KEYS,old,hazards,strict=True):
            new,removed=len(b-a),len(a-b)
            hi=upper(new,removed,200)
            comparisons[k]=dict(added=new,removed=removed,limit=round(hi,9),bounded=hi<=0)
        enough=tests['delta']>=(1 if ref==X else 20) and after['fp']<=before['fp']-int(ref==X)
        enough &= all(after[k]<=before[k] for k in THREATS)
        bounded=all(comparisons[k]['bounded'] for k in THREATS)
        improved=min(tests['stratified'][0],tests['pairs'][0])>0
        checks[ref]=dict(delta=tests,risks=comparisons,counts=enough,bounded=bounded,
                         improved=improved,passed=enough and bounded and improved)
    transferred=[r for r in cases if r['id'] in substitutions]
    changes={}
    for part in ('balanced','risk','unknown'):
        q=[r for r in transferred if r['part']==part]
        changes[part]=dict(n=len(q),changed=sum(decision(r,Y)!=decision(r,TRIAL) for r in q),
            corrected=sum(decision(r,Y)!=r['truth']==decision(r,TRIAL) for r in q),
            broken=sum(decision(r,Y)==r['truth']!=decision(r,TRIAL) for r in q))
    return dict(n=len(substitutions),changes=changes,metrics=after,checks=checks,absolute=absolute,
                numeric=absolute and all(t['passed'] for t in checks.values()))


@lru_cache(maxsize=8192)
def upper(added,removed,n):
    check(0<=added<=n and 0<=removed<=n and added+removed<=n,'Impossible paired counts')
    return prior.largest(added,n)+prior.largest(n-removed,n)-1


def requirements(old,cell_counts,eligible):
    """Min numbers of correct answers for each risk and the conjunction.

    One group of reference-negative claims. Only errors S -> R or U -> R
    may be corrected. Enumerate counts in six cells, with the ineligible
    cases fixed. Include the possibility of doing nothing.
    """
    n,old_s,old_m=old
    check(0<=old_s<=old_m<=n and len(cell_counts)==len(eligible)==6 and
          all(0<=a<=b for a,b in zip(eligible,cell_counts,strict=True)),'Invalid cell count')
    check(all(sum(c for (x,_),c in zip(CELLS,cell_counts,strict=True) if x==t)<=p
              for t,p in {'S':old_s,'U':old_m-old_s,'R':n-old_m}.items()),'Bad X margin')
    minimum={'strict':None,'missed':None,'both':None}
    example=None
    trials=0
    for solved in product(*(range(v+1) for v in eligible)):
        trials+=1
        total=sum(solved)
        if all(v is not None and v<=total for v in minimum.values()):
            continue
        ss,su,rs,ru,us,uu=[c-v for c,v in zip(cell_counts,solved,strict=True)]
        # Remaining lost support errors coincide with X in SS only.
        a=upper(rs+us,old_s-ss,n)<=0
        b=upper(rs+ru,old_m-ss-su-us-uu,n)<=0
        for label,passed in [('strict',a),('missed',b),('both',a and b)]:
            if passed and (minimum[label] is None or total<minimum[label]):
                minimum[label]=total
                if label=='both':
                    example=solved
    return minimum,example,trials


def risk_sets(rows,part):
    group=[r for r in rows if r['part']==part and r['truth']=='R']
    check(len(group)==200 and all(decision(r,method) in 'SRU' for method in (X,Y) for r in group),
          'Unknown class in negative population')
    sizes=(len(group),sum(decision(r,X)=='S' for r in group),sum(decision(r,X)!='R' for r in group))
    cells={p:[] for p in CELLS}
    for r in group:
        if decision(r,Y)!='R':
            cells[decision(r,X),decision(r,Y)].append(r['id'])
    return sizes,cells


def possible(rows,allowed):
    """Return the optimum for each independent sample and a feasible witness if tight.

    Inputs must already meet both D risk bounds, so no additional D-risk repairs
    are needed. If a witness at the lower bound fails either accuracy interval,
    do not claim attainability. No affected item ids are returned.
    """
    result={}
    selected=set()
    for p in PARTS:
        old,cells=risk_sets(rows,p)
        available=[sorted(set(cells[k]) & allowed) for k in CELLS]
        minimum,solution,trials=requirements(old,tuple(len(v) for v in cells.values()),tuple(map(len,available)))
        result[p]=dict(eligible=sum(map(len,available)),minimum=minimum,possibilities=trials)
        if solution is not None:
            for items,c in zip(available,solution,strict=True):
                selected.update(items[:c])
    baseline=ledger(rows,Y)[0]
    max_fp=min(50,*(ledger(rows,t)[0]['fp']-int(t==X) for t in (*BASE,X)))
    fp_need=max(0,baseline['fp']-max_fp)
    fixes=sorted(r['id'] for r in rows if r['truth']=='S' and decision(r,Y)=='R' and r['id'] in allowed)
    feasible=all(result[p]['minimum']['both'] is not None for p in PARTS) and len(fixes)>=fp_need
    if feasible:
        selected.update(fixes[:fp_need])
        witness=replay(rows,perfect(rows,selected))
        check(witness['numeric'],'Necessary count has no validated witness')
        check(len(selected)==sum(result[p]['minimum']['both'] for p in PARTS)+fp_need,
              'Overlapping risk samples')
    else:
        witness=None
    return dict(**result,fp_required=fp_need,fp_available=len(fixes),attained=len(selected) if feasible else None,
                witness=witness)


def limits(rows):
    before=replay(rows,{})
    check(before['absolute'] and all(before['checks'][d]['bounded'] for d in BASE),
          'Lower bound proof requires the two initial D risk gates')
    calls={r['id'] for r in rows if dispute(r)}
    ideal=replay(rows,perfect(rows,calls))
    shared=[r for r in rows if r['part']!='unknown' and r['id'] not in calls and decision(r,Y)!=r['truth']]
    public={}
    for part in PARTS:
        old,cells=risk_sets(rows,part)
        structural={}
        for key,ids in cells.items():
            structural[''.join(key)]=len(ids)
        # With every disagreement solved, only SS and UU errors remain.
        remaining=tuple(len(cells[k]) if k[0]==k[1] else 0 for k in CELLS)
        minimum,_,_=requirements(old,remaining,remaining)
        for suffix,i in [('strict',0),('missed',1)]:
            k=('extra_' if part=='risk' else '')+suffix
            check(ideal['metrics'][k]==(remaining[0] if not i else sum(remaining)),'Ideal risk')
        public[part]=dict(cells=structural,additional=minimum)
    extra=sum(public[p]['additional']['both'] for p in PARTS)
    check(ideal['checks'][X]['improved'] and all(ideal['checks'][x]['passed'] for x in BASE)
          and ideal['absolute'] and ideal['checks'][X]['counts'],'Perfect dispute accuracy or D bounds')
    # A further error-free correction is monotone in the two accuracy bootstraps.
    return dict(all_items=possible(rows,{r['id'] for r in rows}),perfect=ideal,
                shared=len(shared),shared_after_perfect=public,after_required=extra)
