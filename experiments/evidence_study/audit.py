"""New masked diagnostic of fixed historical outcomes. Only the selector joins reference keys."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from direct_study.boundary import bind, stamp
from direct_study.common import F,T,U,BASE,QUESTION,check_packet,object_sha,put,read,require,sha
from direct_study.learner import decide
from evidence_study.base import CASES, PUBLIC, QA, TRANSFER

SIZES = {'liar':38,'time':17,'quantemp':45,'main':22}
FILES = ['docs/EVIDENCE_AUDIT.md','evidence_study/__init__.py','evidence_study/base.py',
         'evidence_study/audit.py','direct_study/learner.py']
TAGS = 'NUYGQCLED'
LABELS = 'SRIA'


def rank(*args):
    return object_sha(['audit-2026-12-14',*args])


def old(folder):
    original = folder==BASE
    meta = read(folder/'data/manifest.json')
    if original:
        meta = meta['stages']['independent']
    doc,answer = (('independent.inputs','independent.answers') if original else ('packets','key'))
    inp,key = [folder/'data'/(name+'.json') for name in (doc,answer)]
    require(sha(inp)==meta['inputs' if original else 'packets'] and
            sha(key)==meta['answers' if original else 'key'],'Older test cohort changed')
    pred = (BASE/'final/independent.predictions.json' if original else
            (TRANSFER/'new' if folder==TRANSFER else folder)/'predictions.json')
    lock = read(pred.parent/'predictions.lock.json')
    require(sha(pred)==(lock['predictions']['independent'] if original else
                       lock['predictions'] if folder==TRANSFER else lock['cases']),'Unsealed decisions')
    records = read(pred)['rows'] if original else read(pred)
    rows = read(inp)
    refs = read(key)
    ref = {r['id']:r for r in refs}
    require([r['id'] for r in rows]==[p['id'] for p in records] and
            set(ref)=={r['id'] for r in rows} and len(rows)==len(refs)==len(ref),'Bad historical join')
    reviewed = read(folder/'review/index.private.json')
    material = read(folder/'review/blind.json')
    require(set(reviewed)=={s['id'] for s in material} and len(set(reviewed.values()))==len(material)
            and all(reviewed[s['id']] in ref for s in material),'Prior draw mismatch')
    sampled = set(reviewed.values())
    ds = [p['D'] for p in records]
    zs = [p['score' if original else 'c_score'] for p in records]
    cs = [p['candidate' if original else 'C'] for p in records]
    require(decide(zs,ds,'fallback',-.05,.20)==cs,'C reconstruction error')
    for i,r in enumerate(rows):
        k = ref[r['id']]
        require(k['input_sha256' if original else 'packet']==object_sha(r),'Unmatched record')
        if k['panel'] not in SIZES:
            continue
        check_packet(r)
        yield r,dict(id=r['id'],case=rank('pub',r['id'])[:16],panel=k['panel'],truth=k['verdict'],
                     D=ds[i],C=cs[i],score=zs[i],earlier=r['id'] in sampled)


def population():
    stream = [v for p in (BASE,TRANSFER,QA) for v in old(p)]
    docs = {r['id']:r for r,k in stream}
    rows = [k for r,k in stream]
    counts = Counter((r['panel'],r['truth']) for r in rows)
    require(counts=={(g,t):n for g,n in [('liar',190),('time',190),('quantemp',100),('main',67)]
                     for t in (T,F)} and len(docs)==len(stream)==1094,'Unexpected historical frames')
    return docs,rows


def choose(rows):
    draw = []
    for panel,n in SIZES.items():
        data = [r for r in rows if r['panel']==panel]
        misses = [r for r in data if r['truth']==T and r['C']!=T]
        correct = [r for r in data if r['truth']==T and r['C']==T]
        failures = [r for r in data if r['truth']==F and r['C']==T]
        other = [r for r in data if r['truth']==F and r['C']!=T]
        require(len(misses)==n<=len(correct) and len(failures)<=n and len(other)>=n-len(failures),
                'Review design cannot be applied')
        draw.extend(misses+sorted(correct,key=lambda x:rank('control',x['id']))[:n])
        draw.extend(failures+sorted(other,key=lambda x:rank('foil',x['id']))[:n-len(failures)])
    index = {f'X{i:03d}':r['id'] for i,r in enumerate(sorted(draw,key=lambda x:rank('shuffle',x['id'])),1)}
    require(len(set(index.values()))==len(index)==366,'Repeated or missing review record')
    return index


def project(r,tag):
    items = [dict(question='' if u['question']==QUESTION else u['question'],answer=u['answer'])
             for u in r['evidence']]
    return dict(id=tag,text=r['text'],context=r['context'],evidence=items)


def prepare(write=False):
    docs,rows = population()
    mapping = choose(rows)
    items = [project(docs[sid],tag) for tag,sid in mapping.items()]
    data = {'blind':items,'private':mapping,'history':rows}
    if write:
        for k,v in data.items():
            put(CASES/(k+'.json'),v)
    record = dict(sources=bind(FILES),sizes=SIZES,n=len(items),agent=True,people=0,
                  data={k:object_sha(v) for k,v in data.items()})
    require(all(sha(CASES/(k+'.json'))==v for k,v in record['data'].items()),'Material drift')
    return stamp(CASES/'protocol.json',record,write)


def materials():
    plan = read(CASES/'protocol.json')
    require(plan['sources']==bind(FILES) and sha(CASES/'blind.json')==plan['data']['blind'],'Wrong draw')
    return read(CASES/'blind.json')


def parse(lines,items):
    require(len(lines)==len(items) and items,'Record count mismatch')
    result = {}
    for line,item in zip(lines,items):
        tag,y,t,refs,note = line.split('\t')
        require(tag==item['id'] and tag not in result and len(y)==len(t)==1 and
                y in LABELS and t in TAGS and 6<=len(note.strip())<=480,'Bad entry '+tag)
        indices = [int(x) for x in refs.split(',')] if refs!='-' else []
        require((indices or y in 'IA') and len(indices)==len(set(indices)) and
                all(1<=i<=len(item['evidence']) for i in indices),'Bad citation '+tag)
        result[tag] = dict(relation=y,focus=t,evidence=indices,reason=note)
    return result


def append(start,text):
    items = materials()
    lines = [f'X{start+i:03d}\t'+r.replace('|','\t') for i,r in enumerate(text.strip().splitlines())]
    folder = CASES/'notes'
    require(1<=start<=len(items) and not (CASES/'notes.lock.json').exists(),'Bad start or locked reading')
    parse(lines,items[start-1:start-1+len(lines)])
    folder.mkdir(exist_ok=True,parents=True)
    path = folder/f'X{start:03d}.tsv'
    blob = ('\n'.join(lines)+'\n').encode('utf8')
    old = b''.join(p.read_bytes() for p in sorted(folder.glob('*.tsv')) if p!=path)
    if not path.exists():
        require(len(old.splitlines())==start-1,'Read in order')
        with path.open('xb') as f:
            f.write(blob)
    require(path.read_bytes()==blob,'Notes already exist')
    print('Saved',len(lines),lines[-1][:4])


def complete(write=False):
    items = materials()
    body = b''.join(p.read_bytes() for p in sorted((CASES/'notes').glob('*.tsv')))
    answers = parse(body.decode('utf8').splitlines(),items)
    if write:
        put(CASES/'notes.json',answers)
    require(read(CASES/'notes.json')==answers,'Reading changed')
    spec = dict(protocol=sha(CASES/'protocol.json'),n=len(items),notes=sha(CASES/'notes.json'),
                masked_row_results=True,human_reviewers=0)
    return stamp(CASES/'notes.lock.json',spec,write)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=('prepare','verify','seal','review'))
    m = p.parse_args().mode
    print(prepare(m=='prepare') if m in ('prepare','verify') else complete(m=='seal'))
