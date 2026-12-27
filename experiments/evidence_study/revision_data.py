"""Hold out different Wikipedia revisions. Public tables contain no statements or passages."""
from collections import Counter,defaultdict
import json
import re

from direct_study.common import QUESTION,object_sha,read,require,sha
from direct_study.overlap import words
from evidence_study.base import TRANSFER,RUN
from evidence_study.bound_run import synthetic
from evidence_study.numeric_data import prior,get_rows
from transfer_study.contrast import LABELS,eligible
from transfer_study.materials import VIT,sources
from transfer_study.base import REPORT as ARCHIVE

STAGE = 'revisions'
DIR = RUN/STAGE
KEY = DIR/'answers.json'
CAPS = dict(year=None,number=None,context=100,missing=100)
PAIRS = dict(year=129,number=227,context=100,missing=100)


def rank(*args):
    return object_sha(['numeric-edit-20261214',*args])


def kind_of(kind,a,b):
    if kind!='numeric':
        return 'context' if kind=='other' else 'missing'
    x,y = words(a),words(b)
    diff = [(i,j) for i,j in zip(x,y) if i!=j]
    yr = len(x)==len(y) and len(diff)==1 and all(
        t.isdecimal() and len(t)==4 and 1000<=int(t)<=2099 for t in diff[0])
    return 'year' if yr else 'number'


def pools():
    groups = defaultdict(list)
    seen, buckets = set(),defaultdict(list)
    with (VIT/'test.jsonl').open(encoding='utf8') as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            require(r['unique_id'] not in seen,'Duplicate source id')
            seen.add(r['unique_id'])
            if r['revision_type']=='real':
                groups[r['page'],r['claim'],r['wiki_revision_id']].append(r)
    require(len(seen)==55197 and len(groups)==17258,'Unexpected source size')
    for g in groups.values():
        pair = eligible(g)
        if not pair:
            continue
        event,text,title,rev,answers,items,_,kind = pair
        if not re.search(r'\d',text) or any('<|' in t or '|>' in t for t in (text,*answers,title)):
            continue
        buckets[kind_of(kind,*answers)].append(pair)
    return buckets


def history():
    known = read(TRANSFER/'data/key.json')
    require(sha(TRANSFER/'data/key.json')==read(ARCHIVE/'cohort.json')['key'],'Transfer lookup mismatch')
    revised = [r for r in known if 'revision' in r]
    pages = {tuple(words(r['title'])) for r in revised}
    edits = {r['revision'] for r in revised}
    require(len(pages)==len(edits)==300,'Missing prior revision groups')
    ix = prior()
    for name in ('fit','dev','new'):
        for r in get_rows(name):
            ix.add(r['text'],snippets=[e['answer'] for e in r['evidence']])
    for batch in ('dev','test'):
        for _,text,_ in synthetic(batch):
            ix.add(text)
    for packet in read(RUN/'supplement/inputs.json'):
        ix.add(packet['text'],snippets=[e['answer'] for e in packet['evidence']])
    return pages,edits,ix


def prepare():
    refs = sources()['vitaminc']
    buckets = pools()
    pages,revisions,ix = history()
    data,key = [],[]
    plans = dict(source=refs['revision'],file=sha(VIT/'test.jsonl'),previous=sha(ARCHIVE/'cohort.json'),
                 seen_claims=len(ix.texts),seen_spans=len(ix.evidence),seen_pages=len(pages),pools={})
    for name,limit in CAPS.items():
        ctr = Counter()
        for pair in sorted(buckets[name],key=lambda p:rank('choose',p[0])):
            event,text,title,rev,answers,items,_,_ = pair
            page = tuple(words(title))
            if page in pages or rev in revisions:
                ctr['reused_page_or_revision']+=1
                continue
            if (why:=ix.reason(text,snippets=answers)):
                ctr[why]+=1
                continue
            pages.add(page)
            revisions.add(rev)
            ix.add(text,snippets=answers)
            for a,r in zip(answers,items,strict=True):
                sid = 'K-'+rank('single',r['unique_id'])[:18]
                row = dict(id=sid,text=text,context={},evidence=[dict(question=QUESTION,answer=title+' — '+a)])
                data.append(row)
                key.append(dict(id=sid,truth=LABELS[r['label']],kind=name,event=rank('event',event)[:18],
                                input=object_sha(row)))
            ctr['kept']+=1
            if ctr['kept']==limit:
                break
        plans['pools'][name] = dict(available=len(buckets[name]),examined=sum(ctr.values()),tally=dict(ctr))
    data.sort(key=lambda r:rank('packet',r['id']))
    key.sort(key=lambda r:rank('answer',r['id']))
    require(len(data)==len(key)==len({r['id'] for r in data})==len({r['id'] for r in key})
            and 2*len({r['event'] for r in key})==len(data),'Invalid pairs')
    require({k:d['tally']['kept'] for k,d in plans['pools'].items()}==PAIRS,'Changed pair totals')
    plans.update(n=len(data),inputs=object_sha(data),key=object_sha(key))
    return data,key,plans
