"""Prepare a fixed, label-hidden diagnostic panel; no model calls or old-file writes."""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
OLD = ROOT / 'reports/evidence_audit_20261201'
SALT = 'minifact-evaluation-basis-v1|42|'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, obj):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def select(ledger):
    specs = [
        ('candidate_repair', 13, lambda x: x['candidate_repair_opportunity']),
        ('correct_decisive', 4, lambda x: x['outcome'] == 'correct' and x['evidence_bucket'] == 'decisive_matches_gold'),
        ('correct_insufficient', 2, lambda x: x['outcome'] == 'correct' and x['evidence_bucket'] == 'insufficient'),
        ('correct_ambiguous', 2, lambda x: x['outcome'] == 'correct' and x['evidence_bucket'] == 'ambiguous'),
        ('error_insufficient', 4, lambda x: x['outcome'] != 'correct' and x['evidence_bucket'] == 'insufficient'),
        ('error_ambiguous', 4, lambda x: x['outcome'] != 'correct' and x['evidence_bucket'] == 'ambiguous'),
        ('label_date_conflict', 1, lambda x: x['evidence_bucket'] == 'decisive_conflicts_gold'),
    ]
    selected = []
    for stratum, count, pred in specs:
        pool = sorted((x for x in ledger if pred(x)), key=lambda x: hashlib.sha256((SALT + stratum + '|' + x['audit_id']).encode()).hexdigest())
        assert len(pool) >= count, stratum
        selected.extend((stratum, row) for row in pool[:count])
    assert len(selected) == len({x['audit_id'] for _, x in selected}) == 30
    return sorted(selected, key=lambda x: hashlib.sha256((SALT + 'order|' + x[1]['audit_id']).encode()).hexdigest())


def main():
    ledger = json.loads((OLD / 'summary.json').read_text(encoding='utf-8'))['ledger']
    old_packet = json.loads((OLD / 'packet.json').read_text(encoding='utf-8'))
    cases = {x['audit_id']: x for x in old_packet['cases']}
    packet, mapping = [], []
    for n, (stratum, row) in enumerate(select(ledger), 1):
        alias = f'EB{n:02}'
        src = cases[row['audit_id']]
        packet.append({'case_id': alias, 'source': src['source'], 'context': src['context'], 'evidence': src['evidence']})
        mapping.append({'case_id': alias, 'stratum': stratum, 'historical': row})
    write_new(OUT / 'packet.json', {'scope': 'Supplied historical QA only; label-hidden same-Agent review, not independent or blinded.', 'cases': packet})
    write_new(OUT / 'mapping.json', {'items': mapping})
    bindings = [OLD / n for n in ['packet.json', 'summary.json', 'review.json', 'mapping.json']]
    bindings += [OUT / n for n in ['prepare.py', 'PROTOCOL.md', 'packet.json', 'mapping.json']]
    write_new(OUT / 'registration.json', {
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'seed': 42, 'salt': SALT, 'count': 30,
        'reviewer_type': 'agent', 'independent_blind_review': False,
        'prior_knowledge': 'The reviewer knows aggregate outcomes and the 13 candidate opportunity descriptions; no fresh-reviewer claim. Per-case historical label, prediction, category and rationale are hidden in packet.json.',
        'model_serving_revision': None,
        'active_experiment_policy': 'Do not pause, modify, read new predictions from, or route data into the concurrent relation study. No Qwen/GPU calls.',
        'source_bindings': {p.relative_to(ROOT).as_posix(): sha(p) for p in bindings},
        'selection': 'All 13 candidate opportunities; 4 correct decisive, 2 correct insufficient, 2 correct ambiguous; 4 error insufficient, 4 error ambiguous; 1 label/date conflict. SHA256 within each stratum, then independently reordered.',
        'inference': 'Purposive exposed diagnostic panel; no population estimate, new model score, gold relabeling or independent agreement statistic.'
    })
    print('Prepared and registered 30 cases; packet has no inherited labels or predictions.')


if __name__ == '__main__':
    main()
