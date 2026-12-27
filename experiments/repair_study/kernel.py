"""Small, fixed ridge comparisons. No claim text, labels or split information in the kernel."""
from collections import defaultdict
from itertools import product
import math
import numpy as np
from .shared import need

BLOCKS=('A','C','J','N','G','L','T')
SETS={
    'balanced':(27,27,28,0,6,4,8),
    'retrieved':(12,40,34,0,4,3,7),
    'tokens':(18,18,24,0,8,8,24),
    'combined':(16,16,18,36,5,3,6),
    'larger':(8,8,12,60,3,3,6),
    'detail':(13,13,14,32,6,6,16)}
PENALTIES=(1.5,6.)
DEVICES=('four','nine')
TICK=10**7


def titles(big):
    return [k for k,w in SETS.items() if big or not w[3]]


def full(title):
    w=dict(zip(BLOCKS,SETS[title],strict=True))
    need(sum(w.values())==100,'Weights must sum to one')
    return {k:v/100. for k,v in w.items() if v}


def detail(spec):
    need(abs(sum(spec.values())-1)<1.e-10 and min(spec.values())>=0,'Weights')
    result=defaultdict(float)
    for k,v in spec.items():
        if k in ('A','C','J','N'):
            group={k+'_hidden':.75,k+'_lp':.25}
        elif k=='G':
            group={'A_infer':.3,'C_infer':.3,'A_text':.2,'C_text':.2}
        elif k in ('L','T'):
            group={'links' if k=='L' else 'tail':1.}
        else:
            raise ValueError('Unknown component '+k)
        for g,w in group.items():
            if v:
                result[g]+=w*v
    return dict(result)


def without(spec,drop):
    keep={k:v for k,v in spec.items() if k not in drop}
    total=sum(keep.values())
    need(total>0,'Empty ablation')
    return {k:v/total for k,v in keep.items()}


def runs(title,big):
    weights=full(title)
    need('N' not in weights or big,'9B is unavailable')
    ablations={'Y':detail(weights)}
    for name,keys in [('no_tail','T'),('no_links','L'),('no_joint','JN'),('no_surface','GL')]:
        ablations[name]=detail(without(weights,keys))
    for k in ('A','C'):
        ablations['refit_'+k]={k+'_'+g:v for g,v in zip(('lp','hidden','infer','text'),
                                                       (.21,.39,.24,.16),strict=True)}
    ablations['joint_four']=detail({'J':1.})
    if big:
        ablations['joint_nine']=detail({'N':1.})
        if 'N' in weights:
            ablations['no_nine']=detail(without(weights,'N'))
        else:
            ablations['add_nine']=detail({**{k:v*.64 for k,v in weights.items()},'N':.36})
    return ablations


def parts(a,b,train=False):
    """Train statistics only. Train and cross Grams, evaluated one small block at a time."""
    need(set(a)==set(b) and a and (not train or a is b),'Different blocks')
    output={}
    for k,v in b.items():
        y=np.asarray(v,dtype=float)
        mu=y.mean(axis=0)
        sigma=np.maximum(y.std(axis=0),1.e-4)
        def scale(x):
            return np.clip((x-mu)/sigma,-4.,4.)/math.sqrt(x.shape[1])
        y=scale(y)
        x=y if train else scale(a[k])
        z=x@y.T
        dist=(x*x).sum(1)[:,None]+(y*y).sum(1)[None,:]-2*z
        np.maximum(dist,0.,out=dist)
        dist*=-.5
        np.exp(dist,out=dist)
        z*=.75
        z+=.25*dist
        output[k]=z
    return output


def combine(banks,w):
    need(w and min(w.values())>=0. and abs(sum(w.values())-1.)<1.e-10,'Invalid mixture')
    out=np.zeros_like(banks[next(iter(w))])
    for k,v in w.items():
        out+=v*banks[k]
    need(np.isfinite(out).all(),'Nonfinite kernel')
    return out


def ridge(k,y,penalty):
    y=np.asarray(y)
    need(k.shape==(len(y),len(y)) and set(y)==set('SRU') and penalty>0,'Training labels')
    keep=y!='U'
    t=np.where(y[keep]=='S',1.,-1.)
    pos=np.mean(t==1.)
    weight=np.where(t>0,.5/pos,.5/(1.-pos))
    sub=k[np.ix_(keep,keep)]
    sub.flat[::len(t)+1]+=penalty/weight
    alpha=np.zeros((len(k),2),dtype=float)
    alpha[keep,0]=np.linalg.solve(sub,t)
    u=(y=='U').astype(float)
    center=u.mean()
    mat=k.copy(order='F')
    mat.flat[::len(k)+1]+=penalty
    alpha[:,1]=np.linalg.solve(mat,u-center)
    need(np.isfinite(alpha).all(),'Head not finite')
    return dict(intercept=[0.,round(float(center),12)],coefficients=np.round(alpha,12).tolist())


def score(k,coef):
    raw=k@np.asarray(coef['coefficients'])+np.asarray(coef['intercept'])
    need(raw.shape==(len(k),2) and np.isfinite(raw).all(),'Incomplete score')
    return np.rint(raw*TICK).astype(np.int64)


def grid(big):
    return [dict(title=t,penalty=c,neutral=u,center=s,gap=g) for t,c,u,s,g in
            product(titles(big),PENALTIES,(45,60,75),range(-6,31,3),(0,3,6,9))]


def predict(values,available,rule):
    need(values.shape==(len(available),2) and values.dtype.kind=='i','Expected 1e-7 scaled scores')
    unit=TICK//100
    s,u=values.T
    gap=s-rule['center']*unit
    stop=(~np.asarray(available,dtype=bool))|(u>=rule['neutral']*unit)|(np.abs(gap)<rule['gap']*unit)
    return np.where(stop,'U',np.where(gap>=0,'S','R'))
