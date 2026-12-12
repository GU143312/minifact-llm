"""Development selection followed by a separately frozen fresh semantic recheck."""
import argparse
import copy
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import semantic_judgment as method
from semantic_recheck_cases import fixtures
import relation_semantic_diagnostic as old_method
from next_eval.common import now, object_sha, read, require, sha, write_new
from next_eval.runner import calibration, order
from next_eval.backend import payload
from scripts.relation_semantic import same_or_new, audit_one as audit_old
from scripts.audit_accuracy import check_generation
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution
from relation_study import snapshot_hashes
from evidence_selection.runner import JournalBackend

PRIOR = 'reports/relation_semantic_20261201/registration.json'
PRIOR_METRICS = 'reports/relation_semantic_20261201/metrics.json'
FILES = ['semantic_judgment.py', 'semantic_recheck_cases.py', 'scripts/semantic_recheck.py',
         'tests/test_semantic_judgment.py', 'docs/SEMANTIC_RECHECK_PROTOCOL.md']


def bindings():
    previous = read(ROOT/PRIOR)['bindings']
    require(all(sha(ROOT/p) == digest for p, digest in previous.items()), 'Historical source changed')
    return {**previous, **{p: sha(ROOT/p) for p in [PRIOR, PRIOR_METRICS, *FILES]}}


def old_development():
    prior = read(ROOT/PRIOR)
    refs = [r for r in prior['expectations'] if r['kind'] == 'primary']
    wanted = {r['id'] for r in refs}
    return [r for r in prior['inputs'] if r['id'] in wanted], refs


def freeze(stage, directory, cache, development=None):
    config = read(ROOT/'config.json')
    snapshots = snapshot_hashes(cache, config)
    require(snapshots == read(ROOT/PRIOR)['snapshot_sha256'], 'Pinned model snapshot changed')
    new_rows, new_refs = fixtures()
    old_rows, old_refs = old_development()
    require(not {r['text'] for r in new_rows} & {r['text'] for r in old_rows}, 'Fresh statement overlap')
    selection = None
    if stage == 'test':
        require(development is not None, 'Completed development required')
        dev_reg, dev_run, dev_metrics = (read(development/p) for p in ('registration.json', 'run.json', 'metrics.json'))
        require(dev_reg['stage'] == 'dev' and dev_reg['bindings'] == bindings(), 'Development source differs')
        require(dev_run['registration_sha256'] == sha(development/'registration.json'), 'Development binding mismatch')
        require(dev_metrics['run_sha256'] == sha(development/'run.json'), 'Development metrics mismatch')
        require(dev_reg['fresh_inputs_sha256'] == object_sha(new_rows) and
                dev_reg['fresh_expectations_sha256'] == object_sha(new_refs), 'Fresh fixtures changed after development')
        computed = metrics(dev_run, dev_reg)
        computed['run_sha256'] = sha(development/'run.json')
        require(computed == dev_metrics, 'Development selection not reproducible')
        selection = {'arm': dev_metrics['selection']['arm'], 'development_registration_sha256': sha(development/'registration.json'),
                     'development_run_sha256': sha(development/'run.json'),
                     'development_metrics_sha256': sha(development/'metrics.json')}
    rows, refs = (old_rows, old_refs) if stage == 'dev' else (new_rows, new_refs)
    plan = {'version': 'semantic-recheck-v1', 'stage': stage, 'bindings': bindings(),
            'model': config, 'snapshot_sha256': snapshots, 'runtime': calibration()['execution'],
            'inputs': rows, 'expectations': refs, 'fresh_inputs_sha256': object_sha(new_rows),
            'fresh_expectations_sha256': object_sha(new_refs), 'selection': selection,
            'decision_prompts': {str(i): method.decision_prompt(i) for i in range(3)}, 'analysis_prompt': method.REVIEW,
            'analysis_cap': method.ANALYSIS_CAP, 'selection_rule': 'maximize minimum class correct, then total correct, then order agreement; final tie prefers S',
            'scope': 'Agent-authored fictional diagnostic. No news generalization, no hidden human gold, no finetuning, no production promotion.'}
    path = directory/'registration.json'
    if path.exists():
        require({k:v for k,v in read(path).items() if k != 'created_at_utc'} == plan, 'Registration changed')
    else:
        require(not directory.exists() or not list(directory.iterdir()), 'Nonempty unregistered destination')
        write_new(path, {**plan, 'created_at_utc': now()})
    return read(path)


def slots(stage, reference, selected=None):
    if stage == 'dev':
        return [(arm, rotation) for arm in ('S', 'G') for rotation in range(3)]
    return [('S', 0), ('G', 0)] + ([(selected, 1), (selected, 2)] if reference['kind'] == 'primary' else [])


def audit_review(review, row, base, config, eos, stats):
    generation = review['generation']
    require(generation['messages'] == [{'role': 'system', 'content': method.REVIEW},
            {'role': 'user', 'content': json.dumps(method.request_for(row), ensure_ascii=False)}], 'Analysis prompt/input mismatch')
    method.consumed_analysis(review)
    check_generation(generation, {**config, 'max_new_tokens': method.ANALYSIS_CAP}, eos,
                     'extract', stats, labels=(), tokenizer=base.tokenizer)


def execute(stage, directory, cache, development):
    reg = freeze(stage, directory, cache, development)
    require(not (directory/'run.json').exists(), 'Completed run exists; use audit')
    base, runtime, torch = load_backend(reg['model'], cache)
    terminator = validate_execution(base, runtime, calibration())
    adapter = old_method.Adapter(base, terminator)
    eos = base.model.generation_config.eos_token_id
    eos = eos if isinstance(eos, list) else [eos]
    session = {'registration_sha256': sha(directory/'registration.json'), 'execution': runtime, 'terminator': terminator}
    same_or_new(directory/'session.json', session)
    references = {r['id']:r for r in reg['expectations']}
    selected = reg['selection']['arm'] if reg['selection'] else None
    results, stats = [], Counter()
    for index, row in enumerate(reg['inputs']):
        folder = directory/'journal'/row['id']
        review_file = folder/'analysis.json'
        review = read(review_file) if review_file.exists() else method.analyze(base, row)
        audit_review(review, row, base, reg['model'], eos, stats)
        same_or_new(review_file, review)
        analysis = method.consumed_analysis(review)
        result = {'id': row['id'], 'analysis': review, 'classifications': {}, 'baselines': {}}
        variants = slots(stage, references[row['id']], selected)
        variants = variants[index % len(variants):]+variants[:index % len(variants)]
        for arm, rotation in variants:
            key = f'{arm}{rotation}'
            target = folder/(key+'.json')
            used = analysis if arm == 'G' else None
            value = read(target) if target.exists() else method.score(base, terminator, row, rotation, used)
            method.audit_score(value, base.tokenizer, terminator, row, rotation, used)
            same_or_new(target, value)
            result['classifications'][key] = value
            stats['classification_calls'] += 1
            stats['candidate_forwards'] += value['forward_calls']
        if stage == 'test':
            arms = ['D', 'R'] if references[row['id']]['kind'] == 'primary' else ['D']
            for arm in order(arms, index):
                journal = JournalBackend(adapter, folder/arm, torch)
                value = journal.finish(old_method.run_arm(journal, row, arm))
                audit_old(value, row, arm, adapter, reg['model'], eos, stats)
                same_or_new(folder/arm/'result.json', value)
                result['baselines'][arm] = value
        same_or_new(folder/'result.json', result)
        results.append(result)
        print(f'{stage}: {index+1}/{len(reg["inputs"])}; classifications={stats["classification_calls"]}; candidate forwards={stats["candidate_forwards"]}', flush=True)
    require(bindings() == reg['bindings'], 'Frozen source changed during run')
    write_new(directory/'run.json', {'registration_sha256': sha(directory/'registration.json'),
        'session_sha256': sha(directory/'session.json'), 'completed_at_utc': now(),
        'results': results, 'counts': dict(stats)})
    audit(directory, cache)


def fraction(n, total):
    return {'correct': n, 'total': total, 'rate': n/total if total else None}


def metrics(run, reg):
    refs = {r['id']:r for r in reg['expectations']}
    all_rows = {r['id']:r for r in run['results']}
    primary = [r for r in run['results'] if refs[r['id']]['kind'] == 'primary']
    def prediction(row, arm, rotation=0):
        if arm in ('S', 'G'):
            return row['classifications'][f'{arm}{rotation}']['selection']['relation']
        inverse = {v:k for k,v in method.CANONICAL.items()}
        return inverse.get(row['baselines'][arm]['verdict'])
    arms = ['S', 'G'] if reg['stage'] == 'dev' else ['S', 'G', 'D', 'R']
    output = {'registration_sha256': run['registration_sha256'], 'arms': {}, 'order_checks': {},
              'invariance': {}, 'ledger': [], 'generation_audit_counts': run['counts']}
    for arm in arms:
        by_class = {relation: fraction(sum(prediction(r, arm) == relation for r in primary if refs[r['id']]['relation'] == relation),
                    sum(refs[r['id']]['relation'] == relation for r in primary)) for relation in method.RELATIONS}
        by_dimension = {}
        for dimension in sorted({refs[r['id']]['critical_dimension'] for r in primary}):
            members = [r for r in primary if refs[r['id']]['critical_dimension'] == dimension]
            by_dimension[dimension] = fraction(sum(prediction(r, arm) == refs[r['id']]['relation'] for r in members), len(members))
        groups = sorted({refs[r['id']]['group'] for r in primary})
        output['arms'][arm] = {'by_class': by_class, 'correct': sum(v['correct'] for v in by_class.values()),
            'total': len(primary), 'relation_by_critical_condition': by_dimension,
            'complete_triplets': fraction(sum(all(prediction(r, arm) == refs[r['id']]['relation'] for r in primary
                                                 if refs[r['id']]['group'] == group) for group in groups), len(groups)),
            'distribution': dict(Counter(prediction(r, arm) for r in primary))}
    for arm in (['S', 'G'] if reg['stage'] == 'dev' else [reg['selection']['arm']]):
        vectors = [[prediction(r, arm, i) for i in range(3)] for r in primary]
        output['order_checks'][arm] = {'all_orders_agree': fraction(sum(len(set(v)) == 1 for v in vectors), len(primary)),
            'all_orders_correct': fraction(sum(all(x == refs[r['id']]['relation'] for x in v) for r,v in zip(primary, vectors)), len(primary)),
            'first_option_selected': [sum(v[i] == method.ORDERS[i][0] for v in vectors) for i in range(3)],
            'per_rotation_class_correct': [{relation: sum(prediction(r, arm, i) == relation for r in primary
                 if refs[r['id']]['relation'] == relation) for relation in method.RELATIONS} for i in range(3)]}
    for kind in ('paraphrase', 'evidence_order'):
        rows = [r for r in run['results'] if refs[r['id']]['kind'] == kind]
        if not rows:
            continue
        output['invariance'][kind] = {}
        for arm in ('S', 'G', 'D'):
            output['invariance'][kind][arm] = {
                'unchanged': fraction(sum(prediction(r, arm) == prediction(all_rows[refs[r['id']]['parent']], arm) for r in rows), len(rows)),
                'both_correct': fraction(sum(prediction(r, arm) == prediction(all_rows[refs[r['id']]['parent']], arm) == refs[r['id']]['relation']
                                            for r in rows), len(rows))}
    for row in run['results']:
        ref = refs[row['id']]
        output['ledger'].append({**ref, 'predictions': {a: prediction(row, a) for a in arms if a != 'R' or 'R' in row['baselines']},
            'analysis': method.consumed_analysis(row['analysis']),
            'analysis_truncated': not row['analysis']['consumed']})
    output['analysis_consumed'] = fraction(sum(r['analysis']['consumed'] for r in run['results']), len(run['results']))
    if reg['stage'] == 'dev':
        def rank(arm):
            value = output['arms'][arm]
            return (min(v['correct'] for v in value['by_class'].values()), value['correct'],
                    output['order_checks'][arm]['all_orders_agree']['correct'], arm == 'S')
        chosen = max(('S', 'G'), key=rank)
        output['selection'] = {'arm': chosen, 'rank': list(rank(chosen)), 'rule': reg['selection_rule']}
    else:
        chosen = reg['selection']['arm']
        candidate, direct = output['arms'][chosen], output['arms']['D']
        pairs = [(prediction(r, 'D') == refs[r['id']]['relation'], prediction(r, chosen) == refs[r['id']]['relation']) for r in primary]
        output['paired_vs_D'] = {'corrected': sum(not a and b for a,b in pairs), 'harmed': sum(a and not b for a,b in pairs),
                                 'net_correct': candidate['correct']-direct['correct']}
        output['gates'] = {'each_class_at_least_11_of_12': all(v['correct'] >= 11 for v in candidate['by_class'].values()),
            'all_12_triplets_correct': candidate['complete_triplets']['correct'] == 12,
            'option_order_36_of_36_unchanged': output['order_checks'][chosen]['all_orders_agree']['correct'] == 36,
            'neutral_framing_12_of_12_unchanged': output['invariance']['paraphrase'][chosen]['unchanged']['correct'] == 12,
            'evidence_order_12_of_12_unchanged': output['invariance']['evidence_order'][chosen]['unchanged']['correct'] == 12,
            'net_gain_at_least_3_vs_D': output['paired_vs_D']['net_correct'] >= 3,
            'no_class_worse_than_D': all(candidate['by_class'][c]['correct'] >= direct['by_class'][c]['correct'] for c in method.RELATIONS),
            'at_most_one_harm_vs_D': output['paired_vs_D']['harmed'] <= 1}
        output['selected_arm'] = chosen
    return output


def audit(directory, cache):
    from transformers import AutoTokenizer
    from types import SimpleNamespace
    reg, run, session = (read(directory/p) for p in ('registration.json', 'run.json', 'session.json'))
    require(reg['bindings'] == bindings(), 'Frozen source changed')
    require(run['registration_sha256'] == sha(directory/'registration.json') == session['registration_sha256'], 'Registration binding differs')
    require(run['session_sha256'] == sha(directory/'session.json'), 'Runtime session binding differs')
    actual = {k:session['execution'][k] for k in ('runtime', 'actual_dtype', 'actual_revision', 'attention_implementation', 'device_map')}
    actual['terminator_id'] = session['terminator']
    require(actual == reg['runtime'], 'Actual runtime mismatch')
    require(reg['created_at_utc'] <= run['completed_at_utc'], 'Invalid chronology')
    snapshot = cache/('models--'+reg['model']['model_id'].replace('/', '--'))/'snapshots'/reg['model']['model_revision']
    base = SimpleNamespace(tokenizer=AutoTokenizer.from_pretrained(str(snapshot), local_files_only=True, use_fast=True))
    adapter = old_method.Adapter(base, session['terminator'])
    eos = session['execution']['model_generation_config']['eos_token_id']
    eos = eos if isinstance(eos, list) else [eos]
    refs, stats = {r['id']:r for r in reg['expectations']}, Counter()
    require([r['id'] for r in run['results']] == [r['id'] for r in reg['inputs']], 'Incomplete/reordered inputs')
    selected = reg['selection']['arm'] if reg['selection'] else None
    journal_paths = set()
    for row, result in zip(reg['inputs'], run['results']):
        folder = directory/'journal'/row['id']
        require(read(folder/'result.json') == result, 'Result journal differs')
        require(read(folder/'analysis.json') == result['analysis'], 'Analysis journal differs')
        journal_paths.update((folder/'result.json', folder/'analysis.json'))
        audit_review(result['analysis'], row, base, reg['model'], eos, stats)
        analysis = method.consumed_analysis(result['analysis'])
        expected = {f'{arm}{rot}' for arm,rot in slots(reg['stage'], refs[row['id']], selected)}
        require(set(result['classifications']) == expected, 'Scoring census differs')
        for key, value in result['classifications'].items():
            method.audit_score(value, base.tokenizer, session['terminator'], row, int(key[1]), analysis if key[0] == 'G' else None)
            require(read(folder/(key+'.json')) == value, 'Score journal differs')
            journal_paths.add(folder/(key+'.json'))
            stats['classification_calls'] += 1
            stats['candidate_forwards'] += value['forward_calls']
        expected_baselines = [] if reg['stage'] == 'dev' else ['D', 'R'] if refs[row['id']]['kind'] == 'primary' else ['D']
        require(set(result['baselines']) == set(expected_baselines), 'Baseline census differs')
        for arm, value in result['baselines'].items():
            audit_old(value, row, arm, adapter, reg['model'], eos, stats)
            require(read(folder/arm/'result.json') == value, 'Baseline result journal differs')
            journal_paths.add(folder/arm/'result.json')
            for i, call in enumerate(value['calls']):
                path = folder/arm/f'call_{i:03d}.json'
                raw = read(path)
                generation = raw['generation']
                if raw['role'] == 'decision':
                    generation = old_method.decision_from_generation(generation)['generation']
                require(call == {'role': raw['role'], 'generation': generation}, 'Baseline raw journal differs')
                journal_paths.add(path)
    require(set((directory/'journal').rglob('*.json')) == journal_paths, 'Unexpected/missing journal artifacts')
    require(not list(directory.rglob('*.pending')), 'Pending journal write')
    require(dict(stats) == run['counts'], 'Run counts mismatch')
    value = metrics(run, reg)
    value['run_sha256'] = sha(directory/'run.json')
    same_or_new(directory/'metrics.json', value)
    print(json.dumps({k:value[k] for k in ('arms','selection','selected_arm','gates','analysis_consumed') if k in value}, indent=2), flush=True)
    return value


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['dev', 'test', 'audit'])
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--development', type=Path)
    parser.add_argument('--cache', default='E:/MiniFact-LLM-runtime/hf-cache', type=Path)
    args = parser.parse_args()
    if args.action == 'audit':
        audit(args.directory, args.cache)
    else:
        execute(args.action, args.directory, args.cache, args.development)
