"""Public CPU-only recomputation of screening, counts, changes, paired intervals and checks."""
from collections import Counter
import csv
import math
from datetime import datetime

from accuracy_study.statistics import change_flags
from direct_study.common import F, T, U, REPORT, read, require, sha
from direct_study.contest import pick, eligible, calls
from direct_study.metrics import compare, subgroup_summary


def dt(v):
    stamp = datetime.fromisoformat(v)
    require(stamp.tzinfo is not None, 'UTC offset missing')
    return stamp


def public_replay(folder=REPORT):
    selection = read(folder/'selection.json')
    result = read(folder/'results.json')
    cohorts = read(folder/'cohort.json')
    dev = read(folder/'development.json')
    runs = read(folder/'runs.json')
    winner = selection['method']
    require(pick(dev['metrics']) == dev['history'][-1]['winner'] == result['winner'] == winner
            and len(dev['metrics']) == dev['history'][-1]['count']
            and [k for k,v in dev['metrics'].items() if eligible(v,dev['metrics']['D'])] ==
            dev['history'][-1]['qualified'], 'Screening drift')
    require(result['promotion'] is False and result['semantic_review']=='pending',
            'Semantic sign-off cannot be assumed')
    require(sha(folder/'cohort.json')==runs['cohort'] and
            sha(folder/'results.json')==runs['comparison_sha256'] and
            runs['predictions_sha256']==result['predictions_lock'], 'Public manifest drift')
    require(selection['reads']==calls(selection['plan']) and
            set(selection['required_with_baseline'])==set(selection['reads'])|{'D'}, 'Reader substitution')
    for dev_stage in dev['history']:
        require(dt(dev_stage['registered']) <= dt(dev_stage['completed']) <= dt(selection['utc']),
                'Invalid development chronology')
    require(dt(selection['utc']) <= dt(runs['predictions_saved']) <= dt(runs['scored']),
            'Invalid scoring chronology')
    stages = runs['stages']
    require(set(stages)=={'fit','dev','bridge','independent'}, 'Wrong panels or reserve used')
    for k,v in stages.items():
        expected = cohorts['stages'][k]['n']
        for name,r in v.items():
            require(expected==r['n'] and r['controls']==3 and r['calls']>0 and r['seconds']>0
                    and dt(r['registered'])<=dt(r['sealed']), 'Missing or mistimed calls')
            if k in ('bridge','independent'):
                require(set(v)==set(selection['required_with_baseline']) and
                        dt(selection['utc'])<=dt(r['sealed'])<=dt(runs['predictions_saved']),
                        'Holdout drift')
                prior = stages['dev'][name]
                require(all(r[field]==prior[field] for field in
                            ('revision','precision','packages','registration_sha256')), 'Different reader')
            else:
                require(dt(r['sealed'])<=dt(selection['utc']), 'Selection predates fitting')
    with (folder/'pairs.csv').open(encoding='utf-8-sig') as f:
        pairs = list(csv.DictReader(f))
    expected = {**cohorts['stages']['bridge']['strata'],**cohorts['stages']['independent']['strata']}
    require(len(pairs)==len({r['case'] for r in pairs})==960 and
            set(r['panel'] for r in pairs)==set(expected)==set(result['panels']), 'Paired row count')
    for name,goal in expected.items():
        rows = [r for r in pairs if r['panel']==name]
        truth = [r['truth'] for r in rows]
        require(Counter(truth)==goal and set(truth)<={T,F}, 'Truth denominator')
        d,p = [[None if r[k]=='INVALID' else r[k] for r in rows] for k in ('D','candidate')]
        for r,y,old,new in zip(rows,truth,d,p):
            delta = [a-b for a,b in zip(change_flags(y,new),change_flags(y,old))]
            require(delta==[int(r[k+'_delta']) for k in ('correct','strict','missed','fp')],
                    'Inconsistent status change')
        ref = result['panels'][name]
        protected = selection['plan'].get('decision',{}).get('policy')=='only_false'
        actual = compare(truth,d,p,[int(r['cluster']) for r in rows],only_false=protected)
        require(all(ref[k]==v for k,v in actual.items()), 'Metric or interval drift for '+name)
        if name in ('liar','quantemp'):
            keys = [dict(stratum=r['stratum'],verdict=r['truth']) for r in rows]
            require(subgroup_summary(keys,d,p,'stratum')==ref['strata'],'Subgroup drift')
        require(sum(int(r['candidate_calls']) for r in rows)==ref['costs']['candidate']['calls'] and
                all(math.isclose(math.fsum(float(r[k+'_seconds']) for r in rows),
                                 ref['costs'][k]['seconds'],rel_tol=1e-12) for k in ('D','candidate')),
                'Incorrect model-call totals')
    return dict(method=winner, development=len(dev['metrics']), panels=len(expected), pairs=len(pairs))


if __name__=='__main__':
    print(public_replay())
