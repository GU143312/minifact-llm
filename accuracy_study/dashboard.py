"""Render the report as a portable, read-only page. No requests or third-party scripts."""
import json
from pathlib import Path

from accuracy_study.report import read_csv
from accuracy_study.trial import FILES, REPORT
from next_eval.common import read, require


def render(folder=REPORT):
    stats = read(folder/'results.json')
    cases = {}
    for stage in ('dev', 'history'):
        if stage in stats:
            cases[stage] = {r['id']: [r['text'], [[e['question'], e['answer']] for e in r['evidence']]]
                            for r in read(FILES[stage][0])}
    keys = ['stage', 'id', 'method', 'benchmark', 'direct', 'predicted', 'transition',
            'delta_strict', 'delta_missed', 'delta_fp', 'invalid_readings']
    pairs = [{k: row[k] for k in keys} for row in read_csv(folder/'pairs.csv')]
    curves = {}
    for r in read_csv(folder/'risk_coverage.csv'):
        curves.setdefault(r['stage']+r['method'], []).append([float(r['coverage']), float(r['retained_error'])])
    bounds = read(folder/'bounds.json')
    reasons = {r['stage']+r['id']: r['reason'] for r in read_csv(folder/'bounds.csv')}
    notes = read(folder/'change_review.json')['cases']
    remaining = {r['id']: r for r in read_csv(folder/'remaining_45.csv')}
    body = {'stats': stats, 'pairs': pairs, 'cases': cases, 'curves': curves,
            'bounds': bounds, 'reasons': reasons, 'notes': notes, 'remaining': remaining}
    contents = json.dumps(body, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    escaped = contents.replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')
    template = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    require(template.count('@@DATA@@') == 1, 'Dashboard template mismatch')
    return template.replace('@@DATA@@', escaped).encode('utf-8')


def build(folder=REPORT):
    out = folder/'review.html'
    data = render(folder)
    if out.exists():
        require(out.read_bytes() == data, 'Dashboard has different bytes')
    else:
        with out.open('xb') as f:
            f.write(data)


if __name__ == '__main__':
    build()
