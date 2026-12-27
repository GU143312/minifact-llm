"""Build two self-contained offline views. Local raw materials always stay within RUN."""
import argparse
import json
from pathlib import Path
from .core import ROOT,OUT,RUN,read,require,keyed,labels
from .export import write_blob,serial
from .pools import get
from .readthrough import lock
from .witness import ratings,ROOT as WDIR

TEMPLATE=ROOT/'grounding_study/dashboard.html'
NEWS=('article','search')
MODELS=('D','C','A','N','X')


def block(v):
    return {k:v[k] for k in ('n','s','r','correct','strict','missed','fp','abstain','invalid')}


def totals(m):
    return {k:block(v) for k,v in m.items() if k in MODELS}


def panel(report):
    return dict(scores={k:totals(v) for k,v in report['summary'].items()},
        passed=report['passed_numerical'],checks=report['acceptance'],
        need=report['shortfalls']['X'],changes=report['changed'],
        selector={m:dict(changed=v['changed_output'],net=v['net']['correct'])
                  for m,v in report['selection'].items()})


def evidence(stats):
    view={}
    for k,v in stats['views'].items():
        m={}
        for model,q in v['m'].items():
            m[model]=dict(s=q['against_source']['correct'],
                      a=q['decision']['correct'] if q['decision'] else 0,
                      u=q['retention']['correct'] if q['retention'] else 0)
        view[k]=dict(n=v['n'],usable=v['decisive'],counts=v['agent']['counts'],
                     align=v['agreement'],m=m)
    return view


def stops_on_removal(audit,idx):
    """How many of both correct answers become unknown after the decisive text is removed?"""
    stops=[0,0,0]
    for entry in audit:
        p=entry.get('tests',{})
        if 'probe' not in p:
            continue
        pair=[p['probe'],p['opposite']]
        if all(item['label']==item['votes']['full'][idx] for item in pair):
            stops[sum(item['votes']['partial'][idx]=='U' for item in pair)]+=1
    return stops


def assemble():
    full=read(OUT/'metrics.json')
    readings=read(OUT/'readings.json')['rows']
    data={}
    for name in NEWS:
        r=full[name]
        w=full['readings']['expanded'][name]
        codes={v['id']:v for v in readings if v['group']==name}
        cases=[]
        for row in read(OUT/(name+'.json'))['rows']:
            case=dict(i=row['id'],y=row['truth'],risk=row['panel']=='risk',
                     swap=row['changed'],number=row['number'],media=row['media'],
                     lex=row['votes']['lex'][:5],focus=row['votes']['focus'][:5])
            if case['i'] in codes:
                note=codes[case['i']]
                case.update(pool=note['pool'],readings={k:v['whole'] for k,v in note['views'].items()},
                            manual=note['views']['pair']['votes'])
            cases.append(case)
        d={k:panel(v) for k,v in r['report'].items()}
        data[name]=dict(panels=d,accepted=r['passed_numerical'],read=evidence(w),
             ceiling=r['ceilings']['joint']['min_corrections'],pool=w['pool'],cases=cases,
             budget=full['readings']['budget'][name],overlap={k:w['compare'][k]['anchor']
              for k in ('lex','focus')},stable=w['stable_pair'])
    updated=read(OUT/'feedback.json')
    follow=read(OUT/'supplement.json')
    matched={}
    mechanics={}
    for m in MODELS:
        r=full['matched']['summary'][m]
        matched[m]=dict(scores={k:block(v) for k,v in r['overall'].items()},
                   paired=r['effect']['more:plus'],lost=r['lost'],
                   position=r['position'],masked=(full['matched']['masked'][m]['review']['correct']
                            if m in full['matched']['masked'] else None))
        conflict=full['cross_test'][m]
        numbers=full['numeric'][m]
        speech=full['speech'][m]
        probes=full['supplement']['repair'][m]
        stops=stops_on_removal(follow['audit'],follow['methods'].index(m))
        require(sum(stops)==probes['all']['full']['pairs']['both'],'Incomplete removal comparison')
        mechanics[m]=dict(stops=stops,groups={k:dict(n=v['groups'],correct=v['perfect'],
                 evidence=v['evidence_changed']['both'],claim=v['claim_changed']['both'])
                 for k,v in conflict.items()},numbers={k:dict(
                    single=v['single']['together']['both'],unclear=v['wrong_scope']['correct'],
                    first=v['first']['together']['both'],last=v['last']['together']['both'])
                 for k,v in numbers.items()},hearing=[speech[k]['both'] for k in ('chronological','reversed')],
             repairs=[probes['all'][k]['pairs']['both'] for k in ('partial','full','key_first','with_old')],
             missing=probes['all']['partial']['insufficient']['correct'],
             human=full['supplement']['legacy'][m]['tier1']['correct'],
             updated=updated['results']['after'][m]['correct'],
             strict=updated['results']['filtered'][m]['correct'],
             withheld=updated['results']['after'][m]['confusion']['UU'])
    atomic=read(OUT/'atomic.json')
    limits=read(OUT/'limits.json')['revision']
    bound=dict(perfect=mechanics['X']['groups']['conflict']['correct'],
               local=limits['local'],shared=limits['shared'])
    formats=read(OUT/'formats.json')['summary']
    quantity={k:{m:t[m]['scores'] for m in MODELS} for k,t in formats.items()}
    return dict(data=data,bound=bound,quantity=quantity,methods=list(MODELS),matched=matched,mechanics=mechanics,
                atomic=dict(rows=atomic['rows'],units=atomic['units']),
                review=evidence(full['readings']['blind']['matched']))


def atom_details():
    from essential_study.core import labels as previous
    from .atom_input import AT, locked, PRIOR
    from .core import OLD, documents, sha
    ballots=read(OUT/'atomic.json')['rows']
    material=keyed(documents('atomic'))
    ratings,_=locked(False)
    notes=[v for path in sorted((AT/'ratings').glob('*.json')) for v in read(path)]
    sources=dict(zip(read(AT/'link.json'),notes,strict=True))
    seen={}
    info=[]
    src=OLD/'generated/legacy60/extract/output.json'
    require(sha(src)==PRIOR[src.relative_to(OLD).as_posix()],'Changed extraction')
    tags=keyed(read(src))
    old={r['cases']['main']:r['id'] for r in previous('bridge60')}
    for r,op in zip(labels('atomic'),ballots,strict=True):
        cases=r['cases']
        paper=material[cases['main']]
        extracts=tags[old[r['before']]]['facts']
        quoted=[]
        for key,pid in cases.items():
            name='main' if key=='main' else key.rstrip('0123456789')
            j=0 if key=='main' else int(key[len(name):])
            v=op[name][j]
            require(ratings[pid]==v['agent'],'Mismatched verdict')
            word=material[pid]['text']
            a=sources[pid]
            parts=[word[:a['start']],a['phrase'],word[a['end']:]]
            require(''.join(parts)==word,'Incorrect phrase in local view')
            entry=dict(parts=parts,note=a['note'],refs=a['refs'])
            require(seen.setdefault(v['i'],entry)==entry,'Repeat conflict')
            if name=='extracted':
                item=extracts[j]
                require(len(quoted)==j and word==item['proposition'] and
                        all(paper['text'][x:y]==item['quote'] for x,y in item['positions']),
                        'Quote context drift')
                quoted.append(dict(quote=item['quote'],positions=item['positions']))
        info.append(dict(evidence=paper['evidence'],context=paper['context'],quotes=quoted))
    require(len(seen)==172 and len(info)==60,'Incomplete proposition view')
    return dict(items=seen,original=info)


def local():
    replies,_=lock('J',False)
    notes,_=ratings(False)
    w=keyed(read(WDIR/'private.json'))
    j=keyed(read(RUN/'reading/J/index.json'),'item')
    raw={}
    for name in NEWS:
        ids=serial(name)
        src=keyed(get(name))
        for row in labels(name):
            k=row['id']
            d=src[k]
            item=dict(claim=d['text'],passages=d['passages'],lex=row['lex'],focus=row['focus'])
            if k in w:
                a=notes[w[k]['code']]
                item.update(a=a['a'],b=a['b'],span=a['span'],summary=a['note'],
                    reports={v:dict(note=replies[c]['note'],ref=replies[c]['ref'],
                                span=replies[c]['span']['quote']) for v,c in j[k]['cases'].items()})
            raw[ids[k]]=item
    require(len(raw)==1200 and sum('a' in x for x in raw.values())==200,'Incorrect local input')
    raw['facts']=atom_details()
    return raw


def render(data,private=None):
    text=json.dumps(dict(data,private=private),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    for char in ('<','>','&','\u2028','\u2029'):
        text=text.replace(char,'\\u%04x'%ord(char))
    tmpl=Path(TEMPLATE).read_text(encoding='utf8')
    require(tmpl.count('__EMBEDDED__')==1,'Unexpected template')
    return tmpl.replace('__EMBEDDED__',text).encode('utf8')


def output(create):
    data=assemble()
    for path,inputs in [(OUT/'comparison.html',None),(RUN/'inspection.html',local())]:
        if inputs:
            require(RUN.resolve()==path.resolve().parent and
                    RUN.resolve()!=OUT.resolve(),'Wrong local target')
        html=render(data,inputs)
        write_blob(path,html,create)
        print(path.name,len(html),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('task',choices=('write','verify'))
    output(parser.parse_args().task=='write')
