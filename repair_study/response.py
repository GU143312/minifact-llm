"""Re-run the locked Y on omitted sentences; expose only aggregate diagnostics."""
from argparse import ArgumentParser
from collections import Counter
import numpy as np
from record_study import reader,signals
from . import (withdraw as w,features,merge,continuation,large,views,train,salience,links,
               predict,blind,ledger)
from .routing import workspace
from .shared import OUT,GROUPS,need,keyed,key,read,code,locked,save,stamp

FILES=('response.py','withdraw.py','predict.py','salience.py','features.py','train.py','ledger.py')


def original(table):
    arrays={}
    meta={}
    parents={}
    for name in GROUPS:
        x,rows,ref=features.load(name,'J',False,{'A_'+k for k in signals.TYPES})
        parents[name]=ref
        for ix,r in enumerate(rows):
            i=r['id']
            if i in table:
                need(table[i]['group']==name and i not in meta,'Wrong group')
                arrays[i]={g:z[ix] for g,z in x.items()}
                meta[i]=r['A']
    need(arrays.keys()==table.keys(),'Missing original features')
    return arrays,meta,parents


def intervened(table,with_nine):
    a,meta,sources=original(table)
    with workspace():
        vectors,rows,sig=signals.load(w.C)
    index={r['id']:i for i,r in enumerate(rows)}
    prompt,measured=merge.measure(w.J)
    tokens,lm=continuation.collect(w.J)
    refs=dict(a=sources,c=sig,raw=measured,prob=lm)
    if with_nine:
        nine,refs['large']=large.collect(w.J)
        modes=large.order()[0]
        large.match(prompt,nine,modes)
    packets=[]
    values=[]
    for field in w.FIELDS:
        cd,refs['C']=views.routing(w.C,field)
        joined,refs['J']=views.routing(w.J,field)
        need(cd.keys()==joined.keys()==table.keys(),'Missing omissions')
        for i,r in joined.items():
            z=index[cd[i]['id']]
            pid=r['id']
            qd,qs,qpred=salience.joint(r,prompt[pid],signals.DIM,reader.MODES)
            qa,_=salience.token_features(r,tokens[pid])
            context={'C_'+k:x[z] for k,x in vectors.items()}
            vals=dict(**a[i],**context,J_hidden=qd,J_lp=qs,links=links.evidence(r['text'],r['passages']),
                      tail=qa)
            extra={}
            if with_nine:
                hd,hs,nine_pred=salience.joint(r,nine[pid],4096,modes)
                vals.update(N_hidden=hd,N_lp=hs)
                extra['nine']=nine_pred
            values.append(vals)
            packets.append(dict(id=i+'-'+field,uid=i,view=field,packet=pid,raw=qpred,
                           available=meta[i]['available'] or rows[z]['available'],**extra))
    keyed(packets)
    return {g:np.asarray([v[g] for v in values],dtype='<f4') for g in values[0]},packets,refs


def seal(make):
    primary=predict.barrier()
    cfg,ref=locked(w.HERE/'sample.json')
    need(cfg['n']>0,'No interventions')
    planned=w.queue()[1]
    data=read(w.HERE/'selection.json')
    train_data,coeff,rule,big,sig=train.frozen()
    model=coeff['Y']
    take=model['weights']
    use_nine='N_lp' in take
    need(not use_nine or big,'9B required')
    x,packets,parents=intervened(data,use_nine)
    estimates=predict.scores({g:x[g] for g in take},packets,
                             {g:train_data[g] for g in take},{'Y':model},rule)
    rows=[dict(**r,**estimates[r['id']]) for r in packets]
    digest=save(w.HERE/'decision.json',rows,make)
    return stamp(w.HERE/'sealed.json',dict(code=code(*FILES),plan=planned,records=ref,
                 primary=primary,model=sig,parents=parents,answers=digest),make)


def matched():
    obsref=w.close(False)
    plan=w.queue()[1]
    sources=read(w.HERE/'selection.json')
    data,sig=locked(w.HERE/'sealed.json')
    predictions=keyed(read(w.HERE/'decision.json'))
    seen=w.HERE/'decision.json'
    from .shared import sha
    need(sha(seen)==data['answers'] and data['plan']==plan and data['primary']==predict.barrier(),
         'Different contrasts')
    original={}
    for name in GROUPS:
        original.update(predict.locked_answers(name)[0])
    mapping=read(w.HERE/'map.json')
    pages=read(w.HERE/'pages.json')
    panels={k:views.routing(w.J,k)[0] for k in w.FIELDS}
    joined={}
    for link in mapping:
        i=link['uid']
        k=link['view']
        packet=panels[k][i]
        pred=predictions[i+'-'+k]
        note=read(w.path(link['id']))['data']['observation']
        need(link['packet']==pred['packet']==packet['id'],'Omission mismatch')
        ledger.trace(note['citations'],packet['passages'],pages[link['id']-1]['passages'])
        s=sources[i]
        cuts=s['edits']
        base=joined.setdefault(i,dict(group=s['group'],judgment=s['original'],
              estimate=original[i]['pred']['joint']['Y'],same=cuts['keyed']['part']==cuts['placebo']['part'],
              sizes=[cuts[t]['size'] for t in w.FIELDS]))
        base[k]=dict(direction=note['verdict'],prediction=pred['pred']['Y'])
    need(len(joined)==len(sources),'Missing intervention')
    return joined,dict(model=sig,observations=obsref)


def summarize(rows):
    changed=[r for r in rows if r['keyed']['direction']=='U' and r['placebo']['direction']==r['judgment']]
    eligible=[r for r in changed if r['estimate']==r['judgment']]
    def code(r,field):
        p=r[field]['prediction']
        return 'pause' if p=='U' else 'same' if p==r['estimate'] else 'opposite'
    groups={}
    for t in w.FIELDS:
        groups[t]=dict(readings=Counter(r['judgment']+r[t]['direction'] for r in rows),
                       predictions=Counter(r['estimate']+r[t]['prediction'] for r in rows),
                       within=Counter(code(r,t) for r in eligible))
    return dict(n=len(rows),same_passage=sum(r['same'] for r in rows),
                changed=len(changed),agreed=len(eligible),both=sum(code(r,'keyed')=='pause' and
                code(r,'placebo')=='same' for r in eligible),
                sizes=[sum(r['sizes'][j] for r in rows) for j in range(2)],**groups)


def run(make):
    plan,digest=locked(w.HERE/'sample.json')
    if plan['n']:
        records,parents=matched()
    else:
        records,parents={},{}
    groups={}
    for name in GROUPS:
        items=[r for r in records.values() if r['group']==name]
        groups[name]={k:summarize([r for r in items if k=='all' or r['judgment']==k])
                     for k in ('all','S','R')}
    output=save(OUT/'withdraw.json',dict(eligible=plan['counts'],groups=groups,
                combined=summarize(list(records.values()))),make)
    return stamp(w.HERE/'summary.json',dict(code=code(*FILES),sample=digest,
                 parents=parents,result=output),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('step',choices=('predict','result'))
    p.add_argument('mode',choices=('create','verify'))
    a=p.parse_args()
    print((seal if a.step=='predict' else run)(a.mode=='create'))
