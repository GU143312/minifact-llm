"""Compact sliceable table. One row per split, material and decision system."""
from argparse import ArgumentParser
import csv
import io
from .core import RUN,OUT,code,need,read,sha,write,stamp
from .decision import HELD
from .metrics import metrics

KEYS=('n','correct','s','r','true_correct','false_correct','strict','missed','fp','true_u','false_u',
      'extra','extra_strict','extra_missed','u','unknown_kept','unknown_s','unknown_r','unknown_i')


def export(create):
    body=io.StringIO()
    csvout=csv.writer(body,lineterminator='\n')
    csvout.writerow(['cohort','material','system','acceptance_role',*KEYS])
    upstream={}
    for n in HELD:
        for path in (OUT/(n+'.json'),OUT/(n+'_statistics.json')):
            upstream[path.name]=sha(path)
        data=read(OUT/(n+'.json'))
        summary=read(OUT/(n+'_statistics.json'))
        for k,t in summary['scores'].items():
            v,m=k.split('.')
            role=('candidate' if k=='aligned.X' else
                  'comparator' if k in ('aligned.D','literal.D') else 'diagnostic')
            need(t==metrics(data,k),'Spreadsheet count drift')
            csvout.writerow([n,v,m,role,*[t[c] for c in KEYS]])
    digest=write(OUT/'scores.csv',body.getvalue().encode('utf-8-sig'),create)
    return stamp(RUN/'exports'/'flat.json',dict(code=code('flat.py','metrics.py'),
                 data=digest,parents=upstream),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    print(export(cli.parse_args().mode=='create'))
