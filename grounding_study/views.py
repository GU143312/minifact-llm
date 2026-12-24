"""Construct evidence controls without consulting case labels or publisher metadata."""
from argparse import ArgumentParser
from direct_study.overlap import terms
from .core import (RUN,OUT,EMPTY,Panel,require,order,keyed,sha,stamp,bind,read,metadata)
from .rank import single,GROUPS
from .pools import get,plan

ABSENT='The original statement has been withheld.'
# The same text appears under every passage-only control.
VIEWS=('lex','focus','lead','next','bare','masked','lex_masked','sham')


def foil(rows,selected):
    # Deterministic cycles. Use only the claim and the two passages. Supply is permuted once.
    order0=sorted(rows,key=lambda x:order('sham',x['id']))
    n=len(order0)
    require(n>=2,'Need at least two claims')
    a=[terms(d['text']) for d in order0]
    b=[terms(' '.join(d['passages'][i] for i in selected[d['id']]['focus'])) for d in order0]
    shift=min(range(1,n),key=lambda t:(sum(len(v&b[(i+t)%n]) for i,v in enumerate(a)),t))
    mapped={d['id']:order0[(i+shift)%n]['id'] for i,d in enumerate(order0)}
    require(len(set(mapped.values()))==n and all(x!=v for x,v in mapped.items()),'Bad swap')
    return mapped


def create(group,write):
    docs=get(group)
    lookup=keyed(docs)
    readings,frozen=single(group)
    selections=keyed(readings)
    require(lookup.keys()==selections.keys(),'Missing choices')
    exchange=foil(docs,selections)
    panel=Panel(group)
    flags=0
    for d in docs:
        key=d['id']
        s=selections[key]
        a,b=[[d['passages'][i] for i in s[k]] for k in ('lex','focus')]
        donor=exchange[key]
        wrong=[lookup[donor]['passages'][i] for i in selections[donor]['focus']]
        flags+=int(bool(terms(d['text'])&terms(' '.join(wrong))))
        panel.add(d['text'],dict(lex=a,focus=b,lead=[b[0]],next=[b[1]],bare=[EMPTY],sham=wrong),
                  id=key,donor=donor,lex=s['lex'],focus=s['focus'])
        # Only content-addressed packets reach the running models. Labels are joined later.
        from .core import packet
        for k,source in [('masked',b),('lex_masked',a)]:
            item=packet(ABSENT,source)
            require(panel.packets.setdefault(item['id'],item)==item,'Masked input collision')
            panel.index[-1]['cases'][k]=item['id']
        require(set(panel.index[-1]['cases'])==set(VIEWS),'Unregistered view')
    deps=dict(inputs=plan(group)[1],selection=frozen,design=sha(OUT/'RETRIEVAL.md'))
    info=dict(n=len(docs),changes=sum(r['lex']!=r['focus'] for r in readings),
              donor_overlap=flags,unique=len(panel.packets))
    print(group,info,panel.commit(['rank','views','pools'],deps,info,write),flush=True)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('task',choices=('freeze','verify'))
    cli.add_argument('groups',nargs='+',choices=GROUPS)
    args=cli.parse_args()
    for name in args.groups:
        create(name,args.task=='freeze')
