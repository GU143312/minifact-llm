"""Read dates from visible material. No reference answer, pairing or later-vintage preference."""
from datetime import date
from argparse import ArgumentParser
import re

from direct_study.boundary import stamp
from . import bulletin_reader as reader
from .shared import T, F, U, PREP, inputs, check, require, sha
from .vintage import PHASE, BASE, PREFIX

RULES = ('V','first','latest','either')


def parse_date(text):
    parts = text.split()
    reader.accept(len(parts)==3)
    return date(int(parts[2]), reader.MONTHS.index(parts[1])+1, int(parts[0]))


def source(text):
    m = re.fullmatch(fr'Eurostat release dated ([^.]+)\. Seasonally adjusted unemployment data for '
                     fr'({reader.DATE})\.\n(.+)',text,re.S)
    reader.accept(m)
    published = parse_date(m[1])
    when = m[2]
    visible = f'Unemployment report for {when}. Seasonally adjusted data for {when}.\n{m[3]}'
    anchor, table = reader.decode([visible])
    return published,anchor,table


def decide(doc):
    try:
        line, sentence = doc['text'].split('. ',1)
        reader.accept(line.startswith(PREFIX))
        requested = parse_date(line[len(PREFIX):])
        values = [source(item['answer']) for item in doc['evidence']]
        reader.accept(values and len(set(d for d,_,_ in values)) == len(values))
        judgments = {}
        for published,anchor,table in values:
            tests = reader.read_statement(sentence,anchor)
            reader.accept(len(tests)==2 and all(c.operation=='level' and c.series in reader.COUNTS
                                               and c.at==anchor for c in tests))
            judgments[published] = reader.judge([c.evaluate(table)['ok'] for c in tests])
        alternative = T if T in judgments.values() else F if set(judgments.values())=={F} else U
        return dict(V=judgments.get(requested,U), first=judgments[values[0][0]],
                    latest=judgments[max(judgments)], either=alternative)
    except (KeyError, IndexError, reader.Outside, ValueError, OverflowError):
        return dict.fromkeys(RULES,U)


def observe(create=False):
    decisions = {d['id']:decide(d) for d in inputs(PHASE)}
    require(len(decisions)==600,'Missing date readings')
    return stamp(BASE/'answers.lock.json',dict(data=sha(PREP/'vintage.lock.json'),
                 rules=check(BASE/'predictions.json',decisions,create)),create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(observe(cli.parse_args().create))
