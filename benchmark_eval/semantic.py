"""Separate, uncertainty-preserving Agent semantic assessment, never human sign-off."""
from collections import Counter
from pathlib import Path

from next_eval.common import ROOT, read, sha, object_sha, write_new, require, now


def prepare_packet(run_path, reference_path, output, arms=('E','F')):
    run, reference = read(run_path),read(reference_path)
    require(run['completed'] is True, 'Semantic review requires complete output')
    gold = {r['id']:r for r in reference['items']}
    cases, bindings = [], []
    for row in run['results']:
        if row['id'] not in gold: continue
        ref = gold[row['id']]
        require(row['source'] == ref['text'], 'Reference source differs')
        groups = {}
        for arm in arms:
            result = row['arms'][arm]
            extraction = result.get('extraction') or {'raw_items':None,'accepted':[],'errors':[],'rejected':[]}
            raw = extraction['raw_items']
            preds = []
            for i,item in enumerate(raw if isinstance(raw,list) else []):
                accepted = [c for c in extraction['accepted'] if c['quote_index'] == i]
                preds.append({'index':i, 'raw_item':item, 'accepted':bool(accepted),
                    'consumed':bool(accepted) and not result.get('fallback_to_D',False),
                    'aligned_claim':accepted[0] if accepted else None})
            output_record = {'predictions':preds,'errors':extraction.get('errors',[]),
                             'rejections':extraction.get('rejected',[]),
                             'raw_response':next((c['generation']['raw_response'] for c in reversed(result['calls'])
                                                  if c['role']=='extract'),None)}
            digest = object_sha(output_record)
            if digest in groups:
                bindings[groups[digest]]['arms'].append(arm)
                continue
            case_id = f'AS-{len(cases)+1:03d}'
            facts = [{k:f[k] for k in ('fact_id','proposition','quote','occurrences','context_quotes','qualifiers')}
                     for f in ref['facts']]
            case = {'case_id':case_id,'sample_id':row['id'],'source':row['source'],
                    'facts':facts, **output_record}
            case['input_sha256'] = object_sha(case)
            groups[digest] = len(bindings)
            cases.append(case)
            bindings.append({'case_id':case_id,'sample_id':row['id'],'arms':[arm],
                             'prediction_sha256':digest})
    require({r['sample_id'] for r in cases} == set(gold), 'Missing reference samples')
    packet = {'schema_version':1,'created_at_utc':now(),'study_type':'agent_semantic_assessment',
              'run_sha256':object_sha(run),'run_file_sha256':sha(run_path),
              'reference_file_sha256':sha(reference_path),
              'rubric_sha256':sha(ROOT/'benchmark_eval/agent_rubric.md'),
              'cases':cases, 'bindings':bindings,
              'blinding':'Review view hides method names and final verdicts; Agent has previously seen aggregate results, so this is not fully blinded independent assessment.'}
    write_new(output,packet)
    return packet


def validate_review(packet, review):
    require(review.get('reviewer_type') == 'agent' and review.get('status') == 'complete', 'Agent review incomplete')
    require(review['packet_sha256'] == object_sha(packet), 'Review packet changed')
    require(review['rubric_sha256'] == packet['rubric_sha256'], 'Rubric changed')
    require(review['completed_at_utc'] >= packet['created_at_utc'], 'Review predates packet')
    require(review.get('evaluator') and review.get('model_version_limitation'), 'Evaluator provenance missing')
    cases = {c['case_id']:c for c in packet['cases']}
    require(len(cases) == len(packet['cases']), 'Duplicate packet case')
    bindings = packet['bindings']
    require(len(bindings) == len(cases) and {b['case_id'] for b in bindings} == set(cases), 'Invalid case bindings')
    pairs = [(b['sample_id'],a) for b in bindings for a in b['arms']]
    require(len(pairs) == len(set(pairs)), 'Repeated sample/arm binding')
    for c in cases.values():
        require(object_sha({k:v for k,v in c.items() if k != 'input_sha256'}) == c['input_sha256'], 'Corrupt case digest')
    items = review['items']
    require(len(items) == len(cases) and {r['case_id'] for r in items} == set(cases), 'Missing/duplicate reviewed cases')
    for r in items:
        c = cases[r['case_id']]
        require(r['input_sha256'] == c['input_sha256'], 'Case input changed')
        require(r.get('second_pass_note') and r.get('case_reason'), 'Missing second-pass/case explanation')
        facts = {f['fact_id']:f for f in c['facts']}
        qualifiers = {(f['fact_id'],q['qualifier_id']) for f in c['facts'] for q in f['qualifiers']}
        require(len(r['predictions']) == len(c['predictions']), 'Omitted raw prediction')
        covered, possible = set(),set()
        for p,original in zip(r['predictions'],c['predictions']):
            require(p['index'] == original['index'], 'Prediction order differs')
            for k in ('atomic','faithful'):
                require(p[k] is None or type(p[k]) is bool, 'Invalid semantic judgment')
            definite, maybe = set(p['fact_ids']),set(p['possible_fact_ids'])
            require(len(definite) == len(p['fact_ids']) and len(maybe) == len(p['possible_fact_ids'])
                    and not definite & maybe and definite | maybe <= set(facts), 'Bad fact mapping')
            retained, unresolved = [set(tuple(x) for x in p[k]) for k in ('retained_qualifiers','possible_qualifiers')]
            require(len(retained) == len(p['retained_qualifiers']) and len(unresolved) == len(p['possible_qualifiers'])
                    and not retained & unresolved and retained | unresolved <= qualifiers, 'Bad qualifier mapping')
            require(all(f in definite for f,q in retained) and all(f in definite|maybe for f,q in unresolved), 'Qualifier without fact')
            require(p.get('reason') and isinstance(p.get('evidence'),list) and p['evidence'], 'Missing judgment evidence')
            require(all(isinstance(e,str) and e and e in c['source'] for e in p['evidence']), 'Nonliteral evidence')
            if original['consumed']:
                covered.update(definite); possible.update(maybe)
        possible -= covered
        require(set(r['uncovered_fact_ids']) == set(facts)-covered-possible, 'Omission list differs')
        require(set(r['possibly_covered_fact_ids']) == possible, 'Possible-coverage list differs')
    return True


def summarize(packet, review):
    validate_review(packet,review)
    by_case = {r['case_id']:r for r in review['items']}
    cases = {r['case_id']:r for r in packet['cases']}
    totals = {}
    for binding in packet['bindings']:
        c,r = cases[binding['case_id']],by_case[binding['case_id']]
        count = Counter(samples=1,gold_facts=len(c['facts']),
                        gold_qualifiers=sum(len(f['qualifiers']) for f in c['facts']))
        definite,maybe,retained,possible_q = set(),set(),set(),set()
        for p,orig in zip(r['predictions'],c['predictions']):
            count['raw_predictions'] += 1
            count['atomic_predictions'] += p['atomic'] is True
            count['uncertain_atomic_predictions'] += p['atomic'] is None
            count['faithful_predictions'] += p['faithful'] is True
            count['uncertain_faithful_predictions'] += p['faithful'] is None
            if orig['accepted']:
                count['accepted_predictions'] += 1
                count['accepted_atomic_predictions'] += p['atomic'] is True
                count['accepted_faithful_predictions'] += p['faithful'] is True
                a=orig['aligned_claim']
                require(c['source'][a['start_idx']:a['end_idx']] == a['claim'], 'Accepted position incorrect')
                count['exact_positions'] += 1
            if orig['consumed']:
                definite.update(p['fact_ids']); maybe.update(p['possible_fact_ids'])
                retained.update(tuple(q) for q in p['retained_qualifiers'])
                possible_q.update(tuple(q) for q in p['possible_qualifiers'])
        maybe -= definite; possible_q -= retained
        count['definitely_covered_facts'] = len(definite)
        count['possibly_covered_facts'] = len(maybe)
        count['definitely_retained_qualifiers'] = len(retained)
        count['possibly_retained_qualifiers'] = len(possible_q)
        count['matched_fact_qualifiers'] = sum(len(f['qualifiers']) for f in c['facts'] if f['fact_id'] in definite)
        count['possibly_matched_fact_qualifiers'] = sum(len(f['qualifiers']) for f in c['facts'] if f['fact_id'] in maybe)
        count['samples_without_consumed_predictions'] = not any(p['consumed'] for p in c['predictions'])
        count['samples_with_unresolved_judgments'] = bool(maybe or possible_q or
            count['uncertain_atomic_predictions'] or count['uncertain_faithful_predictions'])
        for arm in binding['arms']:
            totals.setdefault(arm,Counter()).update(count)
    metrics = {}
    for arm,c in totals.items():
        def interval(n,u,d):
            return {'definite':c[n], 'uncertain':c[u], 'denominator':c[d],
                    'lower':c[n]/c[d] if c[d] else None,
                    'upper':(c[n]+c[u])/c[d] if c[d] else None}
        m = {'counts':dict(c),
             'fact_recall':interval('definitely_covered_facts','possibly_covered_facts','gold_facts'),
             'atomicity':interval('atomic_predictions','uncertain_atomic_predictions','raw_predictions'),
             'faithfulness':interval('faithful_predictions','uncertain_faithful_predictions','raw_predictions'),
             'end_to_end_qualifier_retention':interval('definitely_retained_qualifiers','possibly_retained_qualifiers','gold_qualifiers'),
             'position_precision':c['exact_positions']/c['accepted_predictions'] if c['accepted_predictions'] else None}
        den=c['matched_fact_qualifiers']; max_den=den+c['possibly_matched_fact_qualifiers']
        m['conditional_qualifier_retention'] = {'definite_numerator':c['definitely_retained_qualifiers'],
            'definite_denominator':den,'possible_additional_denominator':max_den-den,
            'on_definite_matches':c['definitely_retained_qualifiers']/den if den else None,
            'conservative_lower':c['definitely_retained_qualifiers']/max_den if max_den else None,
            'conservative_upper':min(1,(c['definitely_retained_qualifiers']+c['possibly_retained_qualifiers'])/den) if den else (1 if max_den else None)}
        metrics[arm]=m
    return {'schema_version':1,'study_type':'agent_semantic_assessment',
            'agent_semantic_metrics':metrics,'human_semantic_metrics':None,'formal_delivery_complete':False,
            'packet_sha256':object_sha(packet),'review_sha256':object_sha(review),
            'rubric_sha256':packet['rubric_sha256'],'run_sha256':packet['run_sha256'],
            'reference_file_sha256':packet['reference_file_sha256'],
            'evaluator':review['evaluator'],'model_version_limitation':review['model_version_limitation'],
            'unique_cases_reviewed':len(cases),'exported_arm_cases':sum(len(b['arms']) for b in packet['bindings']),
            'bounds_meaning':'Judgment-uncertainty bounds, not sampling confidence intervals or calibrated accuracy.',
            'limitations':'Exposed reference subset. Same Agent second pass, no independent human calibration; repeated E/F outputs reused with provenance. Frozen references unchanged.'}
