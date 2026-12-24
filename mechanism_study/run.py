"""Seal the experiment, then run resumable, input-bound, local-only diagnosis."""
import argparse
from collections import Counter
from contextlib import nullcontext
from importlib.metadata import version
import time

from accuracy_backend import decision_from_generation, LABEL_MAP
from math_task_comparison import HEALTH, HEALTH_PROMPT
from mechanism_study.cohort import DEV_NAME, REPORT, cohort, seal_edits
from mechanism_study.design import case_bf16, case_fp16
from mechanism_study.history import DEFAULT, historic, immutable
from model_format_runtime import CACHE, snapshot
from next_eval.backend import EvaluationBackend
from next_eval.common import ROOT, now, object_sha, read, sha, require, checkpoint, write_new
from relation_study import snapshot_hashes
from runtime_integrity import evaluate
from scripts.audit_accuracy import check_generation, check_messages

BOUND = ['mechanism_study/'+f+'.py' for f in ('__init__','cohort','design','history','run')] + [
    'docs/MECHANISM_W1_3_PROTOCOL.md','runtime_sdpa_math.py','model_format_bf16_runtime.py',
    'model_format_runtime.py','scripts/math_task_run.py','math_task_comparison.py',
    'runtime_integrity.py','relation_study.py','scripts/select_news_structure_validation.py',
    'reports/next_eval_news_20261129.metrics.json',
    *['reports/mechanism_20261213/'+f for f in ('source_edits.json','history.json','pairs_200.csv','exposure.json')]]
MODES = ('bf16','fp16')


def seal(d=DEFAULT, create=False):
    freeze, raw, rows, arms, _ = historic(d)
    checked = seal_edits(d)
    parent = read(d.parent/DEV_NAME/'registration.json')
    fp = freeze['model']
    bf = {**parent['config'], 'max_new_tokens':256}
    require({**fp,'dtype':'bfloat16','attention_implementation':'sdpa','sdpa_backend':'MATH'} == bf,
            'Config differs outside the precision/runtime comparison')
    weights = snapshot_hashes(CACHE, fp)
    require(weights==parent['snapshot_hashes'], 'Checkpoint hashes changed')
    plan = dict(version=1, sources={f:sha(ROOT/f) for f in BOUND},
        packages={k:version(k) for k in ('torch','transformers','accelerate','tokenizers')},
        old_files=freeze['files_sha256'], input_hashes=read(REPORT/'history.json'),
        checked_sha256=object_sha(checked), ordered_inputs_sha256=object_sha(cohort()),
        snapshot=weights, config=dict(bf16=bf,fp16=fp), historic_device_map=raw['execution']['device_map'],
        order=dict(bf16=list(cohort()),fp16=list(rows)), formal_human_metrics=None)
    p=d/'registration.json'
    if create and not p.exists():
        write_new(p, {**plan,'created_at_utc':now()})
    record = read(p)
    require({k:v for k,v in record.items() if k!='created_at_utc'} == plan,'Frozen mechanism inputs differ')
    return record, rows, arms, checked


class Journal:
    def __init__(self, path, session, tokenizer, base=None, torch=None):
        self.path, self.session, self.tokenizer = path, session, tokenizer
        self.base, self.torch = base, torch
        self.stats, self.seen, self.records = Counter(), set(), {}
        self.controller = EvaluationBackend(base)

    def state(self):
        from scripts.math_task_run import state, EXPECTED_STATE
        current = state(self.base,self.torch)
        if self.session['mode']=='bf16':
            require(current==EXPECTED_STATE, 'MATH runtime changed')
        else:
            require(current['attention']=='eager' and current['deterministic'] and
                    not current['tf32_matmul'] and not current['tf32_cudnn'], 'FP16 runtime changed')
        return current

    def emit(self, key, system, request, role):
        require(key not in self.records,'Duplicate call key')
        path = self.path/'journal'/self.sid/(key+'.json')
        name = path.relative_to(self.path).as_posix()
        require(name not in self.seen,'Duplicate journal reference')
        self.seen.add(name)
        if not path.exists():
            require(self.base is not None, 'Missing call ' + name)
            st=self.state()
            self.torch.cuda.synchronize()
            self.torch.cuda.reset_peak_memory_stats()
            start=time.perf_counter()
            g=self.controller.generate(system,request,role)
            self.torch.cuda.synchronize()
            seconds=time.perf_counter()-start
            if role in ('verify','decision'):
                g=decision_from_generation(g)['generation']
            require(st==self.state(),'Backend drift')
            path.parent.mkdir(exist_ok=True,parents=True)
            checkpoint(path,dict(session_sha256=object_sha(self.session),sid=self.sid,key=key,role=role,
                                 generation=g,seconds=seconds,peak_bytes=self.torch.cuda.max_memory_allocated(),
                                 state=st,completed_at_utc=now()))
        data=read(path)
        require(data['session_sha256']==object_sha(self.session) and data['role']==role and
                data['key']==key and data['sid']==self.sid and data['seconds']>0 and data['peak_bytes']>0
                and data['state']==self.session['state'], 'Call binding differs: '+name)
        g=data['generation']
        check_messages(g,system,request)
        audit_role={'verify':'decision','feedback':'review'}.get(role,role)
        check_generation(g,self.session['cfg'],self.session['eos'],audit_role,self.stats,
                         list(LABEL_MAP) if audit_role=='decision' else None,self.tokenizer)
        self.records[key]=data
        return g

    def finish(self, result):
        return {**result,'calls':{k:object_sha(v) for k,v in self.records.items()}}

    def health(self, spec):
        self.sid, self.records = spec['id'], {}
        g=self.emit('copy',HEALTH_PROMPT,{'source':spec['source']},'feedback')
        report=evaluate(g['raw_response'],g['ended_with_eos'],spec['source'])
        require(report['exact_copy'], 'Health failure stored: '+self.sid)
        return self.finish(report)


def runtime(mode, cfg, directory):
    if mode=='bf16':
        from runtime_sdpa_math import load
        return load(cfg,directory/'offload')
    from scripts.check_accuracy import load_backend
    return nullcontext(load_backend(cfg,CACHE))


def execute(mode, d=DEFAULT, audit=False):
    reg, rows, arms, checked=seal(d)
    path=d/mode
    cfg=reg['config'][mode]
    if not audit:
        require(not (path/'completed.json').exists(), 'Use audit for a completed run')
    with (nullcontext((None,None,None)) if audit else runtime(mode,cfg,path)) as (base,ex,torch):
        if audit:
            from transformers import AutoTokenizer
            tokenizer=AutoTokenizer.from_pretrained(str(snapshot(cfg)),use_fast=True,local_files_only=True)
            session=read(path/'session.json')
        else:
            tokenizer=base.tokenizer
            eos=base.model.generation_config.eos_token_id
            from scripts.math_task_run import state
            session=dict(mode=mode, registration_sha256=sha(d/'registration.json'),cfg=cfg,
                         execution=ex, eos=eos if isinstance(eos,list) else [eos],state=state(base,torch))
            immutable(path/'session.json',session)
        require(session['mode']==mode and session['cfg']==cfg and session['registration_sha256']==sha(d/'registration.json')
                and session['execution']['device_map']==reg['historic_device_map'] and
                session['execution']['actual_revision']==cfg['model_revision'] and
                session['execution']['actual_dtype']=='torch.'+cfg['dtype'], 'Session or device map differs')
        if mode=='bf16':
            from scripts.math_task_run import EXPECTED_STATE
            require(session['state']==EXPECTED_STATE,'MATH mode differs')
        else:
            require(session['state']['deterministic'] and session['state']['attention']=='eager'
                    and not session['state']['tf32_matmul'] and not session['state']['tf32_cudnn'],'FP16 mode differs')
        log=Journal(path,session,tokenizer,base,torch)
        health=[log.health(s) for s in HEALTH[:-1]]
        review=cohort()
        cases={}
        for i,sid in enumerate(reg['order'][mode]):
            log.sid,log.records=sid,{}
            if mode=='bf16':
                result=case_bf16(review[sid],checked[sid]['propositions'],i,log.emit)
            else:
                result=case_fp16(rows[sid],arms[sid],i,tokenizer,log.emit)
            cases[sid]=log.finish(result)
            if not audit and (not i or (i+1)%5==0):
                print(now(),mode,i+1,'/',len(reg['order'][mode]),'calls',len(log.seen),flush=True)
        health.append(log.health(HEALTH[-1]))
        require({p.relative_to(path).as_posix() for p in (path/'journal').rglob('*.json')}==log.seen,
                'Orphaned journal file')
        require(all(sha(ROOT/f)==h for f,h in reg['sources'].items()), 'Study changed during run')
        record=dict(session_sha256=sha(path/'session.json'),health=health,cases=cases,stats=dict(log.stats))
        if audit:
            require(read(path/'completed.json')==record, 'Replay differs')
        else:
            write_new(path/'completed.json',record)
        print(mode, 'verified' if audit else 'completed',len(cases),dict(log.stats),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['seal','run','audit'])
    parser.add_argument('mode',choices=MODES,nargs='?')
    args=parser.parse_args()
    if args.stage=='seal':
        print(seal(create=True)[0]['created_at_utc'],sha(DEFAULT/'registration.json'))
    else:
        require(args.mode in MODES,'Specify one precision')
        execute(args.mode,audit=args.stage=='audit')
