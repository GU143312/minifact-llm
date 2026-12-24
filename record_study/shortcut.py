"""Can a reader that never sees the claim guess the annotation? Fitted on old pairs only."""
from argparse import ArgumentParser
from collections import Counter
import math
import re
import numpy as np
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .conditions import DENY,RULING,REPORT
from .inputs import links,panel
from .cohort import get
from .lexicon import grams
from .supplement import HINT,redact
from .decision import HELD,chosen

ROOT=RUN/'shortcut'
PROGS=['shortcut.py','cohort.py','lexicon.py','conditions.py','inputs.py','supplement.py','decision.py']
PATTERNS=[re.compile(t) for t in (r'\n',r'[,，。？?！!：:；;、]',r'\d',r'[a-zA-Z]',r'\s',
                       r'[【】\[\]（）()]',r"[“”\"‘’'《》]",r'https?://|www\.',r'\d{4}年|\d+月|\d+日')]
KEYS=('format','cue','prompt','body','trim','trim_train')
L2=1.5


def subset(name):
    packets,p=panel(name)
    routes,r=links(name)
    need(p==r,'Packet pairing error')
    table=keyed(packets)
    records={}
    for row in routes:
        x=table[row['views']['aligned']]
        v=x['passages']
        need(len(v)==2,'Expected two paragraphs')
        cleaned,_=redact([dict(doc=j,text=t,start=0) for j,t in enumerate(v)])
        records[row['id']]=dict(prompt=x['text'],materials=v,trim='\n'.join(cleaned))
    return records,p


def few(parts,mode):
    """No word overlap with a question, no date, byline or search fields as inputs."""
    if mode=='cue':
        doc='\n'.join(parts)
        values=[]
        for reg in (DENY,RULING,REPORT,HINT):
            c=len(reg.findall(doc))
            values.extend((int(c>0),c))
        return values
    need(mode=='format','Unexpected format features')
    return [n for text in parts for n in [len(text),*[len(reg.findall(text)) for reg in PATTERNS]]]


def dense(train,other,mode):
    x=np.array([few(r['materials'],mode) for r in train+other],dtype=np.float64)
    n=len(train)
    x=np.clip((x-x[:n].mean(axis=0))/np.maximum(x[:n].std(axis=0),1.e-4),-4.,4.)/math.sqrt(x.shape[1])
    return x@x[:n].T,x.shape[1]


def sparse(train,other):
    """Cosine kernel over train-only document frequencies. No test features in normalization."""
    n=len(train)
    fit=[grams(t) for t in train]
    df=Counter(g for bag in fit for g in bag)
    vocab={k:i for i,k in enumerate(sorted(g for g,c in df.items() if c>=3))}
    weights=[1.+math.log((1.+n)/(1.+df[k])) for k in vocab]
    result=np.zeros((len(other)+n,n),dtype=np.float64)
    norm=np.zeros(result.shape[0])
    bags={}
    for i in range(result.shape[0]):
        features=fit[i] if i<n else grams(other[i-n])
        for j in sorted(vocab[k] for k in features if k in vocab):
            norm[i]+=weights[j]*weights[j]
            bags.setdefault(j,[]).append(i)
    # Bound peak allocation even if different processors tokenize at different speeds.
    for a in range(0,len(vocab),2048):
        matrix=np.zeros((result.shape[0],min(2048,len(vocab)-a)),dtype=np.float64)
        for j in range(a,a+matrix.shape[1]):
            matrix[bags[j],j-a]=weights[j]
        result+=matrix@matrix[:n].T
    norm=np.sqrt(norm)
    norm[norm==0]=1.
    return (result/norm[:,None])/norm[None,:n],len(vocab)


def ridge(kernel,y):
    n=len(y)
    need(np.isclose(np.sum(y),0) and np.all(np.abs(y)==1),'Unbalanced old pairs')
    need(kernel.shape[1]==n and np.allclose(kernel[:n],kernel[:n].T),'Kernel shape')
    dual=np.linalg.solve(kernel[:n]+L2*np.eye(n),y)
    scores=kernel[n:]@dual
    need(np.all(np.isfinite(scores)),'Unstable predictor')
    return [float(v) for v in np.round(scores,8)]


def learn(training,testing,y):
    size=len(testing)
    count={}
    output={}
    for mode in ('format','cue'):
        k,count[mode]=dense(training,testing,mode)
        output[mode]=ridge(k,y)
    for mode in ('prompt','body','trim_train'):
        def value(t):
            return '\n'.join(t['materials']) if mode=='body' else t['trim' if mode=='trim_train' else 'prompt']
        data=[value(t) for t in testing]
        if mode=='body':
            data.extend(v['trim'] for v in testing)
        k,count[mode]=sparse([value(t) for t in training],data)
        preds=ridge(k,y)
        output[mode]=preds[:size]
        if mode=='body':
            output['trim']=preds[size:]
    need(tuple(output)==KEYS and all(len(x)==size for x in output.values()),'Missing ablation')
    return [{mode:values[i] for mode,values in output.items()} for i in range(size)],count


def compute(create):
    raw,up=subset('fit')
    items,src=get('fit',True)
    pairs=[r for r in items if r['part']=='balanced']
    need(Counter(v['truth'] for v in pairs)=={'S':520,'R':520},'Unexpected training set')
    training=[raw[v['id']] for v in pairs]
    y=np.array([1. if v['truth']=='S' else -1. for v in pairs])
    tests={}
    deps={}
    for n in ('cal',*HELD):
        tests[n],deps[n]=subset(n)
    ordered=[(name,i,row) for name,group in tests.items() for i,row in group.items()]
    predictions,width=learn(training,[r for n,i,r in ordered],y)
    z={n:{} for n in tests}
    for row,(name,i,_) in zip(predictions,ordered,strict=True):
        z[name][i]=row
    sig=save(ROOT/'blind.json',z,create)
    result=dict(code=code(*PROGS),choice=chosen()[1],sources=deps,training=up,labels=src,
                outline=sha(OUT/'SHORTCUTS.md'),lengths=width,blind=sig)
    print('Feature counts',width,flush=True)
    return stamp(ROOT/'lock.json',result,create)


def forecasts():
    info,s=locked(ROOT/'lock.json')
    need(info['outline']==sha(OUT/'SHORTCUTS.md') and info['blind']==sha(ROOT/'blind.json')
         and info['choice']==chosen()[1],'Shortcut information changed')
    return read(ROOT/'blind.json'),info['lengths'],s


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(compute(p.parse_args().mode=='create'))
