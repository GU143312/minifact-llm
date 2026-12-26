"""Complete the risk and native-U readings, without changing the main study."""
from argparse import ArgumentParser
from collections import Counter
from record_study import metrics as m
from record_study.census import locator
from . import reserve,census,ledger,predict,views,sample,material,support
from .census import label
from .outcome import X,Y,JA,D
from .shared import OUT,GROUPS,code,need,save,sha,stamp,locked,keyed,read

FILES=('reserve_stats.py','reserve.py','census.py','ledger.py','support.py','outcome.py',
       'predict.py','views.py','material.py','sample.py','record_study/census.py','record_study/metrics.py')
ORDER=('original','supplement','full')
COMPARE=((X,Y),(JA,Y),(D,'joint.D'))
SOURCES={X:'A',Y:'J',JA:'A',D:'A','joint.D':'J'}


def shift(rows,left,right):
    return support.cross(rows,lambda r:m.decision(r,left),lambda r:m.decision(r,right))


def evidence(rows):
    a=support.cross(rows,lambda r:label(r,'A'),lambda r:label(r,'J'))
    return dict(n=len(rows),movement=a,tags={s:support.by_category(rows,s) for s in 'AJ'},
                kept=sum(a.get(i+j,0) for i in 'SR' for j in 'SR'),
                gained=sum(a.get('U'+i,0) for i in 'SR'),lost=sum(a.get(i+'U',0) for i in 'SR'),
                unclear=a.get('UU',0))


def risk(rows):
    need(all(r['part']=='risk' and r['truth']=='R' for r in rows),'Extra refutations only')
    obs={s:census.scenario(rows,s) for s in 'AJ'}
    def breakdown(group,k):
        tab=shift(group,k,Y)
        out={}
        for metric,bad in [('strict','S'),('missed','SUI')]:
            def both(a,b):
                return sum(v for (i,j),v in tab.items() if (i in bad)==a and (j in bad)==b)
            out[metric]=dict(added=both(False,True),removed=both(True,False),
                              retained=both(True,True),neither=both(False,False))
        return dict(n=len(group),moves=tab,**out)
    def changes(k):
        part={x+y:breakdown([r for r in rows if label(r,'A')==x and label(r,'J')==y],k)
              for x in 'SRU' for y in 'SRU'}
        total=breakdown(rows,k)
        cells=census.paired(rows,k)['R']['cells']
        need(sum(t['n'] for t in part.values())==len(rows) and all(
            sum(b[metric][key] for b in part.values())==v for metric in ('strict','missed')
            for key,v in total[metric].items()),'Risk diff')
        return dict(total=total,by_read=part,against=cells)
    return dict(**evidence(rows),scenarios=obs,changes={k:changes(k) for k in (X,JA)})


def unknown(rows):
    need(all(r['part']=='unknown' and r['truth']=='U' for r in rows),'Expected native U')
    results={}
    for k,s in SOURCES.items():
        tab=support.cross(rows,lambda r:label(r,s),lambda r:m.decision(r,k))
        totals=Counter(m.decision(r,k) for r in rows)
        results[k]=dict(table=tab,all=dict(totals),
             supported_direction=sum(tab.get(i+i,0) for i in 'SR'),
             contrary_direction=tab.get('RS',0)+tab.get('SR',0),
             direction_when_unclear=tab.get('US',0)+tab.get('UR',0),
             unclear_kept=tab.get('UU',0))
        need(sum(results[k][a] for a in ('supported_direction','contrary_direction','direction_when_unclear'))
             ==totals['S']+totals['R'],'Direction accounting')
    changes={}
    for a,b in COMPARE:
        tab=shift(rows,a,b)
        changes[a]=dict(to=b,moves=tab,
                   to_direction=tab.get('US',0)+tab.get('UR',0),
                   to_unknown=tab.get('SU',0)+tab.get('RU',0))
    return dict(**evidence(rows),predictions=results,changes=changes)


def repeats(main,controls):
    base=keyed(main)
    seen=keyed(controls)
    need(len(base)==240 and len(seen)==64 and seen.keys()<=base.keys(),'Wrong repeat population')
    out={}
    for step in reserve.STEPS:
        out[step]={}
        for s in 'AJ':
            ids=[i for i,v in seen.items() if v['note']['round']==step and v['note']['side']==s]
            m.pair_order([base[i] for i in ids])
            need(len(ids)==16,'Expected eight repeated main pairs')
            def table(tag):
                return support.cross(ids,lambda i:label(base[i],s,tag),lambda i:seen[i]['note'][tag])
            tab=table('answer')
            out[step][s]=dict(n=len(ids),direction=tab,category=table('tag'),
                               same=sum(v for (a,b),v in tab.items() if a==b))
    return out


def summarize(rows,extra,controls,main):
    observed=keyed(extra)
    base=[r for r in rows if r['part']!='balanced']
    need(len(base)==320 and len(extra)==280 and observed.keys()=={r['id'] for r in base if r['read'] is None},
         'Duplicate or omitted holdout reading')
    output={}
    for title,size,method in [('risk',200,risk),('unknown',120,unknown)]:
        subset=m.subset(base,title)
        old=[r for r in subset if r['read'] is not None]
        new=[dict(r,read=observed[r['id']]['read']) for r in subset if r['read'] is None]
        need(len(old)==20 and len(subset)==size and
             all(set(r['read'])==set('AJ') and all(label(r,s,'side')==s for s in 'AJ') and
                 {label(r,s,'round') for s in 'AJ'}==set(reserve.STEPS) for r in new),'Design mismatch')
        need(2*sum(label(r,'A','round')=='left' for r in new)==len(new),'Order balance')
        output[title]=dict(zip(ORDER,map(method,(old,new,old+new)),strict=True))
    obs=[v for t in extra for v in t['read'].values()]+[r['note'] for r in controls]
    return dict(additional=extra,controls=controls,repeat=repeats(main,controls),
                 observations=dict(n=len(obs),citations=sum(v['quotes'] for v in obs),
                                   masked=sum(v['masked'] for v in obs)),**output)


def extend(name,rows,main,notes):
    original,signature=sample.get(name,True)
    targets=keyed(original)
    joined=keyed(rows)
    lookup=locator(targets)
    extra=[]
    controls=[]
    packets={s:views.select(name,s)[0] for s in 'AJ'}
    identity,source=material.rows(name)
    for uid,(j,pair) in lookup.items():
        r=joined[j]
        need((r['pair'],r['truth'],r['part'])==(pair,targets[uid]['truth'],targets[uid]['part']),
             'Reserve join mismatch')
        if uid not in notes:
            continue
        need(r['read'] is None,'Repeated the initial sample')
        note=ledger.notes(uid,notes[uid],packets,identity[uid],name)
        if pair:
            need(set(note)=={'repeat'},'Inserted main data')
            controls.append(dict(id=j,note=note['repeat']))
        else:
            extra.append(dict(id=j,read=note))
    _,added=census.merge(rows,main['additional'])
    return summarize(rows,extra,controls,added),dict(sample=signature,source=source)


def run(make):
    barrier=predict.barrier()
    tables,signature=ledger.tables()
    primary,link=census.tables()
    notes,proof=reserve.notes()
    result={}
    inputs={}
    for n in GROUPS:
        result[n],inputs[n]=extend(n,tables[n],primary[n],notes)
    output=save(OUT/'reserve.json',result,make)
    return stamp(ledger.HERE/'reserve.json',dict(code=code(*FILES),seal=barrier,parent=signature,
             census=link,readings=proof,sources=inputs,rules=sha(reserve.RULES),output=output),make)


def tables():
    data,signature=locked(ledger.HERE/'reserve.json')
    path=OUT/'reserve.json'
    need(sha(path)==data['output'] and data['rules']==sha(reserve.RULES),'Changed reserve audit')
    return read(path),signature


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
