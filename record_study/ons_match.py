"""Auditable, closed-format reader. Only the visible sentence and table text enter solve()."""
from calendar import month_name
from decimal import Decimal
import re

MONTHS=tuple(month_name)[1:]
MONTH='(?:'+'|'.join(MONTHS)+')'
DIGIT=r'(?:0|[1-9]\d*)(?:\.\d+)?'
DATE=rf'(?P<month>{MONTH}) (?P<year>(?:19|20)\d\d)'
H=r"The Consumer Prices Index including owner occupiers['’] housing costs \(CPIH\)"
C=r'The Consumer Prices Index \(CPI\)'
HEAD=rf'(?:(?P<h>{H})|(?P<c>{C}))'
MOVE=rf'(?:(?:also )?(?P<direction>rose|fell|increased|decreased) by (?P<amount>{DIGIT})%|(?P<flat>(?:was |remained )?(?:also )?unchanged))'
TIME=rf'(?P<previous>{MONTH})(?: (?P<prior>(?:19|20)\d\d))?'
UPDOWN=rf'(?P<compare>up|down|unchanged)(?: slightly)? from (?P<last>-?{DIGIT})% in (?:the 12 months to )?'
SAME=r'(?P<equal>(?:unchanged from|(?:the )?same (?:rate )?as)(?: in)? (?:the 12 months to )?)'
ANNUAL=re.compile(rf'{HEAD} {MOVE} in the 12 months to {DATE}, (?:{UPDOWN}|{SAME}){TIME}\.?')
THEN=rf'(?:(?:a |an )?(?P<other>fall|rise|increase|decrease|decline) of (?P<last>{DIGIT})%|(?P<zero>no change|unchanged prices))'
MONTHLY=re.compile(rf'On a monthly basis, (?P<series>CPIH?) {MOVE} in {DATE}, compared (?:with|to) {THEN} in {TIME}\.?')
ROW=re.compile(rf'(?P<series>CPIH?) \| (?P<interval>12 months|1 month) \| (?P<month>{MONTH}) (?P<year>(?:19|20)\d\d) \| (?P<value>-?{DIGIT})(?P<unit>%| bp)')
DESCR='UK all items | change over | period ending | rate (100 bp = 1%)'


def magnitude(direction,amount):
    if amount is None:
        return Decimal(0)
    q=Decimal(amount)
    return -q if direction in ('fell','decreased','fall','decrease','decline') else q


def period(year,month):
    return f'{int(year):04d}-{MONTHS.index(month)+1:02d}'


def parse(sentence):
    s=' '.join(sentence.split())
    a=ANNUAL.fullmatch(s)
    m=a or MONTHLY.fullmatch(s)
    if not m:
        return None
    d=m.groupdict()
    now=magnitude(d['direction'],d['amount'])
    yr=int(d['year'])
    then_year=d['prior']
    if a:
        series='CPIH' if d['h'] else 'CPI'
        relation='unchanged' if d['equal'] else d['compare']
        prev=now if d['equal'] else Decimal(d['last'])
        if not then_year:
            if MONTHS.index(d['previous'])!=(MONTHS.index(d['month'])-1)%12:
                return None
            then_year=yr-int(d['month']=='January')
    else:
        series=d['series']
        relation='comparison'
        prev=magnitude(d['other'],d['last'])
        if not then_year:
            return None
    # These are keys the sentence actually asks for, not inferred from row order.
    interval='12 months' if a else '1 month'
    facts=[(series,interval,period(yr,d['month']),now),
           (series,interval,period(then_year,d['previous']),prev)]
    if facts[0][:3]==facts[1][:3]:
        return None
    return facts,relation


def cells(texts):
    seen={}
    for n,text in enumerate(texts):
        lines=text.splitlines()
        if not lines or lines[0]!=DESCR:
            raise ValueError('Unexpected table heading')
        for j,line in enumerate(lines[1:],start=1):
            m=ROW.fullmatch(line)
            if not m:
                raise ValueError('Unsupported record')
            d=m.groupdict()
            k=(d['series'],d['interval'],period(d['year'],d['month']))
            value=Decimal(d['value'])/(100 if d['unit']==' bp' else 1)
            seen.setdefault(k,[]).append((value,n,j))
    return seen


def consistent(x,y,kind):
    return {'up':x>y,'down':x<y,'unchanged':x==y,'comparison':True}[kind]


def solve(sentence,texts):
    spec=parse(sentence)
    if spec is None:
        return dict(prediction='I',reason='parse',facts=[])
    try:
        table=cells(texts)
    except ValueError:
        return dict(prediction='I',reason='table',facts=[])
    items,kind=spec
    checks=[]
    for *cols,value in items:
        selected=table.get(tuple(cols),[])
        values={v for v,n,j in selected}
        outcome='missing' if not values else 'ambiguous' if len(values)>1 else (
                  'equal' if value in values else 'different')
        checks.append(dict(fields=cols,requested=str(value),status=outcome,
                      locations=[[n,j,str(v)] for v,n,j in selected]))
    flags=[q['status'] for q in checks]
    relation=consistent(items[0][3],items[1][3],kind)
    # An explicit disagreement suffices even if a different field has no record.
    if 'different' in flags:
        result,why='R','conflict'
    elif not relation:
        result,why='R','relation'
    elif flags==['equal','equal']:
        result,why='S','complete'
    else:
        result,why='U','incomplete'
    return dict(prediction=result,reason=why,facts=checks,relation=kind,consistent=relation)
