"""Non-assertive query strings for controlled sensitivity checks. All source packets remain local."""
from collections import Counter,defaultdict
import re

from direct_study.common import QUESTION,check_packet,object_sha,require
from direct_study.overlap import terms
from evidence_study.numeric_data import get_rows,rank
from evidence_study.redact import EXCLUDE,spans

HIDDEN = '[hidden]'
PREFIX = 'Search index only. Unverified query strings. No new factual information. '
VISIBLE = dict(H='',O='',W='W',N='WN',U='WU',Y='WY',A='WNUY')


def parts(text):
    accepted = terms(text)
    fields = spans(text)
    raw = {k:{text[t.a:t.b] for t in fields if t.kind==k} for k in 'NUY'}
    raw['W'] = {m.group().lower() for m in re.finditer(r'\b[a-zA-Z]{3,12}\b',text)
                if m.group().lower() in accepted and not EXCLUDE.search(m.group())
                and not any(t.a<m.end() and m.start()<t.b for t in fields)}
    return raw


def vocabulary(rows):
    pool = defaultdict(set)
    for row in rows:
        for word in parts(row['text'])['W']:
            pool[len(word)].add(word)
    return {n:sorted(words,key=lambda word:rank('index-pool',word)) for n,words in pool.items()}


def slots(row,pool):
    fields = parts(row['text'])
    order = lambda v:object_sha(['index-fields',row['id'],v])
    fields['W'] = sorted(fields['W'],key=order)[:6]
    src = ' '.join([row['text'],*map(str,row['context'].values()),
                    *[e[k] for e in row['evidence'] for k in ('question','answer')]])
    used = set(re.findall(r'[a-z]+',src.lower()))
    out = []
    for kind in 'WNUY':
        for val in sorted(fields[kind],key=order):
            decoy = HIDDEN
            if kind=='W':
                options = pool[len(val)]
                idx = int(order(['offset',val])[:10],16)%len(options)
                decoy = next(w for w in options[idx:]+options[:idx] if w not in used)
                require(decoy!=val and len(decoy)==len(val),'Mismatched decoy')
                used.add(decoy)
            require(val.strip() and val!=HIDDEN,'Unexpected field')
            out.append((kind,val,decoy))
    return sorted(out,key=lambda p:order(['slot',*p[:2]]))


def render(fields,k):
    mask = VISIBLE[k]
    values = [v if tag in mask else (other if k=='O' else HIDDEN) for tag,v,other in fields]
    return PREFIX+' | '.join(values)


def variants(row,pool):
    check_packet(row)
    fields = slots(row,pool)
    sizes = {k:sum(tag==k for tag,_,_ in fields) for k in 'WNUY'}
    require(1<=sizes['W']<=6 and len(render(fields,'O'))==len(render(fields,'W')),
            'Missing words or changed index length')
    mapping,docs = {},{}
    for k in VISIBLE:
        line = dict(question=QUESTION,answer=render(fields,k))
        sid = 'K-'+object_sha(['index',row['id'],line])[:18]
        view = dict(row,id=sid,evidence=row['evidence']+[line])
        check_packet(view)
        require(docs.setdefault(sid,view)==view,'Index collision')
        mapping[k] = sid
    require(len(docs)==len({v for v in mapping.values()})==3+sum(sizes[k]>0 for k in 'NUY')
            +int(sum(sizes[k]>0 for k in 'NUY')>=2),'Unexpected deduplication')
    return list(docs.values()),dict(arms=mapping,sizes=sizes,original=object_sha(row))


def prepare():
    pool = vocabulary(get_rows('fit'))
    rows,lookup = [],{}
    for row in get_rows('new'):
        docs,record = variants(row,pool)
        lookup[row['id']] = record
        rows.extend(docs)
    require(len(lookup)==700 and len({r['id'] for r in rows})==len(rows),'Missing news or duplicate index')
    return sorted(rows,key=lambda r:rank('index-order',r['id'])),lookup


if __name__=='__main__':
    rows,lookup = prepare()
    print(len(rows),len(lookup),Counter(len(set(t['arms'].values())) for t in lookup.values()))
    print(object_sha(rows),object_sha(lookup))
