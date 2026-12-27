"""Publish anonymous results, not the mapping, private remarks, quotations or source locators."""
from argparse import ArgumentParser
from record_study import census
from record_study.hide import hide,mask_parts
from . import predict,evidence,views,blind,material
from .shared import RUN,OUT,GROUPS,need,sha,code,save,stamp,locked,keyed,read

HERE=RUN/'outcomes'
FILES=('ledger.py','evidence.py','predict.py','blind.py','material.py','views.py',
       'record_study/census.py','record_study/hide.py','record_study/supplement.py')
TAGS=('year','number','unit','speech','negation','multi')


def trace(quotes,original,shown):
    need(len(original)==len(shown) and all(len(a)==len(b) for a,b in zip(original,shown,strict=True)),
         'Redaction changed character positions')
    for q in quotes:
        j,x,y=q['section'],q['start'],q['end']
        need(0<=j<len(original) and 0<=x<y<=len(original[j]) and
             original[j][x:y]==shown[j][x:y]==q['quote'],'Misquoted text')
    return len(quotes)


def notes(uid,records,packets,identity,name):
    out={}
    for kind,r in records.items():
        k=r['side']
        data=packets['A' if k=='Q' else k][uid]
        need(r['group']==name and (k=='Q' or data['id']==r['packet']),'Changed reading')
        original=[data['text']] if k=='Q' else data['passages']
        public=[hide(data['text'])] if k=='Q' else mask_parts(original)
        n=trace(r['citations'],original,public)
        masked=original!=public
        if k=='Q':
            out[k]=dict(anchors=n,masked=masked)
        else:
            # Check that the cited string is in a real part, not a joining label.
            represented=[p['text'] for p in evidence.split(identity['A'] if k=='A' else
                         identity['C'] if k=='C' else identity['A']+identity['C'])]
            need(all(any(t['quote'] in p for p in represented) for t in r['citations']),
                 'Cited a synthetic heading')
            out[kind]=dict(side=k,round=r['step'],tag=r['category'],answer=r['verdict'],
                           assumed=r['assume'],quotes=n,masked=masked)
    return out


def news(name,history):
    previous,sig=history
    answers,ref,observations,proof=predict.evaluate(name)
    diagnostics,archive=evidence.analyse(name,ref,previous)
    packets={k:views.select(name,k)[0] for k in 'ACJ'}
    identity,_=material.rows(name)
    public=[]
    for i,(j,pair) in census.locator(ref).items():
        r=ref[i]
        v=answers[i]
        need(r['domain'] in census.CATEGORIES and r['part'] in ('balanced','risk','unknown')
             and r['truth'] in ('S','R','U') and bool(pair)==(r['part']=='balanced')
             and 2020<=int(r['year'])<=2024,'Unexpected metadata')
        reviewed=notes(i,observations[i],packets,identity[i],name) if i in observations else None
        qa={k:round(val,7) if isinstance(val,float) else val for k,val in v['qa'].items()}
        pred=v['pred']
        if reviewed:
            pred=dict(**pred,evidence={t:reviewed[t]['answer'] for t in 'ACJ'})
        public.append(dict(id=j,pair=pair,part=r['part'],truth=r['truth'],year=int(r['year']),
            domain=r['domain'],tags={t:bool(r['tags'][t]) for t in TAGS},**diagnostics[i],
            availability=v['available'],qa=qa,read=reviewed,pred=pred))
    return public,dict(lock=proof,sources=archive,development=sig)


def run(make):
    predict.barrier()
    history=evidence.previous()
    parents={}
    for n in GROUPS:
        rows,ref=news(n,history)
        digest=save(OUT/(n+'.json'),rows,make)
        parents[n]=dict(upstream=ref,output=digest)
        print(n,len(rows),'coordinates',ref['sources']['coordinates'],flush=True)
    return stamp(HERE/'ledger.json',dict(code=code(*FILES),reports=parents),make)


def tables():
    data,sig=locked(HERE/'ledger.json')
    panels={}
    for n in GROUPS:
        p=OUT/(n+'.json')
        need(sha(p)==data['reports'][n]['output'],'Changed ledger')
        panels[n]=read(p)
    return panels,sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
