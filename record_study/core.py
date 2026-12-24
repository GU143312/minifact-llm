"""Small immutable experiment records. All non-anonymous data live under MINIFACT_HOME."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("MINIFACT_HOME", "E:/MiniFact-LLM-runtime"))
RUN = HOME / "experiments/record_20261222"
RAW = RUN / "raw"
OUT = ROOT / "reports/record_20261222"
OLD = ROOT / "reports/grounding_20261221"
MODULE = ROOT / "record_study"
PARQUET = RAW / "evidence.parquet"
DATA = RAW / "TrendFact.json"
VERSION = "f0838d22138f341189602fb719998787875985fe"
DATA_HASH = "8ceece813c8e4ab790b75e3754e049cbde9195c0d020d2d7b618824018464acc"
LIB_HASH = "89dafe0d48152c0ba2f3be6879b62372005202ae44f4f9520cb416be2a5a3345"
N = 366634
PRIOR_HASH = "c858782cc599c5af28051ebf5d1d02ed7e264633d93d67210672368b2c1a8a8e"


def need(test, reason):
    if not test:
        raise ValueError(reason)


def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf8')


def key(*args):
    return hashlib.sha256(encode(['minifact.records.1', *args])).hexdigest()


def ident(*args):
    return key(*args)[:24]


def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def keyed(rows, k='id'):
    rows = list(rows)
    by = {r[k]: r for r in rows}
    need(len(by) == len(rows), 'Repeated identifier')
    return by


def write(p, blob, create=False):
    p = Path(p)
    if create and not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        partial = p.with_name(p.name + '.partial')
        partial.write_bytes(blob)
        need(not p.exists(), 'Concurrent write')
        partial.rename(p)
    need(p.read_bytes() == blob, 'Content changed ' + p.name)
    return hashlib.sha256(blob).hexdigest()


def save(p, value, create=False):
    return write(p, encode(value) + b'\n', create)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def code(*files):
    return {f: sha(ROOT / f if '/' in f else MODULE / f) for f in ('core.py', *files)}


def stamp(p, value, create=False):
    p = Path(p)
    if create and not p.exists():
        save(p, dict(utc=now(), data=value), True)
    r = read(p)
    need(datetime.fromisoformat(r['utc']).tzinfo is not None, 'Missing lock timezone')
    return save(p, dict(utc=r['utc'], data=value))


def locked(p):
    doc = read(p)
    r = doc['data']
    need(r.get('code', {}) == {s: sha(ROOT / s if '/' in s else MODULE / s)
                               for s in r.get('code', {})}, 'Source drift ' + Path(p).name)
    return r, sha(p)


def dependency():
    folder = str(RUN / 'packages')
    if folder not in sys.path:
        sys.path.insert(0, folder)


def connect():
    dependency()
    import duckdb
    need(duckdb.__version__ == '1.4.4', 'Use DuckDB 1.4.4')
    db = duckdb.connect(config={'threads': 2, 'memory_limit': '1800MB',
                                'temp_directory': str(RUN / 'tmp')})
    file = PARQUET.as_posix().replace("'", "''")
    db.execute(f"CREATE VIEW news AS SELECT file_row_number AS ix, url, text, publish_date "
               f"FROM read_parquet('{file}',file_row_number=true)")
    return db


def visit(ids=None):
    # Physical file row number is only a locator. Do not use it to score a document.
    db = connect()
    try:
        where = ''
        if ids is not None:
            ids = sorted(set(ids))
            need(ids and all(type(i) is int and 0 <= i < N for i in ids), 'Bad document index')
            where = ' WHERE ix IN (' + ','.join(map(str, ids)) + ')'
        result = db.execute('SELECT ix,url,text,publish_date FROM news' + where)
        while batch := result.fetchmany(160):
            yield from batch
    finally:
        db.close()


def raw_check():
    need(sha(DATA) == DATA_HASH and sha(PARQUET) == LIB_HASH, 'Raw TrendFact files changed')
    return dict(revision=VERSION, annotations=DATA_HASH, corpus=LIB_HASH)
