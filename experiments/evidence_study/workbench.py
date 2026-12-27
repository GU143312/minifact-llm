"""Units and examples exported from the same arithmetic engine as the CLI."""
from fractions import Fraction

from direct_study.common import F,T,U,read,require
from evidence_study.arithmetic import unit_spec,verify
from evidence_study.base import PUBLIC

UNITS = {
    '%':'%','pp':'个百分点','basis_points':'基点','factor':'倍',
    'persons':'人','thousand persons':'千人','million persons':'百万人','households':'户',
    'doses':'剂','million doses':'百万剂','events':'次','tests':'次检测','cases':'例','jobs':'个职位',
    'kg':'千克','tonnes':'吨','g':'克','km':'千米','m':'米','cm':'厘米','mm':'毫米',
    'liters':'升','ml':'毫升','km2':'平方千米','m2':'平方米','ha':'公顷',
    'USD':'美元','cents':'美分','thousand USD':'千美元','million USD':'百万美元','billion USD':'十亿美元',
    'GBP':'英镑','EUR':'欧元','hours':'小时','minutes':'分钟','days':'天',
    'Wh':'瓦时','kWh':'千瓦时','MWh':'兆瓦时','number':'个（同种计数）'
}
NAMES = ['百分点差','相对增幅','给错了起点年','人数和剂数','千米和米','每人和每户','刚好等于界线',
         '同年记录冲突','基数为零','到原来的几倍','降幅','跨年增加量']


def configuration():
    values = {}
    for key,title in UNITS.items():
        group,scale = unit_spec(key)
        require(group in UNITS and scale>0,'Inconsistent units')
        values[key] = dict(title=title,group=group,factor=str(Fraction(scale)))
    return values


def example(mode,unit,value,rows,direction=1):
    base = dict(entity='Reedmarsh',metric='index')
    query = dict(**base,year=2021,mode=mode,unit=unit,value=value,direction=direction)
    if mode!='level':
        query['start'] = 2018
    return dict(query=query,observations=[dict(**base,year=y,value=v,unit=u) for y,v,u in rows])


def payload():
    items = read(PUBLIC/'arithmetic_examples.json')+[
        example('level','tonnes','10',[(2021,10,'tonnes'),(2021,8500,'kg')]),
        example('relative','%','20',[(2018,0,'jobs'),(2021,50,'jobs')]),
        example('multiple','factor','1.5',[(2018,2,'km'),(2021,3000,'m')]),
        example('relative','%','25',[(2018,4,'days'),(2021,72,'hours')],-1),
        example('delta','million USD','5',[(2018,3500000,'USD'),(2021,'8.5','million USD')])]
    require([verify(row)['verdict'] for row in items]==[T,F,U,U,T,U,F,U,U,T,T,T],'Example mismatch')
    from evidence_study.notation import decimal_string
    localized = example('level','million USD','18,75',[(2021,'18.7','million USD')])
    localized['query'].update(op='lt',style='comma')
    q = localized['query']
    normalized = {**q,'value':decimal_string(q['value'],q['style'])}
    normalized.pop('style')
    require(verify({**localized,'query':normalized})['verdict']==T,'Punctuation example mismatch')
    return dict(units=configuration(),localized=localized,presets=[dict(name=n,**r) for n,r in zip(NAMES,items,strict=True)])
