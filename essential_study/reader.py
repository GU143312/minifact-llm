"""Build an offline, local-only case explorer from verified ledgers."""
import argparse
import json
import os
from pathlib import Path
from collections import Counter
from .core import RUN, CODE, QUESTION, inputs, labels, unique, opaque, require, sha, read
from .inference import load_results
from .intake import EXPECTED, CONFIRMED
from . import ledger, semantic, focus, scoring, gather


def quote_facts(source):
    def fact(v):
        return dict(p=v['proposition'],q=v.get('quote',''),a=v.get('positions',[]))
    return {e['id']:[fact(v) for v in e['facts']] for e in load_results(source,'extract')}


def strip(evidence):
    return [[e['question'] if e['question']!=QUESTION else '',e['answer']] for e in evidence]


def packet(d,r,parts,code,z):
    item=parts[opaque(d['text'])]
    require(all(r['main'][k]==v for k,v in z['votes'].items()), 'Mismatched score fields')
    return dict(code=code,text=d['text'],context=[x for x in d['context'].values() if x],
                ev=strip(d['evidence']),facts=item,source=r['truth'],main=r['main'],
                q={a:r['q'][a] for a in ('clean','valid','valid2')},
                links=z['links'],links2=z['relaxed_links'])


def dev_cases(data,final):
    rows=unique(data)
    if final:
        from . import conditions
        examples=conditions.cases()
    raw=unique(inputs('dev'))
    scores=ledger.sealed('dev')
    original=Path(os.environ['KEYFACT_SILVER'])
    def load(n):
        file=next(original.glob(f'{n:02d}_*.json'))
        require(sha(file)==EXPECTED[n-1],'Changed private materials')
        return unique(read(file))
    chinese,drafts=load(1),load(4)
    notes=read(RUN/'followup_notes.json')
    masks=unique(read(RUN/'audit/mask.json'))
    changes=unique(labels('masked'))
    masked=unique(inputs('masked'))
    parts=quote_facts('dev')
    items=[]
    for r in labels('dev'):
        k=r['cases']['main']
        key=r['id']
        v=rows[key]
        d=packet(raw[k],v,parts,key,scores[k])
        zh=chinese[key]['presented_zh']
        d.update(zh=zh['text'], zhev=strip(zh['evidence']), group=r['source'],
                 human=v['human'],prior=v['agent'],level=v['level'],flag=v['pending'],
                 focus=v['focus'],span=r['focus'],task=drafts[key]['verification_task_zh'])
        if key in notes:
            d.update(notes=notes[key], matched=v['matched'], unrelated=v['unrelated'])
            if final:
                d['reasoningAid']=examples[key]
        if key in masks:
            a=changes[key]
            d.update(mask=strip(masked[a['cases']['gap']]['evidence']),why=masks[key]['why'],
                     basis=a['basis'],removed=a['removed'])
            if final:
                d['gap']=v['gap']
        if final:
            d['format']=v['format']
            d['best']=v['q']['maxima']
        items.append(d)
    require(len(items)==120,'Missing dev items')
    return items


def bridge_cases(data,final):
    path=Path(os.environ['KEYFACT_REVIEW'])
    require(sha(path)==CONFIRMED,'Review substitution drift')
    refs=unique(read(path)['items'])
    index=unique(data)
    aligned=unique(read(RUN/'legacy_semantics.json'))
    items=[]
    if final:
        from .isolation import scores
        repeats={a:scores(b) for a,b in [('main','bridge60'),('review','reviewed60')]}
    for name in (('bridge60','bridge140') if final else ('bridge60',)):
        main=unique(inputs(name))
        scores=ledger.sealed(name)
        parts=quote_facts('legacy60' if name=='bridge60' else name)
        for v in labels(name):
            rid=v['reference_id']
            k=v['cases']['main']
            r=index[v['id']]
            d=packet(main[k],r,parts,rid,scores[k])
            if name=='bridge60':
                d.update(group='已确认清单',review=r['review'],
                         validated=[dict(text=b['proposition'],details=[w['text'] for w in b['qualifiers']])
                                    for b in refs[rid]['facts']],
                         audit=aligned[v['id']]['matched'])
                if final:
                    d['repeat']={}
                    for arm,batch in repeats.items():
                        val=batch[v['id']]
                        require(all(r[arm][method]==z for method,z in val['batch'].items()),
                                'Wrong rerun in case page')
                        d['repeat'][arm]={k:val[k] for k in ('robust','single','single_robust')}
            else:
                d.update(group='历史补组')
            items.append(d)
    return sorted(items,key=lambda d:(not bool(d.get('review')),d['code']))


def external_cases(data,name):
    index=unique(data)
    main=unique(inputs(name))
    scores=ledger.sealed(name)
    parts=quote_facts(name)
    items=[]
    if name=='news':
        additions={r['i']:r for r in read(RUN/'audit/additions.json')}
        codes={r['id']:r['number'] for r in labels('enriched')}
        before={r['i']:r for r in read(RUN/'audit/notes.json')}
    if name!='twins':
        choices=unique(labels(name+'_retrieval'))
        alt={**main,**unique(inputs(name+'_retrieval'))}
    for i,v in enumerate(labels(name),1):
        k=v['cases']['main']
        r=index[v['id']]
        code={'news':'N','science':'S','twins':'P'}[name]+str(i).zfill(3)
        d=packet(main[k],r,parts,code,scores[k])
        if name in ('news','science'):
            d['best']=r['q']['maxima']
        if name=='news':
            d.update(group='新闻平衡' if v['panel']=='balanced' else '额外反例',
                     panel=v['panel'],site=v['site'],attrib=v['attributed'],num=v['number'])
            if v['id'] in codes:
                n=codes[v['id']]
                d.update(notes=additions[n],first=before[n],number=n,augmented=r['augmented'])
        elif name=='science':
            d.update(group='科学文摘',split=v['split'],
                     gold=[[b+1 for b in z] for z in v['rationales']])
            if 'cover' in r:
                d.update(cover=r['cover'],cited=r['cited'])
            d.update(variants={a:dict(positions=[pos+1 for pos in v['views'][a]],z=r[a])
                             for a in ('gap','sham','only') if a in v['cases']})
        elif name=='twins':
            d.update(group='单点改写',origin=v['origin'],axis=v['axis'],gap=r['gap'],
                     mask=strip(main[v['cases']['gap']]['evidence']))
        if name!='twins':
            a=choices[v['id']]
            d['retrieval']={}
            for arm,pid in a['mapping'].items():
                # Scientific passages are shown in abstract order, regardless of retrieval rank.
                order=a['positions'][arm]
                shown=sorted(order) if name=='science' else order
                if name=='science':
                    require([d['ev'][i] for i in shown]==strip(alt[pid]['evidence']),
                            'Wrong abstract material')
                d['retrieval'][arm]=dict(ev=strip(alt[pid]['evidence']),z=r[arm],
                                      positions=[j+1 for j in shown])
        items.append(d)
    return items


def enrich(panels,news):
    from . import coverage, supplement, noise_analysis, pool80, isolation
    isolation.attach(news)
    supplement.attach(news)
    coverage.attach(news)
    pool80.attach(news)
    expanded=unique(inputs('pool80'))
    plans=unique(labels('pool80'))
    checks=unique(read(RUN/'audit/pool80.review.json'))
    tasks=read(RUN/'audit/obligations.json')
    checked=read(RUN/'audit/obligation_review.json')
    background={x['i']:x for x in read(RUN/'audit/distractors.json')}
    more=unique(noise_analysis.assemble(news))
    data=unique(news)
    for entry in panels:
        k=opaque(entry['text'])
        r=data[k]
        entry.update(transfer=r['transfer'],repeat={'main':r['isolation']})
        if 'audit' not in r:
            continue
        i=entry['number']-1
        target,mark=tasks[i],checked[i]
        require(target['i']==mark['i']==i+1,'Unmatched question')
        entry.update(task=target['condition'],focus=dict(focus=r['obligation']['status'],
                extracted='、'.join(mark['items'])),span=dict(start_idx=target['start'],
                end_idx=target['end'],quote=target['quote']),new_transfer=r['new_transfer'],
                obligation=dict(**r['obligation'],why=mark['why']))
        plan=plans[k]
        entire=strip(expanded[plan['cases']['all']]['evidence']) if plan['cases'] else entry['ev']
        require(entire[:2]==entry['ev'] and len(entire)==r['pool']['passages'],'Wrong review packet')
        entry.update(pool=dict(**r['pool'],why=checks[k]['why'],extras=entire[2:],
                               positions=checks[k]['positions']))
        if 'targets' in r:
            entry.update(targets=r['targets'],new_targets=r['new_targets'])
        if k in more:
            x=more[k]
            entry.update(noise=dict(ref=background[i+1],background=x['background'],restored=x['restored']))


def completed_template(template):
    hook='if(x.notes)detail+=citations(x);'
    require(template.count(hook)==1 and template.count('function renderOne(){')==1,
            'Wrong private viewer template')
    program=(CODE/'diagnostics.js').read_text('utf8')
    block=" add('sciu',"
    require(template.count(block)==1, 'Expected abstract panel')
    template=template.replace(block,
        " add('direction','引中反证却判支持 · 7 条',T.science.filter(x=>x.direction),'source',"
        "'从全文回查中按 K 的错误选取。七题均引到一套完整的参考反证。只用于解释，不能用来排名。',"
        "[...rArms,'sham','only','gap']);\n"+block).replace(
        "k==='science'||k==='sciu'", "k==='science'||k==='sciu'||k==='direction'")
    # The earlier preview is immutable. Enable the extra controls only in the completed copy.
    patches=[
        ('人工改写练习','Agent 改写练习'),
        ('resetFilter();redraw();','resetFilter();selectArm();'),
        ("$('set').onchange=()=>{selectGroup();selectArm()}; $('method').onchange=redraw;",
         "$('set').onchange=selectGroup; $('method').onchange=selectArm;"),
        ("$('method').value=b.dataset.method;resetFilter();move('inspect')",
         "$('method').value=b.dataset.method;resetFilter();syncFilters();move('inspect')"),
        (" $('one').innerHTML=detail;", " detail+=repeatNotes(x); $('one').innerHTML=detail;"),
        ('<h3>数据边界</h3>', '<h3>怎样找到新增错误</h3><p>先选组别、方法和输入条件。'
         '逐题核对里的“比同输入 D”按当前材料对照 3B 基线。“换输入后”比较同一方法在原配材料和当前条件下的判断。'
         '两者都只用本组的参照。删除依据后不计算对错。切到 V、W 可看选项顺序和逐条重读。</p><h3>数据边界</h3>'),
    ]
    for before,after in patches:
        require(template.count(before)==1,'Wrong template hook '+before)
        template=template.replace(before,after)
    start=template.index('function selectArm(){')
    end=template.index("$('status').textContent",start)
    template=template[:start]+'function selectArm(){syncFilters();redraw()}\n'+template[end:]
    return template.replace('function renderOne(){',program+'\nfunction renderOne(){').replace(
        hook,"if(x.reasoningAid)detail+=partialCase(x);"+hook+'\n if(x.transfer)detail+=diagnostics(x);\n if(x.reading)detail+=abstractNotes(x.reading);\n if(x.direction)detail+=directionNotes(x);').replace(
        '黄色为草稿重点。','黄色标出一处检查重点。')


def render(data,final):
    report=dict(final=final,dev=dev_cases(data['dev'],final),
        bridge=bridge_cases(data['bridge'],final),legacy=semantic.study(read(RUN/'legacy_semantics.json'))['all'],
        focus=focus.summarize([r['focus'] for r in data['dev']]))
    if final:
        from . import abstract_audit
        reading=abstract_audit.review()
        for name in ('news','twins','science'):
            report[name]=external_cases(data[name],name)
        require(len(report['news'])==600 and len(report['science'])==260 and len(report['twins'])==82,
                'Missing external diagnostic cases')
    template=(CODE/'viewer.html').read_text('utf-8')
    if final:
        enrich(report['news'],data['news'])
        location=RUN/'audit/opposite.json'
        require(sha(location)=='694d848eeb052b735f7e68dcba71de669f24fe2e19372068f532066474d7139e',
                'Case notes changed')
        notes=read(location)
        hits={row['code'] for row in report['science'] if row['source']=='R' and
              row['cited']['K'] and row['main']['K']=='S'}
        require(hits==set(notes) and len(hits)==7,'Unexpected disagreement sample')
        for row in report['science']:
            if row['code'] in notes:
                row['direction']=notes[row['code']]
            key=opaque(row['text'])
            if key in reading:
                row['reading']=reading[key]
        template=completed_template(template)
    token='__SEALED_INPUT__'
    require(template.count(token)==1, 'Missing offline data slot')
    raw=json.dumps(report,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    # Never allow user or benchmark strings to close the embedding script tag.
    escaped=raw.replace('&','\\u0026').replace('<','\\u003c').replace('>','\\u003e')
    require(json.loads(escaped)==report, 'Data serialization drift')
    return template.replace(token,escaped)


def build(data,final):
    content=render(data,final).encode('utf8')
    path=RUN/('本轮核查.html' if final else '开发核查.html')
    if path.exists():
        require(path.read_bytes()==content,'Use another name for a changed viewer')
    else:
        with path.open('xb') as handle:
            handle.write(content)
    print(path,len(content),sha(path))
    return path


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('stage',choices=['preview','complete'])
    full=cli.parse_args().stage=='complete'
    g=gather.Suite(full)
    if full:
        g.run()
    else:
        g.dev()
        g.bridge(True)
    build(g.data,full)
