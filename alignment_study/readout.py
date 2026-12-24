"""Post-hoc, within-statement audit of C. No new model, threshold, or proposed predictor."""
from argparse import ArgumentParser
from math import factorial
import numpy as np

from .shared import T, F, U, OUT, read, require, check, key

PATH = OUT / 'decisions/readout.json'
STATS = OUT / 'metrics/readout.json'
CODES = {T:'T', F:'F', U:'U'}
VIEWS = {'focus': ('full','key'), 'missing': ('gap','restored'),
         'overlap': ('near','main'), 'empty':('blank','main')}
PARTS = ('Q', 'J', 'P', 'D')
COLS = ([0,1,2,3], [4,5,10], [6,7,8,9])


def replace(a,b,mask):
    # Scores contain 4 language-model margins, 2 full-pair scores, 4 aggregate scores and a flag.
    require(mask in range(8) and a['scores'].shape == b['scores'].shape and
            a['scores'].shape[1]==11, 'Unexpected score layout')
    v=a['scores'].copy()
    for j, col in enumerate(COLS):
        if mask & (1<<j):
            v[:,col]=b['scores'][:,col]
    model=b if mask & 1 else a
    return dict(scores=v, Q4=model['Q4'], R4=model['R4'])


def exchange(left, right, xs, ys, head):
    from direct_study.learner import predict, decide
    require(len(xs)==len(ys)==len(left['scores'])>0, 'Different row counts')
    policy=head['plan']['decision']
    require(policy['policy']=='fallback' and policy['lower']==-0.05 and policy['upper']==0.2,
            'Decision rule changed')
    records = []
    for mask in range(8):
        s=predict(replace(left,right,mask),head['model'])
        for extra, endpoint in enumerate((xs,ys)):
            d=[x['baseline'] for x in endpoint]
            labels=decide(s,d,policy['policy'],policy['lower'],policy['upper'])
            if mask+extra*8 in (0,15):
                require(s.tolist()==[r['score'] for r in endpoint] and
                        labels==[r['experimental'] for r in endpoint], 'Endpoint score or label differs')
            records.append((mask+8*extra, labels))
    return [''.join(CODES[l[i]] for _,l in sorted(records)) for i in range(len(xs))]


def original(name, namespace):
    from .compare import measure, select
    from .outcomes import clean_id
    with select(name):
        docs, vals, saved, _ = measure.reconstruct(name)
    require(len(saved)==len(docs) and [x['id'] for x in docs]==[v['id'] for v in saved],
            'Misaligned source matrix')
    available={doc['id']:i for i,doc in enumerate(docs)}
    keys=key(name)['rows']
    for r in keys:
        if name=='focus_test':
            for view, k in r['cases'].items():
                namespace[view,r['id']] = name, available[k]
        elif name=='context_test':
            for v in ('near','blank'):
                namespace[v,clean_id(r['id'])] = name, available[r[v]]
        elif name=='claims_test' and not r['extra']:
            namespace['main',clean_id(r['id'])] = name, available[r['doc']]
    return vals, saved


def published():
    focus = read(OUT/'decisions/focus_test.json')['rows']
    news = [r for r in read(OUT/'decisions/context_test.json') if not r['extra']]
    require(len(focus)==96 and len(news)==304, 'Different trial sizes')
    return {'focus':focus, 'missing':focus, 'overlap':news, 'empty':news}


def compute():
    from direct_study.predict import current_head
    positions = {}
    stages={name:original(name,positions) for name in ('focus_test','claims_test','context_test')}
    head=current_head()
    out={}
    for name, rows in published().items():
        def data(view):
            ids=[positions[view,r['id']] for r in rows]
            require(len({a for a,b in ids})==1, 'Mixed feature origins')
            m,base=stages[ids[0][0]]
            ix=[k for _,k in ids]
            return {k:v[ix] for k,v in m.items()},[base[i] for i in ix]
        (a,xs),(b,ys) = [data(q) for q in VIEWS[name]]
        labels=exchange(a,b,xs,ys,head)
        def flags(v):
            require(set(v['scores'][:,10])<={0.,1.}, 'Non-Boolean joint indicator')
            return [bool(x) for x in v['scores'][:,10]]
        out[name]=[dict(id=r['id'], before=i, after=j, results=s)
                   for r,i,j,s in zip(rows,flags(a),flags(b),labels,strict=True)]
    return out


def shares(counts):
    """Marginal effects in exact twenty-fourths of one case, not probabilities."""
    require(len(counts)==16, 'Expected all possible settings')
    units = {}
    for j,keyname in enumerate(PARTS):
        total=0
        for mask in range(16):
            if mask & (1<<j):
                continue
            n = mask.bit_count()
            total += factorial(n)*factorial(3-n)*(counts[mask | (1<<j)]-counts[mask])
        units[keyname]=total
    require(sum(units.values())==24*(counts[-1]-counts[0]), 'Contribution sum error')
    return dict(before=counts[0], after=counts[-1], units24=units, all=counts)


def count(rows):
    require(rows, 'Empty contrast')
    def measure(letter):
        return shares([sum(r['results'][j]==(CODES[r['truth']] if letter=='same_label' else letter)
                           for r in rows) for j in range(16)])
    return dict(n=len(rows), before=sum(r['before'] for r in rows),
                after=sum(r['after'] for r in rows),
                **{k:measure(k) for k in ('same_label','T','F','U')})


def summarize(values, trials):
    require(set(values)==set(trials)==set(VIEWS),'Missing audit panel')
    output={}
    for name, rows in trials.items():
        by_id={r['id']:r for r in values[name]}
        require(len(rows)==len(values[name])==len(by_id) and set(by_id)=={r['id'] for r in rows},
                'Invalid audit IDs')
        sample=[]
        a,b=VIEWS[name]
        for x in rows:
            y=by_id[x['id']]
            code=y['results']
            require(set(y)=={'id','before','after','results'} and type(y['before']) is type(y['after']) is bool
                    and isinstance(code,str) and len(code)==16 and set(code)<=set('TFU')
                    and code[0]==CODES[x[a]['C']] and code[15]==CODES[x[b]['C']],
                    'Unreproducible decision')
            sample.append(dict(**y, truth=x['truth'], check=x.get('check')))
        groups={'all':sample, 'T':[r for r in sample if r['truth']==T], 'F':[r for r in sample if r['truth']==F]}
        if name=='focus':
            groups.update(deferred=[r for r in sample if r['before']], fitted=[r for r in sample if not r['before']])
        if name=='overlap':
            groups.update(insufficient=[r for r in sample if r['check']==U])
            for z in ('T','F'):
                groups['insufficient_'+z]=[r for r in groups['insufficient'] if CODES[r['truth']]==z]
        output[name]={k:count(q) for k,q in groups.items()}
    return output


def verify(create=False):
    return check(STATS,summarize(read(PATH),published()),create)


def collect(create=False):
    return check(PATH,compute(),create), verify(create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(collect(cli.parse_args().create))
