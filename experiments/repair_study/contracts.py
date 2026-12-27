"""Pin supplementary questions locally before selection. Never read an outcome to do this."""
from argparse import ArgumentParser
from .shared import OUT,RUN,need,sha,locked,code,stamp,read

PATH=RUN/'supplementary.json'
PLANS=('REFERENCE_PLAN.md','GAP_PLAN.md','SWAP_PLAN.md','FOCUS_PLAN.md','CENSUS_PLAN.md','RESERVE_PLAN.md')


def run(make):
    completed=['blind/all/end','withheld/end','census/second/end','reserve/right/end','switches/plan']
    if make and not PATH.exists():
        need(not any((RUN/x).exists() for x in ('learn/plan.json','predictions','outcomes')),
             'Supplementary questions must be locked before development')
    result=stamp(PATH,dict(code=code('contracts.py'),plans={k:sha(OUT/k) for k in PLANS},
                 records={x:locked(RUN/(x+'.json'))[1] for x in completed}),make)
    start=read(PATH)['utc']
    need(all(read(RUN/(x+'.json'))['utc']<=start for x in completed),'Unfinished reviews')
    if (RUN/'learn/plan.json').exists():
        need(start<read(RUN/'learn/plan.json')['utc'],'Development already started')
    return result


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('op',choices=('create','verify'))
    print(run(p.parse_args().op=='create'))
