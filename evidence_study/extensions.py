"""Local extensions to the sealed offline runner. Entry points supply a fixed study name."""
from argparse import ArgumentParser
from contextlib import contextmanager

from direct_study.common import require
from evidence_study import measure
from evidence_study.base import RUN


@contextmanager
def registered(name):
    old = measure.ALLOWED
    require(name not in old and name.isidentifier() and (RUN/name).parent==RUN,'Invalid stage')
    try:
        measure.ALLOWED = (*old,name)
        yield
    finally:
        measure.ALLOWED = old


def cli(name,ready,predict,release,replay_public):
    parser = ArgumentParser()
    parser.add_argument('mode',choices=['ready',*measure.SIGNALS,'seal','replay','predict','release',
                                        'verify','public'])
    mode = parser.parse_args().mode
    if mode=='public':
        print(replay_public())
        return
    with registered(name):
        if mode in ('ready','predict','release','verify'):
            print({'ready':ready,'predict':predict,'release':release,'verify':release}[mode](mode!='verify'))
        elif mode in measure.SIGNALS:
            for create in (True,False):
                print(mode,measure.run(name,mode,create)[1],flush=True)
        else:
            print(measure.reconstruct(name,mode=='seal')[-1])
