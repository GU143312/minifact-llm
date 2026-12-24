"""Export the small anonymous ledger. Its replay command needs no GPU or sample text."""
from argparse import ArgumentParser
from datetime import datetime

from direct_study.common import F,T,object_sha,put,read,require,sha
from mechanism_study.history import table
from qa_study.base import HERE,OLD,REPORT
from qa_study.outcomes import methods,report
from qa_study.rules import CORE,ablated,choose,dev_metrics
from transfer_study.release import compact,csv_check,write_once


def csv_rows(rows,name):
    result = []
    for row in rows:
        truth = row['truth']
        public = {k:row[k] for k in ['case','panel','split','truth','evidence_n']}
        public.update({k:row[k] or 'INVALID' for k in methods(name)})
        for k in methods(name)[1:]:
            public[k+'_correct_delta'] = int(row[k]==truth)-int(row['D']==truth)
            public[k+'_strict_new'] = int(truth==F and row['D']!=T and row[k]==T)
            public[k+'_strict_saved'] = int(truth==F and row['D']==T and row[k]!=T)
        result.append(public)
    return result


def diagnostics(dev):
    return [dict(panel=panel,method=key,**value,selected=int(key==dev['winner']),
                 eligible=int(key in dev['qualified']))
            for panel,data in dev['metrics'].items() for key,value in data.items()]


def verify_dev(folder=REPORT):
    cohort = read(folder/'cohort.json')
    dev = read(folder/'development.json')
    scores = dev_metrics(read(folder/'development_scores.json'))
    decision = choose(scores)
    require(dev['metrics']==scores and dev['cohort']==sha(folder/'cohort.json') and
            dev['rows']==sha(folder/'development_scores.json') and dev['requires_blank']==ablated(dev['winner']) and
            all(dev[k]==v for k,v in decision.items()) and cohort['n']==279 and
            cohort['labels']=={'main':{T:67,F:67},'extra':{F:145}},'Development or sample mismatch')
    return dev


def replay(folder=REPORT):
    dev = verify_dev(folder)
    runs = read(folder/'runs.json')
    result = read(folder/'results.json')
    times = [datetime.fromisoformat(t) for t in (dev['registered'],dev['saved'],dev['utc'],runs['registered'],
                                                runs['committed'],runs['reviewed'],result['utc'])]
    require(all(t.tzinfo is not None for t in times) and times==sorted(times) and
            runs['results']==sha(folder/'results.json') and result['selection']==dev['choice'] and
            result['predictions']==runs['predictions'] and result['reading']==runs['reading']
            and not result['human_review'] and not result['replace_default'] and result['primary']=='C_vs_D',
            'Sign-off drift')
    name = result['method']
    expected = set(OLD)|({'blank_'+k for k in CORE} if dev['requires_blank'] else set())
    require(dev['winner']==name and set(runs['signals'])==expected,'Wrong challenger or forward passes')
    for v in runs['signals'].values():
        require(v['n']==279 and v['replayed'] and v['controls']==3 and
                times[3]<=datetime.fromisoformat(v['utc'])<=times[4],'Missing QA model measurements')
    ledger = read(folder/'decisions.json')
    require(object_sha(ledger)==result['ledger'] and report(ledger,name)==result['scores'],
            'Anonymous decision replay failed')
    csv_check(folder/'pairs.csv',csv_rows(ledger,name))
    csv_check(folder/'development.csv',diagnostics(dev))
    return dict(main=134,extra=145,n=len(ledger),primary='C_vs_D',method=name,
                numeric=result['scores']['numeric'],promotion=False)


def run_info():
    from qa_study.review import LOCK
    pred = read(HERE/'predictions.lock.json')
    signals = {}
    for name,digest in pred['audits'].items():
        root = HERE/name
        journal,seal,proof,items,health = 'records.json','sealed.json','audit.json','cases','controls'
        if name in CORE:
            journal,seal,proof,items,health = 'series.json','stamp.json','replay.json','records','checks'
        elif name.startswith('blank_'):
            root = HERE/'blank'/name[6:]
            journal,seal,proof,items,health = 'series.json','stamp.json','audit.json','entries','checks'
        execution = read(root/'session.json')['execution']
        records = read(root/journal)
        checks = read(root/proof)
        require(sha(root/proof)==digest and checks['seal']==sha(root/seal)
                and checks.get('replayed',checks.get('ok')) is True,'Final QA receipt changed')
        signals[name] = dict(n=len(records[items]),controls=len(records[health]),replayed=True,
                             utc=read(root/seal)['utc'],revision=execution['actual_revision'],
                             precision=execution['actual_dtype'],seal=digest)
    return dict(registered=read(HERE/'protocol.json')['utc'],committed=pred['utc'],reviewed=read(LOCK)['utc'],
                predictions=sha(HERE/'predictions.lock.json'),reading=sha(LOCK),
                results=sha(HERE/'results.json'),signals=signals)


def publish():
    from qa_study.score import result
    rows,record = result()
    require(report(rows,record['method'])==record['scores'],'Release mismatch')
    write_once(REPORT/'decisions.json',compact(rows))
    table(REPORT/'pairs.csv',csv_rows(rows,record['method']))
    table(REPORT/'development.csv',diagnostics(verify_dev()))
    require(put(REPORT/'results.json',record)==sha(HERE/'results.json'),'Score export drift')
    put(REPORT/'runs.json',run_info())


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('mode',choices=('publish','replay'))
    if parser.parse_args().mode=='publish':
        publish()
    print(replay())
