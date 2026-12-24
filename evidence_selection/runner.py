"""Immutable per-call journals, prospective freeze and complete control-flow audit."""
import copy
import json
import math
import time
from collections import Counter
from pathlib import Path

from accuracy_backend import decision_from_generation
from benchmark_eval.data import validate_bundle
from evidence_selection.policy import Backend, Replay
from next_eval.common import ROOT, read, sha, object_sha, write_new, require, now, validate_inputs
from next_eval.runner import calibration, order, check_prefix
from review_diagnostic import sources as old_sources, save_call
from scripts.audit_accuracy import check_generation

PROTOCOL = {'version':'evidence-selection-s1', 'arms':['D','F','H','S'], 'eligible':['S'],
            'caps':{'extract':256,'feedback':64,'verify':16,'decision':16},
            'max_ids':4, 'max_candidates':1, 'seed':42, 'bootstrap_repetitions':10000,
            'selection':'S accuracy > D; each strict FNR, inclusive missed, FPR <= D',
            'human_event_review':False, 'semantic_reference_available':False}
FILES = ('evidence_selection/__init__.py','evidence_selection/policy.py',
         'evidence_selection/runner.py','evidence_selection/metrics.py',
         'scripts/evidence_selection.py','tests/test_evidence_selection.py',
         'docs/EVIDENCE_SELECTION_PROTOCOL.md')
BUNDLE = ROOT/'data/pipeline_repair_v1'


def sources():
    return {**old_sources(), **{p:sha(ROOT/p) for p in FILES}}


def freeze(stage, output, selection_path=None):
    require(stage in ('dev','test','semantic'), 'Unknown stage')
    validate_bundle(BUNDLE)
    selection = None
    if stage != 'dev':
        from evidence_selection.metrics import validate_selection
        require(selection_path is not None, 'Selection required')
        selected = validate_selection(selection_path)
        require(selected['selected_arm'] == 'S', 'No qualified S: keep test sealed')
        selection = {'file':str(Path(selection_path).resolve()), 'sha256':sha(selection_path)}
    else:
        require(selection_path is None, 'Unexpected selection')
    split = 'dev' if stage == 'dev' else 'test'
    ip, gp = BUNDLE/f'{split}.inputs.json', BUNDLE/f'{split}.dataset.json'
    if stage == 'semantic':
        ip, gp = ROOT/'data/next_eval_v2/inputs.json', ROOT/'data/next_eval_v2/dataset.json'
    rows = read(ip)
    if stage == 'semantic':
        ids = set(read(gp)['semantic_ids'])
        rows = [r for r in rows if r['id'] in ids]
    value = {'created_at_utc':now(), 'stage':stage, 'protocol':PROTOCOL,
             'sources_sha256':sources(), 'model':read(ROOT/'config.json'),
             'calibration_sha256':object_sha(calibration()),
             'manifest_sha256':sha(BUNDLE/'manifest.json'),
             'inputs_file':ip.relative_to(ROOT).as_posix(), 'inputs_sha256':sha(ip),
             'gold_file':gp.relative_to(ROOT).as_posix(), 'gold_sha256':sha(gp),
             'ids':[r['id'] for r in rows], 'selection':selection,
             'arms':['D','F','H','S'] if stage == 'dev' else ['S'] if stage == 'semantic' else ['D','F','S']}
    validate(value)
    write_new(output,value)
    return value


def validate(frozen):
    require(frozen['protocol'] == PROTOCOL and frozen['sources_sha256'] == sources(), 'Source/protocol changed')
    require(frozen['model'] == read(ROOT/'config.json'), 'Model changed')
    require(frozen['calibration_sha256'] == object_sha(calibration()), 'Calibration changed')
    require(frozen['manifest_sha256'] == sha(BUNDLE/'manifest.json'), 'Bundle changed')
    manifest = read(BUNDLE/'manifest.json')
    for p,digest in manifest['artifacts_sha256'].items():
        require(sha(BUNDLE/p) == digest, 'Data artifact changed')
    for p,digest in manifest['history_sha256'].items():
        require(sha(ROOT/p) == digest, 'Historical artifact changed')
    stage = frozen['stage']
    require(stage in ('dev','test','semantic'), 'Unknown stage')
    prefix = 'data/next_eval_v2/' if stage == 'semantic' else 'data/pipeline_repair_v1/'+stage+'.'
    for stem,name in (('inputs','inputs.json'),('gold','dataset.json')):
        require(frozen[stem+'_file'] == prefix+name, 'Unexpected data path')
        require(sha(ROOT/frozen[stem+'_file']) == frozen[stem+'_sha256'], 'Input/gold changed')
    rows = read(ROOT/frozen['inputs_file'])
    if stage == 'semantic':
        ids = set(read(ROOT/frozen['gold_file'])['semantic_ids'])
        rows = [r for r in rows if r['id'] in ids]
    validate_inputs(rows)
    require([r['id'] for r in rows] == frozen['ids'], 'Input order changed')
    require(len(rows) == {'dev':56,'test':120,'semantic':60}[stage], 'Incomplete census')
    require(frozen['arms'] == (['D','F','H','S'] if stage == 'dev' else ['S'] if stage == 'semantic' else ['D','F','S']), 'Arms changed')
    if stage == 'dev':
        require(frozen['selection'] is None, 'Unexpected selection')
    else:
        from evidence_selection.metrics import validate_selection
        selection = frozen['selection']
        require(selection and sha(selection['file']) == selection['sha256'], 'Selection changed')
        chosen = validate_selection(selection['file'])
        require(chosen['selected_arm'] == 'S' and chosen['created_at_utc'] <= frozen['created_at_utc'], 'Test not authorized')
    return rows


def audit(run, frozen, freeze_path, tokenizer=None):
    rows = validate(frozen)
    require(run['freeze_sha256'] == sha(freeze_path) and run['stage'] == frozen['stage'], 'Run binding differs')
    require(run['completed'] is True and frozen['created_at_utc'] <= run['created_at_utc'] <= run['completed_at_utc'], 'Incomplete/invalid timing')
    check_prefix(run,rows,frozen['arms'],True)
    e = run['execution']
    actual = {k:e[k] for k in ('runtime','actual_dtype','actual_revision','attention_implementation','device_map')}
    actual['terminator_id'] = run['terminator_id']
    require(actual == calibration()['execution'], 'Actual runtime differs')
    eos = e['model_generation_config']['eos_token_id']
    require(run['eos_ids'] == (eos if isinstance(eos,list) else [eos]), 'EOS changed')
    counts = Counter()
    for original,row in zip(rows,run['results']):
        for arm,result in row['arms'].items():
            for key in ('elapsed_seconds','peak_cuda_allocated_bytes'):
                require(type(result[key]) in (int,float) and math.isfinite(result[key]) and result[key] >= 0, 'Bad cost')
            Replay(result).check(original,arm)
            for call in result['calls']:
                role = call['role']
                check_generation(call['generation'],frozen['model'],run['eos_ids'],
                                 {'feedback':'review','verify':'decision'}.get(role,role),counts,
                                 labels=('TRUE','FALSE','UNKNOWN') if role in ('decision','verify') else None,
                                 tokenizer=tokenizer)
            for step in result['rounds']:
                for c in step['extraction']['accepted']:
                    require(original['text'][c['start_idx']:c['end_idx']] == c['claim'], 'Claim position differs')
            for q in result.get('selected_evidence',[]):
                original_qa = original['evidence'][int(q['id'][1:])-1]
                require(q['question'] == original_qa['question'] and
                        original_qa['answer'][q['answer_start_idx']:q['answer_end_idx']] == q['answer'], 'QA provenance differs')
                counts['selected_full_qa'] += 1
            counts['arm_results'] += 1
    return {'passed':True,'samples':len(rows),'counts':dict(counts),'run_sha256':object_sha(run),
            'freeze_sha256':sha(freeze_path),'tokenizer_replayed':tokenizer is not None,
            'limits':'Stored-score arithmetic and tokenizer reconstruction, not a fresh logits forward or semantic proof.'}


class JournalBackend(Backend):
    """Persist raw completed generations before any parser sees them; replay exact prefixes."""
    def __init__(self,base,folder,torch):
        super().__init__(base)
        self.folder,self.torch,self.position = folder,torch,0
        folder.mkdir(parents=True,exist_ok=True)
        require(not list(folder.glob('*.pending')), 'Pending write requires explicit recovery')
        paths = sorted(folder.glob('call_*.json'))
        require(all(p.name == f'call_{i:03d}.json' for i,p in enumerate(paths)), 'Non-prefix call files')
        self.records = [read(p) for p in paths]

    def generate(self,system,request,role):
        expected = [{'role':'system','content':system},
                    {'role':'user','content':json.dumps(request,ensure_ascii=False)}]
        if self.position < len(self.records):
            record = self.records[self.position]
            require(record['role'] == role and record['generation']['messages'] == expected, 'Resume prompt/order changed')
        else:
            self.torch.cuda.synchronize()
            self.torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            g = super().generate(system,request,role)
            self.torch.cuda.synchronize()
            record = {'role':role,'generation':g,'elapsed_seconds':time.perf_counter()-start,
                      'peak_cuda_allocated_bytes':self.torch.cuda.max_memory_allocated()}
            save_call(self.folder/f'call_{self.position:03d}.json',record)
            self.records.append(record)
        self.position += 1
        return copy.deepcopy(record['generation'])

    def finish(self,result):
        require(self.position == len(self.records), 'Extra journal calls')
        # Trace label alignment is a deterministic postprocessing operation.
        for record,call in zip(self.records,result['calls']):
            g = record['generation']
            if record['role'] in ('decision','verify'):
                g = decision_from_generation(g)['generation']
            require(call == {'role':record['role'],'generation':g}, 'Journal/result mismatch')
        return {**result,'elapsed_seconds':sum(r['elapsed_seconds'] for r in self.records),
                'peak_cuda_allocated_bytes':max(r['peak_cuda_allocated_bytes'] for r in self.records),
                'cost_scope':'Sum of measured generation durations, excluding model loading, parsing, journal I/O and replay.'}


def execute(freeze_path, output, cache_dir, resume=False):
    from scripts.check_accuracy import load_backend
    from scripts.check_calibrated_accuracy import validate_execution
    freeze_path,output = Path(freeze_path).resolve(),Path(output).resolve()
    frozen = read(freeze_path)
    rows = validate(frozen)
    require(not output.exists(), 'Completed output already exists')
    folder = output.with_suffix('.journal')
    require(folder.exists() == resume, 'Existing journal requires explicit resume; new run requires new path')
    folder.mkdir(parents=True,exist_ok=True)
    require(not list(folder.rglob('*.pending')), 'Pending write requires explicit recovery')
    base,execution,torch = load_backend(frozen['model'],Path(cache_dir))
    terminator = validate_execution(base,execution,calibration())
    eos = base.model.generation_config.eos_token_id
    header = {'stage':frozen['stage'],'freeze_file':str(freeze_path),'freeze_sha256':sha(freeze_path),
              'execution':execution,'terminator_id':terminator,'eos_ids':eos if isinstance(eos,list) else [eos]}
    if resume:
        session = read(folder/'session.json')
        require(all(session[k] == header[k] for k in header), 'Resume session differs')
    else:
        session = {**header,'created_at_utc':now()}
        write_new(folder/'session.json',session)
    run = {**session,'completed':False,'results':[]}
    index = 0
    for i,row in enumerate(rows):
        target = {'id':row['id'],'source':row['text'],'arms':{}}
        for arm in order(frozen['arms'],i):
            arm_folder = folder/f'arm_{index:03d}'
            binding = {'index':index,'id':row['id'],'arm':arm}
            if arm_folder.exists():
                require(read(arm_folder/'binding.json') == binding, 'Arm binding differs')
            else:
                arm_folder.mkdir()
                write_new(arm_folder/'binding.json',binding)
            try:
                backend = JournalBackend(base,arm_folder,torch)
                # A completed arm is replayed from journal without invoking the model.
                result = backend.finish(backend.run(row,arm))
                Replay(result).check(row,arm)
                if (arm_folder/'result.json').exists():
                    require(read(arm_folder/'result.json') == result, 'Stored result differs')
                else:
                    save_call(arm_folder/'result.json',result)
                target['arms'][arm] = result
            except Exception as exc:
                write_new(folder/f'failure_{time.time_ns()}.json',
                          {**binding,'at_utc':now(),'exception_type':type(exc).__name__,'message':str(exc)})
                raise
            index += 1
        run['results'].append(target)
        print(f'{i+1}/{len(rows)} complete',flush=True)
    require({p.name for p in folder.glob('arm_*')} == {f'arm_{i:03d}' for i in range(index)}, 'Extra arm journal')
    run.update(completed=True,completed_at_utc=now())
    audit(run,frozen,freeze_path,base.tokenizer)
    write_new(output,run)
    return run
