"""Annual statements with an explicitly quantified period. No change in the target while comparing."""
from dataclasses import replace

from direct_study.common import T,F,U,require
from evidence_study.arithmetic import Query,evaluate,validate
from evidence_study.reference import Comparison,compare


def every(q,start,observations):
    """Evaluate a universal assertion per year. One comparable counterexample is decisive."""
    validate(q)
    require(type(start) is int and 0<start<q.year and q.year-start<=200,'Specify a bounded annual interval')
    if isinstance(q,Query):
        require(q.mode=='level' and q.start is None,'Use one level per year')
        check = evaluate
    else:
        require(isinstance(q,Comparison),'Unknown query')
        check = compare
    runs = []
    for year in range(start,q.year+1):
        out = check(replace(q,year=year),observations)
        runs.append(dict(year=year,**out))
    by = {s:[a['year'] for a in runs if a['verdict']==s] for s in (T,F,U)}
    verdict = F if by[F] else U if by[U] else T
    return dict(verdict=verdict,reason={F:'counterexample',T:'all_years',U:'incomplete_period'}[verdict],
                trace=dict(reference=start,target=q.year,annual=runs,restricted_by=by[U],counterexamples=by[F]))
