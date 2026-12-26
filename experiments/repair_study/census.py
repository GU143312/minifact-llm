"""A and J for every main pair, keeping the two blind reading designs separate.

All computations here are explanatory. In particular, decisions changed to
'U' below are diagnostics, not new candidates or replacements for the ledger.
"""
from argparse import ArgumentParser
from collections import Counter
from record_study import metrics as m
from record_study.census import locator
from . import complete,ledger,predict,sample,views,material,support
from .outcome import X,Y,JA
from .shared import OUT,GROUPS,code,need,save,sha,stamp,locked,keyed,read

PROTOCOL=OUT/'CENSUS_PLAN.md'
FILES=('census.py','complete.py','ledger.py','support.py','outcome.py','predict.py','views.py',
       'sample.py','material.py','record_study/census.py','record_study/metrics.py')
OBSERVED={X:'A',JA:'A',Y:'J'}
KINDS=('grounded','unclear','opposite')
DELTA=('correct','true_correct','false_correct','fp','strict','missed','true_u','false_u')


def count(rows,func):
    out=Counter()
    for r in rows:
        y,p=r['truth'],func(r)
        need(y in ('S','R') and p in ('S','R','U','I'),'Score only main cases')
        out[y+p]+=1
    ns=sum(v for k,v in out.items() if k[0]=='S')
    nr=len(rows)-ns
    return dict(n=len(rows),s=ns,r=nr,correct=out['SS']+out['RR'],
        true_correct=out['SS'],false_correct=out['RR'],fp=out['SR'],
        strict=out['RS'],missed=nr-out['RR'],true_u=out['SU']+out['SI'],false_u=out['RU']+out['RI'])


def align(rows):
    return {'S':[r for r in rows if r['truth']=='S'],'R':[r for r in rows if r['truth']=='R']}


def label(r,side,field='answer'):
    return r['read'][side][field]


def match(r,side):
    v=label(r,side)
    return 'grounded' if v==r['truth'] else 'unclear' if v=='U' else 'opposite'


def decompose(rows,arm,side):
    def pick(r):
        return m.decision(r,arm)
    a=count(rows,pick)
    parts={}
    for k in KINDS:
        items=[r for r in rows if match(r,side)==k]
        parts[k]=count(items,pick)
    need(all(sum(b[t] for b in parts.values())==v for t,v in a.items()),'Non-partition')
    breakdown={}
    for k,tagset in [('clear','SR'),('time','TD'),('other','AENVPC')]:
        part=[r for r in rows if label(r,side,'tag') in tagset]
        breakdown[k]=count(part,pick)
    need(all(sum(b[t] for b in breakdown.values())==v for t,v in a.items()),'Missing gap')
    mistakes={}
    for name,fn in [('fp',lambda y,v:y=='S' and v=='R'),
                    ('strict',lambda y,v:y=='R' and v=='S'),
                    ('missed',lambda y,v:y=='R' and v!='R')]:
        by_tag=Counter(label(r,side,'tag') for r in rows if fn(r['truth'],pick(r)))
        need(sum(by_tag.values())==a[name],'Missing error tag')
        mistakes[name]=dict(sorted(by_tag.items()))
    pauses={}
    for blocked in ('R','S','SR'):
        def stop(r):
            v=pick(r)
            return 'U' if v in blocked and v!=label(r,side) else v
        pauses[blocked]=dict(stopped=sum(pick(r)!=stop(r) for r in rows),**count(rows,stop))
    return dict(total=a,basis=parts,gaps=breakdown,mistakes=mistakes,pauses=pauses)

def paired(rows,source):
    def movement(part):
        diff=support.differential(part,'A','J',source,Y)
        tab=Counter(label(r,'A')+label(r,'J') for r in part)
        for k,v in diff.items():
            v['already_correct']=v['before']-v['broken']
            v['still_wrong']=v['n']-v['before']-v['fixed']
            need(v['after']==v['already_correct']+v['fixed'] and
                 min(v['already_correct'],v['still_wrong'])>=0,'Inconsistent corrections')
        return dict(n=len(part),reading={x+y:tab[x+y] for x in 'SRU' for y in 'SRU'},cells=diff)
    return {k:movement(part) for k,part in align(rows).items()}


def scenario(rows,side):
    out={}
    for kind in ('answer','assumed'):
        a=count(rows,lambda r:label(r,side,kind))
        # Floor 0.15 of refuted examples; the full panel has 200.
        limit=3*a['r']//20
        out[kind]=dict(**a,required=a['r']-limit,margin=limit-a['missed'],
                       unsupported_to_recover=max(0,a['missed']-limit),
                       remaining_allowance=max(0,limit-a['missed']))
    return out


def compare(rows):
    pairs=m.pair_order(rows)
    matrices={arm:decompose(rows,arm,s) for arm,s in OBSERVED.items()}
    effects={}
    for b in (X,JA):
        left=matrices[b]
        right=matrices[Y]
        changes={k:{t:right['basis'][k][t]-left['basis'][k][t] for t in DELTA} for k in KINDS}
        need(all(sum(v[t] for v in changes.values())==right['total'][t]-left['total'][t] for t in DELTA),
             'Cannot attribute arithmetic change')
        effects[b]=dict(changes=changes,against=paired(rows,b))
    return dict(pairs=len(pairs),models=matrices,evidence={s:scenario(rows,s) for s in 'AJ'},effects=effects)


def order(rows):
    result={}
    for side in 'AJ':
        chosen=[r for r in rows if label(r,side,'round')=='first']
        pairs=m.pair_order(chosen)
        need(len(pairs)==60,'Split a pair across reading orders')
        dist={}
        for name,part in [('both',pairs),('true',[(x,) for x,y in pairs]),('false',[(y,) for x,y in pairs])]:
            gains=Counter()
            for pair in part:
                diff=sum(int(label(r,'J')==r['truth'])-int(label(r,'A')==r['truth']) for r in pair)
                gains[str(diff)]+=1
            dist[name]={str(k):gains[str(k)] for k in range(-2,3)}
        result[side]=dict(pairs=len(pairs),match_change=dist,
                          evidence={s:scenario(chosen,s) for s in 'AJ'})
    repeat=[r for r in rows if 'repeat' in r['read']]
    need(len(repeat)==24,'Wrong number of embedded repeats')
    measured={}
    for side in 'AJ':
        part=[r for r in repeat if label(r,'repeat','side')==side]
        need(len(part)==12 and all(label(r,side,'round')=='first' for r in part),'Wrong repeat')
        table={k:support.cross(part,lambda r:label(r,side,k),lambda r:label(r,'repeat',k))
               for k in ('answer','tag')}
        measured[side]=dict(n=len(part),same=sum(label(r,side)==label(r,'repeat') for r in part),**table)
    return dict(first=result,repeat=measured)

def merge(rows,additional):
    """Attach only unseen rows; never use the embedded repeats as fresh observations."""
    main=m.subset(rows)
    old=[r for r in main if r['read'] is not None]
    unseen=[r for r in main if r['read'] is None]
    need(len(old)==160 and len(main)==400 and keyed(unseen).keys()==keyed(additional).keys(),
         'Incomplete or overlapping main readings')
    data=keyed(additional)
    added=[dict(r,read=data[r['id']]['read']) for r in unseen]
    need(all(set(r['read']) in ({'A','J'},{'A','J','repeat'}) and
             {label(r,s,'round') for s in 'AJ'}==set(complete.STEPS) and
             all(label(r,s,'side')==s for s in 'AJ') for r in added),'Mixed complementary panels')
    return old,added


def extend(name,rows,notes):
    ref,sig=sample.get(name,True)
    ids=keyed(ref)
    routes=locator(ids)
    raw=keyed(rows)
    packets={s:views.select(name,s)[0] for s in 'AJ'}
    identity,origin=material.rows(name)
    fresh=[]
    for uid,(j,pair) in routes.items():
        r=raw[j]
        need((r['pair'],r['truth'],r['part'])==(pair,ids[uid]['truth'],ids[uid]['part']),'Join mismatch')
        expected=bool(pair and r['read'] is None)
        need((uid in notes)==expected,'Overlapping sample or non-main result')
        if expected:
            obs=ledger.notes(uid,notes[uid],packets,identity[uid],name)
            fresh.append(dict(id=j,read=obs))
    old,new=merge(rows,fresh)
    observations=[v for r in fresh for v in r['read'].values()]
    totals=dict(n=len(observations),citations=sum(v['quotes'] for v in observations),
                masked=sum(v['masked'] for v in observations))
    return dict(additional=fresh,observations=totals,order=order(new),
                original=compare(old),supplement=compare(new),full=compare(old+new)),dict(sample=sig,material=origin)


def run(make):
    seal=predict.barrier()
    panels,news=ledger.tables()
    notes,reads=complete.notes()
    out={}
    ref={}
    for n in GROUPS:
        out[n],ref[n]=extend(n,panels[n],notes)
    body=save(OUT/'census.json',out,make)
    return stamp(ledger.HERE/'census.json',dict(code=code(*FILES),parent=news,readings=reads,seal=seal,
                 inputs=ref,rules=sha(PROTOCOL),output=body),make)


def tables():
    data,digest=locked(ledger.HERE/'census.json')
    path=OUT/'census.json'
    need(sha(path)==data['output'] and data['rules']==sha(PROTOCOL),'Changed supplemental audit')
    return read(path),digest


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
