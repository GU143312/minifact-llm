"""File locations and immutable small records. The evaluation code never imports raw data."""
import hashlib
import os
from pathlib import Path

from mechanism_study.history import immutable
from next_eval.common import ROOT, object_sha, read, require, sha, write_new

HOME = Path(os.environ.get('MINIFACT_HOME', 'E:/MiniFact-LLM-runtime'))
BASE = HOME / 'experiments/direct_20261214'
RAW = HOME / 'datasets/external_20261214'
DATA = BASE / 'data'
REPORT = ROOT / 'reports/direct_20261214'
T, F, U = 'SUPPORTED', 'REFUTED', 'NOT_ENOUGH_INFO'
QUESTION = 'What information is available about the statement?'


def digest(value):
    return hashlib.sha256(('minifact.direct.1/42/' + value).encode('utf8')).hexdigest()


def put(path, value):
    immutable(path, value)
    return sha(path)


def check_packet(row):
    require(set(row) == {'id', 'text', 'context', 'evidence'} and row['text'].strip()
            and set(row['context']) <= {'speaker', 'claim_date', 'location_ISO_code'}
            and isinstance(row['evidence'], list) and row['evidence'], 'Invalid packet')
    for item in row['evidence']:
        require(set(item) == {'question', 'answer'}
                and all(isinstance(x, str) and x.strip() for x in item.values()), 'Evidence schema')


def inputs(stage, directory=DATA):
    manifest = read(directory / 'manifest.json')['stages'][stage]
    file = directory / (stage + '.inputs.json')
    require(sha(file) == manifest['inputs'], 'Input bytes changed')
    rows = read(file)
    for row in rows:
        check_packet(row)
    ids = [r['id'] for r in rows]
    require(len(ids) == len(set(ids)) == manifest['n'] and object_sha(ids) == manifest['order'],
            'Missing, duplicate or reordered rows')
    return rows
