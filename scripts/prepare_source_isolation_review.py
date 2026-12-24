"""Freeze prose-based semantic denominators before inspecting generated content."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
BASE=Path('E:/MiniFact-LLM-runtime/experiments')

# Core identification never comes from a full-source citation alone. Qualifiers
# describe the proposition, not just whatever fields a representation can store.
UNITS={
'MFN-1520':[('reports of attacks/harassment against Nigerian journalists, quantity fifty',['over (not exactly)','2019','reports rather than individual journalists or incidents'])],
'MFN-0224':[('Nigeria recorded1.25million abortions',['2012','abortion cases']),('2012 abortion figure doubled the1996 figure',['1996 comparison baseline','2012 comparison endpoint','direction:2012/1996'])],
'MFN-2414':[('5.5million new jobs created in US',['since November2016 election','new jobs, not employed people'])],
'MFN-2804':[('Western Cape irregular expenditure rose23m to44m, increase21m',['ZAR','2016/17 starting year','2017/18 ending year','23m starting amount','44m ending amount','21m positive change'])],
'EB12':[('Sudarshan35mm cinema seating was rearranged',['purpose:physical distancing norms'])],
'EB29':[('Rotavirus vaccine launched',['March2016','India']),('1.5crore Rotavirus vaccine doses administered',['nearly','doses, not people','India children','March2016 modifies launch, not completed administration'])],
'NSV-0364':[('Reed Hastings is Netflix CEO',[]),('Reed Hastings arrested',['by FBI','after being caught with pornography']),('Reed Hastings possessed13,000 pornography files',['files, not another count unit'])],
'NSV-0068':[('Joe Biden said the quoted right-to-transition proposition',['8-year-old child','conditional on child saying they want to be transgender','right to transition, not mandated transition'])],
'SIN-train-2587':[('South Korea paid500million under American-forces cost-sharing deal',['USD','per year','prior to2019, not2019','forces in South Korea'])],
'SIN-train-1524':[('UK taxpayers would have2400additional bill under Labour',['every taxpayer','GBP','per year','additional, not total','conditional future Labour Government'])],
'SIN-dev-0083':[('Pennsylvania rejected372000mail-in ballots',['mail-in ballots, not applications','372000count','Pennsylvania US'])],
'SIN-train-0245':[('Kenya sanitation coverage rose16% to25%',['previous16%','now25%','percentage coverage, not raw people','sanitation scope not silently replaced by sewered utility scope'])],
'SIN-train-0309':[('online-slot betting increased25%',['increase direction','during lockdown','betting measure not silently replaced by player count'])],
'SIN-train-1516':[('Dwayne Johnson died',['age47'])],
'SIN-train-2531':[('Bernie Sanders arrested',['1963','because of throwing eggs','at black civil-rights protestors'])],
'SIN-train-2745':[('80%population occupies less than10%land',['80%population denominator','less than10%land share','occupation, not ownership','South Africa','continues'])],
'SIN-train-0152':[('France approvedHCQ treatment',['forCovid19']),('HCQ trials proved successful',['before approval']),('800hospitals commencedHCQ use',['800count','commenced, not future plan'])],
'SIN-train-1734':[('Sensex had biggest single-day gain',['20September2019','within preceding ten years','single-day, not cumulative']),('Nifty had biggest single-day gain',['20September2019','within preceding ten years','single-day, not cumulative'])],
'SIN-train-1224':[('car thefts increasing in8of10most-populous Wisconsin counties',['8of10count','most populous selection','Wisconsin US','counties, not states'])],
'SIN-train-0707':[('Nigeria able to produce vaccines',['1970s','1980s','ability during decades, not every year'])],
}

def main():
    out={'created_at_utc':now(),'source_sha256':sha(Path(__file__)),
        'timing':'After development generation started but before any generated-content reading; before fresh validation inference.',
        'scope':'Agent draft rubric, nonblind single-Agent review, not human gold. Core identification and qualifier retention are separate. Core may be identified despite qualifiers being wrong; full fidelity requires both plus no introduced error. Citation text cannot substitute for represented content. Do not score missing/invalid packets only among successes.',
        'note':'Old reference structures remain immutable. This prose rubric avoids silently counting only qualifiers representable by the typed fields. Do not insert publication date as an asserted event end date.',
        'registrations':{},'units':{}}
    for stage in ('dev','validation'):
        d=BASE/f'source_isolation_{stage}_20261202';r=read(d/'registration.json');out['registrations'][stage]=sha(d/'registration.json')
        for row in r['inputs']:
            require(row['id'] in UNITS,'Missing rubric')
            out['units'][row['id']]=[{'fact_id':f'F{i+1}','core':c,'qualifiers':{f'Q{j+1}':q for j,q in enumerate(qs)}} for i,(c,qs) in enumerate(UNITS[row['id']])]
    write_new(BASE/'source_isolation_review_20261202/rubric.json',out)
    print({'cases':len(out['units']),'facts':sum(len(v) for v in out['units'].values()),'qualifiers':sum(len(u['qualifiers']) for v in out['units'].values() for u in v)})

if __name__=='__main__':main()
