"""Exact intervention on the joint NLI vector. Never invent scores for an unmeasured long input."""
from argparse import ArgumentParser
from collections import Counter

import numpy as np

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,ROOT,read,require,sha
from direct_study.learner import decide,predict
from direct_study.predict import current_head
from evidence_study import factorial,measure,series_run
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC
from evidence_study.factorial_score import merge
from evidence_study.series_data import rank,MIXED

PAPER = 'docs/EVIDENCE_JOINT.md'
SIGN = '1c9c6957ff951c42b90b8ab6291a5b7f4230953f0a8124861647f15648cf7613'
FILES = [PAPER,'evidence_study/joint.py','evidence_study/factorial_score.py','direct_study/learner.py',
         'direct_study/entailment.py','direct_study/features.py','evidence_study/measure.py']
OUT = PUBLIC/'joint_metrics.json'
CASES = PUBLIC/'joint_cases.json'
PAIRS = {'all':('0','YUN'),'N':('0','N'),'YN':('Y','YN'),'UN':('U','UN'),'YUN':('YU','YUN')}
STATES = ('00','01','10','11')
KEYS = ('tri','binary','strict','missed','fp')
INDEX = (4,5,10)


def modified(X,source,target,cross):
    """Copy three joint columns from target to source only where the full premise stopped fitting."""
    require(X['scores'].shape[1]==11 and len(source)==len(target)==len(cross),'Incompatible dimensions')
    blocks = {k:m[source].copy() for k,m in X.items()}
    idx = np.flatnonzero(cross)
    blocks['scores'][np.ix_(idx,INDEX)] = X['scores'][np.ix_(target[idx],INDEX)]
    return blocks


def records():
    require(sha(ROOT/PAPER)==SIGN,'Plan changed')
    factorial.predict()
    _,x,a,_ = measure.reconstruct('series')
    _,y,b,_ = measure.reconstruct('checks')
    model = current_head()['model']
    both = a + b
    lookup = {p['id']:i for i,p in enumerate(both)}
    data = {k:np.vstack([x[k],y[k]]) for k in x}
    feats = data['scores']
    skipped = np.array([v['deferred_nli_pairs'] for v in both])
    require(np.array_equal(feats[:,10],skipped) and set(skipped)<={0,1} and
            not np.any(feats[skipped==1,4:6]),'Unexpected individual omissions or NLI layout')
    d = np.array([v['baseline'] for v in both],dtype=object)
    def apply(blocks,direct):
        return decide(predict(blocks,model),direct,'fallback',-.05,.2)
    require(apply(data,d)==[r['experimental'] for r in both],'Cannot reproduce both endpoints')
    links = read(factorial.DIR/'lookup.json')
    output = {key:dict(case=rank('public',key)[:18],interventions={}) for key in links}
    for label,(lo,hi) in PAIRS.items():
        src,dst = (np.array([lookup[g[k]] for g in links.values()]) for k in (lo,hi))
        require(np.all(skipped[src]<=skipped[dst]),'Unexpected shortening')
        cross = skipped[src]<skipped[dst]
        omit = apply(modified(data,src,dst,cross),d[src])
        restore = apply(modified(data,dst,src,cross),d[dst])
        for k,u,v in zip(links,omit,restore,strict=True):
            output[k]['interventions'][label] = [u,v]
    return list(output.values())


def errors(y,p):
    return [int(z) for z in (y==p,y==p and y!=U,y==F and p==T,y==F and p!=F,y==T and p==F)]


def differences(parts):
    """Additive two-order decomposition in counts, not percentage points."""
    a,b,c,d = (np.array(parts[s]) for s in STATES)
    missing = (b-a+d-c)/2
    other = (c-a+d-b)/2
    require(np.array_equal(missing+other,d-a),'Non-additive accounting')
    return dict(net=(d-a).tolist(),missing=missing.tolist(),other=other.tolist())


def analysis(values):
    data = np.array([r['flags'] for r in values],dtype=int).reshape(-1,4,len(KEYS))
    totals = {s:data[:,i,:].sum(axis=0).tolist() for i,s in enumerate(STATES)}
    change = data[:,2,:]-data[:,3,:]
    def named(row):
        return dict(zip(KEYS,row,strict=True))
    return dict(n=len(values),reference=dict(Counter(r['truth'] for r in values)),
                counts={k:named(v) for k,v in totals.items()},
                **{k:named(v) for k,v in differences(totals).items()},
                restore_minus_augmented=dict(increased=named((change>0).sum(axis=0).tolist()),
                                              decreased=named((change<0).sum(axis=0).tolist())))


def summarize(base,paired,changes):
    source = {r['case']:r for r in merge(base,paired)}
    require(len(source)==len(changes)==len({r['case'] for r in changes})==280 and
            set(source)=={r['case'] for r in changes},'Case identity mismatch')
    metrics = {}
    for group in ('independent','full'):
        part = {}
        for name,(lo,hi) in PAIRS.items():
            values = []
            for x in changes:
                r = source[x['case']]
                require(set(x)=={'case','interventions'} and set(x['interventions'])==set(PAIRS),'Bad export')
                u,v = x['interventions'][name]
                votes,skip = r['votes']['C'],r['deferred']
                states = [votes[lo],u,v,votes[hi]]
                require(set(states)<={T,F,U,None} and 0<=skip[lo]<=skip[hi]<=1 and
                        (skip[lo]<skip[hi] or (u==votes[lo] and v==votes[hi])),'Invalid intervention')
                if r['truth']==MIXED or group=='independent' and r['selection']!='independent':
                    continue
                values.append(dict(cross=skip[lo]<skip[hi],truth=r['truth'],
                                   flags=[errors(r['truth'],p) for p in states]))
            part[name] = dict(all=analysis(values),crossed=analysis([v for v in values if v['cross']]),
                              unaffected=analysis([v for v in values if not v['cross']]))
        metrics[group] = part
    return dict(scope='post_hoc_joint_absence',promoted=False,**metrics)


def replay_public():
    return same(OUT,summarize(read(series_run.CASES),read(factorial.CASES),read(CASES)))


def release(create=False):
    rows = records()
    return stamp(factorial.DIR/'joint.lock.json',dict(code=bind(FILES),basis=sha(factorial.DIR/'score.lock.json'),
               rows=same(CASES,rows,create),
               results=same(OUT,summarize(read(series_run.CASES),read(factorial.CASES),rows),create)),create)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['release','verify','public'])
    mode = p.parse_args().mode
    print(replay_public() if mode=='public' else release(mode=='release'))
