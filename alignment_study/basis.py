"""Coverage follow-up. All original packets outside the first 60, re-read after aggregate outcomes."""
from argparse import ArgumentParser
from collections import Counter
import re

from direct_study.boundary import stamp, bind
from . import citations, readback
from .shared import T, F, U, RUN, OUT, read, sha, inputs, key, order, require, check
from .outcomes import clean_id

FOLDER = RUN/'basis'
FILES = ['alignment_study/basis.py','alignment_study/readback.py', 'alignment_study/citations.py',
         'alignment_study/shared.py','docs/ALIGNMENT_BASIS.md']
RESULT = OUT/'decisions/basis.json'
SUMMARY = OUT/'metrics/basis.json'
AMBIG = 'AMBIGUOUS'
RELATIONS = dict(S=T, R=F, A=AMBIG, P=U, Q=U, X=U, M=U, B=U)
REASONS = dict(S='evidence', R='conflict', A='unclear', P='scope', Q='quotation',
               X='missing', M='medium', B='assertion')
METHODS = ('D','C','adapt','score','local','verify')


def prepare(create=False):
    readback.complete()
    citations.seal()
    source = {clean_id(r['id']):r['doc'] for r in key('claims_test')['rows'] if not r['extra']}
    omit = set(clean_id(k) for k in read(readback.FOLDER/'links.json').values())
    items = {r['id']:r for r in inputs('claims_test')}
    codes = sorted(source.keys()-omit, key=lambda k:order('complete-reading', k))
    require(len(source)==304 and len(omit)==60 and len(codes)==244, 'Wrong packet set')
    queue = []
    for code in codes:
        d = items[source[code]]
        queue.append([d['text'],*[e['answer'] for e in d['evidence']]])
    return stamp(FOLDER/'spec.json', dict(code=bind(FILES), previous=sha(readback.FOLDER/'lock.json'),
        forecasts=sha(citations.SOURCE), snippets=sha(citations.BASE/'review.json'),
        queue=check(FOLDER/'packets.json',queue,create), links=check(FOLDER/'links.json',codes,create)), create)


def items():
    spec = read(FOLDER/'spec.json')
    require(spec['code']==bind(FILES) and spec['queue']==sha(FOLDER/'packets.json'),'Changed packet')
    return read(FOLDER/'packets.json')


def inspect(first,last):
    for n, packet in enumerate(items()[first-1:last], first):
        print(f'\n{n:03d}',packet[0])
        for j,p in enumerate(packet[1:],1):
            print(f'{j}>',p)


def validate(tag, refs, note, packet):
    require(tag in RELATIONS and refs and len(set(refs))==len(refs)
            and all(isinstance(j,int) and 1 <= j < len(packet) for j in refs)
            and len(note.strip()) >= 8, 'Incomplete basis judgment')


def record(first, notes):
    data = items()
    pending = []
    for n,s in enumerate(notes,first):
        m = re.fullmatch(r'([SRAPQXMB])([1-5]+) (.+)', s)
        require(m and 1<=n<=len(data), f'Invalid entry {n}')
        tag, cites, note = m.groups()
        refs = list(map(int, cites))
        validate(tag, refs, note, data[n-1])
        pending.append((n,dict(tag=tag, refs=refs, note=note, who='single_agent_posthoc',
                                packet=order('basis', n, data[n-1]))))
    for n, item in pending:
        stamp(FOLDER/'notes'/f'{n:03d}.json', item, True)


def seal(create=False):
    spec = prepare()
    data = items()
    files = sorted((FOLDER/'notes').glob('*.json'))
    require(len(files)==len(data),'Missing packet review')
    for i,(file, packet) in enumerate(zip(files,data),1):
        v = read(file)
        validate(v['tag'],v['refs'],v['note'],packet)
        require(file.stem==f'{i:03d}' and v['who']=='single_agent_posthoc'
                and v['packet']==order('basis',i,packet) and read(FOLDER/'spec.json')['utc']<v['utc'],
                'Packet mismatch')
    return stamp(FOLDER/'review.json',dict(spec=spec, notes=[sha(f) for f in files]), create)


def breakdown(data):
    return dict(n=len(data), relation=dict(Counter(x['relation'] for x in data)),
                gaps=dict(Counter(x['reason'] for x in data if x['relation']==U)),
                adequate=sum(x['truth']==x['relation'] for x in data),
                opposite=sum(x['truth']!=x['relation'] and x['relation'] in (T,F) for x in data))


def describe(data):
    yes = [x for x in data if x['truth']==T]
    no = [x for x in data if x['truth']==F]
    best = [x for x in data if x['relation'] in (x['truth'],AMBIG)]
    n = len(data)
    nf = len(no)
    out = dict(all=breakdown(data), positive=breakdown(yes), negative=breakdown(no),
               optimistic=len(best), more_for_accuracy=max(0,4*n//5+1-len(best)),
               more_for_detection=max(0,nf-3*nf//20-sum(x['truth']==F for x in best)), methods={})
    for m in METHODS:
        def by(rows, *choices):
            return breakdown([r for r in rows if r['main'][m] in choices])
        out['methods'][m] = dict(t_to_f=by(yes,F),t_to_t=by(yes,T), t_other=by(yes,U,None),
                    f_to_t=by(no,T), f_to_f=by(no,F), f_missed=by(no,T,U,None), f_other=by(no,U,None),
                    unresolved=by([r for r in data if r['relation']==U],U))
    return out


def delta(pairs):
    def same_ground(p, x):
        return (p['reason']=='grounded' and p['relation']==p['vote'], x['relation']==p['vote'])
    agree = Counter(same_ground(p,x) for p,x in pairs)
    def direction(p):
        if p['reason']=='grounded':
            return p['relation']
        return AMBIG if p['relation']=='mixed' else U
    return dict(n=len(pairs), both=agree[True,True], only_excerpt=agree[True,False],
                only_full=agree[False,True], neither=agree[False,False],
                basis_agreement=sum(direction(p)==x['relation'] for p,x in pairs))


def report(rows, originals, snippets):
    base = {r['id']:r for r in originals if not r['extra']}
    sample = {r['id']:r for r in rows}
    require(len(sample)==len(rows)==244 and sample.keys()=={k for k,r in base.items() if 'review' not in r},
            'Incomplete follow-up')
    old, new = [], []
    for code,r in base.items():
        note = r['review'] if 'review' in r else sample[code]
        y = note['relation']
        refs = note['evidence']
        require(y in readback.MAP.values() and note['reason'] in readback.REASON and refs and
                len(refs)==len(set(refs)) and all(1<=k<=r['size'] for k in refs), 'Bad annotation')
        if code in sample:
            require(any(y == RELATIONS[t] and note['reason'] == REASONS[t] for t in RELATIONS),
                    'Incompatible direction and reason')
        (old if 'review' in r else new).append({**r, 'relation':y, 'reason':note['reason']})
    require(len(old)==60 and len(new)==244 and len(base)==304 and
            Counter(x['truth'] for x in old) == {T:30,F:30} and
            Counter(x['truth'] for x in new) == {T:122,F:122}, 'Changed split')
    pointers = [(s,sample[s['id']]) for s in snippets if s['vote'] in (T,F)]
    require(len(pointers)==len({s['id'] for s,x in pointers})==144 and
            all(s['vote']==base[s['id']]['main']['verify'] and s['truth']==base[s['id']]['truth']
                for s,x in pointers), 'Citation drift')
    repeated = [s for s,x in pointers if x['identical']]
    require(all(base[s['id']]['size']==1 for s in repeated)
            and all(isinstance(x['identical'],bool) or x['identical'] is None for x in rows)
            and {s['id'] for s,x in pointers}=={x['id'] for x in rows if x['identical'] is not None},
            'Wrong excerpt membership')
    return dict(previous=describe(old), followup=describe(new), combined=describe(old+new),
                citations=dict(all=delta(pointers), identical=delta([(s,x) for s,x in pointers if x['identical']]),
                extended=delta([(s,x) for s,x in pointers if not x['identical']]),
                false_approvals=delta([(s,x) for s,x in pointers if s['vote']==T and s['truth']==F])))


def publish(create=False):
    seal()
    snippets = read(citations.RESULT)
    chosen = {s['id'] for s in snippets if s['vote'] in (T,F)}
    texts = dict(zip(read(citations.BASE/'links.json'),read(citations.BASE/'items.json'),strict=True))
    rows = []
    for i,(code,packet) in enumerate(zip(read(FOLDER/'links.json'), items(),strict=True),1):
        note = read(FOLDER/'notes'/f'{i:03d}.json')
        if code in chosen:
            require(texts[code][0]==packet[0] and any(texts[code][1] in v for v in packet[1:]),
                    'Missing displayed citation')
        rows.append(dict(id=code,relation=RELATIONS[note['tag']],reason=REASONS[note['tag']],
                         evidence=note['refs'], identical=(packet==texts[code]) if code in chosen else None))
    rows.sort(key=lambda r:r['id'])
    metrics = report(rows,read(citations.SOURCE),snippets)
    return check(RESULT,rows,create),check(SUMMARY,metrics,create)


def verify():
    require(read(SUMMARY)==report(read(RESULT),read(citations.SOURCE),read(citations.RESULT)),
            'Packet diagnostics do not reproduce')


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('step', choices=['prepare','seal','publish','verify'])
    cli.add_argument('--create', action='store_true')
    a = cli.parse_args()
    print(verify() if a.step=='verify' else {'prepare':prepare,'seal':seal,'publish':publish}[a.step](a.create))
