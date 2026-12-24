"""Counts by true label and risk event. Never count refusal as refutation."""
from collections import Counter

from accuracy_study.statistics import paired_bootstrap,change_flags
from direct_study.metrics import bound,negative_delta
from .core import T,F,U,require

LABELS={'S':T,'R':F,'U':U,'X':None}
LIMITS={'strict':10,'missed':15,'fp':25}
REPS=10000


def totals(goal,pred):
    require(len(goal)==len(pred)>0 and set(goal)<=set('SRU') and set(pred)<=set(LABELS),
            'Expected aligned references and decisions')
    table=Counter(a+b for a,b in zip(goal,pred,strict=True))
    n=len(goal)
    s,r,u=map(goal.count,'SRU')
    abstain,invalid=map(pred.count,'UX')
    return dict(n=n,s=s,r=r,u=u,correct=table['SS']+table['RR']+table['UU'],
        strict=table['RS'],missed=r-table['RR'],fp=table['SR'],
        abstain=abstain,invalid=invalid,decided=n-abstain-invalid,
        confusion={k:table[k] for k in (a+b for a in 'SRU' for b in 'SRUX')})


def caps(refs):
    require(refs and all((r['n'],r['s'],r['r'])==(refs[0]['n'],refs[0]['s'],refs[0]['r'])
                         and r['u']==0 for r in refs),'Incompatible reference counts')
    out={}
    for key,pct in LIMITS.items():
        n=refs[0]['s' if key=='fp' else 'r']
        if n:
            out[key]=min(n*pct//100,*(r[key] for r in refs))
    return out


def differences(goal,d,c):
    require(len(goal)==len(d)==len(c)>0 and set(goal)<=set('SR') and
            set(d)|set(c)<=set(LABELS),'Binary news pairs expected')
    new=Counter()
    removed=Counter()
    changed=Counter()
    for v,a,b in zip(goal,d,c,strict=True):
        before=change_flags(LABELS[v],LABELS[a])
        after=change_flags(LABELS[v],LABELS[b])
        for j,key in enumerate(('correct','strict','missed','fp')):
            new[key]+=int(after[j]>before[j])
            removed[key]+=int(after[j]<before[j])
        changed[v+a+b]+=1
    out={}
    for k in ('correct','strict','missed','fp'):
        n=len(goal) if k=='correct' else goal.count('S' if k=='fp' else 'R')
        if n:
            out[k]=dict(n=n,new=new[k],removed=removed[k],diff=new[k]-removed[k])
    out['transitions']=dict(sorted(changed.items()))
    return out


def compare(goal,d,c,groups,cluster=None):
    """Bootstrap the paired gain, retaining the original group size and class mix."""
    require(len(goal)==len(groups) and (cluster is None or len(cluster)==len(goal)),
            'Missing cluster key')
    out=differences(goal,d,c)
    for k in LIMITS:
        if k in out:
            cell=out[k]
            cell['upper']=bound(cell['new'],cell['removed'],cell['n'])
    y,a,b=[[LABELS[v] for v in col] for col in (goal,d,c)]
    require('R' in goal,'Need negative data')
    def boot(unit):
        if 'S' not in goal:
            return negative_delta(a,b,unit,REPS)
        return paired_bootstrap(y,a,b,unit,REPS)
    out['row']=boot(list(range(len(goal))))
    out['pair']=boot(groups)
    if cluster is not None:
        out['cluster']=boot(cluster)
        out['clusters']=len(set(cluster))
    return out


def gate(goal,d,c,groups,cluster):
    stats=totals(goal,c)
    ref=totals(goal,d)
    require(len(goal) in (200,400) and stats['r']==200 and stats['u']==0 and
            stats['s']==len(goal)-200,'Wrong acceptance panel')
    limits=caps([ref])
    effect=compare(goal,d,c,groups,cluster)
    checks={k:stats[k]<=v for k,v in limits.items()}
    for k in ['strict','missed']:
        checks[k+'_bound']=effect[k]['upper']<=0
    if stats['s']:
        checks.update(accuracy=100*stats['correct']>80*stats['n'],
            gain=100*effect['correct']['diff']>=5*stats['n'],
            row=effect['row']['accuracy'][0]>0,pair=effect['pair']['accuracy'][0]>0)
    return dict(baseline=ref,actual=stats,limits=limits,changes=effect,checks=checks,
                passed_numerical=all(checks.values()))


def shortfall(stats,refs):
    """Optimistic corrections needed if any single wrong verdict could be fixed freely."""
    ceilings=caps(refs)
    needed={k:max(0,stats[k]-c) for k,c in ceilings.items()}
    # The R->S set is a subset of the missed set. FP refers to a disjoint label.
    risk=max(needed['strict'],needed['missed'])+needed.get('fp',0)
    output=dict(ceilings=ceilings,over=needed,minimum=risk)
    if stats['s']:
        target=max(stats['n']*80//100+1,
                   max(r['correct'] for r in refs)+(5*stats['n']+99)//100)
        gap=max(0,target-stats['correct'])
        output.update(target=target,additional_correct=gap,minimum=max(gap,risk))
    return output
