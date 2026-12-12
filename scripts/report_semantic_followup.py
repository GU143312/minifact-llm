"""Export compact, traceable diagnostic evidence without altering previous reports."""
import argparse
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read, sha, write_new, require
from scripts.semantic_followup import audit, FRESH
from scripts.relation_semantic import same_or_new


def export(directory,destination):
    metrics=audit(directory)
    run=read(directory/'run.json')
    for name in ('registration.json','metrics.json'):
        same_or_new(destination/name,read(directory/name))
        require(sha(destination/name)==sha(directory/name),'Export bytes differ')
    evidence=[]
    rows={r['id']:r for r in read(FRESH/'registration.json')['inputs']}
    for r in run['results']:
        value={'key':r['spec']['key'],'stored_choice':r['stored_choice'],'numeric':r['numeric']}
        if 'semantic' in r:
            s=r['semantic']; case_id=r['spec']['id']
            value['semantic']={'input':rows[case_id],
                'analysis':read(FRESH/'journal'/case_id/'analysis.json')['generation']['raw_response'],
                'greedy_response':s['greedy']['raw_response'],
                'readbacks':{v:g['raw_response'] for v,g in s['readbacks'].items()},
                'no_note_selection':s['no_note']['selection'],
                'no_note_candidates':s['no_note']['candidates']}
        evidence.append(value)
    same_or_new(destination/'diagnostic_evidence.json',evidence)
    lines=['# Numerical and semantic follow-up evidence','',
        'Post-hoc diagnosis of selected exposed samples; not a new test-set accuracy estimate.',
        'No previous source, fixture, tolerance or result has been replaced.','',
        '## Numerical paths','',
        '| Prompt | Repeat max Δ | Same-input keep1/2 Δ | Prefix/appended native Δ | Same keep2 Δ | FP32-head Δ | Choices native / FP32 / first |',
        '|---|---:|---:|---:|---:|---:|---|']
    for r in run['results']:
        n=r['numeric']; c=n['choices']
        repeat=max(x['native_vs_stored_max_abs'] for x in n['candidates'])
        lines.append(f"| {r['spec']['key']} | {repeat:.8f} | {n['same_input_keep1_vs_keep2_gap']:.8f} | {n['prefix_vs_appended_native_gap']:.8f} | {n['prefix_vs_appended_same_keep2_gap']:.8f} | {n['prefix_vs_appended_fp32_head_gap']:.8f} | {c['native_complete']} / {c['fp32_head_complete']} / {c['native_first_token_only']} |")
    lines += ['', 'Δ is the maximum absolute difference in candidate-token full-vocabulary log probability (nats).',
              'FP32-head means only the output projection uses FP32 arithmetic, on existing FP16 values.',
              'The decoder and model weights remain FP16. Original 0.1-nat criterion is unchanged.',
              '', '## Fixed hidden vector, varying projection row count','',
              '| Prompt | Native 1/2 Δ | Native 1/16 Δ | FP32 chunk-size Δ |','|---|---:|---:|---:|']
    for r in run['results']:
        n=r['numeric']
        if n['detailed']:
            h=n['fixed_hidden_head_shape']
            lines.append(f"| {r['spec']['key']} | {h['native_1_vs_2_gap']:.8f} | {h['native_1_vs_16_gap']:.8f} | {n['fp32_chunk_size_gap']:.8f} |")
    lines += ['', '## Per-class diagnostic counts','',
              '| Task | Supports | Contradicts | Unresolved |','|---|---:|---:|---:|']
    for arm,counts in metrics['semantic']['class_counts'].items():
        values=[f"{counts[c]['correct']}/{counts[c]['total']}" for c in ('supports','contradicts','unresolved')]
        lines.append('| '+arm+' | '+' | '.join(values)+' |')
    lines += ['', 'Read-back measures the relation expressed by an analyst note. For these selected cases,',
              'the prior Agent interpretation agrees with the expected evidence relation. This is a different',
              'task from checking evidence, with a shorter prompt, and is not a controlled test of label vocabulary alone.',
              '', '## Individual semantic cases','',
              '| Case | Expected | Original G | Same-prompt greedy | No analyst note | Read-back ABC | Read-back words |',
              '|---|---|---|---|---|---|---|']
    for r in metrics['ledger']:
        lines.append('| '+' | '.join(str(r[k]) for k in ('id','expected','original','greedy','no_note','readback_letter','readback_word'))+' |')
    lines += ['', '## Raw analyst notes and responses','']
    for r in evidence:
        if 'semantic' not in r: continue
        s=r['semantic']
        lines += ['### '+r['key'],'',s['input']['text'],'',
                  'Evidence QA: '+str(s['input']['evidence']),'',
                  'Analyst note (verbatim):','', '> '+s['analysis'].replace('\n','\n> '),'',
                  f"Same-prompt greedy: `{s['greedy_response']}`; read-back ABC: `{s['readbacks']['letter']}`; read-back words: `{s['readbacks']['word']}`.",'']
    path=destination/'EVIDENCE.md'
    content='\n'.join(lines)+'\n'
    if path.exists(): require(path.read_text(encoding='utf-8')==content,'Existing evidence report differs')
    else: path.write_text(content,encoding='utf-8',newline='\n')
    print(f'Exported {len(evidence)} diagnostic records to {destination}')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args()
    export(a.directory,a.destination)
