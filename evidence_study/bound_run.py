"""Repeat a reference-binding exercise on the authors' synthetic variants. Never fit on TSVer."""
from collections import Counter
import json

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,ROOT,object_sha,read,require,sha
from evidence_study import binding,extensions,measure,series_run
from evidence_study.annual import unpack
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.bound_score import summary
from evidence_study.catalog import aliases,lookup,retrieve
from evidence_study.series_data import LABELS,TS,date_iso,rank,source
from evidence_study.series_solver import solve
from evidence_study.sources import verify_series

NAME = 'transformed'
DIR = RUN/NAME
PLAN = 'docs/EVIDENCE_REFERENCE.md'
SIGN = 'e5341c6afe69f962f9e02ccf66ebf5059a58bc09b289871f12b8d5c108b6142e'
CODE = [PLAN,*series_run.FILES,*measure.FILES,*['evidence_study/'+f+'.py' for f in (
        'annual','annual_trial','quantities','arithmetic','catalog','binding','period','reference',
        'extensions','bound_score','bound_run')]]
CASES = PUBLIC/'reference_cases.json'
METRICS = PUBLIC/'reference_metrics.json'
DESIGN = PUBLIC/'reference_design.json'


def synthetic(part,answers=False):
    require(part in ('dev','test') and (not answers or part=='test' and
            (DIR/'predictions.lock.json').is_file()),'Access to targets before prediction lock')
    rows = []
    with (TS/'synthetic'/('synthetic_'+part+'.jsonl')).open(encoding='utf8') as f:
        for i,line in enumerate(f):
            row = json.loads(line)
            text,when = row['Claim'],date_iso(row['Date'])
            sid = 'K-'+rank('authors',part,i,text,when)[:18]
            if answers:
                rows.append((sid,row['Verdict']))
            else:
                rows.append((sid,text,when))
    require(len(rows)=={'dev':100,'test':300}[part],'Wrong author split')
    return rows


def evaluate(doc,series):
    bound = binding.solve(doc,aliases(doc['text']),rounded=True)
    old = solve(doc)
    return dict(legacy=old['verdict'],legacy_reason=old['reason'],explicit=bound['verdict'],
                explicit_reason=bound['reason'],points=len(unpack(doc)),series=series)


def project(part):
    docs,answers = [],{}
    for sid,text,when in synthetic(part):
        doc,_,keys = retrieve(sid,text,when)
        docs.append(doc)
        answers[sid] = evaluate(doc,len(keys))
    require(len(answers)==len(docs),'Duplicate variant')
    return docs,answers


def register(create=False):
    require(sha(ROOT/PLAN)==SIGN,'Specification changed')
    archives = verify_series()
    dev,tests = project('dev')
    match = [set(lookup(r['Claim']))==set(r['TimeSeries']) for r in source('dev')]
    info = dict(real_dev=len(match),same_series_set=sum(match),transformed_dev=len(dev),
                observation=sum(bool(r['points']) for r in tests.values()),
                explicit=dict(Counter(r['explicit_reason'] for r in tests.values())),
                dev=object_sha([dev,tests]),older=sha(series_run.DIR/'score.lock.json'))
    return stamp(DIR/'protocol.json',dict(sources=bind(CODE),tsver=archives,
                  development=same(DESIGN,info,create)),create)


def ready(create=False):
    protocol = register(create)
    docs,cols = project('test')
    prior = read(series_run.DIR/'original.json')
    by = {x['id']:x['series_count'] for x in read(series_run.DIR/'key.json')}
    old = {x['id']:evaluate(x,by[x['id']]) for x in prior}
    require(len(old)==len(prior)==280,'Historical count changed')
    config = dict(protocol=protocol,old=same(DIR/'prior.json',old,create),
                  new=same(DIR/'rules.json',cols,create))
    return measure.register(NAME,docs,config,create)


def predict(create=False):
    access = ready()
    _,_,fresh,sig = measure.reconstruct(NAME)
    _,_,previous,base = measure.reconstruct('series')
    known = {r['id']:r for r in previous}
    predictions = {}
    for kind,stem,table in (('transformed','rules',{r['id']:r for r in fresh}),('replay','prior',known)):
        for sid,r in read(DIR/(stem+'.json')).items():
            measured = table[sid]
            predictions[sid] = dict(**r,kind=kind,D=measured['baseline'],C=measured['experimental'],
                                    skips=measured['deferred_nli_pairs'])
    require(len(predictions)==580,'Missing or repeated case')
    return stamp(DIR/'predictions.lock.json',dict(access=access,signals=sig,prior=base,
                predictions=same(DIR/'predictions.json',predictions,create)),create)


def release(create=False):
    pre = predict()
    reference = {s['id']:s['truth'] for s in read(series_run.DIR/'key.json')}
    references = {k.casefold():v for k,v in LABELS.items()}
    references.update({'true':T,'false':F,'not enough info':U,'not enough information':U})
    for k,y in synthetic('test',answers=True):
        require(y.strip().casefold() in references,'Unrecognized category: '+str(y)[:48])
        reference[k] = references[y.strip().casefold()]
    cases = [dict(case=rank('public',sid)[:18],**r,truth=reference[sid])
             for sid,r in read(DIR/'predictions.json').items()]
    return stamp(DIR/'score.lock.json',dict(seal=pre,cases=same(CASES,cases,create),
             results=same(METRICS,summary(cases,read(series_run.CASES)),create)),create)


def replay_public():
    return same(METRICS,summary(read(CASES),read(series_run.CASES)))


if __name__=='__main__':
    extensions.cli(NAME,ready,predict,release,replay_public)
