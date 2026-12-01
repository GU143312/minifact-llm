"""Freeze, execute and audit the independent inherited-label study."""
import math
import time
from collections import Counter
from pathlib import Path

from benchmark_eval.backend import CAPS
from pipeline_rounds.backend import AdjustmentBackend, ReplayAdjustmentBackend
from benchmark_eval.data import validate_bundle
from next_eval.common import (ROOT, read, sha, object_sha, write_new, checkpoint, now,
                              require, source_contract, validate_inputs)
from next_eval.runner import relative, order, check_prefix, calibration
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution
from scripts.audit_accuracy import check_generation

PROTOCOL = {'version':'minifact-bounded-adjustments-v1', 'study_type':'inherited_label_classification',
            'caps':CAPS, 'max_extraction_attempts':2, 'seed':42,
            'max_adjustments':2, 'bootstrap_repetitions':10000,
            'selection':'accuracy > D; strict FNR, inclusive missed, FPR <= D; accuracy, tokens, time, P1 tie-break',
            'human_event_review':False, 'semantic_reference_available':False,
            'semantic_metrics':None, 'formal_delivery_complete':False}


def sources(adjustment):
    from benchmark_eval.runner import sources as original_sources
    require(adjustment in (1,2), 'Only two adjustment rounds')
    files = ['pipeline_rounds/__init__.py','pipeline_rounds/backend.py',
             'pipeline_rounds/runner.py','pipeline_rounds/metrics.py',
             'scripts/pipeline_adjustments.py','docs/PIPELINE_ADJUSTMENTS_PROTOCOL.md',
             'tests/test_pipeline_rounds.py']
    files += [f'pipeline_rounds/round{i}.py' for i in range(1,adjustment+1)]
    if adjustment == 2:
        files += ['docs/PIPELINE_ADJUSTMENT_ROUND2.md','tests/test_pipeline_round2.py']
    return {**original_sources(), **{name:sha(ROOT/name) for name in files}}


def freeze(stage, bundle, output, selection_path=None, adjustment=1, prior_selection_path=None):
    require(stage in ('dev','test','semantic'), 'Unknown stage')
    bundle = Path(bundle).resolve()
    validate_bundle(bundle)
    require(adjustment in (1,2), 'Only two adjustments permitted')
    prior = None
    if stage == 'dev' and adjustment == 2:
        from pipeline_rounds.metrics import validate_selection
        require(prior_selection_path is not None, 'Round 2 requires completed round-1 selection')
        previous = validate_selection(prior_selection_path)
        require(previous['adjustment'] == 1 and previous['selected_arm'] is None,
                'Stop at first eligible round; cannot continue after selection')
        prior = {'file':str(Path(prior_selection_path).resolve()), 'sha256':sha(prior_selection_path)}
    else:
        require(prior_selection_path is None, 'Unexpected prior selection')
    selection = None
    if stage in ('test','semantic'):
        require(selection_path is not None, 'Selection required before test/semantic regression')
        from pipeline_rounds.metrics import validate_selection
        chosen = validate_selection(selection_path)
        require(chosen['adjustment'] == adjustment, 'Selection from different adjustment')
        require(chosen['selected_arm'] in ('P1','P2'), 'No qualified candidate: keep test sealed')
        selection = {'file':relative(selection_path), 'sha256':sha(selection_path),
                     'selected_arm':chosen['selected_arm']}
    split = 'dev' if stage == 'dev' else 'test'
    input_path, gold_path = bundle/f'{split}.inputs.json', bundle/f'{split}.dataset.json'
    if stage == 'semantic':
        input_path, gold_path = ROOT/'data/next_eval_v2/inputs.json', ROOT/'data/next_eval_v2/dataset.json'
    rows = read(input_path)
    if stage == 'semantic':
        ids = set(read(gold_path)['semantic_ids'])
        rows = [r for r in rows if r['id'] in ids]
    validate_inputs(rows)
    arms = ['D','F','P1','P2'] if stage == 'dev' else ['D','F',selection['selected_arm']]
    if stage == 'semantic': arms = [selection['selected_arm']]
    value = {'schema_version':1, 'created_at_utc':now(), 'stage':stage, 'protocol':PROTOCOL,
             'bundle':relative(bundle), 'manifest_sha256':sha(bundle/'manifest.json'),
             'files_sha256':sources(adjustment), 'adjustment':adjustment, 'prior_selection':prior, 'model':read(ROOT/'config.json'),
             'inputs_file':relative(input_path), 'inputs_sha256':sha(input_path),
             'gold_file':relative(gold_path), 'gold_sha256':sha(gold_path),
             'ids':[r['id'] for r in rows], 'arms':arms, 'selection':selection,
             'calibration_sha256':object_sha(calibration()),
             'scope':'exposed_semantic_regression' if stage == 'semantic' else 'inherited_label_classification'}
    write_new(output,value)
    return value


def validate_freeze(frozen):
    require(frozen['protocol'] == PROTOCOL and frozen['files_sha256'] == sources(frozen['adjustment']), 'Code/protocol changed')
    require(frozen['model'] == read(ROOT/'config.json'), 'Model configuration changed')
    require(frozen['calibration_sha256'] == object_sha(calibration()), 'Runtime calibration changed')
    bundle = ROOT/frozen['bundle']
    require(sha(bundle/'manifest.json') == frozen['manifest_sha256'], 'Manifest changed')
    manifest = read(bundle/'manifest.json')
    for name,digest in manifest['artifacts_sha256'].items():
        require(sha(bundle/name) == digest, 'Dataset artifact changed')
    for name,digest in manifest['history_sha256'].items():
        require(sha(ROOT/name) == digest, 'Historical input changed')
    for stem in ('inputs','gold'):
        require(sha(ROOT/frozen[stem+'_file']) == frozen[stem+'_sha256'], f'{stem} changed')
    stage = frozen['stage']
    if stage == 'dev' and frozen['adjustment'] == 2:
        prior = frozen['prior_selection']
        require(prior and sha(prior['file']) == prior['sha256'], 'Previous selection changed')
        previous = read(prior['file'])
        require(previous['adjustment'] == 1 and previous['selected_arm'] is None and
                previous['created_at_utc'] <= frozen['created_at_utc'], 'Invalid adjustment order')
        for stem in ('run','freeze'):
            require(sha(previous[stem+'_file']) == previous[stem+'_sha256'], 'Prior evidence changed')
    else:
        require(frozen['prior_selection'] is None, 'Unexpected previous round')
    require(stage in ('dev','test','semantic'), 'Unknown stage')
    split = 'dev' if stage == 'dev' else 'test'
    expected_input = ROOT/'data/next_eval_v2/inputs.json' if stage == 'semantic' else bundle/f'{split}.inputs.json'
    expected_gold = ROOT/'data/next_eval_v2/dataset.json' if stage == 'semantic' else bundle/f'{split}.dataset.json'
    require(relative(expected_input) == frozen['inputs_file'] and relative(expected_gold) == frozen['gold_file'], 'Unexpected data paths')
    rows = read(expected_input)
    if stage == 'semantic':
        # IDs were bound to the reference subset at freeze time. No gold is loaded for inference.
        rows = [r for r in rows if r['id'] in frozen['ids']]
    validate_inputs(rows)
    require([r['id'] for r in rows] == frozen['ids'], 'Input order/IDs changed')
    selection = frozen['selection']
    if stage == 'dev':
        require(selection is None and frozen['arms'] == ['D','F','P1','P2'] and len(rows) == 56, 'Bad dev stage')
    else:
        require(selection and sha(ROOT/selection['file']) == selection['sha256'], 'Selection binding changed')
        chosen = read(ROOT/selection['file'])
        require(chosen['adjustment'] == frozen['adjustment'], 'Selection adjustment differs')
        require(chosen['selected_arm'] == selection['selected_arm'] and chosen['selected_arm'] in ('P1','P2'), 'Invalid selection')
        for stem in ('run','freeze'):
            require(sha(ROOT/chosen[stem+'_file']) == chosen[stem+'_sha256'], 'Selected development evidence changed')
        require(chosen['created_at_utc'] <= frozen['created_at_utc'], 'Selection after test freeze')
        expected_arms = [chosen['selected_arm']] if stage == 'semantic' else ['D','F',chosen['selected_arm']]
        require(frozen['arms'] == expected_arms and len(rows) == (60 if stage == 'semantic' else 120), 'Bad test/semantic stage')
    return rows


def audit(run, frozen, freeze_path, tokenizer=None, allow_partial=False):
    rows = validate_freeze(frozen)
    require(run['freeze_sha256'] == sha(freeze_path) and run['freeze_file'] == relative(freeze_path), 'Run/freeze mismatch')
    require(run['stage'] == frozen['stage'] and run['adjustment'] == frozen['adjustment'], 'Run stage/adjustment differs')
    require(run['completed'] is True or allow_partial, 'Incomplete run')
    require(run['created_at_utc'] >= frozen['created_at_utc'], 'Run predates freeze')
    if run['completed']:
        require(run['completed_at_utc'] >= run['created_at_utc'], 'Bad completion time')
    check_prefix(run, rows, frozen['arms'], run['completed'])
    counts = Counter()
    if run['results']:
        e = run['execution']
        expected = {k:e[k] for k in ('runtime','actual_dtype','actual_revision','attention_implementation','device_map')}
        expected['terminator_id'] = run['terminator_id']
        require(expected == calibration()['execution'], 'Actual runtime differs')
        eos = e['model_generation_config']['eos_token_id']
        require(run['eos_ids'] == (eos if isinstance(eos,list) else [eos]), 'EOS config changed')
    for index,row in enumerate(run['results']):
        for arm,result in row['arms'].items():
            require(type(result['elapsed_seconds']) in (int,float) and math.isfinite(result['elapsed_seconds'])
                    and result['elapsed_seconds'] >= 0, 'Bad duration')
            require(type(result['peak_cuda_allocated_bytes']) is int and result['peak_cuda_allocated_bytes'] >= 0, 'Bad memory')
            ReplayAdjustmentBackend(result,frozen['adjustment']).check(rows[index],arm)
            for call in result['calls']:
                role = call['role']
                check_generation(call['generation'],frozen['model'],run['eos_ids'],
                                 {'verify':'decision','feedback':'review'}.get(role,role),counts,
                                 labels=('TRUE','FALSE','UNKNOWN') if role in ('decision','verify') else None,
                                 tokenizer=tokenizer)
            for step in result['rounds']:
                for claim in step['extraction']['accepted']:
                    require(row['source'][claim['start_idx']:claim['end_idx']] == claim['claim'], 'Position mismatch')
                counts['feedback_transitions'] += step['feedback_used']
            counts['arm_results'] += 1
    return {'passed':True, 'completed':run['completed'], 'samples':len(run['results']), 'adjustment':frozen['adjustment'],
            'counts':dict(counts), 'run_sha256':object_sha(run), 'freeze_sha256':sha(freeze_path),
            'tokenizer_replayed':tokenizer is not None,
            'limits':'Stored score arithmetic and tokenizer replay; not fresh model-logit forward verification.'}


def execute(freeze_path, output, cache_dir, resume=False):
    frozen = read(freeze_path)
    rows = validate_freeze(frozen)
    output = Path(output)
    if output.exists():
        require(resume, 'Existing run; require explicit resume')
        run = read(output)
        require(not run['completed'], 'Completed runs cannot resume')
        audit(run,frozen,freeze_path,allow_partial=True)
    else:
        require(not resume, 'Missing checkpoint')
        run = {'stage':frozen['stage'], 'adjustment':frozen['adjustment'], 'created_at_utc':now(), 'completed':False,
               'freeze_file':relative(freeze_path), 'freeze_sha256':sha(freeze_path),
               'results':[], 'interruptions':[]}
        write_new(output,run)
    base,execution,torch = load_backend(frozen['model'],Path(cache_dir))
    terminator = validate_execution(base,execution,calibration())
    if 'execution' in run: require(run['execution'] == execution, 'Runtime changed on resume')
    run['execution'],run['terminator_id'] = execution,terminator
    eos = base.model.generation_config.eos_token_id
    run['eos_ids'] = eos if isinstance(eos,list) else [eos]
    checkpoint(output,run)
    backend = AdjustmentBackend(base,frozen['adjustment'])
    for index,row in enumerate(rows):
        if index == len(run['results']):
            run['results'].append({'id':row['id'],'source':row['text'],'arms':{}})
        target = run['results'][index]['arms']
        for arm in order(frozen['arms'],index):
            if arm in target: continue
            torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            try:
                result = backend.run(row,arm)
                torch.cuda.synchronize()
                result['elapsed_seconds'] = time.perf_counter()-start
                result['peak_cuda_allocated_bytes'] = torch.cuda.max_memory_allocated()
            except Exception as exc:
                run['interruptions'].append({'id':row['id'],'arm':arm,'at_utc':now(),
                                             'exception_type':type(exc).__name__})
                checkpoint(output,run)
                raise
            target[arm] = result
            checkpoint(output,run)
        print(f'{index+1}/{len(rows)} complete',flush=True)
    run['completed'],run['completed_at_utc'] = True,now()
    checkpoint(output,run)
    return run
