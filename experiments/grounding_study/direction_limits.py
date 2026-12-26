"""Post hoc upper bounds for a shared cut within each prespecified four-cell condition."""
import argparse
from collections import Counter, defaultdict

from .apply import predictions
from .candidate import components
from .core import RUN, OUT, labels, read, require, sha
from .export import safe, serial, write_value
from .ordering import PANELS, dense, groups


def shared(grids):
    # A perfectly classified grid needs a cut in [max refuted, min supported).
    # With two cutoffs, any cut between them must work for every perfect grid.
    # Conversely, a single successful cut works as two equal cutoffs.
    changes=Counter()
    local=0
    for truth,ranks in grids:
        require(truth in ('SRRS','RSSR') and len(ranks)==4,'Bad grid')
        left=max(x for x,y in zip(ranks,truth) if y=='R')
        right=min(x for x,y in zip(ranks,truth) if y=='S')
        if left<right:
            changes[left]+=1
            changes[right]-=1
            local+=1
    at=best=0
    for x in sorted(changes):
        at+=changes[x]
        best=max(best,at)
    require(at==0 and best<=local,'Invalid sweep')
    return dict(local=local,shared=best)


def build():
    table=OUT/'ordering.json'
    lock=read(RUN/'method/ordering.results.lock.json')
    require(sha(table)==lock['output'],'Order diagnostics changed')
    source=read(table)
    grouped=defaultdict(list)
    signatures=[]
    for panel in PANELS:
        bank,digest=predictions(panel)
        require(lock['inputs'][panel]==digest,'Different prediction')
        ids=serial(panel)
        for test,pair,keys in groups(panel,labels(panel)):
            slots=[r['cases'][k] for r in pair for k in keys]
            xs=[components(bank[i])['X'] for i in slots]
            signatures.append((test,[ids[r['id']] for r in pair],list(keys),dense(xs)))
            grouped[test].append(xs)
    require(signatures==[(r['test'],r['ids'],r['views'],r['ranks']['X']) for r in source['rows']],
            'Group order or scores differ')
    out={}
    for test,inputs in grouped.items():
        refs=[r for r in source['rows'] if r['test']==test]
        levels={s:i for i,s in enumerate(sorted({s for row in inputs for s in row}))}
        ranks=[[levels[x] for x in a] for a in inputs]
        bound=shared([(r['truth'],rank) for r,rank in zip(refs,ranks,strict=True)])
        counts=source['summary'][test]
        require(bound['local']==counts['scores']['X']['separable']
                and bound['shared']>=counts['breakdown']['perfect'],'Bound inconsistent')
        out[test]=dict(ranks=ranks,**bound)
    require(set(out)==set(source['summary']),'Missing conditions')
    safe(out)
    return out


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('save','verify'))
    data=build()
    write_value(OUT/'limits.json',data,cli.parse_args().action=='save')
    print({k:(v['local'],v['shared']) for k,v in data.items()})
