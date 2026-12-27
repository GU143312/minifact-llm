"""Two paths from one official HTML page: published rows and independent running text."""
from argparse import ArgumentParser
from decimal import Decimal
import re
from . import official,packages
from .shared import RUN,OUT,need,code,save,sha,stamp,read,locked

AREA=RUN/'statistics'
DESIGN=OUT/'NUMERIC_PLAN.md'
CODES=('total','excluding','urban','rural','goods','catering')
LABELS=('社会消费品零售总额','除汽车以外的消费品零售额','城镇消费品零售额','乡村消费品零售额','商品零售额','餐饮收入')
NAMES=dict(zip(CODES,LABELS,strict=True))
TITLE='社会消费品零售总额主要数据'
UNIT='绝对量（亿元）'
PARA=re.compile(r'(?P<time>1[—-]\d{1,2}月份|\d{1,2}月份|上半年|\d{4}年)，?'
                r'(?P<name>社会消费品零售总额|城镇消费品零售额|商品零售额?)'
                r'(?P<first>\d+)亿元，(?:同比|比上年)?(?P<d1>增长|下降)(?P<g1>\d+(?:\.\d+)?)%'
                r'(?P<change>，增速比上月加快[\d.]+个百分点)?(?:。其中，|；)'
                r'(?P<name2>除汽车以外的消费品零售额|乡村消费品零售额|餐饮收入)'
                r'(?P<second>\d+)亿元，(?:同比|比上年)?(?P<d2>增长|下降)(?P<g2>\d+(?:\.\d+)?)%。')


def compact(s):
    return re.sub(r'\s+','',s)


def parse_table(table,m):
    need(table[0]==['指标',f'{m}月',f'1—{m}月'] and
         table[1][:3]==[UNIT,'同比增长（%）',UNIT] and
         table[1][3] in ('同比增长（%）','比上年增长（%）'),'Unexpected column headers')
    groups={name:[] for name in ('month','total')}
    for j,name in enumerate(LABELS):
        field=name if j not in (2,3) else name[:2]
        matches=[(k,v) for k,v in enumerate(table) if v[0].removeprefix('其中：')==field or
                 (field=='商品零售额' and v[0]=='商品零售')]
        need(len(matches)==1,'Ambiguous column '+name)
        line,row=matches[0]
        need(len(row)==5 and all(re.fullmatch(r'-?\d+(?:\.\d+)?',s) for s in row[1:]),'Non-numeric row')
        for offset,scope in ((1,'month'),(3,'total')):
            groups[scope].append(dict(metric=CODES[j],amount=int(row[offset]),change=row[offset+1],
                                    row=line,amount_cell=offset,change_cell=offset+1))
    return groups


def read_source(k):
    from bs4 import BeautifulSoup
    f=BeautifulSoup(official.page(k).read_text('utf-8-sig'),'html.parser')
    y,m=map(int,k.split('-'))
    # Ignore matching ornamental/parent tables; retain only the smallest matching one.
    matches=[t for t in f.find_all('table') if '餐饮收入' in t.get_text() and '绝对量' in t.get_text()]
    need(matches,'No source table')
    box=min(matches,key=lambda t:len(t.get_text()))
    table=[[compact(c.get_text()) for c in r.find_all(('td','th'))] for r in box.find_all('tr')]
    values=parse_table(table,m)
    for t in f.find_all('table'):
        t.decompose()
    blob=compact(f.get_text(' ',strip=True))
    bound=blob.find(f'{y}年{m}月份'+TITLE)
    need(bound>=0,'Period header missing')
    return blob[:bound],values


def read_claims(body,y,m):
    selected={}
    aliases={'商品零售':'商品零售额'}
    for hit in PARA.finditer(body):
        when=hit['time']
        if when==f'{m}月份':
            mode='month'
        elif when==f'1—{m}月份' or (m==6 and when=='上半年') or (m==12 and when==f'{y}年'):
            mode='total'
        else:
            raise ValueError('Ambiguous reporting period')
        j=LABELS.index(aliases.get(hit['name'],hit['name']))
        need(j%2==0 and hit['name2']==LABELS[j+1],'Unexpected pair of metrics')
        group=f'{mode}_{j//2}'
        if group in selected:
            need(hit[0]==selected[group]['raw'],'Competing reports')
            continue
        text=hit[0].replace(hit['change'] or '','')
        values=[]
        for idx,label in enumerate(('first','second'),1):
            sign='-' if hit[f'd{idx}']=='下降' else ''
            values.append(dict(amount=int(hit[label]),change=sign+hit[f'g{idx}'],metric=CODES[j+idx-1]))
        starts={s:[z-hit.start() for z in hit.span(s)] for s in ('time','first','g1','second','g2')}
        selected[group]=dict(period=mode,section=j//2,start=hit.start(),end=hit.end(),
                             raw=hit[0],quote=text,ranges=starts,values=values)
    return [selected[g] for g in sorted(selected)]


def same(a,b):
    need(a['metric']==b['metric'],'Different subjects')
    return [a['amount']==b['amount'],Decimal(a['change'])==Decimal(b['change'])]


def parse(k):
    y,m=map(int,k.split('-'))
    body,values=read_source(k)
    statements=read_claims(body,y,m)
    for r in statements:
        need(body[r['start']:r['end']]==r['raw'],'Bad report coordinates')
        j=r['section']*2
        r['checked']=[v for a,b in zip(r['values'],values[r['period']][j:j+2],strict=True) for v in same(a,b)]
    return dict(year=y,month=m,body=body,groups=values,claims=statements)


def build(make):
    versions=packages.add()
    origin=official.check('verify')
    records={k:parse(k) for k in read(official.URLS)}
    overview={}
    for y in range(2024,2027):
        part=[p for p in records.values() if p['year']==y]
        claims=[r for p in part for r in p['claims']]
        overview[y]=dict(pages=len(part),expected=len(part)*6,found=len(claims),
             matched=sum(all(q['checked']) for q in claims),cells=sum(sum(q['checked']) for q in claims))
    print(overview,flush=True)
    data=save(AREA/'rows.json',records,make)
    public=save(OUT/'tables.json',overview,make)
    return stamp(AREA/'plan.json',dict(code=code('tables.py','official.py','packages.py'),
        packages=versions,parent=origin,design=sha(DESIGN),all=data,counts=public),make)


def load():
    v,s=locked(AREA/'plan.json')
    need(v['all']==sha(AREA/'rows.json') and v['counts']==sha(OUT/'tables.json')
         and v['design']==sha(DESIGN),'Wrong table data')
    return read(AREA/'rows.json'),s


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(build(p.parse_args().mode=='create'))
