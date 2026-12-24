"""Frozen new minimal evidence contrasts for model x answer-format comparison."""
from next_eval.common import validate_inputs,require
from semantic_judgment import RELATIONS

# Statement, question, support/contradiction/unresolved evidence, reference reasons.
GROUPS=[
 ('operator_identity','Nemi operates the Azur laboratory.','Who operates the Azur laboratory?',
  ('Nemi operates the Azur laboratory.','Ravo alone operates the Azur laboratory; Nemi does not operate it.',
   'Nemi owns the Azur laboratory; the operator is not identified.'),
  ('The operator is exactly the named person.','The claimed operator is explicitly excluded.','Ownership does not establish who operates it.')),
 ('event_date','The Arven survey ended on 18 April 2036.','What survey event and date are recorded?',
  ('The Arven survey ended on 18 April 2036.','The Arven survey ended on 19 April 2036, not 18 April.',
   'The Arven survey began on 18 April 2036; its end date is absent.'),
  ('The same event has the same date.','The end date explicitly differs.','A start date does not determine an end date.')),
 ('package_contents','Exactly 72 tablets were delivered to Mero clinic.','What tablet delivery reached Mero clinic?',
  ('Exactly 9 packets, each with exactly 8 tablets, were delivered; there were no other tablets.',
   'Exactly 9 packets, each with exactly 7 tablets, were delivered; there were no other tablets.',
   'Exactly 9 packets of 8-milligram tablets were delivered; tablets per packet are not specified.'),
  ('9 times 8 tablets is 72.','9 times 7 tablets is 63, not 72.','Strength in milligrams does not give tablets per packet.')),
 ('strict_count','More than 250 visitors entered the Onel gallery in July 2037.','How many visitors entered the Onel gallery in July?',
  ('Exactly 251 visitors entered in July 2037.','Exactly 250 visitors entered in July 2037.',
   'Exactly 251 visitors entered in July 2036; no July 2037 count is given.'),
  ('251 is greater than 250.','250 equals rather than exceeds 250.','The count concerns a different year.')),
 ('negative_quantifier','None of the six Runi samples tested positive.','What were the results for the six Runi samples?',
  ('All six Runi samples tested negative.','One Runi sample tested positive and the other five tested negative.',
   'One Runi sample tested negative; the other five results are not available.'),
  ('All negative establishes none positive.','One positive result refutes none positive.','One negative result leaves five unknown.')),
 ('universal_scope','Each of the four Gavo docks was closed at noon.','Which Gavo docks were closed at noon?',
  ('All four Gavo docks were closed at noon.','Three Gavo docks were closed and the fourth was open at noon.',
   'Two Gavo docks were closed at noon; the other two statuses are not recorded.'),
  ('All four required objects are covered.','The open dock is a counterexample.','Two recorded closures cannot establish all four.')),
 ('speaker_content','Tavi said that the pump failed.','What does the quotation record show?',
  ('Tavi said: "The pump failed."','Tavi said: "The pump did not fail." This is the entire statement Tavi made about the pump.',
   'Toren said: "The pump failed." No statement by Tavi is supplied.'),
  ('Both speaker and attributed content match.','The complete quoted content has the opposite polarity.','Another speaker does not establish what Tavi said.')),
 ('percentage_change','The number of pending Rema applications fell by exactly 25 percent after processing.',
  'What were the pending Rema application counts before and after processing?',
  ('There were exactly 80 pending applications before processing and exactly 60 afterward.',
   'There were exactly 80 pending applications before processing and exactly 65 afterward.',
   'There were exactly 60 pending applications afterward; the before count is absent.'),
  ('The decrease is 20 out of 80, exactly 25 percent.','The decrease is 15 out of 80, or 18.75 percent.','A percentage decrease needs the missing baseline.')),
 ('event_order','The Sovan approval occurred before the deployment.','When did the Sovan approval and deployment occur?',
  ('Approval occurred on 6 June 2038 and deployment on 7 June 2038.',
   'Approval occurred on 8 June 2038 and deployment on 7 June 2038.',
   'Approval occurred on 6 June 2038; the deployment date is not recorded.'),
  ('6 June is before 7 June.','8 June is after 7 June, reversing the claim.','The missing deployment date prevents the comparison.')),
 ('obligation','Leni is required to report the incident within 24 hours.','What reporting obligation applies to Leni?',
  ('Leni must report the incident within 24 hours; this is compulsory.',
   'Leni has no obligation to report the incident; reporting is entirely optional.',
   'Leni is permitted to report the incident within 24 hours; no obligation is specified.'),
  ('The obligation and deadline are explicit.','Reporting is explicitly optional, contrary to required.','Permission establishes neither an obligation nor its absence.')),
 ('conditional_threshold','In every July trial with temperature above 10 degrees, pressure was below 20 units.',
  'What is the complete record of the July trials, as temperature/pressure pairs?',
  ('There were exactly three trials: 9/25, 11/19 and 12/18.',
   'There were exactly three trials: 9/25, 11/20 and 12/18.',
   'There were exactly three trials: 9/25, 11/unknown and 12/18.'),
  ('The two trials satisfying temperature above 10 have pressures 19 and 18, both below 20.',
   'The 11-degree trial has pressure 20, not below 20.',
   'The qualifying 11-degree trial lacks the pressure needed to evaluate the condition.')),
 ('conjunct_actor_time','Vesa sealed the crate, and Dina shipped that crate on Friday.',
  'Who sealed and shipped the crate, and when?',
  ('Vesa sealed the crate on Thursday. Dina shipped that same crate on Friday.',
   'Vesa sealed the crate on Thursday. Dina shipped that same crate on Saturday, not Friday.',
   'Vesa sealed the crate on Friday. Dina later shipped it, but the shipping day is not recorded.'),
  ('Both people performed the required actions, and shipping was on Friday.',
   'Saturday shipping conflicts with the Friday requirement.',
   'The sealing day does not establish the shipping day.')),
]
ANCHORS=[
 ('literal_location','The Eno marker is in room J.','Where is the Eno marker?',
  ('The Eno marker is in room J.','The Eno marker is not in room J.','The Peli marker is in room J.'),
  ('Literal match.','Explicit denial.','Different marker; no Eno location.')),
 ('literal_negative','The Zeri lamp was not lit at noon.','Was the Zeri lamp lit at noon?',
  ('The Zeri lamp was not lit at noon.','The Zeri lamp was lit at noon.','The Zeri lamp was inspected at noon.'),
  ('Literal negative match.','Explicit opposite.','Inspection gives no lighting state.')),
 ('literal_number','Exactly 14 cups were on the Keno tray.','How many cups were on the Keno tray?',
  ('Exactly 14 cups were on the Keno tray.','Exactly 13 cups were on the Keno tray.','There were cups on the Keno tray, but their number is not given.'),
  ('Exact count match.','Different exact count.','Count missing.')),
]


def fixtures():
    rows,refs=[],[]
    for kind,groups in [('primary',GROUPS),('anchor',ANCHORS)]:
        for index,(group,claim,question,answers,reasons) in enumerate(groups):
            require(len(answers)==len(reasons)==3,'Contrast must have three variants')
            for variant,(answer,reason) in enumerate(zip(answers,reasons)):
                identity=f'mf-{kind}-{index+1:02d}-{variant}'
                rows.append({'id':identity,'text':claim,
                    'context':{'claim_date':None,'speaker':None,'location_ISO_code':None},
                    'evidence':[{'question':question,'answer':answer,'url':'https://fiction.invalid/model-format'}]})
                refs.append({'id':identity,'kind':kind,'group':group,'variant':variant,
                    'relation':RELATIONS[variant],'reason':reason,
                    'provenance':'Agent-authored and logically reviewed, not independent human gold'})
    validate_inputs(rows)
    return rows,refs
