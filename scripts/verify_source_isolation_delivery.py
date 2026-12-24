"""Verify this round without changing any preceding frozen experiment."""
import argparse
import math
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,now
from source_isolation import runner,interface as api
from scripts.select_news_structure_validation import project
BASE=Path('E:/MiniFact-LLM-runtime/experiments')
DEST=ROOT/'reports/source_isolation_20261202'
STAGES={'dev':56,'validation':48}

def checks():
    total=0;pairs=0;constrained=0
    delivered=read(DEST/'case_ledger.json')['cases'];summary=read(DEST/'summary.json')
    require(len(delivered)==20 and len({(x['stage'],x['id']) for x in delivered})==20,'Delivered case census')
    for stage,expected in STAGES.items():
        d=BASE/f'source_isolation_{stage}_20261202';r=runner.validate(d);run=read(d/'run.json');m=read(d/'metrics.json')
        require(m['run_sha256']==sha(d/'run.json') and m['registration_sha256']==sha(d/'registration.json'),'Audit binding')
        require(m['actual_generation_records_replayed']==expected,'Audited count')
        s=summary['stages'][stage]
        require(s['format']==m['format_counts'] and s['cost']==m['cost'] and s['classes']==m['cells'],'Summary metrics differ')
        count=0
        for row,saved in zip(r['inputs'],run['results']):
            require(row['id']==saved['id'],'Case order')
            case=next(x for x in delivered if x['stage']==stage and x['id']==row['id'])
            require(case['input']==row and case['reference']==next(x for x in r['references'] if x['id']==row['id']),'Delivered input/reference changed')
            for key,call in saved['calls'].items():
                require(call==read(d/'journal'/row['id']/(key+'.json')),'Journal binding')
                g=call['generation'];ids=g['generated_token_ids'];trace=g['token_trace']
                if key!='direct':
                    arm,mode=key.split('_');require(case['outputs'][arm]['raw_responses'][mode]==g['raw_response'],'Delivered raw output changed')
                require(len(ids)==len(trace)>0,'Trace length')
                require(all(t['step']==i and t['token_id']==ids[i] and math.isfinite(t['raw_logprob']) for i,t in enumerate(trace)),'Raw trace')
                cap=16 if key=='direct' else api.CAPS[key.split('_')[1]]
                require(g['generation_params']['max_new_tokens']==cap and len(ids)<=cap,'Actual cap')
                if key.startswith(('JC_','SC_')):
                    constrained+=1
                    require(g['constraint_schema']==r['schemas'][row['id']][key.split('_')[1]],'Schema contains unexpected data')
                    require(all(t['allowed_count']>0 and len(t['allowed_sha256'])==64 and math.isfinite(t['constrained_logprob']) for t in trace),'Constraint trace')
                count+=1
            if stage=='dev':
                for a,b in [('JF_joint','JC_joint'),('SF_claim','SC_claim'),('SF_evidence','SC_evidence')]:
                    ga,gb=(saved['calls'][k]['generation'] for k in (a,b))
                    require(ga['messages']==gb['messages'] and ga['prompt_input_ids']==gb['prompt_input_ids'],'Free/constrained prompts differ')
                    pairs+=1
        require(count==expected,'Actual call count');total+=count
        content=read(BASE/'source_isolation_review_20261202'/(stage+'_content_metrics.json'))
        require(content['metrics_sha256']==sha(d/'metrics.json'),'Content audit binding')
        require(content==read(DEST/(stage+'_content_metrics.json')) and s['content']==content['totals'],'Content delivery differs')
        require(content['analysis_source_sha256']==sha(ROOT/'scripts/audit_source_isolation_content.py'),'Content analysis source changed')
        ann=read(BASE/'source_isolation_review_20261202'/(stage+'_annotations.json'))
        require(ann['script_sha256']==sha(ROOT/f'scripts/review_source_isolation_{stage}.py'),'Review source changed')
        require(len(content['ledger'])==len(r['inputs'])*len(r['arms']),'Content review row count')
    b=read(BASE/'source_isolation_validation_20261202/bundle.json');selection=read(BASE/'source_isolation_validation_20261202/selection.json')
    pool=read(BASE/'source_isolation_selection_20261202/pool.json')
    require(b['selection_sha256']==sha(BASE/'source_isolation_validation_20261202/selection.json'),'Selection binding')
    require(selection['pool_sha256']==sha(BASE/'source_isolation_selection_20261202/pool.json'),'Pool binding')
    require(selection['curator_sha256']==sha(ROOT/'scripts/curate_source_isolation_news.py'),'Curator changed after selection')
    require(pool['selector_sha256']==sha(ROOT/'scripts/select_source_isolation_news.py'),'Selector changed after selection')
    require(sha(ROOT/'data/source_isolation_news_20261202.json')==sha(BASE/'source_isolation_validation_20261202/bundle.json'),'Standard dataset differs')
    candidates={x['input']['id']:x for x in pool['candidates']};up={s:read(Path('E:/MiniFact-LLM-runtime/datasets/averitec')/(s+'.json')) for s in ('dev','train')}
    for split,h in pool['source_sha256'].items():require(sha(Path('E:/MiniFact-LLM-runtime/datasets/averitec')/(split+'.json'))==h,'Pinned upstream changed')
    for row in b['inputs']:
        c=candidates[row['id']];projected,error=project(up[c['source_split']][c['source_index']],c['source_index']);projected['id']=row['id']
        require(error is None and projected==row,'Source text/QA changed')
    log=(BASE/'source_isolation_20261202_full_tests.log').read_text(encoding='utf-8',errors='replace')
    require('Ran 455 tests' in log and '\nOK' in log and '(skipped=' not in log,'Recorded tests')
    dep=Path('E:/MiniFact-LLM-runtime/dependencies/source_isolation_20261202')
    before=read(dep/'before.json');after=read(dep/'after.json')
    require(len(before)==40 and len(after)==43 and all(after.get(k)==v for k,v in before.items()),'Existing dependency changed')
    rubric=read(BASE/'source_isolation_review_20261202/rubric.json')
    require(rubric['source_sha256']==sha(ROOT/'scripts/prepare_source_isolation_review.py'),'Rubric source changed')
    return {'task_generations':total,'constrained_generations':constrained,'same_input_token_pairs':pairs,
            'development_cases':8,'fresh_news_cases':12,'fresh_source_projections_verified':12,'reviewed_arm_case_rows':56,
            'engineering_tests_recorded':455,'human_accuracy':None,'production_promotion':False}

def files():
    patterns=['source_isolation/*.py','scripts/*source_isolation*.py','tests/test_source_isolation.py','requirements-source-isolation.txt',
              'docs/SOURCE_ISOLATION_PROTOCOL.md','reports/source_isolation_20261202/*','data/source_isolation_news_20261202.json']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted({p for pat in patterns for p in ROOT.glob(pat) if p.is_file() and p.name!='artifact_manifest.json'})}

def main(seal):
    c=checks();path=DEST/'artifact_manifest.json'
    if seal:
        dirs=['source_isolation_preflight_20261202','source_isolation_dev_20261202','source_isolation_validation_20261202','source_isolation_selection_20261202','source_isolation_review_20261202']
        raw={str(p):sha(p) for name in dirs for p in sorted((BASE/name).rglob('*.json'))}
        raw.update({str(p):sha(p) for p in BASE.glob('source_isolation*.log')})
        dep=Path('E:/MiniFact-LLM-runtime/dependencies/source_isolation_20261202')
        raw.update({str(p):sha(p) for p in dep.rglob('*') if p.is_file()})
        write_new(path,{'sealed_at_utc':now(),'checks':c,'previous_manifest_sha256':sha(runner.PARENT),
              'frozen_inference_sources':runner.sources(),'delivery_files':files(),'runtime_files_on_E':raw,
              'scope':'104 actual task generations plus3 neutral preflight generations; same-Agent draft references; no fine-tuning, no production promotion'})
    m=read(path);require(m['checks']==c and m['previous_manifest_sha256']==sha(runner.PARENT),'Manifest differs')
    require(m['frozen_inference_sources']==runner.sources(),'Frozen inference sources differ')
    require(m['delivery_files']==files(),'Delivery file census/hash differs')
    for p,h in m['runtime_files_on_E'].items():require(sha(Path(p))==h,'E artifact changed: '+p)
    print({**c,'repository_files_verified':len(m['delivery_files']),'runtime_files_verified':len(m['runtime_files_on_E']),'result':'PASS'})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--seal',action='store_true');main(parser.parse_args().seal)
