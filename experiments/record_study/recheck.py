"""Audit additional *existing* material conditions. The analyst never sees outputs here."""
from argparse import ArgumentParser
from .whole import data as earlier, reviewed as fixed, ORDER, entry
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .audit import DIR,sealed_rows,rows
from .decision import evaluated
from .supplement import windows
from .hide import hide,mask_parts
from .inputs import packet

FOLDER=RUN/'recheck'
FILES=['recheck.py','whole.py','hide.py','supplement.py','audit.py','inputs.py']


def repeat(ref,initial):
    fresh={i:r for i,r in ref.items() if i not in initial}
    groups={r['pair'] for r in fresh.values() if r['part']=='balanced'}
    use=set(sorted(groups,key=lambda t:key('duplicate aligned',t))[:24])
    picked={i for i,r in fresh.items() if r['pair'] in use}
    for part in ('risk','unknown'):
        eligible=[i for i,r in fresh.items() if r['part']==part]
        picked.update(sorted(eligible,key=lambda t:key('duplicate controls',t))[:12])
    need(len(picked)==72 and picked.isdisjoint(initial),'Unexpected repeat cases')
    return picked


def prepare(create):
    previous,sig=fixed()
    routes,_=earlier('route')
    used,first=sealed_rows(DIR,'map.json','route')
    tasks={}
    records=[]
    inputs={}
    for name in ORDER:
        old={v['raw']:v for v in routes.values() if v['split']==name}
        docs,s=windows(name)
        _,ref,p=evaluated(name)
        inputs[name]=dict(material=s,both=p)
        need(docs.keys()==ref.keys()==old.keys(),'Missing inputs')
        selected=repeat(ref,{r['raw'] for r in used.values() if r['split']==name})
        for i,r in docs.items():
            src=old[i]
            q=r['text']
            need(hide(q)==q and src['id'] in previous,'Unexpected input')
            main=ref[i]['part']=='balanced'
            entry0=dict(id=i,split=name,original=src['id'],main=main,trigger=r['trigger'],variants={})
            for v in ('expanded','given','aligned'):
                if v=='aligned' and i not in selected:
                    continue
                if not main and (v=='given' or v=='expanded' and not r['trigger']):
                    continue
                parts=[z['text'] for z in r['materials'][v]]
                visible=mask_parts(parts)
                sig0=packet(q,parts)['id']
                same=sig0==src['packet']
                if same and v!='aligned':
                    review=None
                else:
                    review=packet(q,visible)['id']
                    task=dict(text=q,passages=visible)
                    need(tasks.setdefault(review,task)==task,'Visibility mismatch')
                entry0['variants'][v]=dict(same=same,review=review,masked=visible!=parts,packet=sig0)
            records.append(entry0)
    need(len(records)==1440 and len(keyed(records))==1440,'Invalid sample')
    order=sorted(tasks,key=lambda k:key('mixed additional readings',k))
    lookup={k:'J%04d'%j for j,k in enumerate(order,1)}
    shown=[dict(id=lookup[k],**tasks[k]) for k in order]
    for r in records:
        for z in r['variants'].values():
            if z['review'] is not None:
                z['review']=lookup[z['review']]
    return stamp(FOLDER/'plan.json',dict(code=code(*FILES),rules=sha(OUT/'RECHECK_PLAN.md'),
                original=sig,first=first,inputs=inputs,n=len(shown),
                blind=save(FOLDER/'blind.json',shown,create),
                route=save(FOLDER/'route.json',records,create)),create)


def data(which='blind'):
    need(which in ('blind','route'),'Invalid source')
    plan,sig=locked(FOLDER/'plan.json')
    path=FOLDER/(which+'.json')
    need(plan['rules']==sha(OUT/'RECHECK_PLAN.md') and sha(path)==plan[which],'Changed plan')
    return keyed(read(path)),sig


def display(lo,hi):
    shown,_=data()
    for k,x in shown.items():
        if lo<=int(k[1:])<=hi:
            print(k,x['text'])
            for j,t in enumerate(x['passages'],1):
                print(j,' '.join(t.split()))


def completed(complete=True):
    obs,_=data()
    notes={a:entry(obs[a],cols) for a,cols in rows(FOLDER/'notes').items()}
    need(not complete or notes.keys()==obs.keys(),'Missing observations')
    return notes


def lock(create):
    results=completed()
    sig=data()[1]
    need(fixed()[1]==locked(FOLDER/'plan.json')[0]['original'],'First reading changed')
    blob=save(FOLDER/'judgements.json',results,create)
    return stamp(FOLDER/'lock.json',dict(plan=sig,results=blob,n=len(results),
                 anchors=sum(len(r['citations']) for r in results.values()),
                 reader='same Agent after original whole reading and scores'),create)


def reviewed():
    meta,sig=locked(FOLDER/'lock.json')
    path=FOLDER/'judgements.json'
    need(sha(path)==meta['results'] and data()[1]==meta['plan'],'Additional readings changed')
    return read(path),sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('task',choices=['plan','lock'])
    p.add_argument('action',choices=['create','verify'])
    a=p.parse_args()
    print((prepare if a.task=='plan' else lock)(a.action=='create'))
