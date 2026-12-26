"""Paired regression with the archived Snopes results. Never a new test set."""
from collections import Counter
import argparse
from .archive_inputs import GROUP, CODES, prior
from .core import RUN, VOTE, require, labels, unique, read, sha, object_sha, inputs, opaque
from . import scoring


def collect():
    """On private machine, map the new P/K/G outputs into existing public row order."""
    from .archive_inputs import records
    from .inference import load_results
    records()
    d=unique(inputs(GROUP))
    guide=unique(load_results(GROUP,'guided'))
    direct=unique(load_results(GROUP,'flat'))
    facts=unique(load_results(GROUP,'extract'))
    record=unique(labels(GROUP))
    require(guide.keys()==direct.keys()==d.keys() and len(guide)==1185 and
            {opaque(x['text']) for x in d.values()}==facts.keys() and len(facts)==881 and
            list(record)==list(range(1,882)), 'Lost or duplicated archived inputs')
    out=[]
    for r in record.values():
        entry={}
        for arm,k in r['cases'].items():
            entry[arm]={m:v for m,v in [('P',direct[k]['vote']),('K',guide[k]['vote']),
                                          ('G',guide[k]['guard'])]}
        out.append(entry)
    return out


def steps():
    out=[]
    for task,n in [('extract',881),('flat',1185),('guided',1185)]:
        path=RUN/'generated'/GROUP/task
        lock=path/'sealed.json'
        r=read(lock)
        hashes=[sha(p) for p in sorted((path/'journal').glob('*.json'))]
        require(r['n']==n and r['session']==sha(path/'session.json') and
                r['output']==sha(path/'output.json') and r['journal']==object_sha(hashes),
                'Changed archive log')
        out.append(dict(group=GROUP,signal=task,n=n,seconds=r['seconds'],utc=r['utc'],seal=sha(lock)))
    return out


def combined(old,extra):
    require(set(extra)=={'P','K','G'} and set(extra.values())<=set('SRUX'),'Bad archived decisions')
    require(extra['G']==extra['K'] or extra['G']=='U','Unexpected strict outcome')
    return {**{key:VOTE[old[k]] for key,k in CODES.items()},**extra}


def prepare(new):
    rows,notes=prior()
    brief={**VOTE,'AMBIGUOUS':'A'}
    result=[]
    for i,(r,b) in enumerate(zip(rows,new,strict=True),1):
        require(set(b)==({'main','changed'} if not r['extra'] else {'main'}),'Invalid variants')
        row=dict(id=i,group=r['group'],truth=VOTE[r['truth']],extra=r['extra'],
                 main=combined(r['main'],b['main']))
        if not r['extra']:
            q=r['review'] if 'review' in r else notes[r['id']]
            row.update(gap=combined(r['changed'],b['changed']),
                       basis=brief[q['relation']],reason=q['reason'])
            require(not r['changed_overlap'],'Unexpected swapped pair')
        result.append(row)
    return result


def old_errors(main):
    """Hold membership fixed to the archived A1 errors. All counts are descriptive."""
    wrong=[r for r in main if r['truth']!=r['main']['A1']]
    missed=[r for r in wrong if r['basis']=='U']
    scope=[r for r in missed if r['reason']=='scope']
    require((len(wrong),len(missed),len(scope))==(70,54,31),'Changed error breakdown')
    sets={'old_errors':wrong,'old_insufficient':missed,'old_scope':scope,
          'old_correct':[r for r in main if r['truth']==r['main']['A1']],
          'prior_sufficient':[r for r in main if r['basis'] in 'SR'],
          'prior_insufficient':[r for r in main if r['basis']=='U']}
    return {k:scoring.summary(rows,slim=True) for k,rows in sets.items()}


def analyze(new):
    all_rows=prepare(new)
    main=[r for r in all_rows if not r['extra']]
    risk=[r for r in all_rows if r['extra']]
    require(len(main)==304 and len(risk)==577 and len({r['group'] for r in main})==152 and
            Counter(t['truth'] for t in main)=={'S':152,'R':152},'Size of historical panels changed')
    def compare(rows):
        return {m:scoring.effect(rows,m,'K') for m in ('D','P','A1')}
    explicit=[r for r in main if r['basis'] in 'SR']
    withheld=[r for r in main if r['basis']=='U']
    relation={k:scoring.summary(rows,ref='basis',slim=True)
              for k,rows in [('decisive',explicit),('unresolved',withheld)]}
    return dict(n=len(new),balanced=scoring.summary(main),risk=scoring.summary(risk,negative=True),
                contrast=compare(main),risk_contrast=compare(risk),errors=old_errors(main),
                old_reading=relation,swap=scoring.deletion(main)['removed'],
                changes=scoring.transitions(main,'main','gap'))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['verify'])
    parser.parse_args()
    print('Archive sessions',[(r['signal'],r['n'])for r in steps()])
    d=analyze(collect())
    for panel in ['balanced','risk']:
        print(panel,d[panel]['n'],{m:[v.get(k) for k in ('correct','strict','missed','fp')]
              for m,v in d[panel]['methods'].items()})
