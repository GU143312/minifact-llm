"""Post-hoc, masked passage audit. Prompts are excerpts, never additional instructions."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind, stamp
from . import stats, roles
from .shared import T, F, U, RUN, OUT, inputs, key, check, sha, read, require, order
from .outcomes import clean_id

BASE = RUN/'citations'
SOURCE = OUT/'decisions/claims_test.json'
RESULT = OUT/'decisions/citations.json'
SUMMARY = OUT/'metrics/citations.json'
FILES = ['docs/ALIGNMENT_CITATIONS.md','alignment_study/citations.py',
         'alignment_study/shared.py','alignment_study/stats.py','direct_study/metrics.py']
RELATIONS = dict(S=T, R=F, P='partial', X='unrelated', B='mixed')
DEFICIT = dict(G='grounded', P='scope', A='assertion', Q='attribution', M='medium',
               X='irrelevant', C='conflict')


def masked(create=False):
    docs = {d['id']:d for d in inputs('claims_test')}
    lookup = {clean_id(r['id']):r['doc'] for r in key('claims_test')['rows']}
    forecast = roles.DIR/'predictions.json'
    require(read(roles.DIR/'predictions.lock.json')['data']==sha(forecast), 'Different estimates')
    predictions = {r['input']['doc']:r for r in read(forecast)}
    eligible = [r for r in read(SOURCE) if not r['extra'] and 'review' not in r]
    chosen = [r for r in eligible if r['main']['verify'] != U]
    fillers = sorted((r for r in eligible if r['main']['verify'] == U),
                     key=lambda r:order('padding',r['id']))[:36]
    require(len(eligible)==244 and len(chosen)==144 and len(fillers)==36,'Changed audit scope')
    rows,links = [],[]
    for r in sorted(chosen+fillers,key=lambda r:order('hidden-citation',r['id'])):
        sid = lookup[r['id']]
        d = docs[sid]
        known = predictions[sid]
        require(known['outcome']['verify'] == r['main']['verify'], 'Verdict mismatch')
        point = r['point'] if r['point'] else max(known['input']['anchors'], key=lambda p:p['strength'])
        a,b = point['lo'],point['hi']
        passage = d['evidence'][point['paragraph']]['answer']
        require(0 <= a < b <= len(passage), 'Edited excerpt')
        rows.append([d['text'],passage[a:b]])
        links.append(r['id'])
    return stamp(BASE/'selection.json',dict(code=bind(FILES),forecast=sha(forecast),source=sha(SOURCE),
                 queue=check(BASE/'items.json',rows,create),links=check(BASE/'links.json',links,create)),create)


def items():
    spec = read(BASE/'selection.json')
    require(spec['code']==bind(FILES) and spec['queue']==sha(BASE/'items.json'),'Review drift')
    return read(BASE/'items.json')


def inspect(first,last):
    for index, (text,ref) in enumerate(items()[first-1:last],first):
        print(index, text)
        print(ref)


def validate(code, reason):
    require(isinstance(code,str) and len(code)==2 and code[0] in RELATIONS and code[1] in DEFICIT
            and len(reason.strip())>=7 and (code[1]!='G' or code[0] in 'SR')
            and (code[0]=='X')==(code[1]=='X') and (code[0]=='B')==(code[1]=='C'),
            'Invalid citation check')


def record(first,entries):
    queue = items()
    for i,(code, why) in enumerate(entries, first):
        validate(code,why)
        require(1<=i<=len(queue), 'Unknown review row')
        stamp(BASE/'notes'/f'{i:03d}.json',dict(code=code, reason=why, method='single_agent',
              item=order('citation-record', i, queue[i-1])),True)


def seal(create=False):
    lock = masked()
    notes = sorted((BASE/'notes').glob('*.json'))
    queue = items()
    require(len(notes)==len(queue),'Complete all citation checks first')
    for i,f in enumerate(notes,1):
        v=read(f)
        validate(v['code'],v['reason'])
        require(f.stem==f'{i:03d}' and v['item']==order('citation-record',i,queue[i-1]) and
                v['method']=='single_agent' and read(BASE/'selection.json')['utc'] < v['utc'], 'Invalid audit')
    return stamp(BASE/'review.json',dict(items=lock, notes=[sha(p) for p in notes]),create)


def part(row):
    if row['relation'] != row['vote']:
        return 'direction_unconfirmed'
    return 'grounded' if row['reason']=='grounded' else 'no_basis'


def budget(data):
    return dict(n=len(data),literal=sum(r['relation']==r['vote'] for r in data),
                contrary_sufficient=sum(r['relation']!=r['vote'] and r['reason']=='grounded' for r in data),
                stages=dict(Counter(part(r) for r in data)),
                relations=dict(Counter(r['relation'] for r in data)),reasons=dict(Counter(r['reason'] for r in data)))


def report(rows,orig):
    still = {r['id']:r for r in orig if not r['extra'] and 'review' not in r}
    expected = {k for k,r in still.items() if r['main']['verify'] in (T,F)}
    require(len(rows)==len({r['id'] for r in rows})==180 and
            {r['id'] for r in rows if r['vote']!=U}==expected and len(expected)==144,'Incomplete citations')
    for r in rows:
        old=still[r['id']]
        require(r['vote']==old['main']['verify'] and r['truth']==old['truth']
                and r['relation'] in RELATIONS.values() and r['reason'] in DEFICIT.values()
                and r['short']==(old['point']['unit'] if old['point'] else None), 'Review linkage')
    issued=[r for r in rows if r['vote']!=U]
    parts={'all':issued,'decoys':[r for r in rows if r['vote']==U],
           'paragraph':[r for r in issued if not r['short']], 'fragment':[r for r in issued if r['short']]}
    for y in (T,F):
        for z in (T,F):
            parts[stats.VOTE[y]+'_'+stats.VOTE[z]]=[r for r in issued if r['vote']==z and r['truth']==y]
    contrasts = {}
    for name,added in (('main',False),('extra',True)):
        subset = [r for r in orig if r['extra']==added]
        contrasts[name] = {m+'_vs_'+base:stats.effects(subset,m,ref=base)
            for m,base in [('adapt','C'),('score','adapt'),('score','D'),('verify','score')]}
    return dict(material={k:budget(s) for k,s in parts.items()}, contrasts=contrasts)


def publish(create=False):
    seal()
    claims=read(SOURCE)
    index={r['id']:r for r in claims}
    rows=[]
    for i,code in enumerate(read(BASE/'links.json'),1):
        c=index[code]
        v=read(BASE/'notes'/f'{i:03d}.json')['code']
        rows.append(dict(id=code, vote=c['main']['verify'],truth=c['truth'],relation=RELATIONS[v[0]],
                         reason=DEFICIT[v[1]], short=c['point']['unit'] if c['point'] else None))
    rows.sort(key=lambda r:r['id'])
    return dict(details=check(RESULT, rows,create),summary=check(SUMMARY,report(rows,claims),create))


def verify():
    require(report(read(RESULT),read(SOURCE))==read(SUMMARY),'Citation audit replay drift')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('job',choices=['prepare','seal','publish'])
    cli.add_argument('--create',action='store_true')
    opt=cli.parse_args()
    print(dict(prepare=masked,seal=seal,publish=publish)[opt.job](opt.create))
