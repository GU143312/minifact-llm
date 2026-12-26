"""Local verification of registrations, controls and hashes. No live model loads."""
import argparse
import math
from collections import Counter
from .core import (RUN,ROOT,EXP,OUT,CODE,read,sha,require,bind,labels,VOTE,unique,object_sha,inputs)
from . import inference, choice, independent, intake, bridge, followup
from . import augment, enriched, blind, semantic, focus, intervention, ledger, distractor
from .compare import execute

TAGS=(*independent.NAMES,'distractor','pool80')
EXTRACT=('legacy60','dev','bridge140','news','science','twins')


def check_map(mapping):
    require(mapping==bind(list(mapping)), 'Registration code does not match')


def seals():
    pre=read(RUN/'protocol.v2.lock.json')
    plan=read(RUN/'automatic.lock.json')
    extra=read(RUN/'sensitivity.lock.json')
    require(pre['prior']==sha(RUN/'protocol.lock.json') and
            pre['protocol']==sha(OUT/'PROTOCOL.md') and pre['plan']==inference.plan() and
            pre['compare']==sha(CODE/'compare.py') and pre['intake']==sha(CODE/'intake.py'),
            'Preflight registration drift')
    require(plan['protocol']==sha(RUN/'protocol.v2.lock.json') and
            plan['primary']=='news.lex.K-D','Wrong primary registration')
    check_map(plan['sources'])
    check_map(extra['code'])
    for group,digest in {**plan['samples'],**extra['panels']}.items():
        require(sha(RUN/'data'/(group+'.lock.json'))==digest, 'Changed sample lock')
    require(sha(RUN/'data/correction.json')==read(RUN/'data/followup.lock.json')['list'],
            'Change to rationale flags')
    require(pre['utc']<plan['utc']<read(RUN/'generated/dev/guided/sealed.json')['utc'] and
            read(RUN/'choice.lock.json')['utc']<read(RUN/'compare/news/baseline/lock.json')['utc'],
            'Unexpected registration sequence')
    choice.registration()
    independent.design()
    return True


def original_bridge(partial=False):
    folder=EXP/'direct_20261214/final'
    filename=folder/'bridge.predictions.json'
    require(sha(filename)==read(folder/'predictions.lock.json')['predictions']['bridge'],
            'Archival comparison changed')
    prior=unique(read(filename)['rows'])
    score=Counter()
    matches=Counter()
    n=0
    for group in (['bridge60'] if partial else ['bridge60','bridge140']):
        current=ledger.sealed(group)
        for r in labels(group):
            old=prior[r['legacy_id']]
            new=current[r['cases']['main']]['votes']
            for m,k in [('D','D'),('C','candidate')]:
                score[m]+=int(VOTE[old[k]]==r['truth'])
                matches[m]+=int(new[m]==VOTE[old[k]])
            n+=1
    require(n==(60 if partial else 200),'Incomplete bridge')
    return dict(n=n,previous_bf16=dict(score),identical=dict(matches))


def controls():
    steps=[]
    for name in TAGS:
        if name!='reviewed60':
            for signal in ('baseline','newer','NLI'):
                path=RUN/'compare'/name/signal/'lock.json'
                r=read(path)
                require(r['n']==len(inputs(name)), 'Wrong size for reader')
                steps.append(dict(group=name,signal=signal,n=r['n'],seconds=r['seconds'],
                                  utc=r['utc'],seal=sha(path)))
    for family,groups in [('generated',[*TAGS,'legacy60']),('choices',independent.NAMES),
                          ('independent',independent.NAMES)]:
        for name in groups:
            if family=='generated':
                tasks=(['extract'] if name in EXTRACT else [])+(['guided'] if name=='reviewed60'
                       else [] if name=='legacy60' else ['flat','guided'])
            elif family=='choices':
                tasks=(choice.SYNTAX if name=='dev' else [])+['rotation']
            else:
                tasks=['']
            for task in tasks:
                folder='independent_v2' if family=='independent' else family
                path=RUN/folder/name/task/'sealed.json'
                r=read(path)
                require(r['session']==sha(path.parent/'session.json') and
                        r['output']==sha(path.parent/'output.json') and
                        r['journal']==object_sha([sha(t) for t in sorted(
                            (path.parent/'journal').glob('*.json'))]),'Altered journal')
                steps.append(dict(group=name,signal=task or 'independent',n=r['n'],
                            seconds=r['seconds'],utc=r['utc'],seal=sha(path)))
    return steps


def replay(tags):
    for name in tags:
        require(name in TAGS,'Unknown replay group')
        source=independent.SOURCES.get(name,name.removesuffix('_retrieval'))
        if name in ('distractor','pool80'):
            source='news'
        if name=='bridge60':
            inference.process('legacy60','extract','legacy60')
        if name!='reviewed60':
            execute(name,'verify')
            if name in EXTRACT:
                inference.process(name,'extract',name)
            inference.process(name,'flat',source)
        inference.process(name,'guided',source)
        ledger.collect(name)
        print('replayed primary records',name,flush=True)


def data_only():
    seals()
    intake.development()
    intake.reference()
    followup.prepare()
    bridge.freeze()
    semantic.align()
    focus.audit()
    blind.sample()
    enriched.register()
    intervention.register()
    distractor.register()
    print('Local registrations, source alignments and intervention plans match')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('purpose', choices=['sources','primary','choices','all_seals'])
    cli.add_argument('tags',nargs='*')
    args=cli.parse_args()
    if args.purpose=='sources':
        data_only()
    elif args.purpose=='primary':
        replay(args.tags or TAGS)
    elif args.purpose=='choices':
        for name in (args.tags or independent.NAMES):
            source=independent.SOURCES.get(name,name.removesuffix('_retrieval'))
            for task in (choice.SYNTAX if name=='dev' else [])+['rotation']:
                choice.run(name,task,source)
    else:
        data_only()
        for group in ('news','science'):
            augment.augmented(group)
        distractor.retrieval()
        steps=controls()
        print(len(steps),'checks',math.fsum(v['seconds'] for v in steps), original_bridge())
