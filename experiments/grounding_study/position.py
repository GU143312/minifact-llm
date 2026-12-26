"""Post-hoc controls for the matched passage comparison. Scores never enter this module."""
import argparse
from .core import (OUT, RUN, sha, metadata, labels, keyed, Panel, documents, require, read)
from .matched import foil_map


def make(create):
    base=keyed(documents('matched'))
    ref=keyed(labels('matched'))
    def two(i):
        return [v['answer'] for v in base[ref[i]['cases']['two']]['evidence']]
    rows=[dict(name=k,text=base[v['cases']['two']]['text'],review=' '.join(two(k)))
          for k,v in ref.items()]
    remap,bound=foil_map(rows)
    p=Panel('position')
    gaps=[]
    for k,r in ref.items():
        ask=base[r['cases']['review']]
        item=ask['evidence'][0]['answer']
        a,b=two(k)
        other=remap[k]['name']
        unrelated=two(other)
        gaps.append(abs(len(' '.join(unrelated).split())-len((a+' '+b).split())))
        views=dict(first=[item,a,b],foreign_first=[item,*unrelated],
                   foreign_last=[*unrelated,item],one=[a,item],second=[b,item])
        p.add(ask['text'],views,context=ask['context'],id=k,truth=r['truth'],
              group=r['group'],other=other)
    require(len(set(t['other'] for t in p.index))==len(ref)==256 and max(gaps)==bound,'Bad assignment')
    result=p.commit(['matched','position'],dict(matched=metadata('matched')[1],
                    seen=sha(RUN/'dc/matched/baseline/lock.json'),protocol=sha(OUT/'POSITION.md')),
                    dict(max_gap=bound,total_gap=sum(gaps),items=len(gaps)),create)
    print(result,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('choice',choices=('freeze','verify'))
    make(cli.parse_args().choice=='freeze')
