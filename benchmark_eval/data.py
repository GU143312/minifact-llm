"""Reproduce a screened, project-held-out inherited-label classification dataset."""
import math
import re
from collections import Counter
from pathlib import Path

from next_eval.common import ROOT, read, sha, object_sha, write_new, require, validate_inputs
from next_eval.data import rank
from scripts.build_improvement_data import (
    SOURCE, LICENSE, exclusion, normalized_text, canonical_article, sample, evidence_input,
)

HISTORY = ('data/phase3/dataset.json', 'data/improvement/dev_dataset.json',
           'data/improvement/holdout_dataset.json', 'data/next_eval_v1/dataset.json',
           'data/next_eval_v2/dataset.json')
NAMESPACE = 'minifact-pipeline-repair-v1'


def historical_records():
    records = {}
    for name in HISTORY:
        for row in read(ROOT/name)['samples']:
            article = (row.get('upstream_record', {}).get('fact_checking_article') or
                       row['provenance']['fact_checking_article'])
            records[(normalized_text(row['text']), canonical_article(article))] = {
                'id': row['id'], 'text': row['text'], 'article': article}
    return list(records.values())


def inventory(source):
    require(sha(source) == SOURCE['sha256'], 'Wrong pinned upstream bytes')
    upstream = read(source)
    old = historical_records()
    old_text = {normalized_text(r['text']) for r in old}
    old_article = {canonical_article(r['article']) for r in old}
    excluded = set(read(ROOT/'data/next_eval_v2/dataset.json')['excluded_source_indices'])
    pool = []
    for i, row in enumerate(upstream):
        if i in excluded or exclusion(i, row):
            continue
        if (normalized_text(row['claim']) in old_text or
                canonical_article(row['fact_checking_article']) in old_article):
            continue
        pool.append(i)
    texts = Counter(normalized_text(upstream[i]['claim']) for i in pool)
    articles = Counter(canonical_article(upstream[i]['fact_checking_article']) for i in pool)
    unique = [i for i in pool if texts[normalized_text(upstream[i]['claim'])] == 1
              and articles[canonical_article(upstream[i]['fact_checking_article'])] == 1]
    return upstream, sorted(unique, key=lambda i: rank(NAMESPACE+'-selection', i)), old


def screen_packet(source, output):
    """Give the Agent all Supported candidates and the first 100 Refuted, plus neighbors.

    Nearest lexical neighbors are navigation aids, not proof of event independence.
    No model results or final classification labels are part of the screening judgment.
    """
    upstream, pool, old = inventory(source)
    groups = {label: [i for i in pool if upstream[i]['label'] == label]
              for label in ('Supported', 'Refuted')}
    chosen = groups['Supported'] + groups['Refuted'][:100]
    docs = old + [{'id': f'P-{i:04d}', 'text': upstream[i]['claim']} for i in chosen]
    tokens = [set(re.findall(r'\w+', r['text'].casefold())) for r in docs]
    df = Counter(t for row in tokens for t in row)
    weights = {t: math.log(1+len(docs)/n) for t,n in df.items()}
    def similarity(a, b):
        return sum(weights[t] for t in a & b) / max(1, sum(weights[t] for t in a | b))
    items = []
    for j, index in enumerate(chosen):
        pos = len(old)+j
        near = sorted((k for k in range(len(docs)) if k != pos),
                      key=lambda k: similarity(tokens[pos], tokens[k]), reverse=True)[:3]
        items.append({'source_index': index, 'text': upstream[index]['claim'],
                      'date': upstream[index]['claim_date'],
                      'article': upstream[index]['fact_checking_article'],
                      'neighbors': [{**docs[k], 'similarity': round(similarity(tokens[pos], tokens[k]), 4)}
                                    for k in near]})
    value = {'source_sha256': sha(source), 'history_sha256': {p: sha(ROOT/p) for p in HISTORY},
             'pool_counts': {label: len(ids) for label,ids in groups.items()},
             'historical_records': len(old), 'items': items,
             'limitations': 'Agent semantic screening aided by top-three lexical neighbors. Does not guarantee absence of all event overlap or pretraining contamination.'}
    write_new(output, value)
    return value


def prepare(source, screening_path, output):
    upstream, pool, _ = inventory(source)
    review = read(screening_path)
    require(review.get('reviewer_type') == 'agent' and review.get('status') == 'complete',
            'Completed Agent screening required')
    require(review['source_sha256'] == sha(source), 'Screening source differs')
    require(review['history_sha256'] == {p: sha(ROOT/p) for p in HISTORY}, 'Screening history differs')
    items = review['items']
    ids = [r['source_index'] for r in items]
    require(len(ids) == len(set(ids)) and set(ids) <= set(pool), 'Duplicate/noncandidate screening IDs')
    accepted, event_keys = [], set()
    for r in items:
        require(r['text'] == upstream[r['source_index']]['claim'], 'Screened text changed')
        require(r.get('reason') and r['decision'] in ('include','exclude'), 'Incomplete screening')
        if r['decision'] == 'include':
            require(r.get('event_key') and r.get('overlaps_history') is False, 'Unresolved event')
            require(r['event_key'] not in event_keys, 'Repeated selected event')
            event_keys.add(r['event_key'])
            accepted.append(r['source_index'])
    selected = {'dev': [], 'test': []}
    for label in ('Supported','Refuted'):
        group = sorted([i for i in accepted if upstream[i]['label'] == label],
                       key=lambda i: rank(NAMESPACE+'-selection', i))
        require(len(group) >= 72, f'Insufficient screened {label}: {len(group)}; do not relax filters')
        selected['dev'] += group[:12]
        selected['test'] += group[12:72]
    output = Path(output)
    require(not output.exists(), 'Dataset version already exists')
    output.mkdir(parents=True)
    write_new(output/'agent_screening.json', review)
    for split, indices in selected.items():
        fresh = []
        for i in indices:
            s = sample(i, upstream[i], split, 1)
            s['id'] = f'MFR-{i:04d}'
            fresh.append(s)
        rows = (read(ROOT/'data/improvement/dev_dataset.json')['samples'] + fresh
                if split == 'dev' else fresh)
        rows.sort(key=lambda r: rank(NAMESPACE+'-'+split+'-order', r['id']))
        ds = {'schema_version': 1, 'study_type': 'inherited_label_classification',
              'project_split': split, 'source': SOURCE, 'license': LICENSE,
              'human_event_review': False, 'semantic_reference_available': False,
              'semantic_metrics': None, 'formal_delivery_complete': False,
              'gold_scope': 'Inherited whole-sample benchmark labels; privileged fixed QA; not retrieved evidence or independent truth.',
              'samples': rows}
        inputs = [evidence_input(s) for s in rows]
        validate_inputs(inputs)
        write_new(output/f'{split}.dataset.json', ds)
        write_new(output/f'{split}.inputs.json', inputs)
    manifest = {'schema_version': 1, 'selection_namespace': NAMESPACE,
                'source_sha256': sha(source), 'screening_sha256': sha(screening_path),
                'history_sha256': review['history_sha256'],
                'artifacts_sha256': {p.name: sha(p) for p in sorted(output.glob('*.json'))},
                'dev_samples': 56, 'test_samples': 120, 'fresh_dev_samples': 24,
                'test_access_policy': 'Curation only until development selection is frozen. No result-driven resampling.',
                'limitations': review['limitations']}
    write_new(output/'manifest.json', manifest)
    validate_bundle(output)
    return manifest


def validate_bundle(directory):
    directory = Path(directory)
    m = read(directory/'manifest.json')
    require(m['source_sha256'] == SOURCE['sha256'], 'Unexpected dataset source')
    for name, digest in m['artifacts_sha256'].items():
        require(Path(name).name == name and sha(directory/name) == digest, 'Dataset bytes changed')
    for name, digest in m['history_sha256'].items():
        require(sha(ROOT/name) == digest, 'Historical bytes changed')
    ids, texts, articles = set(), set(), set()
    for split, size in [('dev',56),('test',120)]:
        ds, inputs = read(directory/f'{split}.dataset.json'), read(directory/f'{split}.inputs.json')
        rows = ds['samples']
        require(len(rows) == size and Counter(s['gold']['verdict'] for s in rows) ==
                {'SUPPORTED': size//2, 'REFUTED': size//2}, 'Size/class balance differs')
        require(inputs == [evidence_input(s) for s in rows], 'Gold/input projection differs')
        validate_inputs(inputs)
        for s in rows:
            text, article = normalized_text(s['text']), canonical_article(s['upstream_record']['fact_checking_article'])
            require(s['id'] not in ids and text not in texts and article not in articles, 'Cross-split duplicate')
            ids.add(s['id']); texts.add(text); articles.add(article)
    return m
