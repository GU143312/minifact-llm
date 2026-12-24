"""Replay anonymous scores or verify the local experiment without running inference."""
from argparse import ArgumentParser
from pathlib import Path

from direct_study.bundle import validate_text
from .shared import T, F, U, ROOT, OUT, RUN, PREP, require, read, check, sha
from . import stats, dashboard, focus_analysis, diagnose, rescue_analysis, reading, support_analysis
from .outcomes import PANELS
from . import ellipsis_analysis, coverage_analysis
from . import context_analysis, bulletin_analysis, vintage_analysis, citations, basis, summary, slot_analysis, readout, headroom, decision_bounds, score_bounds

CONTROL_FILES = ['accuracy_study/design.py', 'accuracy_study/statistics.py', 'direct_study/metrics.py',
                 'direct_study/common.py', 'direct_study/learner.py', 'direct_study/predict.py',
                 'direct_study/reader.py', 'direct_study/readings.py', 'direct_study/boundary.py',
                 'direct_study/overlap.py', 'direct_study/external.py', 'evidence_study/measure.py',
                 'retrieval_study/judge.py', 'direct_study/features.py', 'direct_study/entailment.py',
                 'grounded_validation/nli.py', 'scripts/get_alignment_bulletins.ps1',
                 'scripts/get_alignment_prior.ps1', 'evidence_study/reader.html', 'evidence_study/forms.py',
                 'evidence_study/short_kit.py', 'direct_study/review.py']
SIZES = dict(news_test=900, news_reserve=540, records_test=576, wording_test=864, claims_test=881,
             legacy_check=1252)


def files():
    reports = [p for p in OUT.rglob('*') if p.is_file() and p.name != 'manifest.json']
    require(all(p.suffix in ('.md', '.json', '.html', '.csv') for p in reports), 'Unexpected report type')
    sources = [p for p in (ROOT / 'alignment_study').glob('*') if p.is_file()]
    require(all(p.suffix in ('.py', '.html') for p in sources), 'Unexpected code file')
    tests = sorted((ROOT / 'tests').glob('*alignment*'))
    protocol = sorted((ROOT / 'docs').glob('ALIGNMENT_*.md'))
    required = {'REPORT.md', 'REPRODUCE.md', 'receipts.json', 'inspection.html'}
    require(required <= {p.name for p in reports}, 'Missing a report deliverable')
    selected = [*reports, *sources, *tests, *protocol]
    for f in selected:
        validate_text(f, OUT)
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(selected + [ROOT / x for x in CONTROL_FILES])}


def check_rows(name, rows):
    require(len(rows) == SIZES[name] == len({r['id'] for r in rows}), 'Incomplete decision set')
    for r in rows:
        require(r['truth'] in (T,F,U) and all(v in (T,F,U,None) for v in r['main'].values()),
                'Invalid decision')
    if name == 'claims_test':
        require(sum(not r['extra'] for r in rows) == 304 and
                sum(bool(r.get('review')) for r in rows) == 60, 'News sample counts differ')
        for r in rows:
            require((r['main']['verify'] == U or r['point'] and r['point']['side'] == r['main']['verify'])
                    and (r['extra'] or not r['changed_overlap']), 'Unexplained anchor or bad control')
    if name in ('news_test', 'news_reserve'):
        require(all(len(r['local']) >= 4 and 0. < r['fraction'] <= 1.0 for r in rows),
                'Source coverage out of bounds')
        for r in rows:
            expected = F if any(s['kind'] == F for s in r['spans']) else U if r['spans'] else T
            require(expected == r['truth'], 'Summary category mismatch')
    if name == 'records_test':
        require(all(r['main']['ledger'] == r['truth'] == r['append']['ledger'] == r['after_search']
                    and r['gap']['ledger'] == U and r['retrieved'] for r in rows), 'Record checks differ')
    if name == 'wording_test':
        require(sum(r['limited'] for r in rows) == 288 and
                all(r['limited'] == (r['truth'] == U) for r in rows), 'Wrong restriction group')


def verify_public(create=False):
    digests = files()
    for name in PANELS:
        rows = read(OUT / 'decisions' / (name + '.json'))
        check_rows(name, rows)
        require(stats.report({name: rows})[name] == read(OUT / 'metrics' / (name + '.json')),
                'Public recomputation differs for '+name)
    controls = read(OUT/'decisions/context_test.json')
    require(context_analysis.report(controls, read(OUT/'decisions/claims_test.json'))
            == read(OUT/'metrics/context_test.json'), 'Context control replay mismatch')
    citations.verify()
    basis.verify()
    headroom.publish()
    bulletin_analysis.verify()
    ellipsis_analysis.verify()
    vintage_analysis.verify()
    slot_analysis.verify()
    coverage_analysis.verify()
    readout.verify()
    focus_analysis.verify()
    diagnose.publish()
    rescue_analysis.verify()
    support_analysis.verify()
    decision_bounds.publish()
    score_bounds.verify()
    reading.verify()
    summary.publish()
    size = dashboard.output()
    digest = check(OUT / 'manifest.json', dict(files=digests, counts={**SIZES, 'focus_test': len(read(focus_analysis.RESULT)['rows']),
                       'rescue_test': len(read(rescue_analysis.RESULT)),
                       'edits_test': len(read(support_analysis.EDITS)),
                       'context_test': sum(not r['extra'] for r in controls),
                       'bulletin_test': len(read(bulletin_analysis.RESULT)),
                       'vintage_test': len(read(vintage_analysis.RESULT)),
                       'slots_test': len(read(slot_analysis.EXPORT)['new']),
                       'coverage_test': len(read(coverage_analysis.DEST)['fresh'])},
                                      reader_bytes=size), create)
    print('PUBLIC', len(digests), 'files', digest, flush=True)
    return digest


def private_inputs():
    from . import sources, news, records, wording, claims, legacy, segments, lookup, crosscheck, focus, rescue
    from . import edits, context, bulletin, vintage, slots, coverage_sample
    sources.sources()
    for module in (news, claims, records, wording, legacy, focus, rescue, edits, context, bulletin, vintage, slots,
                   coverage_sample):
        print(module.__name__, module.make(), flush=True)
    context.complete()
    lookup.execute()
    crosscheck.inspect()
    for phase in ('news_fit','news_dev','news_test','news_reserve','claims_fit','claims_dev',
                  'claims_test','records_test','legacy_check','focus_test','edits_test'):
        print('sentences', phase, segments.make(phase), flush=True)


def private_outputs():
    from . import select, trainer, verifier, receipts, outcomes
    for mode in trainer.TYPES:
        print(mode, trainer.command(mode, 'verify'), flush=True)
    print('local selection', select.choose(), flush=True)
    print('general selection', verifier.develop(), flush=True)
    print('news forecasts', verifier.apply(), flush=True)
    print('score limits', score_bounds.publish(), flush=True)
    for phase in PANELS:
        outcomes.produce(phase)
    from . import context_check
    print('context controls', context_check.register(), context_check.predictions(), flush=True)
    context_analysis.publish()
    citations.publish()
    basis.publish()
    bulletin_analysis.publish()
    ellipsis_analysis.publish()
    vintage_analysis.publish()
    slot_analysis.collect()
    coverage_analysis.publish()
    from . import coverage_trace
    print("vocabulary check", coverage_trace.diagnose(),flush=True)
    readout.collect()
    focus_analysis.produce()
    rescue_analysis.collect()
    reading.publish()
    from . import support
    support.execute('verify')
    support_analysis.collect()
    from . import pair_review
    print('review forms', pair_review.verify(), flush=True)
    print('costs', receipts.collect(), flush=True)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('action', choices=['seal', 'verify', 'inputs', 'outputs', 'private'])
    arg = cli.parse_args()
    if arg.action in ('private', 'inputs'):
        private_inputs()
    if arg.action in ('private', 'outputs'):
        private_outputs()
    if arg.action in ('private', 'verify', 'seal'):
        verify_public(arg.action == 'seal')
