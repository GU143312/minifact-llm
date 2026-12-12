"""Agent-authored paired diagnostics, never passed to models with references."""
from copy import deepcopy
from minimal_claims import case


def pair(group, text, question, facts, qualifiers, variants):
    return [dict(case(group + suffix, text, question, answer, label, deepcopy(facts), deepcopy(qualifiers)),
                 group=group, reference_reason=reason) for suffix, answer, label, reason in variants]


def fresh():
    rows = []
    rows += pair('N1', 'On Wednesday, the inspector said, "The tunnel is secure."',
        'What did the inspector say on Wednesday?', ['Inspector said tunnel secure'],
        [['Wednesday', 'inspector attribution, not unqualified tunnel security']], [
        ('a', 'On Wednesday, the inspector said that the tunnel was secure.', 'supports', 'Establishes the speech event, not physical security.'),
        ('b', 'On Wednesday, the inspector did not say that the tunnel was secure.', 'contradicts', 'Explicitly denies the claimed speech event.')])
    rows += pair('N2', 'All five pumps in Bay R were tested on Saturday except the pump beside the stairs.',
        'Which pumps in Bay R were tested on Saturday?', ['Bay R pumps tested except stairs pump'],
        [['five pumps total', 'all except one', 'Saturday', 'stairs pump not tested']], [
        ('a', 'Bay R has exactly five pumps. On Saturday, the four pumps not beside the stairs were tested; the pump beside the stairs was not tested.', 'supports', 'Total, exhaustive subset and negative exception agree.'),
        ('b', 'Bay R has exactly five pumps. All five, including the pump beside the stairs, were tested on Saturday.', 'contradicts', 'The claimed untested exception was explicitly tested.')])
    rows += pair('N3', 'By October 2027, Daro had not signed the lease.',
        'Had Daro signed the lease by October 2027?', ['Daro had not signed lease'],
        [['negative signing', 'by October 2027']], [
        ('a', 'No. Daro had not signed the lease by October 2027.', 'supports', 'Same negative assertion and cutoff.'),
        ('b', 'Yes. Daro signed the lease in September 2027.', 'contradicts', 'A signature before the cutoff refutes the negative claim.')])
    rows += pair('N4', 'Liri opened a studio in 2017 and closed it in 2021.',
        'When did Liri open and close the studio?', ['Liri opened studio', 'Liri closed that studio'],
        [['2017'], ['2021', 'same studio as opening']], [
        ('a', 'Liri opened the studio in 2017 and closed that same studio in 2021.', 'supports', 'Both events, dates and identity are established.'),
        ('b', 'Liri opened the studio in 2017. The studio later closed, but its closing year is unknown.', 'unresolved', 'Closing exists, but the claimed year is neither established nor refuted.')])
    rows += pair('N5', 'Juna received a green badge from Reko and then put it in a locker.',
        'What did Juna receive from Reko, and where did Juna put it?', ['Juna received badge from Reko', 'Juna put that badge in locker'],
        [['green badge'], ['green badge identity', 'after receiving the badge']], [
        ('a', 'Juna received a green badge from Reko, then put that green badge in a locker.', 'supports', 'Same actor, object and ordered events.'),
        ('b', 'Juna received a green badge from Reko. There is no information about where Juna put the badge.', 'unresolved', 'Receipt is known; the destination remains unknown.')])
    rows += pair('N6', 'After the inquiry ended in May 2020, Ovia resigned.',
        'When did the inquiry end, and when did Ovia resign?', ['Inquiry ended', 'Ovia resigned after inquiry'],
        [['May 2020'], ['after inquiry, not necessarily May 2020']], [
        ('a', 'The inquiry ended in May 2020. Ovia resigned in June 2020, after the inquiry ended.', 'supports', 'The evidence establishes the ordering without equating the two dates.'),
        ('b', 'The inquiry ended in May 2020. Ovia resigned, but the resignation date and its order relative to the inquiry are unknown.', 'unresolved', 'Both events happened, but their order is unknown.')])
    rows += pair('N7', 'By April 2025, exactly 9,000 doses of the Zerin vaccine had been administered.',
        'How many people received the Zerin vaccine, and how many doses were administered by April 2025?',
        ['Zerin vaccine administered in 9000 doses'], [['exactly', 'doses not people', 'by April 2025']], [
        ('a', 'By April 2025, exactly 6,000 people had received the Zerin vaccine. Each received exactly one dose and nobody else received any doses.', 'contradicts', 'The explicit exhaustive one-dose-per-person mapping establishes 6000, not 9000 doses.'),
        ('b', 'By April 2025, exactly 6,000 people had received the Zerin vaccine. The number of doses per person was not recorded.', 'unresolved', 'People alone do not determine the dose count.')])
    rows += pair('N8', 'Tali said, "The vault is locked." Later, Beren said, "The vault is locked."',
        'What did Tali and Beren say about the vault?', ['Tali said vault locked', 'Beren said vault locked'],
        [['Tali attribution'], ['Beren attribution', 'later than Tali']], [
        ('a', 'Tali said that the vault was locked. Later, Beren said that the vault was open and did not say that it was locked.', 'contradicts', 'Explicit denial of the second speech event.'),
        ('b', 'Tali said that the vault was locked. Later, Beren said that the vault was open.', 'unresolved', 'Saying open does not exclude also saying locked; no denial or exhaustive record.')])
    rows += pair('N9', 'Selen attended the assembly on Monday.',
        'Did Selen attend the assembly on Monday?', ['Selen attended assembly'], [['Monday']], [
        ('a', 'Selen did not attend the assembly on Monday.', 'contradicts', 'Explicit event negation.'),
        ('b', 'No record of Selen attending the assembly on Monday was found.', 'unresolved', 'Absence of a record does not establish nonattendance.')])
    return rows
