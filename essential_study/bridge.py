"""Replay the historical 200 on signed direct-study packets. A separate diagnostic
replaces only the checklist for the confirmed subset. No verdict, rationale or review
metadata enters the model. These historical samples do not qualify as new holdout data.
"""
import argparse
import os
from pathlib import Path
from collections import Counter
from direct_study.common import inputs as original
from direct_study.boundary import check_cohort
from .core import (ROOT,EXP,RUN,VOTE,sha,require,read,stamp,save_group,doc,unique,
                   rank,opaque,persist,digest_code,inputs)
from .intake import CONFIRMED
from .inference import plan


def reviewed_checklist(source,rows,create=False):
    """Adapter for read-only, reviewed facts. No generation journal or model claim."""
    folder=RUN/'generated'/'reference_checklist'/'extract'
    cfg=dict(origin='Two human reviews and confirmation after Agent prefill',
             model_generated=False,reference=source,plan=plan(),
             method='Provided propositions only. Plan is the downstream consumer contract.')
    session=stamp(folder/'session.json',cfg,create)
    output=persist(folder/'output.json',rows,create)
    return stamp(folder/'sealed.json',dict(session=session,output=output,kind='reference_input'),create)


def freeze(create=False):
    root=EXP/'direct_20261214'
    packets=original('bridge')
    source=root/'data/bridge.answers.json'
    require(sha(source)==check_cohort()['stages']['bridge']['answers'],'Changed bridge references')
    key=unique(read(source))
    official=ROOT/'data/next_eval_v2/dataset.json'
    old=unique(read(official)['samples'])
    reviewed=Path(os.environ['KEYFACT_REVIEW'])
    require(sha(reviewed)==CONFIRMED and sha(official)==read(
        ROOT/'reports/next_eval_news_20261129.publication.json')['gold_sha256'],'Annotation drift')
    ref=unique(read(reviewed)['items'])
    require(len(old)==len(key)==len(packets)==200 and len(ref)==60,'Unexpected bridge size')
    require(not {d['text'] for d in inputs('dev')}&{d['text'] for d in packets},'Overlapping packets')
    review=[]
    docs={True:{},False:{}}
    answers={True:[],False:[]}
    for packet in packets:
        src=key[packet['id']]
        k=src['old_id']
        text=packet['text']
        require(old[k]['text']==text and old[k]['gold']['verdict']==src['verdict'],'Bridge join drift')
        r=doc(text,packet['evidence'],packet['context'])
        claim=opaque(text)
        is_reviewed=k in ref
        if is_reviewed:
            require(text==ref[k]['text'],'Different text for human review')
            facts=[dict(proposition=v['proposition']) for v in ref[k]['facts']]
            review.append(dict(id=claim,facts=facts,clean=True))
        docs[is_reviewed][r['id']]=r
        answers[is_reviewed].append(dict(id=claim,group=claim,truth=VOTE[src['verdict']],
                        cases=dict(main=r['id']),legacy_id=packet['id'],reference_id=k))
    review=sorted(review,key=lambda x:x['id'])
    supplied=reviewed_checklist(CONFIRMED,review,create)
    require({x['id'] for x in review}==set(unique(read(RUN/'data/legacy60.json'))),
            'Unreviewed sentences in substitution panel')
    results={}
    for name in ('bridge60','bridge140','reviewed60'):
        group=name!='bridge140'
        records=sorted(answers[group],key=lambda x:rank('old',x['id']))
        require(Counter(r['truth'] for r in records)==dict(S=30 if group else 70,
                R=30 if group else 70),'Unbalanced subgroup')
        data=save_group(name,docs[group],records,create)
        results[name]=stamp(RUN/'data'/(name+'.lock.json'),dict(data=data,propositions=supplied,
               note='Exploratory after legacy extraction inspection',old=sha(source),
               prior=sha(root/'data/bridge.inputs.json'),code=digest_code('bridge.py')),create)
    require(inputs('bridge60')==inputs('reviewed60'),'Input drift on checklist substitution')
    return results


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(freeze(cli.parse_args().create))
