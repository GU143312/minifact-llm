"""Compact timing and provenance evidence. A draw, a model input and a claim are different units."""
from argparse import ArgumentParser
from datetime import datetime
import math
import re

from direct_study.common import ROOT,read,require,sha
from evidence_study.annual_trial import same
from evidence_study.base import HERE,PUBLIC,RUN

STAGES = {'development':1058,'news':700,'contrast':720,'series':294,'checks':1537,
          'supplement':1664,'pieces':1954,'transformed':300,'revisions':1112,'indices':3452,
          'caution':1342}
SIGNALS = ('baseline','NLI','newer')
NOTES = {'history_draw':'audit/protocol.json','history_read':'audit/notes.lock.json',
         'history_link':'audit/joined.lock.json','news_draw':'reading/protocol.json',
         'news_read':'reading/raw/notes.lock.json','more_read':'reading/more/notes.lock.json',
         'more_link':'reading/joined.lock.json','pieces_draw':'quantities/pieces/materials.lock.json',
         'pieces_read':'quantities/pieces/marks.lock.json','joint':'quantities/checks/joint.lock.json',
         'preserve_plan':'quantities/supplement/preserve.plan.json',
         'preserve_check':'quantities/supplement/preserve.score.json','comparison_plan':'audit/unanimity.plan.json',
         'comparison_check':'audit/unanimity.lock.json','channels':'audit/channel.score.json',
         'scope':'quantities/scope/results.lock.json','pilot':'quick/lock.json',
         'basis_plan':'reading/basis.plan.json','basis_check':'reading/basis.score.json',
         'target_draw':'targets/plan.json','target_read':'targets/ratings.lock.json',
         'target_link':'targets/score.lock.json','pool_draw':'pool/plan.json','pool_read':'pool/ratings.lock.json',
         'pool_link':'pool/report.lock.json',
         'remaining_plan':'opportunity/plan.json','remaining_read':'opportunity/notes.lock.json',
         'remaining_score':'opportunity/score.lock.json',
         'default_draw':'default_read/plan.json','default_read':'default_read/notes.lock.json',
         'default_link':'default_read/score.lock.json',
         'requests':'quantities/requests/fields.lock.json','request_comparison':'quantities/requests/score.lock.json'}
META = PUBLIC/'runs.json'


def record(path):
    return dict(utc=read(path)['utc'],digest=sha(path))


def stage(name,n,model):
    folder = RUN/name
    setup,seal = [folder/(part+'.lock.json') for part in ('input','DC')]
    params,done = read(setup),read(seal)
    require(params['n']==n and params['model']==model and params['stage']==name
            and sha(setup)==done['stage'],'Input not sealed')
    block = {}
    for signal in SIGNALS:
        path = folder/signal/'lock.json'
        spec = read(path)
        require(spec['n']==n and spec['signal']==signal and spec['stage']==sha(setup)
                and done['seals'][signal]==sha(path),'Measurement not sealed')
        block[signal] = dict(**record(path),seconds=spec['seconds'])
    out = dict(n=n,start=record(setup),measurements=block,sealed=record(seal))
    if name=='development':
        out['choice'] = record(folder/'choice.lock.json')
    else:
        out.update(prediction=record(folder/'predictions.lock.json'),score=record(folder/'score.lock.json'))
    return out


def pins():
    specs = read(ROOT/'direct_study/models.json')
    return {k:{p:specs[key][p] for p in ('repo_id','revision')}
            for k,key in [('newer','q35_4'),('NLI','nli')]}


def load_local():
    from direct_study.predict import current_head,BUNDLE
    key = sha(BUNDLE)
    model = current_head()
    return dict(head=key,versions=model['versions'],baseline=model['config'],other=pins(),
                stages={name:stage(name,n,key) for name,n in STAGES.items()},
                notes={k:record(HERE/v) for k,v in NOTES.items()})


def digest(x):
    return isinstance(x,str) and re.fullmatch('[a-f0-9]{64}',x)


def chronological(*steps):
    moments = []
    for r in steps:
        dt = datetime.fromisoformat(r['utc'])
        require(digest(r['digest']) and dt.utcoffset() is not None,'Invalid timing record')
        moments.append(dt)
    require(all(x<y for x,y in zip(moments,moments[1:])),'Unexpected sequence of local seals')


def check(x):
    a,b = x['stages'],x['notes']
    require(set(a)==set(STAGES) and set(b)==set(NOTES) and digest(x['head']) and x['other']==pins(),
            'Stage or model roster mismatch')
    cfg = x['baseline']
    require(cfg['model_id']=='Qwen/Qwen2.5-3B-Instruct' and cfg['dtype']=='bfloat16' and
            cfg['model_revision']=='aa8e72537993ba99e69dfaafa59ed015b17504d1' and not cfg['do_sample']
            and cfg['sdpa_backend']=='MATH' and cfg['num_beams']==1 and cfg['seed']==42,'Baseline mismatch')
    require(x['versions']['baseline']['transformers']=='4.57.6' and
            x['versions']['NLI']['transformers']=='4.57.6' and x['versions']['Q4']==x['versions']['R4']
            and x['versions']['R4']['transformers']=='5.27.1','Library mismatch')
    for k,r in a.items():
        require(r['n']==STAGES[k] and set(r['measurements'])==set(SIGNALS),'Stage size changed')
        for m in r['measurements'].values():
            require(0<m['seconds']<86400 and math.isfinite(m['seconds']),'Invalid duration')
        last = [r['choice']] if k=='development' else [r['prediction'],r['score']]
        chronological(r['start'],*(r['measurements'][s] for s in SIGNALS),r['sealed'],*last)
    for r in b.values():
        chronological(r)
    chronological(b['history_draw'],b['history_read'],b['history_link'],b['pilot'])
    chronological(a['development']['choice'],a['news']['start'],a['news']['score'],a['supplement']['start'])
    chronological(a['checks']['start'],a['checks']['prediction'],a['series']['score'],a['checks']['score'],
                  b['joint'],b['preserve_plan'],a['supplement']['measurements']['NLI'],b['preserve_check'])
    chronological(a['series']['prediction'],a['series']['score'],a['transformed']['start'])
    chronological(a['supplement']['start'],b['news_draw'],b['news_read'],b['more_read'],
                  a['supplement']['prediction'],a['supplement']['score'],b['more_link'],b['channels'])
    chronological(b['more_read'],b['pieces_draw'],b['pieces_read'],a['pieces']['start'])
    chronological(b['more_link'],b['target_draw'],b['target_read'],b['target_link'])
    chronological(b['target_link'],b['pool_draw'],b['pool_read'],b['pool_link'])
    chronological(b['target_link'],b['remaining_plan'],b['remaining_read'],b['remaining_score'])
    chronological(b['pool_link'],a['revisions']['start'],a['revisions']['prediction'],a['revisions']['score'])
    chronological(a['pieces']['score'],a['indices']['start'],a['indices']['prediction'],a['indices']['score'])
    chronological(a['revisions']['score'],a['caution']['start'],a['caution']['prediction'],a['caution']['score'])
    chronological(a['indices']['score'],b['default_draw'],b['default_read'],b['default_link'])
    chronological(b['requests'],b['request_comparison'])
    chronological(b['basis_plan'],a['supplement']['prediction'],b['basis_check'])
    chronological(b['comparison_plan'],a['supplement']['prediction'],b['comparison_check'])
    return dict(inputs=sum(r['n'] for r in a.values()),
                seconds={k:round(math.fsum(r['measurements'][k]['seconds'] for r in a.values()),3)
                         for k in SIGNALS})


def run(mode):
    data = read(META) if mode=='public' else load_local()
    summary = check(data)
    return dict(**summary,digest=same(META,data,mode=='build'))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['build','verify','public'])
    print(run(cli.parse_args().mode))
