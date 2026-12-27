"""Select evidence without loading reference labels, rationale IDs, source site or scores."""
import argparse
from .core import (RUN,read,require,sha,opaque,unique,inputs,doc,save_group,stamp,digest_code)
from .inference import load_results
from .retrieval import pick


def select(name,base,claims,facts):
    require(name in ('news','science'),'Wrong pool')
    old=unique(base)
    require(claims.keys()==facts.keys(),'Facts must bind to every claim')
    additions={}
    records=[]
    for k in sorted(claims):
        r=claims[k]
        text,pool=r['text'],r['pool']
        require(opaque(text)==k and r['first']==pick(text,pool),'Lexical rank drift')
        readings=dict(lead=r['first'][:1],lex=r['first'],
                      diverse=pick(text,pool,extract={'facts':[]}),
                      target=pick(text,pool,extract=facts[k]))
        mapping={}
        for arm,subset in readings.items():
            require(subset[0]==r['first'][0],'First evidence drift')
            order=sorted(subset) if name=='science' else subset
            d=doc(text,[pool[i] for i in order])
            mapping[arm]=d['id']
            if d['id'] not in old:
                additions[d['id']]=d
            else:
                require(old[d['id']]==d,'Document collision')
        require(mapping['lex'] in old,'Reference reading missing')
        records.append(dict(id=k,mapping=mapping,positions=readings,
                            cases={a:v for a,v in mapping.items() if v in additions}))
    return additions,records


def augmented(name,create=False):
    path=RUN/'data'
    source=path/(name+'.lock.json')
    pool_file=path/(name+'.pool.json')
    require(read(source)['pool']==sha(pool_file),'Changed retrieval pool')
    facts=unique(load_results(name,'extract'))
    packets,records=select(name,inputs(name),read(pool_file),facts)
    tag=name+'_retrieval'
    data=save_group(tag,packets,records,create)
    return stamp(path/(tag+'.lock.json'),dict(data=data,source=sha(source),
                 extraction=sha(RUN/'generated'/name/'extract/sealed.json'),
                 code=digest_code('augment.py','retrieval.py')),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('name',choices=['science','news'])
    cli.add_argument('--create',action='store_true')
    a=cli.parse_args()
    print(augmented(a.name,a.create),len(inputs(a.name+'_retrieval')))
