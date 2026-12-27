"""Remove earlier exposure before drawing the two follow-up cohorts."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from record_study import cohort, inputs, select, supplement
from record_study.core import DATA, dependency, raw_check
from record_study.lexicon import canonical
from .shared import (GROUPS, TRAIN, RUN, OUT, code, key, keyed, need,
                     original, read, save, sha, stamp, locked)

CUTOFF='2022-06-01'
FOLDER=RUN/'sample'
RULES=OUT/'SAMPLE.md'


class Events:
    def __init__(self):
        self.by=defaultdict(list)

    def accept(self,text,old=False):
        terms=frozenset(cohort.exclusion(text))
        if not old:
            others=set(a for w in terms for a in self.by[w])
            for o in others:
                size=len(terms&o)
                if (100*size>=27*len(terms|o) or size>=6 and 3*size>=min(len(terms),len(o))*2):
                    return False
        for w in terms:
            self.by[w].append(terms)
        return True


def norm(t):
    return canonical(t).replace(' ','')


def shingles(t):
    s=norm(t)
    # A shared contiguous sequence of 54 characters must contain a complete window.
    for j in range(0,len(s)-39,15):
        yield s[j:j+40]


def duplicates(pool,prior):
    dependency()
    import ahocorasick
    index=ahocorasick.Automaton()
    for r in pool:
        for unit in shingles(r['excerpt']):
            index.add_word(unit,index.get(unit,set())|{r['id']})
    index.make_automaton()
    bad=set()
    for t in prior:
        for _,keys in index.iter(norm(t)):
            bad.update(keys)
    return bad


def prepare():
    base=original()
    corpus=raw_check()
    raw=read(DATA)
    usable,counts=cohort.group(raw)
    old={}
    pages,docs=[],set()
    previous=Events()
    for name in TRAIN:
        for row in cohort.get(name)[0]:
            previous.accept(row['text'],True)
        old.update(keyed(cohort.get(name,True)[0]))
        for row in select.selected(name)[0].values():
            for mode in ('literal','semantic','aligned'):
                docs.update(row[mode])
        pages.extend(t for packet in inputs.panel(name)[0] for t in packet['passages'])
    for name in ('recent','earlier'):
        for row in supplement.windows(name)[0].values():
            docs.update(t['doc'] for p in row['materials'].values() for t in p)
        pages.extend(t for packet in inputs.panel('contrast_'+name)[0] for t in packet['passages'])
    pages.extend(x['excerpt'] for x in old.values())
    need(len(old)==3240 and old.keys()<=keyed(usable).keys(),'Prior cohort mismatch')
    pool=[x for x in usable if x['id'] not in old]
    repeated=duplicates(pool,pages)
    attrition=Counter()
    fresh=[]
    excerpts=set()
    for r in pool:
        if r['doc'] in docs:
            attrition['read_document']+=1
        elif r['id'] in repeated:
            attrition['read_text']+=1
        elif not previous.accept(r['text']):
            # previous.accept records successful checks. It also excludes close rewrites
            # of previously admitted new records in the original release order.
            attrition['event_similarity']+=1
        elif any(t in excerpts for t in shingles(r['excerpt'])):
            attrition['similar_excerpt']+=1
        else:
            excerpts.update(shingles(r['excerpt']))
            fresh.append(r)
    need(len(fresh)+sum(attrition.values())==len(pool),'Lost record')
    groups={name:[x for x in fresh if (raw[x['source']]['date']>=CUTOFF)==(name=='late')]
            for name in GROUPS}
    counts0={}
    for name,rows in groups.items():
        counts0[name]={**Counter(r['truth'] for r in rows),'pairs':len(cohort.make_pairs(rows))}
    return groups,dict(prior=base,release=corpus,reasons=counts,old=len(old),pool=len(pool),
                       skipped=attrition,remaining=len(fresh),availability=counts0)


def draw(group,name):
    pairs=cohort.make_pairs(group)
    need(len(pairs)>=200,'Too few time- and domain-matched pairs')
    pairs.sort(key=lambda pair:key('followup pair',name,pair[0]['pair']))
    selected=[row for ab in pairs[:200] for row in ab]
    taken=set(keyed(selected))
    for part,y,qty in [('risk','R',200),('unknown','U',120)]:
        other=[r for r in group if r['truth']==y and r['id'] not in taken]
        other.sort(key=lambda r:key('followup stress',name,r['id']))
        need(len(other)>=qty,'Insufficient '+part)
        selected.extend(dict(r,part=part,pair=key('extra',r['id'])[:24]) for r in other[:qty])
    need(len(keyed(selected))==720,'Draw drift')
    return selected


def build(action):
    groups,report=prepare()
    print('screening',report['availability'],report['skipped'],flush=True)
    if action=='capacity':
        return
    make=action=='create'
    records={}
    union=[]
    for name,pool in groups.items():
        rows=draw(pool,name)
        queries=sorted([dict(id=r['id'],text=r['text']) for r in rows],
                       key=lambda z:key('followup query',z['id']))
        labels=sorted([{k:v for k,v in r.items() if k!='text'} for r in rows],
                      key=lambda z:key('followup outcome',z['id']))
        union.extend(rows)
        records[name]=dict(queries=save(FOLDER/name/'queries.json',queries,make),
                           outcomes=save(FOLDER/name/'outcomes.json',labels,make))
    for k in ['id','doc','source','ref_url']:
        need(len({r[k] for r in union})==1440,'Duplicated '+k)
    s=save(OUT/'screening.json',report,make)
    return stamp(FOLDER/'plan.json',dict(code=code('sample.py'),cutoff=CUTOFF,procedure=sha(RULES),
                 partitions=records,summary=s),make)


def get(name,secret=False):
    need(name in GROUPS,'Unknown panel')
    info,sig=locked(FOLDER/'plan.json')
    key_name='outcomes' if secret else 'queries'
    p=FOLDER/name/(key_name+'.json')
    need(sha(RULES)==info['procedure'] and info['partitions'][name][key_name]==sha(p)
         and info['summary']==sha(OUT/'screening.json'),'Draw changed')
    rows=read(p)
    need(len(keyed(rows))==720,'Wrong size')
    if not secret:
        from record_study.core import ident
        need(all(set(r)=={'id','text'} and r['id']==ident('claim',r['text']) for r in rows),'Leaked fields')
    return rows,sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('capacity','create','verify'))
    print(build(p.parse_args().action))
