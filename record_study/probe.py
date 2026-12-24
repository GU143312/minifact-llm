"""Negative controls computed after sealing baselines. No prediction can replace X."""
from collections import Counter,defaultdict
from argparse import ArgumentParser
import numpy as np
from .core import RUN,OUT,code,keyed,need,save,stamp,read,sha
from .cohort import get
from .shortcut import forecasts,KEYS
from .decision import HELD,blind,chosen
from .census import locator
from .supplement import combine
from .metrics import SEED,TRIALS


def score(rows):
    """Preserve pairs when calculating uncertainty, including a tie in the ordering."""
    n=len(rows)//2
    grouped=defaultdict(dict)
    for r in rows:
        d=grouped[r['pair']]
        need(r['truth'] in ('S','R') and r['truth'] not in d,'Invalid pair')
        d[r['truth']]=r
    keys=list(rows[0]['directions'])
    need(len(grouped)==n and all(len(t)==2 for t in grouped.values()),'Missing member')
    weights=np.random.default_rng(SEED).integers(0,n,(TRIALS,n),dtype=np.int32)
    def interval(values):
        sample=values[weights].sum(axis=1)/(2*n)
        return np.round(np.quantile(sample,[.025,.975],method='linear'),8).tolist()
    out={}
    for k in keys:
        def dx(r):
            return r['directions'][k]
        good=np.array([sum(dx(r)==r['truth'] for r in grouped[p].values()) for p in sorted(grouped)])
        tp=sum(dx(r)=='S' and r['truth']=='S' for r in rows)
        tn=sum(dx(r)=='R' and r['truth']=='R' for r in rows)
        need(tp+tn==int(good.sum()),'Direction drift')
        signs=Counter('higher' if r['S']['values'][k]>r['R']['values'][k]
             else 'lower' if r['S']['values'][k]<r['R']['values'][k] else 'equal' for r in grouped.values())
        answer=Counter((dx(r)==r['truth'],r['x']==r['truth']) for r in rows)
        out[k]=dict(n=len(rows),correct=tp+tn,strict=n-tn,fp=n-tp,bands=interval(good),
            order={t:signs[t] for t in ('higher','equal','lower')},
            x_lost=answer[True,False],x_gained=answer[False,True],
            both_wrong=sum(dx(r)==r['x']!=r['truth'] for r in rows))
        need(len(rows)==out[k]['correct']+out[k]['strict']+out[k]['fp'],'Need forced answers')
    return out


def rows(name,scores):
    if name=='cal':
        u,p=blind(name)
        w,t=get(name,True)
        refs=keyed(w)
        docs=None
        deps=dict(model=p,reference=t)
    else:
        u,refs,docs,deps=combine(name)
    need(u.keys()==refs.keys()==scores.keys(),'Lost rows in diagnostic')
    cfg,_=chosen()
    order=locator(refs)
    def raw(row):
        return row['scores'][cfg['model']][0]
    if docs:
        given_by={}
        for i,z in docs.items():
            donor=z['donor']
            need(donor!=i and donor not in given_by and
                 z['materials']['wrong']==docs[donor]['materials']['aligned'],'Not a permutation')
            given_by[donor]=i
        need(set(given_by)==set(docs),'Missing donors')
    out=[]
    for i,r in refs.items():
        if r['part']!='balanced':
            continue
        number,pair=order[i]
        v={k:scores[i][k] for k in KEYS}
        v['proper']=raw(u[i]['aligned'])
        if docs:
            v['recipient']=raw(u[i]['wrong'])
            v['donor']=raw(u[given_by[i]]['wrong'])
        directions={k:('S' if val>=(0. if k in KEYS else cfg['t']) else 'R') for k,val in v.items()}
        out.append(dict(id=number,pair=pair,truth=r['truth'],values=v,directions=directions,
                        x=u[i]['aligned']['verdict']['X']))
    return sorted(out,key=lambda r:r['id']),deps


def study(n,items):
    tab=keyed(read(OUT/(n+'.json')))
    subsets={}
    for r in items:
        q=tab[r['id']]
        need(q['truth']==r['truth'] and q['pair']==r['pair'] and q['part']=='balanced'
             and r['x']==q['pred']['aligned']['X'],'Table crosswalk mismatch')
    for tag in ('ruling','train_overlap','short','near_copy'):
        for val in (0,1):
            block=[r for r in items if tab[r['id']]['flags'][tag]==val]
            subsets[tag+str(val)]={k:dict(n=len(block),s=sum(r['truth']=='S' for r in block),
                   correct=sum(r['directions'][k]==r['truth'] for r in block)) for k in items[0]['directions']}
    hand=keyed(read(OUT/'evidence.json')[n]['rows'])
    second={}
    for name in ('decisive','insufficient','contrary'):
        selected=[]
        for r in items:
            if r['id'] not in hand:
                continue
            a=hand[r['id']]['views']['aligned']['evidence']
            which=('decisive' if a==r['truth'] else 'insufficient' if a=='U' else 'contrary')
            if which==name:
                selected.append(r)
        second[name]=dict(n=len(selected),s=sum(r['truth']=='S' for r in selected),
             x=sum(r['x']==r['truth'] for r in selected),by={m:sum(r['directions'][m]==r['truth']
                  for r in selected) for m in items[0]['directions']})
    need(sum(x['n'] for x in second.values())==48,'Incomplete manual check')
    return dict(fragments=subsets,reading=second)


def export(create):
    predictions,sizes,lock=forecasts()
    public={}
    upstream={}
    for n in ('cal',*HELD):
        data,proof=rows(n,predictions[n])
        item=dict(statistics=score(data))
        if n in HELD:
            item.update(study(n,data))
            item['rows']=data
            proof=dict(panel=proof,table=sha(OUT/(n+'.json')),reading=sha(OUT/'evidence.json'))
        public[n]=item
        upstream[n]=proof
    s=save(OUT/'probe.json',dict(dimensions=sizes,groups=public),create)
    return stamp(RUN/'exports'/'probe.json',dict(code=code('probe.py','shortcut.py','decision.py','metrics.py','census.py'),
                 upstream=upstream,locked=lock,export=s),create)


if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('task',choices=('create','verify'))
    print(export(ap.parse_args().task=='create'))
