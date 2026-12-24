"""Join sealed pooled readings to hard cases and retained controls. No model decisions here."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime

from . import pool
from .census import locator
from .core import OUT, RUN, code, keyed, locked, need, read, save, sha, stamp, visit, write
from .decision import evaluated
from .supplement import windows
from .whole import ORDER

SOURCES=('pool_stats.py','pool.py','pool_report.py','whole.py','scope.py','census.py','supplement.py')
STAGES=('three','pieces','context','either')
MODES={'strict':'verdict','time':'assume'}


def trace(citation, spans, texts, material, originals):
    """Bit v is set when all nonblank characters occur at these offsets in material v."""
    j,lo,hi=(citation[k] for k in ('section','start','end'))
    need(0<=j<len(spans)==len(texts) and 0<=lo<hi<=len(texts[j]),'Citation outside passage')
    r=spans[j]
    d,a,b=r['doc'],r['start']+lo,r['start']+hi
    s=citation['quote']
    need(0<=r['start']<=a<b<=r['end']<=len(originals[d]) and
         r['end']-r['start']==len(texts[j]) and s==texts[j][lo:hi]==originals[d][a:b]
         and s.strip() and '＊' not in s,'Material or anchor changed')
    common=7
    novel=False
    for p,char in enumerate(s,a):
        if char.isspace():
            continue
        mask=sum(1<<i for i,v in enumerate(pool.VARIANTS)
                 if any(q['doc']==d and q['start']<=p<q['end'] for q in material[v]))
        common&=mask
        novel|=not mask
    return common,novel


def summarize_card(arm, page, note, material, originals):
    need(note['id']==page['id']==arm['review'],'Reading mismatch')
    spans=arm['spans']
    texts=page['passages']
    anchored=[trace(c,spans,texts,material,originals) for c in note['citations']]
    common=7
    for mask,_ in anchored:
        common&=mask
    return dict(category=note['category'],verdict=note['verdict'],assume=note['assume'],
                quotes=len(anchored),common=common if anchored else None,
                novel=sum(n for _,n in anchored),masked=arm['masked'],
                pages=len(set(page['pages'])),sections=len(spans),chars=sum(map(len,texts)))


def collect():
    a=read(OUT/'grounds.json')
    b=read(OUT/'lift.json')
    plan,p=locked(pool.FOLDER/'plan.json')
    notes,t=pool.reviewed()
    base,g=locked(RUN/'exports/scope.json')
    recent,v=locked(RUN/'exports/lift.json')
    need(plan['scope']==g and plan['lift']==v and base['records']==sha(OUT/'grounds.json')
         and recent['records']==sha(OUT/'lift.json'),'Earlier ledgers differ')
    deck,_=pool.data()
    links,_=pool.data('route')
    paths=[RUN/'exports/lift.json',pool.FOLDER/'plan.json',pool.FOLDER/'lock.json']
    dates=[read(file)['utc'] for file in paths]
    times=[datetime.fromisoformat(i) for i in dates]
    need(times[0]<times[1]<times[2],'Pooled reading order')
    refs={z['doc'] for item in links.values() for arm in item['arms'].values() for z in arm['spans']}
    originals={doc:s for doc,_,s,_ in visit(refs)}
    need(set(originals)==refs,'Source rows missing')
    result={}
    used=set()
    for name in ORDER:
        docs,s=windows(name)
        _,labels,u=evaluated(name)
        mapping=locator(labels)
        need(plan['upstream'][name]==dict(material=s,ref=u),'Source digest')
        missing,controls=pool.participants(keyed(a[name]),keyed(b[name]))
        rows=[]
        for i,r in links.items():
            if r['split']!=name:
                continue
            j=r['index']
            need(j==mapping[i][0] and j in missing|controls and r['missing']==(j in missing),
                 'Panel member changed')
            article=docs[i]
            original=labels[i]['doc']
            material=article['materials']
            x,y,extra=pool.layout(material,original,originals[original])
            need(extra==r['added'],'Reference size drift')
            rec=dict(id=j,missing=r['missing'],added=extra)
            for k,parts in zip(pool.ARMS,(x,y),strict=True):
                arm=r['arms'][k]
                h=arm['review']
                visible,masked=pool.pack(article['text'],parts)
                need(visible=={z:deck[h][z] for z in visible} and arm['masked']==masked
                     and arm['spans']==[{u:w[u] for u in ('doc','start','end')} for w in parts]
                     and all(w['text']==originals[w['doc']][w['start']:w['end']] for w in parts),
                     'Displayed materials changed')
                used.add(h)
                rec[k]=summarize_card(arm,deck[h],notes[h],material,originals)
            need((extra==0)==(r['arms']['pieces']['review']==r['arms']['context']['review'])
                 and not rec['pieces']['novel'],'Unexpected reference expansion')
            rows.append(rec)
        need(set(keyed(rows))==missing|controls,'Missing comparison')
        result[name]=sorted(rows,key=lambda r:r['id'])
    need(used==set(deck)==set(notes) and len(used)==sum(1+bool(r['added']) for z in result.values() for r in z),
         'Unmatched reading')
    return result,dict(plan=p,lock=t,scope=g,lift=v),dict(utc=dates,cases=len(links),versions=len(used),
         checked=sum(len(q['citations']) for q in notes.values()),documents=len(originals))


def bounds(base,more,panel,field):
    """Pick a favourable observation per claim. Every prior hit is retained, even on sampled controls."""
    counts={s:Counter() for s in STAGES}
    for i,r in base.items():
        if r['part']!='balanced':
            continue
        y=r['truth']
        previous=[r[field],more[i]['expanded'][field],more[i]['given'][field]]
        add={k:[panel[i][k][field]] if i in panel else [] for k in pool.ARMS}
        for k,extra in [('three',[]),*add.items(),('either',add['pieces']+add['context'])]:
            obs=set(previous+extra)
            same=y in obs
            opposite=bool(obs-{'U',y})
            c=counts[k]
            c[y]+=int(same)
            c['opposite']+=int(opposite)
            c['both']+=int(same and opposite)
    results={}
    for k,c in counts.items():
        total=c['S']+c['R']
        results[k]=dict(S=c['S'],R=c['R'],available=total,both=c['both'],opposite=c['opposite'],
                        short_main=max(0,321-total),short_R=max(0,170-c['R']))
    return results


def changes(rows,y,base,flags):
    before,after=pool.ARMS
    def good(r,k):
        return r[k]['verdict']==y
    got=[r for r in rows if good(r,before) or good(r,after)]
    joined=[r for r in rows if good(r,before)]
    later=[r for r in rows if not good(r,before) and good(r,after)]
    keep=[r for r in rows if good(r,before) and good(r,after)]
    numeric=[r for r in rows if flags[r['id']]['tags']['number']]
    return dict(n=len(rows),longer=sum(r['added']>0 for r in rows),pieces=len(joined),retained=len(keep),
        lost=len(joined)-len(keep),added=len(later),either=len(got),remaining=len(rows)-len(got),
        first_multi=sum(r[before]['common']==0 for r in joined),
        added_touched=sum(r[after]['novel']>0 for r in later),
        before_X=dict(sorted(Counter(base[r['id']]['X'] for r in got).items())),
        numeric=dict(n=len(numeric),N=sum(r[after]['category']=='N' for r in numeric),
                     R=sum(r[after]['category']=='R' for r in numeric)),
        categories={k:dict(sorted(Counter(r[k]['category'] for r in rows).items())) for k in pool.ARMS})


def summary(original,lift,records,news):
    base,more,panel,flags=map(keyed,(original,lift,records,news))
    result={mode:bounds(base,more,panel,field) for mode,field in MODES.items()}
    for name,missing in [('gap',True),('control',False)]:
        result[name]={y:changes([r for r in records if r['missing']==missing and base[r['id']]['truth']==y],
                                y,base,flags) for y in 'SR'}
    return result


def calculate():
    cards,parents,info=collect()
    first=read(OUT/'grounds.json')
    second=read(OUT/'lift.json')
    ledger=locked(RUN/'exports/news.json')[0]
    groups={}
    for k in ORDER:
        path=OUT/(k+'.json')
        need(sha(path)==ledger['anonymous'][k],'Changed main records')
        groups[k]=summary(first[k],second[k],cards[k],read(path))
    return cards,dict(readings=info,groups=groups),parents


def run(create):
    from .pool_report import report
    cards,stats,parents=calculate()
    record=dict(code=code(*SOURCES),inputs=parents,records=save(OUT/'pool.json',cards,create),
                summary=save(OUT/'pool_stats.json',stats,create),
                sheet=write(OUT/'POOL.md',report(stats),create))
    return stamp(RUN/'exports/pool.json',record,create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    print(run(cli.parse_args().mode=='create'))
