"""Secondary nonblind Agent reading of raw content, never repaired engine input."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require
from news_structure.alignment import qualifier_keys
from news_structure.semantic_units import groups


def summarize(directory,reviews):
    reg=read(directory/'registration.json');run=read(directory/'run.json');raw={r['id']:r['calls']['extract']['generation']['raw_response'] for r in run['results']}
    require(set(reviews)==set(raw),'Raw review census differs')
    facts=identified=constraints=matched=qualifiers=retained=0;ledger=[]
    for ref in reg['references']:
        identity=ref['id'];review=reviews[identity];expected=ref['structure']['claim'];units=groups(ref)
        require(review['reviewer_type']=='agent' and review['human_confirmed'] is False,'Raw review provenance')
        indices=[m['reference_index'] for m in review['matches']];require(len(indices)==len(set(indices)),'Duplicate raw semantic match')
        for m in review['matches']:
            i=m['reference_index'];require(type(i) is int and 0<=i<len(expected),'Invalid reference row')
            require(m['observed_fragments'] and all(x and x in raw[identity] for x in m['observed_fragments']),'Review fragment absent from exact raw output')
            keys=qualifier_keys(expected[i]);ks=m['retained_qualifiers'];require(len(set(ks))==len(ks) and set(ks)<=set(keys),'Invalid raw qualifier attribution')
            require(m['note'],'Missing semantic reason');retained+=len(ks)
        modifiers=[i for g in units for i in g['modifier_rows']]
        retained+=sum(i in indices for i in modifiers)
        qualifiers+=sum(len(qualifier_keys(f)) for f in expected)+len(modifiers)
        current=sum(any(i in indices for i in g['core_any']) for g in units)
        facts+=len(units);identified+=current;constraints+=len(expected);matched+=len(indices)
        ledger.append({'id':identity,'raw_identifiable_fact_units':current,'fact_units':len(units),'matched_constraint_rows':indices,'review':review})
    return {'scope':'Post-hoc, nonblind same-Agent reading of raw generated content, including malformed schemas; not repaired outputs, formal human recall, or executable coverage. Quotes alone do not count as extracted facts; emitted predicates/values must identify them.',
        'fact_content_identified':{'count':identified,'total':facts},'constraint_content_identified':{'count':matched,'total':constraints},
        'qualifier_content_retained':{'count':retained,'total':qualifiers},'ledger':ledger,
        'run_sha256':sha(directory/'run.json'),'source_sha256':sha(Path(__file__)),'human_confirmed':False}


def development_reviews():
    def match(i,qualifiers,fragments,note):return {'reference_index':i,'retained_qualifiers':qualifiers,'observed_fragments':fragments,'note':note}
    reviews={}
    def add(identity,matches,issues):reviews[identity]={'reviewer_type':'agent','human_confirmed':False,'matches':matches,'issues':issues}
    add('MFN-0178',[],['Known for doing nothing became literal no actions on a contextual date; 84%/89% hearing claims omitted from C. Evidence invents 84 from answer 15.'])
    add('MFN-1520',[match(0,['op','unit','time','location'],['"attacks","and","harassment","reports","Nigerian","journalists","2019"','"number","gt","fifty","","reports"'],'All content is recognizable across a nine-slot malformed key; no repair was sent to engine.')],['Tuple width invalid.'])
    add('MFN-0224',[match(0,['op','unit','time'],['"Nigeria","abortion cases","2012"','"number","eq","1250000"'],'Numeric normalization is semantically equivalent to 1.25 million and count type appears in predicate.')],['Ratio/double claim missing; 1996 evidence measurement copied into C; invalid citations; E empty.'])
    add('MFN-2414',[],['Claim amount replaced by evidence 5.38m; election start replaced by taking office; new approximation; no correct complete count proposition.'])
    add('MFN-0359',[match(0,['op','unit','time','location'],['"international","students contribution","2018-19","US economy"','"number","gt","40 billion","","USD"'],'Meaning survives six-key-slot formatting failure.')],['Invalid tuple width; E splits scale into unit.'])
    add('MFN-2432',[
        match(1,[],['"manifesto launch","2019-02-23","Johannesburg","SA"'],'Launch/place identifiable in malformed tuple.'),
        match(2,['op'],['"date","eq","2019-02-23"'],'Date normalized but semantically equivalent.')],['Opposition status absent; extra metres/20000 fields are not part of claimed launch date. Same raw event supplies two constraints within one fact group.'])
    add('MFN-0194',[match(0,['op','unit','time','location'],['"peers","House of Lords","daily allowance","2020","","UK"','"number","eq","323","GBP"'],'Amount, daily unit, country and year identifiable despite malformed tuples.')],['Newness omitted.'])
    add('MFN-0920',[match(0,['unit','time'],['"WHO deaths per year"','"respiratory illnesses linked to seasonal flu"','"number","approx","650000"'],'Death count event recognizable; annual dimension explicit. Up-to bound replaced by approximate; WHO label is too ambiguous to credit explicit attribution.')],['Bound changed; WHO attribution not represented reliably; E interval collapsed to approximate upper endpoint.'])
    add('MFN-1486',[],['Total debt changed to external debt; claim emits 70000000000 rather than 7 billion; unit/scale fields inconsistent.'])
    add('MFN-2804',[match(1,['op','time'],['"irregular expenditure","2017/18"','"number","eq","44","","Million"'],'End-year quantity identifiable, but ZAR is absent outside citation.')],['Start-year claim overwritten by evidence 423 billion; currency missing; difference 21 million omitted; evidence citations in C.'])
    add('EB12',[],['Arrangement exists is not rearrangement; purpose missing; evidence gap amount/unit missing. Whole-source quotes do not restore missing predicates.'])
    add('EB29',[match(1,['op','unit','location'],['"Rotavirus","doses administered","2016-03","","India"','"number","approx","15000000","","doses"'],'Dose quantity, approximation and country recognizable outside citation; new erroneous March-2016 administration time is separately recorded.')],['Rollout date attached to administration quantity; rollout event omitted; C cites a question; E empty.'])
    return reviews


if __name__=='__main__':
    directory=Path(sys.argv[1]);reviews=development_reviews() if len(sys.argv)==2 else read(sys.argv[2])
    out=summarize(directory,reviews);write_new(directory/'raw_semantic_review.json',out)
    print({k:v for k,v in out.items() if k not in ('ledger','scope')})
