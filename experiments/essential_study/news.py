"""One-shot real claims with an extra, disjoint negative panel."""
import argparse
import json
import re
from collections import Counter,defaultdict
from direct_study.external import clean,statement_reason,cue
from direct_study.overlap import terms,words,shingles
from alignment_study.claims import DIRECT,MEDIA
from .core import (DATA,RUN,read,require,sha,digest_code,bind,rank,opaque,persist,
                   save_group,doc,stamp,unique)
from .history import prior,passage_hashes
from .retrieval import pick

RAW=DATA/'alignment_20261216/domain/MultiFC'
DATA_DIGEST='14e3115bf841e27a58c2f4cb80192b058f8cd054a1504c56b5de4114e4d56493'
EV_DIGEST='6ce4f417df50efb480eacccd137bd3fe77b812a34776bb0141ea6e6734fc27e2'
CANDIDATE_SITES='abbc afck para vogo faan tron hoer chct thal peck thet obry mpws'.split()
# Drop the pledge feed and screen for lexical cues of questions, promises, media and verdicts.
HEAD=re.compile(r'^(?:the claim|statement|claim|fact check(?:ing)?)\s*:\s*',re.I)
BAD=re.compile(r'\b(?:truthorfiction|hoax[- ]?slayer|promise kept|promise broken|broken promise|'
               r'promises? to|gossip cop|fact[- ]?checks?|we checked|check your fact|fact file|'
               r'hoax|pants on fire|truth meter|africa check|factscan|aap factcheck|'
               r'échelle|the verdict|pinocchio|dubious|unverified|not proven|'
               r'fact or fiction|fact or myth)\b|(?:https?:|www\.|<\||[a-z0-9-]+\.(?:net|org|com|gov|co\.uk)\b)',re.I)
VERB=re.compile(r"\b(?:[a-z]{3,}ed|is|are|does|was|were|has|have|had|isn't|did|didn't|can|cannot|"
                r"causes?|receives?|makes?|gets?|spent|made|pays?|uses?|costs?|includes?|lost|left|"
                r"spends?|gives?|cut|rose|went|won|gave|took|said|fell|grew|pays|paid|knew|found)\b",re.I)


def stream(path):
    with path.open('rb') as source:
        for line in source:
            if line.strip():
                yield json.loads(line)


def eligible(text):
    return (not statement_reason(text) and not any(p.search(text) for p in (BAD,DIRECT,MEDIA))
            and '?' not in text and not re.search(r'\b(?:will|shall|would|should)\b',text,re.I)
            and 8<=len(text.split())<=58 and VERB.search(text) and len(terms(text))>=4)


def usable(text):
    return (14<=len(text.split())<=128 and len(text)<=800 and not cue(text)
            and not DIRECT.search(text) and not BAD.search(text))


def prepare_candidates(history):
    p=RAW/'claims'
    q=RUN/'evidence.jsonl'
    require(sha(p)==DATA_DIGEST and sha(q)==EV_DIGEST,'Unexpected MultiFC inputs')
    claims=list(stream(p))
    require(len(claims)==len(unique(claims))==25229,'Unexpected number of statements')
    by=defaultdict(list)
    counts=Counter()
    keep={}
    for c in claims:
        site=c['id'].split('-')[0]
        if site not in CANDIDATE_SITES:
            continue
        counts['sites']+=1
        text=HEAD.sub('',clean(c['text'])).strip(' "“”')
        if not eligible(text):
            counts['form']+=1
            continue
        require(c['label'] in (0,1),'Unmapped target')
        keep[c['id']]=dict(site=site,text=text,domain=c['domain'],truth=('R','S')[c['label']])
    for r in stream(q):
        # Search snippet labels are unused, including for retrieval.
        if r['ref_id'] in keep:
            by[r['ref_id']].append((r['id'],clean(r['text'])))
    pool=[]
    for sid,x in keep.items():
        text=x['text']
        reason=history.reason(text)
        if reason:
            counts['prior_'+reason]+=1
            continue
        terms0=terms(text)
        candidates=[]
        parts=set()
        for eid,t in by[sid]:
            if not usable(t):
                continue
            overlap=terms(t)
            if len(terms0&overlap)<2 or len(overlap-terms0)<5:
                continue
            if any(words(t)==words(z['text']) for z in candidates) or not parts.isdisjoint(shingles(t)):
                continue
            if not history.evidence.isdisjoint(passage_hashes(t)):
                continue
            parts.update(shingles(t))
            candidates.append(dict(position=eid,text=t))
        if len(candidates)<2:
            counts['under_two']+=1
            continue
        pool.append(dict(**x,upstream=sid,excerpts=candidates))
    counts['before_within']=len(pool)
    return pool,counts


def filter_history(pool,counts):
    from .history import History
    ix=History()
    candidates=defaultdict(list)
    for item in sorted(pool,key=lambda r:rank('screen',r['upstream'])):
        reason=ix.reason(item['text'])
        if reason:
            counts['within_'+reason]+=1
            continue
        body=[v for v in item['excerpts'] if not ix.reason(item['text'],snippets=[v['text']])]
        if len(body)<2:
            counts['within_snippets']+=1
            continue
        item={**item,'excerpts':body}
        ix.add(item['text'],snippets=[v['text'] for v in body])
        candidates[item['site'],item['domain'],item['truth']].append(item)
    return candidates


def match(candidates,pairs=200,risk=200):
    all_pairs=[]
    for site,domain,y in sorted(candidates):
        if y=='S':
            all_pairs.extend(zip(candidates[site,domain,'S'],candidates.get((site,domain,'R'),[])))
    def order(pair):
        return rank('pairs',pair[0]['upstream'],pair[1]['upstream'])
    # Cap dominant sites for the first pass. Any remainder is filled in deterministic order.
    used=set()
    by=Counter()
    out=[]
    for cap in (max(1,pairs//4),pairs):
        for a,b in sorted(all_pairs,key=order):
            if len(out)>=pairs*2:
                break
            if a['upstream'] in used or by[a['site']]>=cap:
                continue
            g=opaque([a['upstream'],b['upstream']])
            for item in (a,b):
                used.add(item['upstream'])
                out.append(dict(**item,group=g,panel='balanced'))
            by[a['site']]+=1
    n=len(out)//2
    remaining=[x for (s,d,t),values in candidates.items() if t=='R' for x in values
               if x['upstream'] not in used and s in by]
    for x in sorted(remaining,key=lambda r:rank('risk',r['upstream']))[:risk]:
        out.append(dict(**x,group=opaque(x['upstream']),panel='risk'))
    return out,n,len(out)-2*n


def freeze(create=False):
    history,h=prior()
    pool,counts=prepare_candidates(history)
    del history
    cand=filter_history(pool,counts)
    n_by={s:[sum(len(v) for (site,d,t),v in cand.items() if t==label and s==site) for label in ('S','R')]
           for s in CANDIDATE_SITES}
    chosen,n,risk=match(cand)
    print(counts,n_by,n,risk,flush=True)
    print(Counter((x['site'],x['panel']) for x in chosen),flush=True)
    if create is None:
        return
    require(n==200 and risk==200,'Insufficient eligible independent claims')
    packets={}
    records=[]
    public_pool={}
    for r in chosen:
        pool=[x['text'] for x in r['excerpts']]
        top=pick(r['text'],pool)
        d=doc(r['text'],[pool[i] for i in top])
        packets[d['id']]=d
        claim=opaque(r['text'])
        public_pool[claim]=dict(text=r['text'],pool=pool,first=top)
        records.append(dict(id=claim,cases=dict(main=d['id']),first=top,
            upstream=r['upstream'],excerpt_ids=[x['position'] for x in r['excerpts']],
            number=bool(re.search(r'\d',r['text'])),
            attributed=bool(re.search(r"\b(?:says?|said|told|claims?|claimed|alleges?|asserts?|reports?)\b",r['text'],re.I)),**{k:r[k] for k in ('truth','group','site','domain','panel')}))
    require(len(records)==len(public_pool)==len(packets),'Collision between statements')
    records.sort(key=lambda r:rank('record',r['id']))
    pool_lock=persist(RUN/'data/news.pool.json',public_pool,create)
    data=save_group('news',packets,records,create,dict(counts=dict(counts),eligible=n_by,pairs=n,risk=risk))
    code={**digest_code('history.py','news.py','retrieval.py'),
        **bind(['direct_study/overlap.py','direct_study/external.py','alignment_study/claims.py'])}
    return stamp(RUN/'data/news.lock.json',dict(data=data,code=code,exclusion=h,
        protocol=sha(RUN/'protocol.v2.lock.json'),inputs=[DATA_DIGEST,EV_DIGEST],pool=pool_lock),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['inspect','create','verify'])
    x=cli.parse_args()
    print(freeze(None if x.action=='inspect' else x.action=='create'))
