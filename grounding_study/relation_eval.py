"""Test relation direction with controlled evidence or statement changes."""
import argparse
from collections import Counter,defaultdict
from itertools import product

from .core import (RUN,labels,keyed,require,metadata,read,sha,save,stamp,bind,object_sha)
from .candidate import READERS,TRIALS,variants
from .apply import predictions,frozen
from .assessment import totals
from .controlled import AXES,SCENES,NUMERIC

FILES=['grounding_study/'+v+'.py' for v in ('relation_eval','assessment','candidate','apply')]
METHODS=READERS+TRIALS


def combine(data,pred):
    use=set()
    merged=[]
    for r in data:
        require(set(r['cases'])==set(r['truth']),'Missing condition')
        record={k:v for k,v in r.items() if k in
                ('id','group','axis','kind','truth','i','word','above','edge')}
        record['votes']={}
        for k,v in r['cases'].items():
            require(v not in use and tuple(pred[v]['answer'])==METHODS,'Control collision')
            use.add(v)
            record['votes'][k]=pred[v]['answer']
        merged.append(record)
    require(set(pred)==use,'Unmatched packet')
    return merged


def by_event(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['group']].append(r)
    return list(groups.values())


def tally(pairs):
    return totals([v[0] for v in pairs],[v[1] for v in pairs])


def cell(r,k,m):
    return (r['truth'][k],r['votes'][k][m])


def pair_stats(pairs,opposite=True):
    marks=Counter()
    for (a,x),(b,y) in pairs:
        require((a!=b)==opposite,'Wrong intervention type')
        marks['n']+=1
        marks['changed']+=int(x!=y)
        marks['both']+=int(x==a and y==b)
        marks['neither']+=int(x!=a and y!=b)
        marks['both_reversed']+=int(opposite and x==b and y==a)
        marks['same_support']+=int(x==y=='S')
        marks['same_refute']+=int(x==y=='R')
        marks['same_insufficient']+=int(x==y=='U')
        marks['first_only']+=int(x==a and y!=b)
        marks['second_only']+=int(x!=a and y==b)
    require(marks['n'] and marks['n']==sum(marks[k] for k in ('both','neither','first_only','second_only')),
            'Pair denominator')
    return dict(marks)


def quartets(rows,m):
    claims=[]
    passages=[]
    cells=[]
    counts=Counter()
    for group in by_event(rows):
        require(len(group)==2 and {r['i'] for r in group}=={0,1},'Not a quartet')
        ordered=sorted(group,key=lambda r:r['i'])
        table=[[cell(r,k,m) for k in ('a','b')] for r in ordered]
        claims.extend(table)
        passages.extend(zip(*table))
        values=[u for row in table for u in row]
        require(Counter(k for k,v in values) in ({'S':2,'U':2},{'S':2,'R':2}),
                'Wrong corner labels')
        cells.extend(values)
        counts[sum(v==k for k,v in values)]+=1
    return dict(groups=len(cells)//4,perfect=counts[4],histogram={str(i):counts[i] for i in range(5)},
                summary=tally(cells),evidence_changed=pair_stats(claims),
                claim_changed=pair_stats(passages))


def crossed(rows,m):
    return {k:quartets([r for r in rows if r['kind'] in use],m)
            for k,use in [('conflict',('quantified','other')),('missing',('missing',)),
                          ('quantified',('quantified',)),('other',('other',))]}


def number_set(rows,m):
    require(all(set(r['votes'])==set(NUMERIC) for r in rows),'Missing numerical view')
    out={}
    for label,end in [('single',''),('first','_first'),('last','_last')]:
        pairs=[[cell(r,k+end,m) for k in ('high','low')] for r in rows]
        out[label]=dict(summary=tally([v for row in pairs for v in row]),together=pair_stats(pairs))
    out['wrong_scope']=tally([cell(r,k,m) for r in rows for k in ('off_high','off_low')])
    out['order']=pair_stats([(cell(r,k+'_first',m),cell(r,k+'_last',m))
                             for r in rows for k in ('high','low')],False)
    out['distractor']=pair_stats([(cell(r,k,m),cell(r,k+end,m))
                                for r in rows for k in ('high','low') for end in ('_first','_last')],False)
    return out


def numeric(rows,m):
    result={'all':number_set(rows,m)}
    for key in AXES:
        data=[r for r in rows if r['axis']==key]
        require(len(data)==24,'Missing numeric cases')
        result[key]=number_set(data,m)
        result[key]['complements']=pair_stats([
            (cell(a,k,m),cell(b,k,m)) for a,b in by_event(data) for k in ('high','low')])
        result[key]['perfect']=sum(all(a==b for r in pair for a,b in
                            (cell(r,k,m) for k in ('high','low'))) for pair in by_event(data))
        result[key]['joint_perfect']=sum(all(a==b for r in pair for a,b in
                          (cell(r,k,m) for k in NUMERIC)) for pair in by_event(data))
    for name,pick in [('edge',lambda r:r['edge']),('separate',lambda r:not r['edge']),
                      ('above',lambda r:r['above']),('below',lambda r:not r['above'])]:
        subset=[r for r in rows if pick(r)]
        result[name]=number_set(subset,m)
        result[name]['high']=tally([cell(r,'high',m) for r in subset])
    return result


def speech(rows,m):
    require(len(rows)==48 and all(set(r['votes'])==set(SCENES) for r in rows),
            'Missing speech view')
    out={}
    for dim,first,second in [('quote','say','was'),('record','was','say')]:
        sample=[r for r in rows if r['axis']==dim]
        require(len(sample)==24,'Attribution selection')
        part={}
        for section,prefix in [('right',first),('wrong',second)]:
            cases=[cell(r,prefix+'_'+word,m) for r in sample for word in ('open','closed')]
            part[section]=tally(cases)
        for section,views in [('agreement',('oo','cc')),('opposite',('oc','co'))]:
            pairs=[[cell(r,k+j,m) for j in ('','_reverse')] for r in sample for k in views]
            part[section]=dict(forward=tally([x[0] for x in pairs]),reverse=tally([x[1] for x in pairs]),
                               order=pair_stats(pairs,False))
        out[dim]=part
    for name,end in [('chronological',''),('reversed','_reverse')]:
        pairs=[]
        for group in by_event(rows):
            require(len(group)==4,'Need four probes per briefing')
            bundle={(r['word'],r['axis']):r for r in group}
            for word,k in product(('open','closed'),('oc','co')):
                pairs.append(tuple(cell(bundle[word,axis],k+end,m) for axis in ('quote','record')))
        out[name]=pair_stats(pairs)
    return out


def evaluate(name,write):
    _,cfg,declared=frozen()
    if name=='cross_dev':
        source=RUN/'method/development.json'
        require(sha(source)==read(RUN/'method/selected.json')['scores'],'Development inputs changed')
        pred=keyed([dict(id=r['id'],answer=variants(r,cfg)) for r in read(source)['dev']])
        dig=sha(source)
    else:
        pred,dig=predictions(name)
    samples=combine(labels(name),pred)
    process={'numeric':numeric,'speech':speech,'cross_test':crossed,'cross_dev':crossed}[name]
    if name.startswith('cross'):
        require(len(samples)==(400 if name=='cross_test' else 216),'Quartet count changed')
    result={k:process(samples,k) for k in METHODS}
    path=RUN/'comparisons'/(name+'.json')
    body=save(path,dict(summary=result,rows=samples),write)
    for k in (*READERS,'X'):
        r=result[k]
        if name.startswith('cross'):
            z=[r[c]['perfect'] for c in ('conflict','missing')]
        elif name=='numeric':
            z=[r['all'][c]['together']['both'] for c in ('single','first','last')]
        else:
            z=[r[c]['both'] for c in ('chronological','reversed')]
        print(name,k,z,flush=True)
    return stamp(path.with_suffix('.lock.json'),dict(code=bind(FILES),payload=body,
                 data=metadata(name)[1],selected=declared,readings=dig),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('seal','verify'))
    cli.add_argument('panel',nargs='+',choices=('numeric','speech','cross_test','cross_dev'))
    args=cli.parse_args()
    for p in args.panel:
        print(evaluate(p,args.verb=='seal'),flush=True)
