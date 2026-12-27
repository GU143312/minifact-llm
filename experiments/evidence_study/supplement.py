"""Paired additions to previous news. All articles and derived sentences stay local."""
from argparse import ArgumentParser
from contextlib import contextmanager

from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,object_sha,read,require,sha
from evidence_study import measure
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.numeric_data import DATA,rank
from evidence_study.supplement_data import inventory,prepare
from evidence_study.supplement_score import OPTIONS,summary

NAME = 'supplement'
DIR = RUN/NAME
ORIGINAL = PUBLIC/'news_cases.json'
CASES = PUBLIC/'supplement_cases.json'
METRICS = PUBLIC/'supplement_metrics.json'
DESIGN = 'docs/EVIDENCE_SUPPLEMENT.md'
SOURCES = [DESIGN,*measure.FILES,'direct_study/external.py','direct_study/metrics.py','direct_study/overlap.py',
           'accuracy_study/statistics.py','scripts/build_improvement_data.py',*['evidence_study/'+k+'.py'
           for k in ('annual_trial','numeric_data','quantities','redact','supplement_data','supplement_score',
                     'supplement')]]


@contextmanager
def registered():
    """Extend the immutable runner for this one process only. Never reuse another study's path."""
    old = measure.ALLOWED
    require(NAME not in old and DIR.parent==RUN and DIR.name==NAME,'Name already used')
    try:
        measure.ALLOWED = (*old,NAME)
        yield
    finally:
        measure.ALLOWED = old


def ready(create=False):
    require(sha(ROOT/DESIGN)=='0030195223009700a256b1ff69440e564c0192c73420c80b298829118b8f6237',
            'Protocol mismatch')
    rows,index = prepare()
    require(object_sha(index)=='bca88fbbf3b0e6a56ff6ff16bc7c90c1d48c47192c6901f871ee8ea9c9bac02e'
            and object_sha(rows)=='0e65f85436239363a155a3da6bc5e648a24bad973386ac608ce9f38ce369f5db',
            'Sentence extraction changed')
    config = dict(code=bind(SOURCES),cohort=sha(DATA/'manifest.json'),original=sha(ORIGINAL),
                  mapping=same(DIR/'mapping.json',index,create),counts=inventory(index))
    return measure.register(NAME,rows,config,create)


def multiview(index,baseline,new):
    old = {r['id']:r for r in baseline}
    other = {r['id']:r for r in new}
    require(len(old)==len(baseline)==len(index) and set(old)==set(index)
            and len(other)==len(new) and set(other)=={i for r in index.values() for i in r['arms'].values() if i},
            'Missing or extra measurement')
    records = []
    for sid,entry in sorted(index.items()):
        family = {'raw':old[sid],**{k:other[x] if x else old[sid] for k,x in entry['arms'].items()}}
        def field(key):
            return {name:family[name][key] for name in OPTIONS}
        outputs = dict(D=field('baseline'),C=field('experimental'))
        records.append(dict(case=rank('anon',sid)[:18],n=entry['n'],unique=entry['unique'],spans=entry['spans'],
                            outputs=outputs,deferred=field('deferred_nli_pairs')))
    return records


def predict(create=False):
    access = ready()
    _,_,base,pre = measure.reconstruct('news')
    _,_,new,post = measure.reconstruct(NAME)
    rows = multiview(read(DIR/'mapping.json'),base,new)
    return stamp(DIR/'predictions.lock.json',dict(access=access,raw=pre,new=post,
                 predictions=same(DIR/'predictions.json',rows,create),n=len(rows)),create)


def release(create=False):
    signed = predict()
    prior = read(ORIGINAL)
    lookup = {r['case']:r for r in prior}
    rows = []
    for x in read(DIR/'predictions.json'):
        b = lookup[x['case']]
        rows.append(dict(**x,**{k:b[k] for k in ('panel','truth','publisher')}))
    return stamp(DIR/'score.lock.json',dict(predictions=signed,cases=same(CASES,rows,create),
                                            results=same(METRICS,summary(rows,prior),create)),create)


def replay_public():
    return same(METRICS,summary(read(CASES),read(ORIGINAL)))


def main():
    parser = ArgumentParser()
    parser.add_argument('mode',choices=['ready',*measure.SIGNALS,'seal','replay','predict','release',
                                        'verify','public'])
    mode = parser.parse_args().mode
    if mode=='public':
        print(replay_public())
        return
    with registered():
        if mode in ('ready','predict','release','verify'):
            print({'ready':ready,'predict':predict,'release':release,'verify':release}[mode](mode!='verify'))
        elif mode in measure.SIGNALS:
            for create in (True,False):
                print(mode,measure.run(NAME,mode,create)[1],flush=True)
        else:
            print(measure.reconstruct(NAME,mode=='seal')[-1])


if __name__=='__main__':
    main()
