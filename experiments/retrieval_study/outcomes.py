"""Deterministic public decision reconstruction and private journal-to-release join."""
import argparse
from collections import Counter
import math

from direct_study.common import F, T, U, object_sha, read, require, sha
from .core import OUT, RUN, ROOT
from .coverage import save, separate

CONFIG = dict(policy='fallback', lower=-.05, upper=.2)
DOMAINS = ('quantity', 'climate', 'trace')


def guard(original, first, direct, mixed):
    if first is not None and first[1] >= .8 and direct == mixed == F:
        return F
    return original


def decode(direct, score):
    require(direct in (T, F, U, None) and math.isfinite(score), 'Invalid model decision')
    if score <= CONFIG['lower']:
        return F
    return T if score > CONFIG['upper'] else direct


def check_value(z):
    require(set(z) == {'D', 'C', 'score', 'fallback', 'deferred'} and
            type(z['deferred']) is int and z['deferred'] >= 0, 'Incomplete result')
    require(z['C'] == decode(z['D'], z['score']) and
            z['fallback'] is (CONFIG['lower'] < z['score'] <= CONFIG['upper']),
            'Threshold drift')


def compact(z):
    value = dict(D=z['baseline'], C=z['experimental'], score=z['score'],
                 fallback=z['fallback'], deferred=z['deferred_nli_pairs'])
    check_value(value)
    return value


def join(materials, predictions, trace_ids):
    separate(materials)
    index = {record['case']: record['values'] for record in predictions}
    require(len(materials) == len(predictions) == len(index)
            and index.keys() == {r['case'] for r in materials}, 'Unpaired results')
    require(len(trace_ids) == 16 and
            sum(v['case'][:6] in trace_ids for v in materials) == 16, 'Ambiguous case prefix')
    full = []
    for v in materials:
        values = index[v['case']]
        expected = set(v['chosen'])
        if v['case'][:6] in trace_ids:
            require(v['panel'] == 'main' and v['original']['C'] != v['truth'], 'Invalid trace subset')
            expected.add('X')
        require(set(values) == expected, 'Unexpected or absent comparison')
        for value in values.values():
            check_value(value)
        pred = {model+a: result[model] for a, result in values.items() for model in ('D', 'C')}
        if 'E' in values:
            require(all(values[a] == values['E'] for a in ('N1', 'R1') if not v['chosen'][a]),
                    'Missing arms must receive the common empty sentinel')
        if v['same_order']:
            require(values['P'] == values['H'], 'Inconsistent identical inputs')
        original = pred['DO' if 'O' in values else 'DB']
        pred['guard'] = guard(original, v['first']['P'], pred['DP'], pred['CP'])
        full.append(dict(**v, values=values, pred=pred))
    return full


def public():
    return join(read(OUT / 'materials.json'), read(OUT / 'predictions.json'),
                {v['id'] for v in read(OUT / 'sources.json')})


def verify_plan():
    from direct_study.boundary import stamp, bind
    from evidence_study import numeric_data as q
    papers = ['docs/RETRIEVAL_' + s + '.md' for s in ('DESIGN', 'RECORDS', 'CROSSCHECK', 'ANALYSIS')]
    return stamp(RUN / 'metrics.lock.json', dict(
        protocol=bind(papers), extraction=sha(ROOT / 'retrieval_study/audit.py'),
        inputs={n: sha(OUT / n) for n in ('materials.json', 'sources.json', 'cohort.json')},
        prior={p: sha(q.PUBLIC / p) for p in ('news_cases.json', 'reading_cases.json')}))


def stage(path):
    rows = read(path / 'DC.json')
    lock = read(path / 'DC.lock.json')
    require(object_sha(rows) == lock['cases'] and lock['stage'] == sha(path / 'input.lock.json')
            and len(rows) == len({r['id'] for r in rows}) == read(path / 'input.lock.json')['n'],
            'Unbound output')
    return {r['id']: compact(r) for r in rows}


def cost(name):
    path = RUN / 'measure' / name
    inp = read(path / 'input.lock.json')
    out = read(path / 'DC.lock.json')
    hashes, seconds, counts = {}, {}, {}
    for s in ('baseline', 'NLI', 'newer'):
        f = path / s / 'lock.json'
        lock = read(f)
        require(lock['stage'] == sha(path / 'input.lock.json') and
                lock['n'] == inp['n'] and out['seals'][s] == sha(f), 'Unbound signal')
        hashes[s] = object_sha(lock['control_results'])
        seconds[s] = lock['seconds']
        counts[s] = lock['n'] * (2 if s == 'newer' else 1)
    return dict(packets=inp['n'], seconds=seconds, packet_views=counts,
                controls=hashes, start=inp['utc'], sealed=out['utc'], model=inp['model'],
                ledger=sha(path / 'DC.lock.json'))


def drift(old, new):
    require(old.keys() == new.keys() and len(old) > 0, 'Missing original packet')
    return dict(n=len(old), identical=sum(old[k] == new[k] for k in old),
                differences={f: sum(old[k][f] != new[k][f] for k in old) for f in next(iter(old.values()))},
                max_abs_margin=max(abs(old[k]['score'] - new[k]['score']) for k in old))


def collect(create=False):
    from direct_study.predict import BUNDLE
    from evidence_study import numeric_data as q
    from evidence_study.base import RUN as earlier
    from . import audit, trace, replay
    registration = verify_plan()
    policy = read(BUNDLE)['plan']['decision']
    require(all(policy[k] == v for k, v in CONFIG.items()), 'Unexpected learner')
    materials = audit.materialize()
    replay.outputs()
    history = {name: cost(name) for name in DOMAINS}
    by_stage = {name: stage(RUN / 'measure' / name) for name in DOMAINS}
    require(all(v['model'] == sha(BUNDLE) for v in history.values()), 'Different weights')
    before = stage(earlier / 'news')
    repeated = {}
    trace_map = read(trace.ROOT_DIR / 'links.json')
    answers = {}
    for name in DOMAINS[:2]:
        links = read(RUN / 'plan' / name / 'arms.json')
        require({x['packet'] for d in links.values() for x in d.values()} == by_stage[name].keys(),
                'Unreferenced or absent output')
        for k, d in links.items():
            cid = q.rank('anon', k)[:18] if name == 'quantity' else k.removeprefix('V-')
            require(cid not in answers, 'Repeated record')
            values = {a: by_stage[name][z['packet']] for a, z in d.items()}
            if name == 'quantity':
                repeated[k] = values['O']
                if cid[:6] in trace_map:
                    z = trace_map[cid[:6]]
                    require(z['previous'] == k, 'Wrong trace join')
                    values['X'] = by_stage['trace'][z['packet']] if z['n'] else values['O']
            answers[cid] = values
    require({x['packet'] for x in trace_map.values() if x['n']} == by_stage['trace'].keys(),
            'Different trace cases')
    results = [dict(case=r['case'], values=answers[r['case']]) for r in materials]
    rows = join(materials, results, set(trace_map))
    old = {q.rank('anon', k)[:18]: v for k, v in before.items()}
    require(all(r['original'] == {a: old[r['case']][a] for a in ('D', 'C')}
                for r in rows if 'original' in r), 'Different historical baseline')
    info = dict(config=CONFIG, registration=registration, stages=history, repeat=drift(before, repeated),
                controls_equal=len({object_sha(v['controls']) for v in history.values()}) == 1)
    save('predictions.json', results, create)
    save('execution.json', info, create)
    return rows, info


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    joined, info = collect(cli.parse_args().create)
    print(Counter(r['panel'] for r in joined), info['repeat'])
