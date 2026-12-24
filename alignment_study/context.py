"""Matched, document-preserving topical decoys. Keep statements and material in the private store."""
from argparse import ArgumentParser
from collections import Counter
import math

import numpy as np

from direct_study.boundary import bind, stamp
from direct_study.overlap import terms
from . import readback
from .shared import PREP, RUN, order, packet, require, read, key, inputs, sha, check, seal_inputs

PHASE = 'context_test'
FOLDER = RUN/'context'
PLACEHOLDER = 'No contextual information accompanies this statement.'
FILES = ['docs/ALIGNMENT_CONTEXT.md', 'alignment_study/context.py', 'alignment_study/shared.py',
         'alignment_study/readback.py', 'direct_study/overlap.py']


def permutation(cost):
    """Minimum-cost one-to-one assignment by shortest augmenting paths with dual certificate."""
    a = np.asarray(cost, dtype=np.int64)
    n = len(a)
    require(a.shape == (n,n) and n > 0 and np.max(np.abs(a)) < (1<<50), 'Square bounded integer costs required')
    u = np.zeros(n+1, dtype=np.int64)
    v = np.zeros(n+1, dtype=np.int64)
    p = np.zeros(n+1, dtype=np.int64)
    for k in range(1,n+1):
        p[0] = k
        used = np.zeros(n+1,dtype=bool)
        distances = np.full(n+1,1<<60,dtype=np.int64)
        prior = np.zeros(n+1,dtype=np.int64)
        j = 0
        while p[j]:
            used[j] = True
            i = p[j]
            cols = np.flatnonzero(~used)
            reduced = a[i-1,cols-1]-u[i]-v[cols]
            changed = reduced < distances[cols]
            distances[cols[changed]] = reduced[changed]
            prior[cols[changed]] = j
            j = cols[np.argmin(distances[cols])]
            delta = distances[j]
            u[p[used]] += delta
            v[used] -= delta
            distances[cols] -= delta
        while j:
            old = prior[j]
            p[j] = p[old]
            j = old
    result = np.argsort(p[1:])
    residual = a-u[1:,None]-v[None,1:]
    require(sorted(p[1:])==list(range(1,n+1)) and residual.min()>=0 and
            (residual[np.arange(n),result]==0).all(), 'Assignment lacks certificate')
    return result.tolist()


def match(docs):
    left = [terms(d['text']) for d in docs]
    right = [terms(' '.join(e['answer'] for e in d['evidence'])) for d in docs]
    n = len(left)
    require(n>1, 'Need another source')
    counts = Counter(w for v in right for w in v)
    def norm(w):
        return (1+math.log((n+1)/(counts[w]+1)))**2
    def weight(v):
        return math.fsum(norm(w) for w in sorted(v))
    def size(v):
        return math.sqrt(weight(v)) or 1.
    a,b = list(map(size,left)),list(map(size,right))
    cost = np.zeros((n,n),dtype=np.int64)
    scale = 10**6
    for i,x in enumerate(left):
        for j,y in enumerate(right):
            if i==j:
                cost[i,j]=(n+1)**2*scale
            elif x & y:
                cost[i,j]=-((n+1)*scale + round(scale*weight(x & y)/(a[i]*b[j])))
    assignment=permutation(cost)
    require(all(i!=j for i,j in enumerate(assignment)), 'Self assignment')
    return [(j,len(left[i]&right[j])) for i,j in enumerate(assignment)]


def make(create=False):
    by_id={x['id']:x for x in inputs('claims_test')}
    selected=sorted([(r['id'],r['doc']) for r in key('claims_test')['rows'] if not r['extra']],
                    key=lambda r:order('context',r[1]))
    originals=[by_id[k] for _,k in selected]
    matches=match(originals)
    queue, rows, corpus=[],[],{}
    chosen=set(read(readback.FOLDER/'links.json').values())
    for i, (j,n) in enumerate(matches):
        old=originals[i]
        refs=[e['answer'] for e in originals[j]['evidence']]
        same=packet(old['text'],refs)
        blank=packet(old['text'],[PLACEHOLDER])
        require(old['id']!=same['id'] and same['id']!=blank['id'], 'Repeated control')
        sid=selected[i][0]
        rows.append(dict(id=sid, original=old['id'],near=same['id'],blank=blank['id'],
            donor=selected[j][0],overlap=n, before=len(old['evidence']),after=len(refs)))
        for d in (same,blank):
            corpus[d['id']]=d
        if sid in chosen:
            queue.append(dict(id=sid,statement=old['text'],passages=refs))
    require(len(rows)==len(set(x['donor'] for x in rows))==304 and len(queue)==60 and len(corpus)==608,
            'Control count drift')
    queue.sort(key=lambda r:order('new-review',r['id']))
    sample=check(FOLDER/'queue.json',queue,create)
    link=seal_inputs(PHASE,[corpus[k] for k in sorted(corpus)],dict(rows=rows),create)
    stats=dict(shared=sum(r['overlap']>0 for r in rows),same_size=sum(r['before']==r['after'] for r in rows))
    print(stats,flush=True)
    return stamp(PREP/'context.lock.json',dict(sources=bind(FILES),choice=sha(RUN/'roles/choice.json'),
                origin=sha(PREP/'claims.lock.json'), prior=readback.complete(), selection=sample,
                counts=stats,stages={PHASE:link}),create)


def queue():
    receipt=read(PREP/'context.lock.json')
    require(receipt['sources']==bind(FILES) and receipt['selection']==sha(FOLDER/'queue.json'),
            'Changed masking')
    return read(FOLDER/'queue.json')


def inspect(first,last):
    for i,r in enumerate(queue()[first-1:last], first):
        print(i, r['statement'])
        for j,ref in enumerate(r['passages'],1):
            print(j,ref)


def record(first, items):
    data=queue()
    for i,(label,note) in enumerate(items,first):
        require(1<=i<=len(data) and label in readback.MAP and len(note.strip())>=8, 'Missing evidence note')
        stamp(FOLDER/'notes'/f'{i:02d}.json',dict(id=data[i-1]['id'],relation=readback.MAP[label],
            note=note,reviewer='single_agent'),True)


def complete(create=False):
    data=queue()
    notes=sorted((FOLDER/'notes').glob('*.json'))
    require(len(notes)==len(data), 'Complete all observations')
    for i,(row,file) in enumerate(zip(data,notes),1):
        r=read(file)
        require(file.stem==f'{i:02d}' and r['id']==row['id'] and r['relation'] in readback.MAP.values()
                and r['reviewer']=='single_agent' and len(r['note'].strip())>=8 and
                r['utc']>read(PREP/'context.lock.json')['utc'], 'Invalid recheck')
    print(Counter(read(p)['relation'] for p in notes))
    return stamp(FOLDER/'review.json',dict(data=sha(PREP/'context.lock.json'),
                 notes=[sha(p) for p in notes]),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('job',choices=['make','seal'])
    p.add_argument('--create',action='store_true')
    opt=p.parse_args()
    print((make if opt.job=='make' else complete)(opt.create))
