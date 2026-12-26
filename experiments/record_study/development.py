"""Describe the already locked development choice without altering it."""
from argparse import ArgumentParser
from collections import Counter
from .core import RUN,OUT,code,keyed,locked,need,read,save,sha,stamp
from . import decision as d
from .cohort import get
from .inputs import links
from .signals import load
from .heads import HERE as HEAD
from .transfer import FOLDER
from .select import MODES


def fit_profile():
    gold,s=get('fit',True)
    ref=keyed(gold)
    _,rows,p=load('fit')
    by=keyed(rows)
    route,bound=links('fit')
    out={}
    for v in MODES:
        out[v]={}
        for k in ('direct','match'):
            answers={t['id']:by[t['views'][v]][k] for t in route}
            out[v][k]=d.count(ref,answers)
    summary={}
    for group in ('statement','materials'):
        info=read(HEAD/group/'head.json')
        summary[group]={k:{j:f['oof_brier'] for j,f in z.items()} for k,z in info.items()}
    return dict(native=out,oof_brier=summary),dict(sample=s,signals=p,reading=bound)


def run(create):
    winner,proof=d.chosen()
    dev=read(d.HERE/'calibrations.json')
    blind,sig=d.blind('cal')
    rows=keyed(get('cal',True)[0])
    raw={}
    for mode in MODES:
        base={}
        for k in (*d.RAW,*d.EVALUATORS,'X'):
            base[k]=d.count(rows,{i:z[mode]['verdict'][k] for i,z in blind.items()})
        need(all(base[k]==dev['raw'][mode][k] for k in d.RAW),'Different development baseline')
        raw[mode]=base
    need(raw['aligned']['X']==dev['winner']['counts'],'Selection bypass')
    profile,up=fit_profile()
    fit,train=locked(FOLDER/'end.json')
    hist=read(FOLDER/'history.json')
    costs=[]
    for i in range(1,4):
        losses=[v['loss'] for v in hist if v['epoch']==i]
        need(len(losses)==90,'Transfer epochs')
        costs.append(round(sum(losses)/len(losses),6))
    training={k:fit[k] for k in ('subset','total','n','truncated','parameters','seconds','peak')}
    training['losses']=costs
    curves,curve=locked(RUN/'diagnosis'/'curve.json')
    need(sha(OUT/'curve.json')==curves['data'],'Development plot changed')
    table=save(OUT/'development.json',dict(fit=profile,cal=raw,training=training),create)
    grid=save(OUT/'selection.json',dev,create)
    return stamp(RUN/'exports'/'development.json',dict(code=code('development.py','decision.py',
                'heads.py','signals.py','transfer.py'),model=proof,cal=sig,fit=up,
                transfer=train,curve=curve,grid=grid,report=table),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['create','verify'])
    print(run(cli.parse_args().mode=='create'))
