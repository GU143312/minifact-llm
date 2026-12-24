"""Publish compact evidence for all four model/format cells, with no winner selection."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require
from scripts.model_format import audit as original_audit
from scripts.relation_semantic import same_or_new


def export(directory,destination):
    reg=read(directory/'registration.json')
    if reg['version']=='model-format-bf16-amendment-v1':
        from scripts.model_format_bf16 import audit
    else:audit=original_audit
    m=audit(directory);reg=read(directory/'registration.json')
    for name in ('registration.json','metrics.json'):
        same_or_new(destination/name,read(directory/name))
        require(sha(destination/name)==sha(directory/name),'Export bytes differ')
    same_or_new(destination/'inputs.json',reg['inputs'])
    same_or_new(destination/'expectations.json',reg['expectations'])
    same_or_new(destination/'tokenizer_preflight.json',read(directory/'tokenizer_preflight.json'))
    for model in ('3b','7b'):
        same_or_new(destination/(model+'_session.json'),read(directory/model/'session.json'))
    same_or_new(destination/'three_b_bridge.json',read(directory/'3b/bridge.json'))
    same_or_new(destination/'seven_b_file_checks.json',read(directory/'7b/official_file_checks.json'))
    if 'amendment' in reg:
        parent=Path(reg['amendment']['parent_directory'])
        for source in reg['amendment']['parent_evidence_sha256']:
            require(sha(parent/source)==reg['amendment']['parent_evidence_sha256'][source],'Parent evidence changed')
        for source in ('7b/failure.json','seven_b_neutral_numeric_diagnostic.json','seven_b_bf16_neutral_preflight.json'):
            same_or_new(destination/'runtime_amendment'/Path(source).name,read(parent/source))
        from scripts.model_format import cell_metrics,paired_effect
        prior=read(parent/'3b/run.json')
        same_or_new(destination/'runtime_amendment/three_b_fp16_cells.json',{
            'scope':'Earlier FP16 attempt, excluded from the primary BF16 comparison',
            'parent_registration_sha256':sha(parent/'registration.json'),
            'run_sha256':sha(parent/'3b/run.json'),
            'cells':{f:cell_metrics(prior['results'],reg['expectations'],f) for f in ('letters','semantic')}})
        old={r['id']:r for r in prior['results']};current={r['id']:r for r in read(directory/'3b/run.json')['results']}
        precision_ledger=[{'id':r['id'],'expected':r['relation'],'predictions':{
            precision+'-'+form:records[r['id']]['calls'][form+'-0']['relation']
            for precision,records in (('fp16',old),('bf16',current)) for form in ('letters','semantic')}}
            for r in reg['expectations'] if r['kind']=='primary']
        same_or_new(destination/'runtime_amendment/three_b_precision_sensitivity.json',{
            'scope':'Post-hoc descriptive FP16-to-BF16 comparison on identical 3B inputs; not a pre-registered fifth primary cell or independent replication.',
            'effects':{form:paired_effect(precision_ledger,'bf16-'+form,'fp16-'+form) for form in ('letters','semantic')},
            'ledger':precision_ledger})
    raw=[]
    for model in ('3b','7b'):
        for r in read(directory/model/'run.json')['results']:
            raw.append({'model':model,'id':r['id'],'calls':{k:{'raw_response':v['generation']['raw_response'],
                'relation':v['relation'],'ended_with_eos':v['generation']['ended_with_eos'],
                'tokens':len(v['generation']['generated_token_ids']),'seconds':v['elapsed_seconds']}
                for k,v in r['calls'].items()}})
    same_or_new(destination/'predictions.json',raw)
    lines=['# Model x answer-format comparison','',
        'Primary comparison precision: '+reg['models']['3b']['dtype']+' for BOTH models.',
        'Runtime amendment and prior exposure: '+reg.get('amendment',{}).get('exposure','Original registration.'),
        'Primary: 36 new synthetic cases, 12 per class. Separate anchors: 9. Actual greedy outputs, strict EOS-ended parsing.',
        'The two formats share all prompt text except option labels. No analyst notes or hidden references are supplied.',
        'Changing model compares two specific checkpoints; it does not isolate parameter count as a sole cause.','',
        '## Default-order primary results','',
        '| Model / format | Supports | Contradicts | Unresolved | Correct | Valid |','|---|---:|---:|---:|---:|---:|']
    for name,c in m['cells'].items():
        counts=[f"{c['by_class'][r]['correct']}/{c['by_class'][r]['total']}" for r in ('supports','contradicts','unresolved')]
        lines.append('| '+name+' | '+' | '.join(counts)+f" | {c['correct']}/36 | {c['valid']}/36 |")
    lines += ['', '## Order and elementary anchors','',
        '| Model / format | Order agreement | All orders correct | Correct per rotation 0 / 1 / 2 | Anchors | Invalid across all calls |',
        '|---|---:|---:|---|---:|---:|']
    for name,c in m['cells'].items():
        lines.append(f"| {name} | {c['order_agreement']}/36 | {c['all_orders_correct']}/36 | {' / '.join(map(str,c['rotation_correct']))} | {c['anchors_correct']}/9 | {c['invalid_all_calls']}/{c['actual_generation_calls']} |")
    lines += ['', '## Default-order results by contrast group', '',
        '| Group, three cases each | 3B letters | 3B semantic | 7B letters | 7B semantic |',
        '|---|---:|---:|---:|---:|']
    names=('3b-letters','3b-semantic','7b-letters','7b-semantic')
    for group in m['cells']['3b-letters']['by_group']:
        lines.append('| '+group+' | '+' | '.join(str(m['cells'][n]['by_group'][group]['correct'])+'/3' for n in names)+' |')
    lines += ['', '## Default-order answer distribution', '',
        '| Cell | Predicts support | Predicts contradiction | Predicts insufficient evidence | Invalid |',
        '|---|---:|---:|---:|---:|']
    for name in names:
        counts=[sum(r['predictions'][name]==relation for r in m['ledger']) for relation in ('supports','contradicts','unresolved',None)]
        lines.append('| '+name+' | '+' | '.join(map(str,counts))+' |')
    lines += ['', '## Paired format and checkpoint effects','',
        '| Comparison | Corrected | Harmed | Net correct | Difference, percentage points | Exploratory group-bootstrap 95% interval |',
        '|---|---:|---:|---:|---:|---|']
    for name,e in m['effects'].items():
        ci=m['group_bootstrap_95_percentile_pp'][name]
        lines.append(f"| {name} | {e['corrected']} | {e['harmed']} | {e['net_correct']:+d} | {e['percentage_points']:+.2f} | [{ci['lower']:+.2f}, {ci['upper']:+.2f}] |")
    ci=m['group_bootstrap_95_percentile_pp']['interaction']
    lines += ['',f"Interaction = format effect at 7B minus format effect at 3B: {m['interaction_percentage_points']:+.2f} percentage points; exploratory interval [{ci['lower']:+.2f}, {ci['upper']:+.2f}].",
        'Intervals resample twelve three-case groups jointly across all four cells. They are exploratory, with no multiple-comparison correction.',
        'A zero interaction does not prove the factors never interact; small synthetic samples limit inference.','',
        '## Fixed effect flags','', '| Effect | Net gain >= 6 | No class regression |','|---|---|---|']
    for name,c in m['effect_checks'].items():lines.append(f"| {name} | {c['net_gain_at_least_six']} | {c['no_class_regression']} |")
    lines += ['', '## Cell screening gates','',
        '| Cell | Each class >= 10/12 | Valid >= 35/36 | Agreement >= 33/36 | All orders >= 30/36 | Anchors 9/9 |',
        '|---|---|---|---|---|---|']
    for name,c in m['screening_checks'].items():
        lines.append('| '+name+' | '+' | '.join(str(c[k]) for k in ('each_class','valid_primary','order_agreement','all_orders_correct','anchors'))+' |')
    lines += ['', '## Local resource records','',
        '| Cell | Generation calls | Generated tokens, including EOS | Elapsed seconds |','|---|---:|---:|---:|']
    for name,c in m['cells'].items():lines.append(f"| {name} | {c['actual_generation_calls']} | {c['generated_tokens']} | {c['elapsed_seconds']:.1f} |")
    lines += ['', 'Different device placement, background load and label token lengths prevent treating these times as a controlled speed benchmark.',
        'Full precision, placement and generation settings are recorded in the session files. Logprobs are not truth probabilities.','',
        '## Default-order case ledger','',
        '| Case | Expected | 3B letters | 3B semantic | 7B letters | 7B semantic |','|---|---|---|---|---|---|']
    for r in m['ledger']:
        lines.append('| '+' | '.join([r['id'],r['expected']]+[str(r['predictions'][k]) for k in ('3b-letters','3b-semantic','7b-letters','7b-semantic')])+' |')
    lines += ['', 'Invalid responses are preserved as null in the machine-readable predictions. Raw decoded answers for all rotations and anchors are in predictions.json.',
        'References are Agent-authored, not independently human-validated. This is not a news accuracy or extraction-quality result.',
        'No production method was promoted by this study.','']
    if 'amendment' in reg:
        lines += ['## Runtime amendment', '',reg['amendment']['reason'],reg['amendment']['decision_basis'],
            reg['amendment']['comparison'],reg['amendment']['bridge'],
            'Initial failure and neutral probes are retained in runtime_amendment/. Earlier FP16 3B outcomes are descriptive only.',
            'A successful BF16 run does not resolve the earlier prefix-path numerical tolerance failure.', '']
    path=destination/'RESULTS.md';text='\n'.join(lines)
    if path.exists():require(path.read_text(encoding='utf-8')==text,'Report differs')
    else:path.write_text(text,encoding='utf-8',newline='\n')
    print('Exported '+str(destination))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--destination',required=True,type=Path)
    a=p.parse_args();export(a.directory,a.destination)
