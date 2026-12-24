"""Compare identical prompts across batched and one-document launches. No model loading."""
from collections import Counter
from .core import require,read,RUN,labels,unique,sha
from . import scoring
from .singleton import FOLDER,EPS


def scores(group):
    folder=FOLDER/group
    require(sha(folder/'output.json')==read(folder/'sealed.json')['output'],'Missing singleton scores')
    batched=RUN/'choices'/group/'rotation'
    require(sha(batched/'output.json')==read(batched/'sealed.json')['output'],'Missing rotation scores')
    values,prior=read(folder/'output.json'),unique(read(batched/'output.json'))
    catalogue=unique(labels(group))
    require(prior.keys()==values.keys()=={r['cases']['main'] for r in catalogue.values()},
            'Input sets differ in singleton analysis')
    def separate(a):
        s,t,_=sorted(a['averages'].values(),reverse=True)
        return a['vote'] if s-t>EPS else 'X'
    from .ledger import sealed
    batch_k=sealed(group) if group!='news' else None
    out={}
    for key,item in catalogue.items():
        k=item['cases']['main']
        first=prior[k]
        one=values[k]
        variants={m:first[tag] for m,tag in [('V','plain'),('W','hints')]}
        main={k:d['vote'] for k,d in variants.items()}
        near={k:separate(d) for k,d in variants.items()}
        solo={k:d['vote'] for k,d in one.items()}
        solo_alt={k:d['separated'] for k,d in one.items()}
        if batch_k is not None:
            # K is greedy generation. A near-tie rule applies to option averages only.
            near['K']=main['K']=batch_k[k]['votes']['K']
        out[key]=dict(batch=main,robust=near,single=solo,single_robust=solo_alt,
                 serial_orders={m:one[m]['orders'] for m in ('V','W')})
    return out


def attach(rows):
    table=scores('news')
    require(unique(rows).keys()==table.keys(),'News scores mismatch')
    for r in rows:
        subset=table[r['id']].copy()
        original=subset.pop('batch')
        require(all(r['main'][t]==z for t,z in original.items()),'Old choices differ')
        r['isolation']=subset


def tight(rows):
    return {m:sum(r['main'][m]!=r['robust'][m] for r in rows) for m in ('V','W')}


def summarize(rows,negative=False):
    for a in ('main','single','robust','single_robust'):
        scoring.checked(rows,a)
    out=dict(rebatch=scoring.shift(rows,'main','single',negative=negative,slim=True),
             near_original=tight(rows),
             differences=scoring.transitions(rows,'main','single'),
             tied_single={m:sum(r['single_robust'][m]=='X' for r in rows)for m in ('V','W')},
             tied_batched={m:sum(r['robust'][m]=='X' for r in rows)for m in ('V','W')},
             separated=scoring.shift(rows,'robust','single_robust',negative=negative,slim=True))
    out['independent_orders']={m:dict(same=sum(len(set(r['serial_orders'][m]))==1 for r in rows),
                distribution=[dict(Counter(r['serial_orders'][m][j] for r in rows))for j in range(3)])
                for m in ('V','W')}
    return out


def external(news):
    result={}
    for panel,neg in [('balanced',False),('risk',True)]:
        rows=[dict(id=r['id'],truth=r['truth'],main={m:r['main'][m] for m in ('V','W')},
             **r['isolation']) for r in news if r['panel']==panel]
        require(len(rows)==(200 if neg else 400),'Wrong sensitivity panel')
        result[panel]=summarize(rows,neg)
    return result


def historical(rows):
    a=scores('bridge60')
    b=scores('reviewed60')
    subset=unique([r for r in rows if 'review' in r])
    require(a.keys()==b.keys()==subset.keys() and len(a)==60,'Wrong substitution audit')
    same=[]
    for signal in ('model','confirmed'):
        tag='bridge60' if signal=='model' else 'reviewed60'
        session=read(FOLDER/tag/'session.json')
        arr=session['batches']
        require(session['n']==420 and len(arr)==428,'Wrong singleton encoding audit')
        same.append(arr[4:-4])
    identical=[p==q for p,q in zip(*same,strict=True)]
    require(all(x for i,x in enumerate(identical) if i%7<=2),
            'Duplicate V controls have different encodings')
    require(all(len(set(identical[i+3:i+7]))==1 for i in range(0,len(identical),7)),
            'Mismatch between K and W checklist changes')
    values={}
    for label,table in [('model',a),('reviewed',b)]:
        records=[dict(id=k,truth=subset[k]['truth'],main=r['batch'],
             **{j:t for j,t in r.items() if j!='batch'}) for k,r in table.items()]
        values[label]=summarize(records)
    for tag in ['batch','single','robust','single_robust']:
        items=[dict(id=k,truth=subset[k]['truth'],main=a[k][tag],new=b[k][tag]) for k in a]
        values[tag]=scoring.shift(items,'main','new',slim=True)
    values['v_duplicate_changes']=dict(batch=values['batch']['change']['V']['switched'],
            single=values['single']['change']['V']['switched'])
    values['v_readings_identical']=sum(a[k]['serial_orders']['V']==b[k]['serial_orders']['V'] for k in a)
    values['matching_tokens']=sum(identical[6::7])
    return values
