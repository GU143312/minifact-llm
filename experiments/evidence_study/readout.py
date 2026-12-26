"""Predeclared readouts, risk-constrained grid and development-only model selection."""
import numpy as np

from accuracy_study.design import counts
from direct_study.common import F, T, U, object_sha, require
from direct_study.learner import GRID, decide, grid_counts, out_of_fold, predict
from evidence_study.alignment import blocks

SETS = {'M':('scores','Q4','R4'), 'L':('scores','Q4','R4','lexical'),
        'A':('scores','Q4','R4','lexical','quantity'), 'V':('quantity',)}
CHOICES = ('P','G','B')
ARMS = ('D','C',*SETS,*CHOICES)
RISKS = ('strict','missed','fp')
FLAGS = ('dated','time_series','base_absent','any_wrong_year','claim_any','claim_pct',
         'claim_points','claim_scaled','any_dimension_mismatch','any_rate_mismatch',
         'any_identical_face_wrong_unit','any_scale_mismatch','any_converted','any_exact',
         'any_aligned_year','any_only_wrong_year','any_valid_comparison','full_match','face_only')


def inputs_for(values,key,mask=slice(None)):
    return {k:values[k][mask] for k in SETS[key]}


def constrained(z,d,y,guard):
    """Both cutoffs are evaluated jointly. Full fallback remains feasible."""
    scores = np.asarray(z)
    require(np.isfinite(scores).all() and np.abs(scores).max()<1e6 and
            len(scores)==len(d)==len(y) and guard in CHOICES,'Bad training grid')
    original = counts(y,d)
    rule = 'only_false' if guard=='P' else 'fallback'
    grid = grid_counts(scores,d,y,rule)
    eligible = GRID[:,None]<=GRID[None,:]
    if rule=='only_false':
        eligible[:,:-1] = False
    for k in RISKS:
        eligible &= grid[k]<=original[k]
    a,b = np.nonzero(eligible)
    require(len(a)>0,'Original decisions were lost')
    key = np.lexsort((b,a,grid['fp'][a,b],grid['missed'][a,b],grid['strict'][a,b],-grid['correct'][a,b]))
    i,j = int(a[key[0]]),int(b[key[0]])
    lo,hi = float(GRID[i]),float(GRID[j])
    result = counts(y,decide(scores,d,rule,lo,hi))
    require(all(result[k]==v[i,j] for k,v in grid.items()),'Cutoff replay differs from grid')
    return dict(policy=rule,lower=lo,upper=hi)


def choose(stats):
    def rank(k):
        d,c = stats['D'],stats[k]
        miss = max(0,c['strict']-d['strict'],c['missed']-d['missed'])
        fp = max(0,c['fp']-d['fp'])
        return (miss,fp,-c['correct'],c['strict'],c['missed'],c['fp'],CHOICES.index(k))
    name = min(CHOICES,key=rank)
    return name,bool(rank(name)[:2]==(0,0) and stats[name]['correct']>stats['D']['correct'])


def verdicts(base,scores,cuts):
    d = [r['baseline'] for r in base]
    zc = np.array([r['score'] for r in base])
    results = dict(D=d,C=[r['experimental'] for r in base])
    for k in SETS:
        require(len(scores[k])==len(d) and np.isfinite(scores[k]).all(),'Invalid predictions')
        results[k] = [T if v>0 else F for v in scores[k]]
    for k in CHOICES:
        z = (scores['A']+zc)*.5 if k=='B' else scores['A']
        results[k] = decide(z,d,**cuts[k])
    require(all(a==b or b==F for a,b in zip(d,results['P'])),'Safety invariant violated')
    return results


def records(base,scores,cuts,values,features):
    labels = verdicts(base,scores,cuts)
    columns = {s:features['quantity'].index(s) for s in FLAGS}
    return [dict(id=r['id'], results={k:labels[k][i] for k in ARMS},
                 margins={k:float(scores[k][i]) for k in SETS}|{'C':float(r['score'])},
                 flags=[f for f,j in columns.items() if values['quantity'][i,j]>0],
                 deferred_nli_pairs=r['deferred_nli_pairs']) for i,r in enumerate(base)]


def summarize(data,y):
    return {k:counts(y,[item['results'][k] for item in data]) for k in ARMS}


def develop(docs,signals,base,keys):
    require([r['id'] for r in docs]==[r['id'] for r in base] and len(keys)==len(base),
            'Unpaired development records')
    by = {x['id']:x for x in keys}
    train = [i for i,r in enumerate(docs) if by[r['id']]['panel']=='fit']
    n = len(train)
    require(sorted(by)==sorted(r['id'] for r in docs) and train==list(range(n)) and 0<n<len(docs)
            and all(by[r['id']]['panel']=='dev' for r in docs[n:]),'Mixed split')
    values,features = blocks(docs)
    values.update(signals)
    ids = [r['id'] for r in docs[:n]]
    groups = [by[i]['group'] for i in ids]
    y = [by[i]['verdict'] for i in ids]
    dev = [by[r['id']]['verdict'] for r in docs[n:]]
    d = [r['baseline'] for r in base[:n]]
    c_z = np.array([r['score'] for r in base[:n]])
    scores,models = {},{}
    fold = None
    for k in SETS:
        z,folds,model = out_of_fold(inputs_for(values,k,slice(n)),ids,groups,y)
        if fold is None:
            fold = folds.tolist()
        require(fold==folds.tolist(),'Unmatched split between ablations')
        models[k] = model
        scores[k] = np.concatenate([z,predict(inputs_for(values,k,slice(n,None)),model)])
    cuts = {k:constrained((scores['A'][:n]+c_z)*.5 if k=='B' else scores['A'][:n],d,y,k)
            for k in CHOICES}
    measured = records(base,scores,cuts,values,features)
    summary = summarize(measured[n:],dev)
    choice,passed = choose(summary)
    info = dict(selection=choice,development_eligible=passed,cuts=cuts,
                oof=summarize(measured[:n],y),dev=summary,fold_sha=object_sha(fold),
                rows=object_sha(measured),features=features,head=object_sha(models))
    return info,dict(models=models,cuts=cuts,features=features),measured


def apply(docs,signals,base,model):
    require([r['id'] for r in docs]==[r['id'] for r in base],'Mismatched inputs')
    values,keys = blocks(docs)
    require(keys==model['features'],'Feature names changed')
    values.update(signals)
    z = {k:predict(inputs_for(values,k),model['models'][k]) for k in SETS}
    return records(base,z,model['cuts'],values,keys)
