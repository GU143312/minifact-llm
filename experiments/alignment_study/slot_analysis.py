"""Compare frozen operation readers on matched numerical questions. Read-only after export."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from .shared import T, F, U, RUN, OUT, read, check, require, object_sha
from . import stats

EXPORT = OUT / 'decisions/slots_test.json'
SCORES = OUT / 'metrics/slots_test.json'
READERS = ('flat', 'split', 'forward', 'reverse', 'unchecked')
ALL = ('D', 'C', 'ledger', *READERS)
CODES = 'ABCDEFGHIJKLX'


def assemble(name, predictions):
    from . import ledger, outcomes, interpret
    from .catalog import catalog
    from .shared import inputs, key
    dc = outcomes.base(name)
    docs = {d['id']:d for d in inputs(name)}
    book = catalog()
    source = {r.offset:r.prose() for r in book.index.values()}
    records = {r.key:r.prose() for r in book.index.values()}
    original = name == 'wording_test'
    if original:
        lookup = {v['id']:v for v in key('records_test')['rows']}
        before = {v['id']:v for v in read(OUT/'decisions/wording_test.json')}
        baseline = {v['id']:v for v in read(interpret.ROOT/'answers.json')}
    results = []
    for row in key(name)['rows']:
        equal = row['cases']['equal']
        text = docs[equal]['text']
        group, truth = row['group'], row['label']
        data = dict(predictions[object_sha(text)])
        if original:
            old = baseline[equal]
            parent = lookup[row['parent']]
            target = parent['target']
            pair = group+str(parent['twin'])
            data['flat'] = dict(choice=old['choice'], decoded=[old['canonical'], old['frame']])
        else:
            target = row['target']
            pair = group
        ans = dict(id=row['id'], group=group, pair=pair, truth=truth, axis=row['axis'],
                   template=row.get('template'), wanted=row['expected']['action'],
                   choice={m:data[m]['choice'] for m in READERS},
                   exact={m:data[m]['decoded'][1]==row['expected'] for m in READERS})
        for kind, doc in row['cases'].items():
            require(docs[doc]['text']==text, 'Claim drift across conditions')
            rows = [p['answer'] for p in docs[doc]['evidence']]
            votes = dict(**dc[doc], ledger=ledger.verify(text, rows, book.names)['verdict'])
            if kind == 'gap':
                ans['search'] = {}
            for m in READERS:
                canonical, frame = data[m]['decoded']
                votes[m] = U if canonical is None else ledger.verify(canonical, rows, book.names)['verdict']
                if kind == 'gap':
                    v = ledger.verify(canonical, rows, book.names, records.get) if canonical else dict(
                        verdict=U, added=[])
                    ans['search'][m] = dict(vote=v['verdict'], n=len(v['added']),
                           correct_key=v['added']==[source[target]])
            if original:
                a = before[row['id']][{'equal':'main','gap':'gap'}[kind]]
                require(all(votes[m]==a[m] for m in ['D','C','ledger']) and votes['flat']==a['parsed'],
                        'Old controls or parser not reproduced')
            ans['main' if kind=='equal' else 'gap'] = votes
        results.append(ans)
    return results


def paired(part, method):
    x = [r for r in part if r['truth'] != U]
    y = [r for r in part if r['truth'] == U]
    pairs = defaultdict(list)
    for r in part:
        pairs[r['pair']].append(r)
    require(all(Counter(z['truth'] for z in g)=={T:1,F:1,U:1} and
                len({z['group'] for z in g})==1 for g in pairs.values()), 'Expected a matched pair and a restriction')
    def ok(z):
        return z['main'][method]==z['truth']
    def full(p):
        return all(ok(z) for z in p if z['truth']!=U)
    def all_five(p):
        return all(ok(z) and (z['truth']==U or z['gap'][method]==U) for z in p)
    a = dict(full=stats.summarize(x, method),
             gap=stats.table([U]*len(x),[z['gap'][method] for z in x]),
             restricted=stats.summarize(y, method), pairs=len(pairs),
             both=sum(full(p) for p in pairs.values()),
             five=sum(all_five(p) for p in pairs.values()))
    if method in READERS:
        a.update(exact=sum(z['exact'][method] for z in x),
                 accidental=sum(ok(z) and not z['exact'][method] for z in x),
                 skipped=sum(z['choice'][method]=='X' for z in x),
                 stop_restricted=sum(z['choice'][method]=='X' for z in y),
                 search=sum(z['search'][method]['n'] for z in x),
                 right_key=sum(z['search'][method]['correct_key'] for z in x),
                 restored=sum(z['search'][method]['vote']==z['truth'] for z in x),
                 grounded=sum(z['exact'][method] and ok(z) and z['gap'][method]==U and
                              z['search'][method]['vote']==z['truth'] and
                              z['search'][method]['correct_key'] for z in x),
                 all_five_exact=sum(all_five(p) and all(
                     z['choice'][method]=='X' if z['truth']==U else z['exact'][method]
                     for z in p) for p in pairs.values()))
    return a


def report(rows, n):
    normal = [z for z in rows if z['truth'] != U]
    require(len(rows)==len({z['id'] for z in rows})==3*n and
            len({z['pair'] for z in rows})==n and len({z['group'] for z in rows})==144 and
            len(normal)==n*2, 'Unexpected coverage')
    for z in rows:
        require(set(z['main'])==set(ALL) and (z['truth']==U)==(z['wanted']=='X') and
                z['wanted'] in set(CODES) and ('gap' in z)==(z['truth']!=U), 'Wrong case')
        for m in READERS:
            a, b = z['wanted'], z['choice'][m]
            require(b in set(CODES) and (not z['exact'][m] or a == b != 'X') and
                    (b!='X' or z['main'][m]==U), 'Bad decoded frame')
    whole = {m:paired(rows, m) for m in ALL}
    main = stats.cohort(normal, ALL, 'split')
    split = whole['split']
    gate = dict(main=main['vs_D']['split']['all_numerical'],
                gap90=10*split['gap']['retained']>=9*2*n,
                stop90=10*split['restricted']['retained']>=9*n,
                five90=10*split['five']>=9*n)
    by_axis = {k:{m:paired([r for r in rows if r['axis']==k],m) for m in ALL}
               for k in sorted({r['axis'] for r in rows})}
    groups = Counter((r['wanted'], r['choice']['split']) for r in rows)
    return dict(main=main, vs_flat=stats.effects(normal,'split',ref='flat'),
                by_axis=by_axis, details=whole, checks=gate, all_numerical=all(gate.values()),
                operation_matrix={k:{c:groups[k,c] for c in CODES} for k in CODES},
                order_disagreements=sum(r['choice']['forward']!=r['choice']['reverse'] for r in rows))


def verify(create=False):
    data = read(EXPORT)
    expected = read(OUT/'decisions/wording_test.json')
    replay = {r['id']:r for r in data['replay']}
    require({k for k in replay}=={r['id'] for r in expected}, 'Changed old cohort')
    for row in expected:
        recent = replay[row['id']]
        require(recent['truth']==row['truth'] and recent['group']==row['group'] and
                recent['exact']['flat']==row['parsed'], 'Old key changed')
        for k in ('main','gap') if not row['limited'] else ('main',):
            require(all(row[k][m]==recent[k][m] for m in ('D','C','ledger')) and
                    row[k]['parsed']==recent[k]['flat'], 'Old verdict changed')
    return check(SCORES, {p:report(data[p], n) for p,n in [('replay',288),('new',144)]}, create)


def collect(create=False):
    from . import interpret, slot_run
    interpret.translate()
    slot_run.forecast()
    predictions = read(slot_run.DIR/'predictions.json')
    result = {k:assemble(v, predictions) for k,v in [('new','slots_test'),('replay','wording_test')]}
    digest = check(EXPORT, result, create)
    return digest, verify(create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(collect(cli.parse_args().create))
