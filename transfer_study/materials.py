"""Check upstream copies and build an exclusion index from source texts, without earlier holdout files."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
import re
from zipfile import ZipFile

from direct_study.cohorts import upstream
from direct_study.common import F, T, U, RAW as OLD, ROOT, digest, object_sha, read, require, sha
from direct_study.external import clean, cue, narrative, quantemp, statement_reason
from direct_study.fetch import authors
from direct_study.overlap import Index, terms, words
from scripts.select_news_structure_validation import history
from transfer_study.base import RAW

VIT = RAW.parent/'vitaminc_20261214'
SOURCES = ROOT/'transfer_study/sources.json'
LABEL = {'5':T, '1':F}
TOTAL = {'0':3031,'1':6605,'2':3603,'3':3709,'4':3429,'5':2585}
NAMES = ['pants-fire','false','barely-true','half-true','mostly-true','true']
MONTHS = ('January February March April May June July August September October November December').split()
SOCIAL = re.compile(
    r'post|tweet|blog|instagram|facebook|purport|image|photo|video|\bviral\b|meme|email|'
    r'social media|chain|twitter|tiktok|websit|online',re.I)
BROKEN = re.compile(
    r'\s+[.,;:!?]|\b(?:are|is|was|were|remains?|be|of|as|that|the|on|not|says?|a|an)\s*[.?!](?:\s|$)',re.I)
END = re.compile(r'''[.?!][»”"'’\]\)]{0,3}(?=\s|$)''')


def sources(download=False):
    refs = read(SOURCES)
    for name,folder in (('liar2',RAW),('vitaminc',VIT)):
        spec = refs[name]
        root = ('https://raw.githubusercontent.com/{repo}/{revision}/' if name=='liar2' else
                'https://huggingface.co/datasets/{repo}/resolve/{revision}/').format(**spec)
        for f in spec['files']:
            target = folder/f['path'].split('/')[-1]
            if download and not target.exists():
                import requests
                response = requests.get(root+f['path'],timeout=(15,150))
                response.raise_for_status()
                require(hashlib.sha256(response.content).hexdigest()==f['sha256'],'Different source bytes')
                folder.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as h:
                    h.write(response.content)
            require(target.stat().st_size==f['bytes'] and sha(target)==f['sha256'], 'Source checksum')
    return refs


def day(s):
    m,d,y = s.replace(',','').split()
    return date(int(y), MONTHS.index(m)+1, int(d))


def extract(s):
    """Exclude everything from the sentence containing the first rating marker onwards."""
    v = clean(s)
    mark = re.search(r'\bwe rate\b',v,re.I)
    if not mark:
        return ''
    v = v[:mark.start()].strip()
    ends = list(END.finditer(v))
    return v[:ends[-1].end()] if ends else ''


def old_index(info):
    dst = Index()
    current,_,files = history()
    for text in sorted(current):
        dst.add(text)
    av = upstream()
    for group in av.values():
        for r in group:
            answers = [a['answer'] for q in r['questions'] for a in q['answers'] if isinstance(a.get('answer'),str)]
            dst.add(r['claim'],snippets=answers)
    known = {}
    with ZipFile(authors()) as z:
        for split in ('train','valid','test'):
            labels = {r[0]:r for r in csv.reader(z.read(split+'.tsv').decode().split('\n'),
                                                 delimiter='\t',quoting=csv.QUOTE_NONE) if r}
            path = OLD/'LIAR-PLUS-v1/dataset'/(split+'.tsv')
            rows = [l.split('\t') for l in path.read_bytes().decode().split('\n') if l.strip()]
            require(len(rows)==len(labels)==len({r[0] for r in rows}), 'Original LIAR count')
            for row in rows:
                orig = labels[row[0]]
                require(orig[1]==row[1] and words(orig[2])==words(row[2]), 'Original LIAR join')
                dst.add(clean(orig[2]),snippets=[clean(row[-1])])
                known[tuple(words(orig[2]))] = orig[1]
    for r in read(OLD/'QuanTemp/data/raw_data/test_claims_quantemp.json'):
        dst.add(clean(r['claim']))
    for item in quantemp(Index(),{}):
        dst.include(item)
    info['exclusion'] = dict(project_texts=len(current),data_inventory=object_sha(files),
                             archived_av=sum(map(len,av.values())),liar_keys=len(known),
                             claims=len(dst.texts),passages=len(dst.evidence))
    return dst, known


def reason(text,a,speaker):
    return (statement_reason(text)
            or ('context' if cue(speaker) else None)
            or ('missing_boundary_or_length' if not (22<=len(a.split())<=240 and len(a)<=1650) else None)
            or ('verdict_or_url' if cue(a) else None)
            or ('broken' if BROKEN.search(a) else None)
            or ('thin' if len(terms(a)&terms(text))<2 or len(terms(a)-terms(text))<6 else None))


def priority(code):
    return digest('later-news/rank/'+code)


def later(index,known,info):
    predrop = Counter()
    labels, seen, agreed, total, fresh = Counter(),set(),Counter(),Counter(),[]
    for split in ('train','test','valid'):
        with (RAW/(split+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                label, sid = r['label'], r['id']
                require(sid and sid not in seen and label in TOTAL,'Invalid LIAR2 key')
                seen.add(sid)
                labels[label] += 1
                raw = tuple(words(r['statement']))
                if raw in known:
                    total[label] += 1
                    agreed[label] += int(known[raw]==NAMES[int(label)])
                when = day(r['date'])
                if not (2017<=when.year<=2023 and label in LABEL):
                    continue
                text, a, speaker = clean(r['statement']),extract(r['justification']),clean(r['speaker'])
                predrop['input_'+label] += 1
                bad = reason(text,a,speaker)
                if bad:
                    predrop[bad] += 1
                    continue
                tag = 'media' if SOCIAL.search(speaker+' '+text+' '+a[:100]) else 'other'
                item = narrative('liar2/'+sid,'LIAR2',LABEL[label],text,[a],speaker=speaker,
                                 year=when.year,medium=tag,upstream_split=split,original=object_sha(r))
                item['context']['claim_date'] = when.isoformat()
                fresh.append(item)
    require(labels==TOTAL and set(agreed)==set(TOTAL) and
            all(agreed[k]>=900 and agreed[k]>=.99*total[k] for k in TOTAL),'Unverified LIAR2 coding')
    info['identity_check'] = dict(labels=labels,original=total,agreement=agreed)
    info['news'] = predrop
    out = []
    for item in sorted(fresh,key=lambda r:priority(r['code'])):
        bad = index.inspect(item)
        if bad:
            predrop[bad] += 1
            continue
        index.include(item)
        out.append(item)
        predrop[item['label']] += 1
    require(sum(v for k,v in predrop.items() if not k.startswith('input_'))==
            predrop['input_1']+predrop['input_5'],'LIAR2 accounting')
    return out


def match(rows,info):
    cells = defaultdict(lambda:{T:[],F:[]})
    for item in rows:
        d = item['extra']
        cells[(d['year'],d['medium'])][item['label']].append(item)
    pairs = []
    for k in sorted(cells):
        pos,neg = [sorted(cells[k][label],key=lambda r:priority(r['code'])) for label in (T,F)]
        for p,n in zip(pos,neg):
            key = digest('match/'+p['code']+'/'+n['code'])
            pairs.append((key,p,n))
    n = min(240,len(pairs)//10*10)
    require(n>=140,'Insufficient time-transfer news')
    matched, used = [],set()
    for key,p,r in sorted(pairs,key=lambda a:a[0])[:n]:
        for item in (p,r):
            item['extra']['event'] = key
            matched.append(item)
            used.add(item['code'])
    risk, rest = [],{}
    for medium in ('media','other'):
        pool = [r for r in rows if r['label']==F and r['code'] not in used and r['extra']['medium']==medium]
        rest[medium] = len(pool)
        require(len(pool)>=200,'Insufficient risk group')
        for item in sorted(pool,key=lambda r:digest('risk/'+r['code']))[:200]:
            item['extra']['event'] = digest('risk-unit/'+item['code'])
            risk.append(item)
    info['matching'] = dict(possible=len(pairs),n=n,false_left_before_risk=rest,
                            pairs_by_year_and_cue=Counter(str(r['extra']['year'])+'_'+r['extra']['medium']
                                                          for r in matched if r['label']==T))
    return matched,risk


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--download',action='store_true')
    print({k:v['revision'] for k,v in sources(p.parse_args().download).items()})
