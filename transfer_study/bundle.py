"""Bind all portable tables, code, tests and documentation after independent recomputation."""
from argparse import ArgumentParser
from datetime import datetime
from direct_study.bundle import checks,inventory
from direct_study.common import REPORT as PREVIOUS,put,read,require
from transfer_study.base import REPORT
from transfer_study.ablation import replay as dev_replay
from transfer_study.release import replay
from transfer_study.limits import analysis
from transfer_study.diagnosis import diagnosis


def verify(folder=REPORT):
    prior = read(PREVIOUS/'manifest.json')
    require(checks()==prior['summary'] and inventory('direct')==prior['files'],'Prior bundle has changed')
    data = replay(folder)
    require(dev_replay(folder)==read(folder/'development_ablation.json'),'Development counts changed')
    require(analysis()==read(folder/'bounds.json'),'Approval limit mismatch')
    require(diagnosis(folder)==read(folder/'diagnosis.json'),'Diagnostic counts changed')
    old,swap = read(PREVIOUS/'evidence_swap.json'),read(folder/'mismatch.json')
    selection = read(folder/'selection.json')
    require(swap['selection'] is False and swap['n']==376 and swap['winner']==selection['winner'] and
            datetime.fromisoformat(selection['utc'])<=datetime.fromisoformat(swap['registered'])<=
            datetime.fromisoformat(read(folder/'runs.json')['committed']), 'Diagnostic order changed')
    for method in ('D','C','S'):
        for panel,n in [('av',56),('liar',320)]:
            x = swap['counts'][method][panel]
            reference = old['counts']['D' if method=='D' else 'candidate'][panel]
            require(x['n']==n==x['explicit']+x['unknown']+x['invalid'] and
                    x['opposite']==reference['different']==x['follow_donor']+x['follow_source']+
                    x['undecided_opposite'] and x['undecided_opposite']<=x['unknown']+x['invalid'],
                    'Wrong diagnostic counts')
            if method!='S':
                require(x['follow_source']==reference['follow_target'] and
                        x['follow_donor']==reference['follow_donor'] and x['explicit']==n-reference['undecided'],
                        'Diagnostic projection disagrees with first study')
    return dict(summary=data,files=inventory('transfer'))


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=('publish','verify'))
    command = p.parse_args().mode
    result = verify()
    path = REPORT/'manifest.json'
    if command=='publish':
        put(path,result)
    require(read(path)==result,'Portable bundle checksum mismatch')
    print('Verified',len(result['files']),'files',result['summary']['rows'],'inputs')
