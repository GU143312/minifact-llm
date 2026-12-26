"""Small opt-in CLI for one English annual measure. Keep the original text in reports.

The two aliases are a post-evaluation repair. guard.guarded is the registered variant.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import re

from direct_study.common import read,require
from evidence_study.annual import packet
from evidence_study.arithmetic import Observation
from evidence_study.guard import guarded

BOUND = re.compile(r'\bin\s+excess\s+of(?=\s+(?:[$£€₹]|\d))',re.I)
EACH = re.compile(r'(?<!\w)for\s+each(?=\s+(?:household|resident|student|person|worker|adult|hectare)\b)',re.I)


def normalize_phrase(text):
    """Only rewrite local operators. Never erase the type of population or the year."""
    return EACH.sub('per',BOUND.sub('more than',text))


def verify_table(doc):
    initial = guarded(doc)
    if initial['routed']:
        return initial
    text = normalize_phrase(doc['text'])
    if text==doc['text']:
        return initial
    retry = guarded(dict(doc,text=text))
    return dict(retry,normalized_text=text,original_reason=initial['reason'])


def check(item):
    require(isinstance(item,dict) and set(item)=={'text','date','observations'} and
            isinstance(item['observations'],list),'Expected text, date and observations')
    rows = [Observation(**x) for x in item['observations']]
    return verify_table(packet('check',item['text'],item['date'],rows))


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('file',type=Path)
    source = read(cli.parse_args().file)
    result = [check(x) for x in source] if type(source) is list else check(source)
    print(json.dumps(result,indent=2,ensure_ascii=False))
