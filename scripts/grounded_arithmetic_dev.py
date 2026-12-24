"""Freeze and replay the one bounded arithmetic hybrid on exposed development."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from scripts import grounded_localization as loc
from scripts import grounded_nli_dev as ndev
from grounded_validation import arithmetic as calc
from grounded_validation import arithmetic_references as ref

NLI=ndev.nli.RUNTIME/'experiments/grounded_nli_dev_20261202'
FILES=['grounded_validation/arithmetic.py','grounded_validation/arithmetic_references.py',
       'scripts/grounded_arithmetic_dev.py','tests/test_grounded_arithmetic.py','docs/GROUNDED_ARITHMETIC_PROTOCOL.md']


def sources():return {**ndev.sources(),**{p:sha(ROOT/p) for p in FILES}}


def freeze(directory):
    ndev.validate(NLI);require((NLI/'metrics.json').exists(),'NLI audit incomplete')
    parent=loc.validate(ndev.PARENT)
    expected={r['id']:ref.development(r['group'],r['variant']) for r in parent['expectations']}
    expected={k:v for k,v in expected.items() if v is not None};require(len(expected)==12,'Reference census')
    reg={'version':'bounded-arithmetic-dev-v1','created_at_utc':now(),'sources':sources(),
         'nli_metrics_sha256':sha(NLI/'metrics.json'),'parent_metrics_sha256':sha(ndev.PARENT/'metrics.json'),
         'inputs':parent['inputs'],'expectations':parent['expectations'],'typed_references':expected,
         'fallback':'Qwen3B/minimal, identical input actual recorded parent generations replayed',
         'fallback_run_sha256':sha(ndev.PARENT/'3b/run.json'),'scope':'Exposed development, one hybrid configuration'}
    path=directory/'registration.json'
    if path.exists():reg['created_at_utc']=read(path)['created_at_utc'];require(reg==read(path),'Registration differs')
    else:write_new(path,reg)
    return reg


def validate(directory):
    r=read(directory/'registration.json');ndev.validate(NLI)
    require(r['sources']==sources(),'Arithmetic source changed')
    require(r['nli_metrics_sha256']==sha(NLI/'metrics.json') and r['parent_metrics_sha256']==sha(ndev.PARENT/'metrics.json'),'Parent metrics changed')
    require(r['fallback_run_sha256']==sha(ndev.PARENT/'3b/run.json'),'Fallback changed')
    parent=loc.validate(ndev.PARENT)
    require(r['inputs']==parent['inputs'] and r['expectations']==parent['expectations'],'Data changed')
    require(r['typed_references']=={x['id']:ref.development(x['group'],x['variant']) for x in r['expectations'] if ref.development(x['group'],x['variant']) is not None},'Typed references changed')
    return r


def run(directory):
    r=validate(directory);old=read(ndev.PARENT/'metrics.json');fallback={x['id']:x for x in read(ndev.PARENT/'3b/run.json')['results']}
    predictions=[];parsed={};ledger=[];oracle=[]
    for row,expected in zip(r['inputs'],r['expectations']):
        out=calc.verify(row['original']);out['span_audit_passed']=calc.audit_spans(row['original'],out)
        require(out['span_audit_passed'],'Bad span');parsed[row['id']]=out
        use_model=out['status']=='out_of_scope'
        relation=fallback[row['id']]['calls']['minimal']['relation'] if use_model else out['relation']
        predictions.append({'id':row['id'],'calls':{'hybrid':{'relation':relation,'elapsed_seconds':0}},'parser':out,'route':'model_fallback' if use_model else out['status']})
        if row['id'] in r['typed_references']:
            oracle.append({'id':row['id'],'relation':calc.execute(r['typed_references'][row['id']]),'expected':expected['relation']})
        if expected['kind']=='primary':
            prev=next(x for x in old['ledger'] if x['id']==row['id'])
            ledger.append({**prev,'predictions':{**prev['predictions'],'hybrid':relation}})
    cell=ndev.cell(predictions,r['expectations'],'hybrid')
    result={'registration_sha256':sha(directory/'registration.json'),'completed_at_utc':now(),
        'predictions':predictions,'cells':{'hybrid':cell},'ledger':ledger,
        'effects':{k:loc.effect(ledger,'hybrid',k) for k in ('3b-raw','3b-minimal')},
        'extraction':ref.extraction_metrics(parsed,r['typed_references']),
        'oracle_calculation':{'correct':sum(x['relation']==x['expected'] for x in oracle),'total':len(oracle),'ledger':oracle},
        'routing':{'calculated':sum(x['route']=='calculated' for x in predictions),'fallback':sum(x['route']=='model_fallback' for x in predictions),'total':len(predictions)},
        'new_model_calls':0,'fallback_trace_reuse':'actual identical 3B/minimal parent calls; not independent replicates',
        'production_promotion':False}
    path=directory/'metrics.json'
    if path.exists():result['completed_at_utc']=read(path)['completed_at_utc']
    same_or_new(path,result)
    print({k:result[k] for k in ('cells','effects','extraction','routing','new_model_calls')})
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run']);p.add_argument('--directory',type=Path,required=True);a=p.parse_args()
    freeze(a.directory) if a.action=='freeze' else run(a.directory)
