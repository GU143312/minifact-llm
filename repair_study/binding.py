"""An explicit table reader with no row IDs, truth, mutation names or raw source files."""
from decimal import Decimal
import re
import unicodedata
from argparse import ArgumentParser
from record_study import inputs
from .routing import workspace
from .shared import RUN,code,keyed,locked,need,read,save,sha,stamp

VALUED=RUN/'statistics'/'binding'
FACTORS={'元':Decimal('1e-8'),'万元':Decimal('.0001'),'亿元':Decimal(1),'万亿元':Decimal(10000)}
DATE=re.compile(r'(?P<year>\d{4})年(?P<cum>1至)?(?P<month>\d{1,2})月(?P<mode>当月|累计)')
OPEN=re.compile(r'统计年度(\d{4})年,增减均按同比。')
PERIOD=re.compile(r'(?:(1[—–至-])?(\d{1,2})月份?|(\d{4})年|(上半年))[,]?')
LIMIT=re.compile(r'(?:(?:其中|分别),?)?'
         r'(除汽车以外的消费品零售额|城镇消费品零售额|乡村消费品零售额|社会消费品零售总额|商品零售额?|餐饮收入)'
         r'(\d+(?:\.\d+)?)(万亿元|亿元|万元|元),(?:同比|比上年)?(增长|下降)(\d+(?:\.\d+)?)%')


def norm(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))


def subject(label):
    return '商品零售额' if label=='商品零售' else label


def parse(text):
    t=norm(text)
    header=OPEN.match(t)
    if not header:
        return []
    y=int(header[1])
    when=PERIOD.match(t,header.end())
    if not when:
        return []
    if when[3] and int(when[3])!=y:
        return []
    m=int(when[2] or (12 if when[3] else 6))
    if not 1<=m<=12:
        return []
    cumulative=bool(when[1] or when[3] or when[4])
    facts=[]
    for line in re.split('[。;]',t[when.end():].removesuffix('。')):
        h=LIMIT.fullmatch(line)
        if not h:
            return []
        name,amount,unit,direction,pct=h.groups()
        idx=(y,m,cumulative,subject(name))
        facts.append((idx,Decimal(amount)*FACTORS[unit],Decimal(pct)*(-1 if direction=='下降' else 1)))
    if len(facts)!=len({t[0] for t in facts}):
        return []
    return facts


def decode(context):
    data={}
    for block,paragraph in enumerate(context):
        lines=paragraph.splitlines()
        if len(lines)<3 or norm(lines[1])!='报告期|指标|金额(亿元)|同比变化(%)':
            continue
        for position,line in enumerate(lines[2:],2):
            v=norm(line).split('|')
            if len(v)!=4:
                continue
            when,name,amount,rate=v
            a=DATE.fullmatch(when)
            if a is None or bool(a[2])!=(a[4]=='累计') or not 1<=int(a[3])<=12:
                continue
            if not re.fullmatch(r'\d+(\.\d+)?',amount) or not re.fullmatch(r'[+-]?\d+(\.\d+)?',rate):
                continue
            key=int(a[1]),int(a[3]),bool(a[2]),subject(name)
            data.setdefault(key,[]).append((Decimal(amount),Decimal(rate),block,position))
    return data


def check(text,context):
    fields=parse(text)
    if not fields:
        return dict(verdict='U',items=[],parsed=False)
    data=decode(context)
    rows=[]
    for key,x,y in fields:
        candidates=data.get(key,[])
        if len({r[:2] for r in candidates})!=1:
            rows.append(dict(state='U',gap='disagree' if candidates else 'missing'))
        else:
            a,b,i,j=candidates[0]
            rows.append(dict(state='S' if x==a and y==b else 'R',amount=x==a,growth=y==b,block=i,line=j))
    states={r['state'] for r in rows}
    label='R' if 'R' in states else 'U' if 'U' in states else 'S'
    return dict(verdict=label,items=rows,parsed=True)


def run(make):
    with workspace():
        rows,p=inputs.panel('numeric')
    entries=[dict(id=r['id'],**check(r['text'],r['passages'])) for r in rows]
    need(len(keyed(entries))==len(rows),'Lost observation')
    return stamp(VALUED/'plan.json',dict(code=code('binding.py','routing.py'),
            inputs=p,n=len(entries),decisions=save(VALUED/'results.json',entries,make)),make)


def load():
    spec,d=locked(VALUED/'plan.json')
    need(spec['decisions']==sha(VALUED/'results.json') and
         spec['inputs']==sha(RUN/'inputs/numeric/plan.json'),'Numeric interpretation changed')
    return keyed(read(VALUED/'results.json')),d


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(run(p.parse_args().action=='create'))
