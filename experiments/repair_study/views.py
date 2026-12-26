"""Blind alignment by claim ID. The numeric interventions are indexed by packet, never pooled."""
from argparse import ArgumentParser
from contextlib import nullcontext
import numpy as np
from record_study import inputs,signals,baseline,heads,decision
from .routing import workspace
from .shared import RUN,TRAIN,GROUPS,OUT,code,need,read,keyed,locked,sha,stamp,save

NUMBER='numeric'
RULE=OUT/'BASE.md'
AREA=RUN/'bench'
FILES=('views.py','routing.py','record_study/signals.py','record_study/inputs.py',
       'record_study/baseline.py','record_study/heads.py','record_study/decision.py')


def scope(panel):
    return nullcontext() if panel in TRAIN else workspace()


def routing(panel,field=None):
    with scope(panel):
        packets,p=inputs.panel(panel)
        links,q=inputs.links(panel)
        need(p==q,'Context drift')
    lookup=keyed(packets)
    if field:
        data={r['id']:lookup[r['views'][field]] for r in links}
    else:
        need(panel in (NUMBER,'probe_numeric'),'No source selected')
        if panel==NUMBER:
            data=lookup
        else:
            with workspace():
                prior=keyed(inputs.links(NUMBER)[0])
            data={prior[r['id']]['views'][kind]:lookup[pid] for r in links
                  for kind,pid in r['views'].items()}
        need(len(data)==len(lookup)==1140,'Lost a controlled input')
    return dict(sorted(data.items())),p


def route(name,side):
    if name==NUMBER:
        return ('probe_numeric' if side=='J' else NUMBER),None
    need(name in TRAIN+GROUPS,'Unknown study input')
    return {'L':(name,'literal'),'A':(name,'aligned'),'C':('expanded_'+name,'updated'),
            'J':('both_'+name,'joint'),'a':('probe_only_'+name,'single'),
            'c':('probe_expanded_'+name,'updated')}[side]


def select(name,side):
    return routing(*route(name,side))


def matrix(name,side):
    need(side in ('A','L','C'),'Original signals only')
    panel,view=route(name,side)
    docs,ref=routing(panel,view)
    with scope(panel):
        raw,rows,origin=signals.load(panel)
    index={v['id']:i for i,v in enumerate(rows)}
    ids=[index[k['id']] for k in docs.values()]
    signals_by_kind={g:v[ids] for g,v in raw.items()}
    return docs,signals_by_kind,[rows[i] for i in ids],dict(packet=ref,features=origin)


def old_head(data,meta):
    train,coeff,proof=heads.frozen(False)
    choice,selected=decision.chosen()
    need(choice==dict(model='F',t=.6,neutral=.6,gap=.04),'Expected original X')
    scores=heads.predict({k:a.astype(float) for k,a in data.items()},train,{'F':coeff['F']})['F']
    readings=[]
    for x,m in zip(scores,meta,strict=True):
        vals=np.round(x,7).tolist()
        readings.append(dict(direct=m['direct'],match=m['match'],available=m['available'],
                        scores=vals,X=decision.vote(dict(scores=dict(F=vals),available=m['available']),choice)))
    return readings,dict(head=proof,settings=selected)


def compare(name,make):
    need(name in (*GROUPS,NUMBER,*TRAIN[1:]),'Missing direct control')
    old=name in TRAIN
    groups=['A'] if name==NUMBER else ['L','A'] if old else ['L','A','C','J']
    parents={}
    methods={}
    route_cache={}
    for k in groups:
        panel,view=route(name,k)
        if panel not in route_cache:
            with scope(panel):
                route_cache[panel]=baseline.collect(panel)
        base,sig=route_cache[panel]
        if k=='J':
            docs,ref=routing(panel,view)
            estimates=[dict() for _ in docs]
            used=dict(packet=ref)
        else:
            docs,values,meta,used=matrix(name,k)
            estimates,used['fit']=old_head(values,meta)
        methods[k]={i:dict(**estimate,D=base[d['id']]) for (i,d),estimate
                    in zip(docs.items(),estimates,strict=True)}
        parents[k]=dict(**used,raw=sig)
    need(all(v.keys()==methods['A'].keys() for v in methods.values()),'Unpaired control')
    if old:
        check,sig=decision.blind(name)
        parents['verified']=sig
        for k,view in [('L','literal'),('A','aligned')]:
            for i,v in methods[k].items():
                prior=check[i][view]
                need(prior['verdict']['D']==v['D'] and prior['verdict']['X']==v['X']
                     and prior['scores']['F']==v['scores'],'Different reference estimate')
    folder=AREA/name
    results=save(folder/'answers.json',methods,make)
    return stamp(folder/'plan.json',dict(code=code(*FILES),scope=name,rules=sha(RULE),
                 inputs=parents,n=len(methods['A']),results=results),make)


def lookup(name):
    folder=AREA/name
    data,sig=locked(folder/'plan.json')
    need(data['scope']==name and data['rules']==sha(RULE) and
         data['results']==sha(folder/'answers.json'),'Baseline modified')
    out=read(folder/'answers.json')
    need(all(len(v)==data['n'] and v.keys()==out['A'].keys() for v in out.values()),'Control size')
    return out,sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=GROUPS+TRAIN[1:]+(NUMBER,))
    p.add_argument('mode',choices=('create','verify'))
    args=p.parse_args()
    print(compare(args.name,args.mode=='create'))
