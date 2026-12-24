"""Paired examples with human-readable expectations fixed by construction. No model or news."""
from argparse import ArgumentParser
from dataclasses import asdict
from collections import Counter

from direct_study.common import T,F,U,require
from evidence_study.annual_trial import same
from evidence_study.arithmetic import Observation
from evidence_study.base import PUBLIC
from evidence_study.binding import check
from evidence_study.reference import Comparison,check as structured

A,B = 'Linford','Whitmere'
DATE = '2022-04-05'
EXPECTED = (T,F,U)


def triples():
    # For each statement list three tables in support / refutation / insufficient order.
    # An observation may be just a value or (place, year, value, unit).
    def item(heading,claim,metric,unit,tables):
        def expand(row):
            p,year,n,u = row if isinstance(row,tuple) else (A,2020,row,unit)
            return asdict(Observation(p,metric,year,n,u))
        return dict(heading=heading,claim=claim,examples=[
            dict(text=claim,date=DATE,observations=[expand(r) for r in entries]) for entries in tables])

    def local(year,v,unit='%'):
        return (A,year,v,unit)

    def ref(v,unit='%',year=2020):
        return (B,year,v,unit)

    yield item('同年另一地区','In 2020, Linford attendance was half that of Whitmere.',
               'attendance','%',[[5,ref(10)],[5,ref(8)],[5,ref(10,year=2019)]])
    yield item('分母为零','In 2020, Linford attendance was 50% of Whitmere.',
               'attendance','%',[[4,ref(8)],[4,ref(2)],[4,ref(0)]])
    yield item('相对降幅','In 2020, Linford attendance was 20% lower than Whitmere.',
               'attendance','%',[[40,ref(50)],[30,ref(50)],[40,ref(50,'persons')]])
    yield item('百分点差','In 2020, Linford attendance was 20 percentage points lower than Whitmere.',
               'attendance','%',[[30,ref(50)],[40,ref(50)],[30,ref(50),ref(60)]])
    yield item('基点与百分点','In 2020, Linford participation was 50 basis points higher than Whitmere.',
               'participation','%',[['6.5',ref(6)],[6,ref(6)],['6.5',ref(6,year=2021)]])
    yield item('同量换算和异量不可比','In 2020, Linford cycleway length was twice that of Whitmere.',
               'cycleway length','km',[[3,ref(1500,'m')],[3,ref(1500,'km')],[3,ref(1500,'km2')]])
    yield item('人数与剂数','In 2020, Linford coverage was 15 million people.',
               'coverage','persons',[[local(2020,15,'million persons')],[15000],[local(2020,15,'million doses')]])
    yield item('不低于界线','In 2020, Linford participation was at least 6%.',
               'participation','%',[[6],['5.999'],[6,7]])
    yield item('严格不含等号','In 2020, Linford participation was below 6%.',
               'participation','%',[['5.999'],[6],[local(2019,5),local(2021,5)]])
    yield item('去年以发言日为准','Last year, Linford participation was 6%.',
               'participation','%',[[7,local(2021,6)],[6,local(2021,7)],[6,local(2022,6)]])
    yield item('相对增长的基年',"Linford's attendance grew by 25% from 2018 to 2020.",
               'attendance','%',[[local(2018,4),5],[local(2018,4),29],[local(2019,4),5]])
    yield item('增长到和增长了',"Linford's attendance grew to 5% from 2018 to 2020.",
               'attendance','%',[[local(2018,4),5],[local(2018,6),5],[local(2018,4)]])
    yield item('两个端点都要核实',"Linford's attendance rose from 4% in 2018 to 5% in 2020.",
               'attendance','%',[[local(2018,4),5],[local(2018,3),5],[5]])
    yield item('每年都低于',"Between 2018 and 2020, Linford's attendance remained below 6%.",
               'attendance','%',[[local(2018,5),local(2019,5),5],[local(2019,6),5],[local(2018,5),5]])
    yield item('两地逐年对应',"Between 2019 and 2020, Linford's attendance was always higher than Whitmere.",
               'attendance','%',[[local(2019,6),ref(5,year=2019),8,ref(7)],
                                 [local(2019,4),ref(5,year=2019),8,ref(7)],
                                 [local(2019,6),8,ref(7)]])


def cross_examples():
    # The first query below holds the scope fixed even if other groups share the same unit.
    def pair(v,unit='persons',scope='residents',year=2020):
        query = Comparison(A,B,'coverage',2020,'1/2','factor','multiple',scope='residents')
        obs = [Observation(A,'coverage',2020,5,'million persons','residents'),
               Observation(B,'coverage',year,v,unit,scope)]
        return dict(query=asdict(query),observations=[asdict(x) for x in obs])
    return [pair(10000000),pair(11000000),pair(10000000,scope='visitors'),
            pair(10000000,'doses'),pair(10000000,year=2021),pair(0)]


def review():
    panels = []
    for x in triples():
        rows = x['examples']
        outcomes = [check(doc) for doc in rows]
        require(len(rows)==3 and len({r['text'] for r in rows})==1 and
                tuple(s['verdict'] for s in outcomes)==EXPECTED,x['heading']+' '+str([
                    (s['verdict'],s['reason']) for s in outcomes]))
        panels.append(dict(**x,outcomes=outcomes))
    return panels


def build(create=False):
    panels = review()
    inputs = [x for p in panels for x in p['examples']]
    tally = Counter(x['verdict'] for p in panels for x in p['outcomes'])
    require(len(panels)==len({r['claim'] for r in panels})==15 and
            tally=={k:15 for k in EXPECTED},'Triplet count changed')
    cross = cross_examples()
    out = [structured(v) for v in cross]
    require([r['verdict'] for r in out]==[T,F,U,U,U,U],'Structured examples changed')
    return {'triples':same(PUBLIC/'binding_examples.json',inputs,create),
            'structured':same(PUBLIC/'comparison_examples.json',cross,create),
            'counts':dict(tally)}


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=('build','verify'))
    print(build(cli.parse_args().mode=='build'))
