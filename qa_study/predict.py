"""Local optional comparison for user-supplied QA. The primary verifier still defaults to D."""
from argparse import ArgumentParser
import os
from pathlib import Path
import subprocess
import sys
import numpy as np

from direct_study.common import HOME,ROOT,object_sha,put,read,require,sha,write_new
from direct_study.learner import predict
from direct_study.predict import BUNDLE,ENV5,current_head,normalize,single
from direct_study.readings import decode_vector
from qa_study.base import DEV,HERE
from qa_study.develop import selected_head
from qa_study.rules import CORE,ablated,combine,features,prediction

STEPS = ('baseline','NLI','newer')


def expand(rows,need):
    numbered = [dict(r,id=f'full-{i}') for i,r in enumerate(rows)]
    extra = [dict(r,id=f'empty-{i}',evidence=[]) for i,r in enumerate(rows)] if need else []
    return numbered+extra


def matrices(readings,width,nli=None):
    dense = []
    for i,line in enumerate(readings):
        base = line['Q4']['scores']+line['R4']['scores']
        if nli is not None:
            base = base+nli[i]['scores']
        dense.append(base)
    blocks = {k:np.array([decode_vector(v[k]['vector'],width) for v in readings],dtype='float64') for k in CORE}
    return {'scores':np.array(dense,dtype='float64'),**blocks}


def respond(rows,outputs,old,cfg):
    ids = [r['id'] for r in rows]
    name = cfg['winner']
    need = ablated(name)
    require(set(outputs)==set(STEPS) and all([x['id'] for x in outputs[k]]==ids for k in STEPS[:2])
            and [x['id'] for x in outputs['newer']]==[r['id'] for r in expand(rows,need)],
            'Signals refer to different news')
    n = len(rows)
    width = len(old['model']['normalization']['Q4']['mean'])
    full = matrices(outputs['newer'][:n],width,outputs['NLI'])
    gap = matrices(outputs['newer'][n:],width) if need else None
    z = dict(C=predict(full,old['model']))
    d = [r['verdict'] for r in outputs['baseline']]
    c = prediction('C',z,d)
    if name:
        for k,model in cfg['model'].items():
            z[k] = predict(features(full,gap,k),model)
        h = prediction(name,z,d)
        zh = combine(name,z)
    result = []
    for i,sid in enumerate(ids):
        r = dict(id=sid,D=d[i],C=c[i],c_score=float(z['C'][i]),nli_deferred=outputs['NLI'][i]['deferred'])
        if name:
            r.update(H=h[i],h_score=float(zh[i]))
        result.append(r)
    return result


def compare_file(path,dest,worker=None):
    rows = normalize(read(path))
    old,cfg = current_head(),selected_head()
    signature = dict(c=sha(BUNDLE),h=sha(DEV/'choice.json'),rows=object_sha(rows),
                     runner=sha(Path(__file__)),reader=sha(ROOT/'direct_study/predict.py'))
    folder = HERE/'local_predictions'/object_sha(signature)
    if worker:
        require(worker in STEPS,'Unknown model')
        subset = expand(rows,ablated(cfg['winner'])) if worker=='newer' else rows
        records = list(single(worker,subset,old,folder))
        put(folder/(worker+'.json'),dict(signature=signature,records=records,digest=object_sha(records)))
        return
    require(dest is not None and not dest.exists(),'Use a new path for --output')
    outputs = {}
    for name in STEPS:
        out = folder/(name+'.json')
        if not out.exists():
            env = {**os.environ,'HF_HUB_OFFLINE':'1','HF_HUB_DISABLE_PROGRESS_BARS':'1',
                   'HF_HOME':str(HOME/'hf-home'),'TEMP':str(HOME/'tmp'),'TMP':str(HOME/'tmp'),
                   'PYTHONPATH':str(ENV5) if name=='newer' else ''}
            subprocess.run([sys.executable,'-X','utf8','-m','qa_study.predict','--worker',name,
                            '--input',str(path)],cwd=ROOT,env=env,check=True)
        cache = read(out)
        require(cache['signature']==signature and object_sha(cache['records'])==cache['digest'],
                'Runtime receipt or data changed')
        outputs[name] = cache['records']
    write_new(dest,dict(status='research_only',probabilities=False,qa_method=cfg['winner'],
                        evidence_removed_diagnostic=cfg['requires_blank'],binding=signature,
                        predictions=respond(rows,outputs,old,cfg)))
    print('Completed',len(rows),'local QA comparisons')


if __name__=='__main__':
    arg = ArgumentParser()
    arg.add_argument('--input',required=True,type=Path)
    arg.add_argument('--output',type=Path)
    arg.add_argument('--worker',choices=STEPS)
    args = arg.parse_args()
    compare_file(args.input.resolve(),args.output.resolve() if args.output else None,args.worker)
