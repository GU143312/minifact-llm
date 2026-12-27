"""Outcome-aware upper bounds. This module produces no fitted threshold or case decisions."""
import argparse
from collections import Counter
import math

from direct_study.common import T, F, U, ROOT, read, require, sha
from .core import OUT, RUN
from .coverage import save, separate
from .outcomes import CONFIG, decode, public


def register(create=False):
    from direct_study.boundary import stamp
    spec = dict(paper=sha(ROOT/'docs/RETRIEVAL_SCORE_LIMITS.md'),
                fixed=sha(OUT/'predictions.json'), primary=sha(OUT/'metrics.json'))
    return stamp(RUN/'limits/design.lock.json', spec, create)


def flags(y, pred, extra):
    require(y in (T, F) and pred in (T, F, U, None) and not (extra and y != F), 'Invalid label')
    missed = int(y == F and pred != F)
    strict = int(y == F and pred == T)
    if extra:
        return (0, 0, 0, 0, strict, missed)
    return (int(y == pred), strict, missed, int(y == T and pred == F), 0, 0)


def ceiling(entries, caps):
    """Sweep tie-preserving partitions using prefix counts of the three decisions."""
    import numpy as np
    require(entries and all(math.isfinite(s) for _, _, s, _ in entries), 'Need finite scores')
    values = sorted({z[2] for z in entries})
    bins = {s: i+1 for i, s in enumerate(values)}
    n = len(bins)+1
    data = np.zeros((3, n, 6), dtype=np.int64)
    labels = Counter()
    for y, d, s, extra in entries:
        for k, pred in enumerate((F, d, T)):
            data[k, bins[s]] += flags(y, pred, extra)
        if not extra:
            labels[bins[s], y] += 1
    low, mid, high = data.cumsum(axis=1)
    # Left block through i, middle through j, high block after j. Both i and j can be zero.
    left = low-mid
    right = mid-high+high[-1]
    require(len(caps) == 5 and min(caps) >= 0, 'Bad error budgets')
    smax, mmax, fmax, s2max, m2max = caps
    exact = int((left+right)[:, 0].max())
    unrestricted, min_fp, min_missed, safe, partitions = 0, None, None, None, 0
    for i in range(n):
        correct, s, m, fp, sx, mx = (left[i]+right[i:]).T
        partitions += len(correct)
        strict_ok = (s <= smax) & (sx <= s2max)
        negatives = strict_ok & (m <= mmax) & (mx <= m2max)
        positives = strict_ok & (fp <= fmax) & (mx <= m2max)
        both = negatives & positives
        unrestricted = max(unrestricted, int(correct.max()))
        if negatives.any():
            v = int(fp[negatives].min())
            min_fp = v if min_fp is None else min(v, min_fp)
        if positives.any():
            v = int(m[positives].min())
            min_missed = v if min_missed is None else min(v, min_missed)
        if both.any():
            v = int(correct[both].max())
            safe = v if safe is None else max(v, safe)
    require(partitions == n*(n+1)//2 and unrestricted >= exact, 'Sweep incomplete')
    wins2 = below = positives = 0
    for i in range(1, n):
        wins2 += labels[i, T]*(2*below+labels[i, F])
        positives += labels[i, T]
        below += labels[i, F]
    require(below and positives, 'Both classes required')
    return dict(n=positives+below, extra=len(entries)-positives-below,
                score_levels=n-1, partitions=partitions, concordance_twice=wins2,
                pairs=positives*below, upper=unrestricted, binary_upper=exact, caps=list(caps),
                min_fp=min_fp, min_missed=min_missed, safe_upper=safe)


def extract(seq, arm, extra=False):
    for v in seq:
        z = v['values'][arm]
        require(decode(z['D'], z['score']) == z['C'], 'Original policy changed')
        yield v['truth'], z['D'], z['score'], extra


def score(rows, metrics):
    panels = separate(rows)
    results = dict(config=CONFIG, paper=sha(ROOT/'docs/RETRIEVAL_SCORE_LIMITS.md'),
                   fixed=sha(OUT/'predictions.json'), primary=sha(OUT/'metrics.json'))
    for g, arms in [('main', ('O', 'B', 'H', 'P', 'M')), ('binary', ('B', 'H', 'P', 'H1', 'P1'))]:
        seq = panels[g]
        pos = sum(r['truth'] == T for r in seq)
        neg = len(seq)-pos
        limits = [neg//10, 3*neg//20, pos//4]
        results[g] = {}
        for a in arms:
            entries = list(extract(seq, a))
            out = ceiling(entries, [*limits, 0, 0])
            baseline = metrics[g]['methods']['C'+a]
            require(baseline['correct'] <= out['upper'], 'Impossible performance')
            if all(baseline[t] <= b for b, t in zip(limits, ('strict', 'missed', 'fp'))):
                require(out['safe_upper'] >= baseline['correct'], 'Missed an admissible partition')
            results[g][a] = out
        bases = ('D'+arms[0], 'DP')
        def cap(panel, field, limit):
            return min(limit, *(metrics[panel]['methods'][k][field] for k in bases))
        caps = [cap(g, k, limit) for k, limit in zip(('strict', 'missed', 'fp'), limits)]
        entries = list(extract(seq, 'P'))
        if g == 'main':
            x = panels['extra']
            entries.extend(extract(x, 'P', True))
            caps.extend([cap('extra', 'strict', len(x)//10), cap('extra', 'missed', 3*len(x)//20)])
        else:
            caps.extend([0, 0])
        results[g]['dual'] = ceiling(entries, caps)
        p = results[g]['P']
        require(all(results[g]['dual'][k] == p[k] for k in ('upper', 'binary_upper', 'concordance_twice')),
                'Negative-only group changed unconstrained upper bound')
    return results


def report_table(results):
    from .present import md_table
    lines = []
    for g in ('main', 'binary'):
        for key, c in results[g].items():
            title = ('数字 ' if g == 'main' else '气候 ') + (key if key != 'dual' else 'P 双对照')
            val = lambda k: '无解' if c[k] is None else c[k]
            lines.append([title, f"{c['concordance_twice']/(2*c['pairs']):.3f}", c['binary_upper'],
                          c['upper'], val('min_fp'), val('min_missed'), val('safe_upper')])
    return md_table(['分数来源', 'AUC', '不回退最多答对', '可回退最多答对', '最少真判假',
                     '最少未检出', '全部风险合格时最多答对'], lines)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=('register', 'create', 'verify'))
    action = cli.parse_args().action
    if action == 'register':
        print(register(True))
    else:
        if action == 'create':
            register()
        data = score(public(), read(OUT/'metrics.json'))
        save('score_limits.json', data, action == 'create')
        print(report_table(data))
