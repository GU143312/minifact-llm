"""Independent, deterministic year, unit and arithmetic panels for projected annual records."""
import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import combinations
import re

from direct_study.common import QUESTION,object_sha,require
from evidence_study.annual import HEADER,from_text
from evidence_study.arithmetic import number
from evidence_study.series_data import wanted

BLOCKS = 'YUN'
MASKS = ('0','Y','U','N','YU','YN','UN','YUN')
PREFIX = {
    'Y':'Calendar check. An observation from another year need not represent the requested year.',
    'U':'Unit conversions of the displayed observations only. Keep the original population and base.',
    'N':'Calculations on displayed values only. Check whether the endpoints and quantities are relevant.'
}


@dataclass(frozen=True)
class Series:
    name: str
    place: str
    metric: str
    unit: str
    data: dict

    @property
    def label(self):
        return self.name+' ('+self.place+', '+self.unit+')'


def read_tables(doc):
    tables = []
    for i,item in enumerate(doc['evidence'],1):
        text = item['answer']
        if not text.startswith(HEADER+'\n'):
            continue
        records = from_text(text)
        r = records[0]
        points = {x.year:number(x.value) for x in sorted(records,key=lambda v:v.year)}
        require(len(points)==len(records),'Cannot aggregate duplicate years')
        tables.append(Series(f'E{i}',r.entity,r.metric,r.unit,points))
    return tables


def fmt(x):
    """Render for an LLM, keeping 10 significant digits. Do not round intermediate values."""
    x = number(x)
    if x.denominator==1:
        return str(x.numerator)
    with localcontext() as ctx:
        ctx.prec = 10
        d = Decimal(x.numerator)/Decimal(x.denominator)
        s = format(d,'f')
        return s.rstrip('0').rstrip('.') if '.' in s else s


def panel(kind,lines,limit=1050):
    if not lines:
        return ''
    total = [PREFIX[kind]]
    for s in lines:
        if len(s)+sum(map(len,total))+len(total)>limit:
            break
        total.append(s)
    return '\n'.join(total) if len(total)>1 else ''


def calendar_note(text,asof,tables):
    if not tables:
        return ''
    years = wanted(text,asof)
    note = [f'Statement year {asof}. Last full year {asof-1}.']
    for t in tables:
        last = max(t.data)
        when = ', '.join(f'{y}: '+('listed' if y in t.data else 'absent') for y in years)
        note.append(f'{t.name}: latest shown {last}, gap in years {asof-last}.'+(' Requested '+when if when else ''))
    return panel('Y',note)


def focus(t,explicit):
    hits = [yr for yr in explicit if yr in t.data]
    return sorted(set(hits))[:3] or [max(t.data)]


def convert(value,unit,year,claim):
    key = unit.lower()
    v = number(value)
    if key.startswith('%') or key=='annual %':
        return (f'{fmt(v)}% = {fmt(v/100)} as a fraction = {fmt(v/10)} per ten. '
                'A change of percentage points is not relative percent growth.')
    m = re.search(r'\bper\s+(\d[\d,]*)\b',key)
    if m and v>0 and not any(s in key for s in ('day','week','month','year')):
        den = int(m[1].replace(',',''))
        if den:
            return f'{fmt(v)} per {den} corresponds to 1 per {fmt(den/v)} on the same base.'
    if key in ('terawatt-hours','kilowatt-hours','gigawatts'):
        return {'terawatt-hours':f'{fmt(v*1000)} GWh = {fmt(v*10**9)} kWh',
                'kilowatt-hours':f'{fmt(v/1000)} MWh','gigawatts':f'{fmt(v*1000)} MW'}[key]
    if key in ('metric tons','tonnes','million tonnes','billion tonnes','kilograms','tonnes of co₂',
               'tonnes of co₂ equivalents'):
        factor = {'million tonnes':10**6, 'billion tonnes':10**9,'kilograms':Fraction(1,1000)}.get(key,1)
        x = v*factor
        return f'{fmt(x)} metric tonnes = {fmt(x*1000)} kg = {fmt(x/10**6)} million tonnes.'
    if key in ('hectares','million ha','million square kilometers'):
        hectares = v*{'hectares':1,'million ha':10**6,'million square kilometers':10**8}[key]
        return f'{fmt(hectares)} ha = {fmt(hectares/100)} square km.'
    if key in ('years','hours','°c','mm','index','ratio','score','yes/no'):
        return ''
    parts = []
    if key in ('deaths','reported deaths','cases','reported cases','births','homicides','attacks',
               'wildfires','number of cases') and re.search(
            r'\b(day|daily|hour|hourly|minute|second|week|month|year)\b',claim,re.I):
        days = 365+int(calendar.isleap(year))
        parts.append(f'Year total divided by {days} = {fmt(v/days)} per day, {fmt(v/(24*days))} per hour on average.')
    if (abs(v)>=1000 or re.search(r'\b(million|billion|thousand|trillion|lakh|crore)\b',claim,re.I)) and (
            'per' not in key and not key.startswith(('million','billion','thousand'))):
        values = ('thousand','million','billion','trillion','lakh','crore')
        factors = [1000,10**6,10**9,10**12,10**5,10**7]
        shown = [f'{fmt(v/k)} {name}' for name,k in zip(values,factors)
                 if (Fraction(1,100) <= abs(v/k) < 1000 and name in values[:4]) or name in claim.lower()]
        if shown:
            parts.append(' = '.join(shown)+f' ({unit}).')
    if key in ('persons','people','doses','events','cases','reported cases','deaths'):
        parts.append(f'The table counts {unit}. Event counts and distinct people may differ.')
    return ' '.join(parts)


def units_note(text,asof,tables):
    years = wanted(text,asof)
    lines = []
    for t in tables:
        for year in focus(t,years):
            s = convert(t.data[year],t.unit,year,text)
            if s:
                lines.append(f'{t.name} in {year}: {s}')
    return panel('U',lines)


def endpoints(yrs,explicit):
    if len(yrs)<2:
        return None
    years = sorted(yrs)
    if len(explicit)>=2:
        a,b = min(explicit),max(explicit)
    elif explicit:
        a,b = explicit[0],years[-1]
        if a==b:
            a = b-1
    else:
        a,b = years[-1]-1,years[-1]
    if a not in yrs or b not in yrs or a>=b:
        return None
    return a,b


def change(t,pair):
    a,b = pair
    x,y = number(t.data[a]),number(t.data[b])
    unit = 'percentage points' if t.unit.startswith('%') or t.unit.lower()=='annual %' else t.unit
    msg = f'{t.name}, {a} to {b}: {fmt(x)} to {fmt(y)}, difference {fmt(y-x)} {unit}.'
    if x>0:
        msg += f' Relative change {fmt(100*(y-x)/x)}%, final/start {fmt(y/x)}.'
    else:
        msg += ' Nonpositive start. Relative change undefined here.'
    return msg


def arithmetic_note(text,asof,tables):
    years = wanted(text,asof)
    lines,extreme = [],[]
    for t in tables:
        pair = endpoints(t.data,years)
        if pair:
            lines.append(change(t,pair))
        if len(t.data)>1:
            lo = min(t.data,key=t.data.get)
            hi = max(t.data,key=t.data.get)
            extreme.append(f'{t.name} shown range only: min {fmt(t.data[lo])} in {lo}, max {fmt(t.data[hi])} in {hi}.')
    for a,b in combinations(tables,2):
        if (a.place!=b.place or a.unit!=b.unit or a.metric==b.metric):
            continue
        common = set(a.data)&set(b.data)
        if years:
            common &= set(years)
        if not common:
            continue
        y = max(common)
        x,z = number(a.data[y]),number(b.data[y])
        unit = 'percentage points' if a.unit.startswith('%') or a.unit.lower()=='annual %' else a.unit
        s = f'{y}: {a.name} minus {b.name} = {fmt(x-z)} {unit}.'
        if z>0:
            s += f' Ratio {a.name}/{b.name} = {fmt(x/z)}.'
        if x>=0 and z>=0:
            s += f' If disjoint with the same base, sum = {fmt(x+z)} {a.unit}.'
        lines.append(s)
    return panel('N',lines+extreme)


def make_panels(doc):
    args = doc['text'],date.fromisoformat(doc['context']['claim_date']).year,read_tables(doc)
    return dict(Y=calendar_note(*args),U=units_note(*args),N=arithmetic_note(*args))


def expand_all(docs):
    new,groups = [],{}
    for doc in docs:
        bank = make_panels(doc)
        ident = doc['id']
        used = {'':ident}
        group = {}
        for condition in MASKS:
            active = ''.join(name for name in BLOCKS if name in condition and bank[name])
            if active not in used:
                sid = 'K-'+object_sha(['annual-factors',ident,active])[:18]
                used[active] = sid
                items = [dict(question=QUESTION,answer=bank[name]) for name in active]
                new.append({**doc,'id':sid,'evidence':doc['evidence']+items})
            group[condition] = used[active]
        groups[ident] = group
    require(len(groups)==len(docs) and len({r['id'] for r in new})==len(new)
            and not {r['id'] for r in new}&set(groups),'Duplicate factorial record')
    return sorted(new,key=lambda r:object_sha(['order',r['id']])),groups
