"""One candidate, one development grid and no label-dependent test parameters."""
import argparse
from collections import Counter
import itertools
import os
from .core import RUN,OUT,bind,metadata,sha,require,save,stamp,keyed,labels
from . import pools
from .signals import anchors,A_LOCK,A_FIT,D_FIT,C_LOCK,C_ANS
from .candidate import DIR,GATES,CUTS,BANDS,READERS,TRIALS,choose,fit
from .assessment import totals,caps
from .apply import observe,EXAMS

FILES=['grounding_study/'+x+'.py' for x in (
    'core','measure','signals','candidate','assessment','selection','apply','rank','views',
    'pools','complements','proof','quartets','controlled')]+[
    'direct_study/common.py','direct_study/learner.py','direct_study/predict.py',
    'direct_study/overlap.py','direct_study/metrics.py','accuracy_study/statistics.py',
    'evidence_study/measure.py']
PLANS=('EXPERIMENT','RETRIEVAL','NEWS_DESIGN','SEARCH_DESIGN','CONTROLS','CROSS_DESIGN')
SETS=('cross_dev','cross_test','numeric','speech')


def register(write):
    path=DIR/'plan.json'
    if write and not path.exists():
        require(all(not (RUN/'dc'/name/'baseline').exists() for name in (
            'fit','cal','article','search',*SETS)),'Inference already started')
    anchors()
    return stamp(path,dict(code=bind(FILES),
        plans={n:sha(OUT/(n+'.md')) for n in PLANS},
        pools={n:pools.plan(n)[1] for n in ('fit','cal','article','search')},
        sets={n+k:metadata(n+k)[1] for n in SETS for k in ('','_controls')},
        models=dict(archived=C_LOCK,labels=C_ANS,original=D_FIT,control=A_LOCK,fit=A_FIT),
        gates=list(GATES),cuts=list(CUTS),bands=list(BANDS),readers=list(READERS),
        others=list(TRIALS),primary='X',exams=list(EXAMS)),write)


def calibrate(index,ref,cal,dev,y):
    require(set(keyed(index))==set(ref) and
            Counter((v['panel'],v['truth']) for v in ref.values())==
            {('balanced','S'):48,('balanced','R'):48,('risk','R'):48},
            'Wrong calibration split')
    require(Counter(y.values())=={'S':216,'R':144,'U':72} and set(y)==set(dev),
            'Wrong direction calibration')
    splits={}
    limits={}
    for group in ['balanced','risk']:
        items=[r for r in index if ref[r['id']]['panel']==group]
        goal=[ref[r['id']]['truth'] for r in items]
        def get(r,k):
            return cal[r['cases'][k]]
        refs=[totals(goal,[get(r,k)['reference']['D'] for r in items]) for k in ('lex','focus')]
        splits[group]=(goal,[get(r,'focus') for r in items])
        limits[group]=dict(references=refs,cap=caps(refs))
    pool=[]
    for gate,cut,band in itertools.product(GATES,CUTS,BANDS):
        config=dict(gate=gate,cut=cut,band=band)
        loss=[]
        cells={}
        for group,(goal,vals) in splits.items():
            cur=totals(goal,[choose(r,config) for r in vals])
            cells[group]=cur
            # All five denominators are 48, so counts can be compared directly.
            loss.extend(max(0,cur[k]-limit) for k,limit in limits[group]['cap'].items())
        cross=totals(list(y.values()),[choose(dev[pid],config) for pid in y])
        lack=max(0,36-cross['confusion']['UU'])
        rank=[max(loss),sum(loss),lack,-cells['balanced']['correct'],-cross['correct'],
              abs(cut),band,GATES.index(gate),cut]
        pool.append(dict(config=config,max_excess=max(loss),total_excess=sum(loss),
                    within_caps=max(loss)==0,rank=rank,cross=cross,**cells))
    return sorted(pool,key=lambda r:r['rank']),limits


def freeze(write):
    require(os.environ.get('OPENBLAS_NUM_THREADS')=='1' and os.environ.get('OMP_NUM_THREADS')=='1',
            'Single threaded model fitting required')
    plan=register(False)
    if write and not (DIR/'selected.json').exists():
        require(all(not (RUN/'dc'/k/'baseline').exists() and
                    not (RUN/'predictions'/(k+'.json')).exists() for k in EXAMS),
                'Final measurement started before selection')
    fitted,trained=fit(plan,write)
    print('Fit',trained,flush=True)
    cal,cal_files=observe('cal',fitted)
    dev,dev_files=observe('cross_dev',fitted)
    flat=[dict(id=pid,value=r['truth'][k]) for r in labels('cross_dev')
          for k,pid in r['cases'].items()]
    y={k:r['value'] for k,r in keyed(flat).items()}
    grid,refs=calibrate(labels('cal'),keyed(pools.get('cal',True)),keyed(cal),keyed(dev),y)
    scored=save(DIR/'development.json',dict(cal=cal,dev=dev),write)
    digest=save(DIR/'grid.json',grid,write)
    report=stamp(DIR/'selected.json',dict(plan=plan,fit=trained,files={**cal_files,**dev_files},
        scores=scored,grid=digest,limits=refs,choice=grid[0]),write)
    print('Grid',len(grid),grid[0]['config'],'max excess',grid[0]['max_excess'],flush=True)
    return report


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('plan','check','freeze','verify'))
    arg=cli.parse_args().verb
    print(register(arg=='plan') if arg in ('plan','check') else freeze(arg=='freeze'),flush=True)
