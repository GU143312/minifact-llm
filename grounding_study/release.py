"""Inspect the local anonymized report, inventory included bytes and verify all relative links."""
import argparse
from datetime import datetime
from html.parser import HTMLParser
import json
import re
from urllib.parse import unquote
from .core import ROOT,OUT,require,read,sha
from .export import write_value
from .receipts import PANELS,SIGNALS,CRITICAL

PROGRAM=ROOT/'grounding_study'
TESTS=ROOT/'tests/test_grounding_study.py'
MANIFEST=OUT/'manifest.json'
SHARED=('accuracy_study/design.py','accuracy_study/statistics.py','alignment_study/roles.py',
    'direct_study/boundary.py','direct_study/common.py','direct_study/learner.py',
    'direct_study/metrics.py','direct_study/overlap.py','direct_study/predict.py','direct_study/readings.py',
    'essential_study/coverage.py','essential_study/intake.py','essential_study/core.py',
    'essential_study/history.py','essential_study/retrieval.py','essential_study/news.py',
    'essential_study/question.py','evidence_study/measure.py','grounded_validation/nli.py',
    'next_eval/common.py','retrieval_study/judge.py','transfer_study/contrast.py')
REPORTS=('REPORT.md','REPRODUCE.md','comparison.html','metrics.json','receipts.json',
         'answer_removal.json','feedback.json','article.json','search.json','scores.csv',
         'cross_test.json','numeric.json','speech.json','readings.json','supplement.json',
         'matched.json','selection.json','ordering.json','limits.json','atomic.json','ledger.json','TRACE.md','FEEDBACK.md','BUDGET.md','CEILINGS.md','EXPERIMENT.md',
         'INTERVENTION.md','FACTS.md','DIRECTION.md','REGRESSION.md','GUARD.md','NEWS.md','READINGS.md',
         'BACKING.md','BACKING_PLAN.md','REVIEW.md','EXECUTION.md','TRANSFER.md','SHIFTS.md','DISTANCE.md','FORMATS.md','FORMAT_RESULTS.md','formats.json','TRADEOFF.md')


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts=[]
        self.data=False
        self.payload=[]
        self.csp=None

    def handle_starttag(self,tag,attrs):
        x=dict(attrs)
        if tag=='script':
            require('src' not in x,'External code is not allowed in the release view')
            self.scripts.append(x.get('id'))
            self.data=x.get('id')=='payload'
        if tag=='meta' and x.get('http-equiv')=='Content-Security-Policy':
            self.csp=x['content']
        require(tag not in ('iframe','embed','object','form','base'),'Unexpected external target')

    def handle_endtag(self,tag):
        if tag=='script':
            self.data=False

    def handle_data(self,data):
        if self.data:
            self.payload.append(data)


def page_check(body):
    doc=Page()
    doc.feed(body)
    doc.close()
    require(doc.scripts==['payload',None] and doc.csp and "connect-src 'none'" in doc.csp,
            'Unexpected scripts or CSP')
    payload=json.loads(''.join(doc.payload))
    require(payload['private'] is None and '__EMBEDDED__' not in body,
            'Original documents must remain local')
    for k in ('article','search'):
        examples=payload['data'][k]['cases']
        require(len(examples)==600 and sum('manual' in v for v in examples)==100,'Broken display data')
        require(all(set(q)<={'i','y','risk','swap','number','media','lex','focus','pool','readings','manual'}
                    for q in examples),'Unexpected case fields')
    if 'atomic' in payload:
        rows=payload['atomic']['rows']
        require(len(rows)==60 and set(payload['atomic'])=={'rows','units'},'Atomic block changed')
        for r in rows:
            require(set(r)=={'truth','intact','main','extracted','reviewed'}
                    and all(set(v)=={'i','agent','labels'} for k in ('main','extracted','reviewed')
                    for v in r[k]),'No free text permitted in anonymous proposition view')
    return payload


def links(file,text):
    count=0
    for address in re.findall(r'\[[^\]\n]*\]\(([^)\s]+)\)',text):
        if address.startswith('https://'):
            continue
        path,_,anchor=address.partition('#')
        if path:
            dest=(file.parent/unquote(path)).resolve()
            # The manifest is the final output and therefore cannot exist on first seal.
            require(dest.is_relative_to(ROOT.resolve()) and (dest.is_file() or dest==MANIFEST.resolve()),
                    'Broken link in '+file.name+' '+address)
        if anchor:
            body=dest.read_text(encoding='utf8') if path else text
            require(any(line.strip('# ').casefold()==unquote(anchor).casefold()
                        for line in body.splitlines() if line.startswith('#')),
                    'Missing internal heading '+address)
        count+=1
    return count


def no_local_data(body):
    pattern=r'(?i)(?:[a-z]:[\\/]users[\\/]|[a-z]:[\\/]minifact-llm-runtime|xwechat_files|wxid_|access_token=|api_key=|Bearer [A-Za-z0-9._-]{10,}|docs\.google\.com/document/d/|reviewer_[ab]\.json)'
    require(not re.search(pattern,body),'Local path, shared document or private metadata found')


def timeline(data):
    panels=data['measurements']
    events=data['events']
    require(set(panels)==set(PANELS) and
            data['total']['model_inputs']==sum(x['n'] for x in panels.values()),'Measurement count drift')
    def date(key):
        return datetime.fromisoformat(events[key]['utc'])
    for m,panel in panels.items():
        require(tuple(panel['signals'])==SIGNALS and panel['n']>0 and
                all(v['seconds']>0 for v in panel['signals'].values()),'Missing reading')
        if m in CRITICAL:
            require(date('method/selected')<datetime.fromisoformat(panel['signals']['baseline']['first'])
                  <=date('predictions/'+m+'.lock')<=date('comparisons/'+m+'.lock'),
                  'Primary comparison priority')
    for m in ('article','search'):
        require(date('reading/J/ratings.lock')<date('witness/answers.lock')
                <date('review20/packet.lock')<date('witness/backing.lock')
                <date('predictions/'+m+'.lock'),'Reading comparison priority')
    require(date('feedback/inputs.lock')<date('comparisons/legacy.lock')<
            date('feedback/results.lock'),'Revised development priority')


def inventory():
    paths=[p for p in PROGRAM.glob('*') if p.is_file() and p.suffix in ('.py','.html')]
    report=[p for p in OUT.glob('*') if p.is_file() and p!=MANIFEST]
    require(set(REPORTS)<={p.name for p in report},'Incomplete report package')
    require(all(p.suffix in ('.json','.csv','.md','.html') for p in report),'Unexpected report attachment')
    checks=0
    for p in paths+[TESTS]+report:
        require(not p.is_symlink() and p.resolve().is_relative_to(ROOT.resolve()),'Linked artifact')
        body=p.read_text(encoding='utf-8-sig')
        require(body.endswith('\n') and all(line.rstrip()==line for line in body.splitlines()),
                'Trailing whitespace, or missing final newline in '+p.name)
        if p in report:
            no_local_data(body)
            if p.suffix=='.md':
                checks+=links(p,body)
                require('<!--' not in body and 'TBD' not in body and '__PLACEHOLDER' not in body,
                        'Incomplete report prose')
            if p.suffix=='.json':
                json.loads(body)
    timeline(read(OUT/'receipts.json'))
    page=page_check((OUT/'comparison.html').read_text('utf8'))
    atomic=read(OUT/'atomic.json')
    require(page['atomic']=={k:atomic[k] for k in ('rows','units')},'Atomic view changed')
    from .crosscheck import removal_histogram
    supp=read(OUT/'supplement.json')
    for method in ('D','C','A','N','X'):
        require(page['mechanics'][method]['stops']==removal_histogram(supp,method),
                'Displayed removal counts differ')
    fmt=read(OUT/'formats.json')['summary']
    rank=read(OUT/'limits.json')['revision']
    expect=read(OUT/'ordering.json')['summary']['revision']['breakdown']['perfect']
    require(page['bound']==dict(perfect=expect,shared=rank['shared'],local=rank['local'])
            and page['quantity']=={k:{m:v[m]['scores'] for m in ('D','C','A','N','X')}
                                    for k,v in fmt.items()},'Control summary mismatch')
    manifest={p.relative_to(ROOT).as_posix():sha(p) for p in
              sorted(paths+[TESTS]+report+[ROOT/k for k in SHARED])}
    print(len(paths),'source files',len(report),'artifacts',checks,'relative links',flush=True)
    return manifest


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('preflight','seal','verify'))
    mode=cli.parse_args().action
    obj=inventory()
    if mode!='preflight':
        write_value(MANIFEST,obj,mode=='seal')
        print('Manifest',len(obj),sha(MANIFEST))
