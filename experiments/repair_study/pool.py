"""Forty hits from each of two retrievers. Use the prior, exact-score caches if available."""
from argparse import ArgumentParser
from contextlib import contextmanager,nullcontext
from record_study import pairs,search,focus
from .routing import workspace
from .shared import RUN, GROUPS, TRAIN, need, keyed, locked, sha

CACHED=('earlier','recent')
GENERATE=('fit','cal',*GROUPS)


@contextmanager
def context(name):
    need(name in TRAIN+GROUPS,'Unknown sample')
    old=focus.FOLDER,focus.RESULT,pairs.OUTPUT
    try:
        with (workspace() if name in GROUPS else nullcontext()):
            if name not in CACHED:
                focus.FOLDER=RUN/'extended'
                pairs.OUTPUT=RUN/'runs'
            focus.RESULT=search.RESULT
            yield
    finally:
        focus.FOLDER,focus.RESULT,pairs.OUTPUT=old


def pool(name):
    with context(name):
        rows,receipt=focus.pool(name)
        q,ranks,search_id=search.ranking(name)
        labels=keyed(q)
        need(locked(focus.FOLDER/name/'plan.json')[0]['upstream']==search_id and
             keyed(rows).keys()==labels.keys(),'Unexpected retrieval parent')
        for v in rows:
            need(labels[v['id']]['text']==v['text'] and
                 set(keyed(v['passages'],'doc'))<=set(focus.wider(ranks[v['id']])),
                 'Mismatched material')
        return rows,ranks,receipt


def scores(name,make=False):
    need(not make or name in GENERATE,'Previous study is read-only')
    records,_,proof=pool(name)
    texts=[(v['text'],p['text']) for v in records for p in v['passages']]
    with context(name):
        if make:
            return pairs.compute('wide_'+name,'bge',texts,proof)
        return pairs.replay('wide_'+name,'bge',texts,proof)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=TRAIN+GROUPS)
    p.add_argument('action',choices=('create','verify','score','check'))
    a=p.parse_args()
    if a.action in ('create','verify'):
        need(a.name in GENERATE,'Do not rebuild the previous sample')
        with context(a.name):
            print(focus.generate(a.name,a.action=='create'))
    elif a.action=='score':
        print(scores(a.name,True))
    else:
        print(scores(a.name)[1])
