"""Separate Agent content review, executable coverage, citations and cost."""
import json
import re
import sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,now
from source_isolation import interface as api
from news_structure.engine import sources
BASE=Path('E:/MiniFact-LLM-runtime/experiments')
REVIEW=BASE/'source_isolation_review_20261202'

def citations(value):
    if isinstance(value,dict):
        if 'source' in value and 'quote' in value:yield value
        for v in value.values():yield from citations(v)
    elif isinstance(value,list):
        for v in value:yield from citations(v)

def audit(stage):
    d=BASE/f'source_isolation_{stage}_20261202';r=read(d/'registration.json');m=read(d/'metrics.json');run=read(d/'run.json')
    rubric=read(REVIEW/'rubric.json');annotations=read(REVIEW/(stage+'_annotations.json'))
    require(rubric['registrations'][stage]==sha(d/'registration.json'),'Rubric binding')
    require(annotations['run_sha256']==sha(d/'run.json'),'Content review binding')
    require(annotations['reviewer']=='Agent' and not annotations['human_confirmed'],'Review provenance')
    expect={(row['id'],a) for row in r['inputs'] for a in r['arms']}
    require({(v['id'],v['arm']) for v in annotations['rows']}==expect and len(annotations['rows'])==len(expect),'Review census')
    by={(x['id'],x['arm']):x for x in annotations['rows']};totals={};ledger=[]
    for row,saved in zip(r['inputs'],run['results']):
        units={u['fact_id']:u for u in rubric['units'][row['id']]}
        for arm in r['arms']:
            a=by[row['id'],arm];out=m['structures'][row['id']][arm];c=totals.setdefault(arm,Counter())
            core=set(a['identified']);require(len(core)==len(a['identified']) and core<=set(units),'Core IDs')
            q=a['retained_qualifiers'];require(set(q)<=set(units),'Qualifier fact IDs')
            for f,keys in q.items():require(len(keys)==len(set(keys)) and set(keys)<=set(units[f]['qualifiers']),'Qualifier IDs')
            require(a['note'] and isinstance(a['introduced_claim_errors'],list),'Rationale required')
            c['packets']+=1;c['reference_facts']+=len(units);c['reference_qualifiers']+=sum(len(u['qualifiers']) for u in units.values())
            c['raw_identified_facts']+=len(core);c['raw_retained_qualifiers']+=sum(len(v) for v in q.values())
            executable=api.label(out)!='execution_failure'
            c['executable_identified_facts']+=len(core) if executable else 0
            c['executable_retained_qualifiers']+=sum(len(v) for v in q.values()) if executable else 0
            faithful=sum(f in core and set(q.get(f,[]))==set(u['qualifiers']) for f,u in units.items()) if not a['introduced_claim_errors'] else 0
            c['raw_fully_faithful_facts']+=faithful;c['executable_fully_faithful_facts']+=faithful if executable else 0
            c['introduced_claim_error_packets']+=bool(a['introduced_claim_errors'])
            c['evidence_to_claim_change_packets']+=bool(a['evidence_to_claim_change'])
            c['claim_to_evidence_change_packets']+=bool(a['claim_to_evidence_change'])
            c['accepted_exact_citations']+=len(out['spans']) if executable else 0
            literal=Counter();raw_lp=[];con_lp=[];empty_claim=None
            for mode in api.MODES[arm]:
                g=saved['calls'][arm+'_'+mode]['generation']
                if not g['ended_with_eos']:c['truncated_calls']+=1
                try:value=json.loads(g['raw_response'],object_pairs_hook=api.no_duplicates)
                except (ValueError,TypeError):c['unparsed_calls']+=1;continue
                if isinstance(value,dict) and 'claim' in value:empty_claim=value['claim']==[]
                for cite in citations(value):
                    literal['attempted']+=1;source=cite['source'];quote=cite['quote'];occ=cite.get('occurrence')
                    texts=sources(row)
                    if source not in texts:literal['invalid_source']+=1;continue
                    if not isinstance(quote,str) or not quote or type(occ) is not int or occ<0:literal['invalid_quote_or_occurrence']+=1;continue
                    found=[x.start() for x in re.finditer('(?='+re.escape(quote)+')',texts[source])]
                    if occ>=len(found):literal['missing_quote_or_occurrence']+=1;continue
                    start=found[occ];require(texts[source][start:start+len(quote)]==quote,'Literal slice');literal['exact']+=1
                for t in g['token_trace']:
                    if not t['special']:raw_lp.append(t['raw_logprob'])
                    if not t['special'] and 'constrained_logprob' in t:con_lp.append(t['constrained_logprob'])
            # Logprob is re-counted from all calls, including invalid JSON.
            raw_lp=[t['raw_logprob'] for mode in api.MODES[arm] for t in saved['calls'][arm+'_'+mode]['generation']['token_trace'] if not t['special']]
            con_lp=[t['constrained_logprob'] for mode in api.MODES[arm] for t in saved['calls'][arm+'_'+mode]['generation']['token_trace'] if not t['special'] and 'constrained_logprob' in t]
            c['raw_logprob_sum']+=sum(raw_lp);c['raw_logprob_token_count']+=len(raw_lp)
            c['masked_logprob_sum']+=sum(con_lp);c['masked_logprob_token_count']+=len(con_lp)
            c['empty_claim_packets']+=empty_claim is True
            for k,v in literal.items():c['raw_citation_'+k]+=v
            ledger.append({'id':row['id'],'arm':arm,'executable':executable,'empty_claim':empty_claim,'literal':dict(literal),
                'mean_raw_logprob':sum(raw_lp)/len(raw_lp) if raw_lp else None,'review':a})
    result={'created_at_utc':now(),'stage':stage,'metrics_sha256':sha(d/'metrics.json'),'rubric_sha256':sha(REVIEW/'rubric.json'),
        'annotations_sha256':sha(REVIEW/(stage+'_annotations.json')),'analysis_source_sha256':sha(Path(__file__)),
        'scope':'Same-Agent nonblind manual content review, unconfirmed draft references. Not model-graded or formal human accuracy.',
        'qualifier_definition':'Qualifiers can receive partial-content credit when tied to the correct relevant fragment even if the complete core proposition is absent. Full fidelity requires the core, every qualifier, and no introduced claim error. A whole-source citation gives no semantic credit.',
        'citation_definition':'Raw citation attempts include source/quote dictionaries in parseable JSON even when schema rejected. Unparseable calls remain in packet denominators. Accepted citations are a separate count from executable packets; literal accuracy says nothing about entailment.',
        'logprob_definition':'Token-weighted raw model logprob over non-special generated tokens; constrained normalized logprob separately, neither is truth confidence.',
        'formal_human_accuracy':None,'production_promotion':False,'totals':{a:dict(v) for a,v in totals.items()},'ledger':ledger}
    write_new(REVIEW/(stage+'_content_metrics.json'),result)
    print(json.dumps(result['totals'],indent=2))

if __name__=='__main__':audit(sys.argv[1])
