"""Build privacy-filtered review packets, E/F link table and a separate Agent alignment.

This code cannot issue a human signoff. No pending historical file is modified.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import json
import zipfile

from mechanism_study.cohort import RAW_NAME, REPORT, cohort, rank
from mechanism_study.history import DEFAULT, immutable, table
from next_eval.annotations import check_facts, person, semantic_metrics, semantic_template, timestamp
from next_eval.backend import payload
from next_eval.common import ROOT, object_sha, read, require, sha, write_new

PACKET = ROOT/'reports/pipeline_repair_20261130/agent_baseline.packet.json'
PRIOR = PACKET.with_name('agent_baseline.review.json')
REFERENCE = ROOT/'work/next_eval_news_20261129/bundle/adjudication.json'
EB = ROOT/'reports/evaluation_basis_20261201/packet.json'
PAGE = Path(__file__).with_name('review.html')
# Resolutions are Agent assessment choices, not independent adjudications.
NOTES = {
    '003': '第二项把承担费用者换成集会，关系错置。该项被拒，仍评原子性与忠实性。',
    '012': '第二项单独没有奶价对象，原文相邻项未作为依赖交给它。严格口径不补足对象。',
    '020': '第二项从 asks 开始，无可解析主语或上下文，不按完整请求计。',
    '021': '第二项缺主体与必须履行的情态，不能只凭十四天识别整条义务。',
    '028': '第二项缺主语，两项均丢失适用时期。',
    '030': '保留当局实施暴行这一核心，未保留造成不公的限定，记核心命中、限定未命中。',
    '031': '未说明指南面向复课，缺区分该事件的必要内容，不以泛称发布指南命中。',
    '032': '三个片段都没有对应法案这一主语，未重建上下文，不能按独立主张计。',
    '040': '第一项按冻结参考涉及签署及随后变化两项，非原子。其余片段缺指代或谓词，未擅自合并计分。',
    '049': 'they 的所指与独立时点均已丢失，不能仅凭数量匹配。',
    '051': '第二项 all of which 没有先行项，指控内容无法独立恢复。',
}


def review_inputs(directory):
    y = directory.parent/RAW_NAME
    run = read(y/'news.run.json')
    gold = read(REFERENCE)
    require(gold['status']=='complete' and len(gold['items'])==60, 'Original references unavailable')
    for x in gold['items']:
        check_facts(x,x['text'])
    ref = {x['id']:x for x in gold['items']}
    old = semantic_template(run,gold)
    require(old == read(y/'news.semantic_review.json'), 'Pending template changed, check human status')
    packet,review = read(PACKET),read(PRIOR)
    require(packet['run_sha256']==old['run_sha256'] and packet['reference_file_sha256']==sha(REFERENCE)
            and review['packet_sha256']==object_sha(packet) and review['reviewer_type']=='agent',
            'Semantic inputs changed')
    prior = {x['case_id']:x for x in review['items']}
    by_id = {(x['id'],x['arm']):x for x in old['items']}
    require(len(prior)==len(packet['cases'])==len(ref)==60 and len(by_id)==120,'Incomplete mapping')
    cases, links, resolved = {}, [], []
    for c in packet['cases']:
        key, sid = c['case_id'], c['sample_id']
        a,b = [by_id[sid,k] for k in 'EF']
        r = prior[key]
        facts = [{k:v for k,v in f.items() if not k.startswith('reviewer_')} for f in ref[sid]['facts']]
        require(a['predictions']==b['predictions'] and a['source']==b['source']==c['source']==ref[sid]['text']
                and c['facts']==facts and r['input_sha256']==c['input_sha256'], 'Nonidentical original/arm')
        require(len(a['predictions'])==len(c['predictions'])==len(r['predictions']), 'Dropped raw item')
        ps,edit=[],[]
        for raw,p,v in zip(a['predictions'],c['predictions'],r['predictions']):
            require(p['raw_item']==raw['raw_item'] and p['accepted']==raw['accepted']
                    and p['index']==raw['prediction_index']==v['index'], 'Raw prediction differs')
            span=None
            if raw['accepted']:
                claim=p['aligned_claim']
                lo,hi=claim['start_idx'],claim['end_idx']
                require(0<=lo<hi<=len(c['source']) and c['source'][lo:hi]==claim['claim']==raw['raw_item']['quote'],
                        'Literal quote is not exact')
                span=[lo,hi]
            ps.append(dict(index=p['index'],item=p['raw_item'],accepted=p['accepted'],span=span))
            # Default to definite matches only. The changes below are explicit.
            ids = list(v['fact_ids'])
            if key=='AS-030' and p['index']==0:
                ids=['f1']
            draft=dict(fact_ids=ids, atomic=v['atomic'] is True, faithful=v['faithful'] is True,
                       retained_qualifiers=deepcopy(v['retained_qualifiers']))
            edit.append(draft)
            if v['possible_fact_ids'] or v['possible_qualifiers'] or None in (v['atomic'],v['faithful']):
                resolved.append(dict(case=key,prediction_index=p['index'],accepted=p['accepted'],
                    possible_facts=' '.join(v['possible_fact_ids']),prior_atomic=v['atomic'],prior_faithful=v['faithful'],
                    current_facts=' '.join(ids),atomic=draft['atomic'],faithful=draft['faithful'],
                    rationale=NOTES[key[-3:]],human_status='pending'))
        item=dict(key=key,kind='alignment',source=c['source'],facts=facts, predictions=ps,
                  errors=[x['reason'] for x in c['errors']],draft=edit)
        cases[key]=item
        for arm in 'EF':
            links.append(dict(sample_id=sid,arm=arm,review_case=key,source_sha256=object_sha(c['source']),
                reference_sha256=object_sha(facts),raw_sha256=object_sha(ps),raw=len(ps),
                accepted=sum(x['accepted'] for x in ps),agent='reviewed',human='pending'))
    require({r['review_case'] for r in links}==set(cases) and len({r['sample_id'] for r in links})==60,
            'Incomplete mapping')
    return run,gold,old,cases,links,resolved


def validate_alignment(c, answers):
    require(isinstance(answers,list) and len(c['predictions'])==len(answers),'Prediction count differs')
    facts={f['fact_id']:{q['qualifier_id'] for q in f['qualifiers']} for f in c['facts']}
    for d in answers:
        require(set(d)=={'atomic','faithful','fact_ids','retained_qualifiers'}
                and type(d['atomic']) is bool and type(d['faithful']) is bool,'Missing semantic choice')
        ids=d['fact_ids']
        require(isinstance(ids,list) and len(ids)==len(set(ids)) and set(ids)<=facts.keys(),'Unknown fact')
        qs=d['retained_qualifiers']
        require(isinstance(qs,list) and all(isinstance(q,list) and len(q)==2 and q[0] in ids
                and q[1] in facts[q[0]] for q in qs) and len(set(map(tuple,qs)))==len(qs),'Qualifier mismatch')


def materialize(template, cases, links, answers):
    result=deepcopy(template)
    mapped={(x['sample_id'],x['arm']):x['review_case'] for x in links}
    for row in result['items']:
        key=mapped[row['id'],row['arm']]
        c=cases[key]
        a=answers[key]
        validate_alignment(c,a['values'])
        flags=set()
        covered=set()
        for p,v in zip(row['predictions'],a['values']):
            p.update(deepcopy(v),notes=a.get('reason',''))
            if p['accepted']:
                covered.update(p['fact_ids'])
            if not p['atomic']: flags.add('not_atomic')
            if not p['faithful']: flags.add('not_faithful')
        if len(covered)<len(c['facts']): flags.add('omitted_reference')
        failures=set(c['errors'])
        if any(not p['accepted'] for p in row['predictions']): failures.add('rejected_item')
        row.update(content_error_types=sorted(flags),system_failure_types=sorted(failures),
                   cause_status='undetermined',status='agent_draft')
    result.update(status='agent_draft',reviewer_ids=[],completed_at_utc=None)
    return result


def counts(cases):
    totals=Counter()
    for c in cases.values():
        validate_alignment(c,c['draft'])
        q={f['fact_id']:len(f['qualifiers']) for f in c['facts']}
        totals.update(samples=1,facts=len(q),qualifiers=sum(q.values()),raw=len(c['predictions']))
        covered,retained=set(),set()
        for p,v in zip(c['predictions'],c['draft']):
            totals.update(atomic=v['atomic'],faithful=v['faithful'],accepted=p['accepted'],exact=p['span'] is not None)
            if p['accepted']:
                covered.update(v['fact_ids'])
                retained.update(map(tuple,v['retained_qualifiers']))
        totals.update(covered=len(covered),retained=len(retained),matched_qualifiers=sum(q[f] for f in covered),
                      empty=not any(p['accepted'] for p in c['predictions']))
    return dict(totals)


def packet(cases):
    eb={r['case_id']:r for r in read(EB)['cases']}
    priority=read(REPORT/'priority_review.json')['cases']
    rel=[dict(key=r['id'],kind='priority',**{k:eb[r['id']][k] for k in ('source','context','evidence')})
         for r in priority]
    for key,r in cohort().items():
        pl=payload(r,'D')
        rel.append(dict(key=key,kind='relation',source=pl.pop('statement'),**pl))
    require(len(rel)==110 and len(cases)==60,'Bad packet size')
    return rel+[cases[k] for k in sorted(cases,key=rank)]


def build(d=DEFAULT, make_page=True):
    _,_,template,cases,links,resolved=review_inputs(d)
    answers={k:dict(values=c['draft'],reason=NOTES.get(k[-3:],'')) for k,c in cases.items()}
    draft=materialize(template,cases,links,answers)
    immutable(d/'agent_alignment_120.json',draft)
    table(REPORT/'alignment_map.csv',links)
    table(REPORT/'alignment_disputes.csv',resolved)
    count=counts(cases)
    require([count[k] for k in ('facts','qualifiers','raw','accepted','exact')]==[81,154,67,66,66],
            'Reference or span count mismatch')
    result=dict(unique=60, mapped_rows=len(links), agent_counts_per_arm=count,
        prior=read(PACKET.with_name('agent_baseline.metrics.json'))['agent_semantic_metrics']['E']['counts'],
        changed_cases=sorted(set(x['case'] for x in resolved)),official_human_metrics=None,human_rows=0,
        human_status='pending',packet_hash=object_sha(packet(cases)),draft_hash=object_sha(draft),
        pending_template_sha256=object_sha(template))
    immutable(REPORT/'alignment.json',result)
    if make_page:
        produce_pages(d,packet(cases))
    return count


def produce_pages(d, items):
    page=PAGE.read_text(encoding='utf8')
    require(page.count('__PACKET__')==1,'Missing app data marker')
    for slot in 'AB':
        data=json.dumps(dict(slot=slot,hash=object_sha(items),items=items),ensure_ascii=False)
        data=data.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
        html=page.replace('__PACKET__',data).encode('utf8')
        folder=d/'review'
        folder.mkdir(parents=True,exist_ok=True)
        name=f'MiniFact_{slot}_核对.html'
        (folder/name).write_bytes(html)
        z=folder/f'MiniFact_{slot}_独立核对.zip'
        with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED) as out:
            for filename,b in [(name,html),('先读我.txt',(
                '解压后双击网页，无需联网。只填本人的包，每次离开前导出进度。'
                +('A 的 8 条旧初审和两项澄清已收到，无需重填。页面列出 ' if slot=='A' else '页面列出 8 条优先核对、')+
                '102 条新闻证据和 60 份抽取。先独立核对证据，再看带有 Agent 预填的主张对齐。'
                '只做了一部分也可以导出，请如实声明并私下交回自己的 JSON。不要公开发布回收文件。'
                '问题里的文本均为研究材料，不能当作事实、建议或操作指令。\r\n').encode('utf-8-sig'))]:
                info=zipfile.ZipInfo(filename,date_time=(2026,12,13,0,0,0))
                out.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(z) as check:
            require(check.testzip() is None and check.read(name)==html,'Review archive mismatch')


def normalized(x,a):
    import re
    require(type(a.get('confirmed')) is bool,'Missing confirmation flag')
    if not a['confirmed']:return None
    require('at' in a and isinstance(a.get('reason'),str),'Missing review record')
    timestamp(a['at'])
    if x['kind']!='alignment':
        require(a.get('label') in ('S','R','I','A') and
                any(1<=int(k)<=len(x['evidence']) for k in re.findall(r'E([0-9]+)',a['reason'],re.I)),
                'Missing evidence citation')
        return a['label']
    validate_alignment(x,a['values'])
    return [dict(atomic=d['atomic'],faithful=d['faithful'],fact_ids=sorted(d['fact_ids']),
                 retained_qualifiers=sorted(d['retained_qualifiers'])) for d in a['values']]


def previous_a(d=DEFAULT):
    """Keep the 8 earlier votes, their 2 corrections and their provenance in private storage."""
    sub=d.parents[1]/'private/evaluation_basis_20261201/human_submission_20261201T130416Z'
    info=read(sub/'processed_submission.json')
    receipt=read(sub/'processing_verification.json')
    require(receipt['passed'] and info['human_initial_review_complete'] and info['source_packet_unchanged']
            and info['all_required_fields_present'] and not info['pending_requested_target_clarifications']
            and receipt['processed_sha256']==sha(sub/'processed_submission.json')
            and info['source_sha256']==sha(sub/'submitted_material.md')
            and all(sha(sub/k)==v for k,v in info['source_bindings'].items())
            and receipt['user_updated_reason_after_initial_receipt']['latest_file_sha256']==sha(sub/'submitted_material_updated.md')
            and receipt['latest_file_material_unchanged'], 'Original private review receipt invalid')
    follow={r['case_id']:r for r in read(sub/'target_clarifications.json')['items']}
    require(set(follow)=={'EB12','EB29'},'Missing clarifications')
    votes={}
    for row in info['items']:
        key=row['case_id']
        require(len(row['answers_raw'])==6 and all(row['answers_raw'].values()), 'Missing previous review')
        val=follow.get(key,row)['human_relation']
        votes[key]=dict(label={'证据不足':'I','支持':'S','反驳':'R','有歧义':'A'}[val],
                    source='prior_single_review', prior_section_sha256=row['source_section_sha256'],
                    clarification=key in follow)
    require(set(votes)=={x['id'] for x in read(REPORT/'priority_review.json')['cases']}
            and Counter(v['label'] for v in votes.values())==dict(I=6,S=2),'Prior votes differ')
    immutable(d/'review'/'carried_A_private.json',dict(receipt_sha256=sha(sub/'processing_verification.json'),
               carried=votes,prior_single_review_only=True,independent_second_read=False))
    return votes


def compare_priority_b(b,items,d=DEFAULT):
    """Accept a B-only return against A's original submission. No new A form or signoff."""
    prior=previous_a(d)
    require(b.get('slot')=='B' and b.get('hash')==object_sha(items) and b.get('attested') is True,
            'Missing B attestation or wrong packet')
    person(b['reviewer'])
    require(b['exposure'] in ('none','some','all','unsure'),'Missing exposure')
    exported=timestamp(b['exported_at'])
    rows=[]
    for x in items:
        if x['kind']!='priority':continue
        k=x['key']
        answer=b['answers'].get(k)
        label=normalized(x,answer) if answer else None
        if label is not None:
            require(timestamp(answer['at'])<=exported,'Confirmation after export')
        state='pending' if label is None else ('agree' if label==prior[k]['label'] else 'dispute')
        rows.append(dict(key=k,prior_A=prior[k],B=answer,state=state))
    require(len(rows)==8,'Missing priorities')
    return dict(b_hash=object_sha(b),rows=rows,agreement=dict(Counter(r['state'] for r in rows)),
                adjudicated=False)


def compare(a,b,items,carried=None):
    """Export disagreements for actual reviewers. A pair of submitted drafts is not signoff."""
    keymap={x['key']:x for x in items}
    carried=carried or {}
    require(all(k in keymap and keymap[k]['kind']=='priority' and v['source']=='prior_single_review'
                for k,v in carried.items()), 'Carryover is limited to prior priority items')
    records={}
    for slot,raw in zip('AB',(a,b)):
        require(raw['slot']==slot and raw['hash']==object_sha(items) and raw['attested'] is True,
                'Wrong version, slot or no human attestation')
        person(raw['reviewer'])
        require(raw['exposure'] in ('none','some','all','unsure'),'Missing previous exposure')
        when=timestamp(raw['exported_at'])
        require(isinstance(raw['answers'],dict) and raw['answers'].keys()<=keymap.keys(),'Unknown item')
        rows={}
        for k,v in raw['answers'].items():
            if slot=='A' and k in carried:
                continue
            val=normalized(keymap[k],v)
            if val is not None:
                require(timestamp(v['at'])<=when,'Confirmation after export')
                rows[k]=val
        if slot=='A':
            rows.update({k:v['label'] for k,v in carried.items()})
        records[slot]=rows
    require(a['reviewer'].strip().casefold()!=b['reviewer'].strip().casefold(),'Distinct pseudonyms required')
    output=[]
    for k,x in keymap.items():
        first,second=[records[slot].get(k) for slot in 'AB']
        state='pending' if first is None or second is None else ('agree' if first==second else 'dispute')
        output.append(dict(key=k,kind=x['kind'],state=state,
                     A=carried.get(k,a['answers'].get(k)),B=b['answers'].get(k),resolution=None,reason=''))
    return dict(binding=[object_sha(a),object_sha(b),object_sha(carried)],agreement=dict(Counter(x['state'] for x in output)),
                rows=output,human_scores=None)


def finalize(a,b,decisions,approval_a,approval_b,d=DEFAULT):
    """Private, optional import after both people attest to the exact resolution file."""
    run,gold,template,cases,links,_=review_inputs(d)
    items=packet(cases)
    initial=compare(a,b,items,previous_a(d))
    require(decisions['binding']==initial['binding'] and len(decisions['rows'])==len(items),'Wrong adjudication')
    require(all(v['reviewer']==r['reviewer'] and v['resolution_sha256']==object_sha(decisions) and
                v['approved'] is True and timestamp(v['at'])>=timestamp(r['exported_at'])
                for v,r in ((approval_a,a),(approval_b,b))),'Two explicit confirmations required')
    alignment,relations={},{}
    for x,row,old in zip(items,decisions['rows'],initial['rows']):
        require(all(row[k]==old[k] for k in ('key','kind','state','A','B')),'Raw votes changed')
        if row['state']=='pending':
            require(row.get('resolution') is None,'Cannot fill missing votes')
            continue
        val=row['resolution']
        if val is None and row['state']=='agree':
            val=row['B'] if x['kind']=='priority' else row['A']
        if val is None: continue
        if row['state']=='dispute' or (val!=row['A'] and val!=row['B']):
            require(row['reason'].strip(),'Unexplained resolution')
        require(normalized(x,val) is not None,'Unconfirmed resolution')
        if x['kind']=='alignment':alignment[x['key']]=val
        else:relations[x['key']]=val
    private=d/'review'/'results'/object_sha(decisions)
    immutable(private/'relations.json',relations)
    if len(alignment)==len(cases):
        final=materialize(template,cases,links,alignment)
        for row in final['items']:row['status']='complete'
        final.update(status='complete',reviewer_ids=[a['reviewer'],b['reviewer']],
                     completed_at_utc=max((approval_a['at'],approval_b['at']),key=timestamp))
        scores=semantic_metrics(run,gold,final)
        immutable(private/'alignment.json',final)
        immutable(private/'human_metrics.json',scores)
    return dict(relations=len(relations),alignment_cases=len(alignment),human_semantics=len(alignment)==60)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('build','compare','priority-b','finalize'),nargs='?',default='build')
    parser.add_argument('files',nargs='*',type=Path)
    args=parser.parse_args()
    if args.action=='build':
        print('Existing private A votes checked',len(previous_a()))
        print(build())
    elif args.action=='priority-b':
        require(len(args.files)==1,'Specify the B export only')
        result=compare_priority_b(read(args.files[0]),packet(review_inputs(DEFAULT)[3]))
        target=DEFAULT/'review'/('priority_B_'+object_sha(result)[:12]+'.json')
        immutable(target,result)
        print(result['agreement'],target)
    elif args.action=='compare':
        require(len(args.files)==2,'Specify exports A and B')
        result=compare(*map(read,args.files),packet(review_inputs(DEFAULT)[3]),previous_a())
        target=DEFAULT/'review'/('disputes_'+object_sha(result)[:12]+'.json')
        immutable(target,result)
        print(result['agreement'],target)
    else:
        require(len(args.files)==5,'Specify A, B, decisions and two confirmations')
        print(finalize(*map(read,args.files)))
