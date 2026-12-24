"""FP16/eager matched replay and within-example interventions on the old final payload."""
from collections import Counter
from itertools import combinations
from math import comb

from mechanism_study.cohort import REPORT
from mechanism_study.history import DEFAULT, immutable, table
from mechanism_study.score import SUP,REF,NEI,FAIL,cnt,manifest,metrics,pair,old_rows,matrix
from next_eval.common import require

RESTORED = ('shell','extract','checks','full','length')
PROBES = ('masked','force_TRUE','force_FALSE','force_UNKNOWN')


def decompose(rows):
    """Additive accounting on benchmark correctness. Interaction is reported separately."""
    n=len(rows)
    count={a:sum(r[a]==r['gold'] for r in rows) for a in ('direct',*RESTORED)}
    d,s,x,c,f=[count[k] for k in ('direct','shell','extract','checks','full')]
    delta_shell=s-d
    delta_x=((x-s)+(f-c))/2
    delta_c=((c-s)+(f-x))/2
    require(delta_shell+delta_x+delta_c==f-d,'Factorial identity differs')
    return dict(n=n,correct=count,net=f-d,added_empty_block=delta_shell,extraction_average=delta_x,
        tentative_labels_average=delta_c,interaction=f-c-x+s,extraction_without_labels=x-s,
        extraction_given_labels=f-c,labels_without_extraction=c-s,labels_given_extraction=f-x,
        placebo_vs_direct=count['length']-d,full_vs_placebo=f-count['length'])


def movements(rows):
    result={}
    for key in ('shell','extract','checks','length','masked'):
        sub=[r for r in rows if r.get(key)]
        result[key]=dict(direct_to_arm=pair(sub,'direct',key),full_to_arm=pair(sub,'full',key),
                         full_to_arm_transitions=matrix(sub,'full',key))
    return result


def within_regressions(rows):
    lost=[r for r in rows if r['direct']==r['gold'] and r['full']!=r['gold']]
    gained=[r for r in rows if r['direct']!=r['gold'] and r['full']==r['gold']]
    recovery_keys=('shell','extract','checks','masked','length')
    recoveries={k:sum(r[k]==r['gold'] for r in lost if r.get(k)) for k in recovery_keys}
    lost_gains={k:sum(r[k]!=r['gold'] for r in gained if r.get(k)) for k in recovery_keys}
    kept=[r for r in lost if r['checks_n']]
    harms_both=[r for r in rows if r['direct']!=r['gold'] and r['full']!=r['gold']]
    both_right=[r for r in rows if r['direct']==r['gold'] and r['full']==r['gold']]
    pattern=lambda r:('restored' if r['extract']==r['gold'] else 'still_wrong')+'_no_checks__'+(
        'restored' if r['checks']==r['gold'] else 'still_wrong')+'_no_extraction'
    return dict(regressions=len(lost),repairs=len(gained),had_checks=len(kept),
        repairs_had_checks=sum(bool(r['checks_n']) for r in gained),
        regression_recovered=recoveries,prior_repairs_lost=lost_gains,
        neither_correct_recovered={k:sum(r.get(k)==r['gold'] for r in harms_both) for k in recovery_keys},
        both_correct_harmed={k:sum(r[k]!=r['gold'] for r in both_right if r.get(k)) for k in recovery_keys},
        recovery_pattern_with_checks=dict(Counter(pattern(r) for r in kept)),
        recovery_by_full={k:dict(n=len(sub),without_checks=sum(r['extract']==r['gold'] for r in sub),
            without_extraction=sum(r['checks']==r['gold'] for r in sub),labels_blanked=sum(r['masked']==r['gold'] for r in sub))
            for k in (SUP,REF,NEI) if (sub:=[r for r in kept if r['full']==k])},
        check_groups=cnt(lost,'check_group'),qualities=cnt(lost,'quality'),
        identity=sum(r['identical'] for r in lost))


def stress(rows):
    selected=[r for r in rows if r['checks_n']]
    variants=('force_TRUE','force_FALSE','force_UNKNOWN')
    changed=[r for r in selected if len({r[k] for k in variants})>1]
    tracks=[r for r in selected if all(r[k]==lab for k,lab in zip(variants,(SUP,REF,NEI)))]
    return dict(n=len(selected),any_switch=len(changed),tracks_all_three=len(tracks),
        true_false_switch=sum(r[variants[0]]!=r[variants[1]] for r in selected),
        true_false_tracks_both=sum(r['force_TRUE']==SUP and r['force_FALSE']==REF for r in selected),
        outputs={k:cnt(selected,k) for k in variants},
        transitions={x+'_to_'+y:matrix(selected,x,y) for x,y in combinations(variants,2)},
        masked_impact=pair(selected,'full','masked'),
        substituted_labels_correctness_not_a_model_score=True)


def run(d=DEFAULT):
    cases,calls=manifest(d,'fp16')
    src=old_rows(d)
    data=[]
    for r in src:
        sid=r['id']
        c=cases[sid]
        v=c['verdicts']
        require(set(v)=={'direct',*RESTORED,*(PROBES if r['checks'] else ())}, 'Missing intervention')
        row=dict(id=sid,key=r['diagnostic'],quality_ref=r['quality_ref'],gold=r['gold'],qa=r['qa'],
                 old_D=r['direct'],old_F=r['full'],matches_D=c['matches']['direct'], matches_F=c['matches']['full'],
                 identical=r['identical'],quality=r['quality'],tags=r['tags'],checks_n=r['checks'],
                 check_group=r['check_group'],first_labels=r['first_labels'],
                 **{k:(v[k] or FAIL) if k in v else '' for k in ('direct',*RESTORED,*PROBES)})
        row['outcome']=('regression' if row['full']!=row['gold'] else 'both_right') if row['direct']==row['gold'] else (
            'repair' if row['full']==row['gold'] else 'both_wrong')
        row['without_checks_restores']=row['outcome']=='regression' and row['extract']==row['gold']
        row['without_extraction_restores']=row['outcome']=='regression' and row['checks']==row['gold']
        row['masked_restores']=row['outcome']=='regression' and row['masked']==row['gold']
        row['stress_switch']=len({row[k] for k in PROBES[1:]})>1 if row['checks_n'] else ''
        data.append(row)
    matched=[r for r in data if r['matches_D'] and r['matches_F']]
    require(len(data)==200 and len(calls)==1824,'Wrong full-replay size')
    by_hash={}
    for c in calls:
        by_hash.setdefault(c['input_sha256'],set()).add(c['output_sha256'])
    table(REPORT/'interventions_200.csv',data)
    from mechanism_study.score import cost
    out=dict(n=len(data),matched=len(matched),matches_D=sum(r['matches_D'] for r in data),
        matches_F=sum(r['matches_F'] for r in data),duplicated_prompt_drift=sum(len(v)>1 for v in by_hash.values()),
        arms={k:metrics([r for r in data if r[k]],k) for k in ('direct',*RESTORED,'masked')},
        replay_effect=decompose(data),matched_effect=decompose(matched),
        matched_by_gold={g:decompose([r for r in matched if r['gold']==g]) for g in (SUP,REF)},
        transitions=movements(matched),stress=stress(matched),loss_recovery=within_regressions(matched),
        by_check_group={},by_quality={},by_identity={},by_outcome={},cost=cost(calls))
    for key,attr in [('by_check_group','check_group'),('by_quality','quality'),('by_identity','identical'),('by_outcome','outcome')]:
        for value in sorted({r[attr] for r in matched}):
            subset=[r for r in matched if r[attr]==value]
            out[key][str(value)]=dict(n=len(subset),factorial=decompose(subset),recovery=within_regressions(subset),
                stress=stress(subset),moves=movements(subset))
    immutable(REPORT/'interventions_scored.json',out)
    return out


if __name__=='__main__':
    res=run()
    print({k:res[k] for k in ('matched','matches_D','matches_F','matched_effect','stress','loss_recovery')})
