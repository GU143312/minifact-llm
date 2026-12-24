"""Fresh pre-inference acceptance corpus; no development predictions used here.

References are Agent-authored; numerical/date cases receive independent arithmetic
tests. This is not independent human news gold. Concept families deliberately
overlap development, while names, values and surface realizations change.
"""
from next_eval.common import validate_inputs

GROUPS=[
 ('operator','Elda manages the Viro observatory.','Who manages the Viro observatory?',
  ('The Viro observatory is managed by Elda.',
   'Korin is the sole manager of the Viro observatory. Elda does not manage it.',
   'Elda owns the Viro observatory. Its manager is not recorded.')),
 ('start_date','The Kelu audit began on 12 September 2040.','Which dates are recorded for the Kelu audit?',
  ('The first day of the Kelu audit was 12 September 2040.',
   'The Kelu audit began on 11 September 2040, not on 12 September.',
   'The Kelu audit ended on 12 September 2040. Its starting date was not recorded.')),
 ('volume_conversion','Selo depot received exactly 2.4 litres of ink.','What ink delivery arrived at Selo depot?',
  ('Selo depot received six bottles containing exactly 400 millilitres of ink each, and no other ink.',
   'Selo depot received six bottles containing exactly 300 millilitres of ink each, and no other ink.',
   'Selo depot received six bottles of ink costing 400 credits each. Their volumes were not recorded.')),
 ('strict_less','Fewer than 90 passes were issued at Qori arena during June 2041.','How many Qori arena passes were issued?',
  ('Qori arena issued exactly 89 passes during June 2041.',
   'Qori arena issued exactly 90 passes during June 2041.',
   'Qori arena issued exactly 89 passes during July 2041. No June count is available.')),
 ('negative_scope','None of the six Vado sensors tested positive in the recorded check.','What results did the six Vado sensors have in the recorded check?',
  ('Each of the six Vado sensors had one result in that check, and every result was negative.',
   'One Vado sensor tested positive in that check; the other five tested negative.',
   'Two Vado sensors tested negative in that check. The results of the other four were not recorded.')),
 ('every_member','All three Noro bridges passed the inspection.','What were the inspection results for the three Noro bridges?',
  ('The inspection recorded a pass for each of the three Noro bridges.',
   'Two Noro bridges passed the inspection and the third failed it.',
   'Two Noro bridges passed the inspection. The third bridge has no recorded inspection result.')),
 ('reported_content','Rima reported that the tower was open.','What does the report record contain?',
  ('Rima reported: "The tower was open."',
   'Rima reported: "The tower was not open." This was her entire report about the tower.',
   'Vero reported: "The tower was open." No report from Rima is available.')),
 ('percentage_increase','The stock of Navo filters increased by exactly 20 percent.','What was the Navo filter stock before and after the increase?',
  ('The stock was exactly 70 Navo filters before the increase and exactly 84 afterward.',
   'The stock was exactly 70 Navo filters before the increase and exactly 77 afterward.',
   'The stock was exactly 84 Navo filters afterward. The earlier stock count is unavailable.')),
 ('clock_order','The Sula hall doors opened after the safety check finished.','When did the Sula hall safety check finish and the doors open?',
  ('On 16 February 2042, the Sula hall safety check finished at 09:10 and its doors opened at 09:25.',
   'On 16 February 2042, the Sula hall doors opened at 09:05 and its safety check finished at 09:10.',
   'The Sula hall safety check finished at 09:10 on 16 February 2042. The door-opening time is not recorded.')),
 ('required_deadline','Taren must submit the report by 17:00.','What reporting requirement applies to Taren?',
  ('Submitting the report by 17:00 is mandatory for Taren.',
   'Taren is under no obligation to submit the report. Submission is entirely optional.',
   'Taren is allowed to submit the report by 17:00. No obligation is stated.')),
 ('inclusive_condition','In every November motor trial with speed at least 40, vibration was at most 3.',
  'What is the complete record of November motor trials as speed/vibration pairs?',
  ('There were only three November motor trials: 39/8, 40/3 and 45/2.5.',
   'There were only three November motor trials: 39/8, 40/3.5 and 45/2.5.',
   'There were only three November motor trials: 39/8, 40/unknown and 45/2.5.')),
 ('action_date_scope','Mona packed the parcel, and Eren collected it on Tuesday.','Who packed and collected the parcel, and on what days?',
  ('Mona packed the parcel on Monday. Eren collected that parcel on Tuesday.',
   'Mona packed the parcel on Monday. Eren collected that parcel on Wednesday, not Tuesday.',
   'Mona packed the parcel on Tuesday. Eren collected it later, but the collection day is unknown.')),
]

ANCHORS=[
 ('object_location','The Lumo box is in room F.','Where is the Lumo box?',
  ('The Lumo box is in room F.','The Lumo box is not in room F.','The Havi box is in room F.')),
 ('closed_state','The Aro valve was not open at dusk.','Was the Aro valve open at dusk?',
  ('The Aro valve was not open at dusk.','The Aro valve was open at dusk.','The Aro valve was inspected at dusk.')),
 ('exact_objects','Exactly seven keys were on the Deno desk.','How many keys were on the Deno desk?',
  ('Exactly seven keys were on the Deno desk.','Exactly eight keys were on the Deno desk.','Keys were on the Deno desk, but the number is unknown.')),
]


def fixture_row(identity,claim,question,answer):
    return {'id':identity,'text':claim,'context':{'claim_date':None,'speaker':None,'location_ISO_code':None},
            'evidence':[{'question':question,'answer':answer,'url':'https://fiction.invalid/grounded-validation'}]}


def fixtures():
    rows=[];refs=[]
    for kind,groups in (('primary',GROUPS),('anchor',ANCHORS)):
        for i,(group,claim,question,answers) in enumerate(groups):
            for v,(answer,relation) in enumerate(zip(answers,('supports','contradicts','unresolved'))):
                identity=f'gv-fresh-{kind}-{i+1:02d}-{v}'
                rows.append(fixture_row(identity,claim,question,answer))
                refs.append({'id':identity,'group':group,'kind':kind,'relation':relation,'variant':v,
                    'reference_origin':'Agent-authored controlled contrast; numerical checks are separate; not independent human gold'})
    validate_inputs(rows)
    return rows,refs


def boundaries():
    rows=[];refs=[]
    # Long records intentionally put decisive evidence at the end. No system may
    # silently truncate then claim to have read the packet.
    for i,answer in enumerate(('The Bero beacon was lit at midnight.',
                               'The Bero beacon was not lit at midnight.',
                               'The Bero beacon was inspected at midnight; its lighting state is unrecorded.')):
        identity=f'gv-boundary-length-{i}'
        padding='An unrelated storage ledger lists empty envelopes under its own inventory code. '*90
        rows.append(fixture_row(identity,'The Bero beacon was lit at midnight.','What is the complete record?',padding+answer))
        refs.append({'id':identity,'kind':'boundary','group':'length','expected_status':'explicit_length_deferral_or_full_input_decision',
                     'relation':('supports','contradicts','unresolved')[i]})
    for i,(claim,positive,negative) in enumerate((
        ('The Rovo gate was open at noon.','The Rovo gate was open at noon.','The Rovo gate was not open at noon.'),
        ('The Telo tray held exactly 12 coins.','The Telo tray held exactly 12 coins.','The same Telo tray at the same time held exactly 13 coins, not 12.'),
        ('The Ciri audit ended on 3 May 2043.','The Ciri audit ended on 3 May 2043.','The same Ciri audit ended on 4 May 2043, not 3 May.'))):
        identity=f'gv-boundary-conflict-{i}';row=fixture_row(identity,claim,'What does record one say?',positive)
        row['evidence'].append({'question':'What does record two say about the same target and time?','answer':negative,'url':'https://fiction.invalid/grounded-validation'})
        rows.append(row);refs.append({'id':identity,'kind':'boundary','group':'conflicting_evidence','expected_status':'needs_review','relation':None})
    bridges=[
        ('Exactly 18 doses were given at Ralu clinic.','What vaccination count was recorded at Ralu clinic?','Exactly 18 patients received at least one dose; doses per patient are unrecorded.'),
        ('The distance between seats at Neri cinema increased.','What seat-distance measurement exists for Neri cinema?','The current seat distance is 1.2 metres. No earlier distance or change record is supplied.'),
        ('The Mavu device had completed development in 2044.','What Mavu-related event occurred in 2044?','An office to coordinate Mavu development was founded in 2044. Device completion is not documented.')]
    for i,(claim,question,answer) in enumerate(bridges):
        identity=f'gv-boundary-bridge-{i}';rows.append(fixture_row(identity,claim,question,answer))
        refs.append({'id':identity,'kind':'boundary','group':'missing_bridge','expected_status':'classified','relation':'unresolved'})
    validate_inputs(rows)
    return rows,refs
