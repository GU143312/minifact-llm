"""Score the available evidence before reading any outputs for the new supplements."""
from argparse import ArgumentParser
from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,object_sha,read,require,sha
from evidence_study.audit import parse
from evidence_study.annual_trial import same
from evidence_study.base import HERE,PUBLIC,RUN
from evidence_study.numeric_data import get_rows,rank

DIR = HERE/'reading'
PAPER = 'docs/EVIDENCE_READING.md'
FILES = [PAPER,'evidence_study/reading.py','evidence_study/audit.py','evidence_study/supplement_data.py']
BATCH = RUN/'supplement'
ROUNDS = {'raw':('V',400),'more':('W',258)}


def prepare(create=False):
    require(sha(ROOT/PAPER)=='ea153fd45ec129f8009e00dc92da6ab88ea740f652ef482574ec903ece348e9e',
            'Changed reading protocol')
    original = get_rows('new')
    published = read(PUBLIC/'news_cases.json')
    included = {r['case'] for r in published if r['panel']=='main'}
    originals = {rank('anon',r['id'])[:18]:r for r in original}
    positions = read(BATCH/'mapping.json')
    packets = read(BATCH/'inputs.json')
    require(sha(BATCH/'mapping.json')==read(BATCH/'input.lock.json')['spec']['mapping'] and
            object_sha(packets)==read(BATCH/'input.lock.json')['inputs'],'Unverified additions')
    lookup = {x['id']:x for x in packets}
    basis = {}
    for mode,(code,n) in ROUNDS.items():
        items,private = [],{}
        for cid in sorted(included,key=lambda x:rank('anonymous-reading',mode,x)):
            r = originals[cid]
            t = positions[r['id']]['arms']['full']
            if mode=='more' and not t:
                continue
            q = lookup[t] if mode=='more' else r
            first = len(r['evidence'])
            require(q['text']==r['text'] and q['evidence'][:first]==r['evidence'],'Not paired')
            tag = f'{code}{len(items)+1:03d}'
            items.append(dict(id=tag,text=q['text'],evidence=[e['answer'] for e in q['evidence']],original=first))
            private[tag] = cid
        require(len(items)==n==len(set(private.values())),'Changed reading count')
        basis[mode] = dict(blind=same(DIR/mode/'blind.json',items,create),
                           private=same(DIR/mode/'private.json',private,create))
    return stamp(DIR/'protocol.json',dict(code=bind(FILES),inputs=sha(BATCH/'input.lock.json'),
                 stages=basis,readers=1,human=0),create)


def batch(mode):
    x = read(DIR/'protocol.json')
    path = DIR/mode/'blind.json'
    require(x['code']==bind(FILES) and sha(path)==x['stages'][mode]['blind'],'Materials drift')
    if mode=='more':
        seal('raw')
    return read(path)


def view(mode,start,n):
    for item in batch(mode)[start-1:start-1+n]:
        print(item['id'],item['text'])
        for k,txt in enumerate(item['evidence'],1):
            print(('+' if k>item['original'] else '')+str(k),txt)


def notes(mode):
    return b''.join(p.read_bytes() for p in sorted((DIR/mode/'records').glob('*.tsv')))


def append(mode,start,body):
    items = batch(mode)
    prefix = ROUNDS[mode][0]
    path = DIR/mode/'records'/f'{prefix}{start:03d}.tsv'
    require(not (DIR/mode/'notes.lock.json').exists() and 1<=start<=len(items),'Already sealed')
    lines = []
    for j,s in enumerate(body.strip().splitlines()):
        category,cite,why = s.strip().split('|')
        require(len(category)==2,'Need two codes')
        lines.append('\t'.join([f'{prefix}{j+start:03d}',*category,cite,why]))
    parse(lines,items[start-1:start-1+len(lines)])
    block = ('\n'.join(lines)+'\n').encode('utf8')
    if not path.exists():
        require(len(notes(mode).splitlines())==start-1,'Out-of-order observation')
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:
            f.write(block)
    require(path.read_bytes()==block,'Reading changed')
    print('Recorded',lines[0][:4],lines[-1][:4])


def seal(mode,create=False):
    items = batch(mode)
    records = parse(notes(mode).decode('utf8').splitlines(),items)
    spec = dict(protocol=sha(DIR/'protocol.json'),n=len(items),
                judgments=same(DIR/mode/'notes.json',records,create))
    if mode=='more':
        spec['prior'] = sha(DIR/'raw/notes.lock.json')
    return stamp(DIR/mode/'notes.lock.json',spec,create)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['ready','raw','more','verify'])
    mode = p.parse_args().mode
    if mode=='ready':
        print(prepare(True))
    elif mode=='verify':
        print(prepare(),seal('more'))
    else:
        print(seal(mode,True))
