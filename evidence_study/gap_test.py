"""Replay source-level follow-up prompts. Do not expose lexical context or spans in the public log."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,T,F,require,read,sha
from evidence_study import gaps,supplement,paired_reading
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.numeric_data import rank

PAPER = 'docs/EVIDENCE_REQUESTS.md'
DESIGN = 'dc0fa5cf0093cee0b1173d1993e95bc5a9f7e6636e16377d4e7ed58694bc3ad2'
FILES = [PAPER,'evidence_study/gaps.py','evidence_study/quantities.py','evidence_study/gap_test.py',
         'evidence_study/alignment.py','evidence_study/supplement.py','evidence_study/numeric_data.py']
CASES = PUBLIC/'request_cases.json'
METRICS = PUBLIC/'request_metrics.json'
DIR = RUN/'requests'


def details(doc):
    row=gaps.inspect(doc)
    return row,dict(measurements=len(row['mentions']),anchors=len(row['claim_calendar']),
                    codes=[x['code'] for x in row['follow_up']],flags=row['flags'],located=row['all_located'])


def generate():
    current={x['id']:x for x in read(RUN/'news/inputs.json')}
    extra={x['id']:x for x in read(supplement.DIR/'inputs.json')}
    all_main={r['case'] for r in read(supplement.ORIGINAL) if r['panel']=='main'}
    raw=[]
    out=[]
    for sid,r in sorted(read(supplement.DIR/'mapping.json').items()):
        key=rank('anon',sid)[:18]
        if key not in all_main:
            continue
        a,b=details(current[sid])
        ref=r['arms']['full']
        if ref:
            doc=extra[ref]
            require(doc['text']==current[sid]['text'] and
                    doc['evidence'][:-r['n']]==current[sid]['evidence'],'Documents changed')
            c,d=details(doc)
        else:
            c,d=None,b
        raw.append(dict(case=key,raw=a,extra=c))
        out.append(dict(case=key,raw=b,full=d,updated=c is not None))
    require(len(raw)==400,'Coverage drift')
    return raw,out


def summarize(cases,news,readings):
    full={r['case']:r for r in news if r['panel']=='main'}
    book={r['case']:r for r in readings}
    require(len(cases)==len({x['case'] for x in cases})==len(full)==len(book)==400
            and full.keys()==book.keys() and {x['case'] for x in cases}==set(full),'Input coverage mismatch')
    records=[]
    for x in cases:
        v=full[x['case']]
        d=book[x['case']]
        require(set(x)=={'case','raw','full','updated'} and x['updated']==bool(d['after'])
                and (x['updated'] or x['raw']==x['full']),'Update mismatch')
        for r in (x['raw'],x['full']):
            require(set(r)=={'measurements','anchors','codes','flags','located'}
                    and set(r['flags'])==set(gaps.TOPICS) and all(type(v) is bool for v in r['flags'].values())
                    and r['codes'] and set(r['codes'])<=set(gaps.MESSAGES)
                    and r['located']==(r['codes']==['candidate'] and r['measurements']>0),
                    'Unsafe or incomplete fields')
        records.append(dict(**x,alert=v['truth']==T and v['results']['C']==F,full_match='full_match' in v['flags'],
                            point=d['point'],before=d['before'],after=d['after'] or d['before']))

    def count(rows,arm):
        def relevant(group):
            mark='before' if arm=='raw' else 'after'
            return dict(n=len(group),**{k:sum(v[mark]==k for v in group) for k in 'SRIA'})
        def prompts(k):
            yes=[v for v in rows if v[arm]['flags'][k]]
            return dict(n=len(yes),same_point=sum(v['point']==k for v in yes),
                        primary_total=sum(v['point']==k for v in rows),
                        other_primary=sum(v['point']!=k for v in yes))
        prior=[x for x in rows if x['full_match']]
        all_found=[x for x in rows if x[arm]['located']]
        return dict(n=len(rows),has_quantity=sum(bool(x[arm]['measurements']) for x in rows),
                    has_date=sum(bool(x[arm]['anchors']) for x in rows),
                    multi_flag=sum(sum(x[arm]['flags'].values())>=2 for x in rows),
                    any_flag=sum(any(x[arm]['flags'].values()) for x in rows),
                    flags={k:prompts(k) for k in gaps.TOPICS},
                    codes=dict(Counter(v for x in rows for v in x[arm]['codes'])),
                    located=relevant(all_found),baseline=relevant(prior) if arm=='raw' else None,
                    shared=sum(v['full_match'] for v in all_found))
    def panel(rows):
        return dict(**{k:count(rows,k) for k in ('raw','full')},
                    gained=sum(not r['raw']['located'] and r['full']['located'] for r in rows),
                    lost=sum(r['raw']['located'] and not r['full']['located'] for r in rows))
    return dict(role='posthoc_prompts_only',all=panel(records),rejected=panel([r for r in records if r['alert']]))


def ready(create=False):
    require(sha(ROOT/PAPER)==DESIGN,'Prompt diagnostic drift')
    for name in ('news','supplement'):
        path=RUN/name
        require(sha(path/'inputs.json')==read(path/'input.lock.json')['inputs'],'Inputs changed')
    require(sha(supplement.DIR/'mapping.json')==read(supplement.DIR/'input.lock.json')['spec']['mapping'],
            'Changed variant alignment')
    raw,items=generate()
    return stamp(DIR/'fields.lock.json',dict(code=bind(FILES),input=sha(supplement.DIR/'input.lock.json'),
                fields=same(DIR/'checklist.private.json',raw,create),public=same(CASES,items,create)),create)


def replay_public(create=False):
    out=summarize(read(CASES),read(supplement.ORIGINAL),read(paired_reading.ROWS))
    return same(METRICS,out,create)


def release(create=False):
    return stamp(DIR/'score.lock.json',dict(registered=ready(),reading=sha(paired_reading.ROWS),
                 scores=replay_public(create)),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['ready','release','verify','public'])
    mode=cli.parse_args().mode
    if mode=='public':
        print(replay_public())
    else:
        print(ready(True) if mode=='ready' else release(mode=='release'))
