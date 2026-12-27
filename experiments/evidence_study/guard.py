"""Opt-in check for one labelled annual measurement. Reject unconsumed modifiers, even after a match."""
from argparse import ArgumentParser
from datetime import date
import json
from pathlib import Path
import re

from direct_study.common import read,require
from evidence_study.annual import packet,response,skip,unpack
from evidence_study.arithmetic import Observation,Query
from evidence_study.quantities import OPS,amounts,calendar

# Only neutral words in this narrow tabular grammar. Population words may be swallowed by a
# counting unit, so validate that surface as well as the part left outside it.
COUNTS = {'persons':r'people|persons?', 'doses':r'doses?', 'jobs':r'jobs?|positions?',
          'cases':r'cases?', 'households':r'households?', 'deaths':r'deaths?',
          'tests':r'tests?', 'votes':r'votes?', 'births':r'births?'}
UP = ('went up','was up','increase','increases','increasing','increased','gain','gained','grew','growth',
      'rose','risen','rise','jumped','expanded','climbed','higher','up')
DOWN = ('went down','was down','dropped','fell','fallen','decrease','decreased','fall','drop','reduction',
        'declined','decline','lost','shrank','lower','down','reduced','cut','slid')
CURRENT = re.compile(r'\b(?:last year|the previous year|the preceding year|a year ago|this year)\b')
CUE = re.compile(r'\b(?:'+'|'.join(UP+DOWN)+r')\b')
NEUTRAL = frozenset(('the a an of in at by recorded registered reported that record figure level total '
    'number counted was were is are has had have stands stood reached came amounted to for on under '
    'saw experienced posted showed logged reports measures measured put tally totalled totaled data '
    'during calendar year listed value from between and since with relative compared than as against '
    'over city town annual through').split())
FORBIDDEN = re.compile(r'[^a-z @#~^,.:()\s\-–—]|[.]\s+\S')
DASH = re.compile(r'@\s*[-–—]\s*@')
SCOPE = {'','household','resident','capita','person','adult','student','worker','hectare','year'}


def spans_for(text,entity,metric,m):
    """Only a single unambiguous subject/indicator pair, with no overlap between protected spans."""
    s = text.lower().replace('’',"'")
    marks = []
    for name,key in ((entity,'#'),(metric,'^')):
        hits = list(re.finditer(r'(?<!\w)'+re.escape(name.lower())+r"(?!\w)(?:'s\b)?",s))
        if len(hits)!=1:
            return None
        marks.append((*hits[0].span(),key))
    if m.op!='eq':
        op = next((p.search(s[:m.start]) for k,p in OPS if k==m.op and p.search(s[:m.start])),None)
        if not op:
            return None
        marks.append((*op.span(),' '))
    marks.append((m.start,m.end,'~'))
    years = calendar(text)
    rel = list(CURRENT.finditer(s))
    if len(rel)>1 or (years and rel):
        return None
    marks.extend((l,r,'@') for l,r,y in years)
    marks.extend((*h.span(),'@') for h in rel)
    prior = len(text)
    for a,b,t in sorted(marks,reverse=True):
        if b>prior or a<0 or b<=a:
            return None
        s = s[:a]+' '+t+' '+s[b:]
        prior = a
    return ' '.join(s.split()),[n for _,_,n in years],(rel[0][0] if rel else None)


def decide(frame,years):
    if FORBIDDEN.search(frame) or re.search(r'(?:@|~)\s*[-–—]\s*~',frame):
        return None
    actions = CUE.findall(frame)
    if len(actions)>1:
        return None
    bare = CUE.sub(' ',frame)
    if 'and' in bare.split():
        bare = re.sub(r'\bbetween @ and @','@ @',bare)
        if re.search(r'\band\b',bare):
            return None
    if set(re.findall('[a-z]+',bare))-NEUTRAL:
        return None
    if len(years)==1 and not actions:
        if re.search(r'\b(?:from|since|between|against|than|relative|compared|over|before|after)\b',frame):
            return None
        return 0
    if not actions or len(years)!=2 or len(set(years))!=2:
        return None
    if re.search(r'\bto (?:a |the )?(?:total of |level of )?~',frame):
        return None
    # Order must be explicit even if the base year is mentioned last.
    if years[0]>years[1]:
        if not re.search(r'\b(?:since|over|against|than(?: in)?|compared (?:with|to)(?: in)?|relative to) @',frame):
            return None
    elif not (re.search(r'\b(?:from @ (?:to|through) @|between @ and @|since @|from @ .+ (?:to|in) @|'
                        r'compared (?:with|to) @|relative to @)',frame) or DASH.search(frame)):
        return None
    return -1 if actions[0] in DOWN else 1


def guarded(doc):
    rows = unpack(doc)
    s = doc['text']
    if re.search(r'[@#~^]|[\r\n]',s):
        return skip('unsafe_separator')
    found = amounts(s)
    if len(found)!=1:
        return skip('not_one_amount')
    m = found[0]
    if m.unit in ('number','rank') or m.scope not in SCOPE or (
        m.unit in COUNTS and not re.search(r'\b(?:'+COUNTS[m.unit]+r')\b',m.surface,re.I)):
        return skip('unclear_unit_or_population')
    if m.unit=='m' and re.search(r'\d\s*m\b',m.surface,re.I):
        return skip('ambiguous_scale_or_metres')
    candidates = {(r.entity,r.metric) for r in rows if r.entity.lower() in s.lower() and r.metric.lower() in s.lower()}
    if len(candidates)!=1:
        return skip('nonunique_indicator')
    subject,title = next(iter(candidates))
    parsed = spans_for(s,subject,title,m)
    if not parsed:
        return skip('incompatible_fields')
    frame,years,relative = parsed
    asof = doc['context'].get('claim_date')
    current = date.fromisoformat(asof).year if asof else None
    if relative and current is not None:
        years = [current-int(relative!='this year')]
    if not years or (current is not None and max(years)>current):
        return skip('unavailable_or_future_period')
    change = decide(frame,years)
    if change is None or (change==0 and m.unit=='pp') or (change and m.scope=='year'):
        return skip('unresolved_qualifier_or_direction')
    mode = 'level' if change==0 else 'points' if m.unit=='pp' else 'relative' if m.unit=='%' else 'delta'
    query = Query(subject,title,max(years),m.value,m.unit,m.scope,mode,min(years) if change else None,
                  'eq' if m.op=='approx' else m.op,change or 1,abs(m.value)/20 if m.op=='approx' else 0)
    return response(query,rows,source='guarded',frame=frame)


def check(item):
    require(isinstance(item,dict) and set(item)=={'text','date','observations'}
            and isinstance(item['observations'],list),'Expected text, date and observations')
    return guarded(packet('check',item['text'],item['date'],[Observation(**r) for r in item['observations']]))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('file',type=Path)
    v = read(p.parse_args().file)
    print(json.dumps([check(q) for q in v] if type(v) is list else check(v),indent=2,ensure_ascii=False))
