"""Register selective follow-up on masked, evidence-poor statements. No target labels in the queue."""
from argparse import ArgumentParser
from collections import Counter
from urllib.parse import urlsplit
import re

from direct_study.boundary import bind, stamp
from direct_study.external import cue
from . import readback
from .shared import (U, RUN, PREP, sha, key, require, read, order, check, packet, seal_inputs)

DIR = RUN/'rescue'
NAME = 'rescue_test'
CHOICE = RUN/'roles/choice.json'
SOURCES = ['docs/ALIGNMENT_RECOVERY.md', 'alignment_study/rescue.py', 'alignment_study/shared.py',
           'alignment_study/readback.py', 'direct_study/external.py']
KIND = ('primary', 'report')
STATUS = ('located','partial','unavailable','unresolved','media','scope')


def register(create=False):
    notes = readback.complete()
    links = read(readback.FOLDER/'links.json')
    media = {r['id']:r['media'] for r in key('claims_test')['rows'] if not r['extra']}
    queue = []
    for case in read(readback.FOLDER/'cases.json'):
        sid = case['case']
        first = read(readback.FOLDER/'notes'/(sid+'.json'))
        if first['relation']==U and not media[links[sid]]:
            queue.append(dict(**case, gap=first['note']))
    queue.sort(key=lambda r:order('rescue',r['case']))
    require(read(CHOICE)['utc'] < read(readback.FOLDER/'lock.json')['utc'], 'Invalid order of masking')
    return stamp(DIR/'selection.json',dict(choice=sha(CHOICE), notes=notes, total=len(queue),
                 cohort=sha(PREP/'claims.lock.json'), code=bind(SOURCES),
                 subset=check(DIR/'attempts.json',queue[:24],create)),create)


def attempts():
    spec = read(DIR/'selection.json')
    require(spec['subset']==sha(DIR/'attempts.json') and spec['code']==bind(SOURCES), 'Changed sample')
    return read(DIR/'attempts.json')


def inspect(first, last):
    for i,row in enumerate(attempts()[first-1:last],first):
        print(i,row['case'],row['statement'])
        print(row['gap'])
        for j,s in enumerate(row['passages'],1):
            print(j,s)


def validate(status, exposure, relation, reason, references):
    require(status in STATUS and type(exposure) is bool and relation in readback.MAP
            and len(reason.strip())>=8 and type(references) is list and len(references)<=2, 'Bad record')
    require((status in ('located','partial'))==bool(references), 'Missing sources or incorrect status')
    require((status=='located')==(relation in ('S','R')), 'Unsupported determination')
    if not references:
        require(relation=='I', 'No source means the evidence has not changed')
    unique = set()
    for source in references:
        require(type(source) is list and len(source)==5 and all(type(v) is str and v.strip()==v and v
                for v in source), 'Need type, source, link, period, and paraphrase')
        kind, journal, link, when, text = source
        p = urlsplit(link)
        require(kind in KIND and len(journal)<=140 and len(when)<=90 and
                not re.search(r'[\n\r<>|]',journal+when) and len(link)<1024 and p.scheme=='https'
                and p.hostname and not p.username and not p.password and
                not re.search(r'[\s<>"\x27]',link) and not re.search(r'snopes|factcheck|politifact|github\.com|'
                       r'localhost|127\.0\.0\.1|(?:token|auth|key|session)=',link,re.I), 'Invalid public URL')
        require(8<=len(text.split())<=92 and len(text)<=680 and text.isascii() and not cue(text)
                and '\n' not in text and not re.search(r'\b(?:rumou?r|claim\s+is|hoax|claim\s+was)\b',text,re.I),
                'Use a concise, unrated, English evidence note')
        require(link not in unique,'Repeated source')
        unique.add(link)


def save(number, sid, status, exposed, relation, reason, sources):
    queue = attempts()
    require(1<=number<=len(queue) and sid==queue[number-1]['case'], 'Check case number')
    validate(status,exposed,relation,reason,sources)
    return stamp(DIR/'records'/f'{number:02d}.json',dict(case=sid, status=status, exposed=exposed,
                 relation=relation, reason=reason, sources=sources, by='single_agent'),True)


def make(create=False):
    registration = register()
    queue = attempts()
    links = read(readback.FOLDER/'links.json')
    known = {r['id']:r['doc'] for r in key('claims_test')['rows'] if not r['extra']}
    data, rows, digests = {}, [], []
    files = sorted((DIR/'records').glob('*.json'))
    require(len(files)==len(queue), 'Every selected row needs a record, including null results')
    for i,(case,p) in enumerate(zip(queue,files),1):
        result = read(p)
        require(p.stem==f'{i:02d}' and case['case']==result['case'] and result['by']=='single_agent'
                and result['utc']>read(DIR/'selection.json')['utc'],'Incorrect attempt')
        validate(*(result[k] for k in ('status','exposed','relation','reason','sources')))
        more = [s[-1] for s in result['sources']]
        sid = links[case['case']]
        require(known[sid]==packet(case['statement'],case['passages'])['id'], 'Changed original')
        row = dict(id=sid, index=i, original=known[sid], added=len(more), status=result['status'],
                   exposed=result['exposed'], relation=readback.MAP[result['relation']])
        if more:
            require(not set(more).intersection(case['passages']), 'Repeated original citation')
            for tag,passages in [('extended',case['passages']+more),('only',more)]:
                item=packet(case['statement'],passages)
                require(item['id'] not in data and item['id']!=known[sid], 'Duplicate supplemental packet')
                row[tag]=item['id']
                data[item['id']]=item
        digests.append(sha(p))
        rows.append(row)
    require(data,'No new evidence to measure')
    batch = seal_inputs(NAME,[data[i] for i in sorted(data)],dict(rows=rows),create)
    print('screened', len(rows), 'added', len(data)//2, 'packets', len(data), Counter(x['status'] for x in rows))
    return stamp(PREP/'rescue.lock.json',dict(sources=bind(SOURCES), stages={NAME:batch},
                 registration=registration, notes=sha(readback.FOLDER/'lock.json'), choice=sha(CHOICE),
                 receipts=digests),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('job',choices=['select','seal'])
    cli.add_argument('--create',action='store_true')
    options=cli.parse_args()
    print((register if options.job=='select' else make)(options.create))
