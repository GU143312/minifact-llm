"""Produce a text-free local release. Raw articles and assessor records never leave RUN."""
import argparse
import json
import re
from .core import RUN,OUT,require,labels,sha,read,keyed
from .candidate import READERS,TRIALS
from .news_eval import DATASETS
from .readthrough import MODELS

FULL=READERS+TRIALS
CHECKS=('cross_dev','cross_test','numeric','speech')
OUTPUTS=(*DATASETS,*CHECKS,'matched','readings','supplement')
SCHEME='grounding.v1'
FIRST=('two','more','plus','review','sham','bare')
REST=('first','foreign_first','foreign_last','one','second')
CODE={'article':'A','search':'B','matched':'H','cross_dev':'D',
      'cross_test':'T','numeric':'N','speech':'V'}


def verified(path,key='payload'):
    file=path.with_suffix('.lock.json')
    lock=read(file)
    require(lock[key]==sha(path),'Result changed '+path.name)
    return read(path)


def result(name):
    return verified(RUN/'comparisons'/(name+'.json'))


def codebook(values,prefix):
    seq=list(dict.fromkeys(values))
    return {k:f'{prefix}{n:03d}' for n,k in enumerate(seq,1)}


def serial(name):
    return codebook([r['id'] for r in labels(name)],CODE[name])


def pack(votes,methods):
    require(set(votes)==set(methods),'Missing or extra method')
    s=''.join(votes[m] for m in methods)
    require(len(s)==len(methods) and set(s)<=set('SRUX'),'Bad ballot')
    return s


def compact(votes):
    return {k:pack(v,FULL if 'X' in v else READERS) for k,v in votes.items()}


def news(name):
    from .ceilings import prepare,POLICIES
    data=result(name)['rows']
    numbers=serial(name)
    groups=codebook([x['group'] for x in data],'G')
    sites=codebook([x['cluster'] for x in data],'C')
    raw,used,_=prepare(name)
    score={v:i for i,v in enumerate(sorted({r['score'] for r in raw}))}
    if name=='search':
        source=RUN/'lineage/search.json'
        lock=read(RUN/'lineage/search.analysis.lock.json')
        require(sha(source)==lock['source'],'Original labels changed')
        lookup=keyed(read(source))
        sectors=codebook([x['domain'] for x in data],'F')
    rows=[]
    keep=('panel','truth','number','media','reported','changed','first_changed','replaced',
          'donor','linked')
    for r,t in zip(data,raw,strict=True):
        require(t['score']==r['z']['focus'] and t['truth']==r['truth'] and
                t['panel']==r['panel'],'Wrong direction score')
        x=dict(id=numbers[r['id']],group=groups[r['group']],cluster=sites[r['cluster']],
               **{k:r[k] for k in keep})
        if name=='article':
            x.update(split=r['split'],echo=r['echo'],lex_echo=r['lex_echo'])
        else:
            x.update(domain=sectors[r['domain']],family=lookup[r['id']]['category'])
        x.update(votes=compact(r['votes']),rank=score[t['score']],keep=t['keep'])
        rows.append(x)
    require(len(keyed(rows))==600,'Incomplete exam')
    return dict(chosen=used,policies=list(POLICIES),rows=rows)


def control(name):
    data=result(name)['rows']
    numbers=serial(name)
    groups=codebook([v['group'] for v in data],'E')
    rows=[]
    for row in data:
        meta={k:row[k] for k in ('kind','truth','i','axis','edge','above','word') if k in row}
        rows.append(dict(id=numbers[row['id']],group=groups[row['group']],**meta,
                         votes=compact(row['votes'])))
    return dict(rows=rows)


def matched():
    data=result('masked')
    index=labels('matched')
    numbers=serial('matched')
    groups=codebook([x['group'] for x in index],'G')
    rows=[]
    for r in index:
        sid=r['id']
        ballot=data['rows'][sid]
        require(set(ballot['votes'])==set(ballot['hidden'])==set(FIRST+REST),'Incomplete intervention')
        rows.append(dict(id=numbers[sid],group=groups[r['group']],foil=numbers[r['foil']],
                  truth=r['truth'],numeric=r['numeric'],reported=r['reported'],
                  votes=compact(ballot['votes']),hidden=compact(ballot['hidden'])))
    return dict(rows=rows)


def readings():
    panels=['matched',*DATASETS]
    maps={k:serial(k) for k in panels}
    m=verified(RUN/'reading/M/comparison.json','records')
    j=verified(RUN/'reading/J/comparison.json','records')
    w=verified(RUN/'witness/comparison.json','records')
    original=keyed(j['rows'])
    rows=[]
    for record in [*m['rows'],*w['rows']]:
        sid=record['id']
        group=record['group']
        v={}
        for k,u in record['views'].items():
            if group!='matched' and k in ('lex','focus'):
                require(u==original[sid]['views'][k],'First readings changed')
            v[k]=dict(whole=u['whole'],content=u['content'],reason=u['reason'],
                      votes=pack(u['votes'],MODELS))
        sample=dict(id=maps[group][sid],group=group,panel=record['panel'],
                    truth=record['truth'],views=v)
        if group!='matched':
            sample.update(pool=record['pool'],cover=record['cover'])
        rows.append(sample)
    require(len(keyed(rows))==248,'Repeated reading identifier')
    return dict(rows=rows)


def supplemental():
    from .repair import source
    notes=source()[1]
    experiments=verified(RUN/'traces/analysis.json')
    units=verified(RUN/'traces/units.json')
    legacy=result('legacy')
    raw=read(RUN/'audit/key.json')
    require(sha(RUN/'audit/key.json')==read(RUN/'audit/join.lock.json')['key'],'Prior ratings moved')
    history=verified(RUN/'lineage/old.analysis.json')
    review=[]
    for raw_item in raw:
        r={k:raw_item[k] for k in ('code','truth','previous','earlier_extra','earlier_inner',
                                   'gap','whole','content','reason')}
        code=r['code']
        if r['gap']:
            info=notes[code]
            r['review']={k:info[k] for k in ('strength','kind','whole','content','scope')}
            r['tests']={role:dict(label=u['label'],votes=compact(u['votes']))
                        for role,u in experiments['cases'][code].items()}
        review.append(r)
    data=[dict(code=r['code'],scope=r['scope'],role=r['role'],label=r['label'],
               choice=r['choice'],votes=compact(r['votes'])) for r in units['rows']]
    # Human feedback stays aggregate-only, even under a pseudonym.
    return dict(audit=review,units=data,legacy=legacy['summary'],checks=legacy['checked'],
                old_labels=history['categories'],old_scores=history['scores'])

def _rank_counts(obj):
    """Only the integer-only 2x2 direction table may contain a count called evidence."""
    fields={'groups','claim','evidence','tie_claim','tie_evidence','separable','inverted','border'}
    return (set(obj)==fields and all(type(v) is int and v>=0 for v in obj.values())
            and 0<obj['groups']<=136
            and obj['groups']==obj['separable']+obj['border']+obj['inverted']
            and all(obj[key]+obj['tie_'+key]<=2*obj['groups'] for key in ('claim','evidence')))


def safe(obj):
    """Defense in depth for the narrow, enumerated decision schema."""
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k=='evidence' and _rank_counts(obj):
                continue
            if k=='name' and obj.get('schema')==SCHEME and v in OUTPUTS:
                continue
            require(isinstance(k,str) and k not in {'url','title','statement_text','answer','text',
                    'evidence','source_text','speaker','byline','name','note','excerpt','author',
                    'quote_text','passages','path','origin','original','raw_text','prompt',
                    'email','worker','annotator','file','publisher','upstream','sources','user'},
                    'Raw or unexpected field')
            if not re.fullmatch(r"[SR]\|(?:band|explicit_[sr]|other|qualified|undetermined)",k):
                safe(k)
            safe(v)
    elif isinstance(obj,(list,tuple)):
        for v in obj:
            safe(v)
    elif isinstance(obj,str):
        require(re.fullmatch(r'[a-zA-Z0-9_:.\-]{1,42}',obj) and
                not re.search(r'[a-fA-F0-9]{16,}',obj),'Unexpected text in export')
    else:
        require(obj is None or type(obj) in (bool,int,float),'Unexpected export type')


def write_blob(path,data,create):
    if create and not path.exists():
        with path.open('xb') as f:
            f.write(data)
    require(path.read_bytes()==data,'Output drift in '+path.name)


def write_value(path,obj,create):
    blob=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    write_blob(path,(blob+'\n').encode('utf-8'),create)


def payload(name):
    require(name in OUTPUTS,'Unknown result')
    if name in DATASETS:
        data=news(name)
    elif name in CHECKS:
        data=control(name)
    else:
        data={'matched':matched,'readings':readings,'supplement':supplemental}[name]()
    block=dict(schema=SCHEME,name=name,methods=list(FULL),base=list(READERS),
               review=list(MODELS),**data)
    safe(block)
    return block


def development(create):
    root=RUN/'method'
    chosen=read(root/'selected.json')
    grid=read(root/'grid.json')
    require(chosen['grid']==sha(root/'grid.json') and chosen['plan']==sha(root/'plan.json')
            and len(grid)==40 and chosen['choice']==grid[0],'Development choice moved')
    obj=dict(selected=grid[0]['config'],limits=chosen['limits'],grid=grid)
    safe(obj)
    write_value(OUT/'selection.json',obj,create)


def export(name,create):
    if name=='cross_dev':
        development(create)
    obj=payload(name)
    file=OUT/(name+'.json')
    write_value(file,obj,create)
    print(name,file.stat().st_size,sha(file),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('extract','verify'))
    parser.add_argument('names',nargs='*')
    opt=parser.parse_args()
    for k in opt.names or OUTPUTS:
        export(k,opt.verb=='extract')
