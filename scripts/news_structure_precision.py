"""Post-hoc introduced-condition check, separate from original-condition recall."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require
from news_structure.alignment import qualifier_keys,INVALID
from news_structure.semantic_units import groups


def audit(directory):
    reg=read(directory/'registration.json');m=read(directory/'metrics.json');semantic=read(directory/'semantic_audit.json')
    # Complete census of the executable packets inspected in this run. These
    # are annotation errors, not transformations sent back to the predictor.
    errors={}
    if reg['stage']=='validation':
        errors={'NSV-0364':[{'automatic_index':0,'field':'time','value':'2020-09-12','note':'Publication date invented as arrest event date.'}],
            'NSV-0068':[{'automatic_index':0,'field':'location','value':'Greg Locke','note':'Contextual speaker incorrectly becomes location of Biden utterance.'}],
            'NSV-0141':[{'automatic_index':0,'field':'time','value':'court','note':'Institution is not a time scope.'}]}
    elif directory.name=='news_structure_dev_compact_20261202':
        errors={'EB12':[{'automatic_index':0,'field':'time','value':'Sudarshan 35mm cinema','note':'Cinema identity is incorrectly encoded as time.'}]}
    ledger=[];faithful=total=0
    for ref in reg['references']:
        identity=ref['id'];out=m['structures'][identity]['automatic'];review=semantic['reviews'][identity];bad=errors.get(identity,[])
        for b in bad:
            require(out['status'] not in INVALID,'Condition annotation targets rejected packet')
            require(out['structure']['claim'][b['automatic_index']][b['field']]==b['value'],'Condition-error annotation differs from output')
        bad_indices={b['automatic_index'] for b in bad};matches={x['reference_index']:x for x in review['claim_matches']};units=groups(ref)
        n=sum(all(i in matches and set(matches[i]['retained_qualifiers'])==set(qualifier_keys(ref['structure']['claim'][i])) and matches[i]['automatic_index'] not in bad_indices for i in g['rows']) for g in units)
        faithful+=n;total+=len(units);ledger.append({'id':identity,'claim_condition_errors':bad,'fully_faithful_reference_fact_units':n})
    result={'scope':'Post-hoc same-Agent check of introduced/wrong scope conditions. Original frozen recall fields are preserved; their legacy fully_faithful_matches name did not check newly introduced conditions. This overlay is not formal human accuracy.',
        'introduced_or_wrong_scope_conditions':sum(len(v) for v in errors.values()),'fully_faithful_reference_fact_units':{'count':faithful,'total':total},
        'ledger':ledger,'source_sha256':sha(Path(__file__)),'metrics_sha256':sha(directory/'metrics.json'),'semantic_audit_sha256':sha(directory/'semantic_audit.json')}
    write_new(directory/'precision_audit.json',result);print({k:result[k] for k in ('introduced_or_wrong_scope_conditions','fully_faithful_reference_fact_units')});return result


if __name__=='__main__':audit(Path(sys.argv[1]))
