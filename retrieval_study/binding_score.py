"""The same numeric values appear in every class. Report packet and whole-block results."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, read, require, sha
from . import binding as b
from .core import OUT, RUN
from .coverage import flip, save
from .outcomes import check_value, cost, stage

EPS = 1e-10
KNOWN = ('Aa', 'Bb', 'Ab', 'Ba')
BOTH = (('X', 'AB'), ('AB', 'BA'))


def collect():
    proof = b.execute('verify')
    raw = stage(RUN/'measure'/b.STAGE)
    links = read(b.ROOT_DIR/'links.json')
    require({p for v in links.values() for w in v.values() for p in w.values()} == raw.keys(),
            'Missing grid output')
    compact = {k: {slot: {a: raw[i] for a, i in variants.items()}
                   for slot, variants in group.items()} for k, group in links.items()}
    info = cost(b.STAGE)
    require(info['ledger'] == proof and info['model'] == read(OUT/'execution.json')['stages'][
                'quantity']['model'], 'Binding head changed')
    return dict(design=sha(b.ROOT_DIR/'design.lock.json'), stage=info, cases=compact)


def check(data):
    rows = data['cases']
    expected = {v['id']: v['kind'] for v, _ in b.source_pairs()}
    require(rows.keys() == expected.keys(), 'Wrong sources for binding')
    for v in rows.values():
        require(v.keys() == b.TRUTH.keys(), 'Grid incomplete')
        for row in v.values():
            require(set(row) == set(b.CONDITIONS), 'Binding materials missing')
            for z in row.values():
                check_value(z)
    return expected


def direction(x):
    return 'up' if x > EPS else ('down' if x < -EPS else 'tied')


def rank_one(values):
    d = {a: values[a]['score'] for a in KNOWN}
    left, right = d['Aa']-d['Ab'], d['Bb']-d['Ba']
    return dict(first=direction(left), second=direction(right), interaction=direction(left+right),
                both=left > EPS and right > EPS,
                separated=min(d['Aa'], d['Bb']) - max(d['Ab'], d['Ba']) > EPS)


def rankings(sections):
    rows = [rank_one(x) for x in sections]
    return dict(per_key=dict(Counter(v[k] for v in rows for k in ('first', 'second'))),
                interaction=dict(Counter(v['interaction'] for v in rows)),
                both=sum(v['both'] for v in rows), separated=sum(v['separated'] for v in rows))


def grid(p):
    require(p.keys() == b.TRUTH.keys() and set(p.values()) <= {T, F, U, None}, 'Wrong answers')
    known = all(p[k] == b.TRUTH[k] for k in KNOWN)
    unknown = p['Ca'] == p['Cb'] == U
    return dict(s=sum(p[k] == T for k in ('Aa', 'Bb')), r=sum(p[k] == F for k in ('Ab', 'Ba')),
                strict=sum(p[k] == T for k in ('Ab', 'Ba')),
                missed=sum(p[k] != F for k in ('Ab', 'Ba')),
                fp=sum(p[k] == F for k in ('Aa', 'Bb')),
                no_info=sum(p[k] == U for k in ('Ca', 'Cb')),
                missing_support=sum(p[k] == T for k in ('Ca', 'Cb')),
                missing_reject=sum(p[k] == F for k in ('Ca', 'Cb')),
                abstain_known=sum(p[k] == U for k in KNOWN),
                invalid_known=sum(p[k] is None for k in KNOWN),
                invalid_nei=sum(p[k] is None for k in ('Ca', 'Cb')),
                same_key=int(p['Aa'] == T and p['Ab'] == F)+int(p['Bb'] == T and p['Ba'] == F),
                whole_four=int(known), whole_six=int(known and unknown))


def transition(records, m, a, c):
    cases = [(truth, r[k][a], r[k][c]) for r in records for k, truth in b.TRUTH.items()]
    def report(chosen):
        diffs = flip(chosen, lambda x: x[1][m] == x[0], lambda x: x[2][m] == x[0])
        diffs.update(changed=sum(z[m] != w[m] for _, z, w in chosen))
        if m == 'C':
            diffs['score_changed_same_output'] = sum(z[m] == w[m] and abs(z['score']-w['score']) > EPS
                                                      for _, z, w in chosen)
        return diffs
    return dict(known=report([r for r in cases if r[0] != U]),
                uncovered=report([r for r in cases if r[0] == U]))


def summary(rows):
    result = dict(groups=len(rows), known=4*len(rows), uncovered=2*len(rows))
    for arm in b.CONDITIONS:
        sections = [{k: v[arm] for k, v in r.items()} for r in rows]
        result[arm] = dict(rank=rankings(sections))
        for m in 'DC':
            counts = Counter()
            for v in sections:
                counts.update(grid({k: z[m] for k, z in v.items()}))
            require(counts['r'] + counts['missed'] == len(rows)*2 and
                    counts['s']+counts['r']+counts['strict']+counts['fp']+counts['abstain_known']+
                    counts['invalid_known'] == len(rows)*4 and
                    sum(counts[k] for k in ('no_info', 'missing_support', 'missing_reject',
                                            'invalid_nei')) == len(rows)*2, 'Grid denominator drift')
            result[arm][m] = dict(counts)
    result['transitions'] = {a+'-'+z: {m: transition(rows, m, a, z) for m in 'DC'} for a, z in BOTH}
    return result


def score(data):
    ids = check(data)
    stats = {'all': summary(list(data['cases'].values()))}
    for kind in ('time', 'metric', 'subject'):
        stats[kind] = summary([v for k, v in data['cases'].items() if ids[k] == kind])
    return stats


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--private', action='store_true')
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    require(not args.create or args.private, 'Generate from the locked inputs')
    cases = collect() if args.private else read(OUT/'binding_cases.json')
    result = score(cases)
    if args.private:
        save('binding_cases.json', cases, args.create)
    save('binding.json', result, args.create)
    print('Complete matches', {s: [result['all'][s][m]['whole_six'] for m in 'DC']
                               for s in b.CONDITIONS})
