"""Recompute diagnostic tables from the saved outputs, without any inference or method selection."""
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
import argparse

from mechanism_study.cohort import REPORT, cohort, seal_edits
from mechanism_study.design import FOUR, propositions
from mechanism_study.history import DEFAULT, historic, immutable, table
from mechanism_study.quality import review_table
from next_eval.backend import payload
from next_eval.common import object_sha, read, require, sha

SUP,REF,NEI,FAIL='SUPPORTED','REFUTED','NOT_ENOUGH_INFO','FAIL'
LAB={'S':SUP,'R':REF,'I':NEI,'A':'AMBIGUOUS'}
ARMS=(*FOUR,'disabled','one','enabled')


def cnt(rows, key):
    return dict(sorted(Counter(x[key] for x in rows).items()))


def ratio(n,d):
    return n/d if d else None


def pair(rows, a, b, truth='gold', ids=False):
    groups={k:[] for k in ('both_correct','regressed','repaired','both_incorrect')}
    changed=0
    for row in rows:
        before,after=row[a]==row[truth],row[b]==row[truth]
        k=('both_correct' if after else 'regressed') if before else ('repaired' if after else 'both_incorrect')
        groups[k].append(row['id'])
        changed+=row[a]!=row[b]
    n=len(rows)
    result={k:len(v) for k,v in groups.items()}
    delta=result['repaired']-result['regressed']
    return dict(n=n,**result,net=delta,delta=ratio(delta,n),changed_verdict=changed,
                **({'ids':groups} if ids else {}))


def matrix(rows, truth, arm):
    return {label:cnt([r for r in rows if r[truth]==label],arm)
            for label in sorted({r[truth] for r in rows})}


def metrics(rows, key):
    out=cnt(rows,key)
    n=len(rows)
    ref=[r for r in rows if r['gold']==REF]
    sup=[r for r in rows if r['gold']==SUP]
    correct=sum(x[key]==x['gold'] for x in rows)
    return dict(n=n,correct=correct,accuracy=ratio(correct,n),support_n=len(sup),refute_n=len(ref),
                support_correct=sum(r[key]==SUP for r in sup),refute_correct=sum(r[key]==REF for r in ref),
                strict_false_negative=sum(r[key]==SUP for r in ref),
                missed_including_abstention=sum(r[key]!=REF for r in ref),
                false_positive=sum(r[key]==REF for r in sup),abstentions=out.get(NEI,0),
                failures=out.get(FAIL,0),binary_decisions=out.get(SUP,0)+out.get(REF,0),
                confusion=matrix(rows,'gold',key))


def evidence(rows, keys):
    clear=[r for r in rows if r['qa']!='AMBIGUOUS']
    out={}
    for k in keys:
        m=matrix(clear,'qa',k)
        out[k]=dict(n=len(clear),ambiguous=len(rows)-len(clear),confusion=m,
                    correct=sum(r[k]==r['qa'] for r in clear),
                    by_class={label:dict(correct=c.get(label,0),n=sum(c.values())) for label,c in m.items()},
                    failures=sum(r[k]==FAIL for r in clear))
    return out


def cost(records):
    return dict(calls=len(records),seconds=round(sum(x['seconds'] for x in records),6),
                input_tokens=sum(x['input_tokens'] for x in records),
                generated_tokens=sum(x['output_tokens'] for x in records),
                peak_cuda_bytes=max((x['peak'] for x in records),default=None))


def manifest(d,mode):
    path=d/mode
    done=read(path/'completed.json')
    require(done['session_sha256']==sha(path/'session.json') and
            read(path/'session.json')['registration_sha256']==sha(d/'registration.json'),'Session differs')
    calls=[]
    health=dict(zip(('H_numeric_before','H_text_before','H_numeric_after'),done['health']))
    require(len(health)==3 and all(x['exact_copy'] for x in health.values()),'Health not confirmed')
    for sid,res in {**health,**done['cases']}.items():
        for k,h in res['calls'].items():
            data=read(path/'journal'/sid/(k+'.json'))
            require(h==object_sha(data) and data['sid']==sid and data['key']==k,'Trace hash mismatch')
            g=data['generation']
            calls.append(dict(id=sid,call=k,role=data['role'],health=sid in health,
                 input_tokens=len(g['prompt_input_ids']),output_tokens=len(g['generated_token_ids']),
                 eos=g['ended_with_eos'],seconds=data['seconds'],peak=data['peak_bytes'],
                 messages_sha256=object_sha(g['messages']),input_sha256=object_sha(g['prompt_input_ids']),
                 output_sha256=object_sha(g['generated_token_ids']),generation_sha256=object_sha(g),record_sha256=h))
    require(len(calls)==len(list((path/'journal').rglob('*.json')))==done['stats']['tokenizer_replayed_calls'],
            'Call count differs')
    table(REPORT/(mode+'_calls.csv'),calls)
    return done['cases'],[c for c in calls if not c['health']]


def judge_group(checks):
    vals=set(c['raw_label'] for c in checks)
    if not vals:return 'absent'
    if len(vals)>1:return 'mixed'
    return next(iter(vals)) or 'invalid'


def audit_qa(d):
    verified=read(d/'qa_seal.json')
    qa_inputs={k:payload(v,'D') for k,v in cohort().items()}
    require(sha(REPORT/'qa_review.json')==verified['qa_sha256'] and
            object_sha(qa_inputs)==verified['input_sha256'],'QA data changed')
    qa=read(REPORT/'qa_review.json')['cases']
    require(set(qa)==set(qa_inputs) and all(x['label'] in LAB and x['reason'] and x['tag'] for x in qa.values()),
            'QA rows incomplete')
    return qa


def old_rows(d):
    _,_,rows,arms,truth=historic(d)
    q={r['id']:r for r in review_table(d) if r['mode']=='fp16'}
    ids={x['id']:k for k,x in cohort().items()}
    qa=audit_qa(d)
    output=[]
    for sid,s in arms.items():
        a=s['F']
        tags=q[sid]
        k=ids.get(sid,'')
        c=a['rounds'][0]['checks']
        review=a['calls'][-2]['generation']
        output.append(dict(id=sid,diagnostic=k,quality_ref=tags['key'],gold=truth[sid],
            qa=LAB[qa[k]['label']] if k else 'NOT_REVIEWED',direct=s['D']['verdict'],full=a['verdict'],
            quality=tags['source_quality'],identical=tags['identical'],tags=tags['tags'],
            detector_issue=tags['identifiable_issue'],error=tags['error'],rejected=tags['rejected'],
            checks=len(c),check_group=judge_group(c),first_labels='|'.join(v['raw_label'] or 'INVALID' for v in c),
            feedback_sentinel=review['ended_with_eos'] and review['raw_response'].strip().rstrip('.!').upper()=='NO_ISSUE',
            feedback_used=a['rounds'][0]['feedback_used'],
            check_seconds=sum(x.get('elapsed_seconds',0) for x in a['calls']) or None))
    return output


def group_detail(rows, attr, a='direct',b='full'):
    return {(str(g).lower() if isinstance(g,bool) else g):dict(pair(sub,a,b),baseline=cnt(sub,a),final=cnt(sub,b),
                   errors={y:pair([r for r in sub if r['gold']==y],a,b) for y in (SUP,REF)})
            for g in sorted({r[attr] for r in rows}) if (sub:=[r for r in rows if r[attr]==g])}


def review_evidence(rows,a,b):
    changes=[r for r in rows if (r[a]==r['gold'])!=(r[b]==r['gold'])]
    lost=[r for r in changes if r[a]==r['gold']]
    gains=[r for r in changes if r[b]==r['gold']]
    return dict(scores=evidence(rows,(a,b)),
        by_gold=matrix(rows,'gold','qa'),regression_qa=matrix(lost,b,'qa'),repair_qa=matrix(gains,a,'qa'),
        relation_delta=pair([r for r in rows if r['qa']!='AMBIGUOUS'],a,b,'qa'),
        regression_qa_correct=sum(r[b]==r['qa'] for r in lost),
        regression_qa_incorrect=sum(r[b]!=r['qa'] and r['qa']!='AMBIGUOUS' for r in lost),
        regression_qa_ambiguous=sum(r['qa']=='AMBIGUOUS' for r in lost),
        repair_qa_correct=sum(r[b]==r['qa'] for r in gains))


def historic_report(d=DEFAULT):
    from next_eval.metrics import paired_interval
    rows=old_rows(d)
    selected=[r for r in rows if r['diagnostic']]
    table(REPORT/'history_reviewed.csv',rows)
    old=pair(rows,'direct','full')
    require(len(selected)==102 and old['regressed']==44 and old['repaired']==18, 'Bad pair count')
    g=[{'id':x['id'],'label':x['gold']} for x in rows]
    pred=lambda k:[{'id':x['id'],'verdict':x[k]} for x in rows]
    ci=paired_interval(g,pred('direct'),pred('full'))
    exact_p=min(1.,2*sum(comb(62,x) for x in range(19))/2**62)
    s=dict(n=200,arms={k:metrics(rows,k) for k in ('direct','full')},pair=old,
        paired_class_bootstrap=ci,descriptive_exact_mcnemar_p=exact_p,
        by_gold=group_detail(rows,'gold'),by_quality=group_detail(rows,'quality'),
        by_identity=group_detail(rows,'identical'),by_checks=group_detail(rows,'check_group'),
        verdict_switches={g:matrix([r for r in rows if r['gold']==g],'direct','full') for g in (SUP,REF)},
        diagnostic_only=review_evidence(selected,'direct','full'),
        no_issue=sum(r['feedback_sentinel'] for r in rows),used=sum(r['feedback_used'] for r in rows),
        visible_issue=sum(r['detector_issue'] for r in rows),empty=sum(r['quality']=='empty' for r in rows))
    immutable(REPORT/'history_scored.json',s)
    return s


def bf16_report(d=DEFAULT):
    cases,calls=manifest(d,'bf16')
    _,_,_,historical,truth=historic(d)
    qa=audit_qa(d)
    quality={r['key']:r for r in review_table(d) if r['mode']=='bf16'}
    checked=seal_edits(d)
    rows=[]
    actual=defaultdict(list)
    feedback=[]
    prompts=defaultdict(set)
    for c in calls:
        actual[c['id'],c['call']].append(c)
        if c['role']=='decision':
            prompts[(c['id'],c['input_sha256'])].add(c['output_sha256'])
    require(len(cases)==102,'Incomplete four-arm run')
    for k,x in cohort().items():
        sid=x['id']
        item=cases[k]
        q=quality[k]
        r1=item['rounds'][0]
        auto=propositions(r1['extraction'])
        require(object_sha(auto)==q['propositions_sha256'] and bool(auto)!=item['auto_failure']
                and (not auto)==item['plus_fallback'] and bool(actual[k,'auto'])==bool(auto),'Wrong fallback')
        for a in ARMS:
            require(len(actual[k,a])==int(a!='auto' or bool(auto)),'Arm not executed')
        labels={a:item['verdicts'][a] or FAIL for a in ARMS}
        g=truth[sid]
        row=dict(id=sid,key=k,gold=g,qa=LAB[qa[k]['label']],qa_type=qa[k]['tag'],
            **labels,auto_failure=not auto,plus_fallback=not auto,quality=q['source_quality'],tags=q['tags'],
            identical=q['identical'],error=q['error'],rejected=q['rejected'],
            source_edit=checked[k]['propositions']!=[x['text']],check_group=judge_group(r1['checks']),
            steps=len(item['rounds']),revision=r1['feedback_used'],order='|'.join(item['order']))
        row['auto_harm_restored']=bool(auto) and labels['direct']==g and labels['auto']!=g and labels['checked']==g
        row['strong_loss']=row['auto_harm_restored'] and row['quality']=='material'
        row['all_wrong']=bool(auto) and all(labels[a]!=g for a in FOUR)
        row['all_wrong_qa_context']=('ambiguous' if row['qa']=='AMBIGUOUS' else
            'matches_benchmark' if row['qa']==g else 'different_target') if row['all_wrong'] else ''
        rows.append(row)
        a,b=item['rounds'][0],item['rounds'][-1]
        fkey=next(z for z in item['calls'] if z.startswith('r1_') and z.endswith('_feedback'))
        response=read(d/'bf16/journal'/k/(fkey+'.json'))['generation']
        flag=a['feedback'] is not None
        sentinel=response['ended_with_eos'] and response['raw_response'].strip().rstrip('.!').upper()=='NO_ISSUE'
        require(flag==a['feedback_used']==(len(item['rounds'])>1),'Invalid feedback routing')
        feedback.append(dict(key=k,id=sid,quality=q['source_quality'],identifiable=q['identifiable_issue'],
            empty=not auto,trigger=flag,sentinel=sentinel,invalid=not flag and not sentinel,
            generated_again=len(item['rounds'])>1,raw_changed=a['extraction']['raw_items']!=b['extraction']['raw_items'],
            propositions_changed=auto!=propositions(b['extraction']),
            disabled=labels['disabled'],one=labels['one'],enabled=labels['enabled'],gold=g,
            feedback_seconds=actual[k,fkey][0]['seconds']))
    table(REPORT/'four_way_102.csv',rows)
    table(REPORT/'feedback_102.csv',feedback)
    eligible=[r for r in rows if not r['auto_failure']]
    both=[r for r in eligible if all(r[a]!=FAIL for a in FOUR)]
    def arm_stats(items):
        return dict(n=len(items),arms={a:metrics(items,a) for a in ARMS},
            pairs={a+'_to_'+b:pair(items,a,b) for a,b in (('direct','auto'),('direct','checked'),
                ('direct','plus'),('direct','enabled'),('auto','checked'),('auto','plus'),
                ('plus','enabled'),('disabled','enabled'),('one','enabled'))},
            evidence=evidence(items,ARMS))
    def include(arm,key):
        if key==arm:return True
        if arm in ('auto','plus'):return key=='r1_00_extract'
        if arm in ('one','enabled','disabled'):
            return ((key.startswith('r1_') and (arm!='disabled' or not key.endswith('_feedback'))) or
                    (arm=='enabled' and key.startswith('r2_')))
        return False
    actionable=[f for f in feedback if f['trigger']]
    missed=[f for f in feedback if not f['trigger'] and f['identifiable']]
    result=dict(full=arm_stats(rows),nonempty=arm_stats(eligible),executed=arm_stats(both),
        physical_cost=cost(calls),attributed_cost={a:cost([c for c in calls if include(a,c['call'])]) for a in ARMS},
        by_role={k:cost([c for c in calls if c['role']==k]) for k in sorted({c['role'] for c in calls})},
        input_hash_checks=dict(terminal_calls=sum(c['role']=='decision' for c in calls),unique_by_case=len(prompts),
            identical_input_different_tokens=sum(len(x)>1 for x in prompts.values())),
        quality=cnt(rows,'quality'),auto_failures=len(rows)-len(eligible),plus_fallbacks=sum(r['plus_fallback'] for r in rows),
        errors=cnt(rows,'error'),rejected=sum(r['rejected'] for r in rows),
        same_as_direct=sum(r['identical'] for r in rows),checked_edited=sum(r['source_edit'] for r in rows),
        edited_only=pair([r for r in rows if r['source_edit']],'direct','checked'),
        auto_harm_restored=[r['key'] for r in rows if r['auto_harm_restored']],
        strong_loss=[r['key'] for r in rows if r['strong_loss']],
        auto_vs_direct_by_quality=group_detail(eligible,'quality','direct','auto'),
        full_vs_direct_by_quality=group_detail(rows,'quality','direct','enabled'),
        all_wrong=cnt([r for r in rows if r['all_wrong']],'all_wrong_qa_context'),
        all_wrong_ids=[r['key'] for r in rows if r['all_wrong']],
        agreement_on_identical=pair([r for r in rows if r['identical']],'direct','auto'),
        fallback_equality=pair([r for r in rows if r['plus_fallback']],'direct','plus'),
        auto_recovered_by_plus=sum(r['auto']!=r['gold'] and r['plus']==r['gold'] for r in eligible),
        feedback=dict(no_issue=sum(f['sentinel'] for f in feedback),trigger=len(actionable),
            empty=sum(f['empty'] for f in feedback),invalid=sum(f['invalid'] for f in feedback),
            identifiable=sum(f['identifiable'] for f in feedback),missed=len(missed),
            changed_raw=sum(f['raw_changed'] for f in feedback),changed_props=sum(f['propositions_changed'] for f in feedback),
            triggered_pair=pair(actionable,'one','enabled'),flags_requiring_review=[f['key'] for f in actionable],
            false_alarms=0 if not actionable else None,confirmed_detections=0 if not actionable else None,
            human_confirmation=None),
        direct_enabled_qa=review_evidence(rows,'direct','enabled'),
        benchmark_unchanged=True,formal_human_metrics=None)
    immutable(REPORT/'four_way_scored.json',result)
    return result


if __name__=='__main__':
    old=historic_report()
    current=bf16_report()
    print("Historic D/F:",old['pair'])
    print("Four-arm:",{k:s['correct'] for k,s in current['full']['arms'].items()})
    print("Comparable:",current['executed']['n'],"strong clues:",current['strong_loss'])
