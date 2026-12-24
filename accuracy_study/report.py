"""Export compact, non-personal evidence and recompute the study without model weights."""
import argparse
from collections import Counter
import csv
import math
from statistics import fmean

from accuracy_backend import LABEL_MAP
from accuracy_study.design import (CANDIDATES, DIAGNOSTICS, T, F, U, READINGS, USES, choose,
                                   counts, decide, eligible, features, fit, headline, request)
from accuracy_study.statistics import RISKS, change_flags, clusters, paired, plan_power, selective
from accuracy_study.trial import (BASE, FILES, METHODS, REPORT, confidence, packets, score_type, sealed,
                                  summarize, verify_projection)
from mechanism_study.design import messages, rotate
from mechanism_study.history import immutable, table
from next_eval.common import ROOT, object_sha, read, require, sha


def compact(stage, base):
    done = sealed(stage, base)
    session = read(base/stage/'session.json')
    s = done['stats']
    require(all(h['exact_copy'] for h in done['health']) and len(done['health']) == 3 and
            s['tokenizer_replayed_calls'] == s['generation_calls'] == s['decision_traces']+3,
            'Missing copies or calls')
    records = []
    for sid, case in done['cases'].items():
        for key, c in case['readings'].items():
            record = read(base/stage/'journal'/sid/(key+'.json'))
            require(object_sha(record) == case['calls'][key], 'Raw call differs from completion')
            g = record['generation']
            lp = g['first_label_lp']
            records.append(dict(stage=stage, id=sid, reading=key, verdict=c['verdict'] or 'INVALID',
                                lp_TRUE=lp['TRUE'], lp_FALSE=lp['FALSE'], lp_UNKNOWN=lp['UNKNOWN'],
                                generated_label_lp=c['label_lp'], first_token=g['generated_token_ids'][0],
                                eos=int(g['ended_with_eos']), seconds=c['seconds'], peak_bytes=c['peak_bytes'],
                                input_tokens=c['input_tokens'], generated_tokens=c['generated_tokens'],
                                messages_sha256=object_sha(g['messages'])))
    info = dict(stats=s, health=3, session_sha256=sha(base/stage/'session.json'),
                completed_sha256=sha(base/stage/'completed.json'), outcome_sha256=sha(base/stage/'outcome.json'),
                device_map_sha256=object_sha(session['execution']['device_map']),
                dependencies=session['dependencies'], call_order=session['readings'],
                calls_sha256=object_sha(records))
    return records, info


def export(base=BASE, destination=REPORT):
    from accuracy_study.capacity import inventory
    from accuracy_study.recovery import receipt
    from accuracy_study.run import pipeline
    pipeline(audit=True, base=base)
    winner = read(base/'dev'/'outcome.json')['winner']
    logs, info = [], {}
    for stage in (FILES if winner else ('fit', 'dev')):
        items, info[stage] = compact(stage, base)
        logs.extend(items)
    immutable(destination/'registration.json', read(base/'registration.json'))
    immutable(destination/'recovery.json', receipt())
    immutable(destination/'capacity.json', inventory())
    table(destination/'calls.csv', logs)
    immutable(destination/'runs.json', info)
    results = rebuild(destination, save=True)
    for stage in ('dev', 'history'):
        if stage in results:
            outcome = read(base/stage/'outcome.json')
            require(outcome['summary'] == results[stage]['summary'] and
                    outcome['winner'] == results['selected_on_dev'], 'Offline comparison differs')
            if stage == 'dev':
                require(outcome['frozen_thresholds'] == results['thresholds'], 'Thresholds differ')
    return results


def read_csv(p):
    with p.open('r', encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def parse_call(row, reg):
    for k in ('peak_bytes', 'input_tokens', 'generated_tokens', 'first_token', 'eos'):
        row[k] = int(row[k])
    for k in ('lp_TRUE', 'lp_FALSE', 'lp_UNKNOWN', 'seconds'):
        row[k] = float(row[k])
    row['generated_label_lp'] = float(row['generated_label_lp']) if row['generated_label_lp'] else None
    v = None if row['verdict'] == 'INVALID' else row['verdict']
    lp = {k: row['lp_'+k] for k in LABEL_MAP}
    require(v in (T, F, U, None) and (row['eos'] or v is None) and row['eos'] in (0, 1)
            and (v is None) == (row['generated_label_lp'] is None), 'Invalid prediction')
    require(all(math.isfinite(x) and x <= 0.00001 for x in lp.values())
            and sum(map(math.exp, lp.values())) <= 1.00001, 'Invalid first-step scores')
    if row['first_token'] in reg['label_ids'].values():
        raw = next(k for k, idx in reg['label_ids'].items() if idx == row['first_token'])
        require(lp[raw] >= max(lp.values())-1e-5 and (v is None or v == LABEL_MAP[raw]), 'Greedy mismatch')
        if v is not None:
            require(abs(row['generated_label_lp']-lp[raw]) < 1e-5, 'Incorrect generated logprob')
    require(row['seconds'] > 0 and row['input_tokens'] > 0 and row['peak_bytes'] > 0 and
            0 < row['generated_tokens'] <= 16, 'Impossible inference cost')
    return dict(verdict=v, first_label_lp=lp, label_lp=row['generated_label_lp'],
                **{k: row[k] for k in ('seconds', 'peak_bytes', 'input_tokens', 'generated_tokens')})


def reassemble(stage, logs, rows, reg, info, keys, methods, model):
    """Verify message binding, call order and denominators before deriving submitted decisions."""
    lines = [r.copy() for r in logs if r['stage'] == stage]
    require(keys == info['call_order'] and len(lines) == len(rows)*len(keys), 'Unexpected reading set')
    cases = {}
    iterator = iter(lines)
    for i, r in enumerate(rows):
        data = {}
        for k in rotate(keys, i):
            rec = next(iterator)
            require((rec['id'], rec['reading']) == (r['id'], k) and rec['messages_sha256'] ==
                    object_sha(messages(*request(r, k))), 'Reading bound to different data')
            data[k] = parse_call(rec, reg)
        cases[r['id']] = dict(readings=data, predictions={k: decide(k, data, model) for k in methods})
    require(info['calls_sha256'] == object_sha(lines), 'Compact trace changed')
    require(info['stats']['generations_without_eos'] == sum(1-r['eos'] for r in lines), 'EOS accounting')
    by_reading = {}
    for k in keys:
        group = [r for r in lines if r['reading'] == k]
        invalid = [r for r in group if r['verdict'] == 'INVALID']
        lp = [r['generated_label_lp'] for r in group if r['generated_label_lp'] is not None]
        by_reading[k] = dict(n=len(group), invalid=len(invalid), no_eos=sum(1-r['eos'] for r in group),
                             invalid_starting_with_label=sum(r['first_token'] in reg['label_ids'].values()
                                                             for r in invalid),
                             mean_valid_label_lp=fmean(lp) if lp else None,
                             valid_label_lp_n=len(lp), seconds=math.fsum(r['seconds'] for r in group))
    return cases, by_reading


def scored_key(stage, rows, previous):
    data = read(FILES[stage][1])['samples']
    verify_projection(rows, data)
    refs = {r['provenance']['source_record_sha256'] for r in data}
    require(not refs.intersection(previous) and len(refs) == len(rows), 'Upstream duplication')
    previous.update(refs)
    gold = {r['id']: r['gold']['verdict'] for r in data}
    require(Counter(gold.values()) == {T: len(rows)//2, F: len(rows)//2}, 'Bad label counts')
    return gold


def movement(y, d, v):
    if d == y:
        return 'both_correct' if v == y else 'loss'
    return 'win' if v == y else 'both_incorrect'


def detail(stage, method, cases, gold, model):
    record = []
    for sid, y in gold.items():
        case = cases[sid]
        d, v = case['predictions']['D'], case['predictions'][method]
        readings = case['readings']
        invalid = [k for k in USES[method] if readings[k]['verdict'] is None]
        diff = [b-a for a, b in zip(change_flags(y, d), change_flags(y, v))]
        record.append(dict(stage=stage, id=sid, method=method, benchmark=y, direct=d or 'INVALID',
                           predicted=v or 'INVALID', transition=movement(y, d, v),
                           delta_accuracy=diff[0], delta_strict=diff[1], delta_missed=diff[2],
                           delta_fp=diff[3], invalid_readings=' '.join(invalid),
                           fallback=int(method in ('SAFE', 'RESCUE') and bool(invalid)),
                           score_type=score_type(method), score=confidence(method, readings, model, v)))
    return record


def limits(baseline, truth, predictions):
    """Hindsight ceilings only. No oracle output is eligible, selected or sent to a model."""
    return dict(required_for_over_80=4*len(truth)//5+1,
                perfect_refute_only=sum(y == F or y == v for y, v in zip(truth, baseline)),
                perfect_abstentions_only=sum(y == v or v not in (T, F) for y, v in zip(truth, baseline)),
                could_be_right_in_registered_menu=sum(any(v[i] == y for v in predictions)
                                                       for i, y in enumerate(truth)))


def analyze(stage, cases, gold, methods, rows, model, frozen, ledger, curves):
    truth = list(gold.values())
    pred = {m: [cases[s]['predictions'][m] for s in gold] for m in methods}
    b = pred['D']
    summary, cuts = summarize(methods, cases, gold, model)
    policies = cuts if stage == 'dev' else frozen
    ids = clusters(rows)
    measures = {}
    for m in methods:
        recs = detail(stage, m, cases, gold, model)
        ledger.extend(recs)
        values = [r['score'] for r in recs]
        policy = policies[m]
        series = selective(truth, pred[m], values, policy['quantiles_pct'])
        for point in series.pop('curve'):
            curves.append(dict(stage=stage, method=m, score_type=policy['type'], **point))
        stats = dict(score_type=policy['type'], selective=series,
                     numerical_checks=headline(summary[m], summary['D']),
                     affected_by_invalid=sum(bool(r['invalid_readings']) for r in recs),
                     fallbacks=sum(r['fallback'] for r in recs),
                     affected_incorrect=sum(bool(r['invalid_readings']) and r['predicted'] != r['benchmark']
                                            for r in recs),
                     by_class_correct={label: sum(y == v == label for y, v in zip(truth, pred[m]))
                                       for label in (T, F)})
        if m != 'D':
            stats.update(relative_gate=eligible(summary['D'], summary[m]), paired=paired(truth, b, pred[m], ids))
        if stage == 'dev':
            stats['subgroups'] = {}
            for name in ('MFI', 'MFR'):
                idx = [i for i, r in enumerate(rows) if r['id'].startswith(name+'-')]
                stats['subgroups'][name] = counts([truth[i] for i in idx], [pred[m][i] for i in idx])
        measures[m] = stats
    return dict(summary=summary, methods=measures,
                bounds=limits(b, truth, [v for m, v in pred.items() if m not in DIAGNOSTICS])), cuts


def old_anchor():
    ledger = read_csv(ROOT/'reports/mechanism_20261213/pairs_200.csv')
    originals = {r['id']: r for r in ledger}
    b = counts([r['benchmark'] for r in ledger], [r['D'] for r in ledger])
    require(len(originals) == len(ledger) == 200 and b['correct'] == 144, 'Historical anchor differs')
    return b, originals


def compare_archive(cases, gold, logs, rows, archive):
    require(set(gold) == set(archive) and all(y == archive[s]['benchmark'] for s, y in gold.items()),
            'Historical key differs')
    same = [r['messages_sha256'] == archive[r['id']]['d_prompt_sha256'] for r in logs
            if r['stage'] == 'history' and r['reading'] == 'D']
    require(len(same) == 200 and all(same), 'Historical D prompt changed')
    return dict(identical_prompts=len(same), comparison=paired(list(gold.values()),
        [archive[s]['D'] for s in gold], [cases[s]['predictions']['D'] for s in gold], clusters(rows)))


def rebuild(p=REPORT, save=False):
    rows, data = packets()
    reg, runs = read(p/'registration.json'), read(p/'runs.json')
    require(data == reg['data'] and list(CANDIDATES) == reg['candidates'], 'Data or menu differs')
    require(all(sha(ROOT/k) == h for k, h in reg['sources'].items()), 'Registered source mismatch')
    logs = read_csv(p/'calls.csv')
    require(set(r['stage'] for r in logs) == set(runs), 'Extra stage')
    seen, ledger, curves = set(), [], []
    results = dict(historical_anchor=old_anchor()[0], format_by_stage={}, independent_evaluation=False,
                   promotion=False, default='D')
    model, winner, thresholds = None, None, None
    for stage in FILES:
        if stage == 'history' and winner is None:
            require(stage not in runs, 'Unexpected regression data')
            break
        keys = list(READINGS) if stage != 'history' else [k for k in READINGS if k == 'D' or k in USES[winner]]
        methods = () if stage == 'fit' else METHODS if stage == 'dev' else ('D', winner)
        cases, formats = reassemble(stage, logs, rows[stage], reg, runs[stage], keys, methods, model)
        results['format_by_stage'][stage] = formats
        gold = scored_key(stage, rows[stage], seen)
        if stage == 'fit':
            model = fit([features(cases[s]['readings']) for s in gold], list(gold.values()))
            results['fit'] = {**model, 'weights': [round(w, 10) for w in model['weights']]}
            continue
        require(runs[stage]['dependencies']['fit_sha256'] == runs['fit']['outcome_sha256'],
                'Unfrozen calibrator')
        if stage == 'history':
            require(runs[stage]['dependencies']['dev_sha256'] == runs['dev']['outcome_sha256'],
                    'Selection not frozen')
        results[stage], cuts = analyze(stage, cases, gold, methods, rows[stage], model, thresholds, ledger, curves)
        if stage == 'dev':
            winner = choose(results['dev']['summary'])
            thresholds = cuts
            results['selected_on_dev'] = winner
            results['thresholds'] = thresholds
        else:
            results['baseline_replay'] = compare_archive(cases, gold, logs, rows[stage], old_anchor()[1])
    observed = results['dev']['methods'][winner]['paired']['discordance'] if winner else None
    capacity = read(p/'capacity.json')['strict']['balanced_upper']
    power = plan_power(capacity, observed)
    results['screen'] = 'none_eligible' if winner is None else (
        'survived_history' if results['history']['methods'][winner]['relative_gate'] else 'failed_history')
    files = {'pairs.csv': ledger, 'risk_coverage.csv': curves, 'results.json': results, 'power.json': power}
    if not save:
        require(all((p/k).is_file() for k in files), 'Missing public reports')
    for filename, value in files.items():
        (table if isinstance(value, list) else immutable)(p/filename, value)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['export', 'verify'])
    result = export() if parser.parse_args().action == 'export' else rebuild()
    print(result['screen'], result['selected_on_dev'], result['default'])
