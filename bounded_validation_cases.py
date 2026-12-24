"""New synthetic conformance cases, not independent human/news ground truth."""
from copy import deepcopy
from minimal_claims import case


def math_cases():
    rows=[]
    for i,(name,n,k,date) in enumerate([('Vero',11,1,'January 2028'),('Pali',23,3,'August 2029'),
        ('Neru',17,2,'March 2026'),('Havo',41,4,'June 2027'),('Sumi',103,5,'October 2028'),('Welo',2500,2,'December 2029')],1):
        for variant,label in [('equal','supports'),('different','contradicts'),('unknown','unresolved')]:
            target=n*k+(variant!='equal')
            c=f'By {date}, exactly {target:,} doses of the {name} vaccine had been administered.'
            q=f'How many people received the {name} vaccine, and how many doses were administered by {date}?'
            a=f'By {date}, exactly {n:,} people had received the {name} vaccine. '
            a+= f'Each received exactly {k} '+('dose' if k==1 else 'doses')+' and nobody else received any doses.' if variant!='unknown' else 'The number of doses per person was not recorded.'
            rows.append(dict(id=f'M{i}_{variant}',text=c,evidence=[dict(question=q,answer=a)],reference=dict(status='insufficient' if variant=='unknown' else 'calculated',relation=label,total=None if variant=='unknown' else n*k)))
    base=deepcopy(rows[0])
    mutations=[('entity', 'answer', 'Vero','Other'),('time','answer','January 2028','January 2029'),
        ('tail','answer',' and nobody else received any doses.','.'),
        ('contradictory_tail','answer','doses.','doses. This record is incorrect.'),
        ('paraphrase','answer','Each received exactly 1 dose','Each person was given a single dose'),
        ('question','question','Vero','Other'),('negative','answer','exactly 11 people','exactly -11 people'),
        ('zero_per','answer','exactly 1 dose','exactly 0 doses')]
    for tag,field,old,new in mutations:
        row=deepcopy(base);row['id']='B_'+tag;row['evidence'][0][field]=row['evidence'][0][field].replace(old,new)
        row['reference']=dict(status='out_of_scope',relation=None,total=None);rows.append(row)
    for tag,target,n in [('low_target',10,11),('zero_people',12,0)]:
        row=deepcopy(rows[2]);row['id']='B_'+tag
        row['text']=row['text'].replace('12 doses',f'{target} doses')
        row['evidence'][0]['answer']=row['evidence'][0]['answer'].replace('11 people',f'{n} people')
        row['reference']=dict(status='out_of_scope',relation=None,total=None);rows.append(row)
    return rows


def format_cases():
    return [
        case('G1','On Friday, the technician said, "The lift is safe."','What did the technician say on Friday?',
             'On Friday, the technician said that the lift was safe.','supports',
             ['Technician said lift safe'],[['Friday','technician attribution, not unqualified safety']]),
        case('G2','All three cameras in Zone H were checked on Tuesday except the camera near the exit.',
             'Which cameras in Zone H were checked on Tuesday?',
             'Zone H has exactly three cameras. The two cameras not near the exit were checked on Tuesday; the exit camera was not checked.', 'supports',
             ['Zone H cameras checked except exit camera'],[['three total','all except one','Tuesday','exit camera not checked']]),
        case('G3','Evi received an orange folder from Mato and then stored it in a chest.',
             'What did Evi receive from Mato, and where was it subsequently stored?',
             'Evi received an orange folder from Mato, then stored that folder in a chest.','supports',
             ['Evi received folder from Mato','Evi stored received folder in chest'],[['orange folder'],['same received orange folder','after receiving it']]),
        case('G4','No record of Reva visiting the depot on Sunday was found.',
             'What is known about Reva visiting the depot on Sunday?',
             'No record of Reva visiting the depot on Sunday was found. This does not establish whether Reva visited.', 'supports',
             ['No record of Reva depot visit found'],[['Sunday','record absence, not nonvisit']]),
        case('G5','Leno said, "The cabin is empty." Later, Davi said, "The cabin is empty."',
             'What did Leno and Davi say about the cabin?',
             'Leno said that the cabin was empty. Later, Davi said that the cabin was occupied and did not say that it was empty.','contradicts',
             ['Leno said cabin empty','Davi said cabin empty'],[['Leno attribution'],['Davi attribution','after Leno speech']]),
        case('G6','After the inspection ended in February 2023, Zora departed.',
             'When did the inspection end, and what is known about Zora departing?',
             'The inspection ended in February 2023. Zora departed, but the departure date and its order relative to the inspection are unknown.','unresolved',
             ['Inspection ended','Zora departed after inspection'],[['February 2023'],['after inspection, not necessarily February 2023']])]
