"""Report evidence availability without using the hidden benchmark as a new rating."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,read,require,sha
from evidence_study import pool as p
from evidence_study.annual_trial import same
from evidence_study.audit import LABELS,TAGS
from evidence_study.base import PUBLIC
from evidence_study.paired_reading import PRIOR,ROWS
from evidence_study.targets import OUT as TARGET

GATES = ('kept',*p.DROPS,*p.RISK)


def deidentify():
    indexing = read(p.DIR/'mapping.json')
    marks = read(p.DIR/'ratings.json')
    selected = {indexing[k]:v for k,v in marks.items()}
    ledger = read(p.DIR/'ledger.json')
    return [dict(case=k,raw=v,vote={s:selected[k][s] for s in ('relation','focus','evidence')}
                 if k in selected else None) for k,v in sorted(ledger.items())]


def link(rows,news,reading,targets):
    base = {v['case']:v for v in news}
    earlier = {v['case']:v['before'] for v in reading}
    articles = {v['case']:v for v in targets if not v['skipped']}
    require(len(rows)==len(news)==len(base)==700 and {v['case'] for v in rows}==base.keys()
            and len(earlier)==400 and len(articles)==201 and p.SKIP not in articles,
            'Expected identical input and evidence keys')
    out = []
    for v in rows:
        k = v['case']
        r,y = base[k],base[k]['truth']
        listed = v['raw']
        require(set(v)=={'case','raw','vote'} and type(listed) is list and 1<=len(listed)<=5,
                'Invalid retrieval layout')
        for j,u in enumerate(listed):
            require((type(u) is int and 1<=u<=j and listed[u-1] in GATES) or u in GATES,
                    'Not a retrieval reason or backward pointer')
        n = listed.count('kept')
        added = sum(i in p.DROPS for i in listed)
        masked = sum(i in p.RISK for i in listed)
        more = sum(i in ('near','cap') for i in listed)
        vote = v['vote']
        rated = k in earlier and added>0 and k!=p.SKIP
        require((k in earlier)==(r['panel']=='main') and 1<=n<=3 and (vote is not None)==rated,
                'Availability or selection mismatch')
        if vote is not None:
            require(type(vote) is dict and 'evidence' in vote,'Non-rating row')
            refs = vote['evidence']
            require(set(vote)=={'relation','focus','evidence'} and vote['relation'] in tuple(LABELS)
                    and vote['focus'] in tuple(TAGS) and type(refs) is list and all(type(t) is int for t in refs)
                    and len(set(refs))==len(refs)
                    and (refs or vote['relation'] in ('A','I'))
                    and all(1<=t<=n+added for t in refs),'Invalid citation')
        ref = 'S' if y==T else 'R'
        paired = articles.get(k,{})
        out.append(dict(case=k,marks=listed,n=n,added=added,masked=masked,more=more,
                    kind='expanded' if added else 'screened_only' if masked else 'complete',
                    review=vote['relation'] if rated else None,
                    cites=bool(rated and any(i>n for i in vote['evidence'])),
                    ref=ref,prior=earlier.get(k),label=y,pred=r['results']['C'],panel=r['panel'],
                    control='correct' in paired.get('groups',()),
                    supported=paired.get('target')=='O' and paired.get('relation')==ref))
    return out


def audit(rows):
    first = Counter(v for x in rows for v in x['marks'] if type(v) is str)
    reasons = Counter(k for x in rows for k in set(x['marks']) if type(k) is str)
    subset = [x for x in rows if x['review']]
    gain = [r for r in subset if r['prior']!=r['ref'] and r['review']==r['ref']]
    loss = [r for r in subset if r['prior']==r['ref'] and r['review']!=r['ref']]
    main = [x for x in rows if x['panel']=='main']
    gaps = [x for x in main if x['prior']!=x['ref']]
    raw = sum(len(x['marks']) for x in rows)
    return dict(n=len(rows),raw=raw,different=sum(first.values()),repeats=raw-sum(first.values()),
                unique_by_reason={k:first[k] for k in GATES},topics_by_reason={k:reasons[k] for k in GATES},
                complete=sum(x['kind']=='complete' for x in rows),
                screened_only=sum(x['kind']=='screened_only' for x in rows),
                expanded=sum(x['kind']=='expanded' for x in rows),
                additional=sum(x['added'] for x in rows),admissible_except_dedup=sum(x['more']>0 for x in rows),
                has_screened=sum(x['masked']>0 for x in rows),
                exclude=sum(r['case']==p.SKIP and r['added']>0 for r in rows),
                original_gap=dict(n=len(gaps),complete=sum(x['kind']=='complete' for x in gaps),
                                  has_more=sum(x['kind']=='expanded' for x in gaps)),
                reading=dict(n=len(subset),gained=len(gain),lost=len(loss),
                             cited_on_gain=sum(x['cites'] for x in gain),cited_on_loss=sum(x['cites'] for x in loss),
                             original_aligned=len(main)-len(gaps),
                             reviewed_segments=sum(x['added'] for x in subset),
                             transitions={a:{b:sum(x['prior']==a and x['review']==b for x in subset)
                                             for b in LABELS} for a in LABELS}))


def summary(rows,news,reading,targets):
    items = link(rows,news,reading,targets)
    main = [x for x in items if x['panel']=='main']
    extra = [x for x in items if x['panel']=='extra']
    errors = [r for r in main if r['label']==T and r['pred']==F]
    reverse = [r for r in main if r['label']==F and r['pred']==T]
    control = [r for r in main if r['control']]
    groups = dict(all=items,main=main,extra=extra,rejected=errors,approved=reverse,control=control,
                  rejected_source=[r for r in errors if r['supported']],
                  approved_source=[r for r in reverse if r['supported']],
                  correct_source=[r for r in control if r['supported']])
    require(list(map(len,groups.values()))==[700,400,300,79,30,71,32,20,30],'Mismatched diagnosis groups')
    totals = {k:audit(rows) for k,rows in groups.items()}
    require(totals['all']['unique_by_reason']['kept']==1408 and totals['all']['admissible_except_dedup']==10
            and totals['main']['reading']['n']==51 and totals['main']['exclude']==1
            and totals['extra']['reading']['n']==0,'Changed audit size')
    return dict(diagnosis='no_new_inference',human=0,groups=totals)


def run(mode):
    create = mode=='release'
    if mode!='public':
        lock = p.seal()
        rows = deidentify()
    else:
        rows = read(p.OUT)
    digest = same(p.METRICS,summary(rows,read(PRIOR),read(ROWS),read(TARGET)),create)
    if mode=='public':
        return digest
    return stamp(p.DIR/'report.lock.json',dict(reading=lock,code=bind([*p.FILES,'evidence_study/pool_score.py']),
                 cases=same(p.OUT,rows,create),summary=digest),create)


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('mode',choices=['release','verify','public'])
    print(run(parser.parse_args().mode))
