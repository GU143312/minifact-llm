"""Two supervised questions from frozen readings. No tuning on future cohorts."""
from argparse import ArgumentParser
import math
import numpy as np
from .core import RUN, OUT, code, key, keyed, locked, need, read, save, sha, stamp
from .inputs import links
from .cohort import get
from .signals import load, TYPES

LOW=1.e-4
PENALTY=1.5
BLOCKS={'Q':dict(lp=.35,hidden=.65),'G':dict(infer=.6,text=.4),
        'F':dict(lp=.21,hidden=.39,infer=.24,text=.16)}
HERE=RUN/'heads'
FILES=['heads.py','signals.py','cohort.py','inputs.py','lexicon.py']


def sample(empty=False):
    name='empty_fit' if empty else 'fit'
    component='none' if empty else 'aligned'
    truth,up=get('fit',True)
    mapping,p=links(name)
    raw,meta,vectors=load(name)
    index={r['id']:i for i,r in enumerate(meta)}
    routes=keyed(mapping)
    ix=np.array([index[routes[q['id']]['views'][component]] for q in truth])
    data={g:x[ix].astype(np.float64) for g,x in raw.items()}
    labels=np.array([q['truth'] for q in truth])
    groups=np.array([int(key('fold',q['pair'] or q['id'])[:10],16)%5 for q in truth])
    need(set(labels)==set('SRU') and set(groups)==set(range(5)),'Invalid folds')
    return data,labels,groups,dict(sample=up,panel=p,vectors=vectors)


def scaled(x,m,s):
    return np.clip((x-m)/s,-4.,4.)/math.sqrt(x.shape[1])


def similarities(left,right,blocks):
    parts={}
    for g in blocks:
        a=left[g]
        b=right[g]
        mean=b.mean(axis=0)
        dev=np.maximum(b.std(axis=0),LOW)
        a=scaled(a,mean,dev)
        b=scaled(b,mean,dev)
        z=a@b.T
        distance=np.sum(a*a,axis=1)[:,None]+np.sum(b*b,axis=1)[None,:]-2*z
        parts[g]=.75*z+.25*np.exp(-.5*np.maximum(distance,0))
    return parts


def kernel(blocks,title):
    return sum(w*blocks[k] for k,w in BLOCKS[title].items())


def target(y,ask):
    if ask=='s':
        return y!='U',(y=='S').astype(float)
    need(ask=='u','Unknown task')
    return np.ones(len(y),bool),(y=='U').astype(float)


def solve(k,y,mask):
    y0=y[mask]
    sub=k[np.ix_(mask,mask)].copy()
    sub.flat[::len(sub)+1]+=PENALTY
    mean=y0.mean()
    out=np.zeros(len(y))
    out[mask]=np.linalg.solve(sub,y0-mean)
    return out,mean


def sigmoid(t):
    return 1./(1.+np.exp(-np.clip(t,-40.,40.)))


def calibrate(x,y):
    # Affine log-odds fitted on held-out folds only. Small slope penalty prevents separation.
    m=np.stack([x,np.ones(len(x))],axis=1)
    w=np.array([0.,0.])
    h=np.diag([.5,1.e-6])
    for _ in range(35):
        p=sigmoid(m@w)
        grad=m.T@(p-y)+h@w
        fisher=(m.T*(p*(1-p)))@m+h
        diff=np.linalg.solve(fisher,grad)
        w-=diff
        if np.max(np.abs(diff))<1.e-10:
            break
    need(np.isfinite(w).all(),'Calibration failure')
    return w


def subset(x,index):
    return {k:v[index] for k,v in x.items()}


def learning(x,y,folds,titles):
    blocklist=[g for g in TYPES if any(g in BLOCKS[t] for t in titles)]
    oof={(t,a):np.full(len(y),np.nan) for t in titles for a in ('s','u')}
    for fold in range(5):
        test=folds==fold
        train=~test
        base=subset(x,train)
        # Both scaling and model fitting exclude the complete matched fold.
        parts=similarities(x,base,blocklist)
        for title in titles:
            k=kernel(parts,title)
            for ask in ('s','u'):
                mask,labels=target(y[train],ask)
                coef,bias=solve(k[train],labels,mask)
                oof[title,ask][test]=k[test]@coef+bias
    parts=similarities(x,x,blocklist)
    model={}
    for title in titles:
        k=kernel(parts,title)
        fits={}
        for ask in ('s','u'):
            mask,labels=target(y,ask)
            score=oof[title,ask][mask]
            need(np.isfinite(score).all(),'Missing out of fold scores')
            slope,offset=calibrate(score,labels[mask])
            coef,bias=solve(k,labels,mask)
            p=sigmoid(score*slope+offset)
            fits[ask]=dict(coefficients=np.round(coef,10).tolist(),bias=round(float(bias),10),
                           slope=round(float(slope),9),offset=round(float(offset),9),
                           n=int(mask.sum()),oof_brier=round(float(np.mean((p-labels[mask])**2)),8))
        model[title]=fits
    return model


def fit(empty,create):
    data,y,folds,bound=sample(empty)
    titles=['Q'] if empty else list(BLOCKS)
    name='statement' if empty else 'materials'
    path=HERE/name
    spec=dict(code=code(*FILES),inputs=bound,choice=sha(OUT/'CHOICE.md'),goals=sha(OUT/'GOALS.md'),
              features=BLOCKS,penalty=PENALTY,splits=key(folds.tolist()),numpy=np.__version__)
    sig=stamp(path/'plan.json',spec,create)
    params=learning(data,y,folds,titles)
    digest=save(path/'head.json',params,create)
    return stamp(path/'end.json',dict(plan=sig,model=digest,n=len(y)),create)


def frozen(empty):
    path=HERE/('statement' if empty else 'materials')
    spec,proof=locked(path/'plan.json')
    meta,digest=locked(path/'end.json')
    x,_,_,bound=sample(empty)
    need(meta['plan']==proof and spec['inputs']==bound and spec['choice']==sha(OUT/'CHOICE.md')
         and spec['goals']==sha(OUT/'GOALS.md') and sha(path/'head.json')==meta['model']
         and spec['numpy']==np.__version__,'Different learned head')
    return x,read(path/'head.json'),digest


def predict(x,reference,models):
    groups=[g for g in TYPES if any(g in BLOCKS[t] for t in models)]
    parts=similarities(x,reference,groups)
    out={}
    for title,params in models.items():
        k=kernel(parts,title)
        probs=[]
        for ask in ('s','u'):
            f=params[ask]
            raw=k@np.array(f['coefficients'])+f['bias']
            probs.append(sigmoid(raw*f['slope']+f['offset']))
        out[title]=np.stack(probs,axis=1)
    return out


def apply(name,empty):
    x,rows,sig=load(name)
    base,models,bound=frozen(empty)
    data={g:a.astype(np.float64) for g,a in x.items()}
    out=predict(data,base,models)
    return {m['id']:dict(info=m,scores={t:np.round(z[i],7).tolist() for t,z in out.items()})
            for i,m in enumerate(rows)},dict(head=bound,signals=sig)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('reading',choices=('statement','materials'))
    cli.add_argument('action',choices=('create','verify'))
    a=cli.parse_args()
    print(fit(a.reading=='statement',a.action=='create'))
