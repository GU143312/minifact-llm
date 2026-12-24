"""Trace errors to the deterministic path and perform one-block-at-a-time interventions."""
from argparse import ArgumentParser
from collections import Counter
import math
import numpy as np

from direct_study.boundary import stamp,bind
from direct_study.common import ROOT,F,T,U,read,require,sha
from direct_study.learner import decide,predict,transform
from evidence_study import audit,measure
from evidence_study.annual_trial import same
from evidence_study.base import CASES,PUBLIC,RUN
from evidence_study.numeric_data import rank

PAPER = 'docs/EVIDENCE_CHANNELS.md'
PLAN = 'b9889d76daad5c4e8593459d18f1bf097a37dda69835d3db4dfe4a402c38c470'
FILES = [PAPER,'evidence_study/channels.py','direct_study/features.py','direct_study/learner.py',
         'transfer_study/signals.py','transfer_study/trial.py','qa_study/trial.py']
CONDITIONS = ('scores4','nli','hidden')
OUTPUT = PUBLIC/'channel_cases.json'
METRICS = PUBLIC/'channel_metrics.json'
REFERENCES = [PUBLIC/(s+'_cases.json') for s in ('diagnostic','news','reading')]


def vote(a,b):
    # First column = log P(true) - log P(false), second = log P(unknown) - maximum.
    return U if b>=0 or a==0 else T if a>0 else F


def joint(a,b,missing):
    if missing:
        return U
    c = 1-a-b
    require(min(a,b,c)>=-1e-6 and abs(max(a,b)-c)>1e-6,'Check numerical tie on NLI')
    return T if a>max(b,c) else F if b>max(a,c) else U


def channels(matrix,model):
    require(list(matrix)==list(model['normalization'])==['scores','Q4','R4'] and
            matrix['scores'].shape[1]==11,'Unexpected classifier')
    score = predict(matrix,model)
    standardized = np.hstack([transform(x,model['normalization'][k]) for k,x in matrix.items()])
    w = np.array(model['beta'])
    terms = np.column_stack([np.einsum('ij,j->i',standardized[:,i:j],w[i:j])
                             for i,j in ((0,4),(4,11),(11,len(w)))])
    require(np.allclose(score,terms.sum(axis=1)+model['intercept'],atol=1e-10,rtol=0),'Readout drift')
    for v,z,p in zip(matrix['scores'],score,terms,strict=True):
        yield dict(votes=[vote(*v[:2]),vote(*v[2:4]),joint(v[4],v[5],v[10])],
                   missing=bool(v[10]),bias=float(model['intercept']),values=p.tolist(),score=float(z))


def banks(head):
    from direct_study.features import Bank,basic
    from transfer_study import trial
    from qa_study import trial as qa
    from transfer_study.signals import Matrix
    plan = head['plan']['recipe']
    first = Bank('independent',['D',*plan['signals']],plan['hidden'])
    yield first.ids,first.blocks(plan)
    del first
    _,second = trial.matrix()
    yield second.ids,second.blocks('old')
    del second
    # Validate the existing measurements before composing a table of their original features.
    qa.commit()
    lock,rows = qa.packets()
    last = Matrix(rows)
    vals = read(qa.HERE/'NLI/records.json')['cases']
    last.values['NLI'] = [basic('NLI',r,vals[r['id']]) for r in rows]
    last.extend(qa.STAGE,qa.CORE,rows,lock)
    yield last.ids,last.blocks('old')


def collect():
    from direct_study.predict import current_head
    require(sha(ROOT/PAPER)==PLAN,'Plan drift')
    audit.prepare()
    audit.complete()
    head = current_head()
    index = {r['id']:r['case'] for r in read(CASES/'history.json')}
    ans = {}
    for ids,matrix in banks(head):
        for sid,x in zip(ids,channels(matrix,head['model']),strict=True):
            if sid in index:
                require(index[sid] not in ans,'Duplicate case')
                ans[index[sid]] = x
    docs,matrix,_,lock = measure.reconstruct('news')
    allowed = {r['case'] for r in read(REFERENCES[1]) if r['panel']=='main'}
    for doc,x in zip(docs,channels(matrix,head['model']),strict=True):
        key = rank('anon',doc['id'])[:18]
        if key in allowed:
            ans[key] = x
    return [dict(case=k,**v) for k,v in sorted(ans.items())],lock


def join(cases,history,current,marks):
    before = {r['case']:r['before'] for r in marks}
    base = {r['case']:dict(group='history',C=r['C'],D=r['D'],z=r['score'],y=r['truth'],reading=r['relation'])
            for r in history}
    for r in current:
        if r['panel']=='main':
            base[r['case']] = dict(group='news',C=r['results']['C'],D=r['results']['D'],
                              z=r['margins']['C'],y=r['truth'],reading=before[r['case']])
    require(len(cases)==len(base)==1494 and {r['case'] for r in cases}==set(base),'Frame changed')
    result = []
    for r in cases:
        b = base[r['case']]
        z = r['score']
        require(set(r)=={'case','score','bias','values','votes','missing'} and len(r['votes'])==3
                and set(r['votes'])<={T,F,U} and type(r['missing']) is bool and len(r['values'])==3
                and (not r['missing'] or r['votes'][2]==U)
                and math.isfinite(z) and abs(z-b['z'])<=1e-10 and
                abs(math.fsum(r['values'])+r['bias']-z)<=1e-10,'Score mismatch')
        answers = decide([z,*[z-x for x in r['values']]],[b['D']]*4,'fallback',-.05,.20)
        require(answers[0]==b['C'],'Decision drift')
        result.append(dict(**b,votes=r['votes'],missing=r['missing'],direct=z<=-.05 or z>.20,
                           edited=dict(zip(CONDITIONS,answers[1:]))))
    return result


def movements(rows):
    def counts(k):
        t = dict(gain=0,loss=0,wrong_to_unknown=0,changed=0,fp=0,strict=0,missed=0)
        for r in rows:
            y,v,x = r['y'],r['C'],r['edited'][k]
            t['gain'] += v!=y and x==y
            t['loss'] += v==y and x!=y
            t['wrong_to_unknown'] += v in (T,F) and v!=y and x==U
            t['changed'] += v!=x
            t['fp'] += y==T and x==F
            t['strict'] += y==F and x==T
            t['missed'] += y==F and x!=F
        return t
    return {k:counts(k) for k in CONDITIONS}


def evidence(rows):
    picked = [r for r in rows if r['direct']]
    matches = Counter(r['votes'].count(r['C']) for r in picked)
    return dict(n=len(rows),direct=len(picked),fallback=len(rows)-len(picked),
                votes_for_error=[matches[i] for i in range(4)],
                correct_view=sum(r['y'] in r['votes'] for r in picked),
                D_correct=sum(r['D']==r['y'] for r in picked),missing_joint=sum(r['missing'] for r in picked),
                all_unknown=sum(set(r['votes'])=={U} for r in picked),
                edited_direct=movements(picked))


def table(rows):
    def errors(y,p):
        sample = [r for r in rows if r['y']==y and r['C']==p]
        require(all(r['reading'] for r in sample),'Unreviewed error')
        return dict(all=evidence(sample),**{k:evidence([r for r in sample if r['reading']==k]) for k in 'SRIA'})
    return dict(n=len(rows),baseline_correct=sum(r['C']==r['y'] for r in rows),
                missing_joint=sum(r['missing'] for r in rows),
                edits=movements(rows),rejected=errors(T,F),approved=errors(F,T))


def summary(cases,history,current,marks):
    rows = join(cases,history,current,marks)
    return {k:table([r for r in rows if r['group']==k]) for k in ('history','news')}


def ready(create=False):
    rows,sig = collect()
    return stamp(CASES/'channels.lock.json',dict(code=bind(FILES),news=sig,history=sha(CASES/'history.json'),
                  cases=same(OUTPUT,rows,create)),create)


def release(create=False):
    value = ready()
    return stamp(CASES/'channel.score.json',dict(measurements=value,refs=[sha(f) for f in REFERENCES],
            out=same(METRICS,summary(read(OUTPUT),*[read(f) for f in REFERENCES]),create)),create)


def replay_public():
    return same(METRICS,summary(read(OUTPUT),*[read(f) for f in REFERENCES]))


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['ready','release','verify','public'])
    mode = cli.parse_args().mode
    if mode=='public':
        print(replay_public())
    else:
        print(ready(True) if mode=='ready' else release(mode=='release'))
