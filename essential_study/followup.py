"""The 23 suspected partial cases and the separate vendor correction sensitivity."""
import argparse
import csv
import os
from pathlib import Path

from direct_study.overlap import terms
from .core import (RUN,inputs,labels,unique,require,rank,sha,doc,stamp,save_group,
                   digest_code,read,persist)

NOTES='c4e4f02761ce0d71a080305785baa671b1dc6be7f33dc3f90a88747759848709'
RECHECK='69a388c84ad74e4056e99b757e403ba922f740d758808866ae912d661bc36107'
ARCHIVE='0b202f6ac8bad66b70b9e344c07155e3f1ce9338f86192af072b56ce448dfc43'


def pending():
    src=Path(os.environ['KEYFACT_SILVER']).parents[1]/'08_重写清单_20261217'/'内部_理由核查草稿.json'
    require(sha(src)==RECHECK,'Updated correction list. Use a new release.')
    info=read(src)
    ids=unique(info['vendor_recheck'])
    require(not info['changes_applied'] and len(ids)==18,'Unexpected review revision')
    return sorted(ids)


def supplemental_notes():
    p=RUN/'followup_notes.json'
    require(sha(p)==NOTES,'Different evidence collection')
    notes=read(p)
    require(len(notes)==23 and sum(len(x['add']) for x in notes.values())==29 and
            all(x['after'] in ('S','R','U') and x['add'] and
                all(v['url'].startswith('https://') and v['org'] and v['date']
                    and v['note'] and 'https' not in v['note'] for v in x['add'])
                for x in notes.values()),'Untraceable supplement')
    return notes


def verify_numbers():
    p=RUN/'state_counts.csv'
    require(sha(p)==ARCHIVE,'Different state snapshot')
    with p.open(encoding='utf8') as file:
        table=[r for r in csv.DictReader(file) if r['date']=='2020-04-12']
    for k,v in [('cases',191425),('deaths',12116)]:
        order=sorted(table,key=lambda r:int(r[k]),reverse=True)
        require(order[0]['state']=='New York' and int(order[0][k])==v,'State rank changed')
        if k=='cases':
            require(order[1]['state']=='New Jersey' and int(order[1][k])==61850,'Runner up')
    require(len(table)==55 and 70112+35678+21537+418==127745,'Different population or total')


def select_distractors(answers,base):
    # Auxiliary length control. Only actual notes from other topics. Never sent in normal usage.
    selected={}
    for code in sorted(answers):
        source=base[code]
        pool=[k for k in answers if k!=code and len(answers[k])==len(answers[code])]
        def cost(k):
            text=' '.join(answers[k])
            return (len(terms(text)&terms(source['text'])),
                    abs(len(text.split())-len(' '.join(answers[code]).split())),rank('placebo',code,k))
        selected[code]=min(pool,key=cost)
    return selected


def prepare(create=False):
    verify_numbers()
    questions=unique(inputs('dev'))
    records=labels('dev')
    rework=pending()
    require(set(rework)<=set(unique(records)),'Orphan correction')
    review=persist(RUN/'data/correction.json',rework,create)
    notes=supplemental_notes()
    subset={r['id']:questions[r['cases']['main']] for r in records
            if r['level'] and r['human'][0] in ('S','R') and r['agent']=='U'}
    require(set(subset)==set(notes),'Selective supplement')
    extras={k:[v['note'] for v in x['add']] for k,x in notes.items()}
    controls=select_distractors(extras,subset)
    packets={}
    answers=[]
    for code,row in sorted(subset.items()):
        cases={}
        for arm,addition in [('matched',code),('unrelated',controls[code])]:
            d=doc(row['text'],[*row['evidence'],*extras[addition]],row['context'])
            cases[arm]=d['id']
            packets[d['id']]=d
        answers.append(dict(id=code,original=row['id'],cases=cases,after=notes[code]['after'],
                   control_from=controls[code],
                   later=any(v['role']=='retrospective' for v in notes[code]['add'])))
    require(len(packets)==46,'Panel size drift')
    group=save_group('followup',packets,answers,create)
    return stamp(RUN/'data/followup.lock.json',dict(data=group,notes=NOTES,
               pending=RECHECK,list=review,counts=ARCHIVE,dev=sha(RUN/'data/dev.lock.json'),
               code=digest_code('followup.py')),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(prepare(cli.parse_args().create))
