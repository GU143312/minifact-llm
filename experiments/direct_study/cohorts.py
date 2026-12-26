"""Build historical calibration/bridge and an independent AVeriTeC negative-only safety panel."""
from collections import Counter

from accuracy_study.capacity import inventory
from accuracy_study.trial import FILES, packets, verify_projection
from direct_study.common import F, HOME, ROOT, T, digest, object_sha, read, require, sha
from direct_study.overlap import Index
from mechanism_study.history import DEFAULT
from scripts.build_improvement_data import exclusion, evidence_input, sample
from scripts.select_news_structure_validation import article, history


def item(split, idx, raw, row, old_id=None):
    evidence = [dict(question=e['question'], answer=e['answer']) for e in row['evidence']]
    return dict(code=f'av/{split}/{idx}', source='AVeriTeC', article=article(raw['fact_checking_article']),
                text=row['text'], label={'Refuted': F, 'Supported': T}[raw['label']], context=row['context'],
                evidence=evidence, answers=[e['answer'] for e in evidence],
                extra=dict(split=split, old_id=old_id, raw_sha256=object_sha(raw)))


def previous():
    """These labels have already been used. They cannot establish independent accuracy."""
    rows, _ = packets()
    former = {}
    for stage, examples in rows.items():
        key = read(FILES[stage][1])['samples']
        verify_projection(examples, key)
        group = []
        for row, record in zip(examples, key):
            provenance = record['provenance']
            rec = item(provenance['original_split'], provenance['source_record_index'],
                       record['upstream_record'], row, row['id'])
            require(rec['label'] == record['gold']['verdict'], 'Historical label drift')
            group.append(rec)
        former[stage] = group
    return former


def upstream():
    prior = read(ROOT/'reports/mechanism_20261213/exposure.json')
    rows = {}
    for split, checksum in prior['upstream'].items():
        path = HOME / 'datasets/averitec' / (split + '.json')
        require(sha(path) == checksum, 'AVeriTeC bytes changed')
        rows[split] = read(path)
    return rows


def cohorts(log):
    # This also verifies historical sources, exposure ledger and both old candidate pools.
    require(inventory() == read(ROOT / 'reports/accuracy_20261214/capacity.json'),
            'Previous exposure ceiling differs')
    sources = upstream()
    former = previous()
    ledger = read(DEFAULT/'exposure_indices.json')
    first = read(DEFAULT.parent/'source_isolation_selection_20261202/pool.json')
    second = read(DEFAULT.parent/'news_structure_selection_20261202/selection_pool.json')
    taken = {(i['split'], i['index']) for i in ledger}
    taken.update((x['source_split'], x['source_index']) for x in first['candidates'])
    taken.update(('dev', x['source_index']) for x in second['candidates'])
    old = Index()
    all_articles = Index()
    texts, urls, files = history()
    log['history'] = dict(data_files_sha256=object_sha(files), texts=len(texts), articles=len(urls),
                          protected_indices=len(taken))
    for ix in (old, all_articles):
        for text in sorted(texts):
            ix.add(text)
        ix.articles.update(urls)
    for split, records in sources.items():
        for i, record in enumerate(records):
            evidence = [a['answer'] for q in record['questions'] for a in q['answers']
                        if isinstance(a.get('answer'), str)]
            link = article(record['fact_checking_article'])
            all_articles.add(record['claim'], link, evidence)
            if (split, i) in taken:
                old.add(record['claim'], link, evidence)

    # Earlier exposed AVeriTeC records may supplement the 80 fitting examples, never the test.
    # Keep all historical benchmark and test articles, claims and evidence out of the supplement.
    fit_block = Index()
    for stage in former.values():
        for record in stage:
            fit_block.include(record)
    for r in read(ROOT/'data/pipeline_repair_v1/test.dataset.json')['samples']:
        raw = r['upstream_record']
        fit_block.add(r['text'], article(raw['fact_checking_article']),
                      [a['answer'] for q in raw['questions'] for a in q['answers']
                       if isinstance(a.get('answer'), str)])
    extra = []
    allow = {'phase1/dataset', 'phase1_candidate', 'phase3/dataset', 'phase3_exclusion',
             'isolation_review', 'structure_review', 'pipeline_candidate'}
    for r in sorted(ledger, key=lambda z: digest('extra/' + z['split'] + '/' + str(z['index']))):
        if not set(r['uses']).issubset(allow):
            continue
        split, i = r['split'], r['index']
        raw = sources[split][i]
        if exclusion(i, raw):
            continue
        record = item(split, i, raw, evidence_input(sample(i, raw, 'dev', i)))
        if not fit_block.inspect(record):
            extra.append(record)
            fit_block.include(record)

    negative = []
    audit = log.setdefault('av_new', Counter())
    for split, records in sources.items():
        for i, raw in enumerate(records):
            if (split, i) in taken or raw['label'] != 'Refuted' or exclusion(i, raw):
                continue
            projected = evidence_input(sample(i, raw, 'dev', i))
            record = item(split, i, raw, projected)
            reason = old.inspect(record)
            if reason:
                audit['prior_'+reason] += 1
                continue
            audit['eligible'] += 1
            negative.append(record)
    return former, extra, negative, all_articles
