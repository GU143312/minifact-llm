"""Conservative English surface measurements for exploration, not automatic factual decisions.

Offsets are exact Python slices. Values, conversion factors and last stated place are rational.
Calendar years are evidence anchors, not quantities. A shared magnitude does not imply identity.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import re

F = Fraction
SCALE = {'hundred':100, 'thousand':1000, 'million':10**6, 'billion':10**9, 'trillion':10**12,
         'lakh':10**5, 'crore':10**7, 'k':10**3, 'mn':10**6, 'bn':10**9, 'tn':10**12}
SMALL = dict(zip(('zero one two three four five six seven eight nine ten eleven twelve thirteen '
                  'fourteen fifteen sixteen seventeen eighteen nineteen').split(),range(20)))
TENS = dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10)))
RATIOS = {'half':F(1,2),'a half':F(1,2),'a quarter':F(1,4),'one quarter':F(1,4),
          'three quarters':F(3,4),'one third':F(1,3),'two thirds':F(2,3)}
MONEY = {
    'USD': r'(?:u\.?s\.?\s*)?\$|usd\b', 'EUR':r'€|eur\b', 'GBP':r'£|gbp\b',
    'INR':r'₹|rs\.?(?![a-z])|inr\b', 'KES':r'ksh\.?(?![a-z])', 'ZAR':r'r(?=\s*\d)|zar\b',
    'NGN':r'₦|ngn\b', 'CAD':r'ca\$|cad\b','AUD':r'a\$|aud\b','JPY':r'¥|jpy\b',
}
# Patterns are matched at the end of a number, longest / most specific first.
SUFFIXES = [
    ('pp',1,r'(?:percentage|percent|per\s+cent|%)[-\s]+points?|p\.?p\.?|pts?\.'),
    ('pp',F(1,100),r'basis[- ]points?|bps'),
    ('%',1,r'%|percent(?:age)?|per\s+cent'),
    ('USD',1,r'(?:u\.?s\.?\s+)?dollars?|usd'),('USD',F(1,100),r'cents?'),
    ('EUR',1,r'euros?|eur'), ('INR',1,r'rupees?|inr'), ('GBP',1,r'pounds?\s+sterling|gbp'),
    ('km2',1,r'km²|km2|square kilomete?rs?|square kilometres?'),('km2',F(1,100),r'hectares?|ha'),
    ('km2',F(1,10**6),r'square (?:metres?|meters?)|m²|m2'),
    ('m',1000,r'kilometers?|kilometres?|km'),('m',1,r'meters?|metres?|m'),
    ('m',F(1,100),r'centimeters?|centimetres?|cm'),('m',F(1,1000),r'millimeters?|millimetres?|mm'),
    ('m',F('1609.344'),r'miles?'),('m',F('.3048'),r'ft|feet|foot'),
    ('kg',1000,r'metric (?:tonnes?|tons?)|tonnes?|t'),
    ('kg',1,r'kilograms?|kilogrammes?|kg'),('kg',F(1,1000),r'grams?|grammes?|g'),
    ('kg',F(1,10**6),r'milligrams?|mg'),('kg',F('0.45359237'),r'lbs?'),
    ('Wh',10**12,r'terawatt[- ]hours?|twh'), ('Wh',10**9,r'gigawatt[- ]hours?|gwh'),
    ('Wh',10**6,r'megawatt[- ]hours?|mwh'), ('Wh',10**3,r'kilowatt[- ]hours?|kwh'),
    ('W',10**9,r'gw|gigawatts?'),('W',10**6,r'mw|megawatts?'),('W',1000,r'kw|kilowatts?'),
    ('W',1,r'watts?|w'), ('C',1,r'°\s*c|degrees? celsius'),
    ('years',10,r'decades?'), ('years',1,r'years?|yrs?'), ('months',1,r'months?'),
    ('hours',168,r'weeks?'), ('hours',24,r'days?'), ('hours',1,r'hours?|hrs?'),
    ('hours',F(1,60),r'minutes?|mins?'), ('hours',F(1,3600),r'seconds?|secs?'),
    ('doses',1,r'doses?|shots?|injections?|vaccinations?'),
    ('persons',1,r'people|persons?|patients?|adults?|children|babies|residents?|individuals?|citizens?|'
                 r'workers?|students?|men|women|immigrants?|voters?|employees?|passengers?|inhabitants?'),
    ('cases',1,r'cases?|infections?'), ('households',1,r'households?|families'),
    ('deaths',1,r'deaths?|fatalities|dead|killed|died|die|deceased'),
    ('jobs',1,r'jobs?|positions?'),('votes',1,r'votes?|ballots?'),
    ('tests',1,r'tests?|test kits?'), ('events',1,r'times?|occasions?'),
    ('births',1,r'births?'),('schools',1,r'schools?'),('countries',1,r'countries|nations'),
    ('liters',1,r'litres?|liters?|l'),('liters',F(1,1000),r'millilitres?|milliliters?|ml'),
    ('rank',1,r'st|nd|rd|th'),
]
# A grouping comma is allowed only in thousands groups or the Indian numbering system.
_DIG = r'(?:(?:\d{1,3}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+|\d{1,3}(?:[ \u2009\u202f\u00a0]\d{3})+\b|\d+)(?:\.\d+)?|\.\d+)'
ALT = lambda xs:'|'.join(sorted((re.escape(s) for s in xs),key=len,reverse=True))
_COUNT = r'(?:(?:'+ALT(TENS)+r')(?:[ -](?:'+ALT(list(SMALL)[1:10])+r'))?|'+ALT(SMALL)+')'
_WORD = r'(?:'+ALT(RATIOS).replace(r'\ ',r'[ -]')+r')|'+_COUNT
RATIO = re.compile(r'\s+(?:out\s+of|in)(?:\s+every)?\s+('+_DIG+'|'+_COUNT+r')\b',re.I)
EXTRA = re.compile(r'(?:\s+and)?\s+('+_COUNT+r')\b(?:\s+('+ALT(SCALE)+r')s?\b)?',re.I)
STAMP = re.compile(r'\b(?:\d{4}[-/]\d\d?[-/]\d\d?|\d\d?[-/]\d\d?[-/]\d{4})\b')
TAG = re.compile(r'(?i)(?:\b(?:covid|sars|g|hiv|co|mp|isbn)[ -]?|\bq)$')
_CUR = '|'.join(f'(?P<{k}>{v})' for k,v in MONEY.items())
NUMBER = re.compile(r'(?<![\w.,])(?P<sign>[+−-]?)(?:(?:'+_CUR+r')\s*)?(?P<num>'+_DIG+r'|'+_WORD+
                    r')(?P<scale>\s*(?:'+ALT(SCALE)+r')s?(?![a-z]))?(?![a-z_])',re.I)
# Separate pattern for an adjacent unit such as 40kg or a 35th-place rank.
SUFFIX = re.compile(r'[\s-]*(?:'+'|'.join(f'(?P<u{i}>{pat})' for i,(_,__,pat) in enumerate(SUFFIXES))+
                    r')(?![a-z0-9])',re.I)
TIGHT = re.compile(r'(?<![\w.,])(?P<sign>[+−-]?)(?:'+_CUR+r')?(?P<num>'+_DIG+
                   r')(?P<scale>million|billion|thousand|trillion|mn|bn)?(?=[a-z])',re.I)
OP = [
    ('ge', r'at least|no (?:less|fewer) than|not less than|a minimum of|>=|≥'),
    ('le', r'at most|no more than|not more than|up to|a maximum of|<=|≤'),
    ('gt', r'more than|over|greater than|above|exceed(?:ed|s|ing)?|>'),
    ('lt', r'less than|fewer than|under|below|<'),
    ('approx',r'about|approximately|roughly|around|nearly|almost|close to|some|circa|~|≈')
]
OPS = [(k,re.compile(r'(?<![a-z])(?:'+pat+r')\s*$',re.I)) for k,pat in OP]
ANCHOR = re.compile(r'(?<![\d,])(?:1[6-9]\d{2}|20\d{2}|21\d{2})(?![\d.,]\d)(?!\w)')
TERM = re.compile(r"[a-z]+(?:'[a-z]+)?",re.I)
STOP = frozenset(('a an the is were was are of to on by for from in at with has had that have as and or his '
                  'her they this than their its over per there about only more out total million billion '
                  'thousand hundred percent he she we it who all i which than now been up into but').split())


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    surface: str
    face: Fraction
    factor: Fraction
    unit: str
    op: str = 'eq'
    resolution: Fraction = F(1)
    year: int | None = None
    scope: str = ''
    around: tuple = ()

    @property
    def value(self):
        return self.face*self.factor


def face_value(text):
    v = text.lower().replace('-',' ').strip()
    if v in RATIOS:
        return RATIOS[v]
    if v[:1].isalpha():
        return F(sum(SMALL.get(x,TENS.get(x,0)) for x in v.split()))
    return F(''.join(v.replace(',','').split()))


def scale_value(s):
    return SCALE.get((s or '').lower().strip().rstrip('s'),1)


def relation(before):
    for name,rx in OPS:
        if rx.search(before):
            return name
    return 'eq'


def calendar(text):
    """Return nonmonetary standalone dates with positions. Expand unambiguous compact year ranges."""
    hits = []
    skip = -1
    for m in ANCHOR.finditer(text):
        if (m.start()>0 and text[m.start()-1].isalpha() and text[max(0,m.start()-2):m.start()].lower()!='fy'):
            continue
        if m.start() < skip or re.search(r'(?:[$£€₹₦¥]|\b(?:usd|rs|ksh|eur))\s*$',text[:m.start()],re.I):
            continue
        tail = text[m.end():]
        if re.match(r'\s*(?:%|percent\b|million\b|billion\b|thousand\b|crore\b|lakh\b)',tail,re.I):
            continue
        if SUFFIX.match(tail) and not re.match(r'\s*(?:[-/–]|$)',tail):
            continue
        y = int(m[0])
        hits.append((m.start(),m.end(),y))
        end = re.match(r'\s*[-–/]\s*(\d{2})(?![\d/-])',tail)
        if end:
            other = y//100*100+int(end[1])
            if other<y:
                other += 100
            if 0 < other-y <= 30 and not re.match(r'(?:[a-z]|\s*%)',tail[end.end():],re.I):
                skip = m.end()+end.end(1)
                hits.append((m.end()+end.start(1),skip,other))
    return hits


def around(text,a,b):
    left = TERM.findall(text[max(a-75,0):a].casefold())
    right = TERM.findall(text[b:b+75].casefold())
    return tuple([x for x in left if x not in STOP][-5:]+[x for x in right if x not in STOP][:5])


def neighboring(text,a,b,years):
    near = []
    for l,r,y in years:
        if l>=b:
            d,link = l-b,text[b:l]
        elif r<=a:
            d,link = a-r,text[r:a]
        else:
            continue
        if d<=88 and not re.search(r'[;.!?\n]',link):
            # "1999 to 30 in 2010" binds 30 to 2010 even at equal distances.
            if (l>=b and re.fullmatch(r'\s*(?:in|for|during|as of)\s*',link,re.I)) or (
                    r<=a and re.fullmatch(r'\s*:\s*',link)):
                d = -1
            near.append((d,y))
    best = sorted(near)
    if not best or (len(best)>1 and best[0][0]==best[1][0] and best[0][1]!=best[1][1]):
        return None
    return best[0][1]


def read_measure(text,m,dates,blocked=()):
    a,b = m.span()
    a += len(m[0])-len(m[0].lstrip())
    if any(l<=m.start('num')<r for l,r,_ in dates):
        return None
    if any(l<=m.start('num')<r for l,r in blocked) or TAG.search(text[max(a-12,0):a]):
        return None
    raw = m['num']
    if len(raw)>48 or (raw.lower()=='one' and re.match(r'\s+(?:of|another|such)\b',text[b:],re.I)):
        return None
    currency = next((k for k in MONEY if m[k]),None)
    v,factor = face_value(raw), F(scale_value(m['scale']))
    if '-' in m['sign'] or '−' in m['sign']:
        v = -v
    unit = currency or 'number'
    ratio = RATIO.match(text,b)
    if ratio and not currency and factor==1:
        denominator = face_value(ratio[1])
        if 0<v<denominator and not 1600<=denominator<=2199:
            return Mention(a,ratio.end(),text[a:ratio.end()],v,100/denominator,'%',
                           relation(text[max(0,a-32):a]),F(1),neighboring(text,a,ratio.end(),dates),
                           '',around(text,a,ratio.end()))
    if factor==100 and raw.isalpha():
        extra = EXTRA.match(text,b)
        if extra:
            b = extra.end()
            v,factor = v*100+face_value(extra[1]), F(scale_value(extra[2]))
    suffix = SUFFIX.match(text,b)
    if m.re is TIGHT and not suffix:
        return None
    if raw.lower().replace('-',' ') in RATIOS and not currency and factor==1:
        factor,unit,suffix = F(100),'%',None
    if suffix and suffix[0].strip()=='M' and factor==1:
        factor,b = F(10**6),suffix.end()
        suffix = SUFFIX.match(text,b)
    if suffix:
        key,scale,_ = SUFFIXES[int(suffix.lastgroup[1:])]
        if not currency or key==currency:
            unit = key
            factor *= scale
            b = suffix.end()
        elif key=='m' and suffix[0].strip().lower()=='m' and factor==1:
            factor = F(10**6)
            b = suffix.end()
    if m.re is TIGHT and b==m.end():
        return None
    denominator = re.match(r'\s+of\s+(?:(?:the|its|all|our|total|national|world)\s+)*'
                           r'(gdp|gni|gnp|population|adults|children|employees|families|households|voters|'
                           r'respondents|votes|revenue|income|budget|spending|energy|electricity|wealth|'
                           r'exports|sales|emissions|residents|jobs|students)\b',text[b:],re.I) if unit=='%' else None
    scope = re.match(r'\s*(?:per|/|each|a)\s*(capita|year|month|day|hour|week|person|adult|'
                     r'household|worker|student|resident|hectare|100(?:,?000)?|1,?000)\b',text[b:],re.I)
    qualifier = ''
    if denominator:
        qualifier = 'of_'+denominator[1].casefold()
        b += denominator.end()
    elif scope:
        qualifier = scope[1].casefold().replace(',','')
        b += scope.end()
    digits = len(raw.rsplit('.',1)[-1]) if '.' in raw else 0
    return Mention(a,b,text[a:b],v,factor,unit,relation(text[max(0,a-32):a]),factor/F(10**digits),
                   neighboring(text,a,b,dates),qualifier,around(text,a,b))


@lru_cache(maxsize=512)
def amounts(text):
    dates = calendar(text)
    blocked = [m.span() for m in STAMP.finditer(text)]
    hits = sorted([*NUMBER.finditer(text),*TIGHT.finditer(text)],key=lambda m:(m.start('num'),-m.end()))
    result = []
    for m in hits:
        if result and m.start('num')<result[-1].end:
            continue
        q = read_measure(text,m,dates,blocked)
        if q:
            result.append(q)
    return tuple(result)


def year_roles(text):
    dates = calendar(text)
    role = []
    for i,(a,b,y) in enumerate(dates):
        left = text[max(0,a-35):a]
        base = re.search(r'\b(?:since|from|between|versus|vs\.?|relative to|in comparison (?:to|with)|'
                         r'compared (?:to|with))\s*$',left,re.I)
        start = re.match(r'\s*[-–/]\s*\d{2,4}\b(?![-/]\d)',text[b:])
        if re.search(r'\bfrom [^;]{1,33}\bin\s*$',left,re.I):
            base = True
        role.append((y,'base' if (base or start) else 'other'))
    return tuple(role)
