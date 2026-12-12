"""Explicit nonblind Agent judgments after reading every development output."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now
BASE=Path('E:/MiniFact-LLM-runtime/experiments')
D=BASE/'source_isolation_dev_20261202'

def main():
    r=read(D/'registration.json');rows=[]
    core={'MFN-1520':[],'MFN-0224':['F1'],'MFN-2414':['F1'],'MFN-2804':[],'EB12':['F1'],'EB29':['F2'],'NSV-0364':[],'NSV-0068':[]}
    qualifiers={'MFN-1520':{'F1':['Q1','Q2','Q3']},'MFN-0224':{'F1':['Q1','Q2']},'MFN-2414':{'F1':['Q1','Q2']},'MFN-2804':{'F1':['Q1','Q2','Q4']},'EB12':{'F1':['Q1']},'EB29':{'F2':['Q1','Q2']},'NSV-0364':{},'NSV-0068':{}}
    errors={
      'MFN-1520':['Imports context speaker as asserted attribution.'],
      'MFN-0224':['Imports context speaker as asserted attribution.'],
      'MFN-2414':['Invents election day and a publication-day endpoint; SC also imports speaker attribution.'],
      'MFN-2804':['Changes an exact23million into approximation; imports context attribution.'],
      'EB12':['Adds publication day as rearrangement day and context country as asserted location.'],
      'EB29':['Attaches1.5crore to doses launched; adds exact days and speaker attribution; upper150000000 is inconsistent with1.5crore. SF additionally inserts publication date as administration time.'],
      'NSV-0364':[],'NSV-0068':[]}
    notes={
      'MFN-1520':'Report amount/bound/year survive in a partial fragment, but the structured fields omit journalists as the target. The full-source quote is not enough to identify the complete reference core. Numeric50 is semantically fifty but fails the literal-operand contract.',
      'MFN-0224':'First amount and year survive. The double relation is absent; SC substitutes an unquoted calculated0.625million rather than representing the stated relation. Wrong occurrence indices are citation errors, separately counted.',
      'MFN-2414':'The5.5million new-jobs core and November2016 start survive, but exact start/end days add unsupported scope. SC occurrence1 is invalid.',
      'MFN-2804':'Only the starting23million expenditure fragment survives. It does not express the rise,44million endpoint or21million change. Credit only the starting amount/year/currency as partial qualifiers.',
      'EB12':'Rearranged and purpose are expressed, including in the incomplete free JSON. Added event date/location prevent full fidelity.',
      'EB29':'SF has a separate administered1.5crore-doses predicate with nearly; children are absent and the time is invented. SC only emits number of doses launched, so neither complete rollout fact nor administration fact is identified.',
      'NSV-0364':'All claim facts are silently omitted; empty arrays are not successful extraction.',
      'NSV-0068':'The attributed Biden statement is silently omitted; empty arrays are not successful extraction.'}
    for row in r['inputs']:
        ident=row['id']
        for arm in r['arms']:
            joint=arm.startswith('J');sc_eb29=arm=='SC' and ident=='EB29'
            errs=[] if joint else list(errors[ident])
            if arm=='SC' and ident=='MFN-0224':errs+=['Invents a derived0.625million as a literal source operand and makes it approximate.']
            contamination=(arm=='JC' and ident in ('MFN-1520','MFN-2804','EB12','EB29','NSV-0364','NSV-0068')) or (arm=='SC' and ident in ('MFN-1520','EB12'))
            rows.append({'id':ident,'arm':arm,'identified':[] if joint or sc_eb29 else core[ident],
              'retained_qualifiers':{} if joint or sc_eb29 else qualifiers[ident],
              'introduced_claim_errors':errs,'evidence_to_claim_change':False,'claim_to_evidence_change':contamination,
              'note':('Joint output has an empty claim array. No fact/qualifier credit is inferred from evidence or source quotations. '+('Evidence includes a claim-derived assertion absent from its cited answer.' if contamination else '')) if joint else notes[ident]})
    out={'created_at_utc':now(),'reviewer':'Agent','human_confirmed':False,'blind':False,'run_sha256':sha(D/'run.json'),
         'script_sha256':sha(Path(__file__)),'rubric_sha256':sha(BASE/'source_isolation_review_20261202/rubric.json'),'rows':rows}
    write_new(BASE/'source_isolation_review_20261202/dev_annotations.json',out)

if __name__=='__main__':main()
