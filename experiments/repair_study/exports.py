"""Auditable public inputs for the independent replay, after the prediction barrier only."""
from argparse import ArgumentParser
from record_study import cohort,census
from . import ledger,train,views,features,predict,sample,threshold,response,withdraw
from .shared import GROUPS,OUT,need,key,read,keyed,stamp,save,code,locked

FILES=('exports.py','ledger.py','sample.py','features.py','train.py','views.py','predict.py',
       'response.py','withdraw.py','record_study/cohort.py','record_study/census.py')


def development():
    _,_,_,ref=train.chosen()
    groups={}
    for name in threshold.CHECK:
        old=views.lookup(name)[0]
        records=keyed(cohort.get(name,True)[0])
        _,rows,_=features.load(name,'J',False,set())
        indices={r['id']:i for i,r in enumerate(rows)}
        grid=read(train.AREA/(name+'.json'))
        need(len(rows)==len(indices)==len(records) and indices.keys()==old['A'].keys()==records.keys()
             and all(len(g['readings'])==len(indices) for g in grid),'Invalid old order')
        keys=sorted(indices,key=lambda i:key('public dev checks',i))
        def lookup(i):
            z=records[i]
            tag='extra' if z['part']=='risk' else z['truth']
            return [tag,rows[indices[i]]['available'],old['A'][i]['D'],old['L'][i]['D'],old['A'][i]['X']]
        groups[name]=dict(control=[lookup(i) for i in keys],
                          estimates=[dict(title=g['title'],penalty=g['penalty'],
                            values=[g['readings'][indices[i]] for i in keys]) for g in grid])
    return groups,ref


def fresh():
    results={}
    sources={}
    for name in GROUPS:
        observations,sources[name]=predict.locked_answers(name)
        loc=census.locator(keyed(sample.get(name,True)[0]))
        ids=sorted(loc,key=lambda i:loc[i][0])
        _,meta,_=features.load(name,'J',False,set())
        lookup=keyed(meta)
        items=[]
        for i in ids:
            z=observations[i]
            a,c=(lookup[i][k]['available'] for k in ('A','C'))
            need((a or c)==z['available'],'Availability changed')
            items.append(dict(id=loc[i][0],a=a,c=c,values=z['scores']))
        results[name]=items
    return results,sources


def omitted():
    audit,parents=response.matched()
    data=[]
    for name in GROUPS:
        loc=census.locator(keyed(sample.get(name,True)[0]))
        part=[dict(id=loc[i][0],**t) for i,t in audit.items() if t['group']==name]
        data.extend(sorted(part,key=lambda z:z['id']))
    checks,sig=locked(withdraw.HERE/'sealed.json')
    need(len(data)==len(audit) and sig==parents['model'],'Different omitted records')
    return data,parents


def run(make):
    barrier=predict.barrier()
    _,source=ledger.tables()
    plans={}
    for title,func in [('held_out',development),('values',fresh),('omissions',omitted)]:
        table,sig=func()
        plans[title]=dict(output=save(OUT/(title+'.json'),table,make),sources=sig)
    return stamp(ledger.HERE/'exports.json',dict(code=code(*FILES),barrier=barrier,parent=source,
                 tables=plans),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(run(p.parse_args().action=='create'))
