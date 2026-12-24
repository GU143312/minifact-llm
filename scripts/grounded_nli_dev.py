"""Registered supervised NLI development comparison after Qwen localization."""
import argparse
import copy
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from scripts import grounded_localization as prior
from grounded_validation import nli

PARENT=nli.RUNTIME/'experiments/grounded_localization_20261202'
FILES=['grounded_validation/nli.py','scripts/prepare_nli_models.py','scripts/preflight_grounded_nli.py',
       'scripts/grounded_nli_dev.py','tests/test_grounded_nli.py','docs/GROUNDED_NLI_PROTOCOL.md']
CONDITIONS={'base':['raw'],'large':['raw','expanded']}


def sources():return {**prior.bindings(),**{p:sha(ROOT/p) for p in FILES}}


def model_inputs(row,condition):
    packet=copy.deepcopy(row['original'])
    if condition=='expanded':packet['evidence'][0]['answer']=row['expanded_answer']
    else:require(condition=='raw','Unknown NLI condition')
    return nli.sentence_pair(packet)


def freeze(directory):
    old=prior.validate(PARENT);require((PARENT/'metrics.json').exists(),'Finish localization audit first')
    models={name:nli.manifest(name) for name in CONDITIONS}
    for name in models:
        pre=read(nli.DOWNLOAD/(name+'_preflight.json'))
        require(pre['execution']['actual_revision']==models[name]['revision'] and pre['prediction']['model_forward_executed'],'Missing numerical preflight')
    reg={'version':'grounded-nli-development-v1','created_at_utc':now(),'sources':sources(),
         'parent_registration_sha256':sha(PARENT/'registration.json'),'parent_metrics_sha256':sha(PARENT/'metrics.json'),
         'models':models,'preflight_sha256':{n:sha(nli.DOWNLOAD/(n+'_preflight.json')) for n in models},
         'inputs':old['inputs'],'expectations':old['expectations'],'conditions':CONDITIONS,
         'dtype':'float32','attention':'eager','max_tokens':512,'truncation':False,
         'scope':'Exposed development material; expanded input is an ineligible Agent oracle condition.',
         'selection':'Eligible raw candidates only. Maximize worst-class correct, then total correct, then anchors; prefer base on full tie. No automatic production promotion.',
         'baseline':'fresh Qwen3B raw from parent; minimal Qwen3B is a secondary comparator',
         'training':'No project-specific parameter training or fine-tuning.',
         'boundary':'Different model families, architecture, training, interface and precision. Not a pure causal model-size/training-objective experiment.'}
    path=directory/'registration.json'
    if path.exists():
        reg['created_at_utc']=read(path)['created_at_utc'];require(reg==read(path),'Registration differs')
    else:write_new(path,reg)
    return reg


def validate(directory):
    reg=read(directory/'registration.json')
    require(reg['sources']==sources(),'Frozen NLI sources changed')
    require(reg['parent_registration_sha256']==sha(PARENT/'registration.json') and reg['parent_metrics_sha256']==sha(PARENT/'metrics.json'),'Parent changed')
    old=prior.validate(PARENT)
    require(reg['inputs']==old['inputs'] and reg['expectations']==old['expectations'],'Inputs changed')
    for name in CONDITIONS:
        require(reg['models'][name]==nli.manifest(name),'Pinned model manifest differs')
        require(reg['preflight_sha256'][name]==sha(nli.DOWNLOAD/(name+'_preflight.json')),'Preflight changed')
    return reg


def run(directory,name):
    reg=validate(directory);out=directory/name;require(not (out/'run.json').exists(),'Run already completed')
    backend=nli.NliBackend(name)
    same_or_new(out/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':backend.execution,'official_files':backend.file_checks})
    results=[]
    for index,row in enumerate(reg['inputs']):
        saved={'id':row['id'],'calls':{}};conditions=CONDITIONS[name]
        conditions=conditions[index%len(conditions):]+conditions[:index%len(conditions)]
        for condition in conditions:
            path=out/'journal'/row['id']/(condition+'.json');pair=model_inputs(row,condition)
            result=read(path) if path.exists() else backend.predict(*pair)
            nli.audit_prediction(result,backend.tokenizer,*pair,backend.labels)
            same_or_new(path,result);saved['calls'][condition]=result
        same_or_new(out/'journal'/row['id']/'result.json',saved);results.append(saved)
        print(f'{name}: {index+1}/45',flush=True)
    validate(directory)
    write_new(out/'run.json',{'registration_sha256':sha(directory/'registration.json'),'session_sha256':sha(out/'session.json'),
                            'completed_at_utc':now(),'results':results})


def cell(rows,refs,condition):
    reference={r['id']:r for r in refs};primary=[r for r in rows if reference[r['id']]['kind']=='primary']
    anchors=[r for r in rows if reference[r['id']]['kind']=='anchor'];pred=lambda r:r['calls'][condition]['relation']
    classes={label:{'correct':sum(pred(r)==label for r in primary if reference[r['id']]['relation']==label),
                    'total':sum(reference[r['id']]['relation']==label for r in primary)} for label in ('supports','contradicts','unresolved')}
    return {'by_class':classes,'correct':sum(v['correct'] for v in classes.values()),'total':len(primary),
        'valid':sum(pred(r) is not None for r in primary),'anchors_correct':sum(pred(r)==reference[r['id']]['relation'] for r in anchors),
        'anchors_total':len(anchors),'deferrals':sum(pred(r) is None for r in rows),
        'elapsed_seconds':sum(r['calls'][condition]['elapsed_seconds'] for r in rows)}


def audit(directory):
    from transformers import AutoTokenizer
    reg=validate(directory);old=read(PARENT/'metrics.json');cells={};runs={};count=0
    inputs={r['id']:r for r in reg['inputs']}
    for name in CONDITIONS:
        run=read(directory/name/'run.json');session=read(directory/name/'session.json')
        require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/name/'session.json'),'Run binding differs')
        require(session['execution']['actual_dtype']=='torch.float32' and session['execution']['actual_revision']==reg['models'][name]['revision'],'NLI execution differs')
        tokenizer=AutoTokenizer.from_pretrained(str(nli.snapshot(name)),use_fast=True,local_files_only=True)
        require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']],'Case census differs')
        for row in run['results']:
            require(row==read(directory/name/'journal'/row['id']/'result.json'),'Journal differs')
            require(set(row['calls'])==set(CONDITIONS[name]),'Condition census differs')
            for condition,value in row['calls'].items():
                require(value==read(directory/name/'journal'/row['id']/(condition+'.json')),'Call journal differs')
                nli.audit_prediction(value,tokenizer,*model_inputs(inputs[row['id']],condition),nli.EXPECTED_LABELS[name]);count+=1
        runs[name]={r['id']:r for r in run['results']}
        for condition in CONDITIONS[name]:cells[name+'-'+condition]=cell(run['results'],reg['expectations'],condition)
    require(count==135,'NLI call count differs')
    prior_ledger={r['id']:r for r in old['ledger']}
    ledger=[{'id':r['id'],'group':r['group'],'expected':r['relation'],
        'predictions':{**prior_ledger[r['id']]['predictions'],**{name+'-'+c:runs[name][r['id']]['calls'][c]['relation'] for name in runs for c in CONDITIONS[name]}}}
        for r in reg['expectations'] if r['kind']=='primary']
    effects={name:{baseline:prior.effect(ledger,name,baseline) for baseline in ('3b-raw','3b-minimal')} for name in cells}
    baseline=old['cells']['3b-raw'];flags={}
    for name,c in cells.items():
        flags[name]={'eligible_automatic_input':name.endswith('-raw'),'each_class_at_least_10':all(v['correct']>=10 for v in c['by_class'].values()),
            'valid_at_least_35':c['valid']>=35,'anchors_9':c['anchors_correct']==9,'net_gain_at_least_6':c['correct']-baseline['correct']>=6,
            'no_class_regression':all(c['by_class'][k]['correct']>=baseline['by_class'][k]['correct'] for k in baseline['by_class'])}
    def rank(name):
        c=cells[name+'-raw'];return (min(v['correct'] for v in c['by_class'].values()),c['correct'],c['anchors_correct'],name=='base')
    selected=max(CONDITIONS,key=rank)
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':{n:sha(directory/n/'run.json') for n in CONDITIONS},
        'cells':cells,'effects':effects,'development_flags':flags,'selected_raw_candidate':selected,
        'selection_rank':{n:list(rank(n)) for n in CONDITIONS},'ledger':ledger,'prediction_records_replayed':count,
        'extraction_metrics_measured':False,'textual_option_order':'not_applicable_to_fixed_classification_head','production_promotion':False}
    same_or_new(directory/'metrics.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='ledger'},indent=2),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run','audit'])
    p.add_argument('--directory',type=Path,required=True);p.add_argument('--model',choices=['base','large']);a=p.parse_args()
    if a.action=='freeze':freeze(a.directory)
    elif a.action=='audit':audit(a.directory)
    else:
        require(a.model is not None,'Choose model')
        try:run(a.directory,a.model)
        except Exception as error:
            path=a.directory/a.model/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
