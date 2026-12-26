"""Rebuild abstention results using disjoint ID sets and direct rescoring of all votes."""
from .crosscheck import check, read

CATEGORIES='AENTDVPC'


def options(first,news,calc):
    check(len(first)==len(news)==720,'wrong sample size')
    seq={r['id']:r for r in first}
    details={r['id']:r for r in news}
    all_ids=set(range(1,721))
    check(seq.keys()==all_ids==details.keys(),'no omissions or duplicates')
    S={i for i,r in seq.items() if r['truth']=='S'}
    N={i for i,r in seq.items() if r['part']=='balanced' and r['truth']=='R'}
    E={i for i,r in seq.items() if r['part']=='risk'}
    U={i for i,r in seq.items() if r['truth']=='U'}
    check(len(N)==len(E)==len(S)==200 and len(U)==120 and S|N|E|U==all_ids,'partitions')
    def classify(v,m,y):
        return {i for i,t in details.items() if t['pred'][v][m]==y}
    R=classify('aligned','X','R')
    T=classify('aligned','X','S')
    kept=classify('aligned','X','U')
    check(T|R|kept==all_ids,'prediction outside labels')
    positive=classify('aligned','D','S')
    switch=all_ids-classify('add','X','R')
    selected={'original':set(),'positive':positive,'switch':switch,'agree':positive&switch,
         'unsure':{i for i in seq if seq[i]['verdict']=='U'},
         'no_R':{i for i in seq if seq[i]['verdict']!='R'},
         'time':{i for i in seq if seq[i]['assume']!='R'},
         'check':{i for i in details if details[i]['flags']['screened']}}
    check(set(selected)==calc['results'].keys()==calc['withheld'].keys(),'signals')
    def dropped(z):
        return dict(safe=len(S&z),main=len(N&z),extra=len(E&z),kept=len(U&z))
    for k,ids in selected.items():
        left=R-ids
        now=kept|(ids&R)
        ans=dict(correct=len((T&S)|(left&N)),strict=len(N&T),missed=len(N-left),fp=len(S&left),
                 extra_strict=len(E&T),extra_missed=len(E-left),unknown_kept=len(now&U))
        check(ans==calc['results'][k] and dropped(R&ids)==calc['withheld'][k],'output mismatch')
    ds=[classify(s,'D','R') for s in ['literal','aligned']]
    best_fp=min(50,*(len(S&d) for d in ds))
    target=max(321,*(20+len(S&classify(s,'D','S'))+len(N&d)
                 for s,d in zip(['literal','aligned'],ds,strict=True)))
    need=max(0,len(S&R)-best_fp)
    margin=len(T&S)+len(R&N)-target
    slack=min(30,*(len(N-d) for d in ds))-len(N-R)
    spare=min(30,*(len(E-d) for d in ds))-len(E-R)
    check(calc['budget']==dict(required=need,correct_room=margin,risk_room=slack,
                  main=min(margin,slack),extra=spare),'margins')
    tags={k:{i for i in R if seq[i]['category']==k} for k in CATEGORIES}
    check({k:dropped(t) for k,t in tags.items()}==calc['reasons'],'withheld category')
    check(set.union(*tags.values())==R&selected['unsure'],'category overlap')
    for mask in range(256):
        lost=set().union(*(tags[k] for j,k in enumerate(CATEGORIES) if mask&(1<<j)))
        remaining=R-lost
        yield (len(S&remaining)<=best_fp,len(N-remaining)<=len(N-R)+slack and
               len(T&S)+len(N&remaining)>=target,len(E-remaining)<=len(E-R)+spare,len(N&lost),len(E&lost))


def aggregate(maps):
    candidates=[]
    good=zero=0
    for combo in zip(*maps,strict=True):
        if not all(t[0] for t in combo):
            continue
        n=sum(t[3] for t in combo)
        e=sum(t[4] for t in combo)
        fits=all(t[2] for t in combo)
        good+=int(fits and all(t[1] for t in combo))
        zero+=int(n==e==0)
        candidates.append((n,e,fits))
    values=dict(main=min((r[0] for r in candidates),default=None),
        extra=min((r[1] for r in candidates),default=None),
        with_extra=min((r[0] for r in candidates if r[2]),default=None))
    return dict(total=256,eligible=len(candidates),feasible=good,unchanged=zero,minimum=values)


def main():
    a,b=read('grounds'),read('pause')
    check(set(b['groups'])==set(a)=={'recent','earlier'},'time groups')
    mappings={n:list(options(a[n],read(n),b['groups'][n])) for n in a}
    results={n:aggregate([v]) for n,v in mappings.items()}
    results['both']=aggregate(list(mappings.values()))
    check(results==b['limits'],'feasible subsets')
    print('All deferral costs and category subsets verified',sum(map(len,mappings.values())))


if __name__=='__main__':
    main()
