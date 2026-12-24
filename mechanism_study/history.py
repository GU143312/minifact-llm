"""Reconstruct the 200 pairs from raw generations. Count data use without releasing new events."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import io

from next_eval.backend import ReplayBackend
from next_eval.common import ROOT, check_sources, object_sha, read, require, sha, write_new
from scripts.curate_phase1 import normalized_text
from scripts.select_news_structure_validation import article
from mechanism_study.cohort import INPUT, METRICS, RAW_NAME, REPORT, cohort, group

DEFAULT = Path('E:/MiniFact-LLM-runtime/experiments/mechanism_20261213')
GOLD = INPUT.parent / 'dataset.json'


def immutable(path, data):
    if path.exists():
        require(read(path) == data, 'Existing artifact differs: ' + path.name)
    else:
        write_new(path, data)


def table(path, records):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    data = buf.getvalue().encode('utf-8-sig')
    if path.exists():
        require(path.read_bytes() == data, 'Existing table differs: ' + path.name)
    else:
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as stream:
            stream.write(data)


def historic(directory):
    y = directory.parent / RAW_NAME
    metrics = read(METRICS)
    for path, key in [(y/'news.freeze.copy.json', 'freeze_sha256'), (y/'news.run.json', 'run_sha256'),
                      (GOLD, 'gold_sha256')]:
        require(sha(path) == metrics[key], 'Historical bytes differ: ' + key)
    freeze = read(y/'news.freeze.copy.json')
    check_sources(freeze['files_sha256'])
    rows = read(INPUT)
    require(sha(INPUT) == freeze['inputs_sha256'] and sha(GOLD) == freeze['gold_sha256'],
            'Historic inputs changed')
    raw = read(y/'news.run.json')
    require(raw['completed'] and raw['freeze_sha256'] == metrics['freeze_sha256'], 'Incomplete historical run')
    row_map = {r['id']: r for r in rows}
    results = {r['id']: r['arms'] for r in raw['results']}
    truth = {r['id']: r['gold']['verdict'] for r in read(GOLD)['samples']}
    require(len(results) == len(raw['results']) == len(truth) == 200 and
            set(results) == set(row_map) == set(truth), 'Original IDs differ')
    by_id = {r['id']: r for r in metrics['case_ledger']}
    for sid, arms in results.items():
        m = by_id[sid]
        require(truth[sid] == m['whole_sample_gold'], 'Gold differs')
        for a in 'DEF':
            ReplayBackend(arms[a]).check(row_map[sid], a)
            verdict = arms[a]['verdict']
            require(verdict == m['arms'][a]['verdict'] and
                    (verdict == truth[sid]) == m['arms'][a]['correct'], 'Raw decision disagrees with ledger')
        require(arms['E']['calls'] == arms['F']['calls'] and arms['E']['rounds'] == arms['F']['rounds']
                and len(arms['F']['rounds']) == 1 and not arms['F']['rounds'][0]['feedback_used'],
                'Historical feedback branch changed')
    return freeze, raw, row_map, results, truth


def week_one(directory=DEFAULT):
    freeze, run, rows, results, truth = historic(directory)
    export, timings = [], {}
    selected = {r['id']: t for t, r in cohort().items()}
    for sid, a in results.items():
        f = a['F']
        gold = truth[sid]
        g = group({'arms': {k: {'correct': a[k]['verdict'] == gold} for k in 'DF'}})
        export.append(dict(id=sid, diagnostic=selected.get(sid, ''), benchmark=gold, transition=g,
            **{k: a[k]['verdict'] for k in 'DEF'}, accepted=len(f['extraction']['accepted']),
            rejected=len(f['extraction']['rejected']), errors=len(f['extraction']['errors']),
            checks=len(f['rounds'][0]['checks']), rounds=len(f['rounds']),
            E_F_identical=a['E']['calls'] == f['calls'], d_seconds=a['D']['elapsed_seconds'],
            f_seconds=f['elapsed_seconds'], d_prompt_sha256=object_sha(a['D']['generation']['messages']),
            f_prompt_sha256=object_sha(f['generation']['messages'])))
    for k in 'DEF':
        arms = [v[k] for v in results.values()]
        gen = [c['generation'] for a in arms for c in a['calls']]
        timings[k] = dict(n=len(arms), seconds=sum(a['elapsed_seconds'] for a in arms),
            calls=len(gen), input_tokens=sum(len(g['prompt_input_ids']) for g in gen),
            output_tokens=sum(len(g['generated_token_ids']) for g in gen),
            peak_cuda_bytes=max(a['peak_cuda_allocated_bytes'] for a in arms))
    selected_rows = [r for r in export if r['diagnostic']]
    totals = dict(run_sha256=sha(directory.parent/RAW_NAME/'news.run.json'),
        gold_sha256=sha(GOLD), inputs_sha256=sha(INPUT), frozen_sources=len(freeze['files_sha256']),
        pair_counts=dict(Counter(r['transition'] for r in export)),
        selected_by_group_gold=dict(Counter(r['transition']+'_'+r['benchmark'] for r in selected_rows)),
        regressions_with_extraction=sum(r['transition']=='regression' and r['accepted']>0 for r in export),
        arms=timings, identical_E_F_call_sequences=sum(r['E_F_identical'] for r in export),
        active_revisions=sum(r['rounds']>1 for r in export))
    require(totals['pair_counts']==dict(regression=44,repair=18,both_right=100,both_wrong=38)
            and totals['regressions_with_extraction']==35, 'Discrepancy with archive')
    table(REPORT/'pairs_200.csv', export)
    immutable(REPORT/'history.json', totals)
    return totals


def inventory(directory=DEFAULT):
    """Bound the pool by index, article and normalized text. No new task items are exported."""
    datasets = directory.parents[1]/'datasets/averitec'
    sources = {s: read(datasets/(s+'.json')) for s in ('dev','train')}
    first = read(directory.parent/'source_isolation_selection_20261202/pool.json')
    screen = read(ROOT/'reports/source_isolation_20261202/selection.json')
    structure = read(directory.parent/'news_structure_selection_20261202/selection_pool.json')
    screen2 = read(ROOT/'reports/news_structure_20261202/selection_screen.json')
    require(sha(directory.parent/'source_isolation_selection_20261202/pool.json')==screen['pool_sha256']
            and sha(directory.parent/'news_structure_selection_20261202/selection_pool.json')==screen2['selection_pool_sha256'],
            'Old candidate pools changed')
    for s in sources:
        require(sha(datasets/(s+'.json'))==first['source_sha256'][s], 'Upstream hash mismatch')
    used = defaultdict(set)
    def add(split, idx, use):
        require(idx in range(len(sources[split])), 'Bad upstream index')
        used[split,idx].add(use)
    datasets_used = ('phase1/dataset', 'phase3/dataset', 'improvement/dev_dataset', 'improvement/holdout_dataset',
                     'next_eval_v1/dataset','next_eval_v2/dataset','pipeline_repair_v1/dev.dataset',
                     'pipeline_repair_v1/test.dataset')
    for name in datasets_used:
        data = read(ROOT/'data'/(name+'.json'))
        split = Path(data['source']['file']).stem
        for sample in data['samples']:
            add(split, sample['provenance']['source_record_index'], name)
        for idx in data.get('excluded_source_indices', []):
            add(split, idx, 'news_event_exclusion')
        for idx in data.get('selection_audit',{}).get('candidate_source_indices',[]):
            add(split, idx, 'phase1_candidate')
        for idx in data.get('selection_audit',{}).get('duplicate_rejections_in_rank_order',{}):
            add(split, int(idx), 'phase3_exclusion')
    for item in read(ROOT/'data/pipeline_repair_v1/agent_screening.json')['items']:
        add('train',item['source_index'],'pipeline_candidate')
    for item in screen2['screen']:
        x = next(x for x in structure['candidates'] if x['input']['id']==item['id'])
        add('dev',x['source_index'],'structure_review')
    # The archived preview records give two bounds. Reserve the entire inclusive range.
    start,end = screen['additional_preview_only_ranks']
    for i,x in enumerate(first['candidates']):
        if i<=screen['screened_through_rank']:
            require(screen['ledger'][i]['id']==x['input']['id'],'Old screening order differs')
            add(x['source_split'],x['source_index'],'isolation_review')
        elif start<=i<=end:
            add(x['source_split'],x['source_index'],'isolation_preview_buffer')
    known = set(used)
    def keys(s,i):
        r=sources[s][i]
        return normalized_text(r['claim']),article(r['fact_checking_article'])
    texts, articles = set(),set()
    for s,i in known:
        t,a=keys(s,i)
        texts.add(t)
        if a: articles.add(a)
    for s,rows in sources.items():
        for i in range(len(rows)):
            t,a=keys(s,i)
            if (s,i) not in known:
                if t in texts: add(s,i,'same_text')
                if a and a in articles: add(s,i,'same_article')
    # Reserve all previously generated ranking pools as a separate sensitivity bound.
    pooled={(x['source_split'],x['source_index']) for x in first['candidates']}
    pooled.update(('dev',x['source_index']) for x in structure['candidates'])
    pool_texts={keys(*k)[0] for k in pooled}
    pool_articles={keys(*k)[1] for k in pooled}-{''}
    for s,rows in sources.items():
        for i in range(len(rows)):
            t,a=keys(s,i)
            if t in pool_texts or a in pool_articles:
                pooled.add((s,i))
    counts={}
    for s,rows in sources.items():
        all_rows={(s,i) for i in range(len(rows))}
        left=all_rows-used.keys()
        strict=left-pooled
        counts[s]=dict(records=len(rows),known_or_buffered=len(known & all_rows),
            extra_text_or_article_matches=len((used.keys()-known)&all_rows),upper_bound=len(left),
            outside_ranked_pools=len(strict),binary_outside_pools=sum(
                rows[i]['label'] in ('Supported','Refuted') for _,i in strict),
            by_nonexclusive_use=dict(Counter(v for k in known & all_rows for v in used[k])))
    ledger=[dict(split=s,index=i,uses=sorted(uses)) for (s,i),uses in sorted(used.items())]
    immutable(directory/'exposure_indices.json',ledger)
    out=dict(upstream=first['source_sha256'],exclusion_ledger_sha256=object_sha(ledger),counts=counts,
             reserved_preview_indices_inclusive=[start,end],remaining_independent_events=None,
             scope='Record upper bounds only. No entity/time event adjudication or contamination guarantee.')
    immutable(REPORT/'exposure.json',out)
    return out


if __name__=='__main__':
    print(week_one())
    print(inventory())
