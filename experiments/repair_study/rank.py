"""Estimate citation relevance, using the earlier fit partition only as a source of targets."""
from argparse import ArgumentParser
import numpy as np
from record_study import cohort
from record_study.passages import pick_two
from . import matrix, packages
from .shared import (GROUPS,TRAIN,RUN,OUT,need,code,read,save,sha,stamp,key,keyed,locked)

HOLD=RUN/'rank'
VIEWS=TRAIN+GROUPS
PARAMS=dict(max_iter=120,max_leaf_nodes=15,min_samples_leaf=50,l2_regularization=3.,
            learning_rate=.075,early_stopping=False,max_bins=127,random_state=2026,
            class_weight={0:1.,1:5.})


def label_folds(fit,labels):
    lookup=keyed(labels)
    need(keyed(fit).keys()==lookup.keys(),'Unmatched upstream records')
    keys=[]
    targets=[]
    for q in fit:
        ref=lookup[q['id']]
        group=int(key('web page target',ref['pair'])[:12],16)%5
        for entry in q['passages']:
            targets.append(int(ref['doc']==entry['doc']))
            keys.append(group)
    return np.asarray(keys,dtype=np.int32),np.asarray(targets,dtype=np.int32)


def estimator(x,y):
    from sklearn.ensemble import HistGradientBoostingClassifier
    m=HistGradientBoostingClassifier(**PARAMS)
    m.fit(x,y)
    need(list(m.classes_)==[0,1] and m.n_iter_==PARAMS['max_iter'],'Unexpected ranker')
    return m


def fitted_scores(x,folds,targets):
    result=np.full(len(x),np.nan)
    need(set(folds)==set(range(5)),'Bad citation folds')
    for k in range(5):
        val=folds==k
        m=estimator(x[~val],targets[~val])
        result[val]=m.decision_function(x[val])
    need(np.isfinite(result).all(),'Invalid cross-fit')
    return result


def choices(row,scores):
    options=keyed(row['passages'],'doc')
    need(len(options)==len(scores)>=2 and np.isfinite(scores).all(),'Insufficient candidates')
    values={d:round(float(value),7) for d,value in zip(options,scores,strict=True)}
    order=sorted(options,key=lambda d:-values[d])
    picked=pick_two(order,options)
    return dict(id=row['id'],chosen=picked,ranking=[[d,values[d]] for d in order])


def run(make):
    versions=packages.add()
    from threadpoolctl import threadpool_limits
    rows,x,s=matrix.data('fit')
    gold,source=cohort.get('fit',True)
    folds,targets=label_folds(rows,gold)
    info=dict(code=code('rank.py','packages.py','matrix.py','pool.py','links.py','routing.py'),
         training=s,targets=source,split=key(folds.tolist()),parameters=key(PARAMS),
         environment=versions,goals=sha(OUT/'GOALS.md'),method=sha(matrix.RULES))
    plan=stamp(HOLD/'plan.json',info,make)
    proofs={}
    with threadpool_limits(limits=1):
        model=estimator(x,targets)
        for name in VIEWS:
            if name=='fit':
                panel=rows
                dependency=s
                scores=fitted_scores(x,folds,targets)
            else:
                panel,test,dependency=matrix.data(name)
                scores=model.decision_function(test)
            actions=[]
            start=0
            for r in panel:
                end=start+len(r['passages'])
                actions.append(choices(r,scores[start:end]))
                start=end
            need(start==len(scores),'Score count')
            sig=save(HOLD/(name+'.json'),actions,make)
            proofs[name]=dict(inputs=dependency,decisions=sig,n=len(actions))
            print(name,len(actions),start,sig,flush=True)
    return stamp(HOLD/'end.json',dict(plan=plan,records=proofs),make)


def load(name):
    need(name in VIEWS,'Invalid group')
    info,ref=locked(HOLD/'plan.json')
    saved,sig=locked(HOLD/'end.json')
    path=HOLD/(name+'.json')
    need(saved['plan']==ref and sha(path)==saved['records'][name]['decisions'] and
         sha(OUT/'GOALS.md')==info['goals'] and sha(matrix.RULES)==info['method'],'Changed scoring')
    return keyed(read(path)),sig


if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('mode',choices=('create','verify'))
    print(run(ap.parse_args().mode=='create'))
