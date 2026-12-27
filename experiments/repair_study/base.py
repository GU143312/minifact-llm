"""Reproduce reference readers without labels. Every verification is read-only."""
from argparse import ArgumentParser
from record_study import search, passages, pairs, select, inputs, signals, reader, local_baseline
from .routing import workspace
from .shared import RUN, GROUPS, OUT, code, need, stamp, sha, original, locked
from . import sample

METHOD=OUT/'BASE.md'
OPS=('index','search','windows','bge','choose','xnli','baseline','newer','features')


def run(name,op,make):
    with workspace():
        if op=='index':
            need(name=='both','Common plan')
            return stamp(RUN/'plan.json',dict(prior=original(),code=code('base.py','routing.py','sample.py'),
                         inputs=sample.get(GROUPS[0])[1],method=sha(METHOD)),make)
        info,_=locked(RUN/'plan.json')
        need(sha(METHOD)==info['method'] and sample.get(GROUPS[0])[1]==info['inputs'],'Input drift')
        if op in ('search','windows'):
            need(name=='both','Shared retrieval')
            return (search.run if op=='search' else passages.windowed)(make)
        if op=='choose':
            need(name in GROUPS,'Unknown group')
            return select.run(name,make)
        need(name.isidentifier() and (RUN/'inputs'/name/'plan.json').is_file() or
             (op=='bge' and name in GROUPS),'Unknown model packet')
        if op in ('bge','xnli'):
            if name not in GROUPS:
                return signals.aux(name,op,make)
            items,sig=pairs.build(name)
            return pairs.compute(name,op,items,sig) if make else pairs.replay(name,op,items,sig)[1]
        if op=='baseline':
            return local_baseline.launch(name,make)
        if op=='newer':
            return reader.produce(name) if make else reader.collect(name)[1]
        if op=='features':
            return signals.features(name,make)
        raise ValueError('Unknown action')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('name')
    cli.add_argument('operation',choices=OPS)
    cli.add_argument('action',choices=('create','verify'))
    a=cli.parse_args()
    print(run(a.name,a.operation,a.action=='create'))
