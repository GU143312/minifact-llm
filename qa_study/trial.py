"""Sealed AVeriTeC verification panel. No answer or threshold selection code in the model loop."""
import argparse

from direct_study.boundary import bind,seal_run,stamp
from direct_study.common import BASE,check_packet,object_sha,put,read,require,sha
from direct_study.features import basic
from direct_study.learner import predict
from direct_study.readings import controls
from next_eval.common import checkpoint,now
from qa_study.base import DATA,DEV,HERE,OLD,STAGE
from qa_study.develop import COHORT,selected_head
from qa_study.empty import load as load_blank,run as run_blank
from qa_study.rules import CORE,ablated,combine,features,prediction
from transfer_study.base import old_lock
from transfer_study.readers import measure_group
from transfer_study.signals import Matrix

FILES = ['qa_study/'+s+'.py' for s in ('trial','review','outcomes','score')]
FILES += ['tests/test_qa_trial.py','docs/QA_EVALUATION.md','docs/DIRECT_REVIEW.md',
          'direct_study/review.html','direct_study/review.py','direct_study/metrics.py',
          'transfer_study/limits.py','transfer_study/outcomes.py','transfer_study/signals.py',
          'transfer_study/readers.py','accuracy_study/statistics.py','accuracy_study/run.py',
          'direct_study/baseline.py','direct_study/entailment.py','grounded_validation/nli.py',
          'mechanism_study/run.py']


def registration(create=False):
    h = selected_head()
    return stamp(HERE/'protocol.json',dict(code=bind(FILES),selected=sha(DEV/'choice.json'),
                 cohort=COHORT,readers=list(OLD)+(['blank_Q4','blank_R4'] if h['requires_blank'] else []),
                 primary='C_vs_D',winner=h['winner']),create)


def packets():
    lock = registration()
    rows = read(DATA/'packets.json')
    require(len({r['id'] for r in rows})==len(rows)==279 and
            object_sha(rows)==read(DATA/'manifest.json')['packets'],'Unregistered QA set')
    for r in rows:
        check_packet(r)
    return lock,rows


def finish(folder,summary,live):
    if live:
        seal_run(folder,summary)
    else:
        sig = stamp(folder/'sealed.json',dict(records=sha(folder/'records.json'),
                                              session=sha(folder/'session.json')))
        require(read(folder/'records.json')==summary,'Measurement replay failed')
        put(folder/'audit.json',dict(seal=sig,replayed=True))
        print(now(),folder.name,'replayed',len(summary['cases']),flush=True)


def d_scan(rows,lock,tokenizer,live=None):
    from accuracy_study.run import Capture,LABEL_IDS,observe_case
    from mechanism_study.run import HEALTH,Journal
    from scripts.math_task_run import EXPECTED_STATE,state

    folder = HERE/'D'
    ref = read(BASE/'dev/D/session.json')
    core = dict(registration=lock,inputs=object_sha(rows),cfg=ref['cfg'],mode='bf16',stage=STAGE)
    if live:
        engine,ex,torch = live
        eos = engine.model.generation_config.eos_token_id
        put(folder/'session.json',dict(**core,execution=ex,state=state(engine,torch),
                                        eos=eos if isinstance(eos,list) else [eos]))
    else:
        engine,torch = None,None
    session = read(folder/'session.json')
    checks = ('device_map','actual_revision','actual_dtype','attention_implementation','sdpa_backend',
              'math_reduced_precision','bf16_gemm_reduction','all_parameter_dtypes')
    require(all(session[k]==v for k,v in core.items()) and session['state']==EXPECTED_STATE
            and all(session['execution'][k]==ref['execution'][k] for k in checks) and session['eos']==ref['eos']
            and all(tokenizer.encode(k,add_special_tokens=False)==[v] for k,v in LABEL_IDS.items()),
            'Different baseline runtime or input')
    journal = Journal(folder,session,tokenizer,engine,torch)
    journal.controller = Capture(engine)
    health = [journal.health(ctrl) for ctrl in HEALTH[:-1]]
    cases = {}
    for i,row in enumerate(rows):
        cases[row['id']] = observe_case(journal,row,i,['D'],['D'],None)
        if live and len(cases)%100==0:
            print(now(),'D',len(cases),flush=True)
    health.append(journal.health(HEALTH[-1]))
    require(len(health)==3 and all(r['exact_copy'] for r in health) and len(rows)==len(cases)
            and len(rows)+3==len(journal.seen)==journal.stats['tokenizer_replayed_calls']
            ==journal.stats['generation_calls'] and
            journal.seen=={p.relative_to(folder).as_posix() for p in (folder/'journal').rglob('*.json')},
            'Baseline controls or generation count changed')
    finish(folder,dict(session=sha(folder/'session.json'),cases=cases,controls=health,
                       stats=dict(journal.stats)),live is not None)


def baseline(audit=False):
    from direct_study.baseline import registration as original
    from mechanism_study.run import runtime
    from model_format_runtime import CACHE,snapshot
    from relation_study import snapshot_hashes
    from transformers import AutoTokenizer

    lock,rows = packets()
    source = original()
    cfg = source['model']
    if not audit and not (HERE/'D/sealed.json').exists():
        require(snapshot_hashes(CACHE,cfg)==source['snapshot'],'Different baseline snapshot')
        with runtime('bf16',cfg,HERE/'runtime/D') as live:
            d_scan(rows,lock,live[0].tokenizer,live)
    tok = AutoTokenizer.from_pretrained(str(snapshot(cfg)),local_files_only=True,use_fast=True)
    require(registration()==lock,'QA study changed during baseline generation')
    d_scan(rows,lock,tok)


def nli_scan(rows,lock,tok,backend=None):
    from direct_study.entailment import features as extract,pairs,register
    from grounded_validation import nli

    folder = HERE/'NLI'
    head = dict(registration=lock,inputs=object_sha(rows),reader=register(False),stage=STAGE)
    if backend:
        put(folder/'session.json',dict(**head,execution=backend.execution))
    info = read(folder/'session.json')
    require(all(info[k]==v for k,v in head.items()) and
            info['execution']==read(BASE/'dev/NLI/session.json')['execution'],'Different NLI environment')
    cases,health = {},[]
    for r in [*controls()[:2],*rows,controls()[-1]]:
        sid = r['id']
        path = folder/'journal'/(sid+'.json')
        tests = pairs(r)
        meta = dict(session=object_sha(info),packet=object_sha(r),id=sid)
        if not path.exists():
            require(backend is not None,'Missing NLI record')
            path.parent.mkdir(exist_ok=True,parents=True)
            checkpoint(path,dict(**meta,outputs=[backend.predict(*q) for q in tests],utc=now()))
        value = read(path)
        require(all(value[k]==v for k,v in meta.items()) and len(tests)==len(value['outputs']),'NLI join failed')
        for pair,rec in zip(tests,value['outputs']):
            nli.audit_prediction(rec,tok,*pair,nli.EXPECTED_LABELS['large'])
        scores = extract(value['outputs'])
        if sid.startswith('CHECK-'):
            health.append(scores['joint'])
        else:
            cases[sid] = dict(**scores,record=sha(path))
            if backend and len(cases)%100==0:
                print(now(),'NLI',len(cases),flush=True)
    require(health==read(BASE/'dev/NLI/records.json')['controls'] and len(rows)==len(cases)
            and {p.stem for p in (folder/'journal').glob('*.json')}==set(cases)|{r['id'] for r in controls()},
            'NLI controls or population changed')
    finish(folder,dict(session=sha(folder/'session.json'),cases=cases,controls=health),backend is not None)


def entail(audit=False):
    from grounded_validation import nli
    from transformers import AutoTokenizer

    lock,rows = packets()
    if not audit and not (HERE/'NLI/sealed.json').exists():
        engine = nli.NliBackend('large')
        nli_scan(rows,lock,engine.tokenizer,engine)
    tok = AutoTokenizer.from_pretrained(str(nli.snapshot('large')),local_files_only=True,use_fast=True)
    require(registration()==lock,'NLI protocol drift')
    nli_scan(rows,lock,tok)


def read4():
    lock,rows = packets()
    measure_group([(STAGE,CORE,lock,rows)])
    if selected_head()['requires_blank']:
        run_blank([(HERE/'blank',rows,lock)])
    require(lock==registration(),'Registration drift after 4B')


def predictions(m,choice,empty,extra,prior):
    """Return only the two registered controls and the single opt-in method, when present."""
    d = m.verdict('D')
    name = choice['winner']
    require(ablated(name)==(empty is not None)==(extra is not None),'Unexpected blank measurement')
    c,z = m.frozen(prior)
    all_scores = dict(C=z)
    chosen = None
    if name:
        full = m.blocks('old')
        for k,head in choice['model'].items():
            all_scores[k] = predict(features(full,empty,k),head)
        chosen = prediction(name,all_scores,d)
        hscore = combine(name,all_scores)
    results = []
    for i,sid in enumerate(m.ids):
        costs = dict(D=m.expense(['D'],i),C=m.expense(OLD,i))
        row = dict(id=sid,D=d[i],C=c[i],c_score=float(z[i]),D_label_lp=m.values['D'][i]['label_lp'],
                   deferred=m.values['NLI'][i]['deferred'],costs=costs)
        if name:
            costs['H'] = {k:v+(extra[i][k] if extra is not None else 0) for k,v in costs['C'].items()}
            row.update(H=chosen[i],h_score=float(hscore[i]))
        results.append(row)
    return results


def reconstruct():
    lock,rows = packets()
    choice = selected_head()
    m = Matrix(rows)
    receipts = {}
    for name in ('D','NLI'):
        root = HERE/name
        sig = stamp(root/'sealed.json',dict(records=sha(root/'records.json'),session=sha(root/'session.json')))
        receipt = root/'audit.json'
        session = read(root/'session.json')
        run = read(root/'records.json')
        require(read(receipt)==dict(seal=sig,replayed=True) and run['session']==sha(root/'session.json')
                and session['inputs']==object_sha(rows) and session['registration']==lock
                and len(run['controls'])==3 and list(run['cases'])==m.ids,'Unsealed '+name)
        receipts[name] = sha(receipt)
        values = []
        for r in rows:
            record = run['cases'][r['id']]
            if name=='NLI':
                require(record['record']==sha(root/'journal'/(r['id']+'.json')),'NLI journal changed')
            values.append(basic(name,r,record))
        m.values[name] = values
    m.extend(STAGE,CORE,rows,lock)
    receipts.update({key:sha(HERE/key/'replay.json') for key in CORE})
    no_ref,cost = None,None
    if choice['requires_blank']:
        no_ref,cost,audits = load_blank(HERE/'blank',rows,lock)
        receipts.update({'blank_'+k:v for k,v in audits.items()})
    ret = predictions(m,choice,no_ref,cost,old_lock())
    require(set(receipts)==set(read(HERE/'protocol.json')['readers']) and
            [e['id'] for e in ret]==m.ids and registration()==lock,'Measurements incomplete')
    return ret,dict(registration=lock,audits=receipts)


def commit(create=False):
    rows,proof = reconstruct()
    path = HERE/'predictions.json'
    if create:
        put(path,rows)
    require(read(path)==rows,'Reconstruction drift')
    return stamp(HERE/'predictions.lock.json',dict(**proof,cases=sha(path)),create)


def sealed():
    lock = read(HERE/'predictions.lock.json')
    require(lock['registration']==registration() and set(lock['audits'])==set(read(HERE/'protocol.json')['readers'])
            and lock['cases']==sha(HERE/'predictions.json'),'Verify all predictions before review')
    return sha(HERE/'predictions.lock.json')


if __name__=='__main__':
    arg = argparse.ArgumentParser()
    arg.add_argument('mode',choices=['register','D','audit-D','NLI','audit-NLI','4B','commit','replay'])
    mode = arg.parse_args().mode
    if mode=='register':
        print(registration(True))
    elif mode in ('D','audit-D'):
        baseline(mode.startswith('audit'))
    elif mode in ('NLI','audit-NLI'):
        entail(mode.startswith('audit'))
    elif mode=='4B':
        read4()
    else:
        print('Prediction lock',commit(mode=='commit'))
