"""Validated manual alignments and separate lexical/semantic outcomes."""
import sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require,now
from scripts.minimal_claims_run import D,validate
import minimal_claims as api
DEST=ROOT/'reports/minimal_claims_20261203'

def trace_diagnostics(name):
    calls=read(D/name/'run.json')['calls'];counts=Counter();numeric=[]
    for call in calls:
        if call['spec']['stage']!='minimal':continue
        side=call['spec']['arm']
        for token in call['generation']['token_trace']:
            counts[side+'_tokens']+=1
            counts[side+'_raw_argmax_masked']+=not token['raw_argmax_allowed']
            if call['spec']['id']=='T1' and side=='claim' and any(c.isdigit() for c in token['decoded_piece']):
                numeric.append({k:token[k] for k in ('step','decoded_piece','raw_logprob','raw_argmax_id','raw_argmax_allowed')})
    return {'posthoc':True,'counts':dict(counts),'T1_claim_numeric_tokens':numeric,
        'scope':'Recorded inference trace, not independent forward-logit recomputation'}

def summarize(name):
    r=validate();a=read(D/name/'audit.json');review=read(D/name/'review.json');t=Counter();cases=[]
    require(review['audit_sha256']==sha(D/name/'audit.json') and review['human_confirmed'] is False,'Review binding/provenance')
    require(review['review_source_sha256']==sha(ROOT/'scripts/review_minimal_claims.py'),'Review source differs')
    require(set(review['cases'])=={x['id'] for x in r['cases']},'Review census')
    for row in r['cases']:
        before=t.copy()
        records={x['arm']:x for x in a['outputs'] if x['id']==row['id']};c=records['claim']['output'];e=records['evidence']['output'];ref=row['reference'];rv=review['cases'][row['id']]
        matches=rv['matches'];used={x['automatic_index'] for x in matches};ri=[x['reference_index'] for x in matches]
        require(len(set(ri))==len(ri),'Reference double counted')
        for m in matches:
            ai,i=m['automatic_index'],m['reference_index'];require(0<=ai<len(c['facts']) and 0<=i<len(ref['facts']),'Match index')
            qs=m['retained'];require(len(qs)==len(set(qs)) and set(qs)<=set(range(len(ref['qualifiers'][i]))),'Qualifier index')
        extra=rv['extra_claims'];require({x['index'] for x in extra}==set(range(len(c['facts'])))-used,'Every unmatched output needs a review')
        require(all(x['category'] in ('unsupported','duplicate','valid_extra','incomplete_fragment') for x in extra),'Extra category')
        errors={x['index'] for x in rv['introduced_errors']}|{x['index'] for x in extra if x['category']=='unsupported'}
        non_atomic=set(rv['non_atomic']);require(errors|non_atomic<=set(range(len(c['facts']))),'Error index')
        require(rv['evidence_review'] and rv['note'],'Rationale required')
        t['packets']+=1;t['reference_facts']+=len(ref['facts']);t['reference_qualifiers']+=sum(map(len,ref['qualifiers']))
        t['identified_facts']+=len(matches);t['retained_qualifiers']+=sum(len(m['retained']) for m in matches)
        t['independently_identified_facts']+=sum(m['automatic_index'] not in non_atomic for m in matches)
        t['fully_faithful_facts']+=sum(len(m['retained'])==len(ref['qualifiers'][m['reference_index']]) and m['automatic_index'] not in errors for m in matches)
        t['localized_identified_facts']+=sum(c['facts'][m['automatic_index']]['locator']['status']=='unique' for m in matches)
        t['generated_claims']+=len(c['facts']);t['non_atomic_claims']+=len(non_atomic);t['introduced_wrong_claims']+=len(errors)
        t['incomplete_claims']+=sum(x['category']=='incomplete_fragment' for x in extra)
        t['empty_claim_packets']+=len(c['facts'])==0;t['claim_schema_valid']+=c['schema_valid'];t['evidence_schema_valid']+=e['schema_valid']
        for side,p in [('claim',c),('evidence',e)]:
            for f in p['facts']:t[side+'_quotes_'+f['locator']['status']]+=1
        label=records['direct']['output']['label'];t['direct_total_'+ref['relation']]+=1;t['direct_agree_'+ref['relation']]+=label==ref['relation']
        for key,v in records.items():
            t[key+'_output_tokens']+=v['output_tokens'];t[key+'_input_tokens']+=v['input_tokens'];t[key+'_seconds']+=v['seconds']
        cases.append({'id':row['id'],'input':row,'outputs':records,'review':rv,
            'metrics':{k:v-before[k] for k,v in t.items()}})
    claim_keys=['reference_facts','reference_qualifiers','identified_facts','independently_identified_facts',
        'retained_qualifiers','fully_faithful_facts','generated_claims','introduced_wrong_claims','claim_quotes_unique']
    sensitivity={'posthoc':True,'claim_excluded':['T6'],'direct_excluded':['T6','T7'],
        'claim_totals':{k:sum(c['metrics'].get(k,0) for c in cases if c['id']!='T6') for k in claim_keys},
        'direct_totals':{k:sum(c['metrics'].get(k,0) for c in cases if c['id'] not in ('T6','T7'))
            for k in t if k.startswith('direct_total_') or k.startswith('direct_agree_')}}
    return {'model':name,'totals':dict(t),'cases':cases,'reference_sensitivity':sensitivity,'token_diagnostics':trace_diagnostics(name),
        'formal_human_accuracy':None,'production_promotion':False}

def main():
    r=validate();out={n:summarize(n) for n in ('3b','7b')};neutral=[]
    health=read(D/'health/audit.json')
    probes={n:read(D/('runtime_probe_'+n+'.json')) for n in ('3b','7b')}
    weight_audit=read(D/'weights_audit_7b.json')
    a=read(D/'3b/audit.json')
    for x in a['outputs']:
        if x['stage']!='neutral':continue
        facts=x['output']['claim'];text=str(facts)
        neutral.append({**x,'context_in_fields':any(s in text for s in ('2039','Noticeboard operator','ZZ')) if facts is not None else None})
    stats={}
    for arm in ('empty_context','empty_bare','description_context','description_bare'):
        rows=[x for x in neutral if x['arm']==arm];stats[arm]={'cases':len(rows),'empty':sum(x['output']['empty'] is True for x in rows),
            'invalid_json':sum(not x['output']['json_valid'] for x in rows),'truncated':sum(not x['output']['complete'] for x in rows),
            'context_in_fields':sum(x['context_in_fields'] is True for x in rows)}
    result={'created_at_utc':now(),'registration_sha256':sha(D/'registration.json'),'models':out,'neutral_summary':stats,'neutral_outputs':neutral,
        'scope':'Fictional controlled samples, same-Agent nonblind alignment; no natural-news or end-to-end accuracy claim',
        'reference_cautions':{'posthoc':True,'T6':'He is not uniquely disambiguated by the source. The frozen reference assumes Oren; both extraction and direct relation scores depend on this assumption.',
            'T7':'The answer confirms five replacements and one unreplaced door lamp, but does not exclude additional unreplaced lamps. Frozen supports assumes there are exactly six lamps. Original-claim extraction remains unambiguous.'},
        'repeat_probe':api.locate(r['cases'][4]['text'],'The gate is shut.'),'formal_human_accuracy':None,'health_diagnostic':health,
        'runtime_probes':probes,'official_weights_audit':weight_audit}
    write_new(DEST/'summary.json',result);write_new(ROOT/'data/minimal_claims_20261203.json',{'kind':'Agent-authored synthetic control set','cases':r['cases'],'human_confirmed':False})
    write_new(DEST/'registration.json',r)
    write_new(DEST/'health_registration.json',read(D/'health/registration.json'))
    for n in ('3b','7b'):write_new(DEST/(n+'_review.json'),read(D/n/'review.json'))
    print({n:v['totals'] for n,v in out.items()});print(stats)

if __name__=='__main__':main()
