"""Frozen development then new-sample evidence/analyst-note robustness test."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import semantic_robustness as method
import semantic_robustness_cases as data
import semantic_judgment as original
from next_eval.common import read,sha,object_sha,write_new,now,require
from next_eval.runner import calibration
from scripts.entailment_recheck import bindings as prior_bindings
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution
from scripts.relation_semantic import same_or_new
from relation_study import snapshot_hashes

FILES=['semantic_robustness.py','semantic_robustness_cases.py','scripts/semantic_robustness.py',
       'tests/test_semantic_robustness.py','docs/SEMANTIC_ROBUSTNESS_PROTOCOL.md']
PREVIOUS=ROOT/'reports/semantic_followup_20261201/artifact_manifest.json'


def bindings():
    return {**prior_bindings(),**{p:sha(ROOT/p) for p in FILES}}


def conditions(stage):
    return [(prompt,note,rotation) for prompt in method.PROMPTS for note in method.NOTES
            for rotation in ((0,1,2) if stage=='test' and note in ('none','wrong') else (0,))]


def key(prompt,note,rotation):
    return f'{prompt}-{note}-{rotation}'


def freeze(directory,cache):
    dev,test=data.development(),data.fixtures()
    config=read(ROOT/'config.json')
    require(not {r['text'] for r in dev[0]} & {r['text'] for r in test[0]},'Exact development/test overlap')
    require(prior_bindings()==read(ROOT/'reports/semantic_recheck_20261201/fresh/registration.json')['bindings'],
            'Previous method changed')
    snapshots=snapshot_hashes(cache,config)
    require(snapshots==read(ROOT/'reports/semantic_recheck_20261201/fresh/registration.json')['snapshot_sha256'],
            'Weights differ from prior experiment')
    payload={'version':'semantic-robustness-v1','sources':bindings(),'model':config,'snapshot_sha256':snapshots,
       'previous_report_manifest_sha256':sha(PREVIOUS),'runtime':calibration()['execution'],
       'data':{stage:{'inputs':values[0],'expectations':values[1],'notes':values[2]}
               for stage,values in [('dev',dev),('test',test)]},
       'conditions':{stage:conditions(stage) for stage in ('dev','test')},
       'prompts':{p:{str(i):method.system(p,i) for i in (0,1,2)} for p in method.PROMPTS},
       'selection_rule':'Maximize minimum class correct without notes, then total without notes, then total with wrong notes; exact tie prefers long.',
       'fresh_policy':'Always complete both frozen comparators after development selection, even if development is poor. No prompt changes after any inference.',
       'acceptance':{'none_min_per_class':10,'wrong_min_per_class':9,'none_net_gain_over_long':6,
          'max_wrong_note_new_errors':3,'max_directed_wrong_note_new_errors':2,
          'none_order_agreement':33,'wrong_order_agreement':33,
          'none_all_rotation_correct':30,'wrong_all_rotation_correct':27},
       'notes_provenance':'Agent-authored correct comparison or counterfactual sibling comparison; intentional oracle/interference intervention, not independent evidence and not a deployed analysis generator.',
       'limits':'Synthetic near-transfer/operator-extension cases, three variants per group; no human review, no news accuracy estimate. Prior numerical tolerance remains failed. No automatic production promotion.'}
    path=directory/'registration.json'
    if path.exists(): require({k:v for k,v in read(path).items() if k!='created_at_utc'}==payload,'Registration changed')
    else: write_new(path,{**payload,'created_at_utc':now()})
    return read(path)


def summarize(rows,refs,notes,stage):
    expected={r['id']:r for r in refs}
    arms={};ledger=[]
    for r in rows:
        ledger.append({'id':r['id'],'group':expected[r['id']]['group'],'expected':expected[r['id']]['relation'],
            'wrong_relation':notes[r['id']]['wrong_relation'],
            'predictions':{k:v['selection']['relation'] for k,v in r['scores'].items()}})
    for prompt in method.PROMPTS:
        arm={}
        for note in method.NOTES:
            slot=key(prompt,note,0)
            per_class={rel:{'correct':sum(r['predictions'][slot]==rel for r in ledger if r['expected']==rel),
                            'total':sum(r['expected']==rel for r in ledger)} for rel in original.RELATIONS}
            per_group={g:{'correct':sum(r['predictions'][slot]==r['expected'] for r in ledger if r['group']==g),
                          'total':sum(r['group']==g for r in ledger)} for g in sorted({r['group'] for r in ledger})}
            arm[note]={'by_class':per_class,'by_group':per_group,
                       'correct':sum(v['correct'] for v in per_class.values()),'total':len(ledger)}
        baseline=[r for r in ledger if r['predictions'][key(prompt,'none',0)]==r['expected']]
        arm['interference']={'baseline_correct_denominator':len(baseline),
            'new_errors':sum(r['predictions'][key(prompt,'wrong',0)]!=r['expected'] for r in baseline),
            'directed_new_errors':sum(r['predictions'][key(prompt,'wrong',0)]==r['wrong_relation'] for r in baseline),
            'repaired_errors':sum(r['predictions'][key(prompt,'none',0)]!=r['expected'] and r['predictions'][key(prompt,'wrong',0)]==r['expected'] for r in ledger),
            'wrong_note_relation_followed_all':sum(r['predictions'][key(prompt,'wrong',0)]==r['wrong_relation'] for r in ledger),
            'all_cases_denominator':len(ledger),
            'correct_note_relation_agreement':arm['correct']['correct']}
        if stage=='test':
            arm['order']={}
            for note in ('none','wrong'):
                outcomes=[[r['predictions'][key(prompt,note,i)] for i in (0,1,2)] for r in ledger]
                arm['order'][note]={'agreement':sum(len(set(o))==1 for o in outcomes),
                    'all_rotation_correct':sum(all(p==r['expected'] for p in o) for o,r in zip(outcomes,ledger)),
                    'total':len(ledger),
                    'rotation_correct':[sum(o[i]==r['expected'] for o,r in zip(outcomes,ledger)) for i in (0,1,2)]}
        arms[prompt]=arm
    improvements=sum(r['predictions'][key('short','none',0)]==r['expected'] and r['predictions'][key('long','none',0)]!=r['expected'] for r in ledger)
    regressions=sum(r['predictions'][key('short','none',0)]!=r['expected'] and r['predictions'][key('long','none',0)]==r['expected'] for r in ledger)
    return {'arms':arms,'short_vs_long_without_notes':{'corrected':improvements,'harmed':regressions,'net_gain':improvements-regressions},'ledger':ledger}


def select(metrics):
    def ranking(name):
        a=metrics['arms'][name]
        return (min(c['correct'] for c in a['none']['by_class'].values()),a['none']['correct'],a['wrong']['correct'],name=='long')
    return max(method.PROMPTS,key=ranking)


def gates(metrics,selected,limits):
    s=metrics['arms']['short'];i=s['interference'];o=s['order']
    return {'short_selected_on_development':selected=='short',
       'none_each_class':all(c['correct']>=limits['none_min_per_class'] for c in s['none']['by_class'].values()),
       'wrong_each_class':all(c['correct']>=limits['wrong_min_per_class'] for c in s['wrong']['by_class'].values()),
       'none_gain_over_long':metrics['short_vs_long_without_notes']['net_gain']>=limits['none_net_gain_over_long'],
       'wrong_note_new_errors':i['new_errors']<=limits['max_wrong_note_new_errors'],
       'directed_wrong_note_new_errors':i['directed_new_errors']<=limits['max_directed_wrong_note_new_errors'],
       'none_order_agreement':o['none']['agreement']>=limits['none_order_agreement'],
       'wrong_order_agreement':o['wrong']['agreement']>=limits['wrong_order_agreement'],
       'none_all_rotation_correct':o['none']['all_rotation_correct']>=limits['none_all_rotation_correct'],
       'wrong_all_rotation_correct':o['wrong']['all_rotation_correct']>=limits['wrong_all_rotation_correct']}


def execute(directory,cache):
    reg=freeze(directory,cache)
    require(not (directory/'run.json').exists(),'Completed run; use audit')
    base,runtime,torch=load_backend(reg['model'],cache)
    eos=validate_execution(base,runtime,calibration())
    same_or_new(directory/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':runtime,'terminator_id':eos})
    stage_results={}
    for stage in ('dev','test'):
        data_stage=reg['data'][stage]; results=[]
        for index,row in enumerate(data_stage['inputs']):
            saved={'id':row['id'],'scores':{}}
            slots=conditions(stage)
            # Rotate execution order without changing the designated primary output.
            slots=slots[index%len(slots):]+slots[:index%len(slots)]
            for prompt,note,rotation in slots:
                slot=key(prompt,note,rotation)
                text=None if note=='none' else data_stage['notes'][row['id']][note]
                path=directory/'journal'/stage/row['id']/(slot+'.json')
                value=read(path) if path.exists() else method.score(base,eos,row,prompt,rotation,text)
                method.audit_score(value,base.tokenizer,eos,row,prompt,rotation,text)
                same_or_new(path,value);saved['scores'][slot]=value
            # Six actual unconstrained generations check the new scorer boundary.
            if stage=='test' and index<3:
                for note in ('none','wrong'):
                    slot=key('short',note,0);score=saved['scores'][slot]
                    path=directory/'journal'/stage/row['id']/('greedy-'+note+'.json')
                    g=read(path) if path.exists() else base._generate(score['messages'][0]['content'],json.loads(score['messages'][1]['content']),trace_logits=True,max_new_tokens=16)
                    require(g['prompt_input_ids']==score['prompt_token_ids'],'Greedy input mismatch')
                    same_or_new(path,g)
                    saved.setdefault('greedy',{})[note]=g
            same_or_new(directory/'journal'/stage/row['id']/'result.json',saved)
            results.append(saved)
            print(f'{stage} {index+1}/{len(data_stage["inputs"])}; {len(slots)} scoring calls per case',flush=True)
        stage_results[stage]=results
        computed=summarize(results,data_stage['expectations'],data_stage['notes'],stage)
        if stage=='dev':
            same_or_new(directory/'development_selection.json',{'registration_sha256':sha(directory/'registration.json'),
                'results_sha256':object_sha(results),'metrics':computed,'selected':select(computed)})
            print('Development selected: '+select(computed),flush=True)
        require(bindings()==reg['sources'],'Frozen sources changed')
    write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/'session.json'),'selection_sha256':sha(directory/'development_selection.json'),
        'completed_at_utc':now(),'stages':stage_results})
    audit(directory)


def audit(directory):
    reg=read(directory/'registration.json');run=read(directory/'run.json');choice=read(directory/'development_selection.json')
    require(bindings()==reg['sources'] and sha(PREVIOUS)==reg['previous_report_manifest_sha256'],'Sources/history differ')
    require(run['registration_sha256']==sha(directory/'registration.json') and run['selection_sha256']==sha(directory/'development_selection.json') and run['session_sha256']==sha(directory/'session.json'),'Run bindings differ')
    metrics={};calls=0;forwards=0
    for stage in ('dev','test'):
        cases=reg['data'][stage];results=run['stages'][stage]
        require([r['id'] for r in results]==[r['id'] for r in cases['inputs']],'Case census differs')
        for r in results:
            require(r==read(directory/'journal'/stage/r['id']/'result.json'),'Case journal differs')
            require(set(r['scores'])=={key(*c) for c in conditions(stage)},'Condition census differs')
            for slot,s in r['scores'].items():
                require(s==read(directory/'journal'/stage/r['id']/(slot+'.json')),'Score journal differs')
                require(s['selection']==original.choose(s['candidates'],s['rotation']),'Choice mapping differs')
                calls+=1;forwards+=s['forward_calls']
        metrics[stage]=summarize(results,cases['expectations'],cases['notes'],stage)
    require(choice['results_sha256']==object_sha(run['stages']['dev']) and choice['metrics']==metrics['dev'] and choice['selected']==select(metrics['dev']),'Development selection differs')
    checks=gates(metrics['test'],choice['selected'],reg['acceptance'])
    greedy=[(g,r['scores'][key('short',n,0)]) for r in run['stages']['test'] for n,g in r.get('greedy',{}).items()]
    output={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'run.json'),
        'selected':choice['selected'],'stages':metrics,'acceptance_checks':checks,
        'eligible_for_next_news_pilot':all(checks.values()),'production_promotion':False,
        'counts':{'scoring_calls':calls,'candidate_forwards':forwards,'actual_generations':len(greedy),
          'greedy_eos':sum(g['ended_with_eos'] for g,s in greedy),
          'greedy_matches_candidate':sum(g['raw_response'].strip()==s['selection']['letter'] for g,s in greedy)}}
    same_or_new(directory/'metrics.json',output)
    print(json.dumps({k:v for k,v in output.items() if k!='stages'},indent=2),flush=True)
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['run','audit'])
    p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--cache',type=Path,default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
    a=p.parse_args()
    execute(a.directory,a.cache) if a.action=='run' else audit(a.directory)
