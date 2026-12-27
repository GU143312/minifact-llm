"""Verify the v4 retrieval pipeline on both sides of a pinned Transformers v5 forward pass."""
import argparse
import os
import subprocess
import sys

from direct_study.boundary import stamp
from direct_study.common import ROOT, read, require, sha
from direct_study.predict import BUNDLE, ENV5
from evidence_study import measure
from . import mix, remainder, trace
from .core import RUN, STUDIES
from .judge import running
from .packets import FOLDERS, check, experiment

EXTRA = {m.STAGE: m for m in (trace, remainder, mix)}
NAMES = (*STUDIES, *EXTRA)


def verify(stage):
    if stage in STUDIES:
        return check(stage)[1]
    mod = EXTRA[stage]
    docs, mapping = mod.inputs()
    require(mapping == read(mod.ROOT_DIR / 'links.json'), 'Source mismatch')
    seal = mod.identity()
    with mod.stage():
        return measure.register(stage, docs, dict(protocol=seal), False)


def binding(name, init):
    return stamp(RUN / 'forward' / (name + '.json'),
                 dict(module=sha(ROOT / 'retrieval_study/forward.py'), input=init, model=sha(BUNDLE),
                      versions=read(BUNDLE)['versions']['Q4']), create=True)


def child(name, init, signature):
    # No retrieval is performed under v5. Verify the full packet hash and shared implementation files.
    from importlib.metadata import version
    require(sha(RUN / 'forward' / (name + '.json')) == signature == binding(name, init),
            'Different launcher')
    require(all(version(p) == v for p, v in read(BUNDLE)['versions']['Q4'].items()),
            'Incorrect inference environment')
    with (experiment(name) if name in STUDIES else EXTRA[name].stage()):
        require(measure.open_rows(name)[1] == init == sha(FOLDERS / name / 'input.lock.json'),
                'Different inference packet')
        _, sig = measure.run(name, 'newer', True)
        require(sig == measure.run(name, 'newer', False)[1], 'Inconsistent inference output')


def launch(name):
    init = verify(name)
    signature = binding(name, init)
    print(name, 'v4 retrieval verified', init, flush=True)
    with running():
        subprocess.run([sys.executable, '-X', 'utf8', '-m', 'retrieval_study.forward', name,
                        '--inference', init, signature], cwd=ROOT, check=True,
                       env=dict(os.environ, PYTHONPATH=str(ENV5)))
    require(verify(name) == init and binding(name, init) == signature, 'Inputs changed during run')
    with (experiment(name) if name in STUDIES else EXTRA[name].stage()):
        print('v4 journal verification', measure.run(name, 'newer', False)[1], flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('name', choices=NAMES)
    cli.add_argument('--inference', nargs=2, help=argparse.SUPPRESS)
    arg = cli.parse_args()
    if arg.inference:
        child(arg.name, *arg.inference)
    else:
        launch(arg.name)
