"""Read public files only. No import from any experiment, torch or web client."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from math import comb
from statistics import fmean
import json
import hashlib
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'/'record_20261222'
DIRECTION=('strict','missed','fp','extra_strict','extra_missed')
CAP=(20,30,50,20,30)


def check(b,why):
    if not b:
        raise ValueError('Crosscheck failed: '+why)


def read(k):
    return json.loads((OUT/(k+'.json')).read_text('utf8'))


def cmp(a,b,why):
    check(abs(a-b)<1.e-7,why)


@lru_cache(maxsize=600)
def largest(k,n):
    # Direct arithmetic with the regular binomial formula, independent of log-tail code.
    if k==n:
        return 1.
    lo,hi=0.,1.
    terms=[comb(n,i) for i in range(k+1)]
    for _ in range(52):
        p=(lo+hi)/2
        if sum(c*p**i*(1-p)**(n-i) for i,c in enumerate(terms))>.025:
            lo=p
        else:
            hi=p
    return (lo+hi)/2


def pred(r,title):
    v,k=title.split('.')
    y=r['pred'][v][k]
    check(y in ('S','R','U','I'),'class')
    return y


def ledger(rows,title):
    groups={k:[] for k in ('S','R','U','extra')}
    for r in rows:
        groups['extra' if r['part']=='risk' else r['truth']].append((r['id'],pred(r,title)))
    sr,rr,other,u=[groups[k] for k in ('S','R','extra','U')]
    hazards=[{i for i,p in rr if p=='S'},{i for i,p in rr if p!='R'},
             {i for i,p in sr if p=='R'},{i for i,p in other if p=='S'},
             {i for i,p in other if p!='R'}]
    true=sum(p=='S' for i,p in sr)
    false=sum(p=='R' for i,p in rr)
    stats=dict(n=len(sr)+len(rr),s=len(sr),r=len(rr),extra=len(other),u=len(u),
               correct=true+false,true_correct=true,false_correct=false,
               true_u=sum(p in 'UI' for i,p in sr),false_u=sum(p in 'UI' for i,p in rr),
               unknown_kept=sum(p=='U' for i,p in u),unknown_r=sum(p=='R' for i,p in u),
               unknown_s=sum(p=='S' for i,p in u),unknown_i=sum(p=='I' for i,p in u),
               matrix={k:{t:sum(z==t for i,z in v) for t in 'SRUI'} for k,v in groups.items()})
    return dict(**stats,**dict(zip(DIRECTION,map(len,hazards)))),hazards


def limits(gain):
    items=sorted(gain)
    def q(p):
        i=(len(items)-1)*p
        d=int(i)
        return (items[d]+(i-d)*(items[d+1]-items[d]))/400
    return [round(float(q(p)),9) for p in (.025,.975)]


def bootstrap(rows,a,b):
    by_pair=defaultdict(dict)
    for r in rows:
        if r['part']!='balanced':
            continue
        by_pair[r['pair']][r['truth']]=int(pred(r,b)==r['truth'])-int(pred(r,a)==r['truth'])
    check(len(by_pair)==200 and all(set(t)=={'S','R'} for t in by_pair.values()),'pairing')
    s,r=(np.array([by_pair[i][k] for i in range(1,201)]) for k in 'SR')
    g=np.random.Generator(np.random.PCG64(42))
    def total(x):
        # Split the draws into chunks. No use of the statistical report generator.
        return np.concatenate([x[g.integers(0,200,(100,200),dtype=np.int32)].sum(1) for _ in range(100)])
    return dict(delta=int((s+r).sum()),stratified=limits(total(s)+total(r)),pairs=limits(total(s+r)),
                different_pairs=int(np.count_nonzero(s+r)))


def check_gate(rows,report):
    x='aligned.X'
    actual,risk=ledger(rows,x)
    gate=report['gate']
    check(gate['metrics']==actual and not gate['deployment'],'score or rollout')
    passes=actual['correct']>320
    for i,k in enumerate(DIRECTION):
        passes=passes and len(risk[i])<=CAP[i]
    for d in ('literal.D','aligned.D'):
        baseline,old=ledger(rows,d)
        base=gate['comparators'][d]
        change=bootstrap(rows,d,x)
        check(change==base['confidence'] and baseline==base['metrics'],'paired intervals')
        passes=passes and change['delta']>=20 and min(change['pairs'][0],change['stratified'][0])>0
        for i,k in enumerate(DIRECTION):
            new=len(risk[i]-old[i])
            lost=len(old[i]-risk[i])
            hi=largest(new,200)+largest(200-lost,200)-1
            v=base['risks'][k]
            check([new,lost]==[v['added'],v['removed']],'direction of risk')
            cmp(hi,v['limit'],'one-sided risk')
            passes=passes and new<=lost and (k=='fp' or hi<=0)
    check(gate['numeric_pass']==bool(passes),'acceptance')


def news(name,selected):
    rows=read(name)
    report=read(name+'_statistics')
    check([r['id'] for r in rows]==list(range(1,721)),'anonymous IDs')
    check(Counter((r['part'],r['truth']) for r in rows)=={
        ('balanced','S'):200,('balanced','R'):200,('risk','R'):200,('unknown','U'):120},'strata')
    check(all(set(r)==set('id pair year domain truth part tags flags rank source coverage pred'.split())
              for r in rows),'anonymous fields')
    check(len(report['scores'])==91,'method count')
    for title,stats in report['scores'].items():
        check(ledger(rows,title)[0]==stats,'scores '+title)
    for r in rows:
        for k in ('literal','semantic','aligned','expanded','add','given','wrong','redacted'):
            v=r['pred'][k]
            check(v['X']==v[selected],'choice')
        route='expanded' if r['flags']['screened'] else 'aligned'
        check(r['pred']['add']==r['pred'][route],'supplement')
        if not r['flags']['removed']:
            check(r['pred']['redacted']==r['pred']['aligned'],'deletion')
        check(r['source']['given']['document'],'given position')
        for v in r['source'].values():
            check(v['document'] or not (v['thirty'] or v['majority']),'intersection')
    check_gate(rows,report)
    for name0,group in (('all',rows),('balanced',[r for r in rows if r['part']=='balanced'])):
        z=report['retrieval'][name0]
        for k in ('literal','topic'):
            check(z['order'][k]==[sum(r['rank'][k] in range(1,a+1) for r in group)
                                       for a in (1,5,14,40)],'rank depth')
        for v,stats in z['views'].items():
            for k in ('document','thirty','majority'):
                check(stats[k]==sum(r['source'][v][k] for r in group),'citation hits')
    return {r['id']:r for r in rows}


def choice():
    dev=read('selection')
    caps=[min(limit,dev['raw']['aligned']['D'][k],dev['raw']['literal']['D'][k])
          for limit,k in zip([14,21,35,14,21],DIRECTION)]
    settings=dev['configurations']
    check(len(settings)==80,'grid size')
    def cost(r):
        z=r['counts']
        over=[max(0,z[k]-cap) for cap,k in zip(caps,DIRECTION)]
        return max(over),sum(over),-z['correct'],-z['unknown_kept'],z['strict']+z['extra_strict'],r['index']
    check(min(settings,key=cost)==dev['winner'] and
          sum(not cost(r)[0] for r in settings)==dev['eligible'],'selection')
    return dev['winner']['settings']['model']

def numbers():
    items=read('numbers')
    stats=read('number_statistics')
    records=items['records']
    check(len(records)==184 and len(items['early'])==128,'bulletin counts')
    for group,b in stats.items():
        selected=[r for r in records if group in ('overall',str(r['year']),r['series'])]
        check(len(selected)==b['slots'] and sum(r['availability']=='ok' for r in selected)==b['eligible'],
              'ONS eligibility')
        for v in ('original','changed'):
            use=[r for r in selected if v in r.get('views',{})]
            for r in use:
                for view,z in r['views'][v].items():
                    gone={'no_now':'now','no_then':'then'}.get(view)
                    if v=='original':
                        expected='U' if gone else 'S'
                    else:
                        expected='U' if gone==r['which'] else 'R'
                    check(z['truth']==expected,'conditional edit')
            def verify(rows,scores):
                for k,z in scores.items():
                    n=len(rows)
                    counts=Counter(t['output'][k] for t in rows)
                    check(n==z['n'] and all(counts[v]==z[v] for v in 'SRUI'),'numbers population')
                    for metric,total in [('correct',sum(t['output'][k]==t['truth'] for t in rows)),
                          ('stopped',sum(t['output'][k]=='U'==t['truth'] for t in rows)),
                          ('strict',sum(t['output'][k]=='S' and t['truth']=='R' for t in rows))]:
                        check(z[metric]==total,'numbers '+metric)
            for view in ('full','basis','no_now','no_then'):
                verify([r['views'][v][view] for r in use],b[v][view])
            if v=='changed':
                for val,field in (('U','contradiction_removed'),('R','contradiction_visible')):
                    verify([r['views'][v][m] for r in use for m in ('no_then','no_now')
                            if r['views'][v][m]['truth']==val],b[v][field])
    return len(records)


def evidence(name,ledger):
    g=read('evidence')[name]
    subset=g['rows']
    check(len(subset)==len(set(r['id'] for r in subset))==72,'second reading')
    check(Counter((r['part'],r['truth']) for r in subset)=={
        ('balanced','S'):24,('balanced','R'):24,('risk','R'):12,('unknown','U'):12},'review strata')
    paired=Counter()
    for rec in subset:
        j=rec['id']
        q=ledger[j]
        check(rec['part']==q['part'] and rec['truth']==q['truth'],'review join')
        if q['part']=='balanced':
            paired[q['pair']]+=1
        for k,item in rec['views'].items():
            check(sum(item[z] for z in ['s','r','u','c'])==rec['facts'],'atomic denominator')
            y='R' if item['r'] else 'S' if item['s']==rec['facts'] else 'U'
            check(y==item['evidence'],'evidence aggregation')
            if k in q['pred']:
                check(all(q['pred'][k][a]==t for a,t in item['output'].items()),'model join')
    check(len(paired)==24 and set(paired.values())=={2},'complete review pairs')
    for group,table in g['statistics']['groups'].items():
        use=[r for r in subset if ('extra' if r['part']=='risk' else r['part'])==group or
             (r['part']=='balanced' and {'R':'false','S':'true'}[r['truth']]==group)]
        for v,t in table.items():
            check(t['n']==len(use),'review denominator')
            seen=[r['views'][v] for r in use]
            check(t['covered']==sum(r['r']+r['s'] for r in seen),'confirmed facts')
            check(t['decisive']==sum(r['evidence']!='U' for r in seen),'sufficiency')
            for method,a in t['output'].items():
                check(a['with_evidence']==sum(x['output'][method]==x['evidence']!='U' for x in seen),
                      'judgement with evidence')
                check(a['stopped']==sum(x['output'][method]=='U'==x['evidence'] for x in seen),
                      'missing evidence')
    return len(subset)


def csv_rows():
    import csv
    with (OUT/'scores.csv').open('r',encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    check(len(rows)==182,'CSV rows')
    check(Counter(q['acceptance_role'] for q in rows)=={'candidate':2,'comparator':4,'diagnostic':176},
          'CSV role')
    for n in ('recent','earlier'):
        data=read(n)
        block=[r for r in rows if r['cohort']==n]
        check(len({(t['material'],t['system']) for t in block})==91,'CSV unique entries')
        for r in block:
            z=ledger(data,r['material']+'.'+r['system'])[0]
            check(all(int(r[k])==v for k,v in z.items() if k!='matrix'),'CSV statistic')


def atomic():
    table=read('atomic')
    linkage=read('evidence')
    for n,items in table.items():
        ix={r['id']:r for r in linkage[n]['rows']}
        check(set(ix)=={t['id'] for t in items} and len(items)==72,'atomic review IDs')
        for record in items:
            meta=ix[record['id']]
            x=record['extraction']
            check(x['required']==meta['facts'] and 0<=x['complete']<=x['individual']<=
                  x['found']<=x['required'] and x['complete']<=x['kept']<=x['found'],'facts')
            check(0<=x['repeated']<=x['located']<=x['proposals'],'quote counts')
            check(x['usable']==(x['parsed'] and x['finished'] and x['proposals']>0
                                 and x['located']==x['proposals']),'fallback')
            check(x['mean_lp'] is None or x['mean_lp']<=.00001,'average token log probability')
            for name in ('aligned','given'):
                arm=record[name]
                check(arm['whole']==meta['views'][name]['output'],'atomic comparison')
                for title,byfact in arm['by_fact'].items():
                    vote='R' if 'R' in byfact else 'I' if 'I' in byfact else ('U' if 'U' in byfact else 'S')
                    check(len(byfact)==x['required'] and vote==arm['listed'][title],'join decision')
                if not x['usable']:
                    check(arm['whole']==arm['auto'],'unjustified fallback')


def negative_controls():
    key=read('selection')['winner']['settings']['t']
    by=read('probe')['groups']
    for name in ('recent','earlier'):
        source={r['id']:r for r in read(name) if r['part']=='balanced'}
        items=by[name]['rows']
        check(len(items)==400 and {r['id'] for r in items}==set(source),'probe coverage')
        expected={'prompt','format','cue','body','trim','trim_train','proper','recipient','donor'}
        check(set(by[name]['statistics'])==expected,'probe methods')
        for row in items:
            q=source[row['id']]
            check(q['pair']==row['pair'] and q['truth']==row['truth'] and
                  pred(q,'aligned.X')==row['x'],'probe row')
            check(set(row['values'])==set(row['directions'])==expected,'probe inputs')
            for k,val in row['values'].items():
                bound=key if k in ('proper','recipient','donor') else 0.
                check(row['directions'][k]==('S' if val>=bound else 'R'),'direction in probe')
        for k,t in by[name]['statistics'].items():
            v=Counter((r['truth'],r['directions'][k]) for r in items)
            check(t['correct']==v['S','S']+v['R','R'] and t['n']==400 and
                  t['strict']==v['R','S'] and t['fp']==v['S','R'],'probe matrix')
            check(t['both_wrong']==sum(r['x']==r['directions'][k]!=r['truth'] for r in items),'shared errors')
            gains=defaultdict(int)
            for r in items:
                gains[r['pair']]+=int(r['truth']==r['directions'][k])
            check(sorted(gains)==list(range(1,201)),'probe pairs')
            x=np.array([gains[i] for i in sorted(gains)])
            rng=np.random.Generator(np.random.PCG64(42))
            totals=np.concatenate([x[rng.integers(0,200,(100,200),dtype=np.int32)].sum(1) for _ in range(100)])
            for limit,ref in zip(limits(totals),t['bands'],strict=True):
                cmp(limit,ref,'Probe intervals')


def abstention():
    cfg=read('selection')['winner']['settings']
    data=read('stopping')
    for name in ('cal','recent','earlier'):
        x=data[name]
        rows=x['rows']
        check(len(rows)==(520 if name=='cal' else 720),'stopping sample')
        holdout=name!='cal'
        source={r['id']:r for r in read(name)} if holdout else {}
        counts=Counter()
        for r in rows:
            y=r['label']
            a,u=r['support'],r['neutral']
            check(0<=a<=1 and 0<=u<=1,'score range')
            v='S' if a>=cfg['t'] else 'R'
            if not r['open'] or u>=cfg['neutral'] or abs(a-cfg['t'])<cfg['gap']-1.e-12:
                v='U'
            counts[(y,v)]+=1
            if holdout:
                t=source[r['id']]
                check(pred(t,'aligned.X')==v and y==('E' if t['part']=='risk' else t['truth']),'X replay')
        check(counts['U','U']==x['x']['unknown_kept'] and
              counts['R','R']+counts['S','S']==x['x']['correct'],'stopping recheck')
        for mode,g in x['counts'].items():
            required,limits=g['required'],g['limits']
            if holdout and mode=='strict':
                report=read(name+'_statistics')['gate']
                check(limits==report['limits'] and required==report['required'],'goal counts')
            for arm in ('fixed','all'):
                d=g[arm]
                best=d['correct']
                for k,threshold in x['targets'].items():
                    possible=best[k] is not None and best[k]>=required
                    check(possible==(d['retained'] is not None and d['retained']>=threshold),
                          'Envelope consistency')
                if holdout and arm=='fixed' and mode=='strict':
                    check(best['none']==read('ranking')[name]['fixed']['best'],'Fixed envelope')


def main():
    title=choice()
    print('Chosen classifier',title)
    for name in ('recent','earlier'):
        data=news(name,title)
        print(name,len(data),'news rows,',evidence(name,data),'second readings')
    print(numbers(),'numeric slots, 128 transfer slots')
    csv_rows()
    atomic()
    negative_controls()
    abstention()
    print('Public replay OK')


if __name__=='__main__':
    main()
