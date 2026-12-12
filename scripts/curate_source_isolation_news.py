"""Agent-authored, pre-inference references; no model output is read here."""
import sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from news_structure import engine

BASE=Path('E:/MiniFact-LLM-runtime/experiments')
POOL=BASE/'source_isolation_selection_20261202/pool.json'
DEST=BASE/'source_isolation_validation_20261202'
SELECTED={0:'needs_review',3:'unresolved',4:'contradicts',5:'needs_review',6:'needs_review',7:'contradicts',8:'unresolved',9:'unresolved',16:'contradicts',149:'supports',252:'supports',257:'supports'}
NOTES={
0:'Prior to 2019 has no unique comparison interval; 2019 won growth cannot establish prior-year USD without an exchange-rate assumption. Calculator QA also uses 500,000 rather than 500 million. Clarify interval and currency basis.',
3:'Manifesto publication status does not establish or refute the future additional bill for every taxpayer.',
4:'The retained QA explicitly denies actual ballot rejection. Read this as the same episode, not as a timeless statement that no Pennsylvania ballot has ever been rejected.',
5:'Sanitation can mean all sanitation or sewered utility coverage. The definition narrows the denominator to a utility service area; the number is for 2019, while now is July 2020. Clarification precedes numeric comparison.',
6:'Betting can mean players, use, stakes or money lost. Evidence distinguishes year-on-year users (+25%) from usage (-2%), while during lockdown is not the same interval. The intended measure needs clarification.',
7:'The episode-specific alive answer contradicts the death assertion; it does not establish the age by itself.',
8:'The packet supports the 1963 arrest and a resisting-arrest charge, but does not explicitly exclude egg throwing as a cause. Different charges or sympathetic activism are not mutually exclusive with every alleged act.',
9:'Ownership assumptions and an inaccurate derivation do not establish the actual land occupation proportion. Ownership and occupation are distinct quantities.',
16:'The explicit answer denies French approval for this treatment. Trial success and use by 800 hospitals remain separate unverified assertions; one contradicted conjunct is enough for the packet relation.',
149:'Both QA pairs directly identify the stated date as the maximum single-day gain within the ten-year interval. Evidence dates are not publication dates.',
252:'E1 directly affirms the full 8-of-10 most-populous-county proposition. E2 incorrectly says states, so it is not used to change the geographic unit or denominator.',
257:'Production of yellow-fever vaccines in Nigeria from 1976 to 1987 supports ability to produce vaccines during both decades. This does not imply production in every year of either decade.'}

# Every earlier rank was screened. After the first nine non-support slots filled,
# only complete-support eligibility was needed; other labels are left unassigned.
SPECIAL={
1:'Identifier SU35, not a quantity/time assertion.',2:'Conservative historical event-family exclusion: 2015 coronavirus patent rumour.',
10:'Claim year differs from salary evidence period; undated No does not resolve it.',11:'Water-supply history does not establish the professor interview.',12:'Convictions do not establish first imprisonment.',13:'Satirical provenance alone does not prove real-world nonoccurrence.',14:'First confirmed arrival is not necessarily first actual arrival.',15:'5G is an identifier, not a measured exposure.',
20:'Soon after is undefined; dates alone do not fix its threshold.',32:'Underlying law outcomes do not establish that Cory Booker said this.',33:'The claimed budget period is unspecified.',35:'Nominal versus real revenue and an alleged motive are not both established.',37:'Allocated/received amounts lack the claimed March cutoff.',39:'Baseline and estimate population are not fixed.',42:'COVID-19 is the only numeric identifier; no quantitative/time claim.',49:'Rounding and missing reference year need clarification.',50:'Different testing windows and completed/pending counts.',
51:'Only the debt level is supplied. Has risen also asserts a change; an earlier level is missing. Initially considered a possible support, rejected on full-proposition review before inference.',52:'Same event as selected Kenya sanitation packet; no new support.',53:'Policy clarification does not establish the exact July utterance.',54:'Chosen is not a closed purchase deal.',55:'Telephone prefix is not a quantity/time assertion.',56:'Rules text does not resolve every alleged discriminatory practice.',57:'Unlikely to reopen is weaker than will keep closed; exceptions remain.',58:'Phone number is an identifier.',59:'Prediction versus actual payment; rounded amounts and subsidy causation.',60:'Actual funding purposes do not verify the Facebook attribution and production claim.',
63:'Probable ore estimate differs from discovered quantity.',70:'E2 affirms a stock, not 1.9 million more; E4 discussion is not a clear independent baseline count.',74:'Well over is an undefined degree; cumulative scope and differing job categories remain. Kept as review-eligible, not forced into support.',
77:'Conflicting testing counts and tests versus people.',79:'Buhari denial does not establish all APC campaign speech.',81:'Public health emergency differs from national emergency.',88:'Built may mean original construction or rebuilding.',90:'Rank and time differ; COVID-19 identifier alone.',95:'Public financial records oppose unclear origin; no support.',
107:'Sex-specific pension ages differ from the unqualified claim.',108:'Kenya claim with South Africa denominators.',110:'Quoted governor claim is attribution, not independent confirmation; USD external debt is not total naira debt.',111:'Departure does not establish firing.',114:'Policy entitlement differs from actual phone time.',118:'Rounded benefit estimates differ; everyone else is not established.',
125:'Deaths/casualties, geography and cutoff differ; arithmetic answer is itself inconsistent.',128:'Evidence repeats Odinga attribution, not the actual allocation.',129:'Media report existence does not establish all purchase details or seven-year history.',135:'2020 data explicitly absent.',138:'Pandemic forecasts do not verify the specified speech.',139:'6% increase supported; all-time record not established.',141:'Possible supportive treatment does not establish dose, schedule or cure.',
152:'Study recommendation differs from what this doctor said.',154:'Prior promise does not establish the later denial utterance.',156:'Some event details supported, but the AR-15 weapon detail is absent from retained QA.',157:'Standby specifications differ from powered-off storage.',164:'World rank does not establish first in Africa.',166:'Projection year and rounding unspecified.',167:'Contested attribution and motive, not full support.',169:'Proposed versus paid, rounding and allocation year.',172:'Competing report and joint denial.',173:'Deal purchases differ from annual boost and exact Trump utterance.',174:'Program operation does not establish Osinbajo saying it stopped.',177:'Women with high-risk conditions are not a count of pregnancies; no one-to-one mapping supplied.',178:'Several percentages and family/household units are not all established by the over-50% statistic.',
185:'Conflicting estimates and denominators.',186:'Definition of fully funded does not establish the voting count or eight-year causal claim.',187:'Non-Hispanic whites is not all whites.',189:'1600s are the seventeenth century, not the sixteenth.',190:'Different year, definition and cutoff.',192:'Most competitive is undefined; comparison years and experience differ.',195:'Firearms numbers do not establish the quoted Trump utterance; fiscal/calendar years differ.',201:'Same sanitation event as selected rank5.',204:'Population data do not establish the Becerra utterance.',206:'Murder counts cannot establish shootings/incarceration or uniqueness.',209:'Earliest observed onset does not prove actual first spread.',214:'County closures while Kemp held office do not establish his personal action.',216:'No scheduled appearance is not no pending case.',221:'Emissions discussion does not establish the inherited target deficit.',223:'Mean and median measures differ.',225:'Holocaust totals differ from the attributed Red Cross camp record.',227:'Different Azam Khan identity.',229:'Planned parent-company changes differ from completed Zara closures.',230:'No database result is not conclusive proof of no law.',234:'The quotation is supplied; its until-12-March duration is not.',235:'QA geographic scope is not explicitly bound to Ireland in the answer.',236:'Weekly totals differ from cumulative per-capita comparisons.',237:'Suspects described, but Bellingcat purpose and every date detail are not established.',240:'Theory attribution is not established causation.',
244:'Centenary and anniversary scopes differ.',246:'The register rule is affirmed, but the retained QA does not explicitly bind it to the claimed December7 election; conservative complete-support screen.',247:'Phone prefix only; police warning not established by PR confirmation.',251:'Rally date does not establish recruitment of actors.',253:'Photo provenance and legal prohibition do not establish actual forced-prayer practice.',254:'Quotation and withdrawal do not establish the March12 cutoff.',256:'Inherited historical ratio is not the asserted 1:220 recommendation.'}
IDENTIFIERS={22:False,27:True,29:True,30:True,31:True,34:True,40:True,48:True,66:True,69:True,71:True,75:True,80:True,89:True,99:True,100:True,104:True,109:True,119:True,121:True,122:True,123:True,124:True,137:True,147:True,151:True,153:True,161:True,163:True,176:True,194:True,197:True,202:True,205:True,217:True,224:True,226:True,231:True,233:True,245:True,250:True,255:True}

def cite(source,quote):return {'source':source,'quote':quote,'occurrence':0}
def fact(subject,attribute,kind,value,citations,**kw):
    return {'subject':subject,'attribute':attribute,'kind':kind,'value':value,'op':'eq','upper':'','unit':'','time':'','location':'','attribution':'','calculation':None,'citations':citations,**kw}
def build(rank,row):
    text=row['text'];C=lambda:[cite('claim',text)]
    E=lambda n:[cite(f'E{n}.question',row['evidence'][n-1]['question']),cite(f'E{n}.answer',row['evidence'][n-1]['answer'])]
    c=[];e=[];u=[];groups=[]
    def F(s,a,k,v,side='c',n=1,**kw):
        f=fact(s,a,k,v,C() if side=='c' else E(n),**kw);(c if side=='c' else e).append(f)
    if rank==0:
        F('South Korea','annual cost-sharing payment for American forces','number','500 million',unit='USD',time='prior to 2019; annually',location='South Korea')
        F('South Korea','annual cost-sharing payment for American forces','number','1.0389 trillion',side='e',unit='Won',time='2019',location='South Korea')
        F('South Korea','annual cost-sharing payment growth','number','8.2',side='e',unit='percent',time='2018 to 2019',location='South Korea')
        F('South Korea','annual cost-sharing payment for American forces','number','924 million',side='e',n=2,op='approx',unit='USD',time='2019',location='South Korea');u=['Prior to 2019']
    elif rank==3:
        F('Every UK taxpayer','additional annual bill under a Labour Government','number','2,400',unit='GBP',time='per year; future Labour Government',location='UK')
        F('Labour election manifesto','released','boolean','false',side='e',time='when this claim was made')
    elif rank==4:
        F('Pennsylvania','mail-in ballots rejected','boolean','true',location='Pennsylvania US')
        F('Pennsylvania','number of mail-in ballots rejected','number','372,000',unit='ballots',location='Pennsylvania US')
        F('Pennsylvania','mail-in ballots rejected','boolean','false',side='e',location='Pennsylvania US')
        groups=[{'name':'rejection of 372,000 mail-in ballots','core_any':[0,1],'rows':[0,1],'modifier_rows':[1]}]
    elif rank==5:
        F('Kenya','sanitation coverage','number','25',unit='percent',time='now',location='Kenya')
        F('Kenya','sanitation coverage','number','16',unit='percent',time='previous unspecified period',location='Kenya')
        F('Kenya','sanitation coverage','number','17',side='e',n=2,unit='percent',time='2019',location='Kenya')
        F('sewered sanitation coverage','definition','text','people served with flush or pour-flush to piped sewer systems as a percentage of utility service-area population',side='e')
        u=['Sanitation coverage'];groups=[{'name':'sanitation coverage change from16 to25','core_any':[0,1],'rows':[0,1],'modifier_rows':[0,1]}]
    elif rank==6:
        F('online slot machines','betting increase','number','25',unit='percent',time='during lockdown')
        F('online slot machines','number of players','number','2,095,824',side='e',unit='players',time='March 2019')
        F('online slot machines','number of players','number','2,618,165',side='e',unit='players',time='March 2020')
        F('online slot machines','users increase','number','25',side='e',unit='percent',time='March 2019 to March 2020')
        F('online slot machines','usage decrease','number','2',side='e',unit='percent',time='year on year');u=['Betting','during lockdown']
    elif rank==7:
        F('Dwayne Johnson','alive','boolean','false')
        F('Dwayne Johnson','age at death','number','47',unit='years')
        F('Dwayne Johnson','alive','boolean','true',side='e')
        groups=[{'name':'death at47','core_any':[0],'rows':[0,1],'modifier_rows':[1]}]
    elif rank==8:
        F('Bernie Sanders','arrested','boolean','true',time='1963')
        F('Bernie Sanders','cause of arrest','text','throwing eggs at black civil rights protestors',time='1963')
        F('Bernie Sanders','arrested','boolean','true',side='e',time='1963')
        F('Bernie Sanders','arrest charge','text','resisting arrest',side='e',n=3,time='Aug. 12, 1963')
        groups=[{'name':'arrest with alleged egg-throwing cause','core_any':[0],'rows':[0,1],'modifier_rows':[1]}]
    elif rank==9:
        F('80% of the population','share of land occupied','number','10',op='lt',unit='percent',location='South Africa',time='continues')
        F('EFF calculation','basis','text','ownership data and the size of the African and coloured population',side='e',n=2)
        F('EFF calculation','incorrect ownership assumptions','boolean','true',side='e',n=3,attribution='news24')
    elif rank==16:
        F('France','HCQ approved for treatment of Covid 19','boolean','true')
        F('HCQ trials','proved successful','boolean','true',time='before approval')
        F('hospitals','commenced using HCQ','number','800',unit='hospitals')
        F('France','HCQ approved for treatment of Covid 19','boolean','false',side='e',n=2)
    elif rank==149:
        for s,n in [('Sensex',1),('Nifty',2)]:
            F(s,'date of biggest single-day gain','date','20th September 2019',time='20/09/2009 to 20/09/2019',location='India')
            F(s,'date of biggest single-day gain','date','20/09/2019',side='e',n=n,time='20/09/2009 to 20/09/2019',location='India')
    elif rank==252:
        F('8 of the 10 most populous counties','car thefts increasing','boolean','true',location='Wisconsin US')
        F('8 of the 10 most populous counties','car thefts increasing','boolean','true',side='e',location='Wisconsin US')
        F('Milwaukee and Kenosha','car thefts decreased','boolean','true',side='e',n=3,location='Wisconsin US')
    elif rank==257:
        F('Nigeria','able to produce vaccines','boolean','true',time='1970s and 1980s')
        F('Nigeria','yellow fever vaccines produced','boolean','true',side='e')
        F('Nigeria','yellow fever vaccines produced','boolean','true',side='e',n=2,time='1976 to 1987')
    if not groups:groups=[{'name':f['subject']+' / '+f['attribute'],'core_any':[i],'rows':[i],'modifier_rows':[]} for i,f in enumerate(c)]
    out={'id':row['id'],'reference_relation':SELECTED[rank],'structure':{'claim':c,'evidence':e,'unrepresented':u},'claim_fact_groups':groups,
         'reviewer_type':'agent','human_confirmed':False,'rationale':NOTES[rank]}
    checked=engine.evaluate(out['structure'],row);require(checked['error'] is None,f"Reference execution: {row['id']}: {checked['error']}")
    out['reference_engine_label']=checked['relation'] or 'needs_review'
    return out

def main():
    p=read(POOL);ledger=[];inputs=[];refs=[]
    for rank,c in enumerate(p['candidates'][:258]):
        selected=rank in SELECTED
        note=NOTES.get(rank) or SPECIAL.get(rank)
        if not note and IDENTIFIERS.get(rank):note='Numeric token is a disease/technology/name identifier, not a measured quantity or dated event in the claim.'
        if not note:note='Retained QA does not support the entire claim: a stated assertion is either denied or not established. Non-support strata already filled; no finer label assigned.'
        label=SELECTED.get(rank)
        if rank in (10,11,12,13,14):label='unresolved'
        ledger.append({'rank_index':rank,'id':c['input']['id'],'rank_sha256':c['rank'],'selected':selected,'draft_class':label,
            'decision':'selected' if selected else 'exclude_identifier_or_history' if rank in (1,2,15) or IDENTIFIERS.get(rank) else 'stratum_full_or_not_complete_support',
            'reason':note})
        if selected:inputs.append(c['input']);refs.append(build(rank,c['input']))
    require(Counter(r['reference_relation'] for r in refs)==Counter({k:3 for k in set(SELECTED.values())}),'Strata')
    selection={'created_at_utc':now(),'pool_sha256':sha(POOL),'curator_sha256':sha(Path(__file__)),'screened_through_rank':257,
        'ledger':ledger,'additional_preview_only_ranks':[258,280],
        'reference_policy':'Full proposition relative to supplied QA, not live-world truth. Treat explicit responsive QA affirmations/denials as episode evidence. Publication dates are not event dates. Exact temporal, quantity, attribution and source-scope conditions cannot be silently dropped. Clarify materially ambiguous measure/period; missing evidence alone is unresolved.',
        'near_support_revision':'Rank51 was initially considered a possible support; before new inference, full-proposition review rejected it because has risen lacks an earlier level. No prediction was used.',
        'history_notes':['Rank2 patent episode conservatively excluded.','Selected Pennsylvania ballot-application episode differs from previously tested envelope requirements.','Selected French HCQ approval episode differs from prior lupus/global mortality HCQ cases.','Selected pairs have distinct article IDs and news events.'],
        'scope':'Same-Agent nonblind draft curation. No human confirmation, no upstream truth labels read for these decisions.',
        'license':p['license']}
    write_new(DEST/'selection.json',selection)
    bundle={'stage':'validation','inputs':inputs,'references':refs,'reference_status':'Agent drafts frozen before fresh-model inference; no human confirmation',
        'selection_sha256':sha(DEST/'selection.json'),'pool_sha256':sha(POOL),'selection':'First3 per declared stratum after conservative complete-proposition screening, rank order',
        'license':p['license']}
    write_new(DEST/'bundle.json',bundle)
    print({'samples':len(inputs),'classes':dict(Counter(r['reference_relation'] for r in refs)),
           'reference_engine_labels':dict(Counter(r['reference_engine_label'] for r in refs))})

if __name__=='__main__':main()
