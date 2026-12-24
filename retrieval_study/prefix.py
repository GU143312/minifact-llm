"""Post-retrieval audit of how the highest non-neutral score changes as more passages compete."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, read, require
from .core import OUT, PREP
from .coverage import save, separate


def export(rows):
    from evidence_study import numeric_data as q
    from .rescore import RANK, verify
    from .search import SEARCH
    from .packets import PLAN, signature
    result = {}
    for name in ('quantity', 'climate'):
        verify(name)
        signature(name)
        ranked = read(SEARCH / name / 'ranking.json')
        scores = read(RANK / name / 'shortlist.json')
        plan = read(PLAN / name / 'arms.json')
        key = read(PREP / 'climate.key.json') if name == 'climate' else None
        for k, data in scores.items():
            cid = k.removeprefix('V-') if key else q.rank('anon', k)[:18]
            sequence = ranked[k]['relevance'][:10]
            marks = {}
            if key:
                v = key[k]
                marks = {e['pos']: ('?' if e['verdict'] == U else '+') for e in v['references']}
            v = dict(probs=[data['nli'][str(i)] for i in sequence],
                     marks=''.join(marks.get(i, '.') for i in sequence),
                     chosen=[sequence.index(i) for i in plan[k]['P']['positions']])
            require(cid not in result, 'Repeated query')
            result[cid] = v
    check(rows, result)
    return result


def winner(q, level):
    probs = q['probs'][:level]
    return max(range(len(probs)), key=lambda i: -1 if probs[i] is None else max(probs[i][:2]))


def check(rows, data):
    require({x['case'] for x in rows} == data.keys(), 'Missing candidate audit')
    for v in rows:
        q = data[v['case']]
        seq = q['probs']
        require(len(seq) == len(q['marks']) == 10 and set(q['marks']) <= set('+.?')
                and all(x is None or (len(x) == 3 and abs(sum(x) - 1) < 1e-6
                        and all(0 <= p <= 1 for p in x)) for x in seq), 'Invalid first ten')
        picked = q['chosen']
        ordered = sorted(range(10), key=lambda i: 1 if seq[i] is None else -max(seq[i][:2]))
        require(seq[0] == v['first']['H'] and seq[winner(q, 10)] == v['first']['P'] and
                picked and picked[0] == winner(q, 10) and len(set(picked)) == len(picked) and
                [i for i in ordered if i in picked] == picked, 'First choice inconsistent')
        if v['panel'] in ('binary', 'nei'):
            require(''.join(q['marks'][i] for i in picked) == v['chosen']['P'] and
                    q['marks'][0] == v['chosen']['H1'], 'Reference trace mismatch')
        else:
            require(set(q['marks']) == {'.'}, 'Unassessed news passages')


def category(p):
    return 'SRI'[p.index(max(p))] if p is not None else '-'


def breakdown(records):
    # Winner selected separately for every prefix. No prediction or metric chooses a prefix.
    out = {}
    for k in (1, 2, 3, 5, 10):
        ix = [winner(z, k) for z in records]
        tags = [category(z['probs'][i]) for z, i in zip(records, ix)]
        marks = [z['marks'][i] for z, i in zip(records, ix)]
        out[str(k)] = dict(n=len(records), top=dict(sorted(Counter(tags).items())),
                           hit=marks.count('+'), no_vote=marks.count('.'),
                           unchanged=ix.count(0), joint=dict(sorted(Counter(
                                a + b for a, b in zip(tags, marks)).items())))
    return out


def score(rows, data):
    check(rows, data)
    return {name: {y: breakdown([data[v['case']] for v in seq if v['truth'] == y])
                   for y in (T, F, U) if any(v['truth'] == y for v in seq)}
            for name, seq in separate(rows).items()}


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    cli.add_argument('--private', action='store_true')
    args = cli.parse_args()
    materials = read(OUT / 'materials.json')
    require(not args.create or args.private, 'Generate from the signed pools')
    data = export(materials) if args.private else read(OUT / 'first_ten.json')
    info = score(materials, data)
    if args.private:
        save('first_ten.json', data, args.create)
    save('prefix.json', info, args.create)
    print([(x, info[x][T]['10']['top']) for x in ('main', 'binary')])
