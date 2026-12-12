"""Freeze and execute the 3B/7B x letter/semantic-answer factorial study."""
import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,object_sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from scripts.semantic_robustness import bindings as previous_bindings
from relation_study import snapshot_hashes
import model_format_cases as data
import model_format_study as method
import model_format_runtime as runtime
from semantic_judgment import RELATIONS

FILES=['model_format_cases.py','model_format_study.py','model_format_runtime.py','scripts/model_format.py',
       'scripts/prepare_comparison_model.py','tests/test_model_format.py','docs/MODEL_FORMAT_PROTOCOL.md']
DOWNLOAD=runtime.RUNTIME/'experiments/model_format_20261202_download.json'
PREVIOUS=ROOT/'reports/semantic_robustness_20261201/artifact_manifest.json'
OLD_RUN=runtime.RUNTIME/'experiments/semantic_robustness_20261201'


def sources():return {**previous_bindings(),**{p:sha(ROOT/p) for p in FILES}}


def conditions(kind):
    return [(form,rotation) for form in method.FORMS for rotation in ((0,1,2) if kind=='primary' else (0,))]


def freeze(directory):
    from semantic_robustness_cases import fixtures as exposed
    from semantic_recheck_cases import fixtures as earlier
    rows,refs=data.fixtures();base=read(ROOT/'config.json');download=read(DOWNLOAD)
    require(not {r['text'] for r in rows}&{r['text'] for r in exposed()[0]+earlier()[0]},'Exact statement overlap')
    require(previous_bindings()==read(OLD_RUN/'registration.json')['sources'],'Prior sources changed')
    hashes=snapshot_hashes(runtime.CACHE,base)
    require(hashes==read(OLD_RUN/'registration.json')['snapshot_sha256'],'3B snapshot changed')
    require(download['revision']==runtime.MODEL7['model_revision'] and download['repo_id']==runtime.MODEL7['model_id'],'7B download changed')
    model3={**base,'max_new_tokens':16};model7={**model3,**runtime.MODEL7}
    controls={}
    for variant in range(3):
        for note in ('none','wrong'):
            path=OLD_RUN/'journal/test'/f'robust-01-{variant}'/f'greedy-{note}.json'
            controls[str(path)]=sha(path)
    plan={'version':'model-format-v1','sources':sources(),'previous_manifest_sha256':sha(PREVIOUS),
        'models':{'3b':model3,'7b':model7},'three_b_snapshot_sha256':hashes,
        'seven_b_official_manifest':download,'seven_b_manifest_sha256':sha(DOWNLOAD),
        'inputs':rows,'expectations':refs,'controls':controls,
        'prompts':{f:{str(i):method.system(f,i) for i in range(3)} for f in method.FORMS},
        'conditions':{k:conditions(k) for k in ('primary','anchor')},
        'generation':'Actual unconstrained greedy generation, max 16 new tokens, no sample, repetition penalty 1, raw logits logged. Exact EOS-ended label parsing; invalid remains incorrect.',
        'factors':'Two specific same-family checkpoints and two answer encodings; not a pure causal estimate of parameter count.',
        'placement':{'3b':'unchanged calibrated loader, GPU5GiB CPU4GiB','7b':'GPU5GiB CPU8GiB with E: disk spill if needed'},
        'reference_review':'Agent-authored literal and logical contrasts, including arithmetic checks; not independent human gold. No model predictions were used to author these new cases.',
        'screening':{'each_class_correct':10,'valid_primary':35,'order_agreement':33,'all_orders_correct':30,'anchors_correct':9},
        'effect_threshold':{'net_correct_gain':6,'no_class_regression':True},
        'uncertainty':'10000 paired group bootstrap draws, seed 20261202, resampling twelve three-case groups; exploratory 95% percentile intervals, no multiplicity-adjusted causal claim.',
        'decision':'No prompt selection or tuning after inference. Report all four cells and interaction. No automatic production promotion, news generalization, fine-tuning or calibrated truth probability claim.',
        'numeric_boundary':'Previous 0.1-nat prefix-path tolerance remains failed; primary outcomes use actual greedy answers in both formats.'}
    path=directory/'registration.json'
    if path.exists():require({k:v for k,v in read(path).items() if k!='created_at_utc'}==plan,'Registration differs')
    else:write_new(path,{**plan,'created_at_utc':now()})
    return read(path)


def run_model(directory,name):
    reg=read(directory/'registration.json')
    require(sources()==reg['sources'] and sha(PREVIOUS)==reg['previous_manifest_sha256'],'Frozen source/history changed')
    require(not (directory/name/'run.json').exists(),'Completed model run; use audit')
    config=reg['models'][name]
    if name=='7b':
        checks=runtime.verify_seven(reg['seven_b_official_manifest'])
        same_or_new(directory/name/'official_file_checks.json',checks)
    else:
        require(snapshot_hashes(runtime.CACHE,config)==reg['three_b_snapshot_sha256'],'3B weights changed')
    base,execution,torch=runtime.load(config,runtime.RUNTIME/'offload/model_format_20261202'/name)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    token_contract={f:{str(i):{label:base.tokenizer.encode(label,add_special_tokens=False) for label in method.labels(f,i)}
                       for i in range(3)} for f in method.FORMS}
    same_or_new(directory/name/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,
        'eos_ids':eos,'answer_token_ids':token_contract})
    warm=base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16)
    warm_path=directory/name/'warmup.json'
    if not warm_path.exists():write_new(warm_path,warm)
    if name=='3b':
        bridge=[]
        for n,(path,digest) in enumerate(reg['controls'].items()):
            require(sha(path)==digest,'Historical greedy control changed')
            old=read(path);dest=directory/name/'controls'/f'{n}.json'
            g=read(dest) if dest.exists() else base._generate(old['messages'][0]['content'],json.loads(old['messages'][1]['content']),trace_logits=True,max_new_tokens=16)
            same_or_new(dest,g)
            require(g['messages']==old['messages'] and g['prompt_input_ids']==old['prompt_input_ids'],'Bridge prompt differs')
            identical=g['generated_token_ids']==old['generated_token_ids']
            delta=max(abs(a['raw_logprob']-b['raw_logprob']) for a,b in zip(g['token_trace'],old['token_trace'])) if identical else None
            bridge.append({'source':path,'same_tokens':identical,'max_token_logprob_gap':delta})
        same_or_new(directory/name/'bridge.json',bridge)
    refs={r['id']:r for r in reg['expectations']};results=[]
    for index,row in enumerate(reg['inputs']):
        folder=directory/name/'journal'/row['id'];saved={'id':row['id'],'calls':{}}
        slots=conditions(refs[row['id']]['kind']);slots=slots[index%len(slots):]+slots[:index%len(slots)]
        for form,rotation in slots:
            key=f'{form}-{rotation}';path=folder/(key+'.json')
            if path.exists():value=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(method.system(form,rotation),method.request(row),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize()
                value={'generation':g,'elapsed_seconds':time.perf_counter()-start,
                       'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated(),'relation':method.parse(g,form,rotation)}
            method.audit_generation(value['generation'],base.tokenizer,row,form,rotation,config,eos)
            require(value['relation']==method.parse(value['generation'],form,rotation),'Parsed relation differs')
            same_or_new(path,value);saved['calls'][key]=value
        same_or_new(folder/'result.json',saved);results.append(saved)
        print(f'{name}: {index+1}/{len(reg["inputs"])} ({refs[row["id"]]["kind"]})',flush=True)
    require(sources()==reg['sources'],'Sources changed during inference')
    write_new(directory/name/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/name/'session.json'),'completed_at_utc':now(),'results':results})
    print('Completed '+name,flush=True)


def cell_metrics(results,refs,form):
    expected={r['id']:r for r in refs};primary=[r for r in results if expected[r['id']]['kind']=='primary']
    anchors=[r for r in results if expected[r['id']]['kind']=='anchor']
    def predicted(r,i=0):return r['calls'][f'{form}-{i}']['relation']
    classes={label:{'correct':sum(predicted(r)==label for r in primary if expected[r['id']]['relation']==label),
        'total':sum(expected[r['id']]['relation']==label for r in primary)} for label in RELATIONS}
    groups={g:{'correct':sum(predicted(r)==expected[r['id']]['relation'] for r in primary if expected[r['id']]['group']==g),'total':3}
        for g in sorted({expected[r['id']]['group'] for r in primary})}
    rotations=[sum(predicted(r,i)==expected[r['id']]['relation'] for r in primary) for i in range(3)]
    calls=[v for r in results for k,v in r['calls'].items() if k.startswith(form+'-')]
    return {'by_class':classes,'correct':sum(c['correct'] for c in classes.values()),'total':len(primary),
        'valid':sum(predicted(r) is not None for r in primary),'by_group':groups,
        'order_agreement':sum(predicted(r) is not None and len({predicted(r,i) for i in range(3)})==1 for r in primary),
        'all_orders_correct':sum(all(predicted(r,i)==expected[r['id']]['relation'] for i in range(3)) for r in primary),
        'rotation_correct':rotations,'anchors_correct':sum(predicted(r)==expected[r['id']]['relation'] for r in anchors),
        'anchors_total':len(anchors),'actual_generation_calls':len(calls),
        'invalid_all_calls':sum(v['relation'] is None for v in calls),
        'truncated_all_calls':sum(not v['generation']['ended_with_eos'] for v in calls),
        'generated_tokens':sum(len(v['generation']['generated_token_ids']) for v in calls),
        'elapsed_seconds':sum(v['elapsed_seconds'] for v in calls)}


def paired_effect(ledger,positive,negative):
    diffs=[int(r['predictions'][positive]==r['expected'])-int(r['predictions'][negative]==r['expected']) for r in ledger]
    return {'corrected':sum(d==1 for d in diffs),'harmed':sum(d==-1 for d in diffs),'net_correct':sum(diffs),
            'percentage_points':sum(diffs)/len(diffs)*100}


def uncertainty(ledger):
    groups=list(dict.fromkeys(r['group'] for r in ledger));by_group={g:[r for r in ledger if r['group']==g] for g in groups}
    pairs={'format_3b':('3b-semantic','3b-letters'),'format_7b':('7b-semantic','7b-letters'),
           'model_letters':('7b-letters','3b-letters'),'model_semantic':('7b-semantic','3b-semantic')}
    values={g:{name:sum(int(r['predictions'][p]==r['expected'])-int(r['predictions'][n]==r['expected']) for r in rows)
               for name,(p,n) in pairs.items()} for g,rows in by_group.items()}
    rng=random.Random(20261202);samples={k:[] for k in (*pairs,'interaction')}
    for _ in range(10000):
        selected=[rng.choice(groups) for _ in groups]
        for name in pairs:samples[name].append(sum(values[g][name] for g in selected)/len(ledger)*100)
        samples['interaction'].append(samples['format_7b'][-1]-samples['format_3b'][-1])
    return {name:{'lower':sorted(v)[249],'upper':sorted(v)[9749]} for name,v in samples.items()}


def audit(directory):
    reg=read(directory/'registration.json')
    require(sources()==reg['sources'] and sha(PREVIOUS)==reg['previous_manifest_sha256'],'Frozen sources/history changed')
    cells={};indexed={};counts={}
    for model in ('3b','7b'):
        run=read(directory/model/'run.json')
        require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/model/'session.json'),'Model run binding differs')
        require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']],'Case census differs')
        indexed[model]={r['id']:r for r in run['results']}
        for row,ref in zip(run['results'],reg['expectations']):
            require(row==read(directory/model/'journal'/row['id']/'result.json'),'Row journal differs')
            require(set(row['calls'])=={f'{f}-{i}' for f,i in conditions(ref['kind'])},'Condition census differs')
            for key,value in row['calls'].items():
                form,rotation=key.split('-')
                require(value==read(directory/model/'journal'/row['id']/(key+'.json')),'Call journal differs')
                require(value['relation']==method.parse(value['generation'],form,int(rotation)),'Parser differs')
        for form in method.FORMS:cells[model+'-'+form]=cell_metrics(run['results'],reg['expectations'],form)
        counts[model]=sum(len(r['calls']) for r in run['results'])
    ledger=[]
    for ref in reg['expectations']:
        if ref['kind']!='primary':continue
        ledger.append({'id':ref['id'],'group':ref['group'],'expected':ref['relation'],
            'predictions':{model+'-'+form:indexed[model][ref['id']]['calls'][form+'-0']['relation'] for model in ('3b','7b') for form in method.FORMS}})
    effects={'format_3b':paired_effect(ledger,'3b-semantic','3b-letters'),
             'format_7b':paired_effect(ledger,'7b-semantic','7b-letters'),
             'model_letters':paired_effect(ledger,'7b-letters','3b-letters'),
             'model_semantic':paired_effect(ledger,'7b-semantic','3b-semantic')}
    interaction=effects['format_7b']['percentage_points']-effects['format_3b']['percentage_points']
    pairs={'format_3b':('3b-semantic','3b-letters'),'format_7b':('7b-semantic','7b-letters'),
           'model_letters':('7b-letters','3b-letters'),'model_semantic':('7b-semantic','3b-semantic')}
    effect_checks={name:{'net_gain_at_least_six':effects[name]['net_correct']>=reg['effect_threshold']['net_correct_gain'],
        'no_class_regression':all(cells[p]['by_class'][c]['correct']>=cells[n]['by_class'][c]['correct'] for c in RELATIONS)}
        for name,(p,n) in pairs.items()}
    limits=reg['screening'];checks={}
    for name,c in cells.items():
        checks[name]={'each_class':all(x['correct']>=limits['each_class_correct'] for x in c['by_class'].values()),
            'valid_primary':c['valid']>=limits['valid_primary'],'order_agreement':c['order_agreement']>=limits['order_agreement'],
            'all_orders_correct':c['all_orders_correct']>=limits['all_orders_correct'],'anchors':c['anchors_correct']>=limits['anchors_correct']}
    result={'registration_sha256':sha(directory/'registration.json'),
        'run_sha256':{m:sha(directory/m/'run.json') for m in ('3b','7b')},'cells':cells,'effects':effects,
        'interaction_percentage_points':interaction,'group_bootstrap_95_percentile_pp':uncertainty(ledger),
        'screening_checks':checks,'effect_checks':effect_checks,'counts':counts,'ledger':ledger,'production_promotion':False}
    same_or_new(directory/'metrics.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('ledger','cells')},indent=2),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','audit'])
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--model',choices=['3b','7b'])
    a=p.parse_args()
    if a.action=='freeze':freeze(a.directory)
    elif a.action=='run':
        require(a.model is not None,'Choose model');run_model(a.directory,a.model)
    else:audit(a.directory)
