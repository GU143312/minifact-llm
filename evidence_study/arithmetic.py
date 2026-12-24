"""A small auditable verifier for annual observations after entity, metric and scope binding.

Use decimal strings in JSON. Bare floats may already have lost digits and are rejected.
The checker cannot infer the subject, population, provenance or meaning of an arbitrary series.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import re

from direct_study.common import F, T, U, read, require

R = Fraction
UNITS = {s:(s,R(1)) for s in (
    'persons','deaths','doses','cases','tests','votes','jobs','households','births','events','schools',
    'number','ratio','rank','%','pp','factor','m','kg','km2','liters','W','Wh','C','years','hours','months',
    'USD','EUR','GBP','INR','ZAR','KES','CAD','AUD','NGN','JPY','per1000','per100k','cubic_m','index')}
UNITS.update({
    'km':('m',1000),'mm':('m',R(1,1000)),'cm':('m',R(1,100)),
    'feet':('m',R('.3048')),'miles':('m',R('1609.344')),
    'g':('kg',R(1,1000)),'mg':('kg',R(1,1000000)),'tonnes':('kg',1000),
    'ml':('liters',R(1,1000)),'ha':('km2',R(1,100)),'m2':('km2',R(1,10**6)),
    'percent':('%',1),'percentage_points':('pp',1),'basis_points':('pp',R(1,100)),
    'cents':('USD',R(1,100)), 'TWh':('Wh',10**12),'GWh':('Wh',10**9),
    'MWh':('Wh',10**6),'kWh':('Wh',10**3),'GW':('W',10**9),'MW':('W',10**6),
    'days':('hours',24),'minutes':('hours',R(1,60)),
})
MULTIPLIERS = {'thousand':1000,'million':10**6,'billion':10**9,'trillion':10**12,'lakh':10**5,'crore':10**7}
OPS = {'eq','gt','ge','lt','le'}
MODES = {'level','delta','points','relative','multiple'}


def number(x):
    if type(x) in (int,Fraction):
        return R(x)
    require(isinstance(x,str) and len(x)<=84 and
            re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,2})?|[+-]?\d+/[1-9]\d*',x),
            'Use a finite decimal string, integer or exact fraction')
    return R(x)


def unit_spec(key):
    if key in UNITS:
        return UNITS[key]
    prefix,_,suffix = key.partition(' ')
    if prefix in MULTIPLIERS and suffix in UNITS and suffix not in ('%','pp','percent','basis_points',
                                                                     'percentage_points','factor'):
        group,f = UNITS[suffix]
        return group,f*MULTIPLIERS[prefix]
    return None


@dataclass(frozen=True)
class Observation:
    entity: str
    metric: str
    year: int
    value: str | int | Fraction
    unit: str
    scope: str = ''


@dataclass(frozen=True)
class Query:
    entity: str
    metric: str
    year: int
    value: str | int | Fraction
    unit: str
    scope: str = ''
    mode: str = 'level'
    start: int | None = None
    op: str = 'eq'
    direction: int = 1
    tolerance: str | int | Fraction = 0


def validate(rec):
    require(all(type(x) is str and x and x==x.strip() for x in (rec.entity,rec.metric,rec.unit))
            and type(rec.scope) is str and rec.scope==rec.scope.strip()
            and type(rec.year) is int and 1<=rec.year<=9999,'Invalid observation key')
    number(rec.value)


def judge(actual,wanted,op,tolerance=0):
    require(op in OPS and tolerance>=0 and (op=='eq' or tolerance==0),
            'Tolerance is allowed for equality only')
    return {'eq':abs(actual-wanted)<=tolerance,'gt':actual>wanted,'ge':actual>=wanted,
            'lt':actual<wanted,'le':actual<=wanted}[op]


def evaluate(query,records):
    """Every operand must refer to a compatible observation at exactly the requested year."""
    q = query
    validate(q)
    require(q.mode in MODES and q.op in OPS and type(q.direction) is int and q.direction in (-1,1),
            'Unsupported operation')
    require(q.direction==1 or q.mode in ('relative','delta','points'),'Unexpected direction')
    require((q.start is None and q.mode=='level') or (q.mode!='level' and type(q.start) is int
            and 1<=q.start<q.year),'Changes require an explicit earlier baseline')
    tolerance = number(q.tolerance)
    require(tolerance>=0 and (not tolerance or q.op=='eq'),'Do not relax inequalities')
    for r in records:
        validate(r)
    trace = dict(mode=q.mode,operator=q.op,target=q.year,reference=q.start,direction=q.direction,
                 expected=str(number(q.value)),unit=q.unit,tolerance=str(tolerance),inputs=[])

    def done(outcome,why):
        return dict(verdict=outcome,reason=why,trace=trace)

    output = unit_spec(q.unit)
    if output is None:
        return done(U,'unknown_requested_unit')
    required = [q.year] if q.mode=='level' else [q.start,q.year]
    bound = [(i,r) for i,r in enumerate(records,1) if (r.entity,r.metric)==(q.entity,q.metric)]
    if not bound:
        return done(U,'missing_subject_or_metric')
    cells = [(i,r) for i,r in bound if r.scope==q.scope]
    if not cells:
        return done(U,'different_scope')
    collected = []
    for year in required:
        selected = [(i,r) for i,r in cells if r.year==year]
        if not selected:
            if any(r.year==year for i,r in bound):
                return done(U,'different_scope')
            trace['missing_year'] = year
            return done(U,'missing_reference' if year==q.start else 'missing_target')
        canonical = set()
        for i,r in selected:
            unit = unit_spec(r.unit)
            if unit is None:
                return done(U,'unknown_observed_unit')
            val = number(r.value)*unit[1]
            trace['inputs'].append(dict(record=i,year=year,value=str(number(r.value)),unit=r.unit,
                                        normalized=str(val),dimension=unit[0]))
            canonical.add((unit[0],val))
        if len(canonical)>1:
            return done(U,'conflicting_observations')
        collected.extend(canonical)
    if len({k for k,x in collected})>1:
        return done(U,'different_units_between_years')
    unit,end = collected[-1]
    if q.mode=='level':
        raw = end
        formula = str(end)
    else:
        start = collected[0][1]
        if q.mode in ('relative','multiple') and start<=0:
            return done(U,'nonpositive_base')
        if q.mode=='relative':
            raw,unit = 100*(end-start)/start,'%'
            formula = f'100 * (({end}) - ({start})) / ({start})'
        elif q.mode=='multiple':
            raw,unit = end/start,'factor'
            formula = f'({end}) / ({start})'
        else:
            if (q.mode=='points') != (unit=='%'):
                return done(U,'wrong_change_mode')
            if q.mode=='points':
                unit = 'pp'
            raw = end-start
            formula = f'({end}) - ({start})'
    if unit!=output[0]:
        return done(U,'dimension_mismatch')
    actual = R(raw*q.direction)/output[1]
    trace.update(base_formula=formula,base_dimension=unit,unit_factor=str(output[1]),computed=str(actual))
    matched = judge(actual,number(q.value),q.op,tolerance)
    return done(T if matched else F,'consistent' if matched else 'contradiction')


def verify(doc):
    require(isinstance(doc,dict) and set(doc)=={'query','observations'} and type(doc['query']) is dict
            and type(doc['observations']) is list,'Expected query and observations')
    return evaluate(Query(**doc['query']),[Observation(**r) for r in doc['observations']])


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('file',type=Path)
    obj = read(p.parse_args().file)
    print(json.dumps([verify(q) for q in obj] if type(obj) is list else verify(obj),
                     ensure_ascii=False,indent=2))
