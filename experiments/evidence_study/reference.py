"""Verify a same-period comparison between two named entities using exact arithmetic."""
from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from fractions import Fraction
import json
from pathlib import Path

from direct_study.common import T,F,U,read,require
from evidence_study.arithmetic import OPS,Observation,judge,number,unit_spec,validate


@dataclass(frozen=True)
class Comparison:
    entity: str
    reference: str
    metric: str
    year: int
    value: str | int | Fraction
    unit: str
    mode: str
    scope: str = ''
    op: str = 'eq'
    direction: int = 1
    tolerance: str | int | Fraction = 0


def compare(query,rows):
    """Compare A with B. Ratios are defined only on a positive base. Do not interpolate."""
    q = query
    validate(q)
    require(type(q.reference) is str and q.reference.strip()==q.reference and q.reference
            and q.entity.casefold()!=q.reference.casefold(),'Need two distinct named entities')
    require(q.mode in ('multiple','share','relative','points','delta') and q.op in OPS,
            'Expected a same-year comparison')
    require(type(q.direction) is int and q.direction in (-1,1)
            and (q.mode not in ('multiple','share') or q.direction==1),'Invalid direction')
    tol = number(q.tolerance)
    require(tol>=0 and (not tol or q.op=='eq'),'Do not relax an inequality')
    for row in rows:
        validate(row)
    trace = dict(mode=q.mode,target=q.year,reference_entity=q.reference,inputs=[],
                 direction=q.direction,operator=q.op,expected=str(number(q.value)),
                 tolerance=str(tol),unit=q.unit)

    def done(outcome,why):
        return dict(verdict=outcome,reason=why,trace=trace)

    dest = unit_spec(q.unit)
    if not dest:
        return done(U,'unknown_requested_unit')
    terms = []
    for role,place in (('target',q.entity),('reference',q.reference)):
        block = set()
        for i,row in enumerate(rows,1):
            if (row.entity,row.metric,row.year,row.scope)!=(place,q.metric,q.year,q.scope):
                continue
            scale = unit_spec(row.unit)
            if not scale:
                return done(U,'unknown_observed_unit')
            value = number(row.value)*scale[1]
            block.add((scale[0],value))
            trace['inputs'].append(dict(role=role,record=i,year=row.year,raw=str(row.value),unit=row.unit,
                                        dimension=scale[0],normalized=str(value)))
        if not block:
            present = [r for r in rows if (r.entity,r.metric)==(place,q.metric)]
            if any(r.year==q.year for r in present):
                return done(U,'different_scope')
            return done(U,'missing_'+role+('_year' if present else '_series'))
        if len(block)>1:
            return done(U,'conflicting_observations')
        terms.append(block.pop())
    (u,a),(other,b) = terms
    if u!=other:
        return done(U,'different_dimensions')
    if q.mode in ('share','relative','multiple'):
        if b<=0:
            return done(U,'nonpositive_base')
        if u in ('C','rank','pp') or (q.mode=='share' and a<0):
            return done(U,'invalid_ratio_scale')
        if q.mode=='relative':
            actual,formula,dim = 100*(a-b)/b,f'100 * (({a}) - ({b})) / ({b})','%'
        elif q.mode=='share':
            actual,formula,dim = 100*a/b,f'100 * ({a}) / ({b})','%'
        else:
            actual,formula,dim = a/b,f'({a}) / ({b})','factor'
    else:
        if (u=='%')!=(q.mode=='points') or u in ('rank','pp'):
            return done(U,'wrong_change_mode')
        actual,formula,dim = a-b,f'({a}) - ({b})','pp' if u=='%' else u
    if dim!=dest[0]:
        return done(U,'dimension_mismatch')
    result = actual*q.direction/dest[1]
    trace.update(base_formula=formula,base_dimension=dim,unit_factor=str(dest[1]),computed=str(result))
    hit = judge(result,number(q.value),q.op,tol)
    return done(T if hit else F,'consistent' if hit else 'contradiction')


def check(obj):
    require(type(obj) is dict and set(obj)=={'query','observations'} and type(obj['query']) is dict
            and type(obj['observations']) is list,'Expected query plus observations')
    q = Comparison(**obj['query'])
    return dict(query=asdict(q),**compare(q,[Observation(**v) for v in obj['observations']]))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('file',type=Path)
    obj = read(p.parse_args().file)
    print(json.dumps([check(x) for x in obj] if type(obj) is list else check(obj),indent=2,ensure_ascii=False))
