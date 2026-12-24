"""Descriptive ceilings for an already measured direction score. No parameter export."""
import argparse
import itertools
import math
from .core import RUN,OUT,bind,read,require,sha,save,stamp,labels,keyed
from .apply import predictions,frozen
from .candidate import GATES,blocked,components,choose
from .assessment import totals,caps
from .news_eval import DATASETS

ROOT=RUN/'ceilings'
POLICIES=('free',*GATES)
FILES=['grounding_study/'+s+'.py' for s in (
    'ceilings','apply','assessment','news_eval','candidate')]


def protocol(write):
    p=ROOT/'plan.json'
    if write and not p.exists():
        require(all(not (RUN/'predictions'/(name+'.json')).exists() for name in DATASETS),
                'Late disclosure of test access')
    return stamp(p,dict(code=bind(FILES),method=sha(RUN/'method/plan.json'),
                text=sha(OUT/'CEILINGS.md'),policies=list(POLICIES)),write)


def prepare(name):
    root=RUN/'comparisons'
    lock=read(root/(name+'.lock.json'))
    src=root/(name+'.json')
    pred,digest=predictions(name)
    require(lock['payload']==sha(src) and lock['reading']==digest,'Unsealed source comparison')
    _,cfg,receipt=frozen()
    require(lock['model']==receipt,'Wrong scoring system')
    index=keyed(labels(name))
    records=[]
    for r in read(src)['rows']:
        p=pred[index[r['id']]['cases']['focus']]
        q=dict(p,reference=p['answer'])
        score=components(q)['X']
        require(score==r['z']['focus'] and choose(q,cfg)==r['votes']['focus']['X']
                and math.isfinite(score),'Direction score changed')
        keep=['free']+[g for g in GATES if not blocked(q,g)]
        records.append(dict(truth=r['truth'],panel=r['panel'],score=score,keep=keep,
                     d=[r['votes'][k]['D'] for k in ('lex','focus')]))
    return records,cfg['gate'],sha(root/(name+'.lock.json'))


def criteria(rows,joint):
    out={}
    for name in ('balanced','risk'):
        data=[r for r in rows if r['panel']==name]
        truth=[r['truth'] for r in data]
        require(len(data)>0 and set(truth)==({'S','R'} if name=='balanced' else {'R'}),
                'Missing or invalid truth')
        refs=[totals(truth,[r['d'][i] for r in data]) for i in (0,1)]
        n=truth.count('R')
        yes=truth.count('S')
        if not joint:
            refs=[totals(truth,['R' if y=='S' else 'S' for y in truth])]
        lim=caps(refs)
        out[name]=dict(r=n,s=yes,**lim)
        if yes:
            target=len(data)*80//100+1
            if joint:
                target=max(target,max(t['correct'] for t in refs)+(len(data)*5+99)//100)
            out[name]['target']=target
    return out


def levels(rows,policy):
    require(policy in POLICIES,'Unknown evidence gate')
    data=[r for r in rows if policy in r['keep']]
    require(all(math.isfinite(r['score']) for r in data),'Non-finite score')
    data.sort(key=lambda r:r['score'])
    counts=[0,0,0]
    table=[tuple(counts)]
    for _,g in itertools.groupby(data,key=lambda r:r['score']):
        for r in g:
            j=2 if r['panel']=='risk' else int(r['truth']=='S')
            counts[j]+=1
        table.append(tuple(counts))
    return table


def scan(table,limits):
    """Prefix = R, middle = U, suffix = S. An inactive row always returns U."""
    a,b=limits['balanced'],limits['risk']
    r,s,q=table[-1]
    n=a['r']+a['s']
    require(0<=r<=a['r'] and 0<=s<=a['s'] and 0<=q<=b['r'],'Bad cut table')
    max_hits=0
    max_at_fp=0
    min_fp=None
    min_fp_both=None
    capped=None
    joint=None
    best_main=n
    best=n+b['r']
    passed=0
    both=0
    tested=0
    for i,(rr,fp,qr) in enumerate(table):
        miss=a['r']-rr
        other=b['r']-qr
        if fp<=a['fp']:
            max_at_fp=max(max_at_fp,rr)
        if miss<=a['missed']:
            if min_fp is None:
                min_fp=fp
            if other<=b['missed'] and min_fp_both is None:
                min_fp_both=fp
        for j in range(i,len(table)):
            rlow,slow,qlow=table[j]
            bad=r-rlow
            extra=q-qlow
            hit=rr+s-slow
            max_hits=max(max_hits,hit)
            tested+=1
            main=max(miss-a['missed'],bad-a['strict'],0)+max(0,fp-a['fp'])
            risk=max(other-b['missed'],extra-b['strict'],0)
            edits=max(main,a['target']-hit)
            best_main=min(best_main,edits)
            best=min(best,edits+risk)
            if not main:
                capped=hit if capped is None else max(capped,hit)
                passed+=int(hit>=a['target'])
                if not risk:
                    joint=hit if joint is None else max(joint,hit)
                    both+=int(hit>=a['target'])
    return dict(eligible=dict(s=s,r=r,extra=q),threshold_pairs=tested,
        perfect_points_main=passed,perfect_points_joint=both,unrestricted=max_hits,
        correct_at_main_caps=capped,correct_at_both_caps=joint,detected_at_fp=max_at_fp,
        min_fp_for_detection=min_fp,min_fp_for_both=min_fp_both,
        min_corrections_main=best_main,min_corrections_joint=best)


def summarize(rows):
    result={}
    for mode in ['absolute','joint']:
        lim=criteria(rows,mode=='joint')
        results={k:scan(levels(rows,k),lim) for k in POLICIES}
        result[mode]=dict(limits=lim,policies=results,
            min_corrections=min(v['min_corrections_joint'] for v in results.values()),
            feasible=any(v['perfect_points_joint'] for v in results.values()))
    return result


def report(name,write):
    registered=protocol(False)
    require(name in DATASETS,'Wrong group')
    rows,gate,source=prepare(name)
    require(len(rows)==600,'Incomplete news comparison')
    table=summarize(rows)
    for v in table.values():
        for d in v['policies'].values():
            require((d['min_corrections_joint']==0)==bool(d['perfect_points_joint'])
                and (d['min_corrections_main']==0)==bool(d['perfect_points_main']),
                'Point feasibility inconsistent')
    print(name,'min. corrections, absolute/joint:',
          table['absolute']['min_corrections'],table['joint']['min_corrections'],flush=True)
    payload=save(ROOT/(name+'.json'),dict(chosen=gate,**table),write)
    return stamp(ROOT/(name+'.lock.json'),dict(plan=registered,source=source,payload=payload),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('plan','check','seal','verify'))
    cli.add_argument('groups',nargs='*')
    args=cli.parse_args()
    if args.verb in ('plan','check'):
        print(protocol(args.verb=='plan'))
    else:
        require(args.groups,'Choose at least one comparison')
        for name in args.groups:
            print(report(name,args.verb=='seal'))
