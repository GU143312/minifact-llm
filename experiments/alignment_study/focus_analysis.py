"""Paired diagnosis on a selected subset. Never count it as independent replication."""
from argparse import ArgumentParser
from collections import Counter, defaultdict

from .focus import ORIGINS, PHASE, MODES, LIMIT, AXES
from .shared import (F, T, U, LOG, OUT, require, read, key, check)
from .stats import table

METHODS = ('D', 'C', 'local', 'native')
RESULT = OUT/'decisions'/(PHASE+'.json')
METRICS = OUT/'metrics'/(PHASE+'.json')


def native(row):
    from .local import CLASS
    votes = {CLASS[max(range(3), key=part['p'].__getitem__)] for part in row['predictions']}
    require(bool(votes), 'No prediction')
    return next(v for v in [F,U,T] if v in votes)


def comparison(rows, m, before, after):
    """A cluster is one article with its complete pair. Use rows only for descriptive totals."""
    import numpy as np
    units = Counter()
    win = lost = 0
    for x in rows:
        change = int(x[after][m] == x['truth']) - int(x[before][m] == x['truth'])
        units[x['group']] += change
        win += int(change > 0)
        lost += int(change < 0)
    rng = np.random.default_rng(21612)
    a = np.asarray(list(units.values()))
    sample = np.sort(rng.choice(a, size=(10000, len(units))).sum(axis=1) / len(rows))
    return dict(gain=win, loss=lost, delta=(win-lost)/len(rows), ci95=[float(sample[250]), float(sample[9749])])


def summary(rows, m, mode):
    return table([U if mode=='gap' else x['truth'] for x in rows], [x[mode][m] for x in rows])


def pair_counts(pairs, m, mode):
    states = Counter((a[mode][m], b[mode][m]) for a,b in pairs)
    return dict(both=states[T,F], reverse=states[F,T], same=sum(n for (i,j),n in states.items() if i==j),
                both_true=states[T,T], both_false=states[F,F], both_unknown=states[U,U])


def analysis(data):
    rows = data['rows']
    units = defaultdict(dict)
    for x in rows:
        y = x['truth']
        require(y in (T,F) and y not in units[x['group']] and x['axis'] in AXES, 'Duplicate or wrong target')
        require(x['source'] in ORIGINS and all(set(x[v]) == set(METHODS)
            and set(x[v].values()) <= {T,F,U,None} for v in MODES), 'Wrong views')
        units[x['group']][y] = x
    require(0 < len(units) <= LIMIT and all(set(v) == {T,F} for v in units.values())
            and len({x['id'] for x in rows}) == len(rows), 'Missing or unpaired rows')
    require(len(units) + sum(data['skip'].values()) == data['reviewed']
            and (len(units) == LIMIT or data['reviewed'] == 73), 'Changed stopping rule')
    pairs = [(d[T], d[F]) for d in units.values()]
    for a, b in pairs:
        require(all(a[v] == b[v] for v in ('key_first','source','axis','parent','original')) and
                all(a['sizes'][v]==b['sizes'][v] for v in MODES if v!='auto'), 'Asymmetric contexts')
    require(len({a['parent'] for a,b in pairs}) == len(pairs), 'Repeated source')
    out = dict(n=len(rows), groups=len(pairs), reviewed=data['reviewed'], skip=data['skip'],
               axes=dict(Counter(a['axis'] for a,b in pairs)), sources=dict(Counter(a['source'] for a,b in pairs)),
               key_first=sum(a['key_first'] for a,b in pairs), included=sum(x['included'] for x in rows),
               covered_pairs=sum(a['included'] and b['included'] for a,b in pairs),
               words={v:sum(x['sizes'][v] for x in rows)/len(rows) for v in MODES}, methods={})
    for m in METHODS:
        stats = dict(counts={mode:summary(rows,m,mode) for mode in MODES},
                     pairs={mode:pair_counts(pairs,m,mode) for mode in MODES if mode!='gap'},
                     need_key={k:comparison(rows,m,k,'key') for k in ('full','auto','restored')},
                     retrieval={cond:summary([x for x in rows if x['included']==val],m,'auto')
                                for cond,val in [('covered',True),('other',False)]})
        def transition(x):
            return x['gap'][m] == U and x['restored'][m] == x['truth']
        stats['gap_and_restored'] = sum(transition(x) for x in rows)
        stats['all_four'] = sum(transition(a) and transition(b) for a,b in pairs)
        stats['order'] = {k:summary([x for x in rows if x['key_first']==v], m, 'restored')
                          for k,v in [('first',True),('last',False)]}
        if m != 'native':
            flags = [(b['original'][m] == F, b['full'][m] == F) for a,b in pairs]
            stats['shorter'] = dict(original=sum(v for v,w in flags), short=sum(w for v,w in flags),
                                    gain=flags.count((False, True)), loss=flags.count((True, False)))
        out['methods'][m] = stats
    return out


def produce(create=False):
    from . import outcomes
    from .observe import verify as observed
    from .focus import make
    make()
    docs = key(PHASE)
    dc = outcomes.base(PHASE)
    for s in ('baseline','NLI','newer'):
        values = read(LOG/PHASE/s/'lock.json')['control_results']
        require(values==read(LOG/'news_test'/s/'lock.json')['control_results'], 'Control drift')
    local = outcomes.frozen(PHASE, dc)
    raw = {r['id']:native(r) for r in observed(PHASE,'frozen')}
    require(dc.keys()==raw.keys(), 'Unpaired readings')
    originals = {n:{r['id']:r for r in read(OUT/'decisions'/(n+'.json'))} for n in ORIGINS}
    result = {k:docs[k] for k in ('reviewed','skip')}
    rows = []
    for item in docs['rows']:
        row = {k:v for k,v in item.items() if k not in ('cases','window','group','parent')}
        row.update(group=outcomes.clean_id(item['group']), parent=outcomes.clean_id(item['parent']))
        parent = originals[item['source']][row['parent']]
        require(parent['truth']==F and parent['group']==row['group'] and len(parent['spans'])==1, 'Not an error')
        row['original'] = {m:parent['main'][m] for m in METHODS[:-1]}
        for name, doc in item['cases'].items():
            row[name] = dict(**dc[doc], local=local[doc], native=raw[doc])
        rows.append(row)
    result['rows'] = rows
    print(PHASE, len(rows), check(RESULT, result, create), check(METRICS, analysis(result), create))


def verify():
    data = read(RESULT)
    for source in ORIGINS:
        orig = {r['id']:r for r in read(OUT/'decisions'/(source+'.json'))}
        for x in data['rows']:
            if x['source'] == source:
                parent = orig[x['parent']]
                require(parent['truth']==F and parent['group']==x['group'] and not parent['overlap']
                        and len(parent['spans'])==1 and not parent['spans'][0]['subtle']
                        and not parent['spans'][0]['implicit'] and x['original'] ==
                        {m:parent['main'][m] for m in METHODS[:-1]}, 'Changed full summary verdict')
    require(read(METRICS)==analysis(data), 'Unreproducible focus statistics')


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create', action='store_true')
    produce(cli.parse_args().create)
