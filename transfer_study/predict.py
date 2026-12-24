"""Offline research-only D/C/S comparison. No posting or production default changes."""
from argparse import ArgumentParser
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from direct_study.common import HOME,ROOT,object_sha,put,read,require,sha,write_new
from direct_study.features import margins,direct
from direct_study.predict import BUNDLE,ENV5,current_head,normalize,single
from direct_study.readings import decode_vector
from transfer_study.base import ORIGINAL,CURRENT,HERE
from transfer_study.develop import winner
from transfer_study.signals import Matrix

WORKERS = ('baseline','NLI','newer')


def names(config):
    return [k for k in ORIGINAL+CURRENT if k in ORIGINAL or k in config['needs']]


def score(rows,outputs,prior,config,dim=2560):
    matrix = Matrix(rows)
    require(set(outputs)==set(WORKERS) and
            all([r['id'] for r in group]==matrix.ids for group in outputs.values()), 'Different cases')
    matrix.values['D'] = [dict(pred=r['verdict']) for r in outputs['baseline']]
    matrix.values['NLI'] = outputs['NLI']
    for name in names(config):
        data = [r[name] for r in outputs['newer']]
        matrix.hidden[name] = np.array([decode_vector(r['hidden_f32'],dim) for r in data],dtype='float64')
        matrix.values[name] = [dict(scores=margins(r['lp']),pred=direct(r['lp'])) for r in data]
    d,p,x = matrix.answers()
    c,z = matrix.frozen(prior)
    s,w = matrix.challenger(config)
    result = []
    for i,key in enumerate(matrix.ids):
        item = dict(id=key,baseline=d[i],previous=c[i],challenger=s[i],previous_score=float(z[i]),
                    challenger_score=float(w[i]),nli_deferred=outputs['NLI'][i]['deferred'])
        if 'P' in matrix.values and 'X' in matrix.values:
            item.update(support_question=p[i],conflict_question=x[i])
        result.append(item)
    return result


def read4(rows,config):
    from direct_study.reader import (EXPECTED_STATE,encode,launch,label_ids,measure,registration,state,
                                     validate_features)
    from transfer_study.readers import project
    with launch(registration('Q4')) as (engine,ex,torch):
        require(state(engine,torch)==EXPECTED_STATE,'Reader settings changed')
        tok = engine.tokenizer
        spec = dict(label_ids=label_ids(tok),hidden_size=engine.model.config.hidden_size)
        for r in rows:
            result = dict(id=r['id'])
            for name in names(config):
                tokens = encode(tok,project(r,name),'q35_4')
                entry = measure(engine,torch,tokens,spec)
                validate_features(entry,spec)
                result[name] = {k:entry[k] for k in ('hidden_f32','lp')}
            yield result


def compare(path,dest,worker=None):
    rows = normalize(read(path))
    old,config = current_head(),winner()
    signature = dict(rows=object_sha(rows),original=sha(BUNDLE),chosen=sha(HERE/'winner.json'),
                     runner=sha(Path(__file__)),helper=sha(ROOT/'direct_study/predict.py'))
    folder = HERE/'local_predictions'/object_sha(signature)
    if worker:
        require(worker in WORKERS,'Unknown worker')
        produce = read4(rows,config) if worker=='newer' else single(worker,rows,old,folder)
        values = list(produce)
        put(folder/(worker+'.json'),dict(binding=signature,records=values,digest=object_sha(values)))
        return
    require(dest is not None and not dest.exists(),'Specify a new output file')
    outputs = {}
    for name in WORKERS:
        target = folder/(name+'.json')
        if not target.exists():
            env = {**os.environ,'HF_HUB_OFFLINE':'1','HF_HUB_DISABLE_PROGRESS_BARS':'1',
                   'HF_HOME':str(HOME/'hf-home'),'TEMP':str(HOME/'tmp'),'TMP':str(HOME/'tmp'),
                   'PYTHONPATH':str(ENV5) if name=='newer' else ''}
            subprocess.run([sys.executable,'-X','utf8','-m','transfer_study.predict','--worker',name,
                            '--input',str(path)],env=env,check=True,cwd=ROOT)
        out = read(target)
        require(out['binding']==signature and out['digest']==object_sha(out['records']),'Worker drift')
        outputs[name]=out['records']
    write_new(dest,dict(status='research_only',method=config['winner'],scores_are_probabilities=False,
                        previous=old['winner'],head=signature['chosen'],predictions=score(rows,outputs,old,config)))
    print('Local comparisons',len(rows))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('--input',required=True,type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--worker',choices=WORKERS,help='internal worker')
    args = p.parse_args()
    compare(args.input.resolve(),args.output.resolve() if args.output else None,args.worker)
