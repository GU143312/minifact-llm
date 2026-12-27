"""Post-result text consistency checks. No dependency of any predictor on this module."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from . import cohort, explain
from .census import locator
from .core import (OUT, RUN, DATA, DATA_HASH, code, ident, keyed, locked, need, read,
                   save, sha, stamp, write)
from .hide import hide
from .ending_report import local_page, report

HELD=('recent','earlier')
MODES=('strict','wide')
ROLES=('opposite','number','counter')
PRED={'X':('aligned','X'),'D':('aligned','D'),'L':('literal','D')}
FILES=('ending.py','ending_report.py','explain.py','cohort.py','census.py','hide.py')
PLAN=OUT/'ENDING_PLAN.md'


def closing(s,wide=False):
    """Deliberately abstain on any other ending, including quoted or doubled punctuation."""
    s=(s or '').strip()
    if s.endswith(('。','!','！','.')):
        s=s[:-1]
    if s.endswith('该说法是正确的' if wide else '因此，该说法是正确的'):
        return 'S'
    if s.endswith(('该说法是错误的','该说法是不准确的') if wide else '因此，该说法是错误的'):
        return 'R'
    return '-'


def scan(labels):
    rows=[]
    for y,t in labels:
        need(y in ('S','R','U') and t in ('S','R','-'),'Invalid closing or release label')
        rows.append('absent' if t=='-' else 'same' if t==y else y+t)
    counts=Counter(rows)
    return dict(n=len(rows),found=len(rows)-counts['absent'],
                **{k:counts[k] for k in ('same','SR','RS','US','UR','absent')})


def item(row,y):
    need(y in ('S','R'),'Only the fixed binary panel')
    def predict(view,p):
        q=row['pred'][view][p]
        return dict(hit=int(q==y),pass_as_true=int(y=='R' and q=='S'),
                    missed=int(y=='R' and q!='R'),false_alarm=int(y=='S' and q=='R'))
    return {k:predict(*p) for k,p in PRED.items()}


def sensitivity(panel,endings):
    """One hypothetical label per item shared by all systems. Each row can vary independently."""
    need(len(panel)==len(keyed(panel)) and set(endings)=={r['id'] for r in panel},'Panel IDs')
    totals={k:{m:Counter() for m in PRED} for k in ('original','substitute')}
    bounds={'hits':[0,0],'vsD':[0,0],'vsL':[0,0]}
    flags=[]
    for row in panel:
        j=row['id']
        label=row['truth']
        other=endings[j] if endings[j]!='-' else label
        need(row['part']=='balanced','Mixed denominators')
        if label!=other:
            flags.append(j)
        pair=item(row,label),item(row,other)
        for name,y,ar in zip(totals,(label,other),pair,strict=True):
            totals[name].setdefault('den',Counter(S=0,R=0))[y]+=1
            for m in PRED:
                totals[name][m].update(ar[m])
        fields=[dict(hits=v['X']['hit'],vsD=v['X']['false_alarm']-v['D']['false_alarm'],
                     vsL=v['X']['false_alarm']-v['L']['false_alarm']) for v in pair]
        for measure,b in bounds.items():
            a,c=sorted(v[measure] for v in fields)
            b[0]+=a
            b[1]+=c
    return dict(flags=sorted(flags),**totals,bounds=bounds)


def anchors(entry,s):
    for a in entry['citations']:
        i,j=a['start'],a['end']
        need(a['section']==0 and 0<=i<j<=len(s) and s[i:j]==a['quote']
             and '＊' not in a['quote'],'Citation does not match original')
    return len(entry['citations'])


def review_rows(raw):
    route,s=explain.deck('route')
    pages,other=explain.deck()
    first,b=explain.readback('excerpt')
    second,c=explain.readback('reason')
    need(s==other and route.keys()==pages.keys()==first.keys()==second.keys(),'Review alignment')
    schedule=[read(x)['utc'] for x in (RUN/'exports/news.json',explain.AREA/'plan.json',
              explain.AREA/'excerpt.lock.json',explain.AREA/'reason.lock.json')]
    times=list(map(datetime.fromisoformat,schedule))
    need(all(x<y for x,y in zip(times,times[1:])),'Review order')
    reviewed={}
    for j,r in route.items():
        row=raw[r['source']]
        e=row['evidence']['text']
        t=row['explanation']
        a,f=first[j],second[j]
        need(j==r['id']==pages[j]['id']==a['id']==f['id'] and pages[j]['passages']==[hide(e)]
             and pages[j]['text']==hide(row['claim'].strip()) and r['explanation']==hide(t)
             and cohort.TRI[row['label']]==r['truth'],'Review material changed')
        info=dict(role=r['role'],category=a['category'],verdict=a['verdict'],direction=f['direction'],
                  issue=f['issue'],long=len(e)>600,excerpt_quotes=anchors(a,e),explanation_quotes=anchors(f,t))
        addr=(r['split'],r['index'])
        need(addr not in reviewed,'Duplicate review address')
        reviewed[addr]=(r['source'],info,a,f)
    return reviewed,dict(plan=s,first=b,second=c,utc=schedule)


def overview(group):
    items=[r for r in group if 'review' in r]
    def counts(part):
        a=Counter()
        for r in part:
            t=r['truth']
            q=r['review']
            a['n']+=1
            a['long']+=q['long']
            a['excerpt_quotes']+=q['excerpt_quotes']
            a['explanation_quotes']+=q['explanation_quotes']
            for test,token in [('a',q['verdict']),('b',q['direction'])]:
                kind='same' if token==t else 'other' if token in ('S','R') else 'open'
                a[test+'_'+kind]+=1
            a['overlap']+=r['strict'] not in (t,'-')
        return {k:a[k] for k in ('n','long','excerpt_quotes','explanation_quotes','a_same',
            'a_other','a_open','b_same','b_other','b_open','overlap')}
    roles={name:counts([r for r in items if r['review']['role']==name]) for name in ROLES}
    return dict(roles=roles,total=counts(items),issues=Counter(r['review']['issue'] for r in items))


def build():
    previous,proof=locked(RUN/'exports/news.json')
    need(sha(DATA)==DATA_HASH and all(sha(OUT/(k+'.json'))==previous['anonymous'][k]
                                      for k in HELD),'Sources or predictions changed')
    raw=read(DATA)
    need(len(raw)==7643,'Wrong annotation release')
    reviewed,review_proof=review_rows(raw)
    signals=[dict(strict=closing(r.get('explanation')),wide=closing(r.get('explanation'),True))
             for r in raw]
    groups={'all':list(range(len(raw)))}
    ledger={}
    analysis={}
    listings=[]
    seen=set()
    for k in ('fit','cal',*HELD):
        refs=keyed(cohort.get(k,True)[0])
        slots=locator(refs)
        news=keyed(read(OUT/(k+'.json'))) if k in HELD else {}
        out=[]
        for uid,r in refs.items():
            i=r['source']
            origin=raw[i]
            need(i not in seen and uid==ident('claim',origin['claim'].strip())
                 and cohort.TRI[origin['label']]==r['truth'],'Bad partition')
            seen.add(i)
            groups.setdefault(k+'_'+r['part'],[]).append(i)
            if k not in HELD:
                continue
            num=slots[uid][0]
            row=news[num]
            need((row['truth'],row['part'])==(r['truth'],r['part']),'Incorrect question')
            rec=dict(id=num,truth=r['truth'],part=r['part'],**signals[i])
            record=reviewed.pop((k,num),None)
            if record:
                need(record[0]==i and rec['part']=='balanced','Cross-panel review')
                rec['review']=record[1]
            if record or rec['wide'] not in (r['truth'],'-'):
                listings.append((k,rec,row,origin,record))
            out.append(rec)
        if k in HELD:
            ledger[k]=sorted(out,key=lambda r:r['id'])
            need(len(news)==len(out)==720 and set(news)==set(keyed(out)),'Broken panel')
            primary=[r for r in out if r['part']=='balanced']
            analysis[k]={m:sensitivity([news[r['id']] for r in primary],
                                       {r['id']:r[m] for r in primary}) for m in MODES}
    need(not reviewed and len(seen)==3240,'Missing review or sample')
    tallies={m:{k:scan((cohort.TRI[raw[i]['label']],signals[i][m]) for i in ids)
                for k,ids in groups.items()} for m in MODES}
    results=dict(scan=tallies,review=overview(ledger['recent']+ledger['earlier']),
                 sensitivity=analysis,utc=review_proof['utc'])
    need(all(q['strict']==q['wide'] for q in analysis.values()),'Update separate sensitivity tables')
    return ledger,results,listings,dict(news=proof,review=review_proof,annotations=DATA_HASH)


def run(create):
    rows,stats,listing,parents=build()
    payload=dict(code=code(*FILES),rules=sha(PLAN),inputs=parents,
                 records=save(OUT/'ending.json',rows,create),
                 results=save(OUT/'ending_stats.json',stats,create),
                 note=write(OUT/'EXPLANATION.md',report(stats,rows).encode('utf8'),create),
                 internal=write(RUN/'label_review.html',local_page(listing).encode('utf8'),create))
    return stamp(RUN/'exports/ending.json',payload,create)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('mode',choices=('create','verify'))
    print(run(parser.parse_args().mode=='create'))
