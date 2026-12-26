"""Fixed pre-inference read-through sample. Withhold label, source, pair and output."""
from collections import Counter
from .core import RUN,labels,inputs,unique,stamp,persist,sha,rank,opaque,require,digest_code


def sample(create=False):
    source=labels('news')
    groups=Counter(r['group'] for r in source if r['panel']=='balanced')
    require(len(groups)==200 and set(groups.values())=={2},'Pair mismatch')
    chosen=set(sorted(groups,key=lambda k:rank('audit-news-blind',k))[:40])
    docs=unique(inputs('news'))
    blind=[]
    for r in source:
        if r['panel']=='balanced' and r['group'] in chosen:
            d=docs[r['cases']['main']]
            blind.append(dict(key=opaque(['packet',d['id']]),text=d['text'],
                              excerpts=[x['answer'] for x in d['evidence']]))
    require(len(blind)==80 and len({x['key'] for x in blind})==80,'Sample drift')
    blind.sort(key=lambda v:rank('order-audit',v['key']))
    file=persist(RUN/'audit/blind80.json',blind,create)
    key=stamp(RUN/'audit/blind80.lock.json',dict(note='Agent reading without paired source target or predictions. Not human gold.',
            source=sha(RUN/'data/news.lock.json'),code=digest_code('blind.py'),blind=file,n=80,
            rubric='Judge the exact sentence from two supplied texts. R needs independent incompatibility. '
                   'S needs complete material content, attribution included. U for missing links or circular '
                   'repeats. A when the claim, scope or readings cannot be disambiguated. No outside knowledge.',
            collection='40 deterministic balanced pairs, randomized order'),create)
    return key


if __name__=='__main__':
    print(sample(True))
