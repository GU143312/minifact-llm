"""One new problem per region. The question reader is locked before authoring these sentences."""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from itertools import permutations

from direct_study.boundary import bind, stamp
from . import crosscheck, records, slot_run
from .catalog import YEARS, KINDS, catalog, number
from .shared import PREP, T, F, U, order, require, key, packet, seal_inputs, sha

FILES = list(dict.fromkeys([*slot_run.LOCKED, 'alignment_study/slots.py', 'alignment_study/records.py',
                            'alignment_study/crosscheck.py']))
OPERATIONS = 'ABCDEFGHIJKL'
WORDS = {100: 'one hundred', 1000: 'one thousand', 10000: 'ten thousand'}
LIMITS = ('occurring on weekdays', 'registered during the second quarter',
          'that took place on weekends', 'recorded in the first half of the year')


def excluded(book):
    groups = {r['group'] for r in key('records_test')['rows']}
    used = {v for g in records.areas(book) if order('cluster', g)[:12] in groups for v in g}
    require(len(groups) == 144 and len(used) == 288, 'Prior design not recovered')
    return used


def assign(book):
    available = sorted(set(book.eligible) - excluded(book), key=lambda x: order('unseen', x))
    require(len(available) == 238, 'Bad sampling frame')
    for i in range(12):
        for op in sorted(OPERATIONS, key=lambda k: order('option', k, i)):
            birth = op in 'ACEGIJ'
            series = ('LBIRTH' if birth else 'DEATH') if op not in 'CDEFGH' else (
                'GBIRTHRT' if birth else 'GDEATHRT')
            for code in available:
                def proposal(pair):
                    a, b = (book.index[code, year, series].value for year in pair)
                    if a == b:
                        return False
                    if op in 'IJKL':
                        return (a > b) == (op in 'IK') and abs(a-b) < min(a, b)
                    return True
                options = sorted(permutations(YEARS, 2), key=lambda p: order('years', code, p))
                years = next((p for p in options if proposal(p)), None)
                if years is not None:
                    break
            else:
                raise ValueError('No region satisfies the comparison')
            available.remove(code)
            yield code, series, years, op, i


def write(item, year2, op, amount, i, limited):
    geo, y = item.name, item.year
    events = KINDS[item.series][0].lower()
    if limited:
        events += ' ' + LIMITS[(i // 4 + OPERATIONS.index(op)) % 4]
    v = number(amount) if op in 'CDEFGH' else format(int(amount), ',')
    j = i % 4
    if op in 'AB':
        return (
            f'Records for {geo} put the total number of {events} at {v} for {y}.',
            f'The {y} breakdown for {geo} lists {v} {events}.',
            f'During {y} there were {v} {events} in {geo}.',
            f'Figures for {y} show {geo} with {v} {events}.'
        )[j]
    if op in 'CDEFGH':
        base = WORDS[100 if op in 'EF' else 1000 if op in 'CD' else 10000]
        return (
            f'In {geo}, the {y} figure was {v} {events} per {base} residents.',
            f'For {y}, {geo} had {v} {events} for every {base} inhabitants.',
            f'Per {base} people, {geo} reported {v} {events} during {y}.',
            f'The rate of {events} for {geo} in {y} stood at {v} per {base} people.'
        )[j]
    high = op in 'IK'
    way = 'above' if high else 'below'
    other = 'less' if high else 'more'
    second_way = 'lower' if high else 'higher'
    word = 'surpassed' if high else 'trailed'
    return (
        f'In {geo}, the {y} figure for {events} was {v} {way} the {year2} figure.',
        f'Taking the {y} total for {events} in {geo} as the baseline, the {year2} total was {v} {other}.',
        f'Relative to {y}, the number of {events} in {geo} was {v} {second_way} in {year2}.',
        f'For {events} in {geo}, the total in {y} {word} that in {year2} by {v}.'
    )[j]


def confirm(archive, needs, expected, truth):
    cells = crosscheck.observed([x.offset for x in needs], archive)
    require([x.key for x in needs] == [k for k, _ in cells], 'Wrong locations')
    if truth == U:
        require(expected['action'] == 'X', 'Missing unsupported condition')
        return
    code = expected['action']
    years = [str(s[0][1]) for s in cells]
    x = cells[0][1]
    amounts = Fraction(expected['value'])
    if len(cells) == 2:
        x -= cells[1][1]
        amounts *= (1 if code in 'IK' else -1)
    elif code in 'EF':
        x /= 10
    elif code in 'GH':
        x *= 10
    require(years == expected['years'] and (x == amounts) == (truth == T), 'Wrong operands or reference')


def generate(book):
    archive = crosscheck.original()
    docs, labels = {}, []
    for area, series, (y, z), chosen, i in assign(book):
        group = order('new-region', area)[:14]
        x, ref = [book.index[area, year, series] for year in (y, z)]
        unused = sorted(set(YEARS) - {y, z}, key=lambda k: order('other-year', k, group))
        wrong = book.index[area, y, records.ALT[series]]
        distractor = book.index[area, unused[0], records.ALT[series]]
        gap_line = book.index[area, unused[1], series]
        kept = sorted([ref, wrong, distractor], key=lambda r: order('position', r.offset))
        slot = int(order('insert', group)[:8], 16) % 4
        complete, gap = list(kept), list(kept)
        complete.insert(slot, x)
        gap.insert(slot, gap_line)
        require(len({r.key for r in complete + gap}) == 5, 'Duplicate or missing evidence')
        for row in complete + gap:
            require(archive[row.offset] == (row.key, Fraction(row.value)), 'Source mismatch')
        delta = chosen in 'IJKL'
        need = [x, ref] if delta else [x]
        factor = Decimal('0.1') if chosen in 'EF' else Decimal(10) if chosen in 'GH' else Decimal(1)
        for truth in (T, F, U):
            limited = truth == U
            op = chosen
            if delta:
                amount = abs(x.value - ref.value)
                if truth == F:
                    op = dict(I='J', J='I', K='L', L='K')[chosen]
            else:
                amount = (ref.value if truth == F else x.value) * factor
            statement = write(x, z, op, amount, i, limited)
            expected = dict(action='X' if limited else op, value=number(amount),
                            years=[str(r.year) for r in need], area=area)
            confirm(archive, need, expected, truth)
            cases = {}
            for condition, sources in [('equal', complete), ('gap', gap)]:
                if condition == 'gap' and limited:
                    continue
                doc = packet(statement, [r.prose() for r in sources])
                require(doc['id'] not in docs, 'Repeated slot packet')
                docs[doc['id']] = doc
                cases[condition] = doc['id']
            axis = ('period' if delta else 'count' if chosen in 'AB' else
                    'hundred' if chosen in 'EF' else 'thousand' if chosen in 'CD' else 'ten_thousand')
            labels.append(dict(id=order('slots', statement)[:16], group=group, axis=axis, label=truth,
                               limited=limited, template=i%4, target=x.offset, expected=expected, cases=cases))
    require(len(docs) == 720 and len({r['id'] for r in labels}) == 432 and
            Counter(r['expected']['action'] for r in labels) == Counter({'X':144, **{k:24 for k in OPERATIONS}}),
            'Unbalanced slot sample')
    return [docs[k] for k in sorted(docs)], sorted(labels, key=lambda r:r['id'])


def make(create=False):
    design = slot_run.protocol()
    docs, labels = generate(catalog())
    saved = seal_inputs('slots_test', docs, dict(rows=labels), create)
    return stamp(PREP / 'slots.lock.json', dict(sources=bind(FILES), stages={'slots_test':saved},
                 design=design, original=sha(PREP / 'records.lock.json')), create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(make(cli.parse_args().create))
