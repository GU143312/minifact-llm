"""Reproduce ledger outputs, keeping the frozen program and its original files intact.

ledger.build returns a tuple of two file hashes. JSON reloads it as a list.
Only this pair is expressed as a list here. The original stamp still checks
the exact payload and the existing timestamp. See REPRODUCE.md.
"""
import argparse

from . import ledger
from .core import bind, metadata, require, save, stamp


def as_array(contract,expected):
    require(type(contract) is tuple and len(contract)==2
            and all(type(k) is str for k in contract) and contract==tuple(expected),
            'Different input registration or order')
    return list(contract)


def reproduce(create=False):
    contract=ledger.build(False)
    panels=('ledger','ledger_controls')
    versions=as_array(contract,[metadata(p)[1] for p in panels])
    models,cfg,selected=ledger.frozen()
    rows,records=ledger.observe('ledger',models)
    table={}
    for row in rows:
        votes=ledger.variants(row,cfg)
        table[row['id']]=''.join(votes[m] for m in ledger.MODELS)
    require(len(rows)==len(table)==217 and set(records)==set(panels),
            'Incomplete ledger replay')
    path=ledger.PATH/'ledger.outputs.json'
    data=dict(version=versions,model=selected,dc=records,code=bind(ledger.CODE),
              outputs=save(path,table,create))
    return stamp(path.with_suffix('.lock.json'),data,create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('predict','replay'))
    print(reproduce(cli.parse_args().action=='predict'))
