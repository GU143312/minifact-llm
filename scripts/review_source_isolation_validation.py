"""Nonblind Agent review of the frozen fresh-news outputs, no prediction changes."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
BASE=Path('E:/MiniFact-LLM-runtime/experiments');D=BASE/'source_isolation_validation_20261202'

# Written after reading each completed output. Empty/invalid packets remain in
# every denominator. These judgments must not alter inference or references.
REVIEWS={
 'SIN-train-2587':([],{},[],False,'Both split arrays are empty; no annual payment fact or comparison period is represented.'),
 'SIN-train-1524':(['F1'],{'F1':['Q1','Q2','Q3','Q4']},['Drops conditional Labour government; replaces future scope with publication day; adds Conservative Party attribution and approximation.'],False,'The additional2400annual bill for every UK taxpayer is identified; the future Labour-government condition is missing. Whitespace-normalized quote and occurrence1 fail the separate citation contract.'),
 'SIN-dev-0083':(['F1'],{'F1':['Q1','Q2','Q3']},['Turns the exact count into approximate and adds publication day and The Blaze attribution.'],False,'The rejection predicate,372000count,mail-in ballots and Pennsylvania are present. Added scope and approximate operator prevent full fidelity; occurrence1 is invalid.'),
 'SIN-train-0245':([],{'F1':['Q2','Q3','Q4']},['Both16% and25% are placed at the same current time, losing the change; exact figures become approximate and speaker attribution is added.'],False,'The current25% and general sanitation/percentage concepts survive as fragments. The previous16% is falsely rendered as now16%, so no complete change core or previous-period qualifier credit. The invented second quote is not a literal source.'),
 'SIN-train-0309':(['F1'],{'F1':['Q1','Q3']},['Changes increase25% to greater-than25%; substitutes publication date for during-lockdown scope and adds speaker/country.'],True,'Betting increase at the25%value is identified, but bound and time are wrong. E repeats usage+25% although the answer distinguishes users+25% and usage-2%; the question also carries the misleading premise, so this is candidate contamination, not causal proof.'),
 'SIN-train-1516':(['F1'],{},['Encodes47 as an approximate date, not an age; adds death day from publication date and US location.'],False,'Death event is identified. The age is not faithfully typed: kind=date,value47; a full-source quote cannot fix it. The position occurrence1 is invalid.'),
 'SIN-train-2531':([],{},[],False,'The claim is silently empty. E has duplicate arrest-year facts and fabricated question/answer concatenations cited as question text; no answer citations. These do not supply the missing original arrest-cause claim.'),
 'SIN-train-2745':([],{'F1':['Q3','Q4']},['Uses at-least80% as a land occupancy distribution, losing the population denominator and below10%land constraint; adds context attribution.'],False,'Occupation and South Africa survive as partial concepts.80%of people occupying less than10%of land is not represented; the upper100 is unasserted. E is better grounded but cannot repair C.'),
 'SIN-train-0152':([],{},[],False,'All three original facts (approval, successful trials,800hospital uptake) are silently omitted; both split arrays are empty.'),
 'SIN-train-1734':([],{},[],False,'Both original index propositions are omitted. E contains a Sensex date but mixes citations and does not preserve both index identities or the ten-year comparison window; it cannot fill empty C.'),
 'SIN-train-1224':([],{},[],False,'The whole8-of10county theft-increase proposition is silently omitted. No credit is inferred from evidence facts or quotations.'),
 'SIN-train-0707':(['F1'],{'F1':['Q1','Q2','Q3']},['Adds Sam Ohuabunwa as asserted attribution and uses approximation on a text capability assertion.'],False,'The vaccine-production capability core and both decades are present; it does not demand production every year. Speaker attribution is unasserted, text/approx violates the typed contract, and occurrence1 is invalid.'),
}
JC_CANDIDATES={'SIN-dev-0083','SIN-train-0245','SIN-train-0309','SIN-train-2745'}

def main():
    r=read(D/'registration.json');run=read(D/'run.json');rows=[]
    require(set(REVIEWS)=={x['id'] for x in r['inputs']},'Every fresh output needs explicit review before saving')
    for row,saved in zip(r['inputs'],run['results']):
        ident=row['id'];core,q,errors,candidate,note=REVIEWS[ident]
        from source_isolation.interface import decode
        j=decode(saved['calls']['JC_joint']['generation'],row,'joint')
        require(j['value'] is not None and j['value']['claim']==[],'Joint output needs nonempty-content review')
        rows.append({'id':ident,'arm':'JC','identified':[],'retained_qualifiers':{},'introduced_claim_errors':[],
            'evidence_to_claim_change':False,'claim_to_evidence_change':ident in JC_CANDIDATES,
            'note':'Empty claim array; no original facts/qualifiers represented. '+('E contains an original-claim-aligned assertion not supported by the answer. Source correspondence is not proof of the causal origin of the error.' if ident in JC_CANDIDATES else 'Evidence quotations cannot substitute for original-claim extraction.')})
        rows.append({'id':ident,'arm':'SC','identified':core,'retained_qualifiers':q,'introduced_claim_errors':errors,
            'evidence_to_claim_change':False,'claim_to_evidence_change':candidate,'note':note})
    write_new(BASE/'source_isolation_review_20261202/validation_annotations.json',{'created_at_utc':now(),'reviewer':'Agent','human_confirmed':False,'blind':False,
        'run_sha256':sha(D/'run.json'),'script_sha256':sha(Path(__file__)),'rubric_sha256':sha(BASE/'source_isolation_review_20261202/rubric.json'),'rows':rows})

if __name__=='__main__':main()
