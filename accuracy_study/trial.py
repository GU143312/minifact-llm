"""Stage boundaries. Inference reads only label-free packets, never opens an answer file."""
from collections import Counter
from itertools import combinations
import math
import re

from accuracy_study.design import (T, F, U, CANDIDATES, DIAGNOSTICS, READINGS, USES,
                                   choose, counts, decide, features, fit, score)
from mechanism_study.cohort import INPUT
from mechanism_study.history import DEFAULT, immutable
from next_eval.common import ROOT, object_sha, read, require, sha, validate_inputs
from scripts.build_improvement_data import evidence_input
from scripts.curate_phase1 import normalized_text
from scripts.select_news_structure_validation import article

BASE = DEFAULT.parent/'accuracy_20261214_r1'
REPORT = ROOT/'reports/accuracy_20261214'
FILES = {
    'fit': (ROOT/'data/improvement/holdout_evidence_inputs.json',
            ROOT/'data/improvement/holdout_dataset.json', 80),
    'dev': (ROOT/'data/pipeline_repair_v1/dev.inputs.json',
            ROOT/'data/pipeline_repair_v1/dev.dataset.json', 56),
    'history': (INPUT, INPUT.parent/'dataset.json', 200),
}
METHODS = ('D', *CANDIDATES, *DIAGNOSTICS)


def articles(row):
    return {name for e in row['evidence'] if (name := article(e['url']))}


def packets():
    result, metadata, seen = {}, {}, set()
    for group, (path, answers, n) in FILES.items():
        manifest = read(path.parent/'manifest.json')['artifacts_sha256']
        require(all(sha(p) == manifest[p.name] for p in (path, answers)), 'Data bytes differ')
        rows = read(path)
        validate_inputs(rows)
        ids = [r['id'] for r in rows]
        require(len(rows) == n and not seen.intersection(ids) and
                all(re.fullmatch(r'MF[IRN]-[A-Z0-9-]+', sid) for sid in ids), 'Invalid stage IDs')
        seen.update(ids)
        result[group] = rows
        metadata[group] = dict(n=n, inputs_sha256=sha(path), answer_bytes_sha256=sha(answers),
                               ordered_ids_sha256=object_sha(ids))
    keys = {s: [(normalized_text(r['text']), articles(r)) for r in rows]
            for s, rows in result.items()}
    for a, b in combinations(result, 2):
        for text, links in keys[a]:
            for other, refs in keys[b]:
                x, y = set(text.split()), set(other.split())
                require(text != other and not links.intersection(refs) and
                        len(x & y) <= .35 * len(x | y), 'Cross-stage overlap, review before running')
    return result, metadata


def projection(stage, base=BASE):
    """Only read previously sealed stage outputs here, before generating a later packet."""
    if stage == 'fit':
        return list(READINGS), {}, None
    prior = base/'fit'/'outcome.json'
    model = read(prior)['model']
    links = {'fit_sha256': sha(prior)}
    if stage == 'dev':
        return list(READINGS), links, model
    require(stage == 'history', 'Unknown stage')
    dev = base/'dev'/'outcome.json'
    record = read(dev)
    links['dev_sha256'] = sha(dev)
    winner = record['winner']
    require(winner in CANDIDATES and winner == choose(record['summary']), 'No eligible method')
    return [k for k in READINGS if k == 'D' or k in USES[winner]], links, model


def confidence(method, calls, model, verdict):
    """Generated verdict logprobs and combination scores must always be named separately."""
    if verdict not in (T, F):
        return None
    if method in READINGS:
        return calls[method]['label_lp']
    if any(calls[k]['verdict'] is None for k in USES[method]):
        return None
    if method in ('CAL', 'RESCUE'):
        p = score(calls, model)
        return p if verdict == T else 1 - p
    if method in ('VOTE', 'SAFE'):
        values = [calls[k]['verdict'] for k in ('Q', 'L', 'B', 'E' if method == 'VOTE' else 'D')]
        return (values + [decide('PAIR', calls)]).count(verdict)/5
    return None


def score_type(method):
    if method in READINGS:
        return 'mean_generated_verdict_logprob'
    if method in ('CAL', 'RESCUE'):
        return 'fitted_score_for_returned_class'
    if method in ('VOTE', 'SAFE'):
        return 'vote_fraction_for_returned_class'
    return 'not_defined'


def thresholds(values):
    available = sorted(v for v in values if v is not None)
    return {str(q): available[len(available)*q//100] if available else None for q in (0, 10, 20)}


def summarize(methods, cases, gold, model):
    truth = list(gold.values())
    summary, cuts = {}, {}
    for method in methods:
        pred = [cases[s]['predictions'][method] for s in gold]
        costs = [cases[s]['readings'][k] for s in gold for k in USES[method]]
        values = [confidence(method, cases[s]['readings'], model, v) for s, v in zip(gold, pred)]
        cuts[method] = {'type': score_type(method), 'quantiles_pct': thresholds(values)}
        summary[method] = {**counts(truth, pred), 'seconds': math.fsum(c['seconds'] for c in costs),
                           'calls': len(costs), 'invalid_calls': sum(c['verdict'] is None for c in costs),
                           'input_tokens': sum(c['input_tokens'] for c in costs),
                           'generated_tokens': sum(c['generated_tokens'] for c in costs),
                           'peak_bytes': max(c['peak_bytes'] for c in costs)}
    return summary, cuts


def sealed(stage, base=BASE):
    root = base/stage
    done = read(root/'completed.json')
    session = read(root/'session.json')
    require(session['registration_sha256'] == sha(base/'registration.json') and
            done['session_sha256'] == sha(root/'session.json') and
            read(root/'audit.json') == {'tokenizer_replay_ok': True, 'completed_sha256': sha(root/'completed.json')},
            'Incomplete prediction audit')
    return done


def verify_projection(rows, records):
    """The source also has reporting_source. Only the frozen evidence projection is model input."""
    require(rows == [evidence_input(record) for record in records], 'Input-key mismatch')


def answer_key(stage, rows, base=BASE):
    """The only place answer files are parsed, after prediction and replay checks."""
    sealed(stage, base)
    p = FILES[stage][1]
    require(sha(p) == read(base/'registration.json')['data'][stage]['answer_bytes_sha256'],
            'Changed answer bytes')
    records = read(p)['samples']
    verify_projection(rows, records)
    gold = {r['id']: r['gold']['verdict'] for r in records}
    require(Counter(gold.values()) == {T: len(rows)//2, F: len(rows)//2}, 'Unexpected class counts')
    refs = [r['provenance']['source_record_sha256'] for r in records]
    seen = {src for other in list(FILES)[:list(FILES).index(stage)]
            for src in read(base/other/'outcome.json')['source_hashes']}
    require(len(set(refs)) == len(rows) and not seen.intersection(refs), 'Duplicate upstream records')
    return gold, refs


def evaluate(stage, base=BASE):
    done = sealed(stage, base)
    rows = packets()[0][stage]
    keys, upstream, model = projection(stage, base)
    current = read(base/stage/'session.json')
    require(current['dependencies'] == upstream and current['readings'] == keys,
            'Changed dependencies for scoring')
    cases = done['cases']
    gold, refs = answer_key(stage, rows, base)
    require(list(gold) == list(cases), 'Wrong order of predictions')
    output = dict(stage=stage, completed_sha256=sha(base/stage/'completed.json'), source_hashes=refs)
    if stage == 'fit':
        x = [features(cases[s]['readings']) for s in gold]
        output['model'] = fit(x, list(gold.values()))
    else:
        methods = METHODS if stage == 'dev' else ('D', read(base/'dev'/'outcome.json')['winner'])
        totals, quantiles = summarize(methods, cases, gold, model)
        output.update(summary=totals, fit_sha256=upstream['fit_sha256'])
        if stage == 'dev':
            output.update(winner=choose(totals), frozen_thresholds=quantiles)
        else:
            output.update(winner=methods[-1], dev_sha256=upstream['dev_sha256'])
    immutable(base/stage/'outcome.json', output)
    return output
