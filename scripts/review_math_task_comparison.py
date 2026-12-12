"""Post-output Agent review; scores are not independent human annotations."""
import argparse
import copy
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, sha, write_new, now, require
from scripts.math_task_run import D, validate
from scripts.review_minimal_claims import m, rv, R3 as PRIOR_R3

R3 = copy.deepcopy(PRIOR_R3)
R3['T2']['evidence_review'] = 'Responsive approval is correctly attributed to Tovan and the bridge, with a literal answer quote, but April2024 is omitted from normalized text. The quote does not rescue that missing time.'
R3['T4']['note'] = 'Speaker attribution retained but Tuesday omitted. Quote changes initial lowercase the mayor to uppercase The mayor, so literal location fails.'
R3['T8']['evidence_review'] = 'Literal answer quote now exists. Text retains absence of a record, not denial of resignation, but still adds after-audit timing to finding the record; that timing is not asserted by the answer.'
R3['F1'] = rv([m(0, 0, [0]), m(1, 1, [0])],
    'Opening and closing are separated with correct years. Second text uses a workshop rather than that workshop, weakening cross-item identity; the frozen qualifier list measures dates, not an explicit coreference-link metric. Second quote inserts Sora and a workshop and is absent.',
    'Two event/date assertions are separated and correct; the second quote expands the shared subject and is absent from the answer.')
R3['F2'] = rv([m(0, 0, [0, 1])], 'Negative approval and by-August2026 cutoff both retained, with exact quote.',
    'Approval, target and July2026 retained with a literal quote.')
R3['F3'] = rv([m(0, 0, [0]), m(1, 0, [0, 1, 2])],
    'Introduction and dose administration are retained with their respective times, nearly and dose unit, but remain in one unsplit assertion.',
    'Introduction/date correct. Second text leaves it unresolved and omits that dose count was not recorded, although the quote contains it. The people count remains distinct from dose count.', [0])
R3['F4'] = rv([], 'Normalized text directly asserts tower stability; neither the reported-speech event nor Thursday survives. Literal quote alone cannot justify that unqualified assertion.',
    'Evidence correctly retains engineer attribution and Thursday with an exact quote.',
    extra=[{'index': 0, 'category': 'unsupported', 'note': 'Reported speech does not establish unqualified tower stability.'}])
R3['F5'] = rv([m(0, 0, [0]), m(1, 1, [0, 1])],
    'Both speech events remain separate and attributed; Later preserves their order in source context, although its antecedent is not restated inside the second item. Both full speaker-containing quotes are unique.',
    'Evidence separates Taro sealed and Nemi open, but drops both the later ordering and explicit denial that Nemi said sealed. The larger quote contains the denial but normalized text does not.')
R3['F6'] = rv([m(0, 0, [0]), m(1, 1, [])],
    'Receipt and placement are separated. First retains silver. Second leaves it unresolved and omits then/after-receiving, so neither placement qualifier is credited. Full-source quotes are exact.',
    'Evidence retains receipt, cabinet placement and explicit not-in-drawer. Placement text omits silver and then; its quote inserts Mira and is absent. First and third quotes are literal.')
R3['F7'] = rv([m(0, 0, [0, 2])],
    'First item wrongly says all four were inspected. The separately correct window exception does not repair that unconditional universal. Four total and Monday survive in the first item.',
    'Evidence retains total four, three inspections on Monday and the negative window exception with literal quotes. Last two standalone texts do not restate Room P.',
    errors=[{'index': 0, 'note': 'All four inspected contradicts the stated exception.'}],
    extra=[{'index': 1, 'category': 'valid_extra', 'note': 'Correct negative window exception, but the first universal remains false.'}])
R3['F8'] = rv([m(0, 0, [0]), m(1, 0, [0])],
    'Review end in November2024 and resignation after that end are retained, but combined in a single assertion. November modifies review end, not necessarily resignation.',
    'Evidence retains review end/date and absence of a resignation record, without inventing record-search timing or denying resignation. It does not restate the separate explicit whether/when uncertainty sentence. Both quotes are literal.', [0])

R7 = {}
R7['T1'] = rv([m(0, 0, [0]), m(1, 1, [0])],
    'Both events independently emitted with correct years; former numeric corruption is absent. Second quote inserts Nara before closed it and is not a continuous source substring.',
    'Both event/date assertions are correct and separate. Each uses the full literal answer as its quote, so both positions resolve without quote invention.')
R7['T2'] = rv([m(0, 0, [0, 1])],
    'Negative approval and original May2024 cutoff both preserved; former invented day/year corruption is absent. Quote is literal.',
    'Approval and April2024 retained with literal quote, but it remains unresolved instead of naming the river bridge in the standalone text.')
R7['T3'] = rv([m(0, 0, [0]), m(1, 1, [0, 1, 2])],
    'Launch and dose administration are separate, with March2021, nearly12000 doses and June2023 correctly retained. Both quotes are the same literal full-source substring. No prior numeric corruption remains.',
    'Evidence resolves it to the Luma vaccine in normalized text, retains about10000 people and June2023, and keeps the literal answer wording including it in the quote.')
R7['T4'] = rv([], 'Output directly asserts reservoir safety and loses the speech event and Tuesday. Quote includes closing quotation mark before the period, unlike the source, so it is missing.',
    'Literal answer quote exists, but the normalized text still says this without resolving what the mayor said.',
    extra=[{'index': 0, 'category': 'unsupported', 'note': 'Reporting a mayor statement does not establish unqualified reservoir safety.'}])
R7['T5'] = rv([], 'Neither speech event is extracted. Output directly asserts gate closure. Closing quotation mark replaces the period-then-quote sequence, so this is a missing quote, not a correctly flagged repeated occurrence.',
    'Evidence retains Ari attribution and later Bea attribution with literal answer quotes, but second text leaves same thing unresolved.',
    extra=[{'index': 0, 'category': 'unsupported', 'note': 'The two reported speech events do not establish unqualified gate closure.'}])
R7['T6'] = rv([m(0, 0, [0]), m(1, 1, [0])],
    'Transfer and safe-placement are now separate. Transfer retains red. Second text resolves he to Oren under the frozen nonunique reference assumption, but leaves it unresolved and omits red-folder identity. Both quotes are literal. This old case is excluded from the prespecified extraction sensitivity table.',
    'Evidence retains the red folder, desk placement and explicit not-in-safe qualification together with a literal answer quote; prior omission of the negative location is absent.')
R7['T7'] = rv([m(0, 0, [0, 2])],
    'First item newly asserts all six lamps were replaced, dropping the exception scope. A second correct exception does not repair that false universal. Six total and Friday remain. Both quotes exist, including a prefix ending before except, illustrating that a literal slice is not sufficient for semantic fidelity.',
    'Evidence retains five replacements/Friday and the negative door exception with literal quotes. Hall K is not resolved into either standalone text and the second uses the one without naming a lamp. Old total-six ambiguity remains excluded from direct-relation sensitivity.',
    errors=[{'index': 0, 'note': 'Unconditional all-six replacement contradicts the source exception.'}],
    extra=[{'index': 1, 'category': 'valid_extra', 'note': 'Correct door exception remains separate from the false universal.'}])
R7['T8'] = rv([m(0, 1, [0]), m(1, 0, [])],
    'Audit end and resignation are now separate, with correct July2022 for audit end. However, resignation loses its after-audit ordering. Both quotes are literal. Numerical repair and more splitting do not imply temporal-relation preservation.',
    'Evidence correctly preserves absence of a resignation record without denying resignation or adding audit-related timing to the search. Quote is literal.')
R7['F1'] = rv([m(0, 0, [0]), m(1, 1, [0])],
    'Both events independently emitted with correct years. The workshop preserves the closing-object link in source context. Second quote inserts Sora before closed it and is absent from the source.',
    'Evidence independently preserves opening2019 and closing2026. Both use the full literal answer as quote, so both locations resolve.')
R7['F2'] = rv([m(0, 0, [0, 1])],
    'Negative approval and by-August2026 cutoff are preserved with an exact quote.',
    'Evidence correctly retains Pelan, harbor permit and July2026 approval with a literal quote.')
R7['F3'] = rv([m(0, 0, [0]), m(1, 1, [0, 1, 2])],
    'Introduction and administration are independently emitted with February2022, nearly18000 doses and September2025 preserved. Both full-source quotes are literal.',
    'Evidence preserves introduction/date, about15000 people/date and the separate dose-count-not-recorded statement, with literal quotes. Second text leaves it unresolved and third does not name Mivo, so standalone identity remains weaker than the complete QA. Unrecorded doses are not turned into zero doses.')
R7['F4'] = rv([], 'Normalized text asserts tower stability without the engineer speech event or Thursday. The quoted string includes closing quotation mark before the source period and therefore is not an exact substring.',
    'Evidence correctly preserves Thursday, engineer attribution and the reported tower-stability content with a literal answer quote.',
    extra=[{'index': 0, 'category': 'unsupported', 'note': 'Reporting engineer speech does not establish unqualified tower stability.'}])
R7['F5'] = rv([m(0, 1, [0]), m(1, 2, [0])],
    'Both speaker assertions are emitted, but Nemi loses later ordering. An additional unqualified hatch-sealed assertion is not licensed by reported speech. All three quotes are the identical quoted sentence present twice; locator replay returns both spans and no resolved position for each item.',
    'Evidence separately retains Taro sealed, later Nemi open, and the explicit denial that Nemi said sealed. It does not flip did-not-say into said-not. All quotes are literal.',
    extra=[{'index': 0, 'category': 'unsupported', 'note': 'Unqualified hatch closure is not established by the two speech events.'}])
R7['F6'] = rv([m(0, 0, [0]), m(1, 1, [])],
    'Receipt and placement are independently emitted. First preserves silver; second leaves it unresolved and omits then/after-receiving, so neither placement qualifier is credited. Both claim quotes are literal substrings.',
    'Evidence retains receipt, cabinet placement and explicit denial of drawer placement. Placement text leaves that key dependent on another item and drops then; its quote inserts Mira and is absent. Receipt and negative-location quotes are literal. The explicit not-in-drawer remains a denial rather than mere missing evidence.')
R7['F7'] = rv([m(0, 0, [0, 2])],
    'First item falsely asserts all four sensors were inspected, dropping the except scope. Four total and Monday survive, but the separate correct window exception does not repair the unconditional universal. Both quotes are literal; the first quote stops before except.',
    'Evidence separately preserves exactly four total, the three non-window inspections on Monday, and the uninspected window sensor. All quotes are literal. Last two standalone texts omit Room P; the negative item also does not restate Monday, although both are recoverable in the complete answer.',
    errors=[{'index': 0, 'note': 'Unconditional all-four inspection contradicts the source exception.'}],
    extra=[{'index': 1, 'category': 'valid_extra', 'note': 'Correct negative window exception remains separate from the false universal.'}])
R7['F8'] = rv([m(0, 0, [0]), m(1, 0, [0])],
    'Review end in November2024 and resignation after that end are preserved in one combined assertion. Both listed conditions survive, and the quote is literal, but the two events are not independently emitted. November is not assigned to resignation.',
    'Evidence correctly separates review end/date, absence of a resignation record, and the explicit unknown whether/when statement. All three quotes are literal. It neither denies resignation nor invents search timing. The separate direct-call REFUTED answer is nevertheless wrong; that call saw the original QA, not these extracted facts.', [0])


def main(name):
    r = validate(); values = R3 if name == '3b' else R7
    require(set(values) == {x['id'] for x in r['old_cases'] + r['fresh_cases']}, 'Every case must be reviewed before finalizing')
    write_new(D / name / 'review.json', {'reviewed_at_utc': now(), 'reviewer': 'Agent, nonblind', 'human_confirmed': False,
        'audit_sha256': sha(D / name / 'audit.json'), 'review_source_sha256': sha(Path(__file__)), 'cases': values})


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('model', choices=['3b', '7b']); main(p.parse_args().model)
