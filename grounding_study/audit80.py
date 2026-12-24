"""Re-read old examples in a new order without item criteria, verdicts or source labels."""
import argparse
from collections import Counter
from .core import (OLD,OUT,RUN,require,save,stamp,read,sha,bind,order,object_sha,keyed,uid)

FOLDER=RUN/'audit'
INPUT='1a16e22809537fbd29f0357b2b88f405f72323c47a4b62b2300093204f02857e'
SOURCE=OLD/'audit/blind80.json'
TAGS=('direct','contrary','echo','other','partial','scope','time','number','subject',
      'speaker','media','ambiguous','comparison','cause','context')
CODES=['grounding_study/audit80.py','grounding_study/core.py']


def original():
    require(sha(SOURCE)==INPUT,'Prior mixed set changed')
    data=read(SOURCE)
    require(len(keyed(data,'key'))==80 and all(set(r)=={'text','key','excerpts'} and
            len(r['excerpts'])==2 for r in data),'Original mixed evidence not found')
    return data


def shuffle(write):
    rows=original()
    shuffled=sorted(rows,key=lambda r:order('independent-reading-dec21',r['key']))
    blind=[dict(code='B%02d'%(i+1),text=r['text'],evidence=r['excerpts']) for i,r in enumerate(shuffled)]
    fp=save(FOLDER/'shuffle.json',blind,write)
    digest=stamp(FOLDER/'shuffle.lock.json',dict(inputs=INPUT,blind=fp,code=bind(CODES),
                    protocol=sha(OUT/'AUDIT.md'),n=80),write)
    return blind,digest


def batch(first,last,ratings):
    refs,fp=shuffle(False)
    entries=[]
    for index,answer in enumerate(ratings,start=first):
        row=refs[index-1]
        code,span,whole,inner,reason,source,explain=answer
        require(code==row['code'] and whole in ('S','R','U','A') and inner in ('S','R','U','A','-'),
                'Wrong row or label '+code)
        require(span.strip()==span and len(span)>1 and row['text'].count(span)==1,'Non-unique span '+code)
        i=row['text'].index(span)
        require(reason in TAGS and source in ('1','2','12','-') and len(explain)>4,'Missing reason '+code)
        require((whole not in 'SR' and inner not in 'SR') or source!='-','No supporting material '+code)
        entries.append(dict(code=code,whole=whole,content=inner,reason=reason,source=source,
            span=dict(quote=span,start_idx=i,end_idx=i+len(span)),note=explain,input=object_sha(row)))
    require(first in range(1,81,8) and last==first+7 and len(entries)==8,'Incomplete batch')
    path=FOLDER/'annotations'/f'{first:02d}.json'
    return save(path,entries,True)


def responses(write):
    data,fp=shuffle(False)
    records=[]
    for i in range(1,81,8):
        records.extend(read(FOLDER/'annotations'/f'{i:02d}.json'))
    require(len(keyed(records,'code'))==80,'Some decisions missing')
    for d,v in zip(data,records,strict=True):
        q=v['span']
        require(d['code']==v['code'] and v['input']==object_sha(d)
                and d['text'][q['start_idx']:q['end_idx']]==q['quote'] and
                v['reason'] in TAGS,'Changed reading')
    receipt=stamp(FOLDER/'answers.lock.json',dict(source=fp,records=object_sha(records),
            judgement='single Agent, historic task, shuffled, no item outcomes supplied at rating'),write)
    return records,receipt


def join(write):
    # Called only once a sealed reading of every original text exists.
    from essential_study.core import labels,inputs
    records,fp=responses(False)
    data,_=shuffle(False)
    prior=keyed(inputs('news'))
    source={v['cases']['main']:v for v in labels('news')}
    notes={v['number']:v for v in labels('enriched')}
    ids={r['text']:i+1 for i,r in enumerate(original())}
    require(len(ids)==80,'Need singular statements')
    pool=[]
    for r,u in zip(records,data,strict=True):
        old=notes[ids[u['text']]]
        p=prior[old['original']]
        require((p['text'],[v['answer'] for v in p['evidence']])==(u['text'],u['evidence']),
                'History alignment failed')
        v=source[old['original']]
        pool.append(dict(code=u['code'],truth=v['truth'],source=v['upstream'],original=p['id'],
            previous=old['before'],earlier_extra=old['after'],earlier_inner=old['content'],
            number=old['number'],gap=(v['truth']=='R' and old['before']=='U'),**{
                k:r[k] for k in ('whole','content','reason')}))
    gaps=[v for v in pool if v['gap']]
    require(len(gaps)==32 and Counter(v['truth'] for v in pool)=={'R':40,'S':40},'Unexpected set')
    digest=save(FOLDER/'key.json',pool,write)
    print('Old gaps',len(gaps),Counter(r['whole'] for r in gaps),Counter(r['content'] for r in gaps))
    return stamp(FOLDER/'join.lock.json',dict(answers=fp,key=digest,previous={
        k:sha(OLD/'data'/(k+'.lock.json')) for k in ('enriched','news')}),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('shuffle','seal','join','verify'))
    v=cli.parse_args().verb
    print(shuffle(v=='shuffle')[1])
    if v in ('seal','join','verify'):
        print(responses(v=='seal')[1])
    if v in ('join','verify'):
        print(join(v=='join'))
