"""Fixed external linear readouts and out-of-fold risk-constrained decision thresholds."""
from collections import defaultdict
import math

import numpy as np

from direct_study.common import F, T, U, digest, require

POLICIES = ('abstain', 'fallback', 'protect', 'only_false')
GRID = np.array([-1e6, *(i/20 for i in range(-30,31)), 1e6])
RIDGE = 1.0


def stratify(ids, panels, labels):
    seen = defaultdict(list)
    require(len(ids) == len(set(ids)) == len(panels) == len(labels), 'Unpaired splits')
    for i, (p,y) in enumerate(zip(panels, labels)):
        require(y in (T,F), 'Only binary fitting labels')
        seen[p,y].append(i)
    require(len(seen) == 2*len(set(panels)) and min(map(len,seen.values())) >= 5, 'Sparse stratum')
    folds = np.zeros(len(ids), dtype=int)
    for values in seen.values():
        for j,i in enumerate(sorted(values, key=lambda a:digest('fold/' + ids[a]))):
            folds[i] = j % 5
    return folds


def weights(panels, goal):
    w = np.zeros(len(goal))
    sources = sorted(set(panels))
    for panel in sources:
        for y in (T,F):
            take = (panels == panel) & (goal == y)
            require(take.any(), 'Missing source/class in fit')
            w[take] = len(w)/(len(sources)*2*int(take.sum()))
    return w


def transform(x, spec):
    require(x.ndim == 2 and x.shape[1] == len(spec['scale']) == len(spec['mean'])
            and np.isfinite(x).all(), 'Feature dimension changed or invalid')
    val = (x - np.array(spec['mean'])) / np.array(spec['scale'])
    return np.clip(val, -6, 6) / math.sqrt(x.shape[1])


def train(blocks, panels, goal):
    """Equal class/source weight. Ridge can use either the sample or the feature normal equations."""
    goal, panels = np.asarray(goal), np.asarray(panels)
    w = weights(panels, goal)
    design, standard = [], {}
    for name,x in blocks.items():
        require(len(x) == len(goal), 'Ragged training block')
        mean = np.average(x, axis=0, weights=w)
        std = np.sqrt(np.average((x-mean)**2, axis=0, weights=w))
        scale = np.maximum(std, max(1e-6, float(np.median(std))*.20))
        standard[name] = dict(mean=mean.tolist(), scale=scale.tolist())
        design.append(transform(x, standard[name]))
    joined = np.hstack(design)
    center = np.average(joined, axis=0, weights=w)
    x = (joined-center)*np.sqrt(w)[:,None]
    y = np.where(goal == T, 1., -1.) * np.sqrt(w)
    if x.shape[1] < len(x):
        beta = np.linalg.solve(x.T @ x + RIDGE*np.eye(x.shape[1]), x.T @ y)
    else:
        beta = x.T @ np.linalg.solve(x @ x.T + RIDGE*np.eye(len(x)), y)
    require(np.isfinite(beta).all(), 'Nonfinite learned weights')
    return dict(normalization=standard, ridge=RIDGE, beta=beta.tolist(), intercept=-float(center @ beta))


def predict(blocks, model):
    require(list(blocks) == list(model['normalization']), 'Feature order changed')
    x = np.hstack([transform(v, model['normalization'][k]) for k,v in blocks.items()])
    # Stable across evaluation batch sizes; do not round into an artificial tie.
    result = np.einsum('ij,j->i', x, np.asarray(model['beta'])) + model['intercept']
    require(np.isfinite(result).all() and max(abs(result), default=0) < 1e6, 'Invalid model score')
    return result


def out_of_fold(blocks, ids, panels, labels):
    folds = stratify(ids, panels, labels)
    result = np.zeros(len(ids))
    for fold in range(5):
        mask = folds == fold
        split = {k:x[~mask] for k,x in blocks.items()}
        fitted = train(split, np.asarray(panels)[~mask], np.asarray(labels)[~mask])
        result[mask] = predict({k:x[mask] for k,x in blocks.items()}, fitted)
    return result, folds, train(blocks, panels, labels)


def decide(scores, baseline, policy, lower, upper):
    require(policy in POLICIES and lower <= upper and len(scores) == len(baseline), 'Bad threshold')
    require(all(d in (T,F,U,None) for d in baseline) and np.isfinite(scores).all(), 'Bad decision input')
    out = []
    for z,d in zip(scores,baseline):
        if z <= lower or (d == F and policy == 'protect'):
            out.append(F)
        elif policy != 'only_false' and z > upper:
            out.append(T)
        else:
            out.append(U if policy == 'abstain' else d)
    return out


def grid_counts(scores, baseline, goal, policy):
    """Vectorized counts for all valid pairs. Low/high sets are disjoint where lower <= upper."""
    n = len(goal)
    d = np.asarray(baseline, dtype=object)
    truth = np.asarray(goal) == T
    z = np.asarray(scores)
    low = z[None,:] <= GRID[:,None]
    high = z[None,:] > GRID[:,None]
    if policy == 'protect':
        high &= (d != F)[None,:]
    if policy == 'only_false':
        high[:] = False
    middle = np.full(n, U, dtype=object) if policy == 'abstain' else d

    def votes(wanted, mask):
        same = middle == wanted
        change_low = (int(wanted == F) - same.astype(int)) * mask
        change_high = (int(wanted == T) - same.astype(int)) * mask
        return (int((same & mask).sum()) + (low*change_low).sum(axis=1)[:,None]
                + (high*change_high).sum(axis=1)[None,:])

    caught = votes(F, ~truth)
    return dict(correct=caught+votes(T, truth), strict=votes(T, ~truth),
                missed=int((~truth).sum())-caught, fp=votes(F, truth))


def calibrate(scores, baseline, panels, labels, policy):
    """Use one pair of cuts for all observations. OOF only. Prefer no harm in either source."""
    from accuracy_study.design import counts
    require(policy in POLICIES and len(scores) == len(baseline) == len(panels) == len(labels)
            and np.isfinite(scores).all(), 'Invalid OOF scores')
    legal = GRID[:,None] <= GRID[None,:]
    if policy == 'only_false':
        legal[:, :-1] = False
    risks, limits, accuracy, net, strict = [], [], [], [], []
    for domain in sorted(set(panels)):
        take = np.asarray(panels) == domain
        goal = np.asarray(labels)[take].tolist()
        d = np.asarray(baseline, dtype=object)[take].tolist()
        ref = counts(goal,d)
        cur = grid_counts(np.asarray(scores)[take],d,goal,policy)
        for k,n,max_rate in [('strict',ref['refuted'],.10), ('missed',ref['refuted'],.15),
                             ('fp',ref['supported'],.25)]:
            risks.append(np.maximum(0, cur[k]-ref[k])/n)
            limits.append(np.maximum(0, cur[k]-math.floor(n*max_rate))/n)
        acc = cur['correct']/ref['n']
        accuracy.append(acc)
        net.append(acc-ref['correct']/ref['n'])
        strict.append(cur['strict']/ref['refuted'])
    # Minimize the largest relative-to-D excess first; then reward improvements in both domains,
    # with a penalty for breaching absolute caps. Upper and lower boundaries use a fixed grid.
    risk = np.max(risks, axis=0)
    utility = (np.mean(accuracy,axis=0)+.25*np.min(net,axis=0)
               - .5*np.max(limits,axis=0) - .1*np.mean(strict,axis=0))
    lo,hi = np.nonzero(legal)
    order = np.lexsort((hi,lo,-np.min(accuracy,axis=0)[lo,hi],
                        -utility[lo,hi], np.sum(risks,axis=0)[lo,hi], risk[lo,hi]))
    a,b = int(lo[order[0]]), int(hi[order[0]])
    return dict(policy=policy, lower=float(GRID[a]), upper=float(GRID[b]),
                oof_max_risk_excess=float(risk[a,b]), oof_utility=float(utility[a,b]))
