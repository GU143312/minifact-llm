"""Bind the complete QA comparison and its portable dashboard to the two earlier studies."""
from argparse import ArgumentParser

from direct_study.bundle import validate_text
from direct_study.common import ROOT,put,read,require,sha
from qa_study.base import REPORT
from qa_study.control import replay as control_replay
from qa_study.dashboard import payload,render
from qa_study.fallback import check as check_fallback
from qa_study.release import replay
from qa_study.routes import check as check_routes
from qa_study.secondary import verify as secondary_verify
from transfer_study.base import REPORT as SECOND
from transfer_study.bundle import verify as transfer_verify


def inventory():
    paths = {SECOND/'manifest.json'}
    for folder,suffixes in ((REPORT,{'.md','.json','.csv','.html'}),(ROOT/'qa_study',{'.py','.html'})):
        for f in folder.iterdir():
            if f.name=='__pycache__' or f==REPORT/'manifest.json':
                continue
            require(f.is_file() and not f.is_symlink() and f.suffix in suffixes,'Unexpected file '+f.name)
            paths.add(f)
    paths.update((ROOT/'tests').glob('test_qa_*.py'))
    paths.update((ROOT/'docs').glob('QA_*.md'))
    for f in sorted(paths):
        validate_text(f,REPORT)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}


def check():
    require(transfer_verify()==read(SECOND/'manifest.json'),'Earlier packages need independent verification')
    control_replay()
    secondary_verify()
    check_fallback()
    check_routes()
    summary = replay()
    run,prior = (read(p/'runs.json')['signals'] for p in (REPORT,SECOND))
    for label,v in run.items():
        old = prior[label.removeprefix('blank_')]
        require(all(old[k]==v[k] for k in ('revision','precision','controls')),'Runtime mismatch')
    require(render(payload())==(REPORT/'review.html').read_bytes(),'Dashboard source or data changed')
    return dict(summary=summary,files=inventory())


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('mode',choices=['publish','verify'])
    value = check()
    path = REPORT/'manifest.json'
    if parser.parse_args().mode=='publish':
        put(path,value)
    require(read(path)==value,'QA research package changed')
    print('QA files',len(value['files']),value['summary'])
