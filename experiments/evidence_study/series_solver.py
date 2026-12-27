"""Conservative arithmetic routing on original claims. No annotations, source URLs or label access."""
import calendar
from dataclasses import replace
from datetime import date
from fractions import Fraction
import re

from direct_study.common import F, T
from evidence_study.annual import NEG, DIRECTION, operation, response, skip, unpack
from evidence_study.arithmetic import Query, evaluate, number, unit_spec
from evidence_study.quantities import amounts, year_roles
from evidence_study.series_data import locations, wanted

UNIT = {
    'metric tons':'tonnes','tonnes':'tonnes','million tonnes':'million tonnes',
    'billion tonnes':'billion tonnes','kilograms':'kg','hectares':'ha',
    'million square kilometers':'million km2','tonnes of co₂':'tonnes','tonnes of co₂ equivalents':'tonnes',
    'terawatt-hours':'TWh','gigawatts':'GW','kilowatt-hours':'kWh','deaths':'deaths',
    'reported deaths':'deaths','years':'years','hours':'hours','°c':'C','millimeters':'mm','mm':'mm',
    'number':'number','cases':'cases','reported cases':'cases','number of cases':'cases',
    'births':'births','people':'persons','persons':'persons','passengers':'persons',
    'immigrants':'persons','usd':'USD','billion cubic meters':'billion cubic_m',
    'per 1,000 people':'per1000','per 100,000 people':'per100k',
}
CONDITIONS = re.compile(
    r'\b(?:because|despite|when|if|which|excluding|including|but|until|before|after|between(?! \d{4})|'
    r'whereas|since records|every year|each year|compared with other|most|all time|ever|'
    r'lowest|highest|best|worst|ranked|fastest|largest|smallest|record|leading|first|less likely|'
    r'twice|double[ds]?|triple[ds]?|than any|more likely|forecast|expect(?:ed|s)?|will|would|could|'
    r'plan(?:s|ned)?|should|by the end|per cent of the national|claim(?:s|ed)?|reported by|'
    r'said|according to|shows?|lifetime|over the (?:last|past)|on average over|just under|almost|nearly|'
    r'past (?:decade|year)|this month|today.s dollars|since independence|combined|as many as|'
    r'year.on.year|quarterly|yesterday|next (?:year|month)|ago|last month|roughly between)\b'
    r'|[;?!]|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b',
    re.I)
RATES = re.compile(r'\b(?:a|per|every|each)\s+(day|hour|month|week|year|minute|second)\b|'
                   r'\b(daily|annually|monthly|hourly|weekly)\b',re.I)
LINKS = [
    ('obesity','obese'),('employment','employed','workers','working'),('unemployment','unemployed','jobless'),
    ('agriculture','agricultural','farming','farmers'),('power','electricity','electric'),
    ('die','dies','died','death','mortality','lose','lost','killed'),('neoplasm','malignant','cancer'),
    ('carbon','co2','co₂','dioxide'),('forest','forested','forests','woodland'),
    ('literacy','literate','read'),('poverty','poor'),
    ('labor','labour'),('renewables','renewable'),('physicians','medical','doctors','doctor'),
    ('students','school','enrollment','enrolment'),('rural','countryside'),('births','born'),
]
IGNORED = set(('the of an a is for about and or such in by to on every with year per same each as from '
               'has had our national alone total all its one other share population adult people million '
               'than number rate percentage percent only person thousand among access level value part '
               'average hundred new data report many less more billion large target statistic estimated '
               'men women both male female sex countries age aged ages time').split())


def anchors(t):
    s = set(re.findall(r'[a-z0-9₂]{3,}',t.casefold())) - IGNORED
    tokens = {w[:-1] if w.endswith('s') else w for w in s if not w.isdigit()}
    for group in LINKS:
        forms = {w[:-1] if w.endswith('s') else w for w in group}
        if forms & tokens:
            tokens |= forms
    return tokens


def matches(text,metric):
    """Avoid approving a total from a subgroup or two distinct denominators."""
    s = text.casefold()
    title = metric.casefold()
    if not anchors(text)&anchors(metric):
        return False
    if ('energy' in s and 'electricity' in title and not re.search(r'electric|power',s)):
        return False
    for part in (r'women|female',r'men|male',r'child(?:ren)?|kids?',r'urban',r'rural',r'youth|teen',
                 r'manufacturing',r'per capita',r'unemployment|unemployed',r'consumption',r'households?',
                 r'under\s+\d+',r'poorest',r'richest',r'export[s]?',r'import[s]?',r'violent',
                 r'soldiers?',r'civilian[s]?',r'per person'):
        rx = r'\b(?:'+part+r')\b'
        if bool(re.search(rx,s))!=bool(re.search(rx,title)):
            return False
    return True


def table_unit(unit):
    s = unit.strip().lower()
    if s=='%' or s.startswith('% of '):
        return '%'
    return UNIT.get(s)


def granularity(mention):
    """Strict comparisons retain exact boundaries. Approximate amounts allow 5% relative error."""
    v = abs(mention.value)
    if mention.op=='approx':
        return v/20
    if mention.op!='eq' or v==0:
        return Fraction()
    if mention.unit=='%' and re.search(r'\b(?:in|out of)\b',mention.surface,re.I):
        # "Eight out of ten" has a resolution of ten percentage points.
        return min(Fraction(5),abs(mention.factor)/2)
    if mention.unit=='%' or mention.factor>1 or '.' in mention.surface:
        return min(v/20,abs(mention.resolution)/2)
    return Fraction()


def resolve_interval(text,trend,values,asof):
    """Return an explicit window or clearly identify reliance on recent annual proxy values."""
    roles = year_roles(text)
    years = wanted(text,asof)
    if len(years)>2 or any(y>asof for y in years):
        return None
    if len(years)==2:
        if len(roles)==2 and roles[0][0]>roles[1][0] and roles[1][1]!='base':
            return None
        return years,'explicit'
    if years and not (re.search(r'\bsince\b',text,re.I) and trend):
        return years,'explicit'
    # Only prior completed years. Future points, even if present in a table, do not substitute.
    latest = [n for n in values if 0 < asof-n <= 3]
    if not latest:
        return None
    recent = max(latest)
    if years and years[0]>=recent:
        return None
    return years+[recent], 'recent_proxy'


def time_basis(text):
    units = []
    for hit in RATES.finditer(text):
        word = (hit[1] or hit[2]).casefold()
        word = {'hourly':'hour','annually':'year','monthly':'month','daily':'day','weekly':'week'}.get(word,word)
        units.append(word)
    return units


def annual_average(rows,basis,unit):
    """Daily/hourly rate from a single year's event total. No partial year or stock conversion."""
    if basis not in ('day','hour') or unit not in ('deaths','births','cases'):
        return None
    converted = []
    for r in rows:
        divisor = (365+int(calendar.isleap(r.year)))*(24 if basis=='hour' else 1)
        converted.append(replace(r,value=number(r.value)/divisor,scope=basis,unit=unit))
    return converted


def compound(s):
    # An "and" joining two explicit year endpoints is unambiguous. Other coordination is deferred.
    clean = re.sub(r'\bbetween\s+\d{4}\s+and\s+\d{4}\b','',s,flags=re.I)
    return bool(re.search(r'\b(?:and|or|yet|while|although|then|also)\b',clean,re.I))


def solve(doc):
    rows = unpack(doc)
    s = doc['text']
    if not rows:
        return skip('no_observations')
    if len(locations(s))!=1 or len({r.entity for r in rows})!=1:
        return skip('several_geographies')
    if len({(r.metric,r.unit) for r in rows})!=1:
        return skip('several_series')
    if NEG.search(s) or CONDITIONS.search(s) or compound(s):
        return skip('scope_or_qualifier')
    if re.search(r'\b(?:19|20)\d{2}[-/]\d\d(?:\D|$)',s):
        return skip('subannual_or_range')
    mentions = amounts(s)
    if len(mentions)!=1:
        return skip('ambiguous_or_absent_amount')
    m = mentions[0]
    r = rows[0]
    unit = table_unit(r.unit)
    if not unit or not unit_spec(unit):
        return skip('unknown_unit')
    if not matches(s,r.metric):
        return skip('indicator_unclear')
    if r.unit.lower().startswith('% of ') and r.unit.lower() not in ('% of total','% of population'):
        denominator = r.unit.lower().split(' of ',1)[1]
        if denominator not in s.casefold():
            return skip('denominator_unclear')
    if m.scope.startswith('of_') and m.scope[3:] not in ('population','adults','residents') and not (
        m.scope[3:] in (r.metric+' '+r.unit).casefold()):
        return skip('denominator_unclear')
    asof = date.fromisoformat(doc['context']['claim_date']).year
    trend = re.search(r'\b(?:'+DIRECTION+r')\b',s,re.I)
    interval = resolve_interval(s,trend,[x.year for x in rows],asof)
    if not interval:
        return skip('no_eligible_period')
    yrs,route = interval
    action = operation(s,m,yrs)
    if not action:
        return skip('unrecognized_operation')
    mode,sign = action
    if mode=='level' and re.search(r'\b(since|change|grew|rise|fall|growth|drop|cut|gain|reduction|'
                                   r'increase|decrease|higher|lower|increases|decreases|rising|declining)\b',s,re.I):
        return skip('unbound_change')
    output = m.unit
    if unit in ('deaths','cases','births') and output in ('persons','number') and (
        anchors(s) & anchors(unit)):
        output = unit
    if output=='number' or not unit_spec(output):
        return skip('ambiguous_count')
    values = [replace(t,unit=unit) for t in rows]
    scope = ''
    times = time_basis(s)
    if times and times!=['year']:
        if len(times)!=1 or mode!='level':
            return skip('unclear_time_unit')
        scope = times[0]
        values = annual_average(rows,scope,unit)
        if not values:
            return skip('invalid_rate_conversion')
        route += '_average'
    elif m.scope and not m.scope.startswith('of_') and m.scope!='year':
        return skip('denominator_mismatch')
    query = Query(r.entity,r.metric,yrs[-1],m.value,output,scope,mode,yrs[0] if len(yrs)>1 else None,
                  'eq' if m.op=='approx' else m.op,sign,granularity(m))
    result = response(query,values,source=route)
    if scope:
        result['annual_inputs'] = [dict(year=x.year,amount=x.value,unit=x.unit,
                                        divisor=(365+int(calendar.isleap(x.year)))*(24 if scope=='hour' else 1))
                                    for x in rows if x.year in yrs]
    if route.startswith('recent_proxy') and result['verdict'] in (T,F):
        # If a neighboring, similarly recent observation reverses the answer, decline adjudication.
        for y in {t.year for t in values}:
            if 0<asof-y<=3 and y!=query.year and (query.start is None or y>query.start):
                v = evaluate(replace(query,year=y),values)['verdict']
                if v!=result['verdict']:
                    return skip('sensitive_to_year')
    return result
