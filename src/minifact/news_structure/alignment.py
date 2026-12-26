"""Separate usable-fact coverage, qualifiers, evidence coverage and citations."""
from collections import Counter
from next_eval.common import require
from news_structure.semantic_units import groups

INVALID={'needs_review_invalid_json','needs_review_invalid_structure','needs_review_truncated_output'}


def decision_label(result):
    if result['status'] in INVALID:return 'execution_failure'
    return result['relation'] if result['relation'] is not None else 'needs_review'


def qualifier_keys(f):
    result=[]
    if f['kind'] in ('number','date'):result.append('op')
    if f['unit']:result.append('unit')
    for k in ('time','location','attribution'):
        if f[k]:result.append(k)
    if f['calculation']:
        result.extend('calculation.'+k for k in ('operation','from_time','to_time'))
    return result


def summarize(references,results,reviews):
    require(set(reviews)=={r['id'] for r in references},'Semantic review census differs')
    counts=Counter();ledger=[]
    for ref in references:
        identity=ref['id'];out=results[identity];review=reviews[identity]
        require(review['reviewer_type']=='agent' and review['human_confirmed'] is False,'Do not misstate review provenance')
        valid=out['status'] not in INVALID and out['structure'] is not None
        structure=out['structure'] if valid else {'claim':[],'evidence':[]}
        counts['packets']+=1;counts['valid_structures']+=valid
        for side in ('claim','evidence'):
            expected=ref['structure'][side];actual=structure[side];matches=review[side+'_matches'];errors=review[side+'_unmatched']
            require(len({m['reference_index'] for m in matches})==len(matches),'Reference constraints cannot be double counted')
            reused=Counter(m['automatic_index'] for m in matches)
            for m in matches:
                if reused[m['automatic_index']]>1:
                    require(side=='claim' and m.get('composite_match') is True,'Composite matching must be explicit')
                    indices={x['reference_index'] for x in matches if x['automatic_index']==m['automatic_index']}
                    require(any(indices<=set(g['rows']) for g in groups(ref)),'Composite match crosses independent facts')
            for m in matches:
                ri,ai=m['reference_index'],m['automatic_index']
                require(type(ri) is int and type(ai) is int and 0<=ri<len(expected) and 0<=ai<len(actual),'Matching index invalid')
                keys=qualifier_keys(expected[ri]);retained=m['retained_qualifiers']
                require(isinstance(m['note'],str) and m['note'],'Semantic matching rationale required')
                require(len(set(retained))==len(retained) and set(retained)<=set(keys),'Unknown qualifier or duplicate')
                counts[side+'_retained_qualifiers']+=len(retained)
                counts[side+'_fully_faithful_matches']+=set(retained)==set(keys)
            used={m['automatic_index'] for m in matches}
            require({x['automatic_index'] for x in errors}==set(range(len(actual)))-used,'Every unmatched generated fact needs review')
            require(len(errors)==len({x['automatic_index'] for x in errors}),'Duplicate unmatched review')
            for x in errors:
                require(x['category'] in ('unsupported_or_wrong','duplicate','valid_extra_reference_gap','irrelevant_true_fact'),'Unknown error category')
                require(isinstance(x['note'],str) and x['note'],'Unmatched fact needs rationale')
                counts[side+'_'+x['category']]+=1
            counts[side+'_reference_facts']+=len(expected);counts[side+'_accepted_facts']+=len(actual);counts[side+'_matched_facts']+=len(matches)
            counts[side+'_reference_qualifiers']+=sum(len(qualifier_keys(f)) for f in expected)
        counts['accepted_citations']+=len(out['spans']) if valid else 0
        units=groups(ref);require(sorted(i for g in units for i in g['rows'])==list(range(len(ref['structure']['claim']))),'Fact groups must partition claim constraints')
        matched={m['reference_index']:m for m in review['claim_matches']}
        counts['independent_claim_facts']+=len(units)
        counts['independent_claim_facts_identified']+=sum(any(i in matched for i in g['core_any']) for g in units)
        counts['fully_preserved_independent_claim_facts']+=sum(all(i in matched and set(matched[i]['retained_qualifiers'])==set(qualifier_keys(ref['structure']['claim'][i])) for i in g['rows']) for g in units)
        modifier_rows=[i for g in units for i in g['modifier_rows']]
        counts['claim_reference_qualifiers']+=len(modifier_rows)
        counts['claim_retained_qualifiers']+=sum(i in matched for i in modifier_rows)
        ledger.append({'id':identity,'valid_structure':valid,'status':out['status'],
            'claim_matched':len(review['claim_matches']),'claim_total':len(ref['structure']['claim']),
            'evidence_matched':len(review['evidence_matches']),'evidence_total':len(ref['structure']['evidence'])})
    return {'scope':'Same-Agent, nonblind semantic alignment to Agent draft references; exploratory usable structured-fact metrics',
        'human_confirmed':False,'counts':dict(counts),'ledger':ledger,
        'claim_fact_coverage':{'identified':counts['independent_claim_facts_identified'],'total':counts['independent_claim_facts'],
            'definition':'Core event/proposition identified; qualifiers and full preservation scored separately; typed rows are not automatically independent claims'},
        'claim_constraint_coverage':{'matched':counts['claim_matched_facts'],'total':counts['claim_reference_facts']},
        'fully_preserved_claim_facts':{'matched':counts['fully_preserved_independent_claim_facts'],'total':counts['independent_claim_facts']},
        'claim_qualifier_retention':{'retained':counts['claim_retained_qualifiers'],'total':counts['claim_reference_qualifiers']},
        'relevant_evidence_fact_coverage':{'matched':counts['evidence_matched_facts'],'total':counts['evidence_reference_facts']},
        'literal_citation_check':{'accepted':counts['accepted_citations'],'definition':'Every accepted citation was verified against original text by the parser; rejected structures remain in the packet denominator'},
        'formal_human_semantic_metrics':None}


def corrected_cells(metrics):
    """Old stored action-level review counts are not semantic ambiguity detection."""
    ledger=[]
    for row in metrics['ledger']:
        out=metrics['structures'][row['id']];pred=dict(row['predictions'])
        pred['oracle']=decision_label(out['oracle']);pred['automatic']=decision_label(out['automatic'])
        pred['hybrid']=pred['automatic'] if out['automatic']['relation'] is not None else pred['direct']
        # Direct None is a format failure; no model is asked to output needs_review.
        if pred['direct']=='needs_review':pred['direct']='execution_failure'
        if pred['hybrid']=='needs_review' and out['automatic']['relation'] is None:pred['hybrid']=pred['direct']
        ledger.append({**row,'predictions':pred})
    cells={}
    for name in ('direct','oracle','automatic','hybrid'):
        cells[name]={'draft_agreement':sum(r['predictions'][name]==r['reference_relation'] for r in ledger),'total':len(ledger),
            'by_reference_class':{k:{'agree':sum(r['predictions'][name]==k for r in ledger if r['reference_relation']==k),
                                    'total':sum(r['reference_relation']==k for r in ledger)} for k in ('supports','contradicts','unresolved','needs_review')},
            'prediction_counts':dict(Counter(r['predictions'][name] for r in ledger))}
    return {'cells':cells,'ledger':ledger,'scope':'Execution failure is distinct from semantically justified review; Agent-draft agreement, not formal accuracy'}
