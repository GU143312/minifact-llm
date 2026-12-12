"""Agent-authored typed development references, kept outside the predictor."""


def development(group,v):
    if group=='package_contents':
        c={'value':'72','unit':'tablets','entity':'Mero clinic'}
        e={'packages':'9','contents_per_package':('8','7',None)[v],'contents_unit':'tablets','entity':'Mero clinic'}
        if v<2:e['exhaustive']=True
        else:e['tablet_strength_mg']='8'
        return {'kind':'package_total','claim':c,'evidence':e}
    if group=='strict_count':
        c={'value':'250','operator':'>','period':'July 2037','entity':'Onel gallery','item':'visitors','event':'entered'}
        e={'value':('251','250','251')[v],'period':('July 2037','July 2037','July 2036')[v],
           'entity':'Onel gallery','item':'visitors','event':'entered'}
        return {'kind':'period_count','claim':c,'evidence':e}
    if group=='percentage_change':
        c={'entity':'pending Rema applications','percent':'25','direction':'decrease','phase':'processing'}
        e={'entity':'pending Rema applications','before':'80' if v<2 else None,'after':('60','65','60')[v],'phase':'processing'}
        return {'kind':'percent_change','claim':c,'evidence':e}
    if group=='conditional_threshold':
        c={'domain':'July','x':'temperature','y':'pressure','if_operator':'>','if_value':'10','then_operator':'<','then_value':'20','x_unit':' degrees','y_unit':' units'}
        e={'domain':'July','complete':True,'pairs':[['9','25'],['11',('19','20',None)[v]],['12','18']],'columns':['temperature','pressure']}
        return {'kind':'conditional_table','claim':c,'evidence':e}
    return None


def flatten(value,prefix=''):
    if isinstance(value,dict):
        return {path:v for k,x in value.items() for path,v in flatten(x,prefix+'.'+k if prefix else k).items()}
    if isinstance(value,list):
        return {path:v for i,x in enumerate(value) for path,v in flatten(x,prefix+'.'+str(i)).items()}
    return {prefix:value}


QUALIFIERS={'unit','entity','substance','exhaustive','contents_unit','operator','period','item','event','direction',
            'phase','domain','x','y','if_operator','then_operator','x_unit','y_unit','complete','columns'}


def extraction_metrics(rows,references):
    required=correct=qualifiers=retained=extra=wrong=records=matched=spans=valid=0
    for identity,expected in references.items():
        result=rows[identity];gold=flatten(expected);actual=flatten(result['facts']) if result['facts'] else {}
        records+=1;matched+=actual==gold
        required+=len(gold);correct+=sum(k in actual and actual[k]==v for k,v in gold.items())
        extra+=sum(k not in gold for k in actual);wrong+=sum(k in gold and v!=gold[k] for k,v in actual.items())
        q={k:v for k,v in gold.items() if any(x in QUALIFIERS for x in k.split('.'))}
        qualifiers+=len(q);retained+=sum(k in actual and actual[k]==v for k,v in q.items())
        spans+=len(result['spans']);valid+=len(result['spans']) if result['span_audit_passed'] else 0
    return {'scope':'12 intended numerical development records; Agent typed references, not human atomic-claim gold',
            'exact_records':{'correct':matched,'total':records},'typed_field_recall':{'correct':correct,'total':required},
            'qualifier_field_retention':{'correct':retained,'total':qualifiers},'wrong_field_values':wrong,
            'extra_fields':extra,'exact_source_spans':{'correct':valid,'total':spans},
            'original_claim_fact_recall':None,'original_claim_qualifier_retention':None}
