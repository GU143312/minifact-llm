"""Public, text-free evidence diagnostics. This module never reads model judgments."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, put, read, require
from .core import OUT

PANELS = {'main': (200, 200, 0), 'extra': (0, 300, 0), 'binary': (196, 196, 0), 'nei': (0, 0, 160)}
MULTI = ('B', 'H', 'P')
RELEVANCE = (*MULTI, 'H1', 'P1', 'Q1', 'L1')


def separate(rows):
    groups = {key: [v for v in rows if v['panel'] == key] for key in PANELS}
    require(len(rows) == len({v['case'] for v in rows}) == sum(map(sum, PANELS.values())),
            'Missing or duplicate public records')
    for panel, seq in groups.items():
        require(tuple(sum(x['truth'] == y for x in seq) for y in (T, F, U)) == PANELS[panel],
                'Unexpected panel balance')
    return groups


def aligned(row, a):
    return row['reading'][a]['relation'] == {T: 'S', F: 'R'}[row['truth']]


def hit(row, a):
    return '+' in row['chosen'][a]


def focus(row):
    return (row['panel'] == 'main' and row['reading']['O']['point'] in ('N', 'U', 'Y')
            and row['original']['C'] != row['truth'])


def flip(rows, left, right):
    # Booleans for the same unit on each side.
    result = Counter((bool(left(v)), bool(right(v))) for v in rows)
    return dict(n=len(rows), both=result[True, True], lost=result[True, False],
                gained=result[False, True], neither=result[False, False])


def split(rows, func):
    return dict(all=func(rows), supported=func([v for v in rows if v['truth'] == T]),
                refuted=func([v for v in rows if v['truth'] == F]))


def strength(x):
    value = x['first']['P']
    return 'missing' if value is None else ('S' if value[0] >= value[1] else 'R')


def orientation(rows):
    """The P prioritization uses max of the two label scores, even if neutral dominates."""
    return dict(n=len(rows), top_side=dict(Counter(strength(x) for x in rows)),
                most_likely=dict(Counter('SRI'[v.index(max(v))] if v else '-'
                                         for v in (x['first']['P'] for x in rows))),
                strong_contra=sum(bool(x['first']['P'] and x['first']['P'][1] >= .8) for x in rows),
                strong_entail=sum(bool(x['first']['P'] and x['first']['P'][0] >= .8) for x in rows))


def describe(rows):
    return dict(n=len(rows), same_order=sum(x['same_order'] for x in rows),
                same_set=sum(x['same_set'] for x in rows),
                common=dict(Counter(str(x['overlap']) for x in rows)),
                excluded_pairs=sum(x['excluded'] for x in rows),
                by_arm={k: dict(sentences=sum(len(v['chosen'][k]) for v in rows),
                                original=sum(v['chosen'][k].count('o') for v in rows),
                                any_original=sum('o' in v['chosen'][k] for v in rows),
                                empty=sum(not v['chosen'][k] for v in rows))
                        for k in rows[0]['chosen']},
                first_by_truth={y: orientation([v for v in rows if v['truth'] == y])
                                for y in sorted({v['truth'] for v in rows})})


def read_counts(rows, arm):
    notes = [x['reading'][arm] for x in rows]
    return dict(n=len(rows), relations=dict(Counter(v['relation'] for v in notes)),
                points=dict(Counter(v['point'] for v in notes)),
                flags=dict(Counter(c for v in notes for c in v.get('flags', ''))),
                any_flag=sum(bool(v.get('flags')) for v in notes),
                aligned=sum(aligned(x, arm) for x in rows),
                against=sum(v['relation'] in 'SR' and not aligned(x, arm)
                            for v, x in zip(notes, rows, strict=True)))


def reread(rows):
    tags = ('S', 'R', 'I', 'A')
    paired = [(v['reading']['H'], v['reading']['repeat']) for v in rows if 'repeat' in v['reading']]
    grid = Counter((a['relation'], b['relation']) for a, b in paired)
    observed = sum(grid[y, y] for y in tags)
    expected = sum(sum(grid[y, z] for z in tags) * sum(grid[z, y] for z in tags) for y in tags)
    n = len(paired)
    denom = n*n-expected
    return dict(n=n, exact=observed, same_point=sum(a['point'] == b['point'] for a, b in paired),
                kappa=(observed*n-expected)/denom if denom else None,
                matrix={y: {z: grid[y, z] for z in tags} for y in tags})


def news(rows):
    arms = ('O', 'H', 'P')
    subset = [v for v in rows if focus(v)]
    require(len(subset) == 36, 'Wrong numeric subset')
    def table(items):
        return {a: split(items, lambda seq: read_counts(seq, a)) for a in arms}
    transitions = {}
    for a, b in [('O', 'H'), ('O', 'P'), ('H', 'P')]:
        clean = [v for v in rows if not any(v['reading'][w].get('flags') for w in (a, b))]
        transitions[a+b] = dict(
            full=split(rows, lambda g: flip(g, lambda x: aligned(x, a), lambda x: aligned(x, b))),
            no_new_flags=flip(clean, lambda x: aligned(x, a), lambda x: aligned(x, b)))
    return dict(arms=table(rows), focus=table(subset), transitions=transitions, repeat=reread(rows))


def ranked(rows):
    cutoffs = dict(lexical=(1, 3, 10, 100), dense=(1, 3, 10, 100),
                   fused=(1, 3, 10, 40), relevance=(1, 3, 10, 40), decisive=(1, 3, 10),
                   restricted=(1, 3, 5), local=(1, 3, 5))
    raw = {a: {str(n): sum(x['ranks'][a] is not None and x['ranks'][a] <= n for x in rows)
               for n in limits} for a, limits in cutoffs.items()}
    for a, b in (('fused', 'relevance'), ('relevance', 'decisive'), ('restricted', 'local')):
        n = str(min(cutoffs[a][-1], cutoffs[b][-1]))
        require(raw[a][n] == raw[b][n], 'Inconsistent candidate populations')
    return dict(n=len(rows), any_kept=sum(bool(x['screened']) for x in rows),
                any_usable=sum(bool(x['available']) for x in rows),
                any_before_fusion=sum(x['ranks']['dense'] is not None or
                                      x['ranks']['lexical'] is not None for x in rows), raw=raw)


def selected(rows, a):
    v = [x['chosen'][a] for x in rows]
    return dict(n=len(rows), first=sum(s.startswith('+') for s in v), hit=sum('+' in s for s in v),
                none_known=sum(set(s) == {'.'} for s in v),
                neutral_only=sum(set(s) == {'?'} for s in v), empty=v.count(''),
                unjudged=sum(s.count('.') for s in v), neutral=sum(s.count('?') for s in v),
                same=sum(s.count('+') for s in v), total=sum(map(len, v)))


def disagreement(rows):
    sub = [r for r in rows if hit(r, 'H') != hit(r, 'P')]
    def side(row, yes):
        return 'H' if hit(row, 'H') == yes else 'P'
    def detail(v):
        result = {}
        for yes, name in [(True, 'hit'), (False, 'other')]:
            result[name] = dict(
                relations=dict(Counter(x['reading'][side(x, yes)]['relation'] for x in v)),
                aligned=sum(aligned(x, side(x, yes)) for x in v),
                flags=sum(bool(x['reading'][side(x, yes)]['flags']) for x in v))
        result['paired'] = flip(v, lambda r: aligned(r, side(r, True)),
                                lambda r: aligned(r, side(r, False)))
        return result
    return dict(all=detail(sub), **{a: split([v for v in sub if hit(v, a)], detail) for a in ('H', 'P')})


def selected_both(rows, votes=0):
    def check(v):
        for key in ('R1', 'N1'):
            if not v['chosen'][key]:
                return False
            match, n = v['votes'][key]
            if votes and not match == n >= votes:
                return False
        return True
    return [v for v in rows if check(v)]


def climate(rows):
    swaps = {a+b: split(rows, lambda g: flip(g, lambda x: hit(x, a), lambda x: hit(x, b)))
             for a, b in [('B', 'H'), ('H', 'P'), ('B', 'P'), ('H1', 'P1'), ('Q1', 'L1')]}
    orient = {tag: split([x for x in rows if hit(x, a) and not hit(x, b)], orientation)
              for tag, a, b in [('lost', 'H', 'P'), ('gained', 'P', 'H')]}
    sizes = Counter(v['cluster'] for v in rows)
    pairs = selected_both(rows)
    voters = {a: dict(Counter(f'{m}/{n}' for m, n in (v['votes'][a] for v in pairs)))
              for a in ('R1', 'N1')}
    return dict(ranked=split(rows, ranked), actual={a: split(rows, lambda g: selected(g, a))
                                                   for a in RELEVANCE},
                changes=swaps, top_direction=orient, notes=disagreement(rows),
                clusters=len(sizes), largest=max(sizes.values()), votes=voters,
                pairs={str(n): len(selected_both(rows, n)) for n in (0, 2, 3)})


def results(rows):
    panels = separate(rows)
    return dict(samples={k: describe(v) for k, v in panels.items()},
                news=news(panels['main']), climate=climate(panels['binary']),
                nei={a: selected(panels['nei'], a) for a in (*RELEVANCE, 'N1')})


def save(name, data, create):
    path = OUT / name
    if create:
        put(path, data)
    require(read(path) == data, name + ' does not reproduce')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    stats = results(read(OUT / 'materials.json'))
    save('coverage.json', stats, cli.parse_args().create)
    print('Repeat', stats['news']['repeat'], 'matched pairs', stats['climate']['pairs'])
