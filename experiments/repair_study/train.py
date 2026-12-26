"""One registered leave-group-out selection, followed by refitting solely on the old data."""
from argparse import ArgumentParser
import gc
import numpy as np
from record_study import cohort
from . import kernel as k,threshold as rules,features,views
from .shared import (RUN,OUT,TRAIN,GROUPS,sha,code,read,key,keyed,need,locked,save,stamp)

AREA=RUN/'learn'
CHART=OUT/'development.json'
FILES=('train.py','kernel.py','threshold.py','features.py','views.py','record_study/decision.py',
       'record_study/cohort.py','record_study/heads.py')
BIND=('BASE.md','GOALS.md','READER.md','CHOICE.md','CAPACITY.md','RETRIEVAL.md','SAMPLE.md')


def program():
    return dict(code=code(*FILES),protocols={f:sha(OUT/f) for f in BIND},numpy=np.__version__)


def require_scale(big):
    """Require all intended scale arms; check receipts only, never their outcomes."""
    if not big:
        return {}
    panels={}
    for title in features.large.PANELS:
        p=features.large.AREA/title/'end.json'
        plan=locked(p.parent/'plan.json')[1]
        notes,ref=locked(p)
        need(notes['plan']==plan,'Incomplete scale arm')
        panels[title]=ref
    return panels


def population(big,truth):
    chunks={}; inputs={}; order={}; usable={}; answers={}
    for name in TRAIN:
        data,rows,ref=features.load(name,'J',big)
        roster,sig=cohort.get(name,truth)
        obs=keyed(roster)
        ids=[x['id'] for x in rows]
        need(len(ids)==len(set(ids)) and set(ids)==obs.keys(),'Old sample missing')
        chunks[name]=data
        inputs[name]=dict(readings=ref,sample=sig)
        order[name]=ids
        usable[name]=[r['available'] for r in rows]
        if truth:
            answers[name]=obs
    need(all(set(x)==set(chunks[TRAIN[0]]) for x in chunks.values()),'Feature sets differ')
    merged={g:np.vstack([chunks[name][g] for name in TRAIN]) for g in chunks[TRAIN[0]]}
    seq=[i for n in TRAIN for i in order[n]]
    need(len(seq)==len(set(seq))==3240,'Non-disjoint training labels')
    return merged,order,answers,usable,dict(sources=inputs,order=key(seq))


def target(order,answers):
    folds=np.array([name for name in TRAIN for _ in order[name]])
    y=np.array([answers[name][i]['truth'] for name in TRAIN for i in order[name]])
    need(set(y)==set('SRU'),'Unrecognised labels')
    return folds,y


def oof(data,train,y,big):
    need(len(train)==len(y) and train.any() and (~train).any(),'Empty fold')
    fit={g:v[train] for g,v in data.items()}
    grams=k.parts(data,fit)
    values={}
    for title in k.titles(big):
        mixed=k.combine(grams,k.detail(k.full(title)))
        kernel=mixed[train]
        for penalty in k.PENALTIES:
            coef=k.ridge(kernel,y[train],penalty)
            values[title,penalty]=k.score(mixed[~train],coef)
    return values


def choose(big,make):
    scale=require_scale(big)
    data,order,labels,usable,origin=population(big,True)
    groups,y=target(order,labels)
    prior={}
    control={}
    for name in rules.CHECK:
        previous,prior[name]=views.lookup(name)
        control[name]=rules.control(labels[name],previous)
    manifest=dict(**program(),big=big,source=origin,prior=prior,scale=scale,
                  folds=list(rules.CHECK),grid=key(k.grid(big)))
    plan=stamp(AREA/'plan.json',manifest,make)
    preds={}
    proof={}
    for name in rules.CHECK:
        preds[name]=oof(data,groups!=name,y,big)
        serialized=[dict(title=t,penalty=c,readings=v.tolist()) for (t,c),v in preds[name].items()]
        proof[name]=save(AREA/(name+'.json'),serialized,make)
        print('left out',name,len(order[name]),flush=True)
        gc.collect()
    candidates=rules.search(preds,control,order,labels,usable,big)
    report=rules.summary(candidates,control,big)
    log=save(AREA/'grid.json',candidates,make)
    chart=save(CHART,report,make)
    winner=report['winner']
    print('chosen',winner['rule'],winner['key'],'count-eligible',report['passed'],flush=True)
    return stamp(AREA/'selection.json',dict(plan=plan,proof=proof,summary=chart,
                all=log,rule=winner['rule'],order=winner['index']),make)


def chosen():
    info,plan=locked(AREA/'plan.json')
    value,ref=locked(AREA/'selection.json')
    big=info['big']
    need(value['plan']==plan and info['grid']==key(k.grid(big)) and
         all(info[f]==v for f,v in program().items()) and value['all']==sha(AREA/'grid.json') and
         value['summary']==sha(CHART) and info['scale']==require_scale(big),'Changed selection')
    for name in rules.CHECK:
        need(sha(AREA/(name+'.json'))==value['proof'][name] and
             views.lookup(name)[1]==info['prior'][name],'Lost development measurement')
    report=read(CHART)
    need(rules.summary(read(AREA/'grid.json'),report['reference'],big)==report and
         report['winner']['index']==value['order'] and value['rule']==report['winner']['rule'],
         'Not first in development rank')
    return value['rule'],big,info['source'],ref


def fit(make):
    rule,big,src,proof=chosen()
    data,order,answers,_,ref=population(big,True)
    need(ref==src,'Modified development features')
    _,y=target(order,answers)
    grams=k.parts(data,data,train=True)
    heads={}
    for name,groups in k.runs(rule['title'],big).items():
        coef=k.ridge(k.combine(grams,groups),y,rule['penalty'])
        heads[name]=dict(weights=groups,values=coef)
        print('refitted',name,len(y),flush=True)
    out=save(AREA/'heads.json',heads,make)
    return stamp(AREA/'trained.json',dict(plan=proof,spec=rule,coefficients=out,
                 labels=len(y),origin=ref),make)


def frozen():
    rule,big,src,proof=chosen()
    cfg,sig=locked(AREA/'trained.json')
    need(cfg['plan']==proof and cfg['spec']==rule and cfg['origin']==src and
         sha(AREA/'heads.json')==cfg['coefficients'],'Unlinked head')
    weights=read(AREA/'heads.json')
    need({g:f['weights'] for g,f in weights.items()}==k.runs(rule['title'],big),'Drift in arms')
    data,_,_,_,origin=population(big,False)
    need(origin==src,'Modified training features')
    return data,weights,rule,big,sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('step',choices=('choose_four','choose_nine','fit'))
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    make=a.action=='create'
    print(fit(make) if a.step=='fit' else choose(a.step=='choose_nine',make))
