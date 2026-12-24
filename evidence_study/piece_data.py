"""Paired material changes. No target or model output is supplied to the selector."""
from argparse import ArgumentParser

from direct_study.boundary import bind,stamp
from direct_study.common import QUESTION,ROOT,check_packet,object_sha,read,require,sha
from direct_study.overlap import terms
from evidence_study import audit,reading
from evidence_study.annual_trial import same
from evidence_study.base import CASES,RUN
from evidence_study.numeric_data import get_rows,rank

NAME = 'pieces'
DIR = RUN/NAME
PAPER = 'docs/EVIDENCE_PIECES.md'
REQUIRED = 'fd016f3072435efe6b6c0973b1c7cebc473484baa11ce8959450029baeade28a'
FILES = [PAPER,*['evidence_study/'+s+'.py' for s in ('piece_data','audit','reading','numeric_data')],
         'direct_study/overlap.py']
EMPTY = [dict(question=QUESTION,answer='No evidence was provided.')]
BLIND = DIR/'blind.json'


def collect():
    """Link the two independent permutations back to their original, untouched input rows."""
    audit.prepare()
    audit.complete()
    reading.prepare()
    reading.seal('raw')
    historical,sources = audit.population()
    meta = {r['id']:(r['case'],r['panel']) for r in sources}
    new = {rank('anon',r['id'])[:18]:r for r in get_rows('new')}
    result = {}
    for directory,old in ((CASES,True),(reading.DIR/'raw',False)):
        marks = read(directory/'notes.json')
        index = read(directory/'private.json')
        for tag,sid in index.items():
            k,panel = meta[sid] if old else (sid,'new')
            note = marks[tag]
            require(k not in result,'Case collision')
            result[k] = dict(x=historical[sid] if old else new[sid],panel=panel,
                             refs=sorted(note['evidence']) if note['relation'] in 'SR' else [])
    require(len(result)==766 and sum(bool(v['refs']) for v in result.values())==173,'Unexpected draw')
    return result


def donors(items):
    def profile(x):
        body = ' '.join(e['question']+' '+e['answer'] for e in x['evidence'])
        return len(x['evidence']),len(body),terms(body),object_sha(x['evidence'])
    features = {k:profile(v['x']) for k,v in items.items()}
    out = {}
    for cid,r in items.items():
        a,b,_,sig = features[cid]
        words = terms(r['x']['text'])
        def score(other):
            n,m,v,_ = features[other]
            return (len(words & v),abs(a-n),abs(b-m),other)
        keys = [k for k,v in items.items() if k!=cid and v['panel']==r['panel'] and
                v['x']['text']!=r['x']['text'] and features[k][3]!=sig]
        require(bool(keys),'No distinct donor')
        # Anonymous case keys already are stable hashes.
        out[cid] = min(keys,key=score)
    return out


def variations(row,refs,replacement):
    """None means reusing the exact original. [] is explicitly replaced with EMPTY."""
    old = row['evidence']
    packets = {}
    def packet(lines):
        if lines==old:
            return None
        temp = dict(text=row['text'],context=row['context'],evidence=lines or EMPTY)
        identifier = 'J-'+object_sha([row['id'],temp])[:18]
        item = dict(id=identifier,**temp)
        check_packet(item)
        require(packets.setdefault(identifier,item)==item,'Hash collision')
        return identifier
    require(old!=EMPTY and replacement not in (old,EMPTY,[]),'Invalid comparison')
    views = dict(raw=None,empty=packet([]),swap=packet(replacement))
    if refs:
        all_ids = range(1,len(old)+1)
        require(sorted(set(refs))==refs and all(i in all_ids for i in refs),'Invalid citation')
        def subset(idx):
            return packet([old[i-1] for i in idx])
        views['cited'] = subset(refs)
        views['rest'] = subset([i for i in all_ids if i not in refs])
        for i in all_ids:
            views['only_'+str(i)] = subset([i])
            views['without_'+str(i)] = subset([j for j in all_ids if j!=i])
    return views,packets


def generate():
    require(sha(ROOT/PAPER)==REQUIRED,'Protocol changed')
    items = collect()
    swapped = donors(items)
    registry,index,reading_items = {},{},{}
    for cid,v in sorted(items.items()):
        x,refs,other = v['x'],v['refs'],swapped[cid]
        parts = x['evidence']
        views,cases = variations(x,refs,items[other]['x']['evidence'])
        require(not registry.keys()&cases.keys(),'Duplicate id')
        registry.update(cases)
        index[cid] = dict(panel=v['panel'],original=object_sha(x),n=len(parts),donor=other,refs=refs,views=views)
        if refs and len(parts)>1:
            for i,part in enumerate(parts,1):
                reading_items[cid,i] = dict(text=x['text'],context=x['context'],evidence=[part])
    order = sorted(reading_items,key=lambda k:object_sha(['one-evidence',*k]))
    ids = {f'J{i:03d}':list(k) for i,k in enumerate(order,1)}
    deck = [dict(id=t,**reading_items[tuple(k)]) for t,k in ids.items()]
    require(len({k for k,i in order})==77,'Subgroup changed')
    return [registry[k] for k in sorted(registry)],index,ids,deck


def prepare(create=False):
    rows,index,lookup,deck = generate()
    config = dict(code=bind(FILES),old=sha(CASES/'notes.lock.json'),fresh=sha(reading.DIR/'raw/notes.lock.json'),
                  n=len(deck),measurements=len(rows),blind=same(BLIND,deck,create),
                  lookup=same(DIR/'keys.json',lookup,create),index=same(DIR/'mapping.json',index,create),
                  planned=same(DIR/'planned.json',rows,create))
    return stamp(DIR/'materials.lock.json',config,create)


def deck():
    conf = read(DIR/'materials.lock.json')
    require(conf['code']==bind(FILES) and sha(BLIND)==conf['blind'],'Drift before reading')
    return read(BLIND)


def show(start,n):
    for t in deck()[start-1:start-1+n]:
        ref = t['evidence'][0]
        context = ' '.join(str(x) for x in t['context'].values() if x)
        print(t['id'],context,t['text'])
        if ref['question']!=QUESTION:
            print('?',ref['question'])
        print('>',ref['answer'])


def body():
    return b''.join(p.read_bytes() for p in sorted((DIR/'ratings').glob('*.tsv')))


def append(start,entries):
    items = deck()
    require(1<=start<=len(items) and not (DIR/'marks.lock.json').exists(),'Outside review period')
    lines = []
    for i,line in enumerate(entries.strip().splitlines(),start):
        label,note = line.strip().split('|')
        require(len(label)==2,'Expected two codes')
        lines.append('\t'.join([f'J{i:03d}',*label,'1',note]))
    audit.parse(lines,items[start-1:start-1+len(lines)])
    storage = DIR/'ratings'/f'J{start:03d}.tsv'
    raw = ('\n'.join(lines)+'\n').encode('utf-8')
    if not storage.exists():
        require(len(body().splitlines())==start-1,'Out of order')
        storage.parent.mkdir(exist_ok=True,parents=True)
        with storage.open('xb') as f:
            f.write(raw)
    require(storage.read_bytes()==raw,'Existing answer differs')
    print('Recorded',lines[0][:4],lines[-1][:4])


def seal(create=False):
    items = deck()
    result = audit.parse(body().decode('utf8').splitlines(),items)
    return stamp(DIR/'marks.lock.json',dict(protocol=sha(DIR/'materials.lock.json'),
                 ratings=same(DIR/'marks.json',result,create),n=len(items),human=0),create)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=('ready','seal','verify'))
    mode = cli.parse_args().mode
    print(prepare(mode=='ready'))
    if mode!='ready':
        print(seal(mode=='seal'))
