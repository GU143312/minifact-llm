"""Post hoc equal-token interventions. Do not use altered statuses for production."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path

from accuracy_backend import decision_from_generation
from math_task_comparison import HEALTH
from mechanism_study.design import messages,rotate,token_ids
from mechanism_study.history import DEFAULT, immutable
from mechanism_study.run import Journal, runtime, seal
from model_format_runtime import snapshot
from next_eval.backend import JUDGE,payload
from next_eval.common import ROOT, now, object_sha, read, require, sha, write_new

NEUTRAL={
    'literal_quote_unverified_semantics':'literal_quote_from_the_input_text',
    'unverified_model_reconstruction':'model_reconstruction_from_source',
    'not_independently_verified':'recorded_in_this_entry'}
CAUTION={
    'literal_quote_unverified_semantics':'literal_quote_semantics_not_checked',
    'unverified_model_reconstruction':'model_rewrite_not_validated',
    'not_independently_verified':'not_checked_by_second_reader'}
FIELDS=('proposition_status','semantic_status')
TESTS=('original','proposition','semantic','both','placeholder','caution','both_no_checks')
TEST_SOURCE='mechanism_study/status_probe.py'
DESIGN='docs/MECHANISM_STATUS_DIAGNOSTIC.md'


def alter(request,kind,tok,old_ids):
    require(kind in TESTS,'Unexpected condition')
    req=deepcopy(request)
    accepted=req['untrusted_analysis'][0]['extraction']['accepted']
    require(accepted and token_ids(tok,request)==old_ids,'Old tokens missing')
    if kind=='original':return req
    fields=FIELDS[:1] if kind=='proposition' else FIELDS[1:] if kind=='semantic' else FIELDS
    replacements=[]
    for claim in accepted:
        for key in fields:
            old=claim[key]
            ids=tok.encode(old,add_special_tokens=False)
            value=(CAUTION[old] if kind=='caution' else ' x'*len(ids) if kind=='placeholder' else NEUTRAL[old])
            new_ids=tok.encode(value,add_special_tokens=False)
            require(len(ids)==len(new_ids),'Token count differs for '+key)
            replacements.append((ids,new_ids))
            claim[key]=value
    # Find the old contiguous status values in the historical template. Everything
    # outside these spans, including delimiters, must be identical in token space.
    expected=old_ids.copy()
    start=0
    for before,after in replacements:
        positions=[i for i in range(start,len(old_ids)-len(before)+1)
                   if old_ids[i:i+len(before)]==before]
        require(positions,'Status tokens not found')
        pos=positions[0]
        expected[pos:pos+len(before)]=after
        start=pos+len(before)
    require(expected==token_ids(tok,req) and len(expected)==len(old_ids),'Tokens changed outside status values')
    return req


def requests(sid,row,arms,tok,d):
    original={**payload(row,'D'),'untrusted_analysis':deepcopy(arms['F']['rounds'])}
    require(messages(JUDGE,original)==arms['F']['generation']['messages'],'F differs')
    parent=d/'fp16/journal'/sid
    requests={}
    for name in ('full','extract'):
        src=deepcopy(original)
        if name=='extract':src['untrusted_analysis'][0]['checks']=[]
        data=read(parent/(name+'.json'))
        require(data['generation']['messages']==messages(JUDGE,src),'Parent payload differs')
        for k in (TESTS[:-1] if name=='full' else TESTS[-1:]):
            requests[k]=alter(src,k,tok,data['generation']['prompt_input_ids'])
    return requests


def register(d,create=False):
    r,rows,arms,_=seal(d)
    cfg=r['config']['fp16']
    ids=[sid for sid in rows if arms[sid]['F']['extraction']['accepted']]
    require(len(ids)==156,'Population changed')
    old=read(d/'fp16/completed.json')
    require(all(all(x['matches'].values()) for x in old['cases'].values()),'Unmatched parent')
    for sid in ids:
        for key in ['full','extract']:
            require(object_sha(read(d/'fp16/journal'/sid/(key+'.json')))==old['cases'][sid]['calls'][key],
                    'Parent trace differs')
    spec=dict(primary_registration_sha256=sha(d/'registration.json'),
        parent_sha256=sha(d/'fp16/completed.json'),original_session_sha256=sha(d/'fp16/session.json'),
        code_sha256=sha(ROOT/TEST_SOURCE),design_sha256=sha(ROOT/DESIGN),cfg=cfg,
        scope='Post hoc status sensitivity only. No method selection.',order=ids,tests=list(TESTS),
        neutral=NEUTRAL,caution=CAUTION)
    target=d/'status/registration.json'
    if create and not target.exists():
        write_new(target,dict(**spec,created_at_utc=now()))
    reg=read(target)
    require({k:v for k,v in reg.items() if k!='created_at_utc'}==spec,'Probe registration differs')
    return reg,rows,arms


def run(stage,d=DEFAULT):
    from transformers import AutoTokenizer
    folder=d/'status'
    reg,rows,arms=register(d,stage=='seal')
    cfg=reg['cfg']
    prev=read(d/'fp16/session.json')
    tok=AutoTokenizer.from_pretrained(str(snapshot(cfg)),local_files_only=True,use_fast=True)
    if stage=='seal':
        for sid in reg['order']: requests(sid,rows[sid],arms[sid],tok,d)
        print('Equal-token inputs checked',len(reg['order'])*len(TESTS),sha(folder/'registration.json'))
        return
    audit=stage=='audit'
    require(audit or not (folder/'completed.json').exists(),'Cannot overwrite a completed probe')
    from contextlib import nullcontext
    with (nullcontext((None,None,None)) if audit else runtime('fp16',cfg,folder)) as (base,ex,torch):
        session={**prev,'registration_sha256':sha(folder/'registration.json')}
        if not audit:
            from scripts.math_task_run import state
            require(state(base,torch)==prev['state'] and ex==prev['execution'],'Original execution environment differs')
            tok=base.tokenizer
            immutable(folder/'session.json',session)
        require(session==read(folder/'session.json'),'Probe session differs')
        log=Journal(folder,session,tok,base,torch)
        health=[log.health(h) for h in HEALTH[:-1]]
        cases={}
        for i,sid in enumerate(reg['order']):
            log.sid,log.records=sid,{}
            data=requests(sid,rows[sid],arms[sid],tok,d)
            order=rotate(TESTS,i)
            labels={}
            for k in order:
                g=log.emit(k,JUDGE,data[k],'decision')
                labels[k]=decision_from_generation(g)['verdict']
                if k=='original':
                    require(g['generated_token_ids']==arms[sid]['F']['generation']['generated_token_ids'],
                            'Original replay drift')
            cases[sid]=log.finish(dict(order=order,verdicts=labels))
            if not audit and (i+1)%10==0:
                print(now(),i+1,len(log.seen),flush=True)
        health.append(log.health(HEALTH[-1]))
        require({p.relative_to(folder).as_posix() for p in (folder/'journal').rglob('*.json')}==log.seen,
                'Orphaned call')
        require(reg['code_sha256']==sha(ROOT/TEST_SOURCE) and reg['design_sha256']==sha(ROOT/DESIGN),
                'Source changed during status probe')
        record=dict(health=health,cases=cases,stats=dict(log.stats),session_sha256=sha(folder/'session.json'))
        if audit:
            require(read(folder/'completed.json')==record,'Audit differs')
        else:
            write_new(folder/'completed.json',record)
        print(stage,len(cases),dict(log.stats))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=('seal','run','audit'))
    run(p.parse_args().stage)
