"""Keep truncated numeric citations from supporting vetoes. No locale guessing."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re

from direct_study.common import read, require
from evidence_study import caution

# Punctuation between digits is part of a possible numeric expression. Ordinary
# spaces are only treated as group separators in runs of three decimal digits.
# We report offsets and withhold the veto. We do not infer meaning from the span.
RUN = re.compile(r"\d+(?:(?:[,.，．'’·٫٬\u00a0\u2009\u202f]\d+)|(?: [0-9]{3}(?![0-9])))+")
NUMBER = {
    'plain': re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)'),
    'grouped': re.compile(r'[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?'),
    'comma': re.compile(r'[+-]?(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?')
}


def decimal_string(value, style='plain'):
    """Convert explicitly declared punctuation, retaining all digits as text."""
    require(type(value) is str and type(style) is str and style in NUMBER, 'Expect text and a known style')
    text = value.strip()
    require(0 < len(text) <= 64, 'Missing number or too many characters')
    if re.fullmatch(r'[+-]?[0-9]+/[1-9][0-9]*', text):
        return text
    require(NUMBER[style].fullmatch(text) is not None, 'Check decimal mark or grouping')
    if style == 'grouped':
        return text.replace(',', '')
    if style == 'comma':
        return text.replace('.', '').replace(',', '.')
    return text


def fragments(value, start, end):
    """Only overlapping and incomplete numeric runs count. Coordinates use Python slices."""
    require(type(value) is str and type(start) is int and type(end) is int
            and 0 <= start < end <= len(value), 'Invalid citation')
    for match in RUN.finditer(value):
        left, right = match.span()
        if max(start, left) < min(end, right) and (start > left or end < right):
            yield [left, right]


def locate(text, evidence, checks):
    problems = []
    for check in checks:
        if check['type'] != 'value':
            continue
        j = check['segment']
        require(type(j) is int and 1 <= j <= len(evidence), 'Bad evidence selector')
        for field, value in [('claim',text), ('evidence',evidence[j-1])]:
            for where in fragments(value,*check[field]):
                problems.append(dict(field=field,segment=j,used=check[field],number=where))
    return problems


def inspect(text, evidence):
    decision = caution.inspect(text, evidence)
    problems = locate(text,evidence,decision['checks'])
    return dict(original=decision['original'], prior=decision['veto'],
                veto=decision['veto'] and not problems, fragments=problems, checks=decision['checks'],
                reason='fragment' if problems else decision['reason'],
                explanation=('引用切断了数字。先核实完整数值、小数符号、计量对象和数量级。'
                            if problems else decision['explanation']))


def check(row):
    if set(row)=={'number','style'}:
        return {'decimal':decimal_string(row['number'],row['style'])}
    require(set(row)=={'text','evidence'},'Supply a number and style, or a claim and evidence')
    return inspect(**row)


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('file',type=Path)
    print(json.dumps([check(row) for row in read(parser.parse_args().file)],ensure_ascii=False,indent=2))
