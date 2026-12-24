"""Use only the article matching the original claim. Original news packets remain immutable."""
from collections import Counter

from direct_study.common import object_sha,read,require,sha
from direct_study.external import clean
from direct_study.overlap import shingles
from evidence_study.numeric_data import HASHES, QUAN, get_rows, prior, rank
from evidence_study.redact import additions

ARTICLE = 'val_claims_quantemp.json'


def prepare():
    require(sha(QUAN/ARTICLE)==HASHES[ARTICLE],'Wrong article snapshot')
    articles = read(QUAN/ARTICLE)
    raw = Counter(clean(r['claim']) for r in articles)
    lookup = {clean(r['claim']):r['doc'] for r in articles}
    blocked = prior().evidence
    for split in ('new','fit','dev'):
        for r in get_rows(split):
            for item in [r['text'],*[e['answer'] for e in r['evidence']]]:
                blocked.update(shingles(item))
    rows,index = [],{}
    for r in sorted(get_rows('new'),key=lambda x:rank('supplement',x['id'])):
        require(raw[r['text']]>0,'Missing article')
        unique = raw[r['text']]==1
        packets,meta = additions(r,lookup[r['text']] if unique else '',blocked)
        index[r['id']] = dict(packet=object_sha(r),unique=unique,**meta)
        for item in packets:
            if item['id']==meta['arms']['full']:
                for e in item['evidence'][len(r['evidence']):]:
                    blocked.update(shingles(e['answer']))
        rows.extend(packets)
    require(len(index)==700 and len({r['id'] for r in rows})==len(rows),'Unexpected supplement size')
    return sorted(rows,key=lambda x:rank('supplement-input',x['id'])),index


def inventory(index):
    sizes = Counter(r['n'] for r in index.values())
    counts = {k:sum(r['spans'][k]>0 for r in index.values()) for k in 'NUY'}
    return dict(n=len(index),ambiguous=sum(not r['unique'] for r in index.values()),sentences={str(i):sizes[i] for i in range(3)},changed=counts,
                additional=sum(len(set(x['arms'].values())-{None}) for x in index.values()))


if __name__=='__main__':
    items,plan = prepare()
    print(inventory(plan))
    print(object_sha(plan),object_sha(items))
