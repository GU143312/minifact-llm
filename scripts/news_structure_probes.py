"""Development-only deterministic engine invariances and semantic blind spots."""
import copy
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from news_structure import development,engine
from next_eval.common import sha,write_new,now


def run():
    records=[];rows={r['id']:r for r in development.inputs()};refs={r['id']:r for r in development.drafts()}
    for identity,ref in refs.items():
        row=rows[identity];s=ref['structure'];base=engine.evaluate(s,row)
        for mode in ('reverse_evidence_order','duplicate_evidence_facts','reverse_claim_order'):
            r=copy.deepcopy(row);t=copy.deepcopy(s)
            if mode=='reverse_evidence_order':
                n=len(r['evidence']);r['evidence'].reverse()
                for f in t['claim']+t['evidence']:
                    for c in f['citations']:
                        if c['source'].startswith('E'):
                            prefix,part=c['source'].split('.');c['source']=f'E{n+1-int(prefix[1:])}.{part}'
            elif mode=='duplicate_evidence_facts':t['evidence']+=copy.deepcopy(t['evidence'])
            else:t['claim'].reverse()
            out=engine.evaluate(t,r)
            same=(out['status'],out['relation'])==(base['status'],base['relation'])
            records.append({'id':identity,'probe':mode,'same_status_and_relation':same,'baseline':base,'perturbed':out})
    blind=[]
    ref=refs['MFN-2432'];s=copy.deepcopy(ref['structure']);s['claim']=s['claim'][1:]
    blind.append({'probe':'silently_drop_opposition_status','expected_engine_relation':'supports',
        'meaning':'Exact citations cannot establish extraction completeness. Dropping a material appositive can turn unresolved into supports.',
        'input':rows['MFN-2432'],'structure':s,'output':engine.evaluate(s,rows['MFN-2432'])})
    s=copy.deepcopy(refs['MFN-0359']['structure'])
    for f in s['claim']+s['evidence']:f['subject']='invented unrelated residents'
    blind.append({'probe':'invent_same_wrong_subject_on_both_sides','expected_engine_relation':'supports',
        'meaning':'The engine checks exact quote positions, not whether a canonical subject is entailed by those quotes.',
        'input':rows['MFN-0359'],'structure':s,'output':engine.evaluate(s,rows['MFN-0359'])})
    s=copy.deepcopy(refs['MFN-0359']['structure']);s['evidence'][0]['value']='999 billion'
    blind.append({'probe':'invent_uncited_numeric_operand','expected_engine_relation':None,
        'expected_status':'needs_review_invalid_structure','meaning':'Literal numeric operand validation should reject this mutation.',
        'input':rows['MFN-0359'],'structure':s,'output':engine.evaluate(s,rows['MFN-0359'])})
    for b in blind:
        b['observed_expected_boundary']=b['output']['relation']==b['expected_engine_relation'] and ('expected_status' not in b or b['output']['status']==b['expected_status'])
    out={'created_at_utc':now(),'source_sha256':sha(Path(__file__)),'engine_sha256':sha(ROOT/'news_structure/engine.py'),
        'scope':'Deterministic development-structure probes; no model calls; neither news accuracy nor human validation',
        'invariance_checks':len(records),'invariance_preserved':sum(r['same_status_and_relation'] for r in records),
        'records':records,'semantic_boundary_probes':blind}
    path=ROOT/'reports/news_structure_20261202/engine_probes.json';write_new(path,out)
    print({'invariance_preserved':out['invariance_preserved'],'total':out['invariance_checks'],
        'semantic_boundaries':[b['observed_expected_boundary'] for b in blind]})
    return out


if __name__=='__main__':run()
