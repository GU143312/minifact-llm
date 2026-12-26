"""Freeze a historical comparison of source text, extracted statements and reviewed facts."""
from argparse import ArgumentParser
from collections import Counter
from essential_study import core as old
from .core import (OLD,RUN,OUT,Panel,sha,labels,documents,metadata,keyed,uid,read,stamp,save,
                   packet,require,bind,EMPTY,order)
from .legacy import register
from .views import ABSENT
from .readthrough import REASONS

AT=RUN/'reading/atoms'
PRIOR={
    'generated/reference_checklist/extract/output.json':
    '2b103328c95f7f010f93673ff891503812381470315ca56920f52039e0c56d52',
    'generated/legacy60/extract/output.json':
    'f979a3c8f3ce3eb4086085c39faba91d977c24a6a4755dd5d0342e23f813df20',
    'legacy_semantics.json':'f98fdfb3e110b5849bf50a98cd3a52523f3e0675d812ec630a1f825ee88f38ad',
    'data/bridge60.lock.json':'d0b9f475f4b842e49b6a04ebd20967adf8d14b20d0c27cf6aa11f7fe71470326',
    'compare/bridge60/DC.json':'e215ddf5a9914e51607af3b466a049980f4791c06f7c28db3eb78b3f7d40d948'}
FILES=['grounding_study/'+s+'.py' for s in ('atom_input','readthrough','views','legacy')]
VIEWS=('main','extracted','reviewed')


def build(write):
    require(all(sha(OLD/k)==v for k,v in PRIOR.items()),'Changed legacy data')
    table=keyed(old.inputs('bridge60'))
    source=old.labels('bridge60')
    ref,pred,links=[keyed(read(OLD/k)) for k in list(PRIOR)[:3]]
    require(len(table)==len(source)==60 and set(keyed(source))==set(ref)==set(pred)==set(links)
            and Counter(v['truth'] for v in source)=={'S':30,'R':30},'Historical panel drift')
    items=Panel('atomic')
    alt=Panel('atomic_controls')
    stats=Counter()
    for record in source:
        code=record['id']
        prev=record['cases']['main']
        data=table[prev]
        text=data['text']
        require(old.opaque(text)==code,'Statement mismatch')
        auto=pred[code]
        alignment=links[code]
        for line in auto['rows']:
            quote=line['quote']
            require(all(text[a:b]==quote and 0<=a<b<=len(text) for a,b in line['positions']),
                    'Broken copied quote')
            stats['lines']+=1
            stats['located']+=bool(line['positions'])
        require([v for v in auto['rows'] if v['usable']]==auto['facts'] and
                len(auto['facts'])==len(alignment['classes']) and
                len(ref[code]['facts'])==len(alignment['matched']),'Checklist changed')
        keys={'main':register(items,data)}
        for name,rows in [('extracted',auto['facts']),('reviewed',ref[code]['facts'])]:
            require(rows,'Empty checklist')
            for j,row in enumerate(rows):
                target=row['proposition']
                require(target.strip()==target and target,'Invalid proposition')
                keys[name+str(j)]=register(items,dict(data,text=target))
                stats[name]+=1
        items.index.append(dict(id=uid('atomic',code),truth=record['truth'],before=prev,cases=keys,
                  intact=''.join(str(int(r['intact'])) for r in alignment['matched'])))
    require(stats==dict(lines=133,located=126,extracted=126,reviewed=81)
            and len(items.packets)==172,'Line count drift')
    for k,v in items.packets.items():
        blank=register(alt,packet(v['text'],[EMPTY],v['context']))
        masked=register(alt,dict(v,text=ABSENT))
        alt.index.append(dict(id=k,cases=dict(bare=blank,masked=masked)))
    info=dict(**stats,items=len(items.packets),controls=len(alt.packets))
    meta=dict(protocol=sha(OUT/'ATOMIC.md'),code=bind(FILES),source=PRIOR,
              selected=sha(RUN/'method/selected.json'))
    a=items.commit(['atom_input'],meta,info,write)
    b=alt.commit(['atom_input'],dict(parent=a),info,write)
    print(info,flush=True)
    return a,b


def blind(write):
    version=metadata('atomic')[1]
    rows=sorted(documents('atomic'),key=lambda t:order('atom_read',t['id']))
    material=[dict(code=f'F{j:03d}',**{k:v for k,v in d.items() if k!='id'})
              for j,d in enumerate(rows,1)]
    x=save(AT/'blind.json',material,write)
    y=save(AT/'link.json',[t['id'] for t in rows],write)
    token=stamp(AT/'input.lock.json',dict(version=version,blind=x,link=y),write)
    return material,token


def batch(start,ratings,rows):
    page=rows[start-1:start+7]
    require(start>0 and (start-1)%8==0 and len(page)==len(ratings)>0,'Invalid batch')
    results=[]
    for row,(code,phrase,label,reason,refs,note) in zip(page,ratings,strict=True):
        require(row['code']==code and label in ('S','R','U','A') and reason in REASONS and
                len(note)>=5 and len(phrase)>1 and phrase.strip()==phrase and
                row['text'].count(phrase)==1,'Invalid phrase or judgment '+code)
        require(refs=='-' or (refs and ''.join(sorted(set(refs)))==refs and
            all(v in '12345' and 0<int(v)<=len(row['evidence']) for v in refs)),'Bad QA '+code)
        require(label in ('U','A') or refs!='-','A decision requires evidence')
        a=row['text'].index(phrase)
        results.append(dict(code=code,phrase=phrase,start=a,end=a+len(phrase),
                       verdict=label,reason=reason,refs=refs,note=note))
    return results


def annotate(start,ratings):
    require(not (AT/'ratings.lock.json').exists(),'Already frozen')
    rows,_=blind(False)
    data=batch(start,ratings,rows)
    return save(AT/'ratings'/f'{start:03d}.json',data,True)


def locked(write):
    data,plan=blind(False)
    path=AT/'ratings.lock.json'
    if write and not path.exists():
        require(not (RUN/'dc/atomic/baseline').exists(),'Inference has started')
    files={}
    answers=[]
    for start in range(1,len(data)+1,8):
        src=AT/'ratings'/f'{start:03d}.json'
        records=read(src)
        raw=[[v[k] for k in ('code','phrase','verdict','reason','refs','note')] for v in records]
        require(batch(start,raw,data)==records,'Slice mismatch')
        files[src.name]=sha(src)
        answers.extend(records)
    require(set(files)=={p.name for p in (AT/'ratings').glob('*.json')},'Unexpected batches')
    key=stamp(path,dict(files=files,inputs=plan,n=len(answers)),write)
    return dict(zip(read(AT/'link.json'),[v['verdict'] for v in answers],strict=True)),key


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('freeze','check','seal','verify'))
    mode=cli.parse_args().mode
    if mode in ('freeze','check'):
        print(build(mode=='freeze'),blind(mode=='freeze')[1])
    else:
        print(locked(mode=='seal')[1])
