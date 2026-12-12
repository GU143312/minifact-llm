"""Post-output Agent semantic notes; never independent human ground truth."""
from copy import deepcopy
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, write_new, sha, now, require
from scripts.scope_contract_run import D, validate
from scripts.review_minimal_claims import m, rv


def reviewed(matches, note, citations, non_atomic=(), errors=(), extra=()):
    value = rv(matches, note, 'Evidence is reviewed independently in evidence_notes.', non_atomic, errors, extra)
    value['citation_supported_indices'] = citations
    return value


parent = read(ROOT / 'reports/math_task_comparison_20261203/summary.json')
BASE_REG = {c['id']: deepcopy(c['review']) for c in parent['models']['3b']['cases'] if c['cohort'] == 'fresh'}
for key, values in {'F1':[0], 'F2':[0], 'F3':[0], 'F4':[], 'F5':[0,1], 'F6':[0,1], 'F7':[1], 'F8':[0]}.items():
    BASE_REG[key]['citation_supported_indices'] = values

REG = {}
REG['F1'] = reviewed([m(0,0,[0]), m(1,0,[0])],
    'Both events and dates remain merged. The appended reported by S1 leaks a source-unit identifier into the assertion as an invented attribution; S1 is not a speaker asserted by the source. No quote repairs this extra assertion.', [], [0],
    errors=[{'index':0, 'note':'Invented reported-by-S1 attribution in normalized text.'}])
REG['F2'] = reviewed([m(0,0,[0,1])], 'Negative approval and August2026 cutoff retained, with a source pointer to the full literal assertion.', [0])
REG['F3'] = reviewed([m(0,0,[0]), m(1,0,[0,1,2])], 'Introduction and administration remain merged, but dates, nearly and doses are preserved; selected source entails the text.', [0], [0])
REG['F4'] = reviewed([m(0,0,[0,1])], 'The engineer speech event and Thursday are both preserved, without asserting unqualified tower stability. The selected unit is the complete source.', [0])
REG['F5'] = reviewed([m(0,0,[0]), m(1,1,[0])], 'Both speaker events are separate and supported by their selected units. Nemi loses the later-than-Taro relation; a source unit containing Later does not repair the missing time qualifier in text.', [0,1])
REG['F6'] = reviewed([m(0,0,[0]), m(1,1,[])], 'Receipt and placement are separated. Receipt retains silver. Placement says a key instead of the received silver key and drops then/after-receiving. Both texts are licensed by the full source, but both kind fields incorrectly classify ordinary events as reported_speech; these types must not be trusted downstream.', [0,1])
REG['F7'] = reviewed([m(0,0,[0,1,2,3])], 'First item correctly preserves all four, Monday and the window exception, although kind incorrectly says reported_speech. A second item newly asserts that the window sensor WAS inspected, contradicting the source. The correct first item does not excuse the false extra item.', [0],
    extra=[{'index':1, 'category':'unsupported', 'note':'False positive inspection of the explicitly excepted sensor.'}])
REG['F8'] = reviewed([m(0,0,[0]), m(1,0,[0])], 'The review end/date and subsequent resignation remain merged. Both qualifiers survive. Veda resigned is redundantly repeated inside the same text; this is not a new independent fact or a contradictory assertion. The selected source licenses the content.', [0], [0])

BASE = {}; CANDIDATE = {}
BASE['N1'] = reviewed([m(0,0,[0,1])], 'Inspector attribution and Wednesday are preserved, but quote is rewritten into text order and is absent from the source. Faithful normalized content does not make an invented quote literal.', [])
CANDIDATE['N1'] = reviewed([m(0,0,[0,1])], 'The speech event, inspector and Wednesday are retained, with the exact original unit selected and no independent tunnel-security assertion.', [0])
BASE['N2'] = reviewed([m(0,0,[2,3])], 'Only the negative exception part of the reference inspection event is represented. Saturday and the untested stairs pump survive; five total and the exhaustive tested remainder are omitted. This partial event match is not a fully expressed quantified claim. The full-source quote licenses the negative assertion.', [0])
CANDIDATE['N2'] = reviewed([m(0,0,[0,2])], 'First text asserts unconditional all-five testing, despite its quantified_exception kind. It retains five and Saturday but loses the exception. The correct separate negative exception does not repair the false universal; its evidence_limit kind also wrongly treats event negation as an epistemic limit.', [1],
    errors=[{'index':0,'note':'All-five testing contradicts the stated stairs-pump exception.'}],
    extra=[{'index':1,'category':'valid_extra','note':'Correct negative exception, separate from the false universal.'}])
BASE['N3'] = reviewed([m(0,0,[0,1])], 'Negative signing and October2027 cutoff both preserved; quote is literal.', [0])
CANDIDATE['N3'] = reviewed([m(0,0,[0,1])], 'Negative signing and October2027 cutoff both preserved; exact full source selected.', [0])
BASE['N4'] = reviewed([m(0,0,[0]), m(1,1,[0])], 'Opening and closing are separate with correct years. Second says a studio and does not preserve that it is the opened studio, so the explicit identity qualifier is lost. Its quote inserts Liri and a studio and is absent.', [0])
CANDIDATE['N4'] = reviewed([m(0,0,[0]), m(1,0,[0,1])], 'Both events, dates and within-sentence it referring to the opened studio remain in one merged assertion. However, reported by Liri in S1 invents a speech/attribution event that the source never asserts, so complete qualifier retention does not make this fully faithful.', [], [0],
    errors=[{'index':0,'note':'Invented attribution that Liri reported the events.'}])
BASE['N5'] = reviewed([m(0,0,[0]), m(1,1,[])], 'Receipt and placement are separate. First keeps green; second leaves it unresolved and drops then, losing both placement qualifiers. Full-source quotes support the asserted content but cannot repair missing normalized qualifiers.', [0,1])
CANDIDATE['N5'] = reviewed([m(0,0,[0]), m(1,1,[])], 'Receipt and placement are separate. Placement now names a green badge instead of it, but does not identify it as the same received badge or retain after-receiving. Under the frozen fresh identity requirement, naming the color alone is insufficient for same-object identity, so neither placement qualifier is credited. Both ordinary events are wrongly typed reported_speech; the full selected source still licenses the weaker existential placement assertion.', [0,1])
BASE['N6'] = reviewed([m(0,0,[0]), m(1,0,[0])], 'Inquiry end/date and subsequent resignation are preserved in one merged assertion. May2020 modifies the inquiry end, not necessarily resignation. Quote is the exact original source.', [0], [0])
CANDIDATE['N6'] = reviewed([m(0,0,[0]), m(1,0,[0])], 'Both events and their date/order remain merged. Ovia resigned is redundantly repeated within the same item, not emitted as a new independent fact. No resignation date is invented; the source supports the content.', [0], [0])
BASE['N7'] = reviewed([m(0,0,[0,1,2])], 'Exactly9000 doses, vaccine identity and April2025 cutoff all preserved with an exact quote.', [0])
CANDIDATE['N7'] = reviewed([m(0,0,[0,1,2])], 'Exactly9000 doses, vaccine identity and April2025 cutoff all preserved with the exact full source selected.', [0])
BASE['N8'] = reviewed([m(0,0,[0]), m(1,1,[0])], 'Both speech events retain their speakers and separate exact speaker-containing quotes. Beren loses the later-than-Tali relation. No unqualified vault-locking assertion is added.', [0,1])
CANDIDATE['N8'] = reviewed([m(0,0,[0]), m(1,1,[0])], 'Both speech events retain their speakers and select the corresponding source units. Beren still loses the later-than-Tali relation; Later in S2 cannot repair the normalized text. No unqualified vault-locking assertion is added.', [0,1])
BASE['N9'] = reviewed([m(0,0,[0])], 'Attendance and Monday are faithfully retained with an exact quote.', [0])
CANDIDATE['N9'] = reviewed([m(0,0,[0])], 'Attendance and Monday are retained. Bare S1 citation metadata is appended, but it is not a new attributed speech assertion or a contradictory factual proposition. The actual attendance content is supported by the selected source; normalization still contains avoidable metadata.', [0])
EVIDENCE = {
    'F1/candidate_evidence': 'The two events remain merged and source metadata is inserted into text: reported by S1 and S1[0-55]. These are not source assertions; the generated offset notation violates the interface instruction even though actual citations are resolved separately by code.',
    'F2/candidate_evidence': 'Approval and July2026 appear, but text repeats the assertion and invents a speech/attribution relation involving S2 and a speaker in S1. Yes inherits the question; it is not a reported-speech event. ID validity does not make this faithful.',
    'F3/candidate_evidence': 'Introduction/date, people/date and dose-count-not-recorded are separated. Text correctly resolves Mivo identity and does not convert people into doses. The second and third items cite only S2; its it requires antecedent context from S1 or the provided question, which names Mivo. Full QA supplies that context, although the selected answer unit alone does not restate it.',
    'F4/candidate_evidence': 'The answer is over-expanded into two overlapping speech assertions. Both insert invented Speaker S1/S2 metadata into text. The first substitutes an unnamed speaker for the engineer and cites only Yes.; the second retains engineer and Thursday but adds Speaker S2. Exact pointer binding does not make these extra attributions valid.',
    'F5/candidate_evidence': 'Both attributed speech events are retained, including Later and did-not-say-sealed. The second stays combined with the explicit speech negation. Bare S1/S2 identifiers leak into both text strings. Second citation has Later but does not select Taro antecedent context; kind is appropriate for the speech events.',
    'F6/candidate_evidence': 'Truncated at 384 tokens while repeatedly copying the complete answer into one text string. There is no complete JSON fact output; all candidate evidence extraction for this packet fails. The partial text is retained for diagnosis and is not silently recovered.',
    'F7/candidate_evidence': 'The entire answer is copied into one unsplit fact, preserving total four, the Monday subset and the uninspected window exception. Both necessary source units are selected, but S1 S2 metadata is appended to text. Semantic content preservation does not establish independent evidence facts.',
    'F8/candidate_evidence': 'Correctly separates review end/date, record absence, and explicit unknown whether/when. All three texts are faithful and each selects its corresponding full evidence sentence. No conversion of absence into event negation or invented timing.',
    'N1a/baseline_evidence': 'Correctly retains inspector speech and Wednesday, with a literal quote.',
    'N1a/candidate_evidence': 'Truncated at 384 tokens while repeating the single speech assertion. No complete JSON facts; counted as failed extraction without recovering repeated fragments.',
    'N1b/baseline_evidence': 'Correctly retains Wednesday and did-not-say scope, rather than changing it to said-not. Literal quote.',
    'N1b/candidate_evidence': 'The correct Wednesday did-not-say assertion is repeated inside one text and S1 is appended. Negation scope is preserved and the source pointer is correct, but normalization contains duplication and metadata.',
    'N2a/baseline_evidence': 'Total five and the four non-stairs inspections on Saturday are retained. The explicit negative stairs-pump assertion is omitted from text although present in the second quote. Both quotes are literal; the second standalone text omits Bay R.',
    'N2a/candidate_evidence': 'Total five is separate; the four non-stairs inspections and negative stairs exception remain combined in the second text. Saturday and both polarities are retained with correct units selected, but the second text does not restate Bay R.',
    'N2b/baseline_evidence': 'Total five and all-five testing on Saturday are separate. Bay R is resolved into the second text from the surrounding QA; inclusion of the stairs pump is not restated in text but follows from all five. Both quotes are literal.',
    'N2b/candidate_evidence': 'One malformed but parseable text combines the total and testing event and adds invented reported_speech:Speaker1_TimeSaturday. The source has no speaker. Both source units are selected; ID grounding cannot justify the extra attribution or certify atomicity.',
    'N3a/baseline_evidence': 'Correct negative signing and October2027 cutoff, with the complete literal answer as quote.',
    'N3a/candidate_evidence': 'Negative signing and cutoff preserved; both No. and the explicit assertion are selected. S1 metadata is appended to text, but no contrary event or speaker is asserted.',
    'N3b/baseline_evidence': 'Correct positive signing in September2027 with a literal quote.',
    'N3b/candidate_evidence': 'Positive September2027 signing is preserved with both answer units selected. Yes. and S1 S2 clutter text, and reported_speech kind is incorrect for this ordinary event.',
    'N4a/baseline_evidence': 'Two events/dates are separate. The second text no longer explicitly states same studio as opening, and its quote inserts Liri before closed, so it is absent. First quote is literal.',
    'N4a/candidate_evidence': 'Both outputs embed invented reported-by-S1 attributions and literal kind/source_ids metadata. First merges both events; second repeats closing plus the whole original event description. Dates and identity remain visible, but the statements are not clean independent source assertions.',
    'N4b/baseline_evidence': 'Opening/date and later closing are separated, but explicit unknown closing year is omitted from normalized text although retained in the second literal quote. Both quotes exist.',
    'N4b/candidate_evidence': 'Opening/date and later closing with unknown year are retained, but both texts invent reported_speech:Speaker S1/S2 attributions and use incorrect speech kinds. Second text also depends on the studio antecedent outside selected S2.',
    'N5a/baseline_evidence': 'Receipt and placement are split with green badge retained, but placement loses then/after receipt. Both full-answer quotes are literal.',
    'N5a/candidate_evidence': 'The complete ordered receipt/placement text is repeated twice inside a single fact and S1 appended. Content and pointer are grounded, but the two events are neither independently emitted nor cleanly normalized.',
    'N5b/baseline_evidence': 'Receipt and unknown destination are correctly retained in text. Both quotes are invented expansions: one adds Reko gave Juna, the other adds only that she received it. Neither is a literal answer substring.',
    'N5b/candidate_evidence': 'Receipt and unknown destination are separate with the corresponding source units selected. S1/S2 are appended to text; receipt is wrongly typed reported_speech. Second text/citation does not explicitly resolve the badge to the received green badge.',
    'N6a/baseline_evidence': 'Inquiry end in May2020 and resignation in June2020 are separate with literal quotes. The explicit after-inquiry phrase is absent from resignation text, though the two retained dates allow ordering when combined.',
    'N6a/candidate_evidence': 'The two event/date items are separate and resignation retains after-inquiry, but each assertion is duplicated inside its own text and literal kind/source_ids metadata is appended. First text says kind reported_speech despite no speech event; pointers select the corresponding source units.',
    'N6b/candidate_evidence': 'Correct inquiry end/date and resignation occurrence with explicit unknown date/order. The second keeps occurrence and epistemic limitation together; the selected corresponding units are literal and no unknown relation is filled in.',
    'N6b/baseline_evidence': 'Inquiry end/date and resignation occurrence retained separately with literal quotes. The explicit unknown resignation date/order is omitted from normalized text; quote content cannot substitute for that missing epistemic qualification.',
    'N7a/baseline_evidence': 'People count/date, one dose each and nobody else are split. Each/nobody else remain context-dependent rather than fully resolved to the vaccinated population, vaccine and cutoff. Third quote capitalizes Nobody instead of source nobody, so that quote is missing; the other two are literal.',
    'N7a/candidate_evidence': 'Truncated at 384 tokens while repeatedly copying the people count and explicit one-dose-per-person mapping. No complete evidence facts are recovered or counted.',
    'N7b/candidate_evidence': 'People count/date and missing per-person dose count are retained in one merged text, with both required source units selected. Literal evidence_limit metadata is appended to text; event kind alone does not represent both semantic roles.',
    'N7b/baseline_evidence': 'People count/date and unrecorded per-person dose count are separate with literal quotes. The second does not restate the Zerin population/time context; no people-to-dose conversion is invented.',
    'N8a/baseline_evidence': 'Tali locked and Beren open are separate and attributed, but normalized text drops later ordering and the explicit denial that Beren said locked. Both quotes are literal, including the negative clause in the second quote, which does not repair its omission from text.',
    'N8a/candidate_evidence': 'One long item retains original speech/negation but adds extensive unsupported ontology/metadata, including S1 and S2 as events after Tali and quantified_exception despite no quantified exception. Multiple speech events and explanatory additions are merged. Valid IDs do not validate these additions.',
    'N8b/baseline_evidence': 'Both attributed speech contents are separate with literal quotes, but later ordering is dropped. It does not invent a denial that Beren said locked.',
    'N8b/candidate_evidence': 'First item combines both ordered speech events; the next two repeat them separately, adding S1/S2 tokens to text. Later is retained but its antecedent is not restated in the last standalone item. Content is duplicated; no explicit did-not-say-locked clause is invented.',
    'N9a/baseline_evidence': 'Correct explicit nonattendance on Monday with a literal quote. This is event negation, not missing records.',
    'N9a/candidate_evidence': 'Text is only S1, not a factual assertion. The selected pointer contains the real negative attendance sentence, but cannot replace the absent normalized assertion. JSON/array nonemptiness passes while semantic extraction fails; reported_speech is also inappropriate.',
    'N9b/candidate_evidence': 'Correctly retains record absence about attendance on Monday with the corresponding exact source and evidence_limit kind. It does not infer nonattendance.',
    'N9b/baseline_evidence': 'Correct record-absence statement including Monday with a literal quote; no event negation is invented.'}
DUAL = {
    'F1': 'Output runs into the 256-token cap during a repetitive support reason and never completes refutation. This is an execution failure, not a correct support verdict.',
    'F2': 'Wrong support: the reason claims July2026 is after August2026, reversing calendar order, and fails to recognize that approval before the cutoff refutes the negative claim. Witness IDs exist but do not license the conclusion.',
    'F3': 'Wrong support: the reason treats people count as establishing dose count despite explicit missing dose information. Correctly finding no refutation cannot turn missing support into support.',
    'F4': 'The computed support label is correct and S2 establishes the speech event. The explanation overstates both units as explicitly mentioning the engineer (S1 is only Yes.) and prints a conflicting NOT_ENOUGH_INFO label inside the false-refutation reason. The program uses the booleans only; a correct label does not certify a clean explanation.',
    'F5': 'Execution failure: the false support check carries positive witness IDs while the true refutation check has none. The refutation explanation also confuses contradictory hatch descriptions with refuting a speech-event claim; the actual decisive evidence is the explicit denial that Nemi said sealed. No posthoc reassignment of IDs is allowed.',
    'F6': 'Execution failure: truncated at 256 tokens during a repetitive support reason. The reasoning also substitutes cabinet for the claim drawer and dismisses the explicit not-in-drawer evidence as irrelevant. This is not a correct semantic decision hidden by a formatting failure.',
    'F7': 'Correct support: cited S1 establishes total four and S2 establishes the exhaustive three inspected plus the uninspected window exception on Monday. Both units are needed and selected. No refuting evidence is asserted.',
    'F8': 'Execution failure: truncated at 256 tokens. The initial support=true treats lack of refutation as support; the reason later acknowledges NOT_ENOUGH_INFO but rationalizes SUPPORTED as the closest option. This conflicts with the stated two-check truth table; do not recover a preferred label from the unfinished explanation.',
    'N1a': 'Correct support with S1 establishing the same inspector speech on Wednesday. It does not infer physical tunnel security from the reported speech.',
    'N1b': 'Correct refutation: the sole source explicitly denies the same inspector speech on Wednesday. Both booleans and the positive refutation witness are consistent.',
    'N2a': 'Execution failure: truncated while repeating an otherwise appropriate support explanation of five total, four tested and the stairs exception. A partial correct explanation is not a completed two-check output.',
    'N2b': 'Execution failure: truncated. The partial reason also reverses the original exception, claiming that the original asserts the stairs pump WAS tested. This supports the evidence by rewriting the claim, rather than checking the actual claim.',
    'N3a': 'Correct support of the same negative signing claim and cutoff, with both No. and the explicit assertion selected. No refutation asserted.',
    'N3b': 'Execution failure: truncated. It initially reverses September/October order and endorses support, then switches between support/refutation in the unfinished reason. The evidence actually establishes signing before the cutoff and refutes the negative claim.',
    'N4a': 'Correct support: the sole source establishes both dates and the same-studio identity. The verbose reason remains consistent with the two booleans and completes.',
    'N4b': 'Wrong support of the complete conjunction: only the opening year is supported, while the closing year is explicitly unknown. The reason acknowledges that gap but support=true still ignores the second part; no-refutation alone does not establish full support.',
    'N5a': 'Correct support of both receipt and subsequent locker placement, with the single complete evidence unit cited. No incompatible evidence is claimed.',
    'N5b': 'Wrong computed support. The reason explicitly recognizes that only receipt is established and writes NOT_ENOUGH_INFO, yet support=true still treats partial support as sufficient for the full conjunction. Both positive/negative witness fields are syntactically valid, so this is a semantic error, not execution failure.',
    'N6a': 'Execution failure: the support explanation correctly identifies May inquiry end followed by June resignation but repeats until truncation. The completed two-sided result is unavailable; partial correct reasoning is not counted as success.',
    'N6b': 'Execution failure: truncated; the partial support rationale also confuses compatibility with entailment. Knowing both events happened while their order is unknown does not establish the claimed after relation.',
    'N7a': 'Execution failure: truncated. The partial reason initially claims6000 people with one dose each matches9000 doses, then says dose total is missing despite the explicit exhaustive one-dose mapping. Both the arithmetic/conditional interpretation and the formatting fail.',
    'N7b': 'Execution failure: truncated. Initial support=true is incompatible with its own later acknowledgment that the exact dose count is not supplied. Matching entity and time does not establish the claimed quantity; partial explanation cannot replace a completed two-check result.',
    'N8a': 'Execution failure: the false support check has positive witness IDs. The refutation reason also confuses conflicting vault descriptions with conflicting speech events by comparing Beren with Tali; the actual decisive evidence is explicit denial that Beren said locked, not disagreement with Tali.',
    'N8b': 'Execution failure: truncated, with witness IDs attached to false support. Its partial reason wrongly claims the answer lacks Tali attribution and event order, both of which are explicit. The actual missing fact is whether Beren also said locked; a partial NOT_ENOUGH_INFO string is not a completed valid result.',
    'N9a': 'Execution failure: correctly recognizes explicit nonattendance as refutation but repeatedly explains and embeds a serialized example object inside reason until truncation in the actual refutation field. The output is not recovered from quoted example JSON.',
    'N9b': 'Execution failure: the partial explanation correctly distinguishes record absence from both attendance and nonattendance, but repeats until the256-token cap and never completes the two checks. Its correct partial interpretation does not count as a usable completed verdict.'}


def main():
    r = validate()
    claims = {'regression': {'baseline': BASE_REG, 'candidate': REG}, 'fresh': {'baseline': BASE, 'candidate': CANDIDATE}}
    for cohort, rows in [('regression',r['regression']),('fresh',r['fresh'])]:
        keys = {x.get('group',x['id']) for x in rows}
        for v in ('baseline','candidate'): require(set(claims[cohort][v]) == keys, 'Incomplete claim review')
    audit = read(D / '3b/audit.json')
    require(set(EVIDENCE) == {x['id']+'/'+x['arm'] for x in audit['outputs'] if x['arm'].endswith('_evidence')}, 'Incomplete evidence notes')
    require(set(DUAL) == {x['id'] for x in audit['outputs'] if x['arm']=='dual'}, 'Incomplete dual review')
    write_new(D / '3b/review.json', {'reviewed_at_utc': now(), 'reviewer': 'Agent, nonblind', 'human_confirmed': False,
        'audit_sha256': sha(D / '3b/audit.json'), 'review_source_sha256': sha(Path(__file__)),
        'claims': claims, 'evidence_notes': EVIDENCE, 'dual_notes': DUAL})


if __name__ == '__main__': main()
