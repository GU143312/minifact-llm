"""Secondary language-coverage check. All four expected positions stay in the denominator."""
from argparse import ArgumentParser
from calendar import month_name
from collections import Counter
from decimal import Decimal
from html import unescape
import re
from .core import OUT,code,ident,need,read,save,sha,stamp
from .ons_set import (ONS,BASE,DATA,SLOTS,PILOT,tag,fields,table,time_series,VARIANTS,freeze)
from .ons_match import parse,solve,MONTH,DIGIT,HEAD

FOLDER=ONS/'extra'
DATES=tuple((y,m) for y in (2020,2021,2022) for m in range(1,13) if (y,m) not in PILOT)
MORE=('wrong_now','wrong_then')
PURPOSE=VARIANTS+MORE
PREVIOUS=re.compile(rf'({MONTH}) (\d{{4}}), (.+?) (?:in )?the previous month(\.?)$')
MONTH_END=re.compile(rf'({MONTH} \d{{4}}), (.+?) in ({MONTH} \d{{4}})\.?$')
SIMPLE=re.compile(rf'(rose|fell) by ({DIGIT})% in ({MONTH} \d{{4}})')
SAME=re.compile(r'(?:the )?same (?:rate )?as|as|(?:unchanged|the same) as')
NUM=re.compile(r'(?<!\d)(\d+(?:\.\d+)?)%')


def normalize(sentence):
    """Normalize explicit equivalents only. Do not turn 'little changed' into zero."""
    t=' '.join(sentence.replace('’',"'").split()).rstrip('.')
    if re.search(r'(?:little|negligible|almost|virtually|broadly|largely|roughly|about|around) ',t):
        return t
    t=re.sub(r'^on a monthly basis, ','On a monthly basis, ',t)
    t=t.replace('the level of CPI','CPI').replace(' did not change in ',' was unchanged in ')
    t=t.replace(' remained unchanged in ',' was unchanged in ')
    t=re.sub(rf'(?:a |an )({DIGIT})% (rise|increase|fall|decrease) in ',r'a \2 of \1% in ',t)
    if re.match(HEAD,t):
        p=PREVIOUS.search(t)
        if p:
            m=list(month_name).index(p[1])
            prev=month_name[m-1 or 12]+' '+str(int(p[2])-(m==1))
            t=t[:p.start()]+p[1]+' '+p[2]+', '+p[3]+' in '+prev
        return t
    elif not t.startswith('On a monthly basis, '):
        return t
    a=MONTH_END.search(t)
    if not a:
        return t
    body=a[2]
    if SAME.fullmatch(body):
        present=SIMPLE.search(t[:a.start()+len(a[1])])
        if present:
            body='compared with a '+('rise' if present[1]=='rose' else 'fall')+' of '+present[2]+'%'
        elif 'was unchanged in' in t:
            body='compared with no change'
    elif z:=re.fullmatch(rf'(?:while|whereas|but) it (rose|fell) by ({DIGIT})%',body):
        body='compared with a '+('rise' if z[1]=='rose' else 'fall')+' of '+z[2]+'%'
    elif z:=re.fullmatch(rf'(up|down) from (?:(?:a )?(rise|fall) of )?({DIGIT})%',body):
        current=SIMPLE.search(t[:a.start()+len(a[1])])
        if current or 'was unchanged in' in t:
            x=Decimal(current[2])*(-1 if current[1]=='fell' else 1) if current else Decimal(0)
            y=Decimal(z[3])*(-1 if z[2]=='fall' else 1)
            if (x>y and z[1]=='up') or (x<y and z[1]=='down'):
                body='compared with a '+(z[2] or 'rise')+' of '+z[3]+'%'
    return t[:a.start()]+a[1]+', '+body+' in '+a[3]


def recognized(text):
    s=normalize(text)
    q=parse(s)
    # Annual "compared with" supplies two rates without requiring an up/down assertion.
    if q is None and re.match(HEAD,s) and ', compared with ' in s:
        a=parse(s.replace(', compared with ',', up from '))
        if a:
            x,y=a[0][0][3],a[0][1][3]
            word='up' if x>y else 'down' if x<y else 'unchanged'
            s=s.replace(', compared with ',', '+word+' from ')
            if parse(s):
                return s
    return s


def sources():
    return {tag(y,m)+'.html':BASE+'bulletins/consumerpriceinflation/'+tag(y,m) for y,m in DATES}


def extract(page):
    out={}
    for h in re.finditer(r'<li\b[^>]*>.*?</li>',page,re.I|re.S):
        line=' '.join(unescape(re.sub(r'<[^>]+>','',h.group())).split())
        clauses=re.split(r';\s+(?=[Oo]n a monthly basis, )',line)
        for clause in clauses:
            if clause.startswith('The Consumer Prices Index'):
                k='12 months'
            elif clause.lower().startswith('on a monthly basis, '):
                k='1 month'
            else:
                continue
            m=re.search(r'\b(CPIH|CPI)\b',clause)
            if m:
                out.setdefault((m.group(),k),dict(text=clause,split=len(clauses)>1,
                               start=h.start(),end=h.end()))
    return out


def compared(reader,records,values,uid,mode):
    if mode in MORE:
        amended=dict(values)
        z=records[int(mode=='wrong_then')]
        amended[z]+=Decimal('.2')
        return solve(reader,table(records,amended,uid,'full'))
    return solve(reader,table(records,values,uid,mode))


def assessment(text,records,values,uid):
    data=parse(text)
    if not data:
        return dict(status='unparsed')
    facts,relation=data
    fields_ok=[(s,k,f'{y:04d}-{m:02d}')==row[:3] for (s,k,y,m),row in zip(records,facts,strict=True)]
    amounts=[values[idx]==row[3] for idx,row in zip(records,facts,strict=True)]
    status='keys' if not all(fields_ok) else 'amounts' if not all(amounts) else 'ok'
    outcomes={m:compared(text,records,values,uid,m) for m in PURPOSE}
    if not outcomes['full']['consistent']:
        status='direction'
    return dict(status=status,directions=relation,fields=fields_ok,values=amounts,readings=outcomes)


def protocol(create):
    return stamp(FOLDER/'plan.json',dict(code=code('ons_extend.py','ons_match.py','ons_set.py'),
          primary=freeze(False),urls=sources(),rules=sha(OUT/'ONS_TRANSFER.md')),create)


def run(create):
    sig=protocol(False)
    values=time_series()
    hashes={}
    rows=[]
    for y,m in DATES:
        file=FOLDER/(tag(y,m)+'.html')
        hashes[file.name]=sha(file) if file.is_file() else None
        clauses=extract(file.read_text('utf-8-sig')) if file.is_file() else {}
        for s,k,c in SLOTS:
            uid=ident('extra',y,m,c)
            x=clauses.get((s,k))
            r=dict(id=uid,year=y,month=m,series=c,source=file.name)
            rows.append(r)
            if not x:
                r['status']='missing_slot' if file.is_file() else 'missing_page'
                continue
            t=x['text']
            r['status']='qualitative' if re.search('little|almost|virtually|barely|broadly',t) else 'found'
            keys=fields(y,m,s,k)
            r.update(bullet=x,reference=[str(values[j]) for j in keys],
                     original=assessment(t,keys,values,uid),
                     revised=assessment(recognized(t),keys,values,uid))
    digest=save(FOLDER/'results.json',rows,create)
    need(len(rows)==128,'Bad test size')
    print(Counter(r['status'] for r in rows))
    for k in ('original','revised'):
        print(k,Counter(r[k]['status'] for r in rows if k in r))
    return stamp(FOLDER/'lock.json',dict(protocol=sig,sources=hashes,n=len(rows),data=digest),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=['freeze','create','verify'])
    a=p.parse_args()
    print(protocol(True) if a.action=='freeze' else run(a.action=='create'))
