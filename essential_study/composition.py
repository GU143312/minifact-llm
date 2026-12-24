"""Descriptive within-source contrasts. Flags are text patterns, not semantic annotations."""
from collections import Counter,defaultdict
import math

from .core import require


def rate_difference(a,b):
    """For each side pass (number of events, total), without then with the flag."""
    x,n=a
    y,m=b
    require(0<=x<=n and 0<=y<=m,'Impossible event count')
    return y/m-x/n if n and m else None


def standardize(table):
    """Direct standardization on common sources plus two alternative weighting checks."""
    require(table,'No source cells')
    def totals(cells):
        return [tuple(sum(cell[j][k] for cell in cells) for k in (0,1)) for j in (0,1)]
    def pooled(cells):
        a,b=totals(cells)
        return dict(absent=list(a),present=list(b),delta=rate_difference(a,b))
    common=[]
    for key,(a,b) in sorted(table.items()):
        diff=rate_difference(a,b)
        if diff is not None:
            common.append((key,a[1],b[1],diff))
    def weighted(v,overlap=False):
        if not v:
            return None
        weights=[a*b/(a+b) if overlap else a+b for _,a,b,_ in v]
        return math.fsum(w*t[3] for w,t in zip(weights,v,strict=True))/math.fsum(weights)
    range_leave=[weighted([h for h in common if h[0]!=k]) for k,*_ in common] if len(common)>1 else []
    both5=[v for v in common if min(v[1:3])>=5]
    return dict(raw=pooled(table.values()),available=pooled([table[k] for k,*_ in common]),
                sites=len(common),n=sum(a+b for _,a,b,_ in common),
                by_count=weighted(common),by_overlap=weighted(common,True),
                both5=dict(n=sum(a+b for _,a,b,_ in both5),sites=len(both5),delta=weighted(both5)),
                leave_one_range=[min(range_leave),max(range_leave)] if range_leave else None)


def report(news):
    rows=[r for r in news if r['panel']=='balanced']
    require(Counter(r['truth'] for r in rows)=={'S':200,'R':200},'Wrong mixture')
    sources=sorted({r['site'] for r in rows})
    methods=sorted(set(rows[0]['main'])|set(rows[0]['transfer']))
    out={}
    for flag in ('number','attributed'):
        blocks={}
        for label,events in [('S',dict(fp='R',accepted='S')),('R',dict(strict='S',missed='SUX'))]:
            groups=defaultdict(lambda:[[],[]])
            for r in rows:
                if r['truth']==label:
                    require(isinstance(r[flag],bool),'Need binary text flags')
                    groups[r['site']][int(r[flag])].append({**r['main'],**r['transfer']})
            require(sorted(groups)==sources,'Lost source')
            sizes={site:[len(a),len(b)] for site,(a,b) in sorted(groups.items())}
            stats={}
            for event,outcomes in events.items():
                stats[event]={}
                for method in methods:
                    counts={site:[(sum(r[method] in outcomes for r in z),len(z))
                                  for z in pair] for site,pair in groups.items()}
                    stats[event][method]=standardize(counts)
            blocks[label]=dict(sizes=sizes,events=stats)
        out[flag]=blocks
    return out
