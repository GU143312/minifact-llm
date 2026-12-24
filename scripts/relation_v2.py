"""Run the registered synthetic format gate and the subsequent paired development experiment."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import relation_format_v2 as fmt
import relation_study as previous
from evidence_selection.runner import JournalBackend
from next_eval.backend import payload
from next_eval.common import now, object_sha, read, require, sha, validate_inputs, write_new
from next_eval.metrics import costs_and_spans, predictions
from next_eval.runner import calibration, order
from layer_study import compare
from phase3_metrics import evaluate
from review_diagnostic import save_call
from scripts.audit_accuracy import check_generation
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution

DATA = 'data/pipeline_repair_v1/test.inputs.json'
GOLD = 'data/pipeline_repair_v1/test.dataset.json'
REF = 'reports/evidence_audit_20261201/summary.json'
REG_V1 = 'reports/relation_check_20261201/registration.public.json'
PRED_V1 = 'reports/relation_check_20261201/predictions.json'
PROTOCOL = 'docs/RELATION_FORMAT_V2.md'
CASES = (
    ('The archive opened in {year}.', 'When did the archive open?', 'Its opening year was {year}.'),
    ('The blue hall received more than {n} chairs.', 'How many chairs arrived?', 'The blue hall received {n} chairs.'),
    ('Both galleries close on Friday.', 'When does the north gallery close?', 'On Friday.'),
    ('The keeper denied sealing the cabinet.', 'What did the keeper say?', 'I did not seal it.'),
    ('The council may repaint the pier.', 'What permission was recorded?', 'The council can repaint the pier next summer.'),
    ('The director said the parcel was sent.', 'Who confirmed the dispatch?', 'The note mentions a parcel but omits the speaker.'),
    ('The morning count exceeded the evening count.', 'Which group was counted?', 'The afternoon group had {n} visitors.'),
    ('After the bell rang, the second crew left.', 'When did the first crew leave?', 'It left before the bell rang.'),
)


def fixtures():
    rows = []
    for block, count in enumerate((1, 4, 12)):
        for case, (claim, question, answer) in enumerate(CASES):
            values = {'year': 2070+block, 'n': 12+case+block}
            evidence = [{'question': f'Which shelf held sample {i+1}?', 'answer': f'Shelf {i+3}.',
                         'url': 'https://fixture.invalid/qa'} for i in range(count)]
            evidence[(case*3+block*5) % count].update(question=question, answer=answer.format(**values))
            rows.append({'id': f'format-{block}-{case}', 'text': claim.format(**values),
                         'context': {'claim_date': None, 'speaker': 'Museum clerk' if case%2 else None,
                                     'location_ISO_code': None}, 'evidence': evidence})
    return rows


def bindings():
    files = [DATA, GOLD, REF, REG_V1, PRED_V1, PROTOCOL, 'relation_format_v2.py',
             'scripts/relation_v2.py', 'tests/test_relation_v2.py']
    prior = previous.sources()
    require(prior == read(ROOT/REG_V1)['sources_sha256'], 'v1 source differs')
    return {**prior, **{p: sha(ROOT/p) for p in files}}


def run_stage(folder, rows, arms, adapter, torch, terminator, config, freeze_sha):
    counts = Counter()
    results = []
    for index, row in enumerate(rows):
        result = {'id': row['id'], 'source': row['text'], 'arms': {}}
        for arm in order(arms, index):
            destination = folder/row['id']/arm
            backend = JournalBackend(adapter, destination, torch)
            value = backend.finish(fmt.run_arm(backend, row, arm))
            fmt.ReplayV2(value).check(row, arm)
            for call in value['calls']:
                gen = call['generation']
                is_map = call['role'] == 'feedback'
                eos = adapter.base.model.generation_config.eos_token_id
                check_generation(gen, config, eos if isinstance(eos,list) else [eos],
                                 'review' if is_map else 'decision', counts,
                                 labels=None if is_map else ('TRUE','FALSE','UNKNOWN'), tokenizer=adapter.base.tokenizer)
                if is_map:
                    qa = tuple(x['id'] for x in payload(row, 'D')['evidence'])
                    adapter.grammar(qa).verify(gen['generated_token_ids'])
                    counts[arm+'_cards'] += int(value['relation_card'] is not None)
                else:
                    counts[arm+'_valid_final'] += int(value['verdict'] is not None)
            path = destination/'result.json'
            if path.exists():
                require(read(path) == value, 'Stored result differs')
            else:
                save_call(path, value)
            result['arms'][arm] = value
        results.append(result)
        if (index+1)%8 == 0 or index+1 == len(rows):
            print(f'{folder.name}: {index+1}/{len(rows)}', flush=True)
    return {'registration_sha256': freeze_sha, 'completed_at_utc': now(), 'results':results, 'counts': dict(counts)}


def execute(directory, cache):
    config = read(ROOT/'config.json')
    prior = read(ROOT/REG_V1)
    synthetic = fixtures()
    validate_inputs(synthetic)
    hashes = previous.snapshot_hashes(cache, config)
    require(hashes == prior['model_snapshot_sha256'], 'Model snapshot differs from v1')
    plan = {'protocol':'relation-format-v2', 'bindings': bindings(), 'snapshot_sha256':hashes,
            'model':config, 'runtime':calibration()['execution'], 'fixtures':synthetic,
            'prompts':{'D':fmt.JUDGE,'C':fmt.MAPPER,'R':fmt.MAPPER+fmt.CHECKLIST,'final':fmt.FINAL},
            'format_gate':'24/24 valid cards and final labels in each arm, strict audit on all calls',
            'development_format_gate':'at least 95% valid cards per arm', 'prior_accuracy_gates':previous.PROTOCOL}
    registration = directory/'registration.json'
    if registration.exists():
        stored = read(registration)
        require({k:v for k,v in stored.items() if k != 'created_at_utc'} == plan, 'Registration changed')
    else:
        require(not directory.exists() or not list(directory.iterdir()), 'Nonempty unregistered destination')
        write_new(registration, {**plan, 'created_at_utc':now()})
    freeze = sha(registration)
    require(not (directory/'development.json').exists(), 'Development already completed')
    base, runtime, torch = load_backend(config, cache)
    terminator = validate_execution(base, runtime, calibration())
    adapter = fmt.FormatBackend(base, terminator)
    gate_path = directory/'format_gate.json'
    if gate_path.exists():
        stage = read(directory/'synthetic.json')
        gate = read(gate_path)
        require(gate['synthetic_sha256'] == sha(directory/'synthetic.json') and
                stage['registration_sha256'] == freeze and gate['counts'] == stage['counts'], 'Format binding differs')
    else:
        stage = run_stage(directory/'synthetic', synthetic, ['C','R'], adapter, torch, terminator, config, freeze)
        if not (directory/'synthetic.json').exists():
            write_new(directory/'synthetic.json',stage)
        else:
            require(stage['results'] == read(directory/'synthetic.json')['results'], 'Synthetic replay differs')
        counts = stage['counts']
        gate = {'passed':all(counts.get(a+k) == 24 for a in ('C','R') for k in ('_cards','_valid_final')),
                'counts':counts, 'cases':24,'created_at_utc':now(), 'registration_sha256':freeze,
                'synthetic_sha256':sha(directory/'synthetic.json')}
        write_new(gate_path, gate)
    require(gate['passed'] and all(stage['counts'].get(a+k) == 24 for a in ('C','R') for k in ('_cards','_valid_final')), 'Format gate failed')
    print('Synthetic gate passed. Starting registered development.', flush=True)
    rows = read(ROOT/DATA)
    validate_inputs(rows)
    require(len(rows) == 120 and not {r['text'] for r in rows} & {r['text'] for r in synthetic}, 'Input overlap or census differs')
    run = run_stage(directory/'development', rows, previous.ARMS, adapter, torch, terminator, config, freeze)
    run.update(format_gate_sha256=sha(gate_path), execution=runtime)
    write_new(directory/'development.json',run)
    return run


def summarize(directory):
    run = read(directory/'development.json')
    require(run['registration_sha256'] == sha(directory/'registration.json') and
            run['format_gate_sha256'] == sha(directory/'format_gate.json'), 'Run binding differs')
    require(bindings() == read(directory/'registration.json')['bindings'], 'Registration inputs changed')
    rows = read(ROOT/DATA)
    labels = {r['id']: r['gold']['verdict'] for r in read(ROOT/GOLD)['samples']}
    refs = {r['id']:r for r in read(ROOT/REF)['ledger']}
    baseline = {r['id']:r['D'] for r in read(ROOT/PRED_V1)}
    gold = [{'id':i,'label':v} for i,v in labels.items()]
    arms = previous.ARMS
    preds = {a:predictions(run,a) for a in arms}
    metrics = {a:evaluate(gold,preds[a]) for a in arms}
    for item in metrics.values():
        item.pop('selective_results', None)
    ledger = []
    guard_binary = []
    harms = []
    mismatches = []
    citations = {a:Counter() for a in ('C','R')}
    dimensions = {a:{d:Counter() for d in fmt.DIMENSIONS} for a in citations}
    require([r['id'] for r in rows] == [r['id'] for r in run['results']], 'Incomplete run')
    for original, row in zip(rows, run['results']):
        i = row['id']
        values = {a:row['arms'][a]['verdict'] for a in arms}
        cards = {a:row['arms'][a]['relation_card'] for a in citations}
        for arm, value in row['arms'].items():
            fmt.ReplayV2(value).check(original,arm)
            path = directory/'development'/i/arm
            require(read(path/'result.json') == value, 'Journal mismatch')
            for index, call in enumerate(value['calls']):
                raw = read(path/f'call_{index:03d}.json')
                gen = raw['generation']
                if raw['role'] == 'decision':
                    gen = fmt.decision_from_generation(gen)['generation']
                require(raw['role'] == call['role'] and gen == call['generation'], 'Raw generation mismatch')
        for a, card in cards.items():
            if card:
                for key,val in card['checks'].items():
                    dimensions[a][key][val] += 1
                citations[a]['valid'] += 1
                citations[a]['references'] += len(card['evidence_ids'])
                citations[a]['empty'] += not card['evidence_ids']
        if values['D'] != baseline[i]:
            mismatches.append(i)
        correct = values['R'] == labels[i] and values['D'] != labels[i]
        harmed = values['R'] != labels[i] and values['D'] == labels[i]
        guarded = refs[i]['outcome'] == 'abstention' and refs[i]['evidence_bucket'] in ('insufficient','ambiguous')
        if guarded and values['R'] in ('SUPPORTED','REFUTED'):
            guard_binary.append(i)
        if harmed:
            harms.append(i)
        ledger.append({'id':i,'gold':labels[i], **values,'cards':cards,'corrected':correct,'harmed':harmed,
                       'agent_guard':guarded,'opportunity':refs[i]['candidate_repair_opportunity']})
    decision = previous.gate(metrics,harms,guard_binary)
    decision['checks']['baseline_reproduced'] = not mismatches
    decision['checks']['development_format_stable'] = all(citations[a]['valid'] >= 114 for a in citations)
    decision['passed'] = all(decision['checks'].values())
    decision['next_action'] = 'curate_and_freeze_new_200' if decision['passed'] else 'stop'
    return {'registration_sha256':run['registration_sha256'], 'format_gate':read(directory/'format_gate.json'),
            'development_sha256':sha(directory/'development.json'),'counts':run['counts'],'arms':metrics,
            'decision':decision,'paired':{a+'-'+b:compare(gold,preds[b],preds[a]) for a,b in [('R','D'),('R','C'),('C','D')]},
            'costs':{a:costs_and_spans(run,a) for a in arms},'dimensions':dimensions,'citations':citations,
            'guard_binary':guard_binary,'baseline_mismatches':mismatches,'ledger':ledger}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['run', 'summarize'])
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--cache', default='E:/MiniFact-LLM-runtime/hf-cache', type=Path)
    args = parser.parse_args()
    if args.action == 'run':
        execute(args.directory, args.cache)
    else:
        result = summarize(args.directory)
        write_new(args.directory/'metrics.json', result)
        print(json.dumps(result['decision'], indent=2))
