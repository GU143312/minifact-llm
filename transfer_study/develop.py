"""Fit on previously open material. Lock trial-level decisions before scoring against development."""
import argparse
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'

from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,object_sha,put,read,require,sha
from direct_study.contest import align
from direct_study.learner import out_of_fold,predict
from transfer_study.base import HERE,PREVIOUS,REPORT,old_lock,start
from transfer_study.panels import DIR,FILES
from transfer_study.rules import PLANS,RULES,calibrate,choose,consumed,decide,table,two_questions
from transfer_study.signals import development

SEALED = 'a2a1a3cb8d5ffcb5e46f7a07a2c0ba015550b8e22433d3ca4c809661fbe6e109'
SOURCES = ['transfer_study/'+s+'.py' for s in ('rules','signals','develop')]
SOURCES += ['docs/TRANSFER_SELECTION.md','tests/test_transfer_development.py']
DEV = HERE/'development'


def design(create=False):
    sample = read(DIR/'manifest.json')
    require(sample['design']==start() and sha(DIR/'manifest.json')==SEALED and
            sample['code']==bind(FILES) and sample==read(REPORT/'cohort.json'), 'Sample registry drift')
    ref = dict(sample=SEALED,rules=bind(SOURCES),prior=sha(PREVIOUS/'choice.json'),
               reader=sample['design'],groups=list(PLANS),policies=list(RULES))
    return stamp(DEV/'protocol.json',ref,create)


def fit_matrix(registration):
    old = old_lock()
    train = development('fit')
    labels = align('fit',train.ids)
    params,decisions,details,folds = {},{},{},None
    for g in PLANS:
        z,ix,model = out_of_fold(train.blocks(g),train.ids,*labels)
        if folds is None:
            folds = ix.tolist()
        require(folds==ix.tolist(),'Unmatched folds')
        if g=='old':
            require(model==old['model'] and object_sha(z.tolist())==old['plan']['oof_digest'],
                    'Original fit not reproduced')
        params[g] = model
        for policy in RULES:
            rule,score = calibrate(policy,z,*train.answers(),*labels)
            name = g+'/'+policy
            decisions[name] = dict(group=g,decision=rule,needs=consumed(g,policy))
            details[name] = dict(fold_scores=object_sha(z.tolist()),**score)
    data = dict(plans=decisions,models=params,folds=folds,details=details,protocol=registration)
    return data,put(DEV/'fit.json',data)


def development_predictions(fitted,hashfit):
    old = old_lock()
    dev = development('dev')
    c,prior = dev.frozen(old)
    prev = read(PREVIOUS/'development/base/dev.json')
    d,p,x = dev.answers()
    require(d==prev['predictions']['D'] and c==prev['predictions'][old['winner']] and
            dev.ids==prev['ids'] and prior.tolist()==prev['scores'][old['plan']['estimator']],
            'Previous control changed')
    pred = dict(D=d,C=c,two_questions=two_questions(p,x))
    scores = {g:predict(dev.blocks(g),model).tolist() for g,model in fitted['models'].items()}
    for name,spec in fitted['plans'].items():
        pred[name] = decide(scores[spec['group']],d,p,x,**spec['decision'])
    value = dict(fit=hashfit,ids=dev.ids,predictions=pred,scores=scores)
    artifact = put(DEV/'predictions.json',value)
    seal = stamp(DEV/'predictions.lock.json',dict(file=artifact),True)
    return value,seal


def compare():
    reg = design()
    fitted,hashfit = fit_matrix(reg)
    print('Fitted',len(fitted['plans']),'rules on the prior 1100 only',flush=True)
    trials,seal = development_predictions(fitted,hashfit)
    panels,truth = align('dev',trials['ids'])
    stats = {k:table(panels,truth,pred) for k,pred in trials['predictions'].items()}
    selection = choose(stats)
    require(reg==design(),'Selection code changed')
    exported = dict(protocol=reg,predictions=seal,results=stats,plans=fitted['plans'],
                    training=fitted['details'],**selection)
    result = stamp(DEV/'comparison.json',exported,True)
    put(REPORT/'development.json',read(DEV/'comparison.json'))
    for name,group in stats.items():
        print(name,*[[a[k] for k in ('correct','strict','missed','fp','abstain')]
                     for a in group.values()],flush=True)
    print('Eligible in order:',selection['qualified'],flush=True)
    if selection['winner']:
        winner = selection['winner']
        chosen = fitted['plans'][winner]
        config = dict(comparison=result,protocol=reg,winner=winner,sample=SEALED,**chosen)
        head = fitted['models'][chosen['group']]
        digest = stamp(HERE/'winner.json',dict(**config,model=head),True)
        put(REPORT/'selection.json',dict(**config,head_sha256=object_sha(head),selection_sha256=digest,
                                         coefficients=len(head['beta']),utc=read(HERE/'winner.json')['utc']))
        print('Sealed',winner,chosen,digest)
    return selection


def winner():
    protocol = design()
    result = read(DEV/'comparison.json')
    config = read(HERE/'winner.json')
    fit = read(DEV/'fit.json')
    selected = choose(result['results'])
    name = selected['winner']
    require(name and name==config['winner']==result['winner'] and
            selected['qualified']==result['qualified'] and config['protocol']==protocol==result['protocol']
            and result['predictions']==stamp(DEV/'predictions.lock.json',dict(file=sha(DEV/'predictions.json')))
            and read(DEV/'predictions.json')['fit']==sha(DEV/'fit.json')
            and config['comparison']==sha(DEV/'comparison.json')
            and config['sample']==SEALED and read(REPORT/'development.json')==result
            and read(REPORT/'selection.json')['selection_sha256']==sha(HERE/'winner.json'),
            'Original development selection not intact')
    item = fit['plans'][name]
    require(all(config[k]==v for k,v in item.items()) and config['model']==fit['models'][item['group']],
            'Parameters changed')
    return config


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','compare','verify'))
    flag = p.parse_args().mode
    if flag=='register':
        print(design(True))
    elif flag=='compare':
        compare()
    else:
        print(winner()['winner'])
