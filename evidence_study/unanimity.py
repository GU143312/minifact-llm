"""Count reversals of three unanimous explicit readings, including costs on the full denominator."""
from argparse import ArgumentParser
from collections import Counter
from math import fsum,isclose

from direct_study.boundary import bind,stamp
from direct_study.common import T,F,U,ROOT,read,require,sha
from direct_study.learner import decide
from evidence_study import channels,measure,supplement
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,CASES,RUN
from evidence_study.numeric_data import rank

PAPER = 'docs/EVIDENCE_UNANIMITY.md'
PLAN = '9891f4f5811ead3642abc936f42c688dfa488a962ae446df281606bce637593f'
FILES = [PAPER,'evidence_study/unanimity.py','evidence_study/channels.py','evidence_study/supplement.py',
         'direct_study/learner.py']
SIGNALS = PUBLIC/'unanimity_cases.json'
REPORT = PUBLIC/'unanimity_metrics.json'
BINARY = (T,F)
OPTIONS = (T,F,U)


def blueprint(create=False):
    require(sha(ROOT/PAPER)==PLAN,'Protocol drift')
    return stamp(CASES/'unanimity.plan.json',dict(code=bind(FILES),original=sha(channels.OUTPUT),
              news=sha(RUN/'news/score.lock.json'),supplement=sha(supplement.DIR/'input.lock.json')),create)


def measurement():
    from direct_study.predict import current_head
    head = current_head()
    def fetch(name):
        docs,x,_,sig = measure.reconstruct(name)
        return {row['id']:c for row,c in zip(docs,channels.channels(x,head['model']),strict=True)},sig
    current,pre = fetch('news')
    prior = {r['case']:{k:v for k,v in r.items() if k!='case'} for r in read(channels.OUTPUT)}
    extras = []
    for sid,r in current.items():
        key = rank('anon',sid)[:18]
        if key in prior:
            require(r==prior[key],'Changed main reading')
        else:
            extras.append(dict(case=key,**r))
    with supplement.registered():
        after,post = fetch(supplement.NAME)
    more = []
    for sid,r in read(supplement.DIR/'mapping.json').items():
        if r['n']:
            more.append(dict(case=rank('anon',sid)[:18],**after[r['arms']['full']]))
    return dict(extra=extras,updated=more),[pre,post]


def link(x,y,d,c,source):
    require(set(x)=={'case','score','bias','values','votes','missing'} and len(x['votes'])==3
            and set(x['votes'])<=set(OPTIONS) and len(x['values'])==len(channels.CONDITIONS) and
            type(x['missing']) is bool and (not x['missing'] or x['votes'][2]==U)
            and y in BINARY and d in OPTIONS and c in OPTIONS,'Invalid readings')
    z = x['score']
    require(isclose(fsum(x['values'])+x['bias'],z,rel_tol=0,abs_tol=1e-10),'Contribution drift')
    scores = [z]+[z-t for t in x['values']]
    answers = decide(scores,[d]*len(scores),'fallback',-.05,.20)
    require(c==answers[0],'Original result changed')
    verdict = x['votes'][0] if len(set(x['votes']))==1 and x['votes'][0] in BINARY else None
    opposite = verdict is not None and c!=verdict and (z<=-.05 or z>.20)
    return dict(case=x['case'],y=y,D=d,C=c,where=source,unanimous=verdict,
                amended=verdict if opposite else c,edited=dict(zip(channels.CONDITIONS,answers[1:])))


def panel(rows):
    def count(label):
        return dict(n=len(rows),positive=sum(r['y']==T for r in rows),
                    correct=sum(r[label]==r['y'] for r in rows),
                    fp=sum(r[label]==F and r['y']==T for r in rows),
                    strict=sum(r[label]==T and r['y']==F for r in rows),
                    missed=sum(r[label]!=F and r['y']==F for r in rows))

    def section(v):
        pool = [r for r in rows if r['unanimous']==v]
        selected = [r for r in pool if r['C']!=r['amended']]
        return dict(same=len(pool),opposite=len(selected),matches_label=sum(r['y']==v for r in selected),
                    by_source=dict(Counter(r['where'] for r in selected)),
                    baseline=dict(Counter(r['D'] for r in selected)),
                    edits={k:dict(Counter(r['edited'][k] for r in selected)) for k in channels.CONDITIONS},
                    changed=sorted(r['case'] for r in selected))
    return dict(original=count('C'),amended=count('amended'),agree_T=section(T),agree_F=section(F))


def index(rows,n):
    out = {r['case']:r for r in rows}
    require(len(out)==len(rows)==n,'Unexpected cohort or duplicate')
    return out


def summary(trace,prior,history,news,appendix):
    base = index(prior,1494)
    hist = index(history,1094)
    current = index(news,700)
    more = index(appendix,700)
    other = index(trace['extra'],300)
    updates = index(trace['updated'],436)
    require(set(base)==set(hist)|{k for k,v in current.items() if v['panel']=='main'} and
            set(other)=={k for k,v in current.items() if v['panel']=='extra'} and
            set(current)==set(more) and set(updates)=={k for k in more if more[k]['n']},'Frame error')
    sample = [link(base[k],r['truth'],r['D'],r['C'],r['panel']) for k,r in hist.items()]
    result = dict(history=panel(sample))
    for group in ('main','extra'):
        raw,full = [],[]
        for key,r in current.items():
            if r['panel']!=group:
                continue
            x = base[key] if key in base else other[key]
            require(abs(x['score']-r['margins']['C'])<=1e-10,'News margin drift')
            raw.append(link(x,r['truth'],r['results']['D'],r['results']['C'],r['group']))
            outcomes = more[key]['outputs']
            full.append(link(updates.get(key,x),r['truth'],outcomes['D']['full'],outcomes['C']['full'],r['group']))
        result[group] = panel(raw)
        result[group+'_full'] = panel(full)
    return result


def replay_public(create=False):
    return same(REPORT,summary(*(read(x) for x in [SIGNALS,channels.OUTPUT,channels.REFERENCES[0],
                                                   supplement.ORIGINAL,supplement.CASES])),create)


def release(create=False):
    plan = blueprint()
    before = sha(supplement.DIR/'score.lock.json')
    trace,proof = measurement()
    return stamp(CASES/'unanimity.lock.json',dict(plan=plan,source=before,measurements=proof,
                 trace=same(SIGNALS,trace,create),results=replay_public(create)),create)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['ready','release','verify','public'])
    mode = cli.parse_args().mode
    if mode=='public':
        print(replay_public())
    else:
        print(blueprint(True) if mode=='ready' else release(mode=='release'))
