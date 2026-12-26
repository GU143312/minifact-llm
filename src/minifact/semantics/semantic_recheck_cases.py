"""Fresh fictional near-transfer and extension cases, never development prompts."""
import copy

from next_eval.common import validate_inputs

GROUPS = [
    ('entity', 'The Cobalt ferry stops at Elan.', 'Which ferry route is recorded?',
     'The Cobalt ferry stops at Elan.', 'The Cobalt ferry does not stop at Elan; its only stop is Tavin.',
     'The Copper ferry stops at Elan.', 'entity',
     'The evidence must be about Cobalt, not Copper.'),
    ('event_time', 'The one-off Zephyr inspection ended on 14 May 2032.', 'What happened on the recorded date?',
     'The one-off Zephyr inspection ended on 14 May 2032.',
     'The one-off Zephyr inspection ended on 15 May 2032, not 14 May.',
     'The one-off Zephyr inspection began on 14 May 2032; its ending date is not recorded.', 'time',
     'An inspection start date does not establish its ending date.'),
    ('unit_conversion', 'Exactly 36 litres of juice were delivered to the Cedar shop.', 'What juice delivery was recorded?',
     'Exactly 48 full bottles, each containing 750 millilitres of juice, were delivered to the Cedar shop.',
     'Exactly 48 full bottles, each containing 500 millilitres of juice, were delivered to the Cedar shop.',
     'Exactly 48 bottles of juice were delivered to the Cedar shop; their contents volume is not recorded.', 'quantity_unit',
     '48 times 750 mL is 36 L; 48 times 500 mL is 24 L. Bottle count alone does not give litres.'),
    ('inclusive_threshold', 'At most 40 new permits were issued in Nerin during June 2031.', 'What permit count is recorded?',
     'Exactly 40 new permits were issued in Nerin during June 2031.',
     'Exactly 41 new permits were issued in Nerin during June 2031.',
     'Exactly 40 new permits were issued in Nerin during June 2030; no June 2031 count is given.', 'quantity_unit',
     'At most includes equality; a count from 2030 does not determine 2031.'),
    ('negation', 'Nobody entered the Kel vault on Thursday.', 'What does the record say about entry into the Kel vault on Thursday?',
     'No person entered the Kel vault on Thursday.',
     'A guard entered the Kel vault on Thursday.',
     'A guard stood outside the Kel vault on Thursday; the record does not state whether anybody entered.', 'negation',
     'An explicit no-entry statement supports the negative claim; one entry refutes it; standing outside is insufficient.'),
    ('universal_scope', 'All three Vela pumps were dry at noon.', 'Which Vela pumps were dry at noon?',
     'Each of the three Vela pumps was dry at noon.',
     'Two Vela pumps were dry at noon, but the third was wet.',
     'One Vela pump was dry at noon; there is no information about the other two.', 'scope',
     'All three must be covered to support all; one wet counterexample suffices to refute all.'),
    ('attribution', 'In her recorded statement, Sela reported that the generator failed.', 'What reported statement does the record contain?',
     'Sela said: "The generator failed."',
     'Sela said: "The generator did not fail."',
     'Taro said: "The generator failed." The record does not give any statement by Sela.', 'attribution',
     'Preserve both the speaker and the polarity of the attributed content; a different speaker leaves Sela unresolved.'),
    ('before_after', 'Occupancy of the Ilex building fell after the transfer.', 'What occupancy counts are recorded?',
     'The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.',
     'The Ilex building had exactly 45 occupants before the transfer and exactly 60 after it.',
     'The Ilex building had exactly 45 occupants after the transfer; the earlier count is absent.', 'quantity_unit',
     'A fall needs both counts, with the after count below the before count.'),
    ('deadline', 'The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.',
     'What launch and cumulative shipment history is recorded for the Rilo device?',
     'Rilo launched in 2031. Its cumulative shipments reached exactly 90 by 31 December 2033.',
     'Rilo launched in 2031. Its cumulative shipments were only 80 at the end of 2033 and first reached 90 in 2034.',
     'Rilo launched in 2031. Its cumulative shipments eventually reached 90, but the date of that milestone is absent.', 'time',
     'The launch year is not the shipment deadline. Both the count and the by-end-2033 condition matter.'),
    ('modality', 'Under the Orin depot rules, Oren is required to return the badge.', 'What do the Orin depot rules say about Oren returning the badge?',
     'Oren must return the badge; doing so is compulsory.',
     'Oren is explicitly not required to return the badge; returning it is optional.',
     'Oren is permitted to return the badge. The rule excerpt says nothing about whether returning it is compulsory.', 'scope',
     'Permitted and required are different. Permission alone does not establish or deny an obligation.'),
    ('causality', 'Replacing the Fen valve caused the reduction in leakage.', 'What causal conclusion is established by the recorded trial?',
     'The controlled trial established that replacing the Fen valve caused the reduction in leakage.',
     'The controlled trial established that replacing the Fen valve had no effect on leakage; a separate pump repair caused the reduction.',
     'The Fen valve was replaced before leakage decreased, but no causal effect was established.', 'scope',
     'Temporal order alone establishes no causal effect; the support and contradiction packets explicitly establish opposing causal findings.'),
    ('conjunction', 'Mira signed the Leto permit and filed it on Tuesday.', 'What actions on the Leto permit are recorded for Mira?',
     'Mira signed the Leto permit on Tuesday and filed it on Tuesday.',
     'Mira signed the Leto permit on Tuesday but filed it on Wednesday, not Tuesday.',
     'Mira signed the Leto permit on Tuesday; the record contains no information about filing it.', 'time',
     'Both signing and filing belong to Mira; filing must be on Tuesday. A signing record alone omits the filing assertion.'),
]


def fixtures():
    rows, expectations = [], []
    for group_index, item in enumerate(GROUPS):
        group, claim, question, support, contradict, unresolved, critical, rule = item
        for variant, answer in enumerate((support, contradict, unresolved)):
            target = {'question': question, 'answer': answer, 'url': 'https://fiction.invalid/record'}
            irrelevant = {'question': 'How is the unrelated storage drawer labelled?',
                          'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}
            position = group_index % 2
            evidence = [target, irrelevant] if position == 0 else [irrelevant, target]
            row = {'id': f'fresh-{group_index+1:02d}-{variant}',
                   'text': 'In this fictional record: '+claim,
                   'context': {'claim_date': None, 'speaker': None, 'location_ISO_code': None},
                   'evidence': evidence}
            dimension = 'time' if group == 'inclusive_threshold' and variant == 2 else critical
            ref = {'id': row['id'], 'group': group, 'variant': variant, 'kind': 'primary', 'parent': None,
                   'relation': ('supports', 'contradicts', 'unresolved')[variant],
                   'critical_dimension': dimension, 'critical_condition': rule,
                   'decisive_evidence': answer, 'novel_group': group_index >= 8}
            rows.append(row)
            expectations.append(ref)
            if variant == group_index % 3:
                for kind in ('paraphrase', 'evidence_order'):
                    twin = copy.deepcopy(row)
                    twin['id'] += '-'+kind
                    if kind == 'paraphrase':
                        twin['evidence'][position]['answer'] = 'The entry states: '+answer
                        twin['evidence'][1-position]['answer'] = 'K9 is written on the drawer label.'
                    else:
                        twin['evidence'].reverse()
                    rows.append(twin)
                    expectations.append({**ref, 'id': twin['id'], 'kind': kind, 'parent': row['id']})
    validate_inputs(rows)
    return rows, expectations
