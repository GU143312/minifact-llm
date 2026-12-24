"""TSVer v2 adapted evaluation. Main analysis removes prior overlap. No model selection."""
from collections import Counter,defaultdict
import re

import numpy as np

from direct_study.common import F,T,U,require
from direct_study.metrics import compare
from evidence_study.annual_trial import RESULTS,counts,shifts,verify_arm
from evidence_study.series_data import MIXED

PRIMARY = 'direct_calc'


def components(rows):
    """Connected components, including transitive bridges through any shared indicator."""
    group = list(range(len(rows)))
    seen = {}
    def find(x):
        while group[x]!=x:
            group[x] = group[group[x]]
            x = group[x]
        return x
    for i,row in enumerate(rows):
        for g in row['groups']:
            if g in seen:
                group[find(i)] = find(seen[g])
            else:
                seen[g] = i
    return [find(i) for i in range(len(rows))]


def binary(rows,a,b):
    v = [r for r in rows if r['truth'] in (T,F)]
    groups = components(v)
    paired = compare([r['truth'] for r in v],[r['results'][a] for r in v],[r['results'][b] for r in v],
                     groups,only_false=(a=='D' and b=='refute_only'))
    change = paired['pair']
    for k in ('strict','missed'):
        r = change['risk_changes'][k]
        paired['checks'][k+'_uncertainty'] &= (
            r['pointwise_guarantee'] or change['delta_ci95_per_row'][k][1]<=0)
    paired['checks']['lower_row_positive'] = change['delta_ci95_per_row']['accuracy'][0]>0
    paired['all_numerical'] = all(paired['checks'].values())
    return paired


def tri_ci(v,a,b):
    """Three-way accuracy changes. Keep insufficient answers in this denominator."""
    result = shifts(v,a,b)
    for label,units in [('by_series',components(v)),('by_row',list(range(len(v))))]:
        group = defaultdict(lambda:[0,0])
        for r,key in zip(v,units):
            hit = lambda k:int(r['truth']==r['results'][k])
            group[key][0]+=hit(b)-hit(a)
            group[key][1]+=1
        obs = np.array(list(group.values()))
        n = len(obs)
        draws = np.random.default_rng(42).multinomial(n,np.full(n,1/n),size=10000) @ obs
        result[label] = dict(n_groups=n,ci95=np.quantile(draws[:,0]/draws[:,1],[.025,.975],
                                                          method='inverted_cdf').tolist())
    return result


def analysis(rows):
    v = [r for r in rows if r['truth']!=MIXED]
    binary_rows = [r for r in v if r['truth'] in (T,F)]
    solved = [r for r in v if r['results']['calc'] in (T,F)]
    bound = [r for r in v if r['results']['calc'] is not None]
    group = Counter(components(binary_rows))
    segments = {
        'solved':solved,'solved_explicit':[r for r in solved if r['route'].startswith('explicit')],
        'solved_approx_date':[r for r in solved if r['route'].startswith('recent_proxy')],
        'has_annual_input':[r for r in v if r['n_points']],
        'no_observations':[r for r in v if not r['n_points']],
        'at_least_one_absent_year':[r for r in v if r['absent_year']],
        'multiple_series':[r for r in v if r['series_count']>1],
        'unclear_or_multiple_locations':[r for r in v if r['region_count']!=1],
        'solver_returned_insufficient':[r for r in bound if r['results']['calc']==U],
        'not_parsed':[r for r in v if r['results']['calc'] is None]}
    contrasts = [('D',PRIMARY),('C',PRIMARY),('D','refute_only'),('D','D_math'),('C','C_math'),('D','C')]
    return dict(n=len(rows),reference=dict(Counter(r['truth'] for r in rows)),
                excluded_conflicting=len(rows)-len(v),n_tri=len(v),n_binary=len(binary_rows),
                n_routed=len(bound),n_computed=len(solved),n_bin_computed=sum(r['truth']!=U for r in solved),
                cluster_count=len(group),largest_cluster=max(group.values()),
                n_clipped=sum(r['clipped'] for r in rows),
                n_deferred=[sum(r['deferred_nli_pairs'][i]>0 for r in v) for i in (0,1)],
                reasons=dict(Counter(r['reason'] for r in v)),
                by_operation=dict(Counter(r['operation'] for r in bound)),
                outcomes={k:counts(v,k) for k in RESULTS},
                subsets={name:{k:counts(sample,k) for k in RESULTS} for name,sample in segments.items()},
                contrasts={a+'_to_'+b:dict(binary=binary(v,a,b),tri=tri_ci(v,a,b)) for a,b in contrasts})


def summary(records):
    require(len(records)==len({r['case'] for r in records})==280 and
            Counter(r['truth'] for r in records)=={T:86,F:147,U:33,MIXED:14},'TSVer version mismatch')
    for row in records:
        require(set(row)=={'case','truth','groups','selection','series_count','region_count','n_points',
                            'explicit_years','clipped','absent_year','no_region','results','reason','route',
                            'operation','deferred_nli_pairs'} and re.fullmatch('[a-f0-9]{18}',row['case']) and
                all(re.fullmatch('[a-f0-9]{16}',s) for s in row['groups']) and
                row['series_count']==len(set(row['groups']))>0 and
                row['selection'] in ('independent','similar_claim','same_article','same_claim')
                and re.fullmatch('[a-z_]+',row['reason']) and
                row['route'] in (None,'explicit','recent_proxy','explicit_average','recent_proxy_average') and
                (row['route'] is None)==(row['results']['calc'] is None),'Invalid metadata')
        verify_arm(row['results'])
    keep = [r for r in records if r['selection']=='independent']
    require(len(keep)==218,'Changed overlap decisions')
    return dict(source='adapted TSVer v2, provided series identities',primary=PRIMARY,
                allocation=dict(Counter(r['selection'] for r in records)),
                independent=analysis(keep),full=analysis(records),promoted=False)
