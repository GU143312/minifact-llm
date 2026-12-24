"""Decompose benchmark correctness using two fixed, fallible readings of the available material."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,ROOT,read,require,sha
from evidence_study.annual_trial import same
from evidence_study.base import HERE,PUBLIC
from evidence_study.paired_reading import ROWS,PAIR,PRIOR,combine

PAPER = 'docs/EVIDENCE_BASIS.md'
PLAN = 'b939aa16e8524f42ab717d0df8116a03a351a14015f30454e48c071bb795b619'
DIR = HERE/'reading'
METRICS = PUBLIC/'basis_metrics.json'
CLASSES = ('aligned','opposite','insufficient','ambiguous')
TARGET = {T:'S',F:'R'}


def category(truth,mark):
    require(truth in TARGET and mark in ('S','R','I','A'),'Invalid reference')
    return 'aligned' if TARGET[truth]==mark else {'I':'insufficient','A':'ambiguous'}.get(mark,'opposite')


def tally(rows):
    counts = Counter(x['relation'] for x in rows)
    return {k:counts[k] for k in CLASSES}


def answers(rows,label):
    return dict(n=len(rows),correct=sum(r['out'][label]==r['truth'] for r in rows),
                supported=sum(r['out'][label]==T for r in rows),refuted=sum(r['out'][label]==F for r in rows),
                unknown=sum(r['out'][label]==U for r in rows),invalid=sum(r['out'][label] is None for r in rows),
                strict=sum(r['out'][label]==T and r['truth']==F for r in rows),
                missed=sum(r['out'][label]!=F and r['truth']==F for r in rows),
                fp=sum(r['out'][label]==F and r['truth']==T for r in rows))


def table(entries,after=False):
    rows = [dict(truth=r['truth'],relation=category(r['truth'],r['end' if after else 'before']),
                 out=({x:r['outputs'][x]['full'] for x in 'DC'} if after else r['results'])) for r in entries]
    models = {}
    for k in 'DC' if after else 'DCPMLAVGB':
        correct = tally([r for r in rows if r['truth']==r['out'][k]])
        alarms = tally([r for r in rows if r['truth']==T and r['out'][k]==F])
        all_data = answers(rows,k)
        evidence = answers([r for r in rows if r['relation']=='aligned'],k)
        require(sum(correct.values())==all_data['correct'] and sum(alarms.values())==all_data['fp'] and
                evidence['correct']==correct['aligned'],'Partition does not match predictions')
        models[k] = dict(counts=all_data,correct_by_basis=correct,rejected_by_basis=alarms,aligned=evidence)
    s = tally(rows)
    return dict(n=len(rows),basis=s,methods=models)


def section(rows):
    raw,more = table(rows),table(rows,True)
    def changed(row):
        target = TARGET[row['truth']]
        return int(row['end']==target)-int(row['before']==target)
    new = [r for r in rows if changed(r)>0]
    lost = sum(changed(r)<0 for r in rows)
    require(raw['basis']['aligned']+len(new)-lost==more['basis']['aligned'],'Wrong change counts')
    return dict(n=len(rows),raw=raw,full=more,gained=len(new),lost=lost,
                gained_citing_added=sum(r['cites_new'] for r in new))


def gap(section):
    # Smallest integer strictly above four fifths, even for nonmultiples of five.
    need = (4*section['n'])//5+1
    def deficit(k):
        x = section[k]['basis']
        return dict(required=need,remaining=max(0,need-x['aligned']),
                    forgiving_ambiguity=max(0,need-x['aligned']-x['ambiguous']))
    return {k:deficit(k) for k in ['raw','full']}


def headline(rows):
    x = section(rows)
    return {**x,'conditional_gap':gap(x)}


def summary(annotations,news,supplement):
    rows = combine(annotations,news,supplement)
    return dict(human=0,all=headline(rows),by_label={
                  k:section([r for r in rows if r['truth']==y]) for k,y in [('T',T),('F',F)]},
                by_initial_question={k:section([r for r in rows if r['point'] in k])
                                     for k in ('N','U','Y','NUY','GCQLED')},
                sensitivity={k:headline([r for r in rows if not any(r[f] for f in fields)])
                 for k,fields in [('language',['language_flag']),('cue',['possible_cue']),
                                  ('both',['possible_cue','language_flag'])]})


def ready(create=False):
    require(sha(ROOT/PAPER)==PLAN,'Question changed')
    return stamp(DIR/'basis.plan.json',dict(code=bind([PAPER,'evidence_study/basis.py',
            'evidence_study/paired_reading.py']),readings=sha(DIR/'more/notes.lock.json'),news=sha(PRIOR)),create)


def replay_public(create=False):
    return same(METRICS,summary(read(ROWS),read(PRIOR),read(PAIR)),create)


def release(create=False):
    return stamp(DIR/'basis.score.json',dict(before=ready(),reading=sha(DIR/'joined.lock.json'),
                 refs=[sha(p) for p in (ROWS,PAIR)],score=replay_public(create)),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['ready','release','verify','public'])
    mode=cli.parse_args().mode
    if mode=='public':
        print(replay_public())
    else:
        print(ready(True) if mode=='ready' else release(mode=='release'))
