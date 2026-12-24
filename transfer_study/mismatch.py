"""Development-only mismatched-evidence diagnostic. Reuse the prior control and fixed choice."""
import argparse
from collections import Counter

import numpy as np

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,read,require,sha,put
from direct_study.contest import align
from direct_study.features import basic,margins
from direct_study.readings import decode_vector
from direct_study.swap import HERE as SWAP,spec as original
from transfer_study.base import HERE,PREVIOUS,REPORT,ORIGINAL,CURRENT,old_lock
from transfer_study.develop import winner
from transfer_study.readers import measure_group
from transfer_study.signals import Matrix

STAGE = 'mismatch'
DEST = HERE/STAGE


def registration(create=False):
    choice = winner()
    reg,rows,donors = original()
    needed = [k for k in CURRENT if k in choice['needs']]
    spec = dict(stage='dev',code=bind(['transfer_study/mismatch.py','docs/TRANSFER_EVALUATION.md']),
                choice=sha(HERE/'winner.json'),old=sha(SWAP/'predictions.json'),swap=reg,
                readers=needed,eligible=False)
    return stamp(DEST/'registration.json',spec,create),rows,donors,needed


def reconstruct(lock,rows,needed):
    m = Matrix(rows)
    reg = read(DEST/'registration.json')['swap']
    for name in ['D','NLI',*ORIGINAL]:
        value = read(SWAP/(name+'.json'))
        stored = value['outputs']
        require(value['registration']==reg and list(stored)==m.ids,'Wrong control journal')
        if name=='D':
            m.values[name]=[dict(pred=v) for v in stored.values()]
        elif name=='NLI':
            m.values[name]=[basic(name,r,stored[r['id']]) for r in rows]
        else:
            values,vectors = [],[]
            dim = read(PREVIOUS/'dev'/name/'session.json')['hidden_size']
            for sid,expected in stored.items():
                file = SWAP/name/(sid+'.json')
                require(sha(file)==expected,'Changed prior predictions')
                data = read(file)
                values.append(dict(scores=margins(data['lp'])))
                vectors.append(decode_vector(data['hidden_f32'],dim))
            m.values[name] = values
            m.hidden[name] = np.asarray(vectors,dtype='float64')
    m.extend(STAGE,needed,rows,lock)
    return m


def summarize(ids,donors,panels,truth,answers):
    key = dict(zip(ids,truth))
    counts = {}
    for method,values in answers.items():
        require(len(ids)==len(values)==len(donors)==len(key)==len(panels),'Unpaired mismatch counts')
        counts[method] = {}
        for source in ('av','liar'):
            totals = Counter()
            for sid,domain,v in zip(ids,panels,values):
                if domain==source:
                    totals['n'] += 1
                    totals['explicit'] += int(v in (T,F))
                    totals['unknown'] += int(v==U)
                    totals['invalid'] += int(v is None)
                    if key[sid]!=key[donors[sid]]:
                        totals['opposite'] += 1
                        totals['follow_source'] += int(v==key[sid])
                        totals['follow_donor'] += int(v==key[donors[sid]])
                        totals['undecided_opposite'] += int(v not in (T,F))
            counts[method][source] = dict(totals)
    return counts


def report():
    lock,rows,donors,needed = registration()
    m = reconstruct(lock,rows,needed)
    prior = read(SWAP/'predictions.json')
    choice = winner()
    d = m.verdict('D')
    c,z = m.frozen(old_lock())
    require(d==prior['D'] and c==prior['candidate'] and z.tolist()==prior['score'],
            'Changed original mismatch')
    s,w = m.challenger(choice)
    output = dict(D=d,C=c,S=s)
    commit = stamp(DEST/'predictions.json',dict(method=lock,decisions=output,score=w.tolist()),True)
    counts = summarize(m.ids,donors,*align('dev',m.ids),output)
    source = read(SWAP/'registration.json')
    require(source['donors']==donors,'Donors changed')
    result = dict(selection=False,registered=read(DEST/'registration.json')['utc'],commit=commit,
                  winner=choice['winner'],n=len(m.ids),counts=counts)
    put(REPORT/'mismatch.json',result)
    print({k:[v[g]['explicit'] for g in ('av','liar')] for k,v in counts.items()})


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','run','score'))
    flag = p.parse_args().mode
    if flag=='register':
        print(registration(True)[0])
    elif flag=='run':
        lock,packets,_,names = registration()
        if names:
            measure_group([(STAGE,names,lock,packets)])
    else:
        report()
