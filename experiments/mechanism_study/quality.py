"""Source-only view for auditing information loss. No QA, verdicts or benchmark in the view."""
from collections import Counter
from pathlib import Path
import re

from accuracy_claims import parse_extraction
from mechanism_study.cohort import INPUT, RAW_NAME, REPORT, cohort, rank
from mechanism_study.design import propositions
from mechanism_study.history import DEFAULT, immutable, table
from next_eval.common import now, object_sha, read, require, sha, write_new

DAMAGE={'missing','time','place','quantity','qualifier','goal','scope','comparison','attribution',
        'causal','fragment','referent','addition','polarity','relation','condition','modality','identity'}
CLEAN={'same','ok','merged'}
EXTRA={'uncertain','empty'}


def build(directory=DEFAULT, include_new=True):
    old = read(directory.parent/RAW_NAME/'news.run.json')
    inputs=read(INPUT)
    prev={r['id']:r['arms']['F']['extraction'] for r in old['results']}
    data={}
    for i,row in enumerate(sorted(inputs,key=lambda x:rank('quality:'+x['id'])),1):
        sid=row['id']
        data[f'P{i:03d}']=(sid,row['text'],prev[sid])
    if include_new:
        for t,row in cohort().items():
            path=directory/'bf16/journal'/t/'r1_00_extract.json'
            if not path.exists():continue
            g=read(path)['generation']
            x=parse_extraction(row['text'],g['raw_response'])
            if not g['ended_with_eos']:
                x['errors'].append({'reason':'truncated_extraction_not_consumed'})
                x['accepted']=[]
            data[t]=(row['id'],row['text'],x)
    return data


def fingerprint(s,props):
    return object_sha([s,props])


def view(data):
    unique={}
    for k,(_,s,x) in data.items():
        p=propositions(x)
        if p:unique.setdefault(fingerprint(s,p),(k,s,p))
    return {k:(s,p) for k,s,p in unique.values()}


def review_table(directory=DEFAULT):
    data=build(directory)
    require(len(data)==302,'Incomplete BF16 material')
    labels=read(REPORT/'extraction_review.json')
    require(labels['inputs_sha256']==object_sha(view(data)) and set(labels['cases'])==set(view(data)),
            'Review inputs differ')
    cache={fingerprint(s,p):k for k,(s,p) in view(data).items()}
    rows=[]
    for key,(sid,s,x) in data.items():
        props=propositions(x)
        if props:
            ref=cache[fingerprint(s,props)]
            label=labels['cases'][ref]
            tags=set(label['tags'])
            require(bool(tags) and tags<=DAMAGE|CLEAN|{'uncertain'} and bool(label['reason']),
                    'Unknown label: '+key)
            require(('same' not in tags or props==[s]) and
                    (not tags&DAMAGE or not tags&{'ok','same'}),'Quality label contradicts input')
            if tags & (DAMAGE-{'fragment'}):
                quality='material'
            elif 'fragment' in tags:
                quality='fragmented'
            else:
                quality='uncertain' if 'uncertain' in tags else 'preserved'
        else:
            ref=''
            tags={'empty'}
            label={'reason':'没有接受的完整输出。'}
            quality='empty'
        errors=[e['reason'] for e in x['errors']]
        affected=len(x['rejected'])>0 or bool(errors)
        for c in x['accepted']:
            require(s[c['start_idx']:c['end_idx']]==c['claim'],'Span mismatch')
        rows.append(dict(key=key,id=sid,mode='fp16' if key[0]=='P' else 'bf16',
            review_ref=ref,accepted=len(props),rejected=len(x['rejected']),error='|'.join(errors),
            source_sha256=object_sha(s),propositions_sha256=object_sha(props),
            identical=props==[s],source_quality=quality,tags='|'.join(sorted(tags)),reason=label['reason'],
            material_failure=quality in ('empty','material'),
            identifiable_issue=quality in ('empty','material','fragmented') or affected or 'merged' in tags))
    table(REPORT/'extraction_302.csv',rows)
    return rows
