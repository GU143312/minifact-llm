"""Lock the auxiliary evidence intervention before seeing the first annual scores."""
from argparse import ArgumentParser

from direct_study.boundary import stamp
from direct_study.common import read,require
from evidence_study import measure,annual_trial as trial,series_run
from evidence_study.aids import expand_all,BLOCKS,MASKS
from evidence_study.base import PUBLIC,RUN
from evidence_study.factorial_score import report
from evidence_study.series_data import rank

STAGE = 'checks'
DIR = RUN/STAGE
BASIS = series_run.DIR
METRICS = PUBLIC/'factorial_metrics.json'
CASES = PUBLIC/'factorial_cases.json'
SOURCES = [*series_run.FILES,'docs/EVIDENCE_FACTORIAL.md','evidence_study/aids.py',
           'evidence_study/factorial.py','evidence_study/factorial_score.py']


def prepare(create=False):
    if create and not (DIR/'protocol.json').exists():
        require(not (BASIS/'score.lock.json').exists() and not series_run.CASES.exists(),
                'This registration must precede all real annual scores')
    base = series_run.prepare()
    docs = read(BASIS/'original.json')
    plan = trial.register(STAGE,SOURCES,dict(basis=base,conditions=list(MASKS),controls='reuse_exact_input'),create)
    expanded,groups = expand_all(docs)
    index = trial.same(DIR/'lookup.json',groups,create)
    return measure.register(STAGE,expanded,dict(index=index,protocol=plan),create)


def decisions(lookup,old,new):
    existing = {r['id']:r for r in old}
    fresh = {r['id']:r for r in new}
    require(len(existing)==len(old) and len(fresh)==len(new)
            and set(lookup)<=set(existing) and not set(existing)&set(fresh)
            and {v for arm in lookup.values() for v in arm.values()}==set(lookup)|set(fresh),
            'Lookup failure or overlap')
    items = {**existing,**fresh}
    store = []
    for key,group in lookup.items():
        require(key==group['0'] and set(group)==set(MASKS),'Mismatched control')
        active = ''.join(k for k in BLOCKS if group[k]!=key)
        require(len(set(group.values()))==1<<len(active),'Factorial duplicate')
        votes = {n:{m:items[v][k] for m,v in group.items()}
                 for n,k in [('D','baseline'),('C','experimental')]}
        store.append(dict(case=rank('public',key)[:18],active=active,votes=votes,
                          deferred={m:items[v]['deferred_nli_pairs'] for m,v in group.items()}))
    return store


def predict(create=False):
    access = prepare()
    require((BASIS/'predictions.lock.json').exists(),'Freeze annual predictions first')
    _,__,old,original = measure.reconstruct(series_run.STAGE)
    _,__,new,current = measure.reconstruct(STAGE)
    values = decisions(read(DIR/'lookup.json'),old,new)
    fingerprint = trial.same(DIR/'predictions.json',values,create)
    return stamp(DIR/'predictions.lock.json',dict(current=current,original=original,basis=access,
                                                   cases=fingerprint,n=len(new)),create)


def release(create=False):
    signature = predict()
    tag = series_run.release()
    records = read(DIR/'predictions.json')
    cases = trial.same(CASES,records,create)
    summary = trial.same(METRICS,report(read(series_run.CASES),records),create)
    return stamp(DIR/'score.lock.json',dict(source=tag,predicted=signature,paired=cases,summary=summary),create)


def public_replay():
    return trial.same(METRICS,report(read(series_run.CASES),read(CASES)))


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['ready','predict','release','verify','public'])
    mode = cli.parse_args().mode
    if mode=='public':
        print(public_replay())
    elif mode=='verify':
        print(release())
    else:
        print({'ready':prepare,'predict':predict,'release':release}[mode](True))
