"""Unchanged historical statements, ablated prompt sides, and the frozen new method."""
from argparse import ArgumentParser
from .core import (RUN,OUT,require,read,documents,labels,keyed,metadata,packet,
                   Panel,EMPTY,bind,sha,save,stamp)
from .views import ABSENT
from .apply import frozen
from .signals import read_bank
from .candidate import READERS,TRIALS,variants,controls,readings
from .intervention import replay,assess
from .assessment import totals

FILES=['grounding_study/'+k+'.py' for k in
       ('core','masked','assessment','candidate','apply','intervention','signals')]


def build(name,write):
    p=Panel(name+'_controls')
    for row in documents(name):
        p.add(row['text'],dict(bare=[EMPTY]),context=row['context'],id=row['id'])
        mask=packet(ABSENT,[r['answer'] for r in row['evidence']],row['context'])
        require(mask['evidence']==row['evidence'] and
                p.packets.setdefault(mask['id'],mask)==mask,'Unexpected packet structure')
        p.index[-1]['cases']['masked']=mask['id']
    info=dict(packets=len(p.packets),rows=len(p.index))
    receipt=p.commit(['masked','views'],dict(source=metadata(name)[1],design=sha(OUT/'MASKED.md'),
        original=sha(RUN/'comparisons/matched.lock.json'),files=bind(FILES)),info,write)
    print(name,info,receipt,flush=True)


def observe(name,models,cfg):
    current=read_bank(name)
    related=read_bank(name+'_controls')
    idx=labels(name+'_controls')
    lookup=keyed(idx)
    ctrl=related.baseline()
    merged=readings(models,controls(current,related,idx))
    raw={r['id']:variants(r,cfg) for r in merged}
    previous=keyed(replay(name)[0]['rows'])
    prior=keyed(labels('matched'))
    repeated=0
    results={}
    for r in labels(name):
        votes={}
        hidden={}
        for key,v in r['cases'].items():
            votes[key]=raw[v]
            require(all(votes[key][m]==previous[r['id']]['votes'][key][m] for m in READERS),
                    'Original outputs moved')
            hidden[key]=ctrl[lookup[v]['cases']['masked']]
            repeated+=1
            blank=lookup[v]['cases']['bare']
            require(blank==prior[r['id']]['cases']['bare'] and
                    ctrl[blank]==previous[r['id']]['votes']['bare'],'Different same-statement result')
        results[r['id']]=dict(votes=votes,hidden=hidden)
    return results,{name:current.digest,name+'_controls':related.digest},repeated


def evaluate(write):
    models,cfg,reg=frozen()
    rows,one,n=observe('matched',models,cfg)
    pos,two,m=observe('position',models,cfg)
    index=labels('matched')
    require(set(rows)==set(pos)==set(keyed(index)),'Incomplete study')
    for sid,r in pos.items():
        for k in ('votes','hidden'):
            rows[sid][k].update(r[k])
    values=[rows[r['id']]['votes'] for r in index]
    y=[r['truth'] for r in index]
    masked={m:{v:totals(y,[rows[r['id']]['hidden'][v][m] for r in index])
              for v in values[0]} for m in READERS}
    summary={}
    for method in ('X','raw','no_edit','equal','passage','statement'):
        primary=assess(index,method,values,False)
        control=assess(index,method,values,True)
        require(primary['overall']==control['overall'],'Panel disagreement')
        primary['effect'].update(control['effect'])
        primary.update(position=control['position'],lost=control['lost'])
        summary[method]=primary
    digest=save(RUN/'comparisons/masked.json',dict(summary=summary,masked=masked,
        rows=rows,checks=n+m),write)
    print('Full X', {k:v['correct'] for k,v in summary['X']['overall'].items()})
    print('Masked C',{k:v['correct'] for k,v in masked['C'].items()})
    return stamp(RUN/'comparisons/masked.lock.json',dict(registered=reg,materials={**one,**two},
              prior={k:replay(k)[1] for k in ('matched','position')},files=bind(FILES),
              payload=digest),write)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('freeze','check','seal','verify'))
    action=cli.parse_args().verb
    if action in ('freeze','check'):
        for name in ('matched','position'):
            build(name,action=='freeze')
    else:
        print(evaluate(action=='seal'),flush=True)
