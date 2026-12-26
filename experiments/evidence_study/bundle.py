"""Verify archived public tables without a GPU, private news or reviewer submissions."""
from argparse import ArgumentParser

from direct_study.bundle import validate_text
from direct_study.common import ROOT,F,T,U,put,read,require,sha
from evidence_study.base import PUBLIC,ROOT_CODE
from qa_study.base import REPORT as PRIOR

MANIFEST = PUBLIC/'manifest.json'


def inventory():
    paths = {PRIOR/'manifest.json'}
    for folder,suffixes in ((PUBLIC,{'.md','.json','.html'}),(ROOT_CODE,{'.py','.html','.css','.js'})):
        for p in folder.iterdir():
            if p.name=='__pycache__' or p==MANIFEST:
                continue
            require(p.is_file() and not p.is_symlink() and p.suffix in suffixes,
                    'Unexpected evidence file '+p.name)
            paths.add(p)
    # Three pre-existing suites test the earlier evidence audit, not this package.
    previous = {'test_evidence_audit.py','test_evidence_delivery.py','test_evidence_selection.py'}
    paths.update(p for p in (ROOT/'tests').glob('test_evidence_*.py') if p.name not in previous)
    older_docs = {'EVIDENCE_AUDIT_PROTOCOL.md','EVIDENCE_SELECTION_PROTOCOL.md','EVIDENCE_SELECTION_RUNBOOK.md'}
    paths.update(p for p in (ROOT/'docs').glob('EVIDENCE_*.md') if p.name not in older_docs)
    for path in sorted(paths):
        require(path.is_relative_to(ROOT) and not path.is_symlink(),'Unexpected symlink')
        validate_text(path,PUBLIC)
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(paths)}


def examples():
    from evidence_study import alignment,arithmetic,countercheck,reference_examples,table
    require([table.check(r)['verdict'] for r in read(PUBLIC/'table_examples.json')]==[T,F,T,U,U,None,U,F],
            'Table demonstration changed')
    require([arithmetic.verify(r)['verdict'] for r in read(PUBLIC/'arithmetic_examples.json')]==[T,F,U,U,T,U,F],
            'Arithmetic demonstration changed')
    x = [alignment.inspect(r) for r in alignment.normalize(read(PUBLIC/'alignment_examples.json'))]
    require(len(x)==2 and all(row['measurements'] for row in x),'Alignment demonstration changed')
    proposals = read(PUBLIC/'countercheck_examples.json')
    require(len(proposals)==12 and [i for i,r in enumerate(proposals,1) if countercheck.inspect(**r)['veto']]
            ==[1,4,8],'Suggested contradiction changed')
    return reference_examples.build()


def check(previous=True):
    if previous:
        from qa_study.bundle import check as verify_prior
        require(verify_prior()==read(PRIOR/'manifest.json'),'Previous archive changed')
    from evidence_study import (basis,bound_run,caution_run,channels,contrast_run,default_review,diagnosis,factorial,gap_test,index_run,inspection,joint,
                                news,notation_replay,opportunity,paired_reading,pieces,pool_score,preserve_report,rates,revision_run,run_record,scope_test,series_run,
                                supplement,target_score,triage,unanimity)
    proof = run_record.run('public')
    examples()
    diagnosis.run('public')
    default_review.run('public')
    news.replay(True)
    rates.run()
    contrast_run.replay_public()
    scope_test.replay_public()
    series_run.public_replay()
    factorial.public_replay()
    joint.replay_public()
    supplement.replay_public()
    paired_reading.replay_public()
    target_score.replay_public()
    opportunity.run('public')
    pool_score.run('public')
    basis.replay_public()
    gap_test.replay_public()
    channels.replay_public()
    unanimity.replay_public()
    preserve_report.replay_public()
    pieces.replay_public()
    triage.run()
    index_run.replay_public()
    bound_run.replay_public()
    revision_run.replay_public()
    caution_run.replay_public()
    notation_replay.run("public")
    page = inspection.build('verify')
    group = read(PUBLIC/'news_metrics.json')['sections']['main']
    return dict(runs=proof,review_status='awaiting_two_readers',
                audit=read(PUBLIC/'diagnostic_counts.json')['arms']['false_alarm']['total'],
                main={k:group['counts'][k] for k in ('D','C','P')},
                series=read(PUBLIC/'series_metrics.json')['independent']['n_binary'],dashboard=page)


def run(publish=False):
    summary = check()
    files = inventory()
    spec = dict(files=files,summary=summary)
    if publish:
        put(MANIFEST,spec)
    require(read(MANIFEST)==spec,'Reconstruction or inventory changed')
    return dict(files=len(files),input_count=summary['runs']['inputs'],sha256=sha(MANIFEST))


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('mode',choices=['publish','verify'])
    print(run(parser.parse_args().mode=='publish'))
