"""Curate unused retrieved numerical news. Ignore evidence order in the claims file."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path

from direct_study.boundary import bind
from direct_study.cohorts import cohorts
from direct_study.common import (BASE,F,HOME,QUESTION,RAW,T,check_packet,inputs,object_sha,
                                 put,read,require,sha)
from direct_study.external import CLEAN_LABELS,clean,cue,statement_reason
from direct_study.overlap import terms
from evidence_study.base import PUBLIC,QA,RUN,TRANSFER
from scripts.select_news_structure_validation import article

DATA = RUN/'data'
EXTERNAL = HOME/'datasets/evidence_20261214'
QUAN = EXTERNAL/'QuanTemp/data/raw_data'
TS = EXTERNAL/'TSVer/data'
DOCS = ['evidence_study/'+k+'.py' for k in ('base','numeric_data','__init__')]
DOCS += ['docs/EVIDENCE_NUMBERS_DATA.md','direct_study/overlap.py','direct_study/external.py',
         'direct_study/cohorts.py','scripts/select_news_structure_validation.py']
HASHES = {
    'train_claims_quantemp.json':'4df1543a25416d85e727f206cf4de2c509b30c7db1eb93a62e0ee3968667d626',
    'train_claimdecomp_evidence_question_mapping.json':'35e6f252ba5e0a00f2e10fc5509086ef7f40bea2894ca0edf24cac59ec09684b',
    'val_claims_quantemp.json':'49ad37aea769714a0cf53beacd74f78d18f81b95df9d0d2bf578e2457454ccd3',
    'val_claimdecomp_evidence_question_mapping.json':'3f75cd545afcbb7746c42b5fbe45124d7a3634224576f8606633589ac5f22d4b',
}


def rank(*values):
    return object_sha(['quantity-1',*values])


def prior():
    _,__,___,ix = cohorts({})
    for split in ('fit','dev','bridge','independent','reserve'):
        for r in inputs(split):
            ix.add(r['text'],snippets=[q['answer'] for q in r['evidence']])
    for folder in (QA,TRANSFER):
        for r in read(folder/'data/packets.json'):
            ix.add(r['text'],snippets=[q['answer'] for q in r['evidence']])
    for r in read(RAW/'QuanTemp/data/raw_data/test_claims_quantemp.json'):
        ix.add(r['claim'],article(r['url']))
    for split in ('dev','test'):
        for line in (TS/('tsver_'+split+'.jsonl')).read_text(encoding='utf8').splitlines():
            raw = json.loads(line)
            ix.add(raw['Claim'],article(raw['URL']))
    return ix


def snippets(text,mapping):
    selected = []
    keys = terms(text)
    for question in mapping:
        for doc in question['top_k_doc']:
            s = clean(doc)
            if not 8<=len(s.split())<=145 or len(s)>850 or cue(s) or '<|' in s or '|>' in s:
                continue
            features = terms(s)
            if not any(not t.isdigit() for t in features & keys) or len(features-keys)<4:
                continue
            if any(len(features & terms(old))>=.65*len(features | terms(old)) for old in selected):
                continue
            selected.append(s)
            if len(selected)==3:
                return selected
    return selected


def join(news,retrieved,tally):
    """Exact unique text key. Both sides can have duplicates, regardless of label."""
    tally['raw'] = len(news)
    tally['misaligned_positions'] = sum(a['claim']!=b['claim'] for a,b in zip(news,retrieved))
    left = Counter(r['claim'] for r in news)
    right = Counter(r['claim'] for r in retrieved)
    by = {v['claim']:v for v in retrieved if right[v['claim']]==1}
    for i,r in enumerate(news):
        s = r['claim']
        if left[s]!=1 or right[s]!=1:
            tally['not_unique'] += 1
            continue
        if r['label']!=by[s]['label'] and (r['label'],by[s]['label'])!=('Conflicting','Half True/False'):
            tally['source_disagreement'] += 1
            continue
        if r['label'] not in ('True','False') or r['lang']!='en':
            tally['not_binary'] += 1
            continue
        y = CLEAN_LABELS.get(r['label_original'].casefold().strip().strip('.!'))
        if y is None or CLEAN_LABELS.get(r['label'].casefold())!=y:
            tally['not_endpoint'] += 1
            continue
        yield i,r,by[s],y


def eligible(split,ix,tally):
    a = read(QUAN/(split+'_claims_quantemp.json'))
    b = read(QUAN/(split+'_claimdecomp_evidence_question_mapping.json'))
    require(len(a)==len(b)=={'train':9935,'val':3084}[split],'Unexpected dataset version')
    candidates = sorted(join(a,b,tally),key=lambda e:rank('dedup',split,e[0]))
    for i,r,h,y in candidates:
        s = clean(r['claim'])
        url = article(r['url'])
        reason = statement_reason(s)
        if reason or '<|' in s or '|>' in s or not url:
            tally['unsuitable_claim'] += 1
            continue
        answers = snippets(s,h['evidences'])
        if not answers:
            tally['no_admissible_evidence'] += 1
            continue
        conflict = ix.reason(s,url,answers)
        if conflict:
            tally[conflict] += 1
            continue
        ix.add(s,url,answers)
        sid = 'K-'+rank('handle',split,i)[:18]
        row = dict(id=sid,text=s,context={},evidence=[dict(question=QUESTION,answer=v) for v in answers])
        check_packet(row)
        kind = r['taxonomy_label'].strip().casefold()
        tally[y] += 1
        yield row,dict(id=sid,verdict=y,group=kind,packet=object_sha(row),source=split,offset=i,
                       publisher=url.split('/')[0],url=rank(url))


def allocation(records,split):
    buckets = defaultdict(list)
    for r,k in records:
        buckets[k['group'],k['verdict']].append((r,k))
    surplus = []
    for group in sorted({g for g,_ in buckets}):
        n = min(len(buckets[group,t]) for t in (F,T))
        for label in (F,T):
            pool = sorted(buckets[group,label],key=lambda z:rank('allocate',z[0]['id']))
            for i,(r,k) in enumerate(pool[:n]):
                panel = ('dev' if i<n//4 else 'fit') if split=='train' else 'main'
                yield r,dict(**k,panel=panel)
            if label==F and split=='val':
                surplus.extend(pool[n:])
    for r,k in sorted(surplus,key=lambda z:rank('surplus',z[0]['id']))[:300]:
        yield r,dict(**k,panel='extra')


def verify(rows,keys):
    by = {k['id']:k for k in keys}
    require(len(by)==len(rows)==len(keys)==len({r['id'] for r in rows})==len({k['url'] for k in keys}),
            'Missing or repeated rows')
    counts = {}
    for r in rows:
        check_packet(r)
        k = by[r['id']]
        require(k['packet']==object_sha(r) and k['verdict'] in (T,F)
                and k['source']==('train' if k['panel'] in ('dev','fit') else 'val'),'Broken pairing')
        section = counts.setdefault(k['panel'],{})
        section.setdefault(k['group'],Counter())[k['verdict']] += 1
    for panel,groups in counts.items():
        require(panel in ('fit','dev','main','extra') and all(
            (v[T]==0 if panel=='extra' else v[T]==v[F]) for v in groups.values()),'Class imbalance')
    return counts


def prepare(save=False):
    require(all(sha(QUAN/k)==v for k,v in HASHES.items()),'Wrong QuanTemp snapshot')
    history = prior()
    audit,plan = {},{}
    print('Known claims',len(history.texts),'evidence spans',len(history.evidence),flush=True)
    for split in ('val','train'):
        stats = Counter()
        pairs = list(allocation(eligible(split,history,stats),split))
        audit[split] = dict(stats)
        print(split,stats,flush=True)
        for name in (('new',) if split=='val' else ('fit','dev')):
            subset = [(r,k) for r,k in pairs if name=='new' or k['panel']==name]
            rows = sorted([r for r,k in subset],key=lambda x:rank('input',x['id']))
            keys = sorted([k for r,k in subset],key=lambda x:rank('key',x['id']))
            plan[name] = dict(n=len(rows),strata=verify(rows,keys),inputs=object_sha(rows),key=object_sha(keys))
            print(name,len(rows),plan[name]['strata'],flush=True)
            if save:
                put(DATA/(name+'.inputs.json'),rows)
                put(DATA/(name+'.key.json'),keys)
    result = dict(code=bind(DOCS),sources=HASHES,prior=sha(QA/'data/manifest.json'),audit=audit,plan=plan)
    if save:
        put(DATA/'manifest.json',result)
        put(PUBLIC/'news_cohort.json',result)
    return result


def manifest():
    m = read(DATA/'manifest.json')
    require(m==read(PUBLIC/'news_cohort.json') and m['sources']==HASHES and m['code']==bind(DOCS),
            'Cohort changed')
    return m


def get_rows(name):
    info = manifest()['plan'][name]
    rows = read(DATA/(name+'.inputs.json'))
    require(len(rows)==info['n'] and object_sha(rows)==info['inputs'],'News packets changed')
    return rows


def key_for(name):
    info = manifest()['plan'][name]
    labels = read(DATA/(name+'.key.json'))
    require(object_sha(labels)==info['key'] and verify(get_rows(name),labels)==info['strata'],'Key changed')
    return labels


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['plan','save','verify'])
    mode = p.parse_args().mode
    result = prepare(mode=='save')
    if mode!='plan':
        require(result==manifest(),'Unable to reconstruct news')
        for s in ('fit','dev','new'):
            key_for(s)
