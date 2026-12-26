"""Purposive exposed news packets and Agent draft structures, never model inputs."""
import copy
from next_eval.common import read,ROOT,require

IDS=['MFN-0178','MFN-1520','MFN-0224','MFN-2414','MFN-0359','MFN-2432',
     'MFN-0194','MFN-0920','MFN-1486','MFN-2804','EB12','EB29']


def inputs():
    news={r['id']:r for r in read(ROOT/'data/next_eval_v2/inputs.json')}
    basis={r['case_id']:r for r in read(ROOT/'reports/evaluation_basis_20261201/packet.json')['cases']}
    result=[]
    for identity in IDS:
        if identity in news:result.append(copy.deepcopy(news[identity]))
        else:
            r=basis[identity];result.append({'id':identity,'text':r['source'],'context':r['context'],
                'evidence':[{'question':e['question'],'answer':e['answer']} for e in r['evidence']]})
    return result


def drafts():
    rows=inputs();refs=[]
    for row in rows:
        identity=row['id'];c=[];e=[];missing=[]
        def fact(side,subject,attribute,value,kind='number',op='eq',unit='',time='',location='',attribution='',qa=1,upper='',calculation=None):
            cites=([{'source':'claim','quote':row['text'],'occurrence':0}] if side=='claim' else
                [{'source':f'E{qa}.{part}','quote':row['evidence'][qa-1][part],'occurrence':0} for part in ('question','answer')])
            value={'subject':subject,'attribute':attribute,'time':time,'location':location,'attribution':attribution,
                'kind':kind,'op':op,'value':value,'upper':upper,'unit':unit,'calculation':calculation,'citations':cites}
            (c if side=='claim' else e).append(value)
        note='Strict complete-claim relation to this supplied packet; Agent draft pending human confirmation.'
        if identity=='MFN-0178':
            fact('claim','Gary Peters','reputation','doing nothing',kind='text')
            fact('claim','Gary Peters','small business hearings skipped','84%',unit='percent')
            fact('claim','Gary Peters','China hearings skipped','89%',unit='percent')
            fact('evidence','senators','same missed-vote record as Gary Peters','15',unit='senators',qa=1,time='2019')
            fact('evidence','Gary Peters','legislative effectiveness rank','4th most effective',kind='text',time='2017-2018',qa=2)
            label='unresolved';note+=' Effectiveness/ranking is not evidence for specific hearing percentages or reputation.'
        elif identity=='MFN-1520':
            for side,value,op in [('claim','fifty','gt'),('evidence','76','eq')]:
                fact(side,'Nigerian journalists','attack and harassment reports',value,op=op,unit='reports',time='2019',location='Nigeria')
            label='supports'
        elif identity=='MFN-0224':
            fact('claim','Nigeria','abortions','1.25 million',unit='abortions',time='2012')
            fact('claim','Nigeria','abortions','double',op='approx',unit='ratio',
                calculation={'operation':'ratio','from_time':'1996','to_time':'2012'})
            fact('evidence','Nigeria','abortions','610,000',unit='abortions',time='1996',qa=1)
            fact('evidence','Nigeria','abortions','1.25 million',unit='abortions',time='2012',qa=2)
            label='needs_review';note+=' Double may be approximate; no exact tolerance was supplied. Do not silently force a refutation.'
        elif identity=='MFN-2414':
            fact('claim','United States','new jobs','5.5 million',unit='jobs',time='November 2016 election to March 2019')
            fact('evidence','United States','new jobs','5.38 Million',unit='jobs',time='Trump taking office to March 2019')
            label='unresolved';note+=' Election and taking office are distinct interval starts.'
        elif identity=='MFN-0359':
            fact('claim','international students','economic contribution','40 billion',op='gt',unit='USD',time='2018-19',location='United States')
            fact('evidence','international students','economic contribution','41 billion',unit='USD',time='2018-19',location='United States')
            label='supports'
        elif identity=='MFN-2432':
            fact('claim','Democratic Alliance','official opposition party','true',kind='boolean',location='South Africa')
            for side,value,kind,attr in [('claim','Johannesburg','text','manifesto launch location'),('claim','23 February 2019','date','manifesto launch date'),
                ('evidence','Johannesburg','text','manifesto launch location'),('evidence','23/02/2019','date','manifesto launch date')]:
                fact(side,'Democratic Alliance',attr,value,kind=kind)
            label='unresolved';note+=' Appositive opposition status is asserted by the claim but not established by the packet.'
        elif identity=='MFN-0194':
            for side in ('claim','evidence'):fact(side,'House of Lords peers','daily allowance','£323',unit='GBP/day',time='2020',location='United Kingdom')
            fact('claim','House of Lords peers','allowance newly introduced','true',kind='boolean',time='2020',location='United Kingdom')
            label='unresolved';note+=' Strict reading retains new; packet establishes rate but not its newness. This interpretive choice needs human review.'
        elif identity=='MFN-0920':
            fact('claim','seasonal influenza','associated respiratory deaths','650,000',op='le',unit='deaths/year',time='annual',attribution='WHO')
            fact('evidence','seasonal influenza','associated respiratory deaths','290,000',op='between',upper='650,000',unit='deaths/year',time='annual',attribution='WHO')
            label='supports'
        elif identity=='MFN-1486':
            fact('claim','Nigeria','total debt','7 billion',op='lt',unit='USD',time='2015')
            fact('evidence','Nigeria','external debt','10,718.43 million',unit='USD',time='2015-12-31')
            label='contradicts';note+=' External debt exceeds the proposed total bound; requires the part-to-whole bridge and a point-in-year interpretation. Typed engine may not implement this bridge.'
        elif identity=='MFN-2804':
            subject='Western Cape government';attribute='irregular expenditure'
            for side,value,time,qa in [('claim','R23 million','2016/17',1),('claim','R44 million','2017/18',1),
                ('evidence','R423 Billion','2016/17',2),('evidence','R44 Million','2017/18',3)]:
                fact(side,subject,attribute,value,unit='ZAR',time=time,qa=qa)
            fact('claim',subject,attribute,'R21 million',unit='ZAR',calculation={'operation':'difference','from_time':'2016/17','to_time':'2017/18'})
            label='contradicts';note+=' Use the supplied R423 Billion literally; this suspicious upstream amount was not externally authenticated or corrected.'
        elif identity=='EB12':
            fact('claim','Sudarshan 35mm cinema','seating rearranged','true',kind='boolean')
            fact('claim','Sudarshan 35mm cinema','rearrangement purpose','physical distancing norms',kind='text')
            fact('evidence','Sudarshan 35mm cinema','current seat gap','three',op='ge',unit='feet')
            label='unresolved';note+=' Earlier user clarification received for relation only; no old spacing or rearrangement purpose is established.'
        elif identity=='EB29':
            for side,value in [('claim','March 2016'),('evidence','26th March 2016')]:
                fact(side,'Rotavirus vaccination','rollout date',value,kind='date',location='India',qa=2)
            fact('claim','Rotavirus vaccination','administered quantity','1.5 crore',op='approx',unit='doses',location='India')
            fact('evidence','Rotavirus vaccination','administered quantity','1.41 crores',op='approx',unit='children',time='February 2018',location='nine Indian states',qa=3)
            label='unresolved';note+=' Earlier user clarification received: children are not doses; rollout date is not the dosing-completion date.'
        refs.append({'id':identity,'reference_relation':label,'reference_origin':'Agent-checked draft; not independent human structural gold',
            'human_structure_confirmed':False,'notes':note,'structure':{'claim':c,'evidence':e,'unrepresented':missing},
            'event_group':identity})
    require(len(refs)==12,'Development census');return refs
