"""Explicit Agent alignments, bound to audited raw outputs, not predictor data."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.minimal_claims_run import D

def m(r,a,q):return {'reference_index':r,'automatic_index':a,'retained':q}
def rv(matches,note,evidence,non_atomic=(),errors=(),extra=()):
    return {'matches':matches,'note':note,'evidence_review':evidence,'non_atomic':list(non_atomic),
        'introduced_errors':list(errors),'extra_claims':list(extra)}
R3={
 'T1':rv([m(0,0,[0]),m(1,0,[0])],'Both events and dates retained in one unsplit assertion; mentioned facts are not independently emitted facts.',
         'Both E texts express the respective events/dates. The closing quote is a paraphrase absent from the answer.',[0]),
 'T2':rv([m(0,0,[0,1])],'Negation and by-May cutoff retained.','E approval in April correctly uses responsive question context and literal answer quote.'),
 'T3':rv([m(0,0,[0]),m(1,0,[0,1,2])],'Launch and administered quantity remain combined; nearly/doses/by-June and launch-March attach correctly.',
         'E preserves about10000people and June2023; it does not replace people with doses. Its quote expands it to the Luma vaccine, so the quote is absent from the answer.',[0]),
 'T4':rv([m(0,0,[1])],'Speaker attribution retained but Tuesday omitted. Quote changes lowercase the to uppercase The, so literal location fails.',
         'E first assertion is supported by responsive Yes, but both quotes are paraphrases absent from the answer; second this is not self-contained.'),
 'T5':rv([m(0,0,[0]),m(1,1,[0])],'Speaker identities remain distinct, but later ordering for Bea is omitted. Full speaker-containing quotations are unique.',
         'E second fact leaves same thing unresolved and invents a quote; later ordering is also omitted.'),
 'T6':rv([m(0,0,[0]),m(1,1,[0])],'Transfer and safe-placement are split; he becomes Oren. Second standalone text omits red, so its red-folder identity qualifier is not credited from the other item.',
         'E desk location is retained but explicit not-in-safe is omitted. Extra Elin-transfer assertion promotes a question premise beyond the answer; the answer quote alone does not assert that transfer.'),
 'T7':rv([m(0,0,[0,2])],'First item asserts all six were replaced, contradicting the exception. A separate correct exception does not repair the unconditional first item.',
         'E five replacements and door exception are retained with literal quotes, but Hall K is not independently resolved and the second item uses the one without naming a lamp.',errors=[{'index':0,'note':'All six replaced is false relative to source exception.'}],
         extra=[{'index':1,'category':'valid_extra','note':'Source-supported door exception, but not scoped into the contradictory all-six assertion.'}]),
 'T8':rv([m(0,0,[0]),m(1,0,[0])],'Audit end and later resignation both retained in one unsplit statement. July modifies audit end, not necessarily resignation.',
         'E retains absence of record rather than a denial, but adds after-audit timing to finding a record and invents a longer quote absent from the answer.',[0]),
}
R7={
 'T1':rv([m(0,0,[]),m(1,1,[0])],'Events are split, but opening year is changed from 2020 to 2021. Both quotes corrupt years to 221/222 and are absent from the source.',
         'E texts retain the correct opening/closing years, but opening quote changes 2020 to 2021; closing quote inserts Nara. Neither is an exact answer substring.',
         errors=[{'index':0,'note':'Opening year is invented as 2021 rather than source 2020.'}]),
 'T2':rv([m(0,0,[0])],'Negative approval retained, but May becomes May 2 and the quote additionally corrupts 2024 to 224. Original cutoff is not credited as unchanged.',
         'E leaves it unresolved and changes approval year to 2244. The invented year also makes the quote absent.',
         errors=[{'index':0,'note':'Invented day May 2 changes the original May cutoff.'}]),
 'T3':rv([m(0,0,[0]),m(1,1,[0,1])],'Launch and administration are separated. Launch March2021 retained. Administration keeps nearly and dose units but changes 12000 to malformed 11,00 and June2023 to ambiguous June23; both quotes are altered.',
         'E preserves people as a unit but corrupts about10000 to 11,00,0 and invents June22. Its quote is absent.',
         errors=[{'index':1,'note':'Administration quantity corrupted and full year cutoff lost.'}]),
 'T4':rv([],'Output asserts reservoir safety directly, which is not the reference speech event. Tuesday and attribution are not retained; a literal quotation does not license endorsing its content.',
         'E quote is exact but this remains unresolved, so the extracted text does not state what the mayor said.',
         extra=[{'index':0,'category':'unsupported','note':'Unqualified reservoir safety is not entailed by the source reporting a mayor statement.'}]),
 'T5':rv([],'Neither speech event is extracted. Output directly asserts gate closure and its quote removes the period inside quotation marks, so that quote is missing rather than a resolved repeated occurrence.',
         'E preserves both literal answer substrings and later ordering, but the second fact leaves same thing unresolved.',
         extra=[{'index':0,'category':'unsupported','note':'Ari/Bea saying gate shut does not establish unqualified gate closure.'}]),
 'T6':rv([m(0,0,[0]),m(1,0,[0,1])],'Both events remain combined. He becomes Oren; the red-folder antecedent is inside the same combined item, so its identity is retained in content. This does not count as two independently emitted facts. Oren follows the frozen, nonunique interpretation.',
         'E preserves desk placement with exact quote but omits explicit not-in-safe from the normalized assertion.',[0]),
 'T7':rv([m(0,0,[0,1,2,3])],'Quantified replacement and exception remain in one correctly scoped assertion; six total, Friday and door exception are all retained. Quote is exact.',
         'E keeps five replacements/Friday and the negative door exception with exact quotes. Hall K is not resolved into standalone texts and the second item uses the one without naming a lamp.'),
 'T8':rv([m(0,0,[]),m(1,0,[0])],'Audit end and resignation remain combined; after-audit ordering is retained but audit year changes from 2022 to 2222. Quote repeats the invented year and is absent.',
         'E has an exact answer quote and retains lack of record rather than denying resignation, but its text adds after-audit timing to the record-finding statement, which the answer does not assert.',[0],
         errors=[{'index':0,'note':'Audit ending year changed to 2222.'}]),
}

def main(name):
    values=R3 if name=='3b' else R7;r=read(D/'registration.json')
    require(set(values)=={x['id'] for x in r['cases']},'All outputs must be reviewed')
    write_new(D/name/'review.json',{'reviewed_at_utc':now(),'reviewer':'Agent, nonblind','human_confirmed':False,
       'audit_sha256':sha(D/name/'audit.json'),'review_source_sha256':sha(Path(__file__)),'cases':values})

if __name__=='__main__':main(sys.argv[1])
