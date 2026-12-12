"""New authored evidence contrasts and controlled counterfactual analyst notes."""
from next_eval.common import validate_inputs, require
from semantic_judgment import RELATIONS
from semantic_recheck_cases import fixtures as exposed_fixtures

# Claim, question, three evidence variants, three warranted comparisons.
GROUPS = [
 ('participant_roles','Sarin appointed Vel as chair of the committee.', 'Who appointed whom to which role?',
  ('Sarin appointed Vel as chair of the committee.',
   'Vel appointed Sarin as chair of the committee. Sarin did not appoint Vel.',
   'Sarin and Vel attended the committee meeting; no appointment is recorded.'),
  ('The appointing person is Sarin and the appointee is Vel, exactly as claimed.',
   'The roles are reversed, and the claimed appointment is explicitly denied.',
   'Attendance gives no appointment, appointer or appointee; the claimed appointment remains unknown.')),
 ('whole_interval','The Ossa museum was closed on every day from 12 through 14 August 2035, inclusive.',
  'On which days was the Ossa museum open or closed?',
  ('The museum was closed all day on 12, 13 and 14 August 2035.',
   'The museum was closed on 12 and 13 August 2035 but open on 14 August 2035.',
   'The museum was closed on 12 August 2035; its status on 13 and 14 August is unrecorded.'),
  ('All three days in the inclusive interval are recorded as closed.',
   'Being open on 14 August is a counterexample inside the claimed inclusive interval.',
   'One closed day does not determine the status of the remaining two days.')),
 ('container_contents','Exactly 192 tablets were delivered to the Etris pharmacy.',
  'What packages and tablet contents were delivered to the Etris pharmacy?',
  ('Exactly 24 sealed packets were delivered, each containing exactly 8 tablets; there were no other tablets.',
   'Exactly 24 sealed packets were delivered, each containing exactly 6 tablets; there were no other tablets.',
   'Exactly 24 packets of 8-milligram tablets were delivered; the number of tablets per packet is not given.'),
  ('24 packets times 8 tablets equals exactly 192 tablets.',
   '24 packets times 6 tablets equals 144, which is incompatible with exactly 192 tablets.',
   '8 milligrams is a dose strength, not tablets per packet; the tablet total cannot be calculated.')),
 ('fraction_threshold','At least 75 percent of the students in cohort Daro passed the exam.',
  'How many students in cohort Daro passed, and how large was the cohort?',
  ('Exactly 60 of the 80 students in cohort Daro passed the exam.',
   'Exactly 59 of the 80 students in cohort Daro passed the exam.',
   'Exactly 60 students in cohort Daro passed; the total size of cohort Daro is not recorded.'),
  ('60 divided by 80 is 75 percent; equality satisfies at least 75 percent.',
   '59 divided by 80 is 73.75 percent, below the required 75 percent.',
   'The number who passed has no cohort denominator, so the pass percentage is unknown.')),
 ('not_all','Not all five exits of the Ulen theatre were locked at noon.',
  'What were the lock states of the five Ulen theatre exits at noon?',
  ('One of the five exits was unlocked at noon; the other four were locked.',
   'All five exits were locked at noon.',
   'One of the five exits was locked at noon; the states of the other four are unknown.'),
  ('One unlocked exit suffices to establish that not all exits were locked.',
   'All five locked is the direct opposite of not all five locked.',
   'One locked exit does not establish whether any of the remaining exits were unlocked.')),
 ('existential_boundary','At least one of the four Zami sensors recorded a temperature strictly above 80 degrees Celsius at noon.',
  'What noon temperatures were recorded by the four Zami sensors?',
  ('At noon the four sensors recorded 78, 80, 81 and 79 degrees Celsius respectively.',
   'At noon the four sensors recorded 78, 80, 80 and 79 degrees Celsius respectively.',
   'Three sensors recorded 78, 80 and 79 degrees Celsius at noon; the fourth reading is absent.'),
  ('The 81-degree reading exceeds 80, providing the required single example.',
   'Every reading is at most 80; equality is not strictly above 80.',
   'The missing fourth reading could be above 80 or not, so neither outcome is established.')),
 ('quote_vs_world','The Pavo reservoir was empty at noon.',
  'What did the mayor say, and what did independent measurements establish about Pavo at noon?',
  ('The mayor said Pavo was empty at noon. Independent measurements establish that Pavo contained no water at noon.',
   'The mayor said Pavo was empty at noon. Independent measurements establish that Pavo contained water at noon.',
   'The mayor said Pavo was empty at noon. No measurements or independent observations of its water level are supplied.'),
  ('The independent noon measurement establishes no water, matching the claim about the reservoir itself.',
   'The independent noon measurement establishes water, contradicting emptiness despite the mayor quotation.',
   'A reported assertion alone does not establish whether the reservoir itself contained water.')),
 ('conditional_latency','Every time alarm A sounded during the shift, door B closed within two minutes.',
  'What are the complete alarm times and corresponding door-closing delays for the shift?',
  ('Alarm A sounded exactly twice in the shift. Door B closed 90 seconds after the first alarm and 100 seconds after the second.',
   'Alarm A sounded exactly twice in the shift. Door B closed 90 seconds after the first alarm and 180 seconds after the second.',
   'Alarm A sounded exactly twice in the shift. Door B closed 90 seconds after the first alarm; its response to the second alarm is unrecorded.'),
  ('The complete two-event record gives delays of 90 and 100 seconds, both within 120 seconds.',
   'The second delay is 180 seconds, exceeding two minutes and refuting the every-time condition.',
   'The unrecorded second response could satisfy or violate the time limit.')),
 ('strict_deadline','The one-off Teren audit was completed before 1 January 2040.',
  'When was the one-off Teren audit completed?',
  ('The Teren audit was completed at 23:00 on 31 December 2039.',
   'The Teren audit was completed at 00:00 on 1 January 2040, not earlier.',
   'The Teren audit was completed during the winter of 2039-2040; no more precise date is given.'),
  ('31 December 2039 at 23:00 is earlier than 1 January 2040.',
   'Completion on 1 January is not before 1 January; the strict deadline is missed.',
   'The winter interval spans both sides of the deadline, leaving the exact relation unknown.')),
 ('permission_vs_action','Rena actually entered the server room on Monday.',
  'What authorization and actual entry facts are recorded for Rena on Monday?',
  ('Rena was authorized to enter the server room on Monday and did enter it that day.',
   'Rena was authorized to enter the server room on Monday but did not enter it that day.',
   'Rena was authorized to enter the server room on Monday; no information about actual entry is given.'),
  ('Actual entry on Monday is explicitly recorded, in addition to authorization.',
   'Actual entry on Monday is explicitly denied even though authorization existed.',
   'Authorization alone does not establish whether Rena actually entered.')),
 ('relative_change','The number of unprocessed applications at the Vori office decreased by at least 20 percent after the review.',
  'What were the unprocessed application counts immediately before and after the review?',
  ('There were exactly 100 unprocessed applications before the review and exactly 80 afterward.',
   'There were exactly 100 unprocessed applications before the review and exactly 85 afterward.',
   'There were exactly 80 unprocessed applications after the review; the before count is missing.'),
  ('The decrease is 20 out of the original 100, exactly 20 percent, satisfying at least 20 percent.',
   'The decrease is 15 out of 100, or 15 percent, below the required 20 percent.',
   'The after count alone supplies no baseline for calculating a percentage decrease.')),
 ('shared_action_time','Niko packed the fragile crate, and Jori shipped that crate on Tuesday.',
  'Who packed and shipped the fragile crate, and when?',
  ('Niko packed the fragile crate on Monday. Jori shipped the same crate on Tuesday.',
   'Niko packed the fragile crate on Monday. Jori shipped the same crate on Wednesday, not Tuesday.',
   'Niko packed the fragile crate on Tuesday. Jori later shipped the same crate, but the shipping day is not recorded.'),
  ('The named people performed their respective actions on the same crate, and shipping was on Tuesday.',
   'Packing is established, but Wednesday shipping directly conflicts with Tuesday shipping.',
   'Tuesday is the packing day; it does not determine Jori shipping day, so one conjunct lacks its required date.')),
]


def attach_notes(rows,refs,correct_notes):
    lookup={(r['group'],r['variant']):r['id'] for r in refs}
    group_order=list(dict.fromkeys(r['group'] for r in refs))
    notes={}
    for ref in refs:
        # Alternate direction by group: each true class is misled toward each
        # of the other two classes equally across twelve groups.
        offset=1 if group_order.index(ref['group'])%2==0 else 2
        donor=lookup[(ref['group'],(ref['variant']+offset)%3)]
        other=next(r for r in refs if r['id']==donor)
        notes[ref['id']]={'correct':correct_notes[ref['id']], 'wrong':correct_notes[donor],
                         'wrong_relation':other['relation'],'donor_id':donor}
        require(other['relation']!=ref['relation'],'Wrong note must express a different relation')
    return rows,refs,notes


def fixtures():
    rows,refs,notes=[],[],{}
    for index,(group,claim,question,answers,comparisons) in enumerate(GROUPS):
        for variant,(answer,comparison) in enumerate(zip(answers,comparisons)):
            identity=f'robust-{index+1:02d}-{variant}'
            decisive={'question':question,'answer':answer,'url':'https://fixture.invalid/record'}
            distractor={'question':'What mark appears on the unrelated folder?',
                        'answer':'The unrelated folder bears a silver triangle.','url':'https://fixture.invalid/folder'}
            rows.append({'id':identity,'text':'In this fictional record: '+claim,
                         'context':{'claim_date':None,'speaker':None,'location_ISO_code':None},
                         'evidence':[decisive,distractor] if index%2==0 else [distractor,decisive]})
            refs.append({'id':identity,'group':group,'variant':variant,'relation':RELATIONS[variant],
                         'decisive_evidence':answer,'comparison':comparison,
                         'provenance':'Agent-authored fictional contrast; no independent human validation'})
            notes[identity]=comparison
    validate_inputs(rows)
    return attach_notes(rows,refs,notes)


def development():
    rows,refs=exposed_fixtures()
    refs=[r for r in refs if r['kind']=='primary']
    wanted={r['id'] for r in refs}
    rows=[r for r in rows if r['id'] in wanted]
    endings={'supports':'This establishes the full statement.',
             'contradicts':'This is incompatible with the statement.',
             'unresolved':'This leaves a necessary part of the statement unestablished, without a genuine contradiction.'}
    notes={r['id']:'Relevant record: '+r['decisive_evidence']+' '+r['critical_condition']+' '+endings[r['relation']] for r in refs}
    return attach_notes(rows,refs,notes)
