"""Independent assignment by issue and series, before running the visible-text verifier."""
from argparse import ArgumentParser
from calendar import month_abbr, month_name
from decimal import Decimal
from html import unescape
import csv
import re
from .core import RUN, OUT, code, ident, key, keyed, locked, need, read, save, sha, stamp
from .inputs import packet, write_panel

ONS=RUN/'ons'
DATA=ONS/'raw'
PILOT=((2022,1),(2022,4),(2022,7),(2022,10),(2024,11))
TEST=tuple((y,m) for y in (2023,2024,2025,2026) for m in range(1,13)
           if (y,m)<=(2026,11) and (y,m) not in PILOT)
SLOTS=(('CPIH','12 months','l55o'),('CPIH','1 month','l59c'),
       ('CPI','12 months','d7g7'),('CPI','1 month','d7oe'))
VARIANTS=('full','basis','no_now','no_then')
BASE='https://www.ons.gov.uk/economy/inflationandpriceindices/'
AMOUNT=re.compile(r'(?<![\d.])(\d+\.\d+)%')
TITLE='UK all items | change over | period ending | rate (100 bp = 1%)'
CODE=['ons_set.py','ons_match.py','inputs.py']


def tag(y,m):
    return month_name[m].lower()+str(y)


def inventory():
    pages={tag(y,m)+'.html':BASE+'bulletins/consumerpriceinflation/'+tag(y,m) for y,m in PILOT+TEST}
    csvs={c+'.csv':'https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/'+c+'/mm23'
          for s,k,c in SLOTS}
    return dict(**pages,**csvs)


def raw_files():
    return {k:dict(url=v,sha256=sha(DATA/k) if (DATA/k).is_file() else None)
            for k,v in inventory().items()}


def time_series():
    values={}
    for s,k,code_id in SLOTS:
        with (DATA/(code_id+'.csv')).open('r',encoding='utf-8-sig',newline='') as f:
            rows=list(csv.reader(f))
        title=s+(' ANNUAL' if k=='12 months' else ' MONTHLY')+' RATE 00: ALL ITEMS'
        need(rows[0][1].startswith(title) and rows[1]==['CDID',code_id.upper()]
             and ['Unit','%'] in rows[:8] and ['Source dataset ID','MM23'] in rows[:8],
             'Unexpected series')
        for row in rows:
            if not row or not re.fullmatch(r'20\d\d [A-Z]{3}',row[0]):
                continue
            y,mo=row[0].split()
            m=[v.upper() for v in month_abbr].index(mo)
            idx=(s,k,int(y),m)
            need(idx not in values and Decimal(row[1]).is_finite(),'Incomplete monthly series')
            values[idx]=Decimal(row[1])
    return values


def fields(y,m,s,k):
    # The expected observation and comparison are determined by release slot, independently
    # of any dates, amounts or direction extracted by the reader.
    prior=(y-int(m==1),(m-2)%12+1) if k=='12 months' else (y-1,m)
    return [(s,k,y,m),(s,k,*prior)]


def bullets(y,m):
    file=DATA/(tag(y,m)+'.html')
    if not file.exists():
        return {}
    html=file.read_text('utf-8-sig')
    out={}
    for item in re.finditer(r'<li\b[^>]*>.*?</li>',html,re.I|re.S):
        text=' '.join(unescape(re.sub(r'<[^>]+>','',item.group())).split())
        if text.startswith('The Consumer Prices Index'):
            k='12 months'
        elif text.startswith('On a monthly basis'):
            k='1 month'
        else:
            continue
        found=re.search(r'\b(CPIH|CPI)\b',text)
        if found and (found.group(),k) not in out:
            out[found.group(),k]=dict(text=text,start=item.start(),end=item.end(),
                                      source=tag(y,m)+'.html')
    return out


def sign_reliable(part,amount):
    if not amount:
        return bool(re.search(r'no change|unchanged|0\.0%',part))
    if amount<0:
        return bool(re.search(r'(?:fell|fall|decreased?|decline|dropped)\b',part))
    return bool(re.search(r'(?:rose|rise|increased?|grew)\b',part))


def reconcile(sentence,keys,values):
    # Guard the constructed reference independently from the grammar in ons_match.
    # Require the expected subject, comparison and both magnitudes, not just a number.
    first,second=keys
    s,k,y,m=first
    year,mo=second[2:]
    a,b=(values[i] for i in keys)
    halves=sentence.rsplit(', ',1)
    if len(halves)!=2:
        return 'missing_comparison'
    body,tail=halves
    if (not re.search(r'\b'+s+r'\b',body) or month_name[m]+' '+str(y) not in body
            or month_name[mo] not in tail):
        return 'date_subject'
    years=re.findall(r'\b20\d\d\b',tail)
    if years and years!=[str(year)]:
        return 'comparator_year'
    if not sign_reliable(body,a):
        return 'current_verb'
    if k=='1 month':
        if not years or not sign_reliable(tail,b) or 'compared' not in tail:
            return 'comparison_verb'
    else:
        if '12 months' not in body or (s=='CPIH')!=('housing costs' in body):
            return 'series'
        if not re.search(r'\b'+('up' if a>b else 'down' if a<b else '(?:same|unchanged)')+r'\b',tail):
            return 'annual_trend'
    locs=[]
    for i,(half,z) in enumerate(zip(halves,(a,b),strict=True)):
        nums=list(AMOUNT.finditer(half))
        if not nums and (not z or (i and a==b and k=='12 months')):
            locs.append(None)
            continue
        if len(nums)!=1 or abs(z)!=Decimal(nums[0].group(1)):
            return 'values'
        offset=0 if not i else len(sentence)-len(tail)
        x,y0=nums[0].span(1)
        locs.append((offset+x,offset+y0))
    return locs


def variant(sentence,locs,keys,values,uid):
    amounts=[values[i] for i in keys]
    k=keys[0][1]
    if k=='12 months' and None in locs:
        return None
    for i in sorted((0,1),key=lambda j:key('change',uid,j)):
        if not locs[i] or not amounts[i]:
            continue
        a,b=locs[i]
        for delta in sorted((2,-2),key=lambda z:key('delta',uid,z)):
            z=amounts[i]+Decimal(delta)/10
            if z*amounts[i]<=0:
                continue
            changed=amounts.copy()
            changed[i]=z
            left=amounts[0]-amounts[1]
            right=changed[0]-changed[1]
            if k=='12 months' and left*right<=0:
                continue
            out=sentence[:a]+format(abs(z),'.1f')+sentence[b:]
            return dict(index=i,start=a,end=b,text=out,delta=delta,amounts=list(map(str,changed)))
    return None


def table(keys,values,uid,mode):
    need(mode in VARIANTS,'Unknown intervention')
    cells=[]
    for i,(s,k,y,m) in enumerate(keys):
        target=(s,k,y,m)
        absent=(mode=='no_now' and i==0) or (mode=='no_then' and i==1)
        cells.extend([(s,k,y-5,m) if absent else target,
                      ('CPI' if s=='CPIH' else 'CPIH',k,y,m),
                      (s,'12 months' if k=='1 month' else '1 month',y,m),
                      (s,k,y-2,m)])
    need(len(set(cells))==8,'Overlapping decoys')
    order=sorted(range(8),key=lambda j:key('table',uid,j))
    def line(t):
        s,k,y,m=t
        amount=values[t]
        unit=format(amount*100,'.0f')+' bp' if mode=='basis' else format(amount,'.1f')+'%'
        return ' | '.join([s,k,month_name[m]+' '+str(y),unit])
    return ['\n'.join([TITLE]+[line(cells[j]) for j in order[a:a+4]]) for a in (0,4)]

def generate(issues):
    values=time_series()
    outcomes=[]
    panels=[]
    for year,m in issues:
        q=bullets(year,m)
        for s,k,series in SLOTS:
            base=ident('release',year,m,series)
            keys=fields(year,m,s,k)
            item=dict(id=base,year=year,month=m,series=series,fields=list(map(list,keys)),
                      values=[str(values[j]) for j in keys],entries=[])
            outcomes.append(item)
            if (s,k) not in q:
                item['status']='absent_slot' if q else 'absent_page_or_list'
                continue
            item['bullet']=q[s,k]
            text=q[s,k]['text']
            locs=reconcile(text,keys,values)
            if isinstance(locs,str):
                item['status']=locs
                continue
            item['status']='ok'
            change=variant(text,locs,keys,values,base)
            item['edit']=change
            for edit in (False,True):
                if edit and change is None:
                    continue
                claim=change['text'] if edit else text
                qid=ident('question',base,claim)
                view={}
                answers={}
                for mode in VARIANTS:
                    missing={'no_now':0,'no_then':1}.get(mode)
                    inconsistent=edit and change['index']!=missing
                    label='R' if inconsistent else 'S' if missing is None else 'U'
                    answers[mode]=label
                    view[mode]=packet(claim,table(keys,values,base,mode))
                panels.append((qid,view))
                item['entries'].append(dict(id=qid,changed=edit,truth=answers,
                        amounts=change['amounts'] if edit else item['values']))
    need(len(keyed(outcomes))==4*len(issues),'Dropped issue')
    return outcomes,panels


def freeze(create):
    raw=raw_files()
    spec=dict(code=code(*CODE),protocol=sha(OUT/'ONS_DESIGN.md'),procedure=sha(OUT/'ONS_TEST.md'),
              files=raw,dates=[tag(y,m) for y,m in TEST],modes=list(VARIANTS))
    return stamp(ONS/'protocol.json',spec,create)


def compile_panel(create):
    sig=freeze(False)
    rows,panels=generate(TEST)
    reference=save(ONS/'private.json',rows,create)
    upstream=stamp(ONS/'dataset.json',dict(protocol=sig,records=reference,
                   eligible=len(panels),attempted=len(rows)),create)
    return write_panel('ons',panels,dict(collection=upstream),CODE,create)


def reference():
    meta,sig=locked(ONS/'dataset.json')
    need(meta['protocol']==freeze(False) and sha(ONS/'private.json')==meta['records'],'ONS changed')
    return read(ONS/'private.json'),sig


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('freeze','create','verify'))
    a=cli.parse_args()
    print(freeze(True) if a.action=='freeze' else compile_panel(a.action=='create'))
