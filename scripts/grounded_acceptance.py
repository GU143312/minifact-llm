"""Frozen new-case evaluation and exposed news transfer of bounded arithmetic."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from scripts import grounded_arithmetic_dev as dev
from scripts import grounded_localization as loc
from scripts import grounded_nli_dev as ndev
from grounded_validation import acceptance as method,arithmetic as calc,arithmetic_references as fields
from grounded_validation import fresh_cases,fresh_references,stress_cases
import model_format_bf16_runtime as runtime
import model_format_runtime as weights
from relation_study import snapshot_hashes

PARENT=weights.RUNTIME/'experiments/grounded_arithmetic_dev_20261202'
FILES=['grounded_validation/acceptance.py','grounded_validation/fresh_cases.py','grounded_validation/fresh_references.py',
       'grounded_validation/stress_cases.py','scripts/grounded_acceptance.py','tests/test_grounded_acceptance.py',
       'tests/test_grounded_fresh_cases.py','docs/GROUNDED_ACCEPTANCE_PROTOCOL.md','data/next_eval_v2/inputs.json',
       'data/next_eval_v2/dataset.json','reports/next_eval_news_20261129.metrics.json']


def sources():return {**dev.sources(),**{p:sha(ROOT/p) for p in FILES}}


def freeze(directory):
    old=dev.validate(PARENT);require((PARENT/'metrics.json').exists(),'Development incomplete')
    # The arithmetic implementation was already frozen before generating stress.
    rows,refs=fresh_cases.fixtures();boundary,brefs=fresh_cases.boundaries();stress,srefs=stress_cases.build()
    typed={r['id']:fresh_references.numeric(r['group'],r['variant']) for r in refs}
    typed={k:v for k,v in typed.items() if v is not None}
    config=loc.validate(ndev.PARENT)['models']['3b']
    reg={'version':'grounded-fresh-acceptance-v1','created_at_utc':now(),'sources':sources(),
         'parent_registration_sha256':sha(PARENT/'registration.json'),'parent_metrics_sha256':sha(PARENT/'metrics.json'),
         'selected_candidate':'bounded arithmetic v1, Qwen3B/minimal fallback','model':config,
         'inputs':rows,'expectations':refs,'boundary_inputs':boundary,'boundary_expectations':brefs,
         'stress_inputs':stress,'stress_expectations':srefs,'typed_references':typed,
         'news_inputs':read(ROOT/'data/next_eval_v2/inputs.json'),'conditions':list(method.CONDITIONS),
         'new_calls':{'fresh_main':360,'boundary':9,'stress':48,'news':200},
         'scope':'Agent-created synthetic screen and exposed news diagnostic; no independent human relation gold',
         'news_truth_is_not_relation_gold':True,'production_promotion':False}
    path=directory/'registration.json'
    if path.exists():reg['created_at_utc']=read(path)['created_at_utc'];require(reg==read(path),'Registration differs')
    else:write_new(path,reg)
    return reg


def validate(directory):
    r=read(directory/'registration.json');dev.validate(PARENT)
    require(r['sources']==sources(),'Frozen acceptance sources changed')
    require(r['parent_registration_sha256']==sha(PARENT/'registration.json') and r['parent_metrics_sha256']==sha(PARENT/'metrics.json'),'Development changed')
    require((r['inputs'],r['expectations'])==fresh_cases.fixtures(),'Fresh corpus changed')
    require((r['boundary_inputs'],r['boundary_expectations'])==fresh_cases.boundaries(),'Boundary corpus changed')
    require((r['stress_inputs'],r['stress_expectations'])==stress_cases.build(),'Stress changed')
    require(r['news_inputs']==read(ROOT/'data/next_eval_v2/inputs.json'),'News changed')
    return r


def jobs(reg,stage):
    if stage=='news':return [('news',r,['minimal-0']) for r in reg['news_inputs']]
    return ([('main',r,list(method.CONDITIONS)) for r in reg['inputs']]+
            [('boundary',r,['minimal-0']) for r in reg['boundary_inputs']]+
            [('stress',r,['minimal-0']) for r in reg['stress_inputs']])


def run(directory,stage):
    reg=validate(directory);out=directory/stage;require(not (out/'run.json').exists(),'Completed run exists')
    config=reg['model'];old=loc.validate(ndev.PARENT)
    require(snapshot_hashes(weights.CACHE,config)==old['three_b_snapshot_sha256'],'3B model changed')
    base,execution,torch=runtime.load(config,weights.RUNTIME/'offload/grounded_acceptance_20261202'/stage)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(out/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,'eos_ids':eos})
    if not (out/'warmup.json').exists():write_new(out/'warmup.json',base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16))
    results=[];tasks=jobs(reg,stage)
    for i,(part,row,conditions) in enumerate(tasks):
        value={'id':row['id'],'part':part,'calls':{}}
        conditions=conditions[i%len(conditions):]+conditions[:i%len(conditions)]
        for condition in conditions:
            path=out/'journal'/row['id']/(condition+'.json')
            call=read(path) if path.exists() else method.generate(base,torch,row,condition)
            method.audit(call['generation'],base.tokenizer,row,condition,config,eos)
            require(call['relation']==method.parse(call['generation']),'Parse differs')
            same_or_new(path,call);value['calls'][condition]=call
        same_or_new(out/'journal'/row['id']/'result.json',value);results.append(value)
        print(f'{stage}: {i+1}/{len(tasks)} ({part})',flush=True)
    validate(directory)
    write_new(out/'run.json',{'registration_sha256':sha(directory/'registration.json'),'session_sha256':sha(out/'session.json'),
                            'completed_at_utc':now(),'results':results})


def replay(directory,stage):
    from transformers import AutoTokenizer
    r=validate(directory);run=read(directory/stage/'run.json');session=read(directory/stage/'session.json')
    require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/stage/'session.json'),'Run binding differs')
    ex=session['execution'];require(ex['actual_dtype']=='torch.bfloat16' and ex['actual_revision']==r['model']['model_revision'],'Execution differs')
    tok=AutoTokenizer.from_pretrained(str(weights.snapshot(r['model'])),use_fast=True,local_files_only=True)
    tasks=jobs(r,stage);require([(x['part'],x['id']) for x in run['results']]==[(p,x['id']) for p,x,c in tasks],'Run census differs')
    calls=0
    for row,(part,inp,conditions) in zip(run['results'],tasks):
        require(set(row['calls'])==set(conditions),'Condition census')
        require(row==read(directory/stage/'journal'/row['id']/'result.json'),'Journal mismatch')
        for c,call in row['calls'].items():
            require(call==read(directory/stage/'journal'/row['id']/(c+'.json')),'Call journal mismatch')
            method.audit(call['generation'],tok,inp,c,r['model'],session['eos_ids'])
            require(call['relation']==method.parse(call['generation']),'Parse mismatch');calls+=1
    require(calls==(417 if stage=='fresh' else 200),'Call count mismatch')
    return r,run,calls


def hybrid(row,model_call,condition='minimal-0'):
    result=calc.verify(method.transformed(row,condition))
    result['span_audit_passed']=calc.audit_spans(method.transformed(row,condition),result)
    require(result['span_audit_passed'],'Source spans failed')
    fallback=result['status']=='out_of_scope'
    return {'relation':model_call['relation'] if fallback else result['relation'],
            'route':'model_fallback' if fallback else result['status'],'parser':result,'elapsed_seconds':0}


def stability(rows,refs,conditions):
    gold={r['id']:r['relation'] for r in refs if r['kind']=='primary'}
    selected=[r for r in rows if r['id'] in gold]
    return {'agreement':sum(len({r['calls'][c]['relation'] for c in conditions})==1 and r['calls'][conditions[0]]['relation'] is not None for r in selected),
        'all_correct':sum(all(r['calls'][c]['relation']==gold[r['id']] for c in conditions) for r in selected),'total':len(selected)}


def audit_fresh(directory):
    reg,run,count=replay(directory,'fresh');main=[];stress=[];bound=[];parsed={};routes=Counter()
    inputs={r['id']:r for key in ('inputs','boundary_inputs','stress_inputs') for r in reg[key]}
    for saved in run['results']:
        row=inputs[saved['id']];calls=dict(saved['calls'])
        for c in list(calls):
            if c.startswith('minimal-'):calls['hybrid-'+c[len('minimal-'):]]=hybrid(row,calls[c],c)
        value={'id':saved['id'],'calls':calls}
        if saved['part']=='main':
            main.append(value);parsed[row['id']]=calls['hybrid-0']['parser'];routes[calls['hybrid-0']['route']]+=1
        elif saved['part']=='stress':stress.append(value)
        else:bound.append(value)
    refs=reg['expectations'];cells={c:ndev.cell(main,refs,c) for c in main[0]['calls']}
    ledger=[{'id':r['id'],'group':r['group'],'expected':r['relation'],'predictions':{c:next(x for x in main if x['id']==r['id'])['calls'][c]['relation'] for c in cells}} for r in refs if r['kind']=='primary']
    order={k:stability(main,refs,[k+'-'+str(i) for i in range(3)]) for k in ('raw','minimal','hybrid')}
    presentation={k:stability(main,refs,[k+'-0',k+'-answer-first',k+'-distractor']) for k in ('minimal','hybrid')}
    c=cells['hybrid-0'];base=cells['minimal-0'];st=order['hybrid']
    gates={'each_class_at_least_10':all(x['correct']>=10 for x in c['by_class'].values()),'valid_at_least_35':c['valid']>=35,
           'option_order_agreement_at_least_33':st['agreement']>=33,'all_option_orders_correct_at_least_30':st['all_correct']>=30,
           'anchors_9':c['anchors_correct']==9,'net_gain_at_least_6_vs_minimal':c['correct']-base['correct']>=6,
           'no_class_regression_vs_minimal':all(c['by_class'][k]['correct']>=base['by_class'][k]['correct'] for k in base['by_class'])}
    boundary=[]
    for expected,saved in zip(reg['boundary_expectations'],bound):
        h=saved['calls']['hybrid-0'];need=expected['expected_status']=='needs_review'
        boundary.append({**expected,'prediction':h['relation'],'route':h['route'],
            'passed':h['route']=='needs_review' if need else h['relation']==expected['relation'],
            'prompt_token_count':len(saved['calls']['minimal-0']['generation']['prompt_input_ids'])})
    srefs=reg['stress_expectations'];stress_cells={c:ndev.cell(stress,srefs,c) for c in ('minimal-0','hybrid-0')}
    extraction=fields.extraction_metrics(parsed,reg['typed_references']);extraction['scope']='12 intended fresh numerical records; same-Agent typed references; not original atomic-claim recall'
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'fresh/run.json'),
        'actual_generation_records_replayed':count,'cells':cells,'order_stability':order,'presentation_stability':presentation,
        'gates':gates,'all_primary_gates_passed':all(gates.values()),'effects':{k:loc.effect(ledger,'hybrid-0',k) for k in ('raw-0','minimal-0')},
        'ledger':ledger,'routes_all45':dict(routes),'extraction':extraction,'boundary':boundary,
        'stress':{'cells':stress_cells,'routes':dict(Counter(x['calls']['hybrid-0']['route'] for x in stress)),
                  'ledger':[{'id':e['id'],'group':e['group'],'expected':e['relation'],'baseline':x['calls']['minimal-0']['relation'],'hybrid':x['calls']['hybrid-0']['relation']} for e,x in zip(srefs,stress)]},
        'parser_records':parsed,'production_promotion':False}
    same_or_new(directory/'fresh_metrics.json',result)
    print(json.dumps({k:result[k] for k in ('cells','order_stability','presentation_stability','gates','effects','routes_all45','extraction')},indent=2))
    return result


def audit_news(directory):
    reg,run,count=replay(directory,'news');old=read(ROOT/'reports/next_eval_news_20261129.metrics.json')
    oldrows={r['id']:r for r in old['case_ledger']};rows=[];routes=Counter();preds=Counter();cross=Counter();changed=0
    mapping={'supports':'SUPPORTED','contradicts':'REFUTED','unresolved':'NOT_ENOUGH_INFO',None:'DEFERRED'}
    for inp,saved in zip(reg['news_inputs'],run['results']):
        baseline=saved['calls']['minimal-0'];h=hybrid(inp,baseline);gold=oldrows[inp['id']]['whole_sample_gold']
        routes[h['route']]+=1;preds[str(h['relation'])]+=1;cross[gold+' -> '+mapping[h['relation']]]+=1;changed+=h['relation']!=baseline['relation']
        rows.append({'id':inp['id'],'inherited_binary_truth_label':gold,'baseline_relation':baseline['relation'],'hybrid_relation':h['relation'],
                     'route':h['route'],'prompt_token_count':len(baseline['generation']['prompt_input_ids']),
                     'parser_status':h['parser']['status'],'parser_reason':h['parser']['reason']})
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'news/run.json'),
        'actual_generation_records_replayed':count,'scope':'Exposed 200 news packets; inherited truth is not strict evidence-relation gold',
        'routes':dict(routes),'prediction_counts':dict(preds),'truth_relation_cross_tab':dict(cross),'hybrid_changed_baseline':changed,
        'formal_relation_accuracy':None,'original_fact_recall':None,'original_qualifier_retention':None,'original_claim_spans':None,
        'reason_metrics_unavailable':'No new claim extraction; final human evidence-relation adjudication/output alignment absent',
        'ledger':rows,'production_promotion':False}
    same_or_new(directory/'news_metrics.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='ledger'},indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--stage',choices=['fresh','news'],default='fresh');a=p.parse_args()
    if a.action=='freeze':freeze(a.directory)
    elif a.action=='audit':audit_fresh(a.directory) if a.stage=='fresh' else audit_news(a.directory)
    else:
        try:run(a.directory,a.stage)
        except Exception as error:
            path=a.directory/a.stage/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
