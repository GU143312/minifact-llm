"""Independent checks on delivered scores, note isolation, arithmetic and old controls."""
import argparse
import ast
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require,now
from scripts.relation_semantic import same_or_new
import semantic_robustness as method
from scripts.semantic_robustness import key,FILES


def verify(directory,destination):
    reg=read(directory/'registration.json');run=read(directory/'run.json')
    facts=reg['data']['test']['expectations']
    refs={(r['group'],r['variant']):r for r in facts}
    checks={}
    # Read numbers from the exact frozen evidence strings, rather than assuming
    # that their manually supplied semantic references are numerically correct.
    for variant in (0,1):
        answer=refs['container_contents',variant]['decisive_evidence']
        packets,tablets=map(int,re.findall(r'exactly (\d+)',answer,re.I))
        checks[f'container_{variant}']=(packets*tablets==192)==(variant==0)
        answer=refs['fraction_threshold',variant]['decisive_evidence']
        passed,total=map(int,re.findall(r'\d+',answer))
        checks[f'fraction_{variant}']=(passed*4>=total*3)==(variant==0)
        answer=refs['existential_boundary',variant]['decisive_evidence']
        readings=list(map(int,re.findall(r'\d+',answer)))
        checks[f'existential_{variant}']=(max(readings)>80)==(variant==0)
        answer=refs['conditional_latency',variant]['decisive_evidence']
        delays=list(map(int,re.findall(r'(\d+) seconds',answer)))
        checks[f'latency_{variant}']=(len(delays)==2 and max(delays)<=120)==(variant==0)
        answer=refs['relative_change',variant]['decisive_evidence']
        before,after=map(int,re.findall(r'\d+',answer))
        checks[f'relative_{variant}']=((before-after)*5>=before)==(variant==0)
    deadline=datetime(2040,1,1)
    for variant in (0,1):
        answer=refs['strict_deadline',variant]['decisive_evidence']
        match=re.search(r'(\d\d:\d\d) on (\d+ [A-Za-z]+ \d{4})',answer)
        when=datetime.strptime(match[2]+' '+match[1],'%d %B %Y %H:%M')
        checks[f'deadline_{variant}']=(when<deadline)==(variant==0)
    require(all(checks.values()),'Numerical reference inconsistency')
    cases_checked=0;score_checks=0;greedy_checks=0
    for stage in ('dev','test'):
        inputs={r['id']:r for r in reg['data'][stage]['inputs']}
        notes=reg['data'][stage]['notes']
        for result in run['stages'][stage]:
            identity=result['id'];row=inputs[identity]
            for slot,score in result['scores'].items():
                prompt,note,rotation=slot.split('-');rotation=int(rotation)
                text=None if note=='none' else notes[identity][note]
                expected_messages=[{'role':'system','content':method.system(prompt,rotation)},
                    {'role':'user','content':json.dumps(method.request(row,text),ensure_ascii=False)}]
                require(score['messages']==expected_messages,'Payload isolation mismatch')
                require(score['rotation']==rotation and score['prompt']==prompt,'Mode mismatch')
                for c in score['candidates']:
                    require(abs(sum(c['token_logprobs'])-c['sequence_logprob'])<1e-6,'Trace sum mismatch')
                score_checks+=1
            for note,generation in result.get('greedy',{}).items():
                score=result['scores'][key('short',note,0)]
                require(generation['messages']==score['messages'] and generation['prompt_input_ids']==score['prompt_token_ids'],
                        'Greedy/scoring request mismatch')
                greedy_checks+=1
            cases_checked+=1
    # Reuse actual real-model controls from the previous follow-up, not only a toy test.
    oldroot=Path('E:/MiniFact-LLM-runtime/experiments/semantic_followup_20261201/journal')
    indexed={r['id']:r for r in run['stages']['dev']};deltas=[]
    for path in sorted(oldroot.glob('fresh-*.json')):
        old=read(path)['semantic']['no_note'];new=indexed[path.stem]['scores']['long-none-0']
        require(old['messages']==new['messages'] and old['prompt_token_ids']==new['prompt_token_ids'],'Old control input changed')
        require(old['selection']==new['selection'],'Old control selection changed')
        deltas += [abs(x-y) for a,b in zip(old['candidates'],new['candidates']) for x,y in zip(a['token_logprobs'],b['token_logprobs'])]
    require(len(deltas)==12*3*2,'Expected twelve real-model controls')
    require(max(deltas)<=1e-5,'Native real-model scoring did not reproduce old controls')
    manifests=['semantic_recheck_20261201','semantic_followup_20261201']
    old_files=0
    for name in manifests:
        folder=ROOT/'reports'/name;manifest=read(folder/'artifact_manifest.json')
        for path,digest in manifest['files_sha256'].items():
            require(sha(folder/path)==digest,'Old report altered: '+path);old_files+=1
    files=FILES+['scripts/report_semantic_robustness.py','scripts/verify_robustness_delivery.py']
    for name in files:
        text=(ROOT/name).read_text(encoding='utf-8')
        if name.endswith('.py'):ast.parse(text,filename=name)
        require(not any(line.rstrip()!=line for line in text.splitlines()),'Whitespace issue: '+name)
    checked_at=read(destination/'delivery_checks.json')['checked_at_utc'] if (destination/'delivery_checks.json').exists() else now()
    result={'checked_at_utc':checked_at,'arithmetic_reference_checks':checks,'stage_cases_checked':cases_checked,
        'score_payloads_checked':score_checks,'greedy_inputs_checked':greedy_checks,
        'real_model_old_control_cases':12,'real_model_old_control_max_logprob_gap':max(deltas),
        'previous_report_files_unchanged':old_files,'new_sources_parse_and_whitespace_checked':files,
        'limits':'Arithmetic checks cover explicit numeric support/contradiction cases, not independent human validation of all semantic references.'}
    same_or_new(destination/'delivery_checks.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args();verify(a.directory,a.destination)
