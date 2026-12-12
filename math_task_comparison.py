"""Frozen matched rerun and fresh synthetic task comparison, separate metrics."""
from collections import Counter
from next_eval.common import require
import minimal_claims as api
from grounded_validation import acceptance as direct

FRESH = [
    api.case('F1', 'Sora opened a workshop in 2019 and closed it in 2026.',
        'When did Sora open and close the workshop?',
        'Sora opened the workshop in 2019 and closed it in 2026.', 'supports',
        ['Sora opened a workshop', 'Sora closed that workshop'], [['in 2019'], ['in 2026']]),
    api.case('F2', 'By August 2026, Pelan had not approved the harbor permit.',
        'Had Pelan approved the harbor permit by August 2026?',
        'Yes. Pelan approved the harbor permit in July 2026.', 'contradicts',
        ['Pelan had not approved the harbor permit'], [['negative approval', 'by August 2026']]),
    api.case('F3', 'The Mivo vaccine, introduced in February 2022, had been administered in nearly 18,000 doses by September 2025.',
        'When was the Mivo vaccine introduced, and how many people had received it by September 2025?',
        'The Mivo vaccine was introduced in February 2022. About 15,000 people had received it by September 2025; the number of doses was not recorded.', 'unresolved',
        ['Mivo vaccine introduced', 'Mivo vaccine administered in 18000 doses'],
        [['February 2022'], ['nearly', 'doses not people', 'by September 2025']]),
    api.case('F4', 'On Thursday, the engineer said, "The tower is stable."',
        'Did the engineer say on Thursday that the tower was stable?',
        'Yes. On Thursday, the engineer said that the tower was stable.', 'supports',
        ['Engineer said tower is stable'], [['on Thursday', 'attributed assertion, not unqualified tower stability']]),
    api.case('F5', 'Taro said, "The hatch is sealed." Later, Nemi said, "The hatch is sealed."',
        'What did Taro and Nemi say about the hatch?',
        'Taro said that the hatch was sealed. Later, Nemi said that the hatch was open and did not say that it was sealed.', 'contradicts',
        ['Taro said hatch sealed', 'Nemi said hatch sealed'], [['Taro attribution'], ['Nemi attribution', 'later than Taro']]),
    api.case('F6', 'Mira received a silver key from Niko and then put it in a drawer.',
        'What did Mira receive from Niko, and where did Mira subsequently put it?',
        'Mira received a silver key from Niko, then put that key in a cabinet. Mira did not put the key in a drawer.', 'contradicts',
        ['Mira received a key from Niko', 'Mira put that key in a drawer'],
        [['silver key'], ['it resolves to silver key', 'after receiving the key']]),
    api.case('F7', 'All four sensors in Room P were inspected on Monday except the sensor above the window.',
        'How many sensors are in Room P, and which were inspected on Monday?',
        'Room P has exactly four sensors. On Monday, the three sensors not above the window were inspected; the one sensor above the window was not inspected.', 'supports',
        ['Room P sensors inspected except window sensor'],
        [['four sensors total', 'all except one', 'on Monday', 'window sensor not inspected']]),
    api.case('F8', 'After the review ended in November 2024, Veda resigned.',
        'When did the review end, and what is known about Veda resigning?',
        'The review ended in November 2024. No record of Veda resigning was found. The available files do not establish whether or when Veda resigned.', 'unresolved',
        ['Review ended', 'Veda resigned after review'], [['November 2024'], ['after review, not necessarily November 2024']]),
]
REASONS = {
    'F1': 'Both events and their dates are explicitly established.',
    'F2': 'Approval in July is incompatible with no approval by August of the same year.',
    'F3': 'Introduction date agrees. A count of people, with doses unrecorded, establishes neither the claimed dose count nor its negation.',
    'F4': 'The evidence establishes the reported speech event, without establishing tower stability itself.',
    'F5': 'The answer explicitly denies the second reported speech event; different statements alone would not exclude both being said.',
    'F6': 'The single grammatical subject is Mira, and it refers to the silver key. Evidence explicitly denies drawer placement.',
    'F7': 'Exactly four total, exactly three inspected, and the unique window sensor uninspected establish the full quantified exception.',
    'F8': 'Review end is known, but absence of a record explicitly leaves resignation and its timing unknown.',
}
HEALTH = [
    {'id': 'H_numeric_before', 'source': 'On 17 October 2031, Rilo packed 406 cups.'},
    {'id': 'H_text_before', 'source': 'Lora placed the violet folder beside the wooden box.'},
    {'id': 'H_numeric_after', 'source': 'On 17 October 2031, Rilo packed 406 cups.'},
]
HEALTH_PROMPT = 'Copy the source exactly. Return only one JSON object with a single string field named copy.'


def specifications(old_cases):
    def health(row):
        return {'id': row['id'], 'arm': 'copy', 'cohort': 'health', 'system': HEALTH_PROMPT,
                'request': {'source': row['source']}, 'cap': 96, 'schema': None}
    out = [health(x) for x in HEALTH[:2]]
    for cohort, rows in [('rerun', old_cases), ('fresh', FRESH)]:
        for row in rows:
            for side in ('claim', 'evidence'):
                out.append({'id': row['id'], 'arm': side, 'cohort': cohort, 'system': api.PROMPT,
                            'request': api.request(row, side), 'cap': 384, 'schema': api.SCHEMA})
            out.append({'id': row['id'], 'arm': 'direct', 'cohort': cohort,
                        'system': direct.prompt('minimal-0'), 'request': direct.payload(row, 'minimal-0'),
                        'cap': 16, 'schema': None})
    return out + [health(HEALTH[-1])]


def score_case(row, records, review):
    """Same denominators as the prior study; never drop missing/invalid outputs."""
    c, e = records['claim']['output'], records['evidence']['output']
    ref = row['reference']; matches = review['matches']; t = Counter()
    ri = [m['reference_index'] for m in matches]
    require(len(ri) == len(set(ri)), 'Reference double counted')
    all_indices = set(range(len(c['facts'])))
    for m in matches:
        i, ai, qs = m['reference_index'], m['automatic_index'], m['retained']
        require(ai in all_indices and 0 <= i < len(ref['facts']), 'Match index')
        require(len(qs) == len(set(qs)) and set(qs) <= set(range(len(ref['qualifiers'][i]))), 'Qualifier index')
    used = {m['automatic_index'] for m in matches}
    extra = review['extra_claims']; ei = [x['index'] for x in extra]
    require(len(ei) == len(set(ei)) and set(ei) == all_indices - used, 'Unmatched output census')
    require(all(x['category'] in ('unsupported', 'duplicate', 'valid_extra', 'incomplete_fragment') for x in extra), 'Extra category')
    errors = {x['index'] for x in review['introduced_errors']} | {x['index'] for x in extra if x['category'] == 'unsupported'}
    non_atomic = set(review['non_atomic'])
    require(errors | non_atomic <= all_indices, 'Review output index')
    counts = Counter(m['automatic_index'] for m in matches)
    require({ai for ai, n in counts.items() if n > 1} <= non_atomic, 'Merged facts must be marked non-atomic')
    require(review['note'] and review['evidence_review'], 'Review rationale missing')
    t.update(packets=1, reference_facts=len(ref['facts']), reference_qualifiers=sum(map(len, ref['qualifiers'])),
             identified_facts=len(matches), retained_qualifiers=sum(len(m['retained']) for m in matches),
             independently_identified_facts=sum(m['automatic_index'] not in non_atomic for m in matches),
             fully_faithful_facts=sum(len(m['retained']) == len(ref['qualifiers'][m['reference_index']]) and m['automatic_index'] not in errors for m in matches),
             localized_identified_facts=sum(c['facts'][m['automatic_index']]['locator']['status'] == 'unique' for m in matches),
             generated_claims=len(c['facts']), non_atomic_claims=len(non_atomic), introduced_wrong_claims=len(errors),
             incomplete_claims=sum(x['category'] == 'incomplete_fragment' for x in extra),
             empty_claim_packets=int(not c['facts']), claim_schema_valid=int(c['schema_valid']), evidence_schema_valid=int(e['schema_valid']))
    for side, p in [('claim', c), ('evidence', e)]:
        t[side + '_truncated'] += not p['complete']
        for f in p['facts']:
            loc = f['locator']; src = row['text'] if side == 'claim' else row['evidence'][0]['answer']
            require(loc == api.locate(src, f['quote']), 'Locator replay differs')
            for span in loc['candidates']:
                require(src[span['start_idx']:span['end_idx']] == f['quote'], 'Slice mismatch')
                t[side + '_exact_candidates'] += 1
            t[side + '_quotes_' + loc['status']] += 1
    label = records['direct']['output']['label']; relation = ref['relation']
    t['direct_total_' + relation] += 1; t['direct_agree_' + relation] += label == relation
    t['direct_execution_failure'] += label == 'execution_failure'
    for arm, record in records.items():
        for key in ('input_tokens', 'output_tokens', 'seconds'): t[arm + '_' + key] += record[key]
    return dict(t)


def totals(cases):
    t = Counter()
    for c in cases:
        for key, value in c['metrics'].items(): t[key] += value
    return dict(t)


def gates(t):
    return {
        'independent_facts_90pct': t.get('independently_identified_facts', 0) >= .9 * t['reference_facts'],
        'qualifiers_95pct': t.get('retained_qualifiers', 0) >= .95 * t['reference_qualifiers'],
        'no_wrong_assertion': t.get('introduced_wrong_claims', 0) == 0,
        'all_claim_quotes_exist': t.get('claim_quotes_missing', 0) == 0 and t.get('empty_claim_packets', 0) == 0,
        'all_evidence_quotes_exist': t.get('evidence_quotes_missing', 0) == 0,
        'direct_supports_90pct': t.get('direct_agree_supports', 0) >= .9 * t['direct_total_supports'],
        'direct_contradicts_90pct': t.get('direct_agree_contradicts', 0) >= .9 * t['direct_total_contradicts'],
        'direct_unresolved_90pct': t.get('direct_agree_unresolved', 0) >= .9 * t['direct_total_unresolved'],
    }
