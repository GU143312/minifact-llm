"""Release compact anonymous rows, developer comparison, and reproducible counts only."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import json
import math
import re

from direct_study.common import F,T,U,object_sha,put,read,require,sha
from mechanism_study.history import table
from transfer_study.base import HERE,REPORT
from transfer_study.outcomes import report
from transfer_study.rules import choose,consumed


def compact(ledger):
    lines = [json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':')) for row in ledger]
    return ('[\n'+',\n'.join(lines)+'\n]\n').encode('utf8')


def write_once(path,body):
    if not path.exists():
        with path.open('xb') as dst:
            dst.write(body)
    require(path.read_bytes()==body,'Output drift in '+path.name)


def public_csv(ledger):
    return [dict(panel=r['panel'],case=r['case'],event=r['event'],kind=r['kind'],
                 year=r['year'] or '',medium=r['medium'] or '',truth=r['truth'],
                 D=r['D'] or 'INVALID',C=r['C'] or 'INVALID',S=r['S'] or 'INVALID',
                 strict_new_vs_D=int(r['truth']==F and r['D']!=T and r['S']==T),
                 strict_saved_vs_D=int(r['truth']==F and r['D']==T and r['S']!=T),
                 correct_delta_vs_D=int(r['S']==r['truth'])-int(r['D']==r['truth']),
                 correct_delta_vs_C=int(r['S']==r['truth'])-int(r['C']==r['truth'])) for r in ledger]


def dev_csv(dev):
    return [dict(method=name,panel=panel,**data,eligible=int(name in dev['qualified']),
                 selected=int(name==dev['winner'])) for name,stats in dev['results'].items()
            for panel,data in stats.items()]


def csv_check(path,values):
    with path.open(encoding='utf-8-sig',newline='') as f:
        data = list(csv.DictReader(f))
    require(data==[{k:str(v) for k,v in row.items()} for row in values], 'CSV disagrees: '+path.name)


def safe(row):
    fields = ('case panel truth event year speaker medium kind reading D C S c_score s_score directional '
              'D_label_lp deferred costs').split()
    require(set(row)==set(fields) and all(re.fullmatch('[a-f0-9]{16}',row[k]) for k in ('case','event'))
            and type(row['speaker']) in (type(None),int) and row['medium'] in ('media','other',None)
            and all(row[m] in (T,F,U,None) for m in ('D','C','S'))
            and row['kind'] in ('news','numeric','other','missing')
            and set(row['costs'])=={'D','C','S'} and all(set(v)=={'calls','seconds','tokens'} and
            v['calls']>=1 and v['tokens']>0 and v['seconds']>0 and math.isfinite(v['seconds'])
            for v in row['costs'].values()),'Anonymous columns or measurements changed')
    if row['reading'] is not None:
        check = row['reading']
        require(set(check)=={'relation','cue'} and type(check['cue']) is bool and
                check['relation'] in ('support','refute','insufficient','ambiguous'),'Private response field')


def replay(folder=REPORT):
    selection = read(folder/'selection.json')
    dev = read(folder/'development.json')
    data = read(folder/'cohort.json')
    runs = read(folder/'runs.json')
    res = read(folder/'results.json')
    name = selection['winner']
    order = choose(dev['results'])
    require(name==order['winner']==dev['winner']==res['method'] and order['qualified']==dev['qualified']
            and all(selection[k]==v for k,v in dev['plans'][name].items())
            and selection['needs']==consumed(selection['group'],selection['decision']['rule'])
            and selection['comparison']==sha(folder/'development.json') and
            selection['protocol']==dev['protocol'] and selection['selection_sha256']==res['selection']
            and selection['sample']==sha(folder/'cohort.json') and not res['human_review']
            and not res['replace_default'], 'Wrong selection or sign-off')
    times = [runs['start'], runs['dev_registration'], dev['utc'], selection['utc'], runs['registered'],
             runs['committed'],runs['reviewed'],res['utc']]
    stamps = [datetime.fromisoformat(x) for x in times]
    require(all(t.tzinfo is not None for t in stamps) and stamps==sorted(stamps)
            and runs['prediction_lock']==res['predictions'] and runs['review_lock']==res['reading']
            and runs['results']==sha(folder/'results.json'),'Bad scoring chronology')
    require(set(runs['signals'])==set(selection['needs'])|{'D','NLI','Q4','R4'},'Unexpected signal')
    for v in runs['signals'].values():
        require(stamps[4]<=datetime.fromisoformat(v['utc'])<=stamps[5] and v['n']==data['n']
                and v['controls']==3 and v['replayed'],'Incomplete run')
    rows = read(folder/'decisions.json')
    require(object_sha(rows)==res['ledger'] and len(rows)==data['n'] and
            all(Counter(x['truth'] for x in rows if x['panel']==p)==truth
                for p,truth in data['labels'].items()),'Changed decision release')
    for row in rows:
        safe(row)
    csv_check(folder/'pairs.csv',public_csv(rows))
    csv_check(folder/'development.csv',dev_csv(dev))
    require(report(rows,selection)==res['scores'],'Cannot reproduce paired comparisons')
    return dict(method=name,rows=len(rows),sample=data['labels'],promotion=False)


def release():
    from transfer_study.trial import RUN
    from transfer_study.review import AGENT
    from transfer_study.score import result
    rows,res = result(False)
    for r in rows:
        safe(r)
    write_once(REPORT/'decisions.json',compact(rows))
    table(REPORT/'pairs.csv',public_csv(rows))
    table(REPORT/'development.csv',dev_csv(read(REPORT/'development.json')))
    require(put(REPORT/'results.json',res)==sha(RUN/'results.json'),'Wrong metric export')
    lock = read(RUN/'predictions.lock.json')
    tests = {}
    for key,digest in lock['audits'].items():
        p = RUN/key
        classic = key in ('D','NLI')
        saved = read(p/('sealed.json' if classic else 'stamp.json'))
        session = read(p/'session.json')
        meta = read(p/('records.json' if classic else 'series.json'))
        check = p/('audit.json' if classic else 'replay.json')
        revision = session['execution']['actual_revision']
        dtype = session['execution']['actual_dtype']
        require(sha(check)==digest and (read(check)['replayed'] if classic else read(check)['ok']),
                'Session audit mismatch')
        tests[key] = dict(n=len(meta['cases'] if classic else meta['records']),
                          controls=len(meta['controls'] if classic else meta['checks']),
                          revision=revision,precision=dtype,utc=saved['utc'],replayed=True,seal=digest)
    run_info = dict(start=read(HERE/'readers.lock.json')['utc'],dev_registration=read(HERE/'development/protocol.json')['utc'],
                    registered=read(RUN/'protocol.json')['utc'],committed=lock['utc'],reviewed=read(AGENT)['utc'],
                    prediction_lock=sha(RUN/'predictions.lock.json'),review_lock=sha(AGENT),
                    results=sha(RUN/'results.json'),signals=tests)
    put(REPORT/'runs.json',run_info)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('publish','replay'))
    if p.parse_args().mode=='publish':
        release()
    print(replay())
