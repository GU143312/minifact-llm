"""Validate the compact archive or trace every result back to local immutable inputs."""
import argparse
from collections import Counter
import math

from direct_study.bundle import validate_text
from direct_study.common import F, T, U, ROOT, put, read, require, sha
from . import (binding_score, coverage, crossed, metrics, outcomes, pair_read, prefix,
               present, ranges, receipts, records, references, score_limits, signals, supplement, tables)
from .core import OUT, SOURCES

MANIFEST = OUT/'manifest.json'
PRIOR = ROOT/'reports/evidence_20261214/manifest.json'
OLD = '2b4b10c9884b7f61450e4f347474d9e2cd7eb60541a63ed70cfef3a422b74c6d'
FILES = {'binding', 'binding_cases', 'cohort', 'coverage', 'crossed', 'execution', 'extension_execution',
         'extensions', 'first_ten', 'key_pairs', 'materials', 'metrics', 'pair_read', 'pair_report', 'predictions',
         'prefix', 'references',
         'questions', 'ranges', 'receipts', 'records', 'score_limits', 'signals', 'signal_terms', 'sources',
         'sources_remainder'}
DOCS = {'REPORT', 'READING', 'RECORDS', 'CONTROLS', 'REPRODUCE', 'BINDING', 'LIMITS'}


def inventory():
    paths = {PRIOR, ROOT/'tests/check_retrieval_reader.cjs'}
    expected = ({k+'.json' for k in FILES} | {k+'.md' for k in DOCS} | {'inspection.html'})
    require({x.name for x in OUT.iterdir() if x != MANIFEST} == expected, 'Unexpected release member')
    paths.update(OUT/s for s in expected)
    paths.update((ROOT/'docs').glob('RETRIEVAL_*.md'))
    paths.update((ROOT/'tests').glob('test_retrieval_*.py'))
    for p in (ROOT/'retrieval_study').iterdir():
        if p.name == '__pycache__':
            continue
        require(p.suffix in ('.py', '.html'), 'Unexpected research file')
        paths.add(p)
    for p in sorted(paths):
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT.resolve()),
                'Unsafe release path')
        validate_text(p, OUT)
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}


def audit_inputs():
    require(sha(PRIOR) == OLD, 'Prior release changed')
    cohort = read(OUT/'cohort.json')
    require(cohort['sources'] == SOURCES, 'Dataset identity changed')
    for f, expected in {**cohort['code'], **cohort['earlier']}.items():
        require(sha(ROOT/f) == expected, 'Cohort dependency changed')
    material = read(OUT/'materials.json')
    panels = coverage.separate(material)
    coverage.save('coverage.json', coverage.results(material), False)
    coverage.save('prefix.json', prefix.score(material, read(OUT/'first_ten.json')), False)
    # Historical O outcomes are only for the regression comparison, never for new label assignment.
    previous = PRIOR.parent / 'news_cases.json'
    require(sha(previous) == read(PRIOR)['files'][previous.relative_to(ROOT).as_posix()], 'Historical join')
    old = {r['case']: r for r in read(previous)}
    news = panels['main'] + panels['extra']
    require(len(news) == len(old) and all(v['truth'] == old[v['case']]['truth'] and
            v['original'] == {k: old[v['case']]['results'][k] for k in ('D', 'C')} for v in news),
            'Prior regression keys differ')
    return material


def recompute(rows):
    require(all(math.isfinite(v['score']) for r in rows for v in r['values'].values()),
            'Non-finite score')
    stats = metrics.score(rows)
    coverage.save('metrics.json', stats, False)
    coverage.save('ranges.json', ranges.score(rows), False)
    coverage.save('score_limits.json', score_limits.score(rows, stats), False)
    dated, pairs = supplement.join(rows, read(OUT/'extensions.json'))
    coverage.save('records.json', records.score(dated), False)
    coverage.save('crossed.json', crossed.score(pairs), False)
    coverage.save('pair_report.json', pair_read.score(pairs, read(OUT/'pair_read.json')['cases']), False)
    coverage.save('references.json', references.score(pairs), False)
    coverage.save('signals.json', signals.score(rows, read(OUT/'signal_terms.json')), False)
    coverage.save('binding.json', binding_score.score(read(OUT/'binding_cases.json')), False)
    present.build()
    tables.verify()
    return stats


def counts(rows, stats):
    panels = coverage.separate(rows)
    for group, seq in panels.items():
        table = stats[group]['methods'] if group != 'nei' else stats[group]
        for name, terms in table.items():
            observed = Counter((v['truth'], v['pred'][name]) for v in seq)
            require(terms['n'] == len(seq) and terms['abstain'] == sum(
                n for (_, z), n in observed.items() if z == U), 'Abstention count drift')
            if group == 'nei':
                require('correct' not in terms and observed[U, T] == terms['returned_true']
                        and observed[U, F] == terms['returned_false'], 'Unknown-label panel')
                continue
            require(terms['strict'] == observed[F, T] and terms['missed'] == sum(
                observed[F, t] for t in (T, U, None)), 'Miss rate denominator')
            if group == 'extra':
                require('correct' not in terms and 'fp' not in terms, 'Single-class accuracy')
                continue
            require(terms['correct'] == observed[T, T]+observed[F, F] and terms['fp'] == observed[T, F],
                    'Class accounting failed')
    repeat = read(OUT/'execution.json')['repeat']
    for k in 'DC':
        require(repeat['n'] == 700 and repeat['differences'][k] == sum(
            r['original'][k] != r['pred'][k+'O'] for r in panels['main'] + panels['extra']),
            'Regression repeat disagrees')
    return {k: len(v) for k, v in panels.items()}


def private():
    from . import replay, mix, remainder, binding
    replay.inputs()
    for m in (remainder, mix, binding):
        print(m.STAGE, m.execute('inputs'), flush=True)
    pair_read.seal()
    score_limits.register()
    print('Original votes and blind cards', references.raw_check(), flush=True)
    material = audit_inputs()
    coverage.save('first_ten.json', prefix.export(material), False)
    rows, _ = outcomes.collect()
    supplement.collect()
    coverage.save('signal_terms.json', signals.collect(rows), False)
    coverage.save('binding_cases.json', binding_score.collect(), False)
    coverage.save('receipts.json', receipts.collect(), False)


def run(mode):
    if mode == 'private':
        private()
    material = audit_inputs()
    rows = outcomes.public()
    stats = recompute(rows)
    summary = dict(n=len(material), panels=counts(rows, stats),
                   costs=receipts.verify(read(OUT/'receipts.json')),
                   news=stats['news_numeric_pass'], climate=stats['climate_numeric_pass'])
    spec = dict(files=inventory(), summary=summary)
    if mode == 'seal':
        put(MANIFEST, spec)
    require(read(MANIFEST) == spec, 'Non-reproducible or incomplete archive')
    return dict(**summary, members=len(spec['files']), digest=sha(MANIFEST))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['seal', 'verify', 'private'])
    print(run(cli.parse_args().mode))
