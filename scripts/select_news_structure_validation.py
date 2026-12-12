"""Rank unseen cached news packets without consulting predictions or gold labels."""
import argparse
import hashlib
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.curate_phase1 import canonical_article,normalized_text

UPSTREAM=Path('E:/MiniFact-LLM-runtime/datasets/averitec/dev.json')
SHA='499793726b4a5406780928a3d9dedc48d6dd53de778f22437d129cacdb08e300'
NAMESPACE='minifact-natural-structure-validation-20261202-v1'
STOP=set('the a an of to is was were are in on by and for with that it this has have had from as at its his her their be been not no said says'.split())


def article(url):
    u=urlsplit(canonical_article(url));return (u.hostname or '').lower().removeprefix('www.')+u.path.rstrip('/')


def history():
    texts=set();articles=set();files={}
    def visit(value):
        if isinstance(value,dict):
            for k,v in value.items():
                if k in ('text','claim') and isinstance(v,str):texts.add(normalized_text(v))
                if k in ('fact_checking_article','article') and isinstance(v,str) and v.startswith('http'):articles.add(article(v))
                visit(v)
        elif isinstance(value,list):
            for x in value:visit(x)
    for path in sorted((ROOT/'data').rglob('*.json')):
        value=read(path);visit(value);files[str(path.relative_to(ROOT)).replace('\\','/')]=sha(path)
    return texts,articles,files


def tokens(text):return set(normalized_text(text).split())-STOP


def project(row,index):
    if row['required_reannotation'] is not False:return None,'upstream_requires_reannotation'
    if any('image' in x.lower() or 'video' in x.lower() for x in row['claim_types']):return None,'visual_claim'
    if not 5<=len(row['claim'].split())<=45:return None,'claim_word_budget'
    if not re.search(r'[0-9]|\b(?:million|billion|percent|before|after|years|months|days|hundred|thousand)\b',row['claim'],re.I):return None,'no_quantity_or_time_cue'
    evidence=[];seen=set()
    for q in row['questions']:
        question=q['question']
        if re.search(r'\b(?:claim|post|rumou?r)\b.*\b(?:true|false|correct|fake)\b|\bfact.check',question,re.I):continue
        for a in q['answers']:
            if a['answer_type']=='Unanswerable' or a.get('source_medium') in ('Image/graphic','Video'):continue
            if article(a['source_url'])==article(row['fact_checking_article']):continue
            answer=a['answer']
            if not isinstance(answer,str) or not answer.strip():continue
            if re.search(r'\b(?:this|the) (?:claim|post|rumou?r) (?:is|was) (?:false|true|misleading|fake)|\bfact.check',answer,re.I):continue
            key=(question,answer)
            if key in seen:continue
            evidence.append({'question':question,'answer':answer,'url':a['source_url']});seen.add(key)
    if not evidence:return None,'no_retained_text_evidence'
    if len(evidence)>5 or sum(len(e['question'])+len(e['answer']) for e in evidence)>6000:return None,'packet_budget_no_truncation'
    try:claim_date=datetime.strptime(row['claim_date'],'%d-%m-%Y').date().isoformat()
    except (ValueError,TypeError):return None,'invalid_claim_date'
    result={'id':f'NSV-{index:04d}','text':row['claim'],'context':{'claim_date':claim_date,'speaker':row.get('speaker'),
        'location_ISO_code':row.get('location_ISO_code')},'evidence':evidence}
    return result,None


def prepare(directory,implementation_registration):
    require(sha(UPSTREAM)==SHA,'Cached upstream bytes changed')
    require(implementation_registration.exists(),'Freeze chosen implementation first')
    texts,articles,files=history();upstream=read(UPSTREAM);ledger=[];candidates=[]
    old_tokens=[tokens(t) for t in texts if len(t.split())>=5]
    for i,row in enumerate(upstream):
        packet,reason=project(row,i);claim=normalized_text(row['claim']);url=article(row['fact_checking_article'])
        if reason is None and claim in texts:reason='historical_claim_overlap'
        if reason is None and url in articles:reason='historical_fact_check_article_overlap'
        maximum=0
        if reason is None:
            t=tokens(row['claim']);maximum=max((len(t&s)/len(t|s) for s in old_tokens if t|s),default=0)
            if maximum>=.5:reason='conservative_historical_topic_overlap'
        rank=hashlib.sha256((NAMESPACE+':'+str(i)).encode()).hexdigest()
        ledger.append({'source_index':i,'reason':reason,'rank':rank,'max_historical_token_jaccard':maximum})
        if reason is None:candidates.append({'input':packet,'source_index':i,'article':row['fact_checking_article'],
            'rank':rank,'max_historical_token_jaccard':maximum,'raw_record_sha256':hashlib.sha256(__import__('json').dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()})
    candidates.sort(key=lambda x:x['rank'])
    result={'created_at_utc':now(),'source_sha256':SHA,'implementation_registration_sha256':sha(implementation_registration),
        'selector_sha256':sha(Path(__file__)),'namespace':NAMESPACE,'history_sha256':files,'source_record_count':len(upstream),
        'eligible_count':len(candidates),'exclusion_counts':dict(Counter(r['reason'] or 'eligible' for r in ledger)),
        'ledger':ledger,'candidates':candidates,'selection_rule':'Take first 24 after manual event overlap screening, retain exclusion reasons; no model/gold selection',
        'license':'AVeriTeC CC BY-NC 4.0; Schlichtkrull, Guo, Vlachos (2023); selected textual QA, no character truncation'}
    write_new(directory/'selection_pool.json',result)
    print({'eligible':len(candidates),'exclusions':result['exclusion_counts']})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--directory',type=Path,required=True);p.add_argument('--implementation-registration',type=Path,required=True)
    a=p.parse_args();prepare(a.directory,a.implementation_registration)
