"""Opt-in local experimental comparison on new user-supplied packets. Production defaults are untouched."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from direct_study.common import BASE, HOME, QUESTION, ROOT, check_packet, object_sha, read, require, sha, write_new
from direct_study.learner import decide, predict
from direct_study.features import basic, margins
from direct_study.readings import decode_vector, encode, label_ids, measure, prompt, validate_features

ENV5 = HOME/'dependencies/direct-transformers5'
BUNDLE = BASE/'delivery/linear_head.json'


def normalize(records):
    require(isinstance(records,list) and records, 'Expected a nonempty list of news packets')
    result = []
    for r in records:
        require(isinstance(r,dict) and {'id','text','evidence'} <= set(r) <= {'id','text','context','evidence'},
                'Expected id, text, evidence and optional context')
        evidence = r.get('evidence')
        require(isinstance(evidence,list) and evidence,'At least one evidence item is required')
        items = [dict(question=QUESTION,answer=t) if isinstance(t,str) else t for t in evidence]
        x = dict(id=r['id'],text=r['text'],context=r.get('context',{}),evidence=items)
        require(isinstance(x['id'],str) and x['id'].strip() and isinstance(x['text'],str) and
                isinstance(x['context'],dict) and all(v is None or isinstance(v,str) for v in x['context'].values())
                and all(isinstance(e,dict) for e in items), 'Bad item types')
        check_packet(x)
        require(not any(t in str(x) for t in ('<|im_start|>','<|im_end|>','<|endoftext|>')),
                'Chat delimiter in untrusted content')
        result.append(x)
    require(len({r['id'] for r in result})==len(result),'Duplicate ID')
    return result


def export_head():
    from direct_study.finalize import choice
    from direct_study.common import put
    selected = choice()
    require(selected['winner']=='Q4+R4+NLI_state/fallback', 'Unsupported estimator')
    specs = {s:read(BASE/(s+'.json')) for s in ('Q4','R4','NLI','baseline')}
    bundle = dict(winner=selected['winner'],plan=selected['plan'],model=selected['model'],
                  choice=sha(BASE/'choice.json'), config=specs['baseline']['model'],
                  baseline_hashes=specs['baseline']['snapshot'],
                  versions={s:specs[s]['packages'] for s in specs},
                  measurements={s:sha(ROOT/'direct_study'/s) for s in
                                ('readings.py','reader.py','learner.py','features.py','entailment.py','models.json')})
    print('Locked local head',put(BUNDLE,bundle))


def current_head():
    bundle = read(BUNDLE)
    locked = read(BASE/'choice.json')
    require(bundle['choice']==sha(BASE/'choice.json') and bundle['model']==locked['model']
            and bundle['plan']==locked['plan'] and bundle['winner']==locked['winner']
            and bundle['baseline_hashes']==read(BASE/'baseline.json')['snapshot']
            and bundle['config']==read(BASE/'baseline.json')['model'] and
            all(sha(ROOT/'direct_study'/k)==v for k,v in bundle['measurements'].items()),'Head or code drift')
    return bundle


def single(name, rows, bundle, work):
    from importlib.metadata import version
    source = 'Q4' if name=='newer' else name
    require(all(version(p)==v for p,v in bundle['versions'][source].items()),'Environment drift')
    if name=='NLI':
        from direct_study.entailment import features,pairs
        from grounded_validation.nli import NliBackend
        e = NliBackend('large')
        for r in rows:
            val = features([e.predict(*u) for u in pairs(r)])
            yield dict(id=r['id'],scores=basic('NLI',r,val)['scores'],deferred=val['deferred'])
    elif name=='baseline':
        from accuracy_backend import decision_from_generation
        from accuracy_study.design import request
        from next_eval.backend import EvaluationBackend
        from model_format_runtime import CACHE
        from relation_study import snapshot_hashes
        from runtime_sdpa_math import load
        cfg = bundle['config']
        require(snapshot_hashes(CACHE,cfg)==bundle['baseline_hashes'],'Baseline weights changed')
        with load(cfg,work/'offload') as (engine,ex,torch):
            backend = EvaluationBackend(engine)
            for r in rows:
                system,body = request(r,'D')
                generation = backend.generate(system,body,'decision')
                yield dict(id=r['id'],verdict=decision_from_generation(generation)['verdict'])
    else:
        from direct_study.reader import launch,MODELS,spec_for,state,EXPECTED_STATE
        family = MODELS['Q4']
        spec = dict(family=family,checkpoint=spec_for(family))
        with launch(spec) as (engine,ex,torch):
            tok = engine.tokenizer
            require(state(engine,torch)==EXPECTED_STATE,'Precision drift')
            meta = dict(label_ids=label_ids(tok),hidden_size=engine.model.config.hidden_size)
            for row in rows:
                entry = {'id':row['id']}
                for s in ('Q4','R4'):
                    value = measure(engine,torch,encode(tok,prompt(row,s),family),meta)
                    validate_features(value,meta)
                    entry[s] = dict(scores=margins(value['lp']),vector=value['hidden_f32'])
                yield entry


def combine(rows, outputs, head):
    import numpy as np
    ids = [r['id'] for r in rows]
    require(set(outputs)=={'baseline','NLI','newer'} and
            all([r['id'] for r in group]==ids for group in outputs.values()),'Different rows across models')
    vals = outputs['newer']
    nli = outputs['NLI']
    matrix = {}
    matrix['scores'] = np.asarray([v['Q4']['scores']+v['R4']['scores']+n['scores'] for v,n in zip(vals,nli)])
    for name in ('Q4','R4'):
        width = len(head['model']['normalization'][name]['mean'])
        matrix[name] = np.vstack([decode_vector(v[name]['vector'],width) for v in vals]).astype('float64')
    scores = predict(matrix,head['model'])
    d = [r['verdict'] for r in outputs['baseline']]
    cut = head['plan']['decision']
    verdicts = decide(scores,d,cut['policy'],cut['lower'],cut['upper'])
    return [dict(id=sid,baseline=a,experimental=v,score=float(z),fallback=bool(cut['lower']<z<=cut['upper']),
                 deferred_nli_pairs=u['deferred']) for sid,a,v,z,u in zip(ids,d,verdicts,scores,nli)]


def compare_file(path,dest):
    head = current_head()
    rows = normalize(read(path))
    require(not dest.exists(),'Choose a new output file')
    root = BASE/'local_predictions'/object_sha(rows)
    req = dict(head=sha(BUNDLE),packets=object_sha(rows),runner=sha(Path(__file__)))
    outputs = {}
    for name in ('NLI','newer','baseline'):
        env = {**os.environ,'HF_HUB_OFFLINE':'1','HF_HUB_DISABLE_PROGRESS_BARS':'1',
               'HF_HOME':str(HOME/'hf-home'),'TEMP':str(HOME/'tmp'),'TMP':str(HOME/'tmp'),
               'PYTHONPATH':str(ENV5) if name=='newer' else ''}
        file = root/(name+'.json')
        if not file.exists():
            subprocess.run([sys.executable,'-X','utf8','-m','direct_study.predict','--input',str(path),
                            '--worker',name],check=True,cwd=ROOT,env=env)
        output = read(file)
        require(output['binding']==req,'Cached comparison changed')
        outputs[name] = output['rows']
    result = dict(status='research_only',method=head['winner'],head_sha256=sha(BUNDLE),
                  score_is_probability=False,predictions=combine(rows,outputs,head))
    write_new(dest,result)
    print('Saved',len(rows),'local comparisons',dest)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--export-head',action='store_true')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--worker',choices=('baseline','newer','NLI'),help=argparse.SUPPRESS)
    a = parser.parse_args()
    if a.export_head:
        export_head()
    elif a.worker and a.input:
        raw = normalize(read(a.input))
        folder = BASE/'local_predictions'/object_sha(raw)
        binding = dict(head=sha(BUNDLE),packets=object_sha(raw),runner=sha(Path(__file__)))
        write_new(folder/(a.worker+'.json'),dict(binding=binding,rows=list(single(a.worker,raw,current_head(),folder))))
    elif a.input and a.output:
        compare_file(a.input.resolve(),a.output.resolve())
    else:
        parser.error('--input and --output are required')
