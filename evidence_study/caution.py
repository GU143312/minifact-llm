"""Audit a proposed contradiction without extending the set of automatic decisions.

The first checker stays frozen. This module can only withdraw a proposed veto. A
withdrawal never asserts that the claim is true. Offsets refer to the original
strings, measured in Python characters. No labels, paired versions or scores.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import re

from direct_study.common import read, require
from evidence_study import countercheck as old

REASONS = {
    'clear': '原检查未提出单段冲突。缺少依据、不同单位或不同观察期仍需核查。',
    'review': '按明确的比较界限出现额外冲突。原检查未拦截，仅提示复核，不新增改判。',
    'conflict': '在已比较的条件下仍有冲突。另核实对象、语境与其余主张。',
    'era': '含纪元或历史年代。不能按普通数量比较，要先核实历法、方向和误差范围。',
    'precision': '含近似年份、误差界或不完整日期。需要核实时间精度。',
    'part': '材料可能同时含总数和子集，需要绑定原句要求的人群或身份。',
    'scope': '计量对象、期间、单位修饰或分母没有对齐。',
    'uncertain': '比较词、引述或时间与事件的对应仍不明确，需复核原文。',
    'overlap': '按原句的比较界限，两边的取值范围能重合。不能由此认定矛盾。',
}
ERA_TOKEN = r'(?:B\.?\s?C\.?(?:\s?E\.?)?|A\.?\s?D\.?|C\.?\s?E\.?)'
ERA = re.compile(r'(?:\d\s*'+ERA_TOKEN+r'(?!\w)|\b'+ERA_TOKEN+r'\s*\d)', re.I)
UNCERTAIN = re.compile(r'±|\+\s*/\s*[-−]|\bplus or minus\b|(?:\bc\.|\bca\.)\s*\d', re.I)
PART = re.compile(r'\b(?:includ(?:es?|ing|ed)|of (?:which|whom|these|those|them)|among (?:them|which)|'
                  r'compris\w*|subgroup|subset|out of (?:a |the )?total)\b', re.I)
UNIT_WINDOW = re.compile(r'\b(?:per|each|every)\s+([a-z]+)\b|/\s*([a-z]{1,12})\b|'
                         r'\b(hourly|daily|weekly|monthly|yearly|annual|annually|per capita|'
                         r'fiscal|calendar|quarterly|cumulative|in total|overall|net|gross)\b', re.I)
ROLE = re.compile(r'\b(?:as (?:a |an |the )?([a-z]+(?:\s+[a-z]+)?)|'
                  r'(first[ -]time|lead|former|active|outstanding|confirmed|additional|newly|'
                  r'male|female|domestic|foreign|civilian|full[ -]time|part[ -]time))\b', re.I)
COMPLEX_TIME = re.compile(r'\b(?:as of|no later than|no earlier than|from|through|up to|between|'
                          r'by|until|ending|before|after|following|prior to|since)\s+(?:\w+\s+){0,3}\d{4}\b', re.I)
EVENT_ISSUE = re.compile(r'\b(?:news of|news about|learned of|learnt of|heard of|announced|'
                         r'recorded|confirmed|reportedly|scheduled|planned|expected|due to|'
                         r'celebrated|anniversary|remembered|commemorated|recall(?:ed)?)\b', re.I)
DATE_HEDGE = re.compile(r'(?:\b(?:roughly|about|around|almost|circa|approximately|early|late|mid|'
                        r'beginning|start|end|until|through|between|near|around)\b|[~≈])[\s-]*$', re.I)
BORDER = re.compile(r'\b(before|earlier than|prior to|after|later than|following|by|on or before|'
                    r'on or after|no later than|no earlier than)\s+(?:the\s+)?(start|beginning|end)\s+of\s*$', re.I)
EXTRA = (
    ('lt', re.compile(r'\b(?:smaller|shorter|narrower|younger|lighter|cheaper|lower)\s+than\s*$', re.I)),
    ('gt', re.compile(r'\b(?:bigger|larger|longer|wider|older|heavier|higher)\s+than\s*$', re.I)),
)
AMBIGUOUS = re.compile(r'(?:\b(?:near(?:ly)?|approach(?:es|ed|ing)?|beyond|than|within|under|over|'
                       r'towards?|before|after|since|until|by|minimum|maximum|circa|only about|'
                       r'in excess of|in the region of|estimated at|at least|as many as|'
                       r'as much as|ranged from|at best|almost|around|not quite)\b|[<>≈~])\s*$', re.I)
TAIL = re.compile(r'\s*(?:[+±]|(?:[a-z-]+\s+){0,2}(?:or (?:more|less|fewer|above|below|higher|lower)\b|'
                  r'at (?:most|least)\b))', re.I)


def hints(pattern, text):
    return {next(v for v in m.groups() if v).casefold() for m in pattern.finditer(text)}


def date_bounds(text, where, observed):
    """Convert only recognized date modifiers to ordinal intervals."""
    hit = [v for v in old.dates(text) if list(v[:2]) == where]
    if len(hit) != 1:
        return None
    a, b, first, last, cue = hit[0]
    lead = text[:a]
    edge = BORDER.search(lead)
    if edge:
        if observed:
            return None
        pre, edge_type = (part.casefold() for part in edge.groups())
        operator = {'before':'lt', 'earlier than':'lt', 'prior to':'lt', 'after':'gt',
                    'later than':'gt', 'following':'gt', 'by':'le', 'on or before':'le',
                    'on or after':'ge', 'no later than':'le', 'no earlier than':'ge'}[pre]
        # "After the start of" and "before the end of" can refer to instants within a day.
        if edge_type == 'end' and operator in ('le','gt'):
            return old.cut(last,operator)
        if edge_type in ('start','beginning') and operator in ('lt','ge'):
            return old.cut(first,operator)
        return None
    if DATE_HEDGE.search(lead) or re.match(r"(?:['’]?s\b|[-/–]\d)",text[b:]):
        return None
    if cue in ('','in','on','during'):
        if not cue and re.search(r'\b(?:than|until|since|before|after|by|of|from)(?:\s+\w+){0,3}\s*$',lead,re.I):
            return None
        return old.Interval(first,last)
    if observed:
        return None
    if cue in ('before','prior to','earlier than'):
        return old.cut(first,'lt')
    if cue in ('after','later than','following'):
        return old.cut(last,'gt')
    if cue in ('on or before','by','no later than'):
        return old.cut(last,'le')
    if cue in ('on or after','no earlier than'):
        return old.cut(first,'ge')
    return None


def amount_interval(text, where):
    values = [v for v in old.amounts(text) if [v.start,v.end] == where]
    if len(values) != 1:
        return None
    v = values[0]
    before = text[:v.start]
    if TAIL.match(text[v.end:]):
        return None
    for op, code in EXTRA:
        if code.search(before):
            return old.cut(v.value,op)
    if old.quantifier(text,v) == 'eq' and AMBIGUOUS.search(before):
        return None
    return old.interval(text,v)


def assess(text, source, location):
    # The page title can introduce a subject. It cannot provide a date or a measured value.
    offset = old.split(source)
    body = source[offset:]
    a = location['claim']
    b = [i-offset for i in location['evidence']]
    require(text[slice(*a)].strip() and 0 <= b[0] < b[1] <= len(body) and body[slice(*b)].strip(),
            'Invalid citation slice')
    if ERA.search(text) or ERA.search(body):
        return 'era'
    if UNCERTAIN.search(text) or UNCERTAIN.search(body):
        return 'precision'
    if location['type']=='date':
        if EVENT_ISSUE.search(text) or EVENT_ISSUE.search(body):
            return 'uncertain'
        x, y = date_bounds(text,a,False), date_bounds(body,b,True)
        if x is None or y is None:
            return 'precision'
    else:
        if PART.search(text) or PART.search(body):
            return 'part'
        if any(hints(p,text)!=hints(p,body) for p in (UNIT_WINDOW,ROLE)):
            return 'scope'
        if bool(old.dates(text))!=bool(old.dates(body)) or COMPLEX_TIME.search(text) or COMPLEX_TIME.search(body):
            return 'scope'
        x,y = amount_interval(text,a), amount_interval(body,b)
        if x is None or y is None:
            return 'uncertain'
    return 'conflict' if old.conflict(x,y) else 'overlap'


def inspect(text, evidence):
    verdict = old.inspect(text, evidence)
    reason = 'clear'
    if verdict['kind'] != 'none':
        reason = assess(text,evidence[0],verdict['checks'][0])
        if not verdict['veto'] and reason == 'conflict':
            reason = 'review'
    return dict(original=verdict['veto'], veto=reason=='conflict', kind=verdict['kind'],
                reason=reason, explanation=REASONS[reason], checks=verdict['checks'])


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('file',type=Path)
    print(json.dumps([inspect(r['text'],r['evidence']) for r in read(cli.parse_args().file)],
                     ensure_ascii=False,indent=2))
