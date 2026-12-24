"""Pre-inference Agent draft references for the ranked natural-news holdout."""
import copy
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from news_structure import engine
from news_structure.semantic_units import groups

DIRECTORY=Path('E:/MiniFact-LLM-runtime/experiments/news_structure_selection_20261202')
# Manual eligibility/event screen, in rank order, before ANY holdout inference.
EXCLUSIONS={
 'NSV-0097':'Conservative historical Trump sexual-allegation rumor-family overlap (historical claim: Soros and Clinton paid women to accuse Trump). Text allegation does not require reading an image.',
 'NSV-0056':'COVID-19 is an identifier, not a quantity/date; also same Trump COVID diagnosis episode as historical treatment claim.',
 'NSV-0178':'Su-30 is a model identifier, not a quantity or time condition.',
 'NSV-0033':'Historical US 2018/2019 seasonal flu death-toll claim overlaps this year-comparison event family.',
 'NSV-0289':'COVID-19 is an identifier; no quantity/time assertion in claim.',
 'NSV-0312':'COVID-19 is an identifier; same Trump diagnosis episode already exposed.',
 'NSV-0131':'COVID-19 is an identifier; no quantity/time assertion in claim.',
 'NSV-0489':'Same Rittenhouse Kenosha shooting/proceedings event family as earlier retained NSV-0448.',
 'NSV-0418':'Conservatively exclude US age-of-consent lowering rumor family already represented by historical Biden/Ginsburg claims.',
 'NSV-0114':'Same Trump sexual-allegation rumor family screened above.',
 'NSV-0062':'5G is a technology name, not a quantity/time assertion.',
 'NSV-0403':'53 is a street address, not a quantity/time assertion.',
 'NSV-0193':'Same historical Trump positive COVID diagnosis episode.',
}


def curate():
    pool=read(DIRECTORY/'selection_pool.json');selection=read(DIRECTORY/'selection.json')
    require(selection['selected']=='compact','Unexpected selected interface')
    chosen=[];screen=[]
    for x in pool['candidates']:
        identity=x['input']['id'];reason=EXCLUSIONS.get(identity)
        screen.append({'id':identity,'rank':x['rank'],'excluded':reason is not None,'reason':reason or 'Distinct substantive event/rumor; quantity or temporal assertion retained.'})
        if reason is None:chosen.append(x)
        if len(chosen)==24:break
    require(len(chosen)==24 and chosen[-1]['input']['id']=='NSV-0278','Selection ordering changed')
    refs=[]
    for item in chosen:
        row=item['input'];identity=row['id'];c=[];e=[];unrepresented=[];fact_groups=None
        def f(side,subject,attribute,value='true',kind='boolean',op='eq',unit='',time='',location='',attribution='',qa=1,upper=''):
            citations=([{'source':'claim','quote':row['text'],'occurrence':0}] if side=='claim' else
                [{'source':f'E{qa}.{part}','quote':row['evidence'][qa-1][part],'occurrence':0} for part in ('question','answer')])
            target=c if side=='claim' else e
            target.append({'subject':subject,'attribute':attribute,'time':time,'location':location,'attribution':attribution,
                'kind':kind,'op':op,'value':value,'upper':upper,'unit':unit,'calculation':None,'citations':citations})
        def group(name,rows,core=None,modifiers=None):return {'name':name,'rows':rows,'core_any':core or rows,'modifier_rows':modifiers or []}
        if identity=='NSV-0088':
            f('claim','unnamed man','ballot applications received','four','number',unit='applications',time='2020 election')
            f('claim','unnamed man','votes cast','four','number',unit='votes',time='2020 election')
            f('evidence','US voter','permitted to vote more than once','false',location='United States',qa=1)
            f('evidence','ballot application','same as vote ballot','false',qa=2)
            label='unresolved';note='A prohibition on multiple voting and distinct document types do not establish what this individual actually received or did.'
        elif identity=='NSV-0333':
            f('claim','Development Control Department','department of AMMC')
            f('claim','AMMC','agency of FCTA',location='Nigeria')
            f('claim','Development Control Department of AMMC','estates marked for demolition','37','number',unit='estates',time='2020',location='Nigeria')
            f('evidence','AMMC','marked 37 estates for demolition','false',time='2020',location='Nigeria')
            label='contradicts';note='The responsive No denies the demolition proposition; linking the department to its parent agency and negating an exact count requires semantic bridges the calculator may lack. Appositives remain claim facts.'
        elif identity=='NSV-0247':
            f('claim','asteroid impact versus COVID-19 death','first event has higher probability',time='02/11/2020')
            f('evidence','asteroid 2018VP1','probability of entering Earth atmosphere','0.41%','number',unit='percent',qa=1)
            f('evidence','COVID-19','infection fatality rate','0.68%','number',unit='percent',qa=3)
            f('evidence','COVID-19','infection fatality rate uncertainty','0.53%','number',op='between',upper='0.82%',unit='percent',qa=3)
            unrepresented=[row['text']]
            label='needs_review';note='Unspecified population, infection conditioning and time horizon make these probabilities incommensurable; atmosphere entry is not necessarily ground impact. The complete comparison is not faithfully expressible as a numeric ratio here.'
        elif identity=='NSV-0007':
            f('claim','Donald Trump','tax paid','$750','number',unit='USD')
            f('claim','Donald Trump','quoted justification','Because I’m smart. I know how to game the system.','text',attribution='Donald Trump')
            f('evidence','Donald Trump','federal income tax paid','$750','number',unit='USD',time='2017',qa=1)
            f('evidence','Donald Trump','boast about being smart for not paying taxes','true',time='2016 electoral debate',qa=2)
            label='unresolved';note='Rhetorical question is not a universal measured tax comparison. Packet supplies a specific 2017 payment and a boast, not the entire quoted wording or a year for the claim payment.'
        elif identity=='NSV-0167':
            f('claim','Obama/Biden administration','clemency recipients','18,000','number',unit='people',time='Obama/Biden administration')
            f('evidence','Obama/Biden administration','clemency actions','1,927','number',unit='acts',time='Obama/Biden administration')
            label='unresolved';note='People and acts are different units. No one-person-per-act mapping is supplied; do not silently replace the requested count.'
        elif identity=='NSV-0448':
            f('claim','Kyle Rittenhouse','appeared at court hearing','false',time='28 August 2020',location='Lake County, Illinois')
            f('claim','Kyle Rittenhouse','extra time given to comply with appearance','month','text',time='after 28 August 2020',location='Lake County, Illinois')
            f('evidence','Kyle Rittenhouse','appeared at first hearing','false',time='28 August 2020',qa=1)
            f('evidence','Kyle Rittenhouse initial hearing','delayed by judge','true',qa=2)
            label='unresolved';note='Nonappearance and delay are established; neither one-month duration, venue nor a requirement to comply follows from these short answers.'
        elif identity=='NSV-0393':
            f('claim','US 2020 election voters','unsolicited ballots to be mailed','80 million','number',unit='ballots',time='November 3 2020 election',location='United States')
            f('evidence','US election','total mail ballots expected to be cast','80 million','number',op='approx',unit='ballots',qa=1)
            f('evidence','estimated 80 million mail ballots','all unsolicited','false',qa=2)
            label='contradicts';note='Explicit answer denies that all 80 million are unsolicited. Total expected mail ballots are not unsolicited ballots; this is a set/count bridge, not simple equal-number agreement.'
        elif identity=='NSV-0046':
            f('claim','newborn umbilical cord','recommended minimum delay before cutting','1','number',unit='hours',time='after birth')
            f('claim','cutting umbilical cord before one hour','causes insufficient neonatal blood immediately after birth')
            f('evidence','newborn umbilical cord','recommended clamping delay','1','number',op='between',upper='3',unit='minutes',time='after birth')
            label='unresolved';note='An alternative recommended delay does not explicitly establish or refute the claimed conditional blood-deficiency mechanism. Recommendation is not an exclusive prohibition. Unicode 1–3 interval retained in citation.'
        elif identity=='NSV-0250':
            s='Sripathi Panditaradhyula Balasubrahmanyam'
            f('claim',s,'legendary Indian singer')
            f('claim',s+' family','asked Tamil Nadu government for hospital-bill help',time='after singer death')
            f('claim','Venkaiah Naidu daughter','stepped in to pay singer hospital bills',time='after singer death')
            f('claim','Venkaiah Naidu','Vice President')
            f('evidence',s+' family','denied bundled hospital-bill rumors','true',attribution='family statement')
            label='needs_review';note='A bundled quoted denial mentions the Vice President, not precisely his daughter, and mixes several allegations. The intended scope of the denial needs adjudication; do not fabricate exact negated atomic answers.'
        elif identity=='NSV-0143':
            f('claim','New Zealand','pension spending share of GDP','4.4','number',unit='percent of GDP',time='current at claim date')
            f('claim','New Zealand','spends less on pensions than most wealthy countries',time='current at claim date')
            f('evidence','New Zealand','pension spending share of GDP','4.8%','number',unit='percent of GDP',time='current at claim date',qa=1)
            f('evidence','New Zealand','spends less on pensions than most wealthy countries',time='current at claim date',qa=2)
            label='contradicts';note='Both numbers denote percentage points of GDP, not fractions; 4.8 differs from 4.4. Responsive current question and present-tense claim share the claim-date context.'
        elif identity=='NSV-0385':
            f('claim','Joe Biden','maximum annual earnings to date','$400,000','number',op='lt',unit='USD',time='any year through claim date')
            for year,amount in [('2013','$407,009'),('2017','$11,031,309'),('2018','$4,580,437')]:
                f('evidence','Joe Biden','gross annual income',amount,'number',unit='USD',time=year)
            label='contradicts';note='A prior-year income above the universal lifetime annual bound is a counterexample. This requires a quantified-time/maximum bridge, absent from exact target matching.'
        elif identity=='NSV-0137':
            f('claim','people under 20','transmission to older adults is known','false',time='as of 2020-10-08')
            f('evidence','people under 20','can transmit COVID-19 to older adults','true',qa=1)
            f('evidence','younger people','suggested transmission to older people','true',time='report released 2020-10-09',qa=2)
            f('evidence','children','SARS-CoV-2 transmission highly likely','true',qa=3)
            label='needs_review';note='Knowledge as of Oct 8 cannot be inferred without checking availability dates; one cited report is Oct 9. Other answers are undated and vary in strength. Ability and known ability are distinct.'
        elif identity=='NSV-0253':
            f('claim','Nigerian government','donation to Joe Biden presidential campaign','$600 million','number',unit='USD',time='2020 campaign')
            f('evidence','Nigerian donation allegation','credible news reports exist','false',qa=1)
            f('evidence','Nigeria or Lai Mohammed','listed as Biden campaign FEC donors','false',qa=3)
            f('evidence','foreign countries or nationals','allowed to donate to US presidential campaigns','false',qa=4)
            label='unresolved';note='No reporting/list entry and legal prohibition do not by themselves prove that the alleged donation never occurred.'
        elif identity=='NSV-0364':
            f('claim','Reed Hastings','Netflix CEO')
            f('claim','Reed Hastings','arrested by FBI',time='after being caught with child pornography')
            f('claim','Reed Hastings','child pornography files possessed','13,000','number',unit='files')
            f('evidence','Reed Hastings arrest allegation','evidence or news reports exist','false')
            label='unresolved';note='An absence-of-reporting answer is not an explicit denial of the alleged event; question presupposition does not verify CEO status.'
        elif identity=='NSV-0411':
            for subject in ('Mark Zuckerberg','Facebook'):
                f('claim',subject,'declared Richard Jewell a mass murderer',time='1996')
            f('evidence','Facebook','founding date','February 4, 2004','date',qa=1)
            f('evidence','Mark Zuckerberg','age','12','number',unit='years',time='1996',qa=2)
            label='contradicts';note='Facebook could not make a corporate declaration before its founding. Age 12 alone does not refute Zuckerberg speaking. Temporal existence bridge is required.'
        elif identity=='NSV-0379':
            f('claim','US Congress','vote to add Section 230 repeal to annual defense bill','49-46','text',time='December 2020')
            f('claim','Section 230','shields online platforms from liability for user-generated content')
            f('evidence','Section 230','shields online providers from lawsuits over user-generated content','true',time='1996 Act',qa=1)
            f('evidence','49-46 vote','purpose','to be a Member of the Federal Communications Commission','text',qa=2)
            f('evidence','2021 bill','mentions Section 230','false',qa=3)
            label='needs_review';note='Claim date is September but claim asserts a December 2020 vote; identifying this annual defense bill with the question’s 2021 bill needs clarification. Do not silently resolve bill identity or chronology.'
        elif identity=='NSV-0068':
            f('claim','Joe Biden','said','If Your 8-Year-Old Child Says They Want To Be Transgender, They Have A Right To Transition','text',attribution='Joe Biden')
            f('evidence','Greg Locke','Founding and Lead Pastor of Global Vision Bible Church',location='Mount Juliet, Tennessee')
            label='unresolved';note='Evidence is only the contextual poster’s biography, not Biden’s words. Preserve age, conditional self-identification and right-to-transition wording as quoted content.'
        elif identity=='NSV-0141':
            f('claim','China','seeks court approval to kill coronavirus patients')
            f('claim','China proposed killing','target patient count','20,000','number',op='gt',unit='patients')
            f('claim','China proposed killing','purpose','avoid further spread of the virus','text')
            f('evidence','China','seeks court approval to kill coronavirus patients','false',attribution='Chinese embassy in The Bahamas',qa=1)
            f('evidence','China','seeks court approval to kill coronavirus patients','true',attribution='Local Correspondent report',qa=2)
            fact_groups=[group('court approval request with proposed count and purpose',[0,1,2],[0],[1,2])]
            label='needs_review';note='Packet contains an attributed embassy denial and an attributed report asserting the allegation. No source-priority rule is frozen; retain conflict and attribution rather than pick a source or treat both quoted positions as unattributed truth.'
        elif identity=='NSV-0122':
            f('claim','Denver protest shooter','BLM or antifa activist')
            f('claim','Denver protest shooter','shot and killed a patriot',time='October 10, 2020',location='Denver, Colorado')
            f('evidence','Denver protest victim','identity','Lee Keltner','text',time='October 10, 2020',location='Denver, Colorado',qa=1)
            f('evidence','Lee Keltner shooter','identity','Matthew Dolloff.','text',qa=2)
            f('evidence','Matthew Dolloff','working as security guard for 9News','true',qa=3)
            f('evidence','Matthew Dolloff','affiliated with Antifa','false',qa=4)
            label='unresolved';note='No-Antifa does not refute a BLM-or-Antifa disjunction; security work does not exclude political affiliation. Patriot is an evaluative description not established by victim identity.'
        elif identity=='NSV-0157':
            f('claim','Richard A. Rothschild novel-coronavirus-test patent','filing date','2015','date')
            f('evidence','Richard A. Rothschild novel-coronavirus-test patent','filing date','May 2020','date',qa=1)
            f('evidence','novel-coronavirus-test patent','continuation of earlier application','true',qa=3)
            f('evidence','2015 application','mentions coronavirus or COVID-19','false',qa=5)
            label='contradicts';note='Responsive answer dates the novel-coronavirus-test filing to 2020; earlier biometric application is not the same asserted subject matter.'
        elif identity=='NSV-0420':
            f('claim','Sturgis rally','positive COVID rate no higher than South Dakota average',time='as of 2020-09-03')
            f('claim','Sturgis rally','positive tests','88','number',unit='cases',time='as of 2020-09-03')
            f('claim','Sturgis rally attendees','infection rate','0.02%','number',unit='percent',time='as of 2020-09-03')
            f('evidence','Sturgis rally South Dakota residents','confirmed cases','124','number',unit='cases',time='as of 2020-09-08',qa=2)
            f('evidence','Sturgis rally attendees','infection rate','0.09%','number',unit='percent',time='as of 2020-09-08',qa=2)
            label='unresolved';note='Later cumulative counts do not refute an earlier snapshot; state-average comparison is missing. Claim date Sep 3 is earlier than explicit evidence Sep 8, and resident-only cases differ from all attendees.'
        elif identity=='NSV-0271':
            f('claim','Facebook posts','allege Philippine VP demanded multi-billion-dollar 2021 office budget')
            f('claim','allegation of Philippine VP multi-billion-dollar 2021 office budget demand','false')
            f('evidence','Philippine Vice President office','initial budget submitted','720 million','number',unit='PHP',time='2021')
            f('evidence','Philippine Vice President office','initial budget submitted','$14.8 million','number',unit='USD',time='2021')
            f('evidence','Philippine Vice President office','budget approved','679 million','number',unit='PHP',time='2021')
            label='unresolved';note='The supplied claim itself says False Facebook posts claim: do not flatten it into a true demand. Budget excerpt addresses amount but does not establish existence/content of the Facebook posts. Source is a headline-shaped metaclaim.'
        elif identity=='NSV-0307':
            for event in ('nomination','confirmation'):
                f('claim','Ruth Bader Ginsburg',event+' interval before election','43','number',unit='days')
            f('evidence','Ruth Bader Ginsburg','nomination date','June 15, 1993','date',qa=1)
            f('evidence','Ruth Bader Ginsburg','confirmation date','August 3, 1993','date',qa=1)
            f('evidence','Ruth Bader Ginsburg','election 43 days after confirmation','false',qa=2)
            label='contradicts';note='Explicit No denies the claimed confirmation-to-election interval. Two events have distinct dates; numeric interval versus negated relational proposition requires a bridge.'
        elif identity=='NSV-0278':
            f('claim','Daniel Andrews','Premier of Victoria',location='Australia')
            f('claim','Daniel Andrews','accepted multi-million-dollar IMF bribe',time='COVID-19 pandemic',location='Victoria')
            f('claim','Daniel Andrews alleged IMF bribe','conditional on unnecessary Victoria lockdown',time='COVID-19 pandemic',location='Victoria')
            f('evidence','Victoria','borrowed from IMF','false',qa=1)
            f('evidence','Australia or Victoria','on IMF outstanding loan list','false',qa=2)
            fact_groups=[group('premier status',[0]),group('alleged bribe with lockdown condition',[1,2],[1],[2])]
            label='unresolved';note='A bribe is not a sovereign loan. No borrowing/listing cannot refute a personal bribe with the alleged condition; premier status is not established by question presupposition.'
        else:raise ValueError(identity)
        ref={'id':identity,'event_group':identity,'reference_relation':label,'structure':{'claim':c,'evidence':e,'unrepresented':unrepresented},
            'reviewer_type':'agent','human_confirmed':False,'note':note,'source_index':item['source_index'],'source_article':item['article']}
        if fact_groups:ref['claim_fact_groups']=fact_groups
        # Validate representation BEFORE inference, without using the engine's
        # prediction to rewrite the independently reasoned reference relation.
        out=engine.evaluate(ref['structure'],row)
        require(out['status']!='needs_review_invalid_structure',identity+': '+str(out.get('error')))
        require(sorted(i for g in groups(ref) for i in g['rows'])==list(range(len(c))),'Fact grouping partition')
        refs.append(ref)
    result={'stage':'validation','created_at_utc':now(),'inputs':[x['input'] for x in chosen],'references':refs,
        'reference_status':'Agent-authored, nonblind to evidence, frozen before model inference; no human gold and no upstream labels used',
        'selection':'First 24 eligible rank-ordered packets after semantic quantity/time and conservative event screening; no label balancing',
        'selection_pool_sha256':sha(DIRECTORY/'selection_pool.json'),'interface_selection_sha256':sha(DIRECTORY/'selection.json'),
        'curator_source_sha256':sha(Path(__file__)),'screen':screen,
        'selection_clarification':'The lexical numeric filter admits identifiers (COVID-19, 5G, model numbers, street numbers); semantic screening removes these unless the claim also asserts a quantity or time. This pre-inference correction is recorded, not a hidden model-outcome exclusion.',
        'event_screen_limit':'Same Agent manual screen plus text/article checks; conservative rumor-family exclusions; not independently verified event-disjointness or absence of pretraining overlap.',
        'license':pool['license'],'upstream_sha256':pool['source_sha256']}
    write_new(DIRECTORY/'validation_bundle.json',result)
    print({'selected':len(refs),'screened':len(screen),'claim_constraints':sum(len(r['structure']['claim']) for r in refs),'claim_facts':sum(len(groups(r)) for r in refs)})
    return result


if __name__=='__main__':curate()
