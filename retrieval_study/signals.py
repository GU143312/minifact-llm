"""Cross the two feature blocks of the fixed readout, without measuring any new prompts."""
import argparse
from collections import Counter
import math

from direct_study.common import F, T, U, read, require, sha
from .core import ROOT, OUT, RUN
from .coverage import save, selected_both, separate
from .outcomes import decode, public

CELLS = ('AA', 'AB', 'BA', 'BB')
EPS = 1e-10


def bind_design():
    from direct_study.boundary import bind, stamp
    from . import mix
    return stamp(RUN/'counter/design.lock.json',
                 dict(paper=sha(ROOT/'docs/RETRIEVAL_SIGNALS.md'), after=mix.identity(),
                      prior=bind(['evidence_study/channels.py', 'direct_study/learner.py',
                                  'direct_study/features.py']), prefix=sha(OUT/'prefix.json')))


def required(rows):
    pairs = {v['case'] for v in selected_both(separate(rows)['binary'])}
    return {v['case']: ('H', 'P', 'N1', 'R1') if v['case'] in pairs else ('H', 'P') for v in rows}


def extract(blocks, model):
    import numpy as np
    from direct_study.learner import transform, predict
    from evidence_study.channels import vote
    require(list(blocks) == ['scores', 'Q4', 'R4'] and blocks['scores'].shape[1] == 11,
            'Unexpected estimator inputs')
    x = np.hstack([transform(t, model['normalization'][k]) for k, t in blocks.items()])
    w = np.asarray(model['beta'])
    components = [np.einsum('ij,j->i', x[:, i:j], w[i:j]) for i, j in
                  ((0, 4), (4, 11), (11, len(w)))]
    score = predict(blocks, model)
    require(np.allclose(score, sum(components)+model['intercept'], atol=EPS, rtol=0),
            'Readout cannot be decomposed')
    for readings, marg in zip(blocks['scores'], zip(*components), strict=True):
        a, b = readings[4:6]
        z = [a, b, 1-a-b]
        missing = bool(readings[10])
        require(min(z) >= -1e-6, 'Invalid NLI state')
        tie = not missing and z.count(max(z)) > 1
        joint = U if missing or tie else (T, F, U)[z.index(max(z))]
        yield dict(margin=list(map(float, marg)), votes=[vote(*readings[:2]), vote(*readings[2:4]), joint],
                   missing=missing, tie=tie)


def crosscheck(blocks, pairs, data, model):
    """Confirm the compact replacement exactly agrees with swapping raw inputs through the head."""
    import numpy as np
    from direct_study.learner import predict
    targets, suppliers = (np.array(v) for v in zip(*pairs))
    sample = {k: x[targets].copy() for k, x in blocks.items()}
    sample['scores'][:, 4:11] = blocks['scores'][suppliers, 4:11]
    full = predict(sample, model)
    for v, (a, b) in zip(full, pairs, strict=True):
        margin = change(model['intercept'], data[a], data[b])
        require(abs(margin-v) <= EPS and decode(U, margin) == decode(U, v), 'Block swap drift')


def collect(rows):
    from direct_study.predict import current_head
    from evidence_study import measure
    from evidence_study import numeric_data as q
    from .packets import experiment, PLAN, check
    design = bind_design()
    arms = required(rows)
    head = current_head()['model']
    result = {}
    for name in ('quantity', 'climate'):
        check(name)
        with experiment(name):
            docs, blocks, _, _ = measure.reconstruct(name, False)
        links = read(PLAN/name/'arms.json')
        ix = {v['id']: i for i, v in enumerate(docs)}
        data = list(extract(blocks, head))
        changes = []
        for original, opts in links.items():
            k = q.rank('anon', original)[:18] if name == 'quantity' else original.removeprefix('V-')
            idx = {a: ix[opts[a]['packet']] for a in arms[k]}
            result[k] = {a: data[j] for a, j in idx.items()}
            for a, b in [('H', 'P'), ('N1', 'R1')]:
                if a in idx:
                    changes.extend([(idx[a], idx[b]), (idx[b], idx[a])])
        crosscheck(blocks, changes, data, head)
        del blocks, docs
    return dict(design=design, bias=head['intercept'], cases=result)


def change(bias, left, right):
    return math.fsum((bias, left['margin'][0], right['margin'][1], left['margin'][2]))


def check_row(row, a, part, bias):
    require(set(part) == {'votes', 'margin', 'tie', 'missing'} and len(part['votes']) == 3
            and set(part['votes']) <= {T, F, U} and len(part['margin']) == 3 and
            type(part['missing']) is bool and type(part['tie']) is bool, 'Unrecognized features')
    if part['missing'] or part['tie']:
        require(part['votes'][2] == U, 'Invalid joint vote')
    z = change(bias, part, part)
    v = row['values'][a]
    require(abs(z-v['score']) <= EPS and decode(v['D'], z) == v['C'], 'Incomplete score breakdown')


def combine(row, parts, bias, a, b):
    # First index selects all LLM readings, including the D fallback, second selects NLI.
    def choose(x, y):
        return decode(row['values'][x]['D'], change(bias, parts[x], parts[y]))
    z = dict(AA=choose(a, a), AB=choose(a, b), BA=choose(b, a), BB=choose(b, b))
    require(z['AA'] == row['pred']['C'+a] and z['BB'] == row['pred']['C'+b], 'Endpoint drift')
    return dict(truth=row['truth'], cells=z, before=parts[a], after=parts[b],
                fallback=[row['values'][s]['fallback'] for s in (a, b)])


def effects(totals):
    aa, ab, ba, bb = (totals[k] for k in CELLS)
    nli = ((ab-aa)+(bb-ba))/2
    llm = ((ba-aa)+(bb-ab))/2
    require(nli+llm == bb-aa, 'Interaction arithmetic')
    return dict(cells=totals, net=bb-aa, nli=nli, other=llm, interaction=bb-ab-ba+aa)


def metric(seq, predicate):
    return effects({k: sum(predicate(v['truth'], v['cells'][k]) for v in seq) for k in CELLS})


def introduced(seq, start, end):
    new = [v for v in seq if v['truth'] == start and v['cells']['AA'] != end and v['cells']['BB'] == end]
    saved = sum(v['truth'] == start and v['cells']['AA'] == end and v['cells']['BB'] != end for v in seq)
    kinds = Counter((v['cells']['AB'] == end, v['cells']['BA'] == end) for v in new)
    return dict(new=len(new), fixed=saved, either_alone=kinds[True, True], nli_only=kinds[True, False],
                other_only=kinds[False, True], requires_both=kinds[False, False],
                from_abstention=sum(v['cells']['AA'] == U for v in new),
                all_voices_uncertain=sum(set(v['after']['votes']) == {U} for v in new),
                post_fallback=sum(v['fallback'][1] for v in new))


def table(seq):
    require(seq, 'No paired records')
    labels = set(v['truth'] for v in seq)
    result = dict(n=len(seq), undecided=metric(seq, lambda _, p: p == U))
    if T in labels:
        result.update(accuracy_count=metric(seq, lambda y, p: y == p),
                      fp=metric(seq, lambda y, p: y == T and p == F),
                      new_fp=introduced(seq, T, F))
    if F in labels:
        result.update(strict=metric(seq, lambda y, p: y == F and p == T),
                      missed=metric(seq, lambda y, p: y == F and p != F),
                      new_strict=introduced(seq, F, T))
    if U in labels:
        require(labels == {U}, 'Unexpected mixture of endpoint types')
        result.update(reported_false=metric(seq, lambda _, p: p == F),
                      reported_true=metric(seq, lambda _, p: p == T))
    for k in ('fp', 'strict'):
        if k in result:
            t = result['new_'+k]
            require(result[k]['net'] == t['new']-t['fixed'], 'Wrong denominator')
    for i, key in enumerate(('before', 'after')):
        result[key] = dict(missing=sum(v[key]['missing'] for v in seq),
                           tie=sum(v[key]['tie'] for v in seq),
                           fallback=sum(v['fallback'][i] for v in seq),
                           all_uncertain=sum(set(v[key]['votes']) == {U} for v in seq),
                           average=[math.fsum(v[key]['margin'][j] for v in seq)/len(seq) for j in range(3)])
    return result


def score(rows, data):
    keys = required(rows)
    parts, bias = data['cases'], data['bias']
    require(parts.keys() == keys.keys() and math.isfinite(bias), 'Missing or extra records')
    for row in rows:
        case = row['case']
        require(set(parts[case]) == set(keys[case]), 'Unexpected comparison')
        for a, part in parts[case].items():
            check_row(row, a, part, bias)
    panels = separate(rows)
    panels['paired'] = selected_both(panels['binary'])
    result = {}
    for name, seq in panels.items():
        a, b = ('N1', 'R1') if name == 'paired' else ('H', 'P')
        pool = [combine(v, parts[v['case']], bias, a, b) for v in seq]
        result[name] = table(pool)
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--private', action='store_true')
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    require(not args.create or args.private, 'Extract from the original signals')
    rows = public()
    data = collect(rows) if args.private else read(OUT/'signal_terms.json')
    result = score(rows, data)
    if args.private:
        save('signal_terms.json', data, args.create)
    save('signals.json', result, args.create)
    print({p: result[p].get('fp', {}).get('net') for p in ('main', 'binary')})
