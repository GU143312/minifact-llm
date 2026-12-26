"""Select the preregistered historical diagnostic cases and isolate source-only editing."""
import hashlib
from collections import Counter
from pathlib import Path

from next_eval.common import ROOT, object_sha, read, require, write_new

REPORT = ROOT / "reports/mechanism_20261213"
INPUT = ROOT / "data/next_eval_v2/inputs.json"
METRICS = ROOT / "reports/next_eval_news_20261129.metrics.json"
RAW_NAME = "next_eval_news_20261129"
DEV_NAME = "bounded_validation_20261204"
SEED = 42


def group(item):
    d, f = [item['arms'][arm]['correct'] for arm in ('D', 'F')]
    return {(True, False): 'regression', (False, True): 'repair',
            (True, True): 'both_right', (False, False): 'both_wrong'}[d, f]


def rank(s):
    return hashlib.sha256(f'{SEED}:{s}'.encode()).hexdigest()


def cohort():
    rows = read(INPUT)
    by_id = {r['id']: r for r in rows}
    ledger = read(METRICS)['case_ledger']
    require(len(rows) == len(by_id) == len(ledger) == 200 and
            set(by_id) == {r['id'] for r in ledger}, 'Invalid input ID join')
    require(Counter(map(group, ledger)) == dict(regression=44, repair=18, both_right=100, both_wrong=38),
            'Reconcile historical ledger before sampling')
    selected = [r['id'] for r in ledger if group(r) in ('regression', 'repair')]
    for g in ('both_right', 'both_wrong'):
        candidates = sorted((r for r in ledger if group(r) == g), key=lambda r: rank(r['id']))
        control = []
        for label in ('SUPPORTED', 'REFUTED'):
            control += [r['id'] for r in candidates if r['whole_sample_gold'] == label][:10]
        control += [r['id'] for r in candidates if r['id'] not in control][:20 - len(control)]
        selected.extend(control)
    require(len(selected) == len(set(selected)) == 102, 'Invalid diagnostic subset')
    return {f'T{i:03d}': by_id[sid] for i, sid in enumerate(
        sorted(selected, key=lambda s: rank('review:' + s)), 1)}


def source_view():
    return {key: row['text'] for key, row in cohort().items()}


def seal_edits(directory):
    """Bind every reviewed item to exact source. One isolated sentence can stay unchanged."""
    originals = source_view()
    edits = read(REPORT / 'source_edits.json')
    require(edits['source_sha256'] == object_sha(originals), 'Edited sources changed')
    require(set(edits['unchanged']) | set(edits['revisions']) == set(originals)
            and len(edits['unchanged']) + len(edits['revisions']) == 102, 'Incomplete review')
    result = {}
    for key, source in originals.items():
        props = edits['revisions'].get(key, [source])
        require(isinstance(props, list) and len(props) and all(isinstance(x, str) and x.strip() == x
                and x for x in props) and len(set(props)) == len(props), f'Bad source edits {key}')
        result[key] = {'source_sha256': object_sha(source), 'propositions': props}
    target = Path(directory) / 'source_checked.json'
    if target.exists():
        require(read(target) == result, 'Source review was sealed')
    else:
        write_new(target, result)
    return result
