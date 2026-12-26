"""Typed, conservative supplied-evidence relation engine, independent of models."""
import calendar
import json
import re
from datetime import date,datetime
from fractions import Fraction
from next_eval.common import require

FIELDS=('subject','attribute','time','location','attribution')
FACT_KEYS=set(FIELDS)|{'kind','op','value','upper','unit','calculation','citations'}
OPS={'eq','lt','le','gt','ge','between','approx'}
UNITS={'usd':('USD',1),'$':('USD',1),'gbp':('GBP',1),'£':('GBP',1),'zar':('ZAR',1),'r':('ZAR',1),
       'inr':('INR',1),'rupees':('INR',1),'rs':('INR',1),'percent':('ratio',Fraction(1,100)),'%':('ratio',Fraction(1,100)),
       'ratio':('ratio',1),'feet':('length',Fraction(3048,10000)),'foot':('length',Fraction(3048,10000)),
       'metres':('length',1),'meters':('length',1),'cm':('length',Fraction(1,100)),
       'millimetres':('length',Fraction(1,1000)),'mm':('length',Fraction(1,1000)),
       'litres':('volume',1),'millilitres':('volume',Fraction(1,1000))}
SMALL={'zero':0,'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,
       'ten':10,'eleven':11,'twelve':12,'thirteen':13,'fourteen':14,'fifteen':15,'sixteen':16,'seventeen':17,
       'eighteen':18,'nineteen':19,'twenty':20,'thirty':30,'forty':40,'fifty':50,'sixty':60,'seventy':70,'eighty':80,'ninety':90}
SCALES={'hundred':100,'thousand':1000,'million':1000000,'billion':1000000000,'trillion':1000000000000,
        'lakh':100000,'lakhs':100000,'crore':10000000,'crores':10000000}


def norm(x):return ' '.join(x.casefold().strip().split())


def number(text):
    s=norm(text).replace(',','').replace('−','-')
    s=re.sub(r'^(?:usd|gbp|zar|inr|rs\.?|[$£₹€r])\s*','',s)
    s=s.removesuffix('%').strip()
    if s in ('double','twice'):return Fraction(2)
    if s in ('triple','thrice'):return Fraction(3)
    m=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)\s*('+('|'.join(SCALES))+r')?',s)
    if m:return Fraction(m[1])*SCALES.get(m[2],1)
    words=s.replace('-',' ').split();total=current=0
    if not words:raise ValueError('Empty numeric operand')
    for word in words:
        if word=='and':continue
        if word in SMALL:current+=SMALL[word]
        elif word=='hundred':current=max(current,1)*100
        elif word in SCALES:total+=max(current,1)*SCALES[word];current=0
        else:raise ValueError('Unsupported numeric operand: '+text)
    return Fraction(total+current)


def dates(text):
    s=re.sub(r'(?<=\d)(st|nd|rd|th)\b','',text.strip(),flags=re.I)
    if re.fullmatch(r'\d{4}',s):return (date(int(s),1,1).toordinal(),date(int(s),12,31).toordinal())
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d %B %Y','%B %d, %Y','%B %d %Y'):
        try:d=datetime.strptime(s,fmt).date();return d.toordinal(),d.toordinal()
        except ValueError:pass
    for fmt in ('%Y-%m','%B %Y'):
        try:d=datetime.strptime(s,fmt).date();return d.toordinal(),date(d.year,d.month,calendar.monthrange(d.year,d.month)[1]).toordinal()
        except ValueError:pass
    raise ValueError('Unsupported date operand: '+text)


def dimension(unit):return UNITS.get(norm(unit),(norm(unit),1))


def interval(fact):
    if fact['op']=='approx':return None
    if fact['kind']=='date':lo,hi=map(Fraction,dates(fact['value']));dim='date'
    elif fact['kind']=='number':
        dim,factor=dimension(fact['unit']);lo=hi=number(fact['value'])*factor
    else:return None
    op=fact['op']
    if op=='eq':return (dim,lo,True,hi,True)
    if op=='gt':return (dim,hi,False,None,False)
    if op=='ge':return (dim,lo,True,None,False)
    if op=='lt':return (dim,None,False,lo,False)
    if op=='le':return (dim,None,False,hi,True)
    if op=='between':
        upper=Fraction(dates(fact['upper'])[1]) if fact['kind']=='date' else number(fact['upper'])*dimension(fact['unit'])[1]
        require(lo<=upper,'Reversed interval');return dim,lo,True,upper,True
    raise ValueError('Unsupported operator')


def subset(a,b):
    _,al,alc,ah,ahc=a;_,bl,blc,bh,bhc=b
    low=bl is None or (al is not None and (al>bl or al==bl and (blc or not alc)))
    high=bh is None or (ah is not None and (ah<bh or ah==bh and (bhc or not ahc)))
    return low and high


def disjoint(a,b):
    for x,y in ((a,b),(b,a)):
        if x[3] is not None and y[1] is not None:
            if x[3]<y[1] or x[3]==y[1] and not(x[4] and y[2]):return True
    return False


def key(fact,ignore_time=False):return tuple(norm(fact[k]) for k in FIELDS if not(ignore_time and k=='time'))


def compare(claim,evidence):
    if claim['kind']!=evidence['kind']:return 'unresolved'
    if claim['kind'] in ('number','date'):
        if claim['kind']=='number' and dimension(claim['unit'])[0]!=dimension(evidence['unit'])[0]:return 'unresolved'
        a,b=interval(evidence),interval(claim)
        if a is None or b is None:return 'needs_review'
        if a[0]!=b[0]:return 'unresolved'
        if subset(a,b):return 'supports'
        if disjoint(a,b):return 'contradicts'
        return 'unresolved'
    if claim['kind']=='boolean':return 'supports' if norm(claim['value'])==norm(evidence['value']) else 'contradicts'
    if norm(claim['value'])==norm(evidence['value']):return 'supports'
    # Different textual properties need not be mutually exclusive.
    return 'unresolved'


def derived(claim,evidence):
    calc=claim['calculation'];left=[];right=[]
    for e in evidence:
        if key(e,True)!=key(claim,True) or e['kind']!='number' or e['op']!='eq':continue
        if norm(e['time'])==norm(calc['from_time']):left.append(e)
        if norm(e['time'])==norm(calc['to_time']):right.append(e)
    for group in (left,right):
        if len(group)>1:
            unique={interval(e) for e in group}
            if len(unique)>1:raise ValueError('Conflicting or ambiguous calculation operands')
            del group[1:]
    if len(left)!=1 or len(right)!=1:return []
    a,b=interval(left[0]),interval(right[0])
    if a[0]!=b[0]:return []
    if calc['operation']=='difference':value=b[1]-a[1];unit=a[0]
    else:
        if a[1]==0:raise ValueError('Undefined ratio')
        value=b[1]/a[1];unit='ratio'
    # Store exact rational interval, not a rounded decimal or fabricated quote.
    return [{'from_fact':left[0],'to_fact':right[0],'operation':calc['operation'],
             'interval':(unit,value,True,value,True)}]


def decide(structure):
    atoms=[];evidence=structure['evidence'];conflicts=[]
    for ci,c in enumerate(structure['claim']):
        matching=[e for e in evidence if key(c)==key(e)]
        decisions=[];calculations=[]
        for i,a in enumerate(matching):
            for b in matching[i+1:]:
                if a['kind']==b['kind']=='boolean' and norm(a['value'])!=norm(b['value']):conflicts.append(ci)
                elif a['kind']==b['kind'] and a['kind'] in ('number','date'):
                    aa,bb=interval(a),interval(b)
                    if aa and bb and aa[0]==bb[0] and disjoint(aa,bb):conflicts.append(ci)
        if c['calculation']:
            calculations=derived(c,evidence)
            for d in calculations:
                target=interval(c);observed=d['interval']
                decisions.append('needs_review' if target is None else 'unresolved' if observed[0]!=target[0] else
                    'supports' if subset(observed,target) else 'contradicts' if disjoint(observed,target) else 'unresolved')
        else:decisions=[compare(c,e) for e in matching]
        if 'supports' in decisions and 'contradicts' in decisions:conflicts.append(ci)
        relation=('contradicts' if 'contradicts' in decisions else 'supports' if 'supports' in decisions else
                  'needs_review' if 'needs_review' in decisions else 'unresolved')
        atoms.append({'claim_index':ci,'relation':relation,'matching_evidence_count':len(matching),
                      'calculation_count':len(calculations)})
    values=[a['relation'] for a in atoms]
    if conflicts:return {'status':'needs_review_conflicting_evidence','relation':None,'atoms':atoms,'conflict_claim_indices':sorted(set(conflicts))}
    if 'contradicts' in values:relation='contradicts';status='unverified_structure_decision'
    elif structure['unrepresented'] or not values:relation=None;status='needs_review_incomplete_extraction'
    elif 'needs_review' in values:relation=None;status='needs_review_approximation'
    else:relation='supports' if all(x=='supports' for x in values) else 'unresolved';status='unverified_structure_decision'
    return {'status':status,'relation':relation,'atoms':atoms,'conflict_claim_indices':[]}


def sources(row):
    out={'claim':row['text']}
    for i,e in enumerate(row['evidence'],1):out[f'E{i}.question']=e['question'];out[f'E{i}.answer']=e['answer']
    return out


def validate(structure,row):
    require(isinstance(structure,dict) and set(structure)=={'claim','evidence','unrepresented'},'Top-level schema mismatch')
    require(all(isinstance(structure[k],list) for k in structure),'Arrays required')
    require(all(isinstance(x,str) and x in row['text'] for x in structure['unrepresented']),'Invalid unrepresented claim quote')
    text=sources(row);spans=[]
    for side in ('claim','evidence'):
        for i,f in enumerate(structure[side]):
            require(isinstance(f,dict) and set(f)==FACT_KEYS,'Fact schema mismatch')
            require(all(isinstance(f[k],str) for k in FIELDS+('kind','op','value','upper','unit')),'Fact fields must be strings')
            require(f['subject'].strip() and f['attribute'].strip(),'Empty subject or attribute')
            require(f['kind'] in ('number','date','text','boolean') and f['op'] in OPS,'Unsupported kind/operator')
            require(f['kind'] not in ('text','boolean') or f['op']=='eq','Text/boolean require equality')
            require(f['kind']!='boolean' or norm(f['value']) in ('true','false'),'Boolean must be true or false')
            calc=f['calculation']
            require(calc is None or side=='claim' and f['kind']=='number' and isinstance(calc,dict) and
                set(calc)=={'operation','from_time','to_time'} and calc['operation'] in ('difference','ratio') and
                all(isinstance(calc[k],str) and calc[k] for k in calc),'Invalid calculation')
            require(isinstance(f['citations'],list) and f['citations'],'Citations required')
            answer_quotes=[];all_quotes=[]
            for cite in f['citations']:
                require(isinstance(cite,dict) and set(cite)=={'source','quote','occurrence'},'Citation schema mismatch')
                source,quote,index=cite['source'],cite['quote'],cite['occurrence']
                require(source in text and isinstance(quote,str) and quote and type(index) is int and index>=0,'Invalid citation')
                require(side!='claim' or source=='claim','Claim provenance must be claim')
                require(side!='evidence' or source!='claim','Claim is not evidence')
                occurrences=[m.start() for m in re.finditer('(?='+re.escape(quote)+')',text[source])]
                require(index<len(occurrences),'Literal citation missing/occurrence invalid')
                start=occurrences[index];end=start+len(quote)
                spans.append({'side':side,'fact_index':i,'source':source,'quote':quote,'start_idx':start,'end_idx':end,'occurrence':index})
                all_quotes.append(quote)
                if source.endswith('.answer'):answer_quotes.append(quote)
            require(side!='evidence' or answer_quotes,'Evidence must cite an answer, not only a question')
            if f['kind'] in ('number','date'):
                operands=[f['value']]+([f['upper']] if f['op']=='between' else [])
                basis=all_quotes if side=='claim' else answer_quotes
                require(all(any(value in quote for quote in basis) for value in operands),'Operand not literally present in source answer/claim')
                interval(f)  # Also rejects unsupported numeric/date formats.
    return spans


def evaluate(structure,row):
    try:
        spans=validate(structure,row);result=decide(structure)
        return {**result,'structure':structure,'spans':spans,'error':None}
    except (ValueError,TypeError,KeyError,OverflowError) as error:
        return {'status':'needs_review_invalid_structure','relation':None,'atoms':[],'structure':structure,
                'spans':[],'error':str(error),'conflict_claim_indices':[]}


def parse(generation,row):
    if not generation['ended_with_eos']:
        return {'status':'needs_review_truncated_output','relation':None,'structure':None,'spans':[],'atoms':[],'error':'No EOS'}
    try:structure=json.loads(generation['raw_response'])
    except (ValueError,TypeError):return {'status':'needs_review_invalid_json','relation':None,'structure':None,'spans':[],'atoms':[],'error':'Not a JSON object'}
    return evaluate(structure,row)
