"""After the test barrier only. Read the specified excerpt in isolation, not any explanation."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from record_study.hide import hide,mask_parts
from . import blind,complete,contracts,predict,sample,ledger
from .shared import OUT,RUN,GROUPS,key,keyed,stamp,locked,save,read,sha,need,code

PATH=RUN/'specified'
RULES=OUT/'REFERENCE_PLAN.md'
FILES=('reference.py','predict.py','contracts.py','sample.py','blind.py','complete.py','ledger.py',
       'record_study/hide.py','record_study/whole.py','record_study/audit.py')
N=1512


def schedule(groups):
    book=[]
    for name in GROUPS:
        ids=groups[name]
        need(len(set(ids))==len(ids)==720,'Missing key')
        copies=sorted(ids,key=lambda i:key('extra excerpt',name,i))[:36]
        book.extend((name,i,0) for i in ids)
        book.extend((name,i,1) for i in copies)
    book.sort(key=lambda t:key('read excerpt',*t))
    seen=Counter()
    out=[]
    for j,(g,i,_) in enumerate(book,1):
        seen[i]+=1
        out.append(dict(id=j,group=g,uid=i,repeat=seen[i]>1))
    need(Counter(seen.values())=={1:1368,2:72},'Duplicate claim')
    return out


def plan(make):
    seal=predict.barrier()
    contract=contracts.run(False)
    if make and not (PATH/'plan.json').exists():
        need(not (ledger.HERE/'ledger.json').exists() and
             not any((OUT/(n+'.json')).exists() for n in GROUPS),'Run before evaluation')
    sources={}
    docs={}
    for name in GROUPS:
        queries,ref=sample.get(name)
        links,sig=sample.get(name,True)
        hidden=keyed(links)
        need(sig==ref and hidden.keys()==keyed(queries).keys(),'Different samples')
        sources[name]=sig
        docs[name]={r['id']:dict(text=hide(r['text']),passages=mask_parts([hidden[r['id']]['excerpt']]))
                    for r in queries}
    route=schedule({g:list(v) for g,v in docs.items()})
    pages=[dict(id=t['id'],**docs[t['group']][t['uid']]) for t in route]
    need(all(p['text'].strip() and p['passages'][0].strip() for p in pages),'Empty excerpt')
    return stamp(PATH/'plan.json',dict(code=code(*FILES),n=len(pages),study=contract,seal=seal,
                 sources=sources,rules=sha(RULES),pages=save(PATH/'pages.json',pages,make),
                 route=save(PATH/'route.json',route,make)),make)


def load():
    config,proof=locked(PATH/'plan.json')
    p=PATH/'pages.json'
    need(config['rules']==sha(RULES) and config['pages']==sha(p)
         and config['n']==N and config['seal']==sha(predict.HERE/'sealed.json'),'Changed review pages')
    return read(p),proof


def preview(start=0,n=10):
    pages,_=load()
    j=next((r['id'] for r in pages if not blind.file(PATH,r['id']).exists()),N+1)
    start=start or j
    print('reference',j,'of',len(pages))
    for p in pages[start-1:start-1+n]:
        print(str(p['id'])+' | '+p['text'])
        print('1:',p['passages'][0].replace(chr(10),'↵'))


def record(answers):
    pages,ref=load()
    need(not (PATH/'end.json').exists(),'Already closed')
    buffer={}
    errors=[]
    for s in answers.strip().splitlines():
        try:
            i=int(s.partition('|')[0])
            need(1<=i<=len(pages) and i not in buffer,'Invalid page number')
            data=complete.encode(pages[i-1],s,ref)
            if blind.file(PATH,i).exists():
                stamp(blind.file(PATH,i),data,False)
            buffer[i]=data
        except (ValueError,IndexError,KeyError) as e:
            errors.append((s.partition('|')[0],str(e)))
    need(not errors and buffer,'Review '+str(errors))
    for i,data in buffer.items():
        stamp(blind.file(PATH,i),data,True)
    print('Saved',len(buffer),'total',len(list((PATH/'items').glob('*.json'))))


def close(make):
    pages,ref=load()
    need(plan(False)==ref and len(pages)==N==len(list((PATH/'items').glob('*.json'))),'Missing reviews')
    if make and not (PATH/'end.json').exists():
        need(not (ledger.HERE/'ledger.json').exists(),'Unblinded')
    route=read(PATH/'route.json')
    original={q['id']:q['excerpt'] for g in GROUPS for q in sample.get(g,True)[0]}
    marks=[]
    cites=0
    start=read(PATH/'plan.json')['utc']
    for item,p in zip(route,pages,strict=True):
        i=p['id']
        q=blind.file(PATH,i)
        body,sig=locked(q)
        need(item['id']==i and body==complete.encode(p,body['entry'],ref) and read(q)['utc']>=start,
             'Reading changed')
        cites+=ledger.trace(body['observation']['citations'],[original[item['uid']]],p['passages'])
        marks.append(sig)
    return stamp(PATH/'end.json',dict(plan=ref,rows=key(marks),citations=cites,n=N),make)


def readings():
    proof=close(False)
    pages=read(PATH/'pages.json')
    book=defaultdict(dict)
    for r in read(PATH/'route.json'):
        slot='repeat' if r['repeat'] else 'H'
        i=r['id']
        fields=read(blind.file(PATH,i))['data']['observation']
        need(slot not in book[r['uid']],'Read twice')
        book[r['uid']][slot]=dict(**fields,group=r['group'],shown=pages[i-1]['passages'][0])
    need(len(book)==1440 and all('H' in x for x in book.values()),'Missing initial review')
    return dict(book),proof


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('open','show','close','verify'))
    cli.add_argument('--start',type=int,default=0)
    cli.add_argument('--n',type=int,default=10)
    args=cli.parse_args()
    if args.mode=='show':
        preview(args.start,args.n)
    elif args.mode=='open':
        print(plan(True))
    else:
        print(close(args.mode=='close'))
