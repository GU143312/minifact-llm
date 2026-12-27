"""Diagnostic second reading. No item used here is a new independent human label."""
from argparse import ArgumentParser
from collections import Counter
from math import comb
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .audit import DIR,VIEWS,panel_items,sealed_rows,reviewed,parts_after
from .decision import HELD,blind
from .census import locator
from .supplement import combine,resolved
from .inputs import packet

PUBLIC=OUT/'evidence.json'
PROGS=['evidence.py','audit.py','supplement.py','decision.py','census.py']


def lower(pop,size,observed,alpha=.05):
    """One-sided lower inversion for a simple sample without replacement."""
    need(0<=observed<=size<=pop and 0<alpha<1,'Invalid finite population')
    for count in range(observed,pop+1):
        hits=sum(comb(count,x)*comb(pop-count,size-x) for x in range(observed,min(count,size)+1))
        if hits>=alpha*comb(pop,size):
            return count
    raise ValueError('No feasible finite population')


def brief(entry,verdict,check):
    labels=entry['facts']
    return dict(evidence=entry['verdict'],targets=len(labels),s=labels.count('S'),r=labels.count('R'),
                u=labels.count('U'),c=labels.count('C'),quoted=len(entry['citations']),
                repeat=sum(c['occurrences']>1 for c in entry['citations']),
                output={k:verdict[k] for k in ('D','L','K','X')},reuse=check)


def link():
    ids,init=sealed_rows(DIR,'map.json','route')
    pages,targets=panel_items()
    routing,p=sealed_rows(DIR/'pages','map.json','route')
    clipped,c=sealed_rows(DIR/'cuts','map.json','route')
    reading,first=reviewed('pages')
    check,second=reviewed('cuts')
    outcomes,third=blind('ablation')
    review={}
    aliases={}
    links={}
    for name in HELD:
        data,ref,docs,bound=combine(name)
        aliases[name]=locator(ref)
        links[name]=bound
        for qid,route in ids.items():
            if route['split']!=name:
                continue
            i=route['raw']
            x=ref[i]
            row=dict(id=aliases[name][i][0],split=name,part=x['part'],truth=x['truth'],views={})
            row['facts']=len(targets[qid]['facts'])
            row['trigger']=docs[i]['trigger']
            by={}
            for view in VIEWS:
                r=routing[qid+'-'+view]
                u=reading[r['review']]
                page=pages[r['review']]
                need(page['question']==qid and u['question']==qid and
                    r['packet']==data[i][view]['packet'],'Mismatched observation')
                src=docs[i]['materials'][resolved(docs[i],view)]
                for a in u['citations']:
                    t=src[a['section']]
                    need(t['text'][a['start']:a['end']]==a['quote'],'Answer to evidence link')
                row['views'][view]=brief(u,data[i][view]['verdict'],r['packet'] in by)
                by[r['packet']]=view
            if row['views']['given']['evidence'] in ('S','R'):
                ablated=outcomes[qid]
                for view in ('key','removed'):
                    r=clipped[qid+'-'+view]
                    if r['reuse']=='empty':
                        u=dict(verdict='U',facts='U'*row['facts'],citations=[])
                    elif r['reuse']:
                        u=reading[r['reuse']]
                    else:
                        u=check[r['review']]
                    original=r['source']
                    kept=parts_after(pages[original],reading[original],view=='key')
                    pid=packet(targets[qid]['text'],kept)['id']
                    need(pid==ablated[view]['packet']==r['packet'] and
                         (r['reuse']=='empty')==(not kept),'Wrong withheld observation')
                    entry=brief(u,ablated[view]['verdict'],bool(r['reuse']))
                    entry.update(empty=not kept)
                    row['views'][view]=entry
            review[qid]=row
    need(len(review)==144 and len(outcomes)==sum('key' in r['views'] for r in review.values()),
         'Missing review item')
    proof=dict(blind=init,readers=[p,c],opinions=[first,second],predictions=third,inputs=links)
    return review,proof


def subset(rows,part,truth=None):
    return [r for r in rows if r['part']==part and (truth is None or r['truth']==truth)]


def summary(rows,view):
    obs=[(r,r['views'][view]) for r in rows if view in r['views']]
    enough=[(r,t) for r,t in obs if t['evidence'] in ('S','R')]
    directions={}
    for m in ('D','L','K','X'):
        correct=sum(r['truth']==t['output'][m] for r,t in obs)
        both=sum(r['truth']==t['evidence']==t['output'][m] for r,t in enough)
        agrees=sum(t['evidence']==t['output'][m] for r,t in enough)
        faithful=sum(t['evidence']=='U'==t['output'][m] for r,t in obs)
        fired=sum(t['evidence']=='U' and t['output'][m]=='R' for r,t in obs)
        backed=sum(r['truth']=='R'==t['evidence']==t['output'][m] for r,t in obs)
        recovered=[t for r,t in obs if r['truth']=='R' and t['output']['D']!='R' and t['output'][m]=='R']
        directions[m]=dict(source_correct=correct,backed_correct=both,with_evidence=agrees,
                       stopped=faithful,unsupported_refute=fired,confirmed_detection=backed,
                       new_detection=len(recovered),backed_new=sum(t['evidence']=='R' for t in recovered),
                       evidence_agree=Counter(t['evidence']+'_'+t['output'][m] for r,t in obs))
    return dict(n=len(obs),decisive=len(enough),supports=sum(t['evidence']=='S' for r,t in obs),
                refutes=sum(t['evidence']=='R' for r,t in obs),insufficient=len(obs)-len(enough),
                same_direction=sum(r['truth']==t['evidence'] for r,t in enough),
                complete=sum(not (t['u']+t['c']) for r,t in obs),
                all_facts=sum(t['targets'] for r,t in obs),covered=sum(t['s']+t['r'] for r,t in obs),
                output=directions)


def tables(sample):
    groups=dict(balanced=subset(sample,'balanced'),true=subset(sample,'balanced','S'),
                false=subset(sample,'balanced','R'),extra=subset(sample,'risk'),
                unknown=subset(sample,'unknown'))
    result={k:{v:summary(rows,v) for v in VIEWS} for k,rows in groups.items()}
    for v in VIEWS:
        z=result['false'][v]
        z['no_counterargument_floor']=lower(200,z['n'],z['n']-z['refutes'])
        z=result['extra'][v]
        z['no_counterargument_floor']=lower(200,z['n'],z['n']-z['refutes'])
    changes={}
    for a,b in [('literal','aligned'),('aligned','add'),('aligned','given')]:
        p=groups['balanced']
        def right(r,k):
            return r['truth']==r['views'][k]['evidence']
        improvements=[r for r in p if not right(r,a) and right(r,b)]
        repaired=sum(r['views'][a]['output']['X']!=r['truth']==r['views'][b]['output']['X']
                     for r in improvements)
        changes[a+'_'+b]=dict(n=len(p),gain=len(improvements),realized=repaired,
                  loss=sum(right(r,a) and not right(r,b) for r in p),
                  facts_gain=sum(r['views'][b]['s']+r['views'][b]['r']-r['views'][a]['s']
                                 -r['views'][a]['r'] for r in p))
    eligible=[r for r in sample if 'removed' in r['views']]
    changed=[r for r in eligible if r['views']['removed']['evidence']=='U']
    nonempty=[r for r in changed if not r['views']['removed']['empty']]
    surviving=[r for r in eligible if r['views']['key']['evidence']==r['views']['given']['evidence']]
    withdrawal=dict(n=len(eligible),key_same=len(surviving),newly_insufficient=len(changed),
              nonempty=len(nonempty),key=summary(eligible,'key'),removed=summary(eligible,'removed'),
              still_decisive=summary(surviving,'key'),missing=summary(changed,'removed'),
              visible_missing=summary(nonempty,'removed'))
    return dict(groups=result,supplement=changes,withdrawal=withdrawal)


def compute(create):
    records,proof=link()
    data={}
    for k in HELD:
        group=sorted([v for v in records.values() if v['split']==k],key=lambda v:v['id'])
        need(len(group)==72,'Missing stratum')
        data[k]=dict(rows=group,statistics=tables(group))
    digest=save(PUBLIC,data,create)
    return stamp(RUN/'exports'/'review.json',dict(code=code(*PROGS),source=proof,data=digest),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    print(compute(cli.parse_args().mode=='create'))
