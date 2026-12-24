"""Run the unmodified D/C pipeline. Stage inputs are text-only, SHA-bound, and resumable."""
import argparse
from contextlib import contextmanager

from direct_study.boundary import bind
from evidence_study import measure
from retrieval_study.judge import running
from .shared import LOG, PREP, inputs, require, sha


@contextmanager
def select(name):
    old = measure.ALLOWED, measure.RUN
    try:
        measure.ALLOWED, measure.RUN = (name,), LOG
        yield
    finally:
        measure.ALLOWED, measure.RUN = old


def execute(name, action):
    docs = inputs(name)
    conf = dict(cohort=sha(PREP / (name.split('_')[0] + '.lock.json')),
                code=bind(['alignment_study/compare.py', 'retrieval_study/judge.py']))
    with select(name), running():
        init = measure.register(name, docs, conf, action == 'prepare')
        if action in ('prepare', 'inputs'):
            return dict(input=init, packets=len(docs))
        if action in measure.SIGNALS:
            _, recorded = measure.run(name, action, True)
            require(recorded == measure.run(name, action, False)[1], 'Signal replay differs')
            return recorded
        require(action in ('seal', 'verify'), 'Unknown action')
        return measure.reconstruct(name, action == 'seal')[-1]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('phase')
    cli.add_argument('action', choices=['prepare', 'inputs', *measure.SIGNALS, 'seal', 'verify'])
    args = cli.parse_args()
    print(args.phase, args.action, execute(args.phase, args.action))
