"""Audit the entire delivered retrieval pool using the original, pre-cleaning article key."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,read,require,sha
from direct_study.external import cue,clean
from direct_study.overlap import terms
from evidence_study.annual_trial import same
from evidence_study.audit import parse
from evidence_study.base import HERE,PUBLIC
from evidence_study.numeric_data import (QUAN,HASHES,get_rows,key_for,rank,snippets)
from evidence_study.target_score import SKIP
from transfer_study.release import write_once

DIR = HERE/'pool'
PAPER = 'docs/EVIDENCE_POOL.md'
PLAN = '7987059579b4c39713fd5d4c2fa665678a80b593e206a1b3abcba2745c81ed5f'
FILES = [PAPER,'evidence_study/pool.py','evidence_study/audit.py','evidence_study/target_score.py',
         'evidence_study/numeric_data.py','direct_study/external.py','direct_study/overlap.py']
DROPS = ('length','unrelated','little','near','cap')
RISK = ('empty','syntax','cues')
OUT = PUBLIC/'pool_cases.json'
METRICS = PUBLIC/'pool_metrics.json'


def first_gate(s,text,chosen):
    if not s:
        return 'empty'
    if '<|' in s or '|>' in s:
        return 'syntax'
    if cue(s):
        return 'cues'
    if not 8<=len(s.split())<=145 or len(s)>850:
        return 'length'
    w,q = terms(s),terms(text)
    if not any(not word.isdigit() for word in w&q):
        return 'unrelated'
    if len(w-q)<4:
        return 'little'
    if any(len(w&terms(t))>=.65*len(w|terms(t)) for t in chosen):
        return 'near'
    return 'cap' if len(chosen)>=3 else 'kept'


def trace(text,mapping):
    """Keep every raw position. For duplicates the mapping points back to the first occurrence."""
    kept,added,seen,ledger = [],[],{},[]
    for question in mapping:
        for original in question['top_k_doc']:
            line = clean(original)
            if line in seen:
                ledger.append(seen[line])
                continue
            seen[line] = len(ledger)+1
            gate = first_gate(line,text,kept)
            ledger.append(gate)
            if gate=='kept':
                kept.append(line)
            if gate in DROPS:
                added.append(line)
    require(kept==snippets(text,mapping),'Original selection not recoverable')
    return ledger,kept,added


def inputs():
    require(sha(ROOT/PAPER)==PLAN and all(sha(QUAN/k)==v for k,v in HASHES.items() if k.startswith('val_')),
            'Different source or plan')
    original = read(QUAN/'val_claims_quantemp.json')
    mapping = read(QUAN/'val_claimdecomp_evidence_question_mapping.json')
    count = Counter(r['claim'] for r in mapping)
    pool = {r['claim']:r['evidences'] for r in mapping if count[r['claim']]==1}
    offsets = {r['id']:r['offset'] for r in key_for('new')}
    ledger, index, packets = {},{},[]
    main = {v['case'] for v in read(PUBLIC/'news_cases.json') if v['panel']=='main'}
    for item in sorted(get_rows('new'),key=lambda r:rank('all-pool',r['id'])):
        case = rank('anon',item['id'])[:18]
        raw = original[offsets[item['id']]]['claim']
        require(clean(raw)==item['text'] and raw in pool and case not in ledger,'Ambiguous raw input')
        ledger[case],kept,added = trace(item['text'],pool[raw])
        require(kept==[r['answer'] for r in item['evidence']],'Actual model evidence differs')
        if added and case in main and case!=SKIP:
            idx = f'Z{len(packets)+1:03d}'
            index[idx] = case
            packets.append(dict(id=idx,text=item['text'],evidence=kept+added,original=len(kept)))
    require(len(ledger)==700 and len(packets)==51 and SKIP in main,'Unexpected passage count')
    return ledger,index,packets


def prepare(create=False):
    ledger,index,items = inputs()
    return stamp(DIR/'plan.json',dict(sources=bind(FILES),news=sha(PUBLIC/'news_cases.json'),
        notes=sha(PUBLIC/'reading_cases.json'),target=sha(PUBLIC/'target_cases.json'),
        ledger=same(DIR/'ledger.json',ledger,create),mapping=same(DIR/'mapping.json',index,create),
        blind=same(DIR/'blind.json',items,create)),create)


def batch():
    plan = read(DIR/'plan.json')
    require(bind(FILES)==plan['sources'] and sha(DIR/'blind.json')==plan['blind'],'Changed inputs')
    return read(DIR/'blind.json')


def show(first,n):
    for item in batch()[first-1:first-1+n]:
        print(item['id'],item['text'])
        for i,s in enumerate(item['evidence'],1):
            print(('+' if i>item['original'] else '')+str(i),s)


def save(first,body):
    require(not (DIR/'ratings.lock.json').exists() and 1<=first<=len(batch()),'Read already sealed')
    rows = [f'Z{first+i:03d}\t'+s.replace('|','\t') for i,s in enumerate(body.strip().splitlines())]
    parse(rows,batch()[first-1:first-1+len(rows)])
    output = DIR/'notes'/f'Z{first:03d}.tsv'
    output.parent.mkdir(parents=True,exist_ok=True)
    previous = sorted(p for p in output.parent.glob('Z*.tsv') if p!=output)
    require(sum(len(p.read_text(encoding='utf8').splitlines()) for p in previous)==first-1,'Out of sequence')
    write_once(output,('\n'.join(rows)+'\n').encode('utf8'))
    print(rows[0][:4],rows[-1][:4])


def seal(create=False):
    setup = prepare()
    files = sorted((DIR/'notes').glob('Z*.tsv'))
    votes = parse([line for p in files for line in p.read_text(encoding='utf8').splitlines()],batch())
    return stamp(DIR/'ratings.lock.json',dict(input=setup,files=[sha(p) for p in files],
                 notes=same(DIR/'ratings.json',votes,create)),create)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['ready','seal','verify'])
    run = cli.parse_args().mode
    print(prepare(True) if run=='ready' else seal(run=='seal'))
