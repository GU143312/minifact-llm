"""Aggregate-only feasibility audit. No new text, IDs, evidence, or selections are emitted."""
from collections import Counter

from mechanism_study.history import DEFAULT
from next_eval.common import ROOT, object_sha, read, require, sha
from scripts.build_improvement_data import exclusion
from scripts.curate_phase1 import normalized_text
from scripts.select_news_structure_validation import article


def ceiling(records):
    """Necessary bounds, never a count of usable independent events."""
    by_class = {}
    for label in ('Supported', 'Refuted'):
        pairs = [(t, a) for y, t, a in records if y == label]
        by_class[label] = min(len(set(t for t, _ in pairs)), len(set(a for _, a in pairs if a)) +
                              sum(not a for _, a in pairs))
    return {'by_class_upper': by_class, 'balanced_upper': 2 * min(by_class.values())}


def inventory():
    history = ROOT/'reports/mechanism_20261213/exposure.json'
    previous = read(history)
    ledger = read(DEFAULT/'exposure_indices.json')
    require(object_sha(ledger) == previous['exclusion_ledger_sha256'], 'Historical exclusions differ')
    reserved = {(item['split'], item['index']) for item in ledger}
    by_split = {s: DEFAULT.parents[1]/'datasets/averitec'/(s+'.json') for s in ('dev', 'train')}
    require({k: sha(p) for k, p in by_split.items()} == previous['upstream'], 'Source hash changed')
    first = DEFAULT.parent/'source_isolation_selection_20261202/pool.json'
    second = DEFAULT.parent/'news_structure_selection_20261202/selection_pool.json'
    require(sha(first) == read(ROOT/'reports/source_isolation_20261202/selection.json')['pool_sha256']
            and sha(second) == read(ROOT/'reports/news_structure_20261202/selection_screen.json')['selection_pool_sha256'],
            'Exposure bounds differ')
    pooled = {(x['source_split'], x['source_index']) for x in read(first)['candidates']}
    pooled.update(('dev', x['source_index']) for x in read(second)['candidates'])
    sources = {k: read(v) for k, v in by_split.items()}

    def keys(r):
        return normalized_text(r['claim']), article(r['fact_checking_article'])
    prior = {keys(sources[k][i]) for k, i in pooled}
    prior_texts = {t for t, _ in prior}
    prior_urls = {a for _, a in prior if a}
    strict, broad = [], []
    groups = {}
    for split, rows in sources.items():
        binary, ready, filtered = Counter(), [], Counter()
        for i, row in enumerate(rows):
            if (split, i) in reserved or row['label'] not in ('Supported', 'Refuted'):
                continue
            t, a = keys(row)
            reason = exclusion(i, row)
            if reason is None:
                broad.append((row['label'], t, a))
            if (split, i) in pooled or t in prior_texts or a in prior_urls:
                continue
            binary[row['label']] += 1
            if reason is None:
                ready.append((row['label'], t, a))
            else:
                filtered[reason] += 1
        require(sum(binary.values()) == previous['counts'][split]['binary_outside_pools'], 'Ledger mismatch')
        groups[split] = dict(binary_outside_pools=dict(binary), exclusion_counts=dict(filtered),
                             eligible_counts=dict(Counter(y for y, _, _ in ready)), **ceiling(ready))
        strict.extend(ready)
    return {'exposure_sha256': sha(history), 'by_split': groups, 'strict': ceiling(strict),
            'if_ranked_pools_not_excluded': ceiling(broad), 'confirmed_independent_events': None,
            'records_drawn': 0, 'predictions': 0,
            'scope': 'Automated aggregate counts only. Same inclusion rules as historical news. '
                     'Upper bounds precede event and human review. No IDs or new claims exported.'}


if __name__ == '__main__':
    print(inventory())
