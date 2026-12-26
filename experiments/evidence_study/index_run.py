"""Hold original evidence fixed and change non-assertive metadata. Never a candidate policy."""
from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,object_sha,read,require,sha
from evidence_study import extensions,measure
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.index_data import prepare
from evidence_study.index_score import summary
from evidence_study.numeric_data import DATA,rank

NAME = 'indices'
DIR = RUN/NAME
DESIGN = 'docs/EVIDENCE_INDEX.md'
SOURCES = [DESIGN,*measure.FILES,'direct_study/overlap.py','direct_study/external.py',
           'direct_study/metrics.py','scripts/select_news_structure_validation.py',
           *['evidence_study/'+f+'.py' for f in ('annual_trial','extensions','numeric_data','redact',
            'quantities','supplement_score','index_data','index_score','index_run')]]
BEFORE = [PUBLIC/(name+'_cases.json') for name in ('news','supplement','reading')]
RESULTS = PUBLIC/'index_cases.json'
METRICS = PUBLIC/'index_metrics.json'


def ready(create=False):
    require(sha(ROOT/DESIGN)=='15fdc7a21ce98ff46811aff4d7914f846c69613f434c9ac7d4c02e5d12e0ef36',
            'Index protocol changed')
    items,lookup = prepare()
    require(len(items)==3452 and
            object_sha(items)=='8315f9118b817f9bb1f897a053a41a5f47816fe5c53e764f65f31f8d4cb2354c' and
            object_sha(lookup)=='2ebf8ed1c544af705f73fc78313ca3219616ac65a37821eff56db43c9f448534',
            'Unexpected input digest')
    spec = dict(code=bind(SOURCES),mapping=same(DIR/'mapping.json',lookup,create),
                sources=[sha(x) for x in BEFORE],cohort=sha(DATA/'manifest.json'),
                prior_diagnostic=sha(PUBLIC/'piece_metrics.json'))
    return measure.register(NAME,items,spec,create)


def export(index,old,new):
    initial = {r['id']:r for r in old}
    extra = {r['id']:r for r in new}
    require(len(initial)==len(old)==len(index) and set(initial)==set(index) and len(extra)==len(new)
            and set(extra)=={t for v in index.values() for t in v['arms'].values()},
            'Index predictions are incomplete')
    answers = []
    for k,v in sorted(index.items()):
        views = dict(R=initial[k],**{key:extra[sid] for key,sid in v['arms'].items()})
        def take(field):
            return {arm:item[field] for arm,item in views.items()}
        answers.append(dict(case=rank('anon',k)[:18],sizes=v['sizes'],D=take('baseline'),C=take('experimental'),
                            deferred=take('deferred_nli_pairs')))
    return answers


def predict(create=False):
    spec = ready()
    _,_,old,prior = measure.reconstruct('news')
    _,_,new,check = measure.reconstruct(NAME)
    results = export(read(DIR/'mapping.json'),old,new)
    return stamp(DIR/'predictions.lock.json',dict(spec=spec,original=prior,measurements=check,
                 outputs=same(DIR/'predictions.json',results,create)),create)


def score(rows):
    return summary(rows,*[read(p) for p in BEFORE])


def release(create=False):
    predictions = predict()
    rows = read(DIR/'predictions.json')
    result = score(rows)
    return stamp(DIR/'score.lock.json',dict(prior=predictions,sources=[sha(p) for p in BEFORE],
                 rows=same(RESULTS,rows,create),metrics=same(METRICS,result,create)),create)


def replay_public():
    return same(METRICS,score(read(RESULTS)))


if __name__=='__main__':
    extensions.cli(NAME,ready,predict,release,replay_public)
