"""Bind one condition in English to a yearly table. Never interpret unparsed text as NEI."""
from dataclasses import asdict
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
import re

from direct_study.common import F,T,U,QUESTION,check_packet,require
from evidence_study.arithmetic import Observation, Query, evaluate, number, validate
from evidence_study.quantities import amounts, year_roles

HEADER = 'Place | Indicator | Unit | Basis | Annual observations (year = value)'
UNKNOWN = 'No usable annual observations for this location and time.'
NOTICES = {
    'missing_subject_or_metric':'No record with the requested place and indicator.',
    'different_scope':'No record with the requested population or denominator.',
    'missing_reference':'No value in the reference year.',
    'missing_target':'No value in the target year.',
    'different_units_between_years':'The two observations have different measurement dimensions.',
    'nonpositive_base':'The base is zero or negative. No growth ratio calculated.',
    'dimension_mismatch':'The available unit does not convert to the requested unit.',
    'wrong_change_mode':'A percentage-point difference requires two percentage levels.',
    'conflicting_observations':'Multiple values for the same observation.',
    'unknown_requested_unit':'Unrecognized unit in the query.',
    'unknown_observed_unit':'Unrecognized unit in the annual table.',
}
DIRECTION = r'increased|decreased|fell|grew|rose|risen|declined|dropped|went up|went down|shrank|gained|lost|jumped|expanded'
NEG = re.compile(r'\b(?:never|not|neither|nor|no(?! (?:more|less|fewer) than)|didn.t|wasn.t)\b',re.I)
DATE_HINT = re.compile(r'\b(?:last year|the previous year|this year|today|now|currently|in the previous year)\b',re.I)
AMBIGUOUS = re.compile(r'\b(?:almost|nearly|approximately between|at around|between (?!\d{4}))\b',re.I)


def safe_field(value):
    require(isinstance(value,str) and 0<len(value)<=480 and not any(t in value for t in ('|','\n','\r')),
            'Unsupported table field')
    return value


def render(records):
    """One evidence item per series, unit and scope. Preserve source order within each group."""
    packed = {}
    for r in records:
        validate(r)
        fields = tuple(safe_field(x) for x in (r.entity,r.metric,r.unit,r.scope or 'total'))
        require(r.scope!='total','Reserve total for an empty scope')
        packed.setdefault(fields,[]).append(f'{r.year} = {r.value}')
    return [HEADER+'\n'+' | '.join([*key,', '.join(vals)]) for key,vals in packed.items()]


def from_text(text):
    require(text.startswith(HEADER+'\n'),'Unrecognized annual table')
    area,name,unit,basis,values = text[len(HEADER)+1:].split(' | ')
    rows = []
    for cell in values.split(', '):
        yr,qty = cell.split(' = ')
        r = Observation(area,name,int(yr),qty,unit,'' if basis=='total' else basis)
        validate(r)
        rows.append(r)
    require(render(rows)==[text],'Noncanonical annual evidence')
    return rows


def packet(sid,text,asof,records,notes=()):
    items = [*(render(records) or [UNKNOWN]),*notes]
    doc = dict(id=sid,text=text,context=dict(claim_date=asof),
               evidence=[dict(question=QUESTION,answer=v) for v in items])
    check_packet(doc)
    return doc


def unpack(doc):
    return [r for e in doc['evidence'] if e['answer'].startswith(HEADER+'\n') for r in from_text(e['answer'])]


def when(text,asof):
    """Calendar resolution. No year means no license to substitute the most recent point."""
    years = year_roles(text)
    times = list(dict.fromkeys(y for y,_ in years))
    if not times:
        if re.search(r'\b(?:last year|the previous year)\b',text,re.I):
            return [asof-1]
        if DATE_HINT.search(text):
            return [asof]
    return times


def operation(text,q,years):
    increase = re.search(r'\b('+DIRECTION+r')\b',text,re.I)
    minus = increase and increase[1].casefold() in ('decreased','fell','declined','dropped','went down',
                                                      'shrank','lost')
    if increase:
        to = re.search(r'\bto\s+(?:about\s+|over\s+)?$',text[:q.start],re.I)
        if to or len(years)!=2:
            return None
        change = 'points' if q.unit=='pp' else 'relative' if q.unit=='%' else 'delta'
        return change,-1 if minus else 1
    if len(years)==1 and q.unit!='pp':
        return 'level',1
    return None


def encode_query(q):
    return {k:str(x) if isinstance(x,Fraction) else x for k,x in asdict(q).items()}


def response(query,records,source='exact',**extra):
    result = evaluate(query,records)
    return dict(routed=True,query=encode_query(query),source=source,**extra,**result)


def skip(reason):
    return dict(routed=False,verdict=None,reason=reason)


def exact_claim(doc):
    """For a labelled single-indicator table. The optional free-news adapter uses separate binding rules."""
    data = unpack(doc)
    s = doc['text']
    a = s.casefold()
    mentions = amounts(s)
    if len(mentions)!=1 or NEG.search(s) or AMBIGUOUS.search(s):
        return skip('not_one_unqualified_amount')
    if re.search(r'\b(?:but|whereas|although|while|unless|if|except|or|and)\b|[;!?]',a):
        return skip('potential_compound')
    m = mentions[0]
    if m.unit=='number':
        return skip('unspecified_unit')
    candidates = {(r.entity,r.metric) for r in data
                  if re.search(r'(?<!\w)'+re.escape(r.entity.casefold())+r'(?!\w)',a)
                  and re.search(r'(?<!\w)'+re.escape(r.metric.casefold())+r'(?!\w)',a)}
    if len(candidates)!=1:
        return skip('nonunique_indicator')
    place,metric = next(iter(candidates))
    asof = date.fromisoformat(doc['context']['claim_date']).year
    years = when(s,asof)
    action = operation(s,m,years)
    if action is None or not years or len(years)>2:
        return skip('ambiguous_operation')
    mode,sign = action
    if len(years)==2 and years[0]>years[1]:
        if 'since' not in a and 'compared' not in a:
            return skip('reversed_dates')
        years.reverse()
    if m.scope.startswith('of_'):
        return skip('unspecified_denominator_semantics')
    requested = Query(entity=place,metric=metric,year=years[-1],value=m.value,unit=m.unit,scope=m.scope,
                      start=years[0] if len(years)==2 else None,direction=sign,mode=mode,
                      op='eq' if m.op=='approx' else m.op,
                      tolerance=abs(m.value)/20 if m.op=='approx' else 0)
    return response(requested,data)


def readable(x):
    with localcontext() as ctx:
        ctx.prec = 10
        val = number(x)
        return str(Decimal(val.numerator)/Decimal(val.denominator))


def calculation(r):
    """Expose comparable operands, conditions and arithmetic, never the final verdict."""
    if not r['routed']:
        return None
    query,t = r['query'],r['trace']
    years = str(t['target']) if t['reference'] is None else f"{t['reference']} to {t['target']}"
    focus = query['entity']+' / '+query['metric']+' / '+(query['scope'] or 'total')
    comparator = {'eq':'=', 'gt':'>', 'ge':'>=', 'lt':'<', 'le':'<='}[t['operator']]
    tolerance = f" +/- {readable(t['tolerance'])}" if number(t['tolerance']) else ''
    title = (f"Derived from the displayed table only. {focus}, {years}. "
             f"Stated condition in common units: {comparator} {readable(t['expected'])}{tolerance} {t['unit']}. ")
    if 'computed' not in t:
        return title+NOTICES[r['reason']]
    operation_name = {'level':'annual level','relative':'relative change','points':'percentage point change',
                      'delta':'absolute change','multiple':'factor'}[t['mode']]
    sign = 'reduction in ' if t['direction']==-1 else ''
    formula = t['base_formula']
    if t['direction']==-1:
        formula = '-('+formula+')'
    if t['unit_factor']!='1':
        formula = '('+formula+') / ('+t['unit_factor']+')'
    basis = t['base_dimension']
    return (title+f'{sign}{operation_name}, normalized in {basis}. '
            f"{formula} = {readable(t['computed'])} {t['unit']} (display precision up to 10 significant digits).")


def expand(doc,result,new_id):
    note = calculation(result)
    if not note:
        return None
    return {**doc,'id':new_id,'evidence':doc['evidence']+[dict(question=QUESTION,answer=note)]}


def bare(doc):
    """A deliberately weak baseline: at least one equal face value, ignoring units and years."""
    a = {m.face for m in amounts(doc['text'])}
    b = {number(r.value) for r in unpack(doc)}
    return T if a&b else F
