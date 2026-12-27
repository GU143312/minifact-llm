"""Test the same final decision using either source, with the other source removed."""
from argparse import ArgumentParser
from record_study import inputs
from .shared import GROUPS,need,keyed
from .routing import workspace
from .merge import merge


def create(name,make):
    need(name in GROUPS,'Reserved for the two new splits')
    with workspace():
        docs,sig=inputs.panel(name)
        refs,parent=inputs.links(name)
        need(sig==parent,'Mislinked original')
        data=keyed(docs)
        fields=[]
        for r in refs:
            row=data[r['views']['aligned']]
            copy=inputs.packet(row['text'],merge(row['passages']))
            fields.append((r['id'],dict(single=copy)))
        return inputs.write_panel('probe_only_'+name,fields,dict(experiment=sig),
                               ['repair_study/single.py','repair_study/merge.py'],make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=GROUPS)
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    print(create(a.name,a.action=='create'))
