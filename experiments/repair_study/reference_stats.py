"""Compare observed passages to the preselected excerpt after both readings and Y are fixed."""
from argparse import ArgumentParser
from collections import Counter
from record_study.census import locator
from record_study.hide import hide
from record_study.metrics import decision
from . import reference,ledger,census,reserve_stats,gaps,sample,views,support
from .outcome import X,Y
from .shared import OUT,GROUPS,need,code,locked,keyed,read,save,sha,stamp

FILES=('reference_stats.py','reference.py','gaps.py','census.py','reserve_stats.py','ledger.py',
       'sample.py','views.py','support.py','record_study/census.py','record_study/metrics.py')
PARTS=(('balanced','S','positive'),('balanced','R','negative'),('risk','R','extra'),('unknown','U','unknown'))


def encode(record,excerpt,name):
    need(record['group']==name and record['shown']==hide(excerpt),'Changed excerpt')
    return dict(tag=record['category'],answer=record['verdict'],assumed=record['assume'],
                quotes=len(record['citations']),masked=record['shown']!=excerpt)


def line(r,k,field='answer'):
    return r['read'][k][field]


def describe(items):
    outcomes={}
    for method in (X,Y):
        tally=Counter(decision(r,method) for r in items)
        truth=Counter(r['truth']+decision(r,method) for r in items)
        outcomes[method]=dict(correct=truth['SS']+truth['RR'],strict=truth['RS'],
                             missed=truth['RS']+truth['RU']+truth['RI'],fp=truth['SR'],votes=tally)
    def hit(level):
        return sum(r['hits']['J'][level] for r in items)
    return dict(n=len(items),page=hit('document'),span=hit('all'),literal=sum(r['literal'] for r in items),
                decisions=outcomes)


def breakdown(rows,field):
    def fits(r,s):
        return line(r,s,field)==r['truth']
    return {name:describe([r for r in rows if fits(r,'J')==j and fits(r,'H')==h])
            for name,j,h in [('both',1,1),('only_J',1,0),('only_H',0,1),('neither',0,0)]}


def group(rows,target):
    cross=support.cross(rows,lambda r:line(r,'J'),lambda r:line(r,'H'))
    reasons={k:Counter(line(r,k,'tag') for r in rows) for k in ('J','H')}
    results=dict(n=len(rows),layout=cross,gaps=reasons,literal=sum(r['literal'] for r in rows))
    if target!='U':
        for field in ('answer','assumed'):
            z=breakdown(rows,field)
            need(sum(item['n'] for item in z.values())==len(rows),'Group not partitioned')
            results[field]=dict(cells=z,available=len(rows)-z['neither']['n'])
    return results


def audit(rows,entries):
    index=keyed(entries)
    need(index.keys()==keyed(rows).keys() and len(rows)==720,'Review coverage')
    joined=[]
    for row in rows:
        entry=index[row['id']]
        need(not row['hits']['J']['all'] or entry['literal'],'Full source coordinates but lost literal text')
        joined.append(dict(row,read=dict(row['read'],H=entry['H']),literal=entry['literal']))
    parts={}
    for part,y,name in PARTS:
        subset=[r for r in joined if r['part']==part and r['truth']==y]
        parts[name]=group(subset,y)
    bounds={}
    for k in ('answer','assumed'):
        p,n,e=[parts[g][k]['available'] for g in ('positive','negative','extra')]
        bounds[k]=dict(main=p+n,positive=p,negative=n,extra=e,short_main=max(0,170-n),short_extra=max(0,170-e))
    dup=[e for e in entries if 'repeat' in e]
    need(len(dup)==36,'Wrong retest count')
    repeat={k:support.cross(dup,lambda r:r['H'][k],lambda r:r['repeat'][k]) for k in ('tag','answer')}
    repeat['n']=len(dup)
    repeat['agree']=sum(v for (a,b),v in repeat['answer'].items() if a==b)
    n=sum(r[t]['quotes'] for r in entries for t in ('H','repeat') if t in r)
    return dict(items=entries,by=parts,repeat=repeat,ceiling=bounds,citations=n)


def run(make):
    observations,order=reference.readings()
    panels,source=ledger.tables()
    primary,main=census.tables()
    extra,additional=reserve_stats.tables()
    deps={}
    data={}
    for name in GROUPS:
        rows=gaps.join(panels[name],primary[name],extra[name])
        old,ref=sample.get(name,True)
        by=keyed(old)
        merged,sig=views.select(name,'J')
        deps[name]=dict(panel=ref,joint=sig)
        results=[]
        for uid,(j,_) in locator(by).items():
            excerpt=by[uid]['excerpt']
            notes={k:encode(v,excerpt,name) for k,v in observations[uid].items()}
            found=any(excerpt in text for text in merged[uid]['passages'])
            results.append(dict(id=j,literal=found,**notes))
        data[name]=audit(rows,results)
    out=save(OUT/'reference.json',data,make)
    return stamp(ledger.HERE/'reference.json',dict(code=code(*FILES),readings=order,materials=deps,
             study=source,main=main,extra=additional,protocol=sha(reference.RULES),output=out),make)


def tables():
    cfg,sig=locked(ledger.HERE/'reference.json')
    path=OUT/'reference.json'
    need(cfg['output']==sha(path) and cfg['protocol']==sha(reference.RULES),'Changed reference report')
    return read(path),sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
