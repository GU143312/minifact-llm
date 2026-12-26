"""Fixed claim, different information. Research diagnosis on previously used claims only."""
from collections import Counter, defaultdict
import argparse
import re
from direct_study.common import inputs as historic, DATA as DIRECT
from direct_study.external import clean
from direct_study.overlap import terms,words,shingles
from essential_study.news import stream,usable,RAW,DATA_DIGEST,EV_DIGEST
from essential_study.retrieval import pick
from .core import (OUT,OLD,Panel,bind,sha,read,require,object_sha,keyed,order,uid,VERDICT,EMPTY)

DIRECT_META='06a8c84e4b6b16a62ee2ba8d0ee679832253851a7cca44ef78a81a7b68356900'
SCENARIOS=('two','more','plus','review','sham','bare')
SOURCES=['direct_study/overlap.py','direct_study/external.py','essential_study/news.py',
         'essential_study/retrieval.py','essential_study/core.py','alignment_study/claims.py']


def old_set():
    require(sha(DIRECT/'manifest.json')==DIRECT_META and sha(RAW/'claims')==DATA_DIGEST
            and sha(OLD/'evidence.jsonl')==EV_DIGEST,'Source drift')
    src='independent'
    m=read(DIRECT/'manifest.json')['stages'][src]
    path=DIRECT/(src+'.answers.json')
    require(sha(path)==m['answers'],'Historical labels changed')
    key=keyed(read(path))
    out={}
    for d in historic(src):
        r=key[d['id']]
        require(r['input_sha256']==object_sha(d),'Misaligned old case')
        if r['panel']!='liar':
            continue
        require(len(d['evidence'])==1 and len(d['context'])==1,'Unexpected source case')
        out[tuple(words(d['text']))]=dict(name=d['id'],text=d['text'],context=d['context'],
            review=d['evidence'][0]['answer'],truth=VERDICT[r['verdict']])
    require(len(out)==380,'Unexpected historical cohort')
    return out


def candidates(info):
    old=old_set()
    claims={}
    counts=Counter()
    for row in stream(RAW/'claims'):
        if not row['id'].startswith('pomt-'):
            continue
        term=tuple(words(row['text']))
        if term in old:
            claims[row['id']]=old[term]
            counts[term]+=1
    info['joined']=len(counts)
    info['not_unique']=sum(n!=1 for n in counts.values())
    claims={i:d for i,d in claims.items() if counts[tuple(words(d['text']))]==1}
    pool=defaultdict(list)
    for v in stream(OLD/'evidence.jsonl'):
        k=v['ref_id']
        if k not in claims:
            continue
        entry=claims[k]
        passage=clean(v['text'])
        ref=terms(entry['text'])
        words_here=terms(passage)
        if not usable(passage) or len(words_here&ref)<2 or len(words_here-ref)<5:
            continue
        repeats=[entry['review'],*(t for _,t in pool[k])]
        if any(words(passage)==words(other) or shingles(passage)&shingles(other) for other in repeats):
            continue
        pool[k].append((v['id'],passage))
    result=[]
    for k,entry in claims.items():
        if len(pool[k])<3:
            continue
        paths,passages=zip(*pool[k])
        best=pick(entry['text'],passages,k=3)
        result.append(dict(**entry,search=[passages[i] for i in best],
                           source=k,excerpts=[paths[i] for i in best]))
    info['eligible']=dict(Counter(x['truth'] for x in result))
    return result


def flags(text):
    return (bool(re.search(r'\d',text)), bool(re.search(r"\b(says?|said|telling|told|claims?|alleges?)\b",text,re.I)))


def balanced(rows):
    buckets=defaultdict(list)
    for item in sorted(rows,key=lambda x:order('pair',x['name'])):
        buckets[flags(item['text']),item['truth']].append(item)
    for flag in sorted({k[0] for k in buckets}):
        for a,b in zip(buckets[flag,'S'],buckets[flag,'R']):
            yield a,b


def foil_map(rows):
    # Match wording budget without reading outcomes. No replacement, no reference to another result.
    entries=sorted(rows,key=lambda x:(len(x['review'].split()),order('length',x['name'])))
    a=[terms(r['text']) for r in entries]
    b=[terms(r['review']) for r in entries]
    candidates=[]
    for i,r in enumerate(entries):
        options=[j for j,t in enumerate(entries) if j!=i and not (a[i]&b[j])]
        options.sort(key=lambda j:(abs(len(r['review'].split())-len(entries[j]['review'].split())),
                                    order('tie',r['name'],entries[j]['name'])))
        candidates.append(options)
    # Minimum feasible bound on absolute length difference under a perfect matching.
    def assign(limit):
        held={}
        def visit(i,used):
            for j in candidates[i]:
                gap=abs(len(entries[i]['review'].split())-len(entries[j]['review'].split()))
                if gap>limit:
                    break
                if j not in used:
                    used.add(j)
                    if j not in held or visit(held[j],used):
                        held[j]=i
                        return True
            return False
        for i in sorted(range(len(entries)),key=lambda i:len(candidates[i])):
            if not visit(i,set()):
                return None
        return {entries[i]['name']:entries[j] for j,i in held.items()}
    lo,hi=-1,max(len(r['review'].split()) for r in entries)
    while hi-lo>1:
        v=(lo+hi)//2
        if assign(v) is None:
            lo=v
        else:
            hi=v
    result=assign(hi)
    require(result is not None and len(result)==len(entries),'Cannot assign unrelated passages')
    return result,hi


def freeze(create=False):
    info=dict(historical=380)
    pairs=list(balanced(candidates(info)))
    chosen=[x for p in pairs for x in p]
    require(len(pairs)>=50,'Insufficient matched cases')
    wrong,bound=foil_map(chosen)
    info.update(pairs=len(pairs),max_length_gap=bound)
    panel=Panel('matched')
    for a,b in pairs:
        group=uid('pair',a['name'],b['name'])
        for x in (a,b):
            two=x['search'][:2]
            foil=wrong[x['name']]
            scenes=dict(two=two,more=x['search'],plus=two+[x['review']],review=[x['review']],
                        sham=two+[foil['review']],bare=[EMPTY])
            require(tuple(scenes)==SCENARIOS,'Missing intervention')
            panel.add(x['text'],scenes,context=x['context'],id=uid('matched',x['name']),
                      group=group,truth=x['truth'],origin=x['name'],source=x['source'],
                      passages=x['excerpts'],foil=uid('matched',foil['name']),
                      numeric=flags(x['text'])[0],reported=flags(x['text'])[1])
    print(info,flush=True)
    if create is None:
        return
    return panel.commit(['matched'],dict(design=sha(OUT/'EVIDENCE_DESIGN.md'),direct=DIRECT_META,multifc=DATA_DIGEST,
                        search=EV_DIGEST,sources=bind(SOURCES)),info,create)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=('capacity','freeze','verify'))
    print(freeze(dict(freeze=True,verify=False,capacity=None)[ap.parse_args().action]))
