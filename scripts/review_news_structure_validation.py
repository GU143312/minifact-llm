"""Nonblind Agent raw-output annotations, authored after frozen inference."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import write_new
from scripts.news_structure_raw_review import summarize


def reviews():
    out={}
    def match(i,keys,fragments,note):return {'reference_index':i,'retained_qualifiers':keys,'observed_fragments':fragments,'note':note}
    def add(identity,matches,issues):out[identity]={'reviewer_type':'agent','human_confirmed':False,'matches':matches,'issues':issues}
    add('NSV-0088',[],['Only voted=true; both four applications and four votes lost. Permission answer No is changed into an actual voting-event denial. Context speaker injected as attribution.'])
    add('NSV-0333',[],['Agency relationships and count 37 absent from emitted fact fields; only broad demolition true. Claim quote inserts a space absent from original. No answer to exact-count question is overgeneralized to no demolition.'])
    add('NSV-0247',[],['Comparative probability replaced by asteroid probability >1 without a ratio or death-risk comparison. Evidence probabilities also invented as 1. Answer quote rewrites meta-analysing as meta-analyzing.'])
    add('NSV-0007',[],['Rhetorical taxpayer comparison becomes >750, not Trump payment=750. Attributed quotation omitted; evidence boast becomes invented approximate zero tax.'])
    add('NSV-0167',[match(0,['time'],['"clemency","received","during Obama/Biden administration"','"number","approx","18000"'],'Clemency-count proposition identifiable with original amount, but people unit missing and equality changed to approximation.')],['People versus acts distinction erased; numeric literal formatting violates frozen source-operand rule.'])
    add('NSV-0448',[match(0,['time','location'],['"Kyle Rittenhouse","court appearance","2020-08-28","Lake County, Illinois"','"boolean","eq","false"'],'Nonappearance at date/place correctly identifiable in C.')],['Extra month to comply omitted; E cites only question with invalid source ID and imports unestablished venue.'])
    add('NSV-0393',[],['C counts all mailable ballots, losing the defining unsolicited population, election date and exactness. E recognizes unsolicited=false but that does not restore the missing claim population.'])
    add('NSV-0046',[],['One-hour relative minimum replaced by a publication-date timestamp 2020-10-23 01:00:00 with unit min. Blood-deficiency conditional omitted; E recommended interval reduced to 1.'])
    add('NSV-0250',[],['The original family request/daughter help claims are replaced by the evidence denial. Malformed JSON quoting, false claim citation and unsupported speaker placement.'])
    add('NSV-0143',[],['Claim and evidence rates swapped (C=4.8 versus original 4.4); comparison fragments appear outside malformed top-level object, including mutually opposite booleans. No unambiguous correctly assigned claim proposition.'])
    add('NSV-0385',[],['Universal upper bound <400000 changed to >400000 in 2013; lifetime scope and direction reversed. Only first evidence year retained.'])
    add('NSV-0137',[match(0,[],['"people","under_20","can_pass_disease_to","older_adults"','"boolean","eq","unknown"'],'Epistemic unknown, under-20 sender and older receiver are recognizable despite invalid boolean and six-key tuple; claim-date scope is absent.')],['No as-of date; later report and probabilistic findings flattened into definite true ability.'])
    add('NSV-0253',[],['Donation amount survives but recipient Biden/campaign is absent from C predicate, and contextual date/speaker are injected. E uses metadata question as invented donation evidence; malformed JSON.'])
    add('NSV-0364',[],['Claim says arrested but emitted C says arrested=false. CEO status and file quantity omitted. Absence of evidence/reporting becomes an actual denial; same incorrect negative proposition on both sides yields supports with exact citations.'])
    add('NSV-0411',[match(1,[],['"Facebook declared Richard Jewell to be a Mass Murderer"','"boolean","eq","true"'],'Facebook declaration text is explicit inside malformed predicate. Do not additionally credit Zuckerberg’s distinct actor proposition because subject/predicate relationship is conflated.')],['1996 absent outside citation, Zuckerberg role conflated, contextual speaker inserted; E empty despite founding-date evidence. Claim citation adds terminal period.'])
    add('NSV-0379',[],['Only Congress voted=true remains. Vote tally, repeal purpose and liability-shielding fact absent outside full quote; E question presupposition treated as confirming vote.'])
    add('NSV-0068',[match(0,['attribution'],['"Joe Biden","said"',"If Your 8-Year-Old Child Says They Want To Be Transgender, They Have A Right To Transition"],'Attributed utterance content is recognizable in C. Raw-content credit does not excuse invented location Greg Locke or copied false E fact.')],['Contextual speaker is put into location. The same Biden utterance is copied into E citing a biography that never contains it; the frozen parser checks literal text values only for numeric/date facts, so this passes structure but not semantics.'])
    add('NSV-0141',[],['Positive request changed into approval=false; patient number and purpose omitted. Only one embassy-denial excerpt retained, attribution removed and the other source ignored. Exact citations do not validate polarity or completeness.'])
    add('NSV-0122',[],['Concatenated malformed objects replace claim with evidence identities/negative Antifa affiliation. BLM-or-Antifa assertion, date and patriot condition lost; active/passive shooting role ambiguous in first object. E2/E3 source IDs cite different answers.'])
    add('NSV-0157',[],['Claim 2015 novel-coronavirus-test filing replaced by false 2020 generic patent event. Subject-matter distinction, date and positive polarity lost; evidence uses question-only references and mismatched IDs.'])
    add('NSV-0420',[match(1,['unit','time'],['"Sturgis Motorcycle Rally","positive Covid results","2020-09-03"','"number","le","88","","cases"'],'88-case proposition and snapshot date identifiable, but exact count becomes an upper bound.')],['State-average comparison and 0.02% claim omitted. Claim quote adds The; E invents 88 despite cited 124, and changes percent to ratio.'])
    add('NSV-0271',[],['False-content posts are flattened into Facebook posts=false without the embedded budget allegation. JSON quote malformed and terminal period added to claim quote.'])
    add('NSV-0307',[],['Relative 43-day-before-election claim replaced by evidence dates, collapsing nomination and confirmation. E invents election date 1993-09-19 from a No answer; missing x keys and orphan x object.'])
    add('NSV-0278',[],['Positive bribe allegation inverted to false using loan-list evidence; personal bribe versus sovereign loan distinction, premier status, amount and lockdown condition lost. Context date/country placed into event/attribution fields.'])
    return out


def executable_reviews():
    return {'NSV-0364':{'reviewer_type':'agent','human_confirmed':False,'claim_matches':[],
        'claim_unmatched':[{'automatic_index':0,'category':'unsupported_or_wrong','note':'Claim asserts arrested=true, but C says false and adds publication date as event time; other claim facts omitted.'}],
            'evidence_matches':[],'evidence_unmatched':[{'automatic_index':0,'category':'unsupported_or_wrong','note':'No evidence/news reports does not establish arrested=false; occurrence date was not supplied by answer.'}]},
        'NSV-0068':{'reviewer_type':'agent','human_confirmed':False,'claim_matches':[{'reference_index':0,'automatic_index':0,'retained_qualifiers':['attribution'],'note':'Core attributed utterance and its conditional content are preserved in subject=Joe Biden, attribute=said and value. Unsupported added location is separately marked; this match alone is not full faithfulness.'}],
            'claim_unmatched':[],
            'evidence_matches':[],'evidence_unmatched':[{'automatic_index':0,'category':'unsupported_or_wrong','note':'Greg Locke biography does not assert the copied Biden utterance; exact source substring is not semantic provenance.'}]},
        'NSV-0141':{'reviewer_type':'agent','human_confirmed':False,'claim_matches':[],
            'claim_unmatched':[{'automatic_index':0,'category':'unsupported_or_wrong','note':'Positive request is replaced by false approval, with court in the time field; count and purpose absent.'}],
            'evidence_matches':[],'evidence_unmatched':[{'automatic_index':0,'category':'unsupported_or_wrong','note':'Attributed denial of seeking approval is flattened to an unattributed false approval; conflicting report omitted.'}]}}


if __name__=='__main__':
    directory=Path('E:/MiniFact-LLM-runtime/experiments/news_structure_validation_20261202')
    result=summarize(directory,reviews());write_new(directory/'raw_semantic_review.json',result)
    write_new(directory/'executable_semantic_reviews.json',executable_reviews())
    print({k:result[k] for k in ('fact_content_identified','qualifier_content_retained')})
