"""Fresh events with the same search-evidence collection as the December 17 experiment."""
import argparse
from collections import Counter
from essential_study.news import (DATA_DIGEST,EV_DIGEST,prepare_candidates,filter_history,match)
from .core import OUT,sha,require
from .history import block
from .pools import write,validates,no_overlap,basic_flags


def collect(create):
    ix,spec=block(('matched','cross_dev','cross_test'))
    raw,counts=prepare_candidates(ix)
    candidates=filter_history(raw,counts)
    chosen,n,risk=match(candidates,pairs=200,risk=200)
    rows=[]
    for x in chosen:
        rows.append(dict(text=x['text'],passages=[v['text'] for v in x['excerpts']],
                 source=x['upstream'],passage_ids=[v['position'] for v in x['excerpts']],
                 **{k:x[k] for k in ('panel','group','truth','site','domain')},
                 **basic_flags(x['text'])))
    require(n==risk==200 and len({v['source'] for v in rows})==600,'Size mismatch')
    validates(rows,n,risk)
    no_overlap(ix,rows)
    by=Counter(v['site'] for v in rows if v['panel']=='balanced')
    info=dict(counts=dict(counts),site_counts=dict(by),pairs=n,extra=risk)
    print(info,flush=True)
    if create is not None:
        print(write('search',rows,info,
             dict(prior=spec,claims=DATA_DIGEST,evidence=EV_DIGEST,design=sha(OUT/'SEARCH_DESIGN.md')),
             ['transfer'],create),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('choice',choices=('capacity','freeze','verify'))
    collect({'freeze':True,'verify':False,'capacity':None}[cli.parse_args().choice])
