"""Information in hard verdicts. Optimistic limits on this sample, no selector exported."""
from collections import Counter,defaultdict

from .core import require


def variants(row):
    def ordered(name):
        return ''.join(v for k,v in sorted(row[name].items()))
    whole=ordered('main')
    archive=whole+ordered('transfer')
    return dict(controls=row['main']['D']+row['main']['C'],same_two=whole,
                including_archive=archive,any_search_view=archive+''.join(
                ordered(a) for a in ('lead','diverse','target')))


def frontier(classes,fp_limit,miss_limit,select=True):
    """Map exact true-as-false counts to maximum possible false-case detections.

    Identical verdict tuples get the same decision. A group assigned R spends s
    false alarms to recover r errors. Other assignments add zero to both counts.
    U and X stay in the denominators. Each group is considered once.
    """
    require(classes and fp_limit>=0 and miss_limit>=0,'Invalid constraints')
    optimum={0:0}
    upper=0
    total_s=total_r=0
    for key,obs in classes.items():
        require(key and set(key)<=set('SRUX') and obs and set(obs)<=set('SR') and
                all(isinstance(n,int) and n>0 for n in obs.values()),'Invalid outcomes')
        s,r=obs.get('S',0),obs.get('R',0)
        total_s+=s
        total_r+=r
        allowed=set(key) if select else {'S','R','U'}
        upper+=max(obs.get(y,0) for y in allowed)
        advanced=dict(optimum) if allowed-{'R'} else {}
        if 'R' in allowed:
            for spend,gain in optimum.items():
                advanced[spend+s]=max(advanced.get(spend+s,0),gain+r)
        optimum=advanced
    require(total_r>=miss_limit and total_s>=fp_limit,'Bad denominator')
    by_limit=[]
    best=None
    for cost in range(total_s+1):
        if cost in optimum:
            best=max(best or 0,optimum[cost])
        by_limit.append(best)
    affordable=[gain for spend,gain in optimum.items() if spend<=fp_limit]
    budget=[spend for spend,gain in optimum.items() if gain>=total_r-miss_limit]
    return dict(max_correct=upper,fp_limit=fp_limit,miss_limit=miss_limit,detections_by_fp=by_limit,
                max_detected=max(affordable) if affordable else None,
                min_missed=total_r-max(affordable) if affordable else None,
                min_fp_for_miss_limit=min(budget) if budget else None)


def summarize(groups,fp_limit,miss_limit):
    mixed=[z for z in groups.values() if len(z)>1]
    has_r=Counter()
    conflict=Counter()
    for pattern,c in groups.items():
        if 'R' in pattern:
            has_r.update(c)
            if 'S' in pattern:
                conflict.update(c)
    return dict(patterns=len(groups),mixed_patterns=len(mixed),mixed_cases=sum(sum(c.values()) for c in mixed),
                singletons=sum(sum(v.values())==1 for v in groups.values()),
                any_refute={y:has_r[y] for y in 'SR'},both_directions={y:conflict[y] for y in 'SR'},
                selection_only=frontier(groups,fp_limit,miss_limit),
                unrestricted_label=frontier(groups,fp_limit,miss_limit,False))


def report(news):
    main=[x for x in news if x['panel']=='balanced']
    require(Counter(r['truth']for r in main)=={'S':200,'R':200},'Wrong panel')
    fp=min(50,sum(r['truth']=='S' and r['main']['D']=='R' for r in main))
    missed=min(30,sum(r['truth']=='R' and r['main']['D']!='R' for r in main))
    data={}
    for name,n in [('controls',2),('same_two',12),('including_archive',15),('any_search_view',51)]:
        groups=defaultdict(Counter)
        for r in main:
            pattern=variants(r)[name]
            require(len(pattern)==n,'Wrong number of hard decisions')
            groups[pattern][r['truth']]+=1
        data[name]=summarize(groups,fp,missed)
    return data
