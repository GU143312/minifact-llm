"""Paired, class-specific, and selective analyses. No candidate fitting or selection."""
import math
from collections import Counter, defaultdict
from statistics import fmean

from accuracy_study.design import T, F, U, counts
from next_eval.common import require
from next_eval.metrics import auroc
from scripts.select_news_structure_validation import article

RISKS = ('strict', 'missed', 'fp')


def change_flags(y, v):
    return (int(v == y), int(y == F and v == T), int(y == F and v != F), int(y == T and v == F))


def clusters(rows):
    """Connected components of shared canonical QA URLs. They are only event proxies."""
    parent = list(range(len(rows)))
    seen = {}

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, r in enumerate(rows):
        for e in r['evidence']:
            name = article(e['url'])
            if name and name in seen:
                parent[find(i)] = find(seen[name])
            elif name:
                seen[name] = i
    return [find(i) for i in range(len(rows))]


def paired_bootstrap(truth, dv, cv, groups, reps=10000):
    import numpy as np
    parts = defaultdict(list)
    for i, event in enumerate(groups):
        parts[event].append(i)
    strata = defaultdict(list)
    for idx in parts.values():
        nref = sum(truth[i] == F for i in idx)
        group = 'mixed' if 0 < nref < len(idx) else F if nref else T
        outcomes = [[a-b for a, b in zip(change_flags(truth[i], cv[i]), change_flags(truth[i], dv[i]))]
                    for i in idx]
        strata[group].append([*map(sum, zip(*outcomes)), len(idx), nref, len(idx)-nref])
    rng = np.random.default_rng(42)
    total = np.zeros((reps, 7), dtype=np.int64)
    for key in sorted(strata):
        sample = np.array(strata[key], dtype=np.int64)
        n = len(sample)
        weights = rng.multinomial(n, np.full(n, 1/n), size=reps)
        total += weights @ sample
    require((total[:, 4:] > 0).all(), 'Bootstrap denominator unavailable')
    result = {}
    for i, (key, den) in enumerate(zip(('accuracy', *RISKS), (4, 5, 5, 6))):
        values = np.sort(total[:, i]/total[:, den])
        result[key] = [float(values[int(.025*reps)]), float(values[math.ceil(.975*reps)-1])]
    return result


def binomial_upper(k, n, alpha=.05):
    """One-sided Clopper-Pearson upper limit on a newly introduced risk per eligible case."""
    require(0 <= k <= n and n > 0 and 0 < alpha < 1, 'Bad binomial counts')
    if k == n:
        return 1.
    if k == 0:
        return 1 - alpha**(1/n)
    low, high = 0., 1.
    for _ in range(60):
        middle = (low + high)/2
        cdf = math.fsum(math.comb(n, i)*middle**i*(1-middle)**(n-i) for i in range(k+1))
        if cdf > alpha:
            low = middle
        else:
            high = middle
    return high


def paired(truth, d, c, group):
    require(len(truth) == len(d) == len(c) == len(group) and set(truth) == {T, F}, 'Bad pair')
    transitions = Counter((a == y, b == y) for y, a, b in zip(truth, d, c))
    effects = [(change_flags(y, a), change_flags(y, b)) for y, a, b in zip(truth, d, c)]
    risk = {}
    for i, key in enumerate(RISKS, 1):
        created = sum(b[i] > a[i] for a, b in effects)
        saved = sum(b[i] < a[i] for a, b in effects)
        n = truth.count(T if key == 'fp' else F)
        risk[key] = dict(new=created, removed=saved, net=created-saved, n=n,
                         new_risk_upper95_iid=binomial_upper(created, n))
    wins, losses = transitions[False, True], transitions[True, False]
    m = wins+losses
    p = min(1., 2*sum(math.comb(m, k) for k in range(min(wins, losses)+1)) / 2**m)
    intervals = paired_bootstrap(truth, d, c, group)
    rows = paired_bootstrap(truth, d, c, range(len(d))) if len(set(group)) < len(d) else intervals
    return dict(wins=wins, losses=losses, net=wins-losses, both_correct=transitions[True, True],
                both_incorrect=transitions[False, False], discordance=m/len(d), risk_changes=risk,
                change_count=sum(a != b for a, b in zip(d, c)), mcnemar_p_iid=p, groups=len(set(group)),
                delta_ci95=intervals, delta_ci95_per_row=rows)


def selective(truth, verdicts, scores, cuts):
    require(len(truth) == len(verdicts) == len(scores), 'Mismatched score denominator')
    pairs = [(s, v == y) for y, v, s in zip(truth, verdicts, scores)
             if v in (T, F) and s is not None]

    def at(cut, unfiltered=False):
        retained = [v if unfiltered or (s is not None and cut is not None and s >= cut) else U
                    for v, s in zip(verdicts, scores)]
        m = counts(truth, retained)
        kept = m['decided']
        return dict(cut=cut, kept=kept, coverage=kept/len(truth), correct=m['correct'],
                    retained_error=1-m['correct']/kept if kept else None,
                    strict=m['strict'], missed=m['missed'], fp=m['fp'])

    def mean(ok):
        a = [s for s, c in pairs if c == ok]
        return fmean(a) if a else None
    return dict(auroc=auroc(pairs), n_scored_binary=len(pairs), mean_correct=mean(True),
                mean_incorrect=mean(False), unfiltered=at(None, True),
                policy={name: at(cut) if cut is not None else None for name, cut in cuts.items()},
                curve=[at(s) for s in sorted({v for v, _ in pairs}, reverse=True)])


def exact_critical(nmax):
    """Largest lower-tail disagreement count that rejects the fair-binomial null."""
    import numpy as np
    pmf = np.array([1.])
    cuts = [-1]
    for _ in range(nmax):
        pmf = np.convolve(pmf, [.5, .5])
        cuts.append(int(np.searchsorted(pmf.cumsum(), .025, side='right'))-1)
    return np.array(cuts)


def power_grid(q, cuts, capacity, delta=.05, draws=100000):
    """Integrate exact conditional power over the binomial discordance count. Check by simulation."""
    import numpy as np
    require(delta <= q <= 1 and delta > 0, 'Impossible discordance or gain')
    win = (q+delta)/(2*q)
    powers, conditional = [0.], np.zeros(len(cuts))
    wins, disagreements = np.ones(1), np.ones(1)
    for n, k in enumerate(cuts[1:], 1):
        wins = np.convolve(wins, [1-win, win])
        if k >= 0:
            conditional[n] = wins[:k+1].sum() + wins[n-k:].sum()
        disagreements = np.convolve(disagreements, [1-q, q])
        powers.append(float(disagreements @ conditional[:n+1]))
    minimum = next((n for n in range(10, len(cuts), 10) if powers[n] >= .80), None)
    require(minimum is not None, 'Power grid too short')
    rng = np.random.default_rng(42)
    m = rng.binomial(minimum, q, draws)
    w = rng.binomial(m, win)
    reject = (np.minimum(w, m-w) <= cuts[m])
    return dict(discordance=q, gain=delta, n_grid=minimum,
                exact_power=powers[minimum], previous_grid_power=powers[minimum-10],
                power_at_capacity=powers[capacity], power_at_200=powers[200],
                mc_power=float(reject.mean()), mc_repetitions=draws, extra_needed=max(0, minimum-capacity))


def plan_power(capacity, observed=None):
    require(capacity >= 0 and capacity % 2 == 0, 'Expected balanced capacity')
    scenarios = [.05, .10, .15, .20, .25, .30, .40]
    if observed is not None:
        scenarios.append(max(.05, observed))
    cuts = exact_critical(3500)
    return {'capacity_upper': capacity, 'observed_discordance': observed,
            'planning_discordance': max(.05, observed) if observed is not None else None,
            'rejection': 'Two-sided conditional exact binomial McNemar, alpha=.05, independent pairs',
            'grid_multiple': 10, 'seed': 42, 'minimum_gain': .05, 'power_target': .8,
            'scenarios': [power_grid(q, cuts, capacity) for q in sorted(set(scenarios))]}
