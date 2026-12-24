"""Illustrative, synthetic annual contrast sets. Answers come from construction, not verifier output."""
from collections import Counter
from dataclasses import asdict, replace
from decimal import Decimal
import itertools

from direct_study.common import F, T, U, object_sha, require
from evidence_study.annual import packet
from evidence_study.arithmetic import Observation, Query

KINDS = ('threshold','rounding','magnitude','conversion','count_unit','denominator','point_change',
         'relative_change','decrease','absolute_delta','reference','last_year')
LEFT = 'Birch Amber Mist Oak Haven Linden Wren Reed Dove Pine River Moon Silver Green'.split()
RIGHT = 'cross park port ville glen dale marsh creek bury land grove ridge'.split()
PLACES = [a+b for a,b in itertools.product(LEFT,RIGHT)]
SIZE = {'contrast_dev':2,'contrast':10}


def digest(*v):
    return object_sha(['fictional_annual_20261214',*v])


def dec(v):
    s = format(Decimal(v),'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s


def make(stage,kind,i):
    n = SIZE[stage]
    offset = (0 if stage=='contrast_dev' else len(KINDS)*SIZE['contrast_dev'])+n*KINDS.index(kind)+i
    place = PLACES[offset]
    other = PLACES[-1-offset%12]
    code = digest('anchor',stage,kind,i)
    rng = lambda k,m:int(digest(code,k)[:9],16)%m
    end = 2014+rng('end',10)
    start = end-3-rng('distance',6)
    year = end+1
    asof = f'{year}-{rng("month",12)+1:02d}-12'
    a = 200+rng('n',199)
    b = (rng('b',4)+2)*10
    d = (rng('d',4)+1)*5
    alt = i%2
    mode,sign,op,tol = 'level',1,'eq',0
    unit,scope = 'number',''
    ref = None
    missing = 'omit'
    unknown_unit = None
    number = a
    target = end
    # "right" and "wrong" describe a single cell under the same spoken condition.
    if kind=='threshold':
        title,unit = 'vacancies','jobs'
        op = 'ge' if alt else 'gt'
        right,wrong = (a,a-1) if alt else (a+1,a)
        phrase = 'at least' if alt else 'more than'
        sentence = f'In {end}, {place} recorded {phrase} {a} jobs under {title}.'
    elif kind=='rounding':
        title,unit,missing = 'new registrations','households','conflict'
        number = a*100
        tol = a*5
        right,wrong = (number-2*a,number-15*a) if alt else (number+a,number+18*a)
        phrase = 'roughly' if alt else 'about'
        sentence = f"The {title} figure for {place} in {end} was {phrase} {number:,} households."
    elif kind=='magnitude':
        title,unit = 'transport budget','USD'
        number = a*10000
        right,wrong = number,number//1000
        unknown_unit = 'GBP' if alt else 'EUR'
        sentence = f"{place}'s {title} was ${dec(Decimal(a)/100)} million in {end}."
    elif kind=='conversion':
        title,unit = ('freight volume','kg') if alt else ('track length','m')
        number = a*100
        right,wrong = number,number//1000
        unknown_unit = 'liters' if alt else 'km2'
        phrase = 'tonnes' if alt else 'km'
        sentence = f'In {end}, {title} in {place} stood at {dec(Decimal(a)/10)} {phrase}.'
    elif kind=='count_unit':
        title,unit = 'service coverage','persons'
        unknown_unit = 'doses' if alt else 'households'
        right,wrong = a,a*2
        sentence = f'{place} reported {title} of {a} people in {end}.'
    elif kind=='denominator':
        title,unit = 'water subsidy','USD'
        scope = 'household' if alt else 'resident'
        right,wrong = a,a+3
        sentence = f"The {title} in {place} was ${a} per {scope} in {end}."
        missing = 'scope'
    elif kind=='point_change':
        title,unit,ref = 'enrolment rate','%',b
        mode,number = 'points',d
        right,wrong = b+d,Decimal(b)*(100+d)/100
        missing = 'no_base'
        sentence = f"From {start} to {end}, {place}'s {title} rose by {d} percentage points."
    elif kind=='relative_change':
        title,unit,ref = 'employment rate','%',b
        mode,number = 'relative',d
        right,wrong = Decimal(b)*(100+d)/100,b+d
        missing = 'zero_base'
        sentence = f'The {title} in {place} increased by {d} percent from {start} to {end}.'
    elif kind=='decrease':
        title,unit,ref = 'processing time','hours',a*100
        mode,number,sign = 'relative',d,-1
        right,wrong = a*(100-d),a*(100+d)
        missing = 'no_base'
        sentence = f'From {start} to {end}, {title} in {place} fell by {d}%.'
    elif kind=='absolute_delta':
        title,unit,ref = 'hiring','jobs',b
        mode,number = 'delta',a
        right,wrong = b+a,a
        missing = 'unit_at_start'
        sentence = f'{place} reported that {title} grew by {a} jobs from {start} to {end}.'
    elif kind=='reference':
        title,unit,ref = 'library spending','USD',a*100
        mode,number = 'relative',d
        right = a*(100+d)
        wrong = right
        missing = 'no_base'
        sentence = f"In {end}, {place}'s {title} had risen by {d}% since {start}."
    else:
        title,unit = 'family assistance','households'
        right,wrong = a,a-1
        sentence = f'Last year, {place} recorded {a} households for {title}.'

    requested = 'pp' if mode=='points' else '%' if mode=='relative' else unit
    query = Query(place,title,target,number,requested,scope,mode,None if ref is None else start,op,sign,tol)

    def cell(yr,value):
        return Observation(place,title,yr,dec(value),unit,scope)

    def construct(y):
        rows = {'target':cell(end,wrong if y==F else right),
                'near':cell(end-1,right if kind=='last_year' else a%7+1),
                'other':replace(cell(end,right),entity=other)}
        if ref is not None:
            rows['base'] = cell(start,ref)
            rows['distractor'] = cell(start+1,ref if kind=='reference' else ref+1)
        if kind=='reference' and y==F:
            rows['base'] = cell(start,ref+100)
        if y==U:
            if unknown_unit:
                rows['target'] = replace(rows['target'],unit=unknown_unit)
            elif missing=='omit':
                rows['target'] = replace(rows['target'],year=end-2)
            elif missing=='conflict':
                rows['duplicate'] = cell(end,wrong)
            elif missing=='scope':
                rows['target'] = replace(rows['target'],scope='resident' if scope=='household' else 'household')
            elif missing=='unit_at_start':
                rows['base'] = replace(rows['base'],unit='persons')
            elif missing=='zero_base':
                rows['base'] = cell(start,0)
            elif missing=='no_base':
                rows['base'] = replace(rows['base'],year=start-1)
            else:
                raise ValueError('Missing contrast specification')
        keys = sorted(rows,key=lambda k:digest(code,'order',k))
        return [rows[k] for k in keys]

    for y in (T,F,U):
        sid = 'H-'+digest('case',code,y)[:18]
        instructions = ('Fictional annual records. Only the stated place, year, indicator, unit and basis apply. '
                        'The total basis is unqualified. About or roughly allows a 5% relative tolerance. '
                        'A percentage point is an absolute difference of percentages. Dollar signs mean USD.')
        row = packet(sid,sentence,asof,construct(y),[instructions])
        yield row,dict(id=sid,triplet=code[:18],group=kind,truth=y,query=asdict(query),packet=object_sha(row))


def data(stage):
    rows,answers = [],[]
    for kind in KINDS:
        for i in range(SIZE[stage]):
            for r,k in make(stage,kind,i):
                rows.append(r)
                answers.append(k)
    joined = {r['id']:r for r in rows}
    m = SIZE[stage]*len(KINDS)
    require(len(joined)==len(rows)==len({k['id'] for k in answers})==3*m
            and len({r['text'] for r in rows})==len({k['triplet'] for k in answers})==m
            and len({r['query']['entity'] for r in answers})==m,'Contrast set collision')
    for group in {k['triplet'] for k in answers}:
        a = [k for k in answers if k['triplet']==group]
        claims = [joined[k['id']] for k in a]
        require(Counter(k['truth'] for k in a)==Counter([T,F,U]) and
                len({object_sha(k['query']) for k in a})==1 and len({r['text'] for r in claims})==1
                and len({object_sha(r['context']) for r in claims})==1
                and len({object_sha(r['evidence']) for r in claims})==3,'Invalid minimal contrast')
    return sorted(rows,key=lambda r:digest('mix',r['id'])),sorted(answers,key=lambda k:digest('key',k['id']))
