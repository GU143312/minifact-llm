"""Measure the same statement without its references, with an auditable empty list."""
import numpy as np

from direct_study.boundary import stamp
from direct_study.common import BASE,check_packet,object_sha,put,read,require,sha
from direct_study.features import margins
from direct_study.reader import (EXPECTED_STATE,controls,encode,label_ids,launch,measure,prompt,
                                 registration,state,validate_features)
from direct_study.readings import decode_vector
from next_eval.common import checkpoint,now
from qa_study.rules import CORE


def without_reference(r,signal):
    check_packet(r)
    require(signal in CORE,'Unexpected blank reading')
    return prompt({**r,'evidence':[]},signal)


def sequence(rows):
    ordered = [r['id'] for r in rows]
    require(len(ordered)==len(set(ordered))>0 and all(not sid.startswith('CHECK-') for sid in ordered),
            'Input identity collision')
    return ordered


def one(root,signal,rows,lock,engine,execution,torch,live):
    session = read(BASE/'dev'/signal/'session.json')
    require(session['execution']==execution and session['label_ids']==label_ids(engine.tokenizer)
            and state(engine,torch)==EXPECTED_STATE,'Different empty reader')
    folder = root/signal
    key = dict(lock=lock,rows=object_sha(rows),signal=signal,execution=execution,mode='empty_reference',
               upstream=sha(BASE/'dev'/signal/'session.json'))
    if live:
        put(folder/'session.json',key)
    require(read(folder/'session.json')==key,'Reader context changed')
    meta = sha(folder/'session.json')
    entries,health = {},[]
    ids = sequence(rows)
    for row in [*controls()[:2],*rows,controls()[-1]]:
        sid = row['id']
        control = sid.startswith('CHECK-')
        view = prompt(row,signal) if control else without_reference(row,signal)
        tokens = encode(engine.tokenizer,view,'q35_4')
        path = folder/'journal'/(sid+'.json')
        fixed = dict(session=meta,packet=object_sha(row),view=object_sha(view),ids=tokens)
        if live and not path.exists():
            path.parent.mkdir(exist_ok=True,parents=True)
            checkpoint(path,dict(**fixed,**measure(engine,torch,tokens,session)))
        data = read(path)
        require(all(data[k]==v for k,v in fixed.items()) and state(engine,torch)==EXPECTED_STATE,
                'Wrong or stale empty prompt')
        validate_features(data,session)
        if control:
            health.append(dict(vector=object_sha(data['hidden_f32']),lp=data['lp']))
        else:
            entries[sid] = sha(path)
            if live and len(entries)%100==0:
                print(now(),root.parent.name,'blank',signal,len(entries),flush=True)
    expected = read(BASE/'dev'/signal/'records.json')['controls']
    require(list(entries)==ids and health==[dict(lp=r['lp'],vector=r['vector']) for r in expected]
            and len(health)==3 and health[0]==health[-1] and
            {p.stem for p in (folder/'journal').glob('*.json')}==set(ids)|{r['id'] for r in controls()},
            'Health check or ordering changed')
    series = dict(session=meta,checks=health,entries=entries)
    if live:
        put(folder/'series.json',series)
    require(read(folder/'series.json')==series,'Reconstruction differs')
    stamp(folder/'stamp.json',dict(series=sha(folder/'series.json'),session=meta),live)


def run(batches):
    with launch(registration('Q4')) as (engine,execution,torch):
        for root,rows,lock in batches:
            for name in CORE:
                for live in (True,False):
                    one(root,name,rows,lock,engine,execution,torch,live)
                p = root/name
                put(p/'audit.json',dict(seal=sha(p/'stamp.json'),replayed=True))
                print(now(),root.parent.name,'blank',name,'replayed',len(rows),flush=True)


def assembled(values,dim=2560):
    require(set(values)==set(CORE),'Missing no-evidence readings')
    dense = np.hstack([np.array([margins(r['lp']) for r in values[k]],dtype='float64') for k in CORE])
    return {'scores':dense,**{k:np.array([decode_vector(r['hidden_f32'],dim) for r in values[k]],
                                         dtype='float64') for k in CORE}}


def load(root,rows,lock):
    ids = sequence(rows)
    values = {}
    costs = [dict(seconds=0.,calls=0,tokens=0) for _ in ids]
    audits = {}
    for k in CORE:
        folder = root/k
        meta = sha(folder/'session.json')
        info = read(folder/'session.json')
        series = read(folder/'series.json')
        seal = stamp(folder/'stamp.json',dict(series=sha(folder/'series.json'),session=meta))
        require(info['lock']==lock and info['rows']==object_sha(rows) and info['signal']==k and
                series['session']==meta and list(series['entries'])==ids and
                read(folder/'audit.json')==dict(seal=seal,replayed=True),'Unsealed measurement')
        values[k] = []
        audits[k] = sha(folder/'audit.json')
        for r,c in zip(rows,costs):
            path = folder/'journal'/(r['id']+'.json')
            require(sha(path)==series['entries'][r['id']],'Blank signal changed')
            data = read(path)
            require(data['session']==meta and data['packet']==object_sha(r)
                    and data['view']==object_sha(without_reference(r,k)),'Ablation drift')
            values[k].append(data)
            c['seconds'] += data['seconds']
            c['tokens'] += len(data['ids'])
            c['calls'] += 1
    return assembled(values),costs,audits
