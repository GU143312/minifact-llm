"""Build keyed holdouts and reviewer draws once, apart from both development and inference."""
import argparse
from collections import Counter,defaultdict

from direct_study.boundary import bind
from direct_study.common import F, T, U, check_packet, digest, object_sha, put, read, require, sha
from transfer_study.base import HERE,REPORT,start
from transfer_study.contrast import construct
from transfer_study.materials import later,match,old_index,sources

DIR = HERE/'data'
FILES = ['transfer_study/'+k for k in ('materials.py','contrast.py','panels.py','sources.json')]
FILES += ['docs/TRANSFER_SAMPLE.md']


def package(parts):
    inputs,keys = [],[]
    for name,rows in parts.items():
        for item in rows:
            sid = 'NX-'+digest('transfer/handle/'+item['code'])[:18]
            row = dict(id=sid,text=item['text'],evidence=item['evidence'],context=item['context'])
            check_packet(row)
            keys.append(dict(id=sid,panel=name,verdict=item['label'],source=item['code'],
                             packet=object_sha(row),**item['extra']))
            inputs.append(row)
    keys.sort(key=lambda v:v['id'])
    inputs.sort(key=lambda r:digest('transfer/shuffle/'+r['id']))
    return inputs,keys


def valid(rows,keys):
    inp = {r['id']:r for r in rows}
    ids = [k['id'] for k in keys]
    require(len(ids)==len(set(ids))==len({k['source'] for k in keys})==len(rows)==len(inp)
            and set(ids)==set(inp),'Missing or duplicate sample')
    groups,labels = defaultdict(list),defaultdict(Counter)
    for key in keys:
        r = inp[key['id']]
        check_packet(r)
        require(set(r)=={'id','text','evidence','context'} and key['packet']==object_sha(r),'Input projection')
        labels[key['panel']][key['verdict']] += 1
        groups[key['event']].append(key)
    n = labels['time'][T]
    require(140<=n<=240 and n%10==0 and
            labels=={'time':{T:n,F:n},'risk':{F:400},'reversal':{T:200,F:200},'absence':{T:100,U:100}},
            'Unexpected class counts')
    require(Counter(r['medium'] for r in keys if r['panel']=='risk')=={'media':200,'other':200},
            'Risk profile changed')
    pages,rev = set(),set()
    for v in groups.values():
        panel = v[0]['panel']
        require(all(r['panel']==panel for r in v),'Mixed event')
        if panel=='risk':
            require(len(v)==1 and v[0]['verdict']==F,'Risk count')
            continue
        require(len(v)==2 and {k['verdict'] for k in v}=={T,U if panel=='absence' else F},'Missing pair')
        r,s = v
        a,b = inp[r['id']],inp[s['id']]
        if panel=='time':
            require(r['year']==s['year'] and r['medium']==s['medium'] and a['text']!=b['text'],
                    'Failed matching')
        else:
            require(r['title']==s['title'] and r['title'] not in pages and
                    r['revision']==s['revision'] and r['revision'] not in rev and
                    r['kind']==s['kind'] and r['change']==s['change'] and
                    a['text']==b['text'] and a['context']==b['context']=={} and
                    a['evidence']!=b['evidence'],'Invalid contrast')
            pages.add(r['title'])
            rev.add(r['revision'])
    require(Counter(k['kind'] for k in keys if k['panel'] in ('reversal','absence'))==
            {'numeric':200,'other':200,'missing':200},'Wrong edit profile')
    return dict(labels)


def sample(keys):
    selected = []
    for label in (T,F):
        pool = [r['id'] for r in keys if r['panel']=='time' and r['verdict']==label]
        selected.extend(sorted(pool,key=lambda s:digest('time/review/'+s))[:30])
    for panel in ('reversal','absence'):
        groups = {r['event'] for r in keys if r['panel']==panel}
        take = set(sorted(groups,key=lambda k:digest('pair/review/'+k))[:10])
        selected.extend(r['id'] for r in keys if r['event'] in take)
    require(len(selected)==len(set(selected))==100,'Wrong reading size')
    return sorted(selected,key=lambda s:digest('time/mix/'+s))


def build(directory=DIR, create=False):
    lock = start()
    sources()
    audit = {}
    index,known = old_index(audit)
    matched,risk = match(later(index,known,audit),audit)
    controlled = construct(index,audit)
    sections = dict(time=matched,risk=risk,reversal=[r for r in controlled if r['extra']['kind']!='missing'],
                    absence=[r for r in controlled if r['extra']['kind']=='missing'])
    rows,keys = package(sections)
    labels = valid(rows,keys)
    review = sample(keys)
    manifest = dict(design=lock,code=bind(FILES),n=len(rows),labels=labels,audit=audit,
                    order=object_sha([r['id'] for r in rows]),packets=object_sha(rows),
                    key=object_sha(keys),review=object_sha(review))
    if create:
        for k,v in [('packets',rows),('key',keys),('review',review)]:
            put(directory/(k+'.json'),v)
            require(object_sha(read(directory/(k+'.json')))==manifest[k],'Data export failed')
        put(directory/'manifest.json',manifest)
        if directory==DIR:
            put(REPORT/'cohort.json',manifest)
    return manifest


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--write',action='store_true')
    result = build(create=p.parse_args().write)
    print('Sample',result['n'],result['labels'],object_sha(result))
    print(result['audit']['contrast']['filtered_pairs'])
    if (DIR/'manifest.json').exists():
        require(read(DIR/'manifest.json')==result,'Locked sample differs')
        print('Sealed bytes',sha(DIR/'manifest.json'))
