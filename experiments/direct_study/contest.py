"""Choose solely on open development panels. A sealed choice cannot be replaced."""
from collections import Counter

from accuracy_study.design import counts
from direct_study.boundary import COHORT, OPEN, stamp
from direct_study.common import BASE, DATA, F, ROOT, T, U, object_sha, read, require, sha
from direct_study.features import Bank
from direct_study.learner import POLICIES, calibrate, decide, out_of_fold, predict

FIRST = ('D', 'Q7', 'Q4', 'R4', 'NLI')
LARGER = (*FIRST, 'Q9', 'R9')
RISK = ('strict', 'missed', 'fp')


def recipes(signals):
    names = [s for s in signals if s not in ('D','NLI')]
    groups = [(s,) for s in signals]
    groups += [('Q4','R4'), ('D','Q7','Q4'), ('D','Q7','Q4','R4'), ('Q4','R4','NLI'), FIRST]
    if 'Q9' in signals:
        groups += [('Q9','R9'), ('Q9','R9','NLI'), ('Q4','R4','Q9','R9'),
                   ('D','Q7','Q4','Q9'), LARGER[:-2]+('Q9',), LARGER]
    items = {}
    for group in groups:
        require(set(group) <= set(signals), 'Incomplete feature recipe')
        hidden = [s for s in group if s in names]
        for h in ([[], hidden] if hidden else [[]]):
            name = '+'.join(group) + ('_state' if h else '_score')
            items[name] = dict(signals=list(group), hidden=h)
    return items


def align(stage, ids):
    require(stage in OPEN, 'Only the two development answer sets are accessible here')
    file = DATA / (stage+'.answers.json')
    require(sha(file) == read(DATA/'manifest.json')['stages'][stage]['answers'], 'Key bytes changed')
    key = read(file)
    by = {x['id']:x for x in key}
    require(len(key) == len(by) == len(ids) and set(ids) == set(by), 'Incomplete answer join')
    return [by[x]['panel'] for x in ids], [by[x]['verdict'] for x in ids]


def relative(a, d):
    return a['correct'] > d['correct'] and all(a[k] <= d[k] for k in RISK)


def target(a, d):
    return (relative(a,d) and a['correct']*5 > a['n']*4
            and 20*(a['correct']-d['correct']) >= a['n']
            and 10*a['strict'] <= a['refuted'] and 20*a['missed'] <= 3*a['refuted']
            and 4*a['fp'] <= a['supported'])


def eligible(group, reference):
    return all(relative(group[k],reference[k]) for k in ('av','liar'))


def pick(table):
    d = table['D']
    candidates = [k for k,v in table.items() if k != 'D' and eligible(v,d)]

    def priority(name):
        group = table[name]
        acc = [a['correct']/a['n'] for a in group.values()]
        return (-sum(target(group[k],d[k]) for k in ('av','liar')), -min(acc), -sum(acc),
                sum(v['strict']/v['refuted'] for v in group.values()),
                sum(v['seconds'] for v in group.values()), name)
    return min(candidates,key=priority) if candidates else None


def calls(plan):
    if 'direct' in plan:
        return ['D' if plan['direct'] == 'D1' else plan['direct']]
    x = list(plan['recipe']['signals'])
    if plan['decision']['policy'] != 'abstain' and 'D' not in x:
        x.append('D')
    return x


def infer(bank, plan, model=None, margins=None):
    if 'direct' in plan:
        return bank.verdicts(plan['direct'])
    if margins is None:
        margins = predict(bank.blocks(plan['recipe']),model)
    rule = plan['decision']
    return decide(margins, bank.verdicts('D'), rule['policy'], rule['lower'], rule['upper'])


def learn(bank, candidates, panels, truth):
    baseline = bank.verdicts('D')
    registry, models = {name:dict(direct=name) for name in (*bank.signals,'D1')}, {}
    for name, recipe in candidates.items():
        oof, folds, model = out_of_fold(bank.blocks(recipe), bank.ids, panels, truth)
        models[name] = model
        for policy in POLICIES:
            cut = calibrate(oof,baseline,panels,truth,policy)
            registry[name+'/'+policy] = dict(recipe=recipe, estimator=name, decision=cut,
                                            oof_digest=object_sha(oof.tolist()))
    return dict(registry=registry, models=models, folds=folds.tolist())


def assess(bank, registry, verdicts, panels, truth):
    result = {}
    for panel in sorted(set(panels)):
        ids = [i for i,k in enumerate(panels) if k == panel]
        goal = [truth[i] for i in ids]
        for name, plan in registry.items():
            value = [verdicts[name][i] for i in ids]
            result.setdefault(name,{})[panel] = {**counts(goal,value), **bank.cost(calls(plan),ids)}
    return result


def registry_hashes():
    files = ['direct_study/'+k+'.py' for k in ('features','learner','contest','develop','boundary',
             'reader','readings','entailment','common','baseline','fetch','__init__')]
    files += ['docs/DIRECT_DEVELOPMENT.md', 'docs/DIRECT_COHORT.md', 'tests/test_direct_study.py',
              'direct_study/models.json']
    hashes = {k:sha(ROOT/k) for k in files}
    hashes.update(read(BASE/'baseline.json')['sources'])
    return hashes


def stage_group(family):
    if family == 'base':
        return FIRST
    require(family == 'larger', 'Unknown family')
    former = read(BASE/'development/base/comparison.json')
    w = former['winner']
    require(not w or not all(target(former['table'][w][s],former['table']['D'][s])
                             for s in ('av','liar')), 'Larger stage was not triggered')
    return LARGER


def protocol(family, create=False):
    signals = stage_group(family)
    d = BASE/'development'/family
    specs = dict(cohort=COHORT, family=family, signals=list(signals), recipes=recipes(signals),
                 sources=registry_hashes(), policies=list(POLICIES))
    return stamp(d/'protocol.json', specs, create)
