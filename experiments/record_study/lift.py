"""Strictly post-hoc. Match the sealed second set of packets to fixed decisions."""
from argparse import ArgumentParser
from collections import Counter
from . import whole, recheck
from .core import RUN, OUT, code, keyed, locked, need, read, save, sha, stamp, write
from .census import locator
from .supplement import combine, resolved
from .scope import score, group, GROUPS
from .inputs import packet
from .hide import mask_parts

VIEWS=('aligned','add','expanded','given')
COHORT=('all','main',*GROUPS)
FIELDS=('verdict','assume','category','masked','quotes')
SOURCES=('lift.py','scope.py','census.py','supplement.py','whole.py','recheck.py',
         'hide.py','inputs.py','lift_report.py')


def reading(note,masked):
    return {**{k:note[k] for k in FIELDS[:3]},'masked':masked,'quotes':len(note['citations'])}


def collect():
    ground=read(OUT/'grounds.json')
    original,first=whole.reviewed()
    before,_=whole.data('route')
    lookup,plan=recheck.data('route')
    pages,_=recheck.data()
    opinions,last=recheck.reviewed()
    need(pages.keys()==opinions.keys(),'Missing supplement judgement')
    previous,prior=locked(RUN/'exports/scope.json')
    news,ledger=locked(RUN/'exports/news.json')
    need(previous['records']==sha(OUT/'grounds.json') and previous['inputs']['final']==first,
         'Wrong initial reading')
    bound=dict(original=prior,news=ledger,plan=plan,results=last)
    used=set()
    output={}
    for name in whole.ORDER:
        decisions,ref,docs,s=combine(name)
        bound[name]=s
        data_file=OUT/(name+'.json')
        need(sha(data_file)==news['anonymous'][name],'Altered test results')
        indexed=keyed(read(data_file))
        old=keyed(ground[name])
        rows=[]
        for i,(j,p) in locator(ref).items():
            case=lookup[i]
            w=case['original']
            x=indexed[j]
            entry=docs[i]
            main=x['part']=='balanced'
            trigger=entry['trigger']
            need(case['split']==name and case['main']==main and
                 trigger==x['flags']['screened']==case['trigger'],'Routing drift')
            need(before[w]['raw']==i and before[w]['packet']==decisions[i]['aligned']['packet'] and
                 reading(original[w],before[w]['masked'])=={k:old[j][k] for k in FIELDS},
                 'Original binding')
            need(p==x['pair']==old[j]['pair'] and ref[i]['truth']==x['truth']==old[j]['truth'],
                 'Strata drift')
            out=dict(id=j)
            for v in VIEWS:
                z=decisions[i][v]
                need(all(z['verdict'][m]==x['pred'][v][m] in ('S','R','U') for m in 'DX'),
                     'Output mismatch')
                if v=='add':
                    need(z==decisions[i][resolved(entry,'add')],'Wrong trigger result')
            for v,k in case['variants'].items():
                pieces=[r['text'] for r in entry['materials'][v]]
                clean=mask_parts(pieces)
                need(packet(entry['text'],pieces)['id']==k['packet']==decisions[i][v]['packet']
                     and k['same']==(k['packet']==before[w]['packet']) and
                     k['masked']==(pieces!=clean),'Unmatched model packet')
                t=k['review']
                if t is None:
                    need(k['same'] and v!='aligned','Invalid reuse')
                    note=original[w]
                else:
                    need(pages[t]==dict(id=t,text=entry['text'],passages=clean),'Wrong blind reading')
                    used.add(t)
                    note=opinions[t]
                out['repeat' if v=='aligned' else v]=dict(same=k['same'],**reading(note,k['masked']))
            need(('expanded' in out)==(main or trigger) and ('given' in out)==main,'Panel coverage')
            rows.append(out)
        need(len(rows)==len(old)==len(indexed)==720,'Missing cases')
        output[name]=rows
    need(used==set(opinions),'Unmatched supplemental reading')
    return output,bound


def build(news,first,extra):
    old=keyed(first)
    more=keyed(extra)
    out=[]
    for row in news:
        i=row['id']
        main=row['part']=='balanced'
        orig=old[i]
        observations={'aligned':orig,**more[i]}
        go=row['flags']['screened']
        views={}
        for v in VIEWS:
            if not main and v in ('expanded','given'):
                continue
            view=('expanded' if go else 'aligned') if v=='add' else v
            o=observations[view]
            y=row['pred'][v]
            views[v]=dict(truth=row['truth'],X=y['X'],D=y['D'],trigger=go,
                         same_input=view=='aligned' or o['same'],**{k:o[k] for k in FIELDS})
        out.append(dict(id=i,group=group(row),main=main,trigger=go,views=views,
                        repeat=observations.get('repeat'),fresh=not orig['first']))
    return out


def cohort(rows,k):
    if k=='all':
        return rows
    if k=='main':
        return [r for r in rows if r['main']]
    return [r for r in rows if r['group']==k]


def flow(rows,v,key='verdict'):
    # The four evidence cells and the four X cells inside each are mutually exclusive.
    cells={a+b:Counter() for a in '01' for b in '01'}
    for r in rows:
        src,dst=r['views']['aligned'],r['views'][v]
        truth=src['truth']
        need(truth in ('S','R') and truth==dst['truth'],'Direction needs binary labels')
        def seq(k):
            return ''.join('1' if q[k]==truth else '0' for q in (src,dst))
        cell=cells[seq(key)]
        cell['n']+=1
        cell[seq('X')]+=1
        cell['trigger']+=int(r['trigger'])
        cell['changed']+=int(src['X']!=dst['X'])
        cell['was_reject']+=int(src['X']=='R')
        cell['now_reject']+=int(dst['X']=='R')
    keys=('n','00','01','10','11','trigger','changed','was_reject','now_reject')
    return {k:{f:c[f] for f in keys} for k,c in cells.items()}


def upper(rows,views,key='verdict'):
    n=Counter()
    for r in rows:
        cards=[r['views'][v] for v in views]
        y=cards[0]['truth']
        need(y in ('S','R'),'Union needs binary labels')
        good=any(q[key]==y for q in cards)
        bad=any(q[key] not in ('U',y) for q in cards)
        exact=any(q['X']==q[key]==y for q in cards)
        n['n']+=1
        n['same']+=good
        n['opposite']+=bad
        n['both']+=good and bad
        n['matched']+=exact
        n['uncontested']+=exact and not bad
        n['none']+=not (good or bad)
    return {k:n[k] for k in ('n','same','opposite','both','matched','uncontested','none')}


def aggregate(rows,v):
    b=[r['views'][v] for r in rows]
    return dict(X=score(b,'X'),D=score(b,'D'),time=score(b,'X','assume'),
                unmasked=score([q for q in b if not q['masked']],'X'),
                fresh=score([r['views'][v] for r in rows if r['fresh']],'X'),
                swaps=sum(not q['same_input'] for q in b),
                trigger=sum(r['trigger'] for r in rows),
                changed=sum(r['views']['aligned']['X']!=r['views'][v]['X'] for r in rows))


def summary(rows):
    checks=[r for r in rows if r['repeat']]
    need(len(checks)==72 and all(r['fresh'] for r in checks),'Wrong control cases')
    repeat={k:dict(sorted(Counter(r['views']['aligned'][k]+r['repeat'][k]
                                for r in checks).items())) for k in ('verdict','assume','category')}
    counts={}
    for k in COHORT:
        subset=cohort(rows,k)
        full=k in ('main','S','R')
        views=VIEWS if full else VIEWS[:2]
        desc={v:aggregate(subset,v) for v in views}
        if k in ('S','R','main','risk'):
            for s,key in (('strict','verdict'),('time','assume')):
                desc[s]={v:flow(subset,v,key) for v in views[1:]}
                if full:
                    desc[s].update(auto=upper(subset,('aligned','expanded'),key),
                                   three=upper(subset,('aligned','expanded','given'),key))
        counts[k]=desc
    return dict(repeat=repeat,groups=counts)


def run(create):
    from .lift_report import report
    extra,inputs=collect()
    first=read(OUT/'grounds.json')
    stats={k:summary(build(read(OUT/(k+'.json')),first[k],extra[k])) for k in whole.ORDER}
    meta=locked(recheck.FOLDER/'lock.json')[0]
    result=dict(code=code(*SOURCES),inputs=inputs,records=save(OUT/'lift.json',extra,create),
                summary=save(OUT/'lift_stats.json',stats,create),
                sheet=write(OUT/'RECHECK.md',report(stats,meta),create))
    return stamp(RUN/'exports/lift.json',result,create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    print(run(cli.parse_args().mode=='create'))
