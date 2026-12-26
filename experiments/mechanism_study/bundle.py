"""Bind analysis files to the three audited local runs. Exclude private material."""
import argparse
from pathlib import Path
import re

from mechanism_study.cohort import REPORT
from mechanism_study.history import DEFAULT, immutable
from mechanism_study.verify import recompute
from next_eval.common import ROOT, read, require, sha


def exported():
    paths=[ROOT/'tests/test_mechanism_study.py',ROOT/'docs/MECHANISM_STATUS_DIAGNOSTIC.md',
           ROOT/'docs/MECHANISM_W1_3_PROTOCOL.md']
    paths+=sorted(p for p in (ROOT/'mechanism_study').iterdir() if p.suffix in ('.py','.html'))
    files=sorted(p for p in REPORT.iterdir() if p.is_file() and p.name!='manifest.json')
    require(all(p.suffix in ('.json','.csv','.md') for p in files),'Unexpected report file')
    for p in files:
        text=p.read_text(encoding='utf-8-sig')
        require(not any(k in text for k in ['answers_raw','response_verbatim','reviewer_pseudonym',
            'reviewer_a_fact_ids','reviewer_b_fact_ids','C:/Users/','C:\\Users\\',
            'docs.google.com/document/d/','colab.research.google.com/drive/']),'Private record in '+p.name)
        if p.suffix=='.md':
            for dest in re.findall(r'\]\(([^)]+)\)',text):
                require((p.parent/dest).resolve().is_file(),'Broken link: '+dest)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths+files}


def build(d=DEFAULT):
    report=recompute()
    inputs={}
    for mode,target in [('fp16',1827),('bf16',996),('status',1095)]:
        path=d/mode
        done=read(path/'completed.json')
        require(done['stats']['tokenizer_replayed_calls']==done['stats']['generation_calls']==target and
            done['stats']['generations_without_eos']==0 and all(h['exact_copy'] for h in done['health']),
            'Bad verification: '+mode)
        require(done['session_sha256']==sha(path/'session.json'),'Session changed')
        inputs[mode]=dict(completed_sha256=sha(path/'completed.json'),session_sha256=done['session_sha256'],
                          registration_sha256=read(path/'session.json')['registration_sha256'],
                          stats=done['stats'],exact_health_copies=3)
    log=(d/'unittest_tokenizer.log').read_text(encoding='utf-8')
    tests=re.search(r'Ran (\d+) tests in .*?\n\nOK\s*$',log)
    require(tests is not None,'Full suite was not verified without skips')
    data=dict(scope='Frozen history and mechanism diagnostics only. No new method was selected.',
              local_bindings=inputs,recalculated=report,tests_without_skips=int(tests.group(1)),
              official_human_metrics=None,sha256=exported())
    immutable(REPORT/'manifest.json',data)
    return len(data['sha256'])


def verify():
    manifest=read(REPORT/'manifest.json')
    require(manifest['sha256']==exported(),'Report or source file changed')
    require(manifest['recalculated']==recompute(),'Recomputation changed')
    return len(manifest['sha256'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['build','verify'],default='verify',nargs='?')
    print('Files checked:',build() if p.parse_args().mode=='build' else verify())
