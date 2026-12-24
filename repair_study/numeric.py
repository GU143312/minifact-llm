"""Construct within-release numeric interventions. Derive labels from cells, not a prediction."""
from argparse import ArgumentParser
from decimal import Decimal
from record_study.inputs import packet,write_panel
from . import tables
from .shared import RUN,code,key,ident,keyed,need,read,save,sha,stamp,locked
from .routing import workspace

KINDS=('original','convert','magnitude','unit','year','period','entity','delete_false','delete_true','wrong_year')
STAGE='numeric'
AREA=RUN/'numeric'


def money(amount,big):
    if big:
        return format((Decimal(amount)/10000).normalize(),'f')+'万亿元'
    return str(amount*10000)+'万元'


def replace_slice(s,ab,other,add=0):
    i,j=ab
    need(0<=i<j and j+add<=len(s),'Wrong mutation location')
    return s[:i]+other+s[j+add:]


def updated(r,page,kind):
    """Return one claim and the field expectations derived from controlled changes."""
    first,second=r['values']
    section=r['section']
    year=page['year']
    month=page['month']
    period=r['period']
    text=r['quote']
    i,j=r['ranges']['first']
    need(text[i:j+2]==str(first['amount'])+'亿元','Amount position')
    a,b=r['ranges']['g1']
    need(Decimal(text[a:b])==abs(Decimal(first['change'])),'Rate position')
    left,right=dict(first),dict(second)
    if kind=='convert':
        text=replace_slice(text,[i,j],money(first['amount'],(month+year+section)%2==1),2)
    elif kind=='unit':
        text=text[:j]+'万元'+text[j+2:]
        left['amount']=str(Decimal(first['amount'])/10000)
    elif kind in ('magnitude','delete_false'):
        change=abs(Decimal(left['change']))+Decimal('.4')
        left['change']=str(-change if '下降' in text[:a] else change)
        text=replace_slice(text,[a,b],format(change,'f'))
    elif kind=='year':
        text=text.replace(f'{year}年',f'{year-1}年')
        year-=1
    elif kind=='period':
        period='month' if period=='total' else 'total'
        text=replace_slice(text,r['ranges']['time'],f'{month}月份' if period=='month' else f'1—{month}月份')
    elif kind=='entity':
        # Preserve names and grammar, exchange only the two reported values and their directions.
        name=tables.NAMES[left['metric']]
        n2=tables.NAMES[right['metric']]
        if name=='商品零售额' and name not in text:
            name='商品零售'
        start=text.index(name)+len(name)
        stop=text.index(n2)+len(n2)
        end=text.index('。' if section==0 else '；',start)
        a1,a2=text[start:end],text[stop:-1]
        extra=next((prefix for prefix in ('同比','比上年') if prefix in a1),'')
        text=(text[:start]+a2.replace('，','，'+extra,1)+text[end:stop]+a1.replace(extra,'')+'。')
        left,right=dict(second,metric=first['metric']),dict(first,metric=second['metric'])
    else:
        need(kind in ('original','delete_true','wrong_year'),'Unknown experiment')
    head=f'统计年度{year}年，增减均按同比。'
    return head+text,dict(year=year,period=period,fields=[left,right])


def record_text(page,section,idx,remove=None):
    y,m=page['year'],page['month']
    rows=[]
    structured=[]
    for which,when in [('month',f'{m}月当月'),('total',f'1至{m}月累计')]:
        for v in page['groups'][which][section*2:section*2+2]:
            if remove==(which,v['metric']):
                continue
            structured.append((y,which,v))
            label=tables.NAMES[v['metric']]
            rows.append(f"{y}年{when} | {label} | {v['amount']} | {v['change']}")
    ordered=sorted(rows,key=lambda s:key('order within period',idx,s))
    return '公布值（以表中精度为准）\n报告期 | 指标 | 金额（亿元） | 同比变化（%）\n'+'\n'.join(ordered),structured


def expected(expect,rows):
    state=[]
    for v in expect['fields']:
        match=[a for y,t,a in rows if y==expect['year'] and t==expect['period'] and a['metric']==v['metric']]
        need(len(match)<=1,'Ambiguous numeric truth')
        if not match:
            state.append('U')
        else:
            agree=all(Decimal(match[0][k])==Decimal(v[k]) for k in ('amount','change'))
            state.append('S' if agree else 'R')
    return 'R' if 'R' in state else 'U' if 'U' in state else 'S'


def build_example(release,past,r):
    need(past['year']+1==release['year'] and past['month']==release['month'],'Period mismatch')
    seed=ident('numeric release',release['year'],release['month'],r['section'],r['period'])
    sections={}
    path=[]
    for kind in KINDS:
        q,exp=updated(r,release,kind)
        segments=[]
        rows=[]
        for pg in [release,past]:
            if kind=='wrong_year' and pg is release:
                continue
            cut=(r['period'],r['values'][0]['metric']) if kind in ('delete_true','delete_false') and pg is release else None
            fragment,source=record_text(pg,r['section'],seed,cut)
            segments.append((key(seed,pg['year']),fragment))
            rows.extend(source)
        blob=packet(q,[s for _,s in sorted(segments)])
        verdict=expected(exp,rows)
        sections[kind]=blob
        path.append(dict(kind=kind,truth=verdict,packet=blob['id']))
    return seed,sections,path


def build(make):
    data,proof=tables.load()
    panels=[]
    cases=[]
    for file,page in data.items():
        y,m=page['year'],page['month']
        if y==2024:
            continue
        prior=data[f'{y-1}-{m}']
        for r in page['claims']:
            if not all(r['checked']):
                continue
            uid,views,labels=build_example(page,prior,r)
            panels.append((uid,views))
            cases.append(dict(id=uid,file=file,section=r['section'],period=r['period'],answers=labels))
    need(len(keyed(cases))==len(panels)>0,'Duplicate cases')
    out=save(AREA/'labels.json',cases,make)
    with workspace():
        p=write_panel(STAGE,panels,dict(source=proof),['repair_study/numeric.py','repair_study/tables.py'],make)
    return stamp(AREA/'plan.json',dict(code=code('numeric.py','tables.py'),cases=out,
               design=sha(tables.DESIGN),pack=p,prior=proof),make)


def references():
    plan,proof=locked(AREA/'plan.json')
    need(plan['cases']==sha(AREA/'labels.json') and plan['design']==sha(tables.DESIGN)
         and plan['pack']==sha(RUN/'inputs'/STAGE/'plan.json'),'Numeric drift')
    return read(AREA/'labels.json'),proof


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    print(build(cli.parse_args().mode=='create'))
