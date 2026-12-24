"""Recompute the numerical news score from anonymised paired rows. No text or original URL."""
from collections import Counter
import re

import numpy as np

from accuracy_study.design import counts
from direct_study.common import F, T, U, require
from direct_study.learner import decide
from direct_study.metrics import compare, risk_only
from evidence_study.readout import ARMS, CHOICES, FLAGS, SETS, choose, verdicts

EXPECTED = {'comparison':28,'interval':30,'statistical':73,'temporal':69}
EXTRA = {'comparison':4,'interval':42,'statistical':129,'temporal':125}


def pair(v,ref,method,source='publisher'):
    y = [r['truth'] for r in v]
    d,p = [[r['results'][name] for r in v] for name in (ref,method)]
    data = compare(y,d,p,[r[source] for r in v],only_false=(ref=='D' and method=='P'))
    info = data['pair']
    for k in ('strict','missed'):
        delta = info['risk_changes'][k]
        delta['upper_row_resampling'] = info['delta_ci95_per_row'][k][1]
        delta['upper_publisher_resampling'] = info['delta_ci95'][k][1]
        gate = delta['pointwise_guarantee'] or (
            delta['nonincrease_supported'] and delta['upper_row_resampling']<=0)
        data['checks'][k+'_uncertainty'] = gate
    if T in y:
        data['checks']['lower_row_positive'] = info['delta_ci95_per_row']['accuracy'][0]>0
    data['all_numerical'] = all(data['checks'].values())
    return data


def totals(v):
    out = {}
    y = [r['truth'] for r in v]
    for arm in ARMS:
        p = [r['results'][arm] for r in v]
        if set(y)=={T,F}:
            out[arm] = counts(y,p)
        elif T not in y:
            out[arm] = risk_only(p)
        else:
            out[arm] = dict(n=len(y),supported=len(y),true_correct=p.count(T),fp=p.count(F))
    return out


def changes(v,ref,name):
    score = Counter((r['truth'],r['results'][ref],r['results'][name]) for r in v)
    return [dict(truth=y,before=a,after=b,n=count) for (y,a,b),count in sorted(score.items(),key=str)]


def screen(rows,info):
    main = [r for r in rows if r['panel']=='main']
    extra = [r for r in rows if r['panel']=='extra']
    require(len(rows)==len({r['case'] for r in rows})==700 and len(main)==400 and len(extra)==300,
            'News panel mismatch')
    require(Counter((r['group'],r['truth']) for r in main)==
            {(g,y):n for g,n in EXPECTED.items() for y in (T,F)}
            and Counter((r['group'],r['truth']) for r in extra)=={(g,F):n for g,n in EXTRA.items()},
            'News allocation changed')
    require(all(set(r)=={'case','truth','results','margins','flags','panel','group','publisher','deferred_nli_pairs'}
                and re.fullmatch('[0-9a-f]{18}',r['case']) and re.fullmatch('[0-9a-f]{16}',r['publisher'])
                and set(r['margins'])=={'C',*SETS} and set(r['results'])==set(ARMS)
                and set(r['flags'])<=set(FLAGS) and len(set(r['flags']))==len(r['flags'])
                and all(v in (T,F,U,None) for v in r['results'].values())
                and type(r['deferred_nli_pairs']) is int and r['deferred_nli_pairs']>=0 for r in rows),
            'Unexpected field')
    d = [r['results']['D'] for r in rows]
    c = decide([r['margins']['C'] for r in rows],d,'fallback',-.05,.2)
    base = [dict(baseline=a,experimental=b,score=r['margins']['C']) for r,a,b in zip(rows,d,c)]
    z = {k:np.array([r['margins'][k] for r in rows]) for k in SETS}
    replay = verdicts(base,z,info['cuts'])
    require(all(replay[k]==[r['results'][k] for r in rows] for k in ARMS),'Decision replay failed')
    choice,passed = choose(info['dev'])
    require(info['selection']==choice and info['development_eligible']==passed,'Different development choice')
    return main,extra


def report(rows,info):
    main,extra = screen(rows,info)
    name = info['selection']
    sections = {}
    for label,sample in [('main',main),('extra',extra)]:
        sections[label] = dict(
            n=len(sample),sources=len({r['publisher'] for r in sample}),
            counts=totals(sample),by_type={k:totals([r for r in sample if r['group']==k]) for k in EXPECTED},
            by_flag={k:totals([r for r in sample if k in r['flags']]) for k in FLAGS},
            n_deferred=sum(r['deferred_nli_pairs']>0 for r in sample),
            pair={'D_to_primary':pair(sample,'D',name), 'C_to_primary':pair(sample,'C',name),
                  'D_to_C':pair(sample,'D','C'),'M_to_L':pair(sample,'M','L'),
                  'L_to_A':pair(sample,'L','A'),'D_to_P':pair(sample,'D','P')},
            decisions={'D_to_primary':changes(sample,'D',name),'C_to_primary':changes(sample,'C',name),
                       'L_to_A':changes(sample,'L','A')})
    passed = all(item['pair']['D_to_primary']['all_numerical'] for item in sections.values())
    return dict(primary=name,sections=sections,main_and_extra_pass=passed,
                dev_eligible=info['development_eligible'],human_checks_complete=False,promoted=False)
