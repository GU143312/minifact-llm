"""Immutable source collections. Only the statement and unranked passages reach retrieval."""
from collections import Counter
from .core import RUN,OLD,DATA,bind,stamp,uid,save,sha,require,read,order,keyed
from direct_study.overlap import terms,words,shingles

SOURCE=['direct_study/overlap.py','direct_study/external.py','essential_study/news.py',
        'essential_study/history.py','essential_study/retrieval.py','essential_study/core.py',
        'alignment_study/claims.py','scripts/build_improvement_data.py']


def root(name):
    return RUN/'raw-pools'/name


def write(name,rows,info,extra,fns,create):
    ids=set()
    pool=[]
    answers=[]
    for r in rows:
        text=r['text']
        k=uid('statement',text)
        require(k not in ids and r['truth'] in ('S','R','U'),'Repeated claim or invalid label')
        ids.add(k)
        passages=r['passages']
        require(len(set(passages))==len(passages)>=2 and all(t.strip() for t in passages),
                'Missing or repeated passage')
        pool.append(dict(id=k,text=text,passages=passages))
        answers.append(dict(id=k,**{f:v for f,v in r.items() if f not in ('text','passages')}))
    p=root(name)
    pub=save(p/'blind.json',sorted(pool,key=lambda x:order('pool',x['id'])),create)
    private=save(p/'private.json',sorted(answers,key=lambda x:order('answers',x['id'])),create)
    code=bind([*SOURCE,*['grounding_study/'+n+'.py' for n in ('core','history','pools',*fns)]])
    return stamp(p/'plan.json',dict(blind=pub,private=private,n=len(pool),
        counts=dict(Counter(x['panel']+'_'+x['truth'] for x in answers)),
        passages=sum(len(r['passages']) for r in pool),info=info,inputs=extra,code=code),create)


def plan(name):
    path=root(name)/'plan.json'
    p=read(path)
    require(p['code']==bind(p['code']),'Source code drift')
    return p,sha(path)


def get(name,secret=False):
    v,_=plan(name)
    key='private' if secret else 'blind'
    path=root(name)/(key+'.json')
    require(sha(path)==v[key],'Pool changed')
    records=read(path)
    require(len(keyed(records))==v['n'],'Broken pool')
    if not secret:
        require(all(set(r)=={'id','text','passages'} and uid('statement',r['text'])==r['id'] for r in records),
                'Metadata appeared on inference side')
    return records


def include(ix,name):
    for r in get(name):
        ix.add(r['text'],snippets=r['passages'])
    return plan(name)[1]


def no_overlap(ix,records):
    for r in records:
        require(not ix.reason(r['text'],snippets=r['passages']),'Source overlap')
        ix.add(r['text'],snippets=r['passages'])


def validates(rows,n,k):
    groups={}
    require(len(rows)==n*2+k,'Wrong cohort size')
    for row in rows:
        require(row['panel'] in ('balanced','risk') and row['truth'] in ('S','R'),'Bad panel')
        groups.setdefault(row['group'],[]).append(row)
    require(len(groups)==n+k,'Bad cluster count')
    for items in groups.values():
        if items[0]['panel']=='balanced':
            require({v['truth'] for v in items}=={'S','R'} and len(items)==2 and
                    all(x['panel']=='balanced' for x in items),'Mismatched balance')
        else:
            require(len(items)==1 and items[0]['truth']=='R','Nonnegative risk item')
    require(sum(len(v)==1 for v in groups.values())==k,'Wrong risk panel')


def basic_flags(text):
    import re
    return dict(number=bool(re.search(r'\d',text)),
        reported=bool(re.search(r'\b(says?|said|told|claims?|claimed|alleges?|asserts?|reports?)\b',text,re.I)),
        media=bool(re.search(r'\b(photo(?:graphs?)?|video|footage|pictures?|images?|screenshots?|pictured|clip)\b',text,re.I)))
