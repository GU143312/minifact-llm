"""Fit once, freeze all candidates and predictions, then unseal the development keys."""
import argparse
from collections import Counter
import os

for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key] = '1'

from direct_study.boundary import COHORT, stamp
from direct_study.common import BASE, ROOT, object_sha, put, read, require, sha
from direct_study.contest import (align, assess, calls, eligible, infer, learn, pick, protocol, recipes,
                                  registry_hashes, stage_group, target)
from direct_study.features import Bank
from direct_study.learner import predict


def develop(family):
    lock = protocol(family)
    signals = stage_group(family)
    directory = BASE/'development'/family
    hidden = [v for v in signals if v not in ('D','NLI')]
    fit = Bank('fit', signals, hidden)
    x,y = align('fit',fit.ids)
    print('audited fit',len(fit.ids),'cases and',len(signals),'readers',flush=True)
    solution = learn(fit, recipes(signals), x,y)
    fitted = put(directory/'fit.json',dict(protocol=lock, audits=fit.hashes, **solution))
    stamp(directory/'fit.lock.json',dict(sha256=fitted),True)
    print('locked',len(solution['registry']),'plans',flush=True)
    dev = Bank('dev',signals,hidden)
    predictions = {}
    scores = {k:predict(dev.blocks(recipe),solution['models'][k]) for k,recipe in recipes(signals).items()}
    for name,plan in solution['registry'].items():
        predictions[name] = infer(dev,plan,margins=scores.get(plan.get('estimator')))
    pred = put(directory/'dev.json',dict(fit_sha256=fitted, audits=dev.hashes, ids=dev.ids,
                                        predictions=predictions,
                                        scores={k:s.tolist() for k,s in scores.items()}))
    stamp(directory/'dev.lock.json',dict(sha256=pred),True)
    panels,truth = align('dev',dev.ids)
    table = assess(dev,solution['registry'],predictions,panels,truth)
    winner = pick(table)
    qualified = [name for name,v in table.items() if eligible(v,table['D'])]
    passed = bool(winner and all(target(table[winner][s],table['D'][s]) for s in ('av','liar')))
    out = dict(predictions_sha256=pred, table=table, qualified=qualified, winner=winner,
               point_targets=passed, larger_triggered=family=='base' and not passed)
    require(protocol(family) == lock, 'Model selection code changed during evaluation')
    stamp(directory/'comparison.json',out,True)
    print('qualified',len(qualified),'winner',winner,'point targets',passed,'larger',out['larger_triggered'])
    for name in dict.fromkeys(['D','D1',*signals,winner]):
        if not name:
            continue
        print(name, {k:[a[x] for x in ('n','correct','strict','missed','fp','abstain','invalid')]
                     for k,a in table[name].items()})
    return out


def freeze(family):
    comparison = develop(family)
    directory = BASE/'development'/family
    require(not comparison['larger_triggered'] and comparison['winner'], 'No final candidate yet')
    winner = comparison['winner']
    fit = read(directory/'fit.json')
    plan = fit['registry'][winner]
    required = list(dict.fromkeys(['D', *calls(plan)]))
    files = {}
    for stage in ('base',family):
        for p in sorted((BASE/'development'/stage).glob('*.json')):
            files[p.relative_to(BASE).as_posix()] = sha(p)
    for s in stage_group(family):
        p = BASE/('baseline.json' if s=='D' else s+'.json')
        files[p.name] = sha(p)
        for stage in ('fit','dev'):
            for k in ('sealed','session','records','audit'):
                key = f'{stage}/{s}/{k}.json'
                files[key] = sha(BASE/key)
    sources = registry_hashes()
    for p in ('direct_study/finalize.py','direct_study/metrics.py','docs/DIRECT_EVALUATION.md',
              'tests/test_direct_evaluation.py'):
        sources[p] = sha(ROOT/p)
    model = fit['models'].get(plan.get('estimator'))
    choice = dict(cohort=COHORT, mode='one_shot', family=family, winner=winner, plan=plan, model=model,
                  dependencies=files, required=required, sources=sources,
                  prediction_sha256=object_sha(read(directory/'dev.json')['predictions'][winner]))
    print('locked',winner,required,stamp(BASE/'choice.json',choice,True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('register','compare','freeze'))
    parser.add_argument('family',choices=('base','larger'))
    opt = parser.parse_args()
    if opt.mode == 'register':
        print(protocol(opt.family,True))
    elif opt.mode == 'compare':
        develop(opt.family)
    else:
        freeze(opt.family)
