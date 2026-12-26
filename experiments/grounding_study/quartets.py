"""Cross identical claims and identical references in original four-corner author records."""
from collections import Counter,defaultdict
import argparse
import json

from direct_study.external import clean,cue,statement_reason
from direct_study.overlap import words
from transfer_study.contrast import difference
from .history import block, old_pages
from .core import DATA,OUT,Panel,uid,order,bind,sha,require

FILES={'dev':(DATA/'evidence_20261214/vitaminc/dev.jsonl',
              '544934677f5d133873e6d38f4557f8966f4efa5d3d70874ffe6913f2091b86b5'),
       'test':(DATA/'vitaminc_20261214/test.jsonl',
               '7ad1808dbc30c62e0a1427a53022d0dfaff668a1fde3c4b612a2d266edd753ad')}
MAP={'SUPPORTS':'S','REFUTES':'R','NOT ENOUGH INFO':'U'}
KINDS=('missing','quantified','other')
TARGET={'dev':dict(missing=36,quantified=36,other=36),
        'test':dict(missing=64,quantified=40,other=96)}
IMPORTS=['transfer_study/contrast.py','direct_study/external.py','direct_study/overlap.py',
         'essential_study/history.py','essential_study/core.py',
         'evidence_study/revision_data.py','evidence_study/caution_data.py']


def interpret(rows):
    if len(rows)!=4:
        return
    page=clean(rows[0]['page'])
    rev=rows[0]['wiki_revision_id']
    if not page or cue(page) or any(clean(v['page'])!=page or v['wiki_revision_id']!=rev for v in rows):
        return
    c=sorted({clean(x['claim']) for x in rows},key=lambda x:order('row',x))
    es=sorted({clean(x['evidence']) for x in rows},key=lambda x:order('column',x))
    if len(c)!=2 or len(es)!=2 or any('\ufffd' in x for x in [*c,*es,page]):
        return
    if any(statement_reason(s) for s in c) or any(cue(s) or not 5<=len(s.split())<=110 for s in es):
        return
    g={(c.index(clean(d['claim'])),es.index(clean(d['evidence']))):MAP[d['label']] for d in rows}
    outcomes=set(g.values())
    if len(g)!=4 or outcomes not in ({'S','U'},{'S','R'}):
        return
    if any({g[i,j] for j in (0,1)}!=outcomes or {g[j,i] for j in (0,1)}!=outcomes for i in (0,1)):
        return
    delta=difference(*es)
    if not delta or 2*delta['common']<delta['largest'] or delta['change']>(12 if 'U' in outcomes else 5):
        return
    has_figures=all(any(char.isdigit() for char in s) for s in c)
    kind='missing' if 'U' in outcomes else 'quantified' if has_figures else 'other'
    return dict(title=page,revision=rev,group=uid('four',page,rev),claims=c,evidence=es,
                answer=[[g[i,j] for j in (0,1)] for i in (0,1)],kind=kind,change=delta)


def pool(split):
    source,expected=FILES[split]
    require(sha(source)==expected,'Input bytes differ')
    table=defaultdict(list)
    ids=set()
    with source.open(encoding='utf8') as f:
        for line in f:
            r=json.loads(line)
            require(r['unique_id'] not in ids and r['label'] in MAP,'Duplicate or unknown label')
            ids.add(r['unique_id'])
            if r['revision_type']=='real':
                table[(r['page'],r['wiki_revision_id'])].append(r)
    return [v for rows in table.values() if (v:=interpret(rows))]


def choose(ix,pages,revisions,split,cap):
    pool0=pool(split)
    selected=[]
    counts=Counter()
    for kind in KINDS:
        candidates=sorted([v for v in pool0 if v['kind']==kind],key=lambda v:order('select',v['group']))
        counts[kind+'_available']=len(candidates)
        for v in candidates:
            page=tuple(words(v['title']))
            if page in pages or v['revision'] in revisions:
                counts['known_page']+=1
                continue
            reason=next((reason for c in v['claims'] if (reason:=ix.reason(c,snippets=v['evidence']))),None)
            if reason:
                counts[reason]+=1
                continue
            selected.append(v)
            counts[kind]+=1
            pages.add(page)
            revisions.add(v['revision'])
            for text in v['claims']:
                ix.add(text,snippets=v['evidence'])
            if counts[kind]==cap[kind]:
                break
    return selected,dict(counts)


def prepare(create=False):
    ix,digest=block()
    pages,revs,old=old_pages()
    tags=bind(IMPORTS)
    for split in ('test','dev'):
        rows,info=choose(ix,pages,revs,split,TARGET[split])
        print(split,info,flush=True)
        if create is None:
            continue
        require(len(rows)==sum(TARGET[split].values()),'Insufficient eligible quartets')
        p=Panel('cross_'+split)
        for v in rows:
            passages=[v['title']+' — '+s for s in v['evidence']]
            for i,text in enumerate(v['claims']):
                p.add(text,{'a':[passages[0]],'b':[passages[1]]},
                      id=uid('corner',v['group'],i),group=v['group'],kind=v['kind'],i=i,
                      change=v['change'],truth=dict(zip(('a','b'),v['answer'][i])),
                      title=v['title'],revision=v['revision'])
        deps=dict(history=digest,sources=tags,previous=old,files={n:h for n,(_,h) in FILES.items()},
                  design=sha(OUT/'CROSS_DESIGN.md'))
        print(p.commit(['history','quartets'],deps,info,create),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['capacity','freeze','verify'])
    prepare({'freeze':True,'capacity':None,'verify':False}[cli.parse_args().action])
