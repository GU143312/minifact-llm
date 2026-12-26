"""Post-selection explanation on prior development items only. No extra holdout verdicts."""
from collections import Counter
from direct_study.common import T,F,U,put,read,require,sha
from direct_study.learner import decide as prior_decide
from transfer_study.base import REPORT
from transfer_study.rules import PLANS,decide,table,two_questions


def runtime_rows():
    from direct_study.contest import align
    from transfer_study.develop import DEV,winner
    from transfer_study.signals import development
    model = winner()
    require(model['winner']=='old/raise' and model['decision']==dict(rule='raise',lo=-.1,hi=.05),
            'Specific to this locked decision rule')
    prior = read(DEV/'predictions.json')
    q = development('dev')
    d,p,x = q.answers()
    selected,z = q.challenger(model)
    require(q.ids==prior['ids'] and selected==prior['predictions'][model['winner']] and
            z.tolist()==prior['scores']['old'],'Reconstructed S does not match')
    domains,y = align('dev',q.ids)
    entries = [dict(panel=name,truth=y[i],D=d[i],P=p[i],X=x[i],
                    **{k:prior['scores'][k][i] for k in PLANS}) for i,name in enumerate(domains)]
    return sorted(entries,key=lambda row:(row['panel'],row['old']))


def summary(rows,stats,selected_digest):
    require(len(rows)==376 and all(set(r)=={'panel','truth','D','P','X',*PLANS} and
            r['truth'] in (T,F) and all(type(r[g]) is float for g in PLANS)
            for r in rows),'Wrong development fields or length')
    def column(name):
        return [r[name] for r in rows]
    domains,y,d,p,x,z = map(column,['panel','truth','D','P','X','old'])
    c = prior_decide(z,d,'fallback',-.05,.2)
    predictions = dict(D=d,C=c,two_questions=two_questions(p,x))
    for key,plan in stats['plans'].items():
        predictions[key] = decide(column(plan['group']),d,p,x,**plan['decision'])
    require({k:table(domains,y,v) for k,v in predictions.items()}==stats['results'],
            'Could not recover all development counts')
    name = stats['winner']
    require(name=='old/raise' and stats['plans'][name]['decision']==dict(rule='raise',lo=-.1,hi=.05),
            'Unexpected ablation specification')
    selected = predictions[name]
    no_penalty = decide(z,d,[T]*len(p),[F]*len(x),**stats['plans'][name]['decision'])
    results = {}
    for domain in ('av','liar'):
        a = Counter()
        b = Counter()
        for i,source in enumerate(domains):
            if domain!=source:
                continue
            a[p[i]+'/'+x[i]] += 1
            original = c[i]
            v = selected[i]
            b['different_vs_C'] += int(v!=original)
            b['corrected_vs_C'] += int(v!=original and v==y[i])
            b['lost_vs_C'] += int(v!=original and original==y[i])
            b['new_strict_vs_C'] += int(v==T and original!=T and y[i]==F)
            b['rescued_strict_vs_C'] += int(v!=T and original==T and y[i]==F)
            if no_penalty[i]!=v:
                require(no_penalty[i]==T and v in (U,F),'Ablation should only change approval')
                b['penalty_flips'] += 1
                b['penalty_removes_true_positive'] += int(y[i]==T)
                b['penalty_prevents_false_as_true'] += int(y[i]==F)
                b['penalty_to_unknown'] += int(v==U)
                b['penalty_to_false'] += int(v==F)
        results[domain] = dict(direction_answers=a,counts=b)
    return dict(development_only=True,post_selection=True,selected=selected_digest,
                scores_without_penalty=table(domains,y,no_penalty),breakdown=results)


def replay(folder=REPORT):
    return summary(read(folder/'development_scores.json'),read(folder/'development.json'),
                   sha(folder/'development.json'))


if __name__=='__main__':
    from transfer_study.release import compact,write_once
    write_once(REPORT/'development_scores.json',compact(runtime_rows()))
    record = replay()
    print(put(REPORT/'development_ablation.json',record))
    for name,stats in record['breakdown'].items():
        print(name,stats)
