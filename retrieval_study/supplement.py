"""Join the two prespecified extensions without changing the primary release."""
import argparse

from direct_study.common import object_sha, read, require, sha
from . import mix, remainder
from .core import OUT, RUN
from .coverage import save, selected_both, separate
from .outcomes import check_value, cost, public, stage


def add(row, values):
    require(not row['values'].keys() & values.keys(), 'Attempt to overwrite a primary result')
    for v in values.values():
        check_value(v)
    results = dict(row['values'], **values)
    labels = {m + a: v[m] for a, v in values.items() for m in ('D', 'C')}
    return dict(row, values=results, pred=dict(row['pred'], **labels))


def join(rows, extra):
    groups = separate(rows)
    cards = remainder.register_cards(rows)
    notes = {v['case']: v for v in groups['main'] if v['case'][:6] in cards}
    pairs = {v['case']: v for v in selected_both(groups['binary'])}
    require(len(notes) == 39 and len(pairs) == 347 and
            {k[:6] for k in notes} == cards.keys() and notes.keys() | pairs.keys() == extra.keys(),
            'Invalid extension coverage')
    dated = []
    for k, v in notes.items():
        c = cards[k[:6]]
        require(v['original']['C'] != v['truth'] and
                (('X' in v['values']) == (c['batch'] == 1)), 'Unregistered trace')
        new = extra[k]
        require(set(new) == ({'Z'} if c['batch'] == 1 else {'X', 'Z'}), 'Invalid date arms')
        row = add(v, new)
        require((c['n'] or row['values']['X'] == row['values']['O']) and
                (c['changed'] or row['values']['X'] == row['values']['Z']), 'Changed identical inputs')
        dated.append(dict(row, record=c))
    paired = []
    for k, v in pairs.items():
        require(set(extra[k]) == set(mix.ARMS), 'Missing factorial arm')
        paired.append(add(v, extra[k]))
    return dated, paired


def opened():
    return join(public(), read(OUT / 'extensions.json'))


def collect(create=False):
    from evidence_study import numeric_data as q
    rows = public()
    prior = read(OUT / 'execution.json')
    stages = {}
    for module in (remainder, mix):
        name = module.STAGE
        proof = module.execute('verify')
        info = cost(name)
        require(info['ledger'] == proof and info['model'] == prior['stages']['quantity']['model'],
                'Inconsistent extension')
        stages[name] = info
    links = read(remainder.ROOT_DIR / 'links.json')
    outputs = stage(RUN / 'measure' / 'remainder')
    historical = stage(RUN / 'measure' / 'quantity')
    first = stage(RUN / 'measure' / 'trace')
    extra, used = {}, set()
    for k, d in links.items():
        cid = q.rank('anon', d['previous'])[:18]
        require(k == cid[:6] and cid not in extra, 'Trace ID mismatch')
        if not d['n']:
            note = historical[d['previous']]
        elif d['batch'] == 1:
            note = first[d['packet']]
        else:
            note = outputs[d['packet']]
            used.add(d['packet'])
        if d['changed']:
            used.add(d['masked'])
        extra[cid] = dict(Z=outputs[d['masked']] if d['changed'] else note)
        if d['batch'] == 2:
            extra[cid]['X'] = note
    require(used == outputs.keys(), 'Unused note result')
    pairs = read(mix.ROOT_DIR / 'links.json')
    data = stage(RUN / 'measure' / 'mix')
    require(not pairs.keys() & extra.keys() and
            {p for v in pairs.values() for p in v.values()} == data.keys(), 'Unused crossover result')
    extra.update({k: {a: data[i] for a, i in v.items()} for k, v in pairs.items()})
    dated, paired = join(rows, extra)
    info = dict(stages=stages, controls_equal=len({object_sha(v['controls'])
                for v in [*prior['stages'].values(), *stages.values()]}) == 1,
                plans={m.STAGE: sha(m.ROOT_DIR / 'design.lock.json') for m in (remainder, mix)})
    save('extensions.json', extra, create)
    save('extension_execution.json', info, create)
    return len(dated), len(paired), info['controls_equal']


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print('Dated cases, crossed pairs, same control scores:', collect(cli.parse_args().create))
