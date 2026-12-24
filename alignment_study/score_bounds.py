"""Post-hoc limits for ordered thresholds on the frozen news scores. No classifier is selected."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from fractions import Fraction
import math

from .shared import T, F, U, OUT, RUN, require, sha, read, check, key
from . import diagnose, stats

EXPORTED = OUT/'decisions/score_pairs.json'
RESULT = OUT/'metrics/score_bounds.json'
METHODS = ('adapt', 'score')


def pairs():
    from .outcomes import clean_id
    folder = RUN/'roles'
    file = folder/'predictions.json'
    lock = read(folder/'predictions.lock.json')
    plan = read(folder/'choice.json')
    require(lock['data']==sha(file) and lock['plan']==sha(folder/'choice.json') and
            all(plan['selected'][m]['low']==plan['selected'][m]['high']==0 for m in METHODS),
            'Unexpected scoring rule or input')
    forecasts = {r['input']['doc']:r for r in read(file)}
    result = {}
    for sample in key('claims_test')['rows']:
        raw = forecasts[sample['doc']]
        values = [raw['input'][m] for m in METHODS]
        require(all(raw['outcome'][m]==(F if v<=0 else T)
                    for v,m in zip(values,METHODS,strict=True)), 'Incorrect threshold replay')
        code = clean_id(sample['id'])
        require(code not in result,'Duplicate score')
        result[code] = values
    return dict(sorted(result.items()))


def counts(rows, k):
    """Every possible prefix below a cutoff; equal values may never be split."""
    grouped = defaultdict(Counter)
    for x in rows:
        grouped[x['scores'][k]][2 if x['extra'] else int(x['truth']==F)] += 1
    total = [0, 0, 0]
    yield tuple(total)
    for v in sorted(grouped):
        total = [a+grouped[v][i] for i,a in enumerate(total)]
        yield tuple(total)


def limits(attained, positives, negatives, fp, missed):
    """(t,f) = numbers of positives and negatives below the refutation threshold."""
    return dict(best_correct=max(positives-t+f for t,f in attained),
                minimum_fp=min(t for t,f in attained if negatives-f<=missed),
                minimum_missed=min(negatives-f for t,f in attained if t<=fp),
                possible_risk_pair=any(t<=fp and negatives-f<=missed for t,f in attained))


def ordered(rows, main, extra):
    reports = {}
    for k, name in enumerate(METHODS):
        cuts = list(counts(rows,k))
        pos, neg, ext = cuts[-1]
        result = limits({(t,f) for t,f,e in cuts},pos,neg,main['fp'],main['missed'])
        # For fixed low threshold, a higher support threshold cannot improve accuracy.
        # Check every pair as an independent test for abstaining rules.
        valid = n = 0
        best_all = best_detection = -1
        for i,(t,f,e) in enumerate(cuts):
            for h,a,b in cuts[i:]:
                n += 1
                correct = pos-h+f
                best_all = max(best_all,correct)
                if (neg-f<=main['missed'] and ext-e<=extra['missed'] and
                        neg-a<=main['strict'] and ext-b<=extra['strict']):
                    valid += t<=main['fp']
                    best_detection = max(best_detection,correct)
        require(best_all==result['best_correct'] and 2*n==len(cuts)*(len(cuts)+1),
                'Wrong ordered threshold enumeration')
        reports[name] = dict(**result, cuts=len(cuts), pairs=n, both_cohorts_valid_risk=valid,
                             best_if_both_miss_caps=best_detection)
    return reports


def affine(rows):
    """Exact attainable (fp, detected) counts on the paired cohort for two linear scores.

    Use x+w*y in both directions. For pivot i the set below it changes only at a tie
    with another point. Move all simultaneous ties in one step. At such a crossing
    the tied block cannot be split, so no additional prefix is possible. A zero x
    coefficient is the y-only direction and is covered by the two outer limits.
    """
    raw = [(x['scores'][0],x['scores'][1],x['truth']) for x in rows if not x['extra']]
    scale = max(v.as_integer_ratio()[1] for x,y,_ in raw for v in (x,y))
    def integer(v):
        a, b = v.as_integer_ratio()
        require(scale % b == 0, 'Nonbinary score')
        return a*(scale//b)
    data = defaultdict(Counter)
    for x,y,label in raw:
        data[integer(x),integer(y)][label] += 1
    pos = sum(v[T] for v in data.values())
    neg = len(raw)-pos
    all_cuts = {(0,0), (pos,neg)}
    positive = set(all_cuts)
    for (x,y), block in data.items():
        t,f = block[T],block[F]
        changes = defaultdict(lambda:[0,0])
        for (a,b), others in data.items():
            if b>y or (b==y and a<x):
                t += others[T]
                f += others[F]
            if b!=y:
                sign = 1 if b<y else -1
                entry = changes[Fraction(x-a,b-y)]
                entry[0] += sign*others[T]
                entry[1] += sign*others[F]
        all_cuts.add((t,f))
        for event, (dt,df) in sorted(changes.items()):
            if event>0:
                positive.add((t,f))
            t += dt
            f += df
            all_cuts.add((t,f))
        positive.add((t,f))
    # Reversing a projection complements the selected group. A tie can only move as a block.
    return positive, all_cuts | {(pos-t,neg-f) for t,f in all_cuts}


def report(values, claims):
    require(len(values)==len(claims)==881 and set(values)=={r['id'] for r in claims},
            'Unpaired confidence scores')
    rows = []
    for row in claims:
        pair = values[row['id']]
        require(len(pair)==2 and all(type(v) is float and math.isfinite(v) and
                (F if v<=0 else T)==row['main'][m] for m,v in zip(METHODS,pair,strict=True)),
                'Score labels do not reproduce')
        rows.append(dict(row,scores=pair))
    def groups(extra):
        group = [r for r in rows if r['extra']==extra]
        base = stats.summarize(group,'D')
        return base,diagnose.minimum(base,base)['limits']
    base, main = groups(False)
    supplement, extra = groups(True)
    require((base['t'],base['f'],supplement['f'])==(152,152,577), 'Unbalanced news')
    positive, both = affine(rows)
    single = ordered(rows,main,extra)
    require(all({(t,f) for t,f,_ in counts(rows,k)}<=positive for k in range(2))
            and positive<=both, 'A single score must be attainable by mixing')
    def summarize(p):
        return limits(p,base['t'],base['f'],main['fp'],main['missed'])
    return dict(caps=main, extra=extra, single=single, nonnegative=summarize(positive),
                signed=summarize(both))


def verify(create=False):
    return check(RESULT, report(read(EXPORTED), read(OUT/'decisions/claims_test.json')), create)


def publish(create=False):
    return check(EXPORTED,pairs(),create),verify(create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
