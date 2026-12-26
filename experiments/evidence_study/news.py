"""Choice -> evaluation access -> frozen predictions -> scoring. Replays never refit on test data."""
from argparse import ArgumentParser

from direct_study.boundary import bind, stamp
from direct_study.common import ROOT, object_sha, put, read, require, sha
from direct_study.predict import BUNDLE
from evidence_study import measure
from evidence_study.base import PUBLIC, RUN
from evidence_study.news_score import report
from evidence_study.numeric_data import DATA, get_rows, key_for, rank
from evidence_study.readout import apply, develop

PAPER = 'docs/EVIDENCE_NEWS_DESIGN.md'
PAPER_SHA = '1b1991298d057437a3e57811cf00e8d012412845b2774c2bd7454d9bd8bb0829'
CODE = [PAPER,*measure.FILES,'evidence_study/numeric_data.py','evidence_study/quantities.py',
        'evidence_study/alignment.py','evidence_study/readout.py','evidence_study/news_score.py',
        'evidence_study/news.py','direct_study/metrics.py','direct_study/learner.py',
        'accuracy_study/statistics.py']
TRAIN, TEST = RUN/'development',RUN/'news'
PUBLIC_INFO = PUBLIC/'news_design.json'
CASES = PUBLIC/'news_cases.json'
SUMMARY = PUBLIC/'news_metrics.json'
LOCK = TRAIN/'choice.lock.json'
MODEL = TRAIN/'heads.json'


def emit(path,data,create):
    if create:
        put(path,data)
    require(read(path)==data,'Different artifact '+path.name)


def fit(create=False):
    require(sha(ROOT/PAPER)==PAPER_SHA,'Protocol changed')
    measure.dev()
    docs,x,base,replay = measure.reconstruct('development')
    keys = key_for('fit')+key_for('dev')
    info,model,rows = develop(docs,x,base,keys)
    n = sum(k['panel']=='fit' for k in keys)
    require(n==796 and len(keys)-n==262 and
            apply(docs[n:],{k:v[n:] for k,v in x.items()},base[n:],model)==rows[n:],
            'Dev predictions not reproducible')
    emit(TRAIN/'development.rows.json',rows,create)
    emit(MODEL,model,create)
    emit(PUBLIC_INFO,info,create)
    record = dict(data=sha(DATA/'manifest.json'),measurements=replay,code=bind(CODE),head=sha(BUNDLE),
                  fit=sha(MODEL),protocol=sha(PUBLIC_INFO),selected=info['selection'],
                  eligible=info['development_eligible'],cases=object_sha(rows))
    return stamp(LOCK,record,create)


def choice():
    x = read(LOCK)
    require(x['data']==sha(DATA/'manifest.json') and x['measurements']==sha(TRAIN/'DC.lock.json')
            and x['code']==bind(CODE) and x['head']==sha(BUNDLE) and x['fit']==sha(MODEL) and
            x['protocol']==sha(PUBLIC_INFO) and x['cases']==sha(TRAIN/'development.rows.json'),
            'Refusing to open new data after a change in design')
    info = read(PUBLIC_INFO)
    require((info['selection'],info['development_eligible'])==(x['selected'],x['eligible']),
            'Unexpected selection')
    return sha(LOCK)


def ready(create=False):
    tag = choice()
    return measure.register('news',get_rows('new'),dict(choice=tag,stage='one_shot'),create)


def predict(create=False):
    access = ready()
    docs,signals,base,seal = measure.reconstruct('news')
    predictions = apply(docs,signals,base,read(MODEL))
    emit(TEST/'predictions.json',predictions,create)
    return stamp(TEST/'predictions.lock.json',
                 dict(access=access,dc=seal,predictions=object_sha(predictions),choice=choice()),create)


def release(create=False):
    signed = predict()
    pred = read(TEST/'predictions.json')
    evaluation = {x['id']:x for x in key_for('new')}
    labels = []
    for p in pred:
        sid = p['id']
        ref = evaluation[sid]
        labels.append(dict(case=rank('anon',sid)[:18],panel=ref['panel'],publisher=rank('site',ref['publisher'])[:16],
                           group=ref['group'],truth=ref['verdict'],**{k:v for k,v in p.items() if k!='id'}))
    emit(CASES,labels,create)
    emit(SUMMARY,report(labels,read(PUBLIC_INFO)),create)
    return stamp(TEST/'score.lock.json',dict(predictions=signed,cohort=sha(DATA/'manifest.json'),
                                              cases=sha(CASES),metrics=sha(SUMMARY)),create)


def replay(public=False):
    if not public:
        require(fit()==choice(),'Selection replay failed')
        release()
    require(read(SUMMARY)==report(read(CASES),read(PUBLIC_INFO)),'Public news replay failed')
    return sha(SUMMARY)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['fit','confirm','ready','predict','release','verify','public'])
    mode = cli.parse_args().mode
    if mode in ('public','verify'):
        print(replay(mode=='public'))
    elif mode in ('fit','confirm'):
        print(fit(mode=='fit'))
        config = read(PUBLIC_INFO)
        print('selection',config['selection'],config['development_eligible'],config['cuts'])
        for name,stats in config['dev'].items():
            print('dev',name,stats['correct'],stats['strict'],stats['missed'],stats['fp'])
    else:
        print({'ready':ready,'predict':predict,'release':release}[mode](True))
