"""Counterbalance two values between a target row and an explicit distractor.

These records are intentionally simulated, private and separate from the news
and original NBS materials. No source table or prior sample is modified.
"""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
from record_study import inputs
from . import tables,numeric
from .routing import workspace
from .shared import OUT,RUN,code,need,save,stamp,sha,locked,keyed,read

ROOT=RUN/'switches'
PROTOCOL=OUT/'SWAP_PLAN.md'
NAME='swap'
JOINT='probe_swap'
AXES=('year','period','entity')
KEYS=('first_original','first_changed','second_original','second_changed')
FILES=('swap.py','numeric.py','tables.py','routing.py','record_study/inputs.py')


def question(r,page):
    """Cut at the independently located percent sign. Keep the same first amount."""
    i,j=r['ranges']['g1']
    phrase=r['quote']
    value=Decimal(r['values'][0]['change'])
    changed=abs(value)+Decimal('.4')
    if phrase[i-2:i]=='下降':
        changed=-changed
    need(phrase[i-2:i] in ('增长','下降') and phrase[j]=='%' and
         Decimal(phrase[i:j])==abs(value) and abs(value-changed)==Decimal('.4'),'Misplaced value')
    header=f"统计年度{page['year']}年，增减均按同比。"
    a=header+phrase[:j+1]+'。'
    b=header+phrase[:i]+format(abs(changed),'f')+'%。'
    need(a!=b and all(numeric.updated(r,page,k)[0].startswith(t[:-1])
                      for t,k in [(a,'original'),(b,'magnitude')]),'Changed claim')
    values=[format(z,'.1f') for z in (value,changed)]
    need([Decimal(x) for x in values]==[value,changed],'Rounding not permitted')
    return (a,b),values


def rowkey(y,m,period,metric):
    need(period in ('total','month'),'Unknown period')
    label=('1至'+str(m)+'月累计') if period=='total' else (str(m)+'月当月')
    return f"{y}年{label} | {tables.NAMES[metric]} | "


def positions(source,y,m,clause):
    p=clause['period']
    q='total' if p=='month' else 'month'
    a,b=(e['metric'] for e in clause['values'])
    targets=dict(anchor=rowkey(y,m,p,a),year=rowkey(y-1,m,p,a),
                 period=rowkey(y,m,q,a),entity=rowkey(y,m,p,b))
    sides=[s.splitlines() for s in source]
    need(len(sides)==2 and all(len(f)==6 for f in sides),'Missing rows')
    where={}
    for k,prefix in targets.items():
        hit=[(i,j) for i,f in enumerate(sides) for j,row in enumerate(f) if row.startswith(prefix)]
        need(len(hit)==1,'Misplaced row')
        where[k]=hit[0]
    i,j=where['anchor']
    amount,rate=sides[i][j].split(' | ')[2:]
    expected=clause['values'][0]
    need(len(set(where.values()))==4 and int(amount)==expected['amount'] and
         Decimal(rate)==Decimal(expected['change']),'Reference row mismatch')
    return where


def exchange(lines,main,other,vals):
    need(len(vals)==2 and vals[0]!=vals[1] and main!=other,'Not an exchange')
    def render(pair):
        blocks=[s.splitlines() for s in lines]
        for f in blocks:
            f[0]='模拟资料（只以所给表格为准）'
        for (doc,num),v in zip([main,other],pair,strict=True):
            need(0<=doc<len(blocks) and 2<=num<len(blocks[doc]),'Cannot change header')
            target=blocks[doc][num].rsplit(' | ',1)
            need(len(target)==2,'Malformed record')
            blocks[doc][num]=target[0]+' | '+v
        return ['\n'.join(f) for f in blocks]
    x,y=render(vals),render(vals[::-1])
    diff={(i,j) for i,(a,b) in enumerate(zip(x,y,strict=True))
          for j,(c,d) in enumerate(zip(a.splitlines(),b.splitlines(),strict=True)) if c!=d}
    need(diff=={main,other} and Counter(''.join(x))==Counter(''.join(y)),'Spurious change')
    return x,y


def arm(claims,docs,where,k,values):
    version=exchange(docs,where['anchor'],where[k],values)
    combinations=[inputs.packet(s,list(d)) for d in version for s in claims]
    need(len(keyed(combinations))==4,'Missing contrast')
    return dict(zip(KEYS,combinations,strict=True)),where['anchor']<where[k]


def construct(make):
    pages,ref=tables.load()
    index=[]
    details=[]
    for release,page in pages.items():
        y,m=page['year'],page['month']
        if y==2024:
            continue
        for clause in page['claims']:
            if not all(clause['checked']):
                continue
            past=pages[f'{y-1}-{m}']
            uid,original,_=numeric.build_example(page,past,clause)
            docs=original['original']['passages']
            need(original['magnitude']['passages']==docs,'Evidence not held fixed')
            qs,vals=question(clause,page)
            coords=positions(docs,y,m,clause)
            meta={}
            cases={}
            for axis in AXES:
                cells,before=arm(qs,docs,coords,axis,vals)
                cases.update({axis+'_'+k:v for k,v in cells.items()})
                meta[axis]=dict(before=before,packets=[v['id'] for v in cells.values()])
            details.append(dict(id=uid,release=release,period=clause['period'],section=clause['section'],axes=meta))
            index.append((uid,cases))
    need(len(keyed(details))==114 and Counter(Counter(x['release'] for x in details).values())=={6:19},
         'Incomplete monthly panels')
    matrix=save(ROOT/'matrix.json',details,make)
    with workspace():
        inputs_ref=inputs.write_panel(NAME,index,dict(source=ref,contract=sha(PROTOCOL)),
                                     ['repair_study/swap.py','repair_study/numeric.py'],make)
        distinct=len(inputs.panel(NAME)[0])
    return stamp(ROOT/'plan.json',dict(code=code(*FILES),rules=sha(PROTOCOL),records=ref,
         panel=inputs_ref,matrix=matrix,n=len(details),conditions=len(details)*12,packets=distinct),make)


def read_plan():
    config,sig=locked(ROOT/'plan.json')
    need(config['rules']==sha(PROTOCOL) and sha(ROOT/'matrix.json')==config['matrix'] and
         sha(RUN/'inputs'/NAME/'plan.json')==config['panel'],'Changed simulated data')
    return read(ROOT/'matrix.json'),sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(construct(p.parse_args().mode=='create'))
