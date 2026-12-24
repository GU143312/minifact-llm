"""Portable score calculations. Abstention is not detection. No inference or private files."""
from collections import Counter, defaultdict
from direct_study.metrics import compare
from .shared import F, T, U, LABELS, require

VOTE = {T: 'T', F: 'F', U: 'U', None: 'invalid'}


def fraction(a, b):
    return a / b if b else None


def table(y, z):
    require(len(y) == len(z) and set(y) <= set(LABELS) and set(z) <= set(VOTE), 'Wrong scores')
    cell = Counter(zip(y, z))
    n = len(y)
    t, f, u = [y.count(k) for k in LABELS]
    correct = sum(cell[k, k] for k in LABELS)
    macro = [cell[k, k] / y.count(k) for k in LABELS if y.count(k)]
    return dict(n=n, t=t, f=f, u=u, correct=correct, accuracy=fraction(correct, n),
                recall_macro=fraction(sum(macro), len(macro)),
                strict=cell[F, T], missed=f-cell[F, F], fp=cell[T, F], invalid=z.count(None),
                abstain=z.count(U), u_to_true=cell[U, T], u_to_false=cell[U, F], retained=cell[U, U],
                true_hit=cell[T, T], false_hit=cell[F, F],
                matrix={VOTE[k]: {VOTE[v]: cell[k, v] for v in VOTE} for k in LABELS})


def summarize(rows, method, view='main'):
    return table([r['truth'] for r in rows], [r[view][method] for r in rows])


def distributions(rows, methods, view='main'):
    return {m: summarize(rows, m, view) for m in methods}


def effects(rows, method, view='main', ref='D', sponsor=None):
    y = [r['truth'] for r in rows]
    old = [r[view][ref] for r in rows]
    new = [r[view][method] for r in rows]
    gs = [r['group'] for r in rows]
    out = compare(y, old, new, gs)
    if T in y:
        out['checks']['positive_per_row'] = out['pair']['delta_ci95_per_row']['accuracy'][0] > 0
    out['all_numerical'] = all(out['checks'].values())
    if sponsor:
        alt = [r[sponsor] for r in rows]
        out['sensitivity'] = compare(y, old, new, alt)['pair']['delta_ci95']
    return out


def cohort(rows, methods, main, view='main', sponsor=None):
    require(len(rows) == len({x['id'] for x in rows}) and main in methods and 'D' in methods,
            'Missing cohort rows or decision method')
    require(set(x['truth'] for x in rows) <= {T, F}, 'Separate the insufficient evidence panel')
    counts = distributions(rows, methods, view)
    if all(x['truth'] == F for x in rows):
        # Do not advertise a headline accuracy for the extra negative-only panel.
        for d in counts.values():
            for k in ('correct', 'accuracy', 'recall_macro'):
                d.pop(k)
    diffs = {m: effects(rows, m, view, sponsor=sponsor if m == main else None)
             for m in dict.fromkeys(['C', main]) if m in methods and m != 'D'}
    return dict(n=len(rows), groups=len({r['group'] for r in rows}), counts=counts, vs_D=diffs)


def intersection(bounds, other):
    return max(bounds[0], other[0]) < min(bounds[1], other[1])


def localization(rows, method, kind=None):
    """One hit at most per targeted answer. T or misplaced predictions cannot earn a hit."""
    selected = [r for r in rows if r['truth'] in ((kind,) if kind else (F, U))]
    found = dict(problems=len(selected), correct=0, segment=0, tag=0, region=0, tags_available=0)
    for r in selected:
        y = r['truth']
        peaks = r['local'][method]
        selected_peak = peaks[int(y == U)]
        tagged = selected_peak['top'] is not None
        found['tags_available'] += int(tagged)
        if y != r['main'][method]:
            continue
        found['correct'] += 1
        targets = [(s['lo'], s['hi']) for s in r['spans'] if s['kind'] == y]
        for name, dest in [('interval', 'segment'), ('top', 'tag'), ('span', 'region')]:
            if selected_peak.get(name) and any(intersection(selected_peak[name], s) for s in targets):
                found[dest] += 1
    require(found['tag'] <= found['region'] <= found['segment'] <= found['correct'], 'Bad position hierarchy')
    if not found['tags_available']:
        found['tag'] = found['region'] = None
    return found


def news(rows, methods, main):
    paired = [r for r in rows if r['paired']]
    problems = [r for r in rows if r['truth'] == F]
    by_id = {r['id']: r for r in rows}
    pairs = [(r, by_id[r['mate']]) for r in problems]
    require(len(paired) == 2*len(problems) and len(set(b['id'] for a, b in pairs)) == len(problems)
            and all(b['truth'] == T for a, b in pairs), 'Matched cohort changed')
    twins = [(a, b) for a, b in pairs if a['article'] == b['article']]
    by_source = {name: distributions([r for r in rows if r['collection'] == name], methods)
                 for name in sorted({r['collection'] for r in rows})}
    groups = {
        'isolated': [r for r in rows if not r['overlap']],
        'no_implicit': [r for r in rows if not any(s['implicit'] for s in r['spans'])],
        'mixed': [r for r in rows if len({s['kind'] for s in r['spans']}) == 2],
        'subtle_only': [r for r in rows if r['spans'] and all(s['subtle'] for s in r['spans'])],
        'evident': [r for r in rows if any(not s['subtle'] for s in r['spans'])],
        'long': [r for r in rows if r['tokens'] > 512],
        'short': [r for r in rows if r['tokens'] <= 512],
        'has_number': [r for r in rows if r['number']],
        'no_number': [r for r in rows if not r['number']],
    }
    out = dict(main=cohort(paired, methods, main), all=distributions(rows, methods),
               majority=sum(r['truth'] == T for r in rows), articles=len({r['article'] for r in rows}),
               groups=len({r['group'] for r in rows}), by_source=by_source,
               mean_exposed=sum(r['fraction'] for r in rows) / len(rows),
               all_context=sum(r['fraction'] >= .999999 for r in rows),
               segments=sum(r['parts'] for r in rows),
               subsets={k: distributions(part, methods) for k, part in groups.items()},
               positions={m: {k: localization(rows, m, y) for k, y in [('all', None), ('F', F), ('U', U)]}
                          for m in rows[0]['local']},
               twins=dict(n=len(twins), both={m: sum(a['main'][m] == F and b['main'][m] == T
                  for a, b in twins) for m in methods}))
    pure = {r['id'] for pair in pairs if not any(s['overlap'] for s in pair) for r in pair}
    out['clean_pairs'] = distributions([r for r in paired if r['id'] in pure], methods)
    return out


def record_group(rows, methods):
    groups, twins = defaultdict(list), defaultdict(list)
    for r in rows:
        groups[r['group']].append(r)
        twins[r['group'], r['twin']].append(r)
    require(all(len(s) == 4 for s in groups.values()) and all(len(s) == 2 and
            {r['truth'] for r in s} == {T, F} for s in twins.values()), 'Wrong counterfactual pairs')
    data = {}
    for method in methods:
        def hit(case, cond):
            return case[cond][method] == (U if cond == 'gap' else case['truth'])
        def triple(case):
            return all(hit(case, j) for j in ['gap', 'main', 'append'])
        count = sum(triple(r) for r in rows)
        steps = Counter((VOTE[r['gap'][method]], VOTE[r['main'][method]]) for r in rows)
        kept = sum(hit(r, 'gap') for r in rows)
        data[method] = dict(
            gap=table([U] * len(rows), [r['gap'][method] for r in rows]),
            main=summarize(rows, method), append=summarize(rows, method, 'append'),
            twin_total=len(twins), twins=sum(all(hit(r, 'main') for r in part) for part in twins.values()),
            triple=count, groups=len(groups), whole=sum(all(triple(r) for r in part) for part in groups.values()),
            fixed=sum(not hit(r, 'main') and hit(r, 'append') for r in rows),
            spoiled=sum(hit(r, 'main') and not hit(r, 'append') for r in rows),
            changed=sum(r['main'][method] != r['append'][method] for r in rows),
            gap90=10*kept >= 9*len(rows), triple90=10*count >= 9*len(rows),
            transitions={a + '_' + b: v for (a, b), v in steps.items()})
    return data


def records(rows, methods):
    require(set(r['truth'] for r in rows) == {T, F}, 'Bad record targets')
    return dict(all=record_group(rows, methods), main=cohort(rows, methods, 'ledger', sponsor='country'),
                axes={k: record_group([r for r in rows if r['axis'] == k], methods)
                      for k in sorted({r['axis'] for r in rows})},
                returned=sum(x['retrieved'] for x in rows),
                automatic=table([x['truth'] for x in rows], [x['after_search'] for x in rows]),
                countries=len({x['country'] for x in rows}))


def phrases(rows, methods):
    normal = [x for x in rows if not x['limited']]
    small = [x for x in rows if x['limited']]
    by_axis = {}
    for name in sorted({r['axis'] for r in rows} | {'all'}):
        a, b = [[r for r in data if name == 'all' or r['axis'] == name] for data in [normal, small]]
        by_axis[name] = dict(n=len(a), limited_n=len(b), operands=sum(r['parsed'] for r in a),
             exact_operation=sum(r['action'] for r in a), stopped=sum(r['action'] for r in b),
             unchanged={m: sum(r['previous'][m] == r['main'][m] for r in a)
                        for m in ['D', 'C', 'ledger']},
             gap={m: table([U]*len(a), [r['gap'][m] for r in a]) for m in methods},
             full=distributions(a, methods), restricted=distributions(b, methods),
             restored=table([r['truth'] for r in a], [r['restored'] for r in a]),
             lookup=sum(r['lookups'] for r in a), wrong_key=sum(r['misdirected'] for r in a),
             twins=sum(r['parsed'] and r['main']['parsed'] == r['truth'] and
                       r['gap']['parsed'] == U and r['restored'] == r['truth'] for r in a))
    return dict(main=cohort(normal, methods, 'parsed'), axes=by_axis)


def diag(rows, methods):
    judged = [x for x in rows if x.get('review')]
    n = len(judged)
    counts = Counter(r['review']['relation'] for r in judged)
    usable = [r for r in judged if r['review']['relation'] in LABELS]
    stats = {}
    for m in methods:
        supported = [r for r in judged if r['main'][m] == T]
        refuted = [r for r in judged if r['main'][m] == F]
        stats[m] = dict(against_relation=table([r['review']['relation'] for r in usable],
                                               [r['main'][m] for r in usable]),
                        accepted=len(supported), accepted_with_reason=sum(r['review']['relation'] == T for r in supported),
                        rejected=len(refuted), rejected_with_reason=sum(r['review']['relation'] == F for r in refuted),
                        rejected_without_conflict=sum(r['review']['relation'] == U for r in refuted))
    issued = [r for r in judged if r['main']['verify'] in (T, F)]
    return dict(n=n, relations=dict(counts), by_truth={VOTE[key]: dict(Counter(x['review']['relation']
                for x in judged if x['truth'] == key)) for key in (T, F)},
                with_support=sum(r['review']['relation'] == r['truth'] for r in judged),
                reasons=dict(Counter(r['review']['reason'] for r in judged)), checks=stats,
                anchors=len(issued), compatible_citations=sum(r['main']['verify'] == r['review']['relation']
                    and r['point']['paragraph'] + 1 in r['review']['evidence'] for r in issued))


def claims(rows, methods):
    main = [r for r in rows if not r['extra']]
    extra = [r for r in rows if r['extra']]
    masks = {v: [r for r in main if fn(r)] for v, fn in [
        ('media', lambda r: r['media']), ('text', lambda r: not r['media']),
        ('number', lambda r: r['number']), ('no_number', lambda r: not r['number']),
        ('one', lambda r: r['size'] == 1), ('multiple', lambda r: r['size'] > 1)]}
    altered = {}
    for m in methods:
        changed = [r['changed'][m] for r in main]
        altered[m] = dict(n=len(main), T=changed.count(T), F=changed.count(F), U=changed.count(U),
                          invalid=changed.count(None), same=sum(r['main'][m] == r['changed'][m] for r in main),
                          same_decision=sum(r['main'][m] == r['changed'][m] and r['main'][m] in (T, F)
                                            for r in main))
    return dict(main=cohort(main, methods, 'verify'), extra=cohort(extra, methods, 'verify'),
                masks={k: distributions(x, methods) for k, x in masks.items()},
                grounds=dict(Counter(r['reason'] for r in main)), review=diag(main, methods),
                altered=altered, trivial_abstentions=sum(not r['changed_overlap'] for r in main),
                visible_overlap=sum(r['overlap'] for r in main))


def legacy(rows, methods):
    out = {}
    for k in ('main', 'extra', 'binary', 'nei'):
        subset = [r for r in rows if r['panel'] == k]
        if k == 'nei':
            out[k] = distributions(subset, methods)
        else:
            out[k] = cohort(subset, methods, 'local')
    return out


def report(data):
    groups = {}
    for name, rows in data.items():
        require(len(rows) == len({r['id'] for r in rows}), 'Repeated row')
        baselines = list(rows[0]['main'])
        require(all(set(r['main']) == set(baselines) for r in rows), 'Asymmetric coverage')
        route = name.split('_')[0]
        fn = {'news': news, 'claims': claims, 'records': records, 'wording': phrases, 'legacy': legacy}[route]
        groups[name] = fn(rows, baselines, 'local') if route == 'news' else fn(rows, baselines)
    return groups
