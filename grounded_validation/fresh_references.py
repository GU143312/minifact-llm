"""Manually authored typed fresh references, separate from parser/calculator."""


def numeric(group,v):
    if group=='volume_conversion':
        c={'value':'2.4','unit':'litres','entity':'Selo depot','substance':'ink'}
        e={'packages':'6','contents_per_package':('400','300',None)[v],'contents_unit':'millilitres' if v<2 else 'litres','entity':'Selo depot','substance':'ink'}
        if v<2:e['exhaustive']=True
        else:e['price_credits']='400'
        return {'kind':'package_total','claim':c,'evidence':e}
    if group=='strict_less':
        c={'value':'90','operator':'<','period':'June 2041','entity':'Qori arena','item':'passes','event':'issued'}
        e={'value':('89','90','89')[v],'period':('June 2041','June 2041','July 2041')[v],
           'entity':'Qori arena','item':'passes','event':'issued'}
        return {'kind':'period_count','claim':c,'evidence':e}
    if group=='percentage_increase':
        c={'entity':'Navo filters','percent':'20','direction':'increase','phase':'increase'}
        e={'entity':'Navo filters','before':'70' if v<2 else None,'after':('84','77','84')[v],'phase':'increase'}
        return {'kind':'percent_change','claim':c,'evidence':e}
    if group=='inclusive_condition':
        c={'domain':'November motor','x':'speed','y':'vibration','if_operator':'>=','if_value':'40','then_operator':'<=','then_value':'3','x_unit':None,'y_unit':None}
        e={'domain':'November motor','complete':True,'pairs':[['39','8'],['40',('3','3.5',None)[v]],['45','2.5']],'columns':['speed','vibration']}
        return {'kind':'conditional_table','claim':c,'evidence':e}
    return None
