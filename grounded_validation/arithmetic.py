"""Bounded English record parser and exact arithmetic; no inferred premises.

Only complete, recognized single-QA records are executable. Other inputs return
out_of_scope, not NOT_ENOUGH_INFO. This is not a general news semantic parser.
"""
import re
from fractions import Fraction

NUM=r'\d+(?:\.\d+)?'
MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
PERIOD=MONTH+r' \d{4}'
WORDNUM={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}
OPS={'More than':'>','Fewer than':'<','At least':'>=','At most':'<=','Exactly':'=',
     'above':'>','below':'<','at least':'>=','at most':'<='}
UNITS={'tablets':('tablets',Fraction(1)), 'litres':('volume',Fraction(1)),
       'millilitres':('volume',Fraction(1,1000))}


def compare(a,op,b):
    a,b=Fraction(a),Fraction(b)
    return {'>':a>b,'<':a<b,'>=':a>=b,'<=':a<=b,'=':a==b}[op]


def norm(s):return ' '.join(s.lower().split())


def execute(facts):
    """Pure calculation over typed operands; no reading gold or reference IDs."""
    c,e=facts['claim'],facts['evidence'];kind=facts['kind']
    if kind=='package_total':
        if e.get('contents_per_package') is None:return 'unresolved'
        dim,factor=UNITS[e['contents_unit']];target_dim,target_factor=UNITS[c['unit']]
        if dim!=target_dim:return 'unresolved'
        actual=Fraction(e['packages'])*Fraction(e['contents_per_package'])*factor
        result=actual==Fraction(c['value'])*target_factor
    elif kind=='period_count':
        if norm(e['period'])!=norm(c['period']):return 'unresolved'
        result=compare(e['value'],c['operator'],c['value'])
    elif kind=='percent_change':
        if e.get('before') is None:return 'unresolved'
        before,after=Fraction(e['before']),Fraction(e['after'])
        if before==0:return None  # Undefined percentage, not insufficient evidence.
        delta=(after-before)/before*100
        result=delta==Fraction(c['percent'])*(1 if c['direction']=='increase' else -1)
    elif kind=='conditional_table':
        missing=False
        for x,y in e['pairs']:
            if compare(x,c['if_operator'],c['if_value']):
                if y is None:missing=True
                elif not compare(y,c['then_operator'],c['then_value']):return 'contradicts'
        if missing:return 'unresolved'
        result=True
    else:raise ValueError('Unknown calculation kind')
    return 'supports' if result else 'contradicts'


def extract(row):
    claim=row['text'];evidence=row['evidence'];spans=[]
    if len(evidence)!=1:return {'status':'out_of_scope','reason':'requires_one_complete_QA','facts':None,'spans':[]}
    q,a=evidence[0]['question'],evidence[0]['answer']
    def fail(reason='unrecognized_full_record'):
        return {'status':'out_of_scope','reason':reason,'facts':None,'spans':[]}
    def cite(source,start,end,role):
        text={'claim':claim,'E1.question':q,'E1.answer':a}[source]
        spans.append({'source':source,'start_idx':start,'end_idx':end,'quote':text[start:end],'role':role})
    def captures(m,source,prefix):
        for key,value in m.groupdict().items():
            if value is not None:cite(source,*m.span(key),prefix+key)
    def finish(kind,c,e,cm,am):
        captures(cm,'claim','claim.');captures(am,'E1.answer','evidence.')
        cite('claim',0,len(claim),'complete_claim_scope')
        cite('E1.question',0,len(q),'responsive_question_context')
        cite('E1.answer',0,len(a),'complete_evidence_scope')
        return {'status':'parsed','reason':None,'facts':{'kind':kind,'claim':c,'evidence':e},'spans':spans}

    # Exact delivered total. The question supplies only the explicitly named
    # delivery target; the answer must assert contents and exhaustive delivery.
    cm=re.fullmatch(r'Exactly (?P<value>'+NUM+r') (?P<unit>tablets) were delivered to (?P<entity>[^.;]+)\.',claim)
    if cm:
        if q!=f"What tablet delivery reached {cm['entity']}?":return fail('unmatched_delivery_target')
        am=re.fullmatch(r'Exactly (?P<packages>\d+) packets, each with exactly (?P<per>'+NUM+r') (?P<unit>tablets), were delivered; there were no other tablets\.',a)
        if am:
            c={'value':cm['value'],'unit':cm['unit'],'entity':cm['entity']}
            e={'packages':am['packages'],'contents_per_package':am['per'],'contents_unit':am['unit'],'exhaustive':True,'entity':cm['entity']}
            return finish('package_total',c,e,cm,am)
        am=re.fullmatch(r'Exactly (?P<packages>\d+) packets of (?P<strength>'+NUM+r')-milligram tablets were delivered; tablets per packet are not specified\.',a)
        if am:return finish('package_total',{'value':cm['value'],'unit':cm['unit'],'entity':cm['entity']},
            {'packages':am['packages'],'contents_per_package':None,'contents_unit':'tablets','tablet_strength_mg':am['strength'],'entity':cm['entity']},cm,am)
        return fail()

    cm=re.fullmatch(r'(?P<entity>[^.;]+) received exactly (?P<value>'+NUM+r') (?P<unit>litres|millilitres) of (?P<substance>\w+)\.',claim)
    if cm:
        if q!=f"What {cm['substance']} delivery arrived at {cm['entity']}?":return fail('unmatched_delivery_target')
        am=re.fullmatch(re.escape(cm['entity'])+r' received (?P<packages>\d+|'+('|'.join(WORDNUM))+r') bottles containing exactly (?P<per>'+NUM+r') (?P<unit>litres|millilitres) of '+re.escape(cm['substance'])+r' each, and no other '+re.escape(cm['substance'])+r'\.',a)
        if am:
            n=str(WORDNUM.get(am['packages'],am['packages']))
            return finish('package_total',{'value':cm['value'],'unit':cm['unit'],'entity':cm['entity'],'substance':cm['substance']},
                {'packages':n,'contents_per_package':am['per'],'contents_unit':am['unit'],'exhaustive':True,'entity':cm['entity'],'substance':cm['substance']},cm,am)
        am=re.fullmatch(re.escape(cm['entity'])+r' received (?P<packages>\d+|'+('|'.join(WORDNUM))+r') bottles of '+re.escape(cm['substance'])+r' costing (?P<price>'+NUM+r') credits each\. Their volumes were not recorded\.',a)
        if am:return finish('package_total',{'value':cm['value'],'unit':cm['unit'],'entity':cm['entity'],'substance':cm['substance']},
            {'packages':str(WORDNUM.get(am['packages'],am['packages'])),'contents_per_package':None,'contents_unit':cm['unit'],'price_credits':am['price'],'entity':cm['entity'],'substance':cm['substance']},cm,am)
        return fail()

    # Two full controlled count constructions, with no dropped modifier tail.
    cm=re.fullmatch(r'(?P<op>More than|Fewer than|At least|At most|Exactly) (?P<value>\d+) visitors entered the (?P<entity>[^.;]+) in (?P<period>'+PERIOD+r')\.',claim)
    if cm:
        if q!=f"How many visitors entered the {cm['entity']} in {cm['period'].split()[0]}?":return fail('unmatched_count_target')
        am=re.fullmatch(r'Exactly (?P<value>\d+) visitors entered in (?P<period>'+PERIOD+r')(?:; no (?P<missing>'+PERIOD+r') count is given)?\.',a)
        item='visitors';event='entered'
    else:
        cm=re.fullmatch(r'(?P<op>More than|Fewer than|At least|At most|Exactly) (?P<value>\d+) (?P<item>\w+) were issued at (?P<entity>[^.;]+) during (?P<period>'+PERIOD+r')\.',claim)
        if cm:
            if q!=f"How many {cm['entity']} {cm['item']} were issued?":return fail('unmatched_count_target')
            am=re.fullmatch(re.escape(cm['entity'])+r' issued exactly (?P<value>\d+) '+re.escape(cm['item'])+r' during (?P<period>'+PERIOD+r')\.(?: No (?P<missing>'+MONTH+r') count is available\.)?',a)
            item=cm['item'];event='issued'
    if cm:
        if not am:return fail()
        return finish('period_count',{'value':cm['value'],'operator':OPS[cm['op']],'period':cm['period'],'entity':cm['entity'],'item':item,'event':event},
            {'value':am['value'],'period':am['period'],'entity':cm['entity'],'item':item,'event':event},cm,am)

    cm=re.fullmatch(r'The number of pending (?P<entity>\w+) applications fell by exactly (?P<percent>'+NUM+r') percent after processing\.',claim)
    if cm:
        if q!=f"What were the pending {cm['entity']} application counts before and after processing?":return fail('unmatched_change_target')
        am=re.fullmatch(r'There were exactly (?P<before>'+NUM+r') pending applications before processing and exactly (?P<after>'+NUM+r') afterward\.',a)
        if not am:am=re.fullmatch(r'There were exactly (?P<after>'+NUM+r') pending applications afterward; the before count is absent\.',a)
        entity='pending '+cm['entity']+' applications';direction='decrease';phase='processing'
    else:
        cm=re.fullmatch(r'The stock of (?P<entity>\w+ \w+) (?P<direction>increased|decreased) by exactly (?P<percent>'+NUM+r') percent\.',claim)
        if cm:
            singular=cm['entity'][:-1] if cm['entity'].endswith('s') else cm['entity']
            direction='increase' if cm['direction']=='increased' else 'decrease';phase=direction
            if q!=f"What was the {singular} stock before and after the {direction}?":return fail('unmatched_change_target')
            am=re.fullmatch(r'The stock was exactly (?P<before>'+NUM+r') '+re.escape(cm['entity'])+r' before the '+direction+r' and exactly (?P<after>'+NUM+r') afterward\.',a)
            if not am:am=re.fullmatch(r'The stock was exactly (?P<after>'+NUM+r') '+re.escape(cm['entity'])+r' afterward\. The earlier stock count is unavailable\.',a)
            entity=cm['entity']
    if cm:
        if not am:return fail()
        return finish('percent_change',{'entity':entity,'percent':cm['percent'],'direction':direction,'phase':phase},
            {'entity':entity,'before':am.groupdict().get('before'),'after':am['after'],'phase':phase},cm,am)

    cm=re.fullmatch(r'In every (?P<domain>\w+(?: \w+)?) trial with (?P<x>\w+) (?P<xop>above|below|at least|at most) (?P<xval>'+NUM+r')(?P<xunit> degrees)?, (?P<y>\w+) was (?P<yop>above|below|at least|at most) (?P<yval>'+NUM+r')(?P<yunit> units)?\.',claim)
    if cm:
        valid_questions=(f"What is the complete record of the {cm['domain']} trials, as {cm['x']}/{cm['y']} pairs?",
                         f"What is the complete record of {cm['domain']} trials as {cm['x']}/{cm['y']} pairs?")
        if q not in valid_questions:return fail('unmatched_table_domain_or_columns')
        am=re.fullmatch(r'There were (?P<countphrase>exactly three|only three '+re.escape(cm['domain'])+r') trials: (?P<pairs>[^.;]+(?:\.\d+[^;]*)?)\.',a)
        if not am:return fail()
        pair_pattern=r'('+NUM+r')/('+NUM+r'|unknown)'
        parts=list(re.finditer(pair_pattern,am['pairs']))
        if len(parts)!=3 or re.sub(pair_pattern,'#',am['pairs'])!='#, # and #':return fail('unparsed_table_remainder')
        pairs=[]
        for i,m in enumerate(parts):
            pairs.append([m[1],None if m[2]=='unknown' else m[2]])
            for col in (1,2):cite('E1.answer',am.start('pairs')+m.start(col),am.start('pairs')+m.end(col),f'evidence.pairs.{i}.{col}')
        return finish('conditional_table',{'domain':cm['domain'],'x':cm['x'],'y':cm['y'],'if_operator':OPS[cm['xop']],'if_value':cm['xval'],
            'then_operator':OPS[cm['yop']],'then_value':cm['yval'],'x_unit':cm['xunit'],'y_unit':cm['yunit']},
            {'domain':cm['domain'],'complete':True,'pairs':pairs,'columns':[cm['x'],cm['y']]},cm,am)
    return fail()


def verify(row):
    result=extract(row)
    if result['facts'] is None:return {**result,'relation':None}
    relation=execute(result['facts'])
    return {**result,'relation':relation,'status':'calculated' if relation is not None else 'needs_review',
            'reason':result['reason'] if relation is not None else 'undefined_percentage'}


def audit_spans(row,result):
    sources={'claim':row['text']}
    for i,e in enumerate(row['evidence'],1):
        sources[f'E{i}.question']=e['question'];sources[f'E{i}.answer']=e['answer']
    return all(0<=s['start_idx']<s['end_idx']<=len(sources[s['source']]) and
               sources[s['source']][s['start_idx']:s['end_idx']]==s['quote'] for s in result['spans'])
