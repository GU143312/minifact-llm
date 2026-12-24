"""Join public, full-verdict MultiFC records for auditing only. Never supply them at inference."""
import argparse
import io
import json
import zipfile
from collections import defaultdict,Counter
from .core import (OLD,RUN,OUT,bind,labels,require,sha,read,keyed,metadata,save,stamp,object_sha)
from .assessment import totals
from . import pools
from essential_study.news import RAW,DATA_DIGEST

FILE=RUN/'raw/MultiFC_Codalab.zip'
DIGEST='92aa1563ae21c14b9bb377b468976f774ae3287c94321f752fd785b28134cb4f'
ROOT=RUN/'lineage'
RULES=['grounding_study/lineage.py','grounding_study/assessment.py']
PENDING={'unproven','unproven!','investigation pending!','unverified','unverified!'}
SURE_TRUE={'correct','true','truth!','determination: true','factscan score: true','verdict: true',
           'we rate this claim true'}
SURE_FALSE={'incorrect','false','fiction!','determination: false','factscan score: false',
            'verdict: false','we rate this claim false'}


def family(name):
    label=name.lower().strip()
    if label in PENDING:
        return 'undetermined'
    if label in SURE_TRUE:
        return 'explicit_s'
    if label in SURE_FALSE:
        return 'explicit_r'
    if label in ('in-the-red','in-the-green'):
        return 'band'
    if any(z in label for z in ('mostly','barely','misleading','stretch','half-','partly')):
        return 'qualified'
    return 'other'


def mapping(index):
    # Read only the two public splits with real labels. Do not execute third-party scripts.
    require(sha(FILE)==DIGEST and sha(RAW/'claims')==DATA_DIGEST,'Unexpected source version')
    wanted={r['source']:r for r in index}
    require(len(wanted)==len(index),'Repeated row')
    db={}
    with (RAW/'claims').open(encoding='utf8') as fh:
        for row in map(json.loads,fh):
            if row['id'] in wanted:
                require(row['id'] not in db,'Duplicate adapted ID')
                db[row['id']]=row
    require(set(db)==set(wanted),'Missing binary source')
    align={}
    with zipfile.ZipFile(FILE) as z,zipfile.ZipFile(io.BytesIO(z.read('public_data.zip'))) as arc:
        for split in ('train.tsv','dev.tsv'):
            with arc.open(split) as fh:
                for raw in fh:
                    fields=raw.decode('utf8').rstrip('\r\n').split('\t')
                    key=fields[0]
                    if key not in db:
                        continue
                    require(key not in align and len(fields)==13,'Bad TSV alignment')
                    code=['R','S'][db[key]['label']]
                    require(code==wanted[key]['truth'] and fields[1].strip()==db[key]['text'].strip(),
                            'Claim mismatch '+key)
                    label=fields[2]
                    align[key]=dict(**wanted[key],old=label,category=family(label),url=fields[3],
                                    title=fields[9],date=fields[10],split=split,source_text=fields[1],
                                    excerpt=fields[4])
    require(set(align)==set(wanted),'Original source missing')
    return [align[r['source']] for r in index]


def counts(rows):
    groups=defaultdict(Counter)
    for r in rows:
        groups[r['panel']][r['truth']+'|'+r['category']]+=1
    return {k:dict(sorted(v.items())) for k,v in sorted(groups.items())}


def history(write):
    from essential_study.core import labels as past
    prev=past('news')
    by_input=keyed(read(RUN/'audit/key.json'),'original')
    require(read(RUN/'audit/join.lock.json')['key']==sha(RUN/'audit/key.json'),'Gap study changed')
    base=[]
    for r in prev:
        info=by_input.get(r['cases']['main'],{})
        base.append(dict(id=r['id'],panel=r['panel'],group=r['group'],source=r['upstream'],
            truth=r['truth'],code=info.get('code'),gap=bool(info.get('gap'))))
    records=mapping(base)
    gaps=[r for r in records if r['gap']]
    require((len(records),len(gaps))==(600,32),'Unexpected past partition')
    payload=save(ROOT/'old.json',records,write)
    print('Old labels',counts(records),flush=True)
    print('Gap labels',counts(gaps),flush=True)
    lock=ROOT/'old.lock.json'
    if write and not lock.exists():
        require(not (RUN/'predictions/search.json').exists(),'Late grouping')
    return stamp(lock,dict(original=DIGEST,adapted=DATA_DIGEST,study=sha(OUT/'LINEAGE.md'),
        prior=sha(OLD/'data/news.lock.json'),joined=sha(RUN/'audit/join.lock.json'),
        code=bind(RULES),records=payload),write)


def subset(rows,outputs):
    explicit={'explicit_r','explicit_s'}
    groups=defaultdict(set)
    for r in rows:
        groups[r['group']].add(r['category'])
    criteria={'all':lambda r:True,'pending':lambda r:r['category']=='undetermined',
              'drop_pending':lambda r:r['category']!='undetermined',
              'explicit':lambda r:r['category'] in explicit,
              'qualified':lambda r:r['category']=='qualified',
              'band':lambda r:r['category']=='band','other':lambda r:r['category']=='other'}
    if rows[0]['panel']=='balanced':
        criteria.update(explicit_pairs=lambda r:groups[r['group']]==explicit,
              drop_pending_pairs=lambda r:'undetermined' not in groups[r['group']])
    result={}
    for k,f in criteria.items():
        sample=[r for r in rows if f(r)]
        if not sample:
            continue
        y=[v['truth'] for v in sample]
        result[k]={m:totals(y,[answers[v['id']] for v in sample])
                   for m,answers in outputs.items()}
    return result


def stage(name,write):
    history(False)
    if name=='old':
        from essential_study.core import labels as past
        from .core import VERDICT
        source=ROOT/'old.json'
        items=read(source)
        known=keyed(past('news'))
        path=OLD/'compare/news/DC.json'
        require(sha(path)=='07396d31903ddef3c2c9fac9e35f2851087855ef30fef7401d5cb787e56dd7c9',
                'Historical prediction drift')
        pred=keyed(read(path))
        outputs={k:{sid:VERDICT[pred[v['cases']['main']][key]] for sid,v in known.items()}
                 for k,key in [('D','baseline'),('C','experimental')]}
    else:
        from .apply import predictions
        from .news_eval import PRIMARY
        path=RUN/'comparisons/search.json'
        require(sha(path)==read(path.with_suffix('.lock.json'))['payload'],
                'Complete the original measurement first')
        predictions('search')
        index=pools.get('search',True)
        data=keyed(read(path)['rows'])
        outputs={m+'_'+view:{s:r['votes'][view][m] for s,r in data.items()}
                 for m in PRIMARY for view in ('lex','focus')}
        items=mapping([{k:v[k] for k in ('id','panel','group','source','truth')} for v in index])
        source=ROOT/'search.json'
        save(source,items,write)
    require(all(set(t)==set(keyed(items)) for t in outputs.values()),'Prediction ID mismatch')
    stats={p:subset([r for r in items if r['panel']==p],outputs) for p in ('balanced','risk')}
    names=Counter((r['panel'],r['truth'],r['old'],r['category']) for r in items)
    distribution=[dict(panel=a,goal=b,label=c,kind=d,n=n)
                    for (a,b,c,d),n in sorted(names.items())]
    payload=save(ROOT/(name+'.analysis.json'),dict(categories=counts(items),
             distribution=distribution,scores=stats),write)
    print(name,counts(items),flush=True)
    return stamp(ROOT/(name+'.analysis.lock.json'),dict(plan=sha(ROOT/'old.lock.json'),
        source=sha(source),inference=sha(path),payload=payload),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('plan','check','seal','verify'))
    arg=cli.parse_args().verb
    if arg in ('plan','check'):
        print(history(arg=='plan'),flush=True)
        print(stage('old',arg=='plan'),flush=True)
    else:
        print(stage('search',arg=='seal'),flush=True)
