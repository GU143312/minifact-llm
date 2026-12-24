"""One-sided numerical contradictions in one input. Do not infer support from a match.

A missing observation, a different reporting window or an unbound number is not a veto.
The proposal is independent of the prediction, the source and any paired revision.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date
import calendar as cal
import json
from pathlib import Path
import re

from direct_study.common import T,F,read,require
from evidence_study.quantities import amounts,STOP

STRONG = ('gt','lt','ge','le')
NUMERIC = re.compile(r'(?<![A-Za-z0-9])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?')
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?",re.I)
SKIP = re.compile(r"\b(?:not|never|neither|no|none|except|unlikely|disputed|denied|estimated to|"
                  r"planned|would|should|could|might|may have|forecast|predicted|projected|probably|"
                  r"alleged|rumou?red|hypothetical|attributed to|wrongly|incorrect|false|misleading|"
                  r"fabricated|fake|hoax|denies|didn't|doesn't|isn't|weren't|wasn't|hasn't|hadn't)\b",re.I)
RELATIVE = re.compile(r'\b(?:today|now|currently|yesterday|last (?:year|month|week)|the past|'
                      r'this (?:year|month|week)|ytd|since|as of today|next (?:year|month|week))\b',re.I)
COMPARISON = re.compile(r'\b(?:faster|slower|higher|lower|largest|smallest|biggest|higher|longer|shorter|'
                        r'increas\w*|decreas\w*|fell|rose|more than twice|twice as|tripled|doubled|'
                        r'from \d+ to|percentage (?:change|increase)|growth of|increase of)\b',re.I)
STOPWORDS = STOP | set(('s lrb rrb per year years while near from as about or if will been than then some that '
                         'also most best less fewer before after on since out part into many approximately under '
                         'over above below only reported reporting when other these both those first last second '
                         'each how much during having them her where off single next among was took around more '
                         'before after each at beside date some amount any available other years including several '
                         'throughout had out recently people following made another states current').split())
MONTHS = {s:i for i,v in enumerate(('january february march april may june july august september october '
                                   'november december').split(),1) for s in (v,v[:3])}
MONTHS['sept'] = 9
MO = '(?:'+'|'.join(sorted(MONTHS,key=len,reverse=True))+')'
DATE = re.compile(r'(?i)(?<!\w)(?:(?:(\d{1,2})(?:st|nd|rd|th)?\s+)?('+MO+
                  r')\.?(?:\s+(\d{1,2})(?:st|nd|rd|th)?)?\s*,?\s+)?((?:1\d{3}|20\d{2}))(?!\w|[.,]\d)')
PRE = re.compile(r'\b(before|after|earlier than|later than|prior to|following|on or before|on or after|'
                 r'no later than|no earlier than|in|during|on|as of|from|since|by)\s*$',re.I)
GROUPS = {
    'birth':'born birth', 'death':'death died dead dies', 'launch':'launched launch',
    'formation':'founded founder formation formed established created began started starts built',
    'release':'released release published publication premiered premiere debuted debut',
    'marriage':'married marriage wedding wed', 'graduation':'graduated graduation diploma earned',
    'join':'joined joins joining', 'win':'won winning win wins', 'perform':'played play appeared',
    'film':'film movie', 'sale':'sold sell selling sales', 'view':'view views watched',
    'people':'people persons individuals', 'review':'review reviews reviewers critics',
    'case':'case cases infected infections', 'gather':'earned collected grossed gross revenue earnings',
    'budget':'budget cost costs spending spent', 'test':'tests tested testing',
    'recover':'recoveries recovered recovery', 'work':'jobs positions', 'user':'fans followers subscribers',
    'score':'score scored scoring scores', 'record':'recorded records record',
    'teach':'school schools', 'job':'employed employment employees workers',
}
LEMMAS = {term:k for k,v in GROUPS.items() for term in v.split()}
EVENTS = set('birth death launch formation release marriage graduation join win perform'.split())
METRICS = set('case test death work teach sale view review budget gather score recover user job'.split())
NUMBER_NOUN = re.compile(
    r"^[\s-]*(?:(?:confirmed|reported|consecutive|positive|different|individual|successful|"
    r"new|professional|official|registered|separate|full|recorded|covid(?:[ -]?19)?|"
    r"coronavirus|additional|total|newly|active|of the|of|the|all|adult|adult male)\s+){0,4}"
    r"([a-z]+)(?:\s+([a-z]+))?",re.I)
NONSPECIFIC = set(('for to of the on in a an to by and over between estimated from during since with out '
                   'about as it are than has when at under which from after before was is were').split())
# A number used as an object name, ratio, address, range or date is outside the point checker.
SPAN = re.compile(r'\b(?:between|range|ranging|median of|respectively)\b|'
                  r'\d\s*(?:to|[-–—/�])\s*[$€£]?\s*\d|[$£€]\s*\d+(?:\.\d+)?\s*[-–—]',re.I)
PLACED = re.compile(r"\b[A-Z][a-z]{2,}\b")
NOT_NAME = set(('more fewer fewer than half almost about approximately less only after before during over below '
                'under earlier later on for around some nearly just total each over between there did are was '
                'from the this that his her other with where several its birth first when each between '
                'birth made currently one two three four five six seven eight nine ten as released said says').split())
ABBREV = re.compile(r'\b(?:covid[\s-]*19|covid|lrb|rrb|coronavirus|eu|usa|us)\b',re.I)
AREA = re.compile(r'\b(?:domestic|overseas|international|outside|global|worldwide|foreign|'
                  r'opening weekend|first week|first day|locally|statewide|nationwide)\b',re.I)


@dataclass(frozen=True)
class Interval:
    low: object
    high: object
    low_open: bool = False
    high_open: bool = False


def cut(x,op,tolerance=0):
    if op=='eq' or op=='approx':
        return Interval(x-tolerance,x+tolerance)
    require(op in STRONG,'Unsupported bound')
    if op in ('gt','ge'):
        return Interval(x,None,op=='gt')
    return Interval(None,x,False,op=='lt')


def conflict(x,y):
    def earlier(a,b):
        if a.high is None or b.low is None:
            return False
        return a.high<b.low or (a.high==b.low and (a.high_open or b.low_open))
    return earlier(x,y) or earlier(y,x)


def lemma(s):
    w = s.casefold().removesuffix("'s")
    if w in LEMMAS:
        return LEMMAS[w]
    return w[:-1] if w.endswith('s') and not w.endswith('ss') and len(w)>3 else w


def bag(text):
    return {lemma(x) for x in TOKEN.findall(text.casefold()) if x not in STOPWORDS and x not in MONTHS
            and len(x)>1}


def focus(text,a,b,n=60):
    return bag(text[max(0,a-n):a]+' '+text[b:b+n])


def permitted(s):
    return not (SKIP.search(re.sub(r'\bno (?:more|less|fewer) than\b','limit',s,flags=re.I))
                or RELATIVE.search(s) or '?' in s)


def split(text):
    # The same delimiter may also occur in prose. A prefix can establish a subject, never an operand.
    i = text.find(' — ')
    return i+3 if 0<i<=120 and len(text[:i].split())<16 else 0


def dates(text):
    seen = []
    for hit in DATE.finditer(text):
        left,mo,right,y = hit.groups()
        if left and right or re.search(r'[$£€₹]\s*$',text[:hit.start()]):
            continue
        if re.match(r'\s*(?:%|million|billion|thousand|cases|kg|km|persons|people|jobs)\b',
                    text[hit.end():],re.I):
            continue
        yr = int(y)
        month = MONTHS[mo.casefold()] if mo else None
        day = int(left or right or 0)
        try:
            start = date(yr,month or 1,day or 1)
            end = date(yr,month or 12,day or cal.monthrange(yr,month or 12)[1])
        except ValueError:
            return []
        before = PRE.search(text[:hit.start()])
        cue = before[1].casefold() if before else ''
        seen.append((hit.start(),hit.end(),start.toordinal(),end.toordinal(),cue))
    return seen


def temporal(text,source):
    offset = split(source)
    body = source[offset:]
    if any(SPAN.search(s) or re.search(r'\b(?:calendar|fiscal|quarter|century|as of|'
          r'since|annual|budget|revenue|cost|rank|increased|decreased|as at)\b',s,re.I)
           for s in (text,body)):
        return None
    q,v = dates(text),dates(body)
    if len(q)!=1 or len(v)!=1 or re.search(r"\b(?:said|reported|according|reports|claimed|"
                                          r"recalled|reporting|wrote|when|mentioned|retold)\b",body,re.I):
        return None
    a,b,lo,hi,word = q[0]
    c,d,x,y,hint = v[0]
    operator = {'before':'lt','prior to':'lt','earlier than':'lt','after':'gt','later than':'gt',
                'following':'gt','on or before':'le','on or after':'ge','by':'le'}.get(word,'eq')
    if word in ('from','as of','since') or hint not in ('','in','on','during'):
        return None
    if re.search(r'\b(?:around|between|about|nearly|until|roughly|circa)\s*$',body[:c],re.I):
        return None
    left,right = focus(text,a,b,100),focus(body,c,d,100)
    shared = left&right
    action = shared&EVENTS
    if not action or action&{'perform','win'}:
        return None
    # An explicit date of another event cannot refute this event. Numeric observations use the other path.
    if any(term in ('death','birth') and re.search(r'\b(?:deaths|births|rate)\b',text+' '+body,re.I)
           for term in action):
        return None
    if len((left|right)&EVENTS)>1 or len(action)>1:
        return None
    specific = (bag(text)&bag(source))-EVENTS-METRICS-{'film','year','time','company','city','country','name'}
    if not specific:
        return None
    if any(k in left for k in ('amount','number','rate','share','total')) or (left&METRICS)-{'death'}:
        return None
    if any(NUMERIC.search(s) for s in (text[:a],text[b:])) and not action&{'release'}:
        return None
    between = (Interval(lo,hi) if operator=='eq' else
               cut(lo if operator in ('lt','ge') else hi,operator))
    observed = Interval(x,y)
    return dict(type='date',op=operator,claim=[a,b],evidence=[offset+c,offset+d],
                conflict=conflict(between,observed))


def stem(text,m):
    """Bind count words including domains not in the conversion table."""
    start = m.end
    tail = text[start:start+85]
    if m.unit=='tests' and re.match(r'\s+kits?\b',tail,re.I):
        return 'test_kits'
    if m.unit in ('persons','tests','votes','doses','events'):
        suffix = TOKEN.findall(m.surface.casefold())
        noun = lemma(suffix[-1]) if suffix else ''
        return m.unit+'/'+noun
    if m.unit!='number':
        if m.unit in ('m','km') and re.match(r'\s*(?:/|per\s+)(?:h|hr|hour)\b',tail,re.I):
            return 'speed'
        return m.unit
    w = NUMBER_NOUN.match(tail)
    if not w or w[1].casefold() in NONSPECIFIC or w[1].casefold() in MONTHS:
        lead = text[:m.start].casefold()
        metric = re.search(r'\b(cases|deaths|infections|recoveries|reviews|followers|subscribers|views)'
                           r'(?:\s+(?:have|had|has|was|were|is|are|reached|totalled|hit|of|to|stood|at|rose|in))+\s*$',lead)
        if metric:
            u = lemma(metric[1])
            return {'case':'cases','death':'deaths'}.get(u,'count/'+u)
        return ''
    u,v = w.groups()
    u = lemma(u)
    if v and v.casefold() not in NONSPECIFIC|{'is','has','have','while','without','since','who','that',
                                                 'each','under','through','during','were','before','had',
                                                 'vs','at','ago','by','including','based','reported'}:
        u += '_'+lemma(v)
    if u in ('case','test','death'):
        return {'case':'cases','test':'tests','death':'deaths'}[u]
    if u in ('year','th','nd','st','rd','time','minute','day','june','dollar','hour','week'):
        return ''
    return 'count/'+u


def quantifier(text,m):
    lead = text[:m.start].casefold()
    if m.op=='eq' and re.search(r'\b(?:surpassed|outnumbered|surpass)\s*$',lead):
        return 'gt'
    return m.op


def interval(text,m):
    op = quantifier(text,m)
    tolerance = abs(m.value)/20 if op=='approx' else 0
    if (op in ('eq','approx') and m.resolution>1 and
            re.search(r'\b(?:hundred|thousand|million|billion|trillion|lakh|crore)\b',m.surface,re.I)
            and not re.search(r'\bexactly\s*$',text[:m.start],re.I)):
        tolerance = max(tolerance,m.resolution/2)
    return cut(m.value,op,tolerance)


def safe_amount(s,m):
    if m.unit=='rank' or (m.unit=='events' and re.match(r'\s+(?:as|more|less|bigger|larger|higher|that)\b',s[m.end:],re.I)):
        return False
    if re.match(r'[- ]old\b',s[m.end:],re.I):
        return False
    if m.value<0 or not re.search(r'\d',m.surface):
        return False
    if re.search(r'(?:\brecord|\bchapter|\bvolume|\bart(?:icle)?|\bbill|\bpart|\bseason|\bepisode|'
                 r'\bcovid|\bg|\bfigure|\bversion|\broute|\bweek)\s*[-: ]*\s*$',s[:m.start],re.I):
        return False
    if re.search(r'\b(?:early|late|just over|just under|upwards of|close to|at best|almost|'
                 r'thousands of|hundreds of)\s*$',s[:m.start],re.I):
        return False
    return not any(a<=m.start<b for a,b,*_ in dates(s))


ACTIONS = {'purchase':'bought buy purchased purchases purchase procured procurement ordered acquired',
           'sell':'sell sold selling sales', 'use':'used use using administered administration applied consumed',
           'deliver':'delivered shipped issued distributed allocated awarded handed gave given sent',
           'received':'received taken claimed collected', 'made':'manufactured produced production built',
           'plan':'intended proposed requested projected', 'accept':'agreed accepted approved paid',
           'registered':'registered enrolled', 'cast':'cast voted'}
ACTION_KEY = {a:k for k,v in ACTIONS.items() for a in v.split()}


def actions(text,m):
    span = text[:m.start].split(';')[-1][-55:]+' '+text[m.end:].split(';')[0][:26]
    return {ACTION_KEY[w] for w in TOKEN.findall(span.casefold()) if w in ACTION_KEY}


def quantities(text,body,offset):
    if any(COMPARISON.search(s) or SPAN.search(s) for s in (text,body)):
        return None
    requested = [m for m in amounts(text) if safe_amount(text,m)]
    actual = [m for m in amounts(body) if safe_amount(body,m)]
    special = lambda s:{t.casefold().removesuffix('ly') for t in QUALS.findall(s)}
    if special(text)!=special(body):
        return None
    if len(requested)!=1 or not actual:
        return None
    q = requested[0]
    unit = stem(text,q)
    if not unit or unit in ('rank','C','W','m2'):
        return None
    # A disjoint time anchor prevents comparison of observations even when both amounts are explicit.
    days,seen = dates(text),dates(body)
    if len(days)>1 or len(seen)>1 or days and not seen:
        return None
    if days and (days[0][2:4]!=seen[0][2:4] or
                 days[0][4] in ('before','after','following','since','prior to','earlier than','later than')):
        return None
    tied = [m for m in actual if stem(body,m)==unit and q.scope==m.scope]
    if (q.unit=='number' and q.factor>=1000 and unit.startswith('count/') and
            unit.split('/')[-1] in ('worldwide','globally','domestically')):
        if not (bag(text)&bag(body)&METRICS):
            return None
    if len(tied)!=1:
        return None
    v = tied[0]
    if actions(text,q)!=actions(body,v):
        return None
    claim_keys = focus(text,q.start,q.end)
    doc_keys = focus(body,v.start,v.end)
    if (claim_keys&METRICS and doc_keys&METRICS and not (claim_keys&doc_keys&METRICS)):
        return None
    if unit.startswith('events/') and not (claim_keys&doc_keys):
        return None
    if unit in ('USD','GBP','EUR','INR','%','pp','number'):
        if not (claim_keys&doc_keys):
            return None
    # Do not combine totals with a subregion, an opening weekend or an outside market.
    market = lambda s:{w.lower().replace('worldwide','global') for w in AREA.findall(s)}
    if market(text)!=market(body):
        return None
    if q.unit in ('m','kg','km2','liters','Wh','W'):
        extra = lambda s,m:re.match(r'\s+(?:of |in )?([a-z]{3,})\b',s[m.end:],re.I)
        a,b = extra(text,q),extra(body,v)
        if a and b and lemma(a[1])!=lemma(b[1]):
            return None
    i,j = interval(text,q),interval(body,v)
    return dict(type='value',op=quantifier(text,q),claim=[q.start,q.end],evidence=[offset+v.start,offset+v.end],
                conflict=conflict(i,j))


OBJECTS = set(('company business firm factory plant tower hospital clinic station bridge river channel '
               'border class team district train car road motorway flight airport project trial survey '
               'proposal poll school store model index album track park species organisation institution river').split())
QUALS = re.compile(r'\b(?:new|newly|active|temporary|permanent|cumulative|female|male|'
                   r'daily|weekly|monthly|annual|annually|quarterly|hourly|seasonal|net|'
                   r'average|avg|per capita|adult|pediatric|childhood|projected|partial|remaining)\b',re.I)


def inspect_pair(text,source):
    start = split(source)
    body = source[start:]
    if not (permitted(text) and permitted(body)) or not (bag(text)&OBJECTS)<=bag(source):
        return None
    names = {lemma(w) for w in PLACED.findall(ABBREV.sub(' ',text)) if w.casefold() not in NOT_NAME
             and w.casefold() not in STOPWORDS|set(MONTHS)}
    if (names and not names<=bag(source)) or not ((bag(text)&bag(source))-METRICS-EVENTS):
        return None
    return temporal(text,source) or quantities(text,body,start)


def inspect(text,evidence):
    require(type(text) is str and text.strip() and type(evidence) is list and evidence and
            all(type(v) is str and v.strip() for v in evidence),'Expected a claim and evidence strings')
    check = []
    literal = lambda s:{m[0].replace(',','') for m in NUMERIC.finditer(s)}
    missing = bool(literal(text)-set().union(*(literal(s) for s in evidence)))
    for j,s in enumerate(evidence,1):
        result = inspect_pair(text,s)
        if result:
            check.append(dict(**result,segment=j))
    # A comparison in an isolated extract cannot overrule other unexamined sources.
    veto = len(evidence)==len(check)==1 and check[0]['conflict']
    return dict(veto=bool(veto),kind=check[0]['type'] if len(check)==len(evidence)==1 else 'none',
                literal_miss=missing,checks=check)


def apply(pred,proposal):
    return F if pred==T and proposal else pred


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('file',type=Path)
    rows = read(parser.parse_args().file)
    print(json.dumps([inspect(i['text'],i['evidence']) for i in rows],ensure_ascii=False,indent=2))
