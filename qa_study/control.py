"""Old QA only. How often does replacing the evidence force reconsideration?"""
from argparse import ArgumentParser
from collections import Counter

from direct_study.common import F,T,U,object_sha,put,read,require,sha
from direct_study.learner import predict
from qa_study.base import DEV,REPORT
from qa_study.rules import prediction
from transfer_study.base import REPORT as PRIOR

METHODS = ('D','C','W')


def summarize(rows):
    """Only real answers have ground truth. Count movement, never score a mismatched input."""
    result = {}
    for k in METHODS:
        before,after = [r[k][0] for r in rows],[r[k][1] for r in rows]
        opposite = [r for r in rows if r['original']!=r['donor']]
        result[k] = dict(n=len(rows),changed=sum(x!=y for x,y in zip(before,after)),
            binary_flip=sum({x,y}=={T,F} for x,y in zip(before,after)),
            explicit_before=sum(x in (T,F) for x in before),
            explicit_after=sum(x in (T,F) for x in after),
            opposite=len(opposite),
            source=sum(r[k][1]==r['original'] for r in opposite),
            donor=sum(r[k][1]==r['donor'] for r in opposite),
            undecided=sum(r[k][1] not in (T,F) for r in opposite))
    return result


def replay():
    data = read(REPORT/'substitution.json')
    rows = data['observations']
    known = read(REPORT/'development.json')
    prior = read(PRIOR/'mismatch.json')
    require(data['selection'] is False and data['stage']=='dev' and data['choice']==known['choice']
            and known['winner']=='W' and data['earlier']==sha(PRIOR/'mismatch.json')
            and len(rows)==56 and data['counts']==summarize(rows),'Control binding changed')
    for field in ('original','donor'):
        require(Counter(r[field] for r in rows)=={T:28,F:28},'Original QA labels changed')
    for k in METHODS:
        require(all(set(r)=={'original','donor',*METHODS} and len(r[k])==2 and
                    all(v in (T,F,U,None) for v in r[k]) for r in rows),'Malformed result')
        s = data['counts'][k]
        require(s['explicit_before']==known['metrics']['dev'][k]['decided'] and
                sum(r[k][0]==r['original'] for r in rows)==known['metrics']['dev'][k]['correct'],
                'Intact results differ')
        if k in ('D','C'):
            old = prior['counts'][k]['av']
            require(s['explicit_after']==old['explicit'] and s['opposite']==old['opposite'] and
                    s['source']==old['follow_source'] and s['donor']==old['follow_donor'],
                    'Substituted results differ')
    return data['counts']


def write():
    from qa_study.develop import opened,selected_head
    from transfer_study.base import old_lock
    from transfer_study.mismatch import SWAP,reconstruct,registration

    head = selected_head()
    require(head['winner']=='W','Post-selection diagnostic for W only')
    lock,swapped,donors,needed = registration()
    matrix = reconstruct(lock,swapped,needed)
    previous = read(SWAP/'predictions.json')
    d = matrix.verdict('D')
    c,z = matrix.frozen(old_lock())
    require(d==previous['D'] and c==previous['candidate'] and z.tolist()==previous['score'],
            'Cannot reconstruct previous control')
    intact,ix,(_,truth) = opened('dev')
    labels = dict(zip(matrix.ids,truth))
    dev = read(DEV/'predictions.json')['dev']
    ids = [r['id'] for r in intact]
    require(dev['ids']==ids==[matrix.ids[i] for i in ix] and
            {donors[i] for i in ids}==set(ids) and all(donors[i]!=i for i in ids),
            'Same news and one other QA per claim required')
    blocks = {k:v[ix] for k,v in matrix.blocks('old').items()}
    w = prediction('W',{'W':predict(blocks,head['model']['W'])},[d[i] for i in ix])
    rows = [dict(original=truth[i],donor=labels[donors[ids[j]]],
                 D=[dev['D'][j],d[i]],C=[dev['predictions']['C'][j],c[i]],
                 W=[dev['predictions']['W'][j],w[j]]) for j,i in enumerate(ix)]
    rows.sort(key=object_sha)
    put(REPORT/'substitution.json',dict(stage='dev',selection=False,choice=sha(DEV/'choice.json'),
        earlier=sha(PRIOR/'mismatch.json'),observations=rows,counts=summarize(rows)))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=('write','replay'))
    if p.parse_args().mode=='write':
        write()
    print(replay())
