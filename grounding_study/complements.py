"""Counterfactual comparisons without another source lookup or candidate-led filtering."""
import argparse
from .core import Panel,metadata,documents,uid,sha,require,OUT,packet,EMPTY
from .views import ABSENT

NAMES=('cross_dev','cross_test','numeric','speech')


def build(source,create):
    p=Panel(source+'_controls')
    for r in documents(source):
        require(not r['context'],'Control assumes no context')
        texts=[v['answer'] for v in r['evidence']]
        p.add(r['text'],dict(bare=[EMPTY]),id=r['id'])
        mask=packet(ABSENT,texts)
        require(p.packets.setdefault(mask['id'],mask)==mask,'Collision')
        p.index[-1]['cases']['masked']=mask['id']
    info=dict(original=len(p.index),unique=len(p.packets))
    print(source,info,p.commit(['complements','views'],dict(parent=metadata(source)[1],
        design=sha(OUT/'CONTROLS.md')),info,create))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('freeze','verify'))
    for name in NAMES:
        build(name,cli.parse_args().verb=='freeze')
