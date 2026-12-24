"""Opt-in protection for C when strictly appending evidence. The original score is never overwritten."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime

import numpy as np

from direct_study.boundary import bind, stamp
from direct_study.common import F,T,U,ROOT,read,require,sha
from direct_study.learner import decide,predict
from direct_study.metrics import compare
from direct_study.predict import current_head
from evidence_study import measure,supplement
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.joint import modified
from evidence_study.numeric_data import rank
from evidence_study.supplement_score import flow

DIR = supplement.DIR
PAPER = 'docs/EVIDENCE_PRESERVE.md'
DESIGN = '7cb8bac2f3f5929d199ce96e6bcabc270a10c417b5c817cb66947c12e24c709c'
PLAN = DIR/'preserve.plan.json'
FILES = [PAPER,'evidence_study/preserve.py','evidence_study/joint.py','evidence_study/supplement_score.py',
         'direct_study/metrics.py','direct_study/learner.py']
CASES = PUBLIC/'preserve_cases.json'
METRICS = PUBLIC/'preserve_metrics.json'


def plan(create=False):
    require(sha(ROOT/PAPER)==DESIGN,'Plan mismatch')
    if create and not PLAN.exists():
        require(not (DIR/'NLI/lock.json').exists() and not (DIR/'predictions.lock.json').exists(),
                'This analysis must be planned before the NLI observations are complete')
    return stamp(PLAN,dict(plan=DESIGN,input=sha(DIR/'input.lock.json'),annual=sha(RUN/'checks/joint.lock.json'),
                proof_no_nli_lock=True,proof_no_predictions=True),create)


def ready(create=False):
    path = DIR/'preserve.ready.json'
    if create and not path.exists():
        require(not (DIR/'predictions.lock.json').exists(),'Register before release')
    return stamp(path,dict(plan=plan(),code=bind(FILES)),create)


def eligible(before,after):
    """No transfer between claims, reordered items, substitutions or differing context."""
    n = len(before['evidence'])
    return (n>0 and before['text']==after['text'] and before['context']==after['context'] and
            after['evidence'][:n]==before['evidence'] and len(after['evidence'])>n)


def protected(X,left,right):
    """Rows must already be paired and checked with eligible(). Use the original joint tuple only."""
    flags = X['scores'][:,10]
    require(set(flags)<={0.,1.} and not np.any(X['scores'][flags==1,4:6]) and
            np.all(flags[left]<=flags[right]),'Unexpected NLI layout')
    cross = flags[left]<flags[right]
    return modified(X,right,left,cross),cross


def run(create=False):
    setup = ready()
    require(datetime.fromisoformat(read(PLAN)['utc'])<datetime.fromisoformat(read(DIR/'NLI/lock.json')['utc'])
            and read(DIR/'preserve.ready.json')['utc']<read(DIR/'predictions.lock.json')['utc'],'Late plan')
    a,x,p,o = measure.reconstruct('news')
    with supplement.registered():
        b,y,q,r = measure.reconstruct('supplement')
    data = {k:np.vstack([x[k],y[k]]) for k in x}
    inputs,base = a+b,p+q
    pos = {doc['id']:i for i,doc in enumerate(inputs)}
    require(len(pos)==len(inputs),'Overlapping packet ids')
    index = read(DIR/'mapping.json')
    keys = sorted(index)
    left = np.array([pos[k] for k in keys])
    right = np.array([pos[index[k]['arms']['full'] or k] for k in keys])
    require(all(i==j or eligible(inputs[i],inputs[j]) for i,j in zip(left,right)),'Not strictly appended')
    changes,replaced = protected(data,left,right)
    result = decide(predict(changes,current_head()['model']),[base[j]['baseline'] for j in right],
                    'fallback',-.05,.2)
    rows = [dict(case=rank('anon',k)[:18],keep=v,raw_missing=bool(data['scores'][i,10]),
                 new_missing=bool(data['scores'][j,10])) for k,i,j,v in zip(keys,left,right,result,strict=True)]
    require(all(r['raw_missing']!=r['new_missing'] or r['keep']==base[j]['experimental']
                for r,j in zip(rows,right)),'Change on an ineligible example')
    return stamp(DIR/'preserve.predicted.json',dict(setup=setup,old=o,added=r,
                 predictions=same(CASES,rows,create),replaced=int(replaced.sum())),create)


def score(rows):
    def paired(name):
        y = [r['truth'] for r in rows]
        src = [r['outputs']['C'][name] if name!='D' else r['outputs']['D']['raw'] for r in rows]
        dst = [r['outputs']['C']['keep'] for r in rows]
        stats = compare(y,src,dst,[r['publisher'] for r in rows])
        return dict(before=stats['D'],after=stats['candidate'],pair=stats['pair'])
    affected = [r for r in rows if r['cross']]
    return dict(n=len(rows),affected=len(affected),classes=dict(Counter(r['truth'] for r in affected)),
                new_partial_skips=sum(r['omitted'] for r in rows),
                changes=flow(affected,'C','full','keep'),comparisons={k:paired(k) for k in ('full','raw','D')})


def direction(main,extra):
    if not main['affected'] or not extra['affected']:
        return None
    a,b = (x['comparisons']['full'] for x in (main,extra))
    return a['after']['correct']>a['before']['correct'] and all(
        z['after'][k]<z['before'][k] for z in (a,b) for k in ('strict','missed'))


def summary(rows,added):
    index = {r['case']:r for r in added}
    require(len(rows)==len(index)==len(added)==700 and set(index)=={r['case'] for r in rows},
            'Wrong paired inputs')
    pairs = []
    for r in rows:
        item = index[r['case']]
        prev,now,v = item['raw_missing'],item['new_missing'],item['keep']
        skipped = r['deferred']
        require(set(item)=={'case','keep','raw_missing','new_missing'} and type(prev) is type(now) is bool
                and prev<=now and v in (T,F,U,None) and prev<=skipped['raw'] and now<=skipped['full']
                and (prev==now or r['n']>0) and (prev!=now or r['outputs']['C']['full']==v),
                'Invalid fallback')
        omitted = (skipped['full']-int(now))-(skipped['raw']-int(prev))
        require(omitted>=0,'Missing original single')
        pairs.append(dict(r,cross=prev!=now,omitted=omitted,
                          outputs=dict(r['outputs'],C=dict(r['outputs']['C'],keep=v))))
    main,extra = (score([r for r in pairs if r['panel']==p]) for p in ('main','extra'))
    require(main['n']==400 and extra['n']==300,'Panel mismatch')
    return dict(main=main,extra=extra,direction_repeated=direction(main,extra),promoted=False)


def release(create=False):
    predictions = run(create)
    return stamp(DIR/'preserve.score.json',dict(predictions=predictions,prior=sha(supplement.CASES),
         metrics=same(METRICS,summary(read(CASES),read(supplement.CASES)),create)),create)


def replay_public():
    return same(METRICS,summary(read(CASES),read(supplement.CASES)))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['plan','ready','release','verify','public'])
    mode = p.parse_args().mode
    if mode=='public':
        print(replay_public())
    else:
        print({'plan':plan,'ready':ready,'release':release,'verify':release}[mode](mode!='verify'))
