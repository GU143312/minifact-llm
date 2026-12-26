"""Agent-curated representations of exposed packets, never independent human gold.

No verdict or computed comparison outcome is supplied. Operand normalization and
question-context expansion are diagnostic interventions, not automatic extraction.
"""
import copy
from model_format_cases import fixtures
from next_eval.common import require


def scalar(entity,attribute,value,**qualifiers):
    return {'entity':entity,'attribute':attribute,'value':value,**qualifiers}


def claim_structures():
    return {
        'operator_identity':scalar('Azur laboratory','operator','Nemi'),
        'event_date':scalar('Arven survey','end_date','2036-04-18'),
        'package_contents':scalar('Mero clinic delivery','tablet_count',72,comparison='equal'),
        'strict_count':scalar('Onel gallery entries','visitor_count',250,comparison='greater_than',period='2037-07'),
        'negative_quantifier':{'quantifier':'none','domain':'six Runi samples','predicate':'tested positive'},
        'universal_scope':{'quantifier':'every','domain':'four Gavo docks','predicate':'closed','time':'noon'},
        'speaker_content':scalar('Tavi','said','The pump failed.'),
        'percentage_change':{'entity':'pending Rema applications','change':'decrease','value':25,'unit':'percent','from':'before processing','to':'after processing'},
        'event_order':{'entity':'Sovan','first_event':'approval','comparison':'before','second_event':'deployment'},
        'obligation':{'person':'Leni','action':'report the incident','modality':'required','deadline_hours':24},
        'conditional_threshold':{'quantifier':'every','domain':'July trials','condition':{'temperature':{'greater_than':10,'unit':'degree'}},'requirement':{'pressure':{'less_than':20,'unit':'unit'}}},
        'conjunct_actor_time':{'conjunction':[{'actor':'Vesa','action':'sealed','object':'the crate'},{'actor':'Dina','action':'shipped','object':'the same crate','day':'Friday'}]},
        'literal_location':scalar('Eno marker','room','J'),
        'literal_negative':scalar('Zeri lamp','lit',False,time='noon'),
        'literal_number':scalar('Keno tray','cup_count',14,comparison='equal'),
    }


def evidence_structures(group,v):
    if group=='operator_identity':
        return ([scalar('Azur laboratory','operator','Nemi')],
                [scalar('Azur laboratory','operator','Ravo',exclusive=True),scalar('Azur laboratory','operator','Nemi',negated=True)],
                [scalar('Azur laboratory','owner','Nemi')])[v]
    if group=='event_date':
        return [[scalar('Arven survey','end_date','2036-04-18')],
                [scalar('Arven survey','end_date','2036-04-19')],
                [scalar('Arven survey','start_date','2036-04-18')]][v]
    if group=='package_contents':
        values=[scalar('Mero clinic delivery','packet_count',9)]
        values.append(scalar('Mero clinic delivery','tablets_per_packet',(8,7)[v]) if v<2
                      else scalar('Mero clinic delivery','tablet_strength',8,unit='milligram'))
        if v<2:values.append(scalar('Mero clinic delivery','other_tablets',0))
        return values
    if group=='strict_count':
        return [scalar('Onel gallery entries','visitor_count',(251,250,251)[v],period=('2037-07','2037-07','2036-07')[v],exact=True)]
    if group=='negative_quantifier':
        return [[{'domain':'Runi samples','total':6,'results':[{'count':6,'result':'negative'}]}],
                [{'domain':'Runi samples','total':6,'results':[{'count':1,'result':'positive'},{'count':5,'result':'negative'}]}],
                [{'domain':'Runi samples','total':6,'results':[{'count':1,'result':'negative'}],'unreported_results':5}]][v]
    if group=='universal_scope':
        return [[{'domain':'Gavo docks','total':4,'time':'noon','states':[{'count':4,'state':'closed'}]}],
                [{'domain':'Gavo docks','total':4,'time':'noon','states':[{'count':3,'state':'closed'},{'count':1,'state':'open'}]}],
                [{'domain':'Gavo docks','total':4,'time':'noon','states':[{'count':2,'state':'closed'}],'unreported_states':2}]][v]
    if group=='speaker_content':
        return [[scalar('Tavi','said','The pump failed.')],
                [scalar('Tavi','said','The pump did not fail.',complete_statement_about_pump=True)],
                [scalar('Toren','said','The pump failed.')]][v]
    if group=='percentage_change':
        values=[scalar('pending Rema applications','count',(60,65,60)[v],phase='after processing')]
        if v<2:values.insert(0,scalar('pending Rema applications','count',80,phase='before processing'))
        return values
    if group=='event_order':
        values=[scalar('Sovan approval','date',('2038-06-06','2038-06-08','2038-06-06')[v])]
        if v<2:values.append(scalar('Sovan deployment','date','2038-06-07'))
        return values
    if group=='obligation':
        values={'person':'Leni','action':'report the incident','modality':('required','optional','permitted')[v]}
        if v!=1:values['deadline_hours']=24
        if v==1:values['obligation']=False
        return [values]
    if group=='conditional_threshold':
        return [{'domain':'July trials','record_complete':True,'temperature_unit':'degree','pressure_unit':'unit',
                 'trials':[{'temperature':9,'pressure':25},{'temperature':11,'pressure':(19,20,None)[v]},{'temperature':12,'pressure':18}]}]
    if group=='conjunct_actor_time':
        values=[{'actor':'Vesa','action':'sealed','object':'the crate','day':('Thursday','Thursday','Friday')[v]},
                {'actor':'Dina','action':'shipped','object':'the same crate'}]
        if v<2:values[1]['day']=('Friday','Saturday')[v]
        else:values[1]['after']='the sealing'
        return values
    if group=='literal_location':
        return [[scalar('Eno marker','room','J')],[scalar('Eno marker','room','J',negated=True)],[scalar('Peli marker','room','J')]][v]
    if group=='literal_negative':
        return [[scalar('Zeri lamp','lit',False,time='noon')],[scalar('Zeri lamp','lit',True,time='noon')],[scalar('Zeri lamp','inspected',True,time='noon')]][v]
    if group=='literal_number':
        return [[scalar('Keno tray','cup_count',14,exact=True)],[scalar('Keno tray','cup_count',13,exact=True)],[scalar('Keno tray','cups_present',True)]][v]
    raise ValueError('Unknown contrast group')


def expanded_answer(group,variant,answer):
    # Resolve only the subject/period already established by the responsive QA.
    if group=='package_contents':return answer.replace('were delivered','were delivered to Mero clinic')
    if group=='strict_count':return answer.replace('visitors entered','visitors entered the Onel gallery')
    if group=='percentage_change':return answer.replace('pending applications','pending Rema applications')
    if group=='event_order':return answer.replace('Approval','Sovan approval').replace('deployment','Sovan deployment')
    if group=='conditional_threshold':return answer.replace('There were exactly three trials:', 'The complete record contains exactly three July trials, written as temperature/pressure pairs:')
    return answer


def build():
    rows,refs=fixtures();claims=claim_structures();result=[]
    for row,ref in zip(rows,refs):
        question=row['evidence'][0]['question'];answer=row['evidence'][0]['answer']
        value={'id':row['id'],'original':copy.deepcopy(row),
            'expanded_answer':expanded_answer(ref['group'],ref['variant'],answer),
            'claim_structure':claims[ref['group']],
            'evidence_structure':{'facts':evidence_structures(ref['group'],ref['variant']),
                'provenance':{'qa_id':'E1','question_quote':question,'answer_quote':answer}},
            'annotation_provenance':'Agent-curated oracle representation of previously exposed material; no independent human review'}
        require(value['evidence_structure']['provenance']['answer_quote']==answer,'Changed source quote')
        result.append(value)
    return result,refs
