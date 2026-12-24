"""One inference panel. Read only the sealed inputs until every decision is committed."""
import argparse

from direct_study.boundary import bind,seal_run,stamp
from direct_study.common import check_packet,object_sha,put,read,require,sha
from direct_study.features import basic
from direct_study.readings import controls
from next_eval.common import checkpoint,now
from transfer_study.base import HERE,PREVIOUS,CURRENT,ORIGINAL,old_lock
from transfer_study.develop import DIR,SEALED,winner
from transfer_study.readers import measure_group
from transfer_study.signals import Matrix

STAGE = 'new'
RUN = HERE/STAGE
BASE_READS = ['D','NLI','Q4','R4']
FILES = ['transfer_study/'+s+'.py' for s in ('trial','outcomes','review','score')]
FILES += ['tests/test_transfer_evaluation.py','docs/TRANSFER_EVALUATION.md','docs/DIRECT_REVIEW.md',
          'direct_study/review.py','direct_study/review.html','direct_study/metrics.py',
          'accuracy_study/statistics.py']


def registration(create=False):
    selected = winner()
    readers = list(dict.fromkeys(BASE_READS+selected['needs']))
    require(set(readers)<=set(BASE_READS+list(CURRENT)), 'Unregistered measurement')
    data = dict(new=sha(HERE/'winner.json'),old=sha(PREVIOUS/'choice.json'),dataset=SEALED,
                readers=readers,code=bind(FILES))
    return stamp(RUN/'protocol.json',data,create)


def packets():
    lock = registration()
    meta = read(DIR/'manifest.json')
    rows = read(DIR/'packets.json')
    ids = [r['id'] for r in rows]
    require(object_sha(rows)==meta['packets'] and object_sha(ids)==meta['order']
            and len(set(ids))==len(ids)==meta['n']==1380, 'Input lock changed')
    for row in rows:
        check_packet(row)
    return lock,rows


def log_run(name,data,live):
    folder = RUN/name
    if live:
        seal_run(folder,data)
    else:
        seal = stamp(folder/'sealed.json',dict(records=sha(folder/'records.json'),session=sha(folder/'session.json')))
        require(data==read(folder/'records.json'),'Replay drift for '+name)
        put(folder/'audit.json',dict(replayed=True,sealed=seal))
        print(now(),name,'replayed',len(data['cases']),flush=True)


def d_records(rows,lock,tok,live=None):
    from accuracy_study.run import Capture,LABEL_IDS,observe_case
    from mechanism_study.run import HEALTH,Journal
    from scripts.math_task_run import EXPECTED_STATE,state

    ref = read(PREVIOUS/'dev/D/session.json')
    directory = RUN/'D'
    meta = dict(cfg=ref['cfg'],mode='bf16',stage=STAGE,registration=lock,inputs=object_sha(rows))
    engine,torch = None,None
    if live:
        engine,execution,torch = live
        eos = engine.model.generation_config.eos_token_id
        put(directory/'session.json',dict(**meta,state=state(engine,torch),execution=execution,
                                         eos=eos if isinstance(eos,list) else [eos]))
    session = read(directory/'session.json')
    fields = ('device_map','actual_revision','actual_dtype','attention_implementation',
              'sdpa_backend','math_reduced_precision','bf16_gemm_reduction','all_parameter_dtypes')
    require(all(tok.encode(k,add_special_tokens=False)==[v] for k,v in LABEL_IDS.items()) and
            all(session[k]==v for k,v in meta.items()) and session['state']==EXPECTED_STATE and
            session['eos']==ref['eos'] and all(session['execution'][f]==ref['execution'][f] for f in fields),
            'Original D settings changed')
    log = Journal(directory,session,tok,engine,torch)
    log.controller = Capture(engine)
    health = [log.health(q) for q in HEALTH[:-1]]
    out = {}
    for i,row in enumerate(rows):
        out[row['id']] = observe_case(log,row,i,['D'],['D'],None)
        if live and (i+1)%200==0:
            print(now(),STAGE,'D',i+1,flush=True)
    health.append(log.health(HEALTH[-1]))
    require(len(health)==3 and all(q['exact_copy'] for q in health) and
            len(rows)+len(health)==len(log.seen)==log.stats['tokenizer_replayed_calls']==log.stats['generation_calls']
            and {p.relative_to(directory).as_posix() for p in (directory/'journal').rglob('*.json')}==log.seen,
            'D controls or projection failed')
    result = dict(session=sha(directory/'session.json'),cases=out,controls=health,stats=dict(log.stats))
    log_run('D',result,live is not None)


def baseline(audit):
    from direct_study.baseline import registration as prior
    from mechanism_study.run import runtime
    from model_format_runtime import CACHE,snapshot
    from relation_study import snapshot_hashes
    from transformers import AutoTokenizer

    lock,rows = packets()
    model = prior()
    cfg = model['model']
    if not audit and not (RUN/'D/sealed.json').exists():
        require(snapshot_hashes(CACHE,cfg)==model['snapshot'],'Different D snapshot')
        with runtime('bf16',cfg,HERE/'runtime/D') as live:
            d_records(rows,lock,live[0].tokenizer,live)
    tokenizer = AutoTokenizer.from_pretrained(str(snapshot(cfg)),local_files_only=True,use_fast=True)
    require(lock==registration(),'Registration drift')
    d_records(rows,lock,tokenizer)


def nli_records(rows,lock,tokenizer,backend=None):
    from direct_study.entailment import features,pairs,register
    from grounded_validation import nli

    ref = read(PREVIOUS/'dev/NLI/session.json')
    directory = RUN/'NLI'
    meta = dict(registration=lock,reader=register(False),inputs=object_sha(rows),stage=STAGE)
    if backend:
        put(directory/'session.json',dict(**meta,execution=backend.execution))
    session = read(directory/'session.json')
    require(all(session[k]==v for k,v in meta.items()) and session['execution']==ref['execution'],
            'NLI model or environment changed')
    out,health = {},[]
    for r in [*controls()[:2],*rows,controls()[-1]]:
        sid = r['id']
        ps = pairs(r)
        path = directory/'journal'/(sid+'.json')
        entry = dict(session=object_sha(session),packet=object_sha(r),id=sid)
        if not path.exists():
            require(backend is not None,'Missing NLI journal')
            path.parent.mkdir(exist_ok=True,parents=True)
            checkpoint(path,dict(**entry,outputs=[backend.predict(*p) for p in ps],utc=now()))
        row = read(path)
        require(all(row[k]==v for k,v in entry.items()) and len(row['outputs'])==len(ps),'NLI join')
        for pair,val in zip(ps,row['outputs']):
            nli.audit_prediction(val,tokenizer,*pair,nli.EXPECTED_LABELS['large'])
        value = features(row['outputs'])
        if sid.startswith('CHECK-'):
            health.append(value['joint'])
        else:
            out[sid] = dict(**value,record=sha(path))
            if backend and len(out)%300==0:
                print(now(),STAGE,'NLI',len(out),flush=True)
    require(health==read(PREVIOUS/'dev/NLI/records.json')['controls'] and
            {p.stem for p in (directory/'journal').glob('*.json')}==set(out)|{r['id'] for r in controls()},
            'NLI controls failed')
    log_run('NLI',dict(session=sha(directory/'session.json'),cases=out,controls=health),backend is not None)


def entail(audit):
    from grounded_validation import nli
    from transformers import AutoTokenizer

    lock,rows = packets()
    if not audit and not (RUN/'NLI/sealed.json').exists():
        live = nli.NliBackend('large')
        nli_records(rows,lock,live.tokenizer,live)
    tokenizer = AutoTokenizer.from_pretrained(str(nli.snapshot('large')),use_fast=True,local_files_only=True)
    require(lock==registration(),'NLI lock changed')
    nli_records(rows,lock,tokenizer)


def newer():
    lock,rows = packets()
    expected = read(RUN/'protocol.json')['readers']
    signals = [s for s in ORIGINAL+CURRENT if s in expected]
    measure_group([(STAGE,signals,lock,rows)])


def matrix():
    lock,rows = packets()
    m = Matrix(rows)
    for name in ('D','NLI'):
        directory = RUN/name
        seal = stamp(directory/'sealed.json',dict(records=sha(directory/'records.json'),
                                                   session=sha(directory/'session.json')))
        data = read(directory/'records.json')
        session = read(directory/'session.json')
        require(read(directory/'audit.json')==dict(replayed=True,sealed=seal) and
                data['session']==sha(directory/'session.json') and session['registration']==lock and
                session['inputs']==object_sha(rows) and list(data['cases'])==m.ids,'Incomplete '+name)
        values = []
        for r in rows:
            case = data['cases'][r['id']]
            if name=='NLI':
                require(sha(directory/'journal'/(r['id']+'.json'))==case['record'],'NLI output changed')
            values.append(basic(name,r,case))
        m.values[name] = values
    expected = read(RUN/'protocol.json')['readers']
    m.extend(STAGE,[s for s in ORIGINAL+CURRENT if s in expected],rows,lock)
    return lock,m


def form(m,chosen,old):
    c,origin = m.frozen(old)
    s,score = m.challenger(chosen)
    d = m.verdict('D')
    extra = {k:m.verdict(k) for k in CURRENT if k in m.values}
    require(len(c)==len(s)==len(d)==len(m.ids),'Incomplete final decisions')
    outputs = []
    for i,sid in enumerate(m.ids):
        expense = {name:m.expense(group,i) for name,group in
                   [('D',['D']),('C',BASE_READS),('S',chosen['needs'])]}
        outputs.append(dict(id=sid,D=d[i],C=c[i],S=s[i],c_score=origin[i].item(),s_score=score[i].item(),
                            directional={k:v[i] for k,v in extra.items()},
                            D_label_lp=m.values['D'][i]['label_lp'],deferred=m.values['NLI'][i]['deferred'],
                            costs=expense))
    return outputs


def commit(create=False):
    lock,m = matrix()
    result = form(m,winner(),old_lock())
    file = RUN/'predictions.json'
    if create:
        put(file,result)
    require(read(file)==result and registration()==lock,'Recomputed decisions disagree')
    audits = {s:sha(RUN/s/('audit.json' if s in ('D','NLI') else 'replay.json')) for s in m.values}
    return stamp(RUN/'predictions.lock.json',dict(predictions=sha(file),registration=lock,audits=audits),create)


def sealed():
    lock = registration()
    seal = read(RUN/'predictions.lock.json')
    require(seal['registration']==lock and seal['predictions']==sha(RUN/'predictions.json') and
            set(seal['audits'])==set(read(RUN/'protocol.json')['readers']), 'Unsealed final predictions')
    return sha(RUN/'predictions.lock.json')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','D','NLI','newer','commit','replay','audit-D','audit-NLI'))
    opt = p.parse_args().mode
    if opt=='register':
        print(registration(True))
    elif opt in ('D','audit-D'):
        baseline(opt!='D')
    elif opt in ('NLI','audit-NLI'):
        entail(opt!='NLI')
    elif opt=='newer':
        newer()
    else:
        print('Prediction lock',commit(opt=='commit'))
