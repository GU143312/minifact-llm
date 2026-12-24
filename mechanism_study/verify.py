"""Independent recalculation using the compact files. No model, QA annotation originals or GPU."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import json
import math
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/mechanism_20261213'


def check(v,m):
    if not v: raise ValueError(m)


def read(name):
    return json.loads((OUT/name).read_bytes())


def load(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def digest(v):
    return hashlib.sha256((json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()).hexdigest()


def pairs(rows,a,b):
    c=Counter((r[a]==r['gold'],r[b]==r['gold']) for r in rows)
    return [c[True,True],c[True,False],c[False,True],c[False,False]]


def check_pair(rows,a,b,summary):
    counts=pairs(rows,a,b)
    check(counts==[summary[k] for k in ['both_correct','regressed','repaired','both_incorrect']],a+' vs '+b)
    check(len(rows)==summary['n'] and counts[2]-counts[1]==summary['net'],'Bad delta')
    check(sum(x[a]!=x[b] for x in rows)==summary['changed_verdict'],'Bad changed count')


def check_counts(rows,key,s):
    sup,ref='SUPPORTED','REFUTED'
    c=Counter((r['gold'],r[key]) for r in rows)
    n=len(rows)
    checks=dict(n=n,correct=c[sup,sup]+c[ref,ref],support_correct=c[sup,sup],refute_correct=c[ref,ref],
                strict_false_negative=c[ref,sup],false_positive=c[sup,ref],
                missed_including_abstention=sum(r['gold']==ref for r in rows)-c[ref,ref],
                abstentions=sum(r[key]=='NOT_ENOUGH_INFO' for r in rows),
                failures=sum(r[key]=='FAIL' for r in rows),
                binary_decisions=sum(r[key] in (sup,ref) for r in rows))
    check(all(s[k]==v for k,v in checks.items()) and math.isclose(s['accuracy'],checks['correct']/n),
          'Wrong binary metrics '+key)


def check_relations(rows,summary):
    clear=[r for r in rows if r['qa']!='AMBIGUOUS']
    for arm,m in summary.items():
        matrix={k:dict(Counter(r[arm] for r in clear if r['qa']==k)) for k in set(r['qa'] for r in clear)}
        check(matrix==m['confusion'] and len(clear)==m['n'] and m['ambiguous']==len(rows)-len(clear)
              and sum(r['qa']==r[arm] for r in clear)==m['correct'],'QA confusion '+arm)


def calls(mode,n):
    data=load(mode+'_calls.csv')
    check(len(data)==n and len(set((r['id'],r['call']) for r in data))==n,'Call keys differ')
    check(sum(r['health']=='True' for r in data)==3 and all(r['eos']=='True' for r in data),'Health/EOS')
    by_id=defaultdict(dict)
    digests=defaultdict(set)
    for r in data:
        for k in ('messages_sha256','input_sha256','output_sha256','generation_sha256','record_sha256'):
            check(len(r[k])==64 and int(r[k],16)>=0,'Wrong digest')
        check(float(r['seconds'])>0 and int(r['peak'])>0,'Invalid cost')
        digests[r['input_sha256']].add(r['output_sha256'])
        if r['health']=='False':by_id[r['id']][r['call']]=r
    check(all(len(x)==1 for x in digests.values()),'Identical prompts gave different tokens')
    return by_id


def recompute():
    original=json.loads((ROOT/'reports/next_eval_news_20261129.metrics.json').read_bytes())['case_ledger']
    raw={x['id']:x for x in original}
    hist=load('history_reviewed.csv')
    check(len(hist)==len(raw)==len({r['id'] for r in hist})==200,'History size')
    for row in hist:
        h=raw[row['id']]
        check(row['gold']==h['whole_sample_gold'] and row['direct']==h['arms']['D']['verdict']
            and row['full']==h['arms']['F']['verdict']==h['arms']['E']['verdict'],'Historical verdict')
    check(pairs(hist,'direct','full')==[100,44,18,38],'Historical primary result')
    h=read('history_scored.json')
    check_pair(hist,'direct','full',h['pair'])
    for k,v in h['arms'].items():check_counts(hist,k,v)
    diag={r['diagnostic']:r for r in hist if r['diagnostic']}
    check(len(diag)==102 and pairs(list(diag.values()),'direct','full')==[20,44,18,20],'Sampling')
    check_relations(list(diag.values()),h['diagnostic_only']['scores'])
    review=read('qa_review.json')['cases']
    check(set(review)==set(diag),'QA coverage')
    labs={'I':'NOT_ENOUGH_INFO','S':'SUPPORTED','R':'REFUTED','A':'AMBIGUOUS'}
    check(all(labs[v['label']]==diag[k]['qa'] for k,v in review.items()),'QA mapping')
    quality=load('extraction_302.csv')
    check(len(quality)==len({r['key'] for r in quality})==302,'Quality coverage')
    m=load('alignment_map.csv')
    check(len(m)==120 and len({r['sample_id'] for r in m})==60,'Alignment mapping')
    for s in set(r['sample_id'] for r in m):
        group=[r for r in m if r['sample_id']==s]
        check({r['arm'] for r in group}=={'E','F'} and
              len({(r['review_case'],r['source_sha256'],r['reference_sha256'],r['raw_sha256']) for r in group})==1,
              'Arm deduplication')
    for arm in 'EF':
        check([sum(int(r[k]) for r in m if r['arm']==arm) for k in ('raw','accepted')]==[67,66],'Raw count')
    base=read('alignment.json')
    check(base['official_human_metrics'] is None and base['human_rows']==0,'Unverified human score')
    dev=load('dev_feedback_56.csv')
    check_pair(dev,'P1','P2',read('dev_feedback.json')['all_pair'])
    active=[r for r in dev if r['trigger']=='True']
    check(len(active)==45 and sum(r['changed_usable']=='True' for r in active)==12,'Dev feedback')
    four=load('four_way_102.csv')
    b=read('four_way_scored.json')
    bf=calls('bf16',996)
    check(len(four)==len(bf)==102 and set(bf)==set(diag),'BF16 IDs')
    for r in four:
        k=r['key']
        check(r['id']==diag[k]['id'] and r['gold']==diag[k]['gold'] and r['qa']==diag[k]['qa'],'Mismatched IDs')
        missing=r['auto_failure']=='True'
        check(missing==(r['plus_fallback']=='True')==(r['auto']=='FAIL')==('auto' not in bf[k]),'Fallback')
        check(all(a in bf[k] for a in ('direct','checked','plus','one','disabled','enabled')),'Missing arm')
        if missing: check(bf[k]['direct']['input_sha256']==bf[k]['plus']['input_sha256'],'Fallback inputs')
        if r['source_edit']=='False':
            check(bf[k]['direct']['input_sha256']==bf[k]['checked']['input_sha256'],'Source edits')
        if r['identical']=='True':
            check(bf[k]['direct']['input_sha256']==bf[k]['auto']['input_sha256'],'Auto should equal source')
        check(r['revision']=='False' and r['steps']=='1' and
              len({bf[k][a]['input_sha256'] for a in ('disabled','one','enabled')})==1,'Feedback paths')
    for key,sub in [('full',four),('executed',[r for r in four if r['auto']!='FAIL'])]:
        stats=b[key]
        for arm,s in stats['arms'].items():check_counts(sub,arm,s)
        for spec,s in stats['pairs'].items():
            x,y=spec.split('_to_')
            check_pair(sub,x,y,s)
        check_relations(sub,stats['evidence'])
    check([r['key'] for r in four if r['direct']==r['checked']==r['gold'] and
           r['auto']!=r['gold'] and r['quality']=='material']==b['strong_loss'],'Restored losses')
    check(sum(r['sentinel']=='True' for r in load('feedback_102.csv'))==102,'Feedback sentinel')
    f=read('interventions_scored.json')
    rows=load('interventions_200.csv')
    fp=calls('fp16',1827)
    check(len(rows)==len(fp)==200 and set(fp)==set(raw),'FP16 IDs')
    for row in rows:
        sid=row['id']
        check(row['old_D']==raw[sid]['arms']['D']['verdict'] and row['old_F']==raw[sid]['arms']['F']['verdict']
            and row['gold']==raw[sid]['whole_sample_gold'],'Replay parent')
        check('direct' in fp[sid] and fp[sid]['length']['input_tokens']==fp[sid]['full']['input_tokens'],'Length control')
        if int(row['checks_n']):
            check(len(fp[sid])==10 and len({fp[sid]['force_'+k]['input_tokens'] for k in ('TRUE','FALSE','UNKNOWN')})==1,
                  'Label intervention length')
        else:
            check(len(fp[sid])==6 and row['checks']==row['shell'] and row['full']==row['extract'],'Absent checks')
    matched=[r for r in rows if r['matches_D']==r['matches_F']=='True']
    check(len(matched)==f['matched'] and all(r['old_F']==r['full'] and r['old_D']==r['direct'] for r in matched),
          'Historic reproduction')
    for arm,s in f['arms'].items():check_counts([r for r in rows if r[arm]],arm,s)
    c={k:sum(r[k]==r['gold'] for r in matched) for k in ('direct','shell','checks','extract','full','length')}
    check(c==f['matched_effect']['correct'],'Matched totals')
    stress=[r for r in matched if int(r['checks_n'])]
    changes=sum(len({r['force_'+j] for j in ('TRUE','FALSE','UNKNOWN')})>1 for r in stress)
    check(changes==f['stress']['any_switch'] and len(stress)==f['stress']['n'],'Stress')
    regress=[r for r in matched if r['direct']==r['gold']!=r['full']]
    for k,n in f['loss_recovery']['regression_recovered'].items():
        check(sum(r[k]==r['gold'] for r in regress)==n,'Recovery '+k)
    status=read('status_scored.json')
    status_rows=load('status_156.csv')
    status_calls=calls('status',1095)
    parent={r['id']:r for r in rows}
    check(len(status_rows)==156 and set(status_calls)=={r['id'] for r in stress},'Status population')
    check(len({r['id'] for r in status_rows})==156,'Status row duplicated')
    for r in status_rows:
        sid=r['id']
        check(r['original']==parent[sid]['full'] and r['extract']==parent[sid]['extract']
              and r['gold']==parent[sid]['gold'],'Status parent differs')
        for k,c in status_calls[sid].items():
            parent_key='extract' if k=='both_no_checks' else 'full'
            check(c['parent_tokens']==c['input_tokens']==fp[sid][parent_key]['input_tokens'],'Status length')
            check((k=='original')==(int(c['different_positions'])==0),'Status changed input')
            if k=='original':
                check(all(c[a]==fp[sid]['full'][a] for a in ('input_sha256','output_sha256')),'Control changed')
    for scope,subset in [('counts',status_rows),('exact_source',[r for r in status_rows if r['identity']=='True'])]:
        for k,values in status[scope]['changes'].items():
            check_counts(subset,k,values['summary'])
            check_pair(subset,values['parent'],k,values['paired'])
    return dict(history=len(hist),diagnostic=len(diag),reviewed_extractions=len(quality),
                aligned_rows=len(m),development=len(dev),matched=len(matched),stress=len(stress),
                status_items=len(status_rows),calls_including_health=996+1827+1095,official_human_semantics=None)


if __name__=='__main__': print(json.dumps(recompute(),indent=2))
