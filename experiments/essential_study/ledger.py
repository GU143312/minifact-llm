"""Join exclusively by packet hashes after the prediction streams have been sealed."""
import argparse
from collections import Counter
from .core import (RUN,inputs,labels,require,unique,object_sha,opaque,read,sha,persist,VOTE)
from .prompts import reconcile
from .relaxed import relaxed
from .inference import load_results


def raw(name,task):
    folder=RUN/'generated'/name/task
    journal=sorted((folder/'journal').glob('*.json'))
    require(read(folder/'sealed.json')['journal']==object_sha([sha(p) for p in journal]),
            'Unsealed generation log')
    return unique([item for f in journal[1:-1] for item in read(f)['outputs']])


def results(name,task):
    return unique(load_results(name,task))


def readers(name):
    path=RUN/'compare'/name
    data=read(path/'DC.json')
    lock=read(path/'DC.lock.json')
    require(lock['cases']==object_sha(data) and lock['stage']==sha(path/'input.lock.json') and
        read(path/'inputs.json')==inputs(name),'Mismatched D/C')
    return unique(data)


def measure(name,source=None):
    if source is None:
        source={'followup':'dev','bridge60':'legacy60','enriched':'news','masked':'dev','distractor':'news','pool80':'news',
                'reviewed60':'reference_checklist'}.get(name,name.removesuffix('_retrieval'))
    facts=results(source,'extract')
    k=results(name,'guided')
    journal=raw(name,'guided')
    base='bridge60' if name=='reviewed60' else name
    p=results(base,'flat')
    plain=raw(base,'flat')
    dc=readers(base)
    docs=unique(inputs(name))
    require(k.keys()==p.keys()==dc.keys()==journal.keys()==plain.keys()==docs.keys(),'Missing model outputs')
    require(read(RUN/'generated'/name/'guided/session.json')['parent']==
            sha(RUN/'generated'/source/'extract/sealed.json'),'Mismatched checklist source')
    rows={}
    for key,d in docs.items():
        fid=opaque(d['text'])
        hints=facts[fid]
        full=k[key]
        length=len(d['evidence'])
        count=len(hints['facts'])
        audit=relaxed(journal[key]['raw'],max(1,count),length,journal[key]['finished'])
        flat=relaxed(plain[key]['raw'],0,length,plain[key]['finished'])
        votes=dict(D=VOTE[dc[key]['baseline']],C=VOTE[dc[key]['experimental']],P=p[key]['vote'],
                   K=full['vote'],G=full['guard'],P2=flat['vote'],K2=audit['vote'],
                   G2=reconcile(audit,hints['clean']))
        for a,b in [('P','P2'),('K','K2')]:
            require(votes[a]=='X' or votes[a]==votes[b],'Sensitivity changed a valid decision')
        rows[key]=dict(claim=fid,votes=votes,links=full['links'],relaxed_links=audit['links'],
                  links_valid=full['valid'],nli_deferred=dc[key]['deferred_nli_pairs'],
                  clean=hints['clean'],length=length,count=count,format_p=p[key]['valid'])
    return rows


def collect(name,create=False):
    rows=measure(name)
    if name=='dev':
        for d in labels(name):
            require(all(rows[d['cases']['main']]['votes'][m]==d[m] for m in ['D','C']),
                    'D or C did not reproduce the original label')
    persist(RUN/'results'/(name+'.json'),rows,create)
    return rows


def sealed(name):
    return read(RUN/'results'/(name+'.json'))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('name',nargs='+')
    cli.add_argument('--create',action='store_true')
    args=cli.parse_args()
    for study in args.name:
        data=collect(study,args.create)
        print(study,len(data),sum(x['links_valid'] for x in data.values()),
              {m:dict(Counter(x['votes'][m] for x in data.values())) for m in ('P','K','G')})
