"""What deterministic rules on existing categorical votes cannot do. Post-outcome analysis."""
from argparse import ArgumentParser
from collections import Counter, defaultdict

from . import support_analysis, stats, diagnose
from .shared import T, F, U, OUT, read, check, require

RESULT = OUT/'metrics/decision_bounds.json'
CORE = ('D', 'C', 'local', 'adapt', 'score', 'verify')
EXTENDED = CORE + ('E', 'whole', 'loose')
CHANNELS = EXTENDED + ('claim_words', 'source_words', 'shape')


def frequencies(rows, features):
    """Return counts for each indistinguishable group. A group can contain both cohorts."""
    groups = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        require(r['truth'] in (T, F) and (not r['extra'] or r['truth'] == F), 'Nonbinary cohort')
        key = tuple(r['main'][m] for m in features)
        require(set(key) <= {T, F, U}, 'Missing output')
        groups[key][2 if r['extra'] else int(r['truth']==F)] += 1
    return sorted(tuple(g) for g in groups.values())


def min_alarms(groups, missed, extra=None):
    """Minimize false alarms under inclusive miss caps. Ignore accuracy and strict miss limits.

    For this objective T and U are equivalent: neither explicitly refutes the group.
    Starting with every group refuted, select whole groups to stop refuting.
    Costs are paired and additional false cases, profit is saved true cases.
    """
    require(missed >= 0 and (extra is None or extra >= 0), 'Negative capacity')
    states = {(0, 0): 0}
    for pos, neg, add in groups:
        if not pos:
            continue
        if extra is None:
            add = 0
        for (i, j), saved in tuple(states.items()):
            if i+neg <= missed and (extra is None or j+add <= extra):
                key = (i+neg, j+add)
                states[key] = max(states.get(key, 0), saved+pos)
    return sum(t for t, _, _ in groups)-max(states.values())


def weighted(groups, limits, weights):
    """Independent necessary inequality. Any per-group decision pays at least its cheaper cost."""
    a, b, c = weights
    lhs = sum(min(a*t, b*f+c*e) for t, f, e in groups)
    rhs = sum(w*q for w, q in zip(weights, limits, strict=True))
    return dict(weights=list(weights), lower=lhs, permitted=rhs, impossible=lhs>rhs)


def analysis(groups, limits):
    fp, missing, add = limits
    bound = min_alarms(groups, missing)
    joint = min_alarms(groups, missing, add)
    witness = [weighted(groups, limits, w) for w in [(1,1,0), (4,3,1)]]
    require(bound <= joint and all(not w['impossible'] or joint>fp for w in witness),
            'Certificate contradicts the optimum')
    return dict(patterns=len(groups), main_patterns=sum(t+f>0 for t,f,_ in groups),
                main_singletons=sum(t+f==1 for t,f,_ in groups),
                mixed=sum(t*f>0 for t,f,_ in groups),
                best_correct=sum(max(t,f) for t,f,_ in groups),
                main_min_fp=bound, joint_min_fp=joint,
                violates_fp_alone=bound>fp, violates_fp_joint=joint>fp,
                certificates=witness, multiplicities=sorted([*k,v] for k,v in Counter(groups).items()))


def combine(claims, context, support):
    by = {r['id']: r for r in context}
    require(len(claims)==len(context)==len(by)==len({r['id'] for r in claims})
            and {r['id'] for r in claims}==by.keys()==support.keys(), 'Mismatched IDs')
    for r in claims:
        other = by[r['id']]
        signals = support_analysis.classify(support[r['id']]['main'])
        require((r['truth'], r['extra']) == (other['truth'], other['extra'])
                and all(r['main'][k]==v for k,v in other['main'].items() if k in r['main'])
                and r['main']['anchor']==r['main']['verify']
                and signals['M']==support_analysis.flags(signals['E']), 'Outputs drifted')
        yield dict(r, main={**r['main'], **signals, **other['main']})


def compute():
    source = OUT/'decisions'
    rows = list(combine(read(source/'claims_test.json'), read(source/'context_test.json'),
                        read(source/'support.json')['claims_test']))
    main = [r for r in rows if not r['extra']]
    more = [r for r in rows if r['extra']]
    require(len(main)==304 and len(more)==577, 'Cohort drift')
    def limits(group):
        baseline = stats.summarize(group, 'D')
        return diagnose.minimum(baseline, baseline)['limits']
    caps = limits(main)
    goals = (caps['fp'], caps['missed'], limits(more)['missed'])
    panels = {}
    for name, cols in [('DC', CORE[:2]), ('core', CORE), ('extended', EXTENDED), ('controls', CHANNELS)]:
        panels[name] = dict(features=list(cols), **analysis(frequencies(rows, cols), goals))
    def change(r):
        votes = r['main']
        return votes['C']==votes['verify']==T and votes['score']==F
    def trial(rows):
        return stats.table([r['truth'] for r in rows],
                           [T if change(r) else r['main']['score'] for r in rows])
    sources = {r['id']: r for r in read(source/'basis.json')}
    supported = [r for r in main if r['truth']==T and r['main']['score']==F and
                 (r.get('review') or sources[r['id']])['relation']==T]
    switches = dict(main=trial(main), additional=trial(more),
                    fixed_true=sum(change(r) and r['truth']==T for r in main),
                    lost_false=sum(change(r) and r['truth']==F for r in main),
                    extra_lost=sum(change(r) for r in more),
                    supported=len(supported), supported_fixed=sum(map(change, supported)))
    return dict(risk_caps=list(goals), comparison=panels, example=switches)


def publish(create=False):
    return check(RESULT, compute(), create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(publish(cli.parse_args().create))
