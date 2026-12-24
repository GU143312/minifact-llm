"""Build new factual and counterfactual assertions. Never change a source value."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal

from direct_study.boundary import bind, stamp
from .catalog import catalog, YEARS, KINDS, DIGEST, URL, number
from .shared import T, F, U, PREP, packet, order, seal_inputs, require

AXES = ('year', 'place', 'measure', 'basis', 'scale', 'change')
CONDITIONS = ('gap', 'equal', 'append')
FILES = ['alignment_study/' + p + '.py' for p in ('shared', 'catalog', 'records')] + [
    'docs/ALIGNMENT_RECORDS.md']
MID = {'LBIRTH': 'GBIRTHRT', 'DEATH': 'GDEATHRT', 'GBIRTHRT': 'LBIRTH', 'GDEATHRT': 'DEATH'}
ALT = {'LBIRTH': 'DEATH', 'DEATH': 'LBIRTH', 'GBIRTHRT': 'GDEATHRT', 'GDEATHRT': 'GBIRTHRT'}


def areas(book):
    pool = defaultdict(list)
    for code in book.eligible:
        pool[code[:2]].append(code)
    by_region = defaultdict(list)
    for region, values in pool.items():
        ordered = sorted(values, key=lambda x: order('area', x))
        by_region[region] = list(zip(ordered[::2], ordered[1::2]))
    # Interleave countries instead of letting the countries with the most districts dominate.
    for depth in range(max(map(len, by_region.values()))):
        for country in sorted(by_region, key=lambda k: order('regional', depth, k)):
            if depth < len(by_region[country]):
                yield by_region[country][depth]


def absolute(record, value, style, base=1000):
    what, unit = KINDS[record.series]
    what = what.lower()
    geo, year = record.name, record.year
    rendered = number(value)
    if '.' not in rendered:
        rendered = f'{int(rendered):,}'
    if unit != 'count':
        what += f' per {base:,} people'
    return (
        f'In {year}, {geo} recorded {rendered} {what}.',
        f'The figure for {geo} in {year} was {rendered} {what}.',
        f'Eurostat lists {rendered} {what} in {geo} for {year}.',
        f'{geo} had {rendered} {what} during {year}.',
    )[style]


def directional(target, ref, truth):
    delta = target.value - ref.value
    what = KINDS[target.series][0].lower()
    more = 'more' if (delta > 0) == truth else 'fewer'
    return (f'In {target.year}, {target.name} recorded {int(abs(delta)):,} {more} '
            f'{what} than in {ref.year}.')


def plan(axis, n, pair, db):
    a, b = pair
    y, z, w, *rest = sorted(YEARS, key=lambda i: order('years', pair, i))
    kind = 'LBIRTH' if n % 2 else 'DEATH'
    if axis == 'scale' or (axis in ('basis', 'year', 'place', 'measure') and (n // 2) % 2):
        kind = MID[kind]
    other = ALT[kind]
    x = db[a, y, kind]
    if axis == 'year' or axis == 'change':
        t = db[a, z, kind]
    elif axis in ('place', 'basis'):
        t = db[b, y, kind]
    elif axis == 'measure':
        t = db[a, y, other]
    else:
        t = x
    if axis == 'change' and min(x.value, t.value) <= abs(x.value - t.value):
        return
    if axis != 'scale' and x.value == t.value:
        return
    for side, (target, ref) in enumerate(((x, t), (t, x))):
        area, year, series = target.key
        style = (n + 2 * side) % 4
        # Kept observations and the intervened observation. There is no population denominator.
        keep = [ref, db[a, rest[0], other]]
        alternate = db[area, w, series]
        needed = [target]
        if axis == 'basis':
            alternate = db[area, year, MID[series]]
        if axis == 'place':
            alternate = db[b if area == a else a, z, series]
        if axis == 'measure':
            alternate = db[area, z, ALT[series]]
        if axis == 'scale':
            keep = [db[a, w, series], db[a, rest[0], other]]
            alternate = db[area, year, MID[series]]
            den = 1000 if not side else (100 if n % 4 < 2 else 10000)
            wrong = (100 if n % 4 < 2 else 10000) if not side else 1000
            v = target.value * Decimal(den) / 1000
            pair_texts = [absolute(target, v, style, d) for d in (den, wrong)]
        elif axis == 'change':
            needed.append(ref)
            pair_texts = [directional(target, ref, k) for k in [True, False]]
        else:
            pair_texts = [absolute(target, value, style) for value in (target.value, ref.value)]
        slot = int(order('position', pair, side)[:8], 16) % 3
        gap = list(keep)
        gap.insert(slot, alternate)
        equal = list(keep)
        equal.insert(slot, target)
        full = gap + [target]
        batches = dict(gap=gap, equal=equal, append=full)
        require(target.key not in {r.key for r in gap} and len({s.key for s in full}) == 4,
                'Missing-key intervention invalid')
        for text, gold in zip(pair_texts, [T, F], strict=True):
            yield text, gold, side, target, needed, batches


def build(book, size=24):
    docs, observations, occupied = {}, [], set()
    stream = iter(areas(book))
    for n in range(size):
        for axis in sorted(AXES, key=lambda k: order('axis', n, k)):
            proposals = []
            while not proposals:
                group = next(stream)
                proposals = list(plan(axis, n, group, book.index))
            require(len(proposals) == 4 and not set(group) & occupied, 'Unpaired observations')
            occupied.update(group)
            code = order('cluster', group)[:12]
            for text, label, side, target, needs, materials in proposals:
                cases = {}
                for view, observations_in_view in materials.items():
                    item = packet(text, [s.prose() for s in observations_in_view])
                    require(item['id'] not in docs, 'Repeated treatment')
                    docs[item['id']] = item
                    cases[view] = dict(doc=item['id'], rows=[r.offset for r in observations_in_view],
                                       label=U if view == 'gap' else label)
                observations.append(dict(id=order('sentence', text)[:16], group=code, country=group[0][:2],
                                         axis=axis, twin=side, target=target.offset,
                                         required=[r.offset for r in needs], label=label, cases=cases))
    require(len(set(r['id'] for r in observations)) == len(observations), 'Collision')
    return [docs[x] for x in sorted(docs)], sorted(observations, key=lambda r: r['id'])


def make(create=False):
    book = catalog()
    docs, rows = build(book)
    counts = Counter(v['country'] for v in rows)
    print(len(book.eligible), 'eligible;', len(rows), 'claims;', len(counts), 'countries;', len(docs), 'inputs')
    require(Counter((r['axis'], r['label']) for r in rows) ==
            Counter({(k, v): 48 for k in AXES for v in (T, F)}), 'Unbalanced statements')
    stage = seal_inputs('records_test', docs, dict(rows=rows), create)
    return stamp(PREP / 'records.lock.json', dict(stages={'records_test': stage}, sources=bind(FILES),
                                                 raw=DIGEST, url=URL, countries=dict(counts),
                                                 eligible=len(book.eligible)), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(make(cli.parse_args().create))
