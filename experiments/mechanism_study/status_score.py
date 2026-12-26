"""Summarize the pre-specified post hoc status probes. Do not rank or select a variant."""
from collections import Counter, defaultdict
import csv

from mechanism_study.history import DEFAULT, immutable, table
from mechanism_study.cohort import REPORT
from mechanism_study.score import FAIL, SUP, REF, metrics, pair, cost, matrix
from mechanism_study.status_probe import TESTS
from next_eval.common import object_sha, read, require, sha


def answer_counts(rows):
    losses=[r for r in rows if r['outcome']=='regression']
    repairs=[r for r in rows if r['outcome']=='repair']
    def condition(k):
        parent='extract' if k=='both_no_checks' else 'original'
        return dict(summary=metrics(rows,k),parent=parent,paired=pair(rows,parent,k),moves=matrix(rows,parent,k),
                    harmed_by_gold={g:pair([x for x in rows if x['gold']==g],parent,k) for g in (SUP,REF)},
                    historical_losses_recovered=sum(r[k]==r['gold'] for r in losses),
                    historical_repairs_lost=sum(r[k]!=r['gold'] for r in repairs))
    counts={k:sum(r[k]==r['gold'] for r in rows) for k in TESTS}
    o,p,s,b=[counts[k] for k in TESTS[:4]]
    return dict(n=len(rows),regressions=len(losses),repairs=len(repairs),correct=counts,
                changes={k:condition(k) for k in TESTS},interaction=b-p-s+o,
                proposition_average=((p-o)+(b-s))/2,semantic_average=((s-o)+(b-p))/2,
                same_direction_vs_placeholder=sum(r['both']==r['placeholder']!=r['original'] for r in rows),
                verified_for_both_sensitivities=sum(r['both']==r['placeholder']!=r['original']==r['caution'] for r in rows))


def run(d=DEFAULT):
    path=d/'status'
    reg=read(path/'registration.json')
    old=read(d/'fp16/completed.json')
    done=read(path/'completed.json')
    require(reg['parent_sha256']==object_sha(old) and sha(path/'session.json')==done['session_sha256']
        and read(path/'session.json')['registration_sha256']==object_sha(reg)
        and len(done['cases'])==156 and len(done['health'])==3 and all(x['exact_copy'] for x in done['health']),
        'Wrong status parent or health')
    with (REPORT/'interventions_200.csv').open(encoding='utf-8-sig',newline='') as stream:
        by={r['id']:r for r in csv.DictReader(stream)}
    calls,rows=[],[]
    health=dict(zip(('H_numeric_before','H_text_before','H_numeric_after'),done['health']))
    for sid,c in {**health,**done['cases']}.items():
        is_health=sid in health
        if not is_health:
            p=by[sid]
            require(set(c['calls'])==set(TESTS) and p['full']==c['verdicts']['original'] and
                    int(p['checks_n'])>0,'Status control or calls differ')
            rows.append(dict(id=sid,key=p['key'],gold=p['gold'],direct=p['direct'],outcome=p['outcome'],
                        quality=p['quality'],identity=p['identical'],extract=p['extract'],
                        **{k:c['verdicts'][k] or FAIL for k in TESTS}))
        for k,sig in c['calls'].items():
            rec=read(path/'journal'/sid/(k+'.json'))
            require(sig==object_sha(rec),'Probe call changed')
            g=rec['generation']
            parent='extract' if k=='both_no_checks' else 'full'
            if not is_health:
                base=read(d/'fp16/journal'/sid/(parent+'.json'))['generation']
                size=len(base['prompt_input_ids'])
                require(size==len(g['prompt_input_ids']), 'Token count mismatch')
                changed=sum(a!=b for a,b in zip(base['prompt_input_ids'],g['prompt_input_ids']))
                require((changed==0)==(k=='original'),'No effect on input IDs')
            else:size=changed=None
            calls.append(dict(id=sid,call=k,role=rec['role'],health=is_health,
                input_tokens=len(g['prompt_input_ids']),output_tokens=len(g['generated_token_ids']),
                parent_tokens=size,different_positions=changed,seconds=rec['seconds'],peak=rec['peak_bytes'],
                eos=g['ended_with_eos'],messages_sha256=object_sha(g['messages']),
                input_sha256=object_sha(g['prompt_input_ids']),output_sha256=object_sha(g['generated_token_ids']),
                generation_sha256=object_sha(g),record_sha256=sig))
    require(len(calls)==1095 and all(c['eos'] for c in calls),'Incomplete calls')
    result=dict(scope=reg['scope'],counts=answer_counts(rows),
                exact_source=answer_counts([r for r in rows if r['identity']=='True']),
                outcomes={k:answer_counts([r for r in rows if r['outcome']==k])['correct']
                         for k in ('both_right','both_wrong','repair','regression')},
                cost=cost([c for c in calls if not c['health']]),formal_human_semantics=None)
    table(REPORT/'status_calls.csv',calls)
    table(REPORT/'status_156.csv',rows)
    immutable(REPORT/'status_registration.json',reg)
    immutable(REPORT/'status_scored.json',result)
    return result


if __name__=='__main__':
    r=run()
    print(r['counts']['correct'])
    print(r['exact_source']['correct'])
    for k,s in r['counts']['changes'].items():
        print(k,s['paired'],s['summary']['abstentions'],s['historical_losses_recovered'])
