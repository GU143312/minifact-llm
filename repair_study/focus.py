"""Prospective explanations for the fixed comparison. Does a salient phrase help?

All text, token IDs and character coordinates are read locally. The public output
contains only anonymous counts and log probabilities.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import math
from statistics import median
from record_study import census
from . import (ledger,blind,material,evidence,salience,numbers,numeric,predict,
               continuation,views,features,sample)
from .shared import GROUPS,OUT,need,code,stamp,read,save,sha,key,keyed

PLAN=OUT/'FOCUS_PLAN.md'
FILES=('focus.py','ledger.py','blind.py','material.py','evidence.py','salience.py','numbers.py',
       'numeric.py','continuation.py','views.py','features.py','predict.py','sample.py',
       'record_study/census.py')


def avg(values):
    return round(math.fsum(values)/len(values),8) if len(values) else None


def locations(text,anchors,offsets):
    """Mark token overlaps without counting repeated or intersecting slots twice."""
    indices=[]
    for r in anchors:
        i,j=r['start'],r['end']
        need(r['section']==0 and 0<=i<j<=len(text) and r['quote']==text[i:j],'Bad key point')
        terms={k for k,(a,b) in enumerate(offsets) if a<j and b>i}
        need(terms,'No token at key point')
        indices.append(terms)
    need(indices,'Missing review')
    manual=set.union(*indices)
    chars={i for x in anchors for i in range(x['start'],x['end'])}
    tags=salience.masks(text,[],offsets)
    kinds=('date','quantity','number','qualification')
    automatic={k:{i for i,x in enumerate(tags[k]) if x} for k in kinds}
    marked=set.union(*automatic.values())
    need(marked=={i for i,v in enumerate(tags['remainder']) if not v},'Rule inconsistency')
    data=dict(anchors=len(indices),chars=len(chars),words=len(offsets),marked=len(marked),
              manual=len(manual),both=len(manual&marked),complete=sum(idx<=marked for idx in indices),
              missed=sum(idx.isdisjoint(marked) for idx in indices),
              **{k:sum(not idx.isdisjoint(v) for idx in indices) for k,v in automatic.items()})
    return manual,data


def exact(phrases,parts):
    return {j for j,p in enumerate(phrases) if any(p['quote'] in t for t in parts)}


def likelihood(record,mask):
    return dict(n=len(mask),**{k:round(math.fsum(record[k][i] for i in mask),9)
                for k in ('empty','given')})


def common(a,b):
    return all(a[k]==b[k] for k in ('empty','offsets','tokens')) and a['contexts'][0]==b['contexts'][0]


def row(label,q,spans,pack,tracks,local):
    t=tracks['J']
    need(all(common(t,x) for x in tracks.values()),'Changed token or no-context log probability')
    manual,stats=locations(q,spans,t['offsets'])
    need(local['read']['Q']['anchors']==stats['anchors'] and
         local['qa']['critical']==stats['marked'] and local['qa']['n']==stats['words'],
         'Reading alignment')
    subsets={'focus':sorted(manual),'other':sorted(set(range(stats['words']))-manual)}
    parts={s:[r['text'] for r in evidence.split(pack[s])] for s in 'AC'}
    present={s:exact(spans,parts[s]) for s in 'AC'}
    present['J']=present['A']|present['C']
    values={k:{s:likelihood(z,idx) for s,z in tracks.items()} for k,idx in subsets.items()}
    return dict(id=label,coverage=stats,
                hits={k:len(v) for k,v in present.items()},scores=values)


def by_statement(rows,cross):
    totals={}
    if rows:
        totals={k:sum(r['coverage'][k] for r in rows) for k in rows[0]['coverage']}
    surface={}
    for s in 'ACJ':
        counts=Counter()
        for r in rows:
            n=r['hits'][s]
            label='none' if not n else 'full' if n==r['coverage']['anchors'] else 'some'
            t=cross[r['id']]['read'][s]['answer']
            counts[label+'_'+t]+=1
        surface[s]=dict(matched=sum(r['hits'][s] for r in rows),cases=dict(sorted(counts.items())))
    outcome={}
    for key in ('focus','other'):
        use=[r['scores'][key] for r in rows if r['scores'][key]['A']['n']]
        n=sum(r['A']['n'] for r in use)
        columns={}
        for label in ('empty','A','C','J','diff'):
            def value(r):
                if label=='empty':
                    return r['A']['empty']
                if label=='diff':
                    return r['J']['given']-r['A']['given']
                return r[label]['given']
            columns[label]=dict(sentence=avg([value(r)/r['A']['n'] for r in use]),
                token=round(math.fsum(value(r) for r in use)/n,8) if n else None)
        outcome[key]=dict(n=len(use),words=n,**columns)
    return dict(n=len(rows),all_marked=sum(r['coverage']['complete']==r['coverage']['anchors']
                for r in rows),none_marked=sum(not r['coverage']['both'] for r in rows),
                counts=totals,found=surface,logprob=outcome)


def sections(rows,local):
    groups={'all':rows}
    for title,part,truth in [('main','balanced',None),('positive','balanced','S'),
            ('negative','balanced','R'),('extra','risk',None),('unknown','unknown',None)]:
        groups[title]=[r for r in rows if local[r['id']]['part']==part and
                       truth in (None,local[r['id']]['truth'])]
    for k in 'SRU':
        groups['U_'+k]=[r for r in rows if local[r['id']]['read']['A']['answer']=='U' and
                         local[r['id']]['read']['J']['answer']==k]
    return {k:by_statement(v,local) for k,v in groups.items()}


def analyse(name,local,notes):
    positions=census.locator(keyed(sample.get(name,True)[0]))
    material_by_id,source=material.rows(name)
    rows={}
    docs={}
    logs={}
    parent={'material':source}
    for side in ('a','c','J'):
        s=side.upper()
        docs[s],parent[s+'_docs']=views.select(name,side)
        logs[s],parent[s+'_tokens']=continuation.collect(features.prefix(name,side))
    for i,(j,pair) in positions.items():
        if i not in notes:
            continue
        z={s:logs[s][docs[s][i]['id']] for s in docs}
        q=docs['J'][i]['text']
        need(all(docs[s][i]['text']==q for s in docs),'Inconsistent question')
        rows[j]=row(j,q,notes[i]['Q']['citations'],material_by_id[i],z,local[j])
    need(len(rows)==200 and set(rows)=={j for j,v in local.items() if v['read']},'Different sample')
    data=[rows[j] for j in sorted(rows)]
    return dict(items=data,summary=sections(data,local)),parent


ORIG,ALT,LESS,MISSING='original','magnitude','delete_true','delete_false'
CELLS=(ORIG,ALT,LESS,MISSING)


def contrast(records):
    a,b,c,d=[records[k] for k in CELLS]
    need(common(a,c) and common(b,d),'Row removal changed the claim')
    for u,v in [(a,b),(c,d)]:
        need(u['contexts']==v['contexts'],'Different materials before the changed value')
    need(a['contexts'][1]!=c['contexts'][1],'No change to materials')
    first=next((j for j,(i,k) in enumerate(zip(a['tokens'],b['tokens'])) if i!=k),None)
    need(first is not None,'No changed token to compare')
    out={}
    for label,t,x,y in [('empty','empty',a,b),('full','given',a,b),('removed','given',c,d)]:
        prefix=[abs(i-j) for i,j in zip(x[t][:first],y[t][:first],strict=True)]
        out[label]=dict(point=round(x[t][first]-y[t][first],9),drift=max(prefix,default=0.),
                        total=round(math.fsum(x[t])-math.fsum(y[t]),9))
    out['effect']={k:round(out['full'][k]-out['removed'][k],9) for k in ('point','total')}
    return dict(same_length=len(a['tokens'])==len(b['tokens']),**out)


def describe(values):
    need(values,'Empty contrast')
    return dict(n=len(values),up=sum(x>0 for x in values),down=sum(x<0 for x in values),
           zero=values.count(0),mean=avg(values),median=round(median(values),8))


def pattern(values):
    per=defaultdict(list)
    for r in values:
        per[r['release']].append(r)
    need(len(per)==19 and all(len(z)==6 for z in per.values()),'Partial month')
    out={}
    for field in ('empty','full','removed','effect'):
        out[field]={}
        for k in ('point','total'):
            v=[r[field][k] for r in values]
            releases=[math.fsum(x[field][k] for x in z)/len(z) for z in per.values()]
            out[field][k]=dict(clauses=describe(v),months=describe(releases))
    return dict(logprob=out,max_drift=max(r[k]['drift'] for k in ('empty','full','removed') for r in values),
                same_length=sum(r['same_length'] for r in values))


def quadruples(items):
    result={}
    for m in items[0]['cases'][ORIG]['pred']:
        codes=[''.join(r['cases'][k]['pred'][m] for k in CELLS) for r in items]
        result[m]=dict(n=len(codes),full=sum(s[:2]=='SR' for s in codes),
                       removed=sum(s[2:]=='UU' for s in codes),both=codes.count('SRUU'),
                       combinations=dict(sorted(Counter(codes).items())))
    return result


def numbers_panel():
    plan,sig=numeric.references()
    docs,ref=views.select('numeric','J')
    logs,frames=continuation.collect('probe_numeric')
    items,source=numbers.cases()
    values=[]
    for r,q in zip(sorted(plan,key=lambda t:key('numeric presentation',t['id'])),items,strict=True):
        link={z['kind']:z['packet'] for z in r['answers']}
        seq={k:docs[link[k]] for k in CELLS}
        need(q['release']==r['file'] and q['section']==r['section'] and q['period']==r['period']
             and ''.join(q['cases'][k]['truth'] for k in CELLS)=='SRUU','Numeric truth mismatch')
        need(seq[ORIG]['passages']==seq[ALT]['passages']!=seq[LESS]['passages']==seq[MISSING]['passages']
             and seq[ORIG]['text']==seq[LESS]['text']!=seq[ALT]['text']==seq[MISSING]['text'],
             'Contrast not controlled')
        raw=contrast({k:logs[v['id']] for k,v in seq.items()})
        values.append(dict(id=q['id'],release=q['release'],**raw))
    return dict(items=values,summary=pattern(values),verdicts=quadruples(items)),dict(
            source=source,plan=sig,documents=ref,tokens=frames)


def run(make):
    lock=predict.barrier()
    panels,up=ledger.tables()
    notes,reading=blind.readings()
    groups={}
    refs={}
    for n in GROUPS:
        groups[n],refs[n]=analyse(n,keyed(panels[n]),notes)
    num,refs['numeric']=numbers_panel()
    result=save(OUT/'focus.json',dict(news=groups,numeric=num),make)
    return stamp(ledger.HERE/'focus.json',dict(code=code(*FILES),source=up,protocol=sha(PLAN),
                 seal=lock,notes=reading,inputs=refs,digest=result),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
