"""SciFact interventions. Each item uses one article. Abstract title and labels are withheld."""
import argparse
from collections import Counter
import json
import tarfile

from .core import (RUN,sha,stamp,digest_code,bind,rank,opaque,persist,require,
                   doc,save_group,inputs)
from .history import prior
from .retrieval import pick

ARCHIVE=RUN/'scifact.tar.gz'
DIGEST='11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be'
MAPPING={'SUPPORT':'S','CONTRADICT':'R'}
TARGET={'R':100,'S':100,'U':60}
# No test labels, fixed hash selection within classes, never tune on either split.


def load(part):
    require(part in ('claims_train','claims_dev','corpus'),'Unexpected SciFact file')
    with tarfile.open(ARCHIVE,'r:gz') as z:
        return [json.loads(s) for s in z.extractfile('data/'+part+'.jsonl')]


def panel(index):
    raw=load('corpus')
    bodies={row['doc_id']:row['abstract'] for row in raw}
    require(len(bodies)==len(raw),'Duplicate abstract')
    options=[]
    for split in ('dev','train'):
        for row in load('claims_'+split):
            docs=row['cited_doc_ids']
            ev=row['evidence']
            if len(docs)!=1 or set(ev)-{str(docs[0])}:
                continue
            paper=docs[0]
            abstract=bodies[paper]
            if not 4<=len(abstract)<=22 or not all(s.strip() for s in abstract):
                continue
            if sum(len(v.split()) for v in abstract)>420 or len(row['claim'].split())>55:
                continue
            support=ev.get(str(paper),[])
            label='U'
            sets=[]
            if support:
                label=MAPPING[support[0]['label']]
                require(all(MAPPING[s['label']]==label and s['sentences'] for s in support),'Ambiguous rationale')
                sets=[sorted(set(s['sentences'])) for s in support]
            key=sorted({v for group in sets for v in group})
            require(all(0<=v<len(abstract) for v in key),'Bad rationale index')
            if len(abstract)<2*len(key)+1 or len(abstract)-len(key)<3:
                continue
            options.append(dict(original=row['id'],split=split,article=paper,text=row['claim'],
                            target=label,rationales=sets,key=key,body=abstract))
    unique_choices=set()
    result=[]
    exclusions=Counter()
    for label,need in TARGET.items():
        found=0
        for row in sorted([v for v in options if v['target']==label],
                          key=lambda v:(v['split']!='dev',rank('paper',v['original']))):
            if row['article'] in unique_choices:
                exclusions['same_abstract']+=1
                continue
            reason=index.reason(row['text'],snippets=row['body'])
            if reason:
                exclusions[reason]+=1
                continue
            index.add(row['text'],snippets=row['body'])
            unique_choices.add(row['article'])
            result.append(row)
            found+=1
            if found==need:
                break
        require(found==need,f'Insufficient articles for {label}: {found}')
    require(len(unique_choices)==len(result),'Abstract reused')
    return sorted(result,key=lambda r:rank('paper-order',r['article'])),dict(exclusions)


def arrangements(text,pool,required):
    whole=list(range(len(pool)))
    methods={'main':whole,'lex':sorted(pick(text,pool))}
    if required:
        keep=[i for i in whole if i not in required]
        # Equal number of removed sentences. Match length, then use a stable randomized tie break.
        sham=set()
        for j in sorted(required,key=lambda i:-len(pool[i].split())):
            sham.add(min((i for i in keep if i not in sham),
                key=lambda i:(abs(len(pool[j].split())-len(pool[i].split())),rank('sham',text,i))))
        methods.update(gap=keep,sham=[i for i in whole if i not in sham],only=sorted(required))
    return methods


def complete(indices,alternatives):
    return any(set(a)<=set(indices) for a in alternatives)


def freeze(create=False):
    require(sha(ARCHIVE)==DIGEST,'Unexpected SciFact archive')
    ix,h=prior()
    for d in inputs('news'):
        ix.add(d['text'],snippets=[e['answer'] for e in d['evidence']])
    sample,reasons=panel(ix)
    del ix
    packets={}
    notes=[]
    pools={}
    for item in sample:
        text=item['text']
        pool=item['body']
        k=item['key']
        claim=opaque(text)
        indices=arrangements(text,pool,k)
        pools[claim]=dict(text=text,pool=pool,first=pick(text,pool))
        cases={}
        for name,ids in indices.items():
            d=doc(text,[pool[i] for i in ids])
            packets[d['id']]=d
            cases[name]=d['id']
        if k:
            require(complete(indices['main'],item['rationales']) and complete(indices['sham'],item['rationales'])
                    and not set(indices['gap']) & set(k) and len(indices['gap'])==len(indices['sham']),
                    'Failed intervention construction')
        notes.append(dict(id=claim,group=opaque(item['article']),truth=item['target'],
                     cases=cases,views=indices,split=item['split'],article=item['article'],
                     rationales=item['rationales'],upstream=item['original'],key=k))
    require(len(pools)==len(notes) and Counter(n['truth'] for n in notes)==TARGET,'Cohort drift')
    print(Counter((n['truth'],n['split']) for n in notes),reasons,len(packets),flush=True)
    pools_lock=persist(RUN/'data/science.pool.json',pools,create)
    data=save_group('science',packets,notes,create,dict(exclusion=reasons))
    return stamp(RUN/'data/science.lock.json',dict(data=data,pool=pools_lock,archive=DIGEST,
             code={**digest_code('history.py','science.py','retrieval.py'),**bind(['direct_study/overlap.py'])},
             protocol=sha(RUN/'protocol.v2.lock.json'),news=sha(RUN/'data/news.lock.json'),prior=h),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(freeze(cli.parse_args().create))
