"""Second development design and untouched fresh test, with explicit logical components."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import semantic_entailment as binary
import semantic_judgment as previous
import relation_semantic_diagnostic as old
from semantic_recheck_cases import fixtures
from next_eval.common import now, read, require, sha, object_sha, write_new
from next_eval.runner import calibration
from evidence_selection.runner import JournalBackend
from relation_study import snapshot_hashes
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution
from scripts.relation_semantic import same_or_new, audit_one as audit_old
from scripts.semantic_recheck import bindings as v1_bindings, old_development, audit_review, fraction

FILES = ['semantic_entailment.py', 'scripts/entailment_recheck.py',
         'tests/test_semantic_entailment.py', 'docs/SEMANTIC_RECHECK_V2.md']


def bindings():
    return {**v1_bindings(), **{p:sha(ROOT/p) for p in FILES}}


def linked(directory):
    return {'directory': str(directory.resolve()), **{p: sha(directory/p) for p in ('registration.json','run.json','metrics.json')}}


def freeze(stage, directory, cache, v1_directory, dev_directory=None):
    from scripts.semantic_recheck import metrics as v1_metrics
    v1reg, v1run, v1scores = (read(v1_directory/p) for p in ('registration.json','run.json','metrics.json'))
    require(v1reg['stage'] == 'dev' and v1reg['bindings'] == v1_bindings(), 'v1 development source mismatch')
    require(v1run['registration_sha256'] == sha(v1_directory/'registration.json') and
            v1scores == {**v1_metrics(v1run, v1reg), 'run_sha256':sha(v1_directory/'run.json')}, 'v1 development metrics not reproducible')
    fresh_rows, fresh_refs = fixtures()
    require(object_sha(fresh_rows) == v1reg['fresh_inputs_sha256'] and
            object_sha(fresh_refs) == v1reg['fresh_expectations_sha256'], 'Fresh fixtures changed since first development freeze')
    config = read(ROOT/'config.json')
    snapshot = snapshot_hashes(cache, config)
    require(snapshot == v1reg['snapshot_sha256'], 'Model snapshot differs')
    prior_arm = v1scores['selection']['arm']
    baseline = {r['id']:r['predictions'][prior_arm] for r in v1scores['ledger']}
    selection = None
    if stage == 'test':
        require(dev_directory is not None, 'v2 development required')
        dr, run, dm = (read(dev_directory/p) for p in ('registration.json','run.json','metrics.json'))
        require(dr['stage'] == 'dev' and dr['bindings'] == bindings(), 'v2 development source differs')
        require(run['registration_sha256'] == sha(dev_directory/'registration.json') and
                dm == {**metrics(run, dr), 'run_sha256':sha(dev_directory/'run.json')}, 'v2 development selection not reproducible')
        selection = {'arm': dm['selection']['arm'], 'development':linked(dev_directory)}
    rows, refs = old_development() if stage == 'dev' else (fresh_rows, fresh_refs)
    plan = {'version':'semantic-recheck-v2', 'stage':stage, 'bindings':bindings(), 'model':config,
            'snapshot_sha256':snapshot, 'runtime':calibration()['execution'],
            'inputs':rows, 'expectations':refs, 'fresh_inputs_sha256':object_sha(fresh_rows),
            'fresh_expectations_sha256':object_sha(fresh_refs), 'v1_development':linked(v1_directory),
            'prior_arm':prior_arm, 'development_baseline':baseline if stage == 'dev' else None,
            'prior_development_metrics':v1scores['arms'][prior_arm] if stage == 'dev' else None,
            'prior_development_order':v1scores['order_checks'][prior_arm] if stage == 'dev' else None,
            'selection':selection,
            'binary_prompts': {q:{str(i):binary.prompt(q,i) for i in (0,1)} for q in binary.QUESTIONS},
            'selection_rule':'highest minimum class correct, total correct, order agreement; final tie prefers S then B then G',
            'changes_from_v1':'Two direct YES/NO questions: full support and possible coexistence. Deterministic truth table. Fresh data unchanged and not used in development.'}
    path = directory/'registration.json'
    if path.exists():
        require({k:v for k,v in read(path).items() if k != 'created_at_utc'} == plan, 'v2 registration changed')
    else:
        require(not directory.exists() or not list(directory.iterdir()), 'Nonempty unregistered destination')
        write_new(path, {**plan,'created_at_utc':now()})
    return read(path)


def condition_plan(reg, ref):
    primary = ref['kind'] == 'primary'
    orders = [0,1] if primary else [0]
    prior_rotations = []
    if reg['stage'] == 'test' and (primary or reg['selection']['arm'] != 'B'):
        prior_rotations = [0,1,2] if primary and reg['selection']['arm'] != 'B' else [0]
    baselines = [] if reg['stage'] == 'dev' else ['D','R'] if primary else ['D']
    return orders, prior_rotations, baselines


def execute(stage, directory, cache, v1_directory, dev_directory):
    reg = freeze(stage, directory, cache, v1_directory, dev_directory)
    require(not (directory/'run.json').exists(), 'Completed run exists; use audit')
    base, runtime, torch = load_backend(reg['model'], cache)
    eos_id = validate_execution(base, runtime, calibration())
    eos = base.model.generation_config.eos_token_id
    eos = eos if isinstance(eos,list) else [eos]
    adapter = old.Adapter(base, eos_id)
    same_or_new(directory/'session.json', {'registration_sha256':sha(directory/'registration.json'),
                                          'execution':runtime,'terminator':eos_id})
    refs, results, stats = {r['id']:r for r in reg['expectations']}, [], Counter()
    for index, row in enumerate(reg['inputs']):
        folder = directory/'journal'/row['id']
        orders, rotations, baselines = condition_plan(reg, refs[row['id']])
        result = {'id':row['id'], 'binary':{}, 'outputs':{}, 'prior':{}, 'analysis':None,'baselines':{}}
        for order in orders[index%len(orders):]+orders[:index%len(orders)]:
            pairs = {}
            for question in (['support','compatible'] if index%2 == 0 else ['compatible','support']):
                key = f'{question}{order}'
                path = folder/(key+'.json')
                value = read(path) if path.exists() else binary.score(base,eos_id,row,question,order)
                binary.audit(value,base.tokenizer,eos_id,row,question,order)
                same_or_new(path,value)
                result['binary'][key] = value
                pairs[question] = value['answer']
                stats['binary_calls'] += 1
                stats['candidate_forwards'] += 2
            result['outputs'][str(order)] = binary.combine(pairs['support'], pairs['compatible'])
        analysis = None
        if rotations and reg['prior_arm'] == 'G':
            path = folder/'analysis.json'
            review = read(path) if path.exists() else previous.analyze(base,row)
            audit_review(review,row,base,reg['model'],eos,stats)
            same_or_new(path,review)
            result['analysis'] = review
            analysis = previous.consumed_analysis(review)
        for rotation in rotations:
            path = folder/f'prior{rotation}.json'
            value = read(path) if path.exists() else previous.score(base,eos_id,row,rotation,analysis)
            previous.audit_score(value,base.tokenizer,eos_id,row,rotation,analysis)
            same_or_new(path,value)
            result['prior'][str(rotation)] = value
            stats['prior_classification_calls'] += 1
            stats['candidate_forwards'] += 3
        for arm in baselines:
            journal = JournalBackend(adapter,folder/arm,torch)
            value = journal.finish(old.run_arm(journal,row,arm))
            audit_old(value,row,arm,adapter,reg['model'],eos,stats)
            same_or_new(folder/arm/'result.json',value)
            result['baselines'][arm] = value
        same_or_new(folder/'result.json',result)
        results.append(result)
        print(f'{stage}: {index+1}/{len(reg["inputs"])}; binary calls={stats["binary_calls"]}; candidate forwards={stats["candidate_forwards"]}', flush=True)
    require(bindings() == reg['bindings'], 'Frozen sources changed')
    write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/'session.json'),'completed_at_utc':now(),'results':results,'counts':dict(stats)})
    audit(directory,cache)


def metrics(run,reg):
    refs = {r['id']:r for r in reg['expectations']}
    indexed = {r['id']:r for r in run['results']}
    primary = [r for r in run['results'] if refs[r['id']]['kind'] == 'primary']
    prior = reg['prior_arm']
    inverse = {v:k for k,v in previous.CANONICAL.items()}
    def pred(row, arm, order=0):
        if arm == 'B':
            return row['outputs'][str(order)]['relation']
        if arm == prior:
            return reg['development_baseline'][row['id']] if reg['stage']=='dev' else row['prior'][str(order)]['selection']['relation']
        return inverse.get(row['baselines'][arm]['verdict'])
    arms = ['B',prior] if reg['stage']=='dev' else ['B',prior,'D','R']
    output = {'registration_sha256':run['registration_sha256'],'arms':{},'binary_components':{},'order_checks':{},
              'invariance':{},'ledger':[],'audit_counts':run['counts']}
    for arm in arms:
        by_class = {label:fraction(sum(pred(r,arm)==label for r in primary if refs[r['id']]['relation']==label),
                       sum(refs[r['id']]['relation']==label for r in primary)) for label in previous.RELATIONS}
        groups = {refs[r['id']]['group'] for r in primary}
        dimensions = {refs[r['id']]['critical_dimension'] for r in primary}
        by_dimension = {dim:fraction(sum(pred(r,arm)==refs[r['id']]['relation'] for r in primary if refs[r['id']]['critical_dimension']==dim),
                                  sum(refs[r['id']]['critical_dimension']==dim for r in primary)) for dim in sorted(dimensions)}
        output['arms'][arm] = {'by_class':by_class,'correct':sum(v['correct'] for v in by_class.values()),'total':len(primary),
            'relation_by_critical_condition':by_dimension,
            'complete_triplets':fraction(sum(all(pred(r,arm)==refs[r['id']]['relation'] for r in primary if refs[r['id']]['group']==g)
                                            for g in groups),len(groups)),
            'distribution':dict(Counter(pred(r,arm) for r in primary))}
    for q in ('support','compatible'):
        expected = lambda r: refs[r['id']]['relation']=='supports' if q=='support' else refs[r['id']]['relation']!='contradicts'
        output['binary_components'][q] = {
            'correct':fraction(sum(r['binary'][q+'0']['answer'] is expected(r) for r in primary),len(primary)),
            'by_relation':{label:fraction(sum(r['binary'][q+'0']['answer'] is expected(r) for r in primary if refs[r['id']]['relation']==label),
                                       sum(refs[r['id']]['relation']==label for r in primary)) for label in previous.RELATIONS},
            'order_unchanged':fraction(sum(r['binary'][q+'0']['answer'] is r['binary'][q+'1']['answer'] for r in primary),len(primary))}
    output['inconsistent_binary_answers'] = sum(r['outputs']['0']['logical_checks']['inconsistent_answers'] for r in primary)
    output['tied_binary_answers'] = sum(r['binary'][q+'0']['answer'] is None for r in primary for q in ('support','compatible'))
    for arm in ['B']+([prior] if reg['stage']=='test' and reg['selection']['arm']==prior else []):
        total_orders = 2 if arm=='B' else 3
        output['order_checks'][arm] = {
            'all_orders_agree':fraction(sum(len({pred(r,arm,i) for i in range(total_orders)})==1 for r in primary),len(primary)),
            'all_orders_correct':fraction(sum(all(pred(r,arm,i)==refs[r['id']]['relation'] for i in range(total_orders)) for r in primary),len(primary)),
            'orders':total_orders}
    if reg['stage']=='dev':
        output['order_checks'][prior] = reg['prior_development_order']
        def rank(arm):
            m = output['arms'][arm]
            return (min(v['correct'] for v in m['by_class'].values()), m['correct'],
                    output['order_checks'][arm]['all_orders_agree']['correct'], {'S':2,'B':1,'G':0}[arm])
        chosen = max(arms,key=rank)
        output['selection'] = {'arm':chosen, 'rank':list(rank(chosen)), 'rule':reg['selection_rule']}
    else:
        chosen = reg['selection']['arm']
        output['selected_arm'] = chosen
        for kind in ('paraphrase','evidence_order'):
            members = [r for r in run['results'] if refs[r['id']]['kind']==kind]
            output['invariance'][kind] = {}
            for arm in list(dict.fromkeys(['B',chosen,'D'])):
                output['invariance'][kind][arm] = {
                    'unchanged':fraction(sum(pred(r,arm)==pred(indexed[refs[r['id']]['parent']],arm) for r in members),len(members)),
                    'both_correct':fraction(sum(pred(r,arm)==pred(indexed[refs[r['id']]['parent']],arm)==refs[r['id']]['relation'] for r in members),len(members))}
        pairs = [(pred(r,'D')==refs[r['id']]['relation'],pred(r,chosen)==refs[r['id']]['relation']) for r in primary]
        output['paired_vs_D'] = {'corrected':sum(not a and b for a,b in pairs),'harmed':sum(a and not b for a,b in pairs),
                                 'net_correct':output['arms'][chosen]['correct']-output['arms']['D']['correct']}
        candidate, direct = output['arms'][chosen],output['arms']['D']
        output['gates'] = {'each_class_at_least_11_of_12':all(v['correct']>=11 for v in candidate['by_class'].values()),
            'all_12_triplets_correct':candidate['complete_triplets']['correct']==12,
            'option_order_36_of_36_unchanged':output['order_checks'][chosen]['all_orders_agree']['correct']==36,
            'neutral_framing_12_of_12_unchanged':output['invariance']['paraphrase'][chosen]['unchanged']['correct']==12,
            'evidence_order_12_of_12_unchanged':output['invariance']['evidence_order'][chosen]['unchanged']['correct']==12,
            'net_gain_at_least_3_vs_D':output['paired_vs_D']['net_correct']>=3,
            'no_class_worse_than_D':all(candidate['by_class'][c]['correct']>=direct['by_class'][c]['correct'] for c in previous.RELATIONS),
            'at_most_one_harm_vs_D':output['paired_vs_D']['harmed']<=1}
    for row in run['results']:
        available = ['B']+([prior] if reg['stage']=='dev' or row['prior'] else [])+list(row['baselines'])
        output['ledger'].append({**refs[row['id']], 'predictions':{a:pred(row,a) for a in available},
            'binary_checks':row['outputs']['0']['logical_checks'],
            'prior_analysis':previous.consumed_analysis(row['analysis']) if row['analysis'] else None})
    return output


def audit(directory,cache):
    from transformers import AutoTokenizer
    from types import SimpleNamespace
    reg, run, session = (read(directory/p) for p in ('registration.json','run.json','session.json'))
    require(reg['bindings']==bindings(), 'Source hash mismatch')
    require(run['registration_sha256']==sha(directory/'registration.json')==session['registration_sha256'], 'Registration mismatch')
    require(run['session_sha256']==sha(directory/'session.json'), 'Session mismatch')
    for link in [reg['v1_development']]+([reg['selection']['development']] if reg['selection'] else []):
        require(all(sha(Path(link['directory'])/p)==link[p] for p in ('registration.json','run.json','metrics.json')), 'Development link mismatch')
    actual = {k:session['execution'][k] for k in ('runtime','actual_dtype','actual_revision','attention_implementation','device_map')}
    actual['terminator_id'] = session['terminator']
    require(actual==reg['runtime'], 'Actual execution mismatch')
    require(reg['created_at_utc']<=run['completed_at_utc'], 'Invalid chronology')
    snapshot = cache/('models--'+reg['model']['model_id'].replace('/','--'))/'snapshots'/reg['model']['model_revision']
    base = SimpleNamespace(tokenizer=AutoTokenizer.from_pretrained(str(snapshot),local_files_only=True,use_fast=True))
    eos = session['execution']['model_generation_config']['eos_token_id']
    eos = eos if isinstance(eos,list) else [eos]
    adapter = old.Adapter(base,session['terminator'])
    refs,stats,paths = {r['id']:r for r in reg['expectations']},Counter(),set()
    require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']], 'Input census differs')
    for row,result in zip(reg['inputs'],run['results']):
        folder = directory/'journal'/row['id']
        require(read(folder/'result.json')==result,'Result journal mismatch')
        paths.add(folder/'result.json')
        orders,rotations,baselines = condition_plan(reg,refs[row['id']])
        require(set(result['binary'])=={q+str(o) for q in binary.QUESTIONS for o in orders},'Binary census differs')
        require(set(result['outputs'])==set(map(str,orders)), 'Output census differs')
        for o in orders:
            for q in binary.QUESTIONS:
                value = result['binary'][q+str(o)]
                binary.audit(value,base.tokenizer,session['terminator'],row,q,o)
                path = folder/(q+str(o)+'.json')
                require(read(path)==value,'Binary raw journal differs')
                paths.add(path)
                stats['binary_calls']+=1
                stats['candidate_forwards']+=2
            require(result['outputs'][str(o)]==binary.combine(result['binary']['support'+str(o)]['answer'],result['binary']['compatible'+str(o)]['answer']),
                    'Truth-table output differs')
        analysis = None
        if rotations and reg['prior_arm']=='G':
            audit_review(result['analysis'],row,base,reg['model'],eos,stats)
            require(read(folder/'analysis.json')==result['analysis'],'Analysis journal differs')
            paths.add(folder/'analysis.json')
            analysis = previous.consumed_analysis(result['analysis'])
        else:
            require(result['analysis'] is None,'Unexpected analysis')
        require(set(result['prior'])==set(map(str,rotations)),'Prior scoring census differs')
        for rot in rotations:
            value = result['prior'][str(rot)]
            previous.audit_score(value,base.tokenizer,session['terminator'],row,rot,analysis)
            path = folder/f'prior{rot}.json'
            require(read(path)==value,'Prior score journal differs')
            paths.add(path)
            stats['prior_classification_calls']+=1
            stats['candidate_forwards']+=3
        require(set(result['baselines'])==set(baselines),'Baseline census differs')
        for arm,value in result['baselines'].items():
            audit_old(value,row,arm,adapter,reg['model'],eos,stats)
            require(read(folder/arm/'result.json')==value,'Baseline result differs')
            paths.add(folder/arm/'result.json')
            for i,call in enumerate(value['calls']):
                path = folder/arm/f'call_{i:03d}.json'
                record = read(path)
                gen = record['generation']
                if record['role']=='decision':
                    gen = old.decision_from_generation(gen)['generation']
                require(call=={'role':record['role'],'generation':gen},'Baseline raw call differs')
                paths.add(path)
    require(set((directory/'journal').rglob('*.json'))==paths,'Extra/missing journal artifact')
    require(not list(directory.rglob('*.pending')),'Pending write')
    require(dict(stats)==run['counts'],'Audit counts differ')
    value = {**metrics(run,reg),'run_sha256':sha(directory/'run.json')}
    same_or_new(directory/'metrics.json',value)
    print(json.dumps({k:value[k] for k in ('arms','binary_components','selection','selected_arm','gates') if k in value},indent=2),flush=True)
    return value


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['dev','test','audit'])
    p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--v1-development',type=Path)
    p.add_argument('--development',type=Path)
    p.add_argument('--cache',type=Path,default='E:/MiniFact-LLM-runtime/hf-cache')
    args=p.parse_args()
    if args.action=='audit':
        audit(args.directory,args.cache)
    else:
        execute(args.action,args.directory,args.cache,args.v1_development,args.development)
