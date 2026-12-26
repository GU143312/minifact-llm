"""Locked two-passage selection by a reader, removal and order checks on the same statements."""
import argparse
from collections import Counter
from .core import RUN,require,read,sha,stamp,save,labels,keyed,metadata
from .witness import ROOT,STUDY,PAIRS,SOURCES,freeze,ratings
from .apply import frozen,observe,predictions
from .candidate import variants
from .readthrough import lock,MODELS,statistics,shift
from .assessment import totals,differences


def predict(write):
    models,config,fixed=frozen()
    source=freeze(False)
    samples,files=observe(STUDY,models)
    out={}
    for r in samples:
        v=variants(r,config)
        out[r['id']]={k:v[k] for k in MODELS}
    answers=save(ROOT/'predictions.json',out,write)
    print('Outcomes',len(out),flush=True)
    return stamp(ROOT/'predictions.lock.json',dict(model=fixed,source=source,inputs=files,
                 records=answers,n=len(out)),write)


def model_outputs():
    f=ROOT/'predictions.lock.json'
    cert=read(f)
    require(cert['model']==frozen()[-1] and cert['source']==metadata(STUDY)[1] and
            all(v==sha(RUN/'dc'/k/'DC.lock.json') for k,v in cert['inputs'].items()) and
            cert['records']==sha(ROOT/'predictions.json'),'New prediction lock drift')
    p=read(ROOT/'predictions.json')
    require(len(p)==cert['n']==800,'Missing readings')
    return p,sha(f)


def collect():
    answers,full=model_outputs()
    ref=RUN/'reading/J/comparison.json'
    require(read(ref.with_suffix('.lock.json'))['records']==sha(ref),'First reading changed')
    material,reviewed=ratings(False)
    _,initial=lock('J',False)
    first=keyed(read(ref)['rows'])
    idx=keyed(read(ROOT/'private.json'))
    data=keyed(labels(STUDY))
    require(set(first)==set(idx)==set(data),'Cohort mismatch')
    deps=dict(first=sha(ref),reviewed=reviewed,initial=initial,pred=full)
    records=[]
    for name in SOURCES:
        prior,old=predictions(name)
        deps[name]=old
        selection=keyed(labels(name))
        for uid,r in first.items():
            if r['group']!=name:
                continue
            code=idx[uid]['code']
            require(name==idx[uid]['source'],'Incorrect join')
            orig=selection[uid]
            v=material[code]
            pids=data[uid]['cases']
            cover={}
            for view in ('lex','focus'):
                prior_row=prior[orig['cases'][view]]['answer']
                require(all(r['views'][view]['votes'][m]==prior_row[m] for m in MODELS),
                        'Initial decision changed')
                choice=orig[view]
                same=set(choice)=={v['a'],v['b']}
                require(same==(orig['cases'][view]==pids['pair']),'Unexpected display order')
                cover[view]=dict(same=same,anchor=v['a'] in choice,other=v['b'] in choice,
                    drift=[m for m in MODELS if same and prior_row[m]!=answers[pids['pair']][m]])
            for view,pid in pids.items():
                w=v['verdict']['pair' if view=='reverse' else view]
                r['views'][view]=dict(code=code,whole=w,content='-',reason=v['reason'],
                                      votes=answers[pid])
            records.append(dict(r,pool=v['verdict']['pool'],cover=cover,
                                anchor_is_lex_first=orig['lex'][0]==v['a']))
    require(len(keyed(records))==200,'Incomplete comparison')
    return records,deps


def part(records,view):
    out={}
    for u,w in [('pool','pair'),(view,'pool'),(view,'pair'),('anchor','pair'),('other','pair')]:
        def val(r,k):
            return r['pool'] if k=='pool' else r['views'][k]['whole']
        out[u+'_'+w]=dict(Counter(val(r,u)+val(r,w) for r in records))
    out.update(same=sum(r['cover'][view]['same'] for r in records),
        anchor=sum(r['cover'][view]['anchor'] for r in records),
        second=sum(r['cover'][view]['other'] for r in records),
        read_drift=sum(r['cover'][view]['same'] and
            r['views'][view]['whole']!=r['views']['pair']['whole'] for r in records),
        vote_drift=dict(Counter(m for r in records for m in r['cover'][view]['drift'])),
        change=shift(records,view,'pair',MODELS))
    return out


def effect(records):
    y=[r['truth'] for r in records]
    result={}
    for m in MODELS:
        def votes(k):
            return [r['views'][k]['votes'][m] for r in records]
        out={k:differences(y,votes(k),votes('pair')) for k in ('lex','focus','reverse')}
        # Anchor and companion are separately rated. Measure correct direction and stopping.
        def needed(target):
            cases=[r for r in records if r['views']['pair']['whole'] in ('S','R') and
                   r['views'][target]['whole']=='U']
            kept=[r for r in cases if r['views']['pair']['votes'][m]==r['views']['pair']['whole']]
            transition=Counter()
            for r in kept:
                a=r['views'][target]['votes'][m]
                b=r['views']['pair']['votes'][m]
                transition['same' if a==b else 'reversed' if a in ('S','R') else a]+=1
            return dict(n=len(cases),pair_right=len(kept),after=dict(transition))
        out['remove_anchor']=needed('other')
        out['remove_other']=needed('anchor')
        out['reversal_changed']=sum(a!=b for a,b in zip(votes('pair'),votes('reverse'),strict=True))
        entries={}
        for k in ('lex','focus','pair'):
            sec=[r for r in records if r['views'][k]['whole']=='R']
            entries[k]=totals(['R']*len(sec),[r['views'][k]['votes'][m] for r in sec]) if sec else None
        out['read_negative']=entries
        result[m]=out
    return result


def summarize(records):
    truth=Counter(r['truth'] for r in records)
    full=Counter(r['pool'] for r in records)
    shared=[r for r in records if r['pool'] in ('S','R') and r['views']['pair']['whole']==r['pool']]
    return dict(n=len(records),goals=dict(truth),pool=dict(full),stable_pair=len(shared),
        pair_enough=sum(r['views']['pair']['whole'] in ('S','R') for r in records),
        source_pool=dict(Counter(r['truth']+r['pool'] for r in records)),
        views={k:statistics(records,k,MODELS) for k in ('lex','focus',*PAIRS)},
        compare={k:part(records,k) for k in ('lex','focus')},effects=effect(records))


def score(write):
    rows,deps=collect()
    summaries={}
    for name in SOURCES:
        sub=[r for r in rows if r['group']==name]
        require(len(sub)==100,'Selection changed')
        summary=summarize(sub)
        summaries[name]=summary
        print(name,summary['pool'],summary['stable_pair'],summary['pair_enough'],flush=True)
    content=save(ROOT/'comparison.json',dict(results=summaries,rows=rows),write)
    return stamp(ROOT/'comparison.lock.json',dict(inputs=deps,records=content),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('predict','replay','seal','verify'))
    k=cli.parse_args().verb
    if k in ('predict','replay'):
        print(predict(k=='predict'))
    else:
        print(score(k=='seal'))
