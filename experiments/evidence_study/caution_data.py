"""Separate VitaminC dev sample. The previous test events are exclusion keys only."""
from collections import Counter, defaultdict
import json
import re

from direct_study.common import RAW, QUESTION, require, read, object_sha, sha
from direct_study.overlap import words
from evidence_study import revision_data as prior
from evidence_study.base import PUBLIC
from transfer_study.contrast import LABELS, eligible
from transfer_study.materials import sources

FILE = RAW.parent/'evidence_20261214/vitaminc/dev.jsonl'
FILE_HASH = '544934677f5d133873e6d38f4557f8966f4efa5d3d70874ffe6913f2091b86b5'
VERSION = 'be6febb761b0b2807687e61e0b5282e459df2fa0'
PAIRS = dict(year=165,number=306,context=100,missing=100)


def rank(*parts):
    return object_sha(['dev-vc-20261215', *parts])


def history():
    """Exclude the previous 300 + 556 pages, revisions and near copies."""
    require(object_sha(read(prior.KEY)) == read(PUBLIC/'revision_design.json')['key'], 'Prior key changed')
    used = {r['event'] for r in read(prior.KEY)}
    titles,events,index = prior.history()
    found=set()
    for candidates in prior.pools().values():
        for event,claim,title,revision,parts,*_ in candidates:
            key = prior.rank('event',event)[:18]
            if key not in used:
                continue
            titles.add(tuple(words(title)))
            events.add(revision)
            index.add(claim,snippets=parts)
            found.add(key)
    require(found==used and len(found)==556 and len(titles)==len(events)==856,'Incomplete exclusion set')
    return titles,events,index


def source():
    require(sources()['vitaminc']['revision']==VERSION and FILE.stat().st_size==32876983
            and sha(FILE)==FILE_HASH,'Unexpected dev copy')
    groups = defaultdict(list)
    seen=set()
    with FILE.open(encoding='utf8') as stream:
        for line in stream:
            if not line.strip():
                continue
            r=json.loads(line)
            require(r['unique_id'] not in seen, 'Duplicate row')
            seen.add(r['unique_id'])
            if r['revision_type']=='real':
                groups[r['page'],r['claim'],r['wiki_revision_id']].append(r)
    require(len(seen)==63054 and len(groups)==21160, 'Unexpected counts')
    buckets=defaultdict(list)
    for items in groups.values():
        pair=eligible(items)
        if not pair:
            continue
        _,text,title,_,answers,_,_,k=pair
        if not re.search(r'\d',text) or any('<|' in v or '|>' in v for v in (text,title,*answers)):
            continue
        buckets[prior.kind_of(k,*answers)].append(pair)
    return buckets


def prepare():
    pools=source()
    titles,events,index=history()
    docs,key,trace=[],[],{}
    for panel,limit in prior.CAPS.items():
        counts=Counter()
        for event,text,title,revision,answers,items,*_ in sorted(pools[panel],key=lambda a:rank('select',a[0])):
            page=tuple(words(title))
            if page in titles or revision in events:
                counts['reused']+=1
                continue
            if why:=index.reason(text,snippets=answers):
                counts[why]+=1
                continue
            titles.add(page)
            events.add(revision)
            index.add(text,snippets=answers)
            for r,e in zip(items,answers,strict=True):
                sid='J-'+rank('item',r['unique_id'])[:18]
                doc=dict(id=sid,text=text,context={},evidence=[dict(question=QUESTION,answer=title+' — '+e)])
                docs.append(doc)
                key.append(dict(id=sid,panel=panel,event=rank('event',event)[:18],truth=LABELS[r['label']],
                                digest=object_sha(doc)))
            counts['accepted']+=1
            if counts['accepted']==limit:
                break
        trace[panel]=dict(available=len(pools[panel]),examined=counts.total(),tally=dict(counts))
    docs.sort(key=lambda d:rank('model',d['id']))
    key.sort(key=lambda d:rank('score',d['id']))
    require({k:v['tally']['accepted'] for k,v in trace.items()}==PAIRS and
            len(docs)==len(key)==len({v['id'] for v in docs})==2*len({v['event'] for v in key})==1342
            and len(events)==len(titles)==1527,'Invalid cohort')
    return docs,key,dict(n=len(docs),source=VERSION,digest=FILE_HASH,prior_pages=856,panels=trace,
                         inputs=object_sha(docs),key=object_sha(key))
