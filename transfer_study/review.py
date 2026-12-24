"""Readability review of 60 new claims and 20 changed-evidence pairs, before accessing labels."""
import argparse
from collections import Counter
from pathlib import Path

from direct_study.boundary import stamp
from direct_study.common import QUESTION,object_sha,put,read,require,sha
from direct_study.review import check_submission,payload
from transfer_study.base import HERE
from transfer_study.panels import DIR
from transfer_study.trial import RUN,packets,sealed

DEST = HERE/'review'
AGENT = DEST/'agent.lock.json'
RELATIONS = dict(S='support',R='refute',I='insufficient',A='ambiguous')


def rows_for_review(rows,ids):
    mapping,items = {},[]
    by = {r['id']:r for r in rows}
    require(len(set(ids))==len(ids)==100 and set(ids)<=set(by),'Incorrect review draw')
    for i,sid in enumerate(ids,1):
        r = by[sid]
        require(len(r['evidence'])==1 and r['evidence'][0]['question']==QUESTION,'Unexpected evidence')
        key = f'M{i:03d}'
        mapping[key] = sid
        items.append(dict(id=key,context=r['context'],text=r['text'],batch=int('claim_date' not in r['context']),
                          evidence=[dict(question='',answer=r['evidence'][0]['answer'])]))
    require(Counter(r['batch'] for r in items)=={0:60,1:40},'Unexpected task split')
    return items,mapping


def blind():
    sealed()
    _,rows = packets()
    ids = read(DIR/'review.json')
    require(object_sha(ids)==read(DIR/'manifest.json')['review'],'Review identities differ')
    items,mapping = rows_for_review(rows,ids)
    put(DEST/'index.private.json',mapping)
    put(DEST/'blind.json',items)
    return items,mapping


def parse(lines,rows):
    notes = {}
    for raw in lines:
        if not raw.strip():
            continue
        sid,mark,refs,cue,why = raw.split('\t')
        require(mark in RELATIONS and sid not in notes and refs in ('1','-') and
                (refs=='1' or mark in ('I','A')) and cue in ('0','1') and
                4<=len(why.strip())<=850,'Incomplete or duplicate reading '+sid)
        notes[sid] = dict(relation=RELATIONS[mark],evidence=refs,cue=cue=='1',reason=why)
    require(set(notes)=={r['id'] for r in rows},'Review coverage failure')
    return notes


def freeze(create=False):
    block,mapping = blind()
    if create and not AGENT.exists():
        require(not (RUN/'results.json').exists(),'Review must precede scoring')
    path = DEST/'agent.tsv'
    notes = parse(path.read_text(encoding='utf8').splitlines(),block)
    spec = dict(notes=sha(path),review=sha(DEST/'blind.json'),predictions=sealed(),n=len(notes),
                process='one_agent_no_predictions_or_row_labels',human_reviewers=0)
    seal = stamp(AGENT,spec,create)
    require(read(RUN/'predictions.lock.json')['utc']<=read(AGENT)['utc'],'Out of order')
    return seal,{mapping[sid]:detail for sid,detail in notes.items()}


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('blind','freeze','check'))
    p.add_argument('--files',type=Path,nargs=2)
    p.add_argument('--extra',action='store_true')
    args = p.parse_args()
    if args.mode=='freeze':
        print(freeze(True)[0])
    elif args.mode=='blind':
        print('Available for audit',len(blind()[0]))
    else:
        require(args.files and len(args.files)==2,'Use --files A.json B.json')
        items = blind()[0]
        a,b = [check_submission(payload(items,person),read(path),args.extra)
               for person,path in zip(('A','B'),args.files)]
        print('checked',len(a),'disagreements',[sid for sid in a if a[sid]!=b[sid]])
