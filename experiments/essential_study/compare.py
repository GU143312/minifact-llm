"""Blind same-packet D and C with unchanged readers, signals and fitted head."""
from contextlib import contextmanager
import argparse
from evidence_study import measure
from retrieval_study.judge import running
from .core import RUN, inputs, sha, bind, require


@contextmanager
def select(name):
    old=measure.ALLOWED,measure.RUN
    try:
        measure.ALLOWED,measure.RUN=(name,),RUN/'compare'
        yield
    finally:
        measure.ALLOWED,measure.RUN=old


def execute(name,action):
    docs=inputs(name)
    cohort=sha(RUN/'data'/(name+'.lock.json'))
    spec=dict(cohort=cohort,code=bind(['essential_study/core.py','essential_study/compare.py',
                                       'retrieval_study/judge.py']))
    with select(name),running():
        init=measure.register(name,docs,spec,action=='prepare')
        if action in ('prepare','inputs'):
            return dict(input=init,packets=len(docs))
        if action in measure.SIGNALS:
            _,recorded=measure.run(name,action,True)
            require(recorded==measure.run(name,action,False)[1],'Signal replay differs')
            return recorded
        require(action in ('seal','verify'),'Unknown action')
        return measure.reconstruct(name,action=='seal')[-1]


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('phase')
    cli.add_argument('action',choices=['prepare','inputs',*measure.SIGNALS,'seal','verify'])
    args=cli.parse_args()
    print(args.phase,args.action,execute(args.phase,args.action))
