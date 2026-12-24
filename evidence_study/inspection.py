"""Compile an offline Chinese report. Never embed a real news claim or a review key."""
from argparse import ArgumentParser
import json

from direct_study.common import F,T,U,read,require,sha
from evidence_study.annual import exact_claim,readable,unpack
from evidence_study.base import HERE,PUBLIC,ROOT_CODE
from evidence_study.contrasts import KINDS,data,digest
from evidence_study.walkthrough import walkthroughs
from evidence_study.display import added
from evidence_study.workbench import payload as workbench

LABEL = {T:'T', F:'F', U:'U', None:'?'}
OPTIONS = ('D','D_math','C','C_math','calc','direct_calc')
NEWS = ('D','C','P','M','L','A','V','G','B')
PANELS = ('false_alarm','undecided','loss','control','false_accepted')
PAGE = PUBLIC/'inspection.html'


def steps(t):
    if 'computed' not in t:
        return None
    x = t['base_formula']
    if t['direction']==-1:
        x = '−('+x+')'
    if t['unit_factor']!='1':
        x = '('+x+') / ('+t['unit_factor']+')'
    return [x.replace('*','×').replace(' / ',' ÷ '),readable(t['computed'])]


def examples(rows):
    by = {digest('public',r['id'])[:18]:r for r in data('contrast')[0]}
    groups = {k:{} for k in KINDS}
    require(len(by)==len(rows)==360,'Unexpected number of examples')
    for r in rows:
        doc = by[r['case']]
        result = exact_claim(doc)
        q,t = result['query'],result['trace']
        code = LABEL[r['truth']]
        v = r['results']
        require(result['verdict']==v['calc']==r['truth'],'Fictional example not reproduced')
        inputs = {x['record'] for x in t['inputs']}
        records = [[x.entity,x.metric,x.scope,x.year,str(x.value),x.unit,int(i in inputs)]
                   for i,x in enumerate(unpack(doc),1)]
        where = groups[r['group']].setdefault(r['triplet'],dict(text=doc['text'],
                date=doc['context']['claim_date'],entity=q['entity'],metric=q['metric'],scope=q['scope'],
                target=t['target'],base=t['reference'],mode=t['mode'],op=t['operator'],sign=t['direction'],
                qty=readable(t['expected']),unit=t['unit'],tol=readable(t['tolerance']),cases={}))
        require(where['text']==doc['text'] and code not in where['cases'],'Mismatched claim')
        where['cases'][code] = dict(rows=records,why=result['reason'],math=steps(t),
                                    answers=[LABEL[v[m]] for m in OPTIONS])
    out = {}
    for k,group in groups.items():
        require(len(group)==10 and all(set(x['cases'])==set('TFU') for x in group.values()),
                'Missing member')
        out[k] = sorted(group.values(),key=lambda x:(x['entity']!='Reedmarsh',x['entity']))
    return out


def payload(preview=False):
    previous = read(PUBLIC/'diagnostic_counts.json')
    controls = read(PUBLIC/'contrast_metrics.json')['counts']
    news = read(PUBLIC/'news_metrics.json')['sections']
    result = dict(panels={k:{m:previous['arms'][k][m] for m in ('total','by_focus','numeric')}
                          for k in PANELS},
                  news={g:{k:news[g]['counts'][k] for k in NEWS} for g in ('main','extra')},
                  controls={k:controls[k] for k in OPTIONS},
                  walkthrough=walkthroughs(),workbench=workbench(),
                  examples=examples(read(PUBLIC/'contrast_cases.json')))
    for name in ('series','factorial','supplement'):
        path = PUBLIC/(name+'_metrics.json')
        if preview and not path.exists():
            continue
        block = read(path)
        if name=='series':
            info = block['independent']
            result[name] = {k:info[k] for k in ('n','n_tri','n_binary','excluded_conflicting','n_routed',
                                                 'n_computed','n_bin_computed','outcomes')}
        elif name=='factorial':
            result[name] = {k:block['independent'][k]['outcomes'] for k in ('D','C')}
        else:
            result[name] = {g:dict(n=block[g]['n'],available=block[g]['available'],
                                    scores={k:block[g]['models'][k]['counts'] for k in ('D','C')})
                            for g in ('main','extra')}
    opportunity = read(PUBLIC/'opportunity_metrics.json')
    result['opportunity'] = {k:opportunity[k] for k in ('assumptions','directions','total')}
    result.update(added(preview))
    return result


def compile_page(preview=False):
    obj = json.dumps(payload(preview),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    html = (ROOT_CODE/'inspector.html').read_text(encoding='utf8')
    for marker,value in [('__SKIN__',(ROOT_CODE/'inspector.css').read_text(encoding='utf8')),
                         ('__SCRIPT__',(ROOT_CODE/'inspector.js').read_text(encoding='utf8')),
                         ('__CALCULATOR__',(ROOT_CODE/'workbench.html').read_text(encoding='utf8')),
                         ('__MATH__',(ROOT_CODE/'workbench.js').read_text(encoding='utf8')),
                         ('__DATA__',obj)]:
        require(html.count(marker)==1,'Missing section')
        html = html.replace(marker,value.rstrip('\n'))
    return html.encode('utf8')


def build(mode):
    target = HERE/'checks/preview.html' if mode=='preview' else PAGE
    encoded = compile_page(mode=='preview')
    if mode=='preview':
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_bytes(encoded)
    elif mode=='build' and not target.exists():
        with target.open('xb') as out:
            out.write(encoded)
    require(target.read_bytes()==encoded,'Stale offline report')
    return sha(target)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['preview','build','verify'])
    print(build(p.parse_args().mode))
