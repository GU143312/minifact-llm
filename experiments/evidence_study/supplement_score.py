"""Within-item changes under privileged evidence supplementation. Not candidate selection."""
from collections import Counter,defaultdict
import re
import numpy as np

from direct_study.common import F,T,U,require
from direct_study.metrics import compare,counts,risk_only
from evidence_study.redact import ARMS

MODELS = ('D','C')
OPTIONS = ('raw',*ARMS)
CONTRASTS = {'raw':'','context':'NUY','no_value':'N','no_unit':'U','no_year':'Y'}


def verify(rows,prior):
    base = {r['case']:r for r in prior}
    require(len(base)==len(rows)==len({r['case'] for r in rows})==700 and
            Counter((r['panel'],r['truth']) for r in rows)=={('main',T):200,('main',F):200,('extra',F):300},
            'Invalid paired news cohort')
    for r in rows:
        require(set(r)=={'case','panel','truth','publisher','n','spans','unique','outputs','deferred'} and
                re.fullmatch('[a-f0-9]{18}',r['case']) and re.fullmatch('[a-f0-9]{16}',r['publisher']) and
                r['case'] in base and all(base[r['case']][k]==r[k] for k in ('truth','panel','publisher')),
                'Changed news identity')
        v = r['spans']
        require(set(v)==set('NUY') and all(type(i) is int and i>=0 for i in v.values()) and
                type(r['n']) is int and 0<=r['n']<=2 and type(r['unique']) is bool and
                (r['unique'] or r['n']==0) and (v['N']+v['Y']>=r['n']) and bool(r['n'])==bool(sum(v.values())),
                'Invalid data-bearing sentence count')
        require(set(r['outputs'])==set(MODELS) and set(r['deferred'])==set(OPTIONS) and
                all(type(x) is int and x>=0 for x in r['deferred'].values()) and
                r['deferred']['raw']==base[r['case']]['deferred_nli_pairs'],'Invalid model field')
        for model in MODELS:
            x = r['outputs'][model]
            require(set(x)==set(OPTIONS) and set(x.values())<={T,F,U,None}
                    and x['raw']==base[r['case']]['results'][model],'Changed reference prediction')
            for output in (x,r['deferred']):
                identical = {}
                for k in OPTIONS:
                    key = 'raw' if k=='raw' or not r['n'] else ''.join(t for t in ARMS[k] if v[t])
                    require(identical.setdefault(key,output[k])==output[k],'Identical inputs must agree')


def predictions(rows,model,arm):
    return [r['outputs'][model][arm] for r in rows]


def scores(rows,model,arm):
    y = [r['truth'] for r in rows]
    x = predictions(rows,model,arm)
    if T not in y:
        return risk_only(x) if y else dict(n=0)
    return counts(y,x)


def flow(rows,model,before,after):
    labels = {T:'T',F:'F',U:'U',None:'invalid'}
    cells = Counter((r['truth'],r['outputs'][model][before],r['outputs'][model][after]) for r in rows)
    return {labels[y]:{labels[o]:{labels[n]:cells[y,o,n] for n in labels} for o in labels}
            for y in (T,F)}


def delta(rows,model,original,target):
    """Grouped paired intervals also work if a small affected stratum has only one class."""
    names = ('correct','rejected_true','approved_false','missed_false')
    groups = defaultdict(lambda:np.zeros((len(names),2),dtype=np.int64))
    for r in rows:
        y,v = r['truth'],r['outputs'][model]
        def flags(p):
            return np.array([p==y,y==T and p==F,y==F and p==T,y==F and p!=F],dtype=np.int64)
        a = groups[r['publisher']]
        a[:,0] += flags(v[target])-flags(v[original])
        a[:,1] += [True,y==T,y==F,y==F]
    if not groups:
        return {}
    a = np.stack(list(groups.values()))
    n = len(a)
    weights = np.random.default_rng(42).multinomial(n,np.full(n,1/n),size=10000)
    sims = (weights @ a.reshape(n,-1)).reshape(len(weights),len(names),2)
    result = {}
    for i,k in enumerate(names):
        if k=='correct' and not any(r['truth']==T for r in rows):
            continue
        hits,total = a[:,i,:].sum(axis=0).tolist()
        if total:
            inc,den = sims[:,i,:].T
            valid = den>0
            result[k] = dict(net=hits,total=total,groups=n,valid=int(valid.sum()),
                             ci95=np.quantile(inc[valid]/den[valid],[.025,.975],method='inverted_cdf').tolist())
    return result


def comparisons(rows,model):
    effects = {}
    for name,hide in CONTRASTS.items():
        part = [r for r in rows if (r['n'] if name=='raw' else any(r['spans'][k] for k in hide))]
        effects[name] = dict(n=len(part),before=scores(part,model,name),after=scores(part,model,'full'),
                             affected=flow(part,model,name,'full'),change=delta(part,model,name,'full'),
                             whole=delta(rows,model,name,'full'))
    y = [r['truth'] for r in rows]
    pair = compare(y,predictions(rows,model,'raw'),predictions(rows,model,'full'),
                   [r['publisher'] for r in rows])['pair']
    return dict(counts={k:scores(rows,model,k) for k in OPTIONS},comparisons=effects,
                raw_to_full=flow(rows,model,'raw','full'),pair=pair)


def section(rows):
    return dict(n=len(rows),available=sum(bool(r['n']) for r in rows),
                supplied=sum(r['n'] for r in rows),ambiguous=sum(not r['unique'] for r in rows),
                publishers=len({r['publisher'] for r in rows}),
                deferred={k:sum(r['deferred'][k]>0 for r in rows) for k in OPTIONS},
                models={model:comparisons(rows,model) for model in MODELS})


def summary(rows,prior):
    verify(rows,prior)
    return dict(scope='posthoc_privileged_sentences',primary='C_full_minus_raw',promoted=False,
                **{name:section([r for r in rows if r['panel']==name]) for name in ('main','extra')})
