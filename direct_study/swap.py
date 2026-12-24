"""Negative control only. Derange intact development evidence within the visible format."""
import argparse
from collections import Counter
import math

from direct_study.boundary import bind, stamp
from direct_study.common import (BASE, F, QUESTION, REPORT, T, U, digest, inputs,
                                 object_sha, put, read, require, sha)
from direct_study.overlap import terms
from next_eval.common import checkpoint, now

HERE = BASE/'controls/swap'
SIGNALS = ('D','NLI','Q4','R4')


def swap(rows):
    result, moved = {}, {}
    for narrative in (False,True):
        group = [r for r in rows if all(e['question']==QUESTION for e in r['evidence'])==narrative]
        if not group:
            continue
        group.sort(key=lambda r:digest('derange/'+r['id']))
        token = [terms(r['text']) for r in group]
        n = len(group)

        def okay(i,j):
            l,r = token[i],token[j]
            return bool(l|r) and 4*len(l & r)<len(l | r)

        shift = next((s for s in range(1,n) if all(okay(i,(i+s)%n) for i in range(n))),None)
        require(shift is not None,'Cannot form label-blind control')
        for i,r in enumerate(group):
            donor = group[(i+shift)%n]
            result[r['id']] = {**r,'evidence':donor['evidence']}
            moved[r['id']] = donor['id']
    require(len(set(moved.values()))==len(rows) and all(k!=v for k,v in moved.items()),'Bad derangement')
    return [result[r['id']] for r in rows], moved


def spec(create=False):
    selected = read(BASE/'choice.json')
    require(set(selected['required'])==set(SIGNALS) and
            selected['winner']=='Q4+R4+NLI_state/fallback', 'Not the measured candidate')
    source = inputs('dev')
    rows, donors = swap(source)
    require(len(rows)==376,'Development only')
    record = dict(winner=sha(BASE/'choice.json'), base=object_sha(source), new=object_sha(rows),
                  donors=donors, code=bind(['direct_study/swap.py','direct_study/diagnostics.py',
                                          'docs/DIRECT_CONTROL.md']),
                  stages=['dev'], selection_allowed=False)
    if create and not (HERE/'registration.json').exists():
        require(not (BASE/'final/comparison.json').exists(), 'Cannot register after unsealing')
    return stamp(HERE/'registration.json',record,create), rows, donors


def save(signal, rows, values, registration):
    require(list(values) == [r['id'] for r in rows] and registration==spec()[0], 'Unpaired control')
    summary = dict(registration=registration, signal=signal, outputs=values)
    stamp(HERE/(signal+'.json'),summary,True)


def generate():
    from accuracy_study.run import Capture,observe_case
    from mechanism_study.run import HEALTH, Journal, runtime
    from transformers import AutoTokenizer
    from model_format_runtime import snapshot
    from scripts.math_task_run import EXPECTED_STATE, state
    reg,rows,_ = spec()
    path = HERE/'D'
    session = read(BASE/'dev/D/session.json')
    cfg = session['cfg']
    log_session = dict(**session, control_registration=reg)

    def collect(tok,engine=None,torch=None):
        log = Journal(path,log_session,tok,engine,torch)
        log.controller = Capture(engine)
        log.health(HEALTH[0])
        outs = {}
        for i,row in enumerate(rows):
            value = observe_case(log,row,i,['D'],['D'],None)
            outs[row['id']] = value['predictions']['D']
            if engine and (i+1)%100==0:
                print(now(),'swap D',i+1,flush=True)
        log.health(HEALTH[-1])
        return outs
    with runtime('bf16',cfg,HERE/'runtime/D') as (engine,ex,torch):
        require(state(engine,torch)==EXPECTED_STATE and ex['device_map']==session['execution']['device_map']
                and ex['actual_revision']==cfg['model_revision'], 'Control runtime drift')
        output = collect(engine.tokenizer,engine,torch)
    tokenizer = AutoTokenizer.from_pretrained(str(snapshot(cfg)),use_fast=True,local_files_only=True)
    require(collect(tokenizer)==output,'Control D replay failed')
    save('D',rows,output,reg)


def entail():
    from direct_study.entailment import features,pairs
    from direct_study.readings import controls
    from grounded_validation import nli
    reg,rows,_ = spec()
    reader = nli.NliBackend('large')
    controls_seen = []
    output = {}
    for row in [*controls()[:2],*rows,controls()[-1]]:
        path = HERE/'NLI'/(row['id']+'.json')
        bound = dict(registration=reg,source=object_sha(row))
        units = pairs(row)
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            checkpoint(path,dict(**bound,measurements=[reader.predict(*u) for u in units]))
        data = read(path)
        require(all(data[k]==v for k,v in bound.items()) and len(units)==len(data['measurements']),
                'Control NLI join')
        for p,val in zip(units,data['measurements']):
            nli.audit_prediction(val,reader.tokenizer,*p,nli.EXPECTED_LABELS['large'])
        value = features(data['measurements'])
        if row['id'].startswith('CHECK-'):
            controls_seen.append(value['joint'])
        else:
            output[row['id']] = value
    require(controls_seen==read(BASE/'dev/NLI/records.json')['controls'],'NLI control drift')
    save('NLI',rows,output,reg)


def newer():
    from direct_study.reader import (EXPECTED_STATE, controls, encode, launch, label_ids, measure,
                                     prompt, registration, state, validate_features)
    reg,rows,_ = spec()
    with launch(registration('Q4')) as (engine,ex,torch):
        tok = engine.tokenizer
        for signal in ('Q4','R4'):
            meta = registration(signal)
            session = read(BASE/'dev'/signal/'session.json')
            require(session['execution']==ex and session['label_ids']==label_ids(tok)
                    and state(engine,torch)==EXPECTED_STATE,'Control placement drift')
            output, reference = {}, read(BASE/'dev'/signal/'records.json')['controls']
            seen = []
            for row in [*controls()[:2],*rows,controls()[-1]]:
                sid = row['id']
                ids = encode(tok,prompt(row,signal),meta['family'])
                path = HERE/signal/(sid+'.json')
                common = dict(registration=reg,signal=signal,inputs=ids,packet=object_sha(row))
                if not path.exists():
                    path.parent.mkdir(parents=True,exist_ok=True)
                    checkpoint(path,dict(**common,**measure(engine,torch,ids,session)))
                entry = read(path)
                require(all(entry[k] == v for k,v in common.items()) and state(engine,torch)==EXPECTED_STATE,
                        'Control row mismatch')
                validate_features(entry,session)
                if sid.startswith('CHECK-'):
                    index = len(seen)
                    require(object_sha(entry['hidden_f32'])==reference[index]['vector']
                            and entry['lp']==reference[index]['lp'], 'Control measure changed')
                    seen.append(sid)
                else:
                    output[sid] = sha(path)
                    if len(output)%100==0:
                        print(now(),'swap',signal,len(output),flush=True)
            require(len(seen)==3,'Incomplete controls')
            save(signal,rows,output,reg)


def score():
    import numpy as np
    from direct_study.contest import align
    from direct_study.features import basic,margins
    from direct_study.learner import decide,predict
    from direct_study.readings import decode_vector
    reg,rows,donors = spec()
    selected = read(BASE/'choice.json')
    recipe = selected['plan']['recipe']
    values,hidden = {},{}
    for sig in SIGNALS:
        stored = read(HERE/(sig+'.json'))
        require(stored['registration']==reg and list(stored['outputs'])==[r['id'] for r in rows],
                'Missing control output')
        values[sig] = stored['outputs']
    matrices = []
    for s in recipe['signals']:
        if s=='NLI':
            matrices.append([basic(s,r,values[s][r['id']])['scores'] for r in rows])
            continue
        width = read(BASE/'dev'/s/'session.json')['hidden_size']
        features, vectors = [], []
        for r in rows:
            path = HERE/s/(r['id']+'.json')
            require(sha(path)==values[s][r['id']], 'Changed control reader')
            rec = read(path)
            features.append(margins(rec['lp']))
            vectors.append(decode_vector(rec['hidden_f32'],width))
        hidden[s] = np.asarray(vectors,dtype=np.float64)
        matrices.append(features)
    z = predict({'scores':np.hstack(matrices),**hidden},selected['model'])
    d = list(values['D'].values())
    q = selected['plan']['decision']
    c = decide(z,d,q['policy'],q['lower'],q['upper'])
    stamp(HERE/'predictions.json',dict(registration=reg,D=d,candidate=c,score=z.tolist()),True)
    ids = [r['id'] for r in rows]
    panels,y = align('dev',ids)
    gold = dict(zip(ids,y))
    original = read(BASE/'development'/selected['family']/'dev.json')
    require(ids==original['ids'],'Development ordering differs')
    output = {}
    for name,current in [('D',d),('candidate',c)]:
        previous = original['predictions']['D' if name=='D' else selected['winner']]
        output[name] = {}
        for domain in ('av','liar'):
            m = Counter()
            for i,sid in enumerate(ids):
                if panels[i]!=domain:
                    continue
                target,donor = y[i],gold[donors[sid]]
                m['n']+=1
                m['matched_correct']+=int(previous[i]==target)
                m['agrees_target']+=int(current[i]==target)
                m['agrees_donor']+=int(current[i]==donor)
                m['changed']+=int(previous[i]!=current[i])
                m['undecided']+=int(current[i] in (None,U))
                if target!=donor:
                    m['different']+=1
                    m['follow_target']+=int(current[i]==target)
                    m['follow_donor']+=int(current[i]==donor)
                    m['deferred']+=int(current[i] in (None,U))
            require(m['different']==m['follow_target']+m['follow_donor']+m['deferred'], 'Swap count error')
            output[name][domain] = dict(m)
    summary = dict(registered=read(HERE/'registration.json')['utc'], registration=reg, selection=False,
                   commit=sha(HERE/'predictions.json'), counts=output)
    put(REPORT/'evidence_swap.json',summary)
    print(output)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','D','NLI','newer','score'))
    mode = p.parse_args().mode
    if mode=='register':
        print(spec(True)[0])
    else:
        {'D':generate,'NLI':entail,'newer':newer,'score':score}[mode]()
