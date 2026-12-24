"""Authored fictional diagnostic fixtures. Expectations never enter model payloads."""
import copy

from next_eval.common import validate_inputs

# Claim, question, support, contradiction, unresolved, critical dimension,
# accepted unresolved check states, plain-language explanation.
GROUPS = [
    ('entity', 'In the fictional ledger, the Aster archive is in Lume.',
     'What location does the ledger give?',
     'The Aster archive is in Lume.', 'The Aster archive is in Varo, not Lume.',
     'The Beryl archive is in Lume.', 'entity', ['mismatch'],
     'A fact about Beryl does not establish the location of Aster.'),
    ('time', 'In the fictional ledger, the Aster archive opened on 1 September 2025.',
     'What event and date does the ledger record?',
     'The Aster archive opened on 1 September 2025.',
     'The Aster archive opened on 2 September 2025, not 1 September.',
     'The Aster archive held an inventory check on 1 September 2025.',
     'time', ['missing', 'mismatch'],
     'The date of an inventory check cannot establish the opening date.'),
    ('unit', 'In the fictional record, Luma clinic administered exactly 15000 vaccine doses during 2025.',
     'What vaccination count for Luma clinic during 2025 does the record provide?',
     'Luma clinic administered exactly 15000 vaccine doses during 2025.',
     'Luma clinic administered exactly 14000 vaccine doses during 2025.',
     'Exactly 15000 children received vaccines at Luma clinic during 2025.',
     'quantity_unit', ['mismatch', 'missing', 'uncertain'],
     'People and doses are different units; doses per person are not supplied.'),
    ('threshold', 'In the fictional record, Luma school newly enrolled more than 100 students in September 2025.',
     'What enrollment count does the record provide?',
     'Luma school newly enrolled exactly 120 students in September 2025.',
     'Luma school newly enrolled exactly 100 students in September 2025.',
     'Luma school newly enrolled exactly 120 students in September 2024.',
     'quantity_unit', ['aligned'],
     'The unresolved variant changes the year, so its critical check is time, not quantity.'),
    ('negation', 'In the fictional record, the keeper did not unlock the red cabinet on Monday.',
     'What does the record establish about the keeper and the red cabinet on Monday?',
     'The keeper did not unlock the red cabinet on Monday.',
     'The keeper unlocked the red cabinet on Monday.',
     'The keeper inspected the red cabinet on Monday.', 'negation', ['missing', 'uncertain'],
     'Inspection alone neither establishes unlocking nor establishes its absence.'),
    ('scope', 'In the fictional record, every one of the four Brin galleries was closed on Friday.',
     'What Friday closure information does the record provide for the four Brin galleries?',
     'All four Brin galleries were closed on Friday.',
     'Three Brin galleries were closed on Friday; the fourth was open.',
     'The north Brin gallery was closed on Friday; the record says nothing about the other three.',
     'scope', ['missing', 'uncertain'],
     'One closed gallery cannot establish that all four were closed.'),
    ('attribution', 'In the fictional record, director Nera said the bridge was safe.',
     'What does the complete quotation transcript record director Nera saying?',
     'Nera said: "The bridge is safe."', 'Nera said: "The bridge is not safe."',
     'Nera said: "The bridge was inspected."', 'attribution', ['missing', 'uncertain'],
     'The target is the content attributed to Nera, not the real safety of the bridge.'),
    ('comparison', 'In the fictional record, the Vale hall seat spacing increased after the renovation.',
     'What measurements of Vale hall seat spacing does the record provide?',
     'Seat spacing was exactly 1 metre before the renovation and exactly 2 metres afterward.',
     'Seat spacing was exactly 2 metres before the renovation and exactly 1 metre afterward.',
     'Seat spacing was exactly 2 metres after the renovation; no before measurement is given.',
     'quantity_unit', ['missing'],
     'An increase needs both measurements; an after measurement alone is insufficient.'),
]
RELATIONS = ('supports', 'contradicts', 'unresolved')


def fixtures():
    rows, expected = [], []
    for group_index, group in enumerate(GROUPS):
        name, claim, question, support, contradiction, unresolved, dimension, missing_checks, reason = group
        for variant, answer in enumerate((support, contradiction, unresolved)):
            target = {'question': question, 'answer': answer, 'url': 'https://fixture.invalid/record'}
            distractor = {'question': 'What colour is the unrelated catalogue cover?',
                          'answer': 'The catalogue cover is blue.', 'url': 'https://fixture.invalid/cover'}
            evidence = [target, distractor] if group_index % 2 == 0 else [distractor, target]
            row = {'id': f'sem-{group_index+1:02d}-{variant}', 'text': claim,
                   'context': {'claim_date': None, 'speaker': None, 'location_ISO_code': None},
                   'evidence': evidence}
            checks = ['aligned'] if variant == 0 else ['mismatch'] if variant == 1 else missing_checks
            critical = dimension
            if name == 'threshold' and variant == 2:
                critical, checks = 'time', ['mismatch']
            if name == 'attribution' and variant == 1:
                # Speaker is preserved; the polarity of the attributed content is not.
                critical = 'negation'
            ref = {'id': row['id'], 'group': name, 'variant': variant, 'kind': 'primary',
                   'parent': None, 'relation': RELATIONS[variant], 'critical_dimension': critical,
                   'accepted_checks': checks, 'target_answer': answer,
                   'rationale': reason if variant == 2 else 'The explicit record supports or contradicts the target.'}
            rows.append(row)
            expected.append(ref)
            if variant == group_index % 3:
                for perturbation in ('paraphrase', 'evidence_order'):
                    twin = copy.deepcopy(row)
                    twin['id'] += '-' + perturbation
                    if perturbation == 'paraphrase':
                        # Preserve the entire decisive proposition; alter only its neutral framing.
                        target_index = 0 if group_index % 2 == 0 else 1
                        twin['evidence'][target_index]['answer'] = 'Entry in the record: ' + answer
                        twin['evidence'][1-target_index]['answer'] = 'Blue is the colour of the catalogue cover.'
                    else:
                        twin['evidence'].reverse()
                    rows.append(twin)
                    expected.append({**ref, 'id': twin['id'], 'kind': perturbation, 'parent': row['id']})
    validate_inputs(rows)
    return rows, expected
