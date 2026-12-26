"""Read the checksummed archive in place. Explanations, bylines and IDs are not model inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import re
import zipfile

from direct_study.external import clean,cue,statement_reason
from direct_study.overlap import words,terms,shingles
from essential_study.history import passage_hashes
from essential_study.news import BAD
from .core import (RAW,OUT,RUN,uid,sha,require,read,save,order,bind,stamp)
from .history import block
from .pools import include,basic_flags,SOURCE

ARCHIVE=RAW/'PUBHEALTH.zip'
DIGEST='3f0a5541f4a60c09a138a896621402893ce4b3a37060363d9257010c2c27fc3a'
FIELDS=['claim_id','claim','date_published','explanation','fact_checkers','main_text','sources','label','subjects']
SEEN={12123,13521,14753,15661,16297,17148,18292,19716,20167,21809,22806,23166,24532,
      25645,26007,27216,27633,28215,29528,29931,30635,31799,32993,33456,33670,34656,
      34849,35062,35637,36991,37568,37873,38268,38675,39784,40739,41009,42183}
PAT=re.compile(r'''[.?!]+(?:["'’”)\]]+)?(?=\s+|$)''')
ABBR=re.compile(r'(?:\b(?:mr|mrs|ms|sen|sr|rep|gov|rev|jr|lt|gen|dr|prof|st|no|vs|adm|sgt|col|hon|'
                r'pres|dept|inc|corp|fig|bros|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)|'
                r'\b(?:[a-z]\.)*[a-z])\.$',re.I)
EXTRA=re.compile(r'\b(?:fact[- ]?check\w*|falsit(?:y|ies)|debunk\w*|unrated|fact[- ]?checking|'
                 r'fact[- ]?checkers?|misrepresent\w*|pants on fire|disinformation|misinformation|'
                 r'full fact|truth or fiction|truth.?or.?fiction|mostly|half[- ]?truth|truthorfiction|'
                 r'rumo[u]?r (?:is|was) (?:founded|unfounded)|the claim (?:is|was) (?:legit|nonsense)|'
                 r'our (?:assessment|determination|finding|take)|we (?:conclude|label|categorize|classify)|'
                 r'rated|rating|rated as|unverified|verdict|mixed|mixture|miscaptioned)\b|'
                 r'(?:<\||\|>|https?://|www\.|\.(?:org|net|com)\b)',re.I)
STRONG=re.compile(r'\b(?:ruling|final (?:decision|word)|(?:our|the) (?:conclusion|verdict|rating)|'
                  r'we (?:rate|rated|give (?:it|this)|assign|score))\b',re.I)


def rows(log):
    require(sha(ARCHIVE)==DIGEST and ARCHIVE.stat().st_size==24892660,'Unexpected PUBHEALTH version')
    with zipfile.ZipFile(ARCHIVE) as z:
        require(z.testzip() is None,'Corrupt archive')
        for split in ('train','dev','test'):
            data=z.read('PUBHEALTH/'+split+'.tsv').decode('utf-8-sig')
            reader=csv.reader(io.StringIO(data,newline=''),delimiter='\t')
            header=next(reader)
            require(header[-9:]==FIELDS and len(header)==9+(split=='test'),'Changed header')
            for r in reader:
                log['rows_'+split]+=1
                if len(r)!=len(header):
                    log['malformed_'+split]+=1
                    continue
                d=dict(zip(FIELDS,r[-9:]))
                if not d['claim_id'].isdigit() or d['label'] not in ('true','false','mixture','unproven'):
                    log['bad_fields_'+split]+=1
                    continue
                yield dict(d,split=split)


def banned(text):
    return cue(text) or bool(EXTRA.search(text) or BAD.search(text) or '\ufffd' in text)


def sentences(article):
    start=0
    for m in PAT.finditer(article):
        s=article[start:m.end()]
        if ABBR.search(s):
            continue
        a=start+len(s)-len(s.lstrip())
        if a<m.end():
            yield a,m.end()
        start=m.end()
    if article[start:].strip():
        yield start+len(article[start:])-len(article[start:].lstrip()),len(article.rstrip())


def windows(article):
    start=end=None
    size=0
    for a,b in sentences(article):
        sentence=article[a:b]
        count=len(sentence.split())
        drop=not count or count>105 or len(sentence)>715 or banned(sentence)
        if size and (drop or size+count>86 or b-start>645):
            if size>=12:
                yield start,end
            size=0
        if STRONG.search(sentence):
            return
        if drop:
            continue
        if not size:
            start=a
        end=b
        size+=count
    if size>=12:
        yield start,end


def passages(text,article,ix,log):
    q=terms(text)
    body=terms(article)
    if len(q&body)<3 or 2*len(q&body)<len(q):
        return 'weak_article'
    selected=[]
    fingerprints=set()
    seen=set()
    for a,b in windows(article):
        passage=article[a:b]
        if banned(passage):
            log['window_removed']+=1
            continue
        tokens=terms(passage)
        if len(q&tokens)<1 or len(tokens-q)<4:
            continue
        tid=tuple(words(passage))
        key=passage_hashes(passage)
        if tid in seen or not key.isdisjoint(fingerprints):
            continue
        if not ix.evidence.isdisjoint(key):
            log['old_window']+=1
            continue
        fingerprints.update(key)
        seen.add(tid)
        selected.append((a,b,passage,tokens))
    if len(selected)<2:
        return 'not_two'
    if max(len(q&t) for _,_,_,t in selected)<2:
        return 'no_anchor'
    if 5*len(q&set().union(*(t for _,_,_,t in selected)))<2*len(q):
        return 'thin_after_filter'
    return selected


def identity(text):
    return uid('article',tuple(words(text)))


def prepare(create):
    ix,history=block(('matched','cross_dev','cross_test'))
    search=include(ix,'search')
    counts=Counter()
    pool=sorted(rows(counts),key=lambda v:order('ph',v['claim_id']))
    repeats=Counter(x['claim_id'] for x in pool)
    prior=Counter()
    issues=Counter()
    kept=[]
    article_ids=set()
    for row in pool:
        rid=int(row['claim_id'])
        if rid<12000 or rid in SEEN:
            issues['range_or_seen']+=1
            continue
        if row['label'] not in ('true','false') or repeats[row['claim_id']]!=1:
            issues['not_binary_or_duplicate']+=1
            continue
        author=clean(row['fact_checkers']).casefold()
        text=clean(row['claim']).strip(' "“”')
        article=clean(row['main_text'])
        if (not author or len(author)>150 or statement_reason(text) or banned(text)
                or len(article.split())<60 or '?' in text):
            issues['form']+=1
            continue
        akey=identity(article)
        why='duplicate_article' if akey in article_ids else ix.reason(text)
        if why:
            issues[why]+=1
            continue
        spans=passages(text,article,ix,prior)
        if isinstance(spans,str):
            issues[spans]+=1
            continue
        phrases=[s for a,b,s,t in spans]
        require(all(article[a:b]==s and not banned(s) for a,b,s,t in spans),'Bad source position or cue')
        # This marker is reserved for an audit only. It has no role in selection or prediction.
        explanation=clean(row['explanation'])
        exposure=shingles(explanation)
        overlaps=[bool(exposure & shingles(x)) for x in phrases]
        q=terms(text)
        kept.append(dict(source=row['claim_id'],split=row['split'],text=text,
            author=uid('byline',author),article=akey,truth='S' if row['label']=='true' else 'R',
            passages=phrases,spans=[[a,b] for a,b,s,t in spans],echo=overlaps,
            coverage=len(q & terms(article))/len(q),**basic_flags(text)))
        article_ids.add(akey)
        ix.add(text,snippets=phrases)
    counts['kept']=len(kept)
    require(len(pool)==len(kept)+sum(issues.values()),'Missing reason')
    info=dict(rows=dict(counts),exclusions=dict(issues),windows=dict(prior))
    print(info,flush=True)
    for k in ('ALL','train','dev','test'):
        by=Counter((t['author'],t['truth']) for t in kept if k=='ALL' or t['split']==k)
        print(k,dict(Counter(t['truth'] for t in kept if k=='ALL' or t['split']==k)),
              sum(min(by[a,'R'],n) for (a,l),n in by.items() if l=='S'),flush=True)
    if create is not None:
        code=bind(SOURCE+['grounding_study/'+f+'.py' for f in ('core','history','pools','corpus')])
        out=RUN/'raw'/'eligible.json'
        digest=save(out,kept,create)
        print(stamp(RUN/'raw'/'eligible.lock.json',dict(archive=DIGEST,history=history,search=search,
            info=info,pool=digest,code=code,design=sha(OUT/'NEWS_DESIGN.md')),create),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('capacity','freeze','verify'))
    prepare({'capacity':None,'freeze':True,'verify':False}[cli.parse_args().action])
