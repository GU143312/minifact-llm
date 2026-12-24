"""Export separated semantic robustness results, keeping raw runtime artifacts on E:."""
import argparse
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require
from scripts.semantic_robustness import audit
from scripts.relation_semantic import same_or_new


def export(directory,destination):
    metrics=audit(directory);reg=read(directory/'registration.json')
    for name in ('registration.json','development_selection.json','metrics.json'):
        same_or_new(destination/name,read(directory/name))
        require(sha(destination/name)==sha(directory/name),'Export bytes differ')
    for name,value in reg['data']['test'].items():
        same_or_new(destination/('test_'+name+'.json'),value)
    lines=['# Evidence judgment and analyst-note robustness','',
       'Fixed long/short prompts x no/correct/wrong analyst note. Correct and wrong notes are authored interventions,',
       'not model-generated production analyses. Development reuses exposed samples; test uses new fictional contrasts.',
       'A default-mapping relation count does not measure extraction recall or qualifier retention.','']
    for stage in ('dev','test'):
        m=metrics['stages'][stage]
        lines += ['## '+('Exposed development' if stage=='dev' else 'New sample test'),'','| Prompt | Note | Supports | Contradicts | Unresolved |','|---|---|---:|---:|---:|']
        for prompt,a in m['arms'].items():
            for note in ('none','correct','wrong'):
                c=a[note]['by_class'];v=[f"{c[label]['correct']}/{c[label]['total']}" for label in ('supports','contradicts','unresolved')]
                lines.append('| '+prompt+' | '+note+' | '+' | '.join(v)+' |')
        lines += ['','### Misleading-note effects','','New-error denominators include only cases correct without a note. Directed errors additionally match the wrong note relation.',
            '', '| Prompt | Baseline correct | New errors | Directed new errors | Repaired baseline errors | Followed wrong note, all cases |',
            '|---|---:|---:|---:|---:|---:|']
        for prompt,a in m['arms'].items():
            i=a['interference'];base=i['baseline_correct_denominator'];all_n=i['all_cases_denominator']
            lines.append(f"| {prompt} | {base}/{all_n} | {i['new_errors']}/{base} | {i['directed_new_errors']}/{base} | {i['repaired_errors']} | {i['wrong_note_relation_followed_all']}/{all_n} |")
        p=m['short_vs_long_without_notes']
        lines += ['',f"Short versus long without notes: corrected {p['corrected']}, harmed {p['harmed']}, net {p['net_gain']:+d}.",'']
    test=metrics['stages']['test']
    lines += ['## Option-order stability','','| Prompt | Note | Three-way agreement | All three correct | Correct at rotations 0 / 1 / 2 |','|---|---|---:|---:|---|']
    for prompt,a in test['arms'].items():
        for note,o in a['order'].items():
            lines.append(f"| {prompt} | {note} | {o['agreement']}/{o['total']} | {o['all_rotation_correct']}/{o['total']} | {' / '.join(map(str,o['rotation_correct']))} |")
    lines += ['', '## Fixed acceptance checks','',f"Development selected: **{metrics['selected']}**. A gate pass is not an automatic production deployment.",'',
              '| Check | Passed |','|---|---|']
    for name,passed in metrics['acceptance_checks'].items():lines.append(f'| {name} | {passed} |')
    lines += ['', 'Exact fixed thresholds are in registration.json and docs/SEMANTIC_ROBUSTNESS_PROTOCOL.md.',
              f"Eligible for next news pilot: {metrics['eligible_for_next_news_pilot']}; production promotion: {metrics['production_promotion']}.",'',
              '## Group counts, default mapping','',
              '| Group | Long, no note | Short, no note | Short, correct note | Short, wrong note |','|---|---:|---:|---:|---:|']
    for group in test['arms']['short']['none']['by_group']:
        counts=[test['arms'][p][n]['by_group'][group] for p,n in [('long','none'),('short','none'),('short','correct'),('short','wrong')]]
        lines.append('| '+group+' | '+' | '.join(f"{c['correct']}/{c['total']}" for c in counts)+' |')
    lines += ['', '## Individual new cases','',
              '| Case | Expected | Wrong note expresses | Long no note | Short no note | Short correct note | Short wrong note |','|---|---|---|---|---|---|---|']
    for r in test['ledger']:
        values=[r['id'],r['expected'],r['wrong_relation']]+[r['predictions'][k] for k in ('long-none-0','short-none-0','short-correct-0','short-wrong-0')]
        lines.append('| '+' | '.join(values)+' |')
    lines += ['', 'Counts across rotations/notes reuse the same cases and are not independent sample sizes.',
              'Full statements, QA, references and note donor provenance are included in the test_*.json exports.',
              'Raw messages, prompt token IDs, candidate token logprobs and generations remain in the bound E: run.',
              'Earlier prefix-path numerical tolerance failure is retained; this report makes no truth-probability claim.','']
    path=destination/'RESULTS.md';text='\n'.join(lines)
    if path.exists():require(path.read_text(encoding='utf-8')==text,'Existing report differs')
    else:path.write_text(text,encoding='utf-8',newline='\n')
    print('Exported semantic robustness report to '+str(destination))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args();export(a.directory,a.destination)
