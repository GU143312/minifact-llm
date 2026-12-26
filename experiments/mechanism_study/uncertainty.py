"""Descriptive paired intervals on the original event-keyed sample only."""
import csv
import random
from collections import Counter

from mechanism_study.cohort import INPUT, REPORT
from mechanism_study.history import immutable
from next_eval.common import read, require

DRAWS=10000
NAMES=('net','empty_vs_direct','extraction_average','checks_average','interaction',
       'full_vs_length','full_vs_extract','full_vs_checks','support_difference','refute_difference')


def contrasts(d,s,x,c,f,p):
    return (f-d, s-d, ((x-s)+(f-c))/2, ((c-s)+(f-x))/2, f-c-x+s, f-p, f-x, f-c)


def intervals():
    info=read(INPUT.parent/'event_review.json')['items']
    events={x['id']:x['event_key'] for x in info if x['decision']=='include'}
    require(len(events)==len(set(events.values()))==200 and all(events.values()),'Clustered resampling required')
    with (REPORT/'interventions_200.csv').open(encoding='utf-8-sig',newline='') as stream:
        data=list(csv.DictReader(stream))
    require({x['id'] for x in data}==set(events) and len(data)==200,'Wrong population')
    groups=[]
    for gold in ('SUPPORTED','REFUTED'):
        items=[tuple(int(x[a]==gold) for a in ('direct','shell','extract','checks','full','length'))
               for x in data if x['gold']==gold]
        require(len(items)==100,'Wrong strata')
        groups.append(items)
    def estimate(a,b):
        sa=[sum(x) for x in zip(*a)]
        sb=[sum(x) for x in zip(*b)]
        diffs=contrasts(*[x+y for x,y in zip(sa,sb)])
        return [v/2 for v in diffs]+[sa[4]-sa[0],sb[4]-sb[0]]
    rng=random.Random(42)
    baseline=estimate(*groups)
    draws=[estimate(*[rng.choices(g,k=len(g)) for g in groups]) for _ in range(DRAWS)]
    values={}
    for i,term in enumerate(NAMES):
        x=sorted(row[i] for row in draws)
        values[term]=dict(percentage_points=baseline[i],ci95=[x[249],x[9749]])
    require(values['net']==dict(percentage_points=-13,ci95=[-19.5,-6.5]),'Historic interval changed')
    result=dict(benchmark_n=200,recorded_unique_event_keys=len(set(events.values())),strata=[100,100],
        intervals=values,seed=42,replicates=DRAWS,scope='Paired percentile, unadjusted exploratory contrasts. '
        'No new events. Event keys are historical annotations and not proof of independence.')
    immutable(REPORT/'paired_intervals.json',result)
    return result


if __name__=='__main__': print(intervals())
