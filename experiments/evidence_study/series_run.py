"""Lock the evaluation-only annual projection, freeze all predictions, then access the reference key."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import stamp
from direct_study.common import object_sha,read,require,sha
from evidence_study import annual_trial as trial
from evidence_study.base import PUBLIC,RUN
from evidence_study.series_data import cohort,rank
from evidence_study.series_solver import solve
from evidence_study.series_score import summary
from evidence_study.sources import verify

FILES = ['docs/EVIDENCE_SERIES.md','evidence_study/sources.py',
         'evidence_study/numeric_data.py','evidence_study/series_data.py',
         'evidence_study/series_solver.py','evidence_study/series_score.py',
         'evidence_study/series_run.py','scripts/select_news_structure_validation.py',
         'direct_study/cohorts.py','direct_study/overlap.py']
STAGE = 'series'
DIR = RUN/STAGE
CASES = PUBLIC/'series_cases.json'
METRICS = PUBLIC/'series_metrics.json'


def development():
    # Interface trial only. Do not pass answer metadata to the solver.
    docs,_ = cohort('dev')
    measured = [solve(r) for r in docs]
    return dict(n=len(docs),inputs=object_sha(docs),parsed=sum(x['routed'] for x in measured),
                reasons=dict(Counter(x['reason'] for x in measured)),readings=object_sha(measured))


def prepare(create=False):
    protocol = trial.register(STAGE,FILES,dict(source=verify(),dev=development(),primary='direct_calc',
                                              overlap=sha(RUN/'data/manifest.json')),create)
    docs,refs = cohort()
    trial.same(DIR/'key.json',refs,create)
    return trial.prepare(STAGE,protocol,docs,solve,create)


def predict(create=False):
    return trial.predict(STAGE,prepare(),create)


def export(references,records):
    fields = {r['id']:r for r in references}
    require(len(fields)==len(records)==len(references)==len({r['id'] for r in records})==280,'Unpaired release')
    out = []
    for p in records:
        ref = fields[p['id']]
        require(ref['packet']==p['packet'] and set(ref)&set(p)=={'id','packet'},'Series binding mismatch')
        item = {**ref,**p}
        out.append(dict(case=rank('public',p['id'])[:18],**{k:v for k,v in item.items() if k not in ('id','packet')}))
    return out


def release(create=False):
    lock = predict()
    public = export(read(DIR/'key.json'),read(DIR/'predictions.json'))
    trial.same(CASES,public,create)
    trial.same(METRICS,summary(public),create)
    record = dict(seal=lock,key=sha(DIR/'key.json'),cases=sha(CASES),metrics=sha(METRICS))
    return stamp(DIR/'score.lock.json',record,create)


def public_replay():
    return trial.same(METRICS,summary(read(CASES)))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['dev','ready','predict','release','verify','public'])
    mode = p.parse_args().mode
    if mode=='dev':
        print(development())
    elif mode=='public':
        print(public_replay())
    elif mode=='verify':
        print(release())
    else:
        print({'ready':prepare,'predict':predict,'release':release}[mode](True))
