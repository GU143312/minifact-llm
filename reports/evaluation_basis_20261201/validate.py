"""Validate the frozen diagnostic review and join historical metadata afterwards."""
import argparse
import copy
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from prepare import ROOT, OUT, OLD, select, sha, write_new


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate():
    reg = read(OUT / 'registration.json')
    for name, expected in reg['source_bindings'].items():
        require(sha(ROOT / name) == expected, 'Source binding changed: ' + name)
    freeze = read(OUT / 'review.checked.freeze.json')
    require(sha(OUT / 'review.checked.json') == freeze['review_sha256'], 'Checked review hash')
    require(sha(OUT / 'review.json') == freeze['first_pass_sha256'], 'First pass hash')
    require(sha(OUT / 'recheck.json') == freeze['recheck_sha256'], 'Recheck hash')
    require(sha(OUT / 'registration.json') == freeze['registration_sha256'], 'Registration hash')
    first_freeze = read(OUT / 'review.freeze.json')
    require(sha(OUT / 'review.json') == first_freeze['review_sha256'], 'Original freeze')
    require(sha(OUT / 'write_review.py') == first_freeze['writer_sha256'], 'Original writer')
    require(reg['created_at_utc'] < first_freeze['created_at_utc'] <= freeze['created_at_utc'], 'Freeze chronology')
    packet = read(OUT / 'packet.json')['cases']
    mapping = read(OUT / 'mapping.json')['items']
    review = read(OUT / 'review.checked.json')
    expected_items = copy.deepcopy(read(OUT / 'review.json')['items'])
    expected_by_id = {x['case_id']: x for x in expected_items}
    for correction in read(OUT / 'recheck.json')['corrections']:
        require(correction['field'] == 'focal_target', 'Unexpected recheck field')
        item = expected_by_id[correction['case_id']]
        require(item['focal_target'] == correction['old'], 'Recheck old value mismatch')
        item['focal_target'] = correction['new']
    require(review['items'] == expected_items, 'Unrecorded first-pass changes')
    require(review['reviewer_type'] == 'agent' and review['independent_blind_review'] is False, 'Reviewer provenance')
    require(review['packet_sha256'] == sha(OUT / 'packet.json'), 'Review packet binding')
    require(len(packet) == len(mapping) == len(review['items']) == 30, 'Missing case')
    ids = {f'EB{n:02}' for n in range(1,31)}
    for rows in [packet, mapping, review['items']]:
        require({x['case_id'] for x in rows} == ids, 'Duplicate or missing ID')
    historical = read(OLD / 'summary.json')['ledger']
    chosen = select(historical)
    old_cases = {x['audit_id']: x for x in read(OLD / 'packet.json')['cases']}
    for index, (p, m, (stratum, old)) in enumerate(zip(packet, mapping, chosen), 1):
        require(p['case_id'] == m['case_id'] == f'EB{index:02}', 'Order')
        require(m['historical'] == old and m['stratum'] == stratum, 'Deterministic selection')
        require(set(p) == {'case_id','source','context','evidence'}, 'Outcome field leaked into packet')
        for key in ['source','context','evidence']:
            require(p[key] == old_cases[old['audit_id']][key], 'Input not exact: '+key)
    by_id = {x['case_id']: x for x in packet}
    mapping_by_id = {x['case_id']: x for x in mapping}
    relations = {'supports','contradicts','insufficient','ambiguous'}
    changes = {'unchanged','scope_narrowing','time_removed','proxy_replacement','target_rewrite','quantity_rewrite','event_rewrite'}
    dimensions = {'time','quantity_unit','negation','modality','scope','attribution'}
    quote_count = 0
    joined = []
    strata = defaultdict(lambda: {'cases':0, 'full_relations':Counter(), 'focal_relations':Counter(), 'earlier_relation_changes':0})
    for row in review['items']:
        cid = row['case_id']
        require(row['full_relation'] in relations and row['focal_relation'] in relations, 'Invalid relation')
        require(row['focal_change'] in changes, 'Invalid target change')
        require(row['human_confirmed'] is False, 'Invented human confirmation')
        require(set(row['qualifier_notes']) == dimensions, 'Missing qualifier dimensions')
        for key in ['full_target','material_assertions','focal_target','reason','missing_information','human_question']:
            require(bool(row[key]), 'Empty '+key)
        if row['focal_change'] == 'unchanged':
            require(row['full_relation'] == row['focal_relation'], 'Unchanged target, different relation')
        require(bool(row['citations']), 'Missing citations')
        evidence = {x['id']: x for x in by_id[cid]['evidence']}
        for cite in row['citations']:
            require(cite['qa_id'] in evidence and cite['field']=='answer', 'Unknown QA')
            src = evidence[cite['qa_id']]['answer']
            start,end = cite['start_idx'],cite['end_idx']
            require(0 <= start < end <= len(src), 'Bad quote indexes')
            require(src[start:end] == cite['quote'], 'Nonliteral evidence')
            quote_count += 1
        m=mapping_by_id[cid]
        old=m['historical']
        x={'case_id':cid,'original_id':old['id'],'audit_id':old['audit_id'],'stratum':m['stratum'],
           'original_gold':old['gold'],'original_D':old['D'],'original_outcome':old['outcome'],
           'earlier_relation':old['agent_relation'],'earlier_evidence_bucket':old['evidence_bucket'],
           'full_relation':row['full_relation'],'focal_relation':row['focal_relation'],
           'focal_change':row['focal_change'],'earlier_relation_changed':row['full_relation']!=old['agent_relation'],
           'human_confirmed':False}
        joined.append(x)
        g=strata[m['stratum']]; g['cases']+=1
        g['full_relations'][row['full_relation']]+=1; g['focal_relations'][row['focal_relation']]+=1
        g['earlier_relation_changes']+=x['earlier_relation_changed']
    result={'created_at_utc':datetime.now(timezone.utc).isoformat(),'validation_passed':True,
            'cases':30,'literal_answer_citations':quote_count,
            'full_relations':dict(Counter(x['full_relation'] for x in joined)),
            'focal_relations':dict(Counter(x['focal_relation'] for x in joined)),
            'target_relation_changes':[x['case_id'] for x in joined if x['full_relation']!=x['focal_relation']],
            'earlier_relation_changes':[x['case_id'] for x in joined if x['earlier_relation_changed']],
            'strata':dict(strata),'joined':joined,
            'review_sha256':sha(OUT/'review.checked.json'),'review_freeze_sha256':sha(OUT/'review.checked.freeze.json'),
            'independent_human_review_complete':False,'new_model_inferences':0,
            'limits':'Same-Agent diagnostic interpretation, not truth certification, independent agreement, population accuracy, or any new model improvement. Narrow-target results change the question and cannot replace full-statement scoring.'}
    require(freeze['created_at_utc'] < result['created_at_utc'], 'Outcome join before freeze')
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write-summary',action='store_true')
    args=parser.parse_args()
    result=validate()
    if args.write_summary:
        write_new(OUT/'summary.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in {'joined','strata'}},ensure_ascii=False,indent=2))
    for row in result['joined']:
        print(row['case_id'],row['original_id'],row['stratum'],row['earlier_relation'],'->',row['full_relation'],'/',row['focal_relation'])
