"""Separate question wording from article target, from a bounded view of the source. No relabeling."""
from argparse import ArgumentParser
from collections import Counter
import re

from direct_study.boundary import stamp,bind
from direct_study.common import ROOT,T,F,read,require,sha,object_sha
from evidence_study.annual_trial import same
from evidence_study.audit import LABELS,TAGS
from evidence_study.base import PUBLIC,HERE,RUN
from evidence_study.numeric_data import QUAN,clean,rank
from evidence_study.paired_reading import combine,ROWS,PRIOR,PAIR
from evidence_study.alignment import tokens

DIR = HERE/'targets'
PAPER = 'docs/EVIDENCE_TARGET.md'
DESIGN = 'd492f56128bb366bf4f4a67e7fa1dffa9b5085d42a71aa3db814553005e91e39'
FILES = [PAPER,'evidence_study/targets.py','evidence_study/numeric_data.py',
         'evidence_study/alignment.py','evidence_study/paired_reading.py']
ROLES = 'OPCD'
SCREEN = re.compile(
    r'^\W*(?:no\b[,.!—:]|false\b[:!]|fact\s*check\b|debunked\b)|'
    r'\b(?:does|did|do|is|are|was|were)\s+not\b|\bno\s+evidence\b|n.t\s+show\b|'
    r'\bnot (?:a|an|from|of|in|showing)\b|'
    r'\b(?:false|misleading|hoax|fabricated|fake|baseless|wrong|miscaptioned|unrelated|no proof|'
    r'incorrect|inaccurate|misrepresented)\b',re.I)
CUE = re.compile(r'\b(?:conclu\w+|verdic\w+|true|false|incorrect|accurate|mislead\w+|instead|in fact|'
                 r'off by|actually|rated?|ruling|rating|rounded?|found|examined|verified|therefore|'
                 r'correct|evidence|misleading|correctly|confirmed|no proof)\b',re.I)
OUT = PUBLIC/'target_cases.json'
METRICS = PUBLIC/'target_metrics.json'


def order(key,case):
    return object_sha(['origin-check-1214',key,case])


def allocate(references,inputs,appended):
    main=[r for r in references if r['panel']=='main']
    def ids(label,pred):
        return {x['case'] for x in main if x['truth']==label and x['results']['C']==pred}
    rejected=ids(T,F)
    pool=ids(T,T)
    accepted=ids(F,T)
    shared=set()
    controls=set()
    for group in {r['group'] for r in main}:
        here={r['case'] for r in main if r['group']==group}
        n=min(len(here&rejected),len(here&pool))
        for batch,chosen in ((rejected,shared),(pool,controls)):
            chosen.update(sorted(here&batch,key=lambda key:order('same_type',key))[:n])
    screened={k for k,r in inputs.items() if SCREEN.search(r['text'])}
    origins={r['case'] for r in appended if (r['truth'],r['end']) in ((T,'R'),(F,'S'))}
    groups=dict(rejected=rejected,same_type=shared,correct=controls,approved=accepted,
                screened=screened,previous=origins)
    require([len(x) for x in groups.values()]==[79,72,72,30,24,5],'Selection changed')
    order_ids=sorted(set.union(*groups.values()),key=lambda k:order('reading',k))
    return {f'H{i:03}':dict(case=k,groups=[name for name,v in groups.items() if k in v])
            for i,k in enumerate(order_ids,1)}


def extract(claim,article):
    """Exact, capped source spans. Never select by an existing verdict field or prediction."""
    chunk=re.compile(r'.+?(?:(?<=[.!?])(?=\s+[A-Z“"\d])|(?=\n)|\Z)',re.S)
    scored=[]
    query={w for w in tokens(claim) if len(w)>2}
    numbers=set(re.findall(r'\d+(?:[.,]\d+)*',claim))
    for hit in chunk.finditer(article):
        s=hit[0].strip()
        if not s or len(s)<18:
            continue
        offset=hit.start()+hit[0].find(s)
        # Use the first 360 characters of very long runs. Retain an explicit truncation flag.
        quote=s[:360].rstrip()
        words={w for w in tokens(quote) if len(w)>2}
        figures=set(re.findall(r'\d+(?:[.,]\d+)*',quote))
        agree=len(words&query)
        lead=2*int(offset<=245)
        close=3*int(offset+len(quote)>=len(article)-640)
        cue=5*int(bool(CUE.search(quote)))
        score=10*agree/(len(words)+4)**.5+2*len(figures&numbers)+int(bool(figures))+lead+close+cue
        if ' '.join(quote.split()).casefold().strip('.“”"')==claim.casefold().strip('.“”"'):
            score-=6
        scored.append((score,offset,quote,len(s)>360,words))
    require(scored,'No article passage to inspect')
    picked=[]
    chosen=[]
    cap=1050
    for score,start,part,clipped,words in sorted(scored,key=lambda v:(-v[0],v[1])):
        if len(picked)>=5 or len(part)>cap or any(len(words&u)/max(1,len(words|u))>.84 for u in picked):
            continue
        picked.append(words)
        cap-=len(part)
        end=start+len(part)
        require(article[start:end]==part,'Snippet offset mismatch')
        chosen.append(dict(start=start,end=end,quote=part,clipped=clipped))
    require(0<len(chosen)==len(picked)<=5,'Selection mismatch')
    return sorted(chosen,key=lambda s:s['start'])


def selected():
    require(sha(ROOT/PAPER)==DESIGN and
            sha(RUN/'news/inputs.json')==read(RUN/'news/input.lock.json')['inputs'],'Changed inputs')
    refs=read(PRIOR)
    inputs={rank('anon',r['id'])[:18]:r for r in read(RUN/'news/inputs.json')}
    require(len(inputs)==len(refs)==700 and set(inputs)=={r['case'] for r in refs},'News frame mismatch')
    modes=allocate(refs,inputs,combine(read(ROWS),refs,read(PAIR)))
    full=read(QUAN/'val_claims_quantemp.json')
    count=Counter(clean(r['claim']) for r in full)
    article={clean(r['claim']):r['doc'] for r in full if count[clean(r['claim'])]==1}
    out=[]
    for sid,detail in modes.items():
        text=inputs[detail['case']]['text']
        data=article[text]
        out.append(dict(id=sid,text=text,passages=extract(text,data)))
    return modes,out


def ready(create=False):
    index,items=selected()
    return stamp(DIR/'plan.json',dict(files=bind(FILES),source=sha(QUAN/'val_claims_quantemp.json'),
        refs=[sha(p) for p in (PRIOR,ROWS,PAIR)],n=len(items),draw=same(DIR/'index.private.json',index,create),
        view=same(DIR/'excerpt.private.json',items,create)),create)


def packets():
    spec=read(DIR/'plan.json')
    path=DIR/'excerpt.private.json'
    require(spec['files']==bind(FILES) and spec['view']==sha(path),'Unexpected reading materials')
    return read(path)


def parse(rows,lines):
    require(len(rows)==len(lines) and rows,'Missing excerpt review')
    result={}
    for row,line in zip(rows,lines,strict=True):
        key,marks,refs,why=line.split('\t')
        require(key==row['id'] and len(marks)==3 and marks[0] in ROLES and
                marks[1] in LABELS and marks[2] in TAGS and 6<=len(why.strip())<=280,'Bad mark '+key)
        evidence=[int(x) for x in refs]
        require(0<len(evidence)==len(set(evidence)) and all(1<=x<=len(row['passages']) for x in evidence),
                'Check reference '+key)
        result[key]=dict(target=marks[0],relation=marks[1],focus=marks[2],refs=evidence,why=why)
    return result


def save(first,body):
    require(not (DIR/'ratings.lock.json').exists(),'Already sealed')
    lines=[f'H{first+i:03}\t'+s.replace('|','\t') for i,s in enumerate(body.strip().splitlines())]
    source=packets()
    parse(source[first-1:first-1+len(lines)],lines)
    out=DIR/'notes'/f'H{first:03}.tsv'
    out.parent.mkdir(exist_ok=True,parents=True)
    for f in out.parent.glob('H*.tsv'):
        if f!=out:
            require(not {x[:4] for x in lines}&{x[:4] for x in f.read_text(encoding='utf8').splitlines()},
                    'Overlap with another batch')
    from transfer_study.release import write_once
    write_once(out,('\n'.join(lines)+'\n').encode('utf8'))
    print(lines[0][:4],lines[-1][:4])


def seal(create=False):
    design=ready()
    files=sorted((DIR/'notes').glob('H*.tsv'))
    lines=[y for p in files for y in p.read_text(encoding='utf8').splitlines()]
    ratings=parse(packets(),lines)
    return stamp(DIR/'ratings.lock.json',dict(design=design,n=len(ratings),
           ledger=object_sha([sha(p) for p in files]),ratings=same(DIR/'ratings.private.json',ratings,create)),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['ready','verify','seal'])
    cmd=cli.parse_args().mode
    print(ready(True) if cmd=='ready' else seal(cmd=='seal'))
