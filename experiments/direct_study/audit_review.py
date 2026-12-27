"""Reconcile the pre-scoring Agent reading with anonymous row decisions. No free text exposure."""
import argparse
from collections import Counter,defaultdict
import csv

from direct_study.common import BASE,F,REPORT,T,U,digest,put,read,require,sha


def export():
    from direct_study.adequacy import freeze
    source = freeze()
    lookup = read(BASE/'review/index.private.json')
    public = {digest('ledger/'+lookup[r['id']])[:16]:dict(relation=r['relation'],cue=r['cue']) for r in source}
    require(len(public)==len(source)==100,'Review identity collision')
    put(REPORT/'readings.json',dict(sorted(public.items())))


def verify(folder=REPORT):
    audit = read(folder/'adequacy.json')
    records = read(folder/'readings.json')
    with (folder/'pairs.csv').open(encoding='utf-8-sig',newline='') as f:
        cases = {r['case']:r for r in csv.DictReader(f)}
    require(len(records)==100 and len(cases)==960 and set(records)<=set(cases),'Bad audit linkage')
    data,by_cue = defaultdict(Counter),defaultdict(Counter)
    for k,reading in records.items():
        name,flag = reading['relation'],reading['cue']
        require(set(reading)=={'relation','cue'} and type(flag) is bool and
                name in ('support','refute','ambiguous','insufficient'),'Unexpected review fields')
        r = cases[k]
        truth = r['truth']
        m = data[r['panel']]
        g = by_cue[r['panel']+('_cue' if flag else '_plain')]
        m['n'] += 1
        m[name] += 1
        m['verdict_cue'] += int(flag)
        y = {'support':T,'refute':F}.get(name)
        group = 'aligned' if y==truth else 'disagrees' if y else 'unresolved'
        m[group] += 1
        g['n'] += 1
        g['determinate'] += int(y is not None)
        for method in ('D','candidate'):
            p = r[method]
            m[method+'_matches_reference_'+group] += int(p==truth)
            m[method+'_abstain_'+group] += int(p in (U,'INVALID'))
            m[method+'_false_as_true_'+group] += int(truth==F and p==T)
            g[method+'_correct'] += int(truth==p)
    require(dict(data)==audit['panels'] and audit['results']==sha(folder/'results.json')
            and audit['review']['human_reviewers']==0 and audit['review']['n']==100,'Review metric drift')
    return {k:dict(v) for k,v in by_cue.items()}


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--export',action='store_true')
    if p.parse_args().export:
        export()
    print(verify())
