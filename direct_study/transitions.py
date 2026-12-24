"""Audit transitions of the single frozen candidate. Never scores a hypothetical policy."""
from collections import Counter
import csv
import math

from direct_study.common import F, REPORT, T, U, put, read, require, sha


def detail(rows, expected, rule):
    t = Counter()
    for r in rows:
        y, d, v = r['truth'], r['D'], r['candidate']
        require(y in (T,F) and d in (T,F,U,'INVALID') and v in (T,F,U,'INVALID'), 'Unknown label')
        z = float(r['linear_score'])
        require(math.isfinite(z), 'Invalid score')
        route = 'low' if z<=rule['lower'] else 'high' if z>rule['upper'] else 'fallback'
        require(v == dict(low=F,high=T,fallback=d)[route], 'Decision rule mismatch')
        t['route_'+route] += 1
        t['win_from_deferral'] += int(v==y and d in (U,'INVALID'))
        t['win_from_error'] += int(v==y and d in (T,F) and d!=y)
        t['loss_to_deferral'] += int(d==y and v in (U,'INVALID'))
        t['loss_to_error'] += int(d==y and v in (T,F) and v!=y)
        t['strict_from_deferral'] += int(y==F and d in (U,'INVALID') and v==T)
        t['strict_from_caught'] += int(y==F and d==F and v==T)
        t['strict_persists'] += int(y==F and d==v==T)
        t['strict_repaired'] += int(y==F and d==T and v==F)
        t['strict_now_deferred'] += int(y==F and d==T and v in (U,'INVALID'))
        t['positive_fixed'] += int(y==T and v==T and d!=T)
        t['negative_fixed'] += int(y==F and v==F and d!=F)
        t['D_deferred'] += int(d in (U,'INVALID'))
        t['deferred_still'] += int(d in (U,'INVALID') and v in (U,'INVALID'))
        t['deferred_wrong'] += int(d in (U,'INVALID') and v in (T,F) and v!=y)
    pair = expected['pair']
    strict = pair['risk_changes']['strict']
    require(len(rows)==expected['D']['n']==expected['candidate']['n'] and
            t['strict_persists']+t['strict_repaired']+t['strict_now_deferred']==expected['D']['strict'] and
            t['strict_from_deferral']+t['strict_from_caught']==strict['new'] and
            t['strict_persists']+strict['new']==expected['candidate']['strict'] and
            t['strict_repaired']+t['strict_now_deferred']==strict['removed'] and
            t['D_deferred']==t['win_from_deferral']+t['deferred_still']+t['deferred_wrong'],
            'Inconsistent risk transitions')
    if 'wins' in pair:
        require(t['win_from_deferral']+t['win_from_error']==pair['wins']==
                t['positive_fixed']+t['negative_fixed'] and
                t['loss_to_deferral']+t['loss_to_error']==pair['losses'], 'Inconsistent paired transitions')
    return dict(t)


def audit(folder=REPORT):
    path = folder/'pairs.csv'
    rule = read(folder/'selection.json')['plan']['decision']
    require(rule['policy']=='fallback', 'Only the committed fallback policy is supported')
    scores = read(folder/'results.json')['panels']
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    require(set(scores)=={r['panel'] for r in rows} and len({r['case'] for r in rows})==len(rows),
            'Panel coverage or duplicate case')
    return dict(pairs_sha256=sha(path), analysis='post_score_descriptive', panels={
        name: detail([r for r in rows if r['panel']==name], metrics, rule)
        for name,metrics in scores.items()})


if __name__ == '__main__':
    report = audit()
    print(put(REPORT/'transitions.json',report))
    for group,d in report['panels'].items():
        print(group,d['win_from_deferral'],d['win_from_error'],d['strict_from_caught'],d['strict_from_deferral'])
