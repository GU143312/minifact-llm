"""Only the original 1,100 training and 376 developer items are accessible here."""
import argparse
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key] = '1'

from direct_study.boundary import bind,stamp
from direct_study.common import BASE,inputs,object_sha,put,read,require,sha
from direct_study.contest import align
from direct_study.features import Bank
from direct_study.learner import out_of_fold,predict
from qa_study.base import DATA,DEV,OLD,REPORT
from qa_study.data import FILES as DATA_CODE
from qa_study import empty
from qa_study.rules import CORE,ablated,choose,dev_metrics,features,prediction
from transfer_study.base import old_lock
from transfer_study.release import compact,write_once

COHORT = '5ca3cdf87e4333bcfb536029a5d369172986570e74b40e18d3fda2fdf72e80d9'
FILES = ['qa_study/'+s+'.py' for s in ('develop','empty','rules')]
FILES += ['tests/test_qa_method.py','transfer_study/release.py','transfer_study/base.py',
          'direct_study/boundary.py','direct_study/readings.py','direct_study/reader.py',
          'direct_study/learner.py','direct_study/features.py','direct_study/contest.py']


def setup(create=False):
    old = old_lock()
    require(sha(DATA/'manifest.json')==sha(REPORT/'cohort.json')==COHORT and
            read(DATA/'manifest.json')['code']==bind(DATA_CODE) and
            old['plan']['recipe']==dict(signals=['Q4','R4','NLI'],hidden=list(CORE))
            and old['winner']=='Q4+R4+NLI_state/fallback','C or input protocol changed')
    fixed = dict(code=bind(FILES),prior=sha(BASE/'choice.json'),cohort=COHORT,
                 prior_development=sha(BASE/'development/base/dev.json'),
                 two_reads={s:sha(BASE/(s+'.json')) for s in CORE})
    return stamp(DEV/'protocol.json',fixed,create)


def opened(stage):
    require(stage in ('fit','dev'),'Development only')
    rows = inputs(stage)
    groups,truth = align(stage,[r['id'] for r in rows])
    use = [i for i,v in enumerate(groups) if v=='av']
    require(len(use)==(200 if stage=='fit' else 56),'QA source changed')
    return [rows[i] for i in use],use,(groups,truth)


def measure():
    registration = setup()
    empty.run([(DEV/stage/'blank',opened(stage)[0],registration) for stage in ('fit','dev')])
    require(registration==setup(),'Protocol changed during measurement')


def panel(stage,protocol):
    rows,ix,labels = opened(stage)
    reader = Bank(stage,OLD,CORE)
    z,_,proof = empty.load(DEV/stage/'blank',rows,protocol)
    ids = [r['id'] for r in rows]
    require(ids==[reader.ids[i] for i in ix],'Measurement association drift')
    full = reader.blocks(old_lock()['plan']['recipe'])
    origin = {k:mat[ix] for k,mat in full.items()}
    design = {k:features(origin,z,k) for k in ('B','W','E')}
    return dict(ids=ids,ix=ix,groups=[labels[0][i] for i in ix],full_labels=labels,full_ids=reader.ids,
                truth=[labels[1][i] for i in ix],all=full,D=[reader.values['D'][i]['pred'] for i in ix],
                design=design,proof=dict(blank=proof,full=reader.hashes))


def produce(protocol):
    pooled = old_lock()
    train,dev = (panel(s,protocol) for s in ('fit','dev'))
    z,folds,model = out_of_fold(train['all'],train['full_ids'],*train['full_labels'])
    require(model==pooled['model'] and object_sha(z.tolist())==pooled['plan']['oof_digest'],
            'Original C or folds were not reproduced')
    oof,held,heads = dict(C=z[train['ix']]),dict(C=predict(dev['design']['W'],model)),{}
    previous = read(BASE/'development/base/dev.json')
    ref = previous['scores'][pooled['plan']['estimator']]
    require(dev['full_ids']==previous['ids'] and held['C'].tolist()==[ref[i] for i in dev['ix']] and
            dev['D']==[previous['predictions']['D'][i] for i in dev['ix']] and
            prediction('C',held,dev['D'])==[previous['predictions'][pooled['winner']][i] for i in dev['ix']],
            'Previous development input or decision changed')
    for m in ('B','W','E'):
        scores,idx,head = out_of_fold(train['design'][m],train['ids'],train['groups'],train['truth'])
        require(idx.tolist()==folds[train['ix']].tolist(),'Fold membership changed')
        oof[m],held[m],heads[m] = scores,predict(dev['design'][m],head),head
    put(DEV/'heads.json',heads)
    preds = {}
    for name,p,scores in [('oof',train,oof),('dev',dev,held)]:
        predictions = {k:prediction(k,scores,p['D']) for k in ('C','B','W','E','WE','CE')}
        preds[name] = dict(ids=p['ids'],D=p['D'],predictions=predictions,
                           scores={k:v.tolist() for k,v in scores.items()},audit=p['proof'])
    put(DEV/'predictions.json',preds)
    meta = dict(training=sha(DEV/'heads.json'),cases=sha(DEV/'predictions.json'),protocol=protocol,
                folds=object_sha(folds[train['ix']].tolist()))
    lock = stamp(DEV/'predictions.lock.json',meta,True)
    cases = []
    for name,p in [('oof',train),('dev',dev)]:
        for i,t in enumerate(p['truth']):
            scores = {k:v[i] for k,v in preds[name]['scores'].items()}
            cases.append(dict(stage=name,D=p['D'][i],truth=t,**scores))
    cases.sort(key=lambda r:(r['stage'],r['C']))
    return cases,lock,heads


def develop():
    protocol = setup()
    rows,lock,heads = produce(protocol)
    require(setup()==protocol,'Fit protocol changed')
    scores = dev_metrics(rows)
    decision = choose(scores)
    name = decision['winner']
    selected = {k:heads[k] for k in name or '' if k!='C'}
    write_once(REPORT/'development_scores.json',compact(rows))
    record = dict(protocol=protocol,predictions=lock,metrics=scores,**decision,head=object_sha(selected),
                  rows=sha(REPORT/'development_scores.json'),requires_blank=ablated(name),
                  cohort=COHORT,saved=read(DEV/'predictions.lock.json')['utc'])
    stamp(DEV/'choice.json',dict(**record,model=selected),True)
    put(REPORT/'development.json',dict(**record,choice=sha(DEV/'choice.json'),
                                      registered=read(DEV/'protocol.json')['utc'],
                                      utc=read(DEV/'choice.json')['utc']))
    for panel,stats in scores.items():
        for m,v in stats.items():
            print(panel,m,*[v[k] for k in ('correct','strict','missed','fp','abstain')])
    print('Selected:',selected_head()['winner'])


def selected_head():
    protocol = setup()
    evidence = read(REPORT/'development.json')
    selected = read(DEV/'choice.json')
    lock = read(DEV/'predictions.lock.json')
    old = read(DEV/'heads.json')
    stats = dev_metrics(read(REPORT/'development_scores.json'))
    picked = choose(stats)
    name = picked['winner']
    chosen = {m:old[m] for m in name or '' if m!='C'}
    require(sha(DEV/'choice.json')==evidence['choice'] and selected['model']==chosen
            and selected['head']==object_sha(chosen) and selected['cohort']==COHORT
            and selected['protocol']==lock['protocol']==protocol
            and selected['predictions']==sha(DEV/'predictions.lock.json') and
            lock['cases']==sha(DEV/'predictions.json') and lock['training']==sha(DEV/'heads.json')
            and all(selected[k]==v for k,v in picked.items()) and stats==selected['metrics']
            and selected['requires_blank']==ablated(name) and
            selected['rows']==sha(REPORT/'development_scores.json') and
            all(evidence[k]==v for k,v in selected.items() if k!='model'),'Selected QA rule drift')
    return selected


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','blank','develop','verify'))
    mode = p.parse_args().mode
    if mode=='register':
        print(setup(True))
    elif mode=='blank':
        measure()
    elif mode=='develop':
        develop()
    else:
        print('Current selection',selected_head()['winner'])
