"""Negative controls and evidence ablations on existing cases. The primary endpoint is diagnostic."""
from direct_study.boundary import bind,stamp
from direct_study.common import read,require,sha
from evidence_study import extensions,measure
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC
from evidence_study.piece_data import DIR,FILES,NAME,prepare,seal
from evidence_study.piece_score import MODELS,references,summary

REPORTS = [PUBLIC/(p+'_cases.json') for p in ('diagnostic','news','reading')]
CASES = PUBLIC/'piece_cases.json'
METRICS = PUBLIC/'piece_metrics.json'
SOURCES = [*FILES,*measure.FILES,*['evidence_study/'+p+'.py' for p in
           ('pieces','piece_score','extensions','annual_trial')]]


def ready(create=False):
    config = dict(code=bind(SOURCES),plans=prepare(),marks=seal(),known=[sha(f) for f in REPORTS[:2]])
    rows = read(DIR/'planned.json')
    require(len(rows)==1954,'Study size changed')
    return measure.register(NAME,rows,config,create)


def predict(create=False):
    intro = ready()
    rows,_,base,pre = measure.reconstruct(NAME)
    info = read(DIR/'mapping.json')
    measurements = {r['id']:r for r in base}
    require(set(measurements)=={v for item in info.values() for v in item['views'].values() if v} and
            len(rows)==len(measurements),'Missing or unmatched input')
    answers = {}
    for k,item in info.items():
        answers[k] = {m:{a:measurements[v][key] for a,v in item['views'].items() if v}
                      for m,key in zip(MODELS,('baseline','experimental'),strict=True)}
    return stamp(DIR/'predictions.lock.json',dict(setup=intro,signals=pre,
                 predictions=same(DIR/'predictions.json',answers,create),n=len(answers)),create)


def export(info,parts,links,ratings,frame):
    require(set(parts)==set(info)==set(frame) and set(links)==set(ratings),'Unmatched judgments')
    reduced = {tuple(v):ratings[k]['relation'] for k,v in links.items()}
    require(len(reduced)==len(ratings)==226,'Incomplete single-item readings')
    result = []
    for k,x in sorted(info.items()):
        raw = frame[k]
        require(raw['panel']==x['panel'],'Panel mismatch')
        outputs = {m:{view:(parts[k][m][view] if ident else raw['raw'][m])
                      for view,ident in x['views'].items()} for m in MODELS}
        marks = [reduced[k,i] for i in range(1,x['n']+1)] if x['refs'] and x['n']>1 else []
        result.append(dict(case=k,panel=x['panel'],truth=raw['truth'],relation=raw['relation'],
                           n=x['n'],donor=x['donor'],refs=x['refs'],results=outputs,single=marks))
    return result


def release(create=False):
    lock = predict()
    docs = [read(x) for x in REPORTS]
    values = export(*[read(DIR/(s+'.json')) for s in ('mapping','predictions','keys','marks')],references(*docs))
    return stamp(DIR/'score.lock.json',dict(seal=lock,references=[sha(x) for x in REPORTS],
                 cases=same(CASES,values,create),metrics=same(METRICS,summary(values,*docs),create)),create)


def replay_public():
    return same(METRICS,summary(read(CASES),*[read(x) for x in REPORTS]))


if __name__=='__main__':
    extensions.cli(NAME,ready,predict,release,replay_public)
